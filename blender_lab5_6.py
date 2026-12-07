import bpy, bmesh, sys, os, math
from mathutils import Vector, Matrix

argv = sys.argv[sys.argv.index("--") + 1:]
OUT, WHICH = argv[0], argv[1]  # WHICH: lab5 | lab6

# ---------------- helpers ----------------

def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try:
            sc.render.engine = eng
            break
        except TypeError:
            pass
    sc.render.resolution_x, sc.render.resolution_y = 1600, 1000
    w = bpy.data.worlds.new("W"); w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.75, 0.78, 0.82, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.6
    sc.world = w
    cd = bpy.data.cameras.new("Cam"); cd.type = "ORTHO"
    cam = bpy.data.objects.new("Camera", cd); sc.collection.objects.link(cam); sc.camera = cam
    for loc, en in (((6, -8, 10), 1500), ((-8, -4, 5), 600), ((0, 8, 6), 500)):
        ld = bpy.data.lights.new("L", "AREA"); ld.energy = en; ld.size = 6
        lo = bpy.data.objects.new("Light", ld); lo.location = loc
        lo.rotation_euler = (-Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(lo)


def mat(name, rgb, rough=0.4, metal=0.0):
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    return m


def to_obj(bm, name, loc=(0, 0, 0), material=None, smooth_levels=0, wire=True):
    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me)
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    if material: me.materials.append(material)
    if smooth_levels:
        m = ob.modifiers.new("Subdivision (TurboSmooth)", "SUBSURF")
        m.levels = smooth_levels; m.render_levels = smooth_levels
        for p in me.polygons: p.use_smooth = True
    if wire:  # show polygon edges like "Edged Faces"
        w = ob.modifiers.new("Edges", "WIREFRAME")
        w.thickness = 0.025; w.use_replace = False; w.material_offset = 1
        me.materials.append(mat("edge", (0.15, 0.15, 0.18)))
    return ob


def label(body, loc, size=0.45):
    bpy.ops.object.text_add(location=loc, rotation=(math.radians(90), 0, 0))
    t = bpy.context.object; t.data.body = body; t.data.align_x = "CENTER"; t.data.size = size
    t.data.materials.append(mat("txt", (0.05, 0.05, 0.08)))


def face_toward(faces, d, filt=lambda f: True):
    d = Vector(d)
    c = [f for f in faces if f.is_valid and filt(f)]
    return max(c, key=lambda f: f.normal.dot(d))


def ext(bm, f, vec, scale=None, rot=None):
    r = bmesh.ops.extrude_discrete_faces(bm, faces=[f])
    nf = r["faces"][0]
    bmesh.ops.translate(bm, verts=nf.verts, vec=Vector(vec))
    c = nf.calc_center_median()
    if scale:
        bmesh.ops.scale(bm, vec=Vector(scale), space=Matrix.Translation(-c), verts=nf.verts)
    if rot:
        bmesh.ops.rotate(bm, cent=c, matrix=rot, verts=nf.verts)
    bm.normal_update()
    return nf


def render(path, cam_loc, target, ortho):
    cam = bpy.context.scene.camera
    cam.location = cam_loc; cam.data.ortho_scale = ortho
    cam.rotation_euler = (Vector(target) - Vector(cam_loc)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)

# ---------------- LAB 5: mug ----------------
R, H = 2.2389, 4.3681  # 3ds Max: Radius 22.389, Height 43.681 (units /10)


def mug(stage, flare=False):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=15, radius1=R, radius2=R, depth=H)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, H / 2))
    bm.normal_update()
    if stage < 2: return bm
    top = face_toward(bm.faces, (0, 0, 1))
    bmesh.ops.inset_individual(bm, faces=[top], thickness=0.22)          # Inset
    bm.normal_update()
    top = face_toward(bm.faces, (0, 0, 1), lambda f: f.calc_center_median().xy.length < 0.1)
    ext(bm, top, (0, 0, -4.0))                                            # Extrude -40
    if stage < 3: return bm
    for k in (0.15, 0.30, 0.62, 0.80):                                    # Connect (edge loops)
        geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
        bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0, 0, k * H), plane_no=(0, 0, 1))
    bm.normal_update()
    if stage < 4: return bm
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    outer = lambda lo, hi: (lambda f: f.calc_center_median().xy.length > R * 0.95 and lo * H < f.calc_center_median().z < hi * H)
    fu = face_toward(bm.faces, (1, 0, 0), outer(0.62, 0.80))
    fl = face_toward(bm.faces, (1, 0, 0), outer(0.15, 0.30))
    fu = ext(bm, fu, (0.7, 0, 0))                                         # Extrude 5 (handle stubs)
    fl = ext(bm, fl, (0.7, 0, 0))
    fu = ext(bm, fu, (0.55, 0, -0.25), rot=Matrix.Rotation(math.radians(90), 3, "Y"))   # vertices moved
    fl = ext(bm, fl, (0.55, 0, 0.25), rot=Matrix.Rotation(math.radians(-90), 3, "Y"))
    if stage < 5: return bm
    eu, el = list(fu.edges), list(fl.edges)
    bmesh.ops.delete(bm, geom=[fu, fl], context="FACES_ONLY")
    res = bmesh.ops.bridge_loops(bm, edges=eu + el)                       # Bridge
    side = [e for e in res["edges"] if abs(e.verts[0].co.z - e.verts[1].co.z) > 0.3]
    if side:
        bmesh.ops.subdivide_edges(bm, edges=side, cuts=2, use_grid_fill=True)
    if flare:                                                             # modified mug (fig. 3.16)
        for v in bm.verts:
            if v.co.z > 0.62 * H + 0.01 and v.co.x < R * 1.02 + 0.0:
                t = (v.co.z - 0.62 * H) / (0.38 * H)
                s = 1 + 0.55 * t * t
                v.co.x *= s; v.co.y *= s
            if v.co.z > 0.62 * H + 0.01 and v.co.x >= R * 1.02:
                pass
    return bm


def lab5():
    reset()
    M = mat("mug", (0.86, 0.80, 0.55), 0.35)
    names = ["1. Cylinder", "2. Inset + Extrude -40", "3. Connect (ребра)",
             "4. Extrude ручки", "5. Bridge", "6. TurboSmooth (Subdivision)"]
    xs = [-12, 0, 12]
    for i, nm in enumerate(names):
        st = i + 1
        bm = mug(min(st, 5))
        x, z = xs[i % 3], (0 if i >= 3 else 10)
        ob = to_obj(bm, nm, (x, 0, z), M, smooth_levels=2 if st == 6 else 0, wire=True)
        label(nm, (x + 1, -3, z - 1.2), 0.6)
    render(os.path.join(OUT, "Лаб5_етапи_кухоль.png"), (8, -40, 22), (0, 0, 7), 38)
    # final hero: smoothed mug + modified mug
    for ob in list(bpy.data.objects):
        if ob.type in ("MESH", "FONT"): bpy.data.objects.remove(ob)
    a = to_obj(mug(5), "Кухоль (згладжений)", (-4, 0, 0), M, 2, wire=False)
    b = to_obj(mug(5, flare=True), "Модифікований кухоль", (4.5, 0, 0), M, 2, wire=False)
    label("Кухоль (Editable Poly + TurboSmooth)", (-3.5, -3, 5.6), 0.45)
    label("Модифікований кухоль (рис. 3.16)", (5, -3, 5.6), 0.45)
    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, 0)); bpy.context.object.data.materials.append(mat("floor", (0.9, 0.9, 0.92)))
    render(os.path.join(OUT, "Лаб5_кухоль_результат.png"), (6, -26, 14), (0.5, 0, 2), 17)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "Лаб5_кухоль.blend"))

# ---------------- LAB 6: tube ----------------


def tube(stage):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=(6, 2, 2), verts=bm.verts)          # Box: square section 2x2, length 6
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, 1))
    bm.normal_update()
    if stage < 2: return bm
    f = face_toward(bm.faces, (-1, 0, 0))
    f = ext(bm, f, (-0.25, 0, 0), scale=(1, 0.45, 0.45))       # shoulder
    f = ext(bm, f, (-0.7, 0, 0), scale=(1, 0.95, 0.95))        # neck
    r = bmesh.ops.inset_individual(bm, faces=[f], thickness=0.12)
    bm.normal_update()
    f = face_toward(bm.faces, (-1, 0, 0), lambda q: q.calc_center_median().x < -3.5 and q.calc_area() < 0.3)
    ext(bm, f, (0.6, 0, 0))                                    # pushed inside (opening)
    if stage < 3: return bm
    geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0, 0, 0), plane_no=(1, 0, 0))   # Connect middle
    f = face_toward(bm.faces, (1, 0, 0))
    bmesh.ops.scale(bm, vec=(1, 1.15, 0.08), space=Matrix.Translation(-f.calc_center_median()), verts=f.verts)
    ext(bm, f, (1.6, 0, 0.2), scale=(1, 1.05, 0.8))             # crimped back end
    if stage < 4: return bm
    geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(-2.85, 0, 0), plane_no=(1, 0, 0))  # Connect slide -90
    geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(2.85, 0, 0), plane_no=(1, 0, 0))
    return bm


def paint():
    """Paint string coming out of the nozzle: rings swept along a path (Extrude along spline),
    ending in a flattened puddle on the floor."""
    bm = bmesh.new()
    N = 10
    path = [((-3.75, 0, 1.0), 0.28), ((-4.15, 0, 1.0), 0.30), ((-4.55, -0.05, 0.86), 0.31),
            ((-4.85, -0.12, 0.58), 0.30), ((-5.05, -0.2, 0.32), 0.32)]
    rings = []
    lastA = lastB = None
    for i, (c, r) in enumerate(path):
        c = Vector(c)
        t = (Vector(path[min(i + 1, len(path) - 1)][0]) - Vector(path[max(i - 1, 0)][0])).normalized()
        A = t.cross(Vector((0, 0, 1))).normalized()
        B = A.cross(t).normalized()
        lastA, lastB = A, B
        rings.append([bm.verts.new(c + r * (math.cos(2 * math.pi * k / N) * A + math.sin(2 * math.pi * k / N) * B)) for k in range(N)])
    # puddle: horizontal rings, wider and flatter
    Bh = Vector((lastB.x, lastB.y, 0)).normalized()
    Ah = lastA
    for c, r, s in (((-5.2, -0.25, 0.14), 0.62, 1.25), ((-5.3, -0.28, 0.05), 0.95, 1.35)):
        c = Vector(c)
        rings.append([bm.verts.new(c + r * (math.cos(2 * math.pi * k / N) * Ah + s * math.sin(2 * math.pi * k / N) * Bh)) for k in range(N)])
    for a, b in zip(rings, rings[1:]):
        for k in range(N):
            bm.faces.new((a[k], a[(k + 1) % N], b[(k + 1) % N], b[k]))
    bm.faces.new(list(reversed(rings[0])))
    bottom = bm.faces.new(rings[-1])
    for v in rings[-1]: v.co.z = 0.0
    bm.normal_update()
    return bm


def paint_old():
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=0.55)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(-3.95, 0, 1))
    bm.normal_update()
    f = face_toward(bm.faces, (-1, 0, 0))
    f = ext(bm, f, (-0.6, 0, -0.35), rot=Matrix.Rotation(math.radians(35), 3, "Y"))
    f = ext(bm, f, (-0.45, 0, -0.55), rot=Matrix.Rotation(math.radians(30), 3, "Y"))
    bm.normal_update()
    b = face_toward(bm.faces, (-1, 0, -1))
    nb = ext(bm, b, (-0.35, 0, -0.25), scale=(1.0, 1.3, 0.6))
    # puddle on the floor: extrude sideways / forward
    for d in ((0, -1, 0), (0, 1, 0), (-1, 0, 0)):
        bm.normal_update()
        cand = face_toward(bm.faces, d, lambda q: q.calc_center_median().z < 0.5)
        ext(bm, cand, Vector(d) * 0.7, scale=(1.4, 1.4, 1.0))
    bm.normal_update()
    cand = face_toward(bm.faces, (-1, 0, 0), lambda q: q.calc_center_median().z < 0.5)
    ext(bm, cand, (-0.6, 0.3, 0), scale=(1.6, 1.6, 1.0))
    # flatten the lowest verts onto the floor
    for v in bm.verts:
        if v.co.z < 0.25: v.co.z = 0.0 if v.co.z < 0.08 else 0.22
    return bm


def cap():
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=16, radius1=0.65, radius2=0.65, depth=0.6)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, 0.3))
    bm.normal_update()
    sides = [f for f in bm.faces if abs(f.normal.z) < 0.5]
    for f in sides:                                            # Bevel "By Polygon"
        ext(bm, f, f.normal * 0.14, scale=(0.75, 0.75, 0.75))
    geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    for z in (0.08, 0.52):                                     # Connect, pinch
        geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
        bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0, 0, z), plane_no=(0, 0, 1))
    bm.normal_update()
    top = face_toward(bm.faces, (0, 0, 1))
    bmesh.ops.inset_individual(bm, faces=[top], thickness=0.1)
    bm.normal_update()
    top = face_toward(bm.faces, (0, 0, 1), lambda q: q.calc_center_median().xy.length < 0.05)
    ext(bm, top, (0, 0, -0.1), scale=(0.85, 0.85, 1))
    return bm


def lab6():
    reset()
    T = mat("tube", (0.92, 0.90, 0.80), 0.3)
    P = mat("paint", (0.85, 0.32, 0.18), 0.25)
    names = ["1. Box 2x2x6", "2. Extrude + Scale (шийка)", "3. Connect + задній край", "4. TurboSmooth"]
    pos = [(-9, 0, 7), (9, 0, 7), (-9, 0, 0), (9, 0, 0)]
    for i, nm in enumerate(names):
        st = i + 1
        to_obj(tube(min(st, 4)), nm, pos[i], T, smooth_levels=2 if st == 4 else 0, wire=True)
        label(nm, (pos[i][0], -3, pos[i][2] - 1.0), 0.6)
    render(os.path.join(OUT, "Лаб6_етапи_тюбик.png"), (6, -40, 18), (0, 0, 3.5), 30)
    for ob in list(bpy.data.objects):
        if ob.type in ("MESH", "FONT"): bpy.data.objects.remove(ob)
    to_obj(tube(4), "Тюбик", (0, 0, 0), T, 2, wire=False)
    to_obj(paint(), "Фарба", (0, 0, 0), P, 2, wire=False)
    c = to_obj(cap(), "Кришка", (-3.6, -2.6, 0), P, 2, wire=False)
    bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, 0)); bpy.context.object.data.materials.append(mat("floor", (0.93, 0.93, 0.95)))
    render(os.path.join(OUT, "Лаб6_тюбик_результат.png"), (-9, -14, 9), (-1.2, 0, 0.6), 11)
    # paint low-poly cage view
    for ob in bpy.data.objects:
        if ob.name in ("Фарба", "Кришка"):
            for m in ob.modifiers: m.show_render = (m.type != "SUBSURF")
            w = ob.modifiers.new("Edges", "WIREFRAME")
            w.thickness = 0.02; w.use_replace = False; w.material_offset = 1
            ob.data.materials.append(mat("edge", (0.15, 0.15, 0.18)))
    render(os.path.join(OUT, "Лаб6_фарба_кришка_каркас.png"), (-9, -14, 9), (-3.6, -0.9, 0.4), 6.5)
    for ob in bpy.data.objects:
        for m in list(ob.modifiers):
            if m.type == "WIREFRAME" and ob.name in ("Фарба", "Кришка"): ob.modifiers.remove(m)
            else: m.show_render = True
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "Лаб6_тюбик.blend"))


if WHICH == "lab5": lab5()
else: lab6()
print("DONE", WHICH, flush=True)
