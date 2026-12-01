
# backend/.env

MONGO_URL="mongodb://localhost:27017"
DB_NAME="stayora"
CORS_ORIGINS="*"

# backend/lib/db.py

"""Shared Mongo handle — import `client`/`db` from here."""
import logging
import os
from pathlib import Path

try:
    from dotenv import load_dotenv  # type: ignore[import-not-found]
except ImportError:
    def load_dotenv(env_path: Path) -> bool:
        """Load simple KEY=VALUE entries when python-dotenv is unavailable."""
        try:
            for raw_line in env_path.read_text(encoding="utf-8").splitlines():
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))
            return True
        except OSError:
            return False

from motor.motor_asyncio import AsyncIOMotorClient  # type: ignore[import-not-found]
from pymongo import ASCENDING, IndexModel  # type: ignore[import-not-found]

load_dotenv(Path(__file__).parent.parent / ".env")

client = AsyncIOMotorClient(os.environ["MONGO_URL"])
db = client[os.environ["DB_NAME"]]
logger = logging.getLogger(__name__)

INDEXES: dict[str, list[IndexModel]] = {
    "bookings": [
        IndexModel([("id", ASCENDING)], name="id", unique=True),
        IndexModel([("reference", ASCENDING)], name="reference", unique=True),
    ],
}


async def ensure_indexes() -> None:
    for collection, models in INDEXES.items():
        for model in models:
            try:
                await db[collection].create_indexes([model])
            except Exception as exc:
                logger.error("ensure_indexes(%s.%s): %s", collection, model.document["name"], exc)

# backend/lib/dates.py

import os
from datetime import datetime
from zoneinfo import ZoneInfo


def today_iso(tz: str | None = None) -> str:
    """Today's date as YYYY-MM-DD in `tz` (default: APP_TZ env, else UTC)."""
    zone = tz or os.environ.get("APP_TZ", "UTC")
    return datetime.now(ZoneInfo(zone)).strftime("%Y-%m-%d")

# backend/models/stay.py

"""Stayora models — hotels (catalogue, read-only) and bookings (Mongo)."""
import uuid
from datetime import date, datetime, timezone
from typing import List

from pydantic import BaseModel, Field, EmailStr  # type: ignore[import-not-found]


class Amenity(BaseModel):
    key: str  # frontend maps key -> icon
    label: str


class Photo(BaseModel):
    url: str
    caption: str


class Room(BaseModel):
    id: str
    name: str
    size_sqm: int
    view: str
    beds: str
    max_guests: int
    price_per_night: int
    inclusions: List[str]


class Review(BaseModel):
    id: str
    author: str
    initials: str
    stayed: str
    trip_type: str
    rating: float
    title: str
    comment: str


class CategoryScore(BaseModel):
    label: str
    score: float


class HotelSummary(BaseModel):
    id: str
    name: str
    neighbourhood: str
    tagline: str
    rating: float
    review_count: int
    price_per_night: int
    badge: str
    cover_image: str
    amenities: List[Amenity]


class HotelDetail(HotelSummary):
    description: str
    highlights: List[str]
    address: str
    check_in_time: str
    check_out_time: str
    photos: List[Photo]
    all_amenities: List[Amenity]
    rooms: List[Room]
    category_scores: List[CategoryScore]
    reviews: List[Review]


class SearchDefaults(BaseModel):
    today: date
    check_in: date
    check_out: date
    guests: int


class BookingCreate(BaseModel):
    hotel_id: str
    room_id: str
    check_in: date
    check_out: date
    guests: int = Field(ge=1, le=6)
    guest_name: str = Field(min_length=2, max_length=80)
    email: EmailStr


class Booking(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    reference: str
    hotel_id: str
    hotel_name: str
    room_id: str
    room_name: str
    check_in: date
    check_out: date
    nights: int
    guests: int
    guest_name: str
    email: str
    subtotal: int
    taxes: int
    total: int
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

# backend/lib/hotels_data.py

"""Static Stayora catalogue — the three Pune hotels."""
from models.stay import HotelDetail, HotelSummary # type: ignore[import-not-found]


def img(photo_id: str, w: int = 1600) -> str:
    return f"https://images.unsplash.com/photo-{photo_id}?auto=format&fit=crop&w={w}&q=80"


A = {
    "breakfast": "Breakfast", "pool": "Pool", "wifi": "Free WiFi", "gym": "Gym",
    "restaurant": "Restaurant", "parking": "Parking", "spa": "Spa", "room_service": "Room service",
    "bar": "Bar & lounge", "ac": "Air conditioning", "airport": "Airport transfer",
    "concierge": "24h concierge", "laundry": "Laundry", "workspace": "Work desk",
    "garden": "Garden", "kids": "Family friendly",
}


def amen(*keys: str) -> list[dict]:
    return [{"key": k, "label": A[k]} for k in keys]


HOTELS: list[dict] = [
    {
        "id": "westin-koregaon-park",
        "name": "The Westin Pune Koregaon Park",
        "neighbourhood": "Koregaon Park",
        "tagline": "A calm, design-forward stay beside Pune's liveliest cafés and galleries.",
        "rating": 4.8,
        "review_count": 328,
        "price_per_night": 7200,
        "badge": "Guest favourite",
        "cover_image": img("1549294413-26f195200c16", 900),
        "amenities": amen("breakfast", "pool", "wifi", "gym"),
        "description": (
            "Set along the Mula-Mutha river, The Westin is a quiet, light-filled retreat a short walk from "
            "Koregaon Park's lanes of cafés, galleries and bakeries. Rooms lean into soft linens and the "
            "signature Heavenly Bed, the rooftop pool looks out over the treeline, and the spa is built "
            "around slow, restorative rituals — ideal for a reset weekend or a focused work trip."
        ),
        "highlights": [
            "Rooftop infinity pool with river views",
            "Heavenly Spa with Ayurvedic rituals",
            "5 min walk to North Main Road cafés",
        ],
        "address": "36/3-B Koregaon Park Annexe, Mundhwa Road, Pune 411036",
        "check_in_time": "14:00",
        "check_out_time": "12:00",
        "photos": [
            {"url": img("1549294413-26f195200c16"), "caption": "Exterior at dusk"},
            {"url": img("1629140727571-9b5c6f6267b4"), "caption": "Deluxe king room"},
            {"url": img("1534612899740-55c821a90129"), "caption": "Infinity pool"},
            {"url": img("1573668200361-62e141908294"), "caption": "All-day dining"},
            {"url": img("1631049307264-da0ec9d70304"), "caption": "Executive suite"},
            {"url": img("1590675560125-0d832b9d719e"), "caption": "Work corner"},
        ],
        "all_amenities": amen("breakfast", "pool", "wifi", "gym", "spa", "restaurant", "bar", "room_service", "parking", "workspace"),
        "rooms": [
            {"id": "deluxe-king", "name": "Deluxe King Room", "size_sqm": 38, "view": "City view", "beds": "1 King bed", "max_guests": 2, "price_per_night": 7200, "inclusions": ["Breakfast for 2", "Free cancellation till 24h"]},
            {"id": "river-premium", "name": "Premium River Room", "size_sqm": 44, "view": "River view", "beds": "1 King or 2 Twin", "max_guests": 3, "price_per_night": 8900, "inclusions": ["Breakfast for 2", "Late checkout 2 pm", "Free cancellation till 24h"]},
            {"id": "westin-suite", "name": "Westin Executive Suite", "size_sqm": 72, "view": "Panoramic river view", "beds": "1 King bed + lounge", "max_guests": 4, "price_per_night": 14500, "inclusions": ["Club lounge access", "Airport transfer", "Spa credit ₹2,000"]},
        ],
        "category_scores": [
            {"label": "Cleanliness", "score": 4.9}, {"label": "Location", "score": 4.9},
            {"label": "Service", "score": 4.8}, {"label": "Amenities", "score": 4.7}, {"label": "Value", "score": 4.6},
        ],
        "reviews": [
            {"id": "w1", "author": "Ananya Sharma", "initials": "AS", "stayed": "Stayed Feb 2026", "trip_type": "Couple", "rating": 5, "title": "Calm in the middle of KP", "comment": "Check-in took two minutes and the river-view room was spotless. Breakfast had proper poha and misal alongside the continental spread — we went back twice."},
            {"id": "w2", "author": "Rohan Deshmukh", "initials": "RD", "stayed": "Stayed Jan 2026", "trip_type": "Business", "rating": 4.8, "title": "My default for Pune work trips", "comment": "Fast WiFi, a genuinely quiet room and a desk you can actually work at. The gym is open 24 hours, which helped with early calls."},
            {"id": "w3", "author": "Priya & Vikram K.", "initials": "PV", "stayed": "Stayed Dec 2025", "trip_type": "Anniversary", "rating": 4.9, "title": "They made our anniversary special", "comment": "A handwritten note, a small cake and a room upgrade without us asking. Sunset at the rooftop pool was the highlight."},
            {"id": "w4", "author": "Sameer Joshi", "initials": "SJ", "stayed": "Stayed Nov 2025", "trip_type": "Family", "rating": 4.6, "title": "Great base for exploring", "comment": "Walking distance to everything in Koregaon Park. Valet was a little slow on a Saturday night but the staff were very apologetic."},
        ],
    },
    {
        "id": "blue-diamond-ihcl",
        "name": "Blue Diamond - IHCL SeleQtions",
        "neighbourhood": "Koregaon Park",
        "tagline": "An easygoing classic with warm service, generous rooms, and a garden-side pool.",
        "rating": 4.6,
        "review_count": 214,
        "price_per_night": 5800,
        "badge": "Great value",
        "cover_image": img("1716667282993-cd8f2bffb91f", 900),
        "amenities": amen("breakfast", "restaurant", "pool", "parking"),
        "description": (
            "One of Pune's most-loved addresses since the 1970s, Blue Diamond pairs old-school Taj hospitality "
            "with generously proportioned rooms. Mornings start in the leafy garden, afternoons by the pool, "
            "and evenings at its iconic restaurants — all a few minutes from the airport road and the city centre."
        ),
        "highlights": [
            "Garden-side pool shaded by old trees",
            "Iconic in-house restaurants & patisserie",
            "20 min to Pune airport",
        ],
        "address": "11 Koregaon Road, Koregaon Park, Pune 411001",
        "check_in_time": "14:00",
        "check_out_time": "12:00",
        "photos": [
            {"url": img("1716667282993-cd8f2bffb91f"), "caption": "Garden pool"},
            {"url": img("1578898886225-c7c894047899"), "caption": "Superior room"},
            {"url": img("1658051079105-ded8b36c8d13"), "caption": "The bar"},
            {"url": img("1688378707060-37f0a702cb04"), "caption": "Patio dining"},
            {"url": img("1631049552057-403cdb8f0658"), "caption": "Deluxe room"},
            {"url": img("1776858107888-2b111bda0d8f"), "caption": "Lobby lounge"},
        ],
        "all_amenities": amen("breakfast", "restaurant", "pool", "parking", "wifi", "gym", "bar", "garden", "kids", "laundry"),
        "rooms": [
            {"id": "superior", "name": "Superior Room", "size_sqm": 32, "view": "Garden view", "beds": "1 Queen bed", "max_guests": 2, "price_per_night": 5800, "inclusions": ["Breakfast for 2", "Free cancellation till 48h"]},
            {"id": "deluxe-pool", "name": "Deluxe Pool View", "size_sqm": 36, "view": "Pool view", "beds": "1 King or 2 Twin", "max_guests": 3, "price_per_night": 6900, "inclusions": ["Breakfast for 2", "Evening hi-tea"]},
            {"id": "family-suite", "name": "Family Suite", "size_sqm": 60, "view": "Garden view", "beds": "1 King + sofa bed", "max_guests": 4, "price_per_night": 9800, "inclusions": ["Breakfast for 4", "Kids eat free", "Free cancellation till 48h"]},
        ],
        "category_scores": [
            {"label": "Cleanliness", "score": 4.6}, {"label": "Location", "score": 4.8},
            {"label": "Service", "score": 4.7}, {"label": "Amenities", "score": 4.4}, {"label": "Value", "score": 4.8},
        ],
        "reviews": [
            {"id": "b1", "author": "Meera Kulkarni", "initials": "MK", "stayed": "Stayed Mar 2026", "trip_type": "Family", "rating": 4.7, "title": "Old-school warmth", "comment": "The staff remembered our names by day two. The kids lived in the pool and the family suite had plenty of room for all four of us."},
            {"id": "b2", "author": "Arjun Mehta", "initials": "AM", "stayed": "Stayed Feb 2026", "trip_type": "Business", "rating": 4.5, "title": "Reliable and well located", "comment": "Close to the airport and the city. Rooms feel a little classic in style but are very comfortable and quiet."},
            {"id": "b3", "author": "Sneha Patil", "initials": "SP", "stayed": "Stayed Jan 2026", "trip_type": "Friends", "rating": 4.8, "title": "That patisserie!", "comment": "We came for a wedding and stayed for the pastries. The garden breakfast is lovely on a winter morning."},
            {"id": "b4", "author": "David Fernandes", "initials": "DF", "stayed": "Stayed Dec 2025", "trip_type": "Solo", "rating": 4.4, "title": "Great value for KP", "comment": "Hard to beat the price for this location. WiFi was patchy in the far wing but the front desk moved me quickly."},
        ],
    },
    {
        "id": "conrad-pune",
        "name": "Conrad Pune",
        "neighbourhood": "Sangamvadi",
        "tagline": "A polished city retreat with spacious rooms, five dining destinations, and a spa.",
        "rating": 4.9,
        "review_count": 497,
        "price_per_night": 9100,
        "badge": "Top rated",
        "cover_image": img("1561501900-3701fa6a0864", 900),
        "amenities": amen("breakfast", "spa", "wifi", "room_service"),
        "description": (
            "Conrad Pune is the city's polished all-rounder: spacious, softly lit rooms with floor-to-ceiling "
            "windows, five dining destinations from pan-Asian to a buzzing rooftop bar, and a full-service spa. "
            "It sits between Koregaon Park and the city centre, so both business districts and weekend plans are close."
        ),
        "highlights": [
            "Five restaurants & a rooftop bar",
            "Full-service spa and steam rooms",
            "Floor-to-ceiling city views",
        ],
        "address": "7 Mangaldas Road, Sangamvadi, Pune 411001",
        "check_in_time": "15:00",
        "check_out_time": "12:00",
        "photos": [
            {"url": img("1561501900-3701fa6a0864"), "caption": "Arrival court"},
            {"url": img("1631049421450-348ccd7f8949"), "caption": "King room"},
            {"url": img("1775152928511-a18ed5197827"), "caption": "Pool deck"},
            {"url": img("1731336478850-6bce7235e320"), "caption": "Signature suite"},
            {"url": img("1776858107888-2b111bda0d8f"), "caption": "Lounge"},
            {"url": img("1658051079105-ded8b36c8d13"), "caption": "Rooftop bar"},
        ],
        "all_amenities": amen("breakfast", "spa", "wifi", "room_service", "pool", "gym", "restaurant", "bar", "airport", "concierge"),
        "rooms": [
            {"id": "king-city", "name": "King City View", "size_sqm": 45, "view": "City view", "beds": "1 King bed", "max_guests": 2, "price_per_night": 9100, "inclusions": ["Breakfast for 2", "Free cancellation till 24h"]},
            {"id": "executive", "name": "Executive Room", "size_sqm": 50, "view": "Skyline view", "beds": "1 King or 2 Twin", "max_guests": 3, "price_per_night": 11800, "inclusions": ["Executive lounge", "Evening cocktails", "Breakfast for 2"]},
            {"id": "conrad-suite", "name": "Conrad Suite", "size_sqm": 95, "view": "Panoramic skyline", "beds": "1 King bed + living room", "max_guests": 4, "price_per_night": 21000, "inclusions": ["Butler service", "Airport transfer", "Spa credit ₹5,000"]},
        ],
        "category_scores": [
            {"label": "Cleanliness", "score": 5.0}, {"label": "Location", "score": 4.8},
            {"label": "Service", "score": 4.9}, {"label": "Amenities", "score": 4.9}, {"label": "Value", "score": 4.6},
        ],
        "reviews": [
            {"id": "c1", "author": "Kavya Rao", "initials": "KR", "stayed": "Stayed Mar 2026", "trip_type": "Couple", "rating": 5, "title": "Felt properly looked after", "comment": "The room was huge, the bed was ridiculous, and the rooftop bar had the best view in Pune. Spa massage was worth every rupee."},
            {"id": "c2", "author": "Nikhil Agarwal", "initials": "NA", "stayed": "Stayed Feb 2026", "trip_type": "Business", "rating": 4.9, "title": "Flawless for a work week", "comment": "Executive lounge made early breakfasts and late dinners easy. Housekeeping was quick and discreet."},
            {"id": "c3", "author": "Ishita Bose", "initials": "IB", "stayed": "Stayed Jan 2026", "trip_type": "Friends", "rating": 4.8, "title": "Five restaurants, zero regrets", "comment": "We tried three in two nights — the pan-Asian place was the standout. Staff helped us plan a day trip to Lonavala too."},
            {"id": "c4", "author": "Rahul Iyer", "initials": "RI", "stayed": "Stayed Dec 2025", "trip_type": "Family", "rating": 4.9, "title": "Worth the splurge", "comment": "Kids loved the pool and the in-room movies. Check-in was at 3 pm but they had our room ready by 1."},
        ],
    },
]

HOTELS_BY_ID = {h["id"]: h for h in HOTELS}


def summaries() -> list[HotelSummary]:
    return [HotelSummary(**h) for h in HOTELS]


def detail(hotel_id: str) -> HotelDetail | None:
    h = HOTELS_BY_ID.get(hotel_id)
    return HotelDetail(**h) if h else None 

# backend/routers/stays.py

import random
import string
from datetime import date, timedelta
from typing import List

from fastapi import APIRouter, HTTPException # type: ignore[import-not-found]

from lib.dates import today_iso # type: ignore[import-not-found]
from lib.db import db # type: ignore[import-not-found]
from lib.hotels_data import HOTELS_BY_ID, detail, summaries # type: ignore[import-not-found]
from models.stay import Booking, BookingCreate, HotelDetail, HotelSummary, SearchDefaults # type: ignore[import-not-found]

router = APIRouter()
GST_RATE = 0.18


@router.get("/search-defaults", response_model=SearchDefaults)
async def search_defaults():
    today = date.fromisoformat(today_iso("Asia/Kolkata"))
    return SearchDefaults(today=today, check_in=today + timedelta(days=7), check_out=today + timedelta(days=9), guests=2)


@router.get("/hotels", response_model=List[HotelSummary])
async def list_hotels():
    return summaries()


@router.get("/hotels/{hotel_id}", response_model=HotelDetail)
async def get_hotel(hotel_id: str):
    hotel = detail(hotel_id)
    if not hotel:
        raise HTTPException(status_code=404, detail="Hotel not found")
    return hotel


@router.post("/bookings", response_model=Booking)
async def create_booking(body: BookingCreate):
    hotel = HOTELS_BY_ID.get(body.hotel_id)
    if not hotel:
        raise HTTPException(status_code=404, detail="Hotel not found")
    room = next((r for r in hotel["rooms"] if r["id"] == body.room_id), None)
    if not room:
        raise HTTPException(status_code=404, detail="Room not found")
    today = date.fromisoformat(today_iso("Asia/Kolkata"))
    if body.check_in < today:
        raise HTTPException(status_code=400, detail="Check-in cannot be in the past")
    nights = (body.check_out - body.check_in).days
    if nights < 1:
        raise HTTPException(status_code=400, detail="Check-out must be after check-in")
    if body.guests > room["max_guests"]:
        raise HTTPException(status_code=400, detail=f"{room['name']} fits up to {room['max_guests']} guests")

    subtotal = room["price_per_night"] * nights
    taxes = round(subtotal * GST_RATE)
    reference = "STY-" + "".join(random.choices(string.ascii_uppercase + string.digits, k=6))
    booking = Booking(
        reference=reference, hotel_id=hotel["id"], hotel_name=hotel["name"],
        room_id=room["id"], room_name=room["name"],
        check_in=body.check_in, check_out=body.check_out, nights=nights, guests=body.guests,
        guest_name=body.guest_name.strip(), email=body.email,
        subtotal=subtotal, taxes=taxes, total=subtotal + taxes,
    )
    doc = booking.model_dump(mode="json")
    doc["created_at"] = booking.created_at
    await db.bookings.insert_one(doc)
    return booking

#backend/server.py

import asyncio
import logging
import os
from contextlib import asynccontextmanager, suppress
from pathlib import Path

from dotenv import load_dotenv # type: ignore[import-not-found]
from fastapi import APIRouter, FastAPI # type: ignore[import-not-found]
from starlette.middleware.cors import CORSMiddleware # type: ignore[import-not-found]

load_dotenv(Path(__file__).parent / ".env")

from lib.db import client, ensure_indexes  # noqa: E402 # type: ignore[import-not-found]
from routers.stays import router as stays_router  # noqa: E402 # type: ignore[import-not-found]


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.index_task = asyncio.create_task(ensure_indexes())
    yield
    app.state.index_task.cancel()
    with suppress(asyncio.CancelledError):
        await app.state.index_task
    client.close()


app = FastAPI(lifespan=lifespan)
api_router = APIRouter(prefix="/api")


@api_router.get("/")
async def root():
    return {"message": "Stayora API"}


api_router.include_router(stays_router)
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get("CORS_ORIGINS", "*").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)
logging.basicConfig(level=logging.INFO)