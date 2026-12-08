# Directed, Undirected, Weighted, and Unweighted Graphs

A **graph** models objects and the relationships between them. Objects are represented as **vertices**, and relationships are represented as **edges**. For example, in a social network, users are vertices and follow relationships are edges; in a map, intersections are vertices and road segments are edges.

There are two independent questions when describing a graph:

1. **Are edges directed or undirected?** If directed, a relationship from u to v does not necessarily allow going backward from v to u.
2. **Are edges weighted or unweighted?** If weighted, each edge carries a value such as distance, time, cost, or capacity.

These two questions produce four combinations: directed unweighted, directed weighted, undirected unweighted, and undirected weighted. Understanding the exact graph type is the first step in choosing how to store it, compute vertex degrees, traverse it, and apply algorithms.

This lesson belongs to the **Graph Representations** chapter of the data structures module. We will establish definitions, distinguish edge types, examine self-loops and parallel edges, and compare adjacency lists, adjacency matrices, and edge lists via Python examples and complexity analysis.

## Learning Objectives

After this lesson, you will be able to:

- Describe a graph using vertex set V and edge set E.
- Distinguish directed edges from undirected edges.
- Distinguish weighted graphs from unweighted graphs.
- Recognize all four direction/weight combinations and choose accurate examples for each.
- Compute degree, in-degree, and out-degree.
- Explain how to store a graph using an adjacency list, adjacency matrix, and edge list.
- Understand the impact of self-loops, parallel edges, and zero weights.
- Compare memory costs, edge lookups, and neighbor iteration.
- Select a representation and algorithm suited to the data structure and problem.

## 1. What Components Make Up a Graph?

A graph is commonly denoted:

\[
G=(V,E)
\]

Where:

- V is the set of vertices.
- E is the set of edges connecting the vertices.
- If weighted, we add a weight function w assigning a value to each edge.

Example:

~~~text
V = {A, B, C, D}
E = {(A, B), (A, C), (B, D)}
~~~

Visualized as:

~~~mermaid
flowchart LR
    A((A)) --- B((B))
    A --- C((C))
    B --- D((D))
~~~

This diagram only illustrates connectivity; to know whether edges are directed, we must explicitly specify the graph type. Lines without arrowheads are typically used to depict undirected edges.

### Adjacent Vertices and Neighbors

Two vertices are called adjacent if an edge connects them. For directed graphs, we must specify outgoing versus incoming:

- v is an outgoing neighbor of u if edge u → v exists.
- v is an incoming neighbor of u if edge v → u exists.

### Simple Graphs, Self-Loops, and Parallel Edges

A **self-loop** is an edge connecting a vertex to itself, such as (A, A). **Parallel edges** are multiple distinct edges connecting the same pair of vertices; in a directed graph, they can point in the same or opposite directions.

A *simple graph* typically has no self-loops and no parallel edges. Many introductory problems assume simple graphs, but real-world systems may need multigraphs to store multiple trips, multiple transactions, or multiple routes between the same two locations.

## 2. Two Independent Classification Axes

Direction and weight describe two distinct properties. Being directed does not imply being weighted; being undirected does not imply being unweighted.

| Type | Edge direction | Weight | Examples |
|---|---|---|---|
| Directed, unweighted | u → v | No edge value stored | Follow relationships, one-way links |
| Directed, weighted | u → v | Each edge has a value | Flight time, data transfer fee, capacity |
| Undirected, unweighted | u — v | No edge value stored | Two-way friendships |
| Undirected, weighted | u — v | Each edge has a value | Distance between two points, cabling cost |

For example, a road can be undirected if vehicles travel both ways, yet weighted by length or travel time. A follow relationship can be directed yet unweighted.

### Quick Decision Guide

- Need to know u can reach v without necessarily going back? Use directed edges.
- Is the relationship between u and v always symmetric? Use undirected edges.
- Is every edge treated simply as one connection step? An unweighted graph suffices.
- Need to distinguish long/short, expensive/cheap, or fast/slow paths? Use a weighted graph.

## 3. Directed Graph

In a directed graph, each edge is an **ordered pair**:

\[
(u,v)
\]

Edge u → v indicates a relationship or ability to travel from u to v. It does not automatically create edge v → u.

Follow network example:

~~~mermaid
flowchart LR
    A((An)) --> B((Binh))
    B --> C((Chi))
    C --> A
    D((Dung)) --> B
~~~

An following Binh does not mean Binh follows An. Thus edges A → B and B → A are two distinct relationships.

### Characteristics

- The order of the two endpoints is significant.
- It may be possible to go from u to v without being able to go from v to u.
- A vertex can have multiple outgoing or incoming edges.
- Paths must follow arrow directions.
- The adjacency matrix of a directed graph is generally asymmetric.

### Other Examples

- Task dependency graph: task B can start only after A, represented as A → B.
- Web page links: page A linking to B does not mean B links back to A.
- Traffic network: one-way street from u to v.
- Data flow: packets forwarded from one device to another in a specified direction.

### Paths and Cycles

A directed path is a sequence of vertices where each consecutive pair has an edge in the proper direction. A directed cycle starts and ends at the same vertex. A directed graph does not necessarily contain cycles; if it has no cycles, it is a DAG (*directed acyclic graph*).

## 4. Undirected Graph

In an undirected graph, an edge connecting two vertices has no direction. We represent an edge as an unordered set:

\[
\{u,v\}=\{v,u\}.
\]

If A is connected to B, we can traverse from A to B and from B to A along the same edge.

Two-way friendship example:

~~~mermaid
flowchart LR
    A((An)) --- B((Binh))
    B --- C((Chi))
    A --- D((Dung))
~~~

### Characteristics

- The two endpoints are unordered.
- An edge {u, v} represents a bidirectional relationship.
- When stored as an adjacency list, v is typically recorded in u's list and u in v's list.
- The adjacency matrix of an undirected graph is symmetric.
- Paths can traverse edges in either direction.

### Examples

- Two-way friendship relationships.
- Cable connections between two machines where data flows in both directions.
- Two-way roads between two intersections.
- Compatibility or physical connection relationships between components.

A relationship that appears bidirectional at the business level still requires confirming real-world rules. For instance, a road might be two-way yet have different speed limits, tolls, or travel times in each direction; in that case, a directed model with two opposite edges and separate weights may be more accurate.

## 5. Weighted Graph

In a weighted graph, each edge e has a value:

\[
w:E\rightarrow \mathbb{R}
\]

The actual value domain can be integers, floating-point numbers, or other types depending on the problem. Weights can represent:

- Distance or travel time.
- Cost, fare, or energy consumption.
- Capacity or bandwidth.
- Similarity or score.
- Latency between two services.

Road network with distance weights example:

~~~mermaid
flowchart LR
    A((A)) ---|5 km| B((B))
    A ---|2 km| C((C))
    C ---|4 km| B
    B ---|3 km| D((D))
~~~

The weight of a path is typically the sum of its edge weights when the problem defines additive costs. In that case, the path with the fewest edges does not necessarily have the smallest total cost.

### Weights Need Not Be Positive

Depending on problem semantics, weights can be:

- Positive: distance, time, or ordinary cost.
- Zero: zero-cost connection.
- Negative: rewards, net gains, or financial models with adjustments.

Never assume all weights are positive unless the data guarantees it. The chosen algorithm must match the weight domain: for instance, Dijkstra requires non-negative edge weights; Bellman–Ford handles negative edges and detects reachable negative cycles.

### Total Path Weight

For a path P consisting of edges e_1, ..., e_k:

\[
W(P)=\sum_{i=1}^{k}w(e_i).
\]

This definition suits additive costs. If weights represent probabilities, bottleneck capacities, or another quantity requiring a different combining operator, the problem may require a different aggregation function instead of addition.

## 6. Unweighted Graph

In an unweighted graph, an edge merely indicates the presence of a relationship or connection; no separate cost value is stored per edge.

Friendship network example:

~~~mermaid
flowchart LR
    A((A)) --- B((B))
    A --- C((C))
    C --- D((D))
~~~

To count steps along a path, each edge can be treated as having cost 1. The path length is then the number of edges:

\[
length(P)=|E(P)|.
\]

### Unweighted Does Not Mean Weight Zero

These two concepts are different:

- **Unweighted:** the model assigns no value to individual edges.
- **Weight zero:** the edge exists and carries the numeric value 0.

This distinction matters when using an adjacency matrix: if 0 is used to indicate "no edge", you cannot properly represent an edge with weight 0. Use a dedicated sentinel such as `None`, or a structure that stores existence independently of weight.

### When Can an Unweighted Graph Be Viewed as a Unit-Weight Graph?

When the goal is simply counting edges along a path, each edge can be conventionally treated as having weight 1. This conversion lets some general formulas apply, but it does not mean the original data stored weight 1.

## 7. Four Combinations with Concrete Examples

Consider four ways to model the same group of locations A, B, C.

### Directed, Unweighted

~~~text
A -> B
B -> C
A -> C
~~~

Describes one-way routes; we only need to know where we can go from where, without distinguishing costs.

### Directed, Weighted

~~~text
A -5-> B
B -2-> C
A -9-> C
~~~

Each one-way route has its own time or cost. Path A → B → C has total cost 7, which is less than the direct edge A → C with cost 9.

### Undirected, Unweighted

~~~text
A --- B
|     |
C ---+
~~~

Edges represent two-way connections with no attached cost. When finding the fewest-step path, we count edges.

### Undirected, Weighted

~~~text
A --5-- B
A --2-- C
C --4-- B
~~~

Each connection works in both directions and shares a single weight for that edge. If costs differ by direction, an undirected model with one shared weight is no longer appropriate; use two separate directed edges instead.

### Do Not Choose Graph Type Based Solely on a Drawing

The same diagram of points and lines can depict different models. Arrows determine direction; numbers or cost labels determine weights. Always read the domain rules before choosing the structure.

## 8. Vertex Degree

**Degree** measures how many edges involve a vertex. Calculation depends on whether the graph is directed or undirected.

### Undirected Graph

The degree of vertex v, denoted deg(v), is the number of edges incident to v. An ordinary edge connecting v to another vertex contributes 1 to deg(v).

For an undirected graph:

\[
\sum_{v\in V}deg(v)=2|E|.
\]

Each edge has two ends, so it is counted once at each end.

If there is a self-loop, by convention the degree of the vertex with the loop increases by 2 because both ends of the edge are the same vertex.

### Directed Graph

Each vertex has two quantities:

- **Out-degree**: number of edges leaving v, denoted outdeg(v).
- **In-degree**: number of edges entering v, denoted indeg(v).

For a directed graph:

\[
\sum_{v\in V}outdeg(v)=|E|
\]

and

\[
\sum_{v\in V}indeg(v)=|E|.
\]

Each edge has exactly one tail and one head. A self-loop at v contributes 1 to indegree and 1 to outdegree of v.

### Example

~~~text
A -> B
A -> C
C -> B
~~~

| Vertex | Out-degree | In-degree |
|---|---:|---:|
| A | 2 | 0 |
| B | 0 | 2 |
| C | 1 | 1 |

Total out-degree = 3 and total in-degree = 3, matching the number of edges.

### Weighted Degree

Some fields define *strength* as the sum of weights of incoming/outgoing or incident edges of a vertex. This is a supplementary metric and should not be confused with basic degree, which counts edges. If parallel edges are allowed, each distinct edge is counted separately under multigraph conventions.

## 9. Adjacency List

An adjacency list stores the set of neighbors for each vertex. For each vertex u, we keep a list of vertices v such that an edge goes from u to v; in an undirected graph, both endpoints' lists are updated symmetrically.

Undirected example:

~~~text
A --- B
|     |
C --- D
~~~

Adjacency list:

~~~text
A: [B, C]
B: [A, D]
C: [A, D]
D: [B, C]
~~~

For a directed graph, only outgoing neighbors are stored:

~~~text
A -> B
A -> C
C -> B

A: [B, C]
B: []
C: [B]
~~~

### Weighted Graph

Each neighbor entry stores a `(neighbor, weight)` pair:

~~~text
A: [(B, 5), (C, 2)]
B: [(C, 4)]
C: []
~~~

If the graph is undirected, edge A—B with weight 5 appears in both A's list and B's list.

### Costs

With V vertices and E edges:

- Space: O(V+E).
- Iterate all vertices and edges: O(V+E).
- List neighbors of u: O(deg(u)) or O(outdeg(u)).
- Check if u has an edge to v: O(deg(u)) if the list is an array/list; expected O(1) if using a set/hash map for neighbors.
- Add an edge: O(1) amortized when appending to a list without duplicate checking.

An undirected graph stores each ordinary edge twice across adjacency lists, yielding about 2E neighbor entries; a directed graph stores E outgoing entries.

## 10. Adjacency Matrix

An adjacency matrix uses a V×V matrix. Cell A[u][v] represents the edge from u to v:

- Unweighted graph: Boolean value or 0/1.
- Weighted graph: stores the weight if the edge exists and a sentinel if there is no edge.

Directed unweighted graph example:

~~~text
A -> B
A -> C
C -> B
~~~

Matrix in vertex order A, B, C:

|   | A | B | C |
|---|---:|---:|---:|
| A | 0 | 1 | 1 |
| B | 0 | 0 | 0 |
| C | 0 | 1 | 0 |

An undirected graph has a symmetric matrix:

\[
A[u][v]=A[v][u].
\]

A directed graph need not be symmetric.

### Weighted Matrix

For a weighted graph, do not use 0 to mark a missing edge if weight 0 is valid. Use `None` or a dedicated sentinel:

~~~text
      A     B     C
A   None    5     2
B   None  None    4
C   None  None  None
~~~

This matrix represents a directed graph: A → B has weight 5, A → C has weight 2, B → C has weight 4.

### Costs

- Space: O(V²), even when the graph is very sparse.
- Check if edge u → v exists: O(1).
- Read weight of u → v: O(1).
- List neighbors of u: O(V) because the entire row must be scanned.
- Add/remove an edge: O(1) when simply updating the corresponding cell.
- Scan entire matrix: O(V²).

Matrices suit dense graphs or problems that frequently check connectivity between pairs of vertices. For large sparse graphs, most cells are empty, so an adjacency list is usually more economical.

## 11. Edge List

An edge list stores every edge directly:

- Unweighted graph: `(u, v)`.
- Weighted graph: `(u, v, weight)`.

Example:

~~~python
edges = [
    ("A", "B", 5),
    ("A", "C", 2),
    ("C", "B", 4),
]
~~~

For a directed graph, each tuple preserves source and target order. For an undirected graph, `(A, B, 5)` and `(B, A, 5)` represent the same edge by standard convention; only one entry in the edge list is needed per edge.

### Costs

- Space: O(E).
- Iterate all edges: O(E).
- Find a specific edge without an auxiliary index: O(E).
- Sort edges by weight: O(E log E).

An edge list is useful when algorithms process edges in order, such as Kruskal's algorithm for minimum spanning tree. If neighbors of many vertices must be listed repeatedly, an edge list typically requires scanning many edges or building an auxiliary index.

## 12. Comparison of the Three Representations

| Criterion | Adjacency list | Adjacency matrix | Edge list |
|---|---:|---:|---:|
| Space | O(V+E) | O(V²) | O(E) |
| Check edge u → v | O(deg(u)) with list; expected O(1) with set | O(1) | O(E) |
| List neighbors of u | O(deg(u)) | O(V) | O(E) without index |
| Iterate all edges | O(V+E) | O(V²) | O(E) |
| Add an edge | O(1) amortized on append | O(1) | O(1) amortized on append |
| Best suited for | Sparse graphs, BFS/DFS | Dense graphs, frequent edge checks | Processing/sorting edges |

### Sparse and Dense Graphs

- **Sparse graph**: number of edges E is small relative to V²; often near O(V) or O(V log V). Adjacency lists usually save memory.
- **Dense graph**: E is close to V²; an adjacency matrix can be convenient, and its O(V²) memory is not disproportionately larger than the edge count.

No single density threshold applies to every system. Element size, cache behavior, language, query patterns, and implementation also affect the choice.

## 13. Implementing an Adjacency List in Python

The example below supports both directed/undirected and weighted/unweighted graphs. Vertices are numbered from 0 to n−1.

~~~python
def build_adjacency_list(n, edges, *, directed=False, weighted=False):
    adj = [[] for _ in range(n)]

    for edge in edges:
        if weighted:
            u, v, weight = edge
            adj[u].append((v, weight))
            if not directed:
                adj[v].append((u, weight))
        else:
            u, v = edge
            adj[u].append(v)
            if not directed:
                adj[v].append(u)

    return adj


# Directed, unweighted:
directed_unweighted = build_adjacency_list(
    3,
    [(0, 1), (0, 2), (2, 1)],
    directed=True,
    weighted=False,
)
assert directed_unweighted == [[1, 2], [], [1]]


# Undirected, unweighted:
undirected_unweighted = build_adjacency_list(
    3,
    [(0, 1), (0, 2)],
)
assert undirected_unweighted == [[1, 2], [0], [0]]


# Directed, weighted:
directed_weighted = build_adjacency_list(
    3,
    [(0, 1, 5), (0, 2, 2), (2, 1, 4)],
    directed=True,
    weighted=True,
)
assert directed_weighted[0] == [(1, 5), (2, 2)]


# Undirected, weighted:
undirected_weighted = build_adjacency_list(
    3,
    [(0, 1, 5), (0, 2, 2)],
    weighted=True,
)
assert undirected_weighted[1] == [(0, 5)]
assert undirected_weighted[0] == [(1, 5), (2, 2)]
~~~

### Reading the Code by Edge Rules

- For directed graphs, only add v to u's list.
- For undirected graphs, add both v to u's list and u to v's list.
- For weighted graphs, each entry is a `(neighbor, weight)` pair.
- For unweighted graphs, each entry is just the neighbor.

The function assumes valid input and does not deduplicate edges automatically. If you need a simple graph, check for duplicates when adding edges. If you need a multigraph, retain duplicate entries to distinguish multiple edges.

## 14. Implementing an Adjacency Matrix in Python

For an unweighted matrix, use Booleans to indicate edge presence/absence:

~~~python
def build_unweighted_matrix(n, edges, *, directed=False):
    matrix = [[False] * n for _ in range(n)]

    for u, v in edges:
        matrix[u][v] = True
        if not directed:
            matrix[v][u] = True

    return matrix


matrix = build_unweighted_matrix(
    3,
    [(0, 1), (0, 2), (2, 1)],
    directed=True,
)
assert matrix[0][1] is True
assert matrix[1][0] is False
~~~

For a weighted matrix, use `None` to represent the absence of an edge:

~~~python
def build_weighted_matrix(n, edges, *, directed=False):
    matrix = [[None] * n for _ in range(n)]

    for u, v, weight in edges:
        matrix[u][v] = weight
        if not directed:
            matrix[v][u] = weight

    return matrix


weighted_matrix = build_weighted_matrix(
    3,
    [(0, 1, 5), (0, 2, 0)],
    directed=True,
)
assert weighted_matrix[0][1] == 5
assert weighted_matrix[0][2] == 0
assert weighted_matrix[1][0] is None
~~~

The matrix snippet assumes a simple graph or that at most one weight needs to be stored per vertex pair. If parallel edges exist, you must decide whether to store a list of weights in each cell or aggregate them according to domain rules such as min, max, or sum. Never overwrite arbitrarily when each edge is a distinct object.

## 15. Choosing an Algorithm by Graph Type

Graph classification directly determines the algorithm:

| Problem | Graph/condition | Common algorithm |
|---|---|---|
| Traverse components/connectivity | Directed or undirected | BFS or DFS |
| Fewest-edge path | Unweighted | BFS |
| Minimum-cost path | Non-negative weights | Dijkstra |
| Paths with negative edges | Weights may be negative | Bellman–Ford |
| Dependent task ordering | Directed DAG | Topological sort |
| Minimum spanning tree | Weighted undirected graph | Kruskal or Prim |

### Why Does BFS Fit Unweighted Graphs?

BFS traverses layer by layer in edge count from the source. Because every edge counts as an equal step of cost 1, the first time a vertex is reached yields a path with the fewest edges. With an adjacency list, BFS runs in O(V+E) time.

### Why Does Dijkstra Require Non-Negative Weights?

Dijkstra greedily finalizes the shortest distance of the unvisited vertex with the smallest tentative distance. This reasoning relies on adding more edges never decreasing total cost. Negative edges can break that assumption; use Bellman–Ford or another suitable algorithm when negative weights exist.

### Edge Direction Changes Traversal

In a directed graph, BFS/DFS only follows outgoing edges from the current vertex. To find vertices that can reach u, you need a reversed-edge graph or incoming edge list. In an undirected graph, the adjacency list typically already contains both directions.

## 16. Common Mistakes

1. **Assuming directed implies weighted:** direction and weight are independent properties.
2. **Reversing directed edges:** u → v does not automatically create v → u.
3. **Storing an undirected edge in only one direction:** adjacency lists generally must update both endpoints.
4. **Confusing unweighted with weight 0:** a weight-0 edge still exists.
5. **Using 0 to represent no edge in a weighted matrix:** can hide weight-0 edges; use a dedicated sentinel.
6. **Assuming a directed matrix is symmetric:** only an undirected graph's matrix is symmetric by standard convention.
7. **Counting directed degree like undirected degree:** distinguish indegree and outdegree.
8. **Forgetting self-loops:** a loop contributes 2 to undirected degree, 1 to directed indegree, and 1 to directed outdegree.
9. **Dropping parallel edges:** if the model is a multigraph, do not silently discard duplicates.
10. **Overwriting parallel edges in a matrix:** requires an explicit storage or aggregation rule.
11. **Using an adjacency matrix for a large sparse graph without checking memory:** requires O(V²) cells.
12. **Using an edge list to repeatedly list neighbors:** can require an O(E) scan each time.
13. **Claiming hash map lookup is always O(1) worst-case:** it is typically expected O(1), depending on implementation.
14. **Using BFS for minimum total weight in a weighted graph:** BFS optimizes edge count, not arbitrary total weight.
15. **Using Dijkstra with negative edges:** violates the non-negativity condition.
16. **Assuming a two-way road always has the same cost:** if costs differ by direction, model with two directed edges.

## 17. Self-Check Exercises

**Question 1.** Distinguish a directed edge and an undirected edge using set/ordered-pair notation.

**Question 2.** A social network stores "A follows B". Which graph type should be used if there is no score on the relationship?

**Question 3.** A two-way road has length 8 km. What kind of graph should it be? If travel time from A→B and B→A differs, how should the model change?

**Question 4.** A directed graph has 12 edges. What are the total indegree and total outdegree respectively?

**Question 5.** An undirected graph has 9 edges. What is the sum of degrees of all vertices under standard self-loop conventions?

**Question 6.** A vertex has 3 incoming edges, 2 outgoing edges, and one self-loop. What are its indegree and outdegree?

**Question 7.** Why should a weighted adjacency matrix use `None` instead of 0 to represent no edge?

**Question 8.** For an undirected graph with 5 vertices and 4 edges, how many neighbor entries does its adjacency list store if there are no self-loops or parallel edges?

**Question 9.** Compare the memory of an adjacency list and an adjacency matrix when E=O(V).

**Question 10.** When is an edge list a better representation than an adjacency list?

**Question 11.** Why can an unweighted graph use BFS to find a path with the fewest edges?

**Question 12.** Why is Dijkstra unsuitable when negative edges are present?

**Question 13.** Must an adjacency matrix of a directed graph be symmetric? Give a counterexample.

**Question 14.** In an undirected multigraph, how do two parallel edges between u and v count toward the degrees of u and v?

### Answer Hints

1. A directed edge is an ordered pair (u,v), distinct from (v,u); an undirected edge is an unordered pair {u,v}={v,u}.
2. Directed, unweighted graph: edge A→B represents A following B.
3. Undirected, weighted graph. If time differs by direction, use two directed edges A→B and B→A with separate weights.
4. Total indegree = 12 and total outdegree = 12; each edge contributes once to each sum.
5. Total degree = 2×9 = **18**; a self-loop contributes two to the degree of the looped vertex.
6. A self-loop contributes one to each directional degree: indegree = 4, outdegree = 3.
7. Because 0 can be a valid weight; `None` separates the "no edge" state from a weight-0 edge.
8. Each undirected edge creates two entries, so **8 entries**.
9. Adjacency list takes O(V+E)=O(V) when E=O(V); adjacency matrix takes O(V²).
10. When an algorithm processes all edges or sorts edges, such as Kruskal's; an edge list uses O(E) space.
11. BFS explores by edge count from the source; every edge equals one step, so the first visit to a vertex gives a minimum-edge path.
12. Negative edges allow a new path to reduce the distance to an already finalized vertex, breaking Dijkstra's greedy assumption.
13. No. For example, edge A→B exists without B→A, so A[A][B]=1 while A[B][A]=0.
14. Each parallel edge is counted separately; two u—v edges contribute 2 to degree(u) and 2 to degree(v).

## Key Takeaways

A graph is described by **G=(V,E)**. Two independent classification axes—**directed/undirected** edges and **weighted/unweighted** edges—create four combinations. A directed edge is an ordered pair; an undirected edge is an unordered pair. Weights represent edge costs or attributes; unweighted does not mean weight zero.

For directed graphs, use indegree and outdegree; each sum equals |E|. For undirected graphs, total degree equals 2|E|. Self-loops and parallel edges must follow explicit conventions.

Adjacency lists typically use O(V+E) space and suit sparse graphs; adjacency matrices use O(V²) space, offer O(1) edge checks, and suit dense graphs; edge lists use O(E) space and are convenient when processing all edges. Choose a representation based on graph density and frequent operations. Likewise, pick algorithms based on edge direction and weight domain: BFS for fewest-edge paths on unweighted graphs, Dijkstra for non-negative weights, and other algorithms when negative edges exist.
