from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field
import time, random, uuid, json, os, threading
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
STATE_FILE = Path(os.environ.get('POESHECHKA_STATE_FILE', str(BASE_DIR / 'poeshechka_state.json')))
STATE_LOCK = threading.RLock()

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_methods=["*"], allow_headers=["*"],
)

CLASSES = {
    "marauder": {"name": "Marauder", "title": "Дикарь", "color": "#c0392b",
                 "str": 16, "agi": 8, "int": 6, "vit": 14, "hp": 140, "mana": 40,
                 "start_gems": ["cleave", "lightning_strike"]},
    "ranger":   {"name": "Ranger", "title": "Рейнджер", "color": "#27ae60",
                 "str": 8, "agi": 16, "int": 10, "vit": 10, "hp": 110, "mana": 60,
                 "start_gems": ["rain_of_arrows", "lightning_strike"]},
    "witch":    {"name": "Witch", "title": "Ведьма", "color": "#8e44ad",
                 "str": 6, "agi": 8, "int": 18, "vit": 8, "hp": 100, "mana": 90,
                 "start_gems": ["fireball", "ice_nova", "summon_zombie"]},
    "templar":  {"name": "Templar", "title": "Тамплиер", "color": "#f1c40f",
                 "str": 12, "agi": 10, "int": 12, "vit": 12, "hp": 125, "mana": 65,
                 "start_gems": ["cleave", "fireball"]},
    "duelist":  {"name": "Duelist", "title": "Дуэлянт", "color": "#c58d68",
                 "str": 12, "agi": 12, "int": 8, "vit": 10, "hp": 115, "mana": 52,
                 "start_gems": ["double_strike", "cleave"]},
    "shadow":   {"name": "Shadow", "title": "Тень", "color": "#78a7a4",
                 "str": 8, "agi": 14, "int": 12, "vit": 9, "hp": 105, "mana": 72,
                 "start_gems": ["double_strike", "fireball"]},
}

SKILLS = {
    "cleave": {"name": "Cleave", "color": "#c0392b", "icon": "⚔️",
               "base": 18, "scale": "str", "coef": 2.2, "cd": 2.0, "mana": 0},
    "fireball": {"name": "Fireball", "color": "#e67e22", "icon": "🔥",
                 "base": 22, "scale": "int", "coef": 2.5, "cd": 3.0, "mana": 8},
    "ice_nova": {"name": "Ice Nova", "color": "#3498db", "icon": "❄️",
                 "base": 15, "scale": "int", "coef": 1.8, "cd": 2.5, "mana": 6},
    "lightning_strike": {"name": "Lightning Strike", "color": "#f1c40f", "icon": "⚡",
                         "base": 20, "scale": "agi", "coef": 2.0, "cd": 1.5, "mana": 4},
    "rain_of_arrows": {"name": "Rain of Arrows", "color": "#8e44ad", "icon": "🏹",
                       "base": 16, "scale": "agi", "coef": 2.3, "cd": 2.2, "mana": 5},
    "summon_zombie": {"name": "Summon Zombie", "color": "#27ae60", "icon": "🧟",
                      "base": 14, "scale": "int", "coef": 2.0, "cd": 3.5, "mana": 10},
}

ZONES = [
    {"id": "watch", "name": "Логово льва", "act": 1, "order": 0, "min_level": 1, "theme": "town",
     "mobs": [], "town": True},
    {"id": "coast", "name": "The Coast", "act": 1, "order": 1, "min_level": 1, "theme": "coast",
     "mobs": [
         {"name": "Drowned Zombie", "shape": "zombie", "hp_max": 65, "damage": 4, "xp": 20, "gold": 7},
         {"name": "Beach Crab", "shape": "crab", "hp_max": 55, "damage": 3, "xp": 16, "gold": 5},
     ]},
    {"id": "mud_flats", "name": "The Mud Flats", "act": 1, "order": 2, "min_level": 3, "theme": "mud",
     "mobs": [
         {"name": "Rotting Skeleton", "shape": "skeleton", "hp_max": 95, "damage": 6, "xp": 28, "gold": 10},
         {"name": "Mud Worm", "shape": "worm", "hp_max": 115, "damage": 7, "xp": 34, "gold": 12},
     ]},
    {"id": "ledge", "name": "The Ledge", "act": 1, "order": 3, "min_level": 6, "theme": "ledge",
     "mobs": [
         {"name": "Bone Archer", "shape": "archer", "hp_max": 135, "damage": 9, "xp": 45, "gold": 15},
         {"name": "Burning Zombie", "shape": "burning", "hp_max": 165, "damage": 11, "xp": 52, "gold": 18},
     ]},
    {"id": "cavern", "name": "The Cavern of Wrath", "act": 1, "order": 4, "min_level": 10, "theme": "cavern",
     "mobs": [
         {"name": "Deep One", "shape": "deepone", "hp_max": 210, "damage": 13, "xp": 70, "gold": 25},
         {"name": "Warden of the Deep", "shape": "warden", "hp_max": 280, "damage": 16, "xp": 100, "gold": 40},
     ]},
]

def get_zone(zone_id):
    return next((z for z in ZONES if z["id"] == zone_id), None)

def spawn_mob(zone_id):
    z = get_zone(zone_id)
    if not z or not z["mobs"]:
        return None
    t = random.choice(z["mobs"])
    return {**t, "hp": t["hp_max"], "respawn_at": 0}

PASSIVE_TREE = [
    {"id": "str1", "name": "Мощь", "stat": "str", "val": 5, "req_lvl": 1, "pos": [1, 0]},
    {"id": "str2", "name": "Ярость", "stat": "str", "val": 8, "req_lvl": 3, "pos": [2, 0]},
    {"id": "str3", "name": "Титан", "stat": "str", "val": 12, "req_lvl": 6, "pos": [3, 0]},
    {"id": "agi1", "name": "Ловкость", "stat": "agi", "val": 5, "req_lvl": 1, "pos": [1, 1]},
    {"id": "agi2", "name": "Точность", "stat": "agi", "val": 8, "req_lvl": 3, "pos": [2, 1]},
    {"id": "agi3", "name": "Тень", "stat": "agi", "val": 12, "req_lvl": 6, "pos": [3, 1]},
    {"id": "int1", "name": "Интеллект", "stat": "int", "val": 5, "req_lvl": 1, "pos": [1, 2]},
    {"id": "int2", "name": "Мудрость", "stat": "int", "val": 8, "req_lvl": 3, "pos": [2, 2]},
    {"id": "int3", "name": "Архимаг", "stat": "int", "val": 12, "req_lvl": 6, "pos": [3, 2]},
    {"id": "vit1", "name": "Стойкость", "stat": "vit", "val": 6, "req_lvl": 1, "pos": [1, 3]},
    {"id": "vit2", "name": "Живучесть", "stat": "vit", "val": 10, "req_lvl": 4, "pos": [2, 3]},
]

CHARACTERS = {}
LEADERBOARD = {}
CURRENT = {"id": None}
STATE_LOCK = threading.RLock()

def load_state():
    try:
        if not STATE_FILE.exists():
            return
        saved = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        characters = saved.get("characters", {})
        if isinstance(characters, dict):
            CHARACTERS.update(characters)
        leaderboard = saved.get("leaderboard", {})
        if isinstance(leaderboard, dict):
            LEADERBOARD.update(leaderboard)
        current_id = saved.get("current_id")
        CURRENT["id"] = current_id if current_id in CHARACTERS else None
    except (OSError, ValueError, TypeError, AttributeError):
        # Повреждённое или недоступное сохранение не должно мешать запуску сервера.
        CHARACTERS.clear()
        CURRENT["id"] = None

def save_state():
    try:
        with STATE_LOCK:
            STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
            tmp = STATE_FILE.with_suffix(STATE_FILE.suffix + ".tmp")
            payload = {"characters": CHARACTERS, "current_id": CURRENT["id"], "leaderboard": LEADERBOARD}
            tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            tmp.replace(STATE_FILE)
        return True
    except OSError:
        return False

AUTO_CD = 1.2
MOB_RESPAWN = 2.5
MAX_CATCHUP_SECONDS = 30.0

def new_character(name, class_id):
    c = CLASSES[class_id]
    cid = str(uuid.uuid4())[:8]
    ch = {
        "id": cid, "name": name or c["name"], "class_id": class_id,
        "class_name": c["name"], "title": c["title"], "color": c["color"],
        "level": 1, "xp": 0, "xp_next": 100, "gold": 0,
        "hp": c["hp"], "hp_max": c["hp"],
        "mana": c["mana"], "mana_max": c["mana"],
        "str": c["str"], "agi": c["agi"], "int": c["int"], "vit": c["vit"],
        "passive_points": 0, "passives": [],
        "zone_id": "coast", "zone": "The Coast",
        "gems_owned": list(c["start_gems"]),
        "hotbar": list(c["start_gems"]) + [None] * (4 - len(c["start_gems"])),
        "gem_cds": {}, "auto_last": 0,
        "mob": spawn_mob("coast"),
        "last_tick": time.time(), "dead_until": 0, "created_at": time.time(),
    }
    CHARACTERS[cid] = ch
    return ch

load_state()
if not CHARACTERS:
    new_character("Exile the First", "marauder")
    new_character("Shadow of the Coast", "ranger")
    new_character("Daughter of Sin", "witch")
if CURRENT["id"] not in CHARACTERS:
    CURRENT["id"] = next(iter(CHARACTERS), None)
save_state()

def skill_damage(p, sid):
    s = SKILLS[sid]
    return int(s["base"] + p[s["scale"]] * s["coef"] + random.randint(0, 4))

def level_up(p):
    while p["xp"] >= p["xp_next"]:
        p["xp"] -= p["xp_next"]
        p["level"] += 1
        p["xp_next"] = int(p["xp_next"] * 1.45)
        p["passive_points"] += 1
        p["hp_max"] += 25
        p["mana_max"] += 10
        p["hp"] = p["hp_max"]
        p["mana"] = p["mana_max"]

def run_ticks(p, now):
    # Death is a real state; the player stays down until the respawn timer ends.
    dead_until = float(p.get("dead_until", 0) or 0)
    if dead_until and now < dead_until:
        p["last_tick"] = now
        return
    if dead_until:
        p["hp"] = max(1, int(p["hp_max"] * 0.5))
        p["dead_until"] = 0
    mob = p.get("mob")
    last = p["last_tick"]
    elapsed = min(max(0.0, now - last), MAX_CATCHUP_SECONDS)
    steps = int(elapsed / 0.25)
    t = now - steps * 0.25
    if mob is None:
        for _ in range(steps):
            p["mana"] = min(p["mana_max"], p["mana"] + 2.5 * 0.25)
        p["last_tick"] = now
        return
    for _ in range(steps):
        t += 0.25
        if p.get("dead_until", 0):
            if t < p["dead_until"]:
                continue
            p["hp"] = max(1, int(p["hp_max"] * 0.5))
            p["dead_until"] = 0
        p["mana"] = min(p["mana_max"], p["mana"] + 2.5 * 0.25)
        if mob["hp"] <= 0 and t >= mob["respawn_at"]:
            mob["hp"] = mob["hp_max"]
        if mob["hp"] > 0:
            if t - p["auto_last"] >= AUTO_CD:
                mob["hp"] -= int(4 + p["str"] * 1.2)
                p["auto_last"] = t
            for slot, sid in enumerate(p["hotbar"]):
                if not sid:
                    continue
                s = SKILLS[sid]
                lc = p["gem_cds"].get(str(slot), 0)
                if t - lc >= s["cd"] and p["mana"] >= s["mana"]:
                    mob["hp"] -= skill_damage(p, sid)
                    p["mana"] -= s["mana"]
                    p["gem_cds"][str(slot)] = t
                    if mob["hp"] <= 0:
                        break
            if mob["hp"] > 0:
                p["hp"] -= mob["damage"]
            if mob["hp"] <= 0:
                p["xp"] += mob["xp"]
                p["gold"] += mob["gold"]
                level_up(p)
                new_m = spawn_mob(p["zone_id"])
                p["mob"] = new_m
                mob = new_m
                if mob is not None:
                    # Новая цель появляется после короткой паузы, а не бьёт игрока в тот же тик.
                    mob["hp"] = 0
                    mob["respawn_at"] = t + MOB_RESPAWN
        if p["hp"] <= 0:
            p["hp"] = 0
            p["dead_until"] = t + 5.0
            break
    p["last_tick"] = now

def public_char(c):
    return {
        "id": c["id"], "name": c["name"],
        "class_id": c["class_id"], "class_name": c["class_name"],
        "title": c["title"], "color": c["color"],
        "level": c["level"], "xp": c["xp"], "xp_next": c["xp_next"], "gold": c["gold"],
        "hp": c["hp"], "hp_max": c["hp_max"], "is_dead": bool(c.get("dead_until", 0)),
        "mana": c["mana"], "mana_max": c["mana_max"],
        "str": c["str"], "agi": c["agi"], "int": c["int"], "vit": c["vit"],
        "passive_points": c["passive_points"], "passives": c["passives"],
        "zone": c["zone"], "zone_id": c["zone_id"],
        "gems_owned": c["gems_owned"], "hotbar": c["hotbar"], "gem_cds": c["gem_cds"],
    }

@app.get("/api/health")
async def health():
    return {"ok": True}

class LeaderboardCharacter(BaseModel):
    id: str
    name: str
    class_id: str
    level: int
    xp: int = 0
    zone: str = "Застава Львиного глаза"
    skills: list[str] = Field(default_factory=list)
    passives: list[str] = Field(default_factory=list)
    equipment: list[str] = Field(default_factory=list)
    strength: int = 0
    dexterity: int = 0
    intelligence: int = 0

class LeaderboardSyncReq(BaseModel):
    characters: list[LeaderboardCharacter] = Field(default_factory=list)

def _leaderboard_sort_key(c):
    return (
        int(c.get("level", 1)),
        int(c.get("xp", 0)),
        len(c.get("passives", [])),
        float(c.get("updated_at", 0)),
    )

def _public_leaderboard_char(c, rank):
    class_data = CLASSES.get(c["class_id"], {})
    return {
        "id": c["id"],
        "name": c["name"],
        "class_id": c["class_id"],
        "class_name": class_data.get("name", c["class_id"]),
        "title": class_data.get("title", c["class_id"]),
        "color": class_data.get("color", "#c8b58c"),
        "level": c["level"],
        "xp": c["xp"],
        "zone": c.get("zone", ""),
        "skills": c.get("skills", []),
        "passives": c.get("passives", []),
        "equipment": c.get("equipment", []),
        "stats": {
            "strength": c.get("strength", 0),
            "dexterity": c.get("dexterity", 0),
            "intelligence": c.get("intelligence", 0),
        },
        "rank": rank,
    }

@app.post("/api/leaderboard/sync")
async def sync_leaderboard(req: LeaderboardSyncReq):
    # The browser only publishes a compact public profile, never inventory or private save data.
    synced = 0
    now = time.time()
    with STATE_LOCK:
        for item in req.characters[:24]:
            cid = "".join(ch for ch in str(item.id or "").strip() if ch.isalnum() or ch in "_-")[:80]
            name = " ".join(str(item.name or "").split())[:20]
            class_id = str(item.class_id or "")
            if not cid or not name or class_id not in CLASSES:
                continue
            def safe_id(value):
                value = str(value or "").strip().lower()
                return value[:48] if value and value.replace("_", "").isalnum() else None
            # This frontend has its own PoE-style gem/passive IDs; keep safe public identifiers
            # even when the older server combat prototype does not know those IDs.
            skills = [sid for sid in (safe_id(v) for v in item.skills[:6]) if sid]
            passives = [pid for pid in (safe_id(v) for v in item.passives[:80]) if pid]
            equipment = [" ".join(str(v or "").split())[:100] for v in item.equipment[:6] if str(v or "").strip()]
            LEADERBOARD[cid] = {
                "id": cid,
                "name": name,
                "class_id": class_id,
                "level": max(1, min(1000, int(item.level))),
                "xp": max(0, min(10**12, int(item.xp))),
                "zone": str(item.zone or "")[:64],
                "skills": skills,
                "passives": passives,
                "equipment": equipment,
                "strength": max(0, min(9999, int(item.strength))),
                "dexterity": max(0, min(9999, int(item.dexterity))),
                "intelligence": max(0, min(9999, int(item.intelligence))),
                "updated_at": now,
            }
            synced += 1
        if synced:
            save_state()
    return {"ok": True, "synced": synced}

@app.get("/api/leaderboard")
async def get_leaderboard():
    with STATE_LOCK:
        ordered = sorted(LEADERBOARD.values(), key=_leaderboard_sort_key, reverse=True)[:100]
        players = [_public_leaderboard_char(c, i + 1) for i, c in enumerate(ordered)]
    return {"players": players, "updated_at": time.time()}

@app.get("/api/characters")
async def list_chars():
    now = time.time()
    def _work():
        with STATE_LOCK:
            out = []
            for cid, c in CHARACTERS.items():
                run_ticks(c, now)
                out.append({
                    "id": cid, "name": c["name"], "class_id": c["class_id"],
                    "class_name": c["class_name"], "title": c["title"], "color": c["color"],
                    "level": c["level"], "hp": c["hp"], "hp_max": c["hp_max"],
                    "zone": c["zone"],
                })
            save_state()
            return {"characters": out, "current_id": CURRENT["id"]}
    return await run_in_threadpool(_work)

class CreateReq(BaseModel):
    name: str
    class_id: str

@app.post("/api/characters")
async def create_char(req: CreateReq):
    with STATE_LOCK:
        if req.class_id not in CLASSES:
            return {"ok": False, "error": "неизвестный класс"}
        if len(CHARACTERS) >= 12:
            return {"ok": False, "error": "максимум 12"}
        c = new_character((req.name or "").strip()[:20] or None, req.class_id)
        if CURRENT["id"] is None:
            CURRENT["id"] = c["id"]
        save_state()
        return {"ok": True, "id": c["id"]}

@app.post("/api/characters/{cid}/select")
async def select_char(cid: str):
    with STATE_LOCK:
        if cid not in CHARACTERS:
            return {"ok": False}
        CURRENT["id"] = cid
        save_state()
        return {"ok": True}

@app.delete("/api/characters/{cid}")
async def delete_char(cid: str):
    with STATE_LOCK:
        if cid in CHARACTERS:
            del CHARACTERS[cid]
            if CURRENT["id"] == cid:
                CURRENT["id"] = next(iter(CHARACTERS), None)
        save_state()
        return {"ok": True}

@app.get("/api/state")
async def get_state():
    with STATE_LOCK:
        cid = CURRENT["id"]
        if not cid or cid not in CHARACTERS:
            return {"error": "no_character"}
    now = time.time()
    def _work():
        with STATE_LOCK:
            c = CHARACTERS.get(cid)
            if c is None:
                return {"error": "no_character"}
            run_ticks(c, now)
            result = {
                "player": public_char(c), "mob": c["mob"],
                "skills_meta": SKILLS, "passive_tree": PASSIVE_TREE,
                "zones": ZONES, "zone_id": c["zone_id"], "server_time": now,
            }
            save_state()
            return result
    return await run_in_threadpool(_work)

class HotbarReq(BaseModel):
    slot: int
    skill_id: str | None

@app.post("/api/hotbar")
async def set_hotbar(req: HotbarReq):
    with STATE_LOCK:
        cid = CURRENT["id"]
        if not cid or cid not in CHARACTERS:
            return {"ok": False}
        p = CHARACTERS[cid]
        if req.slot < 0 or req.slot > 3:
            return {"ok": False}
        if req.skill_id and req.skill_id not in SKILLS:
            return {"ok": False}
        p["hotbar"][req.slot] = req.skill_id
        p["gem_cds"][str(req.slot)] = 0
        save_state()
        return {"ok": True}

class PassiveReq(BaseModel):
    node_id: str

@app.post("/api/passive")
async def take_passive(req: PassiveReq):
    with STATE_LOCK:
        cid = CURRENT["id"]
        if not cid or cid not in CHARACTERS:
            return {"ok": False}
        p = CHARACTERS[cid]
        if p["passive_points"] <= 0:
            return {"ok": False, "error": "нет очков"}
        node = next((n for n in PASSIVE_TREE if n["id"] == req.node_id), None)
        if not node or req.node_id in p["passives"]:
            return {"ok": False}
        if p["level"] < node["req_lvl"]:
            return {"ok": False, "error": "мало уровня"}
        p["passives"].append(req.node_id)
        p["passive_points"] -= 1
        p[node["stat"]] = p.get(node["stat"], 0) + node["val"]
        if node["stat"] == "vit":
            p["hp_max"] += node["val"] * 2
            p["hp"] += node["val"] * 2
        save_state()
        return {"ok": True}

class ZoneReq(BaseModel):
    zone_id: str

@app.post("/api/zone")
async def change_zone(req: ZoneReq):
    with STATE_LOCK:
        cid = CURRENT["id"]
        if not cid or cid not in CHARACTERS:
            return {"ok": False}
        p = CHARACTERS[cid]
        z = get_zone(req.zone_id)
        if z is None:
            return {"ok": False, "error": "неизвестная локация"}
        if p["level"] < z["min_level"]:
            return {"ok": False, "error": f"Нужен уровень {z['min_level']}"}
        p["zone_id"] = z["id"]
        p["zone"] = z["name"]
        p["mob"] = spawn_mob(z["id"])
        save_state()
        return {"ok": True}

@app.get("/api/classes")
async def get_classes():
    return {"classes": CLASSES}

FRONTEND_DIR = Path(os.environ.get("POESHECHKA_FRONTEND_DIR", str(BASE_DIR / "frontend")))
if not FRONTEND_DIR.exists():
    FRONTEND_DIR = BASE_DIR

app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="static")
