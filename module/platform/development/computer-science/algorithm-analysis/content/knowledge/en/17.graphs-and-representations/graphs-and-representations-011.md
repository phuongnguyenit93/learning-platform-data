# Kruskal with edge sorting and union-find costs

Kruskal's algorithm finds a minimum spanning tree (MST) of a weighted undirected graph. The algorithm sorts the edges in increasing weight order, then successively adds the lightest edge if that edge does not form a cycle. The Disjoint Set Union (DSU, or Union-Find) data structure helps quickly check whether the two endpoints of an edge are already in the same component.

Analyzing Kruskal requires separating two main cost components: sorting \(m\) edges and performing find/union operations on \(V\) vertices. With comparison sorting, the sorting phase typically takes \(O(m\log m)\); DSU using union by rank or size combined with path compression has a total amortized cost of \(O((V+m)\alpha(V))\). Therefore, the general time bound is \(O(V+m\log m+(V+m)\alpha(V))\). In many simple graphs, the sorting cost dominates.

This lesson belongs to the chapter **Graphs and Representations** of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module analyzes correctness, time, and space using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also examines lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. This lesson focuses on the conditions for applying Kruskal, proving the safe-edge choice, the role of DSU, and how to sum sorting, union, memory, and I/O costs.

## 1. The Minimum Spanning Tree Problem

Given a connected weighted undirected graph:

\[
G=(V,E),
\]

where \(V\) is the vertex set, \(E\) is the edge set, and each edge \(e\) has weight \(w(e)\). Let:

\[
|V|=V,\qquad |E|=m.
\]

A **spanning tree** is a subgraph containing all vertices of \(G\) that is connected and acyclic. Every tree with \(V\) vertices has exactly \(V-1\) edges. A minimum spanning tree is a spanning tree with the smallest total edge weight:

\[
W(T)=\sum_{e\in T}w(e).
\]

Kruskal's goal is to find a spanning tree \(T\) such that:

\[
W(T)=\min_{T'\text{ is a spanning tree of }G}W(T').
\]

Weights can be negative, equal, or positive. Kruskal remains correct with negative weights because the algorithm relies only on weight ordering and cycle properties, and does not require non-negative weights.

If the graph is disconnected, no spanning tree containing all vertices exists. In that case, Kruskal produces a **minimum spanning forest**: one minimum spanning tree for each connected component of the graph.

## 2. Greedy Idea of Kruskal

Kruskal builds a forest consisting of the selected edges. Initially, each vertex is its own separate component and no edges have been selected.

The algorithm processes edges in nondecreasing order of weight:

1. Examine the lightest unprocessed edge.
2. If the two endpoints belong to different components, add the edge to the forest.
3. If the two endpoints already belong to the same component, discard the edge because adding it would create a cycle.
4. Continue until \(V-1\) edges have been selected in a connected graph, or all edges have been processed.

For example, if edge \((u,v)\) connects two different components, adding this edge merges the two components into one larger component without creating a cycle. If \(u\) and \(v\) are already connected in the current forest, there is a path between them; adding \((u,v)\) would create a cycle.

The key point is that Kruskal does not select an edge merely because it is light. The edge must simultaneously connect two currently different components.

## 3. Pseudocode for Kruskal

Suppose each edge is represented by the tuple \((u,v,w)\), where \(u,v\) are the two endpoints and \(w\) is the weight.

~~~text
KRUSKAL(V, E):
    for each vertex v in V:
        MAKE-SET(v)

    sort E by nondecreasing weight
    F = empty set
    total_weight = 0

    for each edge (u, v, w) in sorted E:
        if UNION(u, v):
            add (u, v, w) to F
            total_weight = total_weight + w

            if size(F) == V - 1:
                break

    return F, total_weight
~~~

In the pseudocode, UNION(u, v) performs two FIND operations. It returns true if the two endpoints belong to different sets and merges them; it returns false if they are already in the same set.

The stopping condition at \(V-1\) edges is sufficient to conclude that a spanning tree has been formed only if the graph is connected. If the graph is disconnected, the loop terminates when all edges are exhausted, and the result is a minimum spanning forest.

For \(V=0\) or a graph with no edges, input conventions must be handled separately. In standard graph problems with at least one vertex, the spanning tree of a single-vertex graph has 0 edges.

## 4. How Does DSU Check for Cycles?

DSU maintains a partition of the vertices into disjoint sets. Each set corresponds to a connected component in the forest of selected edges.

Two main operations:

- FIND(x): returns the representative of the set containing x.
- UNION(x, y): merges two sets if they are different; returns whether the merge succeeded.

When examining edge \((u,v)\):

\[
FIND(u)=FIND(v)
\]

if and only if \(u,v\) are already connected by the selected edges. Therefore:

- Different representatives: adding the edge is safe and creates no cycle.
- Equal representatives: discard the edge, because a path already exists between the two endpoints.

DSU is commonly implemented using a parent array, union by rank or size, and path compression. With \(V\) vertices and \(m\) edges, the total DSU cost in Kruskal is:

\[
O((V+m)\alpha(V)),
\]

where \(\alpha\) is the inverse Ackermann function. This is an amortized bound for the entire sequence of operations, not a claim that each individual FIND always takes \(O(\alpha(V))\) time.

## 5. DSU Implementation Using Union by Size

Initialize each vertex as its own separate set:

~~~text
MAKE-SET(x):
    parent[x] = x
    size[x] = 1
~~~

Find the representative with path compression:

~~~text
FIND(x):
    if parent[x] != x:
        parent[x] = FIND(parent[x])
    return parent[x]
~~~

Union by size:

~~~text
UNION(x, y):
    rx = FIND(x)
    ry = FIND(y)

    if rx == ry:
        return false

    if size[rx] < size[ry]:
        swap(rx, ry)

    parent[ry] = rx
    size[rx] = size[rx] + size[ry]
    return true
~~~

At each union, the root of the smaller tree is attached to the root of the larger tree. If the two vertices are already in the same set, the function returns false and leaves the structure unchanged.

Union by size guarantees \(O(\log V)\) height even without path compression: every time the depth of a vertex increases, the size of the set containing it at least doubles. Path compression makes subsequent find paths shorter. Combining both techniques yields a total amortized cost of \(O((V+m)\alpha(V))\).

size can be replaced with rank. There is no need to store both if only one union rule is used.

## 6. Step-by-Step Example

Consider a graph with 5 vertices and the edges:

| Edge | Weight |
|---|---:|
| \((1,2)\) | 1 |
| \((2,3)\) | 2 |
| \((1,3)\) | 3 |
| \((3,4)\) | 4 |
| \((4,5)\) | 5 |
| \((2,5)\) | 7 |
| \((1,5)\) | 8 |

The edges are already listed in increasing order of weight. Initially there are five sets:

~~~text
{1}  {2}  {3}  {4}  {5}
~~~

Process one by one:

| Edge | Endpoints in same set? | Decision | Number of selected edges |
|---|---|---|---:|
| \((1,2)\), weight 1 | No | Select | 1 |
| \((2,3)\), weight 2 | No | Select | 2 |
| \((1,3)\), weight 3 | Yes | Discard because it creates a cycle | 2 |
| \((3,4)\), weight 4 | No | Select | 3 |
| \((4,5)\), weight 5 | No | Select | 4 |

Once \(V-1=4\) edges have been selected, the algorithm stops. The resulting tree consists of:

\[
T=\{(1,2),(2,3),(3,4),(4,5)\}
\]

and total weight:

\[
W(T)=1+2+4+5=12.
\]

Edge \((1,3)\) is discarded because at the time it is examined, the path \(1\to2\to3\) already exists. Adding that edge would create the cycle \(1-2-3-1\).

## 7. Correctness Proof: The Forest Remains Acyclic

We prove the invariant:

> After each step, the set of selected edges forms a forest, that is, it contains no cycles.

**Initialization:** initially there are no edges, so the subgraph has no cycles.

**Maintenance:** an edge \((u,v)\) is selected only when FIND(u) differs from FIND(v). Then \(u\) and \(v\) belong to different components, so there is no path between them in the current forest. Adding an edge connecting two different components cannot create a cycle.

If the two endpoints are in the same set, the algorithm discards the edge, so the structure does not change.

Therefore, after every step, the selected edges always form a forest.

When the graph is connected and the algorithm selects \(V-1\) edges, the forest has one component containing all vertices. A connected forest is a tree, so the result is a spanning tree.

## 8. Optimality Proof Using the Cut Property

A **cut** partitions the vertex set into two non-empty parts \(S\) and \(V\setminus S\). An edge crosses the cut if one endpoint is in \(S\) and the other endpoint is outside \(S\).

**Lightest-edge cut property:** if an edge \(e\) has the smallest weight among all edges crossing a cut, then there exists a minimum spanning tree containing \(e\). If the minimum weight is unique, that edge belongs to every minimum spanning tree.

We apply this property to each edge Kruskal selects. At the moment edge \(e=(u,v)\) is examined, its two endpoints belong to different components of the current forest. Consider the cut having all vertices in \(u\)'s component on one side, and the remaining components—including \(v\)—on the other side.

Because edges are examined in nondecreasing order, every edge lighter than \(e\) has already been processed. A lighter edge crossing this cut could not have been discarded due to both endpoints being in the same component: DSU components only merge and never split, so if two endpoints were ever in the same component, they would still be in the same component now. Hence, no lighter edge crosses the current cut.

Thus, \(e\) is a lightest edge crossing the chosen cut and is a safe edge: \(e\) can be added while still leaving at least one minimum spanning tree containing all selected edges.

By induction, every edge selected by Kruskal is safe. When the graph is connected and \(V-1\) edges have been selected, the result is a minimum spanning tree.

If multiple edges share the minimum weight, multiple minimum spanning trees may exist. Kruskal remains correct; the processing order among equal-weight edges can determine which specific tree is returned.

## 9. Why Is Edge Sorting the Major Cost?

Let \(m=|E|\) be the number of edges. Standard Kruskal must process edges in nondecreasing weight order. Using a comparison sorting algorithm such as heapsort or mergesort, the sorting time is:

\[
T_{\mathrm{sort}}(m)=O(m\log m).
\]

This is a cost on the edge list, not on the number of vertices. If the graph has many more edges than vertices, replacing \(m\) with \(V\) in this expression yields an incorrect bound.

After sorting, the algorithm scans the edge list once. Each edge causes at most two FIND calls inside UNION, plus a constant number of operations to link roots and add the edge to the result.

Therefore:

\[
T_{\mathrm{DSU}}(V,m)=O((V+m)\alpha(V)).
\]

The \(O(V)\) term is DSU initialization; the \(m\)-dependent cost comes from component checks and unions.

## 10. Combining the Time Recurrence

We can split Kruskal's running time into three parts:

### 10.1. Initialization

Create one set for each vertex:

\[
T_{\mathrm{init}}(V)=O(V).
\]

### 10.2. Edge Sorting

Sort \(m\) edges by weight:

\[
T_{\mathrm{sort}}(m)=O(m\log m)
\]

with efficient comparison sorting.

### 10.3. Edge Scan and DSU Operations

There are at most \(m\) UNION calls; each calls FIND twice. With union by rank/size and path compression, the total amortized cost is:

\[
T_{\mathrm{DSU}}(V,m)=O((V+m)\alpha(V)).
\]

### 10.4. Total Time

Summing the components:

\[
\boxed{
T_{\mathrm{Kruskal}}(V,m)
=O\bigl(V+m\log m+(V+m)\alpha(V)\bigr).
}
\]

This is the general bound for implementations using comparison sorting and standard optimized DSU. If weights have comparison cost \(C_w\) instead of constant cost, the sorting part must be multiplied by the corresponding comparison cost:

\[
O(m\log m\cdot C_w).
\]

If edges are stored as large records, the cost of moving records during sorting can also be significant. One can sort an array of indices or pointers to edges to reduce copying large data, though indirect access cost must then be accounted for.

## 11. When Does Sorting Dominate?

For sufficiently large \(m\), \(\alpha(V)\) grows very slowly compared to \(\log m\). Therefore, in the standard RAM model, the \(m\log m\) term is usually larger than the DSU operations term.

For a simple graph:

\[
m\leq\frac{V(V-1)}2=O(V^2).
\]

It follows that:

\[
\log m=O(\log V).
\]

When the graph is connected with \(V\geq2\), \(m\geq V-1\), so the bound is often written concisely as:

\[
T_{\mathrm{Kruskal}}=O(m\log V).
\]

This shorthand relies on the assumptions of a simple and connected graph. For multigraphs with many parallel edges, \(m\) can exceed \(V^2\), so \(\log m\) should be kept in the general expression.

If the graph has very many isolated vertices, \(V\) can be large while \(m\) is small. In that case, the \(O(V)\) initialization cost cannot be neglected.

## 12. Analysis for Sparse and Dense Graphs

A **sparse** graph has a number of edges nearly linear in the number of vertices, such as \(m=O(V)\). Then:

\[
T_{\mathrm{sort}}=O(V\log V),
\]

and the total running time of Kruskal is \(O(V\log V)\) in the standard model.

A **dense** graph has a number of edges close to \(V^2\). Then:

\[
m=\Theta(V^2),
\qquad
T_{\mathrm{sort}}=O(V^2\log V).
\]

Edge sorting can be very expensive because a quadratic number of edges must be processed. For dense graphs represented by an adjacency matrix, Prim's algorithm has an \(O(V^2)\) implementation, which can be more suitable. With an adjacency list and priority queue representation, Prim has different bounds; algorithm choice depends on the representation and graph density.

| Graph type | Edge count relation | Common Kruskal bound |
|---|---:|---:|
| Sparse | \(m=O(V)\) | \(O(V\log V)\) |
| Dense, simple graph | \(m=\Theta(V^2)\) | \(O(V^2\log V)\) |
| General, possibly with many parallel edges | \(m\) independent of \(V^2\) | \(O(V+m\log m+(V+m)\alpha(V))\) |

## 13. Early Stopping and Number of DSU Operations

If the graph is connected, Kruskal stops immediately after selecting \(V-1\) edges. Then DSU does not need to be called for the remaining edges.

However, the standard algorithm still must sort the entire edge list before scanning, so the sorting cost remains \(O(m\log m)\). Early stopping reduces the actual number of DSU operations, but does not eliminate the sorting cost already incurred.

If the graph is disconnected, \(V-1\) edges cannot be reached. The algorithm must examine all edges to complete the minimum spanning forest.

Let \(r\) be the number of connected components of the graph. The minimum spanning forest has:

\[
V-r
\]

edges. For a connected graph, \(r=1\) and the number of edges is \(V-1\).

## 14. Handling Equal-Weight Edges, Parallel Edges, and Self-Loops

Kruskal can handle:

- **Parallel edges:** multiple edges connecting the same pair of vertices. The algorithm examines the smaller-weight edge first; subsequent edges can be discarded if both endpoints are already connected.
- **Self-loops:** an edge connecting a vertex to itself. Both endpoints are guaranteed to be in the same DSU set, so UNION returns false and the edge is discarded.
- **Equal weights:** the ordering among equal-weight edges can be arbitrary or use edge ID as a tie-breaker. The resulting tree may differ, but remains optimal.
- **Negative weights:** remain valid; ascending sorting and the cut property do not require non-negative weights.

If deterministic results across runs are needed, one can sort by the key pair \((w,id)\), where id is a unique edge identifier. This secondary rule only determines the order among edges of equal weight.

## 15. Lower Bounds and Limits of the Sorting Argument

In a standard Kruskal implementation, comparison sorting \(m\) weights takes \(O(m\log m)\) in the worst case. The comparison model has an \(\Omega(m\log m)\) lower bound for completely sorting \(m\) distinct keys.

However, one should not infer that every minimum spanning tree algorithm needs to fully sort all edges or has an \(\Omega(m\log m)\) lower bound. Kruskal chooses a specific processing order and pays the cost of that sorting. Other MST algorithms can organize work differently, and assumptions about the weight domain or computation model can also change the choice.

If weights are integers in a small range, counting sort or radix sort can be used to sort faster than comparison sorting under suitable conditions. In that case, costs depending on the value range size and weight representation must be accounted for.

## 16. Space Complexity of Kruskal

With an edge list representation:

- The edge list requires \(O(m)\) memory.
- The parent array requires \(O(V)\).
- The rank or size array requires \(O(V)\).
- The result list requires at most \(O(V)\) edges if the graph is connected; for a spanning forest it also does not exceed \(V-1\) edges.

Total memory:

\[
S(V,m)=O(V+m).
\]

If sorting in place, the sorting algorithm may require only small auxiliary memory or \(O(\log m)\), depending on the specific algorithm. If mergesort is used on the edge list, auxiliary memory is typically \(O(m)\). Therefore, when reporting space complexity, one should state the sorting algorithm used and whether the result list is stored separately.

If the input graph is already in memory and the edge list is allowed to be reordered, it can be sorted directly. If the input must be preserved, a copy must be created or edge indices sorted; copying increases memory by \(O(m)\).

## 17. I/O Cost When the Edge List Is Large

When \(m\) is too large to hold all edges in RAM, edge sorting becomes an external-memory problem. The cost is not just the number of comparisons, but also the number of block reads and writes.

In the I/O model:

- \(B\) is the number of records that can be transferred in one block.
- \(M\) is the main memory capacity measured in number of records.
- One read or write of one block is counted as one I/O operation.

External-memory sorting using multi-way partitioning and merging has an I/O bound commonly expressed as:

\[
\operatorname{Sort}(m)
=\Theta\left(
\frac mB\log_{M/B}\frac mB
\right)
\]

in the standard model with \(M\) sufficiently large relative to \(B\). This is a bound on the number of block transfers, not CPU time.

After sorting, Kruskal reads edges sequentially. If the DSU arrays fit in RAM, parent/rank/size operations stay in main memory. If DSU also does not fit in RAM, parent accesses can be random and cause unpredictable I/O; external-memory graph algorithms or block-oriented data layouts are then needed.

For large data, sequential reading of edges after sorting usually has good locality. DSU cost on smaller arrays typically does not dominate I/O, though that must not be assumed if the number of vertices is very large.

## 18. Comparison of Kruskal and Prim

Both Kruskal and Prim find a minimum spanning tree, but they organize work differently:

| Criterion | Kruskal | Prim |
|---|---|---|
| Selection unit | Lightest unexamined edge | Lightest edge connecting current tree to an outside vertex |
| Supporting structure | DSU | Priority queue or key array |
| Dominant cost | Edge sorting | Updating and extracting minimum key |
| Favorable representation | Edge list | Adjacency list or adjacency matrix |
| Common bound | \(O(m\log m)\) plus DSU | \(O(m\log V)\) with binary heap; \(O(V^2)\) with matrix |

Kruskal is often well suited to sparse graphs where an edge list is already available. Prim with an adjacency matrix can suit dense graphs. No single algorithm is always best across all representations and densities.

## 19. Total Cost Calculation Example

Suppose a graph has:

\[
V=10^5,\qquad m=3\cdot10^5.
\]

This is a sparse graph since \(m=O(V)\). The cost components have orders:

- DSU initialization: \(O(10^5)\).
- Edge sorting: \(O(3\cdot10^5\log(3\cdot10^5))\).
- DSU: \(O((10^5+3\cdot10^5)\alpha(10^5))\).

In practice, \(\alpha(10^5)\) is very small. Edge sorting usually dominates the operation count. However, actual running time also depends on edge storage layout, cache behavior, weight comparisons, and swap counts.

If a graph has \(V=10^5\) but \(m=10^8\), the sorting phase grows sharply and memory for storing the edge list can become a problem. In that case, one should consider another algorithm, external-memory representation, or exploiting the weight domain if possible.

## 20. Time Analysis When Weights Have Different Comparison Costs

A simple model treats each weight comparison as \(O(1)\). This is reasonable for fixed-width integers or floating-point numbers in the RAM model.

If weights are strings, arbitrary-precision integers, or objects with complex comparison, let \(C_w\) be the cost of comparing two weights. Then:

\[
T_{\mathrm{sort}}=O(m\log m\cdot C_w).
\]

DSU does not compare weights; it processes only vertex indices and parent pointers. Thus the total time can be written:

\[
O\left(
m\log m\cdot C_w
+(V+m)\alpha(V)
+V
\right).
\]

If moving entire edge records of size \(s\) bytes during sorting, memory bandwidth cost also depends on \(s\). Sorting edge indices instead of records can reduce data movement, at the cost of indirect access during comparisons.

## 21. Parallelization and Dependency Limits

Parallel sorting algorithms exist for edge sorting, but Kruskal's edge-scanning phase has DSU state dependencies:

- The decision to select or discard an edge depends on prior union operations.
- Two different edges may affect overlapping components, so concurrent UNION operations require synchronization to preserve correctness.
- Parallel sorting does not automatically make all of Kruskal parallel.

A parallel implementation must use a parallel MST algorithm or a batch-processing design with its own proof. One cannot simply run lock-free UNION operations on the same parent array and assume the result matches sequential Kruskal order.

Therefore, the sequential bound \(O(m\log m+(V+m)\alpha(V))\) does not directly describe parallel running time. Parallel analysis requires separating total work, dependency depth, and synchronization overhead.

## 22. Procedure for Analyzing a Kruskal Implementation

When solving a problem or reading Kruskal source code, perform the following steps:

1. **Identify the graph type:** undirected, weighted; connected or possibly disconnected; are there parallel edges or self-loops?
2. **Identify the output:** minimum spanning tree or minimum spanning forest?
3. **Count sizes:** \(V\) vertices and \(m\) edges.
4. **Identify the sorting method:** comparison sort, counting sort, radix sort, or pre-sorted edges.
5. **Compute the sorting cost:** do not replace \(m\) with \(V\) unless a relation between them is established.
6. **Check DSU:** does it use union by rank/size and path compression?
7. **Count DSU operations:** at most \(m\) unions, each calling find twice.
8. **Add initialization:** creating a singleton set for \(V\) vertices takes \(O(V)\).
9. **Check the stopping condition:** \(V-1\) edges is reached only if the graph is connected.
10. **Compute memory:** edge list, DSU, result, and sorting auxiliary space.
11. **Consider I/O:** do the edge list and DSU fit in RAM?
12. **Compare with alternatives:** for dense graphs or matrix representations, compare with Prim.

## 23. Common Mistakes

- **Selecting the lightest edge without checking for cycles:** can produce a subgraph that is not a tree.
- **Using DSU but forgetting to call FIND before merging:** representatives must be compared, not the two vertices directly.
- **Omitting the sorting cost:** this is usually the dominant component of Kruskal.
- **Writing \(O(V\log V)\) for every graph:** the number of edges is \(m\); the correct sorting bound is \(O(m\log m)\).
- **Forgetting DSU initialization cost:** if there are many isolated vertices, \(O(V)\) remains significant even if \(m\) is small.
- **Confusing a spanning tree with a spanning forest:** a disconnected graph cannot have a spanning tree containing all vertices.
- **Stopping after \(V-1\) edges without checking connectivity:** this condition confirms a spanning tree only when the graph is connected.
- **Calling \(O(\alpha(V))\) the worst-case bound of each individual FIND:** this is an amortized bound for the entire sequence when using both union by rank/size and path compression.
- **Assuming every MST algorithm must sort all edges:** that is a property of standard Kruskal implementations, not a general conclusion for all MST algorithms.
- **Ignoring equal-weight edges:** multiple MSTs may coexist; tie-breaking order can change the resulting tree without losing optimality.
- **Not accounting for sorting memory:** mergesort, heapsort, and index sorting have different auxiliary space requirements.
- **Arbitrarily parallelizing UNION:** DSU operations have dependencies and require synchronization or a separately proven parallel algorithm.

## 24. Self-Check

**Question 1.** In what order does Kruskal process edges?

**Answer:** In nondecreasing order of weight, from lightest edge to heavier ones.

**Question 2.** Why does Kruskal discard an edge if both endpoints already belong to the same DSU set?

**Answer:** The two endpoints already have a path in the current forest; adding the edge would create a cycle.

**Question 3.** When a connected graph has \(V\) vertices, how many edges does a spanning tree have?

**Answer:** \(V-1\) edges.

**Question 4.** What is the cost of sorting \(m\) edges using an efficient comparison sort?

**Answer:** \(O(m\log m)\).

**Question 5.** Why does the total DSU cost in Kruskal take the form \(O((V+m)\alpha(V))\)?

**Answer:** There are \(O(V)\) initialization operations and at most \(O(m)\) unions, each performing a constant number of FIND calls; union by rank/size combined with path compression has an amortized cost of \(O(\alpha(V))\) per operation.

**Question 6.** What is the general total running time of Kruskal with comparison sorting and optimized DSU?

**Answer:** \(O(V+m\log m+(V+m)\alpha(V))\).

**Question 7.** If the graph is disconnected, what does Kruskal return?

**Answer:** A minimum spanning forest consisting of one spanning tree for each connected component.

**Question 8.** Why cannot one conclude that every MST algorithm requires \(O(m\log m)\)?

**Answer:** That bound is the comparison-sorting cost in standard Kruskal implementations. Other MST algorithms may organize work differently or exploit assumptions about weights and data representations.

## Conclusion

Kruskal sorts edges in increasing weight order and selects only edges connecting two different components. DSU checks this condition via set representatives; union by rank or size combined with path compression gives a total operation cost of \(O((V+m)\alpha(V))\). With comparison sorting, the total time is \(O(V+m\log m+(V+m)\alpha(V))\), often simplified to \(O(m\log V)\) for simple, connected graphs. One must distinguish spanning trees from spanning forests, sorting bounds from DSU bounds, and RAM costs from I/O costs. The correctness proof relies on keeping the forest acyclic and the lightest-edge cut property; consequently, every selected edge is safe and the final result is a minimum spanning tree when the graph is connected.
