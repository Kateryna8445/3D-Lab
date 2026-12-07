import bpy, sys, os, math
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
MESH_DIR, OUT_DIR = argv[0], argv[1]
ONLY = argv[2] if len(argv) > 2 else None

JOBS = [
    ("Cross", "Ripple"),
    ("MandelbrotII", "Melt"),
    ("Mandelbrot", "Push"),
    ("Metallic Spiral", "Ripple"),
    ("Simple Triangle II", "Stretch"),
    ("Simple Triangle III", "Bend"),
    ("VolumeExample", "Mirror"),
    ("Hexahedral", "Melt"),
]

BLENDER_NAME = {
    "Ripple": "Displace (Rings)",
    "Melt": "Taper + Displace + Smooth",
    "Push": "Displace (Normal)",
    "Stretch": "SimpleDeform (Stretch)",
    "Bend": "SimpleDeform (Bend)",
    "Mirror": "Mirror",
}


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_mat(name, rgb, metal=0.3, rough=0.35):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    return m


def import_stl(path):
    before = set(bpy.data.objects)
    bpy.ops.wm.stl_import(filepath=path)
    obj = [o for o in bpy.data.objects if o not in before][0]
    # centre and normalise to ~2 units
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")
    obj.location = (0, 0, 0)
    s = 2.0 / max(obj.dimensions)
    obj.scale = (s, s, s)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    # heavy meshes: decimate so modifiers/render stay quick
    n = len(obj.data.polygons)
    if n > 400000:
        d = obj.modifiers.new("Decimate", "DECIMATE")
        d.ratio = 400000 / n
        bpy.ops.object.modifier_apply(modifier=d.name)
    bpy.ops.object.shade_smooth()
    obj.select_set(False)
    return obj


def add_modifier(obj, kind):
    if kind == "Ripple":
        tex = bpy.data.textures.new("RippleRings", "WOOD")
        tex.wood_type = "RINGS"
        tex.noise_basis_2 = "SIN"
        tex.turbulence = 0.0
        tex.noise_scale = 0.12
        m = obj.modifiers.new("Ripple (Displace Rings)", "DISPLACE")
        m.texture = tex
        m.texture_coords = "LOCAL"
        m.direction = "NORMAL"
        m.strength = 0.08
        m.mid_level = 0.5
    elif kind == "Push":
        m = obj.modifiers.new("Push (Displace)", "DISPLACE")
        m.direction = "NORMAL"
        m.strength = 0.12
        m.mid_level = 0.0
    elif kind == "Stretch":
        m = obj.modifiers.new("Stretch", "SIMPLE_DEFORM")
        m.deform_method = "STRETCH"
        m.factor = 0.6
        m.deform_axis = "Z"
    elif kind == "Bend":
        m = obj.modifiers.new("Bend", "SIMPLE_DEFORM")
        m.deform_method = "BEND"
        m.angle = math.radians(120)
        m.deform_axis = "Z"
    elif kind == "Mirror":
        e = bpy.data.objects.new("MirrorCenter", None)
        bpy.context.scene.collection.objects.link(e)
        obj.scale = (0.55, 0.55, 0.55)
        obj.location.x = 1.0
        e.location = obj.location + Vector((0.6, 0, 0))
        m = obj.modifiers.new("Mirror", "MIRROR")
        m.use_axis = (True, False, False)
        m.mirror_object = e
    elif kind == "Melt":
        t = obj.modifiers.new("Melt: Taper", "SIMPLE_DEFORM")
        t.deform_method = "TAPER"
        t.factor = -0.7
        t.deform_axis = "Z"
        tex = bpy.data.textures.new("MeltClouds", "CLOUDS")
        tex.noise_scale = 0.6
        d = obj.modifiers.new("Melt: Displace", "DISPLACE")
        d.texture = tex
        d.direction = "Z"
        d.strength = -0.35
        sm = obj.modifiers.new("Melt: Smooth", "SMOOTH")
        sm.factor = 0.8
        sm.iterations = 6


def text(body, loc, size=0.22):
    bpy.ops.object.text_add(location=loc, rotation=(math.radians(70), 0, 0))
    t = bpy.context.object
    t.data.body = body
    t.data.align_x = "CENTER"
    t.data.size = size
    t.data.materials.append(make_mat("txt", (0.95, 0.95, 0.95), 0, 0.5))
    return t


def scene_setup():
    sc = bpy.context.scene
    for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try:
            sc.render.engine = eng
            break
        except TypeError:
            pass
    sc.render.resolution_x = 1600
    sc.render.resolution_y = 900
    sc.render.film_transparent = False
    w = bpy.data.worlds.new("W")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.02, 0.02, 0.03, 1)
    sc.world = w
    cam_data = bpy.data.cameras.new("Cam")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = 6.8
    cam = bpy.data.objects.new("Camera", cam_data)
    sc.collection.objects.link(cam)
    cam.location = (0, -10, 4.5)
    direction = Vector((0, 0, 0)) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam
    for loc, en in (((4, -5, 6), 900), ((-5, -3, 3), 400), ((0, 5, 5), 300)):
        ld = bpy.data.lights.new("L", "AREA")
        ld.energy = en
        ld.size = 4
        lo = bpy.data.objects.new("Light", ld)
        lo.location = loc
        lo.rotation_euler = (Vector((0, 0, 0)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(lo)


for name, kind in JOBS:
    if ONLY and name != ONLY:
        continue
    reset()
    scene_setup()
    src = os.path.join(MESH_DIR, name + ".stl")
    orig = import_stl(src)
    orig.name = name + " (оригінал)"
    mod = orig.copy()
    mod.data = orig.data.copy()
    bpy.context.scene.collection.objects.link(mod)
    mod.name = name + " (" + kind + ")"
    orig.location.x = -1.6
    mod.location.x = 1.6
    orig.data.materials.append(make_mat("orig", (0.75, 0.55, 0.25)))
    mod.data.materials.clear()
    mod.data.materials.append(make_mat("mod", (0.2, 0.55, 0.85)))
    add_modifier(mod, kind)
    text("Оригінал", (-1.6, 0, -1.55))
    text(kind + "  →  " + BLENDER_NAME[kind], (1.6, 0, -1.55), 0.18)
    text(name, (0, 0, 1.45), 0.26)
    safe = name.replace(" ", "_")
    bpy.context.scene.render.filepath = os.path.join(OUT_DIR, "Лаб4_4.3_" + safe + "_" + kind + ".png")
    bpy.ops.render.render(write_still=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT_DIR, "Лаб4_4.3_" + safe + "_" + kind + ".blend"))
    print("DONE", name, kind, flush=True)
