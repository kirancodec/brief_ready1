import os
import json
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from google import genai
from google.genai import types

from schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    IssueItem,
    ResolveRequest,
    ResolveResponse,
)

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
client = genai.Client(api_key=api_key) if api_key else None
MODEL_NAME = "gemini-2.5-flash"

app = FastAPI(title="Brief-Ready API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def verify_quote(source: str, quote: str) -> bool:
    """Exact (whitespace-normalized) check to prevent hallucinated quotes."""
    norm_source = " ".join(source.split()).lower()
    norm_quote = " ".join(quote.split()).lower()
    return bool(norm_quote) and norm_quote in norm_source


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/analyze", response_model=AnalyzeResponse)
def analyze_brief(payload: AnalyzeRequest):
    if not client:
        raise HTTPException(status_code=500, detail="GEMINI_API_KEY is not configured.")

    prompt = f"""
Analyze the following brief for clarity, gaps, risks, or ambiguity (focus: {payload.focus}).
Return ONLY valid JSON matching this schema:
{{
  "summary": "2-sentence overview of brief readiness",
  "issues": [
    {{
      "id": "1",
      "quote": "exact verbatim snippet copied from the document",
      "issue": "what is unclear or risky",
      "suggestion": "concrete replacement wording"
    }}
  ]
}}

Document:
\"\"\"
{payload.document_text}
\"\"\"
"""

    try:
        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.2,
            ),
        )
        data = json.loads(response.text)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Model call failed: {str(e)}")

    issues = []
    for idx, item in enumerate(data.get("issues", []), start=1):
        quote = item.get("quote", "")
        issues.append(
            IssueItem(
                id=str(item.get("id", idx)),
                quote=quote,
                issue=item.get("issue", ""),
                suggestion=item.get("suggestion", ""),
                verified=verify_quote(payload.document_text, quote),
            )
        )

    return AnalyzeResponse(
        summary=data.get("summary", ""),
        issues=issues,
    )


@app.post("/api/resolve", response_model=ResolveRequest | ResolveResponse)
def resolve_issue(payload: ResolveRequest):
    if payload.quote in payload.document_text:
        updated = payload.document_text.replace(payload.quote, payload.suggestion, 1)
        return ResolveResponse(updated_text=updated, applied=True)
    return ResolveResponse(updated_text=payload.document_text, applied=False)