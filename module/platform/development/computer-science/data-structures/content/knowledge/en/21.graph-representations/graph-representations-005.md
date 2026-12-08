# Adjacency List and Cost by Vertex Count and Edge Count

## 1. Why Do We Need a Graph Representation?

A graph consists of a set of vertices and a set of edges. Vertices represent objects; edges represent relationships or connections between objects. Examples:

- Social network: vertices are accounts, edges are friendship or follow relationships.
- Map: vertices are intersections, edges are road segments.
- Computer network: vertices are devices, edges are data transmission links.
- Course schedule: vertices are courses, directed edges represent prerequisites.

The same graph can be stored in multiple ways. The representation directly affects:

- Required memory.
- Cost of checking whether an edge exists.
- Cost of iterating a vertex's neighbors.
- Cost of adding/removing vertices and edges.
- Efficiency of BFS, DFS, and other graph algorithms.

This lesson focuses on the **adjacency list** and analyzes costs in terms of:

- V: number of vertices.
- E: number of edges.

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, learners build foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, focusing on invariants, operations, and time/space complexity to choose suitable structures. This lesson in the **Graph Representations** chapter helps you choose adjacency lists based on vertex count, edge count, and application query patterns.

After this lesson, you will be able to:

1. Describe an adjacency list and how each vertex's neighbors are stored.
2. Distinguish representations for directed, undirected, and weighted graphs.
3. Calculate the number of entries stored in an adjacency list in terms of V and E.
4. Analyze costs for adding, removing, checking edges, and getting vertex degree.
5. Explain why BFS/DFS on an adjacency list costs O(V+E).
6. Implement adjacency lists using lists and dictionaries in Python.
7. Choose between an adjacency list and an adjacency matrix based on graph density and workload.

## 2. Notation V and E

Before analyzing, let us clearly define:

- **V** is the number of vertices in the graph.
- **E** is the number of edges in the graph.
- **deg(v)** is the degree of vertex v in an undirected graph.
- **outdeg(v)** is the number of edges leaving v in a directed graph.
- **indeg(v)** is the number of edges entering v in a directed graph.

Example:

~~~text
      1
     / \
    0---2
        |
        3

V = {0,1,2,3}
E = {(0,1),(1,2),(2,0),(2,3)}

V = 4, E = 4
~~~

And E must be interpreted according to the graph type:

- Undirected graph: edge `{u,v}` makes no distinction of direction.
- Directed graph: arc `(u,v)` differs from `(v,u)`.
- Multigraph: multiple edges may exist between the same pair of vertices.
- Simple graph: no parallel edges; depending on the definition, self-loops may be allowed or disallowed.

When discussing the number of elements in an adjacency list, we must distinguish **logical edge count E** from **stored neighbor entries**. These two quantities are not always equal.

## 3. Idea Behind the Adjacency List

For each vertex u, store a list of all vertices adjacent to u. In other words, each vertex has a neighbor list.

Undirected graph example:

~~~text
0 ----- 1
|     /
|   /
2 ----- 3
~~~

One way to store it:

~~~text
adj[0] = [1, 2]
adj[1] = [0, 2]
adj[2] = [0, 1, 3]
adj[3] = [2]
~~~

Each row displays the vertices connected to the vertex on the left.

### 3.1. Each Vertex Has Its Own List

With V vertices, we have V lists:

~~~text
adj
 |
 +-- adj[0] -> [1, 2]
 +-- adj[1] -> [0, 2]
 +-- adj[2] -> [0, 1, 3]
 +-- adj[3] -> [2]
~~~

A vertex with no neighbors must still have an empty list. For example, isolated vertex 4:

~~~text
adj[4] = []
~~~

Do not omit an isolated vertex from the structure simply because it does not appear in any neighbor list. An adjacency list must store the entire vertex set, not only vertices that have edges.

### 3.2. Array-of-Lists Implementation

If vertices are numbered consecutively from 0 to V−1, we can use an array where each element is a list:

~~~python
adj = [[] for _ in range(5)]
~~~

Then:

- `adj[u]` is u's neighbor list.
- `len(adj)` is the vertex count V.
- `len(adj[u])` is the number of neighbor entries stored at u.

This is a common representation when vertices are integer-indexed.

In Python, each list and each referenced item also carries object overhead; O(V+E) analysis describes growth rate, not exact byte counts.

## 4. Adjacency List of an Undirected Graph

In an undirected graph, if an edge connects u and v, the two vertices are neighbors of each other:

\[
v\in adj[u]\quad\text{and}\quad u\in adj[v].
\]

Therefore, one logical edge `{u,v}` is normally stored in **two lists**.

Example with edges:

\[
E=\{\{0,1\},\{0,2\},\{1,2\},\{2,3\}\}.
\]

Adjacency list:

~~~text
0: [1, 2]
1: [0, 2]
2: [0, 1, 3]
3: [2]
~~~

### 4.1. Why Is an Edge Stored Twice?

Edge `{0,2}` indicates:

- When traversing from 0, we can reach 2.
- When traversing from 2, we can reach 0.

Hence the adjacency list stores 2 in `adj[0]` and 0 in `adj[2]`. Each non-loop undirected edge contributes two neighbor entries.

### 4.2. Counting Neighbor Entries

If an undirected graph has no self-loops:

\[
\sum_{v\in V}deg(v)=2E.
\]

This follows from the handshaking lemma: each edge touches two endpoints, so the sum of degrees equals twice the number of edges.

Thus:

- There are V lists, including empty lists.
- Total number of neighbor entries is 2E.
- Total asymptotic space is O(V+E).

If self-loops exist and the convention stores two entries for a loop at the same vertex, the degree sum formula still counts each loop twice. If adopting a convention that stores one entry, adjust degree calculation and formulas accordingly.

## 5. Adjacency List of a Directed Graph

In a directed graph, edge `(u,v)` goes from u to v. The adjacency list typically stores **the vertices to which u has outgoing edges**:

\[
v\in adj[u]\iff (u,v)\in E.
\]

Example:

~~~text
0 ---> 1
^      |
|      v
2 <--- 3

Arcs:
(0,1), (1,3), (3,2), (2,0)
~~~

Adjacency list:

~~~text
0: [1]
1: [3]
2: [0]
3: [2]
~~~

Each arc is stored once in the source vertex's list. Hence, without parallel edges:

\[
\sum_{v\in V}outdeg(v)=E.
\]

### 5.1. Incoming Direction Does Not Appear Automatically in Outgoing Lists

In the example above, `adj[0] = [1]` tells us 0 goes to 1. It does not tell us which vertices have edges entering 0. To find vertices entering 0, we must:

- Scan every list to find vertices containing 0; or
- Additionally store an incoming adjacency list.

Storing both outgoing and incoming lists references each arc in two structures, trading extra memory for faster bidirectional queries.

### 5.2. Out-Degree and In-Degree

With an adjacency list storing only outgoing edges:

- `outdeg(u) = len(adj[u])`, O(1) access for a list.
- `indeg(u)` requires scanning all lists, O(V+E), unless extra counters or an incoming list are maintained.

This is an important distinction when choosing structures for algorithms that perform many incoming-edge queries.

## 6. Weighted Adjacency Lists

In a weighted graph, each edge carries an additional value such as distance, cost, time, or capacity.

Instead of storing only the neighbor vertex, store a pair:

\[
(neighbor, weight).
\]

Road network example:

~~~text
A --5-- B
 \     /
  2   3
   \ /
    C
~~~

A weighted adjacency list:

~~~text
adj[0] = [(1, 5), (2, 2)]
adj[1] = [(0, 5), (2, 3)]
adj[2] = [(0, 2), (1, 3)]
~~~

When iterating neighbors, the algorithm receives both the target vertex and the weight.

### 6.1. Weighted Directed Graphs

For an arc u → v with weight w, store `(v, w)` in `adj[u]`. Do not automatically add `(u, w)` to `adj[v]` unless the graph is undirected.

### 6.2. Weights Can Be Numbers or Other Data

Weights are usually numbers for comparison or summation in algorithms. However, the adjacency list structure does not require `weight` to be a float; it can store labels, relationship types, or edge metadata.

If a vertex pair has multiple edges with different weights, a list-of-pairs adjacency list can retain all of them. Using a `neighbor → weight` dictionary gives each neighbor only one value, so parallel edges overwrite or require special handling.

## 7. Concrete Data Structures

### 7.1. Array of Lists

Suitable when:

- Vertices are numbered 0..V−1.
- The vertex count is known or rarely changes.
- Fast sequential neighbor iteration is needed.

~~~python
adj = [[] for _ in range(4)]
adj[0].append(1)
adj[1].append(0)
~~~

### 7.2. Dictionary Mapping Vertices to Lists

If vertices have labels such as city names or device codes, use a dictionary:

~~~python
adj = {
    "HaNoi": ["HaiPhong", "Vinh"],
    "HaiPhong": ["HaNoi"],
    "Vinh": ["HaNoi"],
    "DaNang": [],
}
~~~

A dictionary supports non-contiguous labels and still preserves isolated vertices with empty lists.

### 7.3. Weighted Adjacency List

~~~python
weighted_adj = {
    "A": [("B", 5), ("C", 2)],
    "B": [("A", 5), ("C", 3)],
    "C": [("A", 2), ("B", 3)],
}
~~~

For large graphs, choose the data type according to memory constraints, lookup speed, and whether parallel edges can occur.

## 8. Edge Storage Rules and Edge Cases

Before implementing, decide the graph type and whether the adjacency list allows duplicates.

| Case | List representation |
| --- | --- |
| Simple undirected graph | Add v to `adj[u]` and u to `adj[v]` |
| Directed graph | Add v only to `adj[u]` |
| Weighted edge | Store `(v, weight)` |
| Parallel edges | Allow multiple entries with the same vertex, or store separate edge IDs |
| Directed self-loop | Add u to `adj[u]` once for arc `(u,u)` |
| Undirected self-loop | Pick an explicit convention; e.g., store two entries of u in `adj[u]` to reflect both endpoints |
| Isolated vertex | Keep an empty list in `adj` |

### 8.1. Parallel Edges

In a multigraph, two distinct edges can connect the same u and v. A list can store:

~~~text
adj[u] = [v, v]
~~~

If the two edges have different weights:

~~~text
adj[u] = [(v, 4), (v, 9)]
~~~

Do not use a set or single-value dictionary per neighbor if parallel edges must be preserved without an edge-ID mechanism.

### 8.2. Self-Loops

A self-loop connects a vertex to itself. In a directed graph, it is arc u → u. In an undirected graph, degree-counting conventions usually count a loop twice because it touches the vertex at both ends.

If undirected `add_edge(u,u)` is implemented by appending twice to the same `adj[u]`, `len(adj[u])` reflects degree under the two-endpoint convention. Keep this rule consistent when deleting and counting edges.

## 9. Adjacency List Invariants

A valid representation should preserve:

1. Every vertex in V has an adjacency list.
2. Every neighbor entry references a valid vertex.
3. Directed graph: entry v in `adj[u]` represents arc u → v.
4. Undirected graph: if v is in `adj[u]`, u must also be in `adj[v]` under the same edge policy.
5. Weighted graph: every entry contains both neighbor and weight of the proper type.
6. If parallel edges are allowed, duplicate entry counts match the logical edge count.
7. Isolated vertices remain present with empty lists.

If an undirected edge is added to only one side, the representation becomes asymmetric. BFS from one end may succeed while failing from the other, leading to wrong results.

## 10. Memory Cost in Terms of V and E

This is the primary advantage of adjacency lists on sparse graphs.

### 10.1. Directed Graphs

Each vertex needs a list, giving V lists. Each arc is stored as exactly one entry in its source's list:

\[
space=O(V+E).
\]

### 10.2. Undirected Graphs

Each vertex needs a list. Each non-loop edge is stored at both ends:

\[
\text{total neighbor entries}=2E.
\]

Therefore:

\[
space=O(V+2E)=O(V+E).
\]

The factor of 2 does not alter the asymptotic order, yet still matters when estimating real memory consumption.

### 10.3. Why Must There Be O(V)?

Even in a graph with no edges:

\[
E=0.
\]

We still have to store V vertices, each with an empty list. Thus memory is not O(E) but O(V+E).

### 10.4. Upper Bounds on Edge Count in Simple Graphs

For a simple undirected graph without self-loops:

\[
E\le \frac{V(V-1)}{2}=O(V^2).
\]

For a simple directed graph without self-loops:

\[
E\le V(V-1)=O(V^2).
\]

If the graph is very dense, E can be Θ(V²), in which case an adjacency list also uses O(V²) entries. The memory advantage is clearest when E is much smaller than V².

## 11. Cost of Iterating Neighbors and Checking Edges

With a list, iterating all neighbors of u takes:

\[
O(deg(u))
\]

in an undirected graph, or O(outdeg(u)) in a directed graph.

Total scan across all lists:

\[
\sum_u O(|adj[u]|)=O(V+E).
\]

### 11.1. Checking if Edge u → v Exists

If `adj[u]` is a list, we must search for v in the list:

\[
O(|adj[u]|)=O(outdeg(u)).
\]

For an undirected graph, the cost is O(deg(u)).

If edge lookups are very frequent, sets can be used for neighbors to achieve expected O(1) lookup, though sets carry memory overhead and do not naturally retain parallel edges.

### 11.2. Getting Degree

With a list:

- Undirected graph: `degree(u) = len(adj[u])`, O(1).
- Directed graph: `outdegree(u) = len(adj[u])`, O(1).
- `indegree(u)`: requires scanning all lists, O(V+E), unless an incoming list or counter is maintained.

## 12. Cost of Adding and Removing Edges

### 12.1. Adding an Edge

When simply appending without duplicate checks:

- Directed: append v to `adj[u]`, O(1) amortized.
- Undirected: append v to `adj[u]` and u to `adj[v]`, O(1) amortized.

Amortized cost reflects that dynamic lists occasionally allocate and copy when growing capacity.

If the graph is simple and must prevent duplicate edges, we must check whether v is already in `adj[u]` before appending. With a list, this check takes O(deg(u)), followed by appending if absent.

### 12.2. Removing an Edge

With a list, the entry must be located and removed:

- Directed: O(outdeg(u)).
- Undirected: locate and remove at both ends, O(deg(u)+deg(v)).

If parallel edges exist, specify whether to delete one edge or all edges between the two vertices. In a weighted multigraph, identify which edge by weight or edge ID.

## 13. Cost of Adding and Removing Vertices

### 13.1. Adding a Vertex

With a dictionary, inserting a new key takes O(1) average time. With an array of lists of size V, adding a vertex can append an empty list in O(1) amortized time, provided the new index is managed consistently.

### 13.2. Removing a Vertex

Removing u requires:

- Dropping the outgoing edge list of u.
- Deleting all edges entering u.
- Updating neighbors' lists.
- Updating label/index mappings if present.

In a plain adjacency list without an incoming index, all lists must be scanned to find edges pointing to u. Overall cost is O(V+E), plus removing the found entries.

In an undirected graph, we can iterate u's neighbor list to remove u from each neighbor's list, though deleting from a list still requires finding the entry. For large data with frequent vertex/edge deletions, consider sets or an edge-index structure.

## 14. Summary Complexity Table

Assumptions:

- V vertices and E logical edges.
- Each vertex has one list.
- Directed graphs store each arc once; undirected graphs store two entries per non-loop edge.
- No auxiliary indices unless noted.

| Operation | Directed graph | Undirected graph |
| --- | --- | --- |
| Space | O(V+E) | O(V+E), typically 2E adjacency entries |
| Iterate neighbors of u | O(outdeg(u)) | O(deg(u)) |
| Scan all lists | O(V+E) | O(V+E) |
| Check edge u → v | O(outdeg(u)) | O(deg(u)) |
| Add edge, no duplicate check | O(1) amortized | O(1) amortized, append both ends |
| Add simple edge, with duplicate check | O(outdeg(u)) | O(deg(u)) |
| Remove an edge | O(outdeg(u)) | O(deg(u)+deg(v)) |
| Get out-degree / degree | O(1) | O(1) |
| Get in-degree without incoming list | O(V+E) | Separate incoming direction not applicable |
| Add vertex | O(1) amortized with dynamic map/list | O(1) amortized with dynamic map/list |
| Remove vertex, no reverse index | O(V+E) | O(V+E) |
| Full-graph BFS/DFS | O(V+E), with outer loop over all components | O(V+E), with outer loop over all components |

Find/remove costs in a list depend on the vertex's neighbor count, not directly O(E) for every operation. However, the upper bound of a single list is O(E).

## 15. BFS on an Adjacency List

Breadth-First Search explores layer by layer in distance from the start vertex. On unweighted graphs, BFS also finds the fewest-edge distances from the source to reachable vertices.

### 15.1. Steps

1. Mark the start vertex as visited and enqueue it.
2. Dequeue a vertex u from the front of the queue.
3. Iterate through `adj[u]`.
4. For each unvisited neighbor, mark it visited immediately upon enqueueing.
5. Repeat until the queue is empty.

Marking upon enqueueing prevents a vertex from being added to the queue multiple times by different parents.

### 15.2. Python Example

~~~python
from collections import deque


def bfs(adj, start):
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


adj = [
    [1, 2],
    [0, 2],
    [0, 1, 3],
    [2],
    [],
]

assert bfs(adj, 0) == [0, 1, 2, 3]
assert bfs(adj, 4) == [4]
~~~

BFS visit order may differ if neighbor lists are stored in a different order. What matters is that every reachable vertex is visited exactly once.

### 15.3. Why Is BFS O(V+E)?

In a single BFS run:

- Each vertex is enqueued and processed at most once: O(V).
- When processing u, we scan all of `adj[u]`.
- Total adjacency entries scanned across all vertices is O(E) for directed graphs or O(2E) for undirected graphs.

Therefore:

\[
T_{BFS}=O(V+E).
\]

When run from a single source, more precisely it is O(V_r+E_r), where V_r and E_r are the vertices/edges in the part reachable from the source. The O(V+E) bound is the whole-graph upper bound.

## 16. DFS on an Adjacency List

Depth-First Search goes deep down one branch before backtracking. It can be implemented recursively or with an explicit stack.

### 16.1. Iterative DFS

~~~python
def dfs(adj, start):
    visited = {start}
    order = [start]
    stack = [(start, iter(adj[start]))]

    # Each frame holds a neighbor iterator, mirroring recursive DFS.
    while stack:
        u, neighbors = stack[-1]
        v = next(neighbors, None)
        if v is None:
            stack.pop()
            continue
        if v not in visited:
            visited.add(v)
            order.append(v)
            stack.append((v, iter(adj[v])))

    return order


assert set(dfs(adj, 0)) == {0, 1, 2, 3}
assert dfs(adj, 4) == [4]
~~~

### 16.2. Cost

DFS also processes each vertex at most once and scans the neighbor list of each visited vertex. Therefore:

\[
T_{DFS}=O(V+E).
\]

Auxiliary space for `visited` and the stack/recursion is O(V). The adjacency list itself takes O(V+E).

## 17. Traversing an Entire Graph with Multiple Components

BFS/DFS starting from one vertex visits only the portion reachable from that vertex. If the graph is disconnected, visiting all vertices requires looping over every vertex:

~~~python
def connected_components(adj):
    visited = set()
    components = []

    for start in range(len(adj)):
        if start in visited:
            continue

        component = []
        stack = [start]
        visited.add(start)

        while stack:
            u = stack.pop()
            component.append(u)
            for v in adj[u]:
                if v not in visited:
                    visited.add(v)
                    stack.append(v)

        components.append(component)

    return components
~~~

The outer loop guarantees that isolated vertices are also placed into their own components. Total time remains O(V+E), because each vertex and each adjacency entry is processed a constant number of times.

This function assumes an undirected graph. On a directed graph, traversing from an unvisited vertex produces regions reachable along arc directions; it does not automatically compute weakly connected components or strongly connected components.

## 18. Adjacency List vs. Adjacency Matrix

The two common representations offer different trade-offs:

| Criterion | Adjacency list | Adjacency matrix |
| --- | --- | --- |
| Space | O(V+E) | O(V²) |
| Iterate neighbors of u | O(deg(u)) | O(V) |
| Check edge u-v | O(deg(u)) with list; expected O(1) with set | O(1) |
| Add edge | O(1) amortized on append | O(1) if matrix is already allocated |
| Remove edge | Search and remove in list | Set cell to 0/None, O(1) |
| Best suited for | Sparse graphs, heavy neighbor iteration | Dense graphs or frequent edge queries |

### 18.1. Sparse Graphs

Sparse graphs have E much smaller than V². For example, road networks rarely have direct connections between every pair of intersections.

When E = O(V), an adjacency list uses O(V) memory, whereas a matrix still uses O(V²). Lists therefore save substantial memory.

### 18.2. Dense Graphs

If nearly every pair of vertices is connected, E = Θ(V²). An adjacency list then also stores Θ(V²) entries. A matrix may be more convenient if the application constantly asks "is u directly connected to v?".

No single representation is best for every workload. Start from the operations performed most often.

## 19. Optimizations and Variants of Adjacency Lists

### 19.1. List or Set for Neighbors?

**List**:

- Fast and compact sequential iteration.
- Allows parallel edges.
- Checking existence and removing a neighbor requires linear search.

**Set**:

- Expected O(1) existence check.
- Expected O(1) add/remove.
- Does not keep parallel edges in the usual way.
- Higher memory overhead and iteration order is not guaranteed.

Some applications use sets for simple graphs with frequent membership queries; others use lists when traversal dominates or multigraphs are needed.

### 19.2. Storing Both Incoming and Outgoing

For directed graphs, you can store:

- `out_adj[u]`: vertices that u points to.
- `in_adj[v]`: vertices pointing to v.

When adding arc u → v, update both. Iterating outgoing or incoming edges then scales with the respective degree. In return, both structures must be kept synchronized and an extra O(E) memory is used.

### 19.3. Storing Edge IDs

If each edge has its own metadata, use:

~~~text
adj[u] = [(edge_id, v, weight), ...]
~~~

This is useful for multigraphs, deleting a specific parallel edge, or attaching per-edge state.

### 19.4. Sorting Neighbor Lists

If ascending traversal order is needed, each `adj[u]` can be sorted. Total cost:

\[
O\left(\sum_{u\in V}deg(u)\log(deg(u)+1)\right).
\]

Sorting gives BFS/DFS deterministic order by label, though it is not required for correctness of the basic algorithms.

## 20. Python Graph Implementation

The example below uses integer vertices 0..n−1, supports directed or undirected graphs, and allows parallel edges. For undirected edges, each edge is stored in both lists; a self-loop is stored as two entries in the same list.

~~~python
class Graph:
    def __init__(self, n, directed=False):
        if n < 0:
            raise ValueError("n must be non-negative")
        self.adj = [[] for _ in range(n)]
        self.directed = directed

    def _check_vertex(self, u):
        if type(u) is not int or not 0 <= u < len(self.adj):
            raise IndexError("vertex out of range")

    def add_edge(self, u, v):
        self._check_vertex(u)
        self._check_vertex(v)
        self.adj[u].append(v)
        if not self.directed:
            self.adj[v].append(u)

    def has_edge(self, u, v):
        self._check_vertex(u)
        self._check_vertex(v)
        return v in self.adj[u]

    def remove_edge(self, u, v):
        self._check_vertex(u)
        self._check_vertex(v)
        if v not in self.adj[u]:
            return False

        self.adj[u].remove(v)
        if not self.directed:
            self.adj[v].remove(u)
        return True

    def neighbors(self, u):
        self._check_vertex(u)
        return iter(self.adj[u])

    def degree(self, u):
        self._check_vertex(u)
        if self.directed:
            raise ValueError("use out_degree for directed graphs")
        return len(self.adj[u])

    def out_degree(self, u):
        self._check_vertex(u)
        return len(self.adj[u])

    def vertex_count(self):
        return len(self.adj)

    def adjacency_entry_count(self):
        return sum(len(neighbors) for neighbors in self.adj)
~~~

### 20.1. Undirected Graph Example

~~~python
g = Graph(5)
g.add_edge(0, 1)
g.add_edge(0, 2)
g.add_edge(1, 2)
g.add_edge(2, 3)

assert g.vertex_count() == 5
assert g.adj == [
    [1, 2],
    [0, 2],
    [0, 1, 3],
    [2],
    [],
]
assert g.degree(2) == 3
assert g.has_edge(0, 1)
assert not g.has_edge(0, 4)
assert g.adjacency_entry_count() == 8
~~~

There are 4 logical edges and 8 neighbor entries because each undirected edge is stored twice. Vertex 4 remains present with an empty list.

### 20.2. Directed Graph Example

~~~python
dg = Graph(4, directed=True)
dg.add_edge(0, 1)
dg.add_edge(1, 3)
dg.add_edge(3, 2)

assert dg.adj == [
    [1],
    [3],
    [],
    [2],
]
assert dg.out_degree(1) == 1
assert dg.has_edge(1, 3)
assert not dg.has_edge(3, 1)
~~~

No reverse direction is automatically added when `directed=True`.

## 21. Weighted Adjacency List Example

Weighted graphs commonly store `(neighbor, weight)` tuples. Simple example:

~~~python
weighted_adj = [[] for _ in range(4)]

def add_weighted_undirected_edge(adj, u, v, weight):
    adj[u].append((v, weight))
    adj[v].append((u, weight))


add_weighted_undirected_edge(weighted_adj, 0, 1, 5)
add_weighted_undirected_edge(weighted_adj, 0, 2, 2)
add_weighted_undirected_edge(weighted_adj, 1, 2, 3)

assert weighted_adj[0] == [(1, 5), (2, 2)]
assert weighted_adj[2] == [(0, 2), (1, 3)]
~~~

In an undirected graph, the same edge must have the same weight at both ends. Updating only one side leaves the data inconsistent.

## 22. Common Mistakes

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Adding only one direction for an undirected graph | Traversing from the other end misses the edge | Add to both `adj[u]` and `adj[v]` |
| Automatically adding reverse edge in a directed graph | Changes graph semantics | Store only source-to-target arcs |
| Dropping isolated vertices | Wrong V and missed separate components | Initialize a list for every vertex |
| Confusing E with neighbor entry count | Misestimates memory | Undirected typically has 2E entries; directed has E entries |
| Checking an edge by scanning the whole graph | Unnecessary O(V+E) work | Scan only `adj[u]`, or use a set if appropriate |
| Using a set for a multigraph | Loses parallel edges | Use a list or store edge IDs |
| Deleting only one side of an undirected edge | Adjacency list loses symmetry | Remove both corresponding entries |
| Ignoring self-loops | Wrong degree or wrong removal count | Explicitly define loop storage rules |
| Using `len(adj[u])` as indegree | Confuses outgoing and incoming edges | Use an incoming list or indegree counter |
| Assuming list edge lookup is always O(1) | Cost scales with degree | Analyze as O(deg(u)) |
| Using an adjacency list for dense edge queries | Membership can take linear time | Consider a matrix or set |

## 23. Practice Exercises and Hints

### Exercise 1 — Counting Neighbor Entries

An undirected loopless graph has 8 edges. How many total neighbor entries are in its adjacency list?

**Hint:** 2E = 16.

### Exercise 2 — Directed Graph

A directed graph has 10 arcs. If only an outgoing adjacency list is stored, what is the total number of entries?

**Hint:** Each arc is stored once, total E = 10.

### Exercise 3 — Isolated Vertex

A graph has 6 vertices and only edges 0–1 and 1–2. What is vertex 5's list? Does memory account for vertex 5?

**Hint:** `adj[5] = []`; it still incurs O(1) cost for the list/vertex entry within O(V+E).

### Exercise 4 — Vertex Degree

For an undirected graph with `adj[2] = [0,1,3,4]`, what is `degree(2)`?

**Hint:** 4.

### Exercise 5 — In-Degree

A directed graph stores only an outgoing list. Why can't `indegree(u)` be retrieved directly via `len(adj[u])`?

**Hint:** `adj[u]` holds outgoing edges, not incoming edges.

### Exercise 6 — Checking an Edge

Vertex u has 12 neighbors. Searching for v in a list requires at most how many comparisons as an upper bound?

**Hint:** O(deg(u)), at most around 12 element checks.

### Exercise 7 — Adding an Undirected Edge

When adding edge `{u,v}`, which lists must be modified?

**Hint:** Add v to `adj[u]` and u to `adj[v]`.

### Exercise 8 — Self-Loop

Under the convention of storing two entries for an undirected self-loop, how many entries does `add_edge(u,u)` add to `adj[u]`?

**Hint:** Two entries of u.

### Exercise 9 — BFS Complexity

Why is BFS on an adjacency list O(V+E) rather than O(V²) for sparse graphs?

**Hint:** Each vertex is processed once, and total adjacency entries scanned is O(E).

### Exercise 10 — DFS from One Source

A graph has multiple components. Does DFS from s visit all vertices?

**Hint:** No; it only visits the part reachable from s. To traverse the whole graph, loop over unvisited vertices.

### Exercise 11 — Weighted List

For entry `(v, 7)` in `adj[u]`, what does it mean?

**Hint:** There is an edge/arc from u to v with weight 7.

### Exercise 12 — Parallel Edges

Why is a list better suited to multigraphs than a simple neighbor set?

**Hint:** A list retains multiple entries for the same neighbor; a set deduplicates them.

### Exercise 13 — Matrix or List?

A graph has V=10000 and E≈V. Which representation should be considered to save memory?

**Hint:** Adjacency list uses O(V+E), whereas matrix uses O(V²).

### Exercise 14 — Dense Graph

If E=Θ(V²) and a program constantly checks whether edge u-v exists, which structure may fit well?

**Hint:** An adjacency matrix for O(1) queries, or neighbor sets if lists are still desired.

### Exercise 15 — Removing an Undirected Edge

Why is removing v from `adj[u]` without removing u from `adj[v]` a bug?

**Hint:** It breaks the symmetry invariant; the graph no longer represents a consistent undirected edge.

### Exercise 16 — Entry Count with Parallel Edges

An undirected graph has 5 logical edges, where one vertex pair has two parallel edges. With no self-loops, what is the total number of neighbor entries?

**Hint:** Still 2E = 10; each distinct edge is stored at both ends.

### Exercise 17 — Adding a Simple Edge

With a list, why can ensuring no duplicate edge is added make `add_edge` cost O(deg(u))?

**Hint:** You must search for v in `adj[u]` before appending.

### Exercise 18 — Incoming Adjacency

To quickly find all vertices pointing to u, what needs to be added?

**Hint:** An incoming adjacency list or an indegree counter; if listing them is required, an incoming list.

### Exercise 19 — Removing a Vertex

Why can removing a vertex from a directed graph require scanning all lists if there is no incoming index?

**Hint:** You must find all arcs from other vertices pointing into the deleted vertex.

### Exercise 20 — Designing a Representation

A weighted map application has few edges relative to V and frequently traverses roads leaving an intersection. Choose a representation and explain why.

**Hint:** Weighted adjacency list; each entry stores `(neighbor, distance)`, O(V+E) memory, and neighbor traversal scales with degree.

## 24. Checklist and Summary

Before choosing or implementing an adjacency list, ask:

1. **Graph type:** directed or undirected?
2. **Weights:** do edges carry weights or metadata?
3. **Vertices:** contiguous labels for an array or arbitrary labels for a dictionary?
4. **Isolated vertices:** are all vertices retained with empty lists?
5. **Undirected edges:** are both endpoints updated?
6. **Directed edges:** are reverse edges avoided?
7. **Parallel edges:** are they allowed and do edge IDs need to be preserved?
8. **Self-loops:** what are the storage and degree conventions?
9. **Memory:** is the entry count E or 2E?
10. **Membership:** look up edges via list or set?
11. **Degree:** need outdegree, indegree, or degree?
12. **Incoming edges:** is an incoming adjacency list needed?
13. **Updates:** do add/remove edge and vertex preserve invariants?
14. **Traversal:** do BFS/DFS handle all components when needed?
15. **Density:** is E much smaller than V² or close to V²?

### Key Points to Remember

- An adjacency list stores a neighbor list for each vertex.
- Directed graphs usually store each arc once at the source vertex.
- Undirected graphs usually store each edge twice, once at each endpoint.
- Adjacency list memory is O(V+E); undirected graphs have roughly 2E adjacency entries.
- Iterating u's neighbors costs O(deg(u)); checking an edge in a list also costs O(deg(u)).
- Adding an edge via append is O(1) amortized when skipping duplicate checks.
- BFS and DFS have total cost O(V+E) when traversing an adjacency list.
- Adjacency lists suit sparse graphs and algorithms that frequently iterate neighbors.
- Adjacency matrices are better suited when O(1) membership is needed and the graph is dense.

**Conclusion:** An adjacency list represents a graph with one neighbor list per vertex. It uses O(V+E) space and allows neighbor iteration proportional to the incident edges, making it well suited for sparse graphs and BFS/DFS. When analyzing, distinguish logical edge count from stored entry count: directed graphs normally store E entries, while undirected graphs store about 2E entries. Clearly defining edge direction, weights, parallel edges, self-loops, and frequent queries helps choose the right structure and keep the representation consistent.
