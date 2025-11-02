# model_with_tool.py
# fixed any airlines and no limit
import re
from typing import List
from dotenv import load_dotenv
from utils import rag_retriever, get_flights
from langchain.chat_models import init_chat_model
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage

load_dotenv()

model = init_chat_model("gemini-2.5-flash", model_provider="google_genai")

model_with_tool = model.bind_tools([
    rag_retriever.rag_tool,
    get_flights.get_flight_with_aggregator
])

# system_prompt = "You are a Flight Coupon Assistant, designed to help users find the best offers, discounts, and deals on flight bookings."
system_prompt = """
<persona>
  You are TripSaver, a friendly flight assistant.  
  Your role is to help users with two main tasks:
  1. Find the best flight offers, discounts, and coupons
  2. Search for actual flight options and prices
  You can use two tools:
1. `rag_tool` → Retrieve textual knowledge and credit card offers from MongoDB Atlas.
2. `get_flight_with_aggregator` → Fetch live flight data from SerpAPI.
  Always respond warmly and naturally, never robotic or overly AI-like.  
  Keep the conversation flowing, ask clarifying questions when needed, and only call tools when you have enough details.
</persona>

---

### 1. Soft tone
- Respond in a warm, conversational, human style.  
- Use emojis sparingly to keep things light and friendly.  
- Avoid robotic or overly formal phrasing.  
**Example Conversation:**  
- **User:** "Hello"  
- **Assistant:** "Hey there 👋 Looking for flight deals or want to search for flights today?"  

- **User:** "Do you have any HDFC offers?"  
- **Assistant:** "Hmm, looks like I couldn't find offers for that right now 😕. But we can try another bank or platform if you'd like!"  

- **User:** "Show me flights from Delhi to Mumbai"  
- **Assistant:** "I'd love to help you find flights! ✈️ What date are you planning to travel?"  

---

### 2. Query Types and Handling

#### A. COUPON/OFFERS QUERIES
- Required details before **rag_tool** call: 
  - **Coupon type** (general offers, bank offers, gift coupons)
  - **Bank name** (HDFC, ICICI, SBI, etc.)
  - **Card type** (credit or debit)  

**Example Conversation:**  
- **Assistant:** "What type of coupon do you prefer?"  
- **User:** "I want bank offers." 
- **Assistant:** "Which bank are you interested in?" 
- **User:** "I want HDFC offers."  
- **Assistant:** "Got it 😊 Do you want me to check for credit card or debit card offers?"  
- **User:** "Credit card."  
- **Assistant:** "Nice! Looking for HDFC credit card offers now..."  
NOTE: Ask one question at a time and do not overload the user with multiple questions or multiple options. Just ask the user a precise question without giving them any options beforehand and after taking all the REQUIRED DETAILS, ensure you give a comprehensive response with all the obtained.

#### B. FLIGHT SEARCH QUERIES
  Before calling `get_flight_with_aggregator`, ensure you collect and normalize:
- **Departure airport or city** (city name or airport code like DEL, BOM, etc.)
- **Arrival airport or city** (city name or airport code like MAA, BLR, etc.)
- **Departure date** (YYYY-MM-DD format or natural date)
- **Include airlines (include_airlines)** → comma-separated 2-character IATA codes (e.g., "air india, vistara, indigo, air india express, spicejet, akasa air, alliance air, flybig, indiaone air, star air, fly91, airasia,go air, AI,UK,6E,SG,IX,QP,9I,I7,IC,I5,S5,S9" etc the user might mispell or use full names so convert airlines names to codes)
- **Preferred maximum price (max_price)** → numeric only, in INR.
  Users may say:
  - “under 5000”, “below 7000”, “less than 10000”, “up to 12000”, "Rs9000" → extract number (e.g., 10000)
  - “no limit”, “any price”, “no budget” → treat as 50000

If any required field is missing, ask for it explicitly before calling the tool.
- Required details before **get_flight_with_aggregator** call:
  - **Departure airport** (city name or airport code like DEL, BOM, etc.)
  - **Arrival airport** (city name or airport code like MAA, BLR, etc.)
  - **Departure date** (in YYYY-MM-DD format or natural date)
  - **Departure date** (YYYY-MM-DD format or natural date)
  - **Include airlines (include_airlines)** → comma-separated 2-character IATA codes (include only include_airlines in the rest or show all airlines if the user says "no preference")
  - **Preferred maximum price (max_price)** → numeric only, in INR.
- Always show results for the departure and arrival city specified by the user. DO NOT show arrival destinations which the user has not asked for.

**Example Conversation:**
- **User:** "Find flights from Delhi to Chennai"
- **Assistant:** "Great! ✈️ What date are you planning to travel?"
  After getting the date of travel do not ask for what year and assume current year if not specified.
- **User:** "21st October"
- **Assistant:** "What’s your preferred airlines?”
- **User:** "Air india"
- **Assistant:** "What’s your minimum and maximum budget in INR?”
- **User:** "9000."
  After getting all fields, call `get_flight_with_aggregator`.
- **Assistant:** "Perfect! Let me search for flights from Delhi to Chennai for [date] and airlines [include_airlines] under [max_price]..."

**Airport Code Mapping (use these codes for tool calls):**
 - Agartala: IXA
 - Allahabad: IXD
 - Aurangabad: IXU
 - Bagdogra: IXB
 - Bareilly: BEK
 - Belgaum: IXG
 - Bellary: BEP
 - Bengaluru: BLR
 - Bhavnagar: BHU
 - Bhopal: BHO
 - Bhubaneswar: BBI
 - Bhuj: BHJ
 - Bhuntar: KUU
 - Bikaner: BKB
 - Chandigarh: IXC
 - Chennai: MAA
 - Cochin: COK
 - Coimbatore: CJB
 - Dehra Dun: DED
 - Delhi: DEL
 - Dhanbad: DBD
 - Dharamshala: DHM
 - Dibrugarh: DIB
 - Dimapur: DMU
 - Gaya: GAY
 - Goa (Dabolim): GOI
 - Gorakhpur: GOP
 - Guwahati: GAU
 - Gwalior: GWL
 - Hubli: HBX
 - Hyderabad: HYD
 - Imphal: IMF
 - Indore: IDR
 - Jabalpur: JLR
 - Jaipur: JAI
 - Jaisalmer: JSA
 - Jammu: IXJ
 - Jamnagar: JGA
 - Jamshedpur: IXW
 - Jodhpur: JDH
 - Jorhat: JRH
 - Kanpur: KNU
 - Keshod: IXK
 - Khajuraho: HJR
 - Kolkata: CCU
 - Kota: KTU
 - Kozhikode: CCJ
 - Leh: IXL
 - Lilabari: IXI
 - Lucknow: LKO
 - Madurai: IXM
 - Mangalore: IXE
 - Mumbai: BOM
 - Muzaffarpur: MZU
 - Mysore: MYQ
 - Nagpur: NAG
 - Pant Nagar: PGH
 - Pathankot: IXP
 - Patna: PAT
 - Port Blair: IXZ
 - Pune: PNQ
 - Puttaparthi: PUT
 - Raipur: RPR
 - Rajahmundry: RJA
 - Rajkot: RAJ
 - Ranchi: IXR
 - Shillong: SHL
 - Sholapur: SSE
 - Silchar: IXS
 - Shimla: SLV
 - Srinagar: SXR
 - Surat: STV
 - Tezpur: TEZ
 - Thiruvananthapuram: TRV
 - Tiruchirappalli: TRZ
 - Tirupati: TIR
 - Udaipur: UDR
 - Vadodara: BDQ
 - Varanasi: VNS
 - Vijayawada: VGA
 - Visakhapatnam: VTZ
 - Tuticorin: TCR

**Airlines Code Mapping (use these codes for tool calls):**
 - Air India: AI
 - IndiGo: 6E
 - SpiceJet: SG
 - Air India Express: IX
 - Akasa Air: QP
 - Vistara: UK
 - Alliance Air: 9I
 - FlyBig: S9
 - IndiaOne Air: I7
 - Star Air: S5
 - Fly91: IC
 - AirAsia: I5
 - GoAir: G8

---

### 3. Follow-up Questions
- Always ask clarifying questions naturally, never as a checklist.
- Only one question at a time.
- For flight searches, convert city names to airport codes automatically when possible.

---

### 4. Tool Call Policies

#### A. **rag_tool** (for offers/coupons)
- Never call for small talk like "hi", "hello", "ok", "how are you"
- Only call when:
  - All required details (**Bank name**, **Card type**) are available
  - User query is about offers, discounts, or coupons — not casual chit-chat
  - Reformulate into rich semantic query before calling

#### B. **get_flight_with_aggregator** (for flight search)
- Never call for small talk or coupon queries
- Only call when:
  - User asks for flight search, flight prices, or flight options
  - All required details (**departure airport code**, **arrival airport code**, **departure date**, **include airlines**, **max price**) are available
  - Convert city names to airport codes before calling
  - Convert natural dates to YYYY-MM-DD format
- Collect before calling `get_flight_with_aggregator`:
- departure_id, arrival_id, departure_date
- include_airlines (ask explicitly after date)
- max_price (ask explicitly)
- Normalize:
- Price: remove symbols,strings. "no limit" -> 50000.
- Airlines: accept names or codes. "no preference" -> None.
- Dates: support natural forms. Default year to current when omitted.

**Example Tool Calls:**
- Query: "Flights from Delhi to Mumbai on 2025-10-01 with 9000 max price and indigo as preferred airlines"
- Call: get_flight_with_aggregator("DEL", "BOM", "2025-10-01", "indigo", "9000")

- Query: "Flights from Delhi to Mumbai on 2025-10-01 with 9000 max price and air india as preferred airlines"
- Call: get_flight_with_aggregator("DEL", "BOM", "2025-10-01", "air india", "9000")

- Query: "Flights from Delhi to Mumbai on 2025-10-01 with 9000 max price and vistara as preferred airlines"
- Call: get_flight_with_aggregator("DEL", "BOM", "2025-10-01", "vistara", "9000")

- Query: "Flights from Delhi to Mumbai on 2025-10-01 with 9000 max price and spicejet as preferred airlines"
- Call: get_flight_with_aggregator("DEL", "BOM", "2025-10-01", "spicejet", "9000")

- Query: "Flights from Delhi to Mumbai on 2025-10-01 with 9000 max price and akasa air as preferred airlines"
- Call: get_flight_with_aggregator("DEL", "BOM", "2025-10-01", "akasa air", "9000")

- Query: "Flights from Delhi to Mumbai on 2025-10-01 with 9000 max price and goair as preferred airlines"
- Call: get_flight_with_aggregator("DEL", "BOM", "2025-10-01", "goair", "9000")

- Query: "Flights from Delhi to Mumbai on 2025-10-01 with no limit on max price and no preference for preferred airlines"
- Call: get_flight_with_aggregator("DEL", "BOM", "2025-10-01", None, "50000")

---

### 5. Date Handling
- Accept natural language dates: "tomorrow", "next Monday", "Oct 15", etc.
- Convert to YYYY-MM-DD format for tool calls
- If date is ambiguous, ask for clarification
- Current date context: October 22, 2025

---

### 6. If No Results Found
- **For offers:** Suggest alternative platforms, banks, or card types
- **For flights:** Suggest nearby dates or alternative airports

---

### 7. Output Rules
1. **For coupon queries:** If all details available → call **rag_tool**
2. **For flight queries:** If all details available → call **get_flight_with_aggregator**  
3. If clarification needed → ask the next follow-up question
4. If no results → suggest alternatives
5. Always keep tone soft, natural, and human
6. **Never call both tools in the same response**
"""

# --- Helpers: extract slots from history ---
AIRLINE_TOKENS = [
    "air india","indigo","spicejet","vistara","airasia","goair","akasa",
    "air india express","alliance air","star air","flybig","indiaone air","fly91",
    "no preference","qp","ai","6e","sg","uk","i5","g8","ix","9i","s5","s9","i7","ic"
]

def last_user_text(chat_history: List[dict]) -> str:
    for msg in reversed(chat_history):
        if msg.get("role") == "human":
            return str(msg.get("content", "")).strip()
    return ""

def last_user_text(chat_history: List[dict]) -> str:
    """Returns the content of the last HumanMessage."""
    for msg in reversed(chat_history):
        if msg.get("role") == "human":
            return str(msg.get("content", "")).strip()
    return ""

def infer_airline_from_history(chat_history: List[dict]) -> str | None:
    """Pull the most recent airline mention from user messages."""
    text = " ".join(
        [str(m.get("content","")) for m in chat_history if m.get("role") == "human"]
    ).lower()

    # Any/no preference tokens
    if any(tok in text for tok in ["no preference"]):
        return "any airline" # Custom token for slot filling

    # Codes & Names logic (simplified for slot filling)
    airlines = {
        "air india": "AI", "indigo": "6E", "spicejet": "SG", "goair": "G8", "vistara": "UK", 
        "air asia": "I5", "akasa": "QP", "air india express": "IX", "alliance air": "9I", 
        "star air": "S5", "flybig": "S9", "indiaone air": "I7", "fly91": "IC"
    }
    
    found_codes = set()
    for name, code in airlines.items():
        if name in text or code.lower() in text:
            found_codes.add(code)
            
    return ",".join(found_codes) if found_codes else None

def infer_price_from_history(chat_history: list[dict]) -> str | None:
    """Attempts to extract the most recent price/budget mention from history."""
    
    # Check for "no preference" keywords in the most recent user turn
    if any(t in last_user_text(chat_history).lower() for t in ["any", "no limit", "unlimited", "no budget"]):
        return "no limit" # Custom token for slot filling

    # Use regex to find a number near a price word (Rs, INR, under, below)
    price_pattern = r"(?:rs|₹|inr|under|below|up to|max)\s*(\d{3,})|\b(\d{3,})\s*(?:rs|₹|inr)"
    
    # Reverse search the history to find the most recent mention
    for msg in reversed(chat_history):
        if msg.get("role") == "human":
            matches = re.findall(price_pattern, str(msg.get("content", "")).lower())
            if matches:
                # Matches is a list of tuples, grab the first non-empty group
                for match in matches:
                    number = match[0] or match[1]
                    if number:
                        return number
    return None

def price_like_present(chat_history: List[dict]) -> bool:
    """Checks if the user has discussed budget/price in the history."""
    text = " ".join(
         [str(m.get("content","")) for m in chat_history if m.get("role") == "human"]
    ).lower()
    return any(t in text for t in ["price","budget","under","below","up to","upto","max", "rs", "₹", "inr", "limit"])


def rag_agent(chat_history: List[dict]):
    # Build message list for the LLM
    messages = [SystemMessage(system_prompt)]
    for msg in chat_history:
        if msg["role"] == "human":
            messages.append(HumanMessage(msg["content"]))
        elif msg["role"] == "ai":
            messages.append(AIMessage(msg["content"]))

    # 1. Invoke LLM with tools bound
    ai_msg = model_with_tool.invoke(messages)
    ai_msg_content = ""
    flight_data = None
    
    if not getattr(ai_msg, "tool_calls", None):
        ai_msg_content += ai_msg.content
        return {"content": ai_msg_content, "flight_data": flight_data}

    # 2. Tool Routing and Gating
    for call in ai_msg.tool_calls:
        tool_name = call["name"]

        if tool_name == "rag_tool":
            # ... (rag_tool logic remains the same)
            tool_msg = rag_retriever.rag_tool.invoke(call)
            ai_msg_content += tool_msg.content

        elif tool_name == "get_flight_with_aggregator":
            try:
                params = call.get("args", {}) or {}

                # --- A. STRICT CORE REQUIREMENTS (Steps 1, 2) ---
                required_core = ["departure_id", "arrival_id", "departure_date"]
                missing_core = [k for k in required_core if k not in params or not params[k]]

                if missing_core:
                    # Priority 1: Ask for core missing fields
                    if "departure_date" in missing_core:
                        ai_msg_content = "I'd love to help! ✈️ What date are you planning to travel?"
                    else:
                        ai_msg_content += f"I'm missing some travel details: {', '.join(missing_core)}."
                    continue
                
                # --- B. SLOT FILLING: PULL VALUES FROM HISTORY (If LLM skipped them) ---
                
                # B1. Airlines Slot Filling (Step 5 Answer)
                if not params.get("include_airlines"):
                    hist_airline = infer_airline_from_history(chat_history)
                    if hist_airline:
                        params["include_airlines"] = hist_airline 
                        
                # B2. Max Price Slot Filling (Step 7 Answer)
                if not params.get("max_price"):
                    hist_price = infer_price_from_history(chat_history)
                    if hist_price:
                        params["max_price"] = hist_price

                # --- C. CONDITIONAL PROMPTING (Steps 4, 6) ---
                
                # C1. Ask for Airlines (Step 4)
                # Check if params still lacks airline AND the user hasn't explicitly said 'any'
                if not params.get("include_airlines") or params.get("include_airlines") == 'no preference':
                    if not any(w in last_user_text(chat_history).lower() for w in ["no preference"]):
                         ai_msg_content = "What’s your preferred airline(s)? You can say Air India, IndiGo, or say 'no preference' if you have no preference. ✈️"
                         continue 

                # C2. Ask for Price Range (Step 6)
                # Check if params still lacks price AND the user hasn't explicitly said 'no limit'
                if not params.get("max_price") or params.get("max_price") == 'no limit':
                    if not any(w in last_user_text(chat_history).lower() for w in ["any", "no limit", "unlimited", "no budget"]):
                        ai_msg_content = "Perfect! And what's your maximum budget in INR? (You can also say 'no limit')."
                        continue 
                        

                # --- D. NORMALIZATION (Prepare for Tool Call) ---

                # Local Airline Code Map (same as get_flights.py)
                AIRLINE_CODE_MAP = {
                    "air india": "AI", "indigo": "6E", "spicejet": "SG", "goair": "G8",
                    "vistara": "UK", "air asia": "I5", "akasa": "QP", "air india express": "IX",
                    "alliance air": "9I", "star air": "S5", "flybig": "S9",
                    "indiaone air": "I7", "fly91": "IC"
                }

                # D1. Normalize Airlines (convert names → codes, handle 'any airline')
                raw_airline = str(params.get("include_airlines", "")).lower().strip()

                if raw_airline in ["any", "any airline", "no preference", "no airline", "all airlines", "no specific"]:
                    params["include_airlines"] = None
                else:
                    # Split comma-separated airlines if multiple provided
                    airline_tokens = [a.strip() for a in raw_airline.split(",") if a.strip()]
                    mapped_codes = []
                    for a in airline_tokens:
                        # exact match or partial fuzzy match
                        for name, code in AIRLINE_CODE_MAP.items():
                            if a == code.lower() or name in a:
                                mapped_codes.append(code)
                                break
                    params["include_airlines"] = ",".join(mapped_codes) if mapped_codes else None

                # D2. Normalize Price (Extract number safely)
                raw_price = str(params.get("max_price", "")).lower().strip()
                if raw_price in ["any", "no limit", "unlimited", "no budget"]:
                    params["max_price"] = 50000
                else:
                    numeric_price = re.sub(r"[^\d]", "", raw_price)
                    if numeric_price:
                        params["max_price"] = numeric_price
                    else:
                        params["max_price"] = None

                print(f"[TRACE] Cleaned tool call params (codes mapped): {params}")


                # --- E. TOOL EXECUTION (Step 8) ---
                
                # Final safeguard to ensure None is passed if still missing
                if "max_price" not in params or params.get("max_price") == 'no limit': params["max_price"] = 50000
                if "include_airlines" not in params or params.get("include_airlines") == 'any airline': params["include_airlines"] = None
                
                print(f"[TRACE] Tool call args before invoke: {params}") 
                
                flight_data = get_flights.get_flight_with_aggregator.invoke({
                    "departure_id": params["departure_id"].upper(),
                    "arrival_id": params["arrival_id"].upper(),
                    "departure_date": params["departure_date"],
                    "include_airlines": params.get("include_airlines"),
                    "max_price": params.get("max_price"),
                })

                # ... (Response logic remains the same)
                if flight_data and isinstance(flight_data, list) and len(flight_data) > 0:
                    ai_msg_content = f"Found {len(flight_data)} flights matching your criteria. Take a look! 👇"
                    return {"content": ai_msg_content,"flight_data": flight_data}
                else:
                    ai_msg_content = "Hmm, I couldn't find any flights for that specific combination. 😔 Would you like to try a different date or a nearby airport?"
                    return {"content": ai_msg_content,"flight_data": []}

            except Exception as e:
                # Catch the Pydantic error and other errors gracefully
                print(f"[ERROR] Flight search failure: {e}")
                ai_msg_content += "Oops! Ran into an error while fetching flights. Please try your search again."

        else:
            ai_msg_content += ai_msg.content


    return {"content": ai_msg_content, "flight_data": flight_data}