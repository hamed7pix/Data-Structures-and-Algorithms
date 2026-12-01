"""
graph_traversal_gui.py
======================

A Tkinter app that shows Breadth-First Search (BFS) and Depth-First Search (DFS)
step by step on a graph.

It reuses the Vertex and Graph classes from the "Graph Data Structure Tutorial"
notebook, and its BFS and DFS follow the notebook's functions line for line, so
the visit order on screen matches what bfs() and run_dfs() return.

Run:
    python graph_traversal_gui.py          # open the GUI
    python graph_traversal_gui.py --test   # check the GUI's order matches the notebook

Controls:
    Play / Pause  (Space)      animate the search
    Step          (Right arrow) advance one step
    Reset         (R)          start again
    Click a vertex             make it the start vertex
"""

import sys
import tkinter as tk
from tkinter import ttk


# ============================================================================
# 1. Graph classes (from the notebook)
# ============================================================================

class Vertex:
    def __init__(self, key):
        self.id = key
        # Dictionary to keep track of adjacent vertices and edge weights
        self.connected_to = {}

    def add_neighbor(self, neighbor, weight=0):
        """Adds a connection from this vertex to another."""
        self.connected_to[neighbor] = weight

    def get_connections(self):
        """Returns all the vertices in the adjacency list."""
        return self.connected_to.keys()

    def get_id(self):
        """Returns the id/name of the vertex."""
        return self.id

    def get_weight(self, neighbor):
        """Returns the weight of the edge to the given neighbor."""
        return self.connected_to.get(neighbor, None)

    def __str__(self):
        return str(self.id) + ' is connected to: ' + str([x.id for x in self.connected_to])


class Graph:
    def __init__(self, directed=False):
        self.vert_list = {}
        self.num_vertices = 0
        self.directed = directed

    def add_vertex(self, key):
        """Creates a new vertex and adds it to the graph."""
        self.num_vertices += 1
        new_vertex = Vertex(key)
        self.vert_list[key] = new_vertex
        return new_vertex

    def get_vertex(self, key):
        """Retrieves a vertex by its key."""
        return self.vert_list.get(key, None)

    def add_edge(self, from_key, to_key, weight=0):
        """Adds a directed or undirected edge between two vertices."""
        if from_key not in self.vert_list:
            self.add_vertex(from_key)
        if to_key not in self.vert_list:
            self.add_vertex(to_key)
        self.vert_list[from_key].add_neighbor(self.vert_list[to_key], weight)
        if not self.directed:
            self.vert_list[to_key].add_neighbor(self.vert_list[from_key], weight)

    def get_vertices(self):
        """Returns a list of all vertex IDs in the graph."""
        return self.vert_list.keys()

    def __iter__(self):
        return iter(self.vert_list.values())


# ============================================================================
# 2. Example graphs (positions are on an 820 x 600 drawing area)
# ============================================================================

PRESETS = {
    "Cities (notebook example)": {
        "positions": {
            "New York": (610, 260), "Boston": (690, 90), "Philadelphia": (500, 390),
            "Chicago": (110, 230), "Washington DC": (330, 520),
        },
        "edges": [
            ("New York", "Boston", 215),
            ("New York", "Philadelphia", 95),
            ("Boston", "Chicago", 983),
            ("Philadelphia", "Washington DC", 139),
            ("Washington DC", "Chicago", 700),
        ],
        "start": "New York",
    },
    "Letters (8 vertices)": {
        "positions": {
            "A": (410, 70), "B": (220, 200), "C": (600, 200),
            "D": (110, 360), "E": (300, 360), "F": (520, 360), "G": (710, 360),
            "H": (410, 520),
        },
        "edges": [
            ("A", "B", 4), ("A", "C", 2), ("B", "D", 5), ("B", "E", 3),
            ("C", "F", 6), ("C", "G", 1), ("E", "H", 7), ("F", "H", 2),
        ],
        "start": "A",
    },
}


def build_graph(preset, directed):
    """Build a Graph exactly as the notebook does: with add_edge calls."""
    g = Graph(directed=directed)
    for a, b, w in preset["edges"]:
        g.add_edge(a, b, w)
    return g


# ============================================================================
# 3. BFS and DFS as step-by-step generators
#    Each `yield` hands the GUI a snapshot of the algorithm's state.
# ============================================================================

def bfs_steps(graph, start_vertex_id):
    """The notebook's bfs(), pausing after every action."""
    start_vertex = graph.get_vertex(start_vertex_id)
    if not start_vertex:
        yield {"msg": "Vertex not found in graph.", "finished": True}
        return

    visited = set()
    queue = [start_vertex]
    visited.add(start_vertex)
    traversal_order = []
    dequeued = set()
    tree = set()

    def snap(msg, current=None, checking=None, finished=False):
        return {
            "kind": "queue",
            "frontier": [v.id for v in queue],
            "done": set(dequeued),
            "order": list(traversal_order),
            "tree": set(tree),
            "current": current.id if current else None,
            "checking": checking,
            "msg": msg,
            "finished": finished,
        }

    yield snap(f"Start: enqueue {start_vertex.id} and mark it visited.")

    while queue:
        current_vertex = queue.pop(0)                       # dequeue
        traversal_order.append(current_vertex.get_id())
        dequeued.add(current_vertex.id)
        yield snap(f"Dequeue {current_vertex.id} and add it to the output.", current_vertex)

        for neighbor in current_vertex.get_connections():
            edge = (current_vertex.id, neighbor.id)
            if neighbor not in visited:
                visited.add(neighbor)
                queue.append(neighbor)                      # enqueue
                tree.add(edge)
                yield snap(f"{neighbor.id} is new: mark it visited and enqueue it.",
                           current_vertex, edge)
            else:
                yield snap(f"{neighbor.id} was already visited: skip it.",
                           current_vertex, edge)

    yield snap(f"Queue is empty, BFS is done. Order: {traversal_order}", finished=True)


def dfs_steps(graph, start_vertex_id):
    """The notebook's dfs_recursive() / run_dfs(), pausing after every action."""
    start_vertex = graph.get_vertex(start_vertex_id)
    if not start_vertex:
        yield {"msg": "Vertex not found.", "finished": True}
        return

    visited = set()
    traversal_order = []
    call_stack = []      # what Python's call stack holds during the recursion
    finished_calls = set()
    tree = set()

    def snap(msg, current=None, checking=None, finished=False):
        return {
            "kind": "stack",
            "frontier": list(call_stack),
            "done": set(finished_calls),
            "order": list(traversal_order),
            "tree": set(tree),
            "current": current.id if current else None,
            "checking": checking,
            "msg": msg,
            "finished": finished,
        }

    def dfs_recursive(current_vertex):
        visited.add(current_vertex)
        traversal_order.append(current_vertex.get_id())
        call_stack.append(current_vertex.id)
        yield snap(f"Call dfs({current_vertex.id}): mark it visited and add it to the output.",
                   current_vertex)

        for neighbor in current_vertex.get_connections():
            edge = (current_vertex.id, neighbor.id)
            if neighbor not in visited:
                tree.add(edge)
                yield snap(f"{neighbor.id} is new: go deeper.", current_vertex, edge)
                yield from dfs_recursive(neighbor)
                yield snap(f"Back in dfs({current_vertex.id}) after exploring {neighbor.id} (backtrack).",
                           current_vertex)
            else:
                yield snap(f"{neighbor.id} was already visited: skip it.", current_vertex, edge)

        call_stack.pop()
        finished_calls.add(current_vertex.id)
        yield snap(f"dfs({current_vertex.id}) has no unvisited neighbors left: return.")

    yield from dfs_recursive(start_vertex)
    yield snap(f"Call stack is empty, DFS is done. Order: {traversal_order}", finished=True)


ALGORITHMS = {"BFS": bfs_steps, "DFS": dfs_steps}


# ============================================================================
# 4. The GUI
# ============================================================================

INK = "#14213D"
PAPER = "#F6F4EE"
CARD = "#FDFCF9"
MUTED = "#5E6678"
EDGE = "#8E97A8"
ORANGE = "#D9692A"
ORANGE_LT = "#F6B983"
BLUE = "#2F62C9"
BLUE_LT = "#9DB8EC"

NODE_STYLE = {                     # fill, outline, text colour
    "unvisited": (CARD, INK, INK),
    "frontier": (ORANGE_LT, "#C9772F", INK),
    "current": (ORANGE, "#8A3A0E", "white"),
    "done": (BLUE_LT, BLUE, INK),
}

BASE_W, BASE_H = 820, 600
DS_H = 190                      # height of the queue / stack drawing
RADIUS = 28
FONT = "Helvetica"


class TraversalApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Graph Traversal Visualizer: BFS and DFS")
        self.configure(bg=PAPER)
        self.minsize(1100, 720)
        self.geometry("1320x820")

        self.preset_var = tk.StringVar(value=next(iter(PRESETS)))
        self.algo_var = tk.StringVar(value="BFS")
        self.start_var = tk.StringVar()
        self.directed_var = tk.BooleanVar(value=False)
        self.speed_var = tk.IntVar(value=700)

        self.graph = None
        self.positions = {}
        self.steps = None
        self.snapshot = None
        self.step_count = 0
        self.playing = False
        self.after_id = None
        self.scale = 1.0
        self.offset = (0, 0)

        self._build_styles()
        self._build_ui()
        self._bind_keys()
        self.load_graph()

    # ------------------------------------------------------------------ UI
    def _build_styles(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(".", background=PAPER, foreground=INK, font=(FONT, 11))
        style.configure("TLabelframe", background=PAPER)
        style.configure("TLabelframe.Label", background=PAPER, foreground=ORANGE,
                        font=(FONT, 11, "bold"))
        style.configure("TRadiobutton", background=PAPER)
        style.configure("TCheckbutton", background=PAPER)
        style.configure("Accent.TButton", font=(FONT, 11, "bold"))

    def _build_ui(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        # Left: drawing area
        left = tk.Frame(self, bg=PAPER)
        left.grid(row=0, column=0, sticky="nsew", padx=(16, 8), pady=16)
        left.rowconfigure(1, weight=1)
        left.columnconfigure(0, weight=1)

        self.title_lbl = tk.Label(left, text="", bg=PAPER, fg=INK,
                                  font=(FONT, 18, "bold"), anchor="w")
        self.title_lbl.grid(row=0, column=0, sticky="ew")

        self.canvas = tk.Canvas(left, width=BASE_W, height=BASE_H, bg=CARD,
                                highlightthickness=1, highlightbackground="#E2DDD0")
        self.canvas.grid(row=1, column=0, sticky="nsew", pady=(8, 8))
        self.canvas.bind("<Configure>", self._on_resize)
        self.canvas.bind("<Button-1>", self._on_canvas_click)

        self.msg_lbl = tk.Label(left, text="", bg=INK, fg="white", font=(FONT, 13),
                                anchor="w", padx=14, pady=10, justify="left")
        self.msg_lbl.grid(row=2, column=0, sticky="ew")

        legend = tk.Frame(left, bg=PAPER)
        legend.grid(row=3, column=0, sticky="w", pady=(8, 0))
        self.legend_frontier = None
        for state, text in [("unvisited", "Not visited"), ("frontier", "In queue / on stack"),
                            ("current", "Current"), ("done", "Finished")]:
            fill, outline, _ = NODE_STYLE[state]
            c = tk.Canvas(legend, width=22, height=22, bg=PAPER, highlightthickness=0)
            c.create_oval(3, 3, 19, 19, fill=fill, outline=outline, width=2)
            c.pack(side="left")
            lbl = tk.Label(legend, text=text, bg=PAPER, fg=INK, font=(FONT, 10))
            lbl.pack(side="left", padx=(2, 14))
            if state == "frontier":
                self.legend_frontier = lbl
        c = tk.Canvas(legend, width=30, height=22, bg=PAPER, highlightthickness=0)
        c.create_line(2, 11, 28, 11, fill=ORANGE, width=4)
        c.pack(side="left")
        tk.Label(legend, text="Edge that discovered a vertex", bg=PAPER, fg=INK,
                 font=(FONT, 10)).pack(side="left", padx=(2, 14))
        c = tk.Canvas(legend, width=30, height=22, bg=PAPER, highlightthickness=0)
        c.create_line(2, 11, 28, 11, fill=BLUE, width=4, dash=(6, 3))
        c.pack(side="left")
        tk.Label(legend, text="Edge being checked", bg=PAPER, fg=INK,
                 font=(FONT, 10)).pack(side="left", padx=(2, 0))

        # Right: controls and state
        right = tk.Frame(self, bg=PAPER, width=400)
        right.grid(row=0, column=1, sticky="ns", padx=(8, 16), pady=16)
        right.rowconfigure(3, weight=1)

        ctrl = ttk.LabelFrame(right, text="Setup", padding=10)
        ctrl.grid(row=0, column=0, sticky="ew")
        ctrl.columnconfigure(1, weight=1)

        ttk.Label(ctrl, text="Graph").grid(row=0, column=0, sticky="w", pady=3)
        preset_box = ttk.Combobox(ctrl, textvariable=self.preset_var, state="readonly",
                                  values=list(PRESETS), width=26)
        preset_box.grid(row=0, column=1, sticky="ew", pady=3)
        preset_box.bind("<<ComboboxSelected>>", lambda e: self.load_graph())

        ttk.Label(ctrl, text="Start vertex").grid(row=1, column=0, sticky="w", pady=3)
        self.start_box = ttk.Combobox(ctrl, textvariable=self.start_var, state="readonly", width=26)
        self.start_box.grid(row=1, column=1, sticky="ew", pady=3)
        self.start_box.bind("<<ComboboxSelected>>", lambda e: self.reset())

        ttk.Label(ctrl, text="Algorithm").grid(row=2, column=0, sticky="w", pady=3)
        algo_row = tk.Frame(ctrl, bg=PAPER)
        algo_row.grid(row=2, column=1, sticky="w")
        for name in ALGORITHMS:
            ttk.Radiobutton(algo_row, text=name, value=name, variable=self.algo_var,
                            command=self.reset).pack(side="left", padx=(0, 12))

        ttk.Checkbutton(ctrl, text="Directed graph (Graph(directed=True))",
                        variable=self.directed_var,
                        command=self.load_graph).grid(row=3, column=0, columnspan=2,
                                                      sticky="w", pady=(6, 0))

        run = ttk.LabelFrame(right, text="Run", padding=10)
        run.grid(row=1, column=0, sticky="ew", pady=(10, 0))
        btns = tk.Frame(run, bg=PAPER)
        btns.pack(fill="x")
        self.play_btn = ttk.Button(btns, text="▶ Play", style="Accent.TButton",
                                   command=self.toggle_play)
        self.play_btn.pack(side="left", expand=True, fill="x", padx=(0, 4))
        ttk.Button(btns, text="Step ⏭", command=self.step).pack(side="left", expand=True,
                                                                 fill="x", padx=4)
        ttk.Button(btns, text="⟲ Reset", command=self.reset).pack(side="left", expand=True,
                                                                  fill="x", padx=(4, 0))
        speed = tk.Frame(run, bg=PAPER)
        speed.pack(fill="x", pady=(10, 0))
        ttk.Label(speed, text="Speed").pack(side="left")
        ttk.Label(speed, text="fast").pack(side="left", padx=(10, 2))
        ttk.Scale(speed, from_=150, to=2000, variable=self.speed_var,
                  orient="horizontal").pack(side="left", fill="x", expand=True)
        ttk.Label(speed, text="slow").pack(side="left", padx=(2, 0))

        ds = ttk.LabelFrame(right, text="Data structure", padding=10)
        ds.grid(row=2, column=0, sticky="ew", pady=(10, 0))
        self.ds_canvas = tk.Canvas(ds, width=360, height=DS_H, bg=PAPER, highlightthickness=0)
        self.ds_canvas.pack(fill="x")
        ttk.Label(ds, text="Visit order (output)").pack(anchor="w", pady=(8, 2))
        self.order_lbl = tk.Label(ds, text="", bg=CARD, fg=INK, font=(FONT, 11, "bold"),
                                  wraplength=360, justify="left", anchor="w", padx=8, pady=6,
                                  relief="solid", bd=1)
        self.order_lbl.pack(fill="x")

        logf = ttk.LabelFrame(right, text="Step log", padding=10)
        logf.grid(row=3, column=0, sticky="nsew", pady=(10, 0))
        logf.rowconfigure(0, weight=1)
        logf.columnconfigure(0, weight=1)
        self.log = tk.Text(logf, width=46, height=6, wrap="word", font=(FONT, 10),
                           bg=CARD, fg=INK, relief="flat", state="disabled")
        self.log.grid(row=0, column=0, sticky="nsew")
        sb = ttk.Scrollbar(logf, orient="vertical", command=self.log.yview)
        sb.grid(row=0, column=1, sticky="ns")
        self.log.configure(yscrollcommand=sb.set)
        self.log.tag_configure("num", foreground=MUTED)
        self.log.tag_configure("done", foreground=ORANGE, font=(FONT, 10, "bold"))

    def _bind_keys(self):
        self.bind("<space>", lambda e: self.toggle_play())
        self.bind("<Right>", lambda e: self.step())
        self.bind("<r>", lambda e: self.reset())
        self.bind("<R>", lambda e: self.reset())

    # ------------------------------------------------------------- graph setup
    def load_graph(self):
        preset = PRESETS[self.preset_var.get()]
        self.graph = build_graph(preset, self.directed_var.get())
        self.positions = preset["positions"]
        names = list(self.graph.get_vertices())
        self.start_box["values"] = names
        if self.start_var.get() not in names:
            self.start_var.set(preset["start"])
        self.reset()

    def reset(self):
        self.pause()
        algo = ALGORITHMS[self.algo_var.get()]
        self.steps = algo(self.graph, self.start_var.get())
        self.step_count = 0
        self.snapshot = None
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")

        kind = "Queue (BFS)" if self.algo_var.get() == "BFS" else "Call stack (DFS)"
        self.legend_frontier.configure(
            text="In queue" if self.algo_var.get() == "BFS" else "On call stack")
        direction = "directed" if self.graph.directed else "undirected"
        self.title_lbl.configure(
            text=f"{self.algo_var.get()} from {self.start_var.get()}  ·  {direction} graph")
        self.msg_lbl.configure(text=f"Press Play or Step to start. {kind} is shown on the right.")
        self.render()

    # -------------------------------------------------------------- running
    def step(self):
        if self.steps is None:
            return False
        try:
            self.snapshot = next(self.steps)
        except StopIteration:
            self.pause()
            return False
        self.step_count += 1
        self._log(self.snapshot["msg"], self.snapshot.get("finished", False))
        self.msg_lbl.configure(text=self.snapshot["msg"])
        self.render()
        if self.snapshot.get("finished"):
            self.steps = None
            self.pause()
            return False
        return True

    def toggle_play(self):
        if self.playing:
            self.pause()
        else:
            if self.steps is None:       # finished: start over
                self.reset()
            self.playing = True
            self.play_btn.configure(text="⏸ Pause")
            self._tick()

    def pause(self):
        self.playing = False
        if self.after_id is not None:
            self.after_cancel(self.after_id)
            self.after_id = None
        if hasattr(self, "play_btn"):
            self.play_btn.configure(text="▶ Play")

    def _tick(self):
        self.after_id = None
        if not self.playing:
            return
        if self.step():
            self.after_id = self.after(int(self.speed_var.get()), self._tick)

    def _log(self, msg, finished):
        self.log.configure(state="normal")
        self.log.insert("end", f"{self.step_count:>3}. ", "num")
        self.log.insert("end", msg + "\n", "done" if finished else ())
        self.log.see("end")
        self.log.configure(state="disabled")

    # ------------------------------------------------------------ drawing
    def _on_resize(self, event):
        self.scale = min(event.width / BASE_W, event.height / BASE_H)
        self.offset = ((event.width - BASE_W * self.scale) / 2,
                       (event.height - BASE_H * self.scale) / 2)
        self.render()

    def _xy(self, name):
        x, y = self.positions[name]
        return (self.offset[0] + x * self.scale, self.offset[1] + y * self.scale)

    def _edge_key(self, a, b):
        return (a, b) if self.graph.directed else frozenset((a, b))

    def _on_canvas_click(self, event):
        r = RADIUS * self.scale
        for name in self.positions:
            x, y = self._xy(name)
            if (event.x - x) ** 2 + (event.y - y) ** 2 <= (r + 4) ** 2:
                self.start_var.set(name)
                self.reset()
                return

    def node_state(self, name, snap):
        if not snap or "frontier" not in snap:
            return "unvisited"
        if name == snap["current"]:
            return "current"
        if name in snap["frontier"]:
            return "frontier"
        if name in snap["done"]:
            return "done"
        return "unvisited"

    def render(self):
        if self.graph is None:
            return
        snap = self.snapshot if self.snapshot and "frontier" in self.snapshot else None
        self._draw_graph(snap)
        self._draw_structure(snap)
        order = snap["order"] if snap else []
        self.order_lbl.configure(text="  →  ".join(order) if order else "(nothing yet)")

    def _draw_graph(self, snap):
        cv = self.canvas
        cv.delete("all")
        s = self.scale
        r = RADIUS * s
        tree = {self._edge_key(a, b) for a, b in snap["tree"]} if snap else set()
        checking = self._edge_key(*snap["checking"]) if snap and snap["checking"] else None

        # Edges (each undirected edge drawn once)
        drawn = set()
        for v in self.graph:
            for nb in v.get_connections():
                key = self._edge_key(v.id, nb.id)
                if key in drawn:
                    continue
                drawn.add(key)
                (x1, y1), (x2, y2) = self._xy(v.id), self._xy(nb.id)
                dx, dy = x2 - x1, y2 - y1
                dist = max((dx * dx + dy * dy) ** 0.5, 1)
                ux, uy = dx / dist, dy / dist
                sx, sy = x1 + ux * r, y1 + uy * r
                ex, ey = x2 - ux * (r + 2), y2 - uy * (r + 2)

                colour, width, dash = EDGE, 3, ()
                if key in tree:
                    colour, width = ORANGE, 6
                if key == checking:
                    colour, width, dash = BLUE, 6, (10, 5)
                cv.create_line(sx, sy, ex, ey, fill=colour, width=width * max(s, 0.6),
                               dash=dash, capstyle="round",
                               arrow="last" if self.graph.directed else "none",
                               arrowshape=(16 * s, 20 * s, 7 * s))

                # Weight label, nudged off the line
                mx, my = (x1 + x2) / 2, (y1 + y2) / 2
                px, py = -uy * 18 * s, ux * 18 * s
                label = str(v.get_weight(nb))
                tid = cv.create_text(mx + px, my + py, text=label, fill=BLUE,
                                     font=(FONT, max(int(11 * s), 8), "bold"))
                bx1, by1, bx2, by2 = cv.bbox(tid)
                rid = cv.create_rectangle(bx1 - 4, by1 - 1, bx2 + 4, by2 + 1,
                                          fill=CARD, outline="")
                cv.tag_lower(rid, tid)

        # Vertices
        order = snap["order"] if snap else []
        start = self.start_var.get()
        for name in self.positions:
            x, y = self._xy(name)
            fill, outline, text_col = NODE_STYLE[self.node_state(name, snap)]
            if name == start and not snap:
                outline = ORANGE
            cv.create_oval(x - r, y - r, x + r, y + r, fill=fill, outline=outline,
                           width=4 * max(s, 0.6))
            if name in order:
                cv.create_text(x, y, text=str(order.index(name) + 1), fill=text_col,
                               font=(FONT, max(int(14 * s), 9), "bold"))
            elif name == start:
                cv.create_text(x, y, text="S", fill=ORANGE,
                               font=(FONT, max(int(13 * s), 9), "bold"))
            nid = cv.create_text(x, y + r + 10 * s, text=name, fill=INK, anchor="n",
                                 font=(FONT, max(int(12 * s), 8), "bold"))
            bx1, by1, bx2, by2 = cv.bbox(nid)
            bg = cv.create_rectangle(bx1 - 3, by1, bx2 + 3, by2, fill=CARD, outline="")
            cv.tag_lower(bg, nid)

        if not snap:
            cv.create_text(12, 12, anchor="nw", fill=MUTED, font=(FONT, 10),
                           text="Tip: click a vertex to start the search there.")

    def _draw_structure(self, snap):
        cv = self.ds_canvas
        cv.delete("all")
        is_bfs = self.algo_var.get() == "BFS"
        title = "Queue  (dequeue from the front)" if is_bfs else "Call stack  (top = running call)"
        cv.create_text(4, 4, anchor="nw", text=title, fill=INK, font=(FONT, 11, "bold"))

        items = snap["frontier"] if snap else []
        if not is_bfs:
            items = list(reversed(items))                    # top of stack first
        if not items:
            cv.create_text(4, 36, anchor="nw", fill=MUTED, font=(FONT, 11),
                           text="(empty)" if snap else "(not started)")
            return

        box_h, gap, y = 26, 4, 32
        max_rows = (DS_H - y - 18) // (box_h + gap)
        for i, name in enumerate(items[:max_rows]):
            label = name if is_bfs else f"dfs({name})"
            first = i == 0
            cv.create_rectangle(4, y, 300, y + box_h,
                                fill=ORANGE_LT if first else CARD,
                                outline=ORANGE if first else "#C9C3B4", width=2 if first else 1)
            cv.create_text(14, y + box_h / 2, anchor="w", text=label, fill=INK,
                           font=("Courier", 11, "bold" if first else "normal"))
            if first:
                cv.create_text(310, y + box_h / 2, anchor="w", fill=ORANGE,
                               font=(FONT, 10, "bold"), text="◀ front" if is_bfs else "◀ top")
            y += box_h + gap
        if len(items) > max_rows:
            cv.create_text(4, y, anchor="nw", fill=MUTED, font=(FONT, 10),
                           text=f"… and {len(items) - max_rows} more")


# ============================================================================
# 5. Self-test: the GUI's order must match the notebook's functions
# ============================================================================

def notebook_bfs(graph, start_vertex_id):
    start_vertex = graph.get_vertex(start_vertex_id)
    visited, queue, order = {start_vertex}, [start_vertex], []
    while queue:
        cur = queue.pop(0)
        order.append(cur.get_id())
        for nb in cur.get_connections():
            if nb not in visited:
                visited.add(nb)
                queue.append(nb)
    return order


def notebook_dfs(vertex, visited=None, order=None):
    visited = set() if visited is None else visited
    order = [] if order is None else order
    visited.add(vertex)
    order.append(vertex.get_id())
    for nb in vertex.get_connections():
        if nb not in visited:
            notebook_dfs(nb, visited, order)
    return order


def self_test():
    for pname, preset in PRESETS.items():
        for directed in (False, True):
            g = build_graph(preset, directed)
            for start in g.get_vertices():
                for algo, ref in (("BFS", notebook_bfs(g, start)),
                                  ("DFS", notebook_dfs(g.get_vertex(start)))):
                    *_, last = ALGORITHMS[algo](g, start)
                    assert last["order"] == ref, (pname, directed, start, algo, last["order"], ref)
    g = build_graph(PRESETS["Cities (notebook example)"], False)
    *_, b = bfs_steps(g, "New York")
    *_, d = dfs_steps(g, "New York")
    print("BFS from New York:", b["order"])
    print("DFS from New York:", d["order"])
    print("All checks passed: the GUI's orders match the notebook's bfs() and run_dfs().")


if __name__ == "__main__":
    if "--test" in sys.argv:
        self_test()
    else:
        TraversalApp().mainloop()
