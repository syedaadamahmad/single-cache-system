# # get_flights.py
# import os
# import re
# import time
# from functools import wraps
# from dotenv import load_dotenv
# from serpapi import GoogleSearch
# from langchain_core.tools import tool
# from utils.mongoDB import get_api_cache_result, save_api_cache_result

# load_dotenv()

# # ----------------- Constants -----------------
# AIRLINE_MAP = {
#     "air india": "AI",
#     "indigo": "6E",
#     "spicejet": "SG",
#     "goair": "G8",
#     "vistara": "UK",
#     "air asia": "I5",
#     "akasa": "QP",
#     "air india express": "IX",
#     "alliance air": "9I",
#     "star air": "S5",
#     "flybig": "S9",
#     "indiaone air": "I7",
#     "fly91": "IC",
# }

# ANY_TOKENS = {"any", "any airline", "no preference", "no airline", "all airlines"}

# # Explicitly enforce one-way (from .env)
# FLIGHT_TYPE = (os.getenv("FLIGHT_TYPE"))

# # ----------------- Helpers -----------------
# def normalize_price(value):
#     if not value:
#         return None
#     cleaned = re.sub(r"[^\d]", "", str(value))
#     return cleaned if cleaned.isdigit() else None


# def map_airlines(user_input):
#     if not user_input:
#         return None
#     raw = str(user_input).lower().strip()
#     if any(tok in raw for tok in ANY_TOKENS):
#         return None
#     airlines = [a.strip().lower() for a in raw.split(",") if a.strip()]
#     codes = []
#     for a in airlines:
#         if len(a) <= 3 and a.isalpha():
#             codes.append(a.upper())
#         elif a in AIRLINE_MAP:
#             codes.append(AIRLINE_MAP[a])
#         else:
#             for k, v in AIRLINE_MAP.items():
#                 if k.replace(" ", "") in a.replace(" ", ""):
#                     codes.append(v)
#                     break
#     return ",".join(set(codes)) if codes else None


# def is_flight_under_budget(flight, max_price):
#     if not max_price:
#         return True
#     cleaned_max_price = normalize_price(max_price)
#     if not cleaned_max_price:
#         return True

#     price_obj = flight.get("price", {})
#     price_amount = price_obj.get("amount") if isinstance(price_obj, dict) else flight.get("price_amount")

#     if price_amount:
#         try:
#             return int(str(price_amount).replace(",", "")) <= int(cleaned_max_price)
#         except Exception:
#             return True
#     return True


# def safe_get_token(flight):
#     """Extract booking token from flight entry."""
#     return flight.get("booking_token")


# # ----------------- Retry Logic -----------------
# def retry_with_backoff(max_retries=4, initial_delay=1, max_delay=8):
#     def decorator(func):
#         @wraps(func)
#         def wrapper(*args, **kwargs):
#             for attempt in range(max_retries):
#                 try:
#                     return func(*args, **kwargs)
#                 except Exception as e:
#                     if attempt == max_retries - 1:
#                         print(f"❌ Function {func.__name__} failed after {max_retries} attempts. Final error: {e}")
#                         raise e
#                     delay = min(initial_delay * (2 ** attempt), max_delay)
#                     print(f"⚠️ Retrying {func.__name__} in {delay:.2f}s (Attempt {attempt + 1}/{max_retries}) due to error: {e}")
#                     time.sleep(delay)
#         return wrapper
#     return decorator


# # ----------------- Core Fetch Logic -----------------
# @retry_with_backoff(max_retries=4, initial_delay=1, max_delay=8)
# def get_flights(departure_id, arrival_id, departure_date, max_price=None, include_airlines=None):
#     trip_type = FLIGHT_TYPE  # Always one-way (2)

#     normalized_airlines = map_airlines(include_airlines)
#     normalized_price = normalize_price(max_price)

#     request_key = {
#         "departure_id": departure_id,
#         "arrival_id": arrival_id,
#         "departure_date": departure_date,
#         "trip_type": trip_type,
#         "max_price": normalized_price,
#         "airlines": normalized_airlines,
#     }

#     cached_result = get_api_cache_result(request_key)
#     if cached_result is not None:
#         return cached_result

#     print("❌ [CACHE] Miss or Stale. Proceeding with external API call.")

#     params = {
#         "api_key": os.getenv("SERPAPI_API_KEY"),
#         "engine": os.getenv("SEARCH_ENGINE"),
#         "hl": os.getenv("LANGUAGE"),
#         "gl": os.getenv("COUNTRY"),
#         "currency": os.getenv("CURRENCY"),
#         "no_cache": True,
#         "departure_id": departure_id,
#         "arrival_id": arrival_id,
#         "outbound_date": departure_date,
#         "type": trip_type,  # enforce one-way
#         "show_hidden": "true",
#         "deep_search": "true",
#     }

#     mapped = map_airlines(include_airlines)
#     if mapped:
#         params["include_airlines"] = mapped

#     cleaned = normalize_price(max_price)
#     if cleaned:
#         params["max_price"] = cleaned

#     print("🔎 [DEBUG] Fetching outbound flights:", params)
#     search = GoogleSearch(params)
#     results = search.get_dict()

#     best = results.get("best_flights", [])
#     other = results.get("other_flights", [])
#     outbound_flights = best + other
#     print(f"🛫 [DEBUG] Outbound flights found: {len(outbound_flights)}")

#     final_result = outbound_flights

#     if final_result:
#         print("💾 [CACHE] Saving new result to MongoDB.")
#         save_api_cache_result(request_key, final_result)

#     return final_result


# @retry_with_backoff(max_retries=4, initial_delay=1, max_delay=8)
# def fetch_booking_options(booking_token, departure_date, departure_id, arrival_id):
#     try:
#         params = {
#             "api_key": os.getenv("SERPAPI_API_KEY"),
#             "engine": os.getenv("SEARCH_ENGINE"),
#             "hl": os.getenv("LANGUAGE"),
#             "gl": os.getenv("COUNTRY"),
#             "currency": os.getenv("CURRENCY"),
#             "type": FLIGHT_TYPE,  # enforce one-way
#             "no_cache": True,
#             "departure_id": departure_id,
#             "arrival_id": arrival_id,
#             "outbound_date": departure_date,
#             "booking_token": booking_token,
#             "show_hidden": "true",
#             "deep_search": "true",
#         }
#         return GoogleSearch(params).get_dict()
#     except Exception as e:
#         print(f"❌ Booking fetch failed: {e}")
#         return None


# def get_booking_options_with_cache(token, departure_date, departure_id, arrival_id):
#     booking_key = {"booking_token": token}
#     cached_booking_options = get_api_cache_result(booking_key)

#     if cached_booking_options:
#         return cached_booking_options

#     print(f"📦 [DEBUG] Fetching booking options for token: {token[:10]} (LIVE CALL)")
#     booking_data = fetch_booking_options(token, departure_date, departure_id, arrival_id)

#     if booking_data:
#         print(f"💾 [CACHE] Saving booking options for token: {token[:10]}")
#         save_api_cache_result(booking_key, booking_data)

#     return booking_data


# # ----------------- Aggregator Tool -----------------
# @tool("get_flight_with_aggregator", description="Fetch and enrich one-way flight data with booking options.")
# def get_flight_with_aggregator(
#     departure_id: str,
#     arrival_id: str,
#     departure_date: str,
#     include_airlines: str | None = None,
#     max_price: str | None = None,
# ):
#     print("🚀 [INFO] Running get_flight_with_aggregator")

#     all_flights = get_flights(departure_id, arrival_id, departure_date, max_price, include_airlines)
#     outbound_list = all_flights or []

#     filtered = [f for f in outbound_list if is_flight_under_budget(f, max_price)]
#     print(f"🔎 [DEBUG] Filtered {len(outbound_list)} → {len(filtered)} under budget")

#     enriched_flights = []
#     api_calls = 0

#     for flight in filtered:
#         token = safe_get_token(flight)
#         if not token:
#             continue

#         api_calls += 1
#         booking_data = get_booking_options_with_cache(token, departure_date, departure_id, arrival_id)

#         if not booking_data:
#             continue

#         selected = booking_data.get("selected_flights", [])
#         booking_opts = booking_data.get("booking_options", [])
#         flight_obj = []
#         if selected and isinstance(selected, list):
#             first = selected[0]
#             if isinstance(first, dict) and first.get("flights"):
#                 flight_obj = first["flights"]

#         enriched_flights.append({
#             "flight_data": flight_obj,
#             "booking_options": booking_opts,
#         })

#     print(f"✅ [INFO] Completed {api_calls} booking API checks/calls.")
#     return enriched_flights




import os
import re
import time
import asyncio
from functools import wraps
from dotenv import load_dotenv
from serpapi import GoogleSearch
from langchain_core.tools import tool
from utils.mongoDB import get_api_cache_result, save_api_cache_result, batch_save_cache_results

load_dotenv()

# ----------------- Constants -----------------
AIRLINE_MAP = {
    "air india": "AI",
    "indigo": "6E",
    "spicejet": "SG",
    "goair": "G8",
    "vistara": "UK",
    "air asia": "I5",
    "akasa": "QP",
    "air india express": "IX",
    "alliance air": "9I",
    "star air": "S5",
    "flybig": "S9",
    "indiaone air": "I7",
    "fly91": "IC",
}

ANY_TOKENS = {"any", "any airline", "no preference", "no airline", "all airlines"}
FLIGHT_TYPE = (os.getenv("FLIGHT_TYPE"))

# ----------------- Helpers -----------------
def normalize_price(value):
    if not value:
        return None
    cleaned = re.sub(r"[^\d]", "", str(value))
    return cleaned if cleaned.isdigit() else None


def map_airlines(user_input):
    if not user_input:
        return None
    raw = str(user_input).lower().strip()
    if any(tok in raw for tok in ANY_TOKENS):
        return None
    airlines = [a.strip().lower() for a in raw.split(",") if a.strip()]
    codes = []
    for a in airlines:
        if len(a) <= 3 and a.isalpha():
            codes.append(a.upper())
        elif a in AIRLINE_MAP:
            codes.append(AIRLINE_MAP[a])
        else:
            for k, v in AIRLINE_MAP.items():
                if k.replace(" ", "") in a.replace(" ", ""):
                    codes.append(v)
                    break
    return ",".join(set(codes)) if codes else None


def is_flight_under_budget(flight, max_price):
    if not max_price:
        return True
    cleaned_max_price = normalize_price(max_price)
    if not cleaned_max_price:
        return True

    price_obj = flight.get("price", {})
    price_amount = price_obj.get("amount") if isinstance(price_obj, dict) else flight.get("price_amount")

    if price_amount:
        try:
            return int(str(price_amount).replace(",", "")) <= int(cleaned_max_price)
        except Exception:
            return True
    return True


def safe_get_token(flight):
    """Extract booking token from flight entry."""
    return flight.get("booking_token")


# ----------------- Retry Logic -----------------
def retry_with_backoff(max_retries=4, initial_delay=1, max_delay=8):
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    if attempt == max_retries - 1:
                        print(f"❌ Function {func.__name__} failed after {max_retries} attempts. Final error: {e}")
                        raise e
                    delay = min(initial_delay * (2 ** attempt), max_delay)
                    print(f"⚠️ Retrying {func.__name__} in {delay:.2f}s (Attempt {attempt + 1}/{max_retries}) due to error: {e}")
                    time.sleep(delay)
        return wrapper
    return decorator


# ----------------- Core Fetch Logic -----------------
@retry_with_backoff(max_retries=4, initial_delay=1, max_delay=8)
def get_flights(departure_id, arrival_id, departure_date, max_price=None, include_airlines=None):
    """
    Fetch flights with intelligent caching.
    Returns tuple: (flights_data, is_from_cache)
    """
    trip_type = FLIGHT_TYPE

    normalized_airlines = map_airlines(include_airlines)
    normalized_price = normalize_price(max_price)

    request_key = {
        "departure_id": departure_id,
        "arrival_id": arrival_id,
        "departure_date": departure_date,
        "trip_type": trip_type,
        "max_price": normalized_price,
        "airlines": normalized_airlines,
    }

    # Check cache first
    cached_result = get_api_cache_result(request_key)
    if cached_result is not None:
        print("✅ [CACHE HIT] Using cached flight data")
        return cached_result, True  # Return data + cache hit flag

    print("❌ [CACHE MISS] Fetching fresh flight data from API")

    params = {
        "api_key": os.getenv("SERPAPI_API_KEY"),
        "engine": os.getenv("SEARCH_ENGINE"),
        "hl": os.getenv("LANGUAGE"),
        "gl": os.getenv("COUNTRY"),
        "currency": os.getenv("CURRENCY"),
        "no_cache": True,
        "departure_id": departure_id,
        "arrival_id": arrival_id,
        "outbound_date": departure_date,
        "type": trip_type,
        "show_hidden": "true",
        "deep_search": "true",
    }

    mapped = map_airlines(include_airlines)
    if mapped:
        params["include_airlines"] = mapped

    cleaned = normalize_price(max_price)
    if cleaned:
        params["max_price"] = cleaned

    print("🔎 [API CALL] Fetching flights:", params)
    search = GoogleSearch(params)
    results = search.get_dict()

    best = results.get("best_flights", [])
    other = results.get("other_flights", [])
    outbound_flights = best + other
    print(f"🛫 [API RESPONSE] Found {len(outbound_flights)} flights")

    # Save to cache
    if outbound_flights:
        save_api_cache_result(request_key, outbound_flights, verbose=False)

    return outbound_flights, False  # Return data + cache miss flag


# ----------------- Async Booking Fetch -----------------
async def fetch_booking_options_async(booking_token, departure_date, departure_id, arrival_id):
    """
    Async wrapper for fetching booking options.
    Runs the synchronous GoogleSearch in a thread pool to avoid blocking.
    """
    try:
        params = {
            "api_key": os.getenv("SERPAPI_API_KEY"),
            "engine": os.getenv("SEARCH_ENGINE"),
            "hl": os.getenv("LANGUAGE"),
            "gl": os.getenv("COUNTRY"),
            "currency": os.getenv("CURRENCY"),
            "type": FLIGHT_TYPE,
            "no_cache": True,
            "departure_id": departure_id,
            "arrival_id": arrival_id,
            "outbound_date": departure_date,
            "booking_token": booking_token,
            "show_hidden": "true",
            "deep_search": "true",
        }
        
        # Run in thread pool to avoid blocking the event loop
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            None, 
            lambda: GoogleSearch(params).get_dict()
        )
        return result
    except Exception as e:
        print(f"❌ Async booking fetch failed for token {booking_token[:10]}: {e}")
        return None


async def get_booking_from_cache_async(token):
    """
    Async cache lookup for booking options (used when flights were cached).
    """
    booking_key = {"booking_token": token}
    
    # Run cache lookup in thread pool to avoid blocking
    loop = asyncio.get_event_loop()
    cached_data = await loop.run_in_executor(
        None,
        lambda: get_api_cache_result(booking_key, verbose=False)
    )
    
    return cached_data


async def enrich_flights_with_cache_async(filtered_flights, departure_date, departure_id, arrival_id):
    """
    When flights ARE cached, check booking cache for each flight.
    This maintains the benefit of caching booking options from previous searches.
    """
    print(f"📋 [CACHE MODE] Checking booking cache for {len(filtered_flights)} flights...")
    
    tasks = []
    for flight in filtered_flights:
        token = safe_get_token(flight)
        if not token:
            continue
        
        # Check cache first
        task = get_booking_from_cache_async(token)
        tasks.append((flight, token, task))
    
    # Wait for all cache checks
    cache_results = await asyncio.gather(*[task for _, _, task in tasks], return_exceptions=True)
    
    # Separate cached vs non-cached bookings
    enriched_flights = []
    fetch_tasks = []
    cache_hits = 0
    cache_misses = 0
    
    for (flight, token, _), cached_data in zip(tasks, cache_results):
        if isinstance(cached_data, Exception) or cached_data is None:
            # Cache miss - need to fetch
            cache_misses += 1
            fetch_tasks.append((flight, token, departure_date, departure_id, arrival_id))
        else:
            # Cache hit
            cache_hits += 1
            selected = cached_data.get("selected_flights", [])
            booking_opts = cached_data.get("booking_options", [])
            flight_obj = []
            
            if selected and isinstance(selected, list):
                first = selected[0]
                if isinstance(first, dict) and first.get("flights"):
                    flight_obj = first["flights"]
            
            enriched_flights.append({
                "flight_data": flight_obj,
                "booking_options": booking_opts,
            })
    
    print(f"⏳ Booking cache: {cache_hits} hits, {cache_misses} misses")
    
    # Fetch missing bookings concurrently
    if fetch_tasks:
        print(f"🚀 [API CALLS] Fetching {len(fetch_tasks)} missing booking options...")
        fetch_results = await asyncio.gather(*[
            fetch_booking_options_async(token, dep_date, dep_id, arr_id)
            for _, token, dep_date, dep_id, arr_id in fetch_tasks
        ], return_exceptions=True)
        
        # Process fetched results and save to cache
        cache_batch = []
        for (flight, token, _, _, _), booking_data in zip(fetch_tasks, fetch_results):
            if isinstance(booking_data, Exception) or not booking_data:
                continue
            
            selected = booking_data.get("selected_flights", [])
            booking_opts = booking_data.get("booking_options", [])
            flight_obj = []
            
            if selected and isinstance(selected, list):
                first = selected[0]
                if isinstance(first, dict) and first.get("flights"):
                    flight_obj = first["flights"]
            
            enriched_flights.append({
                "flight_data": flight_obj,
                "booking_options": booking_opts,
            })
            
            # Prepare for batch cache save
            booking_key = {"booking_token": token}
            cache_batch.append((booking_key, booking_data))
        
        # Batch save all new booking data
        if cache_batch:
            batch_save_cache_results(cache_batch)
    
    return enriched_flights


async def enrich_flights_no_cache_async(filtered_flights, departure_date, departure_id, arrival_id):
    """
    When flights are NOT cached, skip booking cache checks entirely.
    Fetch all booking options directly and save them in a batch.
    """
    print(f"🚀 [NO-CACHE MODE] Fetching {len(filtered_flights)} booking options directly (skipping cache checks)...")
    
    tasks = []
    for flight in filtered_flights:
        token = safe_get_token(flight)
        if not token:
            continue
        
        # Directly fetch without cache check
        task = fetch_booking_options_async(token, departure_date, departure_id, arrival_id)
        tasks.append((flight, token, task))
    
    # Fetch all bookings concurrently
    results = await asyncio.gather(*[task for _, _, task in tasks], return_exceptions=True)
    
    enriched_flights = []
    cache_batch = []
    successful_fetches = 0
    
    for (flight, token, _), booking_data in zip(tasks, results):
        if isinstance(booking_data, Exception):
            print(f"❌ Task failed: {booking_data}")
            continue
        
        if not booking_data:
            continue
        
        successful_fetches += 1
        
        selected = booking_data.get("selected_flights", [])
        booking_opts = booking_data.get("booking_options", [])
        flight_obj = []
        
        if selected and isinstance(selected, list):
            first = selected[0]
            if isinstance(first, dict) and first.get("flights"):
                flight_obj = first["flights"]

        enriched_flights.append({
            "flight_data": flight_obj,
            "booking_options": booking_opts,
        })
        
        # Prepare for batch cache save
        booking_key = {"booking_token": token}
        cache_batch.append((booking_key, booking_data))
    
    print(f"✅ [API CALLS] Completed {successful_fetches} booking fetches")
    
    # Batch save all booking data to cache
    if cache_batch:
        batch_save_cache_results(cache_batch)
    
    return enriched_flights


# ----------------- Aggregator Tool -----------------
@tool("get_flight_with_aggregator", description="Fetch and enrich one-way flight data with booking options.")
def get_flight_with_aggregator(
    departure_id: str,
    arrival_id: str,
    departure_date: str,
    include_airlines: str | None = None,
    max_price: str | None = None,
):
    """
    Main entry point for flight search with intelligent cache-aware booking fetching.
    
    Strategy:
    - If flights are cached → check booking cache for each flight
    - If flights are NOT cached → skip booking cache, fetch all directly
    
    This eliminates wasteful cache checks when we know bookings won't be cached.
    """
    print("🚀 [FLIGHT SEARCH] Starting aggregator")

    # Get flights and check if they were cached
    all_flights, is_cached = get_flights(
        departure_id, arrival_id, departure_date, max_price, include_airlines
    )
    outbound_list = all_flights or []

    # Filter by budget
    filtered = [f for f in outbound_list if is_flight_under_budget(f, max_price)]
    print(f"🔎 [FILTER] {len(outbound_list)} flights → {len(filtered)} within budget")

    if not filtered:
        print("⚠️ No flights found within budget.")
        return []

    # Choose enrichment strategy based on cache status
    try:
        if is_cached:
            # Flights were cached → check booking cache
            enriched_flights = asyncio.run(
                enrich_flights_with_cache_async(filtered, departure_date, departure_id, arrival_id)
            )
        else:
            # Flights were NOT cached → skip booking cache entirely
            enriched_flights = asyncio.run(
                enrich_flights_no_cache_async(filtered, departure_date, departure_id, arrival_id)
            )
    except Exception as e:
        print(f"❌ Async enrichment failed: {e}")
        enriched_flights = []

    print(f"✅ [COMPLETE] Returning {len(enriched_flights)} enriched flights")
    return enriched_flights