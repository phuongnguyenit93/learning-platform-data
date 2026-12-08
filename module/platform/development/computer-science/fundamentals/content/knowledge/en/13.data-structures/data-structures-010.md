# Representing Graphs Using Adjacency Lists or Adjacency Matrices

A computer network links devices together; a social app stores follower relationships; a software build tool manages package dependencies; a navigation system models roads connecting locations. Despite differing data, they share a common model: a **graph**, consisting of **vertices** and **edges**.

Understanding graphs is not enough to write efficient programs. The same graph can be stored as an **adjacency list** or an **adjacency matrix**. Both representations encode the exact same vertices and edges, yet differ in memory usage, edge-check speed, neighbor-iteration speed, edge/vertex updates, and algorithm implementation.

This lesson belongs to the **Data Structures** chapter of computer science fundamentals. We move from mathematical notation to in-memory representations, Python implementations, consistency proofs, complexity, and applications across networks, operating systems, and databases. The goal is **choosing the representation matching the required operations**, rather than merely memorizing that one uses \(O(V+E)\) and the other \(O(V^2)\).

## 1. Modeling the Graph Before Choosing a Storage Structure

### 1.1. Vertices, Edges, and Graph Types

A graph can be written:

\[
G=(V,E),
\]

where:

- \(V\): set of **vertices** (or *nodes*), representing entities.
- \(E\): set of **edges**, representing relationships or connections.

In an **undirected simple graph**, an edge connecting \(u,v\) is written \(\{u,v\}\). Order does not matter: \(\{u,v\}=\{v,u\}\). Under our "simple" convention here, there are no parallel duplicate edges between the same pair of vertices and no self-loops (edges from a vertex to itself).

In a **directed graph** (digraph), an arc is an ordered pair \((u,v)\) or \(u\to v\). Arc \(u\to v\) does not imply \(v\to u\); each direction can exist independently. For instance, A following B does not mean B follows A.

Beyond these two basic types, there are also:

- **Weighted graphs:** each edge carries a value such as distance, fee, duration, or capacity.
- **Multigraphs:** multiple edges may exist between the same pair of vertices.
- **Graphs allowing self-loops:** edges \(u\to u\) or \(\{u,u\}\), depending on graph type.
- **Bipartite graphs, DAGs, connected graphs:** properties affecting algorithms without dictating a single storage structure.

**Before allocating data**, clarify whether the graph is directed, whether parallel edges and self-loops are permitted, what type weights have, how vertices are identified, and whether edges carry metadata. Skipping these questions risks choosing a representation that **loses information**.

### 1.2. Size Notation

Let:

\[
n=|V|,\qquad m=|E|.
\]

We may also use \(V\) and \(E\) to denote the **counts** of vertices and edges inside complexity expressions such as \(O(V+E)\); context indicates whether sets or cardinalities are meant.

For an undirected simple graph without self-loops:

\[
0\leq m\leq\binom n2=\frac{n(n-1)}2.
\]

For a directed simple graph without self-loops:

\[
0\leq m\leq n(n-1).
\]

A **sparse** graph has relatively few edges compared to the maximum possible pairs; a **dense** graph has many edges, often modeled as \(m=\Theta(n^2)\). "Sparse/dense" describes density; there is no single universal percentage threshold where one representation always beats the other.

### 1.3. Neighbors and Vertex Degree

For an undirected graph, the neighborhood of \(u\) is:

\[
N(u)=\{v\in V\mid\{u,v\}\in E\}.
\]

The degree \(\deg(u)=|N(u)|\) for an undirected simple graph without self-loops. **Handshaking lemma**:

\[
\sum_{u\in V}\deg(u)=2m.
\]

Each undirected edge between two distinct vertices contributes once to the degree at each endpoint. For directed graphs, distinguish:

- **Out-degree** \(\deg^+(u)\): number of arcs leaving u.
- **In-degree** \(\deg^-(u)\): number of arcs entering u.

Without duplicate arcs, out-degree also equals the count of outgoing neighbors. With self-loops or multigraphs, state degree conventions explicitly; under the standard definition, an undirected self-loop contributes **2** to degree.

## 2. Running Example: Five Vertices and Four Edges

We use an **undirected, simple, unweighted** graph:

\[
V=\{A,B,C,D,E\},
\]

\[
E=\bigl\{\{A,B\},\{A,C\},\{B,C\},\{C,D\}\bigr\}.
\]

Diagram:

~~~text
     A -------- B          E
      \        /           (isolated)
       \      /
          C
          |
          |
          D
~~~

Vertex E is **isolated**: it has no incident edges. D still belongs to the graph even with only one neighbor C. Diagrams are visual aids; when storing the graph, ensure E is not dropped merely because it never appears in an edge list.

Neighborhoods:

| Vertex u | N(u) | Degree |
| --- | --- | ---: |
| A | {B, C} | 2 |
| B | {A, C} | 2 |
| C | {A, B, D} | 3 |
| D | {C} | 1 |
| E | {} | 0 |

Sum of degrees equals \(2+2+3+1+0=8=2\cdot4\), matching \(m=4\).

The **path** A → C → D has two edges. E has no path to A in this graph. Below, both the adjacency list and adjacency matrix must encode **this exact graph**, adding or omitting nothing.

## 3. Adjacency List: Storing Each Vertex's Neighbors

### 3.1. Idea

An **adjacency list** stores, for each vertex u, the set or sequence of vertices adjacent to u. Abstract notation:

\[
Adj[u]=\text{list of }v\text{ adjacent to }u.
\]

For the example in Section 2:

~~~text
A: [B, C]
B: [A, C]
C: [A, B, D]
D: [C]
E: []
~~~

Every vertex gets an entry, **including E with an empty list**. For an undirected edge \(\{A,B\}\), B appears in `Adj[A]` and A appears in `Adj[B]`. For a directed arc A → B, B normally appears only in `Adj[A]` when maintaining an **outgoing adjacency list**.

Do not confuse an *adjacency list* with an *edge list* containing just edge pairs:

~~~text
Edge list: (A,B), (A,C), (B,C), (C,D)
~~~

An edge list is straightforward, yet asking "which vertices border C?" may require scanning all edges unless an auxiliary index is built. An adjacency list groups edges by source vertex upfront.

### 3.2. Python Representations

With string vertex labels:

~~~python
adj = {
    "A": ["B", "C"],
    "B": ["A", "C"],
    "C": ["A", "B", "D"],
    "D": ["C"],
    "E": [],
}

assert adj["C"] == ["A", "B", "D"]
assert adj["E"] == []
assert "B" in adj["A"]
~~~

This is a **dictionary mapping each vertex to its neighbor list**. In Python, labels serve as dict keys; correctness does not require single-letter names. Elsewhere, integers 0 through n−1 can serve as vertex IDs using an **array of lists**:

~~~python
adj_indexed = [
    [1, 2],     # 0 (A) neighbors 1,2
    [0, 2],     # 1 (B) neighbors 0,2
    [0, 1, 3],  # 2 (C) neighbors 0,1,3
    [2],        # 3 (D) neighbors 2
    [],         # 4 (E) isolated
]
~~~

An array of lists works well when vertices are numbered densely. If IDs are sparse like 1001, 9002, 500000, sizing an array up to the largest ID **wastes memory**; map external IDs to dense indices or use a dictionary/map structure instead.

### 3.3. Lists, Sets, and Dictionaries as Variants

The term "adjacency list" describes **per-vertex grouping**, without forcing the exact `list` type of any language:

~~~python
adj_as_sets = {
    "A": {"B", "C"},
    "B": {"A", "C"},
    "C": {"A", "B", "D"},
    "D": {"C"},
    "E": set(),
}
~~~

A neighbor set checks edge existence in **expected** near-\(O(1)\) time under suitable hashing, versus \(O(\deg(u))\) for linear scans in an unindexed list. However, sets do not keep a fixed algorithmic neighbor order, cannot trivially hold parallel duplicate edges, and incur hash-table memory overhead.

For weighted graphs, a dictionary mapping neighbors to weights can be convenient:

~~~python
weighted_adj = {
    "A": {"B": 5, "C": 0},
    "B": {"A": 5},
    "C": {"A": 0},
}
~~~

This represents an undirected graph with edges AB of weight 5 and AC of weight **0**. Weight 0 **is a valid weight**, not a "no edge" marker. A single-value dictionary per vertex pair cannot represent **parallel edges with distinct weights** without expanding the value structure.

### 3.4. Memory of an Adjacency List

For an undirected simple graph with n vertices and m edges, we store:

- n entries for the vertices (or n lists, including empty ones);
- 2m neighbor entries (each edge appears at both endpoints).

The primary storage entries scale as:

\[
n+2m\in\Theta(n+m).
\]

For a directed graph storing only outgoing lists, there are exactly m neighbor entries, still \(\Theta(n+m)\).

**This counts logical entries at an abstract level.** In Python, dicts, lists, sets, string objects, pointers, and spare capacity carry substantial constant overhead. With large vertex labels or rich edge metadata, actual byte usage can differ greatly from \(n+2m\).

### 3.5. Advantages and Limitations

**Advantages:** saves memory on sparse graphs, iterates actual neighbors quickly proportional to degree, and fits BFS/DFS and edge-scanning algorithms well.

**Limitations:** with plain lists, checking edge u–v scans u's neighbors; neighbor order depends on insertion order unless normalized; and one must manage duplicate edges, isolated vertices, and bidirectional consistency for undirected graphs.

An adjacency list can store richer entries than bare neighbor names—such as `(target, weight, relation_type, edge_id)`—subject to the graph specification.

## 4. Adjacency Matrix: Storing Information for Every Pair of Vertices

### 4.1. Idea and Index Ordering

Given n vertices in a fixed order \(v_0,\ldots,v_{n-1}\), an **adjacency matrix** is an \(n\times n\) table. For an unweighted simple graph:

\[
M[i][j]=
\begin{cases}
1,&\text{if there is an edge from }v_i\text{ to }v_j,\\
0,&\text{if there is no such edge}.
\end{cases}
\]

In an undirected graph, an edge between distinct vertices goes both ways, so:

\[
M[i][j]=M[j][i].
\]

An undirected unweighted matrix is **symmetric**. Without self-loops, diagonal entries \(M[i][i]\) are 0. For directed graphs, the matrix **need not be symmetric**.

### 4.2. Matrix for the Five-Vertex Example

Choose index ordering:

~~~text
0=A, 1=B, 2=C, 3=D, 4=E
~~~

Matrix:

|     | A | B | C | D | E |
| --- | ---: | ---: | ---: | ---: | ---: |
| **A** | 0 | 1 | 1 | 0 | 0 |
| **B** | 1 | 0 | 1 | 0 | 0 |
| **C** | 1 | 1 | 0 | 1 | 0 |
| **D** | 0 | 0 | 1 | 0 | 0 |
| **E** | 0 | 0 | 0 | 0 | 0 |

In Python:

~~~python
vertices = ["A", "B", "C", "D", "E"]
matrix = [
    [0, 1, 1, 0, 0],
    [1, 0, 1, 0, 0],
    [1, 1, 0, 1, 0],
    [0, 0, 1, 0, 0],
    [0, 0, 0, 0, 0],
]

index = {v: i for i, v in enumerate(vertices)}

assert matrix[index["A"]][index["C"]] == 1
assert matrix[index["B"]][index["D"]] == 0
assert matrix[index["E"]] == [0, 0, 0, 0, 0]
~~~

**A matrix does not retain names A, B, C, D, E on its own.** The program must maintain the **vertex order** or label → index mapping. Reordering `vertices` without permuting corresponding rows and columns misassigns matrix entries to the wrong entities.

### 4.3. Degrees and Edge Count from a Matrix

For an undirected simple graph without self-loops:

\[
\deg(v_i)=\sum_{j=0}^{n-1}M[i][j].
\]

And:

\[
m=\frac12\sum_{i=0}^{n-1}\sum_{j=0}^{n-1}M[i][j].
\]

In our example, the sum of all cells is 8, giving 4 edges. Dividing by two is necessary because each non-loop undirected edge is counted twice. For a directed simple graph, the sum of all cells equals **m**, without dividing by two:

\[
\deg^+(v_i)=\sum_jM[i][j],\qquad
\deg^-(v_j)=\sum_iM[i][j].
\]

These formulas apply to binary matrices indicating **arc presence**; weighted matrices cannot sum weights to compute degrees this way.

### 4.4. Memory and Access

A full matrix has n rows of n slots each:

\[
\Theta(n^2)\text{ storage slots}.
\]

This holds even when m=0; every vertex pair gets a cell. When m is near \(n^2\), the footprint may be reasonable; for sparse graphs with large n, the matrix wastes vast cells marking "no edge."

Given valid indices i, j, checking `M[i][j]` is direct \(O(1)\) access in the array model. Yet to **list all neighbors of `v_i`**, one must scan an entire row of n slots, costing \(O(n)\), even if the vertex has only one neighbor.

Adding or removing **one edge** in a fixed-size n matrix takes one or two assignments, \(O(1)\). Adding a **new vertex**, however, requires extending rows and adding a column, taking \(\Theta(n)\) writes if rows grow individually, or \(\Theta(n^2)\) copies if the matrix lives in one contiguous \(n\times n\) block reallocated to \((n+1)\times(n+1)\). Distinguish **abstract cost** from **concrete memory layout**.

### 4.5. Numeric Matrices Do Not Always Suit Weights

In an unweighted matrix, 0 usually means **no edge**. In a weighted graph, **a weight-0 edge is valid** (e.g., a free transition). You cannot reuse `0` for both "no edge" and "edge of weight 0" without extra information.

A clear Python representation uses `None` when no edge exists:

~~~python
weighted_vertices = ["A", "B", "C"]
weighted_matrix = [
    [None, 5,    0],
    [5,    None, None],
    [0,    None, None],
]

assert weighted_matrix[0][2] == 0      # Edge AC has weight 0.
assert weighted_matrix[1][2] is None  # No edge BC.
~~~

Some shortest-path algorithms use \(+\infty\) for "no edge," though one must handle numeric types, arithmetic on infinity, and special inputs. **Never pick an arbitrary sentinel that could collide with valid weights.**

## 5. Converting Between Adjacency Lists and Adjacency Matrices

To compare both representations fairly, they must encode the **exact same vertex and edge sets**. Below is Python code for **undirected, simple, loopless, unweighted graphs**, preserving isolated vertices and rejecting edges referencing missing vertices.

### 5.1. Building an Adjacency List from an Edge List

~~~python
def build_adjacency_list(
    vertices: list[str],
    edges: list[tuple[str, str]],
) -> dict[str, set[str]]:
    if len(vertices) != len(set(vertices)):
        raise ValueError("Vertex labels must be unique")

    adj = {vertex: set() for vertex in vertices}

    for u, v in edges:
        if u not in adj or v not in adj:
            raise ValueError("Edge references non-existent vertex")
        if u == v:
            raise ValueError("Example simple graph forbids self-loops")

        # Set deduplicates edges if source list contains repeats.
        adj[u].add(v)
        adj[v].add(u)

    return adj


vertices = ["A", "B", "C", "D", "E"]
edges = [
    ("A", "B"),
    ("A", "C"),
    ("B", "C"),
    ("C", "D"),
]

adj = build_adjacency_list(vertices, edges)
assert adj["A"] == {"B", "C"}
assert adj["C"] == {"A", "B", "D"}
assert adj["E"] == set()
~~~

Using a set for neighbors suits simple graphs by preventing duplicate neighbors. **However, it silently drops parallel edges** if source data is actually a multigraph. If duplicate edges indicate dirty data that must error, check membership before adding to the set.

### 5.2. Creating a Matrix from an Adjacency List

~~~python
def adjacency_list_to_matrix(
    vertices: list[str],
    adj: dict[str, set[str]],
) -> list[list[bool]]:
    if len(vertices) != len(set(vertices)):
        raise ValueError("Vertex labels must be unique")
    if set(adj) != set(vertices):
        raise ValueError("Adjacency list is missing or has extra vertices")

    index = {v: i for i, v in enumerate(vertices)}
    n = len(vertices)
    matrix = [[False] * n for _ in range(n)]

    for u in vertices:
        for v in adj[u]:
            if v not in index:
                raise ValueError("Neighbor not in V")
            if u == v:
                raise ValueError("Self-loops not allowed")

            matrix[index[u]][index[v]] = True

    for i in range(n):
        for j in range(n):
            if matrix[i][j] != matrix[j][i]:
                raise ValueError("Undirected graph must be symmetric")

    return matrix


matrix = adjacency_list_to_matrix(vertices, adj)
assert matrix[0] == [False, True, True, False, False]
assert matrix[4] == [False, False, False, False, False]
~~~

This creates **each row as an independent list** via list comprehension. A common Python bug is writing `[[False] * n] * n`, causing all rows to reference **one list** so editing one cell unintentionally alters every row.

### 5.3. Converting a Matrix Back to an Adjacency List

~~~python
def adjacency_matrix_to_list(
    vertices: list[str],
    matrix: list[list[bool]],
) -> dict[str, set[str]]:
    n = len(vertices)

    if len(vertices) != len(set(vertices)):
        raise ValueError("Vertex labels must be unique")
    if len(matrix) != n or any(len(row) != n for row in matrix):
        raise ValueError("Matrix must have size n x n")
    if any(type(value) is not bool for row in matrix for value in row):
        raise ValueError("Example matrix requires bool values")

    result = {v: set() for v in vertices}

    for i in range(n):
        if matrix[i][i]:
            raise ValueError("Self-loops not allowed")
        for j in range(n):
            if matrix[i][j] != matrix[j][i]:
                raise ValueError("Undirected matrix is not symmetric")
            if matrix[i][j]:
                result[vertices[i]].add(vertices[j])

    return result


recovered = adjacency_matrix_to_list(vertices, matrix)
assert recovered == adj
assert recovered["E"] == set()
~~~

Symmetry checking above scans \(n^2\) cells; checking only \(i<j\) avoids checking each pair twice, though both are \(O(n^2)\).

These functions use **str** labels for readability. A system can use numeric IDs or other hashable objects, provided identity and index mapping stay consistent.

### 5.4. Conversion Cost Analysis

For an adjacency list (sets or lists) with n vertices, total neighbor entries are \(O(m)\) for simple graphs. Building a **full matrix** initializes \(n^2\) cells and visits all neighbor entries:

\[
T_{\text{list}\to\text{matrix}}=\Theta(n^2+m)=\Theta(n^2)
\]

since \(m=O(n^2)\) for simple graphs. Space for the new matrix is \(\Theta(n^2)\).

Building an adjacency list from a matrix scans all cells to find present edges:

\[
T_{\text{matrix}\to\text{list}}=\Theta(n^2),
\qquad
S_{\text{result}}=\Theta(n+m).
\]

This complexity does not mean the algorithm visits n² edges: in a sparse graph, most cells indicate **no edge**.

## 6. Representation Correctness: Invariants to Preserve

Data representations also have **invariants**. Two structures are faithfully equivalent if they encode the same graph under the chosen conversion rule.

### 6.1. Equivalence Condition

For vertex ordering \(v_0,\ldots,v_{n-1}\) and an undirected simple graph, the core condition is:

\[
M[i][j]=1
\iff
v_j\in Adj[v_i]
\iff
\{v_i,v_j\}\in E.
\]

In addition, preserve:

- Every vertex in \(V\) has an entry in the adjacency list, including isolated vertices.
- Each matrix row and column corresponds to one vertex; vertex ordering stays stable.
- For every undirected edge between distinct vertices, adjacency holds in **both directions**.
- No neighbor lies outside \(V\).
- For simple graphs, each pair has an edge or not; no parallel duplicates.
- If self-loops are forbidden, \(M[i][i]=0\) and \(v_i\notin Adj[v_i]\).

### 6.2. Why Is an Undirected Graph's Matrix Symmetric?

If \(\{u,v\}\in E\), by definition of an undirected edge, u is adjacent to v and v is adjacent to u. Hence:

\[
u\in Adj[v]\iff v\in Adj[u].
\]

Thus \(M[i][j]=M[j][i]\). Conversely, any symmetric binary matrix with zero diagonal defines a simple undirected graph by taking edge \(\{v_i,v_j\}\) for each cell \(M[i][j]=1\) with \(i<j\).

This proves **lossless round-trip conversion** between both representations for this class of graphs.

### 6.3. Consistency Checks via Graph Properties

For Section 2's example:

\[
\sum_{u\in V}|Adj[u]|=8=2m,
\]

and:

\[
\sum_{i,j}M[i][j]=8=2m.
\]

If an adjacency list's total length is 7, one direction of an undirected edge was likely omitted. Still, summing to 8 **does not prove complete correctness**: one wrong edge could replace one right edge with the same sum.

A stronger check compares **every vertex pair**:

~~~python
for i, u in enumerate(vertices):
    for j, v in enumerate(vertices):
        assert matrix[i][j] == (v in adj[u])
~~~

With n vertices, checking all pairs takes \(O(n^2)\) checks; set membership is expected near-constant under standard hashing. This check is great for conversion tests, not necessarily after every edit on huge graphs.

### 6.4. Details Not Preserved Without Convention

A list-based adjacency list has **neighbor order**; a matrix has index-based vertex order. Converting list → matrix → list usually preserves only the **edge set**, not neighbor insertion order.

Algorithms like BFS may visit vertices in a **different order** if neighbor order changes. That does not make **reachability** or **shortest edge-count distances** wrong. Yet if an API promises deterministic output order, sort/normalize neighbor order or include it in the specification.

## 7. Comparing Operation Time and Memory

Consider an undirected simple graph with n vertices, m edges, no self-loops, using unsorted lists or sets for neighbors. Assume matrix index access is \(O(1)\) and dict/set operations have **expected average \(O(1)\)** cost under suitable hashing.

| Operation | Adjacency list (list) | Adjacency list (set) | Full adjacency matrix |
| --- | --- | --- | --- |
| Memory | \(\Theta(n+m)\) entries | \(O(n+m)\) entries, higher hash constant | \(\Theta(n^2)\) cells |
| List neighbors of u | \(O(\deg(u))\) | \(O(\deg(u))\) | \(O(n)\) |
| Check edge u–v | \(O(\deg(u))\) | \(O(1)\) expected | \(O(1)\) |
| Add known-new edge | \(O(1)\) amortized on append | \(O(1)\) expected | \(O(1)\) |
| Add edge avoiding duplicate | \(O(\deg(u)+\deg(v))\) checking both ends | \(O(1)\) expected for two adds | \(O(1)\) |
| Remove edge u–v | \(O(\deg(u)+\deg(v))\) | \(O(1)\) expected | \(O(1)\) |
| Full-graph BFS / DFS | \(O(n+m)\) | \(O(n+m)\) expected under hashing | \(O(n^2)\) |
| List **all** edges | \(O(n+m)\) | \(O(n+m)\) | \(O(n^2)\) |
| Add new vertex | Usually \(O(1)\) amortized to add entry | Usually \(O(1)\) expected to add entry | At least \(O(n)\) cells extended, up to \(O(n^2)\) on block realloc |
| Delete vertex & incident edges | Structure-dependent, can be \(O(n+m)\) | Structure-dependent, can be \(O(n+m)\) | Usually updates rows/cols, up to \(O(n^2)\) to rebuild |

**Notes on table conditions:**

1. If neighbor lists are **sorted**, edge checks can use binary search in \(O(\log\deg(u))\), though sorted insert/remove shifts elements.
2. In Python `list`, appending is \(O(1)\) **amortized**, not strictly constant on every call due to resizing.
3. For undirected graphs, update **both endpoints** when non-loop. For directed graphs, each outgoing arc enters only one list unless reverse in-edge lists are also kept.
4. For **bitset-compressed** matrices, total bits can be near \(n^2\) bits rather than \(n^2\) Python objects; row operations can use word-level bit parallelism. The table covers **full per-cell matrices**.
5. For graphs with arbitrary vertex labels, matrix label → index mapping needs an auxiliary structure; \(O(1)\) edge checks assume that mapping has matching cost.
6. Vertex add/delete costs depend heavily on renumbering, ID stability, memory layout, and incident edge cleanup; no single bound covers all designs.

### 7.1. Choosing by Dominant Query Pattern

If the problem frequently iterates **existing neighbors** and m is much smaller than \(n^2\), adjacency lists excel. If it continually asks **whether edge u–v exists** and n is modest, matrices offer direct access. Note that set-based adjacency lists also provide \(O(1)\) expected edge queries, so matrices are not the sole option for fast membership checks.

Analyze both **query mix** and **graph type**, not just vertex and edge counts.

### 7.2. A Scale Difference Example

Suppose n=10,000 vertices and m=20,000 undirected loopless edges.

- An adjacency list stores ~n vertex entries and 2m=40,000 neighbor entries—roughly 50,000 primary entries.
- A full matrix needs \(n^2=100,000,000\) cells, even though only 40,000 entries mark edges in the symmetric matrix.
- Ideally at 1 bit per cell, a bitset matrix needs ~100 million bits, about 12.5 MB **just for bits** (excluding auxiliary data).
- At 1 byte per cell, cell data alone is ~100 MB; with Python objects/list-of-lists, actual memory is vastly larger.

Never estimate exact RAM of a Python list-of-lists matrix by multiplying \(n^2\) by an arbitrary constant. Bitsets, typed arrays, and dynamic objects have vastly different memory constants.

## 8. BFS: Same Traversal, Different Cost by Representation

**BFS (Breadth-First Search)** explores vertices by increasing edge count from a starting vertex. In unweighted graphs, BFS computes **shortest distances by edge count** from a source to all reachable vertices.

BFS uses a **queue**, a visited set, and a way to fetch neighbors.

### 8.1. BFS on an Adjacency List

~~~python
from collections import deque


def bfs_adjacency_list(
    adj: dict[str, list[str]], start: str
) -> list[str]:
    if start not in adj:
        raise ValueError("Start vertex does not exist")

    visited = {start}
    queue = deque([start])
    order = []

    while queue:
        u = queue.popleft()
        order.append(u)

        for v in adj[u]:
            if v not in visited:
                visited.add(v)
                queue.append(v)

    return order


example_adj = {
    "A": ["B", "C"],
    "B": ["A", "C"],
    "C": ["A", "B", "D"],
    "D": ["C"],
    "E": [],
}

assert bfs_adjacency_list(example_adj, "A") == ["A", "B", "C", "D"]
assert bfs_adjacency_list(example_adj, "E") == ["E"]
~~~

Here neighbor lists are **given in fixed order**, so traversal order is deterministic. With sets, visit order could vary. BFS from A never visits E because E is isolated; that does not mean E was dropped from the vertex set.

**Analysis:** Each reachable vertex enters the queue once because it is marked upon enqueue. Each neighbor list entry of a dequeued vertex is scanned once. Running BFS across all unvisited vertices to cover the whole graph costs:

\[
T_{\mathrm{BFS,list}}\in O(n+m).
\]

For undirected graphs, each edge appears twice across lists, yet \(2m\) remains \(O(m)\). Auxiliary space for queue and visited is \(O(n)\) worst case, excluding the output list of up to n elements.

### 8.2. BFS on an Adjacency Matrix

~~~python
from collections import deque


def bfs_adjacency_matrix(
    matrix: list[list[bool]], start: int
) -> list[int]:
    n = len(matrix)
    if not 0 <= start < n:
        raise ValueError("Invalid start index")
    if any(len(row) != n for row in matrix):
        raise ValueError("Matrix is not square")

    visited = {start}
    queue = deque([start])
    order = []

    while queue:
        u = queue.popleft()
        order.append(u)

        # No direct neighbor list:
        # must inspect all n columns in row u.
        for v in range(n):
            if matrix[u][v] and v not in visited:
                visited.add(v)
                queue.append(v)

    return order


matrix_bool = adjacency_list_to_matrix(vertices, adj)
indices = bfs_adjacency_matrix(matrix_bool, 0)
assert [vertices[i] for i in indices] == ["A", "B", "C", "D"]
assert bfs_adjacency_matrix(matrix_bool, 4) == [4]
~~~

To expand one vertex u, the code scans all n cells of row u even if u has degree 1. If r vertices are reachable from start, row scans cost \(O(rn)\); worst case r=n yields \(O(n^2)\).

For **full-graph** traversal, the matrix takes \(O(n^2)\) time assuming constant-cost cell checks. BFS still computes exact reachable sets and edge-count distances; **only the cost of iterating neighbors changes**.

### 8.3. BFS Shortest Distances

To track distances, when discovering v for the first time from u, set:

\[
dist[v]=dist[u]+1.
\]

For our example starting from A:

| Vertex | dist from A |
| --- | ---: |
| A | 0 |
| B | 1 |
| C | 1 |
| D | 2 |
| E | Unreachable |

Use `None` or an explicit sentinel for E rather than defaulting distance to 0. With **unequal edge weights**, standard BFS no longer guarantees **minimum total-weight paths**, because BFS minimizes edge count only. Use an appropriate algorithm such as Dijkstra for non-negative weights or another suited method.

## 9. DFS and Connected Components

**DFS (Depth-First Search)** explores deeply along one branch before backtracking. Like BFS, DFS only needs **the neighbors of the current vertex**, so both representations work.

### 9.1. DFS with an Adjacency List

An iterative stack-based implementation:

~~~python
def dfs_adjacency_list(
    adj: dict[str, list[str]], start: str
) -> list[str]:
    if start not in adj:
        raise ValueError("Start vertex does not exist")

    visited = set()
    stack = [start]
    order = []

    while stack:
        u = stack.pop()
        if u in visited:
            continue

        visited.add(u)
        order.append(u)

        # Push in reverse order so earlier neighbors in the
        # list are popped first under LIFO.
        for v in reversed(adj[u]):
            if v not in visited:
                stack.append(v)

    return order


assert dfs_adjacency_list(example_adj, "A") == ["A", "B", "C", "D"]
assert dfs_adjacency_list(example_adj, "E") == ["E"]
~~~

Each vertex is processed the **first time it is popped unvisited**; each neighbor list is scanned once when processed. Since a vertex can be pushed multiple times before being marked upon pop, the stack can hold up to \(O(m)\) items worst case; total time remains \(O(n+m)\) with adjacency lists and expected-constant set operations.

Recursive DFS can reach \(O(n)\) call-stack depth, hitting Python's recursion limit. **Do not claim DFS always uses \(O(1)\) memory** merely because it uses few local variables.

### 9.2. Connected Components and Isolated Vertices

In an **undirected** graph, a **connected component** is a maximal vertex set in which every pair has a connecting path. In our example:

\[
\{\{A,B,C,D\},\{E\}\}.
\]

There are two components: A-B-C-D and E alone as a single-vertex component.

We can run BFS from each unvisited vertex:

~~~python
from collections import deque


def connected_components(
    adj: dict[str, list[str]],
) -> list[list[str]]:
    visited = set()
    components = []

    for start in adj:
        if start in visited:
            continue

        queue = deque([start])
        visited.add(start)
        component = []

        while queue:
            u = queue.popleft()
            component.append(u)

            for v in adj[u]:
                if v not in visited:
                    visited.add(v)
                    queue.append(v)

        components.append(component)

    return components


assert connected_components(example_adj) == [
    ["A", "B", "C", "D"],
    ["E"],
]
~~~

With adjacency lists, visiting all n vertices and 2m neighbor entries costs \(O(n+m)\). With a full matrix scanning n cells per vertex, complexity is \(O(n^2)\). Omitting vertex E from the adjacency list **silently drops a component**—a data-model bug, not a BFS logic bug.

**Note:** for directed graphs, "connected components" must specify **weakly connected** vs. **strongly connected**. The function above is for undirected graphs; never apply it unchanged to compute strongly connected components of a directed graph.

### 9.3. When Are Two Different Visit Orders Both Correct?

Depending on neighbor order, BFS from A might output A, C, B, D instead of A, B, C, D. DFS might output A, C, D, B or another order. When finding **reachable vertices**, all of these are valid.

If output requires a **deterministic traversal order**, such as for stable test snapshots, specify how neighbors or vertices are sorted. Sorting neighbors carries **additional cost**; never add it to an algorithm while leaving the unadjusted time formula unexplained.

## 10. Directed Graphs: Outgoing vs. Incoming Neighbors

Consider a directed graph:

\[
E=\{(A,B),(B,A),(B,C),(C,C)\}
\]

on \(\{A,B,C,D\}\), with arcs A→B, B→A, B→C, and **self-loop C→C**. D is isolated.

**Outgoing** adjacency list:

~~~text
A: [B]
B: [A, C]
C: [C]
D: []
~~~

Matrix ordered A, B, C, D:

|     | A | B | C | D |
| --- | ---: | ---: | ---: | ---: |
| **A** | 0 | 1 | 0 | 0 |
| **B** | 1 | 0 | 1 | 0 |
| **C** | 0 | 0 | 1 | 0 |
| **D** | 0 | 0 | 0 | 0 |

Differences from undirected graphs:

- Having arc A→B **does not require** B→A; both exist here only because both were listed.
- Each arc is stored **once** in a standard outgoing list, so total neighbor entries equal m.
- Diagonal M[C][C] is 1 due to self-loop C→C.
- A directed matrix **may happen to be symmetric** if every arc has its reverse; symmetry does not change "directed" semantics into "undirected."

### 10.1. In-Degree Differs from Out-Degree

Out-degree equals the length of the outgoing list, whereas in-degree counts arcs targeting u.

| Vertex | Out-degree | In-degree |
| --- | ---: | ---: |
| A | 1 | 1 |
| B | 2 | 1 |
| C | 1 | 2 |
| D | 0 | 0 |

Arc C→C contributes **1 to out-degree and 1 to in-degree** of C. Total out-degree = total in-degree = 4 = m.

With a matrix, summing a row gives out-degree and summing a column gives in-degree in \(O(n)\) unless cached. With outgoing-only adjacency lists, out-degree is list size, while listing **all sources with arcs into u** requires scanning other lists, potentially \(O(n+m)\). If incoming queries are frequent, also maintain a **reverse adjacency list**.

### 10.2. Reverse Adjacency Lists

~~~python
out_adj = {
    "A": ["B"],
    "B": ["A", "C"],
    "C": ["C"],
    "D": [],
}

in_adj = {u: [] for u in out_adj}
for u, neighbors in out_adj.items():
    for v in neighbors:
        in_adj[v].append(u)

assert set(in_adj["C"]) == {"B", "C"}
assert in_adj["D"] == []
~~~

Storing both outgoing and incoming lists uses **an extra \(O(n+m)\) memory** and requires keeping both synchronized when adding/removing arcs. This is a space–time trade-off, akin to adding secondary database indices for reverse lookups.

### 10.3. Directed Graphs and Traversal

BFS/DFS on an outgoing adjacency list follows **arc direction**. From C in the example above, one cannot travel backward C→B because no such arc exists; from B one can reach C. To check **weak connectivity**, treat arcs as undirected or use an undirected view. To find **strongly connected components**, use specialized algorithms like Kosaraju's or Tarjan's.

**Changing graph direction changes the problem**, not just the storage layout.

## 11. Weighted Graphs and Conventions for Missing Edges

### 11.1. Weighted Adjacency Lists

Consider a three-node network A, B, C with undirected edges A–B of weight 5 and A–C of weight 0:

~~~python
weighted_adj = {
    "A": [("B", 5), ("C", 0)],
    "B": [("A", 5)],
    "C": [("A", 0)],
}

assert ("C", 0) in weighted_adj["A"]
~~~

Each entry holds **target vertex and weight**. For simple graphs, a dictionary like `Adj[A] = {B: 5, C: 0}` works; if parallel A–B edges with distinct weights exist, a single-value dict is insufficient.

### 11.2. Weighted Matrix Using `None` for Missing Edges

~~~python
weighted_matrix = [
    [None, 5,    0],
    [5,    None, None],
    [0,    None, None],
]

assert weighted_matrix[0][2] == 0      # Edge AC has weight 0.
assert weighted_matrix[1][2] is None  # No edge BC.
~~~

The proper check is **`weighted_matrix[i][j] is not None`**, not truthiness. Writing `if weighted_matrix[i][j]` in Python skips weight-0 edges and breaks path algorithms.

### 11.3. Negative Weights and Path Algorithms

Data representations do not forbid negative weights; `-3` fits in a list or matrix just fine. However, **standard Dijkstra requires non-negative edge weights** for correctness. With negative weights, consider algorithms like Bellman–Ford when conditions hold; negative cycles raise further questions on whether finite shortest paths even exist.

Never "fix" negative weights by "clamping negatives to 0" or "dropping edges" to run Dijkstra, unless that transformation is explicitly specified and proven to preserve the desired answer.

### 11.4. Infinity in Distance Matrices

In many algorithms, a distance matrix \(D[i][j]\) starts with:

- \(D[i][i]=0\), as the empty path from a vertex to itself has total weight 0.
- \(D[i][j]=w(i,j)\) if a direct edge exists.
- \(D[i][j]=+\infty\) if no path is known yet.

**A distance matrix is not an adjacency matrix.** Zeroes on \(D\)'s diagonal do not mean weight-0 self-loops exist in the graph, and \(D[i][j]=5\) after running an algorithm may come from a multi-edge path.

When using infinity as a sentinel, watch numeric types and comparisons; arithmetic on infinity and `NaN` behave differently across languages.

## 12. Multigraphs, Parallel Edges, and Self-Loops

A **multigraph** allows multiple edges between the same two vertices—for instance, A and B linked by two distinct physical cables:

~~~text
A === line 1 === B
A === line 2 === B
~~~

With a list-based adjacency list:

~~~text
A: [B, B]
B: [A, A]
~~~

two B entries in `Adj[A]` represent **two distinct edges**, though edge IDs are needed to distinguish per-line latency, vendor, or status. Converting to a **binary matrix** `M[A][B]=1` loses the information that two edges exist.

### 12.1. Edge-Count Matrix

One way to represent a multigraph is:

\[
C[i][j]=\text{number of edges from }v_i\text{ to }v_j.
\]

For two undirected A–B edges, `C[A][B]=C[B][A]=2`. However, a count matrix **loses individual edge weights and IDs**. To store independent attributes, each matrix cell would have to hold a list/set of edge records—no longer a simple numeric matrix.

### 12.2. Self-Loops and Degree Conventions

In an undirected graph with self-loop u–u, standard degree \(\deg(u)\) increases by **2** per self-loop. If the adjacency list stores one u entry for the loop, taking `len(Adj[u])` gives the **wrong** degree under that convention; store two incidences or compute degree with a loop-aware rule.

In a binary matrix with `M[u][u]=1`, row sum does not automatically equal standard undirected degree when loops exist. Adjust the formula to match how loops are encoded; e.g., when each loop is marked by 1 on the diagonal:

\[
\deg(u)=\sum_{v\ne u}M[u][v]+2M[u][u]
\]

for an undirected graph without parallel edges.

**Lesson:** state explicitly whether a matrix/list encodes **adjacency**, **edge counts**, or **incidences**. These are not equivalent across all graph classes.

## 13. Sparse vs. Dense: When Is a Matrix Worth It?

For an undirected, simple, loopless graph, define density:

\[
\rho=\frac{2m}{n(n-1)},\qquad n\geq2.
\]

When \(\rho\) is near 0, the graph is sparse; near 1, nearly complete. For directed simple loopless graphs, denominator is \(n(n-1)\) and numerator is m. For n<2, this density formula is undefined due to division by zero; applications need a dedicated convention.

### 13.1. Comparing by Storage Slots/Entries

A full undirected matrix stores \(n^2\) cells regardless of edge count. An adjacency list stores n vertex entries and ~2m neighbor entries.

If \(m=\Theta(n)\), the adjacency list takes \(\Theta(n)\) space, while the matrix still takes \(\Theta(n^2)\).

If \(m=\Theta(n^2)\), **both** take \(\Theta(n^2)\) asymptotic storage units. Yet that does not prove equal byte footprints; lists, sets, bit matrices, typed arrays, and edge records have vastly different constants.

### 13.2. No Fixed Switching Threshold

Some cite a rule like "switch to a matrix above 50% density," which is no universal theorem. The memory crossover depends on:

- Bytes and metadata per neighbor entry.
- Whether the matrix stores bits, bytes, ints, floats, or objects.
- Whether extra weight matrices, vertex indices, label maps, or spare capacity are needed.
- Whether the app primarily **lists neighbors** or **tests edge existence**.
- Whether vertices are frequently added/removed.
- Whether data fits in RAM/cache/GPU or must be chunked.

Estimate using n, m, and measured byte sizes, then benchmark on **the exact query types and target environment**.

### 13.3. Bitset Adjacency Matrices

One variant stores each row as a **bitset**; bit 1 marks edge presence. Operations like intersecting neighborhoods \(N(u)\cap N(v)\) can use bitwise AND across many bits in parallel, accelerating certain dense-graph algorithms.

Still, for huge n and tiny m, bitsets still allocate ~\(n^2\) bits. Adjacency lists remain far more economical for sparse problems.

## 14. Adding, Removing, and Updating Dynamic Graphs

A dynamic graph can modify vertices or edges at runtime. Representation choice must factor in **update frequency and type**.

### 14.1. Updating Undirected Edges Using Sets

~~~python
def add_undirected_edge(
    adj: dict[str, set[str]], u: str, v: str
) -> None:
    if u not in adj or v not in adj:
        raise ValueError("Vertex does not exist")
    if u == v:
        raise ValueError("Self-loops not allowed")

    adj[u].add(v)
    adj[v].add(u)


def remove_undirected_edge(
    adj: dict[str, set[str]], u: str, v: str
) -> None:
    if u not in adj or v not in adj:
        raise ValueError("Vertex does not exist")
    if u == v:
        raise ValueError("Self-loops not allowed")

    # discard does not raise if edge is absent.
    adj[u].discard(v)
    adj[v].discard(u)


small = {"A": set(), "B": set(), "C": set()}
add_undirected_edge(small, "A", "B")
assert small["A"] == {"B"}
assert small["B"] == {"A"}
remove_undirected_edge(small, "A", "B")
assert small["A"] == set()
assert small["B"] == set()
~~~

Under expected \(O(1)\) hashing, each set add/discard has expected constant cost. The code checks both vertices before updating, yet in **multi-threaded** systems synchronization or transactions are still required to prevent asymmetric intermediate states from being observed.

### 14.2. Adding and Removing Vertices

In an adjacency list, adding an isolated vertex simply inserts an empty list/set entry. Removing vertex u requires deleting **incident edges** across other lists, potentially scanning many entries and ensuring u is no longer referenced.

In a matrix, adding a vertex appends a row and column; deleting a vertex removes a row/column or marks a **tombstone** for inactive vertices. Tombstones avoid immediate index shifting yet leave unused rows/columns, requiring periodic cleanup and separating logical IDs from physical indices.

### 14.3. Common Update Bugs

- Adding an undirected edge to `Adj[u]` while forgetting `Adj[v]`.
- Deleting a vertex from the key map while leaving it inside neighbor lists.
- Reordering `vertices` without reordering matrix rows/columns.
- Appending duplicate edges to lists when the spec requires a simple graph.
- Sharing one row list across multiple vertices via list multiplication.
- Allowing graph mutations during a running BFS without defining **snapshot consistency**.

If the graph mutates concurrently, specify whether each algorithm reads a fixed snapshot or tolerates live mutations. Traversing an inconsistent state may correspond to no valid graph at all.

## 15. Choosing Representations for Graph Algorithms

Many algorithms rely on abstract primitives: "iterate neighbors of u," "check edge u–v," "get weight," "iterate all vertices." The same algorithm runs on either representation, yet **each primitive's cost depends on the representation**.

### 15.1. Problem-Oriented Guide Table

| Problem or algorithm | Typically favorable structure | Reason |
| --- | --- | --- |
| BFS/DFS on sparse graphs | Adjacency list | Visits only existing edges; \(O(n+m)\) |
| Undirected connected components | Adjacency list | Full vertex/edge pass \(O(n+m)\) |
| Topological sort of a DAG | Adjacency list | Scans arcs and updates in-degrees \(O(n+m)\) |
| Dijkstra with heap and non-negative weights | Weighted adjacency list | Fits when m is modest; typically \(O((n+m)\log n)\) |
| Dijkstra selecting min via array scan | Matrix or dense-friendly structure | Achieves \(O(n^2)\), helpful on dense graphs |
| Floyd–Warshall all-pairs shortest paths | Distance matrix | DP over vertex pairs, \(O(n^3)\) time, \(O(n^2)\) space |
| Frequent edge-existence checks across pairs | Matrix or set-based adjacency list | Matrix \(O(1)\) direct; set \(O(1)\) expected |
| Neighborhood intersections on dense graphs | Bitset matrix | Bitwise AND processes many bits in parallel |
| Frequent edge add/remove on sparse graphs | Set/dict-based adjacency list | Avoids allocating \(n^2\) matrix |
| Many vertices, very few edges | Adjacency list or specialized sparse format | Avoids storing absent pairs |

These bounds assume the **RAM model** and the stated algorithms/types; exact choices also depend on query patterns, label types, weight precision, memory layout, and system requirements.

### 15.2. Dijkstra: Performance Comes from Supporting Structures

With non-negative weights, Dijkstra can pair a **min-heap** with an adjacency list:

- Extract the vertex with smallest tentative distance from the heap.
- Scan outgoing edges from that vertex.
- Relax neighbors' distances.

A common upper bound using a binary heap and adjacency list for n vertices and m arcs is:

\[
O((n+m)\log(n+1)).
\]

In a simple variant using an **array** to scan for the minimum-distance vertex, each scan checks n values; n rounds cost \(O(n^2)\). On dense graphs with \(m=\Theta(n^2)\), the \(O(n^2)\) array approach can compete favorably with a heap variant's \(O(m\log n)\).

**Do not confuse:** switching an adjacency list to a matrix alone does not automatically improve Dijkstra. Cost depends on **both min-selection, edge iteration, and graph representation**.

### 15.3. Floyd–Warshall and Distance Matrices

Floyd–Warshall uses dynamic programming:

\[
D^{(k)}[i][j]
=\min\left(D^{(k-1)}[i][j],
D^{(k-1)}[i][k]+D^{(k-1)}[k][j]\right).
\]

It considers all pairs i,j via intermediate vertices in \(O(n^3)\) time across three vertex loops. A **distance matrix** directly represents intermediate states. Even if input starts as an adjacency list, the algorithm builds a distance matrix to run.

If reachable negative-weight cycles exist, shortest distances may not be finite; detect and handle them per requirements rather than treating matrix values as valid distances.

### 15.4. Adjacency Matrices and Counting Walks

For a binary adjacency matrix viewed as ordinary 0/1 integers:

\[
(M^2)[i][j]=\sum_kM[i][k]M[k][j]
\]

counts **walks** of length 2 edges from i to j in simple graphs. In general, \((M^k)[i][j]\) counts walks of length k; a walk may revisit vertices or edges. A **walk** is not necessarily a **simple path**.

In an undirected simple loopless graph, the number of triangles can be computed as:

\[
\#\text{triangles}=\frac{\operatorname{tr}(M^3)}6.
\]

Each triangle is counted 6 times in the trace of \(M^3\): 3 choices of starting vertex and 2 traversal directions. In our example, A–B–C is the sole triangle, giving count 1.

This formula illuminates **how matrix multiplication relates to graph structure**. Standard matrix multiplication is not necessarily the fastest way to count triangles on sparse graphs; algorithm choice depends on m, n, data types, and hardware.

### 15.5. Large Graphs: CSR and CSC

For sparse graphs with millions of vertices/edges, a more compact structure than dictionaries of objects is **CSR (Compressed Sparse Row)**:

- **`offsets`** array of length n+1: start and end bounds of each vertex's neighbor slice.
- **`neighbors`** array of length m (directed) or ~2m (undirected stored both ways).
- Optional matching **`weights`** array.

Directed graph example:

~~~text
0 -> [1, 2]
1 -> [2]
2 -> []
3 -> [0]

offsets:   [0, 2, 3, 3, 4]
neighbors: [1, 2, 2, 0]
~~~

Neighbors of vertex i reside in slice:

\[
neighbors[offsets[i]:offsets[i+1]].
\]

CSR is still an **adjacency-list representation**, packed into contiguous arrays rather than many separate list objects. It fits **mostly static** sparse graphs, bulk edge scans, and numerical/GPU computing.

Drawback: inserting an edge mid-array requires shifting elements and updating offsets. **CSC (Compressed Sparse Column)** organizes by column, aiding incoming-edge operations. Distinguish **sparse matrices stored in CSR/CSC** from **full \(n\times n\) adjacency matrices**: their storage models and costs differ completely.

## 16. Connections to Operating Systems, Networks, Databases, and Applications

### 16.1. Software Package Dependency Management

Suppose tasks BuildCore, BuildUI, TestUI, and Deploy follow arc convention:

~~~text
BuildCore --> BuildUI --> TestUI --> Deploy
       \-----------------> TestUI
~~~

If arc \(u\to v\) means **u must finish before v**, topological sorting finds a valid execution order when the graph is a DAG (directed acyclic graph).

In build systems, direct dependencies per task are few compared to all task pairs, favoring adjacency lists. Moreover, the system asks "which tasks unlock once u finishes?"—precisely scanning outgoing arcs.

**Watch out:** if arc direction instead means "u depends on v," arrows point the opposite way. Algorithms only stay correct when direction semantics are consistent across data and interpretation.

### 16.2. Network Topologies and Routing

In networks, vertices are routers/devices and edges are physical or logical links. Weights may be latency, routing cost, or custom metrics. Multiple parallel cables between two routers require a **multigraph with link IDs**, not a binary matrix saying only "connected."

Common tasks:

- Fetch direct neighbors of a router for outgoing routes.
- Check reachability after a link outage.
- Compute min-hop or min-cost paths.
- Update edges as topology changes.

For large sparse networks, adjacency lists/CSR suit traversals, while a bitset matrix may help small regions needing dense connectivity checks. Never equate "edge exists in graph" with "packets can actually be delivered immediately": firewalls, link states, and protocols may impose additional constraints.

### 16.3. Social Network Follow Graphs

"A follows B" is a directed arc A→B. Querying "who does A follow?" reads outgoing lists; "who follows B?" queries incoming arcs. If both queries are frequent, systems often maintain **two indices** or bidirectional maps.

With millions of users, most users follow only a tiny fraction of others. A full \(n\times n\) matrix would be overwhelmingly zeros. Sparse structures or DB indices fit better. Privacy rules and account status also govern access beyond graph topology alone.

### 16.4. Relational Databases and Edge Tables

One way to store a directed graph in a relational database is an edge table:

~~~sql
CREATE TABLE graph_edges (
    source_id BIGINT NOT NULL,
    target_id BIGINT NOT NULL,
    weight DOUBLE PRECISION,
    PRIMARY KEY (source_id, target_id)
);
~~~

This enforces **at most one arc per `(source_id, target_id)` pair** via the primary key, disallowing parallel edges. For multigraphs, use a dedicated **edge_id** and adjust key constraints per spec. If a vertices table exists, add foreign keys to prevent dangling endpoints.

Indexing `source_id` speeds outgoing arc queries over full table scans; querying incoming arcs quickly may warrant indexing `target_id`. **A DB edge table is not physically stored as an in-RAM adjacency list**; indices and query plans dictate physical access.

### 16.5. OS Resource Wait-For Graphs

A **wait-for graph** models processes as vertices; arc P→Q indicates P waits for a resource held by Q. In single-instance resource models, a cycle indicates a deadlock worth investigating. Yet with multiple resource types, multiple instances, or complex allocation rules, deadlock detection requires richer models; not every cycle in every relation graph implies a real deadlock.

Wait-for graphs mutate rapidly as the OS grants/releases resources. Dynamic adjacency lists handle edge churn easily; a small matrix may suit analyzing a bounded-process snapshot.

### 16.6. Grids, Maps, and Pathfinding

An n-cell grid gives each cell at most four neighbors (up/down/left/right). Total edges scale linearly with cell count, so the graph is sparse even for huge n.

Often no **explicit adjacency list or matrix** is stored at all: neighbors are computed on demand from grid coordinates. This is an **implicit graph representation**. It saves memory when adjacency rules are cheap to evaluate, though neighbor cost depends on calculation and obstacle checks.

This shows adjacency lists and matrices are two common choices, **not the only ways to represent graphs**.

## 17. Graph Data Quality Checks and Testing

When an app ingests a graph from JSON, CSV, a database, or a network service, validate the data before running algorithms.

### 17.1. Validation Checklist

For an undirected, simple, loopless graph with given labels:

1. **Unique vertex labels** and consistent ID decoding.
2. **Edges reference existing vertices only**; no "orphan" endpoints.
3. **No self-loops** if forbidden by graph type.
4. **No duplicate edges** or an explicit deduplication policy.
5. **Symmetric adjacency** for undirected graphs.
6. **Isolated vertices retained**, even with zero edges.
7. **Square n×n matrix**, matching vertex order and cell types.
8. For weighted graphs, **never conflate weight 0 with absent edge**.
9. Under concurrent updates, each traversal has an explicit **consistency contract**.
10. With edge metadata, verify conversions preserve required attributes without silent loss.

### 17.2. Round-Trip Conversion Testing

A useful property test: for any valid **undirected simple loopless** input graph, converting adjacency list → matrix → adjacency list must recover **the exact same neighbor sets**:

~~~python
vertices = ["A", "B", "C", "D", "E"]
edges = [("A", "B"), ("A", "C"), ("B", "C"), ("C", "D")]

initial = build_adjacency_list(vertices, edges)
encoded = adjacency_list_to_matrix(vertices, initial)
decoded = adjacency_matrix_to_list(vertices, encoded)

assert decoded == initial
assert len(decoded) == len(vertices)
assert sum(map(len, decoded.values())) == 2 * len(edges)
~~~

The degree-sum equality holds because the example has no duplicate edges and no self-loops. If another dataset has duplicate edges merged by `build`, then `len(edges)` is no longer distinct edge count; compare against normalized distinct edges.

### 17.3. Minimal Edge-Case Suite

| Case | Valid adjacency list | Valid adjacency matrix |
| --- | --- | --- |
| Zero vertices | `{}` or `[]` | 0×0 matrix |
| One isolated vertex | `A: []` | `[0]` |
| Two disconnected vertices | `A: [], B: []` | 2×2 all zeros |
| Two vertices with one undirected edge | `A:[B], B:[A]` | `M[A][B]=M[B][A]=1` |
| One directed arc A→B | `A:[B], B:[]` | `M[A][B]=1, M[B][A]=0` |
| One permitted self-loop A→A | `A:[A]` | `M[A][A]=1` |
| Two parallel edges A–B | Two entries or ID-tagged records | Binary matrix is **insufficient** to preserve count |
| One weight-0 edge | Neighbor entry with weight=0 | Cell value 0 and distinct sentinel for absent |

These cases catch bugs like **dropping isolated vertices**, **forgetting reverse edges**, **ignoring weight-0 edges**, and **dropping parallel edges**.

### 17.4. Common Programming Bugs

A notable Python pitfall:

~~~python
n = 3
wrong = [[0] * n] * n
wrong[0][1] = 1
assert wrong[1][1] == 1  # Mutated unintentionally!

correct = [[0] * n for _ in range(n)]
correct[0][1] = 1
assert correct[1][1] == 0
~~~

Rows in `wrong` share references to the same list. This is an **allocation bug**, unrelated to graph theory, that corrupts every subsequent analysis.

Another bug is overwriting a vertex label variable with its integer index, then mixing labels and array positions; keep `index` and `vertices` mappings distinct. For directed graphs, avoid accidentally adding reverse arcs; for undirected graphs, avoid adding only one direction.

### 17.5. Do Not Benchmark on One Graph Class Alone

When comparing speed across representations, test multiple graph families:

- Empty graphs, trees, long chains, grids, stars, disconnected components.
- Sparse and dense graphs at identical n.
- Graphs with a few high-degree hubs and many low-degree vertices.
- Directed, weighted, or multigraph inputs if supported.
- Workloads emphasizing edge checks, neighbor scans, BFS/DFS, or updates.
- Varying scales of n and m; measure real memory alongside time after verifying correctness.

Evaluate structures against **expected data patterns and operations**, not one accidentally favorable sample.

## 18. Common Misconceptions

| Misconception | Why inaccurate | Correct understanding |
| --- | --- | --- |
| "An adjacency list is always a `list`." | Can use sets, dicts, packed arrays, or CSR | Concept means grouping neighbors per vertex |
| "An undirected edge appears only once in an adjacency list." | Per-endpoint neighbor lists store u–v in both `Adj[u]` and `Adj[v]` | Distinguish edge list from adjacency list; count cleanly |
| "Adjacency matrices are always symmetric." | Directed graphs need not have reverse arcs | Symmetry is a property of undirected matrices |
| "The diagonal must always be 0." | Self-loops place 1 or edge info on the diagonal | State explicitly whether self-loops are allowed |
| "`M[i][j]=0` always means no edge." | Weight 0 can be a valid edge | Separate edge presence from numeric weight |
| "A matrix uses little memory because it holds only 0s and 1s." | Full matrices require \(n^2\) cells even with few edges | Account for vertex count, sparsity, and bit/byte/object storage |
| "Adjacency lists always check edges slowly." | Set/dict neighbors give fast average membership | Distinguish linear lists from sets/dicts |
| "BFS is always \(O(n+m)\)." | Full matrices scan n columns per vertex | State representation: \(O(n+m)\) list vs. \(O(n^2)\) worst-case matrix |
| "Matrix and adjacency list yield identical BFS orders." | Neighbor ordering may differ | Compare invariants required, not arbitrary tie orders |
| "A vertex with no edges can be omitted." | Isolated vertices still belong to V as components | Store every vertex, including empty neighbor lists |
| "Adding edges to a set never loses data." | Sets merge duplicates | Avoid plain sets if parallel edges carry meaning |
| "A Boolean matrix encodes any multigraph." | 0/1 flags presence only, losing multiplicity/IDs | Use edge records or list/count cells as needed |
| "Matrices are always best for dense graphs." | Depends on workload, metadata, and layout | Weigh query mix, density, memory, and benchmarks |
| "Creating a 2D Python matrix by list multiplication is safe." | Outer multiplication shares row references | Use list comprehension per row |
| "Every matrix uses the same cell semantics." | Boolean, weight, edge-count, and distance matrices differ | Define matrix kind and sentinels explicitly |
| "Having an edge guarantees communication works." | Graph topology ignores firewalls, link state, and rules | Define domain semantics of edges |
| "CSR supports fast edge insertions." | CSR is tightly packed; insertions shift arrays | CSR suits static data; dynamic graphs need other structures |

## 19. Self-Practice Exercises and Guided Solutions

### Exercise 1 — Converting an Undirected Graph to Both Representations

Given \(V=\{P,Q,R,S\}\) and:

\[
E=\{\{P,Q\},\{Q,R\},\{R,S\}\}.
\]

Write the adjacency list and adjacency matrix ordered P, Q, R, S.

**Answer:**

~~~text
P: [Q]
Q: [P, R]
R: [Q, S]
S: [R]
~~~

|     | P | Q | R | S |
| --- | ---: | ---: | ---: | ---: |
| **P** | 0 | 1 | 0 | 0 |
| **Q** | 1 | 0 | 1 | 0 |
| **R** | 0 | 1 | 0 | 1 |
| **S** | 0 | 0 | 1 | 0 |

Degree sum \(1+2+2+1=6=2m\) for m=3. Matrix is symmetric with 0s on the diagonal.

### Exercise 2 — Why Not Drop Isolated Vertices?

Add vertex T to Exercise 1's graph with no edges. How do the adjacency list and matrix change?

**Answer:** The adjacency list must include **T: []**. The matrix must add an all-zero row and column for P,Q,R,S,T order. Omitting T because it has no edges breaks vertex counts and connected-component counts. The new graph has two components: \(\{P,Q,R,S\}\) and \(\{T\}\).

### Exercise 3 — Directed Graph

Given arcs \(P\to Q\), \(P\to R\), \(R\to P\) on P,Q,R,S, write the outgoing list, matrix, and P's in-degree/out-degree.

**Answer:**

~~~text
P: [Q, R]
Q: []
R: [P]
S: []
~~~

|     | P | Q | R | S |
| --- | ---: | ---: | ---: | ---: |
| **P** | 0 | 1 | 1 | 0 |
| **Q** | 0 | 0 | 0 | 0 |
| **R** | 1 | 0 | 0 | 0 |
| **S** | 0 | 0 | 0 | 0 |

P has out-degree 2 and in-degree 1. Do not add Q→P because the graph is directed.

### Exercise 4 — BFS on the Same Graph Can Yield Multiple Orders

For Section 2's graph A-B-C-D-E, run BFS from C using these neighbor orders:

~~~text
A: [B,C]
B: [A,C]
C: [A,B,D]
D: [C]
E: []
~~~

**Answer:** BFS from C yields **C, A, B, D**; E is unreachable. Distances from C are 0 for C; 1 for A,B,D; undefined to E. Changing C's neighbor order may permute A/B/D, while distances and reachable vertices stay unchanged.

### Exercise 5 — Complexity on a Star Graph

A star graph has n≥2 vertices: one center connected to n−1 leaves. Compare memory and neighbor-listing time for center vs. leaf.

**Hint:** There are m=n−1 edges. Adjacency list uses \(\Theta(n+m)=\Theta(n)\) entries; full matrix uses \(\Theta(n^2)\) cells. With adjacency lists, listing the center's neighbors takes \(\Theta(n)\), while listing a leaf's neighbor takes \(\Theta(1)\). With a standard matrix, scanning a row takes \(\Theta(n)\) for both. Both yield the exact same neighbors; read costs differ.

### Exercise 6 — Weight-0 Edges

A graph has edge A–B weight 0, A–C weight 7, and **no** B–C edge. Why is using 0 for missing edges in a matrix insufficient? Propose a representation.

**Answer:** Using 0 for both "no edge" and "weight 0" makes cell AB indistinguishable from BC. Use **`None`** for absent edges and store numeric weights directly:

~~~text
          A      B      C
A       None     0      7
B         0    None   None
C         7    None   None
~~~

If weight-0 self-loops are permitted, explicitly define the diagonal rather than assuming 0 means distance to self.

### Exercise 7 — Parallel Edges

Two distinct cables link A and B, carrying IDs `line_1` and `line_2`. Compare a set adjacency list, Boolean matrix, count matrix, and edge-record list.

**Answer:** Set `{B}` and Boolean matrix `M[A][B]=1` record only **connectivity**, losing multiplicity and IDs. A count matrix stores 2 yet still loses individual IDs. Edge records like `(A,B,line_1), (A,B,line_2)` or adjacency lists of ID-tagged records preserve both lines. Pick based on per-line operations needed.

### Exercise 8 — Counting Edges from a Matrix

Given an undirected binary matrix:

~~~text
0 1 1 0
1 0 1 0
1 1 0 1
0 0 1 0
~~~

How many edges exist, and what is each vertex's degree?

**Answer:** Row sums are 2, 2, 3, 1; total cell sum is 8. Each edge is counted twice in the symmetric matrix, so m=8/2=4. Vertex degrees are 2, 2, 3, 1. Dividing by two applies to simple loopless undirected graphs like this.

### Exercise 9 — BFS Complexity

Given n=5,000 vertices and m=8,000 undirected edges, state BFS time bounds for traversing the entire graph using an adjacency list vs. a full matrix, assuming constant cost per neighbor entry or matrix cell check.

**Answer:** Adjacency list has bound \(O(n+m)\). With these counts, the algorithm processes 5,000 vertices and 16,000 neighbor entries (each undirected edge stored twice), totaling ~21,000 basic inspections under this count. Full matrix has bound \(O(n^2)\); traversing the whole graph scans \(5,000^2=25,000,000\) cells. Concrete counts reflect modeled work, **not milliseconds**. Big-O describes growth rates as sizes scale; never write \(O(13,000)\) for fixed-input operation counts. Constants, storage format, and hardware govern actual wall time.

### Exercise 10 — Fixing Python Matrix Creation Bug

Someone writes:

~~~python
n = 4
matrix = [[False] * n] * n
matrix[0][1] = True
~~~

Why can column 1 become `True` across every row, and how do we fix it?

**Answer:** Outer list multiplication copies **references to the same row list**, not n independent lists. Fix:

~~~python
matrix = [[False] * n for _ in range(n)]
matrix[0][1] = True
assert matrix[1][1] is False
~~~

When modeling undirected graphs, also set `matrix[1][0]` for undirected edge 0–1 to preserve symmetry.

### Exercise 11 — Choosing a Representation for a Dependency System

A build system has 100,000 tasks, each directly depending on only a few others. It frequently checks "which tasks unlock when task u finishes?" and runs topological sort. Which representation should be preferred?

**Hint:** Outgoing adjacency lists under "u must run before v" fit because the graph is sparse, needs to scan actual outgoing arcs, and Kahn's topological sort runs in \(O(n+m)\) with adjacency lists. A full \(n\times n\) matrix would require ~\(10^{10}\) cells despite very few edges. To check in-degrees quickly, store `indegree` in a separate array updated on arc additions/deletions.

### Exercise 12 — A Matrix Is Not Necessarily an Adjacency Matrix

Someone sees the matrix:

~~~text
0  5  7
5  0  2
7  2  0
~~~

and concludes it is the "adjacency matrix" of three interconnected vertices with edge weights equal to those numbers. Is this claim definitely true?

**Answer:** Cannot conclude from numbers alone. It could be a **shortest-path distance matrix** of another graph, a cost matrix, direct edge weights, or an arbitrary table. Even if confirmed as a weighted adjacency matrix, one must specify whether **0 on the diagonal** means no self-loops, weight-0 self-loops, or a special convention. Semantics come from the data contract.

### Exercise 13 — Proving Equivalence of Both Representations

For an undirected simple loopless graph, state and prove the condition ensuring converting adjacency list → matrix → adjacency list leaves the graph unchanged.

**Hint:** Fix a bijection between vertices and indices. Set \(M[i][j]=1\) iff \(v_j\in Adj[v_i]\). By symmetric adjacency, the matrix is symmetric; diagonal is 0 since there are no self-loops. Reverse conversion collects all \(v_j\) where `M[i][j]=1`. Both directions preserve every edge pair and the full vertex set \(V\) including isolated vertices. Order inside neighbor lists is not necessarily preserved.

## 20. Summary

A graph consists of **vertices** and **edges**; adjacency lists and adjacency matrices are two ways to encode that information:

- **Adjacency lists:** store each vertex's neighbors; for sparse simple graphs, total entries scale as \(\Theta(n+m)\). Full-graph BFS/DFS reaches \(O(n+m)\); single-edge checks depend on whether neighbors use lists, sets, or another structure.
- **Adjacency matrices:** allocate one cell per vertex pair, taking \(\Theta(n^2)\) slots. Direct indexed edge checks take \(O(1)\), while listing a vertex's neighbors scans a row in \(O(n)\); full-graph BFS/DFS on a full matrix typically costs \(O(n^2)\).
- **Directed graphs:** do not duplicate arcs in reverse; separate outgoing and incoming lists, out-degrees and in-degrees.
- **Weighted graphs:** separate **missing edges** from **weight-0 edges**. Choose data types and algorithms matching weight constraints.
- **Multigraphs and self-loops:** Boolean matrices or plain neighbor sets can drop multiplicity, edge IDs, and degree counts; richer structures are required.
- **Large, sparse, mostly static graphs:** CSR/CSC and sparse formats save memory and accelerate bulk scans.
- **Dynamic graphs:** weigh update cost, consistency, index stability, and incident edges before choosing a representation.

No single representation is **best for every graph and every algorithm**. Answer four questions: **what kind of graph is it, how many vertices/edges exist, which operations run most frequently, and which resources are constrained?** Only then select an adjacency list, adjacency matrix, or specialized structure.

The most important habit is keeping **graph semantics invariant** across every representation step: preserve isolated vertices, arc direction, weight-0 edges, permitted parallel edges, and symmetry or index-ordering invariants. When the data model is sound, algorithms and complexity analyses rest on a trustworthy foundation.
