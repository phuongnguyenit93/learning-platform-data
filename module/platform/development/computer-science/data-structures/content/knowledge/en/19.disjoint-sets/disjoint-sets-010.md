# Incremental Connected Components and Cycle Detection

In the **Disjoint Sets** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, the **Disjoint Set Union (DSU)** data structure, also called **Union–Find**, solves a very common graph problem: edges are added gradually over time, and we need to know which vertices have become connected to one another.

DSU maintains a partition of vertices into disjoint sets. The two core operations are:

- `find(x)`: finds the representative of the set containing vertex `x`.
- `union(a,b)`: merges the two sets currently containing `a` and `b`.

From these two operations, we can answer connectivity queries, count connected components after each edge addition, and detect cycles in undirected graphs. When adding edge `(u,v)`:

- If `find(u)` and `find(v)` differ, the edge connects two previously separate components; merge them.
- If the two representatives match, a path already exists between `u` and `v`; the new edge closes a cycle.

Combining **path compression** and **union by size/rank**, operations run in nearly constant amortized time—precisely O(α(n)) per operation in the standard analysis model.

This lesson builds intuition about partitions, proves the cycle-detection criterion, implements DSU in Python, tracks the connected component count, handles self-loops and parallel edges, and analyzes an important limitation: standard DSU supports incremental merging but does not natively handle edge deletion.

In the broader landscape of data structures, arrays and linked lists store elements by position or link; stacks and queues manage access order; hash tables support key lookup; trees and heaps organize hierarchical or priority data; graphs represent relationships between vertices. DSU is a specialized structure for maintaining same-component relationships as undirected graph connections are added incrementally.

## 1. The Incremental Connected Components Problem

Consider a network with `n` devices, numbered `0` to `n-1`. Initially there are no connections between devices. Over time, the system receives bidirectional links:

~~~text
Time 0:             Add (0, 1):        Add (1, 2):

0   1   2   3       0 --- 1   2   3    0 --- 1 --- 2   3

Add (3, 4):         Add (2, 0):

0 --- 1 --- 2   3 --- 4              0 --- 1 --- 2   3 --- 4
 \_________/                            \_________/
  one component                         cycle 0-1-2-0
~~~

A connected component is a set of vertices where every pair of vertices in the set has a path connecting them. An isolated vertex is also a connected component with exactly one vertex.

In the edge-addition scenario:

- Initially there are `n` components, each vertex in its own component.
- An edge connecting two different components decreases the component count by one.
- An edge connecting two vertices already in the same component leaves the component count unchanged and creates a cycle in the undirected graph.

### 1.1. Time-Series Query Example

There are 6 vertices `0, 1, 2, 3, 4, 5`. We add sequentially:

| Step | New edge | Components after addition | Component count | Creates a cycle? |
|---:|---|---|---:|---|
| 0 | No edges | `{0} {1} {2} {3} {4} {5}` | 6 | No |
| 1 | `(0, 1)` | `{0,1} {2} {3} {4} {5}` | 5 | No |
| 2 | `(1, 2)` | `{0,1,2} {3} {4} {5}` | 4 | No |
| 3 | `(3, 4)` | `{0,1,2} {3,4} {5}` | 3 | No |
| 4 | `(2, 0)` | `{0,1,2} {3,4} {5}` | 3 | **Yes** |
| 5 | `(2, 3)` | `{0,1,2,3,4} {5}` | 2 | No |
| 6 | `(4, 5)` | `{0,1,2,3,4,5}` | 1 | No |

At step 4, path `2 → 1 → 0` already existed before adding edge `(2,0)`. The new edge closes cycle `0 → 1 → 2 → 0`.

We want to process each edge as soon as it arrives without re-traversing the entire graph after every update. This is exactly where DSU fits.

## 2. DSU Maintains a Partition

A **partition** of a vertex set is a division of all vertices into groups such that:

1. Every vertex belongs to exactly one group.
2. Two distinct groups do not overlap.
3. The union of all groups equals the original vertex set.

DSU stores that partition using representative trees. Each group corresponds to one tree; the tree's root is the group's **representative**.

Partition example:

~~~text
Sets:

{0, 1, 2}      {3, 4}      {5}

A possible DSU forest representation:

       0             3          5
      / \            |
     1   2            4
~~~

The exact tree shape depends on union order and path compression. What matters is that nodes in the same tree share the same root representative.

### 2.1. The Representative Is Not a Fixed Group Label

If `find(2) == find(0)`, we know the two vertices are in the same set. The representative value is merely an internal identifier, not necessarily the smallest vertex or the first vertex inserted.

When merging, which root becomes the parent depends on the union by size/rank rule. Therefore, do not write business logic assuming a group's representative is always a specific value.

### 2.2. Structural Invariants

With the `parent` array:

- If `parent[x] == x`, `x` is a root and set representative.
- If `parent[x] != x`, `parent[x]` is `x`'s parent in the DSU forest.
- Following `parent` from any vertex must eventually reach exactly one root.
- There are no parent cycles within a DSU tree.
- All vertices in the same component share the same root.

The `parent` array does not store the edges of the original graph. It stores a **representative forest** to serve set queries. Parent links in DSU may differ completely from the edges added to the graph.

## 3. Two Core Operations: find and union

### 3.1. find: Finding the Representative

The simplest way walks from the node up through parents until reaching a root:

~~~text
FIND(x):
    while parent[x] != x:
        x = parent[x]
    return x
~~~

Example:

~~~text
parent:

0 → 0
1 → 0
2 → 1
3 → 2

find(3):
3 → 2 → 1 → 0
representative = 0
~~~

If the tree is tall, each find can traverse many links. We need optimization techniques.

### 3.2. Path Compression: Compressing Paths

After finding the root, we can make all visited nodes point directly to the root:

~~~text
Before find(3):          After find(3):

0                         0
↑                         ↑
1                         1
↑                         |
2                         2
↑                         |
3                         3
~~~

Once the path is compressed, subsequent `find` calls on these nodes are shorter.

A recursive version:

~~~python
def find(x):
    if parent[x] != x:
        parent[x] = find(parent[x])
    return parent[x]
~~~

The line `parent[x] = find(parent[x])` is path compression. It both finds the root and updates the path during recursive unwinding.

It can be implemented iteratively to avoid Python's recursion depth limit. The full code in section 6 uses two passes: the first pass finds the root, and the second pass compresses all nodes on the path.

### 3.3. union: Merging Two Sets

To merge the two sets containing `a` and `b`:

1. Find `root_a = find(a)`.
2. Find `root_b = find(b)`.
3. If the two roots are equal, they are already in the same set; no link is needed.
4. If they differ, attach one root as a child of the other root.

~~~text
Before:                    After union(a, b):

    root_a                     root_a
      |                         /  \
   group A                  group A root_b
                                      |
                                   group B
~~~

The union operation connects only **the two roots**, never linking the two input vertices directly. This keeps each set a valid tree.

The return value is typically boolean:

- `True`: two different sets were merged.
- `False`: both elements were already in the same set, no partition change occurred.

This boolean return value is also the key to cycle detection.

## 4. Union by Size and Union by Rank

If we always attach the first root under the second root, DSU trees can grow tall. To restrict height, we choose the root with the larger tree as parent.

### 4.1. Union by Size

Each root stores the number of elements in its set:

- `size[root]` is the set size.
- When merging two roots, the root with larger size becomes the parent.
- Add the child root's size to the parent root's size.

~~~text
Before:

Root A, size=4        Root B, size=2
      A                     B
     / \                    |
    ...                    ...

After:

          A, size=6
          /      \
      group A     B
                  |
                group B
~~~

If the two sizes are equal, either root can be chosen as parent; our code selects the first root.

**Why is this rule useful?** Every time a node's depth increases, it must belong to a tree whose size at least doubles compared to the old tree. A node starts in a single-element tree; its tree's size cannot exceed `n`. Thus pre-compression depth is bounded by O(log n).

### 4.2. Union by Rank

Another variant stores `rank[root]`, often understood as an upper bound on tree height:

- If two roots have different ranks, the higher-rank root becomes parent.
- If ranks are equal, choose one root as parent and increment its rank by one.

Rank does not necessarily equal actual height after path compression, because path compression can shorten trees while rank never decreases.

Union by size and union by rank are two interchangeable ways to pick the parent root. There is no need to use both simultaneously in a basic implementation.

### 4.3. Combining with Path Compression

When using both path compression and union by size/rank, a sequence of operations takes nearly linear total time:

\[
O(m\alpha(n))
\]

where `m` is the number of DSU operations and `n` is the number of elements.

`α(n)` is the inverse Ackermann function. It grows extraordinarily slowly; for all practical input sizes, this value is very small. Hence DSU operations are often described as **nearly O(1) amortized**, though one should not write exact O(1) in theoretical analysis.

## 5. Application 1: Updating and Querying Connected Components

When an undirected edge `(u, v)` is added to a graph, it can only:

- Connect two different components into one component.
- Connect two vertices that are already in the same component.

DSU resolves both cases with a single `union` call.

### 5.1. Updating the Component Count

Initially there are `n` isolated vertices:

\[
components=n
\]

Each successful union reduces the component count by one:

\[
components\leftarrow components-1
\]

If union fails because both vertices are already in the same component, the component count stays unchanged.

Example with 6 vertices:

~~~text
Initially: components = 6

union(0, 1) succeeds → 5
union(1, 2) succeeds → 4
union(3, 4) succeeds → 3
union(2, 0) fails    → 3
union(2, 3) succeeds → 2
union(4, 5) succeeds → 1
~~~

There is no need to re-traverse all vertices to count components after each edge.

### 5.2. Answering Connectivity Queries

Two vertices belong to the same component if and only if they share the same root:

~~~python
def connected(a, b):
    return find(a) == find(b)
~~~

For example, after edges `(0,1)`, `(1,2)`, `(3,4)`:

- `connected(0, 2)` is `True`.
- `connected(0, 4)` is `False`.
- `connected(3, 4)` is `True`.

Each query performs two finds.

### 5.3. When Is DSU Better Than BFS/DFS?

| Need | DSU | BFS/DFS |
|---|---|---|
| Incremental undirected edge additions | Very well suited | Must maintain and re-traverse structure |
| Query whether two vertices are in the same component | O(α(n)) amortized | O(V+E) for a full component traversal if uncached |
| Count components after each union | O(1) update after find | Usually requires traversing the graph |
| Retrieve a specific path between two vertices | Not provided | Can trace parents in BFS/DFS |
| Traverse all vertices in one component | Not directly | Well suited |
| Delete edges and split components | Not supported by basic DSU | Can recompute via graph traversal |

DSU is a structure for tracking **same-component relationships**, not a structure for storing full paths or adjacency lists.

## 6. Implementing Disjoint Set Union in Python

We use:

- `parent`: parent array.
- `size`: set size at roots.
- `components`: current number of sets.

Vertices are numbered contiguously from `0` to `n-1`.

~~~python
class DisjointSet:
    def __init__(self, n: int):
        if not isinstance(n, int) or isinstance(n, bool):
            raise TypeError("Number of elements must be an integer")
        if n < 0:
            raise ValueError("Number of elements must be non-negative")

        self.parent = list(range(n))
        self.size = [1] * n
        self.components = n

    def _check(self, x: int) -> None:
        if not isinstance(x, int) or isinstance(x, bool):
            raise TypeError("Vertex index must be an integer")
        if x < 0 or x >= len(self.parent):
            raise IndexError("Vertex out of DSU range")

    def find(self, x: int) -> int:
        """Find the root and compress the entire path."""
        self._check(x)

        root = x
        while self.parent[root] != root:
            root = self.parent[root]

        # Path compression: every node on the path points straight to root.
        while x != root:
            next_node = self.parent[x]
            self.parent[x] = root
            x = next_node

        return root

    def union(self, a: int, b: int) -> bool:
        """Merge two sets; True if changed."""
        root_a = self.find(a)
        root_b = self.find(b)

        if root_a == root_b:
            return False

        # The larger set's root becomes parent.
        if self.size[root_a] < self.size[root_b]:
            root_a, root_b = root_b, root_a

        self.parent[root_b] = root_a
        self.size[root_a] += self.size[root_b]
        self.components -= 1

        return True

    def connected(self, a: int, b: int) -> bool:
        return self.find(a) == self.find(b)

    def component_size(self, x: int) -> int:
        root = self.find(x)
        return self.size[root]

    def count_components(self) -> int:
        return self.components

    def __len__(self) -> int:
        return len(self.parent)
~~~

### 6.1. Why Update Size Only at the Root?

After union, the smaller root becomes a child. The old `size[root_b]` is no longer the size of an independent set, so the code updates only `size[root_a]`.

The invariant is:

- `size[r]` is accurate when `r` is a root.
- `size[x]` at a non-root node may be an old value and must not be used directly.
- To get the size of the set containing `x`, call `find(x)` and read `size[root]`.

### 6.2. Function to Add an Edge and Detect Cycles

For an undirected graph, a new edge creates a cycle if both endpoints were already connected before adding it:

~~~python
def add_undirected_edge(
    dsu: DisjointSet,
    u: int,
    v: int,
) -> bool:
    """
    Add an edge to the DSU partition.
    Returns True if this edge closes a cycle.
    """
    merged = dsu.union(u, v)
    return not merged
~~~

The function returns `True` when `union` returns `False`, meaning both endpoints already belonged to the same component.

### 6.3. Processing an Incremental Edge Stream

~~~python
n = 6
dsu = DisjointSet(n)

edges = [
    (0, 1),
    (1, 2),
    (3, 4),
    (2, 0),
    (2, 3),
    (4, 5),
]

cycle_edges = []

for u, v in edges:
    creates_cycle = add_undirected_edge(dsu, u, v)

    if creates_cycle:
        cycle_edges.append((u, v))

    print(
        (u, v),
        "cycle =", creates_cycle,
        "components =", dsu.count_components(),
    )

assert cycle_edges == [(2, 0)]
assert dsu.count_components() == 1
assert dsu.connected(0, 5)
assert dsu.component_size(3) == 6
~~~

The code processes each edge as soon as it arrives. DSU does not need to know the entire edge list upfront.

## 7. Proving the Cycle-Detection Criterion

This is why DSU can detect cycles in an undirected graph without running DFS.

Consider the graph right before adding edge `e=(u,v)`.

### 7.1. If Both Endpoints Are Already in the Same Component, the New Edge Creates a Cycle

If `find(u)=find(v)`, by definition of connected components, there already exists a path from `u` to `v` in the prior graph.

When adding the new edge `(u,v)`, we have the old path plus the new edge:

~~~text
Old path:

u ─── a ─── b ─── v

Add new edge:

u ─── a ─── b ─── v
 \_______________/
     new edge
~~~

Both ends of the path are joined by the new edge, forming a cycle. Hence this edge is marked as a cycle-forming edge.

### 7.2. If Both Endpoints Are in Different Components, the New Edge Does Not Create a Cycle

If `find(u)≠find(v)`, before adding the edge there was no path from `u` to `v`. If a path had existed, both vertices would belong to the same component.

Adding an edge between two disjoint components merely merges them into one larger component. There is no pre-existing path to form a closed loop, so the new edge does not create a cycle.

### 7.3. Conclusion

\[
\text{Edge }(u,v)\text{ creates a cycle}
\iff find(u)=find(v)
\]

This condition applies to **undirected graphs**. For directed graphs, two vertices being in the same weakly connected component is insufficient to conclude a new edge creates a directed cycle; standard DSU does not solve directed cycle detection.

## 8. Self-Loops, Parallel Edges, and Graph Conventions

You must clarify the graph type before interpreting cycle-detection results.

### 8.1. Self-Loop: An Edge from a Vertex to Itself

An edge `(u,u)` always has both endpoints in the same set:

\[
find(u)=find(u)
\]

Hence `union(u,u)` returns `False`, and `add_undirected_edge` flags the edge as creating a cycle.

Under undirected graph conventions permitting self-loops, this is a cycle of length 1. If the problem only allows simple graphs without self-loops, input validation can reject such edges before calling DSU.

### 8.2. Parallel Edges

Suppose `(0,1)` was added, and `(0,1)` arrives a second time.

- The first time merges two components; `union` returns `True`.
- The second time both endpoints are already in the same component; `union` returns `False`.

In a **multigraph**, two parallel edges form a cycle of length 2 under standard multigraph conventions.

In a **simple graph**, duplicate edges are not treated as valid new edges. If the data source can send duplicates, deduplicate or ignore existing edges before calling DSU. Otherwise, DSU treats the repeat as a parallel edge and reports a cycle.

Quick test of both special cases:

~~~python
loop_dsu = DisjointSet(1)
assert add_undirected_edge(loop_dsu, 0, 0)  # self-loop creates a cycle

multi_dsu = DisjointSet(2)
assert not add_undirected_edge(multi_dsu, 0, 1)  # first edge connects two groups
assert add_undirected_edge(multi_dsu, 0, 1)      # parallel edge closes a cycle
~~~

### 8.3. Cycle-Forming Edges and Redundant Edges

An edge rejected by DSU does not alter the partition. It is called a redundant edge relative to the spanning forest DSU is building.

If an undirected graph has `n` vertices, `m` edges, and `c` connected components, the number of redundant edges is:

\[
m-n+c
\]

Reason:

- Each component of `v_i` vertices needs exactly `v_i-1` edges to form a spanning tree.
- Total edges in a spanning forest is `n-c`.
- Remaining edges are `m-(n-c)=m-n+c`.

When processing all edges with DSU, each successful union corresponds to a spanning forest edge; each failed union corresponds to a redundant edge. This formula is also the number of independent cycles (cycle rank), not necessarily the count of all enumerable simple cycles.

## 9. Application 2: Building a Spanning Forest and Counting Independent Cycles

When reading edges in order, we can collect edges whose unions succeed into a **spanning forest**:

~~~python
def build_spanning_forest(n: int, edges):
    dsu = DisjointSet(n)
    forest_edges = []
    cycle_edges = []

    for u, v in edges:
        if dsu.union(u, v):
            forest_edges.append((u, v))
        else:
            cycle_edges.append((u, v))

    return dsu, forest_edges, cycle_edges
~~~

After processing all edges:

- `forest_edges` connects all vertices within each component.
- There are no cycles among the accepted edges.
- Each edge in `cycle_edges` has endpoints already connected by a path in the current forest.
- The number of forest edges equals `n-c`.
- The number of redundant edges equals `m-n+c` when counting self-loops/parallel edges under multigraph rules.

Example:

~~~python
edges = [
    (0, 1),
    (1, 2),
    (2, 0),
    (3, 4),
    (4, 5),
    (5, 3),
]

dsu, forest, redundant = build_spanning_forest(6, edges)

assert len(forest) == 4
assert len(redundant) == 2
assert dsu.count_components() == 2

assert len(redundant) == len(edges) - 6 + dsu.count_components()
~~~

The two components `{0,1,2}` and `{3,4,5}` each contain a triangle cycle. The spanning forest keeps two edges in each triangle; the third edge in each component is redundant.

## 10. Problems Well Suited and Poorly Suited to DSU

### 10.1. Good Fit: Incremental Connectivity

DSU fits well when:

- The vertex set is known or can be mapped to indices.
- Edges are only added.
- Many queries ask whether two vertices are connected.
- The current component count is needed.
- New edges closing an undirected cycle must be detected.

A network system can use DSU to track groups of connected devices. A game can use DSU to track regions joined by newly built roads. An edge-streaming algorithm can use DSU to maintain components without re-traversing the graph.

### 10.2. Poor Fit: Arbitrary Edge Deletion

Standard DSU only knows how to merge sets. When deleting an edge, a component might:

- Remain connected via an alternate path.
- Split into two or more parts.

DSU does not store all edges needed to determine which happens. DSU's partition can only shrink in group count via union; there is no standard operation to split a group.

Example:

~~~text
Before deletion:

0 ─── 1 ─── 2

Delete edge (1, 2):

0 ─── 1       2
~~~

Looking only at DSU, all three vertices already lie in the same set; DSU does not know which specific edges `(0,1)` and `(1,2)` exist in order to split the group.

If a problem involves edge deletions, you may need:

- BFS/DFS on the current graph.
- Offline dynamic connectivity with rollback DSU and a segment tree over time.
- Specialized dynamic connectivity structures for online updates.

Those are advanced techniques, not capabilities of standard DSU.

### 10.3. Poor Fit: Finding Specific Paths

DSU can answer `connected(u, v)`, but does not return the sequence of vertices along a path from `u` to `v`. To obtain paths, store the graph using an adjacency list and run BFS/DFS or use another structure.

### 10.4. Poor Fit: Directed Cycles

In a directed graph, two vertices being in the same weakly connected component does not indicate whether a directed path exists from `u` to `v` or vice versa. Directed cycle detection usually uses DFS with color states, topological sorting, or SCC algorithms.

Never apply `find(u) == find(v)` to conclude a directed cycle exists.

## 11. Time and Space Complexity

Let `n` be the number of vertices, `m` be the number of processed edges, `q` be the number of connectivity queries, and `α(n)` be the inverse Ackermann function.

With path compression and union by size/rank:

| Operation | Amortized complexity |
|---|---:|
| Initialize DSU | O(n) |
| `find(x)` | O(α(n)) |
| `union(a,b)` | O(α(n)) |
| `connected(a,b)` | O(α(n)) |
| Add an edge and detect cycle | O(α(n)) |
| Process m edges | O(m α(n)) |
| Process m edges and q queries | O((m+q) α(n)) |
| DSU space | O(n) |

### 11.1. Comparison with Graph Traversal

If BFS/DFS were run after every edge to identify components, total cost could be huge. With DSU, each edge needs only two finds and at most one root link.

However, if you only need to analyze a single static graph and want component lists or paths, a single O(n+m) BFS/DFS may be simpler. DSU shines when **many edge-addition updates and connectivity queries are interleaved**.

### 11.2. Why Is Total Time Nearly Linear?

Processing `m` edges performs a constant number of find/union operations per edge. With the two heuristics:

- Path compression shortens queried paths.
- Union by size/rank prevents tall trees from forming initially.

Standard analysis gives total cost O(m α(n)) after O(n) initialization. Because α(n) grows extraordinarily slowly, practical total time is nearly O(n+m).

This is an **amortized bound over the entire sequence of operations**, not a claim that every individual `find` call always runs in constant time.

## 12. Implementation Variants and Representative Choices

### 12.1. Using Rank Instead of Size

If using rank, initialize `rank[x] = 0`. When two roots have equal rank, pick one root as parent and increment its rank.

This snippet is a drop-in replacement method for `union` in a DSU class using rank instead of a size array; `self.rank = [0] * n` must be initialized in `__init__`.

~~~python
def union_by_rank(self, a, b):
    ra = self.find(a)
    rb = self.find(b)

    if ra == rb:
        return False

    if self.rank[ra] < self.rank[rb]:
        ra, rb = rb, ra

    self.parent[rb] = ra

    if self.rank[ra] == self.rank[rb]:
        self.rank[ra] += 1

    self.components -= 1
    return True
~~~

Do not compare ranks of non-root nodes to select the parent. Only the ranks at the two current roots are meaningful in union decisions.

### 12.2. Enforcing the Smallest-Label Representative

Some problems want the representative always to be the smallest-labeled vertex in the group. You can store `minimum[root]` separately:

This extends the class in section 6: add `self.minimum = list(range(n))` in `__init__`, then use the following methods.


~~~python
def union_with_minimum(self, a, b):
    ra = self.find(a)
    rb = self.find(b)

    if ra == rb:
        return False

    # Still pick root by size to keep trees shallow.
    if self.size[ra] < self.size[rb]:
        ra, rb = rb, ra

    self.parent[rb] = ra
    self.size[ra] += self.size[rb]
    self.minimum[ra] = min(self.minimum[ra], self.minimum[rb])
    self.components -= 1
    return True

def component_minimum(self, x):
    return self.minimum[self.find(x)]
~~~

You do not have to force the physical root to be the smallest label. Separating **the structural representative** from **business metadata** keeps union-by-size performance while returning the component's smallest label.

## 13. Common Mistakes

1. **Directly assigning `parent[a] = b` without finding roots.** Can corrupt DSU trees or fail to merge the two sets properly.
2. **Not checking whether both roots are already equal.** Can inflate size or decrement component count even when the partition is unchanged.
3. **Forgetting to decrement `components` on successful union.** The counter no longer reflects the component count.
4. **Decrementing `components` even when union fails.** Component count becomes lower than reality.
5. **Updating size at a non-root node.** Set size must be stored and read at the root.
6. **Using union without size/rank.** Trees can grow tall and finds become slower.
7. **Confusing DSU parents with graph edges.** Parent pointers are representative links, not necessarily original graph edges.
8. **Concluding a graph has a cycle solely from component count.** You must check whether the added edge's union succeeded; component count alone does not identify which edge closes a cycle.
9. **Using DSU for directed graphs.** The same-set criterion does not detect directed cycles.
10. **Ignoring self-loops or parallel edges without specifying conventions.** They can be treated as cycles in multigraphs.
11. **Assuming DSU returns paths between two vertices.** DSU only answers same-set queries.
12. **Trying to delete an edge by arbitrarily editing `parent`.** DSU does not store enough information to split a component properly.
13. **Treating every `find` as exact O(1).** The theoretical bound is O(α(n)) amortized when combining both heuristics.
14. **Reading `size[x]` when `x` is not a root.** Must read `size[find(x)]`.
15. **Forgetting to validate vertex indices.** Negative indices in Python index from the end of the array if unchecked.
16. **Assuming the representative is always the smallest vertex.** Roots are determined by union by size/rank; if the smallest label is needed, store separate metadata.

## 14. Self-Check

**Question 1.** What information does DSU maintain?

**Answer:** A partition of elements into disjoint sets, typically represented by a forest of representative trees.

**Question 2.** What does `find(x)` return?

**Answer:** The representative root of the set containing `x`.

**Question 3.** Under what condition does `union(a,b)` return `False`?

**Answer:** When `a` and `b` already have the same representative, meaning they belong to the same set.

**Question 4.** What does path compression do?

**Answer:** When finding the root, it updates nodes along the path to point directly to the root, making later finds faster.

**Question 5.** Which root does union by size select as parent?

**Answer:** The root of the larger set; if equal, one root can be picked by convention and sizes added.

**Question 6.** Why does a successful union reduce the component count by one?

**Answer:** Two disjoint sets are replaced by a single set containing both, reducing total groups by exactly one.

**Question 7.** When adding an undirected edge `(u,v)`, what condition indicates the edge creates a cycle?

**Answer:** `find(u) == find(v)` before adding the edge, because a path already exists between both endpoints.

**Question 8.** What happens if the edge's two endpoints belong to different components?

**Answer:** The edge merges the two components into one; it does not create a cycle and `union` returns `True`.

**Question 9.** How is a self-loop `(u,u)` handled?

**Answer:** Both endpoints are always in the same set so union returns `False`; in a multigraph allowing self-loops, that edge forms a cycle of length 1.

**Question 10.** How are parallel edges interpreted?

**Answer:** In a multigraph, the second parallel edge connects two already-connected vertices and forms a cycle of length 2. In a simple graph, duplicate edges must be deduplicated or skipped under input rules.

**Question 11.** Why does standard DSU not support arbitrary edge deletion?

**Answer:** DSU only merges sets; it does not store full edge structure to know whether a component splits after deletion.

**Question 12.** What is the amortized complexity of find/union with path compression and union by size?

**Answer:** O(α(n)), where α is the inverse Ackermann function.

**Question 13.** Can DSU return a concrete path between two vertices?

**Answer:** No. It only determines whether two vertices share a component; BFS/DFS on an adjacency list is required to trace paths.

**Question 14.** If returning the smallest label in a component is required, must the root always be forced to be the smallest label?

**Answer:** No. You can keep roots chosen by union by size and store `minimum[root]` as separate metadata.

## Key Takeaways

- DSU/Union–Find maintains a partition of vertices into disjoint sets.
- `find(x)` returns the representative; `union(a,b)` merges two sets if they differ.
- Path compression compresses paths toward the root; union by size/rank limits tree height.
- When adding an undirected edge `(u,v)`, if both endpoints already share a representative, the new edge closes a cycle; if representatives differ, it merges two components.
- Each successful union reduces the component count by exactly one; `components` can be maintained without re-traversing the graph.
- Self-loops and parallel edges must be interpreted according to simple-graph or multigraph conventions.
- With path compression and union by size/rank, operation sequences take O(m α(n)) time and O(n) space.
- Standard DSU fits incremental edge-addition updates; it does not directly support edge deletion, path tracing, or directed cycle detection.
