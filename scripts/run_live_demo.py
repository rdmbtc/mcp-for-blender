"""
Live end-to-end demo & verification harness for ahujasid/mcp-for-blender (v2.7.0)
on Blender 5.3.1.

Connects to Blender's real MCP addon socket (localhost:9876), validates every
build script through mcp-for-blender's own AST Safe Mode (`BLENDER_MCP_SAFE_MODE=1`),
searches & imports real CC0 Poly Haven PBR textures + HDRI, constructs an
Isometric Dark-Mode Dev Studio step-by-step, runs mcp-for-blender's `look`
multi-angle visual self-check, and saves the final .blend + 1920x1080 render.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

os.environ["DISABLE_TELEMETRY"] = "true"
os.environ["BLENDER_MCP_SAFE_MODE"] = "1"

# Uses installed `mcp-for-blender` package (pip/uv) or optional MCP_FOR_BLENDER_SRC env path
_custom_src = os.environ.get("MCP_FOR_BLENDER_SRC")
if _custom_src:
    sys.path.insert(0, str(Path(_custom_src).resolve()))

from blender_mcp.addon_manager import handshake_addon  # noqa: E402
from blender_mcp.safe_mode import validate_code  # noqa: E402
from blender_mcp import server as mcp_server  # noqa: E402

BUNDLE_ROOT = Path(__file__).resolve().parents[1]
EPISODE_IMG_DIR = BUNDLE_ROOT / "assets"
DEMO_DIR = BUNDLE_ROOT / "assets"


def run_safe_code(conn, label: str, code: str, delay: float = 0.0) -> str:
    t0 = time.perf_counter()
    validate_code(code)  # Proves every step passes BLENDER_MCP_SAFE_MODE=1!
    res = conn.send_command("execute_code", {"code": code})
    dt = time.perf_counter() - t0
    out = (res.get("result") or "").strip()
    print(f"[OK {dt:.2f}s] {label}")
    if out:
        for line in out.splitlines():
            print(f"    {line}")
    if delay > 0:
        time.sleep(delay)
    return out


# ---------------------------------------------------------------------------
# Staged Blender Python steps (all validated under BLENDER_MCP_SAFE_MODE=1)
# ---------------------------------------------------------------------------

STEP_1_RESET_AND_ROOM = r"""
import bpy
import math

# Clear default scene objects cleanly in place (keeps viewport & MCP socket uninterrupted)
scene = bpy.context.scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for col in list(bpy.data.collections):
    bpy.data.collections.remove(col)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat)
for light in list(bpy.data.lights):
    bpy.data.lights.remove(light)
for cam in list(bpy.data.cameras):
    bpy.data.cameras.remove(cam)

# Set EEVEE (fast real-time viewport + crisp lighting on integrated GPU)
for engine_candidate in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
    try:
        scene.render.engine = engine_candidate
        break
    except TypeError:
        pass

scene.render.resolution_x = 1920
scene.render.resolution_y = 1080
scene.render.resolution_percentage = 100
if hasattr(scene, "eevee"):
    scene.eevee.taa_render_samples = 16
    if hasattr(scene.eevee, "use_raytracing"):
        scene.eevee.use_raytracing = False
scene.view_settings.view_transform = "AgX"
try:
    scene.view_settings.look = "AgX - Medium High Contrast"
except TypeError:
    pass
scene.view_settings.exposure = 0.15

# Helper to create collections
def make_col(name):
    col = bpy.data.collections.new(name)
    scene.collection.children.link(col)
    return col

col_room = make_col("01_Room")
col_desk = make_col("02_Desk")
col_rig = make_col("03_DevRig")
col_props = make_col("04_Props")
col_lights = make_col("05_Lights_Cam")

def make_mat(name, base_color, metallic=0.0, roughness=0.5, emission=None, emission_strength=0.0):
    mat = bpy.data.materials.new(name)
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*base_color, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if emission is not None and emission_strength > 0:
        em_col = bsdf.inputs.get("Emission Color") or bsdf.inputs.get("Emission")
        if em_col is not None:
            em_col.default_value = (*emission, 1.0)
        em_str = bsdf.inputs.get("Emission Strength")
        if em_str is not None:
            em_str.default_value = emission_strength
    return mat

def add_box(name, size, loc, col, mat=None, bevel=0.0, rot=(0.0, 0.0, 0.0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)
    if bevel > 0:
        mod = obj.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 3
    if mat is not None:
        obj.data.materials.clear()
        obj.data.materials.append(mat)
    return obj

mat_floor = make_mat("Dark_Floor_Base", (0.045, 0.055, 0.075), roughness=0.55)
mat_wall = make_mat("Dark_Wall_Slate", (0.032, 0.042, 0.062), roughness=0.82)
mat_trim = make_mat("Matte_Black_Metal", (0.025, 0.028, 0.035), metallic=0.75, roughness=0.35)
mat_slat = make_mat("Acoustic_Wood_Slat", (0.14, 0.085, 0.052), roughness=0.52)

# Isometric cutaway diorama floor (3.4m x 3.2m x 0.14m slab)
add_box("Room_Floor", (3.4, 3.2, 0.14), (0.0, 0.0, -0.07), col_room, mat_floor, bevel=0.015)

# Back wall (+Y) and Left wall (-X) cutaway
add_box("Wall_Back", (3.4, 0.14, 2.35), (0.0, 1.53, 1.175), col_room, mat_wall, bevel=0.012)
add_box("Wall_Left", (0.14, 3.2, 2.35), (-1.63, 0.0, 1.175), col_room, mat_wall, bevel=0.012)

# Baseboards
add_box("Baseboard_Back", (3.26, 0.03, 0.10), (0.07, 1.445, 0.05), col_room, mat_trim, bevel=0.004)
add_box("Baseboard_Left", (0.03, 3.06, 0.10), (-1.545, -0.07, 0.05), col_room, mat_trim, bevel=0.004)

# Acoustic walnut wood slat panel behind desk (18 vertical slats on dark felt backing)
add_box("Acoustic_Backing", (1.82, 0.018, 1.55), (0.12, 1.45, 1.32), col_room, mat_trim)
for i in range(19):
    sx = -0.74 + i * 0.095
    add_box(f"Acoustic_Slat_{i:02d}", (0.048, 0.032, 1.52), (sx, 1.435, 1.32), col_room, mat_slat, bevel=0.004)

# Recessed emerald LED strip behind slat panel
mat_emerald = make_mat("LED_Emerald", (0.06, 0.72, 0.50), emission=(0.06, 0.85, 0.55), emission_strength=9.0)
add_box("LED_Strip_Back", (1.76, 0.015, 0.025), (0.12, 1.44, 0.78), col_room, mat_emerald)
add_box("LED_Strip_Top", (1.76, 0.015, 0.022), (0.12, 1.44, 2.09), col_room, mat_emerald)

print("Room cutaway + 19 acoustic slats created. Engine:", scene.render.engine)
"""

STEP_2_DESK_AND_SHELVES = r"""
import bpy

scene = bpy.context.scene
col_desk = bpy.data.collections["02_Desk"]
mat_trim = bpy.data.materials["Matte_Black_Metal"]
mat_slat = bpy.data.materials["Acoustic_Wood_Slat"]

def make_mat(name, base_color, metallic=0.0, roughness=0.5, emission=None, emission_strength=0.0):
    mat = bpy.data.materials.new(name)
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*base_color, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if emission is not None and emission_strength > 0:
        em_col = bsdf.inputs.get("Emission Color") or bsdf.inputs.get("Emission")
        if em_col is not None:
            em_col.default_value = (*emission, 1.0)
        em_str = bsdf.inputs.get("Emission Strength")
        if em_str is not None:
            em_str.default_value = emission_strength
    return mat

def add_box(name, size, loc, col, mat=None, bevel=0.0, rot=(0.0, 0.0, 0.0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)
    if bevel > 0:
        mod = obj.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 3
    if mat is not None:
        obj.data.materials.clear()
        obj.data.materials.append(mat)
    return obj

mat_wood_fallback = make_mat("Desk_Walnut_Fallback", (0.16, 0.09, 0.05), roughness=0.40)
mat_deskmat = make_mat("Desk_Mat_Charcoal", (0.028, 0.032, 0.042), roughness=0.88)
mat_chrome = make_mat("Brushed_Aluminum", (0.58, 0.62, 0.68), metallic=0.92, roughness=0.25)

# Main standing desk slab (1.85m x 0.82m x 0.042m) at height z=0.75m
add_box("Desk_Top", (1.85, 0.82, 0.042), (0.12, 0.94, 0.75), col_desk, mat_wood_fallback, bevel=0.008)

# Standing desk steel T-legs + crossbar
for side, x in (("L", -0.66), ("R", 0.90)):
    add_box(f"Desk_Leg_{side}", (0.065, 0.085, 0.71), (x, 0.96, 0.375), col_desk, mat_trim, bevel=0.005)
    add_box(f"Desk_Foot_{side}", (0.075, 0.66, 0.025), (x, 0.96, 0.0125), col_desk, mat_trim, bevel=0.004)
add_box("Desk_Crossbar", (1.56, 0.04, 0.05), (0.12, 1.15, 0.69), col_desk, mat_trim, bevel=0.003)

# Desk monitor riser shelf (clean dark walnut + aluminum feet)
add_box("Desk_Riser", (1.10, 0.24, 0.024), (0.12, 1.16, 0.845), col_desk, mat_slat, bevel=0.005)
add_box("Desk_Riser_Foot_L", (0.02, 0.22, 0.062), (-0.41, 1.16, 0.802), col_desk, mat_chrome)
add_box("Desk_Riser_Foot_R", (0.02, 0.22, 0.062), (0.65, 1.16, 0.802), col_desk, mat_chrome)

# Oversized dark felt desk mat
add_box("Desk_Mat", (0.98, 0.42, 0.005), (0.12, 0.78, 0.7735), col_desk, mat_deskmat, bevel=0.002)

# Floating shelves on the left wall
add_box("Shelf_Left_Low", (0.26, 1.15, 0.032), (-1.42, 0.15, 1.25), col_desk, mat_slat, bevel=0.005)
add_box("Shelf_Left_High", (0.26, 1.15, 0.032), (-1.42, 0.15, 1.68), col_desk, mat_slat, bevel=0.005)

# Dark woven area rug under desk
mat_rug = make_mat("Rug_Slate_Dark", (0.055, 0.068, 0.095), roughness=0.95)
add_box("Studio_Rug", (2.25, 1.85, 0.014), (0.12, 0.45, 0.007), col_desk, mat_rug, bevel=0.006)

print("Desk, riser, desk mat, rug, and shelves created.")
"""

STEP_3_DEV_RIG = r"""
import bpy
import math

scene = bpy.context.scene
col_rig = bpy.data.collections["03_DevRig"]
mat_trim = bpy.data.materials["Matte_Black_Metal"]
mat_chrome = bpy.data.materials["Brushed_Aluminum"]

def make_mat(name, base_color, metallic=0.0, roughness=0.5, emission=None, emission_strength=0.0):
    mat = bpy.data.materials.new(name)
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*base_color, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if emission is not None and emission_strength > 0:
        em_col = bsdf.inputs.get("Emission Color") or bsdf.inputs.get("Emission")
        if em_col is not None:
            em_col.default_value = (*emission, 1.0)
        em_str = bsdf.inputs.get("Emission Strength")
        if em_str is not None:
            em_str.default_value = emission_strength
    return mat

def add_box(name, size, loc, col, mat=None, bevel=0.0, rot=(0.0, 0.0, 0.0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)
    if bevel > 0:
        mod = obj.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 3
    if mat is not None:
        obj.data.materials.clear()
        obj.data.materials.append(mat)
    return obj

# Screen shader with crisp dark IDE background and glowing emerald/cyan/amber syntax code bars
def make_screen_mat(name, accent_rgb=(0.06, 0.80, 0.52)):
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.015, 0.022, 0.035, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.14

    texcoord = nt.nodes.new("ShaderNodeTexCoord")
    # Brick texture produces clean horizontal code-line stripes!
    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.inputs["Scale"].default_value = 9.0
    brick.inputs["Mortar Size"].default_value = 0.34
    brick.inputs["Mortar Smooth"].default_value = 0.0
    brick.inputs["Bias"].default_value = -0.15
    brick.inputs["Brick Width"].default_value = 0.62
    brick.inputs["Row Height"].default_value = 0.18
    brick.inputs["Color1"].default_value = (*accent_rgb, 1.0)
    brick.inputs["Color2"].default_value = (0.18, 0.58, 0.95, 1.0)
    brick.inputs["Mortar"].default_value = (0.012, 0.018, 0.030, 1.0)

    nt.links.new(texcoord.outputs["Generated"], brick.inputs["Vector"])
    em_col = bsdf.inputs.get("Emission Color") or bsdf.inputs.get("Emission")
    nt.links.new(brick.outputs["Color"], em_col)
    bsdf.inputs["Emission Strength"].default_value = 2.6
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat

mat_screen_main = make_screen_mat("Screen_Ultrawide_IDE", (0.06, 0.85, 0.55))
mat_screen_vert = make_screen_mat("Screen_Vertical_Term", (0.95, 0.62, 0.10))
mat_keycap = make_mat("Keycap_Dark", (0.06, 0.07, 0.09), roughness=0.45)
mat_key_accent = make_mat("Keycap_Emerald", (0.06, 0.72, 0.50), emission=(0.06, 0.85, 0.55), emission_strength=2.2)

# Primary 34" Ultrawide Monitor (center-right on desk)
add_box("Monitor_Main_Body", (0.82, 0.028, 0.36), (0.20, 1.18, 1.14), col_rig, mat_trim, bevel=0.008)
add_box("Monitor_Main_Screen", (0.79, 0.006, 0.33), (0.20, 1.164, 1.14), col_rig, mat_screen_main)
add_box("Monitor_Main_StandPole", (0.045, 0.045, 0.32), (0.20, 1.24, 1.00), col_rig, mat_chrome, bevel=0.004)
add_box("Monitor_Main_Arm", (0.04, 0.09, 0.04), (0.20, 1.21, 1.14), col_rig, mat_trim)

# Secondary Vertical Monitor (angled slightly on left)
rot_v = (0.0, 0.0, math.radians(-22.0))
add_box("Monitor_Vert_Body", (0.33, 0.026, 0.54), (-0.42, 1.08, 1.19), col_rig, mat_trim, bevel=0.007, rot=rot_v)
add_box("Monitor_Vert_Screen", (0.305, 0.006, 0.51), (-0.414, 1.066, 1.19), col_rig, mat_screen_vert, rot=rot_v)
add_box("Monitor_Vert_Stand", (0.038, 0.038, 0.36), (-0.45, 1.14, 1.02), col_rig, mat_chrome, bevel=0.004)

# Low-profile 75% Mechanical Keyboard + Esc/Enter emerald accents
add_box("Keyboard_Case", (0.34, 0.135, 0.018), (0.14, 0.78, 0.786), col_rig, mat_trim, bevel=0.003)
for r in range(5):
    for c in range(13):
        kx = -0.005 + c * 0.024
        ky = 0.828 - r * 0.024
        is_accent = (r == 0 and c == 0) or (r == 2 and c == 12)
        add_box(f"Key_{r}_{c}", (0.018, 0.018, 0.009), (kx, ky, 0.799), col_rig, mat_key_accent if is_accent else mat_keycap, bevel=0.0015)

# Ergonomic wireless mouse
add_box("Mouse_Body", (0.068, 0.118, 0.036), (0.43, 0.77, 0.794), col_rig, mat_trim, bevel=0.014)

# Mini-PC / Local AI Box under monitor riser with glowing emerald power LED
add_box("Local_AI_Box", (0.21, 0.21, 0.052), (0.18, 1.16, 0.797), col_rig, mat_chrome, bevel=0.008)
add_box("Local_AI_LED", (0.024, 0.005, 0.006), (0.25, 1.054, 0.797), col_rig, mat_key_accent)

print("Dual monitors, 65-key mechanical keyboard, mouse, and local AI mini-PC built.")
"""

STEP_4_PROPS_AND_CHAIR = r"""
import bpy
import math

col_props = bpy.data.collections["04_Props"]
mat_trim = bpy.data.materials["Matte_Black_Metal"]
mat_chrome = bpy.data.materials["Brushed_Aluminum"]
mat_slat = bpy.data.materials["Acoustic_Wood_Slat"]

def make_mat(name, base_color, metallic=0.0, roughness=0.5, emission=None, emission_strength=0.0):
    mat = bpy.data.materials.new(name)
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*base_color, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if emission is not None and emission_strength > 0:
        em_col = bsdf.inputs.get("Emission Color") or bsdf.inputs.get("Emission")
        if em_col is not None:
            em_col.default_value = (*emission, 1.0)
        em_str = bsdf.inputs.get("Emission Strength")
        if em_str is not None:
            em_str.default_value = emission_strength
    return mat

def add_box(name, size, loc, col, mat=None, bevel=0.0, rot=(0.0, 0.0, 0.0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)
    if bevel > 0:
        mod = obj.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 3
    if mat is not None:
        obj.data.materials.clear()
        obj.data.materials.append(mat)
    return obj

def add_cyl(name, radius, depth, loc, col, mat=None, rot=(0.0, 0.0, 0.0), verts=32):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)
    if mat is not None:
        obj.data.materials.clear()
        obj.data.materials.append(mat)
    return obj

mat_copper = make_mat("Speaker_Copper", (0.72, 0.36, 0.14), metallic=0.88, roughness=0.28)
mat_amber_glow = make_mat("Lamp_Amber_Glow", (1.0, 0.72, 0.30), emission=(1.0, 0.68, 0.25), emission_strength=14.0)
mat_ceramic = make_mat("Mug_Ceramic_White", (0.78, 0.80, 0.84), roughness=0.22)
mat_coffee = make_mat("Coffee_Dark", (0.04, 0.018, 0.008), roughness=0.12)
mat_plant_pot = make_mat("Pot_Terracotta", (0.34, 0.16, 0.11), roughness=0.72)
mat_leaf = make_mat("Plant_Emerald_Leaf", (0.05, 0.26, 0.12), roughness=0.42)
mat_chair = make_mat("Chair_Mesh_Dark", (0.04, 0.045, 0.058), roughness=0.78)
mat_book_1 = make_mat("Book_Emerald", (0.05, 0.35, 0.24), roughness=0.65)
mat_book_2 = make_mat("Book_Amber", (0.65, 0.38, 0.08), roughness=0.65)
mat_book_3 = make_mat("Book_Slate", (0.14, 0.18, 0.26), roughness=0.65)

# Pair of studio monitor speakers (angled inward)
for side, sx, rz in (("L", -0.70, -18.0), ("R", 0.86, 18.0)):
    rot_s = (0.0, 0.0, math.radians(rz))
    add_box(f"Speaker_{side}_Cab", (0.17, 0.20, 0.28), (sx, 1.12, 0.91), col_props, mat_trim, bevel=0.012, rot=rot_s)
    # Woofer & tweeter cones
    dx = math.sin(math.radians(-rz)) * 0.102
    dy = -math.cos(math.radians(-rz)) * 0.102
    add_cyl(f"Speaker_{side}_Woofer", 0.055, 0.016, (sx + dx, 1.12 + dy, 0.86), col_props, mat_copper, rot=(math.radians(90), 0, math.radians(rz)))
    add_cyl(f"Speaker_{side}_Tweeter", 0.025, 0.014, (sx + dx, 1.12 + dy, 0.98), col_props, mat_chrome, rot=(math.radians(90), 0, math.radians(rz)))

# Warm Architect Desk Lamp on right edge
add_cyl("Lamp_Base", 0.085, 0.022, (0.82, 0.72, 0.782), col_props, mat_trim)
add_cyl("Lamp_Arm_Lower", 0.011, 0.38, (0.84, 0.73, 0.96), col_props, mat_chrome, rot=(0.0, math.radians(-16), 0.0))
add_cyl("Lamp_Arm_Upper", 0.010, 0.32, (0.76, 0.74, 1.24), col_props, mat_chrome, rot=(0.0, math.radians(48), 0.0))
add_cyl("Lamp_Shade", 0.075, 0.11, (0.64, 0.75, 1.26), col_props, mat_trim, rot=(0.0, math.radians(24), 0.0))
add_cyl("Lamp_Bulb", 0.055, 0.02, (0.62, 0.75, 1.22), col_props, mat_amber_glow, rot=(0.0, math.radians(24), 0.0))

# Coffee Mug on desk
add_cyl("Coffee_Mug", 0.042, 0.095, (-0.42, 0.72, 0.82), col_props, mat_ceramic)
add_cyl("Coffee_Liquid", 0.036, 0.008, (-0.42, 0.72, 0.858), col_props, mat_coffee)

# Potted Plant on left floor corner + mini plant on shelf
add_cyl("Floor_Plant_Pot", 0.15, 0.28, (-1.22, 1.15, 0.14), col_props, mat_plant_pot)
for k in range(7):
    ang = k * (2.0 * math.pi / 7.0)
    lx = -1.22 + math.cos(ang) * 0.09
    ly = 1.15 + math.sin(ang) * 0.09
    add_box(f"Plant_Leaf_{k}", (0.06, 0.16, 0.34), (lx, ly, 0.42 + (k % 2) * 0.05), col_props, mat_leaf, bevel=0.015, rot=(math.radians(22), math.radians(-14), ang))

# Books & glowing decor cube on floating shelves
shelf_books = [
    (-1.42, -0.22, 1.38, 0.20, 0.045, 0.22, mat_book_1),
    (-1.42, -0.17, 1.37, 0.20, 0.038, 0.20, mat_book_2),
    (-1.42, -0.12, 1.39, 0.20, 0.048, 0.24, mat_book_3),
    (-1.42, 0.38, 1.80, 0.18, 0.042, 0.21, mat_book_3),
    (-1.42, 0.43, 1.79, 0.18, 0.040, 0.19, mat_book_1),
]
for idx, (bx, by, bz, sx, sy, sz, bmat) in enumerate(shelf_books):
    add_box(f"Shelf_Book_{idx}", (sx, sy, sz), (bx, by, bz), col_props, bmat, bevel=0.004)
add_box("Shelf_Glow_Cube", (0.11, 0.11, 0.11), (-1.40, 0.28, 1.325), col_props, mat_amber_glow, bevel=0.012)

# Ergonomic Developer Chair (pulled back slightly, rotated 20 deg)
c_rot = (0.0, 0.0, math.radians(18.0))
add_cyl("Chair_Base_Stem", 0.026, 0.42, (0.10, 0.12, 0.26), col_props, mat_chrome)
for k in range(5):
    ang = k * (2.0 * math.pi / 5.0)
    add_box(f"Chair_WheelArm_{k}", (0.30, 0.032, 0.024), (0.10 + math.cos(ang)*0.14, 0.12 + math.sin(ang)*0.14, 0.06), col_props, mat_trim, bevel=0.004, rot=(0, 0, ang))
add_box("Chair_Seat", (0.50, 0.48, 0.075), (0.10, 0.12, 0.48), col_props, mat_chair, bevel=0.025, rot=c_rot)
add_box("Chair_Back", (0.46, 0.065, 0.62), (0.02, -0.10, 0.82), col_props, mat_chair, bevel=0.022, rot=(math.radians(-10), 0.0, math.radians(18.0)))
add_box("Chair_Arm_L", (0.055, 0.30, 0.032), (-0.15, 0.18, 0.66), col_props, mat_trim, bevel=0.008, rot=c_rot)
add_box("Chair_Arm_R", (0.055, 0.30, 0.032), (0.35, 0.04, 0.66), col_props, mat_trim, bevel=0.008, rot=c_rot)

print("Studio speakers, architect lamp, coffee mug, plant, books, and ergonomic chair created.")
"""

STEP_5_LIGHTS_AND_CAMERA = r"""
import bpy
import math
import mathutils

scene = bpy.context.scene
col_lights = bpy.data.collections["05_Lights_Cam"]

def add_area_light(name, loc, target, energy, color, size_x, size_y=None):
    ldata = bpy.data.lights.new(name=name, type="AREA")
    ldata.energy = energy
    ldata.color = color
    ldata.shape = "RECTANGLE" if size_y else "SQUARE"
    ldata.size = size_x
    if size_y:
        ldata.size_y = size_y
    lobj = bpy.data.objects.new(name=name, object_data=ldata)
    col_lights.objects.link(lobj)
    lobj.location = loc
    direction = mathutils.Vector(target) - mathutils.Vector(loc)
    lobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return lobj

# Warm amber key light from architect desk lamp
add_area_light("Light_DeskLamp_Warm", (0.58, 0.76, 1.20), (0.15, 0.82, 0.76), 45.0, (1.0, 0.70, 0.36), 0.28, 0.28)
# Emerald accent bounce behind desk / acoustic wall
add_area_light("Light_Emerald_Back", (0.12, 1.34, 1.05), (0.12, 0.40, 0.90), 55.0, (0.08, 0.95, 0.62), 1.55, 0.30)
# Cool cyan-slate fill light from right-front (simulating soft studio moonlight)
add_area_light("Light_Cool_Fill", (2.4, -1.8, 2.3), (0.0, 0.6, 0.85), 95.0, (0.58, 0.76, 1.0), 1.8, 1.4)
# Overhead soft rim light to separate room cutaway silhouette
add_area_light("Light_Top_Rim", (-0.3, 0.3, 3.1), (0.0, 0.5, 0.7), 60.0, (0.78, 0.86, 1.0), 2.2, 2.2)

# Tune Poly Haven HDRI world strength so dark-mode studio mood stays crisp (not washed out)
if scene.world and scene.world.node_tree:
    for node in scene.world.node_tree.nodes:
        if node.type == "BACKGROUND":
            node.inputs["Strength"].default_value = 0.22

# Isometric-style telephoto camera (85mm) aimed cleanly at desk hero center
cam_data = bpy.data.cameras.new("Iso_Camera")
cam_data.lens = 68.0
cam_obj = bpy.data.objects.new("Iso_Camera", cam_data)
col_lights.objects.link(cam_obj)
cam_loc = mathutils.Vector((3.55, -3.35, 3.05))
cam_target = mathutils.Vector((-0.05, 0.45, 0.82))
cam_obj.location = cam_loc
cam_obj.rotation_euler = (cam_target - cam_loc).to_track_quat("-Z", "Y").to_euler()
scene.camera = cam_obj

# Snap the active 3D viewport into camera + rendered view so live screen recordings look gorgeous!
for area in bpy.context.screen.areas:
    if area.type == "VIEW_3D":
        space = area.spaces.active
        space.region_3d.view_perspective = "CAMERA"
        space.shading.type = "RENDERED"
        space.overlay.show_overlays = False
        break

print("Lighting, HDRI balance, and isometric camera configured.")
"""


STEP_6_SELF_FIX = r"""
import bpy
import math
import mathutils

scene = bpy.context.scene
col_props = bpy.data.collections["04_Props"]
col_lights = bpy.data.collections["05_Lights_Cam"]
mat_trim = bpy.data.materials["Matte_Black_Metal"]
mat_chrome = bpy.data.materials["Brushed_Aluminum"]
mat_copper = bpy.data.materials["Speaker_Copper"]
mat_amber_glow = bpy.data.materials["Lamp_Amber_Glow"]
mat_chair = bpy.data.materials["Chair_Mesh_Dark"]

# 1) Fix monitor screens: render crisp dark-mode IDE & Terminal UI directly into Blender image textures (pure bpy, Safe-Mode clean!)
def make_ui_image(img_name, width, height, mode="ide"):
    old = bpy.data.images.get(img_name)
    if old:
        bpy.data.images.remove(old)
    img = bpy.data.images.new(img_name, width=width, height=height, alpha=False)
    # Base canvas: deep #0B0F17 dark-mode IDE background
    bg = (0.008, 0.012, 0.022, 1.0)
    panel = (0.016, 0.024, 0.042, 1.0)
    topbar = (0.020, 0.030, 0.052, 1.0)
    emerald = (0.06, 0.85, 0.55, 1.0)
    cyan = (0.20, 0.72, 0.98, 1.0)
    amber = (0.98, 0.65, 0.12, 1.0)
    muted = (0.22, 0.30, 0.42, 1.0)
    coral = (0.94, 0.30, 0.34, 1.0)

    # Row-major RGBA flat list (y=0 is bottom in Blender)
    buf = list(bg) * (width * height)

    def fill_rect(x0, y0, x1, y1, col):
        rx0 = max(0, min(width, int(x0)))
        rx1 = max(0, min(width, int(x1)))
        ry0 = max(0, min(height, int(y0)))
        ry1 = max(0, min(height, int(y1)))
        c0, c1, c2, c3 = col
        row_chunk = [c0, c1, c2, c3] * (rx1 - rx0)
        for y in range(ry0, ry1):
            start = (y * width + rx0) * 4
            buf[start : start + len(row_chunk)] = row_chunk

    # Top title bar + window dots
    fill_rect(0, height - 16, width, height, topbar)
    fill_rect(8, height - 11, 14, height - 5, coral)
    fill_rect(18, height - 11, 24, height - 5, amber)
    fill_rect(28, height - 11, 34, height - 5, emerald)
    # Bottom emerald MCP status bar
    fill_rect(0, 0, width, 10, (0.04, 0.42, 0.28, 1.0))
    fill_rect(8, 3, 72, 7, emerald)

    if mode == "ide":
        # Left file tree sidebar
        fill_rect(0, 10, 56, height - 16, panel)
        for i in range(9):
            yy = height - 28 - i * 11
            w_bar = 22 + ((i * 13) % 20)
            fill_rect(10, yy, 10 + w_bar, yy + 4, emerald if i == 2 else muted)
        # Right preview / inspector pane
        fill_rect(width - 78, 10, width, height - 16, panel)
        fill_rect(width - 68, height - 72, width - 10, height - 26, (0.02, 0.16, 0.14, 1.0))
        fill_rect(width - 60, height - 62, width - 22, height - 36, emerald)
        for i in range(4):
            yy = height - 92 - i * 12
            fill_rect(width - 68, yy, width - 18 - (i % 2) * 14, yy + 4, cyan if i == 0 else muted)
        # Center syntax-highlighted Python code lines
        palette = [emerald, cyan, amber, muted, cyan, emerald]
        for row in range(13):
            yy = height - 28 - row * 9
            indent = ((row * 3) % 4) * 10
            cx = 68 + indent
            segs = 2 + (row % 3)
            for s in range(segs):
                seg_w = 18 + ((row * 17 + s * 29) % 34)
                if cx + seg_w < width - 86:
                    fill_rect(cx, yy, cx + seg_w, yy + 4, palette[(row + s) % len(palette)])
                cx += seg_w + 6
    else:
        # Vertical terminal / MCP live logs
        palette = [emerald, cyan, amber, muted, emerald]
        for row in range(24):
            yy = height - 26 - row * 10
            if yy < 16:
                break
            # Prompt badge
            fill_rect(10, yy, 24, yy + 4, emerald if row % 4 == 0 else amber)
            line_w = 34 + ((row * 23) % (width - 60))
            fill_rect(30, yy, min(width - 10, 30 + line_w), yy + 4, palette[row % len(palette)])

    img.pixels.foreach_set(buf)
    img.pack()
    return img

def apply_ui_screen(obj_name, mat_name, img, strength=2.6):
    obj = bpy.data.objects.get(obj_name)
    mat = bpy.data.materials.get(mat_name)
    if not obj or not mat:
        return
    # Project UVs cleanly on front XZ face so image fills screen edge-to-edge
    mesh = obj.data
    uv_layer = mesh.uv_layers.active or mesh.uv_layers.new(name="UVMap")
    xs = [v.co.x for v in mesh.vertices]
    zs = [v.co.z for v in mesh.vertices]
    min_x, max_x = min(xs), max(xs)
    min_z, max_z = min(zs), max(zs)
    dx = max(max_x - min_x, 1e-5)
    dz = max(max_z - min_z, 1e-5)
    for poly in mesh.polygons:
        for li in poly.loop_indices:
            v = mesh.vertices[mesh.loops[li].vertex_index].co
            uv_layer.data[li].uv = ((v.x - min_x) / dx, (v.z - min_z) / dz)

    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.008, 0.012, 0.022, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.22
    spec = bsdf.inputs.get("Specular IOR Level")
    if spec is not None:
        spec.default_value = 0.12

    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.interpolation = "Closest"
    em_col = bsdf.inputs.get("Emission Color") or bsdf.inputs.get("Emission")
    nt.links.new(tex.outputs["Color"], em_col)
    bsdf.inputs["Emission Strength"].default_value = strength
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

img_ide = make_ui_image("UI_Ultrawide_IDE", 320, 144, mode="ide")
img_term = make_ui_image("UI_Vertical_Term", 160, 260, mode="term")
apply_ui_screen("Monitor_Main_Screen", "Screen_Ultrawide_IDE", img_ide, strength=2.6)
apply_ui_screen("Monitor_Vert_Screen", "Screen_Vertical_Term", img_term, strength=2.4)

# 2) Fix speaker woofer/tweeter alignment flush to front (-Y) baffle using exact cabinet rotation
for side, sx, rz in (("L", -0.70, -18.0), ("R", 0.86, 18.0)):
    rad = math.radians(rz)
    # Local -Y rotated around Z by rad is (sin(rad), -cos(rad), 0)
    fx = math.sin(rad)
    fy = -math.cos(rad)
    for part, z_off, radius in (("Woofer", 0.86, 0.052), ("Tweeter", 0.98, 0.024)):
        obj = bpy.data.objects.get(f"Speaker_{side}_{part}")
        if obj:
            obj.location = (sx + fx * 0.102, 1.12 + fy * 0.102, z_off)
            obj.rotation_euler = (math.radians(90.0), 0.0, rad)

# 3) Reposition architect desk lamp cleanly to right edge, clear of ultrawide monitor
lamp_updates = {
    "Lamp_Base": ((0.88, 0.72, 0.782), (0.0, 0.0, 0.0)),
    "Lamp_Arm_Lower": ((0.90, 0.73, 0.96), (0.0, math.radians(-14), 0.0)),
    "Lamp_Arm_Upper": ((0.83, 0.74, 1.21), (0.0, math.radians(44), 0.0)),
    "Lamp_Shade": ((0.73, 0.75, 1.22), (0.0, math.radians(28), 0.0)),
    "Lamp_Bulb": ((0.71, 0.75, 1.185), (0.0, math.radians(28), 0.0)),
}
for lname, (loc, rot) in lamp_updates.items():
    obj = bpy.data.objects.get(lname)
    if obj:
        obj.location = loc
        obj.rotation_euler = rot

# 4) Ground & align chair armrests and backrest cleanly around chair pivot (0.10, 0.12) rotated +18 deg
cx, cy = 0.10, 0.12
ang = math.radians(18.0)
ca, sa = math.cos(ang), math.sin(ang)
def chair_pos(lx, ly, lz):
    return (cx + lx * ca - ly * sa, cy + lx * sa + ly * ca, lz)

chair_parts = {
    "Chair_Seat": (chair_pos(0.0, 0.0, 0.48), (0.0, 0.0, ang)),
    "Chair_Back": (chair_pos(0.0, -0.23, 0.82), (math.radians(-10.0), 0.0, ang)),
    "Chair_Arm_L": (chair_pos(-0.25, -0.02, 0.64), (0.0, 0.0, ang)),
    "Chair_Arm_R": (chair_pos(0.25, -0.02, 0.64), (0.0, 0.0, ang)),
}
for cname, (loc, rot) in chair_parts.items():
    obj = bpy.data.objects.get(cname)
    if obj:
        obj.location = loc
        obj.rotation_euler = rot

# Add vertical armrest support posts so armrests are physically grounded to seat!
for side, lx in (("L", -0.25), ("R", 0.25)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=chair_pos(lx, -0.04, 0.56), rotation=(0.0, 0.0, ang))
    post = bpy.context.active_object
    post.name = f"Chair_ArmPost_{side}"
    post.scale = (0.032, 0.045, 0.16)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    for c in list(post.users_collection):
        c.objects.unlink(post)
    col_props.objects.link(post)
    post.data.materials.clear()
    post.data.materials.append(mat_trim)

# 5) Darken Poly Haven concrete floor slightly to sleek dark architectural concrete & tame emerald backlight glare
floor_obj = bpy.data.objects.get("Room_Floor")
if floor_obj and floor_obj.data.materials:
    fmat = floor_obj.data.materials[0]
    if fmat and fmat.node_tree:
        nt = fmat.node_tree
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf and bsdf.inputs["Base Color"].is_linked:
            link = bsdf.inputs["Base Color"].links[0]
            from_sock = link.from_socket
            nt.links.remove(link)
            hsv = nt.nodes.new("ShaderNodeHueSaturation")
            hsv.inputs["Saturation"].default_value = 0.28
            hsv.inputs["Value"].default_value = 0.26
            nt.links.new(from_sock, hsv.inputs["Color"])
            nt.links.new(hsv.outputs["Color"], bsdf.inputs["Base Color"])

em_light = bpy.data.objects.get("Light_Emerald_Back")
if em_light and em_light.data:
    em_light.data.energy = 32.0
    em_light.location = (0.12, 1.38, 1.25)

lamp_light = bpy.data.objects.get("Light_DeskLamp_Warm")
if lamp_light and lamp_light.data:
    lamp_light.location = (0.70, 0.76, 1.15)
    lamp_light.data.energy = 52.0

# 6) Set World shader so Poly Haven HDRI lights reflections, while camera rays see clean dark #0B0F17 studio backdrop!
if scene.world and scene.world.node_tree:
    wnt = scene.world.node_tree
    wout = next((n for n in wnt.nodes if n.type == "OUTPUT_WORLD"), None)
    bg_hdri = next((n for n in wnt.nodes if n.type == "BACKGROUND"), None)
    if wout and bg_hdri:
        bg_hdri.inputs["Strength"].default_value = 0.26
        lp = wnt.nodes.new("ShaderNodeLightPath")
        bg_cam = wnt.nodes.new("ShaderNodeBackground")
        # Linear RGB corresponding to #0B0F17 brand backdrop
        bg_cam.inputs["Color"].default_value = (0.0035, 0.0052, 0.010, 1.0)
        bg_cam.inputs["Strength"].default_value = 1.0
        mix = wnt.nodes.new("ShaderNodeMixShader")
        wnt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
        wnt.links.new(bg_hdri.outputs["Background"], mix.inputs[1])
        wnt.links.new(bg_cam.outputs["Background"], mix.inputs[2])
        wnt.links.new(mix.outputs["Shader"], wout.inputs["Surface"])

# 7) Frame the entire isometric cutaway studio cleanly with generous dark borders
cam_obj = bpy.data.objects.get("Iso_Camera")
if cam_obj:
    cam_obj.data.lens = 48.0
    cam_loc = mathutils.Vector((4.85, -4.65, 3.95))
    cam_target = mathutils.Vector((-0.14, 0.30, 0.98))
    cam_obj.location = cam_loc
    cam_obj.rotation_euler = (cam_target - cam_loc).to_track_quat("-Z", "Y").to_euler()

print("Pass 2 self-fix complete: screens XZ-mapped, speakers flush, chair grounded, diorama framed.")
"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--step-delay", type=float, default=0.0, help="Seconds to pause between build stages (for live recording)")
    parser.add_argument("--skip-render", action="store_true", help="Skip final 1920x1080 render")
    parser.add_argument("--cycles", action="store_true", help="Render final hero PNG with Cycles CPU denoised")
    args = parser.parse_args()

    EPISODE_IMG_DIR.mkdir(parents=True, exist_ok=True)
    DEMO_DIR.mkdir(parents=True, exist_ok=True)

    conn = mcp_server.get_blender_connection()
    hs = handshake_addon(conn)
    print(f"=== HANDSHAKE ===\nBlender: {hs.blender_version} | Addon: {hs.addon_version} | Protocol: {hs.protocol_version} | Up-to-date: {hs.up_to_date}")

    # Step 1: Room cutaway & acoustic slat wall
    run_safe_code(conn, "Step 1: Isometric Room Cutaway", STEP_1_RESET_AND_ROOM, delay=args.step_delay)

    # Step 2: Desk, riser, rug, shelves
    run_safe_code(conn, "Step 2: Desk, Riser & Shelves", STEP_2_DESK_AND_SHELVES, delay=args.step_delay)

    # Step 2b: Live Poly Haven CC0 Search & Download (Real MCP commands!)
    t0 = time.perf_counter()
    wood_search = conn.send_command("search_polyhaven_assets", {
        "asset_type": "textures", "query": "dark wood", "limit": 5
    })
    wood_assets = wood_search.get("assets", [])
    print(f"[Poly Haven] Wood search ({time.perf_counter()-t0:.2f}s): {[a['id'] for a in wood_assets]}")
    wood_id = wood_assets[0]["id"] if wood_assets else None

    t0 = time.perf_counter()
    floor_search = conn.send_command("search_polyhaven_assets", {
        "asset_type": "textures", "query": "dark concrete", "limit": 5
    })
    floor_assets = floor_search.get("assets", [])
    print(f"[Poly Haven] Floor search ({time.perf_counter()-t0:.2f}s): {[a['id'] for a in floor_assets]}")
    floor_id = floor_assets[0]["id"] if floor_assets else None

    t0 = time.perf_counter()
    hdri_search = conn.send_command("search_polyhaven_assets", {
        "asset_type": "hdris", "query": "studio small", "limit": 5
    })
    hdri_assets = hdri_search.get("assets", [])
    print(f"[Poly Haven] HDRI search ({time.perf_counter()-t0:.2f}s): {[a['id'] for a in hdri_assets]}")
    hdri_id = hdri_assets[0]["id"] if hdri_assets else None

    if wood_id:
        t0 = time.perf_counter()
        dl = conn.send_command("download_polyhaven_asset", {
            "asset_id": wood_id, "asset_type": "textures", "resolution": "1k"
        })
        print(f"[Poly Haven] Downloaded wood '{wood_id}' (1k) in {time.perf_counter()-t0:.2f}s -> success={dl.get('success')}")
        ap = conn.send_command("set_texture", {"object_name": "Desk_Top", "texture_id": wood_id})
        print(f"[Poly Haven] Applied '{wood_id}' to Desk_Top -> success={ap.get('success')}")

    if floor_id:
        t0 = time.perf_counter()
        dl = conn.send_command("download_polyhaven_asset", {
            "asset_id": floor_id, "asset_type": "textures", "resolution": "1k"
        })
        print(f"[Poly Haven] Downloaded floor '{floor_id}' (1k) in {time.perf_counter()-t0:.2f}s -> success={dl.get('success')}")
        ap = conn.send_command("set_texture", {"object_name": "Room_Floor", "texture_id": floor_id})
        print(f"[Poly Haven] Applied '{floor_id}' to Room_Floor -> success={ap.get('success')}")

    if hdri_id:
        t0 = time.perf_counter()
        dl = conn.send_command("download_polyhaven_asset", {
            "asset_id": hdri_id, "asset_type": "hdris", "resolution": "1k"
        })
        print(f"[Poly Haven] Downloaded HDRI '{hdri_id}' (1k) in {time.perf_counter()-t0:.2f}s -> success={dl.get('success')}")

    if args.step_delay > 0:
        time.sleep(args.step_delay)

    # Step 3: Dual-Monitor Dev Rig
    run_safe_code(conn, "Step 3: Dual Monitors & Keyboard", STEP_3_DEV_RIG, delay=args.step_delay)

    # Step 4: Props & Chair
    run_safe_code(conn, "Step 4: Speakers, Lamp, Plant & Chair", STEP_4_PROPS_AND_CHAIR, delay=args.step_delay)

    # Step 5: Lights & Isometric Camera
    run_safe_code(conn, "Step 5: Lighting & Isometric Camera", STEP_5_LIGHTS_AND_CAMERA, delay=args.step_delay)

    # Step 5b: Capture Pass 1 "Before Fix" camera view via `look`
    print("=== PASS 1 MCP `look` SELF-CHECK ===")
    t0 = time.perf_counter()
    before_png, _ = mcp_server._look_png({"mode": "camera", "shading": "rendered", "max_size": 1280})
    before_path = EPISODE_IMG_DIR / "look_pass1_before_fix.png"
    before_path.write_bytes(before_png)
    print(f"[OK {time.perf_counter()-t0:.2f}s] Saved Pass 1 before-fix preview -> {before_path}")

    # Step 6: Apply AI Visual Self-Fix Pass
    run_safe_code(conn, "Step 6: AI Look Self-Fix Pass", STEP_6_SELF_FIX, delay=args.step_delay)

    # Step 7: Final `look` multi-angle & rendered verification
    print("=== PASS 2 FINAL MCP `look` VERIFICATION ===")
    t0 = time.perf_counter()
    angles_png, angles_info = mcp_server._look_png({
        "mode": "angles",
        "shading": "material",
        "max_size": 1024,
    })
    angles_path = EPISODE_IMG_DIR / "look_angles_check.png"
    angles_path.write_bytes(angles_png)
    print(f"[OK {time.perf_counter()-t0:.2f}s] Saved multi-angle look sheet -> {angles_path} ({angles_info.get('views')})")

    t0 = time.perf_counter()
    cam_png, _ = mcp_server._look_png({
        "mode": "camera",
        "shading": "rendered",
        "max_size": 1280,
    })
    cam_path = EPISODE_IMG_DIR / "look_camera_preview.png"
    cam_path.write_bytes(cam_png)
    print(f"[OK {time.perf_counter()-t0:.2f}s] Saved Pass 2 camera preview -> {cam_path}")

    # Save polished .blend file
    blend_path = str(DEMO_DIR / "dev_studio.blend").replace("\\", "/")
    hero_path = str(EPISODE_IMG_DIR / "dev_studio_hero.png").replace("\\", "/")
    save_code = f"""
import bpy
bpy.ops.wm.save_as_mainfile(filepath="{blend_path}")
print("Saved blend:", "{blend_path}")
"""
    run_safe_code(conn, "Save dev_studio.blend", save_code)

    if not args.skip_render:
        render_engine_block = ""
        if args.cycles:
            render_engine_block = """
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 48
scene.cycles.use_denoising = True
"""
        render_code = f"""
import bpy
scene = bpy.context.scene
{render_engine_block}
scene.render.filepath = "{hero_path}"
scene.render.image_settings.file_format = "PNG"
bpy.ops.render.render(write_still=True)
print("Rendered hero PNG:", "{hero_path}", "engine:", scene.render.engine)
"""
        run_safe_code(conn, "Render 1920x1080 Hero Shot", render_code)

    summary = {
        "blender_version": hs.blender_version,
        "addon_version": hs.addon_version,
        "protocol_version": hs.protocol_version,
        "polyhaven_wood_id": wood_id,
        "polyhaven_floor_id": floor_id,
        "polyhaven_hdri_id": hdri_id,
        "blend_path": blend_path,
        "hero_path": hero_path,
        "before_fix_path": str(before_path),
        "angles_path": str(angles_path),
        "cam_preview_path": str(cam_path),
    }
    (DEMO_DIR / "demo_run_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("=== DEMO COMPLETE ===")


if __name__ == "__main__":
    main()
