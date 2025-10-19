# google_api.py
import os
import requests
import urllib.parse

GOOGLE_KEY = os.getenv("GOOGLE_API_KEY")  # load from env

DIRECTIONS_URL = "https://maps.googleapis.com/maps/api/directions/json"
STATICMAP_URL = "https://maps.googleapis.com/maps/api/staticmap"

def get_directions(origin_lat, origin_lon, dest_lat, dest_lon, mode="walking"):
    params = {
        "origin": f"{origin_lat},{origin_lon}",
        "destination": f"{dest_lat},{dest_lon}",
        "mode": mode,
        "key": GOOGLE_KEY,
    }
    r = requests.get(DIRECTIONS_URL, params=params, timeout=10)
    r.raise_for_status()
    return r.json()

def build_static_map_url(polyline_enc, origin, dest, size="640x640"):
    markers = [
        f"color:green|label:S|{origin[0]},{origin[1]}",
        f"color:red|label:D|{dest[0]},{dest[1]}"
    ]
    params = {
        "size": size,
        "key": GOOGLE_KEY,
        "path": f"enc:{polyline_enc}",
    }
    markers_query = "&".join("markers=" + urllib.parse.quote(m) for m in markers)
    base_query = "&".join(f"{k}={urllib.parse.quote(v)}" for k, v in params.items())
    return f"{STATICMAP_URL}?{base_query}&{markers_query}"
