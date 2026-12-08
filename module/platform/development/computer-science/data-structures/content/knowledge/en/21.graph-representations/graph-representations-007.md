# Ordered Adjacency Lists, Adjacency Sets, and Edge Existence Checks

> **Chapter:** Graph Representations  
> **Module:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

When storing a graph, we frequently need to do three things: iterate a vertex's adjacent vertices, check whether two vertices are connected, and update edges as the graph changes. An **adjacency list** stores neighbors in a defined order; an **adjacency set** stores neighbors as a set for fast membership checks. Both representations convey the same graph meaning yet have different operational characteristics.

Using only a list means checking an edge typically requires scanning the neighbor list. Using only a set means iteration lacks an order an application might rely on. A hybrid design combining an **ordered list and a membership set** preserves iteration order while supporting average constant-time edge checks.

This lesson clearly distinguishes insertion order from sorted order, directed/undirected graphs, rules for handling duplicate edges and self-loops, maintaining invariants on edge additions/removals, Python/C++ implementations, and costs in terms of vertex degree. The goal is to choose the right representation for real-world queries within `COMPUTER_SCIENCE_DATA_STRUCTURES`.

## 1. Graphs and Adjacency Relations

A graph is denoted:

\[
G=(V,E),
\]

where `V` is the vertex set and `E` is the edge set. In a directed graph, an edge is an ordered arc `(u,v)`; in an undirected graph, edge `{u,v}` makes no distinction between endpoints.

Vertices `u` and `v` are adjacent if an edge connects them. The neighbor set of `u` is:

\[
Adj(u)=\{v\in V\mid (u,v)\in E\}
\]

for directed graphs under the outgoing-edge convention from `u`. For undirected graphs, `v\in Adj(u)` is equivalent to `u\in Adj(v)`.

Undirected graph example:

```text
       A ----- B
       |       |
       |       |
       C ----- D ----- E

Adj(A) = {B, C}
Adj(B) = {A, D}
Adj(C) = {A, D}
Adj(D) = {B, C, E}
Adj(E) = {D}
```

The degree of vertex `u` in a simple loopless undirected graph is its neighbor count:

\[
deg(u)=|Adj(u)|.
\]

In a directed graph, we distinguish out-degree `outdeg(u)` and in-degree `indeg(u)`. An adjacency list typically stores vertices reachable from `u`; fast in-degree or incoming-edge queries may require an additional reverse representation.

## 2. Ordered Adjacency Lists

An adjacency list stores neighbors in a list/vector. Example:

```python
adj = {
    "A": ["B", "C"],
    "B": ["A", "D"],
    "C": ["A", "D"],
    "D": ["B", "C", "E"],
    "E": ["D"],
}
```

Lists commonly carry one of two ordering meanings:

- **Insertion order:** neighbors appear in the order edges were added to the graph.
- **Sorted order:** neighbors are always maintained according to a comparator, such as ascending vertex ID.

These two conventions are not the same. Insertion order is convenient when reconstructing input history or traversing in edge-insertion order. Sorted order is useful when traversal results must be deterministic, easily comparable, or require clear tie-breaking rules.

### 2.1. Checking an Edge in a List

With `adj[u]` as a list of `deg(u)` elements, checking edge `u→v` scans the list:

```python
def has_edge_list(adj, u, v):
    return v in adj[u]
```

List membership compares elements sequentially. In the worst case, the whole list is examined:

\[
T_{\mathrm{hasEdge}}(u)=O(deg(u)).
\]

For undirected graphs, if the symmetry invariant holds, checking `v in adj[u]` suffices; there is no need to scan both sides.

### 2.2. Adding and Removing Edges

If duplicate edges are permitted, appending a neighbor to a list takes `O(1)` amortized time. However, for a **simple graph** disallowing duplicate edges, we must check whether the edge already exists before appending; total edge-addition cost then becomes `O(deg(u))`.

Removing a neighbor from a list typically locates its position and shifts trailing elements, costing `O(deg(u))`.

For undirected graphs, each edge `{u,v}` is represented in both lists:

- `v` is in `adj[u]`.
- `u` is in `adj[v]`.

Adding or removing an undirected edge must update both sides. Updating only one side leaves the stored graph asymmetric.

### 2.3. Sorted Lists and Binary Search

If each list is always kept sorted by key order, binary search can check membership:

\[
T_{\mathrm{hasEdge}}(u)=O(\log deg(u)).
\]

However, inserting an element into the middle of a list/vector still requires shifting elements, costing `O(deg(u))`. Maintaining a sorted list fits when membership queries outnumber updates, or when ascending iteration order is a key requirement.

Never run binary search on a list that had elements appended arbitrarily without re-sorting; search results become unreliable.

## 3. Adjacency Sets

An adjacency set stores neighbors in a set structure:

```python
adj_set = {
    "A": {"B", "C"},
    "B": {"A", "D"},
    "C": {"A", "D"},
    "D": {"B", "C", "E"},
    "E": {"D"},
}
```

Sets hold no duplicate elements. With a hash set such as Python's `set` or C++'s `std::unordered_set`, membership testing takes **average/expected** `O(1)` time:

```python
def has_edge_set(adj_set, u, v):
    return v in adj_set[u]
```

This is not a guaranteed `O(1)` bound in every case. Heavy hash collisions or expensive key hashing can slow down operations; worst-case complexity of a hash set can degrade to linear in the set size.

### 3.1. Ordered Sets and Hash Sets

Distinguish between:

- **Hash set:** usually expected `O(1)` membership; iteration order is not a contract programs should rely on.
- **Ordered set / tree set:** keeps comparator order; search, insert, and delete are typically `O(log deg(u))`.
- **Sorted list:** also iterates in order; `O(log deg(u))` binary search, though insert/delete still shift in `O(deg(u))`.

The name "set" alone does not specify complexity. Know whether the concrete container is hash-based or tree-based.

### 3.2. Advantages and Limitations of Adjacency Sets

**Advantages:**

- Expected fast edge checks with hash sets.
- No manual duplicate check needed before adding; `add` does not create a second identical element.
- Expected fast removal of a neighbor.
- Directly expresses the notion of a "neighbor set".

**Limitations:**

- No stable insertion or sorted order by general contract.
- Higher metadata/hash table memory overhead than simple lists.
- Iterating all neighbors still takes `O(deg(u))`.
- If the application needs ordered output, you must sort on query or use another structure.

## 4. Combining an Ordered List and a Membership Set

An application may need both insertion-order neighbor iteration and frequent `has_edge(u,v)` calls. In that case, maintain two indices for the same neighbor set:

- `ordered[u]`: list preserving traversal order.
- `members[u]`: set used for membership checks.

Core invariant:

\[
set(ordered[u])=members[u]
\]

and the list contains no duplicates:

\[
|ordered[u]|=|members[u]|.
\]

For undirected graphs, the symmetry invariant also applies:

\[
v\in members[u]\iff u\in members[v].
\]

```text
                 Vertex u
                    |
           +--------+--------+
           |                 |
        ordered[u]        members[u]
        [B, C, E]          {B, C, E}
           |                 |
      Ordered traversal   Check if v is in set?
           +--------+--------+
                    |
               Same Adj(u)
```

### 4.1. When Is the Hybrid Structure Useful?

The hybrid structure makes sense when:

- Neighbor iteration is frequent and requires deterministic order.
- Edge checks are also frequent, especially in BFS/DFS with many membership tests.
- Graph updates are moderate and the extra memory is acceptable.
- Insertion order is part of the output or processing rules.

If a graph is read once and each vertex is iterated once, a simple list suffices. If an application only checks edge existence and ignores order, a set suffices. Do not maintain two structures just because it sounds "faster" if the workload does not need both.

## 5. Invariants of Directed and Undirected Graphs

### 5.1. Directed Graphs

Edge `u→v` only requires `v` to appear in `u`'s outgoing list/set:

\[
v\in Adj(u).
\]

It does not imply `u\in Adj(v)`. Example:

```text
A ---> B
^      |
|      v
D <--- C

Adj(A) = {B}
Adj(B) = {C}
Adj(C) = {D}
Adj(D) = {A}
```

When adding arc `u→v`, update only `u`'s structure. If fast queries for edges entering a vertex are needed, also maintain a reverse adjacency list `incoming[v]`.

### 5.2. Undirected Graphs

Edge `{u,v}` must be stored at both ends:

\[
v\in Adj(u)\quad\text{and}\quad u\in Adj(v).
\]

```python
def add_undirected_edge(adj, u, v):
    if v not in adj[u]:
        adj[u].append(v)
    if u not in adj[v]:
        adj[v].append(u)
```

The snippet illustrates lists; both membership checks are linear in vertex degree. With combined list and set, membership updates are faster, though both sides must still be updated.

### 5.3. Avoid Implicitly Creating Missing Vertices Unintentionally

An API must clearly define adding an edge with a vertex not yet in `V`:

- Automatically add both endpoints to the graph; or
- Reject and require callers to add vertices first.

Both policies are valid if documented clearly. The Python example in Section 7 chooses **auto-adding vertices** on `add_edge`.

## 6. Duplicate Edges, Self-Loops, and Multigraphs

The representation must match the graph type the application needs.

### 6.1. Simple Graphs

A simple graph has at most one edge between a pair of vertices and no self-loops. This is the model used in the main implementation examples of this lesson:

- Any pair `u,v` appears at most once.
- Re-adding an existing edge does not alter the graph.
- Adjacency sets naturally deduplicate elements.
- Lists must check membership before appending.

This policy gives lists and sets the exact same logical contents.

### 6.2. Self-Loops

A self-loop connects a vertex to itself. The main lesson code rejects self-loops to keep examples simple and avoid ambiguity in degree counting.

If an application allows self-loops, agree on storage rules. For an undirected graph, `u`'s neighbor set can hold `u` once, whereas mathematically a self-loop contributes **2** to degree. If list/set length is used directly as degree, adjust the counting rule or store loops separately.

### 6.3. Multigraphs

A multigraph allows multiple edges between the same two vertices. A single neighbor set cannot represent parallel edge multiplicity because it keeps only one element `v`.

Alternatives include:

- A list of edge records, each with an `edge_id`.
- A map from vertex pair to a list of weights/edge IDs.
- A map counting parallel edges if only multiplicity is needed.

Example:

```python
parallel_edges = {
    "A": {
        "B": [5, 8],  # two A-B edges with different weights
    }
}
```

If parallel edges share the same weight yet are two distinct entities, you still need IDs or counts; storing a single weight loses information.

## 7. Python Example: Preserving Order and Fast Edge Checks

The following implementation models a **simple, loopless graph**. Each vertex has a list preserving insertion order and a set serving as a membership index. Directed graphs update only the outgoing side; undirected graphs update both sides.

```python
from collections.abc import Hashable
from typing import Generic, TypeVar

V = TypeVar("V", bound=Hashable)


class OrderedAdjacencyGraph(Generic[V]):
    def __init__(self, directed: bool = False):
        self.directed = directed
        self.ordered: dict[V, list[V]] = {}
        self.members: dict[V, set[V]] = {}

    def add_vertex(self, vertex: V) -> None:
        if vertex not in self.ordered:
            self.ordered[vertex] = []
            self.members[vertex] = set()

    def add_edge(self, u: V, v: V) -> bool:
        """Add an edge; return False if it already exists."""
        if u == v:
            raise ValueError("self-loops are not supported")

        self.add_vertex(u)
        self.add_vertex(v)

        if v in self.members[u]:
            return False

        self.ordered[u].append(v)
        self.members[u].add(v)

        if not self.directed:
            self.ordered[v].append(u)
            self.members[v].add(u)

        return True

    def has_edge(self, u: V, v: V) -> bool:
        return u in self.members and v in self.members[u]

    def neighbors(self, u: V) -> tuple[V, ...]:
        """Return a snapshot in insertion order without exposing internal list."""
        if u not in self.ordered:
            raise KeyError(u)
        return tuple(self.ordered[u])

    def remove_edge(self, u: V, v: V) -> bool:
        if not self.has_edge(u, v):
            return False

        self.members[u].remove(v)
        self.ordered[u].remove(v)

        if not self.directed:
            self.members[v].remove(u)
            self.ordered[v].remove(u)

        return True

    def validate(self) -> bool:
        """Verify list/set consistency and symmetry if undirected."""
        if self.ordered.keys() != self.members.keys():
            raise AssertionError("vertex indexes differ")

        for u, neighbors in self.ordered.items():
            neighbor_set = self.members[u]

            if len(neighbors) != len(neighbor_set):
                raise AssertionError("duplicate neighbor in ordered list")
            if set(neighbors) != neighbor_set:
                raise AssertionError("ordered list and membership set differ")

            for v in neighbors:
                if v not in self.ordered:
                    raise AssertionError("neighbor is not a graph vertex")
                if u == v:
                    raise AssertionError("self-loop found")

                if not self.directed and u not in self.members[v]:
                    raise AssertionError("undirected adjacency is asymmetric")

        return True


graph = OrderedAdjacencyGraph[str](directed=False)

graph.add_edge("A", "B")
graph.add_edge("A", "C")
graph.add_edge("B", "D")

assert graph.neighbors("A") == ("B", "C")
assert graph.has_edge("A", "B")
assert not graph.has_edge("A", "D")
assert not graph.add_edge("A", "B")  # duplicate edge
assert graph.remove_edge("A", "B")
assert not graph.has_edge("A", "B")
assert graph.has_edge("B", "A") is False
assert graph.validate()
```

### 7.1. Where Are Invariants Maintained?

- `add_vertex` creates both an empty list and an empty set for the same vertex.
- `add_edge` checks the set first, then adds to both the list and the set.
- For undirected graphs, insertion also updates the reverse direction.
- `remove_edge` removes from both the list and the set; undirected graphs remove both directions.
- `neighbors` returns a tuple snapshot so callers cannot mutate internal lists out of sync with sets.
- `validate` catches duplicate elements in the list, list/set mismatches, or undirected edges missing their symmetric side.

In real-world code, two-sided updates must be treated as one logical operation. If multiple threads concurrently modify the graph, locks or synchronization are needed so no observer sees one side updated before the other.

### 7.2. Notes on Vertex Keys

The example uses vertices that are hashable with consistent equality. Python requires dict/set keys to have stable hashes while stored in containers. Never mutate fields involved in `__hash__`/`__eq__` of a vertex after placing it in the graph; if the hash changes, membership and lookups break.

If vertices are complex objects, use immutable IDs as keys and store payloads in a separate table.

## 8. C++ Example: Ordered Vector with `unordered_set`

With vertices numbered `0` to `n-1`, two containers can be kept per vertex:

- `ordered[u]`: `std::vector<int>` keeping edge-addition order.
- `members[u]`: `std::unordered_set<int>` checking edges in expected constant time.

C++17 example:

```cpp
#include <cstddef>
#include <stdexcept>
#include <unordered_set>
#include <vector>

class OrderedGraph {
public:
    explicit OrderedGraph(int vertex_count, bool directed = false)
        : directed_(directed),
          ordered_(checked_size(vertex_count)),
          members_(checked_size(vertex_count)) {}

    bool add_edge(int u, int v) {
        check_vertex(u);
        check_vertex(v);

        if (u == v) {
            throw std::invalid_argument("self-loops are not supported");
        }

        if (members_[u].find(v) != members_[u].end()) {
            return false;
        }

        ordered_[u].push_back(v);
        members_[u].insert(v);

        if (!directed_) {
            ordered_[v].push_back(u);
            members_[v].insert(u);
        }

        return true;
    }

    bool has_edge(int u, int v) const {
        check_vertex(u);
        check_vertex(v);
        return members_[u].find(v) != members_[u].end();
    }

    const std::vector<int>& neighbors(int u) const {
        check_vertex(u);
        return ordered_[u];
    }

private:
    bool directed_;
    std::vector<std::vector<int>> ordered_;
    std::vector<std::unordered_set<int>> members_;

    static std::size_t checked_size(int count) {
        if (count < 0) {
            throw std::invalid_argument("negative vertex count");
        }
        return static_cast<std::size_t>(count);
    }
    void check_vertex(int u) const {
        if (u < 0 || static_cast<std::size_t>(u) >= ordered_.size()) {
            throw std::out_of_range("vertex id out of range");
        }
    }
};
```

In C++17, `unordered_set::find` provides average `O(1)` membership checking. This example illustrates only adding and querying edges; if edge removal is needed, remove from both the vector and the set, as well as the opposite side in undirected graphs.

`neighbors` returns a const reference so callers can read the order without modifying the vector. If callers hold onto this reference while the graph changes, vector operations can invalidate iterators/references; larger APIs should specify snapshot lifetimes or read locks.

This example focuses on representation invariants and assumes allocations succeed without concurrent updates. In a production library needing strong exception safety on allocation failure, adding an undirected edge should roll back if updating one side succeeds and the other fails.

## 9. Complexity in Terms of Vertex Degree

Let `d=deg(u)` be the neighbor count of vertex `u`. Comparing options:

| Operation on `Adj(u)` | Insertion-order list | Sorted list | Hash set | List + hash set |
|---|---:|---:|---:|---:|
| Check `v∈Adj(u)` | `O(d)` | `O(log d)` | Expected `O(1)` | Expected `O(1)` |
| Add new neighbor, no duplicate check | `O(1)` amortized | `O(d)` | Expected `O(1)` | `O(1)` amortized/expected |
| Add and reject duplicates | `O(d)` | `O(d)` due to shifting | Expected `O(1)` | Expected `O(1)` |
| Remove neighbor | `O(d)` | `O(d)` | Expected `O(1)` | `O(d)` due to list removal |
| Iterate all neighbors | `O(d)` | `O(d)` | `O(d)` | `O(d)` in order |
| Iteration order | Insertion order | Comparator order | Unspecified | Insertion order |

The table assumes list/vector uses dynamic arrays, sorted lists shift elements on insertion, and hash sets have well-distributed hashes. Hash costs are expected/average, not strict worst-case bounds.

### 9.1. Whole-Graph Cost

For a graph with `|V|` vertices and `|E|` edges:

- Total neighbor entries in a directed graph is `|E|`.
- Total neighbor entries in a simple loopless undirected graph is `2|E|` because each edge appears at both ends.
- An adjacency list has total space `O(|V|+|E|)`, including isolated vertices.
- An adjacency set also has `O(|V|+|E|)` logical entries, though typically higher memory overhead from hash tables.
- The hybrid list + set stores each adjacency relation twice across two containers, increasing memory noticeably.

### 9.2. Edge Checks Compared to Adjacency Matrix

An adjacency matrix `A` uses `A[u][v]` to indicate edge existence:

- Edge check: `O(1)`.
- Iterate neighbors of a vertex: `O(|V|)` since the whole row is scanned.
- Memory: `O(|V|^2)`.

Adjacency lists/sets fit better when the graph is *sparse*, meaning `|E|` is much smaller than `|V|^2`. Adjacency matrices suit *dense* graphs or workloads dominated by edge checks with moderate vertex counts.

## 10. Ordering Policy: Insertion or Sorted?

An API must state what order `neighbors(u)` returns. Three options:

1. **Insertion order:** append each newly added edge to the end of the list. Easy to implement and preserves insertion history.
2. **Comparator order:** insert at the sorted position so the list stays sorted. Deterministic traversal by key, though updates pay element-shifting cost.
3. **Sort on query:** store insertion order in the list, and produce a sorted copy when canonical results are needed. Each query costs `O(d log d)`.

Never rely on hash set iteration order for reproducible outputs. If BFS/DFS needs stable tie-breaking, use an ordered list or sort neighbors before traversing.

### 10.1. Ordering Can Change Algorithm Outputs

BFS always finds shortest distances in edge count on unweighted graphs regardless of neighbor inspection order. However, when multiple shortest paths exist, traversal order determines which path gets recorded first.

Similarly, DFS can produce different DFS trees when neighbor order changes. Ordering therefore does not alter the graph's edge set, yet can change the **specific result** an algorithm picks when multiple valid answers exist.

## 11. Weights and Edge-Attached Data

For weighted graphs, neighbor lists can store `(neighbor, weight)` pairs:

```python
weighted_adj = {
    "A": [("B", 4), ("C", 7)],
    "B": [("A", 4)],
    "C": [("A", 7)],
}
```

If edge existence checks are frequent, you can use:

```python
weighted_members = {
    "A": {"B", "C"},
    "B": {"A"},
    "C": {"A"},
}

weights = {
    ("A", "B"): 4,
    ("A", "C"): 7,
    ("B", "A"): 4,
    ("C", "A"): 7,
}
```

For undirected graphs, storing weights by ordered pairs requires canonicalizing edge keys (e.g., sorting two IDs) or updating both directions. Another option is `dict[u][v] = weight`, mapping each vertex to a dictionary of neighbors and weights.

One neighbor dictionary handles both membership and weights:

```python
weighted_adj = {
    "A": {"B": 4, "C": 7},
    "B": {"A": 4},
    "C": {"A": 7},
}

has_edge = "B" in weighted_adj["A"]
weight = weighted_adj["A"].get("B")
```

This structure is convenient for simple weighted graphs: expected `O(1)` membership and expected `O(1)` weight lookup. It cannot directly represent parallel edges between the same vertex pair; supporting multigraphs requires storing a list of edge records or a list of weights.

## 12. Maintaining Consistency During Updates

When storing multiple indices for the same graph, every update operation must keep them synchronized.

With list + set:

- Add edge: check membership, add to set and list.
- Remove edge: remove from set and list.
- Add vertex: create both empty list and empty set.
- Remove vertex: remove all outgoing and incoming edges; in undirected graphs, every neighbor must also remove the reverse link.
- Directed graphs: if also storing `incoming`, every add/remove must update both `outgoing` and `incoming`.

Do not let callers directly mutate internal lists. If they append to the list without adding to the set, `has_edge` can return wrong answers; if they delete from the set without deleting from the list, traversal can still see deleted edges.

### 12.1. Deleting a Vertex Can Cost More Than Deleting an Edge

In an undirected graph, if `u` has `d` neighbors, deleting vertex `u` requires removing links in each neighbor. With list + set, removing each link from its neighbor's list can cost:

\[
O\left(\sum_{v\in Adj(u)} deg(v)\right)
\]

in a standard list implementation. In a directed graph without an incoming edge list, finding all edges entering `u` may require scanning the entire graph. An `incoming` index makes that operation much more efficient.

This illustrates why choosing a data structure must consider the full workload, not just `has_edge` queries.

## 13. Edge Cases to Specify

- **Isolated vertices:** must have empty entries in both list and set; having no edges is still a valid vertex.
- **Duplicate edges:** simple graphs ignore the second addition or return a duplicate status.
- **Self-loops:** allowed or rejected; if allowed, storage and degree rules must be clear.
- **Undirected graphs:** add/remove must update both endpoints.
- **Directed graphs:** never add reverse edges automatically.
- **Missing vertices:** auto-create or reject per API contract.
- **Unhashable vertices:** do not use directly as dict/set keys; map to immutable IDs.
- **Mutable hash keys:** never alter data affecting `__hash__`/`__eq__` while the vertex is in a set/dict.
- **Multigraphs:** neighbor sets alone cannot preserve multiplicity or edge IDs.
- **Output order:** do not rely on hash sets; define insertion order or comparator order.
- **Concurrent updates:** require synchronization so list/set and both sides of an edge never drift apart.
- **Active iterators:** do not mutate containers during iteration unless the API defines behavior; use snapshots when needed.

## 14. Choosing a Representation by Workload

| Primary need | Suggested representation | Reason |
|---|---|---|
| Sparse graph, mainly neighbor iteration | Adjacency list | Compact and `O(deg(u))` iteration |
| Fast edge insertion, fast duplicate check | Adjacency set | Average `O(1)` membership/add |
| Insertion-order iteration and frequent edge checks | List + hash set | Keeps order and fast membership |
| Neighbor iteration sorted by key | Sorted list or ordered set | Deterministic ordering |
| Dense graph, constant edge checks | Adjacency matrix | `O(1)` membership, trading `O(V^2)` space |
| Simple weighted graph | Neighbor → weight dict | Simultaneous edge check and weight lookup |
| Multigraph | Edge list / neighbor → edge records | Preserves multiple edges between the same pair |

No representation is best for every graph. If edge checks are rare, adding a set merely increases memory and synchronization overhead. If both deterministic order and fast membership are needed, the hybrid structure can justify the extra memory.

## 15. Practice Exercises and Hints

**Exercise 1 — Building an adjacency list.** For an undirected graph with edges `{A,B}`, `{A,C}`, and `{B,D}`, write `Adj` for all four vertices.

*Hint:* `Adj(A)={B,C}`, `Adj(B)={A,D}`, `Adj(C)={A}`, `Adj(D)={B}`.

**Exercise 2 — Directed or undirected?** If arc `A→B` exists, must `A` appear in `Adj(B)`?

*Hint:* No. Only undirected graphs have this symmetry.

**Exercise 3 — List complexity.** Vertex `u` has 120 neighbors. What is the worst-case edge check complexity using a list, in terms of degree?

*Hint:* `O(deg(u))=O(120)` comparisons, linear in neighbor count.

**Exercise 4 — Hash set.** Why is hash set membership said to be average `O(1)` rather than always `O(1)`?

*Hint:* Hash collisions or expensive hashing can slow operations; worst case can be linear.

**Exercise 5 — Traversal order.** Two adjacency sets have the same elements but yield different orders when converted to lists. Does the graph change? Can DFS results change?

*Hint:* The edge set is unchanged; the DFS tree and visit order can differ.

**Exercise 6 — List/set invariant.** If `ordered[u]=[A,B]` while `members[u]={A,C}`, what error occurs?

*Hint:* The two indices no longer represent the same `Adj(u)`; membership for B and C disagrees with traversal.

**Exercise 7 — Undirected edge.** When adding edge `{u,v}`, why must both `Adj(u)` and `Adj(v)` be updated?

*Hint:* Undirected adjacency is symmetric; omitting one side leaves an invalid representation.

**Exercise 8 — Sorted list.** Binary search checks membership in `O(log d)`, yet why can insertion still be `O(d)`?

*Hint:* Trailing elements must be shifted to preserve sorted order in a contiguous array.

**Exercise 9 — Duplicate edge.** A simple graph receives `(A,B)` twice. How does an adjacency set handle it naturally?

*Hint:* First call adds it; second call adds no duplicate element and can return `False`/duplicate.

**Exercise 10 — Self-loop.** If edge `{u,u}` is allowed, why isn't the length of `u`'s adjacency set necessarily equal to `u`'s mathematical degree?

*Hint:* The set stores `u` once, whereas a self-loop contributes two to undirected degree.

**Exercise 11 — Multigraph.** Why can't a neighbor set represent two parallel edges between A and B?

*Hint:* Two occurrences of B collapse into one element; edge IDs, edge lists, or multiplicity are needed.

**Exercise 12 — Weights.** Design a structure allowing edge check A-B and weight lookup in expected constant time.

*Hint:* `dict[A][B]=weight`; key B both confirms the edge and retrieves its value.

**Exercise 13 — Memory.** For an undirected graph with E edges, how many total elements are across all adjacency lists?

*Hint:* `2E` because each edge is stored at both endpoints.

**Exercise 14 — Adjacency matrix.** When can an adjacency matrix fit better than an adjacency list?

*Hint:* Dense graphs, moderate vertex counts, or continuous membership queries; trades `O(V^2)` memory.

**Exercise 15 — Deleting a vertex.** Why is deleting a vertex in a directed graph hard if only outgoing edges are stored?

*Hint:* You must find all incoming edges; without an incoming index, every adjacency list may need to be scanned.

**Exercise 16 — Choosing a structure.** An application needs insertion-order neighbor iteration while checking edges millions of times. What should be chosen and what invariant must hold?

*Hint:* List + hash set; `set(ordered[u]) == members[u]`, no duplicates in the list, and symmetric if undirected.

---

**Key Points to Grasp:** Ordered adjacency lists preserve insertion or comparator order and iterate in `O(deg(u))`, though edge checks cost `O(deg(u))` via list scans. Hash sets check membership in average `O(1)` without offering a guaranteed iteration order. Combining list + set achieves both, governed by the invariant `set(ordered[u]) == members[u]`; undirected graphs must also maintain symmetry at both endpoints. Define duplicate-edge, self-loop, weight, and multigraph policies before picking a structure, then analyze costs by vertex degree and real workload.
