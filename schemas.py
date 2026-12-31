from pydantic import BaseModel, Field


class AnalyzeRequest(BaseModel):
    document_text: str = Field(..., min_length=1, description="Source document or brief text")
    focus: str = Field(default="general", description="Optional review focus (e.g., risks, gaps, clarity)")


class IssueItem(BaseModel):
    id: str
    quote: str
    issue: str
    suggestion: str
    verified: bool = False  # True if the quote literally exists in the source text


class AnalyzeResponse(BaseModel):
    summary: str
    issues: list[IssueItem]


class ResolveRequest(BaseModel):
    document_text: str
    quote: str
    suggestion: str


class ResolveResponse(BaseModel):
    updated_text: str
    applied: bool