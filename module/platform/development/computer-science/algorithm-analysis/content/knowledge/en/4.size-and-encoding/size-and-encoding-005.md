# Graphs parameterized by vertex count, edge count, and weight bit-length

When analyzing a graph algorithm, using only a single variable \(n\) to represent input size is usually insufficient. A graph may have very many vertices yet few edges, or have an edge count nearly reaching the maximum. If the graph is weighted, the encoding length of weights also affects the amount of data to read and the cost of operations on weights.

Therefore, we usually describe graph scale using at least three quantities:

- \(V\): number of vertices.
- \(E\): number of edges.
- \(B\): number of bits needed to represent a weight, usually taken as the maximum over the input weights.

The subject **Computer Science Algorithm Analysis** studies the correctness, time, and memory of algorithms in terms of input scale. For graphs, separating \(V\), \(E\), and weight bit-length helps us choose an appropriate model, compare sparse graphs with dense graphs, and avoid underestimating costs when doing arithmetic on large numbers.

This lesson presents how to determine graph size, how graph representations affect cost, how to compute weight encoding length, and how to read complexity expressions with multiple parameters.

## 1. Why does graph size require multiple parameters?

A graph is described by a set of vertices and a set of edges:

\[
G=(V_G,E_G).
\]

In this lesson, for concise notation, we use \(V=|V_G|\) and \(E=|E_G|\) to denote the number of vertices and the number of edges, respectively.

Two graphs with the same number of vertices can still have very different structures. For example, with \(V=1000\):

- A graph with around \(1000\) edges is a sparse graph.
- A graph with hundreds of thousands of edges can be a dense graph.
- A graph with small weights from \(0\) to \(10\) may be handled differently from a graph with integer weights having hundreds of digits.

Hence, an expression like \(O(V^2)\) or \(O(V+E)\) contains more information than an expression that only writes \(O(n)\).

### 1.1. Vertex count and edge count

For a simple undirected graph without self-loops, each pair of distinct vertices can form at most one edge. Therefore:

\[
0\leq E\leq \frac{V(V-1)}{2}.
\]

For a simple directed graph without self-loops:

\[
0\leq E\leq V(V-1).
\]

If self-loops or parallel edges are allowed, these bounds change and the problem's convention must be stated clearly.

A graph is called:

- **Sparse** if the number of edges grows nearly linearly with the number of vertices, such as \(E=O(V)\).
- **Dense** if the number of edges grows nearly quadratically, such as \(E=\Theta(V^2)\).

This is a relative description. A graph with \(E=O(V)\) may still have many isolated vertices; what matters is the growth relationship between \(E\) and \(V\).

### 1.2. Weighted graphs

In a weighted graph, each edge \(e\) has an associated value \(w(e)\), such as distance, cost, time, or capacity.

We need to know:

- Can weights be negative?
- Are weights integers, real numbers, or rational numbers?
- Is there an upper or lower bound on the absolute value of weights?
- How many bits are used to encode a weight?
- Does the algorithm perform addition, subtraction, comparison, or multiplication on weights?

These conditions affect algorithm correctness and computational cost. For instance, Dijkstra requires non-negative edge weights; Bellman–Ford can handle negative edges but must detect negative cycles reachable from the source.

## 2. Graph representations and storage cost

The same graph can be stored using an adjacency matrix, an adjacency list, or an edge list. The representation determines the required memory and the cost of traversing edges.

### 2.1. Adjacency matrix

With \(V\) vertices, an adjacency matrix has \(V\times V\) cells. The cell at row \(u\), column \(v\) indicates whether there is an edge from \(u\) to \(v\). For a weighted graph, the cell can store the weight instead of a boolean value.

~~~text
Ví dụ đồ thị vô hướng:

      1 ----- 2
      |       |
      |       |
      3 ----- 4

Ma trận kề:

      1  2  3  4
   1  0  1  1  0
   2  1  0  0  1
   3  1  0  0  1
   4  0  1  1  0
~~~

An adjacency matrix has the following characteristics:

- Memory \(O(V^2)\), regardless of whether the graph has few or many edges.
- Check whether an edge exists between two specific vertices in \(O(1)\).
- List all neighbors of a vertex in \(O(V)\).
- Traversing the entire graph by scanning the matrix usually takes \(O(V^2)\).

If integer weights of at most \(B\) bits are stored in each cell, the matrix may require up to \(O(V^2B)\) bits, excluding indicators for missing edges. The \(O(V^2)\) bound above counts cells or storage words when each cell has a fixed size.

A matrix is suitable when the graph is dense or when the algorithm frequently queries directly whether two vertices are connected.

### 2.2. Adjacency list

An adjacency list stores the neighbors of each vertex. For an undirected graph, each edge usually appears in the lists of both endpoints. For a directed graph, an edge \(u\to v\) usually appears only in the outgoing list of \(u\).

~~~text
1: 2, 3
2: 1, 4
3: 1, 4
4: 2, 3
~~~

An adjacency list has the following characteristics:

- Memory \(O(V+E)\) with standard storage.
- Traversing neighbors of vertex \(u\) takes \(O(\deg(u))\).
- Traversing all edges by iterating through the adjacency lists takes \(O(V+E)\).
- Checking whether a specific edge exists may require searching in a vertex's list, so it is not \(O(1)\) by default.

For an undirected graph, the sum of vertex degrees equals \(2E\):

\[
\sum_{v\in V_G}\deg(v)=2E.
\]

For a directed graph, the sum of out-degrees equals \(E\), and the sum of in-degrees also equals \(E\). This is why traversing all adjacency lists takes time linear in \(V+E\).

### 2.3. Edge list

An edge list stores each edge as an endpoint pair \((u,v)\), or a triple \((u,v,w)\) if weighted.

~~~text
u  v  weight
1  2   12
1  3    7
2  4    5
3  4    9
~~~

An edge list usually requires \(O(V+E)\) memory if information about the vertex count and the edges is stored. It is convenient for algorithms that need to scan or sort edges, such as Kruskal. However, to quickly obtain all neighbors of a vertex, one may have to scan the edge list or build an additional index structure.

### 2.4. Comparing representations

| Representation | Typical memory | Check edge \(u\to v\) | Traverse neighbors of \(u\) | Suitable for |
|---|---:|---:|---:|---|
| Adjacency matrix | \(O(V^2)\) | \(O(1)\) | \(O(V)\) | Dense graphs, frequent edge checks |
| Adjacency list | \(O(V+E)\) | Up to \(O(\deg(u))\) if searching sequentially | \(O(\deg(u))\) | Sparse graphs, BFS, DFS |
| Edge list | \(O(V+E)\) | \(O(E)\) if scanning sequentially | Can be \(O(E)\) if unindexed | Sorting or processing edge by edge |

The levels above are typical for basic storage structures. Hash tables or index structures can be combined to improve an operation, but then the memory and maintenance cost of the additional structure must be counted.

## 3. Reading the expressions \(O(V+E)\) and \(O(V^2)\)

Consider BFS or DFS on a graph stored using an adjacency list. The algorithm marks each visited vertex and traverses outgoing edges from that vertex. Each vertex is pushed onto the queue or stack at most a constant number of times; each edge in the adjacency list is examined a constant number of times.

Therefore, the running time is:

\[
O(V+E).
\]

Auxiliary memory can be \(O(V)\) for the visited array and queue/stack, excluding the memory storing the graph. Including the adjacency list representation, total memory is \(O(V+E)\).

If an adjacency matrix is used, to find the neighbors of a vertex, the algorithm must scan an entire row of \(V\) cells. Scanning for all \(V\) vertices leads to:

\[
O(V^2)
\]

time, even when the graph is very sparse.

### Example with sparse and dense graphs

Suppose \(V=10\,000\).

- If \(E\) is approximately \(20\,000\), then \(V+E\) is of the same order as \(V\). An adjacency list lets BFS/DFS process the graph in roughly linear time in graph size.
- If \(E\) is approximately \(V^2/4\), then \(V+E=\Theta(V^2)\). The growth-order advantage of the adjacency list over the matrix is no longer prominent, and a matrix may be convenient for direct edge access.

One should not replace \(E\) with \(V^2\) in every problem. Keep the expression in terms of both parameters until the problem specifies whether the graph is sparse, dense, or has a specific relationship between \(V\) and \(E\).

## 4. Encoding length of weights

The edge count tells us how many weights there are, but does not tell us how many bits each weight occupies. Two graphs with the same \(V\) and \(E\) can still have very different input file sizes if weights have different encoding lengths.

### 4.1. Number of bits of an integer weight

For an integer weight \(w\), the binary representation length depends on its absolute value. An approximate description is:

\[
b(w)=\Theta\bigl(1+\log_2(|w|+1)\bigr),
\]

where the constant part covers signs and encoding conventions.

If all weights have absolute value at most \(W\), we can set:

\[
B=\Theta\bigl(1+\log_2(W+1)\bigr).
\]

Then each weight requires \(O(B)\) bits under a common binary representation.

Examples:

- Weights in the range \(0\) to \(255\) need at most 8 bits to represent the unsigned value part.
- Weights with absolute value around \(10^{12}\) need about 40 bits for the magnitude part.
- Weights with absolute value around \(2^{100}\) need about 101 bits for the magnitude part.

The key point is that numeric values can be very large even though the number of bits representing them grows only logarithmically in those values.

### 4.2. Input size of a weighted edge list

Suppose vertices are numbered from \(1\) to \(V\), and edges are stored using two vertex IDs and an integer weight. Each vertex ID needs \(O(\log V)\) bits. If edge \(e\)'s weight needs \(b_e\) bits, the total bit count of the edge list has the form:

\[
L=O\left(\log V+\log E+
E\log V+\sum_{e\in E_G} b_e\right).
\]

The \(\log V\) and \(\log E\) terms represent graph size metadata; each edge needs two endpoints encoded, while the weight has its own length. Delimiters and formatting information may add auxiliary overhead of the same order as the number of stored fields.

If all weights require at most \(B\) bits, we have a simple bound:

\[
L=O\bigl(\log V+\log E+E(\log V+B)\bigr).
\]

If vertex labels are arbitrary strings rather than integers from \(1\) to \(V\), the total encoding length of the labels must be added. One cannot assume every label takes only \(O(\log V)\) bits if the input format does not guarantee it.

### 4.3. Weight length differs from weight value

Suppose an algorithm runs in \(O(EW)\) time, where \(W\) is the maximum weight value. If weights are binary encoded using \(B\) bits, \(W\) can be around \(2^B\). Then polynomial time in \(W\) can be exponential time in \(B\).

This is the origin of the concept of **pseudo-polynomial time**: an algorithm polynomial in the numeric value of a parameter, but not necessarily polynomial in the encoding length of that parameter.

Therefore, when reading a complexity expression containing \(W\), ask whether \(W\) is the numeric value or \(B\) is the number of bits used to represent it.

## 5. Unit-cost model and bit model

An algorithm on a weighted graph often performs comparisons, additions, or distance updates. The cost of these operations depends on how we model arithmetic.

### 5.1. Unit-cost model

In the unit-cost model, each addition, comparison, or basic operation on a number is considered to have \(O(1)\) cost, provided the value lies within a numeric type that the model allows processing in a single machine unit.

This model is convenient when:

- Weights lie within a fixed-width machine integer range.
- We want to compare algorithm structure and operation counts.
- The cost of processing each number does not vary significantly with representation size.

In the RAM or word-RAM model, a machine word has width \(w\) bits. If the numbers to be processed fit in a constant number of machine words and word operations are treated as constant, we can use this model. Assumptions about \(w\) must be stated if data sizes grow with the input.

### 5.2. Bit model

In the bit model, cost is counted by the number of operations on individual bits. Adding two \(b\)-bit integers via standard algorithms requires \(O(b)\) bit operations; comparing two numbers is also bounded by \(O(b)\). Integer multiplication has a cost depending on the multiplication algorithm used.

If weights have at most \(B\) bits, a simple path in the graph has at most \(V-1\) edges. The total weight of the path may need approximately:

\[
O(B+\log V)
\]

bits to represent, because adding at most \(V-1\) numbers of magnitude at most around \(2^B\) increases the bit count by at most about \(\log V\).

Therefore, an addition or distance comparison in a shortest-path algorithm may take \(O(B+\log V)\) bit operations under standard integer arithmetic.

### 5.3. Example of the same algorithm under two models

Suppose an algorithm performs \(K\) additions and comparisons on numbers with at most \(D\) bits.

- Under the unit-cost model, the arithmetic part is counted as \(O(K)\).
- Under the bit model, if each arithmetic operation takes \(O(D)\) bit operations, the arithmetic cost part is \(O(KD)\).

The two expressions do not contradict each other. They answer two different questions about resources. When weights have fixed width, \(D\) is constant and the two analyses usually give the same order in \(V,E\). When weight length grows with the input, the factor \(D\) is no longer constant and must be kept in the expression.

## 6. Examples of analyzing algorithms on weighted graphs

### 6.1. BFS and DFS on unweighted graphs

BFS and DFS do not need to sum edge weights. With an adjacency list, they take:

\[
O(V+E)
\]

time and \(O(V)\) auxiliary memory, excluding the graph representation. Switching to an adjacency matrix, traversal time is typically \(O(V^2)\).

In this case, weight length is not a parameter because the algorithm does not use weights. If the input has a weight field that the algorithm ignores, reading the file still has to read the bits needed for parsing, but arithmetic on weights does not participate in graph processing.

### 6.2. Dijkstra with non-negative weights

Dijkstra finds single-source shortest paths in a graph with non-negative weights. With an adjacency list and a priority queue using a binary heap, a commonly used bound for operation count is:

\[
O((V+E)\log V).
\]

This is a bound under the unit-cost model: distance additions and comparisons are treated as constant.

If integer weights have at most \(B\) bits, the best finite distances can be represented in \(O(B+\log V)\) bits when chosen paths are simple paths. When also counting bit costs for additions and priority queue key comparisons, a coarse bound can be used:

\[
O\bigl((V+E)\log V\,(B+\log V)\bigr)
\]

for the arithmetic processing and distance comparisons under the simple bit model. The actual bound depends on the heap implementation, how big numbers are stored, and key update costs.

If weights are fixed-width floating-point numbers, the word-RAM model usually treats operations as constant, though rounding errors can affect numerical correctness. If weights are exact fractions, numerator and denominator lengths can grow during computation; one must analyze intermediate number sizes instead of only counting additions.

### 6.3. Bellman–Ford and negative edges

Bellman–Ford handles negative edges and can detect negative cycles reachable from the source. The algorithm performs at most \(V-1\) passes over the edges, followed optionally by one extra pass to check for negative cycles.

With an edge list, the number of relaxations is \(O(VE)\). Under the unit-cost model, the time is:

\[
O(VE).
\]

If integer weights have at most \(B\) bits and we count addition and comparison costs in the bit model, the length of distances across relaxation passes must be included in the cost. With numbers of length \(O(B+\log V)\) in the standard input model, a simple bound for the arithmetic part is:

\[
O\bigl(VE(B+\log V)\bigr).
\]

Note that if there is a reachable negative cycle, the shortest-path problem has no finite value for the affected vertices. The algorithm must detect that situation instead of continuing to treat all distance labels as final results.

### 6.4. Reading complexity tables properly

| Algorithm | Commonly used representation | Typical operation bound | Parameters to watch |
|---|---|---:|---|
| BFS / DFS | Adjacency list | \(O(V+E)\) | \(V,E\) |
| BFS / DFS | Adjacency matrix | \(O(V^2)\) | \(V\), even when \(E\) is small |
| Dijkstra with binary heap | Adjacency list | \(O((V+E)\log V)\) | \(V,E\), and number length if counting bits |
| Bellman–Ford | Edge list | \(O(VE)\) | \(V,E\), and number length if counting bits |
| Kruskal | Edge list and union-find structure | \(O(E\log E)\) | \(E\), weight comparison cost |

The bounds in the table are operation counts under common models, and do not automatically include file-reading cost, memory allocation, or weight bit counts. For Kruskal, if weights are \(B\) bits long, comparisons when sorting edges also have a cost depending on \(B\) in the bit model.

## 7. How to choose a representation by graph scale

There is no single optimal representation for all graphs. Examine the vertex count, edge count, and the operations the algorithm needs to perform.

### When the graph is sparse

If \(E=O(V)\), an adjacency list usually saves more memory than an adjacency matrix:

\[
O(V+E)=O(V)
\quad\text{compared to}\quad
O(V^2).
\]

BFS, DFS, Dijkstra with a heap, and many graph traversal algorithms commonly use adjacency lists.

### When the graph is dense

If \(E=\Theta(V^2)\), an adjacency matrix also requires \(O(V^2)\) memory, the same order as the number of edges. When frequent edge checks are needed, the \(O(1)\) access of a matrix can be useful.

### When the algorithm processes edges in weight order

If all edges need to be sorted by weight, an edge list is a convenient representation. Kruskal is an example: sort edges by weight and add edges one by one if they do not form a cycle.

### When weights are long or have a special value range

If weights are small integers in a bounded range, structures such as counting arrays or weight-bucketed queues can be used. If weights are very large or have arbitrary length, the bit cost of comparisons and arithmetic must be accounted for.

A practical decision is usually based on all three factors:

1. Graph density, expressed via the relationship between \(V\) and \(E\).
2. Main operation type, such as traversing neighbors, checking edges, or sorting edges.
3. Encoding length and numeric type of weights.

## 8. Common mistakes when analyzing graph size

**Using only \(V\) as the input size.** Two graphs with the same number of vertices but different numbers of edges can generate very different amounts of work. Keep both \(V\) and \(E\) when the algorithm traverses or processes edges.

**Confusing simple graphs with multigraphs.** The bound \(E\leq V(V-1)/2\) holds only for simple undirected graphs without self-loops. If parallel edges or self-loops exist, different assumptions must be used.

**Forgetting isolated vertices.** Even if a vertex has no edges, the algorithm may still have to initialize state and inspect that vertex. Therefore, traversal time usually has an \(O(V)\) component, not just \(O(E)\).

**Using an adjacency list yet writing \(O(V^2)\) out of habit.** With an adjacency list, BFS/DFS can run in \(O(V+E)\). One must analyze according to the actual representation.

**Treating weights as constant without stating assumptions.** If weights have arbitrary length, addition and comparison are not necessarily \(O(1)\). State clearly whether the unit-cost model or bit model is used.

**Using weight value instead of encoding length.** An algorithm running in \(O(W)\) in terms of value \(W\) may not be polynomial in the number of bits \(\log W\). Distinguish numeric magnitude from input bit count.

**Forgetting that weights can affect correctness.** Dijkstra requires non-negative weights; algorithms handling negative edges must use an appropriate method and account for negative cycles.

**Comparing complexities while ignoring outputs and assumptions.** A bound is meaningful only within the specified problem, arithmetic model, representation, and input conditions.

## 9. Procedure for analyzing a graph problem

When facing a graph problem, use the following sequence so no important parameter is missed:

1. **Identify the graph type:** directed or undirected, simple or multigraph, with or without self-loops.
2. **Count the size:** determine \(V\), \(E\), whether the graph is sparse or dense, and constraints between the two quantities.
3. **Identify weights:** data type, sign, value range, and number of bits needed for encoding.
4. **Choose a representation:** adjacency matrix, adjacency list, or edge list based on primary operations.
5. **Identify the resource:** time, memory, number of comparisons, number of arithmetic operations, or I/O.
6. **Choose the arithmetic model:** unit-cost, word-RAM, or bit model.
7. **Formulate bounds:** write expressions in terms of \(V,E,B\) when needed, and only then substitute specific input relationships.
8. **Check edge cases:** empty graph, single vertex, many isolated vertices, no edges, parallel edges, or negative cycles if the problem allows them.

For example, if the input is a sparse graph with non-negative integer weights of at most \(B\) bits and single-source shortest paths are needed, we can choose an adjacency list and Dijkstra with a binary heap. When reporting, state the operation bound \(O((V+E)\log V)\) and clarify this is the unit-cost model; if a bit-level evaluation is needed, add the arithmetic cost according to distance bit-length.

## 10. Self-check exercises

### Exercise 1 — Sparse and dense graphs

A simple undirected graph has \(V=5000\) vertices. State the maximum bound on \(E\). If the graph has \(E=2V\), which representation should be considered for BFS and why?

**Hint:** For a simple undirected graph without self-loops, \(E\leq V(V-1)/2\). An adjacency list usually saves memory for sparse graphs and allows traversal in \(O(V+E)\).

### Exercise 2 — BFS analysis

Why does BFS on an adjacency list take \(O(V+E)\) time, whereas BFS on an adjacency matrix usually takes \(O(V^2)\) time?

**Hint:** An adjacency list only traverses existing edges; an adjacency matrix must scan \(V\) cells for each vertex.

### Exercise 3 — Weight bit-length

Non-negative integer weights have maximum value \(W=2^{80}-1\). Approximately how many bits are needed to store one weight? If a path has at most \(V-1\) edges, why can the bit count of the total weight exceed the bit count of a single edge?

**Hint:** A weight needs 80 bits for its value part. Summing multiple numbers can require about \(\log_2 V\) additional bits.

### Exercise 4 — Operation models

An algorithm performs \(O(VE)\) additions and comparisons on numbers of at most \(D\) bits. Write the cost bound under the unit-cost model and the bit model if each arithmetic operation takes \(O(D)\) bit operations.

**Hint:** The two bounds are \(O(VE)\) and \(O(VED)\), respectively.

### Exercise 5 — Weights and Dijkstra

Why does Dijkstra not apply directly to graphs with negative edges? If weights are non-negative integers of at most \(B\) bits, what factor must be added when converting from an operation bound to a bit bound?

**Hint:** Negative edges break the argument that a vertex finalized with the smallest distance cannot be improved further. The bit bound must account for the length of distance values and the cost of adding and comparing them.

### Exercise 6 — Pseudo-polynomial complexity

An algorithm runs in \(O(EW)\) time, where \(W\) is the largest numeric weight value. Why can we not conclude from that expression alone that the algorithm runs in polynomial time in the input encoding size?

**Hint:** If \(W\) is stored in binary, the number of bits is only around \(\log W\). The value \(W\) can grow exponentially in the number of bits.

## 11. Lesson completion criteria

You have mastered how to analyze graph scale by vertex count, edge count, and weight bit-length when you can:

- Clearly identify \(V\), \(E\), graph type, and bounds between them.
- Distinguish sparse graphs from dense graphs and explain the effect on representations.
- Compare memory and operation costs of adjacency matrices, adjacency lists, and edge lists.
- Explain why BFS/DFS has an \(O(V+E)\) bound on adjacency lists.
- Estimate the number of bits needed to encode weights and the entire edge list.
- Distinguish numeric weight values from binary representation lengths.
- Distinguish the unit-cost model from the bit model.
- Read weighted graph algorithm bounds and state assumptions on signs, weight lengths, and data structures.
- Recognize when additional I/O, memory, or large-number arithmetic costs must be counted.

When analyzing graphs, keep vertex count, edge count, and weight encoding length separate until there are enough assumptions to simplify. This ensures that complexity expressions accurately reflect data structures and computation models, while avoiding confusing an algorithm polynomial in numeric values with one polynomial in input encoding size.
