#!/usr/bin/env python3
"""
Graph Search Teacher
====================
An interactive Tkinter app that teaches graph search algorithms step by step:

    * Breadth-First Search (BFS)          - queue (FIFO)
    * Depth-First Search (DFS)            - stack (LIFO)
    * Uniform-Cost Search (UCS/Dijkstra)  - priority queue ordered by g
    * Greedy Best-First Search            - priority queue ordered by h
    * A* Search                           - priority queue ordered by f = g + h

Features
    - Step forward / backward, play / pause with adjustable speed
    - Highlighted pseudocode line for every step + plain-English explanation
    - Live view of the frontier (queue / stack / priority queue)
    - Colour-coded nodes, visit-order badges, search-tree edges, final path
    - Editable graphs: add / move / delete nodes and edges, set weights,
      directed or undirected, several presets and a random generator
    - Quiz mode: predict which node leaves the frontier next
    - "Learn" tab with theory, properties and complexity of each algorithm

Requires only the Python standard library (Python 3.8+ with Tkinter).
Run:  python graph_search_teacher.py
"""

import heapq
import math
import random
import tkinter as tk
from collections import deque
from tkinter import messagebox, simpledialog, ttk
import tkinter.font as tkfont

# --------------------------------------------------------------------------
# Constants
# --------------------------------------------------------------------------
SCALE = 40.0        # pixels per unit of cost for automatic edge weights
NODE_R = 20         # node radius in pixels

COL = {
    "node": "#eceff1",
    "outline": "#546e7a",
    "frontier": "#ffd54f",
    "current": "#ff7043",
    "explored": "#64b5f6",
    "path": "#66bb6a",
    "edge": "#b0bec5",
    "tree": "#1e88e5",
    "examine": "#ff5722",
    "path_edge": "#2e7d32",
    "start": "#2e7d32",
    "goal": "#c62828",
    "text": "#263238",
    "badge": "#37474f",
}

ALG_LIST = ["BFS", "DFS", "UCS (Dijkstra)", "Greedy Best-First", "A*"]
WEIGHTED = {"UCS (Dijkstra)", "A*"}
HEURISTIC = {"Greedy Best-First", "A*"}
NEEDS_GOAL = {"Greedy Best-First", "A*"}

FRONTIER_TITLE = {
    "BFS": "Frontier = QUEUE (FIFO)   - first line leaves next",
    "DFS": "Frontier = STACK (LIFO)   - top line leaves next",
    "UCS (Dijkstra)": "Frontier = PRIORITY QUEUE by g (lowest first)",
    "Greedy Best-First": "Frontier = PRIORITY QUEUE by h (lowest first)",
    "A*": "Frontier = PRIORITY QUEUE by f = g + h",
}


def name_key(n):
    """Sort A, B, ..., Z, AA, AB ... naturally."""
    return (len(n), n)


def num(x):
    """Pretty number: 4 -> '4', 3.25 -> '3.25'."""
    return f"{round(x, 2):g}"


# --------------------------------------------------------------------------
# Graph model
# --------------------------------------------------------------------------
class Graph:
    def __init__(self):
        self.nodes = {}        # name -> [x, y]
        self.edges = {}        # (u, v) -> weight or None (None = automatic)
        self.directed = False

    # geometry / weights ---------------------------------------------------
    def dist(self, a, b):
        (x1, y1), (x2, y2) = self.nodes[a], self.nodes[b]
        return math.hypot(x2 - x1, y2 - y1)

    def auto_weight(self, a, b):
        return max(1, math.ceil(self.dist(a, b) / SCALE))

    def edge_key(self, a, b):
        if (a, b) in self.edges:
            return (a, b)
        if not self.directed and (b, a) in self.edges:
            return (b, a)
        return None

    def has_edge(self, a, b):
        return self.edge_key(a, b) is not None

    def weight(self, a, b):
        k = self.edge_key(a, b)
        w = self.edges[k]
        return self.auto_weight(*k) if w is None else w

    def neighbors(self, u):
        out = set()
        for (a, b) in self.edges:
            if a == u:
                out.add(b)
            elif b == u and not self.directed:
                out.add(a)
        return sorted(out, key=name_key)

    # editing --------------------------------------------------------------
    def next_name(self):
        i = 1
        while True:
            j, s = i, ""
            while j > 0:                       # bijective base-26: A..Z, AA..
                j, r = divmod(j - 1, 26)
                s = chr(65 + r) + s
            if s not in self.nodes:
                return s
            i += 1

    def add_node(self, x, y, name=None):
        name = name or self.next_name()
        self.nodes[name] = [x, y]
        return name

    def add_edge(self, a, b, w=None):
        if a == b or self.has_edge(a, b):
            return False
        self.edges[(a, b)] = w
        return True

    def remove_node(self, n):
        self.nodes.pop(n, None)
        self.edges = {k: v for k, v in self.edges.items() if n not in k}

    def heuristic(self, n, goal):
        """Straight-line distance in cost units (admissible for auto weights)."""
        return self.dist(n, goal) / SCALE


def build_path(parent, node):
    path = []
    while node is not None:
        path.append(node)
        node = parent.get(node)
    return path[::-1]


def path_cost(G, path):
    return sum(G.weight(a, b) for a, b in zip(path, path[1:]))


# --------------------------------------------------------------------------
# Algorithm tracing: every algorithm records a list of snapshots ("steps")
# --------------------------------------------------------------------------
class Tracer:
    def __init__(self):
        self.steps = []

    def add(self, line, msg, **kw):
        step = dict(line=line, msg=msg, current=None, edge=None, frontier=[],
                    fnodes=set(), reached=set(), explored=[], parent={}, g={},
                    path=None, kind=None, done=False, found=None)
        step.update(kw)
        self.steps.append(step)


def intro_msg(alg, start, goal):
    target = f"to the goal {goal}" if goal else "with NO goal (full traversal)"
    return (f"Ready to run {alg} from {start} {target}. "
            "Press  Step >  (or the Right-arrow key) to execute one step at a time.")


def not_goal_msg(node, goal):
    if goal is None:
        return f"No goal is set, so we simply expand {node} and keep exploring."
    return f"{node} is not the goal ({goal}), so expand it: look at its neighbors."


def found_msg(G, path, extra=""):
    return (f"GOAL {path[-1]} REACHED!  Follow the parent links back to the start: "
            f"{' -> '.join(path)}   ({len(path) - 1} edges, total cost {num(path_cost(G, path))}). {extra}")


def fail_msg(goal, explored):
    if goal is None:
        return ("The frontier is empty, so the traversal is finished. "
                f"Expansion order: {', '.join(explored)}.")
    return (f"The frontier is empty and the goal {goal} was never reached: "
            "it is unreachable from the start node. Return FAILURE.")


# ---- BFS -----------------------------------------------------------------
def run_bfs(G, start, goal):
    T = Tracer()
    queue, reached, parent, explored = deque(), set(), {}, []

    def snap(line, msg, **kw):
        T.add(line, msg, frontier=list(queue), fnodes=set(queue),
              reached=set(reached), explored=list(explored), parent=dict(parent), **kw)

    snap(0, intro_msg("BFS", start, goal))
    queue.append(start)
    reached.add(start)
    parent[start] = None
    snap(1, f"Put the start node {start} into the queue and mark it as reached.")
    while queue:
        snap(2, f"The queue is not empty ({len(queue)} waiting), so keep going.")
        node = queue.popleft()
        explored.append(node)
        snap(3, f"Dequeue {node} from the FRONT of the queue. FIFO means the node that was "
                f"discovered earliest is expanded first, so BFS spreads out level by level.",
             current=node, kind="pop")
        if node == goal:
            path = build_path(parent, node)
            snap(4, found_msg(G, path, "BFS always finds the path with the FEWEST edges."),
                 current=node, path=path, done=True, found=True)
            return T.steps
        snap(4, not_goal_msg(node, goal), current=node)
        nbrs = G.neighbors(node)
        if not nbrs:
            snap(5, f"{node} has no neighbors to look at.", current=node)
        for n in nbrs:
            if n in reached:
                snap((5, 6), f"Neighbor {n} was already reached earlier - skip it, so no node "
                             f"enters the queue twice (this is what prevents infinite loops on cycles).",
                     current=node, edge=(node, n))
            else:
                reached.add(n)
                parent[n] = node
                queue.append(n)
                snap((6, 7, 8), f"Neighbor {n} is new: mark it reached, remember parent[{n}] = {node}, "
                                f"and enqueue it at the BACK of the queue.",
                     current=node, edge=(node, n))
    snap(9, fail_msg(goal, explored), done=True, found=None if goal is None else False)
    return T.steps


# ---- DFS -----------------------------------------------------------------
def run_dfs(G, start, goal):
    T = Tracer()
    stack, visited, parent, explored = [], set(), {}, []

    def snap(line, msg, **kw):
        items = [f"{n}   (pushed by {p})" if p else f"{n}   (start)" for n, p in reversed(stack)]
        T.add(line, msg, frontier=items,
              fnodes={n for n, _ in stack if n not in visited},
              reached=visited | {n for n, _ in stack}, explored=list(explored),
              parent=dict(parent), **kw)

    snap(0, intro_msg("DFS", start, goal))
    stack.append((start, None))
    snap(1, f"Push the start node {start} onto the stack.")
    while stack:
        snap(2, f"The stack is not empty ({len(stack)} item(s)), so keep going.")
        node, p = stack.pop()
        if node in visited:
            snap((3, 4), f"Pop {node} from the TOP of the stack - but {node} was already visited "
                         f"(it had been pushed more than once). Skip it and continue.",
                 current=node, kind="pop")
            continue
        visited.add(node)
        parent[node] = p
        explored.append(node)
        par = f" It was pushed by {p}, so parent[{node}] = {p}." if p else ""
        snap((3, 5), f"Pop {node} from the TOP of the stack and mark it visited.{par} LIFO means the most "
                     f"recently pushed node goes first, so DFS dives deeper before it backtracks.",
             current=node, kind="pop")
        if node == goal:
            path = build_path(parent, node)
            snap(6, found_msg(G, path, "Note: DFS does NOT guarantee the shortest path."),
                 current=node, path=path, done=True, found=True)
            return T.steps
        snap(6, not_goal_msg(node, goal), current=node)
        nbrs = G.neighbors(node)
        if nbrs:
            snap(7, f"Neighbors of {node} in alphabetical order: {', '.join(nbrs)}. We push them in "
                    f"REVERSE order so that {nbrs[0]} ends up on top and is explored first.",
                 current=node)
        else:
            snap(7, f"{node} has no neighbors - a dead end. DFS will backtrack to whatever is "
                    f"on top of the stack.", current=node)
        for n in reversed(nbrs):
            if n in visited:
                snap(8, f"{n} is already visited - don't push it.", current=node, edge=(node, n))
            else:
                stack.append((n, node))
                snap((8, 9), f"{n} is not visited yet, so push it onto the stack (remembering it came "
                             f"from {node}).", current=node, edge=(node, n))
    snap(10, fail_msg(goal, explored), done=True, found=None if goal is None else False)
    return T.steps


# ---- UCS and A* (same skeleton, different priority) -----------------------
def run_best_first(G, start, goal, use_h):
    alg = "A*" if use_h else "UCS"
    T = Tracer()
    h = (lambda n: G.heuristic(n, goal)) if use_h else (lambda n: 0.0)
    pq, g, parent, explored, closed = [], {}, {}, [], set()

    def fmt(entry):
        pri, _, n, gv = entry
        stale = n in closed or gv > g.get(n, math.inf) + 1e-9
        if use_h:
            s = f"{n:<3} f={pri:5.1f}  (g={num(gv)} + h={h(n):.1f})"
        else:
            s = f"{n:<3} g={num(gv)}"
        return s + ("   [stale]" if stale else "")

    def snap(line, msg, **kw):
        T.add(line, msg, frontier=[fmt(e) for e in sorted(pq)],
              fnodes={e[2] for e in pq if e[2] not in closed},
              reached=set(g), explored=list(explored), parent=dict(parent), g=dict(g), **kw)

    intro = intro_msg(alg, start, goal)
    if use_h:
        bad = [k for k in G.edges if G.weight(*k) < G.dist(*k) / SCALE - 1e-9]
        if bad:
            intro += (f"  WARNING: {len(bad)} edge(s) cost less than their length, so the straight-line "
                      "heuristic can overestimate - A* may then miss the optimal path.")
    snap(0, intro)
    g[start] = 0
    parent[start] = None
    heapq.heappush(pq, (h(start), name_key(start), start, 0))
    if use_h:
        snap(1, f"Set g({start}) = 0 and push {start} with f = g + h = 0 + {h(start):.1f}. "
                f"h is the straight-line distance to {goal}.")
    else:
        snap(1, f"Set g({start}) = 0 (cost to reach the start is zero) and push {start} with priority 0.")
    key_name = "f = g + h" if use_h else "path cost g"
    while pq:
        snap(2, f"The priority queue is not empty ({len(pq)} entries), so keep going.")
        pri, _, node, gv = heapq.heappop(pq)
        if node in closed:
            snap((3, 4), f"Pop {node} (priority {pri:.1f}) - but {node} was already expanded through a "
                         f"cheaper route. This old entry is STALE, skip it.", current=node, kind="pop")
            continue
        closed.add(node)
        explored.append(node)
        snap((3, 5), f"Pop {node}: it has the lowest {key_name} in the queue "
                     f"({pri:.1f}). Its cost g({node}) = {num(g[node])} is now final. Mark it explored.",
             current=node, kind="pop")
        if node == goal:
            path = build_path(parent, node)
            snap(6, found_msg(G, path, f"Because nodes leave the queue in order of {key_name}, "
                                       "this is the cheapest path."),
                 current=node, path=path, done=True, found=True)
            return T.steps
        snap(6, not_goal_msg(node, goal), current=node)
        nbrs = G.neighbors(node)
        if not nbrs:
            snap(7, f"{node} has no neighbors.", current=node)
        for n in nbrs:
            w = G.weight(node, n)
            new_g = round(g[node] + w, 6)
            calc = f"Edge {node}->{n} costs {num(w)}: new_g = {num(g[node])} + {num(w)} = {num(new_g)}"
            if n in closed:
                snap((7, 8, 9), f"{calc}. But {n} is already explored (its best cost is final) - skip.",
                     current=node, edge=(node, n))
            elif n in g and new_g >= g[n]:
                snap((7, 8, 9), f"{calc}, which is NOT better than the known g({n}) = {num(g[n])}. "
                                f"Keep the old route.", current=node, edge=(node, n))
            else:
                old = g.get(n)
                g[n] = new_g
                parent[n] = node
                pri_n = new_g + h(n)
                heapq.heappush(pq, (pri_n, name_key(n), n, new_g))
                how = (f"which improves the old g({n}) = {num(old)}" if old is not None
                       else f"the first route found to {n}")
                pushed = (f"f = {num(new_g)} + h({n}) {h(n):.1f} = {pri_n:.1f}" if use_h
                          else f"priority {num(new_g)}")
                snap((8, 9, 10, 11), f"{calc}, {how}. Set g({n}) = {num(new_g)}, parent[{n}] = {node}, "
                                     f"and push {n} with {pushed}.", current=node, edge=(node, n))
    snap(12, fail_msg(goal, explored), done=True, found=None if goal is None else False)
    return T.steps


def run_ucs(G, start, goal):
    return run_best_first(G, start, goal, use_h=False)


def run_astar(G, start, goal):
    return run_best_first(G, start, goal, use_h=True)


# ---- Greedy best-first -----------------------------------------------------
def run_greedy(G, start, goal):
    T = Tracer()
    h = lambda n: G.heuristic(n, goal)
    pq, reached, parent, explored = [], set(), {}, []

    def snap(line, msg, **kw):
        T.add(line, msg, frontier=[f"{n:<3} h={p:.1f}" for p, _, n in sorted(pq)],
              fnodes={e[2] for e in pq}, reached=set(reached), explored=list(explored),
              parent=dict(parent), **kw)

    snap(0, intro_msg("Greedy Best-First", start, goal))
    heapq.heappush(pq, (h(start), name_key(start), start))
    reached.add(start)
    parent[start] = None
    snap(1, f"Push {start} with priority h({start}) = {h(start):.1f} (straight-line distance to {goal}).")
    while pq:
        snap(2, f"The priority queue is not empty ({len(pq)} entries), so keep going.")
        pri, _, node = heapq.heappop(pq)
        explored.append(node)
        snap(3, f"Pop {node}: it has the smallest h = {pri:.1f}, i.e. it LOOKS closest to the goal. "
                f"Greedy ignores how much it already cost to get here.", current=node, kind="pop")
        if node == goal:
            path = build_path(parent, node)
            snap(4, found_msg(G, path, "Greedy is fast but this path is NOT guaranteed to be the cheapest "
                                       "- compare with A*!"),
                 current=node, path=path, done=True, found=True)
            return T.steps
        snap(4, not_goal_msg(node, goal), current=node)
        nbrs = G.neighbors(node)
        if not nbrs:
            snap(5, f"{node} has no neighbors.", current=node)
        for n in nbrs:
            if n in reached:
                snap((5, 6), f"Neighbor {n} was already reached - skip it.", current=node, edge=(node, n))
            else:
                reached.add(n)
                parent[n] = node
                heapq.heappush(pq, (h(n), name_key(n), n))
                snap((6, 7, 8), f"Neighbor {n} is new: mark reached, parent[{n}] = {node}, push with "
                                f"h({n}) = {h(n):.1f}.", current=node, edge=(node, n))
    snap(9, fail_msg(goal, explored), done=True, found=False)
    return T.steps


RUNNERS = {
    "BFS": run_bfs,
    "DFS": run_dfs,
    "UCS (Dijkstra)": run_ucs,
    "Greedy Best-First": run_greedy,
    "A*": run_astar,
}

PSEUDO = {
    "BFS": [
        "BFS(start, goal):",
        "  queue <- [start];  reached <- {start}",
        "  while queue is not empty:",
        "    node <- queue.dequeue()     # from FRONT",
        "    if node == goal: return path(node)",
        "    for each neighbor n of node:",
        "      if n not in reached:",
        "        reached.add(n); parent[n] <- node",
        "        queue.enqueue(n)          # at BACK",
        "  return FAILURE",
    ],
    "DFS": [
        "DFS(start, goal):",
        "  stack <- [start]",
        "  while stack is not empty:",
        "    node <- stack.pop()          # from TOP",
        "    if node in visited: continue",
        "    visited.add(node)",
        "    if node == goal: return path(node)",
        "    for each neighbor n (reversed):",
        "      if n not in visited:",
        "        stack.push(n)   # parent[n] <- node",
        "  return FAILURE",
    ],
    "UCS (Dijkstra)": [
        "UCS(start, goal):          # = Dijkstra",
        "  g[start] <- 0;  PQ <- {start: 0}",
        "  while PQ is not empty:",
        "    node <- PQ.pop_min()      # lowest g",
        "    if node in explored: continue",
        "    explored.add(node)",
        "    if node == goal: return path(node)",
        "    for each neighbor n, edge cost w:",
        "      new_g <- g[node] + w",
        "      if n not explored and new_g < g[n]:",
        "        g[n] <- new_g; parent[n] <- node",
        "        PQ.push(n, priority = new_g)",
        "  return FAILURE",
    ],
    "Greedy Best-First": [
        "Greedy(start, goal):",
        "  PQ <- {start: h(start)};  reached <- {start}",
        "  while PQ is not empty:",
        "    node <- PQ.pop_min()      # lowest h",
        "    if node == goal: return path(node)",
        "    for each neighbor n of node:",
        "      if n not in reached:",
        "        reached.add(n); parent[n] <- node",
        "        PQ.push(n, priority = h(n))",
        "  return FAILURE",
    ],
    "A*": [
        "A*(start, goal):",
        "  g[start] <- 0;  PQ <- {start: h(start)}",
        "  while PQ is not empty:",
        "    node <- PQ.pop_min()      # lowest f=g+h",
        "    if node in explored: continue",
        "    explored.add(node)",
        "    if node == goal: return path(node)",
        "    for each neighbor n, edge cost w:",
        "      new_g <- g[node] + w",
        "      if n not explored and new_g < g[n]:",
        "        g[n] <- new_g; parent[n] <- node",
        "        PQ.push(n, priority = new_g + h(n))",
        "  return FAILURE",
    ],
}

# --------------------------------------------------------------------------
# Teaching text
# --------------------------------------------------------------------------
LEARN = {
    "BFS": """# Breadth-First Search (BFS)
Idea: explore the graph in "rings". First every node 1 edge away from the start, then every node 2 edges away, and so on, like ripples on a pond.

## Data structure
A QUEUE - First In, First Out. New nodes join at the BACK; the next node to expand leaves from the FRONT.

## How it works
1. Put the start node in the queue and mark it reached.
2. Repeatedly take the node at the front of the queue.
3. If it is the goal, rebuild the path by following parent links.
4. Otherwise add every neighbor that has not been reached yet to the back of the queue, remembering who discovered it (its parent).

## Properties
- Complete: YES - if the goal is reachable, BFS finds it.
- Optimal: YES when all edges cost the same: it finds the path with the FEWEST EDGES. With different edge costs it can be wrong - use UCS instead.
- Time: O(V + E)      Space: O(V)
- Weak spot: the frontier holds a whole "level", which can be huge in wide graphs.

## Watch in the visualizer
- The order badges grow level by level (the "depth" label under each node).
- The blue tree edges form a shortest-path tree from the start.
- Try the "Binary tree" preset: BFS reads the tree row by row.

## Used for
Shortest paths in unweighted graphs, "degrees of separation" in social networks, web crawling, solving puzzles in the fewest moves, finding connected components.
""",
    "DFS": """# Depth-First Search (DFS)
Idea: go as DEEP as possible along one branch, and only when you hit a dead end, back up (backtrack) and try the next branch. Like exploring a maze by always keeping one hand on the wall.

## Data structure
A STACK - Last In, First Out. The node pushed most recently is popped first. (Recursive DFS uses the program's call stack instead.)

## How it works
1. Push the start node.
2. Pop the top node. If it was already visited, skip it.
3. Mark it visited; if it is the goal, rebuild the path.
4. Push its unvisited neighbors (in reverse order, so the alphabetically first one is explored first).

## Properties
- Complete: YES on finite graphs when we keep a visited set (without it, DFS can loop forever on cycles).
- Optimal: NO - the first path it finds may be long and winding.
- Time: O(V + E)      Space: O(V) worst case, but only O(depth) on trees with the recursive version.

## Watch in the visualizer
- The order badges follow one long chain before jumping back.
- Nodes may be pushed more than once; the extra copies are skipped when popped.
- Try the "Classic" preset with goal J: compare the DFS path to the BFS path.

## Used for
Detecting cycles, topological sorting, finding connected / strongly connected components, maze generation, solving puzzles with backtracking (Sudoku, N-Queens).
""",
    "UCS (Dijkstra)": """# Uniform-Cost Search (UCS) / Dijkstra's algorithm
Idea: always expand the node that is CHEAPEST to reach from the start so far. It is like BFS, but rings are measured in total cost instead of number of edges.

## Data structure
A PRIORITY QUEUE ordered by g(n) = cost of the best known path from the start to n.

## How it works
1. g(start) = 0; push start.
2. Pop the node with the lowest g. If it was already explored, the entry is stale - skip it.
3. Its g is now FINAL. If it is the goal, done.
4. For each neighbor, compute new_g = g(node) + edge cost. If it is better than the known g(n), update g(n) and parent, and push n. ("Relaxing" an edge.)

## Properties
- Complete: YES (with positive edge costs).
- Optimal: YES - it always returns the cheapest path. Edge costs must be NON-NEGATIVE.
- Time: O((V + E) log V) with a binary heap.
- It explores in all directions - it has no idea where the goal is.

## Watch in the visualizer
- The g values under nodes; watch a g value DROP when a cheaper route is found.
- Stale entries in the queue (marked [stale]).
- Try "Weighted roads": BFS takes the 2-edge road, UCS finds the cheaper 4-edge one.
- Set Goal to "(none)" to compute the cheapest distance to EVERY node (classic Dijkstra).

## Used for
GPS / route planning, network routing (OSPF), any shortest path with weighted edges.
""",
    "Greedy Best-First": """# Greedy Best-First Search
Idea: always go towards whatever LOOKS closest to the goal, according to a heuristic h(n). It ignores the cost already paid.

## Heuristic used here
h(n) = straight-line (Euclidean) distance from n to the goal, measured in the same units as the edge costs (1 unit = 40 pixels).

## Data structure
A PRIORITY QUEUE ordered by h(n).

## Properties
- Complete: YES on finite graphs with a reached set (can get stuck in loops otherwise).
- Optimal: NO - it is easily fooled by walls, detours and expensive edges.
- Often VERY fast when the heuristic is good: few nodes expanded.
- Time / Space: O(b^m) in the worst case, but usually far less.

## Watch in the visualizer
- The h values under each node.
- Try the "Grid maze" preset: Greedy rushes towards the goal and runs into the wall.
- Try "Weighted roads": Greedy picks the direct but expensive road.
- Compare the number of expanded nodes and the path cost with A*.
""",
    "A*": """# A* Search
Idea: combine the best of UCS and Greedy. Rank every node by
        f(n) = g(n) + h(n)
g(n) = cost already paid to reach n (from UCS), h(n) = estimated cost still to go (from Greedy). f(n) estimates the total cost of the cheapest path through n.

## Data structure
A PRIORITY QUEUE ordered by f = g + h.

## The heuristic matters
- ADMISSIBLE: h never overestimates the true remaining cost. Then A* is optimal.
- CONSISTENT: h(u) <= cost(u, v) + h(v) for every edge. Then a node's g is final when it is popped (no re-opening needed).
- Here h = straight-line distance / 40 px and automatic edge costs are ceil(length / 40), so h is admissible and consistent. If you right-click an edge and give it a cost smaller than its length, h may overestimate - the app will warn you.
- h = 0 turns A* into UCS. A perfect h makes A* walk straight to the goal.

## Properties
- Complete: YES.   Optimal: YES (with an admissible heuristic).
- Expands far fewer nodes than UCS when h is informative.
- Time / Space: exponential in the worst case, but excellent in practice; memory is the usual bottleneck.

## Watch in the visualizer
- The g, h and f values under each node.
- A* expands nodes "pointing towards" the goal but still backs off from expensive detours.
- Compare the expansion count with UCS (same answer, less work) and the path cost with Greedy (Greedy may be faster but more expensive).

## Used for
Path-finding in games and robotics, GPS navigation, puzzle solving (8-puzzle, Rubik's cube with pattern databases), planning.
""",
}

COMMON_LEARN = """
# Key vocabulary
- FRONTIER (open list): discovered nodes waiting to be expanded. Its data structure decides the algorithm!  Queue -> BFS, Stack -> DFS, Priority queue -> UCS / Greedy / A*.
- EXPANDING a node: taking it out of the frontier and looking at its neighbors.
- EXPLORED / VISITED (closed set): nodes already expanded - we never need to expand them again.
- PARENT pointers: who discovered each node. Following them backwards from the goal rebuilds the path. Together they form the SEARCH TREE (blue edges).
- g(n): cost of the best known path from start to n.   h(n): estimated cost from n to the goal.

# Comparison
Algorithm   Frontier          Complete  Optimal              Uses h?
BFS         queue (FIFO)      yes       yes, if equal costs  no
DFS         stack (LIFO)      yes*      no                   no
UCS         PQ by g           yes       yes                  no
Greedy      PQ by h           yes*      no                   yes
A*          PQ by g + h       yes       yes (admissible h)   yes
(* on finite graphs with a visited / reached set)
"""

HELP_TEXT = """# Running a search
- Choose an Algorithm, a Start and a Goal at the top. Goal "(none)" explores the whole reachable graph (BFS, DFS, UCS).
- Step >  (Right arrow): execute one step.   < Back  (Left arrow): undo one step.
- Play / Pause (Space): animate. Drag the Delay slider to change the speed.
- |< Reset (Home) and Finish >| (End) jump to the beginning / end.

# Reading the picture
- Grey: not discovered yet.   Yellow: in the frontier.   Orange: being expanded right now.   Blue: already expanded.   Green: final path.
- The small dark badge on a node = the order in which it was expanded.
- Blue edges = parent links (the search tree). The orange edge = the edge being examined now.
- Text under the node: depth (BFS/DFS), g (UCS), h (Greedy) or g, h, f (A*).
- Thick green ring = start, thick red ring = goal.

# Building your own graph (Mouse tool)
- Move: drag nodes around.
- Add node: click on empty space.
- Add edge: click a node, then another node.
- Delete: click a node or an edge.
- RIGHT-click a node: set it as start / goal, or delete it.
- RIGHT-click an edge: set its cost, reset it to automatic, reverse it, or delete it.
- Automatic edge cost = ceil(edge length / 40 px). Moving nodes changes automatic costs.
- "Directed" makes every edge one-way (drawn as an arrow from the first node you clicked).

# Quiz mode
Turn on "Quiz mode" and press Step. Whenever the algorithm is about to take a node out of the frontier, you must first CLICK the node you think comes next. Your score is shown below the frontier.

# Suggested experiments
1. "Binary tree": run BFS, then DFS. Compare the badge order.
2. "Classic": BFS vs DFS from A to J. Which path is shorter?
3. "Weighted roads": BFS vs UCS. Fewest edges is not cheapest!
4. "Grid maze": Greedy vs A* vs UCS. Compare expanded counts and path costs.
5. "Directed graph": set the goal to Z. Why is it unreachable?
"""


# --------------------------------------------------------------------------
# Preset graphs  (edges: "A-B" or "A-B:7" for a fixed cost)
# --------------------------------------------------------------------------
def _grid_preset():
    nodes, edges = {}, []
    names = [chr(65 + i) for i in range(20)]
    for r in range(4):
        for c in range(5):
            nodes[names[r * 5 + c]] = (90 + 150 * c, 80 + 145 * r)
    walls = {"L-Q", "M-R", "N-S", "O-T", "G-H", "M-N", "I-N"}
    for r in range(4):
        for c in range(5):
            a = names[r * 5 + c]
            if c < 4:
                edges.append(f"{a}-{names[r * 5 + c + 1]}")
            if r < 3:
                edges.append(f"{a}-{names[(r + 1) * 5 + c]}")
    edges = [e for e in edges if e not in walls]
    return dict(nodes=nodes, edges=edges, start="A", goal="T")


PRESETS = {
    "Classic (10 nodes)": dict(
        nodes=dict(A=(80, 280), B=(210, 140), C=(210, 420), D=(370, 80), E=(370, 280),
                   F=(370, 480), G=(530, 160), H=(530, 380), I=(690, 250), J=(690, 480)),
        edges="A-B A-C B-D B-E C-E C-F D-G E-G E-H F-H F-J G-I H-I H-J".split(),
        start="A", goal="J"),
    "Binary tree": dict(
        nodes=dict(A=(400, 60), B=(200, 180), C=(600, 180), D=(100, 310), E=(300, 310),
                   F=(500, 310), G=(700, 310), H=(50, 450), I=(150, 450), J=(250, 450),
                   K=(350, 450), L=(450, 450), M=(550, 450), N=(650, 450), O=(750, 450)),
        edges="A-B A-C B-D B-E C-F C-G D-H D-I E-J E-K F-L F-M G-N G-O".split(),
        start="A", goal="M"),
    "Weighted roads (BFS vs UCS)": dict(
        nodes=dict(A=(80, 300), E=(240, 150), X=(420, 90), G=(740, 300),
                   B=(220, 450), C=(420, 500), D=(600, 450)),
        edges="A-X:13 X-G:13 A-E E-X A-B B-C C-D D-G".split(),
        start="A", goal="G"),
    "Grid maze (Greedy vs A*)": _grid_preset(),
    "Directed graph": dict(
        nodes=dict(A=(100, 260), B=(280, 120), C=(280, 400), D=(470, 120),
                   E=(470, 400), F=(660, 260), Z=(660, 470)),
        edges="A-B A-C C-B B-D D-A C-E E-D D-F Z-E".split(),
        start="A", goal="F", directed=True),
}


def segments_cross(p1, p2, p3, p4):
    def orient(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    d1, d2 = orient(p3, p4, p1), orient(p3, p4, p2)
    d3, d4 = orient(p1, p2, p3), orient(p1, p2, p4)
    return d1 * d2 < 0 and d3 * d4 < 0


def point_seg_dist(px, py, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    if dx == dy == 0:
        return math.hypot(px - x1, py - y1)
    t = max(0, min(1, ((px - x1) * dx + (py - y1) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


# --------------------------------------------------------------------------
# The application
# --------------------------------------------------------------------------
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Graph Search Teacher - BFS, DFS, UCS, Greedy, A*  step by step")
        self.geometry("1320x840")
        self.minsize(1050, 680)

        self.G = Graph()
        self.steps, self.idx = [], 0
        self.playing, self.after_id = False, None
        self.edge_first = None
        self.drag_node, self.drag_moved = None, False
        self.awaiting_guess = False
        self.quiz_score = self.quiz_total = 0
        self.verdict = None

        self.alg = tk.StringVar(value="BFS")
        self.start_var = tk.StringVar()
        self.goal_var = tk.StringVar()
        self.preset_var = tk.StringVar(value=list(PRESETS)[0])
        self.mode = tk.StringVar(value="move")
        self.directed = tk.BooleanVar(value=False)
        self.show_w = tk.BooleanVar(value=False)
        self.quiz = tk.BooleanVar(value=False)
        self.delay = tk.DoubleVar(value=700)

        self._build_ui()
        self.load_preset(self.preset_var.get())

        for key, fn in (("<Right>", self.step_forward), ("<Left>", self.step_back),
                        ("<space>", self.toggle_play), ("<Home>", self.go_start),
                        ("<End>", self.go_end)):
            self.bind(key, lambda e, f=fn: f())

    # ------------------------------------------------------------------ UI
    def _build_ui(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        base = tkfont.nametofont("TkDefaultFont")
        self.f_bold = base.copy(); self.f_bold.configure(weight="bold")
        self.f_small = base.copy(); self.f_small.configure(size=max(7, base.cget("size") - 2))
        self.f_badge = base.copy(); self.f_badge.configure(size=max(7, base.cget("size") - 2), weight="bold")
        self.f_node = base.copy(); self.f_node.configure(size=base.cget("size") + 2, weight="bold")
        self.f_text = base.copy(); self.f_text.configure(size=base.cget("size") + 1)
        self.f_code = tkfont.nametofont("TkFixedFont").copy()
        self.f_h1 = base.copy(); self.f_h1.configure(size=base.cget("size") + 5, weight="bold")
        self.f_h2 = base.copy(); self.f_h2.configure(size=base.cget("size") + 2, weight="bold")
        style.configure("Accent.TButton", font=self.f_bold)

        # ---- toolbar row 1: algorithm / start / goal / graph ----
        top = ttk.Frame(self, padding=(8, 6, 8, 2))
        top.pack(side="top", fill="x")
        ttk.Label(top, text="Algorithm:", font=self.f_bold).pack(side="left")
        cb = ttk.Combobox(top, textvariable=self.alg, values=ALG_LIST, state="readonly", width=17)
        cb.pack(side="left", padx=(4, 14))
        cb.bind("<<ComboboxSelected>>", lambda e: self._combo_changed())
        ttk.Label(top, text="Start:").pack(side="left")
        self.start_cb = ttk.Combobox(top, textvariable=self.start_var, state="readonly", width=5)
        self.start_cb.pack(side="left", padx=(4, 10))
        self.start_cb.bind("<<ComboboxSelected>>", lambda e: self._combo_changed())
        ttk.Label(top, text="Goal:").pack(side="left")
        self.goal_cb = ttk.Combobox(top, textvariable=self.goal_var, state="readonly", width=7)
        self.goal_cb.pack(side="left", padx=(4, 14))
        self.goal_cb.bind("<<ComboboxSelected>>", lambda e: self._combo_changed())
        ttk.Label(top, text="Graph:").pack(side="left")
        pc = ttk.Combobox(top, textvariable=self.preset_var, values=list(PRESETS),
                          state="readonly", width=26)
        pc.pack(side="left", padx=4)
        pc.bind("<<ComboboxSelected>>", lambda e: (self.load_preset(self.preset_var.get()),
                                                   self.canvas.focus_set()))
        ttk.Button(top, text="Random graph", command=self.random_graph,
                   takefocus=False).pack(side="left", padx=4)
        ttk.Checkbutton(top, text="Directed", variable=self.directed,
                        command=self.on_directed, takefocus=False).pack(side="left", padx=(12, 4))
        ttk.Checkbutton(top, text="Show weights", variable=self.show_w,
                        command=self.redraw, takefocus=False).pack(side="left", padx=4)
        ttk.Checkbutton(top, text="Quiz mode", variable=self.quiz,
                        command=self.on_quiz, takefocus=False).pack(side="left", padx=4)

        # ---- toolbar row 2: mouse tools ----
        edit = ttk.Frame(self, padding=(8, 2, 8, 6))
        edit.pack(side="top", fill="x")
        ttk.Label(edit, text="Mouse tool:", font=self.f_bold).pack(side="left")
        for val, txt in (("move", "Move"), ("add_node", "Add node"),
                         ("add_edge", "Add edge"), ("delete", "Delete")):
            ttk.Radiobutton(edit, text=txt, value=val, variable=self.mode,
                            command=self.on_mode, takefocus=False).pack(side="left", padx=5)
        ttk.Button(edit, text="Clear graph", command=self.clear_graph,
                   takefocus=False).pack(side="left", padx=12)
        self.hint = ttk.Label(edit, foreground="#607d8b",
                              text="Keys: Left/Right = step, Space = play, Home/End.  "
                                   "Right-click nodes or edges for options.")
        self.hint.pack(side="left", padx=6)

        # ---- bottom controls ----
        bottom = ttk.Frame(self, padding=(8, 6))
        bottom.pack(side="bottom", fill="x")
        self.btn_reset = ttk.Button(bottom, text="|< Reset", command=self.go_start, takefocus=False)
        self.btn_back = ttk.Button(bottom, text="< Back", command=self.step_back, takefocus=False)
        self.btn_step = ttk.Button(bottom, text="Step >", command=self.step_forward,
                                   style="Accent.TButton", takefocus=False, width=10)
        self.btn_end = ttk.Button(bottom, text="Finish >|", command=self.go_end, takefocus=False)
        self.btn_play = ttk.Button(bottom, text="Play", command=self.toggle_play,
                                   takefocus=False, width=8)
        for b in (self.btn_reset, self.btn_back, self.btn_step, self.btn_end, self.btn_play):
            b.pack(side="left", padx=3)
        ttk.Label(bottom, text="   Delay:").pack(side="left")
        ttk.Scale(bottom, from_=50, to=2000, variable=self.delay, orient="horizontal", length=170,
                  command=lambda v: self.delay_lbl.config(text=f"{int(float(v))} ms")).pack(side="left")
        self.delay_lbl = ttk.Label(bottom, text="700 ms", width=8)
        self.delay_lbl.pack(side="left", padx=4)
        self.step_lbl = ttk.Label(bottom, font=self.f_bold)
        self.step_lbl.pack(side="right", padx=6)

        # ---- main area ----
        self.pw = ttk.PanedWindow(self, orient="horizontal")
        self.pw.pack(fill="both", expand=True, padx=8)
        left = ttk.Frame(self.pw)
        right = ttk.Frame(self.pw, width=450)
        self.pw.add(left, weight=3)
        self.pw.add(right, weight=1)

        self.canvas = tk.Canvas(left, bg="white", highlightthickness=1,
                                highlightbackground="#cfd8dc")
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Button-1>", self.on_click)
        self.canvas.bind("<B1-Motion>", self.on_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_release)
        self.canvas.bind("<Button-3>", self.on_right_click)
        if self.tk.call("tk", "windowingsystem") == "aqua":
            self.canvas.bind("<Button-2>", self.on_right_click)
        self.canvas.bind("<Configure>", lambda e: self.redraw())

        legend = ttk.Frame(left)
        legend.pack(fill="x", pady=(4, 0))
        for color, text in ((COL["node"], "unvisited"), (COL["frontier"], "in frontier"),
                            (COL["current"], "expanding now"), (COL["explored"], "expanded"),
                            (COL["path"], "final path")):
            c = tk.Canvas(legend, width=16, height=16, highlightthickness=0)
            c.create_oval(2, 2, 14, 14, fill=color, outline=COL["outline"])
            c.pack(side="left", padx=(8, 2))
            ttk.Label(legend, text=text).pack(side="left")
        for color, text in ((COL["tree"], "search-tree edge"),
                            (COL["examine"], "examined edge")):
            c = tk.Canvas(legend, width=24, height=16, highlightthickness=0)
            c.create_line(2, 8, 22, 8, fill=color, width=3)
            c.pack(side="left", padx=(10, 2))
            ttk.Label(legend, text=text).pack(side="left")

        # ---- right notebook ----
        nb = ttk.Notebook(right)
        nb.pack(fill="both", expand=True)

        tab = ttk.Frame(nb, padding=6)
        nb.add(tab, text="Step by step")
        lf = ttk.LabelFrame(tab, text="Pseudocode", padding=4)
        lf.pack(fill="x")
        self.code = tk.Text(lf, height=13, font=self.f_code, wrap="none", relief="flat",
                            bg="#263238", fg="#eceff1", padx=6, pady=4, cursor="arrow")
        self.code.pack(fill="x")
        self.code.tag_configure("hl", background="#ffb300", foreground="#000000")

        lf = ttk.LabelFrame(tab, text="What is happening", padding=4)
        lf.pack(fill="x", pady=(6, 0))
        self.expl = tk.Text(lf, height=5, wrap="word", font=self.f_text, relief="flat",
                            bg="#fffde7", padx=6, pady=4, cursor="arrow")
        self.expl.pack(fill="x")
        self.expl.tag_configure("good", foreground="#2e7d32", font=self.f_bold)
        self.expl.tag_configure("bad", foreground="#c62828", font=self.f_bold)
        self.expl.tag_configure("quiz", foreground="#6a1b9a", font=self.f_bold)

        self.stats = ttk.Label(tab, font=self.f_bold, foreground="#37474f")
        self.stats.pack(side="bottom", fill="x", pady=(6, 0))
        lf = ttk.LabelFrame(tab, text="Expanded (visit) order", padding=4)
        lf.pack(side="bottom", fill="x", pady=(6, 0))
        self.order = tk.Text(lf, height=2, wrap="word", font=self.f_code, relief="flat",
                             bg="#e3f2fd", padx=6, pady=2, cursor="arrow")
        self.order.pack(fill="x")

        self.front_frame = ttk.LabelFrame(tab, text="Frontier", padding=4)
        self.front_frame.pack(fill="both", expand=True, pady=(6, 0))
        self.front = tk.Text(self.front_frame, height=5, font=self.f_code, relief="flat",
                             bg="#fff8e1", padx=6, pady=4, cursor="arrow")
        self.front.pack(fill="both", expand=True)
        self.front.tag_configure("next", background="#ffd54f", font=self.f_code)
        self.front.tag_configure("stale", foreground="#9e9e9e")

        tab = ttk.Frame(nb, padding=6)
        nb.add(tab, text="Log")
        self.log = self._scrolled_text(tab, font=self.f_text, bg="#fafafa")
        self.log.tag_configure("last", background="#fff59d")
        self.log.tag_configure("num", foreground="#90a4ae")

        tab = ttk.Frame(nb, padding=6)
        nb.add(tab, text="Learn")
        self.learn = self._scrolled_text(tab, font=self.f_text, bg="#fafafa")

        tab = ttk.Frame(nb, padding=6)
        nb.add(tab, text="How to use")
        self.help = self._scrolled_text(tab, font=self.f_text, bg="#fafafa")
        self._write_markup(self.help, HELP_TEXT)

        for t in (self.code, self.expl, self.front, self.order):
            t.configure(state="disabled")
        self.after(150, self._place_sash)

    def _place_sash(self):
        try:
            self.pw.sashpos(0, max(500, self.winfo_width() - 470))
        except tk.TclError:
            pass

    def _scrolled_text(self, parent, **kw):
        frame = ttk.Frame(parent)
        frame.pack(fill="both", expand=True)
        t = tk.Text(frame, wrap="word", relief="flat", padx=8, pady=6, cursor="arrow", **kw)
        sb = ttk.Scrollbar(frame, orient="vertical", command=t.yview)
        t.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        t.pack(side="left", fill="both", expand=True)
        t.tag_configure("h1", font=self.f_h1, foreground="#1565c0", spacing1=8, spacing3=4)
        t.tag_configure("h2", font=self.f_h2, foreground="#37474f", spacing1=8, spacing3=2)
        t.tag_configure("mono", font=self.f_code)
        t.configure(state="disabled")
        return t

    def _write_markup(self, widget, text):
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        for line in text.strip("\n").split("\n"):
            if line.startswith("# "):
                widget.insert("end", line[2:] + "\n", "h1")
            elif line.startswith("## "):
                widget.insert("end", line[3:] + "\n", "h2")
            elif line.startswith(("Algorithm ", "BFS ", "DFS ", "UCS ", "Greedy ", "A* ", "(*")) \
                    or line.startswith("        "):
                widget.insert("end", line + "\n", "mono")
            else:
                widget.insert("end", line + "\n")
        widget.configure(state="disabled")

    @staticmethod
    def _set_text(widget, text, tag=None):
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", text, tag) if tag else widget.insert("1.0", text)
        widget.configure(state="disabled")

    # --------------------------------------------------------- run control
    def goal(self):
        g = self.goal_var.get()
        return None if g in ("", "(none)") else g

    def _combo_changed(self):
        self.recompute()
        self.canvas.focus_set()

    def recompute(self, keep_index=False):
        self.stop_play()
        self.awaiting_guess = False
        self.verdict = None
        self.canvas.config(cursor="")
        names = sorted(self.G.nodes, key=name_key)
        self.start_cb["values"] = names
        self.goal_cb["values"] = ["(none)"] + names
        if self.start_var.get() not in names:
            self.start_var.set(names[0] if names else "")
        if self.goal_var.get() not in names:
            self.goal_var.set(names[-1] if len(names) > 1 else "(none)")
        alg, start, goal = self.alg.get(), self.start_var.get(), self.goal()

        old_idx = self.idx
        if not names:
            t = Tracer()
            t.add(0, "The graph is empty. Choose the 'Add node' mouse tool and click on the canvas, "
                     "or pick a preset / random graph.")
            self.steps = t.steps
        elif alg in NEEDS_GOAL and goal is None:
            t = Tracer()
            t.add(0, f"{alg} needs a goal, because its heuristic h(n) measures the distance to the "
                     f"goal. Please choose a Goal node.")
            self.steps = t.steps
        else:
            self.steps = RUNNERS[alg](self.G, start, goal)
        self.idx = min(old_idx, len(self.steps) - 1) if keep_index else 0

        self._set_text(self.code, "\n".join(PSEUDO[alg]))
        self.front_frame.configure(text=FRONTIER_TITLE[alg])
        self._write_markup(self.learn, LEARN[alg] + COMMON_LEARN)
        self.show_step()

    def show_step(self):
        st = self.steps[self.idx]
        # pseudocode highlight
        self.code.configure(state="normal")
        self.code.tag_remove("hl", "1.0", "end")
        lines = st["line"] if isinstance(st["line"], tuple) else (st["line"],)
        for ln in lines:
            self.code.tag_add("hl", f"{ln + 1}.0", f"{ln + 1}.end+1c")
        self.code.see(f"{lines[0] + 1}.0")
        self.code.configure(state="disabled")
        # explanation
        self.expl.configure(state="normal")
        self.expl.delete("1.0", "end")
        if self.verdict:
            text, tag = self.verdict
            self.expl.insert("end", text + "\n", tag)
            self.verdict = None
        self.expl.insert("end", st["msg"])
        self.expl.configure(state="disabled")
        # frontier
        self.front.configure(state="normal")
        self.front.delete("1.0", "end")
        if not st["frontier"]:
            self.front.insert("end", "(empty)")
        for i, item in enumerate(st["frontier"]):
            arrow = {"BFS": "FRONT >", "DFS": "TOP   >"}.get(self.alg.get(), "NEXT  >") if i == 0 \
                else "       "
            tags = ("next",) if i == 0 else ()
            if "[stale]" in item:
                tags = tags + ("stale",)
            self.front.insert("end", f"{arrow} {item}\n", tags)
        if st["frontier"] and self.alg.get() == "BFS":
            self.front.insert("end", "        ^ BACK (new nodes join here)")
        self.front.configure(state="disabled")
        # order
        self._set_text(self.order, " -> ".join(st["explored"]) if st["explored"] else "(nothing yet)")
        # stats
        max_f = max(len(s["frontier"]) for s in self.steps[:self.idx + 1])
        s = f"Expanded: {len(st['explored'])}    Frontier: {len(st['frontier'])}    Max frontier: {max_f}"
        if st["path"]:
            s += f"    Path cost: {num(path_cost(self.G, st['path']))}"
        if self.quiz.get():
            s += f"    Quiz: {self.quiz_score}/{self.quiz_total}"
        self.stats.config(text=s)
        # log
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        for i in range(1, self.idx + 1):
            self.log.insert("end", f"{i:>3}. ", "num")
            self.log.insert("end", self.steps[i]["msg"] + "\n\n", "last" if i == self.idx else ())
        self.log.see("end")
        self.log.configure(state="disabled")
        # buttons / label
        last = len(self.steps) - 1
        self.step_lbl.config(text=f"Step {self.idx} / {last}" + ("   (finished)" if self.idx == last and last else ""))
        self.btn_back.state(["!disabled"] if self.idx > 0 else ["disabled"])
        self.btn_reset.state(["!disabled"] if self.idx > 0 else ["disabled"])
        self.btn_step.state(["!disabled"] if self.idx < last else ["disabled"])
        self.btn_end.state(["!disabled"] if self.idx < last else ["disabled"])
        self.redraw()

    def step_forward(self):
        if self.idx >= len(self.steps) - 1 or self.awaiting_guess:
            return
        nxt = self.steps[self.idx + 1]
        if self.quiz.get() and nxt.get("kind") == "pop" and len(self.steps[self.idx]["frontier"]) >= 2:
            self.awaiting_guess = True
            self.canvas.config(cursor="question_arrow")
            self.expl.configure(state="normal")
            self.expl.delete("1.0", "end")
            self.expl.insert("end", "QUIZ: which node will be taken out of the frontier next?\n", "quiz")
            self.expl.insert("end", "Click that node on the graph.  Hint: look at the frontier panel and "
                                    "think about which data structure this algorithm uses.")
            self.expl.configure(state="disabled")
            self.redraw()
            return
        self.idx += 1
        self.show_step()

    def handle_guess(self, node):
        correct = self.steps[self.idx + 1]["current"]
        self.awaiting_guess = False
        self.canvas.config(cursor="")
        self.quiz_total += 1
        if node == correct:
            self.quiz_score += 1
            self.verdict = (f"Correct! {correct} is next.", "good")
        else:
            self.verdict = (f"Not quite - you picked {node}, but {correct} comes out next.", "bad")
        self.idx += 1
        self.show_step()

    def step_back(self):
        if self.awaiting_guess:
            self.awaiting_guess = False
            self.canvas.config(cursor="")
            self.show_step()
            return
        if self.idx > 0:
            self.stop_play()
            self.idx -= 1
            self.show_step()

    def go_start(self):
        self.stop_play()
        self.awaiting_guess = False
        self.canvas.config(cursor="")
        self.idx = 0
        self.show_step()

    def go_end(self):
        self.stop_play()
        self.awaiting_guess = False
        self.canvas.config(cursor="")
        self.idx = len(self.steps) - 1
        self.show_step()

    def toggle_play(self):
        if self.playing:
            self.stop_play()
            return
        if self.quiz.get():
            messagebox.showinfo("Quiz mode", "Auto-play is disabled in quiz mode.\n"
                                             "Use Step > and answer the questions.")
            return
        if self.idx >= len(self.steps) - 1:
            self.idx = 0
            self.show_step()
        self.playing = True
        self.btn_play.config(text="Pause")
        self.after_id = self.after(int(self.delay.get()), self._tick)

    def _tick(self):
        if not self.playing:
            return
        if self.idx >= len(self.steps) - 1:
            self.stop_play()
            return
        self.idx += 1
        self.show_step()
        self.after_id = self.after(int(self.delay.get()), self._tick)

    def stop_play(self):
        self.playing = False
        if self.after_id:
            self.after_cancel(self.after_id)
            self.after_id = None
        if hasattr(self, "btn_play"):
            self.btn_play.config(text="Play")

    # --------------------------------------------------------- toolbar cbs
    def on_directed(self):
        self.G.directed = self.directed.get()
        if not self.G.directed:          # drop reverse duplicates
            new = {}
            for (a, b), w in self.G.edges.items():
                if (b, a) not in new:
                    new[(a, b)] = w
            self.G.edges = new
        self.recompute()

    def on_quiz(self):
        self.stop_play()
        self.quiz_score = self.quiz_total = 0
        if self.quiz.get():
            self.go_start()
        else:
            self.awaiting_guess = False
            self.canvas.config(cursor="")
            self.show_step()

    def on_mode(self):
        self.edge_first = None
        hints = {"move": "Drag nodes to rearrange them. Right-click a node or edge for more options.",
                 "add_node": "Click on empty space to add a node.",
                 "add_edge": "Click a first node, then a second node to connect them.",
                 "delete": "Click a node or an edge to delete it."}
        self.hint.config(text=hints[self.mode.get()])
        self.redraw()

    def clear_graph(self):
        if self.G.nodes and not messagebox.askyesno("Clear graph", "Delete all nodes and edges?"):
            return
        self.G = Graph()
        self.G.directed = self.directed.get()
        self.preset_var.set("(custom graph)")
        self.mode.set("add_node")
        self.on_mode()
        self.recompute()

    def load_preset(self, name):
        data = PRESETS[name]
        self.preset_var.set(name)
        G = Graph()
        G.directed = data.get("directed", False)
        for n, (x, y) in data["nodes"].items():
            G.nodes[n] = [x, y]
        for e in data["edges"]:
            pair, _, w = e.partition(":")
            a, b = pair.split("-")
            G.edges[(a, b)] = float(w) if w else None
        self.G = G
        self.directed.set(G.directed)
        self.start_var.set(data["start"])
        self.goal_var.set(data.get("goal") or "(none)")
        self.edge_first = None
        self.recompute()

    def random_graph(self):
        w = max(self.canvas.winfo_width(), 640)
        h = max(self.canvas.winfo_height(), 460)
        G = Graph()
        n = random.randint(8, 13)
        pts, tries = [], 0
        while len(pts) < n and tries < 5000:
            tries += 1
            x, y = random.randint(50, w - 50), random.randint(60, h - 45)
            if all(math.hypot(x - px, y - py) >= 100 for px, py in pts):
                pts.append((x, y))
        for x, y in pts:
            G.add_node(x, y)
        names = list(G.nodes)
        tree = {names[0]}                    # Prim's MST -> always connected
        while len(tree) < len(names):
            _, a, b = min((G.dist(a, b), a, b) for a in tree for b in names if b not in tree)
            G.add_edge(a, b)
            tree.add(b)

        def ok(a, b):
            pa, pb = G.nodes[a], G.nodes[b]
            for (c, d) in G.edges:
                if len({a, b, c, d}) == 4 and segments_cross(pa, pb, G.nodes[c], G.nodes[d]):
                    return False
            return all(point_seg_dist(*G.nodes[o], *pa, *pb) > NODE_R + 12
                       for o in names if o not in (a, b))

        for a in names:
            for b in sorted((b for b in names if b != a), key=lambda b: G.dist(a, b))[:3]:
                if not G.has_edge(a, b) and not G.has_edge(b, a) and random.random() < 0.6 and ok(a, b):
                    G.add_edge(a, b)
        self.G = G
        self.preset_var.set("(random graph)")
        self.directed.set(False)
        self.start_var.set(names[0])
        self.goal_var.set(max(names, key=lambda m: G.dist(names[0], m)))
        self.recompute()

    # ------------------------------------------------------------ hit tests
    def node_at(self, x, y):
        best = None
        for n, (nx, ny) in self.G.nodes.items():
            d = math.hypot(nx - x, ny - y)
            if d <= NODE_R + 3 and (best is None or d < best[0]):
                best = (d, n)
        return best[1] if best else None

    def edge_at(self, x, y):
        best = None
        for k in self.G.edges:
            x1, y1, x2, y2 = self._edge_coords(*k)
            d = point_seg_dist(x, y, x1, y1, x2, y2)
            if d <= 7 and (best is None or d < best[0]):
                best = (d, k)
        return best[1] if best else None

    # --------------------------------------------------------- mouse events
    def on_click(self, e):
        self.canvas.focus_set()
        n = self.node_at(e.x, e.y)
        if self.awaiting_guess:
            if n:
                self.handle_guess(n)
            return
        mode = self.mode.get()
        if mode == "move":
            self.drag_node, self.drag_moved = n, False
        elif mode == "add_node":
            if n is None:
                if any(math.hypot(x - e.x, y - e.y) < 2 * NODE_R + 4 for x, y in self.G.nodes.values()):
                    return
                self.G.add_node(e.x, e.y)
                self.recompute()
            else:
                self.drag_node, self.drag_moved = n, False
        elif mode == "add_edge":
            if n is None:
                self.edge_first = None
            elif self.edge_first is None:
                self.edge_first = n
            else:
                if n != self.edge_first:
                    if not self.G.add_edge(self.edge_first, n):
                        self.hint.config(text=f"Edge {self.edge_first}-{n} already exists.")
                    self.edge_first = None
                    self.recompute()
                    return
                self.edge_first = None
            self.redraw()
        elif mode == "delete":
            if n:
                self.G.remove_node(n)
                self.recompute()
            else:
                k = self.edge_at(e.x, e.y)
                if k:
                    self.G.edges.pop(k, None)
                    self.recompute()

    def on_drag(self, e):
        if self.drag_node and not self.awaiting_guess:
            w, h = self.canvas.winfo_width(), self.canvas.winfo_height()
            self.G.nodes[self.drag_node] = [min(max(e.x, NODE_R), w - NODE_R),
                                            min(max(e.y, NODE_R), h - NODE_R)]
            self.drag_moved = True
            self.redraw()

    def on_release(self, e):
        if self.drag_node and self.drag_moved:
            # moving changes automatic weights -> re-run, but keep the current step if possible
            self.recompute(keep_index=True)
        self.drag_node = None

    def on_right_click(self, e):
        menu = tk.Menu(self, tearoff=0)
        n = self.node_at(e.x, e.y)
        if n:
            menu.add_command(label=f"Set {n} as START", command=lambda: self._set_sg(self.start_var, n))
            menu.add_command(label=f"Set {n} as GOAL", command=lambda: self._set_sg(self.goal_var, n))
            menu.add_separator()
            menu.add_command(label=f"Delete node {n}",
                             command=lambda: (self.G.remove_node(n), self.recompute()))
        else:
            k = self.edge_at(e.x, e.y)
            if k:
                a, b = k
                sep = "->" if self.G.directed else "-"
                menu.add_command(label=f"Set cost of {a}{sep}{b}  (now {num(self.G.weight(a, b))})...",
                                 command=lambda: self._ask_weight(k))
                menu.add_command(label="Reset cost to automatic (length / 40)",
                                 command=lambda: (self.G.edges.__setitem__(k, None), self.recompute()))
                if self.G.directed and (b, a) not in self.G.edges:
                    menu.add_command(label=f"Reverse direction ({b}->{a})",
                                     command=lambda: self._reverse(k))
                menu.add_separator()
                menu.add_command(label=f"Delete edge {a}{sep}{b}",
                                 command=lambda: (self.G.edges.pop(k, None), self.recompute()))
            else:
                menu.add_command(label="Add node here",
                                 command=lambda: (self.G.add_node(e.x, e.y), self.recompute()))
        try:
            menu.tk_popup(e.x_root, e.y_root)
        finally:
            menu.grab_release()

    def _set_sg(self, var, n):
        var.set(n)
        self.recompute()

    def _reverse(self, k):
        w = self.G.edges.pop(k)
        self.G.edges[(k[1], k[0])] = w
        self.recompute()

    def _ask_weight(self, k):
        w = simpledialog.askfloat("Edge cost", f"Cost of edge {k[0]}-{k[1]} (must be > 0):",
                                  initialvalue=self.G.weight(*k), minvalue=0.01, parent=self)
        if w is not None:
            self.G.edges[k] = int(w) if float(w).is_integer() else w
            self.recompute()

    # ------------------------------------------------------------- drawing
    def _edge_coords(self, a, b):
        (x1, y1), (x2, y2) = self.G.nodes[a], self.G.nodes[b]
        d = math.hypot(x2 - x1, y2 - y1) or 1
        ux, uy = (x2 - x1) / d, (y2 - y1) / d
        off = 6 if self.G.directed and (b, a) in self.G.edges else 0
        px, py = -uy * off, ux * off
        end = NODE_R + (3 if self.G.directed else 0)
        return (x1 + ux * NODE_R + px, y1 + uy * NODE_R + py,
                x2 - ux * end + px, y2 - uy * end + py)

    def _match(self, key, edgeset):
        a, b = key
        return (a, b) in edgeset or (not self.G.directed and (b, a) in edgeset)

    def redraw(self):
        c = self.canvas
        c.delete("all")
        if not self.steps:
            return
        st = self.steps[self.idx]
        alg = self.alg.get()
        start, goal = self.start_var.get(), self.goal()
        path = st["path"] or []
        path_edges = set(zip(path, path[1:]))
        tree_edges = {(p, n) for n, p in st["parent"].items() if p is not None}
        exam = {st["edge"]} if st["edge"] else set()
        explored = st["explored"]
        explored_set = set(explored)
        show_w = self.show_w.get() or alg in WEIGHTED or alg in HEURISTIC

        if not self.G.nodes:
            c.create_text(c.winfo_width() // 2, c.winfo_height() // 2, fill="#90a4ae",
                          font=self.f_h2, text="Empty graph - use 'Add node' and click here,\n"
                                               "or choose a preset / Random graph.", justify="center")
            return

        # ---- edges ----
        styled = []
        for k in self.G.edges:
            if self._match(k, exam):
                styled.append((3, k, COL["examine"], 5))
            elif self._match(k, path_edges):
                styled.append((2, k, COL["path_edge"], 5))
            elif self._match(k, tree_edges):
                styled.append((1, k, COL["tree"], 3))
            else:
                styled.append((0, k, COL["edge"], 2))
        for _, k, color, width in sorted(styled):
            coords = self._edge_coords(*k)
            c.create_line(*coords, fill=color, width=width,
                          arrow="last" if self.G.directed else "none",
                          arrowshape=(12, 14, 5), capstyle="round")
            if show_w:
                x1, y1, x2, y2 = coords
                mx, my = (x1 + x2) / 2, (y1 + y2) / 2
                if self.G.directed and (k[1], k[0]) in self.G.edges:
                    d = math.hypot(x2 - x1, y2 - y1) or 1
                    mx, my = mx - (y2 - y1) / d * 10, my + (x2 - x1) / d * 10
                custom = self.G.edges[k] is not None
                t = c.create_text(mx, my, text=num(self.G.weight(*k)), font=self.f_badge,
                                  fill="#6a1b9a" if custom else "#455a64")
                bx = c.bbox(t)
                r = c.create_rectangle(bx[0] - 3, bx[1] - 1, bx[2] + 3, bx[3] + 1,
                                       fill="white", outline="#d1c4e9" if custom else "#cfd8dc")
                c.tag_raise(t, r)

        # ---- nodes ----
        for n, (x, y) in self.G.nodes.items():
            if n in path:
                fill = COL["path"]
            elif n == st["current"]:
                fill = COL["current"]
            elif n in explored_set:
                fill = COL["explored"]
            elif n in st["fnodes"]:
                fill = COL["frontier"]
            else:
                fill = COL["node"]
            outline, width = COL["outline"], 2
            if n == start:
                outline, width = COL["start"], 4
            if n == goal:
                outline, width = COL["goal"], 4
                c.create_oval(x - NODE_R - 5, y - NODE_R - 5, x + NODE_R + 5, y + NODE_R + 5,
                              outline=COL["goal"], width=2)
            if n == st["current"]:
                c.create_oval(x - NODE_R - 7, y - NODE_R - 7, x + NODE_R + 7, y + NODE_R + 7,
                              outline=COL["current"], width=3, dash=(4, 2))
            if n == self.edge_first:
                c.create_oval(x - NODE_R - 6, y - NODE_R - 6, x + NODE_R + 6, y + NODE_R + 6,
                              outline="#8e24aa", width=3, dash=(3, 3))
            c.create_oval(x - NODE_R, y - NODE_R, x + NODE_R, y + NODE_R,
                          fill=fill, outline=outline, width=width)
            c.create_text(x, y, text=n, font=self.f_node, fill=COL["text"])

            if n == start or n == goal:
                lbl = "START" if n == start else "GOAL"
                if n == start and n == goal:
                    lbl = "START=GOAL"
                c.create_text(x, y - NODE_R - 14, text=lbl, font=self.f_badge,
                              fill=COL["start"] if n == start else COL["goal"])
            if n in explored_set:                      # visit-order badge
                bx, by = x + NODE_R * 0.8, y - NODE_R * 0.8
                c.create_oval(bx - 9, by - 9, bx + 9, by + 9, fill=COL["badge"], outline="white")
                c.create_text(bx, by, text=str(explored.index(n) + 1), fill="white", font=self.f_badge)

            info = self._node_info(n, st, alg, goal)
            if info:
                t = c.create_text(x, y + NODE_R + 15, text=info, font=self.f_small, fill="#37474f")
                bx = c.bbox(t)
                r = c.create_rectangle(bx[0] - 2, bx[1], bx[2] + 2, bx[3], fill="white", outline="")
                c.tag_raise(t, r)

        # ---- caption ----
        cap = f"{alg}   |   step {self.idx}/{len(self.steps) - 1}"
        if st["done"]:
            cap += "   |   " + {True: "GOAL FOUND", False: "GOAL NOT REACHABLE",
                                None: "TRAVERSAL COMPLETE"}[st["found"]]
        c.create_text(10, 10, anchor="nw", text=cap, font=self.f_bold,
                      fill={True: "#2e7d32", False: "#c62828"}.get(st["found"], "#546e7a"))
        if self.awaiting_guess:
            c.create_text(c.winfo_width() // 2, c.winfo_height() - 16, font=self.f_h2, fill="#6a1b9a",
                          text="QUIZ: click the node that will leave the frontier next")

    def _node_info(self, n, st, alg, goal):
        if alg in ("BFS", "DFS"):
            if n in st["parent"]:
                return f"depth {len(build_path(st['parent'], n)) - 1}"
            return ""
        h = f"h={self.G.heuristic(n, goal):.1f}" if goal and alg in HEURISTIC else ""
        if alg == "Greedy Best-First":
            return h
        g = st["g"].get(n)
        gs = f"g={num(g)}" if g is not None else "g=inf"
        if alg == "UCS (Dijkstra)":
            return gs
        if g is None:
            return h
        return f"{gs} {h} f={g + self.G.heuristic(n, goal):.1f}"


if __name__ == "__main__":
    App().mainloop()
