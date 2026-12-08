from fastapi.testclient import TestClient

import agent_interaction_system as app_module
from agent_interaction_system import app


def setup_function():
    app_module.tenant_data.clear()


def test_blank_tenant_id_is_rejected():
    client = TestClient(app)
    for tenant_id in ("", "   ", "\t"):
        response = client.post(
            "/agent/interact",
            json={"tenant_id": tenant_id, "message": "hello"},
        )
        assert response.status_code == 422, tenant_id
        assert tenant_id.strip() not in app_module.tenant_data
        assert "" not in app_module.tenant_data


def test_blank_message_is_rejected():
    client = TestClient(app)
    response = client.post(
        "/agent/interact",
        json={"tenant_id": "tenant1", "message": "  "},
    )
    assert response.status_code == 422
    assert "tenant1" not in app_module.tenant_data


def test_blank_history_tenant_id_is_rejected():
    client = TestClient(app)
    for tenant_id in ("   ", "  "):
        response = client.get(f"/agent/history/{tenant_id}")
        assert response.status_code == 422, tenant_id
        assert response.json()["detail"] == "tenant_id must not be blank"
        assert tenant_id.strip() not in app_module.tenant_data


def test_valid_interaction_is_isolated_per_tenant():
    client = TestClient(app)
    first = client.post(
        "/agent/interact",
        json={"tenant_id": "tenant1", "message": "hello"},
    )
    second = client.post(
        "/agent/interact",
        json={"tenant_id": "tenant2", "message": "ping"},
    )
    assert first.status_code == 200
    assert second.status_code == 200
    history1 = client.get("/agent/history/tenant1")
    history2 = client.get("/agent/history/tenant2")
    assert history1.status_code == 200
    assert history2.status_code == 200
    assert len(history1.json()["history"]) == 1
    assert len(history2.json()["history"]) == 1
    assert history1.json()["history"][0]["message"] == "hello"
    assert history2.json()["history"][0]["message"] == "ping"


def test_repeated_interactions_keep_responses_small():
    client = TestClient(app)
    for _ in range(20):
        response = client.post(
            "/agent/interact",
            json={"tenant_id": "tenant1", "message": "hi"},
        )
        assert response.status_code == 200
        assert len(response.json()["response"]) < 1024

    history = client.get("/agent/history/tenant1")
    assert history.status_code == 200
    stored = history.json()["history"]
    assert len(stored) == 20
    for item in stored:
        assert len(item["response"]) < 1024


def test_context_includes_only_last_five_user_messages():
    client = TestClient(app)
    messages = [f"msg-{i}" for i in range(1, 8)]
    responses = []
    for message in messages:
        response = client.post(
            "/agent/interact",
            json={"tenant_id": "tenant1", "message": message},
        )
        assert response.status_code == 200
        responses.append(response.json()["response"])

    # First call has no prior context, matching the README example format
    assert responses[0] == "Agent response to 'msg-1' with context: "

    # Seventh call sees prior turns msg-1..msg-6; only the last five are used
    assert responses[-1] == (
        "Agent response to 'msg-7' with context: msg-2 | msg-3 | msg-4 | msg-5 | msg-6"
    )
    assert "msg-1" not in responses[-1]
    context = responses[-1].split(" with context: ", 1)[1]
    assert "Agent response" not in context


def test_simulate_llm_response_ignores_prior_responses():
    prior = [
        {"message": f"turn-{i}", "response": f"prior-response-{i}"} for i in range(1, 8)
    ]
    result = app_module.simulate_llm_response("current", prior)
    assert result == (
        "Agent response to 'current' with context: "
        "turn-3 | turn-4 | turn-5 | turn-6 | turn-7"
    )
    assert "prior-response" not in result
