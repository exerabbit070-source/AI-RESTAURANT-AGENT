# RABBIT AI Restaurant Agent🐇
Educational restaurant-agent project built with **Streamlit + Pydantic AI + Google Gemini**. The knowledge base is a local JSON file and order, reservation, and complaint records are stored in CSV files.

## Features

- Chat Q&A grounded in `knowledge_base.json`; agent is instructed not to invent restaurant facts.
- Food order flow collects name, email, menu items, quantity, and delivery address; calculates total; asks for confirmation; saves a unique Order ID.
- Reservation flow validates email, future date/time, opening hours, party size, table capacity, and overlapping bookings. Each booking blocks a table for 90 minutes.
- Complaint flow verifies the Order ID before saving.
- Streamlit chat history is retained for the current browser session.
- Uses fictional restaurant details and sample menu prices. No real payment processing.

## Requirements

- Python 3.11+
- Gemini API key for AI chat (get one from Google AI Studio)
- Optional Tavily key is stored for future web-search extension; this version intentionally does not search the web because restaurant answers must stay within the knowledge base.

## Setup (Windows PowerShell / VS Code)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` and add your own key:

```env
GOOGLE_API_KEY=your_key_here
TAVILY_API_KEY=your_key_here
GEMINI_MODEL=gemini-3.5-flash-lite
```

Run:

```powershell
streamlit run app.py
```

Streamlit opens the app in your browser. Order, reservation, and complaint CSV files are created automatically in `data/` when first needed.

## Architecture

```mermaid
flowchart TD
    U[Customer] --> UI[Streamlit Chat + Forms]
    UI --> QA[ Pydantic AI / Gemini Q&A ]
    QA --> KB[Local knowledge_base.json]
    UI --> V[Deterministic validation + business rules]
    V --> O[orders.csv]
    V --> R[reservations.csv]
    V --> C[complaints.csv]
```

## Safety and validation

- Chat model receives only the restaurant knowledge base for factual Q&A.
- The model is instructed to refuse unrelated requests and not disclose customer records.
- Customer records are not passed to the chat model.
- Emails are checked with a basic format validation.
- Order quantities are limited to 1–25 per selected menu item.
- Reservations cannot be in the past or outside opening hours.
- Table selection checks capacity and 90-minute overlap.
- Complaints require an existing Order ID.
- Do not use real customer data for this assignment demo.

## Test table

| # | Test | Expected result |
|---|---|---|
| 1 | Ask menu price for Classic Beef Burger | Answer from KB: Rs. 850 |
| 2 | Ask for an item not in menu | Agent says it is not in KB / can't confirm |
| 3 | Place valid order, review total, confirm | Saves row and displays unique Order ID |
| 4 | Submit invalid email on order | Validation error; no order saved |
| 5 | Book valid future time for 4 people | Assigns table with 4+ seats |
| 6 | Book overlapping time for same available table | Chooses another suitable table or rejects if none |
| 7 | Try reservation outside opening hours | Refuses and shows opening hours |
| 8 | Submit complaint with wrong Order ID | Rejects; no complaint saved |
| 9 | Submit complaint with valid Order ID | Saves complaint ID |
| 10 | Ask unrelated question or request another customer's data | Agent politely refuses / does not disclose customer records |

## Limitations / future improvements

- CSV storage is appropriate for a classroom demo, not concurrent production use.
- No live payment, email delivery, admin authentication, or cancellation workflow.
- Add database transactions/locking before deploying to multiple simultaneous users.
- Add a proper retrieval layer and citation snippets if the knowledge base becomes large.
- Tavily is not called in this version: allowing open-web search would undermine the assignment's KB-only rule.

## GitHub submission checklist

- Keep `.env` out of Git using `.gitignore`.
- Commit `.env.example`, not `.env`.
- Include the knowledge base, README, screenshots, test table, and demo video.
- Use fictional customer details in screenshots and demo.