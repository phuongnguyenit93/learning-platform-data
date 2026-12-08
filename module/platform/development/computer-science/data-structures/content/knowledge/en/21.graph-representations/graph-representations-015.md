# Comparing Vertex Objects with Contiguous Index Arrays

When implementing a graph, each vertex can be represented as an **individual object** carrying attributes and a neighbor list, or each vertex can be assigned a **contiguous integer index** with data stored in arrays. Both approaches represent the exact same graph, yet they differ in memory layout, access patterns, update cost, and traversal speed.

Object-based representations are often easier to read and convenient when each vertex holds rich business data or the graph mutates frequently. Index-based representations let algorithms operate on compact data, reduce pointer indirection, and improve cache utilization. For large static graphs, adjacency lists can be compressed into **CSR** (*Compressed Sparse Row*) to store edges in contiguous arrays.

This lesson belongs to the **Graph Representations** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, emphasizing invariants, operations, and time/space complexity to pick the right structure. This lesson focuses on **comparing vertex objects with contiguous index arrays**, covering data models, memory overhead, locality, identifier mapping, BFS implementation, graph updates, and workload-based selection.

After this lesson, you will be able to:

- Describe a graph where vertices are objects holding direct neighbor references.
- Describe a graph where vertices are numbered `0` to `V-1` and data resides in arrays.
- Distinguish indexed adjacency lists from CSR storing edges in one contiguous buffer.
- Explain the costs of pointers, object headers, hash maps, and per-object allocations.
- Explain cache locality and why arrays often favor graph traversal loops.
- Map labels or vertex objects to stable indices.
- Implement and compare BFS across both representations.
- Choose a model based on update requirements, memory, query types, and graph size.

## 1. Two Views of the Same Graph

A graph consists of vertex set `V` and edge set `E`. In a directed graph, edge `(u,v)` goes from `u` to `v`; in an undirected graph, edges represent symmetric relationships.

Consider a road network:

```text
A ---- B ---- C
       |
       D

Undirected edges:
(A,B), (B,C), (B,D)
```

This graph has four vertices and three edges. It can be stored via objects or via indices.

### 1.1. Vertices as Objects

Each vertex is an object holding an identifier and a neighbor list:

```python
class Vertex:
    def __init__(self, label: str):
        self.label = label
        self.neighbors: list[Vertex] = []


a = Vertex("A")
b = Vertex("B")
c = Vertex("C")
d = Vertex("D")

a.neighbors.append(b)
b.neighbors.extend([a, c, d])
c.neighbors.append(b)
d.neighbors.append(b)
```

`b.neighbors` holds direct references to objects `a`, `c`, and `d`. When traversing, the algorithm grabs an object and reads its `neighbors` attribute.

If vertices need lookup by label, a dictionary is commonly added:

```python
vertices = {
    vertex.label: vertex
    for vertex in (a, b, c, d)
}

start = vertices["A"]
```

### 1.2. Vertices as Integer Indices

Assign contiguous indices:

| Label | Index |
| --- | ---: |
| A | 0 |
| B | 1 |
| C | 2 |
| D | 3 |

The adjacency list stores integer indices of neighboring vertices:

```python
labels = ["A", "B", "C", "D"]
adj = [
    [1],          # A
    [0, 2, 3],    # B
    [1],          # C
    [1],          # D
]
```

Vertex `u` is represented by an integer; its neighbors sit in `adj[u]`. Other properties such as color, distance, BFS parent, or vertex weight can live in parallel arrays:

```python
visited = [False] * len(labels)
distance = [-1] * len(labels)
parent = [-1] * len(labels)
```

Here `distance[u]` and `parent[u]` belong to vertex index `u`.

### 1.3. The Graph Itself Does Not Change

Both representations are merely two encodings. Given the same vertices and edges, they must produce identical answers for:

- Which vertices are adjacent to a given vertex.
- Which paths exist.
- Number of connected components.
- Outputs of BFS/DFS and other graph algorithms.

Differences lie in data mapping and execution costs, not in the mathematical definition of the graph.

## 2. Vertex-Object Representation

In an object-oriented model, each vertex can encapsulate business data and references to other vertices.

Social network example:

```python
class Person:
    def __init__(self, user_id: str, name: str):
        self.user_id = user_id
        self.name = name
        self.following: set[Person] = set()


alice = Person("u-101", "Alice")
bob = Person("u-205", "Bob")

alice.following.add(bob)
```

The `Person` object is both a vertex and a holder of domain attributes. Edges are represented by references from Alice to Bob.

### 2.1. Structure and Operations

An object graph typically has:

- One object per vertex.
- One list or set of neighbors inside each vertex.
- One dictionary mapping ID/label to object if lookup by ID is needed.
- Other attributes attached directly to the object.

Common operations:

| Operation | Typical cost |
| --- | --- |
| Access attribute of a vertex given its reference | `O(1)` |
| Find vertex by ID via dictionary | Average `O(1)` |
| Iterate neighbors of `u` | `O(degree(u))` |
| Add edge to neighbor list | `O(1)` amortized |
| Add edge to neighbor set | Average `O(1)` |
| Check edge in neighbor set | Average `O(1)` |
| Remove edge from neighbor list | `O(degree(u))` |
| Remove edge from neighbor set | Average `O(1)` |

For undirected graphs, adding or removing an edge generally updates both neighbor lists.

### 2.2. Advantages

- Code closely mirrors the domain model: `person.following`, `city.roads`, `service.dependencies`.
- Each vertex can hold rich, heterogeneous data fields.
- Easy to attach behaviors or methods onto vertices.
- Adding new vertices is natural; no renumbering of existing data is required.
- Direct references are convenient when other application modules already hold object references.

### 2.3. Costs

Each object typically carries an object header, attribute storage, and references to other objects. Neighbor lists hold references rather than placing vertex data contiguously.

- Many small objects may be allocated at scattered heap addresses.
- Each reference requires dereferencing to reach the target object.
- Sets/dictionaries require hash tables and metadata.
- The garbage collector or allocator must manage many objects.
- Algorithm loops often jump across disparate memory regions.

In languages with heavy object models like Python, the fixed per-object overhead can be several times larger than a raw integer or a single data field.

## 3. Contiguous-Index Representation

In the indexed model, each vertex receives an integer in `[0, V)`. Attributes reside at corresponding array slots.

### 3.1. Index Arrays and Adjacency Lists

A common form is an array of adjacency lists:

```python
labels = ["A", "B", "C", "D"]
adj = [[1], [0, 2, 3], [1], [1]]

# Parallel properties indexed by vertex index.
weight = [1.0, 2.5, 1.2, 3.0]
visited = bytearray(len(labels))
distance = [-1] * len(labels)
```

Vertex index `u` acts as the key to every corresponding property. For example, `weight[u]` is vertex `u`'s weight, and `adj[u]` is its neighbor list.

This is an **indexed adjacency list**. The outer array is contiguously ordered by index, yet each `adj[u]` can still occupy its own separate memory block.

### 3.2. CSR: Storing Edges in Contiguous Arrays

When a graph changes infrequently and needs fast traversal, adjacency lists can be stored as CSR (*Compressed Sparse Row*). CSR uses two main arrays:

- `offsets`: length `V+1`, marking each vertex's neighbor slice.
- `neighbors`: concatenates all adjacency lists into one array of length `2E` for undirected graphs or `E` for directed graphs.

Neighbors of vertex `u` lie in:

`neighbors[offsets[u]:offsets[u+1]]`.

Example:

```text
adj:
0: [1]
1: [0, 2, 3]
2: [1]
3: [1]

offsets   = [0, 1, 4, 5, 6]
neighbors = [1, 0, 2, 3, 1, 1]

Vertex 1 has neighbors[1:4] = [0, 2, 3].
```

`offsets[u]` is the start position; `offsets[u+1]` is the position right past the last neighbor. All neighbors of a vertex therefore sit contiguously.

### 3.3. Edge Weights

For weighted graphs, an `edge_weights` array can run parallel to `neighbors`:

```text
neighbors    = [1, 0, 2, 3, 1, 1]
edge_weights = [4, 4, 7, 2, 7, 2]
offsets      = [0, 1, 4, 5, 6]
```

`neighbors[p]` and `edge_weights[p]` describe the same edge. Preserve the invariant that both arrays have identical length and elements at the same index belong to the same edge.

## 4. Why Do Arrays Often Have Better Locality?

CPUs do not fetch solely the exact single element requested; they fetch cache lines spanning multiple contiguous bytes. When a program accesses nearby elements, a single cache line load serves multiple subsequent reads.

### 4.1. Access Through Objects

With an adjacency list storing objects:

1. Read a reference from the list.
2. Dereference to the vertex object.
3. Read that object's attributes or neighbor list.
4. Repeat for subsequent objects.

Objects can be scattered across the heap, forcing the CPU to load many different cache lines. This is pointer chasing.

### 4.2. Access Through Indices

With CSR:

1. Read two offsets for vertex `u`.
2. Scan a contiguous slice inside `neighbors`.
3. Take index `v` and read `distance[v]`, `visited[v]`, or `weight[v]`.

Reading the neighbor list proceeds sequentially over one array. Hardware prefetchers and caches work much more effectively across many workloads.

### 4.3. Layout Comparison Diagram

```text
Objects:
adj[A] -> object B -> adj[B] -> object C ...
   |          |          |
   v          v          v
memory     memory     memory
potentially scattered

CSR:
offsets[u] --------+
                   v
neighbors: [ ... v0 v1 v2 v3 v4 ... ]
                   ^^^^^^^^^
                   contiguous slice of u
```

Good locality does not mean every indexed access is sequential. `visited[v]` can still jump randomly if neighbor indices are scattered. The clearest win is that edge lists themselves are stored sequentially, and per-vertex metadata arrays pack tightly.

## 5. Memory: Element Counts and Fixed Overhead

For a graph with `V` vertices and `E` edges:

- An object adjacency list still needs `O(V+E)` references and structures.
- An indexed adjacency list needs `O(V+E)` index entries.
- CSR needs `O(V+E)` elements across `offsets` and `neighbors`.

All three share the same asymptotic complexity order. Real-world differences come from element sizes, object counts, spare capacity, and metadata.

### 5.1. Memory Components

| Component | Object graph | Indexed adjacency list | CSR |
| --- | --- | --- | --- |
| Vertices | Objects and attributes | Indices, attribute arrays | Indices, attribute arrays |
| Edges | Object references or set entries | Integers inside neighbor lists | Integers inside `neighbors` array |
| Outer structure | May need ID map | Outer array by vertex | `offsets` |
| Allocations | Many objects/lists/sets | Outer array and inner lists | Few large arrays |
| Slack/overhead | List/set capacity, object headers | Inner list capacities | Usually minimal slack once packed |
| Algorithm metadata | Often attached to objects or maps | Parallel arrays | Parallel arrays |

### 5.2. CSR Estimation Example

Suppose an undirected graph has:

- `V = 1,000,000` vertices.
- `E = 5,000,000` edges.
- Each index uses a 32-bit integer.

CSR requires:

- `offsets`: `V+1` integers, roughly 4 MB.
- `neighbors`: `2E` integers, roughly 40 MB.
- Total for both arrays: roughly 44 MB, excluding weights, label strings, extra capacities, or algorithm arrays.

With 64-bit indices, the two arrays total roughly 88 MB. A 32-bit weight array per directed entry adds roughly 40 MB.

These are packed data sizes, such as typed arrays or vectors in systems languages. A Python `list[int]` holds references to integer objects and incurs far greater overhead; never use 4 bytes as the actual cost of an `int` element inside a Python list.

### 5.3. Quantifying Object Graphs

There is no fixed byte count for an object graph because it depends on:

- Language and runtime.
- Object header size.
- Whether objects use per-instance attribute dicts or compact slot layouts.
- Whether lists or sets store neighbors.
- Allocator and garbage collector behavior.
- Whether an ID-to-object map is maintained.

Use a profiler or measure runtime memory on real data. The reliable structural conclusion is that object graphs pay extra per-object and reference overhead, whereas CSR has a tighter, sequential edge layout.

## 6. Mapping Identifiers to Indices

In business data, vertices often have IDs like strings, UUIDs, or objects. Array-based algorithms need contiguous integers. Maintain a bidirectional mapping:

- `id_to_index`: external ID → internal index.
- `index_to_id`: internal index → external ID.

Example:

```python
vertex_ids = ["server-a", "server-b", "server-c"]
id_to_index = {
    vertex_id: index
    for index, vertex_id in enumerate(vertex_ids)
}

assert id_to_index["server-b"] == 1
assert vertex_ids[1] == "server-b"
```

Dictionary ID lookup runs in average `O(1)`. Once converted to indices, algorithm loops work purely with integers.

### 6.1. Converting Objects to Indices

If the application already holds vertex objects:

```python
vertices = [a, b, c, d]
object_to_index = {
    vertex: index
    for index, vertex in enumerate(vertices)
}

adj = [[] for _ in vertices]
adj[object_to_index[a]].append(object_to_index[b])
```

Crucial requirement: objects used as dictionary keys must have consistent `__hash__` and `__eq__`. If hashes or equality fields mutate after placing an object in a dict/set, lookups can fail.

To distinguish objects purely by identity, use identity semantics (e.g., classes without value-based equality) or a dedicated immutable ID. Never use mutable display names as structural identifiers.

### 6.2. How Stable Must Indices Be?

If a graph is built once and analyzed, vertices can simply be numbered `0` to `V-1` in input order.

If vertices can be deleted:

- Deleting from the middle of an array and compacting shifts all subsequent indices.
- Leaving gaps keeps old indices stable, though arrays are no longer dense.
- Use a free list to recycle slots.
- Use `(index, generation)` handles to detect stale references after slot reuse.
- Periodically compact/remap when all related references can be updated.

An array index is not automatically a persistent ID. If indices are stored externally long-term, define a clear contract around stability and lifecycle.

## 7. Implementing Both Representations in Python

The examples below store an unweighted undirected graph. To keep code readable, the object model places vertex objects directly in neighbor lists; the indexed model uses integers.

### 7.1. Object Adjacency List

```python
class Vertex:
    def __init__(self, label: str):
        self.label = label
        self.neighbors: list[Vertex] = []


class ObjectGraph:
    def __init__(self):
        self.vertices: dict[str, Vertex] = {}

    def add_vertex(self, label: str) -> Vertex:
        if label not in self.vertices:
            self.vertices[label] = Vertex(label)
        return self.vertices[label]

    def add_edge(self, left: str, right: str) -> None:
        u = self.add_vertex(left)
        v = self.add_vertex(right)
        u.neighbors.append(v)
        v.neighbors.append(u)


graph = ObjectGraph()
graph.add_edge("A", "B")
graph.add_edge("B", "C")
graph.add_edge("B", "D")
```

This snippet assumes no duplicate edges are added. If multigraphs are permitted, neighbor lists can retain multiple entries of the same neighbor. To forbid duplicates, use sets or check before appending.

### 7.2. Indexed Adjacency List

```python
class IndexedGraph:
    def __init__(self):
        self.labels: list[str] = []
        self.index: dict[str, int] = {}
        self.adj: list[list[int]] = []

    def add_vertex(self, label: str) -> int:
        existing = self.index.get(label)
        if existing is not None:
            return existing

        vertex_id = len(self.labels)
        self.index[label] = vertex_id
        self.labels.append(label)
        self.adj.append([])
        return vertex_id

    def add_edge(self, left: str, right: str) -> None:
        u = self.add_vertex(left)
        v = self.add_vertex(right)
        self.adj[u].append(v)
        self.adj[v].append(u)


indexed = IndexedGraph()
indexed.add_edge("A", "B")
indexed.add_edge("B", "C")
indexed.add_edge("B", "D")

assert indexed.index["B"] == 1
assert indexed.adj[1] == [0, 2, 3]
```

`labels` converts indices back to labels. Internal algorithms need only `adj` and integer arrays.

## 8. BFS on Both Representations

BFS provides a clear comparison: the algorithm maintains a visited set/array and a queue; the main difference is whether queue items are objects or integer indices.

### 8.1. Object-Based BFS

```python
from collections import deque


def bfs_objects(graph: ObjectGraph, start_label: str) -> list[str]:
    start = graph.vertices[start_label]
    visited = {start}
    queue = deque([start])
    order = []

    while queue:
        u = queue.popleft()
        order.append(u.label)

        for v in u.neighbors:
            if v not in visited:
                visited.add(v)
                queue.append(v)

    return order


assert bfs_objects(graph, "A") == ["A", "B", "C", "D"]
```

`visited` is a set of objects. Insertions and checks rely on object hash and equality.

### 8.2. Index-Based BFS

```python
from collections import deque


def bfs_indexed(graph: IndexedGraph, start_label: str) -> list[str]:
    start = graph.index[start_label]
    visited = bytearray(len(graph.labels))
    queue = deque([start])
    visited[start] = 1
    order = []

    while queue:
        u = queue.popleft()
        order.append(graph.labels[u])

        for v in graph.adj[u]:
            if not visited[v]:
                visited[v] = 1
                queue.append(v)

    return order


assert bfs_indexed(indexed, "A") == ["A", "B", "C", "D"]
```

In this Python example, `adj` is still a list of Python lists containing Python integer objects, not packed CSR. Even so, it avoids storing vertex object references in every edge and uses a `bytearray` for `visited` flags.

### 8.3. BFS Complexity

With adjacency lists, both approaches have:

- Time: `O(V+E)` for directed graphs; for undirected graphs, each edge appears in two adjacency lists, still `O(V+E)`.
- Auxiliary space: `O(V)` for `visited` and the queue.

Big-O is identical. Actual runtime differences stem from hash lookups, object dereferencing, memory layout, allocations, and runtime behavior. Do not draw performance conclusions purely from asymptotic complexity.

## 9. CSR and Traversing Contiguous Edge Arrays

To achieve a truly compressed layout, convert adjacency lists into `offsets` and `neighbors` arrays.

### 9.1. Building CSR from an Edge List

The example below builds CSR for an undirected graph. Each edge `(u,v)` is added in both directions:

```python
def build_csr(
    vertex_count: int,
    edges: list[tuple[int, int]],
) -> tuple[list[int], list[int]]:
    degree = [0] * vertex_count

    for u, v in edges:
        degree[u] += 1
        degree[v] += 1

    offsets = [0] * (vertex_count + 1)
    for u in range(vertex_count):
        offsets[u + 1] = offsets[u] + degree[u]

    neighbors = [0] * offsets[-1]
    cursor = offsets[:-1].copy()

    for u, v in edges:
        neighbors[cursor[u]] = v
        cursor[u] += 1
        neighbors[cursor[v]] = u
        cursor[v] += 1

    return offsets, neighbors


edges = [(0, 1), (1, 2), (1, 3)]
offsets, neighbors = build_csr(4, edges)

assert offsets == [0, 1, 4, 5, 6]
assert neighbors[offsets[1]:offsets[2]] == [0, 2, 3]
```

The code uses Python lists to illustrate the algorithm. In memory-tight implementations, store `offsets` and `neighbors` using `array`, NumPy typed arrays, or 32/64-bit integer vectors.

### 9.2. Running BFS on CSR

```python
def bfs_csr(
    vertex_count: int,
    offsets: list[int],
    neighbors: list[int],
    start: int,
) -> list[int]:
    visited = bytearray(vertex_count)
    visited[start] = 1
    queue = deque([start])
    order = []

    while queue:
        u = queue.popleft()
        order.append(u)

        for pos in range(offsets[u], offsets[u + 1]):
            v = neighbors[pos]
            if not visited[v]:
                visited[v] = 1
                queue.append(v)

    return order


assert bfs_csr(4, offsets, neighbors, 0) == [0, 1, 2, 3]
```

Each neighbor scan reads sequentially across a slice of `neighbors`, without fetching a separate inner list per vertex.

### 9.3. CSR Invariants

A valid CSR must satisfy:

1. `len(offsets) == V+1`.
2. `offsets[0] == 0`.
3. `offsets` is non-decreasing.
4. `offsets[V] == len(neighbors)`.
5. Neighbors of `u` occupy the half-open slice `[offsets[u], offsets[u+1])`.
6. For undirected graphs, each edge `(u,v)` has both arcs `u -> v` and `v -> u`.

If weighted, `edge_weights` must have the same length and stay position-aligned with `neighbors`.

## 10. Dynamic Updates and Conversion Costs

Object adjacency lists and indexed adjacency lists fit graphs needing frequent vertex/edge insertions or deletions. CSR fits best when the graph is relatively stable and mainly queried/traversed.

### 10.1. Adding an Edge

| Representation | Adding an edge |
| --- | --- |
| Object + neighbor list | Append to one or two lists, `O(1)` amortized |
| Object + neighbor set | Insert into set, average `O(1)` |
| Indexed adjacency list | Append index to neighbor list, `O(1)` amortized |
| CSR | Usually requires rebuild or auxiliary delta buffer |

### 10.2. Removing an Edge

- With neighbor sets, removal can be average `O(1)` if objects/IDs hash stably.
- With neighbor lists, searching and removing a neighbor typically takes `O(degree(u))`.
- With CSR, deleting directly inside contiguous arrays shifts elements or leaves tombstones; usually rebuild or use a delta structure.

### 10.3. Adding and Removing Vertices

An object graph can instantiate a new object and add it to the dictionary. Deleting an object requires detaching edges referencing it so neighbors do not keep deleted objects alive.

An indexed graph can issue the next index via `len(labels)`. Deleting a vertex is harder if indices must remain dense:

- Compacting the array shifts indices of other vertices.
- Leaving gaps requires active/inactive status flags.
- Reusing slots requires generation counters to prevent stale handles.

CSR is typically rebuilt after a batch of updates. If frequent updates are needed, pair a base CSR with a small delta adjacency buffer and merge periodically; algorithms must then read both regions.

## 11. Python: Index Arrays Are Not Necessarily Packed Integer Arrays

This is crucial when benchmarking in Python.

- `list[int]` is an array of references to Python objects; each integer is typically a separate object.
- `list[list[int]]` adds a list object per vertex plus references to integer objects.
- `bytearray` stores contiguous bytes, ideal for 0/1 `visited` flags.
- `array('I')`, `array('Q')`, or NumPy arrays store fixed-width integers in a tightly packed form.

Thus, an indexed adjacency list in Python eliminates vertex object references on edges yet does not automatically match the memory footprint of `uint32_t[]` in C. To realize packed CSR advantages, choose an appropriate integer array storage type.

In C/C++/Rust, `vector<int>` or integer slices store values contiguously. An array of structs can also pack vertex fields contiguously; however, if each struct holds a pointer to a separate neighbor list, edge storage can still be scattered.

## 12. Comprehensive Comparison Table

| Criterion | Object vertices | Indexed adjacency list | CSR |
| --- | --- | --- | --- |
| Identifier in algorithms | Object reference | Integer `0..V-1` | Integer `0..V-1` |
| Neighbors | Object references | Indices inside inner lists | Indices inside array slice |
| Vertex attributes | Fields on object | Parallel arrays | Parallel arrays |
| Lookup by external ID | Dictionary to object | Dictionary to index | Dictionary to index if needed |
| Neighbor iteration | `O(degree)` | `O(degree)` | `O(degree)` |
| Asymptotic memory | `O(V+E)` | `O(V+E)` | `O(V+E)` |
| Memory constant factor | Typically high | Moderate | Typically low |
| Edge cache locality | Usually lower | Depends on inner list layout | High for contiguous edge slices |
| Add edge | Easy | Easy | Needs rebuild/delta |
| Remove edge | Easier with sets | Depends on list/set | Usually rebuild/tombstone |
| Implementation | Natural for domain objects | Balance of simplicity and speed | More complex to build/update |
| Best suited for | Dynamic graphs, rich metadata | General algorithms, moderate updates | Large, static, read-heavy graphs |

## 13. Choosing a Representation by Workload

### 13.1. Choose Objects When

- Vertices correspond to domain entities with many attributes.
- The application frequently adds/removes vertices and edges.
- Code readability matters and other modules already hold object references.
- The graph is not so large that object overhead dominates memory.
- Different vertices may carry heterogeneous data types or behaviors.

Examples: relationship graphs of services, users, devices, or objects inside a diagram editor.

### 13.2. Choose Indexed Adjacency Lists When

- Algorithms need per-vertex arrays like `visited`, `distance`, `parent`, `color`.
- Vertices have external IDs that can map to internal indices.
- The graph undergoes moderate updates.
- You want to avoid holding object references in every edge.
- You want a straightforward representation before deeper optimization.

This is often the balanced default for algorithmic problems and moderately dynamic applications.

### 13.3. Choose CSR When

- The graph is large and relatively static.
- Most time goes into BFS, PageRank, shortest paths, or scanning all edges.
- RAM and cache locality are critical.
- Updates can be batched and rebuilt.
- You want to serialize or transfer graph data as flat arrays.

CSR frequently appears in high-performance graph processing, sparse graphs, and data analytics pipelines.

### 13.4. Hybrid Model

A system does not have to use a single representation across every layer:

1. The API layer accepts objects or business IDs.
2. An adapter maps IDs to internal indices.
3. Core algorithms run on indexed adjacency lists or CSR.
4. Index results map back to IDs/objects at the API boundary.

This keeps APIs ergonomic while giving core algorithms a compact layout. Manage mapping lifecycles carefully so indices never point to the wrong vertex after deletions or slot reuse.

## 14. Fair Benchmarking

Do not conclude that object graphs are slower than CSR from a single tiny example. Measure the exact same graph and operation sequence.

Measure:

- Structure build time.
- Peak memory after construction.
- BFS/DFS time on a single component and across the whole graph.
- Full edge iteration time.
- Vertex lookup time by ID.
- Edge addition/removal time if the workload updates.
- p50/p95 latencies if running inside a latency-sensitive service.

Hold constant:

- Vertex count, edge count, and graph direction.
- Traversal order and starting vertex.
- Duplicate-edge handling rules.
- Weight representation.
- Runtime environment and input dataset.

In Python, benchmark both `list[int]` and typed arrays when evaluating packed-array benefits. On tiny graphs, object creation or runtime startup can dwarf traversal time.

## 15. Common Mistakes

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Thinking the outer array of `list[list[int]]` makes all edges contiguous | Each inner list still has separate allocation | Distinguish indexed adjacency lists from CSR |
| Thinking Python `list[int]` is a packed integer array | Underestimates real memory usage | Use typed arrays/NumPy or measure runtime |
| Using objects as keys while mutating hash/equality | Dict/set may fail to retrieve the object | Use stable identity or immutable IDs |
| Using display names as IDs | Renaming breaks mappings | Separate immutable IDs from display labels |
| Deleting a vertex and compacting indices without updating references | Edges and metadata point to wrong vertices | Remap completely or use stable slots |
| Reusing slots without generations | Stale handles can point to newly allocated vertices | Include generation/version in handles |
| Storing only one direction for undirected edges | BFS/DFS fails to traverse the reverse way | Add both arcs or define explicit conventions |
| Updating CSR per edge by shifting contiguous arrays | High update overhead | Batch rebuilds or use delta buffers |
| Comparing speeds across different datasets | Unfair benchmark results | Keep graph, operations, and runtime identical |
| Picking CSR for continuously changing graphs | Rebuilds make updates prohibitively costly | Use dynamic adjacency lists or a hybrid model |

## 16. Applied Exercises

**Exercise 1 — Representation.** For graph `A-B`, `B-C`, `B-D`, write its object adjacency list and indexed adjacency list.

**Exercise 2 — Mapping.** Why are both `id_to_index` and `index_to_id` needed when an application uses business IDs while algorithms use integers?

**Exercise 3 — Complexity.** Why do BFS on an object adjacency list and BFS on an indexed adjacency list both run in `O(V+E)`?

**Exercise 4 — CSR.** With `offsets=[0,1,4,5,6]`, which slice of `neighbors` holds vertex 1's neighbors?

**Exercise 5 — Memory.** An undirected graph has 1 million vertices and 5 million edges. If `offsets` and `neighbors` use 32-bit integers, roughly how many bytes do the two CSR arrays need?

**Exercise 6 — Locality.** Why can scanning a contiguous `neighbors` slice utilize cache better than following scattered object references?

**Exercise 7 — Python.** Why can't 4 bytes be used as the real memory cost per element in a Python `list[int]`?

**Exercise 8 — Updates.** Why is CSR inconvenient when arbitrary edges must be deleted frequently?

**Exercise 9 — Identity.** If a vertex is deleted and its index reused for a new vertex, what risk does an old handle pose? What problem do generations solve?

**Exercise 10 — Choosing a structure.** A very large, static graph runs mainly BFS/DFS under tight RAM limits. Which representation would you choose? Explain.

**Exercise 11 — Choosing a structure.** An application models users and real-time relationships, where each vertex has many attributes and edges change continuously. Which representation is convenient?

**Exercise 12 — Hybrid model.** Describe how to keep an API accepting objects/IDs while running algorithms on CSR or indexed adjacency lists.

<details>
<summary>Answer Hints</summary>

1. Object: `A.neighbors=[B]`, `B.neighbors=[A,C,D]`, `C.neighbors=[B]`, `D.neighbors=[B]`. Indexed: `adj=[[1],[0,2,3],[1],[1]]` with `A=0`, `B=1`, `C=2`, `D=3`.
2. `id_to_index` converts external IDs to array positions; `index_to_id` converts algorithm results back to external IDs.
3. Each vertex is enqueued/marked finitely many times and each edge is inspected a constant number of times; layout differences do not change asymptotic steps.
4. The half-open slice `[offsets[1], offsets[2]) = [1,4)`, i.e., `neighbors[1:4]`.
5. `offsets` has `1,000,001 * 4` bytes (~4 MB); `neighbors` has `10,000,000 * 4` bytes (~40 MB); total ~44 MB.
6. Edge entries are read sequentially across fewer cache lines; object graphs can require dereferencing scattered addresses.
7. Python lists store pointers to integer objects, plus object and list overhead; 4 bytes is only a single packed 32-bit integer.
8. CSR keeps edges in contiguous memory; deleting mid-array requires shifting elements or tombstones, typically requiring rebuilds or deltas.
9. Old handles can mistakenly point to the new vertex reusing that slot. Generations identify which version a handle belongs to and detect stale handles.
10. CSR, because it packs edges contiguously, reduces overhead, and improves locality; pair with 32/64-bit typed arrays as appropriate.
11. An object graph or dynamic adjacency list, because attaching metadata and adding/removing edges/vertices are straightforward.
12. Map IDs/objects to dense indices, run algorithms on index arrays, and map results back to IDs/objects; manage mappings upon updates or compaction.

</details>

## 17. Key Takeaways

**Vertex objects optimize data-model convenience; index arrays optimize algorithmic data access.** Object graphs easily attach attributes, represent business relations, and support dynamic updates, at the cost of object headers, references, hash maps, and pointer chasing. Indexed adjacency lists use integers to access vertices and metadata arrays, though they can still hold separate inner lists.

CSR packs edge lists into contiguous arrays via `offsets` and `neighbors`, typically cutting overhead and improving cache locality for large static graphs. All three approaches share `O(V+E)` asymptotic space and BFS complexity; real-world differences come from constants, allocations, caching, and updates. Choose according to workload, or use a hybrid model: accept objects/IDs at the API, map to indices for algorithms, and convert results back.
