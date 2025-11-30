# Invoice Extraction API

This repository contains a **FastAPI-based Invoice/Bill Extraction API** that takes a PDF or image URL of a bill and returns structured JSON data with individual line items, their quantities, rates, and amounts. The API follows the submission format required for the HackRx Datathon.

---

## Features

- Supports PDF and image documents.
- Extracts:
  - Item Name (`item_name`)
  - Item Quantity (`item_quantity`)
  - Item Rate (`item_rate`)
  - Item Amount (`item_amount`)
- Computes missing fields if not explicitly present:
  - `item_rate = item_amount / item_quantity` (if rate missing)
  - `item_amount = item_rate * item_quantity` (if amount missing)
- Handles multiple page types: `Bill Detail`, `Final Bill`, `Pharmacy`.
- Returns token usage information if using an LLM for extraction.

---

## Installation

1. Clone this repository:

```bash
git clone https://github.com/TejaNagaSriKallari/KallariTejaNagaSri_NITPATNA.git
cd KallariTejaNagaSri_NITPATNA
