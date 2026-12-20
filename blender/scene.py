# WHAT IS LIFE? — Blender scene builder (headless, Cycles CPU).
# Usage: blender -b -noaudio --python blender/scene.py -- --shot title|flower
#        [--chunk N --chunks 12] [--frames "10,40"] [--samples 40] [--scale 100] [--out out]
# Shot "title": 3D metal typography WHAT / IS / LIFE ? on a transparent background
#               (montage and glass effects are composited later in Remotion).
# Shot "flower": procedural rose blooming, volumetric backlight, shallow depth of field.
import bpy, math, sys, os, random
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def arg(name, default):
    return argv[argv.index(name) + 1] if name in argv and argv.index(name) + 1 < len(argv) else default


SHOT = arg("--shot", "title")
CHUNK = int(arg("--chunk", "0"))
CHUNKS = int(arg("--chunks", "1"))
FRAMES_ARG = arg("--frames", "")
OUT = os.path.abspath(arg("--out", "out"))
SAMPLES = int(arg("--samples", "40"))
SCALE = int(arg("--scale", "100"))
ROOT = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(ROOT, "..", "fonts")
TOTAL = {"title": 140, "flower": 190, "journey": 315, "nsr": 600}[SHOT]

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = SAMPLES
sc.cycles.use_adaptive_sampling = True
sc.cycles.use_denoising = True
try:
    sc.cycles.denoiser = "OPENIMAGEDENOISE"
except Exception:
    pass
sc.cycles.max_bounces = 6
sc.cycles.caustics_reflective = False
sc.cycles.caustics_refractive = False
sc.render.resolution_x = 1920
sc.render.resolution_y = 1080
sc.render.resolution_percentage = SCALE
sc.render.fps = 30
try:
    sc.view_settings.view_transform = "AgX"
except Exception:
    sc.view_settings.view_transform = "Filmic"
world = bpy.data.worlds.new("World")
sc.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0, 0, 0, 1)


# ---------- helpers ----------
def link(ob):
    sc.collection.objects.link(ob)
    return ob


def principled(name, **kw):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    for k, v in kw.items():
        p.inputs[k].default_value = v
    return m, p


def emission(name, color, strength):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs[0].default_value = (*color, 1)
    e.inputs[1].default_value = strength
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(e.outputs[0], o.inputs[0])
    return m


def anim(target, prop, keys, interp="EXPO", ease="EASE_OUT"):
    for f, v in keys:
        setattr(target, prop, v)
        target.keyframe_insert(prop, frame=f)
    ad = target.id_data.animation_data
    if ad and ad.action:
        for fc in ad.action.fcurves:
            if fc.data_path.endswith(prop):
                for kp in fc.keyframe_points:
                    kp.interpolation = interp
                    kp.easing = ease


def look_at(ob, target):
    d = Vector(target) - ob.location
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def area(name, loc, size, energy, color=(1, 1, 1), target=(0, 0, 0), size_y=None):
    ld = bpy.data.lights.new(name, "AREA")
    ld.energy = energy
    ld.color = color
    if size_y:
        ld.shape = "RECTANGLE"
        ld.size = size
        ld.size_y = size_y
    else:
        ld.size = size
    ob = link(bpy.data.objects.new(name, ld))
    ob.location = loc
    look_at(ob, target)
    return ob


def camera(lens):
    cd = bpy.data.cameras.new("Cam")
    cd.lens = lens
    cam = link(bpy.data.objects.new("Cam", cd))
    sc.camera = cam
    return cam


# ---------- shot: title ----------
def build_title():
    sc.render.film_transparent = True
    sc.render.use_motion_blur = True
    sc.render.motion_blur_shutter = 0.5

    def font(fname):
        p = os.path.join(FONTS, fname)
        return bpy.data.fonts.load(p) if os.path.exists(p) else None

    f_sans = font("Syncopate-Bold.ttf")
    f_serif = font("DMSerifDisplay-Italic.ttf")
    m_silver, _ = principled("silver", **{"Base Color": (0.92, 0.92, 0.95, 1), "Metallic": 1.0, "Roughness": 0.22})
    m_gold, _ = principled("gold", **{"Base Color": (1.0, 0.78, 0.48, 1), "Metallic": 1.0, "Roughness": 0.24})

    def text(body, fnt, size, extrude, bevel, mat, spacing=1.0):
        cu = bpy.data.curves.new(body, "FONT")
        cu.body = body
        if fnt:
            cu.font = fnt
        cu.size = size
        cu.extrude = extrude
        cu.bevel_depth = bevel
        cu.bevel_resolution = 4
        cu.space_character = spacing
        cu.align_x = "CENTER"
        cu.align_y = "CENTER"
        ob = link(bpy.data.objects.new(body.strip() or "q", cu))
        ob.data.materials.append(mat)
        ob.rotation_euler = (math.radians(90), 0, 0)
        return ob

    what = text("WHAT", f_sans, 1.15, 0.12, 0.018, m_silver, 1.12)
    is_ = text("IS", f_sans, 1.15, 0.12, 0.018, m_silver, 1.12)
    life = text("LIFE", f_serif, 3.4, 0.35, 0.03, m_gold)
    q = text("?", f_serif, 3.4, 0.35, 0.03, m_gold)
    bpy.context.view_layer.update()
    w_what, w_is, w_life, w_q = (o.dimensions.x for o in (what, is_, life, q))

    gap = 0.75
    l1 = w_what + gap + w_is
    what_x = -l1 / 2 + w_what / 2
    is_x = l1 / 2 - w_is / 2
    gq = 0.35
    l2 = w_life + gq + w_q
    life_x = -l2 / 2 + w_life / 2
    q_x = l2 / 2 - w_q / 2
    up_z, low_z = 1.75, -0.6
    R90 = math.radians(90)

    # WHAT rises from below the frame, tilting up into place.
    anim(what, "location", [(0, (0, 0, -7.5)), (2, (0, 0, -7.5)), (20, (0, 0, 0))])
    anim(what, "rotation_euler", [(2, (R90 + math.radians(70), 0, 0)), (20, (R90, 0, 0))])
    anim(what, "location", [(22, (0, 0, 0)), (32, (what_x, 0, 0)), (36, (what_x, 0, 0)), (48, (what_x, 0, up_z))])
    # IS sweeps in from the right with a depth swing.
    anim(is_, "location", [(0, (16, 3, 0)), (22, (16, 3, 0)), (32, (is_x, 0, 0)), (36, (is_x, 0, 0)), (48, (is_x, 0, up_z))])
    anim(is_, "rotation_euler", [(22, (R90, 0, math.radians(-55))), (32, (R90, 0, 0))])
    # LIFE arrives from the right, from closer to camera, and lands with weight.
    # starts behind the camera, passes huge through the foreground, slams back into place
    anim(life, "location", [(0, (life_x * 0.3, -19, low_z - 0.4)), (36, (life_x * 0.3, -19, low_z - 0.4)), (48, (life_x, 0, low_z))])
    anim(life, "rotation_euler", [(36, (R90 + math.radians(18), 0, math.radians(8))), (48, (R90, 0, 0))])
    anim(life, "scale", [(47, (1, 1, 1)), (49, (1.07, 1.07, 0.92)), (57, (1, 1, 1))], "BACK", "EASE_OUT")
    # "?" drops in last, with a bounce.
    anim(q, "location", [(0, (q_x, 0, 9)), (50, (q_x, 0, 9)), (60, (q_x, 0, low_z))], "BOUNCE", "EASE_OUT")

    cam = camera(50)
    cam.rotation_euler = (R90, 0, 0)
    anim(cam, "location", [(0, (0, -17.5, 0.3)), (139, (0, -14.8, 0.1))], "SINE", "EASE_IN_OUT")
    anim(cam, "rotation_euler", [(0, (R90, 0, math.radians(-1.2))), (139, (R90, 0, math.radians(1.2)))], "SINE", "EASE_IN_OUT")
    # impact shake when LIFE lands
    shake = link(bpy.data.objects.new("Shake", None))
    cam.parent = shake
    anim(shake, "location", [(46, (0, 0, 0)), (48, (0, 0.35, -0.06)), (50, (0.08, -0.1, 0.05)), (53, (-0.04, 0.03, -0.02)), (57, (0, 0, 0))], "SINE", "EASE_OUT")

    # lights: key from above, warm/cool rims, a glint strip that sweeps across the letters
    area("Key", (0, -9, 7), 6, 1400, (1, 0.97, 0.92))
    area("RimL", (-10, 4, 2), 4, 900, (0.75, 0.85, 1.0))
    area("RimR", (10, 4, 1), 4, 900, (1.0, 0.75, 0.5))
    glint = area("Glint", (-12, -7, 0.5), 0.35, 2600, (1, 0.95, 0.85), (0, 0, 0.5), size_y=12)
    anim(glint, "location", [(0, (-12, -7, 0.5)), (62, (-12, -7, 0.5)), (118, (12, -7, 0.5))], "SINE", "EASE_IN_OUT")
    # softboxes seen only in reflections (give the metal its gradients)
    for z, s, c, y in ((9, 5.0, (1, 0.96, 0.9), -9), (-9, 2.0, (0.6, 0.7, 1.0), -9), (0, 1.6, (1, 0.85, 0.65), -30)):
        bpy.ops.mesh.primitive_plane_add(size=1, location=(0, y, z))
        pl = bpy.context.active_object
        pl.scale = (26, 6, 1)
        look_at(pl, (0, 0, 0))
        pl.rotation_euler.rotate_axis("X", math.radians(180))
        pl.data.materials.append(emission("soft", c, s))
        pl.visible_camera = False


# ---------- shot: flower ----------
def petal_mesh(name, L, W, nx=10, ny=14):
    def coords(cup, curl):
        pts = []
        for j in range(ny + 1):
            v = j / ny
            half = W * (0.2 + 0.8 * math.sin(math.pi * v * 0.9)) * (1 - 0.12 * v)
            for i in range(nx + 1):
                u = -1 + 2 * i / nx
                c = curl * v ** 2.5
                wave = 0.035 * L * math.sin(u * 7.0 + v * 5.0) * abs(u) * v
                pts.append((u * half, -cup * u * u * half + c * L * 0.6 + wave, L * v - c * L * 0.25))
        return pts

    faces = []
    for j in range(ny):
        for i in range(nx):
            a = j * (nx + 1) + i
            faces.append((a, a + 1, a + nx + 2, a + nx + 1))
    me = bpy.data.meshes.new(name)
    me.from_pydata(coords(1.15, 0.0), [], faces)
    uv = me.uv_layers.new(name="UV")
    for poly in me.polygons:
        poly.use_smooth = True
        for li in poly.loop_indices:
            vi = me.loops[li].vertex_index
            uv.data[li].uv = ((vi % (nx + 1)) / nx, (vi // (nx + 1)) / ny)
    ob = link(bpy.data.objects.new(name, me))
    ob.shape_key_add(name="Basis")
    k = ob.shape_key_add(name="open")
    return ob, k, coords


def build_flower():
    random.seed(7)
    # petal material: dark base to bright tip, subsurface for light through the petals, velvet sheen
    m = bpy.data.materials.new("petal")
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    uvn = nt.nodes.new("ShaderNodeUVMap")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    nt.links.new(uvn.outputs["UV"], sep.inputs[0])
    nt.links.new(sep.outputs["Y"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], p.inputs["Base Color"])
    ramp.color_ramp.elements[0].color = (0.06, 0.0, 0.008, 1)
    ramp.color_ramp.elements[1].position = 0.85
    ramp.color_ramp.elements[1].color = (0.36, 0.004, 0.018, 1)
    p.inputs["Subsurface Weight"].default_value = 0.35
    p.inputs["Subsurface Radius"].default_value = (1.0, 0.15, 0.1)
    p.inputs["Subsurface Scale"].default_value = 0.03
    p.inputs["Roughness"].default_value = 0.42
    p.inputs["Sheen Weight"].default_value = 0.2
    p.inputs["Sheen Tint"].default_value = (1.0, 0.35, 0.35, 1)
    p.inputs["Subsurface Weight"].default_value = 0.5
    m_green, _ = principled("green", **{"Base Color": (0.03, 0.12, 0.03, 1), "Roughness": 0.5})

    def finish(ob, mat, thick=0.006):
        ob.data.materials.append(mat)
        s = ob.modifiers.new("solid", "SOLIDIFY")
        s.thickness = thick
        d = ob.modifiers.new("sub", "SUBSURF")
        d.levels = 1
        d.render_levels = 1

    N = 34
    GA = math.radians(137.507764)
    for i in range(N):
        t = i / (N - 1)
        L = 0.28 + 0.42 * t
        W = 0.16 + 0.22 * t
        th = i * GA
        r = 0.015 + 0.05 * t
        ob, k, coords = petal_mesh(f"petal{i}", L, W)
        for vi, co in enumerate(coords(0.45 if t > 0.3 else 0.9, 0.55 * t)):
            k.data[vi].co = co
        finish(ob, m)
        ob.location = (-math.sin(th) * r, math.cos(th) * r, 0.02 * (1 - t))
        c_tilt = math.radians(3 + 10 * t)
        o_tilt = math.radians(10 + 75 * t ** 1.3)
        fs = 12 + int((1 - t) * 60)
        fe = fs + 105
        anim(ob, "rotation_euler", [(fs, (-c_tilt, 0, th)), (fe, (-o_tilt, 0, th))], "SINE", "EASE_IN_OUT")
        anim(k, "value", [(fs, 0.0), (fe, 1.0)], "SINE", "EASE_IN_OUT")

    for i in range(5):  # sepals fold down as the bud opens
        th = i * math.tau / 5 + 0.3
        ob, k, coords = petal_mesh(f"sepal{i}", 0.38, 0.07, 6, 10)
        for vi, co in enumerate(coords(0.3, 0.4)):
            k.data[vi].co = co
        finish(ob, m_green, 0.008)
        ob.location = (-math.sin(th) * 0.06, math.cos(th) * 0.06, -0.03)
        anim(ob, "rotation_euler", [(8, (math.radians(-12), 0, th)), (110, (math.radians(-118), 0, th))], "SINE", "EASE_IN_OUT")
        anim(k, "value", [(8, 0.0), (110, 1.0)], "SINE", "EASE_IN_OUT")

    bpy.ops.mesh.primitive_cylinder_add(radius=0.035, depth=4, location=(0, 0, -2.03), vertices=24)
    bpy.context.active_object.data.materials.append(m_green)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.075, location=(0, 0, -0.04))
    bpy.context.active_object.data.materials.append(m_green)
    bpy.ops.object.shade_smooth()

    # floating bokeh specks far behind the flower
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.06, segments=10, ring_count=6)
    speck = bpy.context.active_object
    warm = emission("warm", (1.0, 0.62, 0.32), 9)
    cool = emission("cool", (0.55, 0.7, 1.0), 6)
    speck.data.materials.append(warm)
    speck.location = (0, 500, 0)
    speck.hide_render = True
    for i in range(0):
        sp = link(bpy.data.objects.new(f"speck{i}", speck.data.copy() if i % 4 == 0 else speck.data))
        if i % 4 == 0:
            sp.data.materials[0] = cool
        x, y, z = random.uniform(-5, 5), random.uniform(4.0, 12.0), random.uniform(-2.0, 3.5)
        anim(sp, "location", [(0, (x, y, z)), (TOTAL, (x + random.uniform(-0.2, 0.2), y, z + random.uniform(0.2, 0.5)))], "LINEAR", "AUTO")

    # volumetric haze for god rays from the backlight
    if False:
      bpy.ops.mesh.primitive_cube_add(size=14, location=(0, 0, 0.5))
    vol = bpy.context.active_object
    vm = bpy.data.materials.new("haze")
    vm.use_nodes = True
    vnt = vm.node_tree
    vnt.nodes.remove(vnt.nodes["Principled BSDF"])
    pv = vnt.nodes.new("ShaderNodeVolumePrincipled")
    pv.inputs["Density"].default_value = 0.012
    vnt.links.new(pv.outputs[0], vnt.nodes["Material Output"].inputs["Volume"])
    vol.data.materials.append(vm)
    sc.cycles.volume_step_rate = 4

    target = link(bpy.data.objects.new("Target", None))
    target.location = (0, 0, 0.25)
    sl = bpy.data.lights.new("Back", "SPOT")
    sl.energy = 2600
    sl.color = (1.0, 0.72, 0.45)
    sl.spot_size = math.radians(38)
    sl.shadow_soft_size = 0.25
    back = link(bpy.data.objects.new("Back", sl))
    back.location = (0.3, 2.8, 1.9)
    look_at(back, target.location)
    area("Key", (-2.2, -2.0, 2.4), 2.0, 70, (0.85, 0.9, 1.0), target.location)
    area("Rim", (2.5, 1.0, 0.8), 1.0, 90, (1.0, 0.5, 0.6), target.location)

    cam = camera(85)
    cam.data.dof.use_dof = True
    cam.data.dof.focus_object = target
    cam.data.dof.aperture_fstop = 1.4
    tr = cam.constraints.new("TRACK_TO")
    tr.target = target
    tr.track_axis = "TRACK_NEGATIVE_Z"
    tr.up_axis = "UP_Y"
    keys = []
    for f in range(0, TOTAL + 1, 10):
        u = f / TOTAL
        e = u * u * (3 - 2 * u)
        d = 5.0 - 0.55 * e
        az = math.radians(-102 + 14 * e)
        el = math.radians(24 - 6 * e)
        keys.append((f, (d * math.cos(el) * math.cos(az), d * math.cos(el) * math.sin(az), 0.25 + d * math.sin(el))))
    anim(cam, "location", keys, "LINEAR", "AUTO")


# ---------- shot: journey (camera flies from word to word) ----------
WORDS = ["RESPIRER", "GRANDIR", "AIMER", "CRÉER", "DEVENIR"]
STARTS = [8, 48, 88, 128, 168]   # local frame where each word starts assembling
POS = [(0, 0, 0), (13, 7, 2.5), (24, -3, 5.5), (37, 8, 1.5), (48, 1, 6.5)]
YAW = [0, 28, -22, 32, -12]
FINAL = "ÉCLORE"
PULL = (200, 228)                # camera pull-back
FINAL_AT = 226                   # ÉCLORE starts assembling


def build_journey():
    sc.render.use_motion_blur = True
    sc.render.motion_blur_shutter = 0.5
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.0015, 0.0018, 0.003, 1)
    fp = os.path.join(FONTS, "DMSerifDisplay-Italic.ttf")
    f_serif = bpy.data.fonts.load(fp) if os.path.exists(fp) else None
    fp2 = os.path.join(FONTS, "Syncopate-Bold.ttf")
    f_sans = bpy.data.fonts.load(fp2) if os.path.exists(fp2) else None
    m_silver, _ = principled("silver", **{"Base Color": (0.93, 0.93, 0.96, 1), "Metallic": 1.0, "Roughness": 0.2})
    m_gold, _ = principled("gold", **{"Base Color": (1.0, 0.78, 0.48, 1), "Metallic": 1.0, "Roughness": 0.22})
    m_line = emission("line", (1.0, 0.72, 0.4), 12)
    m_label = emission("label", (0.75, 0.75, 0.8), 2.5)
    R90 = math.radians(90)

    def char(c, fnt, size, mat, extrude=0.18):
        cu = bpy.data.curves.new(c, "FONT")
        cu.body = c
        if fnt:
            cu.font = fnt
        cu.size = size
        cu.extrude = extrude
        cu.bevel_depth = 0.02
        cu.bevel_resolution = 3
        cu.align_x = "CENTER"
        cu.align_y = "CENTER"
        ob = link(bpy.data.objects.new("ch_" + c, cu))
        ob.data.materials.append(mat)
        return ob

    def word(text, pos, yaw, start, size, mat, index=None):
        root = link(bpy.data.objects.new("W_" + text, None))
        root.location = pos
        root.rotation_euler = (0, 0, math.radians(yaw))
        letters = [char(c, f_serif, size, mat) for c in text]
        bpy.context.view_layer.update()
        widths = [o.dimensions.x for o in letters]
        gap = size * 0.06
        total = sum(widths) + gap * (len(widths) - 1)
        x = -total / 2
        for k, (o, w) in enumerate(zip(letters, widths)):
            cx = x + w / 2
            x += w + gap
            o.parent = root
            f0 = start + k * 2
            # each letter flies up out of depth and tilts into place
            anim(o, "location", [(0, (cx, 4.0, -2.8)), (f0, (cx, 4.0, -2.8)), (f0 + 14, (cx, 0, 0))])
            anim(o, "rotation_euler", [(f0, (R90 + math.radians(85), 0, math.radians(-20))), (f0 + 14, (R90, 0, 0))])
            anim(o, "scale", [(0, (0.001, 0.001, 0.001)), (f0 - 1, (0.001, 0.001, 0.001)), (f0, (1, 1, 1))], "CONSTANT", "AUTO")
        # gold underline drawing itself
        bpy.ops.mesh.primitive_cube_add(size=1)
        ln = bpy.context.active_object
        ln.parent = root
        ln.location = (0, 0, -size * 0.62)
        ln.data.materials.append(m_line)
        end = start + len(text) * 2 + 10
        anim(ln, "scale", [(0, (0.0001, 0.03, 0.03)), (end, (0.0001, 0.03, 0.03)), (end + 16, (total, 0.03, 0.03))])
        if index is not None and f_sans:
            cu = bpy.data.curves.new("idx", "FONT")
            cu.body = f"0{index + 1} / 05"
            cu.font = f_sans
            cu.size = size * 0.16
            cu.space_character = 1.3
            cu.align_x = "LEFT"
            lb = link(bpy.data.objects.new("idx", cu))
            lb.data.materials.append(m_label)
            lb.parent = root
            anim(lb, "location", [(0, (-total / 2, 0, size * 0.62 - 1.5)), (start + 4, (-total / 2, 0, size * 0.62 - 1.5)), (start + 16, (-total / 2, 0, size * 0.62))])
            lb.rotation_euler = (R90, 0, 0)
            anim(lb, "scale", [(0, (0.001, 0.001, 0.001)), (start + 3, (0.001, 0.001, 0.001)), (start + 4, (1, 1, 1))], "CONSTANT", "AUTO")
        return root, total

    for i, t in enumerate(WORDS):
        word(t, POS[i], YAW[i], STARTS[i], 2.4, m_silver, i)
    cx = sum(p[0] for p in POS) / len(POS)
    cy = sum(p[1] for p in POS) / len(POS)
    cz = sum(p[2] for p in POS) / len(POS)
    fin_pos = (cx, cy - 20, cz + 1.0)
    word(FINAL, fin_pos, 0, FINAL_AT, 3.6, m_gold)

    # camera + aim target, keyed view by view
    aim = link(bpy.data.objects.new("Aim", None))
    cam = camera(40)
    tr = cam.constraints.new("TRACK_TO")
    tr.target = aim
    tr.track_axis = "TRACK_NEGATIVE_Z"
    tr.up_axis = "UP_Y"
    cam.data.dof.use_dof = True
    cam.data.dof.focus_object = aim
    cam.data.dof.aperture_fstop = 3.2

    def view(i, orbit, dist):
        px, py, pz = POS[i]
        a = math.radians(YAW[i] + orbit)
        return (px + math.sin(a) * dist, py - math.cos(a) * dist, pz + 1.1), (px, py, pz + 0.15)

    ck, ak = [], []
    for i in range(len(WORDS)):
        arrive = STARTS[i]
        leave = STARTS[i + 1] - 12 if i + 1 < len(WORDS) else PULL[0]
        c0, a0 = view(i, -9, 21.0)
        c1, a1 = view(i, 7, 17.5)
        ck += [(arrive, c0), (leave, c1)]
        ak += [(arrive, a0), (leave, a1)]
    ck.insert(0, (0, view(0, -20, 26)[0]))
    ak.insert(0, (0, view(0, -20, 26)[1]))
    fin_cam = (cx, cy - 56, cz + 10)
    ck += [(PULL[1], fin_cam), (TOTAL, (cx, cy - 52, cz + 9.3))]
    ak += [(PULL[1], (fin_pos[0], fin_pos[1], fin_pos[2] - 0.3)), (TOTAL, (fin_pos[0], fin_pos[1], fin_pos[2] - 0.3))]
    anim(cam, "location", ck, "SINE", "EASE_IN_OUT")
    anim(aim, "location", ak, "SINE", "EASE_IN_OUT")

    # lights travel with the camera so every word is lit; reflection softboxes too
    for name, loc, size, energy, col in (("Key", (3, 3, 1), 5, 900, (1, 0.96, 0.9)), ("Fill", (-4, -1, 0), 6, 300, (0.6, 0.7, 1.0))):
        ld = bpy.data.lights.new(name, "AREA")
        ld.size = size
        ld.energy = energy
        ld.color = col
        lo = link(bpy.data.objects.new(name, ld))
        lo.parent = cam
        lo.location = loc
        lo.rotation_euler = (0, 0, 0)
    for z, st, col in ((8, 4.0, (1, 0.95, 0.88)), (-8, 1.2, (0.6, 0.7, 1.0))):
        bpy.ops.mesh.primitive_plane_add(size=1)
        pl = bpy.context.active_object
        pl.parent = cam
        pl.location = (0, z, 4)
        pl.scale = (40, 8, 1)
        pl.rotation_euler = (math.radians(90 if z > 0 else -90), 0, 0)
        pl.data.materials.append(emission("soft", col, st))
        pl.visible_camera = False
    # warm glow behind each word (rim)
    for i, p in enumerate(POS + [fin_pos]):
        ld = bpy.data.lights.new(f"rim{i}", "POINT")
        ld.energy = 1500 if i < len(POS) else 3500
        ld.color = (1.0, 0.62, 0.32)
        ld.shadow_soft_size = 1.5
        a = math.radians((YAW + [0])[i])
        lo = link(bpy.data.objects.new(f"rim{i}", ld))
        lo.location = (p[0] - math.sin(a) * 3, p[1] + math.cos(a) * 3, p[2] + 2.5)



# ---------- shot: nsr ("Né sans rien", 20 s, camera follows the voice) ----------
def build_nsr():
    import random
    rnd = random.Random(7)
    sc.render.use_motion_blur = True
    sc.render.motion_blur_shutter = 0.5
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.0015, 0.0016, 0.0022, 1)
    fs = bpy.data.fonts.load(os.path.join(FONTS, "DMSerifDisplay-Italic.ttf")) if os.path.exists(os.path.join(FONTS, "DMSerifDisplay-Italic.ttf")) else None
    fk = bpy.data.fonts.load(os.path.join(FONTS, "Syncopate-Bold.ttf")) if os.path.exists(os.path.join(FONTS, "Syncopate-Bold.ttf")) else None
    m_gold, _ = principled("gold", **{"Base Color": (1.0, 0.78, 0.48, 1), "Metallic": 1.0, "Roughness": 0.22})
    m_silver, _ = principled("silver", **{"Base Color": (0.93, 0.93, 0.96, 1), "Metallic": 1.0, "Roughness": 0.2})
    m_ash, _ = principled("ash", **{"Base Color": (0.35, 0.35, 0.37, 1), "Metallic": 0.6, "Roughness": 0.45})
    m_line = emission("line", (1.0, 0.72, 0.4), 12)
    R90 = math.radians(90)
    H = 0.001

    def char(c, fnt, size, mat):
        cu = bpy.data.curves.new(c, "FONT")
        cu.body = c
        if fnt:
            cu.font = fnt
        cu.size = size
        cu.extrude = size * 0.075
        cu.bevel_depth = size * 0.008
        cu.bevel_resolution = 3
        cu.align_x = "CENTER"
        cu.align_y = "CENTER"
        ob = link(bpy.data.objects.new("ch_" + c, cu))
        ob.data.materials.append(mat)
        return ob

    def word(text, pos, yaw, start, size, mat, mode="fly", fall=None, fnt=None, step=2, underline=False):
        root = link(bpy.data.objects.new("W_" + text, None))
        root.location = pos
        root.rotation_euler = (0, 0, math.radians(yaw))
        letters = [char(c, fnt or fs, size, mat) for c in text]
        bpy.context.view_layer.update()
        widths = [max(o.dimensions.x, size * 0.3) for o in letters]
        gap = size * 0.06
        total = sum(widths) + gap * (len(widths) - 1)
        x = -total / 2
        for k, (o, w) in enumerate(zip(letters, widths)):
            cx = x + w / 2
            x += w + gap
            o.parent = root
            f0 = start + k * step
            home = (cx, 0, 0)
            if mode == "slam":      # heavy letters dropping from above
                anim(o, "location", [(0, (cx, 0, size * 4)), (f0, (cx, 0, size * 4)), (f0 + 9, home)], "BOUNCE", "EASE_OUT")
                anim(o, "rotation_euler", [(0, (R90, 0, 0))], "CONSTANT")
            elif mode == "rise":    # built up from below, brick by brick
                anim(o, "location", [(0, (cx, 0, -size * 3)), (f0, (cx, 0, -size * 3)), (f0 + 12, home)], "BACK", "EASE_OUT")
                anim(o, "rotation_euler", [(f0, (R90, 0, math.radians(90))), (f0 + 12, (R90, 0, 0))], "EXPO", "EASE_OUT")
            else:                   # fly out of depth and tilt into place
                anim(o, "location", [(0, (cx, 4.0, -2.8)), (f0, (cx, 4.0, -2.8)), (f0 + 14, home)])
                anim(o, "rotation_euler", [(f0, (R90 + math.radians(85), 0, math.radians(-20))), (f0 + 14, (R90, 0, 0))])
            anim(o, "scale", [(0, (H, H, H)), (f0 - 1, (H, H, H)), (f0, (1, 1, 1))], "CONSTANT", "AUTO")
            if fall is not None:    # the word crumbles into the void
                g = fall + rnd.randint(0, 8)
                dx, dz = rnd.uniform(-1.5, 1.5), -size * rnd.uniform(5, 8)
                o.keyframe_insert("location", frame=g)
                o.keyframe_insert("rotation_euler", frame=g)
                o.location = (cx + dx, rnd.uniform(-1, 2), dz)
                o.rotation_euler = (R90 + rnd.uniform(-2, 2), rnd.uniform(-1.5, 1.5), rnd.uniform(-1, 1))
                o.keyframe_insert("location", frame=g + 22)
                o.keyframe_insert("rotation_euler", frame=g + 22)
                for fc in o.animation_data.action.fcurves:
                    for kp in fc.keyframe_points:
                        if kp.co[0] == g + 22:
                            kp.interpolation = "QUAD"
                            kp.easing = "EASE_IN"
                    for kp in fc.keyframe_points:
                        if kp.co[0] == g:
                            kp.interpolation = "QUAD"
                            kp.easing = "EASE_IN"
        if underline:
            bpy.ops.mesh.primitive_cube_add(size=1)
            ln = bpy.context.active_object
            ln.parent = root
            ln.location = (0, 0, -size * 0.62)
            ln.data.materials.append(m_line)
            end = start + len(text) * step + 10
            anim(ln, "scale", [(0, (H, 0.03, 0.03)), (end, (H, 0.03, 0.03)), (end + 16, (total, 0.03, 0.03))])
        return root, total

    # words (local frames, 30 fps; synced to the voice clips placed in Remotion)
    P = {"empire": (0, 0, 0), "constr": (17, 5, 1.0), "herit": (31, -1, 2.0), "entre": (45, 7, 0.5),
         "reseau": (58, 1, 2.5), "zero": (78, 12, 1.0), "final": (110, 12, 1.0)}
    Y = {"empire": 0, "constr": 25, "herit": -18, "entre": 22, "reseau": -10, "zero": 0, "final": 0}
    word("EMPIRE", P["empire"], Y["empire"], 44, 2.8, m_gold, "slam", step=3)
    word("CONSTRUIRE", P["constr"], Y["constr"], 112, 2.2, m_silver, "rise", step=2, underline=True)
    word("HÉRITAGE", P["herit"], Y["herit"], 154, 2.0, m_ash, "fly", fall=184, step=1)
    word("ENTREPRISE", P["entre"], Y["entre"], 196, 1.8, m_ash, "fly", fall=228, step=1)
    word("RÉSEAU", P["reseau"], Y["reseau"], 252, 2.0, m_ash, "fly", fall=276, step=1)
    word("0", P["zero"], Y["zero"], 300, 12.0, m_gold, "slam")
    fx, fy, fz = P["final"]
    word("RETARD", (fx, fy - 8, fz + 0.4), 0, 436, 2.2, m_ash, "fly", fall=470, step=1)
    word("NÉ POUR", (fx, fy, fz + 2.3), 0, 488, 1.1, m_silver, "fly", step=2)
    word("CONSTRUIRE", (fx, fy, fz), 0, 518, 2.6, m_gold, "rise", step=2, underline=True)
    word("COMMENCE AUJOURD'HUI", (fx, fy, fz - 2.6), 0, 560, 0.55, m_silver, "fly", fnt=fk, step=1)

    aim = link(bpy.data.objects.new("Aim", None))
    cam = camera(40)
    tr = cam.constraints.new("TRACK_TO")
    tr.target = aim
    tr.track_axis = "TRACK_NEGATIVE_Z"
    tr.up_axis = "UP_Y"
    cam.data.dof.use_dof = True
    cam.data.dof.focus_object = aim
    cam.data.dof.aperture_fstop = 3.2

    def view(k, orbit, dist, dz=1.1, az=0.15):
        px, py, pz = P[k]
        a = math.radians(Y[k] + orbit)
        return (px + math.sin(a) * dist, py - math.cos(a) * dist, pz + dz), (px, py, pz + az)

    zx, zy, zz = P["zero"]
    shots = [  # (frame, key, orbit, dist)
        (0, "empire", -30, 34), (40, "empire", -14, 24), (95, "empire", 6, 21),
        (116, "constr", -10, 23), (148, "constr", 6, 20),
        (160, "herit", -8, 19), (190, "herit", 6, 17),
        (202, "entre", -8, 21), (236, "entre", 6, 19),
        (258, "reseau", -8, 15), (284, "reseau", 6, 13),
        (306, "zero", -6, 46), (380, "zero", 0, 30),
    ]
    ck = [(f, view(k, o, d)[0]) for f, k, o, d in shots]
    ak = [(f, view(k, o, d)[1]) for f, k, o, d in shots]
    # fly through the hole of the zero (counter centre is roughly the glyph centre)
    ck += [(406, (zx, zy - 3, zz + 0.2)), (414, (zx, zy + 8, zz + 0.2))]
    ak += [(406, (zx, zy + 10, zz + 0.2)), (414, (zx, zy + 20, zz + 0.2))]
    # hard cut hidden by the white flash: emerge in front of the final words
    ck += [(415, (fx, fy - 40, fz + 2.0)), (480, (fx, fy - 30, fz + 1.2)), (600, (fx, fy - 24, fz + 0.6))]
    ak += [(415, (fx, fy, fz)), (480, (fx, fy, fz)), (600, (fx, fy, fz - 0.2))]
    anim(cam, "location", ck, "SINE", "EASE_IN_OUT")
    anim(aim, "location", ak, "SINE", "EASE_IN_OUT")
    for fc in cam.animation_data.action.fcurves:   # the cut must be instant
        for kp in fc.keyframe_points:
            if kp.co[0] == 414:
                kp.interpolation = "CONSTANT"
    for fc in aim.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            if kp.co[0] == 414:
                kp.interpolation = "CONSTANT"

    for name, loc, size, energy, col in (("Key", (3, 3, 1), 5, 900, (1, 0.96, 0.9)), ("Fill", (-4, -1, 0), 6, 300, (0.6, 0.7, 1.0))):
        ld = bpy.data.lights.new(name, "AREA")
        ld.size = size
        ld.energy = energy
        ld.color = col
        lo = link(bpy.data.objects.new(name, ld))
        lo.parent = cam
        lo.location = loc
    for z, st, col in ((8, 4.0, (1, 0.95, 0.88)), (-8, 1.2, (0.6, 0.7, 1.0))):
        bpy.ops.mesh.primitive_plane_add(size=1)
        pl = bpy.context.active_object
        pl.parent = cam
        pl.location = (0, z, 4)
        pl.scale = (40, 8, 1)
        pl.rotation_euler = (math.radians(90 if z > 0 else -90), 0, 0)
        pl.data.materials.append(emission("soft", col, st))
        pl.visible_camera = False
    for k, p in P.items():
        ld = bpy.data.lights.new("rim" + k, "POINT")
        ld.energy = 4000 if k in ("zero", "final") else 1500
        ld.color = (1.0, 0.62, 0.32)
        ld.shadow_soft_size = 1.5
        a = math.radians(Y[k])
        lo = link(bpy.data.objects.new("rim" + k, ld))
        lo.location = (p[0] - math.sin(a) * 3, p[1] + math.cos(a) * 3, p[2] + 2.5)


{"title": build_title, "flower": build_flower, "journey": build_journey, "nsr": build_nsr}[SHOT]()

sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_mode = "RGBA" if SHOT == "title" else "RGB"
os.makedirs(os.path.join(OUT, SHOT), exist_ok=True)
if FRAMES_ARG.strip():
    for f in [int(x) for x in FRAMES_ARG.split(",") if x.strip()]:
        sc.frame_set(f)
        sc.render.filepath = os.path.join(OUT, SHOT, f"{f:04d}.png")
        bpy.ops.render.render(write_still=True)
else:
    per = math.ceil(TOTAL / CHUNKS)
    sc.frame_start = CHUNK * per
    sc.frame_end = min(TOTAL - 1, CHUNK * per + per - 1)
    sc.render.filepath = os.path.join(OUT, SHOT, "####")
    if sc.frame_start <= sc.frame_end:
        bpy.ops.render.render(animation=True)
print("DONE", SHOT)
