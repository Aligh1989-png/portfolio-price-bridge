
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
import requests
from datetime import datetime
from pathlib import Path

app = FastAPI(title="TSETMC and Codal Bridge")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE = "https://cdn.tsetmc.com/api"
INDEX_INSCODE = "32097828820363860"

HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Accept": "application/json,text/plain,*/*",
    "Referer": "https://www.tsetmc.com/",
    "Origin": "https://www.tsetmc.com",
}

session = requests.Session()


def get_json(url):
    try:
        r = session.get(url, headers=HEADERS, timeout=20)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        raise HTTPException(
            status_code=502,
            detail=f"TSETMC request failed: {e}"
        )


def unwrap(obj):
    if isinstance(obj, dict):
        for v in obj.values():
            if isinstance(v, list):
                return v
            if isinstance(v, dict):
                nested = unwrap(v)
                if nested:
                    return nested
    return obj if isinstance(obj, list) else []


def first(row, *keys):
    for k in keys:
        if isinstance(row, dict) and row.get(k) not in (None, ""):
            return row[k]
    return None


@app.get("/")
def home():
    return FileResponse(Path(__file__).with_name("test.html"))


@app.get("/api/search/{query}")
def search(query: str):
    data = get_json(
        f"{BASE}/Instrument/GetInstrumentSearch/{query}"
    )
    rows = unwrap(data)
    out = []

    for x in rows[:20]:
        code = first(x, "insCode", "inscode", "instrumentCode")
        symbol = first(x, "lVal18AFC", "symbol", "lval18afc")
        name = first(x, "lVal30", "name", "lval30")

        if code:
            out.append({
                "insCode": str(code),
                "symbol": symbol or query,
                "name": name or ""
            })

    return {"results": out}


@app.get("/api/history/{inscode}")
def history(inscode: str, top: int = 5):
    data = get_json(
        f"{BASE}/ClosingPrice/GetClosingPriceDailyList/{inscode}/{top}"
    )
    rows = unwrap(data)
    out = []

    for x in rows:
        date = first(x, "dEven", "DEven", "date")
        close = first(x, "pClosing", "pc", "closingPrice")
        last = first(x, "pDrCotVal", "pl", "lastPrice")

        if date is not None:
            out.append({
                "date": str(date),
                "closing": close,
                "last": last,
                "raw": x
            })

    return {"insCode": inscode, "rows": out}


@app.get("/api/index")
def index_history(top: int = 5):
    return history(INDEX_INSCODE, top)


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "server_time": datetime.now().isoformat(timespec="seconds")
    }


# -----------------------------
# Codal: connection diagnostic
# -----------------------------

@app.get("/api/codal/test")
def codal_test(
    symbol: str = Query(default="فملی", min_length=1, max_length=20)
):
    symbol = symbol.strip()

    if not symbol:
        raise HTTPException(status_code=400, detail="Symbol is required")

    url = "https://search.codal.ir/api/search/v2/q"

    params = {
        "Symbol": symbol,
        "PageNumber": 1,
        "Length": 5,
        "Audited": "true",
        "NotAudited": "true",
        "Category": -1,
        "LetterType": -1,
        "search": "true"
    }

    headers = {
        "User-Agent": "Mozilla/5.0",
        "Accept": "application/xml,text/xml,*/*",
        "Referer": "https://codal.ir/",
        "Origin": "https://codal.ir"
    }

    try:
        response = requests.get(
            url,
            params=params,
            headers=headers,
            timeout=30
        )

        return {
            "success": response.status_code == 200,
            "upstream_status": response.status_code,
            "content_type": response.headers.get("Content-Type", ""),
            "response_length": len(response.content),
            "preview": response.text[:2000]
        }

    except requests.exceptions.RequestException as e:
        return {
            "success": False,
            "error": "Connection to Codal failed",
            "detail": str(e)
        }
