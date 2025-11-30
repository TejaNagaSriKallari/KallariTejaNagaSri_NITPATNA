from fastapi import FastAPI
from pydantic import BaseModel
from typing import List
import pdfplumber
from PIL import Image, UnidentifiedImageError
import pytesseract
from io import BytesIO
import requests
import json
import os
from openai import OpenAI
from dotenv import load_dotenv

# Load OpenAI API key
load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

app = FastAPI(title="Invoice Extraction API")

# ---------- Request Model ----------
class DocumentRequest(BaseModel):
    document: str  # URL to PDF or image

# ---------- Helper Functions ----------
def download_file(url):
    """Download file content as bytes."""
    response = requests.get(url)
    response.raise_for_status()
    return BytesIO(response.content)

def extract_text_from_pdf(url):
    pdf_bytes = download_file(url)
    pages_text = []
    with pdfplumber.open(pdf_bytes) as pdf:
        for page in pdf.pages:
            pages_text.append(page.extract_text() or "")
    return pages_text

def extract_text_from_image(url):
    img_bytes = download_file(url)
    try:
        img = Image.open(img_bytes)
        text = pytesseract.image_to_string(img)
        return [text]
    except UnidentifiedImageError:
        return [""]  # return empty page text if not an image

# ---------- Main Extraction Function ----------
def extract_bill_items(pages_text):
    final_output = []
    total_items = 0
    total_amount = 0.0
    total_input_tokens = 0
    total_output_tokens = 0

    for i, text in enumerate(pages_text, start=1):
        # Step B: LLM prompt for JSON extraction
        prompt = f"""
You are an expert invoice parser. Extract all line items from this invoice page.

Rules:
1. Invoice layouts vary. Column names may be missing or different.
2. Extract item_name, item_quantity, item_rate, item_amount.
3. If rate missing, compute: item_rate = item_amount / item_quantity.
4. If amount missing, compute: item_amount = item_rate * item_quantity.
5. Preserve exact item_name text.
6. Only numeric values representing currency should be in amounts.
7. Avoid interpreting dates, invoice numbers, or other non-monetary fields as amounts.
8. Return strictly in JSON format (page_type = Bill Detail | Final Bill | Pharmacy):

{{
  "page_no": "{i}",
  "page_type": "Bill Detail",
  "bill_items": [
    {{
      "item_name": "...",
      "item_quantity": 0.0,
      "item_rate": 0.0,
      "item_amount": 0.0
    }}
  ]
}}

OCR TEXT:
{text}
"""

        # Call OpenAI LLM
        try:
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
                temperature=0
            )

            usage = response.usage
            total_input_tokens += usage.get("prompt_tokens", 0)
            total_output_tokens += usage.get("completion_tokens", 0)

            page_json = json.loads(response.choices[0].message["content"])
            bill_items = page_json.get("bill_items", [])
            page_type = page_json.get("page_type", "Bill Detail")
        except Exception:
            bill_items = []
            page_type = "Bill Detail"

        final_output.append({
            "page_no": str(i),
            "page_type": page_type,
            "bill_items": bill_items
        })

        # Update totals
        total_items += len(bill_items)
        for item in bill_items:
            total_amount += float(item.get("item_amount", 0.0))

    return final_output, total_items, round(total_amount, 2), total_input_tokens, total_output_tokens

# ---------- API Endpoint ----------
@app.post("/extract-bill-data")
async def extract_bill_data(request: DocumentRequest):
    url = request.document

    try:
        # Step A: OCR
        if url.lower().endswith(".pdf"):
            pages_text = extract_text_from_pdf(url)
        else:
            pages_text = extract_text_from_image(url)

        if not any(pages_text):
            # If OCR failed or no text
            return {
                "is_success": False,
                "token_usage": {"total_tokens": 0, "input_tokens": 0, "output_tokens": 0},
                "data": {"pagewise_line_items": [], "total_item_count": 0, "reconciled_amount": 0}
            }

        # Step B: Extract line items
        pagewise_items, total_items, reconciled_amount, input_tokens, output_tokens = extract_bill_items(pages_text)

        return {
            "is_success": True,
            "token_usage": {
                "total_tokens": input_tokens + output_tokens,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens
            },
            "data": {
                "pagewise_line_items": pagewise_items,
                "total_item_count": total_items,
                "reconciled_amount": reconciled_amount
            }
        }

    except Exception as e:
        return {
            "is_success": False,
            "token_usage": {"total_tokens": 0, "input_tokens": 0, "output_tokens": 0},
            "data": {"pagewise_line_items": [], "total_item_count": 0, "reconciled_amount": 0},
            "error": str(e)
        }
