def run_account_subagent(customer_id: str, document_url: str, document_name: str, document_date: str) -> SubagentResult:
    """
    Fixed version: returns structured claim-source mappings.

    The document metadata (URL, name, date) is passed in as parameters
    because the subagent knows what document it's reading. Requiring it
    to be explicit about this upfront — rather than optionally mentioning
    it in prose — is what ensures attribution survives.

    The extraction_tool forces structured output so the source metadata
    comes back in typed fields, not embedded in text.
    """
    extraction_tool = {
        "name": "extract_claims",
        "description": "Extract specific claims with source attribution from account analysis",
        "input_schema": {
            "type": "object",
            "properties": {
                "claims": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "claim": {
                                "type": "string",
                                "description": "The specific factual assertion"
                            },
                            "excerpt": {
                                "type": "string",
                                "description": "The exact text from the source that supports this claim"
                            },
                            "confidence": {
                                "type": "string",
                                "enum": ["confirmed", "inferred", "uncertain"]
                            }
                        },
                        "required": ["claim", "excerpt", "confidence"]
                    }
                },
                "agent_notes": {
                    "type": ["string", "null"],
                    "description": "Any additional context that doesn't fit a specific claim"
                }
            },
            "required": ["claims"]
        }
    }

    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=1024,
        tool_choice={"type": "tool", "name": "extract_claims"},
        tools=[extraction_tool],
        system="""You are an account analysis specialist. Analyze the provided account data.
For each finding, provide:
- The specific claim being made
- The exact excerpt from the source document that supports it
- Your confidence level""",
        messages=[{
            "role": "user",
            "content": f"Analyze account {customer_id} using the fee schedule at {document_url}. Extract all fee-related findings with supporting excerpts."
        }]
    )

    result = SubagentResult()

    for block in response.content:
        if block.type == "tool_use":
            data = block.input
            result.agent_notes = data.get("agent_notes")

            for claim_data in data.get("claims", []):
                # Attach the source metadata from the function parameters.
                # The subagent extracted the claim and excerpt from the document.
                # The function adds the document identity (URL, name, date)
                # that the subagent was told to read.
                result.claims.append(ClaimSource(
                    claim=claim_data["claim"],
                    source_url=document_url,
                    document_name=document_name,
                    date=document_date,
                    excerpt=claim_data["excerpt"],
                    confidence=claim_data["confidence"]
                ))

    return result

def run_policy_subagent(issue_type: str, policy_url: str, policy_name: str, policy_date: str) -> SubagentResult:
    """
    Policy lookup subagent — same structure as the account subagent.

    Both subagents return SubagentResult objects with ClaimSource items,
    so the coordinator and synthesis step can process them identically
    regardless of which subagent produced them.
    """
    extraction_tool = {
        "name": "extract_policy_claims",
        "description": "Extract policy findings with source attribution",
        "input_schema": {
            "type": "object",
            "properties": {
                "claims": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "claim": {"type": "string"},
                            "excerpt": {"type": "string"},
                            "confidence": {
                                "type": "string",
                                "enum": ["confirmed", "inferred", "uncertain"]
                            }
                        },
                        "required": ["claim", "excerpt", "confidence"]
                    }
                },
                "agent_notes": {"type": ["string", "null"]}
            },
            "required": ["claims"]
        }
    }

    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=1024,
        tool_choice={"type": "tool", "name": "extract_policy_claims"},
        tools=[extraction_tool],
        system="""You are a policy analysis specialist. Find relevant policy for the given issue type.
For each policy finding, provide the specific claim, the exact policy text excerpt that supports it,
and your confidence in the interpretation.""",
        messages=[{
            "role": "user",
            "content": f"Find relevant policy for issue type: {issue_type}. Return specific policy claims with supporting text from {policy_url}."
        }]
    )

    result = SubagentResult()

    for block in response.content:
        if block.type == "tool_use":
            data = block.input
            result.agent_notes = data.get("agent_notes")

            for claim_data in data.get("claims", []):
                result.claims.append(ClaimSource(
                    claim=claim_data["claim"],
                    source_url=policy_url,
                    document_name=policy_name,
                    date=policy_date,
                    excerpt=claim_data["excerpt"],
                    confidence=claim_data["confidence"]
                ))

    return result