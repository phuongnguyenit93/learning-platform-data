# Graphs, Vertices, Edges, Paths, and Connectivity

Imagine a learning platform with lessons "Logic", "Algorithms", "Data Structures", and "Databases". Some lessons must be taken before others. At the same time, the system needs to find learners connected within study groups, or determine which servers can still communicate when a link fails. These problems look different on the surface, yet all can be modeled using **graphs**: a set of objects and a set of relationships between them.

**Graphs** appear across discrete mathematics, search algorithms, network routing, operating systems, databases, dependency management, and many practical problems. This lesson belongs to the **Core Mathematics** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**, building computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity.

The single most important takeaway: **having an edge between two objects** is local information; **having a path between two objects** is a conclusion about a chain of relationships. Distinguishing the two is the foundation for reasoning about system-wide connectivity.

## 1. After This Lesson, What Can You Do?

1. Express a graph using vertices and edges, and state the **meaning** of every edge in the problem clearly.
2. Distinguish **undirected**, **directed**, and **weighted** graphs, as well as simple graphs and multigraphs.
3. Identify adjacent vertices, vertex degree, walks, simple paths, cycles, reachability, and distance.
4. Recognize connected components, undirected connectivity, and **strong/weak connectivity** in directed graphs.
5. Represent graphs using edge lists, adjacency lists, or adjacency matrices and compare their costs.
6. Explain the principles of BFS, DFS, unweighted shortest paths, and finding connected components.
7. Model a real-world problem as a graph and identify assumptions that affect results.

## 2. Formal Definition: What Makes Up a Graph?

A graph is denoted **`G = (V, E)`** where:

- **`V`** (*vertices*): set of **vertices** (or nodes), each representing an object, state, or entity.
- **`E`** (*edges*): set of **edges**, each representing a relation or link between vertices.

For example, in a learner network, a vertex may be a learner ID and an edge may mean "two learners are in the same study group". In a course graph, a vertex may be a lesson and a directed edge may mean "the earlier lesson is a prerequisite of the next".

### 2.1. Running Example: A Seven-Device Network

Consider a network of seven devices labeled `A, B, C, D, E, F, G`. The "has a direct link" relation is **bidirectional**. We have:

```text
V = {A, B, C, D, E, F, G}
E = {{A,B}, {A,C}, {B,C}, {C,D}, {D,E}, {E,F}}
```

Because the graph is **undirected**, edge `{A,B}` is identical to `{B,A}`. Each edge is counted once.

```mermaid
graph LR
    A((A)) --- B((B))
    A --- C((C))
    B --- C
    C --- D((D))
    D --- E((E))
    E --- F((F))
    G((G))
```

The diagram has seven vertices and six edges. Vertex `G` has no direct links at all, yet it **remains a vertex of the graph**. Storing only edges while forgetting to declare the vertex set easily loses isolated vertices.

Several facts can be read directly:

- `A` and `B` are **adjacent** because a direct edge connects them.
- `A` and `D` have no direct edge, yet there is a **path** `A → C → D`.
- `A` and `F` have path `A → C → D → E → F`.
- `G` has no path to any other vertex in this example.
- `A, B, C` form a **cycle**: `A → B → C → A`.

### 2.2. Vertices and Edges Have No Built-In Business Meaning

Naming nodes "A" or "B" does not make them servers, users, or lessons. Meaning arises only when **the designer assigns an interpretation**:

| Problem | Vertex represents | Edge represents | Edge direction |
| --- | --- | --- | --- |
| Study friend group | A learner | Two people are friends | Usually undirected if friendship is mutual |
| Account following | An account | A follows B | Directed: A → B |
| Road network | An intersection | A road segment joining two intersections | One-way or two-way by traffic rules |
| Lesson prerequisites | A lesson | Must take A before taking B | Directed: A → B |
| Computer network | A router | Communication link | Depends on model; directions may have different costs |
| Software dependencies | A library package | Package A requires package B | Directed; orientation convention must be stated |

**A wrong model causes even a right algorithm to make wrong decisions.** Before running algorithms, check whether the edge relation is symmetric, whether duplicates can occur, and whether links change over time.

## 3. Undirected and Directed Graphs

### 3.1. Undirected Graphs

Each edge joins two vertices with no specific direction. Edges are written as **unordered** pairs `{u,v}`. If `{A,B} ∈ E`, then `A` is adjacent to `B` and `B` is adjacent to `A`.

The network example above is an undirected graph. Path `A → C → D` can also be traversed backward as `D → C → A` unless other constraints apply. Adjacency **does not** guarantee real devices successfully communicate: physical links may be blocked by firewalls or transient faults. A model reflects only the relations placed into `E`.

### 3.2. Directed Graphs (Digraphs)

Each edge is an **ordered pair** `(u,v)`, usually drawn `u → v`. Having edge `A → B` does **not** imply edge `B → A`.

Example prerequisite graph:

```mermaid
flowchart LR
    Logic["Logic"] --> Algorithms["Algorithms"]
    Programming["Programming"] --> Algorithms
    Algorithms --> DataStructures["Data Structures"]
    DataStructures --> Databases["Data Applications"]
```

By convention, `X → Y` means **X must be completed before starting Y**. Under this convention, both "Logic" and "Programming" are prerequisites for "Algorithms", while "Data Applications" depends indirectly on them through intermediate edges.

Another system might adopt the opposite convention "Y depends on X", reversing all arrows. **Always state edge orientation in one clear sentence** before applying algorithms.

### 3.3. Simple Graphs, Self-Loops, and Multigraphs

How `E` is defined also depends on the graph variant:

- **Simple undirected graph:** no edge from a vertex to itself and no duplicate edges joining the same pair of vertices.
- **Self-loop:** an edge from a vertex to itself, e.g., `(A,A)`, permitted in some models.
- **Multigraph:** permits multiple edges between the same pair of vertices, e.g., two independent bus lines connecting the same two stops.
- **Directed graph:** can contain both `A → B` and `B → A` as **two distinct edges**.

In the seven-device network example, we use a **simple undirected graph**. This keeps degree, edge count, adjacency lists, and BFS definitions consistent. If a problem has multiple parallel routes between two points, a `set` storing only vertex pairs **discards** per-route details; in that case, store edge IDs and attributes separately.

## 4. Local Concepts: Adjacency, Incidence, and Vertex Degree

In an undirected graph, vertices `u` and `v` are **adjacent** if edge `{u,v}` exists. That edge is **incident** to both vertices.

**Degree**, denoted `deg(v)`, is the number of edges incident to vertex `v`. By standard convention in undirected graphs, a self-loop contributes **2** to a vertex's degree.

For the seven-device network:

| Vertex | Neighbors | Degree |
| --- | --- | --- |
| A | B, C | 2 |
| B | A, C | 2 |
| C | A, B, D | 3 |
| D | C, E | 2 |
| E | D, F | 2 |
| F | E | 1 |
| G | None | 0 |

An **isolated vertex** has degree 0, like `G`. A **leaf** or **pendant vertex** in a simple undirected graph has degree 1, like `F`.

### 4.1. Handshaking Lemma

In any finite undirected graph, **the sum of all vertex degrees equals twice the number of edges**:

```text
Σ deg(v) = 2m, where m is the number of edges and v ranges over all vertices.
```

Explanation: each undirected edge has two endpoints; summing degrees across all vertices counts every edge twice. For our example graph:

```text
2 + 2 + 3 + 2 + 2 + 1 + 0 = 12 = 2 × 6
```

Corollary: **the number of odd-degree vertices in any finite undirected graph is always even**. Here `C` (degree 3) and `F` (degree 1) are the two odd-degree vertices.

### 4.2. In-Degree and Out-Degree

In a directed graph:

- **Out-degree** `outdeg(v)`: number of edges leaving `v`.
- **In-degree** `indeg(v)`: number of edges entering `v`.

If a graph has edges `A → B`, `A → C`, `C → B`, then:

| Vertex | Out-degree | In-degree |
| --- | --- | --- |
| A | 2 | 0 |
| B | 0 | 2 |
| C | 1 | 1 |

The sum of all out-degrees equals the sum of all in-degrees, and both equal **the number of directed edges**:

```text
Σ outdeg(v) = Σ indeg(v) = m
```

This identity helps validate graph data loaded from files or databases: if incoming-edge counts fail to match outgoing-edge counts, entries may be missing or duplicated.

## 5. Paths: From Direct Relations to Connectivity

A **walk** in a graph is a sequence of vertices where every consecutive pair has a valid edge. In a directed graph, edges must follow **arrow direction**.

Example:

```text
A → B → C → D
```

In the undirected graph from Section 2, this sequence is valid because edges A–B, B–C, and C–D all exist.

Terminology distinctions:

| Concept | Rule | Example from the network graph |
| --- | --- | --- |
| **Walk** | Vertices and edges may repeat as long as steps are valid. | `A → B → A → C` |
| **Trail** | No edge used more than once; vertices may repeat. | `A → B → C → A` |
| **Simple path** | No repeated vertices (cycle naming treated separately). | `A → C → D → E → F` |
| **Cycle** | Starts and ends at the same vertex; no repeated intermediate vertices in a simple cycle. | `A → B → C → A` |

In algorithm texts, "path" sometimes means *walk* and sometimes implies *simple path*. To avoid ambiguity, this lesson says **simple path** when repeated vertices are forbidden. Always keep edge-repetition and vertex-repetition rules consistent.

### 5.1. Path Length

In an **unweighted graph**, the length of a path is normally the **number of edges** traversed:

```text
A → C → D → E → F
```

This path has **4 edges** and **5 vertices**. Do not confuse "number of vertices on a path" with "edge length of a path".

A path from a vertex to **itself** can have length 0 (the trivial single-vertex path). That differs from a positive-length cycle returning to the same vertex.

In weighted graphs, **path cost** usually sums edge weights; it need not match edge count. For example, a two-hop route can have lower total travel time than a heavily congested one-hop route.

### 5.2. Reachability

Vertex `v` is **reachable from `u`** if a valid path exists from `u` to `v`.

In the undirected network graph:

- `F` is reachable from `A`, via `A → C → D → E → F`.
- `G` is not reachable from `A`, because no edge chain connects `A` to `G`.

In a **directed** graph, "`u` can reach `v`" does not necessarily imply "`v` can reach `u`". This is a key difference from undirected graphs.

### 5.3. Distance and Shortest Paths

The **distance** `d(u,v)` in an unweighted graph is normally defined as the **minimum number of edges** in a path from `u` to `v`. If no path exists, mathematical convention uses `d(u,v)=∞`; programs may return `None` or an "unreachable" status.

For the network graph:

```text
d(A, A) = 0
d(A, B) = 1
d(A, D) = 2       via A → C → D
d(A, F) = 4       via A → C → D → E → F
d(A, G) = ∞       no path exists
```

There can be **multiple shortest paths** of equal length. Problem specifications must clarify whether *any one* shortest path or *all* shortest paths are required; listing all of them can consume dramatically more resources than finding one.

## 6. Connectivity in Undirected Graphs

An undirected graph is **connected** if **every pair of vertices** has a path between them. If two vertices lack a path, the graph is **disconnected**.

The seven-vertex network example is disconnected because `G` is isolated. It has two **connected components**:

```text
Component 1: {A, B, C, D, E, F}
Component 2: {G}
```

Each component is a **maximal connected** group of vertices: every pair inside has a path, and no outside vertex can be added while preserving connectivity. Components are **disjoint**, and their union is the entire vertex set.

### 6.1. Removing an Edge

In the example, edge `C–D` is a **bridge**: removing it splits `{A,B,C,D,E,F}` into `{A,B,C}` and `{D,E,F}`. The graph then has **three** components:

```text
{A, B, C}   {D, E, F}   {G}
```

Edge `A–B` is **not** a bridge because after removing it, `A–C–B` still connects them. Redundant links reduce the chance of a single fault partitioning the network.

An **articulation point** (cut vertex) is a vertex whose removal **along with its incident edges** increases the number of connected components. Here `C` is an articulation point: removing `C` separates `{A,B}` from `{D,E,F}`, while `G` was already isolated. Bridges and articulation points help analyze single points of failure in networks.

### 6.2. Trees and Forests

An undirected **tree** is an undirected graph that is **connected and acyclic**. A tree with `n ≥ 1` vertices has exactly **`n - 1` edges**, and a unique simple path between every pair of vertices.

A **forest** is an **acyclic** undirected graph; each of its connected components is a tree.

The original network graph is **not a tree** because it contains cycle `A–B–C–A` and isolated vertex `G`. Taking only component `A–F` and removing edge `A–B` leaves it connected, acyclic, with 6 vertices and 5 edges: a tree.

A **spanning tree** of a connected undirected graph is a tree containing **all vertices** of the graph using only existing edges. A disconnected graph has no single spanning tree covering all vertices; it can have a **spanning forest**.

## 7. Weak and Strong Connectivity in Directed Graphs

Do not carry undirected "connectedness" over blindly to directed graphs.

- **Directed reachability:** `v` is reachable from `u` if a directed path following arrows exists from `u` to `v`.
- **Strongly connected:** for **every** pair `u, v`, both directed paths `u → v` **and** `v → u` exist.
- **Weakly connected:** ignoring edge directions turns the graph into a connected undirected graph.

Consider:

```mermaid
flowchart LR
    A((A)) --> B((B))
    B --> C((C))
    C --> A
    C --> D((D))
    D --> E((E))
    E --> D
```

We can travel from `A` to `E` via `A→B→C→D→E`, yet **cannot** return from `E` to `A` because no edge points from `{D,E}` back to `{A,B,C}`.

The **strongly connected components (SCCs)** are:

```text
{A, B, C}
{D, E}
```

Ignoring directions connects all five vertices: this is one weakly connected component. An SCC is a maximal group of vertices where every pair in the group is reachable **in both directions**.

When claiming "all machines can communicate", specify whether the requirement is **one-way reachability**, **two-way reachability**, or **undirected link presence**. In real systems, directions can differ due to firewall rules or routing configurations.

## 8. Weighted Graph Models

A **weighted graph** assigns a value to each edge, such as **distance**, **cost**, **latency**, **bandwidth**, or **risk**. General notation:

```text
G = (V, E, w)
w: E → a value domain
```

For example, a weighted graph:

```mermaid
graph LR
    A((A)) ---|2| B((B))
    A ---|5| C((C))
    B ---|1| C
    B ---|6| D((D))
    C ---|2| D
```

From `A` to `D` there are several paths:

| Path | Total weight | Edge count |
| --- | --- | --- |
| A → B → D | 2 + 6 = 8 | 2 |
| A → C → D | 5 + 2 = 7 | 2 |
| A → B → C → D | 2 + 1 + 2 = **5** | 3 |

If the goal is **fewest edges**, the 2-edge paths win. If the goal is **minimum total weight**, the 3-edge path `A→B→C→D` is optimal here.

**Not all weights add up:** overall bandwidth along a path is limited by its **bottleneck** (minimum-capacity edge on the path), not the sum of bandwidths. Define the objective cost function before picking an algorithm.

### 8.1. Choosing Path Algorithms by Problem Features

| Problem | Common tool | Conditions or caveats |
| --- | --- | --- |
| Shortest by **edge count**, equal edge costs | **BFS** | Unweighted graph or unit cost per edge. |
| Shortest by **non-negative total weight** | **Dijkstra** | Do not use standard Dijkstra with negative edge weights. |
| Shortest with **negative weights** | **Bellman–Ford** | Can detect reachable negative cycles that leave optimal distances unbounded below for affected targets. |
| Connectivity or reachability | **BFS / DFS** | Respects edge orientation; does not require weights. |
| Strong connectivity in directed graphs | **Tarjan / Kosaraju** | Uses directed edges; cannot merely count undirected components. |
| Minimum total edge cost connecting all vertices in weighted undirected graph | **Minimum spanning tree** (Prim/Kruskal) | Different objective from shortest path between two vertices. |

Choose algorithms based on **objective and assumptions**. Map routing also involves one-way streets, time-varying speeds, and traffic rules; static graphs with fixed weights are simplified models.

## 9. Three Ways to Store Graphs in Code

Algorithms need a **data structure** to store `G = (V,E)`. Three common representations:

### 9.1. Edge List

Store each edge once:

```text
Vertices: A, B, C, D, E, F, G
Edges:
(A,B)
(A,C)
(B,C)
(C,D)
(D,E)
(E,F)
```

**Pros:** simple, convenient for serialization or algorithms scanning all edges. **Cons:** finding all neighbors of one vertex may require scanning the entire edge list. Must store the **vertex set separately** so isolated vertices like `G` are not lost.

### 9.2. Adjacency List

For each vertex, store a list of its neighbors:

```text
A: B, C
B: A, C
C: A, B, D
D: C, E
E: D, F
F: E
G: (empty)
```

In an undirected graph, edge `A–B` appears in **both neighbor lists**, yet still counts as **one edge**. Total neighbor-list entries equal `2m` when there are no self-loops and simple undirected conventions apply.

Adjacency lists are usually efficient for **sparse** graphs, where edges are few relative to all possible vertex pairs.

### 9.3. Adjacency Matrix

With `n` indexed vertices, build an `n × n` matrix. Entry `M[i][j] = 1` if an edge goes from `i` to `j`, else 0. For undirected graphs, `M` is symmetric.

Using order `A,B,C,D,E,F,G`:

```text
       A B C D E F G
    A  0 1 1 0 0 0 0
    B  1 0 1 0 0 0 0
    C  1 1 0 1 0 0 0
    D  0 0 1 0 1 0 0
    E  0 0 0 1 0 1 0
    F  0 0 0 0 1 0 0
    G  0 0 0 0 0 0 0
```

A matrix checks whether an edge exists between two vertices in **`O(1)`** with a direct array lookup (assuming direct indexing). In return, it uses `O(n²)` entries even when mostly zeros.

### 9.4. Cost Comparison

Let `n = |V|` and `m = |E|`. Typical estimates:

| Operation / property | Edge list | Adjacency list | Adjacency matrix |
| --- | --- | --- | --- |
| Space | `O(n+m)` if vertices stored too | `O(n+m)` | `O(n²)` |
| List neighbors of `u` | `O(m)` | `O(deg(u))` | `O(n)` |
| Check edge `(u,v)` | `O(m)` if scanned | `O(deg(u))` with list; ~`O(1)` average with hash set | `O(1)` |
| Best suited for | Edge I/O, edge-centric algorithms | Sparse graphs, BFS/DFS | Dense graphs, frequent edge checks |

A weight matrix can store edge weights in `M[i][j]` with a sentinel value for "no edge"; **you cannot always use 0 as the missing-edge sentinel** if 0 is a valid edge weight.

Also clarify whether self-loops, parallel edges, and isolated vertices are allowed. A Boolean matrix records only **whether at least one edge exists**, so it cannot track individual parallel edges when required.

## 10. BFS: Traversing a Graph Layer by Layer

**BFS — Breadth-First Search** starts from a source vertex, visits vertices **1 edge away**, then **2 edges away**, and so on. Its primary data structure is a **FIFO queue** (*first in, first out*).

For graph `A–G` starting at `A`:

| Distance from A | Vertices |
| --- | --- |
| 0 | A |
| 1 | B, C |
| 2 | D |
| 3 | E |
| 4 | F |
| Unreachable | G |

### 10.1. BFS Procedure

1. Mark `A` visited, set `distance[A] = 0`, and enqueue `A`.
2. Pop vertex `u` from the front of the queue.
3. For each unseen neighbor `v`, set `distance[v] = distance[u] + 1`, record `parent[v] = u`, mark `v` visited, and enqueue `v`.
4. Repeat until the queue is empty.

**Mark visited when enqueuing** so a vertex is not pushed repeatedly via multiple edges. Cycles do not trap BFS in an infinite loop because already-visited vertices are skipped.

### 10.2. Why Does BFS Find the Shortest Path by Edge Count?

The FIFO queue ensures all vertices at distance layer `k` are processed before any vertex at layer `k+1` is popped. When `v` is first discovered from `u`, the path through `u` uses `distance[u] + 1` edges; if a shorter path existed, BFS would already have discovered `v` in an earlier layer. Thus first discovery gives the minimum distance **when all edges have equal unit cost**.

This argument does **not** prove BFS finds the **minimum total weight** path when edge weights differ.

## 11. DFS: Diving Deep Along a Branch Then Backtracking

**DFS — Depth-First Search** follows an unvisited branch until it can go no further, then **backtracks** to explore remaining branches. DFS can use:

- An explicit **stack** for an iterative implementation.
- **Recursion** on the call stack, if depth fits within program limits.

DFS is useful for:

- Testing **reachability** from a source.
- Detecting cycles with appropriate visitation states.
- Finding connected components in undirected graphs.
- Supporting topological sorting and SCC computation on directed graphs.

DFS **does not guarantee** that the first path found has the fewest edges. In the network graph, exploring `A→B→C→D→E→F` first finds a **5-edge** path `A–B–C–D–E–F`, whereas `A–C–D–E–F` has only **4 edges**.

### 11.1. Choosing Between BFS and DFS

| Task | BFS | DFS |
| --- | --- | --- |
| Check if path from `u` to `v` exists | Yes | Yes |
| Shortest path by edge count | **Yes** (unweighted graphs) | Not guaranteed |
| Traverse an entire component | Yes | Yes |
| Compute undirected components | Yes | Yes |
| Cycle analysis, finish times | Variants possible | Usually convenient |
| Memory at a given moment | Frontier queue of vertices | Current branch stack |

Both generally run in **`O(n+m)`** time on adjacency lists when traversing relevant vertices and edges. Auxiliary space can reach **`O(n)`** for visited state and queue/stack. Choice also depends on graph breadth/depth and storage layout.

## 12. Python: From Adjacency Lists to Paths and Connected Components

The examples below target **Python 3.10+** and model a simple undirected graph. Every vertex is a dictionary key, including isolated `G`; undirected adjacency lists are stored symmetrically.

```python
from collections import deque

Graph = dict[str, tuple[str, ...]]

GRAPH: Graph = {
    "A": ("B", "C"),
    "B": ("A", "C"),
    "C": ("A", "B", "D"),
    "D": ("C", "E"),
    "E": ("D", "F"),
    "F": ("E",),
    "G": (),
}


def bfs(graph: Graph, source: str) -> tuple[
    dict[str, int], dict[str, str | None]
]:
    """Edge-count distances and BFS-tree parents from source."""
    if source not in graph:
        raise ValueError("Source vertex does not exist")

    distance = {source: 0}
    parent: dict[str, str | None] = {source: None}
    queue = deque([source])

    while queue:
        u = queue.popleft()
        for v in graph[u]:
            if v in distance:
                continue
            distance[v] = distance[u] + 1
            parent[v] = u
            queue.append(v)

    return distance, parent


def shortest_path(
    graph: Graph, source: str, target: str
) -> list[str] | None:
    """A fewest-edge path, or None if unreachable."""
    if target not in graph:
        raise ValueError("Target vertex does not exist")
    distance, parent = bfs(graph, source)
    if target not in distance:
        return None

    path: list[str] = []
    current: str | None = target
    while current is not None:
        path.append(current)
        current = parent[current]
    path.reverse()
    return path


assert bfs(GRAPH, "A")[0] == {
    "A": 0, "B": 1, "C": 1, "D": 2, "E": 3, "F": 4
}
assert shortest_path(GRAPH, "A", "F") == [
    "A", "C", "D", "E", "F"
]
assert shortest_path(GRAPH, "A", "G") is None
assert shortest_path(GRAPH, "G", "G") == ["G"]
```

`bfs` records parent pointers when vertices are first discovered. Stepping backward from `target` through `parent`, `shortest_path` reconstructs a path back to `source`. Different neighbor list orders can yield a different tie-breaking path, yet **the minimum edge length** stays the same. If a deterministic tie-break is needed among shortest paths, define the neighbor traversal order.

### 12.1. Computing Connected Components

Run BFS from each vertex not yet assigned to a discovered component:

```python
def connected_components(graph: Graph) -> list[set[str]]:
    """Connected components of a valid undirected graph."""
    visited: set[str] = set()
    components: list[set[str]] = []

    for source in graph:
        if source in visited:
            continue
        distance, _ = bfs(graph, source)
        component = set(distance)
        components.append(component)
        visited.update(component)

    return components


assert connected_components(GRAPH) == [
    {"A", "B", "C", "D", "E", "F"},
    {"G"},
]
```

This works for **consistently represented undirected graphs**. On a directed graph, running one BFS per vertex and collecting reachable nodes generally produces **neither** strongly nor weakly connected components. Use the exact definition and algorithm for directed graphs instead.

### 12.2. Validating Representation Invariants

In a simple undirected graph, data should maintain at least these invariants:

1. Every vertex referenced in any neighbor list belongs to `V`.
2. No vertex repeats within a single neighbor list.
3. If `v` is in `u`'s neighbor list, `u` must be in `v`'s neighbor list.
4. No self-loops if the model specifies a **simple** graph.

A validator catches input corruption early:

```python
def validate_simple_undirected(graph: Graph) -> None:
    for u, neighbors in graph.items():
        if len(neighbors) != len(set(neighbors)):
            raise ValueError(f"Duplicate neighbor for {u}")
        if u in neighbors:
            raise ValueError(f"Self-loop not allowed at {u}")
        for v in neighbors:
            if v not in graph:
                raise ValueError(f"Undeclared vertex {v}")
            if u not in graph[v]:
                raise ValueError(f"Edge {u}-{v} is not symmetric")


validate_simple_undirected(GRAPH)
assert sum(len(neighbors) for neighbors in GRAPH.values()) == 12
assert sum(len(neighbors) for neighbors in GRAPH.values()) // 2 == 6
```

For directed graphs, **do not** enforce symmetry; for multigraphs, do not automatically reject parallel edges. Validation checks depend on the specified graph model.

## 13. Complexity: When Do Graphs Become Large?

Let:

- `n`: number of vertices.
- `m`: number of edges.
- `deg(u)`: degree of `u` in an undirected graph.

Stored as adjacency lists, standard BFS and DFS visit each vertex at most once and inspect each edge a constant number of times. Thus:

**Time: `O(n + m)`; auxiliary space for visited marks and queue/stack: `O(n)`.**

Scoped notes:

- Running from a single source explores only **the reachable component**. Complexity can be stated in terms of visited vertices/edges; `O(n+m)` is a graph-wide upper bound.
- Using an **adjacency matrix** that scans all `n` columns for each visited vertex makes full-graph BFS/DFS cost `O(n²)`.
- If code **sorts neighbor lists at each step**, extra sorting cost is incurred; do not claim `O(n+m)` without accounting for extra steps.
- **Recursive** DFS can reach depth `O(n)`, risking call-stack overflow in the language runtime on very deep graphs.

### 13.1. Maximum Edges and Sparsity vs. Density

In a **simple undirected** graph on `n` vertices without self-loops, each distinct vertex pair has at most one edge. Maximum edge count is:

```text
m_max = n(n - 1) / 2
```

In a **simple directed** graph without self-loops, maximum edge count is:

```text
m_max = n(n - 1)
```

Hence `m` can grow as `n²`. For sparse graphs (`m` near `n`), adjacency lists save substantial memory over matrices. For dense graphs, an adjacency matrix can make sense when frequent edge existence queries occur.

### 13.2. Why Not Enumerate All Paths?

In a graph with cycles, there can be infinitely many **walks** from `u` to `v` if edges and vertices repeat without bound. Even restricting to **simple paths**, path counts in dense graphs can grow explosively. Therefore, questions like "does a path exist?" or "what is a fewest-edge path?" should use BFS/DFS rather than generating all paths and filtering.

Clarify the exact objective:

| Question | What to find | Example tool |
| --- | --- | --- |
| Can we reach `v` from `u`? | Boolean or one path | BFS/DFS |
| Fewest edges? | Distance and one path | BFS |
| Minimum total cost? | Weighted path | Dijkstra (if non-negative weights) |
| How many connected groups? | Connected components | Multi-source BFS/DFS |
| If one link fails, does connectivity hold? | Bridges / connectivity analysis | DFS discovery times, or edge-removal checks on tiny graphs |

## 14. Dependency Graphs and Execution Order

In software engineering and curricula, directed graphs often capture dependencies:

```text
X → Y: X must be completed before Y can begin
```

A **cycle** in a "must precede" relation creates a contradiction:

```text
A → B → C → A
```

Starting `A` requires finishing `C`; finishing `C` requires `B`; finishing `B` requires `A`. Without special exceptions, no linear order satisfies all three constraints.

A **DAG** (*directed acyclic graph*) is a **directed graph with no cycles**. In a DAG, we can find a **topological ordering**: an ordering of vertices such that for every directed edge `u → v`, `u` appears before `v`.

Example:

```mermaid
flowchart LR
    L["Logic"] --> A["Algorithms"]
    P["Programming"] --> A
    A --> D["Data Structures"]
    D --> B["Applied Problems"]
```

"Logic, Programming, Algorithms, Data Structures, Applied Problems" is one valid topological order. "Programming, Logic, Algorithms, ..." is also valid because no edge forces Logic before Programming.

### 14.1. Topological Sorting Differs from BFS

BFS orders vertices by **distance from one source**, whereas topological order only requires **every edge to point forward**. You cannot substitute BFS order unconditionally for topological order, especially with multiple entry points or cross-layer edges.

One way to find a topological order is **Kahn's algorithm**:

1. Compute the in-degree of every vertex.
2. Enqueue all vertices with in-degree 0.
3. Pop a vertex, append it to the output order; for each outgoing edge, decrement the target's in-degree.
4. Whenever a target's in-degree reaches 0, enqueue it.
5. If the output contains all `n` vertices, it is a valid topological order; if vertices remain, the graph has a cycle.

With adjacency lists, Kahn's algorithm typically runs in `O(n+m)`. It is foundational for build pipelines, course prerequisites, and dependent task scheduling.

## 15. Graphs in Networks, Operating Systems, and Databases

### 15.1. Computer Networks

Routers can be vertices; links are edges. Checking **reachability** answers "is there a connection chain to the destination?". Shortest-path algorithms support routing by hop count or routing metrics.

Still, real networking involves more than link existence. Routing policies, bandwidth, latency, link failures, dynamic changes, and asymmetric paths mean simplified models can miss constraints. Specifications must state **snapshot timestamp** and **weight semantics**.

### 15.2. Operating Systems and Resource Dependencies

Graphs can represent processes and resources. In a **wait-for graph**, edge `P_i → P_j` can indicate "process `i` is waiting for a resource held by process `j`". A cycle can signal a **deadlock risk or state**, though exact inference depends on the resource allocation model, instance counts per resource, and edge types.

In an appropriate single-instance wait-for model without preemption, a cycle typically characterizes deadlock. Never apply that conclusion blindly to multi-instance resource systems. Modeling accurately is a prerequisite before running cycle checks.

### 15.3. Relational Databases

An edge table can store source/target pairs:

```sql
CREATE TABLE links (
    source_id VARCHAR(50) NOT NULL,
    target_id VARCHAR(50) NOT NULL,
    PRIMARY KEY (source_id, target_id)
);
```

This stores a **simple directed graph** of `(source_id,target_id)` pairs. The primary key prevents duplicate identical directed edges, yet **does not automatically forbid self-loops** or guarantee IDs exist in a vertex table. Complete management requires a vertex table, foreign keys, and appropriate check constraints.

In DBMSs supporting **recursive queries** (*recursive CTEs*), multi-hop reachability can be explored directly. On large datasets, storage layout, indexing, and query strategy heavily impact performance.

**An in-memory graph is not automatically the entire system's graph.** Under concurrent edits, BFS on a consistent snapshot can differ from BFS observing live mutations mid-traversal. When reporting "A is connected to F", clarify which version/state the result reflects.

## 16. Workflow for Modeling a Problem as a Graph

Before picking BFS, DFS, or Dijkstra, step through:

1. **Identify the goal:** reachability, shortest path, connected components, cycles, or dependency order?
2. **Choose vertices:** what are the objects? Must isolated vertices be retained separately?
3. **Define edges in one exact sentence:** "has link", "follows", "must precede", "waits for", etc.
4. **Determine direction and weights:** one-way or two-way? What do weights mean, and do they add?
5. **State model boundaries:** self-loops, parallel edges, missing data, snapshot timing, concurrent updates?
6. **Pick a data structure:** edge list, adjacency list, adjacency matrix, or out-of-memory storage.
7. **Select an algorithm matching goal and assumptions:** BFS for hop count; Dijkstra for non-negative total weight; DFS for traversal/connectivity; topological sort for DAG dependencies.
8. **Test edge cases:** single vertex, no edges, isolated vertices, cycles, bidirectional links, unreachable targets, multiple tied shortest paths.

You can write the problem contract like this:

```text
Graph G:
  - Vertices V: unique device IDs
  - Edges E: active bidirectional links
  - No self-loops, no duplicate edges
  - Isolated vertices remain present in V

Requirements:
  - Accept source ID and target ID
  - If an ID does not exist: report data error
  - If a path exists: return a fewest-edge path
  - If none exists: return "unreachable" status
  - If source equals target: single-vertex path of length 0

Assumptions:
  - Graph does not mutate during computation
  - Each edge has unit cost 1
```

With this contract in place, BFS is the natural choice and test expectations are crystal clear.

## 17. Common Mistakes

| Misconception | Why it is wrong | How to check |
| --- | --- | --- |
| "Path A→B implies direct edge between A and B." | Paths can pass through intermediate vertices. | Separate "adjacent" from "reachable". |
| "Directed graph edge A→B allows traversing backward." | Edge direction carries meaning. | Search separately for a B→A path. |
| "BFS always gives the lowest total-weight path." | BFS minimizes edge count under equal costs, not arbitrary weights. | Compare an expensive 2-edge path with a cheap 3-edge path. |
| "DFS won't loop forever even without a visited set." | On cycles, unmarked DFS can loop infinitely. | Mark vertices upon discovery/entry. |
| "Every disconnected graph has an isolated vertex." | A graph can have two multi-vertex components with no cross-edges. | Compute connected components. |
| "Path from u to v in a digraph puts them in the same SCC." | SCC requires mutual reachability both ways. | Check both u→v and v→u. |
| "Edges appear twice in undirected adjacency lists, so there are twice as many edges." | Each edge sits in two neighbor lists yet is one mathematical edge. | Halve total degree in simple undirected graphs. |
| "A graph contains only vertices appearing in edges." | Isolated vertices have degree 0. | Maintain a separate V set or empty entries. |
| "Any graph with n vertices and n−1 edges is a tree." | Holds only when both connected and acyclic. | Verify **both** connectivity and acyclicity. |
| "A BFS order is also a topological order." | Objectives and ordering rules differ. | Verify every edge u→v places u before v. |
| "Adjacency matrix is always better because edge checks are O(1)." | Costs O(n²) space and O(n) neighbor scans. | Weigh n, m, and dominant query patterns. |

## 18. Practice Exercises with Reference Answers

### Exercise 1 — Counting Vertices, Edges, and Degrees

**Problem:** For the network graph in Section 2, find `|V|`, `|E|`, `deg(C)`, `deg(G)`, sum of degrees, and the odd-degree vertices.

**Answer:** `|V|=7`, `|E|=6`, `deg(C)=3`, `deg(G)=0`, degree sum `12=2×6`. Odd-degree vertices are `C` (degree 3) and `F` (degree 1).

### Exercise 2 — Distinguishing Edges and Paths

**Problem:** In the network graph, is there a direct edge between `A` and `F`? Is there a path? What is the shortest length?

**Answer:** No edge `A–F`. Path `A → C → D → E → F` has 4 edges, and is the fewest-edge path.

### Exercise 3 — Analyzing Connectivity Changes

**Problem:** Remove edge `C–D`. How many connected components remain? Does `G`'s connectivity change?

**Answer:** Three components: `{A,B,C}`, `{D,E,F}`, and `{G}`. `G` remains isolated. `C–D` was a bridge in the original graph.

### Exercise 4 — Directed Graphs and Strong Connectivity

**Problem:** Given `E={(A,B),(B,C),(C,A),(C,D),(D,E),(E,D)}`. Can `A` reach `E`? Can `E` reach `A`? List the SCCs.

**Answer:** `A` reaches `E` via `A→B→C→D→E`. `E` cannot reach `A`. The two SCCs are `{A,B,C}` and `{D,E}`.

### Exercise 5 — Weighted Shortest Path

**Problem:** In a graph with undirected edges A–B (2), A–C (5), B–C (1), C–D (2), B–D (6), find the minimum-weight path from `A` to `D`.

**Answer:** `A → B → C → D`, total `2+1+2=5`. It has 3 edges, more than some alternatives, yet lower total weight.

### Exercise 6 — Choosing Storage

**Problem:** A network has 100,000 vertices and 150,000 undirected edges. Should we prefer an adjacency list or an adjacency matrix for running BFS from multiple sources?

**Reference answer:** Prefer an **adjacency list**, since the graph is sparse and uses `O(n+m)` storage, whereas a matrix needs `n² = 10^10` cells before encoding and runtime overhead. Adjacency-list BFS takes `O(n+m)` per full-component traversal.

### Exercise 7 — Prerequisite Graph

**Problem:** Given relations L→A, P→A, A→D, D→B. Give a valid topological order and explain why `B` cannot appear before `D`.

**Answer:** `L, P, A, D, B` is a valid topological order. `B` must follow `D` because edge `D→B` means `D` is a prerequisite of `B`. `P, L, A, D, B` is also valid.

### Exercise 8 — Spotting a Modeling Error

**Problem:** A social network stores "A follows B" as an undirected edge. When finding who receives `A`'s posts, the system treats `B` and `A` symmetrically. What information did the model lose?

**Answer:** The relation is **directed**; "A follows B" does not imply "B follows A". Directed edges with a clear convention are needed, and reachability traversal must follow edge direction.

### Exercise 9 — Distinguishing Paths and Cycles

**Problem:** Is `A→B→C→A` a simple path? Is it a cycle? If repeated edges are permitted, how long can a walk be?

**Answer:** It is a **simple cycle** of length 3, not a simple path of distinct vertices because `A` repeats at both ends. Allowing repeated edges and looping around the cycle yields finitely many walks of each fixed length, yet **arbitrarily long** walks with no upper length limit unless constrained.

### Exercise 10 — Edge Case

**Problem:** An undirected graph has one vertex `X` and zero edges. Is it connected? Is it a tree? How long is the path from `X` to `X`?

**Answer:** Under standard finite-graph conventions, it is **connected** (the only vertex pair is `X` with itself), **is a tree** with 1 vertex and 0 edges, and the trivial path `X→X` has length 0.

## 19. Quick Reference and Summary Table

| Concept | Key takeaway |
| --- | --- |
| `G=(V,E)` | `V` is the vertex set; `E` is the edge set. |
| Adjacent | Joined by a **direct edge**. |
| Reachable | Joined by a **chain of edges forming a path** in valid directions. |
| Undirected degree | Incident edges; sum of degrees equals `2m`. |
| In-degree / out-degree | Incoming / outgoing edges of a directed vertex. |
| Simple path | No repeated vertices. |
| Unweighted distance | Minimum number of edges in a path. |
| Undirected connected | Every vertex pair has a path. |
| Connected component | Maximal connected vertex group. |
| Strongly connected | Every pair has paths in **both directions**. |
| Weakly connected | Connected when edge directions are ignored. |
| BFS | Layer-by-layer traversal, finds fewest-edge paths. |
| DFS | Depth-first with backtracking, supports reachability and structural analysis. |
| DAG | Directed acyclic graph; admits topological ordering. |
| Tree | Undirected, connected, acyclic; has `n−1` edges when `n≥1`. |

Before processing any graph, check four questions: **What are the vertices? What do the edges mean? Is it directed or weighted? Are we looking for connectivity, distance, or ordering?** Answering those four questions prevents many bugs before writing any algorithm.

## 20. Conclusion

Graphs turn discrete relationships into an analyzable model: **vertices** represent objects, **edges** represent direct links, and **paths** support reasoning about reachability and indirect connectivity. From there we determine vertex degrees, connected components, cycles, bridges, trees, and distances.

In programs, **BFS** suits fewest-edge shortest paths, while **DFS** suits traversal and structural analysis; weighted or directed data may call for other algorithms. Sound choices start from **specifying the model and goal**, proceed through **storage representation and complexity analysis**, and finish with implementation and testing. This provides the foundation for tackling curricula, networks, operating systems, databases, and complex connected systems.
