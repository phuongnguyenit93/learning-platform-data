# Modeling Relationships as Graphs for Traversal and Pathfinding

When opening a campus map, finding a prerequisite course sequence, analyzing service dependencies, or determining a network route between two computers, we are solving problems with one shared feature: **entities connected by relationships**. Listing entities alone is insufficient; what matters is **which entity connects to which**, whether the relationship is directional, and how much traversing it costs.

**Graphs** provide a compact, flexible mathematical model for such problems. Once modeled, we can use **BFS** for fewest-hop paths on unweighted graphs, **DFS** to explore reachability, or **Dijkstra** for lowest total cost when edge weights are non-negative. Yet an algorithm is only valid for the **model and input assumptions** chosen: a fewer-hop path is not always fastest, and a one-way relationship cannot arbitrarily be treated as two-way.

This lesson belongs to the **Algorithm Design** chapter of computer science fundamentals, connecting modeling mindset, data structures, complexity, correctness logic, programming, and practical applications in operating systems, networks, and databases.

## Learning Objectives

After studying this lesson, you can:

1. Translate real-world relationship descriptions into **vertices** and **edges**, picking the right directions and weights.
2. Distinguish undirected vs. directed, weighted vs. unweighted, paths, cycles, and reachability.
3. Represent graphs using **edge lists**, **adjacency lists**, and **adjacency matrices**, comparing storage and query costs.
4. Apply BFS and DFS to traverse graphs with cycles without looping infinitely.
5. Reconstruct paths using a **parent / predecessor table**.
6. Distinguish **fewest edges** from **minimum total weight**; choose BFS or Dijkstra per requirements.
7. Explain core correctness arguments and complexity bounds for each algorithm.
8. Test unreachable targets, duplicate/self-loop vertices, tied costs, one-way edges, negative weights, and mutating data.

## 1. When Does a Relationship Become a Graph?

A graph is commonly denoted:

\[
G=(V,E).
\]

Where:

- **V (vertices)** is the set of **nodes**: bus stops, intersections, web pages, users, services, courses, or states.
- **E (edges)** is the set of **connections**: walkways between stops, hyperlinks, friendships, service calls, or prerequisites.

### 1.1. Undirected or Directed?

**Undirected graph:** an edge between A and B can be traversed in **both directions**, denoted \(\{A,B\}\). Example: two buildings linked by a two-way footpath.

**Directed graph:** an edge \((A,B)\) points **from A to B**; having A → B **does not imply** B → A exists. Examples:

- One-way streets.
- Page A contains a hyperlink to page B.
- “Intro to Programming” is a prerequisite for “Data Structures.”
- Service X calls service Y, without necessarily calling back.

~~~mermaid
flowchart LR
    A["A"] --> B["B"]
    C["C"] --- D["D"]
~~~

In the diagram, A → B is a directed edge; C — D represents an undirected edge. **Choosing the wrong direction can invent a path that does not exist in reality.**

### 1.2. Weighted or Unweighted?

For each edge \(e\), a weighted graph attaches a number \(w(e)\):

- **Travel time**, e.g., 4 minutes.
- **Distance** in meters.
- **Transport or service cost**.
- **Latency** of a network link.

When all edges carry equal cost, we can find paths with **fewest edges** on an unweighted graph (or unit weights). Yet when edge durations differ, minimizing edge count **does not necessarily** minimize travel time.

Units and meaning of weights must be stated clearly. You cannot directly add “3 minutes” and “5 dollars” to optimize without a unified objective function.

### 1.3. Terminology to Keep Distinct

| Concept | Meaning | Example |
| --- | --- | --- |
| Adjacent vertices | Directly connected under the modeled relation | A is adjacent to B |
| Vertex degree | Count of incident edges; directed graphs separate in-degree and out-degree | B has three neighbors |
| Path | Sequence of vertices linked by valid edges | A → B → D → F |
| Hop length | Number of edges traversed | A → B → D → F has 3 edges |
| Total weight | Sum of edge weights along a path | 4 + 5 + 2 = 11 minutes |
| Cycle | Path returning to its starting vertex under the appropriate definition | A → B → C → A |
| Reachability | Does a path exist from s to t? | F is reachable from A |
| Connected component | Group of mutually reachable vertices in an undirected graph | Vertices in one connected cluster |

**Lesson convention:** when searching for a “path” from s to t, our examples prefer simple paths without repeated vertices; with non-negative weights, at least one simple shortest path always exists whenever t is reachable. A traversal that repeats vertices or edges is called a *walk*; shortest-path search does not need to enumerate all walks.

## 2. Running Example: Campus Buildings

Suppose a campus has six buildings **A, B, C, D, E, F**. Walkways allow **two-way travel** with non-negative travel times that do not change mid-computation.

| Undirected Walkway | Time (minutes) |
| --- | ---: |
| A — B | 4 |
| A — C | 2 |
| B — D | 5 |
| B — E | 3 |
| C — D | 3 |
| C — E | 8 |
| D — F | 2 |
| E — F | 4 |

We want to answer:

1. **Connectivity:** Can we get from A to F?
2. **Any path:** Through which buildings can we walk from A to F?
3. **Fewest hops:** What path from A to F uses the fewest edges?
4. **Shortest time:** What path from A to F has the smallest total minutes?
5. **Exploration:** Which buildings are reachable starting from A?

This is **the exact same graph**, yet the five queries demand different outputs.

~~~mermaid
flowchart LR
    A((A)) ---|"4"| B((B))
    A ---|"2"| C((C))
    B ---|"5"| D((D))
    B ---|"3"| E((E))
    C ---|"3"| D
    C ---|"8"| E
    D ---|"2"| F((F))
    E ---|"4"| F
~~~

**Key answers to remember before coding:**

- F is reachable from A.
- Path **A → B → D → F** has **3 edges**, totaling **11 minutes**.
- Path **A → C → D → F** also has **3 edges**, yet takes only **7 minutes**.
- Thus, finding the fewest-edge path can return a route that is **not the fastest**.

This graph does not yet model elevator wait times, closed walkways, hourly schedules, or wheelchair accessibility. Whenever those factors affect the goal, add corresponding **vertices, edges, states, or weight functions**.

### 2.1. Modeling Workflow from Real-World Requirements

Before picking an algorithm, answer in order:

1. **What are the vertices?** Here buildings; on a detailed map, a building with multiple entrances might need multiple vertices.
2. **What is a valid edge?** A real, traversable direct walkway.
3. **Are edges directed?** Here two-way. For one-way paths, store edges only in permitted directions.
4. **Are weights needed?** If minimizing hops, ignore time; if minimizing duration, retain minutes.
5. **How is the best path defined?** Fewest steps, least time, lowest cost, fewest transfers, or a prioritized tuple?
6. **What are start and goal?** A and F, both present in the graph.
7. **What to return if unreachable?** E.g., `None` or a clear status—never a fabricated path.
8. **Can data mutate during calculation?** Specify using a consistent snapshot, or accept results valid only at query time.

If modeling is flawed, even a proved algorithm produces answers unusable in practice.

## 3. Three Graph Representations in Memory

### 3.1. Edge List

Store each edge as `(u, v, weight)`:

~~~text
(A, B, 4)
(A, C, 2)
(B, D, 5)
(B, E, 3)
(C, D, 3)
(C, E, 8)
(D, F, 2)
(E, F, 4)
~~~

Edge lists arise naturally when importing CSV files, database tables, or iterating over all edges. For undirected graphs, **each pair is listed once** in this format; when building an adjacency list, **both directions** are added.

Drawback: finding all neighbors of a vertex u by scanning an edge list may inspect the whole edge set.

### 3.2. Adjacency List

Each vertex stores a list of adjacent vertices, or `(neighbor, weight)` pairs:

~~~text
A: (B,4), (C,2)
B: (A,4), (D,5), (E,3)
C: (A,2), (D,3), (E,8)
D: (B,5), (C,3), (F,2)
E: (B,3), (C,8), (F,4)
F: (D,2), (E,4)
~~~

Because the example graph is **undirected**, edge A — B appears in A's list and **again** in B's list. This represents **one undirected walkway**, not two separate paths to double-count.

Advantage: answering “where can I go from u?” is fast because neighbors sit directly at u. For sparse graphs (far fewer edges than vertex pairs), memory is compact.

### 3.3. Adjacency Matrix

For n vertices indexed 0..n−1, matrix \(M\) has \(n\times n\) cells:

- Unweighted graph: \(M[i][j]=1\) if an edge exists, else 0.
- Weighted graph: cells store the edge weight or a sentinel meaning **no edge**.

Unweighted matrix for the example graph:

| | A | B | C | D | E | F |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **A** | 0 | 1 | 1 | 0 | 0 | 0 |
| **B** | 1 | 0 | 0 | 1 | 1 | 0 |
| **C** | 1 | 0 | 0 | 1 | 1 | 0 |
| **D** | 0 | 1 | 1 | 0 | 0 | 1 |
| **E** | 0 | 1 | 1 | 0 | 0 | 1 |
| **F** | 0 | 0 | 0 | 1 | 1 | 0 |

An undirected matrix is symmetric across its main diagonal. Checking “is there a direct edge from i to j?” takes **O(1)** array lookup; listing all neighbors of i typically scans n columns.

**Note when using weights:** never use **0** to represent “no edge” if valid edges can have weight 0. Use a distinct sentinel like `None` or infinity per your data contract.

### 3.4. Comparing Representation Costs

Let \(V\) be **vertex count** and \(E\) be **edge count**:

| Representation | Typical Memory | List Neighbors of u | Check Edge u → v |
| --- | --- | --- | --- |
| Edge list | O(V + E), if vertex set stored | O(E) if scanning all | O(E) if scanning |
| List-based adjacency list | O(V + E) | O(deg(u)) | O(deg(u)) if scanning list |
| Adjacency matrix | O(V²) | O(V) | O(1) |

Using **sets or hash tables** for neighbor collections yields **O(1) average** edge checks under hashing models, trading memory and iteration order. The bounds above follow standard RAM-model conventions; real speed also depends on data structures, cache locality, and vertex-label types.

## 4. Graph Traversal: Why Mark Visited Vertices?

Unlike a linear list scanned start to end, graphs can contain **cycles** and multiple paths converging on the same vertex.

On campus, there is a cycle A → B → D → C → A. Without tracking visited vertices, “visit every neighbor of the current vertex” would loop endlessly among old vertices.

Hence BFS and DFS maintain:

- **Visited / discovered set** (`visited` or `seen`).
- **Frontier structure:** a queue for BFS or a stack for DFS.
- **Parent map** (`parent`) when path reconstruction is needed.

~~~mermaid
flowchart TD
    A["Pick start vertex s"] --> B["Mark s as discovered"]
    B --> C["Push s into frontier"]
    C --> D{"Frontier non-empty?"}
    D -- "No" --> Z["Finish traversal"]
    D -- "Yes" --> E["Pop vertex u"]
    E --> F["Inspect neighbors v of u"]
    F --> G{"v already discovered?"}
    G -- "Yes" --> D
    G -- "No" --> H["Mark v;<br/>set parent[v] = u;<br/>push v into frontier"]
    H --> D
~~~

The diagram sketches the general idea; how the next vertex is popped and neighbor handling differ between BFS and DFS.

**Key distinction:** a graph having cycles **does not mean** traversal loops infinitely. Tracking discovered vertices bounds how often each vertex is processed.

## 5. BFS: Level-by-Level Search and Fewest-Edge Paths

**Breadth-First Search (BFS)** uses a **FIFO queue** (*first in, first out*). It explores vertices in increasing order of minimum edge count from the start vertex:

- Layer 0: s itself.
- Layer 1: undiscovered direct neighbors of s.
- Layer 2: newly reached vertices two edges away.
- Continues until all reachable vertices are seen or the goal is reached.

### 5.1. BFS Pathfinding Pseudocode

~~~text
BFS_PATH(graph, start, goal):
    VERIFY start, goal belong to graph

    queue  ← queue containing start
    parent ← {start: NONE}

    WHILE queue is not empty:
        u ← DEQUEUE(queue)

        IF u = goal:
            RETURN path reconstructed from parent

        FOR EACH v in neighbors(u), in deterministic order:
            IF v not in parent:
                parent[v] ← u
                ENQUEUE(queue, v)

    RETURN NO_PATH
~~~

Using `parent` as the discovered set marks vertices **immediately when enqueued**, rather than waiting until dequeued. That prevents enqueuing the same vertex multiple times from different parents and preserves the parent that discovered it first.

### 5.2. BFS Trace on the Campus Graph

Assume neighbors are stored in the order:

~~~text
A: B, C
B: A, D, E
C: A, D, E
D: B, C, F
E: B, C, F
F: D, E
~~~

| Step | Popped from Queue | Newly Discovered | Queue After Step |
| ---: | --- | --- | --- |
| Init | — | A | [A] |
| 1 | A | B, C | [B, C] |
| 2 | B | D, E | [C, D, E] |
| 3 | C | None | [D, E] |
| 4 | D | F | [E, F] |
| 5 | E | None | [F] |
| 6 | F | Reached goal | [] |

Built parent table:

~~~text
parent[A] = None
parent[B] = A
parent[C] = A
parent[D] = B
parent[E] = B
parent[F] = D
~~~

Tracing backward from F: **F ← D ← B ← A**. Reversing gives:

**A → B → D → F**, consisting of **3 edges**.

### 5.3. Why Does BFS Find a Fewest-Edge Path?

BFS dequeues vertices in non-decreasing order of **edge-count distance**. Every newly discovered vertex from layer k belongs to layer k+1 because no shorter path was discovered earlier.

Thus, the first time v is discovered, we record a path from s to v with minimum edge count. When goal is dequeued (or discovered, if stopping consistently at discovery), the path reconstructed from `parent` has the **fewest edges**.

**Limit:** this optimizes **edge count**, not total minutes or cost when edge weights differ.

### 5.4. Early Stopping and Tied Paths

BFS may stop once the goal is proved reached in the minimum layer; no need to visit remaining vertices when only one path is needed.

In our example, A → C → D → F also has 3 edges. Which one BFS returns depends on neighbor order and parent-recording rules. If you need **all minimum-hop paths**, store lists of equal-layer predecessors and enumerate paths; a single-parent map returns **one** path.

## 6. DFS: Diving Deep to Explore Reachability

**Depth-First Search (DFS)** follows one branch deeply before backtracking to try another. It can be written using **recursion** (call stack) or an **explicit stack**.

### 6.1. Recursive DFS Pseudocode

~~~text
DFS_VISIT(u):
    mark u visited
    record u
    FOR EACH v in neighbors(u):
        IF v is not visited:
            DFS_VISIT(v)
~~~

On a finite graph with visited tracking, each vertex is visited once. DFS supports:

- Testing whether a path exists from s to t.
- Finding **a path**, though not necessarily fewest hops or shortest time.
- Finding connected components in undirected graphs.
- Cycle detection using appropriate traversal states.
- Topological sorting on directed acyclic graphs (DAGs) with suitable post-order handling.

### 6.2. Where Do BFS and DFS Differ?

| Criterion | BFS | DFS |
| --- | --- | --- |
| Frontier structure | FIFO queue | Call stack or LIFO stack |
| Exploration style | Expanding distance layers | Dive deep then backtrack |
| Guarantees fewest edges (unweighted) | Yes | No |
| Finds any path | Yes | Yes |
| Visits all reachable vertices | Yes | Yes |
| Time with adjacency list | O(V + E) | O(V + E) |

For example, DFS from A can walk A → B → E → F or A → B → D → C → E → F depending on neighbor order. A path found by DFS is **not automatically** a minimum-hop path.

### 6.3. Note on Recursion

Recursive DFS is concise yet can hit **call-stack depth limits** in runtimes when a graph forms a very long chain. An explicit stack avoids language recursion limits, though it still uses memory proportional to vertices along the stack.

In **directed** graphs, cycle detection cannot simply ask “was this vertex visited?”: an edge into an already-finished vertex does not necessarily form a cycle. Typically you distinguish **unvisited**, **currently on recursion stack**, and **finished**.

## 7. Finding the Fastest Path: Why Is BFS Insufficient?

In the campus graph, edges carry different minute weights. We want:

\[
\min_{\text{path }P:A\leadsto F}
\sum_{e\in P}w(e).
\]

Compare several paths:

| Path | Edge Count | Total Minutes |
| --- | ---: | ---: |
| A → B → D → F | 3 | 4 + 5 + 2 = 11 |
| A → B → E → F | 3 | 4 + 3 + 4 = 11 |
| A → C → D → F | 3 | 2 + 3 + 2 = **7** |
| A → C → E → F | 3 | 2 + 8 + 4 = 14 |

All four paths have **3 edges**, yet their total weights differ widely. BFS with the Section 5 ordering returns A → B → D → F at 11 minutes, **failing the minimum-time goal**.

To minimize total cost, use an algorithm that respects **edge weights**. Assuming **all edge weights are non-negative**, the standard choice is **Dijkstra**.

## 8. Dijkstra: Expanding the Vertex with Smallest Tentative Cost

**Dijkstra's algorithm** maintains:

- `dist[v]`: best known cost from s to v.
- `parent[v]`: predecessor of v on the best known path.
- A **priority queue (min-heap)** to extract the pending vertex with smallest tentative distance.

Initialize `dist[start] = 0` and all others to infinity. Whenever popping vertex u with smallest pending cost, **relax** outgoing edges from u to v:

\[
\text{if }\operatorname{dist}[u]+w(u,v)
<\operatorname{dist}[v],
\text{ update }\operatorname{dist}[v]\text{ and parent}[v].
\]

### 8.1. Pseudocode

~~~text
DIJKSTRA(graph, start):
    REQUIRE: all edge weights >= 0

    dist[start] ← 0
    dist[v != start] ← INFINITY
    parent[start] ← NONE
    min_heap ← [(0, start)]

    WHILE min_heap is not empty:
        (d, u) ← pop entry with smallest d
        IF d != dist[u]: SKIP (stale heap entry)

        FOR EACH (v, weight) in neighbors(u):
            candidate ← d + weight
            IF candidate < dist[v]:
                dist[v] ← candidate
                parent[v] ← u
                push (candidate, v) into min_heap

    RETURN dist and parent
~~~

When searching for a path to one specific destination, you can stop as soon as the destination is **popped from the min-heap with a still-valid distance**. Do not stop when the destination is **first pushed into the heap**: a cheaper path may still be discovered later.

### 8.2. Tracing Dijkstra from A

Key update milestones:

| Step | Minimum-Cost Vertex Processed | Improved Distances |
| ---: | --- | --- |
| Init | — | A = 0 |
| 1 | A (0) | B = 4, C = 2 |
| 2 | C (2) | D = 5, E = 10 |
| 3 | B (4) | E drops to 7; D stays 5 |
| 4 | D (5) | F = 7 |
| Next | E (7) or F (7), per tie-break | No path to F cheaper than 7 |

When F is popped at cost 7, the parent table gives:

~~~text
parent[F] = D
parent[D] = C
parent[C] = A
~~~

The minimum-weight path is **A → C → D → F**, totaling **7 minutes**.

### 8.3. Why Is Non-Negativity Crucial?

Dijkstra relies on the principle that when u is popped with the smallest valid tentative distance, no undiscovered path can **detour through unpopped vertices and later lower u's cost**, provided all remaining edge weights are non-negative.

If negative edges exist, a path to u through a vertex popped later can turn out cheaper than u's current distance, invalidating the “finalization” proof. When negative edges exist, choose an appropriate algorithm (e.g., **Bellman–Ford**) and check for **negative cycles**.

**Not every negative number is nonsensical:** in some optimization models, edges represent *net cost* or cost reductions. Yet **travel time** should not be negative; negative weights modeling travel duration usually indicate a modeling bug.

## 9. Complete Python: Building the Graph, BFS, DFS, and Dijkstra

Example using vertex labels `"A"` through `"F"` with non-negative integer minute weights. The adjacency list below represents **each undirected edge via two symmetric directed entries**.

~~~python
from collections import deque
from heapq import heappop, heappush


# Each (neighbor, minutes) pair models an edge from the
# current vertex to neighbor. Both directions are listed symmetrically.
weighted_graph = {
    "A": [("B", 4), ("C", 2)],
    "B": [("A", 4), ("D", 5), ("E", 3)],
    "C": [("A", 2), ("D", 3), ("E", 8)],
    "D": [("B", 5), ("C", 3), ("F", 2)],
    "E": [("B", 3), ("C", 8), ("F", 4)],
    "F": [("D", 2), ("E", 4)],
}


def validate_weighted_graph(graph):
    for u, edges in graph.items():
        for v, minutes in edges:
            if v not in graph:
                raise ValueError(f"Vertex {v} not in graph")
            if type(minutes) is not int or minutes < 0:
                raise ValueError("Weight must be a non-negative integer")


def reconstruct_path(parent, target):
    """parent contains target; returns path from start to target."""
    path = []
    current = target
    while current is not None:
        path.append(current)
        current = parent[current]
    return list(reversed(path))


def bfs_shortest_hops(graph, start, goal):
    """Return a fewest-edge path, or None if unreachable."""
    if start not in graph or goal not in graph:
        raise ValueError("Start/goal vertex does not exist")

    queue = deque([start])
    parent = {start: None}  # also serves as discovered set

    while queue:
        u = queue.popleft()
        if u == goal:
            return reconstruct_path(parent, goal)
        for v in graph[u]:
            if v not in parent:
                parent[v] = u
                queue.append(v)

    return None


def dfs_reachable(graph, start):
    """Return set of reachable vertices via iterative stack DFS."""
    if start not in graph:
        raise ValueError("Start vertex does not exist")

    seen = set()
    stack = [start]
    while stack:
        u = stack.pop()
        if u in seen:
            continue
        seen.add(u)
        for v in reversed(graph[u]):
            if v not in seen:
                stack.append(v)
    return seen


def dijkstra_shortest_minutes(graph, start, goal):
    """Return (min_minutes, path) or (None, None) if unreachable."""
    if start not in graph or goal not in graph:
        raise ValueError("Start/goal vertex does not exist")
    validate_weighted_graph(graph)

    dist = {start: 0}
    parent = {start: None}
    heap = [(0, start)]

    while heap:
        minutes, u = heappop(heap)
        if minutes != dist.get(u):
            continue  # skip stale heap entry after a better path was found

        if u == goal:  # stop only when goal is validly popped
            return minutes, reconstruct_path(parent, goal)

        for v, weight in graph[u]:
            candidate = minutes + weight
            if candidate < dist.get(v, float("inf")):
                dist[v] = candidate
                parent[v] = u
                heappush(heap, (candidate, v))

    return None, None


# Unweighted model: keep neighbor names only,
# preserving traversal order from the sample data.
unweighted_graph = {
    u: [v for v, _ in edges]
    for u, edges in weighted_graph.items()
}

hop_path = bfs_shortest_hops(unweighted_graph, "A", "F")
reachable = dfs_reachable(unweighted_graph, "A")
best_minutes, weighted_path = dijkstra_shortest_minutes(
    weighted_graph, "A", "F"
)

print(hop_path)        # ['A', 'B', 'D', 'F']
print(len(hop_path)-1) # 3 edges
print(sorted(reachable))  # ['A', 'B', 'C', 'D', 'E', 'F']
print(best_minutes)    # 7
print(weighted_path)   # ['A', 'C', 'D', 'F']
~~~

### 9.1. Why Track `parent`?

Algorithms can compute **distances to the goal**, yet users want the **sequence of buildings to traverse**. When first discovering v in BFS or improving a distance in Dijkstra, set `parent[v] = u` to record how v was reached.

To build the path from A to F, walk backward via `parent` up to A (whose parent is `None`), then reverse. Setting `None` as the start vertex's parent gives a clean stopping marker.

**When unreachable**, the target has no parent entry and we return an explicit unreachable result; never index `parent[goal]` if that key does not exist.

### 9.2. Why Must Dijkstra Skip Stale Heap Entries?

Suppose we first find a 10-minute path to E, then later find a better 7-minute path. A simple min-heap can hold **both `(10, E)` and `(7, E)`**. Checking:

~~~python
if minutes != dist.get(u):
    continue
~~~

discards entries that **no longer match the best known distance**, avoiding wasted work. This is standard when the heap library lacks an in-place *decrease-key* operation.

### 9.3. Input Data Contract

In this lesson, examples require:

- Vertex labels are unique strings present as keys in the adjacency dictionary.
- Weights are **non-negative integers**.
- Every referenced vertex is declared in the dictionary, including isolated vertices with empty lists.
- Undirected graphs are entered symmetrically in both directions.

`validate_weighted_graph` checks referenced vertices and weights for Dijkstra, yet **does not automatically verify symmetry**. If symmetry must be enforced for undirected graphs, either cross-check reverse edges and weights or accept an **undirected edge list** and generate both directions via one unified helper.

## 10. Verifying Correctness with Invariants

An algorithm is not right merely because it matches one example. Understand **what stays true during execution** and why that yields the right answer.

### 10.1. BFS: Layer Invariant

While BFS runs:

1. Every vertex in `parent` has a **valid path** from start to it.
2. Each vertex is enqueued **at most once**, since it is marked before enqueuing.
3. Discovering v from u records a path to v **one edge longer** than the path to u.
4. The queue processes vertices in **non-decreasing hop-distance order**; thus the path recorded upon first discovery has minimum edge count.

**Initialization:** start has length 0, `parent[start] = None`, queue contains only start.

**Maintenance:** popping u sets parent u on all undiscovered neighbors and appends them to the queue. Already-discovered vertices with shorter or equal distance are never overwritten.

**Termination:** popping goal lets `parent` reconstruct a minimum-hop path. If the queue empties without finding goal, all reachable vertices were explored, so goal is unreachable.

### 10.2. DFS: Visited Invariant

In DFS:

- Each vertex is **processed** once upon first popping from the stack.
- Every vertex pushed onto the stack is either start or a neighbor of a processed vertex.
- If any reachable vertex remains unprocessed, a path from start to it must cross an edge from the explored region to the unexplored region, so DFS cannot terminate while reachable vertices remain unexplored.

Once the stack empties, `seen` equals the exact set of vertices reachable from start. Because vertices and edges are finite, processing each vertex at most once ensures termination. In Section 9's simple stack version, an unvisited vertex **may be pushed multiple times**, yet `if u in seen` ensures it is processed once.

### 10.3. Dijkstra: Correctness Relies on Non-Negative Weights

When vertex u is popped from the min-heap with a valid minimum distance:

- `dist[u]` is the cost of a valid discovered path from start to u, hence an **upper bound** on the optimal cost.
- Since u has the smallest tentative distance, assuming a strictly cheaper path exists via an unpopped vertex creates a contradiction: with non-negative remaining weights, the first unpopped vertex along that path cannot have higher tentative distance than `dist[u]` and still reach u cheaper.
- Therefore `dist[u]` equals the **optimal distance** when u is first validly popped under Dijkstra's rule.

Updates occur only when a strictly smaller total weight is found. When goal is validly popped, we return the optimal cost and reconstruct the path via `parent`.

This argument assumes a **static** graph and **non-negative** weights. If edges or weights change mid-run, use another model or recompute on a fresh snapshot.

## 11. Algorithm Complexity

Let \(V=|V|\) be vertex count and \(E=|E|\) be edge count. For undirected graphs, adjacency lists store roughly **2E entries**, staying in the same O(V + E) order.

| Algorithm / Representation | Typical Time | Auxiliary Space | Purpose |
| --- | --- | --- | --- |
| BFS with adjacency list | O(V + E) | O(V) | Traversal, fewest-hop paths |
| DFS with adjacency list | O(V + E) | O(V + E) for stack version allowing duplicate pushes | Traversal / reachability |
| Recursive DFS marking on entry | O(V + E) | O(V) for visited and call stack | Traversal / exploration |
| Dijkstra with min-heap holding stale entries | O((V + E) log(V + E)) | O(V + E) worst-case with stale heap entries | Minimum non-negative weight paths |
| BFS with adjacency matrix | O(V²) | O(V) for queue/parent; input matrix O(V²) | Scanning neighbors checks full row |

Notes on these bounds for the specific implementations:

- BFS marks upon discovery: each vertex is enqueued at most once and each adjacency list scanned once.
- Section 9's stack DFS can **push duplicates** before popping, yet total pushes are bounded by explored edges; time stays O(V + E) while stack space can reach O(E).
- Dijkstra with lazy deletion pushes an entry per relaxation, so heap size can reach O(E). O((V + E) log(V + E)) is safe for this version; texts often write O((V + E) log V) under simple-graph and decrease-key/deduplication assumptions.
- When only concerned with the reachable subgraph from start, bounds can be expressed in **actually visited vertices and edges** rather than the entire graph.

**Do not confuse computational complexity with map minutes.** Dijkstra may execute more CPU steps than BFS yet give the user a route with fewer minutes.

## 12. Unreachable Targets, Isolated Vertices, and Bad Data

### 12.1. Target Exists Yet Is Unreachable

Add an **edgeless** vertex `G` to the graph:

~~~python
with_isolated = {
    **unweighted_graph,
    "G": [],
}
assert bfs_shortest_hops(with_isolated, "A", "G") is None
assert "G" not in dfs_reachable(with_isolated, "A")

weighted_with_isolated = {
    **weighted_graph,
    "G": [],
}
assert dijkstra_shortest_minutes(
    weighted_with_isolated, "A", "G"
) == (None, None)
~~~

Here `G` is a **valid vertex that is unreachable**. Contrast this with looking up `H` when `H` is absent from the vertex set: the code explicitly raises an **input error** instead of returning `None`.

### 12.2. Start Equals Goal

When `start == goal` for a valid vertex, the path is a **single vertex**, with 0 edges and cost 0:

~~~python
assert bfs_shortest_hops(unweighted_graph, "A", "A") == ["A"]
assert dijkstra_shortest_minutes(
    weighted_graph, "A", "A"
) == (0, ["A"])
~~~

### 12.3. Cycles and Tied Optimal Paths

Cycles never cause finite-graph BFS/DFS/Dijkstra with these structures to loop forever. However, if asked to **enumerate all paths** in a cyclic graph, distinguish **simple** paths from walks allowing revisits, otherwise paths can be infinite.

When multiple optimal paths tie in weight, a single `parent` table keeps **one** path. Returning *all optimal paths* requires storing lists of optimal predecessors and assessing potential exponential output size.

### 12.4. Malformed Data

Common modeling and data-entry errors:

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Missing reverse edge in undirected graph | Two-way path becomes one-way | Generate both adjacency entries from one undirected edge list |
| Adding reverse edge to directed graph | Creates illegal route | Preserve original edge orientation |
| Running Dijkstra with negative weights | Breaks correctness proof | Validate weights and switch algorithm |
| Using 0 to mean no edge | Drops valid zero-weight edges | Use a distinct missing-edge sentinel |
| Referencing non-existent neighbor | Key lookup crash | Validate vertex set before traversing |
| Marking visited too late in BFS | Multiple enqueues, inconsistent parents | Mark when enqueuing |
| Omitting `parent` when paths are needed | Returns only distance | Save predecessor on discovery/relaxation |
| Stopping Dijkstra when goal is pushed | Can return suboptimal path | Stop when goal is popped with valid distance |
| No tie-breaking rule specified | Runs return different tied paths | Define deterministic output policy |

## 13. When to Use Which Algorithm?

Different graph problems require different algorithms. There is no “single best pathfinding algorithm” for all objectives.

| Need | Model / Algorithm to Consider | Important Condition |
| --- | --- | --- |
| Is t reachable from s? | BFS or DFS | Accurate edge directions and vertex set |
| Fewest hops | BFS | All edges have equal unit hop cost |
| Minimum total weight | Dijkstra | All edge weights non-negative |
| Weights may be negative | Bellman–Ford with negative-cycle check | Negative cycles may prevent finite optimal paths |
| Weights only 0 or 1 | 0–1 BFS | Requires a deque and accurate distance updates |
| Repeated queries across many pairs | Consider precomputing distances or indexing | Depends on graph size and update rate |
| Courses ordered by prerequisites | Topological sort on DAG | Impossible if prerequisite cycles exist |
| Finding connected groups | DFS/BFS for undirected graphs | Directed graphs require strong vs. weak definitions |
| Minimum cost connecting all vertices | Minimum spanning tree (MST), e.g., Kruskal/Prim | **Different** from single-source/pair shortest paths |
| Fast routing on large maps with goal heuristic | A* with suitable heuristic | Optimality depends on heuristic properties and implementation |

### 13.1. Negative Weights and Negative Cycles

A single negative edge does not make shortest paths meaningless. However, if a **negative-weight cycle** is reachable from start and can reach goal, repeating that cycle lowers total cost without bound. Then **no finite optimal walk exists from start to goal**.

Bellman–Ford handles negative edges and detects negative cycles **reachable from the source**; for a specific destination, also check whether a negative cycle affects paths reaching that destination.

### 13.2. Directed Dependency Graphs and Topological Sort

Suppose course A is a prerequisite for B, and B for C:

~~~mermaid
flowchart LR
    A["Intro to Programming"] --> B["Data Structures"]
    B --> C["Algorithm Design"]
    A --> D["Discrete Math"]
    D --> C
~~~

Edge u → v means **u must be taken before v**. This graph requires a **topological order** placing every edge's start before its end. Dijkstra cannot substitute for topological sort because the objective is not minimum edge-weight sum.

If a cycle exists—“A requires B, B requires C, C requires A”—no valid topological order exists. Cycle detection validates prerequisite data quality.

## 14. From In-Memory Graphs to Real-World Systems

### 14.1. Road Maps and Time-Dependent Travel

A realistic routing model may need:

- **Vertices** as intersections, gates, or transit stops rather than building names.
- **Directed edges** for one-way roads.
- **Time-dependent weights**: rush hours, bus schedules, opening hours.
- **Turn restrictions**, disallowed sequences, vehicle limits, or accessibility constraints.

For example, a forbidden left turn cannot be expressed solely by “which road exists” if legality depends on **the immediately preceding edge**. You may need an expanded state graph where vertices encode **location plus incoming direction**, not location alone.

Static non-negative Dijkstra cannot automatically solve every time-dependent routing problem. Define **departure time, waiting rules, FIFO property, arrival time**, and select an algorithm matching those semantics.

### 14.2. Computer Networks

Routers map to vertices and links to edges. Weights relate to latency, hop counts, or routing metrics:

- BFS models **fewest hops** when all links count equally.
- Dijkstra models **lowest total routing cost** with non-negative weights.
- When topology changes, routing tables must be **updated**, as paths computed on stale snapshots may fail.

In live networks, packet forwarding also depends on queues, congestion, and routing policies; an optimal static-graph path does not guarantee lowest live latency at every instant.

### 14.3. Services and Software Dependencies

Microservices form a directed graph: A calls B, B calls C. Traversing from A finds **downstream services impacted** if a dependency degrades, or checks dependency paths to critical systems.

However, “A has a dependency path to C” shows **potential reachability in the static model**, not proof that every call to A invokes C. Edges may trigger conditionally by feature flags, config, inputs, or versions.

### 14.4. Databases and Graph Queries

Vertices and edges can live in relational tables:

~~~sql
-- Minimal model for directed edges.
CREATE TABLE edges (
    source_id VARCHAR(50) NOT NULL,
    target_id VARCHAR(50) NOT NULL,
    minutes INTEGER NOT NULL
);

-- Direct neighbors of vertex A.
SELECT target_id, minutes
FROM edges
WHERE source_id = 'A'
ORDER BY target_id;
~~~

This table stores **directed edges**. Representing an undirected graph requires storing both directions or querying symmetrically. Production schemas also need keys/constraints and indexes to prevent duplicate edges, dangling vertices, or invalid weights; this SQL merely illustrates representation, not a complete production schema.

Some DBMSs support recursive queries or native graph engines. Deciding where to store and run shortest-path queries (application memory vs. database) depends on graph scale, update rate, and DBMS capabilities.

### 14.5. Operating Systems and Resources

Large graphs require millions of adjacency entries, queues, heaps, or visited sets. The OS allocates and manages RAM, and graphs may stream from disk or network. An O(V + E) algorithm can still consume substantial resources when V and E are huge.

Never conclude “BFS is linear so it runs instantly.” Estimate **data size**, **storage format**, **peak memory**, **I/O cost**, and **latency budgets** in the real system.

## 15. Testing: Small Inputs That Still Expose Subtle Bugs

A solid test suite checks **inputs, outputs, path validity, and total weights**, not merely whether a non-empty list came back.

### 15.1. Test Case Table

| Test Case | Model / Input | Expected Result |
| --- | --- | --- |
| Sample BFS | A → F, unweighted | A–B–D–F, 3 edges under documented neighbor order |
| Sample Dijkstra | A → F, minute weights | 7 minutes, path A–C–D–F |
| Start = goal | A → A | [A], 0 edges / 0 minutes |
| Isolated target | A → G where G exists with no edges | No path |
| Non-existent vertex | A → H where H is not in graph | Input error raised |
| Cyclic graph | A–B–D–C–A | Terminates without infinite loop |
| Tied fewest-hop paths | A–B–D–F and A–C–D–F | BFS returns one path per neighbor order |
| Zero-weight edge | E.g., edge X–Y has 0 minutes | Dijkstra handles cleanly |
| Negative weight | Graph contains weight -2 | Illustrative Dijkstra rejects it |
| Missing reverse edge | Only A → B stored for two-way walk | Fix model or verify symmetry |

### 15.2. Python Verification Tests

These assertions can run **right after Section 9's code**:

~~~python
assert bfs_shortest_hops(unweighted_graph, "A", "F") == [
    "A", "B", "D", "F"
]
assert dfs_reachable(unweighted_graph, "A") == {
    "A", "B", "C", "D", "E", "F"
}
assert dijkstra_shortest_minutes(
    weighted_graph, "A", "F"
) == (7, ["A", "C", "D", "F"])

assert bfs_shortest_hops(unweighted_graph, "A", "A") == ["A"]
assert dijkstra_shortest_minutes(
    weighted_graph, "A", "A"
) == (0, ["A"])

isolated_u = {**unweighted_graph, "G": []}
isolated_w = {**weighted_graph, "G": []}
assert bfs_shortest_hops(isolated_u, "A", "G") is None
assert dijkstra_shortest_minutes(
    isolated_w, "A", "G"
) == (None, None)

bad_weighted = {"A": [("B", -2)], "B": []}
try:
    dijkstra_shortest_minutes(bad_weighted, "A", "B")
except ValueError:
    pass
else:
    raise AssertionError("Must reject negative weights")
~~~

These test snippets are included for learner practice; listing them in documentation **does not imply they were executed inside a project pipeline**.

### 15.3. Properties to Verify

Beyond fixed examples, verify:

1. Returned path starts at `start` and ends at `goal`.
2. Every consecutive vertex pair in the path has a **valid edge in the permitted direction**.
3. Total weight summed over actual edges equals the returned cost.
4. BFS finds a minimum-edge-count path when the graph is unweighted.
5. Dijkstra never returns a higher total cost than another known valid path under non-negative weights.
6. When unreachable, outputs clearly indicate no path rather than crashing on incomplete parent maps.
7. Output does not accidentally depend on arbitrary order when a **deterministic path** is required: publish tie-breaking rules if multiple optima exist.

Note: checking property 5 against **a few known paths** does not prove general optimality. Optimality comes from **algorithmic proof** or cross-checking against an independent oracle, such as enumerating all simple paths on tiny graphs.

## 16. Common Graph Algorithm Design Mistakes

| Mistake | Scenario | Fix |
| --- | --- | --- |
| Using BFS for fastest path when edge times differ | 3-edge path takes 11 min instead of 7 | Use Dijkstra with non-negative weights |
| Using DFS and claiming fewest hops | DFS explores deep detours | Use BFS for fewest edges |
| Failing to mark visited | Loops or repeats on cycles | Maintain visited/seen or parent set |
| Marking BFS visited on pop instead of enqueue | Same neighbor enqueued many times, overwriting parents | Mark on discovery/enqueue |
| Confusing directed and undirected edges | One-way street traversed backward | Specify edge direction and validate representation |
| Confusing hop count with total weight | Right 3 hops, wrong 7 minutes | Clarify objective function and units |
| Running Dijkstra on negative edges | Greedy finalization fails | Validate weights, switch algorithms |
| Routing on live-mutating data without snapshot | Path uses closed walkway mid-query | Snapshot graph version or recompute |
| Omitting isolated vertices | Cannot tell “exists but unreachable” from invalid input | Represent full vertex set including empty lists |
| Returning one path when all ties are requested | Drops equal-cost alternatives | Define output contract and enumeration logic |
| Using n×n matrix for huge sparse graphs | Wastes O(V²) memory | Switch to adjacency lists |
| Ignoring real-world state constraints | Wait times, forbidden turns ignored | Expand state model and pick fitting algorithm |

## 17. Applied Exercises

### Exercise 1 — Modeling Relationships

A school offers five courses A, B, C, D, E. A is prerequisite for B and C; B is prerequisite for D; both C and D are prerequisites for E. Identify **vertices** and **directed edges**, draw the graph, and answer whether a student can enroll in E before D. Why must this use directed relationships?

### Exercise 2 — Writing an Adjacency List

Using the eight campus walkways from Section 2, write out the **undirected adjacency list** and count total neighbor entries stored. Explain why eight undirected edges create **16 adjacency entries** with no self-loops when stored symmetrically.

### Exercise 3 — Simulating BFS

Using Section 5's neighbor order, trace queue contents after every BFS turn starting from A. At the moment F is discovered, what is F's parent? Reconstruct the path from F back to A.

### Exercise 4 — Why Doesn't BFS Pick the Fastest Route?

Compare A → B → D → F and A → C → D → F by **edge count** and **minutes**. If the goal is fewest walkway transitions, which algorithm fits? If the goal is fewest minutes, which fits?

### Exercise 5 — Dijkstra Distance Table

From A, compute optimal distances to B, C, D, E, F. Trace Dijkstra's update order and identify predecessors along the optimal path to F.

*Reference hint:* \(\operatorname{dist}[B]=4\), \(\operatorname{dist}[C]=2\), \(\operatorname{dist}[D]=5\), \(\operatorname{dist}[E]=7\), \(\operatorname{dist}[F]=7\).

### Exercise 6 — Directed Graph

Suppose walkway D → F becomes one-way, disallowing F → D. Update the adjacency list accordingly. Using BFS from F to A, is there still a path? If so, name one valid path and explain why edge F → D cannot be used.

*Hint:* F can still reach A via F → E → B → A if remaining walkways stay two-way.

### Exercise 7 — Isolated Vertex

Add isolated vertex G with no edges. Contrast algorithm outputs for `A → G`, `G → G`, and `A → H` when H does not exist. Why distinguish “unreachable” from “invalid input”?

### Exercise 8 — Multi-Criteria Optimization

If the campus wants **minimum total minutes first**, and **fewest hops among equal-minute paths**, explain why plain Dijkstra comparing only total minutes is insufficient. Propose lexicographically comparing `(total_minutes, hop_count)`.

### Exercise 9 — Cycles and DFS

In directed graph A → B, B → C, C → A, explain why DFS needs an “in-progress / currently exploring” state to detect cycles. Does an edge from u to an already-finished vertex always form a cycle?

### Exercise 10 — Complexity

A network has 1,000 vertices and only 2,000 edges. Compare memory order of adjacency lists vs. an adjacency matrix. Why can an adjacency matrix waste huge memory even when most pairs have no link?

### Exercise 11 — Independent Verification

On a four-vertex graph, list every **simple path** from s to t, sum each path's weights, and compare the minimum with Dijkstra. Does this verification method scale to million-vertex graphs? Why or why not?

### Exercise 12 — Real-World System Scenario

A delivery service fetches road maps via API where each edge has hourly predicted travel times. List at least five assumptions that must appear in the specification before routing drivers. Distinguish assumptions about **data**, **algorithms**, **time**, and **traffic constraints**.

## 18. Pre-Delivery Checklist for a Graph Problem

1. **What are vertices?** Entities, locations, states, or composite configurations?
2. **What are edges?** Real relationships, right direction, and valid conditions?
3. **What do weights measure?** Units, valid domain, possible negatives/zeros, or time-variance?
4. **What is the objective?** Reachability, fewest hops, least time, all paths, or another goal?
5. **Is the full vertex set declared?** Including isolated vertices?
6. **Which representation fits?** Edge list, adjacency list, or adjacency matrix; scale of V and E?
7. **Does the algorithm match assumptions?** BFS unweighted; Dijkstra non-negative weights; DFS reachability.
8. **Is traversal state complete?** Visited, queue/stack/heap, dist, and parent updated properly?
9. **Are edge cases handled?** start = goal, unreachable, missing vertex, cycles, ties?
10. **Is there a correctness rationale?** Invariants, layer property, or greedy safety?
11. **Does cost fit reality?** O(V + E), heap overhead, RAM limits, I/O, and storage?
12. **Is source data consistent?** One-way links, mutating graphs, caching, network, and database?
13. **Are tests cross-checked?** Hand-solved small graph, path validity, total weight, unreachable case?

## Key Takeaways

- **Graphs** model relationships using **vertices** and **edges**. Choosing **directed vs. undirected** and **weights** is a core design decision, not decoration.
- **Adjacency lists** suit sparse graphs and make neighbor iteration fast; **adjacency matrices** give O(1) edge checks at O(V²) memory cost.
- **BFS** uses a queue and yields **fewest-edge paths** in unweighted graphs; **DFS** uses recursion/stack for reachability without guaranteeing fewest edges.
- **Dijkstra** uses edge relaxation and a min-heap to find **minimum total weight when weights are non-negative**. Never apply it blindly with negative edges.
- **Visited** prevents duplicate work and infinite cycling; **parent** reconstructs paths; **dist** tracks best known cost.
- Core traversals run in **O(V + E)** or near-linear time in V and E with fitting structures, yet real costs still involve memory, I/O, networking, and data scale.
- A valid graph path is useful only when the graph accurately reflects **real movement rules, states, time, and operational constraints**.

**Self-check question:** When two apps share the A–F campus walkway network, yet one minimizes **hop count** and the other minimizes **total minutes**, why can they return two different paths, and what should you verify to confirm each app solves its own problem correctly?
