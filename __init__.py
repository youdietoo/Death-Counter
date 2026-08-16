import json
import os
from typing import Any

import unrealsdk

from mods_base import SETTINGS_DIR, SliderOption, build_mod, get_pc, hook, keybind

from unrealsdk.hooks import Type
from unrealsdk.unreal import BoundFunction, UObject, WrappedStruct


death_counts: dict[str, int] = {}
current_character_id: str | None = None
death_count = 0

hud_active = False

death_counter_x = SliderOption(
    identifier="Counter text position X %",
    value=38,
    min_value=0,
    max_value=100,
    step=1,
    is_integer=True,
    description="Horizontal position of counter text as percentage.",
)

death_counter_y = SliderOption(
    identifier="Counter text position Y %",
    value=93,
    min_value=0,
    max_value=100,
    step=1,
    is_integer=True,
    description="Vertical position of counter text as percentage.",
)

death_counter_scale = SliderOption(
    identifier="Counter text scale %",
    value=75,
    min_value=50,
    max_value=150,
    step=1,
    is_integer=True,
    description="Counter text size as percentage",
)

FONT = unrealsdk.find_object("Font", "ui_fonts.font_willowbody_18pt")

COUNTER_DIR = os.path.join(SETTINGS_DIR, "death_counter")
COUNTER_FILE = os.path.join(COUNTER_DIR, "death_counter.txt")

def get_current_character_id() -> str | None:
    try:
        pc = get_pc()

        if not pc:
            return None

        save_game = pc.GetCachedSaveGame()

        if not save_game:
            return None

        save_id = save_game.SaveGameId

        if save_id == -1:
            return None

        return str(save_id)

    except Exception as e:
        print(
            f"[DeathCounter] Failed to get character ID: {e}"
        )

        return None

def load_death_counts() -> dict[str, int]:
    try:
        if not os.path.exists(COUNTER_FILE):
            return {}

        with open(COUNTER_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)

        if not isinstance(data, dict):
            return {}

        return {
            str(key): int(value)
            for key, value in data.items()
        }

    except Exception as e:
        print(f"[DeathCounter] Failed to load counters: {e}")
        return {}


def save_death_counts() -> None:
    try:
        os.makedirs(COUNTER_DIR, exist_ok=True)
        temp_file = COUNTER_FILE + ".tmp"

        with open(temp_file, "w", encoding="utf-8") as file:
            json.dump(death_counts, file, indent=4)
        
        # yeah, replace in case something happens during write
        os.replace(temp_file, COUNTER_FILE)

    except Exception as e:
        print(f"[DeathCounter] Failed to save counters: {e}")


def set_current_character(character_id: str) -> None:
    global current_character_id
    global death_count

    current_character_id = character_id
    death_count = death_counts.get(current_character_id, 0)

def load_current_character() -> None:
    character_id = get_current_character_id()

    if character_id is None:
        return

    if character_id == current_character_id:
        return

    save_current_character()
    set_current_character(character_id)


def save_current_character() -> None:
    if current_character_id is None:
        return

    death_counts[current_character_id] = death_count
    save_death_counts()

death_counts = load_death_counts()

@keybind("Add Death")
def add_death() -> None:
    global death_count
    
    # just to be safe...
    load_current_character()

    if current_character_id is None:
        print("[DeathCounter] Cannot add death: no character loaded")
        return

    death_count += 1
    death_counts[current_character_id] = death_count
    save_death_counts()


@keybind("Reset Death Counter")
def reset_deaths() -> None:
    global death_count
    
    # just to be safe...
    load_current_character()
    
    if current_character_id is None:
        print("[DeathCounter] Cannot reset: no character loaded")
        return

    death_count = 0
    death_counts[current_character_id] = 0
    save_death_counts()

    print("[DeathCounter] Counter reset")

@hook("WillowGame.WillowPlayerPawn:StartInjuredDeathSequence", Type.PRE)
def player_died(obj: UObject, args: WrappedStruct, _ret: Any, _func: BoundFunction) -> None:
    global death_count

    pc = get_pc()

    if not pc:
        return

    try:
        if obj != pc.Pawn:
            return
    except Exception:
        return

    # just to be safe...
    load_current_character()

    if current_character_id is None:
        print("[DeathCounter] Death detected but no character is loaded")
        return

    death_count += 1
    death_counts[current_character_id] = death_count
    save_death_counts()


@hook("WillowGame.WillowGameViewportClient:PostRender")
def post_render(_obj: UObject, args: WrappedStruct, _ret: Any, _func: BoundFunction):
    try:
        if not hud_active:
            return

        canvas = args.Canvas

        if not canvas:
            return

        canvas.Font = FONT
        text = f"Deaths: {death_count}"

        scale = death_counter_scale.value / 100.0

        x = canvas.SizeX * (death_counter_x.value / 100.0)
        y = canvas.SizeY * (death_counter_y.value / 100.0)

        # outline
        outline_layers = ((3, 30), (2, 70), (1, 255))

        directions = (
            (-1, -1),
            (0, -1),
            (1, -1),
            (-1, 0),
            (1, 0),
            (-1, 1),
            (0, 1),
            (1, 1),
        )

        for radius, alpha in outline_layers:
            canvas.SetDrawColor(0, 0, 0, alpha)
            
            for direction_x, direction_y in directions:
                canvas.SetPos(x + direction_x * radius, y + direction_y * radius, 0)
                canvas.DrawText(text, scale, scale, scale)

        # text
        canvas.SetDrawColor(223, 251, 255, 255)
        canvas.SetPos(x, y, 0)
        canvas.DrawText(text, scale, scale, scale)
    except Exception as e:
        print(f"[DeathCounter] PostRender error: {e}")

@hook("WillowGame.WillowHUD:OpenHUDMovie", Type.POST)
def open_hud_movie(obj: UObject, _args: WrappedStruct, _ret, _func: BoundFunction):
    global hud_active
    
    load_current_character()
    hud_active = True

@hook("WillowGame.WillowHUD:CloseHUDMovie", Type.POST)
def close_hud_movie(_obj: UObject, _args: WrappedStruct, _ret: Any, _func: BoundFunction):
    global hud_active
    hud_active = False

# menu
@hook("WillowGame.FrontendGFxMovie:Start", Type.PRE)
def status_menu_start(_obj: UObject, _args: WrappedStruct, _ret: Any, _func: BoundFunction) -> None:
    global hud_active
    hud_active = False



def on_disable():
    save_current_character()


mod = build_mod(
    options=[
        death_counter_x,
        death_counter_y,
        death_counter_scale
    ],
    on_disable=on_disable
)
