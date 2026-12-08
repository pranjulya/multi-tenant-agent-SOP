from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, field_validator

app = FastAPI()

# In-memory store for tenant data (use a database in production)
tenant_data: dict[str, list[dict]] = {}

# Number of most recent user messages included in the simulated context
MAX_CONTEXT_TURNS = 5


class UserRequest(BaseModel):
    tenant_id: str = Field(min_length=1)
    message: str = Field(min_length=1)

    @field_validator("tenant_id", "message")
    @classmethod
    def reject_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("must not be blank")
        return cleaned


def simulate_llm_response(message: str, tenant_context: list[dict]) -> str:
    """Simulate an LLM response based on tenant context."""
    # In a real system, this would call an LLM API with tenant context
    # Only the last few user messages are used; prior responses already embed
    # earlier turns, so including them would make each reply grow exponentially.
    context_summary = " | ".join(
        item["message"] for item in tenant_context[-MAX_CONTEXT_TURNS:]
    )
    return f"Agent response to '{message}' with context: {context_summary}"


@app.post("/agent/interact")
async def interact_with_agent(request: UserRequest):
    """Handle tenant-specific agent interactions."""
    tenant_id = request.tenant_id
    message = request.message

    # Initialize tenant data if not exists
    if tenant_id not in tenant_data:
        tenant_data[tenant_id] = []

    # Simulate agent processing with tenant-specific context
    response = simulate_llm_response(message, tenant_data[tenant_id])

    # Store interaction in tenant's memory
    tenant_data[tenant_id].append({"message": message, "response": response})

    return {"tenant_id": tenant_id, "response": response}


@app.get("/agent/history/{tenant_id}")
async def get_tenant_history(tenant_id: str):
    """Retrieve tenant-specific interaction history."""
    cleaned = tenant_id.strip()
    if not cleaned:
        raise HTTPException(status_code=422, detail="tenant_id must not be blank")
    if cleaned not in tenant_data:
        raise HTTPException(status_code=404, detail="Tenant not found")
    return {"tenant_id": cleaned, "history": tenant_data[cleaned]}


if __name__ == "__main__":
    import os

    import uvicorn

    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8000"))
    uvicorn.run(app, host=host, port=port)
