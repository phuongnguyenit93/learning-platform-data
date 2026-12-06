# Sparse graphs, dense graphs, and replacing E with V^2

In the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module, we analyze the correctness, time, and memory of algorithms using asymptotic notation, loops, recurrence relations, amortized analysis, and probability. The content also covers lower bounds, complexity, parallel algorithms, I/O costs, and empirical measurement to evaluate solutions by input scale.

This lesson belongs to the **Graphs and Representations** chapter. When analyzing graph algorithms, we often see time bounds of the form \(O(V+E)\), \(O(E\log V)\), or \(O(V^2)\). Here V is the number of vertices and E is the number of edges. Because a simple graph has at most a quadratic number of edges in terms of V, we sometimes replace E with \(V^2\) to obtain a bound that depends only on V.

This substitution is valid in some models, but it can lose important information. For sparse graphs, E is much smaller than V²; writing \(O(V^2)\) may be a correct upper bound, yet a loose one. For dense graphs, E can be of the same order as V², in which case replacing E with V² usually reflects the true order of growth. For multigraphs with unbounded parallel edges, E can even be larger than V², so the simple-graph limit must not be used.

The goal of this lesson is to recognize graph density, determine valid limits on E, and know when replacing E with V² preserves the asymptotic order or makes the bound too loose.

## 1. Two independent parameters: number of vertices and number of edges

A graph is represented by:

\[
G=(V,E)
\]

In complexity analysis, we commonly use:

- \(n=|V|\): number of vertices.
- \(m=|E|\): number of edges.

We will use n and m in formulas to avoid confusing the vertex set V with the number of vertices. When presenting under familiar conventions, n can be rewritten as V and m as E.

The two parameters n and m describe different aspects:

- n indicates the number of vertex objects that an algorithm may have to initialize, visit, or store.
- m indicates the number of links that an algorithm may have to read, traverse, sort, or update.

It is impossible to deduce m accurately from n alone without knowing the type of graph. With the same n vertices, a graph can have no edges, be a tree with only n−1 edges, or have nearly n² edges.

### 1.1. Edge bound of an undirected simple graph

An undirected simple graph has no self-loops and no parallel edges. Each edge connects a pair of distinct vertices, and the order of the two endpoints does not matter.

The number of distinct vertex pairs is:

\[
\binom n2=\frac{n(n-1)}2
\]

Therefore:

\[
0\leq m\leq\frac{n(n-1)}2
\]

It follows that:

\[
m=O(n^2)
\]

This is the basis for replacing m with \(O(n^2)\) in an upper bound of an algorithm on an undirected simple graph.

### 1.2. Edge bound of a directed simple graph

For a directed simple graph without self-loops, each ordered pair \((u,v)\), with u distinct from v, can be an edge. There are n choices for u and n−1 choices for v:

\[
m\leq n(n-1)
\]

Thus m is still O(n²), differing only in the maximum constant factor compared to an undirected graph.

If self-loops are allowed, there can be up to n additional edges from a vertex to itself. The asymptotic order remains O(n²).

### 1.3. When the bound m = O(n²) no longer holds

In a multigraph, multiple parallel edges can connect the same pair of vertices. If the number of parallel edges is unbounded, m has no O(n²) bound based on n alone.

For example, a graph with two vertices but one million parallel edges between them has n = 2 and m = 1,000,000. Therefore, before replacing m with n², one must verify the simple-graph assumption or a bound on the number of parallel edges.

A weighted graph can still be a simple graph or a multigraph. Weights do not change the bound on the number of vertex pairs; what determines it is whether parallel edges or self-loops are allowed.

## 2. Graph density

Density measures the ratio between the number of existing edges and the maximum possible number of edges in a graph model.

For an undirected simple graph without self-loops, the density is:

\[
\rho=\frac{m}{\binom n2}
=\frac{2m}{n(n-1)}
\]

For a directed simple graph without self-loops:

\[
\rho=\frac{m}{n(n-1)}
\]

For sufficiently large n, \(\rho\) lies between 0 and 1. A density near 0 indicates a sparse graph; a density near 1 indicates a dense graph.

### 2.1. Sparse and dense are scale-based concepts

There is no single numerical threshold used by all sources to separate sparse graphs and dense graphs. The classification is usually based on the growth rate of m relative to n².

Some common models:

- Sparse graph: \(m=O(n)\), or more broadly \(m=o(n^2)\).
- Dense graph: \(m=\Theta(n^2)\).
- Intermediate-density graph: for example \(m=\Theta(n^{3/2})\) or \(m=\Theta(n\log n)\).

Some sources use the word “sparse” for any graph family with m much smaller than n², while others reserve it for linear or near-linear m. In analysis, one should state the formula of m in terms of n instead of only labeling a graph as sparse or dense.

### 2.2. Examples of sparse graph families

**Path:** has n vertices and n−1 edges. Each internal vertex has degree 2, and the two endpoints have degree 1.

\[
m=n-1=\Theta(n)
\]

**Tree:** a connected undirected tree with n vertices always has n−1 edges.

\[
m=n-1
\]

**Bounded-degree graph:** if every vertex has degree at most a constant d, the total degree does not exceed dn. By the handshaking lemma:

\[
2m=\sum_v\deg(v)\leq dn
\]

so \(m=O(n)\).

**Simple planar graph:** for sufficiently large n, the number of edges does not exceed \(3n-6\). Therefore m = O(n). This is an important example of a special structure producing a linear bound on the number of edges.

### 2.3. Examples of dense graph families

**Undirected complete graph:** every pair of distinct vertices is connected:

\[
m=\frac{n(n-1)}2=\Theta(n^2)
\]

**Complete bipartite graph:** partition the vertices into two groups of sizes a and b, and connect every vertex in the first group to every vertex in the second group. When a and b are near n/2:

\[
m=ab=\Theta(n^2)
\]

**Complete directed graph without self-loops:** each pair of vertices has edges in both directions:

\[
m=n(n-1)=\Theta(n^2)
\]

These examples show that a dense graph can contain a number of edges of the same order as the number of vertex pairs.

## 3. When can E be replaced with V²?

Suppose an algorithm on a simple graph has time bound:

\[
T(n,m)=O(n+m)
\]

Since \(m=O(n^2)\), we deduce:

\[
T(n,m)=O(n+n^2)=O(n^2)
\]

This is a valid substitution to obtain an upper bound in terms of n alone.

However, three statements must be distinguished:

1. \(O(n+m)\) is the general bound in terms of both the number of vertices and the number of edges.
2. \(O(n^2)\) is an upper bound derived for any simple graph.
3. \(\Theta(n^2)\) holds only if there is an additional condition or proof that the runtime is actually of order n² on the input family under consideration.

One must not change an O bound into a Θ bound merely because m was replaced with n².

### 3.1. For sparse graphs, the substitution can be very loose

If \(m=O(n)\), then:

\[
O(n+m)=O(n)
\]

Rewriting it as O(n²) is still true, but it does not describe the growth rate well. An O(n²) bound can lead readers to think the algorithm takes quadratic time even though it actually takes only linear time on that graph family.

For example, BFS on a tree with n vertices and n−1 edges:

\[
T(n,m)=O(n+m)=O(2n)=O(n)
\]

If we only write O(n²), we throw away the structural advantage of the tree.

### 3.2. For dense graphs, both ways of writing can have the same order

If:

\[
m=\Theta(n^2)
\]

then:

\[
n+m=\Theta(n^2)
\]

For an algorithm that actually visits all vertices and edges a constant number of times, the O(n+m) time is typically Θ(n²) on dense graph families.

Here, replacing m with n² helps express the bound in terms of a single parameter without losing the order of growth.

### 3.3. Do not replace E with V² mechanically in every expression

Consider:

\[
T(n,m)=O(m\log n)
\]

Using m = O(n²), we obtain:

\[
T(n,m)=O(n^2\log n)
\]

The substitution is valid for simple graphs. But if the graph family has m = O(n), a better bound is O(n log n).

Similarly, if an algorithm uses O(m) memory to store edges, we can deduce O(n²) memory on simple graphs, but this conclusion does not reveal the actual memory usage on sparse graphs.

If an expression contains m in a denominator, in a constraint, or in a non-monotonic function, do not replace m with n² without checking whether the transformation preserves the bound. The safe rule is to use the inequality m ≤ n(n−1)/2 or m ≤ n(n−1), and then transform the expression explicitly.

## 4. Comparing the same algorithm on sparse and dense graphs

Consider BFS or DFS traversing the entire graph using an adjacency list. Each vertex is processed a constant number of times; each edge is examined a constant number of times. Time bound:

\[
T(n,m)=O(n+m)
\]

### 4.1. Sparse graph case

If m = O(n):

\[
T(n,m)=O(n)
\]

The number of edges does not raise the order beyond the number of vertices. Adjacency-list memory is also O(n).

### 4.2. Dense graph case

If m = Θ(n²):

\[
T(n,m)=O(n^2)
\]

The algorithm must process a quadratic number of edges. Adjacency-list memory is also Θ(n²), because there are Θ(n²) edge entries.

### 4.3. Comparison table

| Graph family | Number of edges m | BFS/DFS with adjacency list | Adjacency-list memory |
|---|---:|---:|---:|
| Tree or path | \(\Theta(n)\) | \(\Theta(n)\) | \(\Theta(n)\) |
| Bounded degree | \(O(n)\) | \(O(n)\) | \(O(n)\) |
| Intermediate | \(\Theta(n^{3/2})\) | \(O(n^{3/2})\) | \(\Theta(n^{3/2})\) |
| Dense | \(\Theta(n^2)\) | \(\Theta(n^2)\) | \(\Theta(n^2)\) |
| Complete | \(\Theta(n^2)\) | \(\Theta(n^2)\) | \(\Theta(n^2)\) |

The table assumes traversing the entire graph and storing each edge a constant number of times in the adjacency list. If searching from a single source and only a small component is reachable, the expansion time depends on the number of vertices and edges in the reachable part, plus global initialization cost if any.

### 4.4. An upper bound does not say every graph achieves the bound

O(n²) for BFS on a simple graph is true because m does not exceed O(n²). Yet on a tree, the algorithm does not suddenly have to perform n² operations. An upper bound only states that time does not exceed a constant times n²; it does not assert that every input requires that amount of work.

To describe a graph family, substitute the actual relation of m for that family. To describe the worst case across all n-vertex simple graphs, consider the case that can have Θ(n²) edges.

## 5. From adjacency list to adjacency matrix: how does E disappear from the formula?

An adjacency list stores existing edges, so its memory is:

\[
O(n+m)
\]

An adjacency matrix allocates one cell for every pair of vertices, so its memory is:

\[
\Theta(n^2)
\]

With an adjacency list, scanning the neighbors of u takes Θ(deg(u)). Summing over all vertices:

\[
\sum_{u\in V}\deg(u)=
\begin{cases}
2m,&\text{undirected graph}\\
m,&\text{sum of out-degrees of a directed graph}
\end{cases}
\]

Therefore, traversing the entire adjacency list takes O(n+m).

With an adjacency matrix, to list the neighbors of u, we scan n cells in row u. If we traverse every vertex, the total number of cells checked is n²:

\[
T_{\mathrm{matrix}}(n)=\Theta(n^2)
\]

Here E does not appear in the bound because the number of cells to scan does not depend on the number of existing edges. Even on a graph with no edges, standard matrix traversal still checks n² cells if every row is scanned.

### 5.1. Sparse graphs

With m = O(n), an adjacency list allows traversing the entire graph in O(n), whereas a matrix still requires Θ(n²) scanning time and Θ(n²) memory.

This is the case where replacing E with V² loses the most important benefit of a sparse representation.

### 5.2. Dense graphs

With m = Θ(n²), both an adjacency list and a matrix have quadratic time bounds when traversing the entire graph. A matrix has the advantage of direct O(1) edge lookup u → v, while an adjacency list needs to search in u's list unless an auxiliary index is maintained.

Therefore, on dense graphs, the two representations can have the same asymptotic order while still differing in constants, memory locality, and operation costs.

### 5.3. Bit matrix

If we only need to represent edge presence/absence, the matrix can be compressed using a bitset. Then the number of bits is n², equivalent to O(n²) bits or O(n²/w) machine words with word size w.

A bitset can scan multiple vertex pairs in a single machine-word operation, but the number of bits stored still grows quadratically. It does not turn a dense matrix into a sparse edge list.

## 6. Example: Kruskal and edge-dependent cost

Kruskal finds a minimum spanning tree by sorting edges by weight, then examining edges in increasing order and adding an edge if it does not form a cycle.

A common bound is:

\[
T(n,m)=O(m\log m + m\alpha(n))
\]

where \(\alpha(n)\) is the inverse Ackermann function appearing in the analysis of the disjoint-set union structure with path compression and union by rank/size. The sorting term usually dominates, so one can write:

\[
T(n,m)=O(m\log m)
\]

for sufficiently large m and standard implementation assumptions.

### 6.1. Sparse graphs

If m = O(n), then:

\[
O(m\log m)=O(n\log n)
\]

If the graph is a tree, m = n−1. Kruskal still has to sort the edges if the input is not already sorted, so the time is O(n log n) under the general sorting bound. With certain special structures or already ordered edges, the cost may differ.

### 6.2. Dense graphs

If m = Θ(n²), then \(\log m=\Theta(\log n)\). Thus:

\[
O(m\log m)=O(n^2\log n)
\]

Replacing m with n² is appropriate for dense graph families. However, on sparse graphs, writing O(n² log n) hides the difference between n edges and n² edges.

### 6.3. Do not forget the edge-list construction step

If the input is stored as an adjacency matrix, building the edge list for Kruskal requires scanning n² cells. Then the total time also includes O(n²) to extract the edges.

If the input is already an edge list, this step is unnecessary. Analysis must include the representation conversion cost if the program actually performs it.

## 7. Example: Dijkstra and choosing data structures by density

Dijkstra finds shortest paths from a single source in a graph with non-negative weights. The time bound depends on how the graph is stored and the data structure used to select the vertex with the smallest distance.

### 7.1. Adjacency list and binary heap

A common implementation has bound:

\[
O((n+m)\log n)
\]

or is written O(m log n) when the graph is connected and m is sufficiently large relative to n. For sparse graphs with m = O(n), the bound is O(n log n).

For dense graphs with m = Θ(n²), this bound becomes O(n² log n). This is the bound for using a heap and edge/adjacency list, not the best possible bound across all representations.

### 7.2. Adjacency matrix and selecting vertices by scanning

If we store an adjacency matrix and on each step scan all unfixed vertices to find the vertex with the smallest distance, we can achieve:

\[
O(n^2)
\]

This approach can be competitive on dense graphs because scanning n² cells is of the same order as the number of edges. On sparse graphs, it wastes many checks on cells with no edge.

### 7.3. Cannot substitute E while forgetting the data structure

Two implementations of Dijkstra can share the same mathematical formula yet have different time bounds. One should specify:

- Whether the graph is stored as lists or a matrix.
- Whether the priority queue is a heap, an array, or another structure.
- How many key updates occur.
- Whether the graph is sparse or dense.
- Whether the input must be converted before running.

Writing only “Dijkstra is O(n²)” or “Dijkstra is O(m log n)” without stating the implementation variant can be misleading.

## 8. Bounds in m and bounds in n answer two different questions

When writing complexity, keeping both n and m usually provides better information.

For example:

\[
O(n+m)
\]

shows how cost grows with the number of vertices and the number of edges. From this one can deduce:

- With m = O(n), time is O(n).
- With m = Θ(n log n), time is O(n log n).
- With m = Θ(n²), time is O(n²).

If we write only O(n²), we are left with only a general bound for simple graphs. One cannot read off how the algorithm runs on trees, planar graphs, or bounded-degree graphs.

### 8.1. When should both forms be reported?

Both the bound in n,m and the family-specialized bound should be reported when:

- Inputs have varying densities.
- The algorithm is used on trees, planar graphs, or bounded-degree graphs.
- Comparing an adjacency list against an adjacency matrix.
- Evaluating scalability with respect to edge count.
- Sparse and dense workloads need to be distinguished.

Example of good presentation:

“BFS with an adjacency list runs in O(V+E). For graph families with E=O(V), time is O(V); for dense graphs E=Θ(V²), time is Θ(V²) when traversing the entire graph.”

This wording keeps the general bound while explaining the conditions to reach each order.

### 8.2. Do not treat V and E as two arbitrarily dependent variables

In a simple graph, E is bounded by V². Yet when comparing input families, the relationship between the two parameters can vary. When analyzing in two variables, the expression O(V+E) lets us view them independently within the valid domain; when specializing, replace E with the proven relationship of the graph family.

## 9. Lower bounds and input size

The numbers of vertices and edges also relate to the amount of data that must be read.

If the input is provided as an explicit edge list, reading n vertices and m edges requires at least Ω(n+m) read operations in a model where each entry has fixed size, if the algorithm must ingest the entire input.

For BFS/DFS on an adjacency list, O(n+m) therefore matches the representation size: the algorithm processes each vertex and each edge entry a constant number of times.

If the input is provided as a matrix, merely reading the dense matrix can take Ω(n²) cells, even when the actual number of edges is small. This is an input-format lower bound, not because the nature of the graph forces it to have n² edges.

### 9.1. Encoding size and weights

If edge weights are large integers of B bits, reading, storing, and comparing weights may depend on B. The RAM model usually assumes one machine word holds a value to be processed, but if weights exceed the machine word size, bit-level analysis must account for larger arithmetic and storage costs.

Similarly, an O(V+E) adjacency list counts entries; total bytes also depend on the size of each entry, vertex index type, weights, and metadata.

### 9.2. Input bound is not synonymous with the bound of every query

If an application only asks a query on a small portion of the graph, it might not need to read or traverse the entire structure in a single run. The Ω(V+E) bound only applies when the algorithm must ingest or inspect the entire relevant representation.

Clarify whether the problem requires building the entire graph, traversing a connected component, or answering a local query.

## 10. Sparse graphs in structured families

Some problems guarantee a graph structure that bounds E. When that structure is known, use the specialized bound instead of only using m ≤ O(n²).

### 10.1. Trees

A connected tree has n−1 edges. BFS or DFS on a tree using an adjacency list runs in O(n). There is no need for an O(n²) bound.

### 10.2. Planar graphs

A simple planar graph has m ≤ 3n−6 for n ≥ 3. Many O(n+m) algorithms on planar graphs therefore run in O(n) time.

If an algorithm depends on m log n, the bound becomes O(n log n).

### 10.3. Bounded-degree graphs

If every vertex has degree at most d, where d is a constant:

\[
m=O(n)
\]

Traversing neighbors across the entire graph with an adjacency list takes O(n). This is a model that appears in grid networks, fixed-dimension spatial meshes, and certain local-interaction structures.

### 10.4. Complete bipartite graphs

With two parts of sizes a and b, the maximum number of edges between the two parts is ab. When a and b are balanced, ab reaches order Θ(n²). This is a dense example even though not every pair of vertices has an edge: edges only connect the two parts.

One should not define a dense graph as “having every possible edge” in the sense of a complete graph; having a number of edges of order n² suffices.

## 11. When is O(V²) notation the right choice?

There are situations where O(V²) is a good way to write the bound:

- Algorithms that scan an adjacency matrix.
- Algorithms that loop over all pairs of vertices.
- Worst-case analysis on simple graphs when E can be Θ(V²).
- Input graphs that are guaranteed to be dense.
- Needing an upper bound in V alone for an API that does not expose the E parameter.

However, when an algorithm can take advantage of sparse graphs, keep E in the formula. Writing O(V²) for an O(V+E) algorithm may be correct, but it deprives readers of the ability to assess performance by density.

### 11.1. A safe transformation rule

For simple graphs:

\[
E\leq cV^2
\]

for a suitable constant c. If f(V,E) increases with E on the domain under consideration and an algorithm has bound O(f(V,E)), one can substitute cV² to obtain an upper bound in V.

For example:

\[
O(V+E)\subseteq O(V^2)
\]

\[
O(E\log V)\subseteq O(V^2\log V)
\]

Yet this is an upper-bound relaxation. It does not prove that the runtime actually reaches the new bounds.

### 11.2. When an expression is not monotonic

If a formula has an inverse dependence on E, such as \(V^2/E\), replacing E with V² can make the value smaller and fail to produce a valid upper bound. One must use a lower or upper limit matching the direction of monotonicity.

Similarly, if m appears in a condition such as m ≥ V−1 for a connected graph, preserve that condition during transformation. One cannot simply substitute one symbol and discard the assumptions of the problem.

## 12. Empirical analysis by density

Graph algorithm benchmarks should vary both V and m. If only V increases without controlling m, we cannot tell whether time increased from adding vertices, adding edges, or both.

One can construct dataset groups:

- Trees: m = n−1.
- Bounded-degree graphs: m = Θ(n).
- Sparse random graphs: m grows linearly or as n log n.
- Intermediate-density graphs: m = Θ(n^{3/2}).
- Dense graphs: m = Θ(n²).
- Complete graphs: m near the maximum limit.

Holding n fixed while increasing density lets us observe cost as a function of edge count. Holding density fixed while increasing n lets us observe the growth rate with vertex scale.

### 12.1. Measure both construction and processing

When comparing an adjacency list and a matrix, measure separately:

1. Time to construct the representation.
2. Memory after construction.
3. Time to traverse neighbors or run the algorithm.
4. Time for random edge lookup.
5. Time for edge insertion/deletion updates.
6. Cost of freeing the structure if significant in the application.

A matrix may need Θ(V²) initialization time to fill default values. If a benchmark only measures BFS after the matrix has been created for free, the result does not reflect total lifecycle cost.

### 12.2. Control degree distribution

Two graphs with the same V and E can still have different degree distributions:

- A graph with nearly uniform degrees.
- A graph with a few very-high-degree hub vertices.
- A graph consisting of many small components.
- A graph with one large component and many isolated vertices.

Degree distribution affects local queries, caching, parallelization, and the number of vertices reachable from a source. When measuring, also record average degree, maximum degree, and number of connected components.

### 12.3. Do not infer complexity from measured runtime alone

Benchmarks are useful for spotting large constants, allocations, cache misses, and practical behavior. However, a finite number of samples does not prove an asymptotic bound. Theoretical analysis and empirical measurement complement each other: theory explains the trend in n,m; experiments check the concrete system.

## 13. Common mistakes

**Replacing E with V² and calling it a tight bound.** The substitution usually yields only an upper bound for simple graphs. To conclude Θ(V²), one needs an input family and an argument providing the matching lower bound.

**Forgetting the simple-graph condition.** Multigraphs with unbounded parallel edges can have E larger than V². State the model before applying edge-count limits.

**Calling any graph with E smaller than V² sparse without quantifying.** State E = O(V), E = O(V log V), or E = o(V²) depending on the context.

**Using O(V²) for BFS on a tree.** That bound is true but overly loose; a tree has E = V−1, so adjacency-list BFS is O(V).

**Assuming a graph is dense just because V is large.** A large vertex count does not by itself imply the edge count. Examine E or the density.

**Ignoring the input representation.** A dense matrix may take Θ(V²) read operations even when the graph has few edges; an explicit edge list has size O(V+E).

**Comparing algorithms while ignoring data structures.** Dijkstra with a heap and adjacency list has a different bound from Dijkstra using a matrix and linear scan.

**Using the maximum m bound for multigraphs.** The limit \(V(V-1)/2\) or \(V(V-1)\) does not count arbitrary parallel edges.

**Confusing the number of edges with the sum of degrees.** Undirected graphs store each edge in two neighbor lists, so the total number of entries is 2E; directed graphs store outgoing edges totaling E entries.

**Forgetting constant factors and units in memory estimates.** O(V²) cells could be one bit, one byte, or an 8-byte integer; the asymptotic order is the same, but actual capacity differs greatly.

**Using a single-density benchmark to conclude for all densities.** Sparse, intermediate, and dense graphs should all be measured if the application may encounter all types.

## 14. Density-based analysis workflow

When encountering a graph algorithm, carry out the following steps:

1. **State the graph model:** simple or multigraph, directed or undirected, with or without self-loops.
2. **Define parameters:** n as the number of vertices, m as the number of edges.
3. **Determine limits on m:** for an undirected simple graph without self-loops, m ≤ n(n−1)/2; for a directed simple graph without self-loops, m ≤ n(n−1).
4. **Identify the input family:** tree, bounded-degree, planar, general sparse, intermediate, or dense.
5. **Write the two-parameter bound:** keep n and m in the initial formula.
6. **Substitute the relation of m in terms of n:** only after having an assumption or proof regarding density.
7. **Check direction of monotonicity:** ensure the substitution produces an upper or lower bound in the right direction.
8. **Distinguish O from Θ:** a general upper bound does not automatically create a tight bound.
9. **Account for the representation:** adjacency list O(n+m), matrix Θ(n²).
10. **Examine the dominant operation:** edge traversal, edge lookup, updates, or scanning all vertex pairs.
11. **Benchmark multiple densities:** control n, m, and degree distribution.
12. **Report assumptions:** clearly state graph type, data structure, and cost model.

### 14.1. Quick decision table

| Facts about the graph | Replace m with | Example O(n+m) bound |
|---|---:|---:|
| Tree | n−1 | O(n) |
| Bounded degree | O(n) | O(n) |
| Simple planar graph | O(n) | O(n) |
| Intermediate density m = Θ(n^{3/2}) | n^{3/2} | O(n^{3/2}) |
| Dense graph m = Θ(n²) | n² | O(n²) |
| Any simple graph, knowing only maximum limit | O(n²) | O(n²) |
| Multigraph with unbounded parallel edges | No bound in n alone | Keep m in the formula |

## 15. Self-check exercises

**Exercise 1.** An undirected simple graph has n vertices and no self-loops. Determine the maximum number of edges.

**Exercise 2.** Why is an n-vertex tree a sparse graph, and why does BFS using an adjacency list run in O(n)?

**Exercise 3.** An algorithm has time O(n+m). If it is only known that the graph is simple, what bound can be deduced in terms of n alone?

**Exercise 4.** If m = Θ(n²), to what bound does the expression O(n+m) simplify?

**Exercise 5.** A graph family has m = Θ(n^{3/2}). Why is writing O(n²) for an O(n+m) algorithm correct yet loose?

**Exercise 6.** Why cannot m = O(n²) be used for a multigraph with an unbounded number of parallel edges?

**Exercise 7.** BFS using an adjacency matrix takes Θ(n²) time when traversing the entire graph even if the graph has no edges. Explain.

**Exercise 8.** An algorithm has time O(m log n). Deduce the bound in terms of n for a dense simple graph with m = Θ(n²).

**Exercise 9.** Why can two graphs with the same n and m still yield different measured runtimes?

**Exercise 10.** When should both n and m be kept in the result instead of reporting only n?

**Exercise 11.** What is the maximum number of edges in a directed simple graph without self-loops?

**Exercise 12.** A benchmark only measures sparse graphs. Why is this not enough to conclude performance on dense graphs?

### Answer hints

1. There is one edge per distinct pair of vertices, so \(m_{\max}=\binom n2=n(n-1)/2\).
2. A tree has exactly n−1 edges. BFS processes n vertices and scans a total of 2(n−1) neighbor entries in the adjacency list, hence O(n).
3. Since m = O(n²), it follows that O(n²). This is the general upper bound for simple graphs.
4. O(n²), because n² dominates n.
5. The actual bound for the graph family is O(n^{3/2}); O(n²) is still an upper bound, but it does not reflect the best growth rate that can be deduced.
6. Arbitrarily many parallel edges can be added between the same pair of vertices, so m is not bounded by the number of vertex pairs.
7. The matrix has n² cells. When expanding each vertex, BFS scans the entire row of n cells to find neighbors; if all vertices are traversed, the total is n² checks.
8. With m = Θ(n²), \(\log m=\Theta(\log n)\), so O(m log n) = O(n² log n).
9. Degree distribution, number of components, cache locality, edge positions, and number of reachable vertices may differ.
10. When the algorithm depends directly on the edge count, when density varies, or when comparing sparse and dense graphs.
11. Each ordered pair u distinct from v can form an edge, so the maximum is n(n−1).
12. Dense graphs have an edge count of order n²; traversal counts, memory, and cache behavior can differ drastically. Dense graphs must be benchmarked separately.

## Conclusion

Sparse graphs and dense graphs differ in the growth rate of the number of edges m relative to the square of the number of vertices n. For simple graphs, m = O(n²), so a bound containing m can be rewritten solely in terms of n. However, replacing m with n² usually produces only a general upper bound; on trees, planar graphs, or bounded-degree graphs, the bound in terms of m can yield a much better linear result.

Keep n and m in the initial formula, identify the graph model and density, and only then substitute m with the appropriate relationship. Verify the simple-graph assumption before using the n² limit, distinguish O bounds from Θ bounds, and account for representation costs. This approach evaluates algorithms accurately across sparse, intermediate, and dense graphs while avoiding information loss when simplifying complexity.
