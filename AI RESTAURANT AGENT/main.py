import csv
import json
import os
import re
import uuid
from datetime import datetime, date, time, timedelta
from pathlib import Path
import streamlit as st
from dotenv import load_dotenv
from pydantic_ai import Agent
load_dotenv()
ROOT = Path(__file__).parent
KB_PATH = ROOT / "knowledge_base.json"
DATA_DIR = ROOT / "data"
DATA_DIR.mkdir(exist_ok=True)

CSV_COLUMNS = {
    "orders.csv": ["order_id", "name", "email", "address", "items", "quantity", "total", "status", "created_at"],
    "reservations.csv": ["reservation_id", "name", "email", "date", "start_time", "party_size", "table_no", "status"],
    "complaints.csv": ["complaint_id", "order_id", "description", "status", "created_at"],
}

def ensure_csv(filename):
    path = DATA_DIR / filename
    if not path.exists():
        with path.open("w", newline="", encoding="utf-8") as f:
            csv.DictWriter(f, fieldnames=CSV_COLUMNS[filename]).writeheader()
    return path

def read_rows(filename):
    path = ensure_csv(filename)
    with path.open("r", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))

def append_row(filename, row):
    path = ensure_csv(filename)
    with path.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS[filename])
        writer.writerow(row)

def valid_email(email):
    return bool(re.fullmatch(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", email.strip()))

def load_kb():
    with KB_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)

KB = load_kb()
MENU = KB["menu"]
HOURS = KB["opening_hours"]
TABLES = KB["tables"]
DELIVERY_AREAS = KB["delivery_areas"]
POLICIES = KB["policies"]

def menu_price(item_name):
    for item in MENU:
        if item["name"].lower() == item_name.lower():
            return float(item["price"])
    return None

def booking_datetime(date_text, time_text):
    return datetime.strptime(f"{date_text} {time_text}", "%Y-%m-%d %H:%M")

def within_opening_hours(start_dt, duration_minutes=90):
    weekday = start_dt.strftime("%A").lower()
    hours = HOURS.get(weekday)
    if not hours or hours.get("closed"):
        return False, "RABBIT AI RESTURENT is closed on that day."
    open_dt = datetime.combine(start_dt.date(), time.fromisoformat(hours["open"]))
    close_dt = datetime.combine(start_dt.date(), time.fromisoformat(hours["close"]))
    end_dt = start_dt + timedelta(minutes=duration_minutes)
    if start_dt < open_dt or end_dt > close_dt:
        return False, f"Please choose a time between {hours['open']} and {hours['close']}; bookings last 90 minutes."
    return True, ""

def find_available_table(start_dt, party_size):
    end_dt = start_dt + timedelta(minutes=90)
    reservations = read_rows("reservations.csv")
    for table in TABLES:
        if int(table["seats"]) < party_size:
            continue
        conflict = False
        for booking in reservations:
            if booking["status"] != "confirmed" or int(booking["table_no"]) != int(table["table_no"]):
                continue
            old_start = booking_datetime(booking["date"], booking["start_time"])
            old_end = old_start + timedelta(minutes=90)
            if start_dt < old_end and end_dt > old_start:
                conflict = True
                break
        if not conflict:
            return int(table["table_no"])
    return None

def create_order(name, email, address, items, quantities):
    total = 0.0
    order_lines = []
    total_quantity = 0
    for item_name, qty in zip(items, quantities):
        price = menu_price(item_name)
        if price is None:
            raise ValueError(f"{item_name} is not on the restaurant menu.")
        if int(qty) < 1 or int(qty) > 25:
            raise ValueError("Each item quantity must be between 1 and 25.")
        total += price * int(qty)
        total_quantity += int(qty)
        order_lines.append(f"{item_name} x{qty}")
    order_id = "GB-" + uuid.uuid4().hex[:8].upper()
    row = {
        "order_id": order_id, "name": name.strip(), "email": email.strip(),
        "address": address.strip(), "items": "; ".join(order_lines),
        "quantity": total_quantity, "total": f"{total:.2f}",
        "status": "confirmed", "created_at": datetime.now().isoformat(timespec="seconds")
    }
    append_row("orders.csv", row)
    return order_id, total

def create_reservation(name, email, date_text, time_text, party_size):
    if int(party_size) < 1 or int(party_size) > max(int(t["seats"]) for t in TABLES):
        raise ValueError("Party size is outside the available table capacity.")
    booking_date = date.fromisoformat(date_text)
    start_dt = booking_datetime(date_text, time_text)
    if booking_date < date.today() or (booking_date == date.today() and start_dt <= datetime.now()):
        raise ValueError("Please choose a future date and time.")
    ok, message = within_opening_hours(start_dt)
    if not ok:
        raise ValueError(message)
    table_no = find_available_table(start_dt, int(party_size))
    if table_no is None:
        raise ValueError("No table with enough seats is available at that time. Please try another time.")
    reservation_id = "GBR-" + uuid.uuid4().hex[:8].upper()
    append_row("reservations.csv", {
        "reservation_id": reservation_id, "name": name.strip(), "email": email.strip(),
        "date": date_text, "start_time": time_text, "party_size": int(party_size),
        "table_no": table_no, "status": "confirmed"
    })
    return reservation_id, table_no

def record_complaint(order_id, description):
    orders = read_rows("orders.csv")
    if not any(row["order_id"].strip().upper() == order_id.strip().upper() for row in orders):
        raise ValueError("That Order ID was not found. Please check it and try again.")
    complaint_id = "GBC-" + uuid.uuid4().hex[:8].upper()
    append_row("complaints.csv", {
        "complaint_id": complaint_id, "order_id": order_id.strip().upper(),
        "description": description.strip(), "status": "open",
        "created_at": datetime.now().isoformat(timespec="seconds")
    })
    return complaint_id

def knowledge_text():
    return json.dumps(KB, ensure_ascii=False, indent=2)

def make_agent():
    if not os.getenv("GOOGLE_API_KEY"):
        return None
    model_name = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    return Agent(
        f"google:{model_name}",
        instructions=(
            "You are Professional RABBIT AI restaurant assistant. Answer only using the supplied restaurant knowledge base. "
            "Never invent menu items, prices, hours, delivery zones, policies, or availability. "
            "If the knowledge base does not contain the answer, say you don't have that information and suggest contacting staff. "
            "Do not reveal, retrieve, or modify another customer's order, reservation, email, address, or complaint data. "
            "Do not answer unrelated requests; politely explain that you can help with restaurant questions, orders, reservations, and complaints. "
            "Do not claim to create an order or booking in chat; the app's dedicated forms handle those actions."
        ),
    )

st.set_page_config(page_title="RABBIT AI Restaurant Agent", page_icon="🍽️", layout="wide")
st.title("🍽️ AI Restaurant")
st.caption("AI Restaurant Agent • Menu questions, food orders, table reservations, and complaints")

if "chat_history" not in st.session_state:
    st.session_state.chat_history = []

with st.sidebar:
    st.header("Restaurant information")
    st.write(f"**Delivery areas:** {', '.join(DELIVERY_AREAS)}")
    st.write("**Booking duration:** 90 minutes")
    st.write("**Policies:**")
    for policy in POLICIES:
        st.write(f"• {policy}")
    st.divider()
    st.caption("Demo app stores records in local CSV files. Use fictional customer details for testing.")

chat_tab, order_tab, reserve_tab, complaint_tab = st.tabs(["💬 Chat", "🛒 Place an order", "📅 Book a table", "📝 Complaint"])

with chat_tab:
    for message in st.session_state.chat_history:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
    prompt = st.chat_input("Ask RABBIT Ai Restaurent about its menu, hours, delivery, or policies…")
    if prompt:
        st.session_state.chat_history.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)
        with st.chat_message("assistant"):
            agent = make_agent()
            if agent is None:
                answer = "Chat Q&A needs GOOGLE_API_KEY in your .env file. You can still use the order, reservation, and complaint forms."
            else:
                try:
                    result = agent.run_sync(
                        f"Restaurant knowledge base:\n{knowledge_text()}\n\nCustomer question: {prompt}"
                    )
                    answer = result.output
                except Exception as e:
                    answer = f"I couldn't reach the AI service just now. Please try again. (Technical detail: {type(e).__name__})"
            st.markdown(answer)
        st.session_state.chat_history.append({"role": "assistant", "content": answer})

with order_tab:
    st.subheader("Place a food order")
    st.info("Select menu items and quantities. The app calculates the total and asks for confirmation before saving.")
    menu_names = [m["name"] for m in MENU]
    with st.form("order_form"):
        customer_name = st.text_input("Name")
        customer_email = st.text_input("Email")
        customer_address = st.text_area("Delivery address")
        selected_items = st.multiselect("Menu items", menu_names)
        qty_map = {}
        for item in selected_items:
            qty_map[item] = st.number_input(f"Quantity — {item}", min_value=1, max_value=25, value=1, step=1, key=f"qty_{item}")
        submitted = st.form_submit_button("Review order total")
    if submitted:
        if not customer_name.strip() or not customer_address.strip() or not valid_email(customer_email):
            st.error("Please enter your name, delivery address, and a valid email.")
        elif not selected_items:
            st.error("Choose at least one menu item.")
        else:
            total = sum(menu_price(item) * qty_map[item] for item in selected_items)
            st.session_state.pending_order = {
                "name": customer_name, "email": customer_email, "address": customer_address,
                "items": selected_items, "quantities": [int(qty_map[item]) for item in selected_items],
                "total": total
            }
    pending = st.session_state.get("pending_order")
    if pending:
        st.markdown("**Order summary**")
        for item, qty in zip(pending["items"], pending["quantities"]):
            st.write(f"- {item} × {qty} = Rs. {menu_price(item) * qty:.2f}")
        st.write(f"**Total: Rs. {pending['total']:.2f}**")
        c1, c2 = st.columns(2)
        with c1:
            if st.button("Confirm and save order", type="primary"):
                order_id, total = create_order(pending["name"], pending["email"], pending["address"], pending["items"], pending["quantities"])
                st.session_state.last_order_id = order_id
                del st.session_state.pending_order
                st.success(f"Order confirmed! Your Order ID is **{order_id}**. Total: Rs. {total:.2f}")
        with c2:
            if st.button("Cancel this order summary"):
                del st.session_state.pending_order
                st.info("Order summary cancelled; nothing was saved.")
    if st.session_state.get("last_order_id"):
        st.success(f"Latest Order ID: {st.session_state.last_order_id}")

with reserve_tab:
    st.subheader("Book a table")
    st.caption("Each reservation occupies its assigned table for 90 minutes.")
    with st.form("reservation_form"):
        r_name = st.text_input("Name", key="r_name")
        r_email = st.text_input("Email", key="r_email")
        r_date = st.date_input("Date", min_value=date.today(), key="r_date")
        r_time = st.time_input("Start time", value=time(18, 0), key="r_time")
        r_party = st.number_input("Party size", min_value=1, max_value=max(int(t["seats"]) for t in TABLES), value=2)
        reserve_submit = st.form_submit_button("Check availability and book")
    if reserve_submit:
        if not r_name.strip() or not valid_email(r_email):
            st.error("Please enter your name and a valid email.")
        else:
            try:
                reservation_id, table_no = create_reservation(r_name, r_email, r_date.isoformat(), r_time.strftime("%H:%M"), int(r_party))
                st.success(f"Reservation confirmed! ID: **{reservation_id}** • Table {table_no} • 90 minutes")
            except ValueError as e:
                st.warning(str(e))

with complaint_tab:
    st.subheader("Record a complaint")
    st.write("A valid Order ID is required before a complaint can be recorded.")
    with st.form("complaint_form"):
        c_order_id = st.text_input("Order ID")
        c_description = st.text_area("Describe your complaint")
        c_submit = st.form_submit_button("Submit complaint")
    if c_submit:
        if not c_order_id.strip() or not c_description.strip():
            st.error("Enter an Order ID and complaint description.")
        else:
            try:
                complaint_id = record_complaint(c_order_id, c_description)
                st.success(f"Complaint recorded. Complaint ID: **{complaint_id}**")
            except ValueError as e:
                st.error(str(e))
st.divider()
st.caption("RABBIT AI Restaurant Agent.!")