# Edge List and Edge Record Structure

## 1. Representing a Graph as a List of Edges

A graph can be described by a set of vertices and a set of edges:

\[
G=(V,E)
\]

Where `V` is the vertex set, and `E` is the set of edges connecting vertices. An **edge list** stores edges as a sequence of records. Each record describes an edge, typically containing a source vertex, a target vertex, and optionally a weight or other attributes.

For example, consider an undirected graph with vertices `A, B, C, D` and edges:

\[
E=\{(A,B),(A,C),(B,C),(C,D)\}.
\]

We can store it as:

```text
vertices = [A, B, C, D]
edges = [
    (A, B),
    (A, C),
    (B, C),
    (C, D),
]
```

This is a direct representation: each line corresponds to one edge. To iterate through all edges, we simply iterate through the sequence. To find edges incident to a vertex, we typically scan the list and check endpoints.

Edge lists are especially useful when algorithms process every edge in order, such as sorting edges in Kruskal's algorithm or scanning all edges in Bellman–Ford. They are also a simple, readable, and easily serializable data interchange format.

Within the **Graph Representations** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, this lesson focuses on designing edge lists and edge records. We will distinguish vertices from edges, handle directed/undirected graphs, parallel edges and self-loops, choose edge identifiers, store weights/attributes, analyze complexity, and implement an edge-list graph with clear invariants.

**After this lesson, you will be able to:**

1. Represent a graph using an edge list and a separate vertex set.
2. Design edge records containing endpoints, ID, weight, and metadata.
3. Distinguish how directed edges, undirected edges, parallel edges, and self-loops are stored.
4. Explain why vertices must be stored separately to preserve isolated vertices.
5. Analyze costs for iterating, finding, adding, removing edges, and computing vertex degrees.
6. Implement an edge list in Python and validate consistency.
7. Choose an edge list when workloads center on edge operations or require compact input data.

## 2. Two Components: Vertex Set and Edge List

A general graph model needs to keep:

- Vertex set `V`.
- Edge list `E`.
- Edge interpretation rule: directed or undirected.

Never assume the full vertex set can be inferred solely from the edge list. A vertex connected to no edges will not appear in any edge record.

Example:

```text
V = {A, B, C, D}
E = {(A, B), (B, C)}

Vertex D is isolated: no edge contains D.
```

If only `[(A,B), (B,C)]` is stored, we cannot tell whether D exists in the graph. Therefore, when a graph allows isolated vertices, store the vertex set separately or maintain a data source defining all vertices.

### 2.1. Empty Graphs and Vertex-Only Graphs

- An empty graph has `V = ∅` and `E = ∅`.
- A graph with vertices but no edges has `|V| > 0` and `E = ∅`.
- A graph with edges always has its endpoints in `V`.

These are distinct cases. A program that merely counts elements in the edge list will return 0 for both an empty graph and a graph with many isolated vertices.

### 2.2. Vertex Identifiers

Vertices can be represented by:

- Contiguous integers `0..n-1`.
- String codes such as `station-A`.
- UUIDs or business keys.
- Objects with hashable identifiers.

With non-contiguous IDs, an edge list can still store IDs directly. However, algorithms needing marker arrays may need to map IDs to internal integer indices.

## 3. Basic Edge Record

An edge requires at minimum two endpoints:

\[
e=(u,v)
\]

Where `u` is the first endpoint and `v` is the second endpoint. For directed graphs, endpoint order matters: the edge goes from `u` to `v`. For undirected graphs, `(u,v)` and `(v,u)` describe the same logical edge.

For weighted graphs, the record typically adds `weight`:

\[
e=(u,v,w)
\]

Example:

```text
[
    (A, B, 4),
    (A, C, 7),
    (B, D, 2),
]
```

A practical edge record can include additional fields:

| Field | Meaning | Required? |
| --- | --- | --- |
| `source` | Source vertex or first endpoint | Yes |
| `target` | Target vertex or second endpoint | Yes |
| `edge_id` | Distinct edge identifier | No, but helpful |
| `weight` | Weight or cost | Problem-dependent |
| `capacity` | Edge capacity | Problem-dependent |
| `label` | Display label or edge type | Problem-dependent |
| `attributes` | Extended attributes | Problem-dependent |

Not every graph needs every field. Start with the attributes that algorithms or the application actually use.

## 4. Directed Edges and Undirected Edges

### 4.1. Directed Graphs

In a directed graph, edge `u → v` has direction from `u` to `v`. Record `(u,v)` differs from `(v,u)`:

```text
u ─────► v
```

If both directions exist, store two records:

```text
u ─────► v
u ◄───── v

edges = [(u, v), (v, u)]
```

One record does not automatically represent the reverse direction.

### 4.2. Undirected Graphs

In an undirected graph, edge `{u,v}` has no direction:

```text
u ───── v
```

Normally, we store one record per logical edge. Writing `(u,v)` or `(v,u)` is semantically equivalent. Do not automatically store an extra reverse record, as doing so would double-count an undirected edge when scanning the entire list.

### 4.3. Endpoint Convention

For undirected graphs, the order of the two endpoints can be canonicalized when needed for comparison or serialization:

- If IDs are numbers, store the smaller endpoint first.
- If IDs are strings, use a stable comparison order.
- If IDs have no natural order, use a separate canonical key or rely on `edge_id`.

Canonicalization is purely a representation convention. It does not change the edge's undirected meaning.

## 5. Parallel Edges and Self-Loops

Not every graph is a *simple graph*. In a **multigraph**, multiple distinct edges can connect the same pair of vertices.

### 5.1. Parallel Edges

For example, two separate routes connecting the same two stations:

```text
       e1
    A ===== B
     \_____/
       e2
```

The edge list may contain:

```text
[
    (edge_id=10, A, B, weight=5),
    (edge_id=11, A, B, weight=8),
]
```

The two edges share endpoints yet are two distinct entities. If only the pair `(A,B)` is used as an identifier, they cannot be distinguished when updating or deleting a specific edge.

### 5.2. Self-Loop

A self-loop is an edge connecting a vertex to itself:

```text
      ↻
      A
```

Its record has equal endpoints, e.g., `(A,A)`. A general edge list can allow self-loops. If the problem forbids them, validate and reject when adding an edge.

### 5.3. Simple Graphs

A simple graph has no self-loops and no parallel edges. If the model is a simple graph, enforce that constraint upon edge insertion. Do not blindly impose this constraint on every problem, because transportation networks, multi-link networks, or flow graphs may require parallel edges.

## 6. Why Do Edges Need Separate IDs?

If a graph has at most one edge per vertex pair and no per-edge updates, the endpoint pair may suffice to identify an edge. In a multigraph, however, separate identifiers are necessary.

A stable `edge_id` helps:

- Delete a specific edge among parallel edges.
- Update the weight or attributes of the exact edge.
- Store edge references in algorithm outputs.
- Distinguish two records sharing endpoints and weight that represent two distinct physical connections.
- Synchronize data between the edge list and auxiliary indices.

### 6.1. Edge IDs Differ from Vertex IDs

`vertex_id` identifies a node in the graph. `edge_id` identifies a specific relationship between nodes. These two identifier domains must not be mixed.

Example:

```text
vertices:
  A, B

edges:
  edge_id=101: A -- B, weight=3
  edge_id=102: A -- B, weight=3
```

The two edges have identical endpoints and weights yet different IDs, so they remain two distinct edges.

### 6.2. Auto-Incrementing IDs

A simple approach is issuing incrementing integer IDs as edges are added. An issued ID should not be arbitrarily reused if external callers may store references to it. If edge 101 is deleted, a new edge can receive 103 instead of reusing 101.

If data is imported from another system, source-provided IDs can be used, provided uniqueness is verified.

## 7. Edge Weights and Attributes

### 7.1. Weights

Weights can represent:

- Distance.
- Travel time.
- Cost.
- Latency.
- Risk level.

Example:

```text
edge_id | source | target | weight
--------|--------|--------|-------
1       | A      | B      | 4.5
2       | A      | C      | 2.0
3       | C      | D      | 6.0
```

For unweighted graphs, omit the weight field or adopt the convention that every edge has weight 1. Maintain consistency between the data and the algorithms using it.

### 7.2. Do Not Assume All Weights Are Non-Negative

Some algorithms impose weight conditions:

- Dijkstra requires non-negative edge weights.
- Bellman–Ford handles negative-weight edges and detects reachable negative cycles.
- Kruskal sorts edges by weight and handles negative weights in minimum spanning tree problems.

Therefore, the record structure should store actual values and let the algorithm validate its own input preconditions. Do not silently clamp negative weights to 0.

### 7.3. Attributes Beyond Weight

An edge can also carry:

- `capacity`: maximum capacity.
- `cost`: usage cost.
- `travel_time`: travel duration.
- `kind`: connection type.
- `enabled`: whether the edge is currently active.
- `metadata`: domain information.

Keep attributes with different meanings separate. For example, do not merge `capacity` and `weight` into one field, because flow algorithms and shortest-path algorithms use them differently.

## 8. Choosing a Data Type for Edge Records

There are several ways to store an edge record.

### 8.1. Tuple

Example:

```python
edge = ("A", "B", 4.5)
```

Advantages:

- Compact.
- Easy to iterate and unpack.
- Suitable for temporary data or short algorithms.

Limitations:

- Field positions must be remembered.
- Hard to extend with many attributes.
- Does not carry field names.

### 8.2. Dictionary

Example:

```python
edge = {
    "edge_id": 12,
    "source": "A",
    "target": "B",
    "weight": 4.5,
}
```

The advantage is readability and extensibility. Conversely, each record has higher overhead than a tuple or compact-layout object; key lookup also incurs hashing cost.

### 8.3. Dataclass

In Python, `dataclass` gives explicit field names and type definitions:

```python
from dataclasses import dataclass
from typing import Hashable


@dataclass(frozen=True, slots=True)
class Edge:
    edge_id: int
    source: Hashable
    target: Hashable
    weight: float = 1.0
```

`frozen=True` prevents mutating fields after creation; `slots=True` reduces object overhead. If edges need updates, create a new record or use a controlled mutable type.

### 8.4. Which Type to Choose?

| Type | Suitable when | Things to note |
| --- | --- | --- |
| Tuple | Short algorithms, fixed schema | Fields depend on position |
| Dictionary | Flexible schema, data interchange | Overhead and key-name typos |
| Dataclass | Application models with clear fields, needing type hints | Requires class definition |
| Parallel arrays | Large data, optimizing memory/performance | Arrays must stay synchronized |

For a graph library with a clear API, a dataclass or equivalent record type makes code easier to read and maintain.

## 9. Edge Lists and Parallel Arrays

Instead of storing one object per edge, you can store parallel arrays:

```text
edge_ids = [10, 11, 12]
sources  = [A,  A,  B]
targets  = [B,  C,  C]
weights  = [4,  7,  2]
```

Elements at index `i` across all arrays describe the same edge.

Advantages:

- Data can be contiguous and more compact.
- The weight array can be passed directly to numerical libraries.
- Useful when processing millions of edges in vectorized form or binary storage.

Disadvantages:

- Every operation must keep all arrays the same length and in the same order.
- Deleting/inserting an edge requires updating every array.
- Hard to extend schema because new arrays must be added.

This is a trade-off between memory performance and model simplicity.

## 10. Invariants of an Edge List

A valid edge-list graph should preserve these invariants:

1. Every edge in the list has both endpoints.
2. Every endpoint belongs to the vertex set `V`.
3. If `edge_id` is used, IDs are unique within the graph.
4. Edge records obey the graph's directed/undirected convention.
5. Each logical edge is stored only once under the chosen edge-list convention.
6. Parallel edges are rejected only if the model requires a simple graph.
7. Self-loops are rejected only if the problem forbids them.
8. If an auxiliary index by ID exists, it must match the edge list.

### 10.1. Endpoint Invariant

For every edge `e`:

\[
e.source\in V,\qquad e.target\in V.
\]

If `add_edge` automatically adds missing endpoints, this invariant holds automatically. If the API requires callers to add vertices first, adding an edge must reject unregistered endpoints.

### 10.2. Count and Index Invariant

If `edges` is stored alongside dictionary `edge_by_id`:

\[
|edges|=|edge\_by\_id|
\]

and every edge in the list must match the record in the dictionary under its ID. Every add/remove operation must update both places.

## 11. Implementing Edge List Graph in Python

The implementation below makes the following choices:

- A separate vertex set to preserve isolated vertices.
- An edge list where each edge has a distinct ID.
- Supports directed or undirected graphs.
- Preserves parallel edges.
- Allows self-loops; applications can add a rejection policy if needed.
- Maintains a dictionary to look up edges by ID.

`add_edge` automatically registers both endpoints. `remove_edge` deletes by ID, distinguishing parallel edges.

```python
from dataclasses import dataclass
from typing import Hashable, Iterator


@dataclass(frozen=True, slots=True)
class Edge:
    edge_id: int
    source: Hashable
    target: Hashable
    weight: float = 1.0


class EdgeListGraph:
    def __init__(self, directed=False):
        self.directed = directed
        self.vertices = set()
        self.edges = []
        self.edge_by_id = {}
        self._next_edge_id = 0

    def add_vertex(self, vertex):
        self.vertices.add(vertex)

    def add_edge(self, source, target, weight=1.0):
        self.add_vertex(source)
        self.add_vertex(target)

        edge_id = self._next_edge_id
        self._next_edge_id += 1

        edge = Edge(edge_id, source, target, weight)
        self.edges.append(edge)
        self.edge_by_id[edge_id] = edge
        return edge_id

    def get_edge(self, edge_id):
        return self.edge_by_id[edge_id]

    def remove_edge(self, edge_id):
        edge = self.edge_by_id.pop(edge_id)
        self.edges.remove(edge)
        return edge

    def iter_edges(self) -> Iterator[Edge]:
        return iter(self.edges)

    def edges_between(self, u, v):
        for edge in self.edges:
            if self.directed:
                if edge.source == u and edge.target == v:
                    yield edge
            else:
                if (
                    (edge.source == u and edge.target == v)
                    or (edge.source == v and edge.target == u)
                ):
                    yield edge

    def outgoing_edges(self, vertex):
        if vertex not in self.vertices:
            raise KeyError(vertex)

        for edge in self.edges:
            if edge.source == vertex:
                yield edge
            elif not self.directed and edge.target == vertex:
                yield edge

    def neighbors(self, vertex):
        for edge in self.outgoing_edges(vertex):
            if edge.source == vertex:
                yield edge.target
            else:
                yield edge.source

    def out_degree(self, vertex):
        if not self.directed:
            raise ValueError("out_degree is defined here for directed graphs")
        return sum(1 for edge in self.edges if edge.source == vertex)

    def in_degree(self, vertex):
        if not self.directed:
            raise ValueError("in_degree is defined here for directed graphs")
        return sum(1 for edge in self.edges if edge.target == vertex)

    def degree(self, vertex):
        if self.directed:
            raise ValueError("Use in_degree and out_degree for directed graphs")
        if vertex not in self.vertices:
            raise KeyError(vertex)

        total = 0
        for edge in self.edges:
            if edge.source == vertex and edge.target == vertex:
                total += 2
            elif edge.source == vertex or edge.target == vertex:
                total += 1
        return total

    def validate(self):
        if len(self.edges) != len(self.edge_by_id):
            return False

        seen_ids = set()
        for edge in self.edges:
            if edge.edge_id in seen_ids:
                return False
            seen_ids.add(edge.edge_id)

            if edge.edge_id not in self.edge_by_id:
                return False
            if self.edge_by_id[edge.edge_id] != edge:
                return False
            if edge.source not in self.vertices:
                return False
            if edge.target not in self.vertices:
                return False

        if seen_ids and self._next_edge_id <= max(seen_ids):
            return False

        return True
```

### 11.1. Tracing an Example

```python
graph = EdgeListGraph(directed=False)

graph.add_vertex("isolated")
e1 = graph.add_edge("A", "B", 4.5)
e2 = graph.add_edge("A", "B", 6.0)  # parallel edge
e3 = graph.add_edge("B", "C", 2.0)
e4 = graph.add_edge("C", "C", 1.0)  # self-loop

assert graph.validate()
assert len(graph.vertices) == 4
assert len(graph.edges) == 4
assert len(list(graph.edges_between("A", "B"))) == 2
assert graph.degree("C") == 3

graph.remove_edge(e1)
assert graph.validate()
assert len(list(graph.edges_between("A", "B"))) == 1
```

Vertex `isolated` still exists even though it appears in no edge. The two A–B edges are distinguished by `e1` and `e2`. The self-loop at C contributes 2 to undirected degree, while edge B–C contributes 1 more, giving `degree(C) = 3`.

## 12. Computing Vertex Degrees from an Edge List

An edge list does not pre-group neighbors by vertex. To compute degree, we typically scan all of `E`.

### 12.1. Undirected Graphs

The degree of vertex `v` is the number of edge endpoints incident to `v`. A normal edge contributes 1 to each endpoint's degree; a self-loop contributes 2 to that vertex's degree.

\[
degree(v)=\sum_{e\in E}
\begin{cases}
2 & e=(v,v)\\
1 & v\text{ is exactly one endpoint of }e\\
0 & \text{otherwise}
\end{cases}
\]

Handshaking lemma:

\[
\sum_{v\in V}degree(v)=2|E|.
\]

The lemma still holds with self-loops because a loop contributes two endpoints at the same vertex.

### 12.2. Directed Graphs

For edge `u → v`:

- Contributes 1 to `out_degree(u)`.
- Contributes 1 to `in_degree(v)`.

A self-loop `v → v` contributes 1 to both in-degree and out-degree of v.

\[
\sum_{v\in V}out\_degree(v)=|E|
\]

\[
\sum_{v\in V}in\_degree(v)=|E|.
\]

### 12.3. Why Must Isolated Vertices Be Kept?

An isolated vertex has degree 0 yet remains a member of `V`. If you only scan endpoints in the edge list to build a degree table, isolated vertices vanish. Initialize degree 0 for every vertex in `V` before accumulating edge contributions.

## 13. Query Costs on an Edge List

Let `V = |V|` be vertex count and `E = |E|` be edge count.

| Operation | Basic edge list | Explanation |
| --- | ---: | --- |
| Iterate all edges | `O(E)` | Visits each record once |
| Add edge | `O(1)` amortized | Append to list and update ID map |
| Find edge by ID | `O(1)` expected | Uses `edge_by_id` dictionary |
| Remove edge by ID | `O(E)` | Locates and removes record from list |
| Find edges between u and v | `O(E)` | Scans endpoints |
| List edges incident to v | `O(E)` | Checks every edge |
| Compute degree of one vertex | `O(E)` | Scans the entire list |
| Compute degrees of all vertices | `O(V+E)` | Initializes V then scans E |
| Sort edges | `O(E log E)` | By weight or another key |

Without an ID lookup dictionary, finding an edge by ID also takes `O(E)`. Auxiliary indices improve specific queries at the cost of `O(E)` extra memory and synchronous updates.

### 13.1. Memory Cost

An edge list requires:

\[
O(V+E)
\]

when storing a separate vertex set and one record per edge. Storing only the edge list without `V` takes `O(E)` directly but cannot preserve isolated vertices.

When each record has a fixed number of fields, space is linear in edge count. If `attributes` carries large payloads, real memory also depends on metadata size.

## 14. How Do Edge Lists and Adjacency Lists Differ?

The two representations answer different query patterns:

| Criterion | Edge list | Adjacency list |
| --- | --- | --- |
| Primary storage | One record per edge | Neighbor list per vertex |
| Iterate all edges | `O(E)` | `O(V+E)` across all lists |
| List neighbors of v | `O(E)` | `O(degree(v))` |
| Check edge u–v | `O(E)` basic | Typically `O(degree(u))`, or faster with set/map |
| Add edge | `O(1)` amortized | Usually `O(1)` amortized per endpoint |
| Store parallel edges | Natural, separate records | Can store multiple entries for same neighbor |
| Ease of sorting edges | Very convenient | Usually requires collecting or scanning lists |
| Ease of BFS/DFS | Poor if scanning edges per expansion | Good via direct neighbor access |

Edge lists usually suit algorithms that inspect all edges. Adjacency lists usually suit algorithms that repeatedly expand from a vertex to its neighbors.

## 15. Converting an Edge List to an Adjacency List

For directed graphs, each edge `u → v` adds `v` to `u`'s outgoing adjacency list.

For undirected graphs, an edge `{u,v}` adds each endpoint to the other's list. For a self-loop, adjacency list conventions often record it twice in the same list to reflect both loop endpoints when computing degree; some neighbor APIs may prefer listing the adjacent vertex only once. Choose the intent explicitly.

Conversion example:

```python
def to_adjacency_list(graph):
    adjacency = {vertex: [] for vertex in graph.vertices}

    for edge in graph.edges:
        adjacency[edge.source].append(
            (edge.target, edge.edge_id, edge.weight)
        )

        if not graph.directed:
            adjacency[edge.target].append(
                (edge.source, edge.edge_id, edge.weight)
            )

    return adjacency
```

In this version, an undirected self-loop is added twice to the same list. Parallel edges also create multiple distinct entries since each edge has its own `edge_id`.

### 15.1. Why Keep `edge_id` in the Adjacency List?

If only neighbor and weight are stored, two parallel edges sharing neighbor and weight cannot be distinguished when deleting or updating a specific edge. Keeping `edge_id` lets the adjacency list refer back to the original record.

If the application only needs pathfinding and does not manipulate individual edges, IDs can be omitted to save memory. That is a workload-driven decision.

## 16. Which Algorithms Suit an Edge List?

### 16.1. Kruskal

Kruskal's algorithm needs to sort all edges by weight. An edge list is the natural input:

1. Copy or sort the edge list in ascending order of weight.
2. Use DSU to check whether the two endpoints are already in the same component.
3. If in different components, select the edge and union the two sets.
4. Stop once `V-1` edges are chosen in a connected graph.

Sorting costs `O(E log E)`. DSU operations are nearly constant amortized, so sorting usually dominates.

### 16.2. Bellman–Ford

Bellman–Ford iterates over all edges to relax distances:

\[
dist[v]\gets\min(dist[v],dist[u]+w(u,v)).
\]

An edge list lets us scan all `E` directly in each pass. Over up to `V-1` passes, time complexity is `O(VE)`, plus one pass to check negative cycles.

### 16.3. BFS and DFS

BFS/DFS frequently need to list the neighbors of the current vertex. Using a raw edge list, expanding each vertex may scan all `E`; across many vertices, total cost can reach `O(VE)`.

Converting to an adjacency list typically lets BFS/DFS run in `O(V+E)`.

### 16.4. Dijkstra

Dijkstra needs outgoing edges from the newly selected vertex. A raw edge list does not provide fast outgoing-edge lists, forcing full scans. An adjacency list is generally better suited for Dijkstra on sparse graphs.

An edge list can still serve as the input format; the program can convert it into an adjacency list before running.

## 17. Sorting and Filtering Edges

One advantage of an edge list is operating across full records:

- Sort by weight.
- Filter edges by type.
- Extract edges whose capacity exceeds a threshold.
- Find edges whose endpoints belong to a group.
- Export data for external analysis tools.

Sorting example:

```python
sorted_edges = sorted(
    graph.edges,
    key=lambda edge: (edge.weight, edge.edge_id),
)
```

Adding `edge_id` as a secondary key keeps output deterministic when multiple edges share the same weight. If only weight order matters, `edge.weight` alone suffices.

### 17.1. Do Not Mutate the List While Iterating

Deleting or inserting directly in a list during iteration can skip or revisit elements depending on the mutation. Safe alternatives:

- Build a new result list when filtering.
- Collect IDs to delete, then delete after the loop.
- Use an appropriate structure if updates happen continuously.

## 18. Removing and Updating Edges

### 18.1. Removing by ID

With a dedicated ID, a dictionary finds the record in expected `O(1)`. However, if edges live in a Python list, removing an element from the list still needs finding its position and shifting subsequent elements, totaling `O(E)`.

If removals are very frequent:

- Use a dictionary as the primary edge store mapping `edge_id → Edge`.
- Use a structure supporting fast deletion or a linked list with handles.
- Use a position array and swap-delete if edge ordering does not matter.

Each choice trades off iteration order, memory, and index complexity.

### 18.2. Updating Weights

If records are immutable, update by creating a new record with the same ID and replacing the old record in storage. When maintaining both a list and a map, update both.

A simpler approach is keeping the dictionary as the primary store and generating an edge list when exporting or sorting. Updates by ID become easier, though iteration order must be defined separately.

### 18.3. Removing Vertices

Removing a vertex usually entails deleting all edges incident to it. With a raw edge list, filtering out matching records requires scanning all edges in `O(E)`.

Then remove the vertex from `V`. An auxiliary endpoint index makes this faster at the cost of maintaining that index on every edge addition/removal.

## 19. Storage, Serialization, and Data Interchange

Edge lists serialize cleanly to files because each edge is an independent record. A simple CSV format:

```text
edge_id,source,target,weight
10,A,B,4.5
11,A,C,2.0
12,C,D,6.0
```

However, to reconstruct the exact graph, an edge file alone may be insufficient because isolated vertices do not appear in it. A companion vertex file can be stored:

```text
vertex_id
A
B
C
D
isolated
```

When importing data:

1. Read the vertex set.
2. Create vertices first.
3. Read each edge record.
4. Validate endpoint existence or apply an auto-add policy.
5. Validate duplicate IDs, weight types, and direction rules.
6. Verify invariants after import.

### 19.1. Data Formats Need to Record Graph Conventions

Files should explicitly state:

- Whether the graph is directed or undirected.
- Whether parallel edges are allowed.
- Whether self-loops are allowed.
- Units and meaning of `weight`.
- Rules for handling missing endpoints.

Without this metadata, the exact same list of records can be interpreted as different graphs.

## 20. Common Mistakes

### Mistake 1 — Storing only edges and forgetting the vertex set

Isolated vertices vanish. Store `V` separately if they are valid members of the graph.

### Mistake 2 — Storing two records for one undirected edge

If the edge list convention stores one record per undirected edge, adding a reverse record doubles edge counts and all edge-based totals.

### Mistake 3 — Treating `(u,v)` and `(v,u)` as distinct in an undirected graph

Both pairs represent the same logical edge in an undirected graph. Canonicalize endpoints when a comparison key is needed.

### Mistake 4 — Merging parallel edges

Two edges with the same endpoints can be two distinct connections. Merge them only when the problem model requires a simple graph or defines an explicit aggregation rule.

### Mistake 5 — Not assigning separate IDs to parallel edges

You cannot delete or update a specific edge if you identify edges solely by endpoint pairs. Use edge IDs when per-edge operations are needed.

### Mistake 6 — Confusing `weight` with `capacity`

`weight` represents cost/length in path algorithms; `capacity` is a flow limit. These two fields carry distinct semantics.

### Mistake 7 — Assuming weights are non-negative by default

Some algorithms accept negative weights. Check algorithm preconditions rather than silently altering data.

### Mistake 8 — Counting a self-loop's degree as 1 in an undirected graph

A self-loop has two endpoints at the same vertex, thus contributing 2 to undirected degree.

### Mistake 9 — Forgetting the reverse direction when converting an undirected graph to an adjacency list

An undirected edge must appear in both endpoints' adjacency lists. For self-loops, standard degree conventions typically add two entries at the same vertex.

### Mistake 10 — Using a raw edge list for heavy neighbor queries

Every neighbor lookup scans `E`. If BFS/DFS is the main operation, an adjacency list is usually better.

### Mistake 11 — Deleting from the map while forgetting the list

The two storage views fall out of sync. Every update operation must preserve auxiliary index invariants.

### Mistake 12 — Assuming list position is an edge identifier

Deletions or sorting change positions. Use a stable `edge_id` instead of current list index.

## 21. Self-Check Exercises

**Exercise 1 — Isolated vertex.** A graph has `V = {A,B,C,D}` and `E = {(A,B),(B,C)}`. Which vertex is isolated? Why is an edge list insufficient to infer all of V?

**Exercise 2 — Directed.** Given edge `A → B`, can we infer `B → A` exists? Write the list if both directions exist.

**Exercise 3 — Undirected.** Why is an edge `{A,B}` usually stored only once in an edge list?

**Exercise 4 — Parallel edges.** Two separate routes connect A and B. Which field is needed to delete just one route?

**Exercise 5 — Self-loop.** How much does a self-loop at C contribute to C's degree in an undirected graph?

**Exercise 6 — Directed degree.** Given edges `A→B`, `C→B`, `B→B`, calculate the in-degree and out-degree of B.

**Exercise 7 — Complexity.** Why is finding an edge between u and v in a basic edge list `O(E)`?

**Exercise 8 — ID index.** A dictionary makes finding an edge by ID fast, yet why is removing from a Python list still `O(E)`?

**Exercise 9 — Choosing representation.** Do Kruskal and BFS tend to fit an edge list or an adjacency list? Explain.

**Exercise 10 — Weights.** Why can an edge record structure store negative weights while Dijkstra must still reject graphs with negative edges?

**Exercise 11 — Conversion.** How is an undirected edge A–B converted to an adjacency list? If A=B, how should standard degree conventions handle it?

**Exercise 12 — Invariants.** List at least four invariants to check when an edge list has IDs and an `edge_by_id` index.

### Selected Answer Hints

- **Exercise 1:** D is isolated; the edge list does not record D because D is not an endpoint of any edge.
- **Exercise 2:** No. If both directions exist, store `(A,B)` and `(B,A)` as two records.
- **Exercise 3:** Because an edge list stores one record per logical edge; adding the reverse would double-count it.
- **Exercise 4:** A unique `edge_id` per route/edge.
- **Exercise 5:** 2.
- **Exercise 6:** `in-degree(B)=3` and `out-degree(B)=1`; the self-loop contributes one to each.
- **Exercise 7:** You must check the endpoints of up to E records without a vertex-pair index.
- **Exercise 8:** The list must search for the element and shift elements after the removed position; the dictionary only speeds up the ID lookup step.
- **Exercise 9:** Kruskal works well with an edge list because it sorts all edges; BFS works well with an adjacency list because it needs per-vertex neighbors.
- **Exercise 10:** An edge list is a general data model; weight restrictions are preconditions of Dijkstra's algorithm.
- **Exercise 11:** Add B to `adjacency[A]` and A to `adjacency[B]`. For an undirected self-loop, standard degree convention counts two endpoints at the same vertex.
- **Exercise 12:** Endpoints belong to V; IDs are unique; list and map have equal size; map points to matching record; each edge is stored per direction convention; next ID does not collide with issued IDs.

## 22. Key Takeaways

An edge list stores a graph as one record per logical edge, while the vertex set must be maintained separately to avoid losing isolated vertices. Basic records contain two endpoints and can extend with `edge_id`, weight, capacity, and metadata. Directed graphs distinguish `(u,v)` from `(v,u)`; undirected graphs usually store one record per edge `{u,v}`. Separate IDs distinguish parallel edges and allow updating/deleting specific edges. An edge list iterates all edges in `O(E)` and appends in `O(1)` amortized, though neighbor queries and single-vertex degree queries usually take `O(E)`. This structure suits Kruskal, Bellman–Ford, edge filtering/sorting, and data exchange; BFS/DFS or Dijkstra generally require an adjacency list for efficient neighbor access. Always preserve direction conventions, self-loop rules, parallel edges, weights, and auxiliary index invariants.
