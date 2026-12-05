# Multi-parameter analysis and regimes where each algorithm wins

A practical problem is often not fully described solely by the number of elements n. An algorithm's performance can also depend on the number of edges in a graph, the key range, the number of queries, the number of nonzero elements, the bit length of the data, the memory capacity, or the number of processors. When ignoring these quantities, a conclusion such as “algorithm A is faster than algorithm B” may hold only on a subset of the input domain.

For example, traversing a graph using an adjacency list takes O(V+E) time, while traversing using an adjacency matrix takes O(V^2) time. On sparse graphs, E is nearly linear in V, so an adjacency list typically saves both time and memory. On dense graphs, E is on the order of V^2, so both approaches have the same time order, and a matrix may be more suitable when continuous edge checks are needed. Similarly, counting sort can be faster than comparison sort when the key range is small, but can waste memory if the key range is very large.

Multi-parameter analysis describes cost as a function of multiple variables, determines the relationships among the variables, and then partitions the input space into regimes where each algorithm wins. The goal is not to find a single algorithm that wins in every case, but to clearly understand the conditions for making a well-grounded choice.

This lesson belongs to the **Parameters and Data Properties** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module analyzes correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also considers lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale.

## Learning objectives

After this lesson, you can:

- Identify independent or constrained parameters that describe an input.
- Write and interpret complexity in terms of multiple variables.
- Compare two cost functions and determine the regime where each algorithm wins.
- Analyze examples of sparse/dense graphs, sorting by key range, and multi-query search.
- Separate time, memory, bit, I/O, and parallel costs.
- Design benchmarks across multiple input dimensions and avoid drawing conclusions from a single size.

## 1. Why is a single parameter n often not enough?

n usually represents the number of elements, yet two inputs with the same n can still have very different structures and processing costs.

For example:

- Two graphs have the same V vertices, but one graph has E = V-1 edges while the other has nearly V(V-1)/2 edges.
- Two arrays have the same n elements, but the keys of the first array lie in the range 0 to 100, while the keys of the second array are 64-bit integers spread over a very large range.
- Two systems have the same n records, but the number of queries q differs manyfold.
- Two matrices have the same dimensions, but one matrix has nearly every element nonzero while the other has only a few nonzero elements.
- Two integers with the same mathematical value can have representations with different numbers of bits if their storage formats differ.

Therefore, time can be T(V,E), T(n,K), T(n,q), T(r,c,z), or T(N,M,B), instead of just T(n). Memory can also depend on different parameters than time.

### Same n, different input regimes

Suppose two graphs both have 10,000 vertices. If the first graph has about 10,000 edges, scanning the adjacency list is nearly linear in the number of vertices. If the second graph has tens of millions of edges, the algorithm must process a much larger number of edges. Stating only “V = 10,000” is not enough to predict the work.

An additional parameter is not a decorative detail. It can determine which algorithm is suitable, which data structure saves memory, and which resource becomes the bottleneck.

## 2. Identifying the parameters of an input

Before writing formulas, describe the input and list the quantities that can affect cost.

### 2.1. Quantity and structural parameters

Some common parameters:

| Problem or data | Parameters | Meaning |
| --- | --- | --- |
| Graph | V, E | Number of vertices and number of edges |
| Key array | n, K | Number of elements and key range size |
| Search | n, q | Number of elements and number of queries |
| Matrix | r, c, z | Number of rows, number of columns, and number of nonzero elements |
| String | n, m, sigma | Text length, pattern length, and alphabet size |
| Integer | w | Number of bits needed to represent a value |
| External-memory | N, M, B | Number of elements, RAM capacity, and I/O block size |
| Parallel computing | W, D, P | Work, span, and number of processors |

It is not always necessary to keep all parameters. Keep only the variables that can change the time, memory, or applicability regime of the algorithm.

### 2.2. Independent parameters and constraint relationships

Parameters can be independent or constrained by the data structure.

For a simple undirected graph without self-loops:

~~~text
0 <= E <= V(V - 1)/2
~~~

For a directed graph without self-loops, E <= V(V-1). For an array with n integer keys from a range of K values, the number of elements does not exceed n, but K can be less than, equal to, or greater than n. For an r x c matrix with z nonzero elements:

~~~text
0 <= z <= r*c
~~~

Constraint relationships determine the valid domain of the variables. When comparing cost functions, constrained variables must not be treated as completely independent.

### 2.3. Input size and parameter size

One must distinguish the number of elements from the number of bits used to encode an element. If there are n integers, each at most w bits long, the raw data length can be proportional to n*w bits. In the word-RAM model, each number can fit in one word if w does not exceed the assumed word length; in the bit model, operation cost also depends on w.

An algorithm with O(n) machine-word operations therefore does not necessarily have O(n) bit time. Always state clearly which size unit the analysis is using.

## 3. Multivariate complexity

Instead of writing T(n), we can write T(n,k), T(V,E), or T(n,q). Each variable represents a changing dimension of the input.

For example:

~~~text
Duyệt đồ thị bằng danh sách kề: T(V,E) = Theta(V + E)
Duyệt đồ thị bằng ma trận kề:  T(V,E) = Theta(V^2)
Counting sort:                 T(n,K) = Theta(n + K)
Quét q truy vấn tuyến tính:    T(n,q) = Theta(n*q)
~~~

### 3.1. Multivariate asymptotic notation

The statement T(n,k) = O(f(n,k)) means there exists a constant c and a sufficiently large size region such that T(n,k) <= c*f(n,k) on that region. One must state the region or relationship between variables if it affects the conclusion.

For example, with 0 <= E <= V^2, we have V+E = O(V^2). However, saying T(V,E) = Theta(V+E) preserves better information than O(V^2), especially when E is very small compared to V^2.

If E = Theta(V), then V+E = Theta(V). If E = Theta(V^2), then V+E = Theta(V^2). The same multivariate formula can simplify to different orders on different regimes.

### 3.2. Bounds must be valid on the region under consideration

A multivariate asymptotic bound must be understood on the valid domain. For instance, if V >= 1 and E >= 0, V+E is always the natural expression for adjacency-list traversal. If only connected graphs are considered, E >= V-1, so V+E = Theta(E) for V >= 2. If arbitrary graphs are considered, one cannot arbitrarily replace V+E with Theta(E), because the graph may have many isolated vertices.

### 3.3. Do not drop a parameter just because one variable is usually larger

If in a family of inputs we have K <= n, then n+K = Theta(n) on that family. However, without the constraint K <= n, dropping K can hide the cost of initializing the count array. Similarly, V+E cannot always be simplified to E if the graph can have isolated vertices.

Practical rule: keep multivariate expressions as long as possible; simplify only after explicitly stating the input regime or the relationship between variables.

## 4. Comparing cost functions and finding winning regimes

Suppose two algorithms solve the same problem and both satisfy the correctness requirements. Let T_A(x) and T_B(x) be their costs in terms of the parameter tuple x. Algorithm A has an advantage in the resource under consideration on the regime where:

~~~text
T_A(x) < T_B(x)
~~~

To determine this regime, we can:

1. Write the cost of each algorithm under the same model and in the same units.
2. Set the two expressions equal to find the boundary or crossover point.
3. Examine the sign of the difference T_A - T_B on both sides of the boundary.
4. Check whether the regime satisfies the input constraints.
5. Account for memory and other costs if they affect the decision.

### General example

If:

~~~text
T_A(n,k) = n + k
T_B(n,k) = n*log_2(n)
~~~

then the boundary in this model satisfies n+k = n log_2(n), i.e., k = n(log_2(n)-1). A wins in time below the boundary, while B wins above it. This is a growth-order comparison; constant factors and initialization costs can shift the practical crossover point.

### Asymptotic order and practical crossover point

If T_A = Theta(f) and T_B = Theta(g), we can compare orders as parameters go to infinity along the stated regime. However, Theta notation does not reveal constants. For moderate data sizes, an algorithm with a better asymptotic order can still be slower due to initialization, allocation, cache, or branch overhead.

Therefore, one must distinguish:

- **Asymptotic-model winning regime:** where one cost function has a smaller order than the other.
- **Empirical threshold:** where the measured times of two implementations change order on a specific machine and workload.

One must not use a crossover point measured on a single machine to claim an asymptotic theorem for all systems.

## 5. Example 1: sparse graphs and dense graphs

A graph has V vertices and E edges. Graph density can be described by the ratio between E and the maximum possible number of edges. For a simple undirected graph, the maximum number of edges is V(V-1)/2.

For V >= 2, edge density can be defined as rho = 2E/(V(V-1)). A graph has small rho when the number of edges is small relative to the maximum number of edges; if E = O(V), the graph belongs to the sparse regime in the usual sense. If rho is bounded below by a positive constant as V grows, E = Theta(V^2) and the graph is dense.

### 5.1. Adjacency list

An adjacency list stores the neighbors of each vertex. The total number of neighbor entries is 2E for an undirected graph and E for a directed graph.

- Memory: Theta(V+E).
- Full-graph BFS or DFS traversal (traversing all connected components): Theta(V+E), if each vertex and each edge is processed a constant number of times. If traversing only from a single source, the cost depends on the number of vertices and edges actually reached.
- Listing neighbors of a vertex u: Theta(deg(u)).
- Checking whether edge (u,v) exists: usually requires scanning u's list, or using an auxiliary structure if fast queries are needed.

An adjacency list suits sparse graphs, where E is small compared to V^2. It does not need to store vertex pairs without edges.

### 5.2. Adjacency matrix

An adjacency matrix uses V x V cells to record whether an edge exists between each pair of vertices.

- Memory: Theta(V^2).
- Scanning all neighbors of a vertex: Theta(V), because the entire row must be checked.
- BFS or DFS scanning the matrix: Theta(V^2).
- Checking edge (u,v): Theta(1) via a single cell access.

An adjacency matrix is suitable when the graph is dense or when the application continuously queries whether an edge exists between two vertices. For a very sparse graph, most cells in the matrix contain the “no edge” value yet still occupy memory.

### 5.3. Which regime wins?

| Graph regime | Adjacency list | Adjacency matrix |
| --- | --- | --- |
| E = O(V) | BFS/DFS Theta(V), memory Theta(V) | BFS/DFS Theta(V^2), memory Theta(V^2) |
| E = Theta(V^2) | BFS/DFS Theta(V^2), memory Theta(V^2) | BFS/DFS Theta(V^2), memory Theta(V^2) |
| Very frequent edge queries | Must search in list or add an index | Theta(1) check |

For sparse graphs, an adjacency list usually has a clear advantage. For dense graphs, both representations have the same traversal time order; the matrix wins for constant-time edge queries, while the adjacency list can save a constant factor in memory if the graph is not overly dense.

### 5.4. Dijkstra on sparse and dense graphs

With nonnegative weights, Dijkstra can be implemented with a binary-heap priority queue over an adjacency list in O((V+E) log V) time. Another implementation uses an adjacency matrix and linear scanning to select the unprocessed vertex with minimum distance, taking O(V^2) time.

- If E = O(V), the binary-heap version takes O(V log V) time, which usually wins for sparse graphs.
- If E = Theta(V^2), the binary-heap version has a bound of O(V^2 log V), whereas the matrix version has O(V^2), so the matrix version has a better order in this implementation model.

This compares two specific implementations. Other priority queue structures, such as a Fibonacci heap in an appropriate model, yield different bounds; therefore, the data structure must be explicitly stated when citing complexity.

## 6. Example 2: sorting by number of elements and key range

Let n be the number of keys to sort and K be the number of possible integer values that can appear.

### 6.1. Comparison sort

An algorithm such as mergesort or heapsort has a worst-case of O(n log n) comparisons and does not require a small key range. It suits general keys that only support comparison operations.

### 6.2. Counting sort

Counting sort counts the occurrences of each value in the key range, then uses those counts to determine output positions.

- Time: O(n+K).
- Auxiliary memory: O(K), excluding space to store the output or data depending on implementation.
- Condition: keys can be mapped to a known finite range, or a corresponding count region can be allocated.

Counting sort wins in asymptotic time over comparison sort when K = o(n log n), because then n+K = o(n log n). If K = Theta(n log n), both expressions have the same order n log n; if K is much larger than n log n, the cost of initializing and scanning the count range can make counting sort unsuitable.

Even when K = o(n log n), O(K) memory may be infeasible if K is too large relative to actual RAM. An algorithm is not chosen on time alone.

### 6.3. Radix sort and representation length

If keys are w-bit integers and b bits are processed per pass, the number of digit passes is d = ceil(w/b). A form of radix sort can have O(d(n + 2^b)) time and O(n + 2^b) auxiliary memory, depending on implementation and radix.

The parameters w and b clarify the trade-off: a large b reduces the number of passes d but makes the 2^b count table larger; a small b reduces table memory but increases the number of passes. When a key fits in a fixed machine word, w can be treated as a constant in a model; when key length grows with the input, w must not be dropped.

### 6.4. Quick selection table

| Condition | Usually suitable choice | Main reason |
| --- | --- | --- |
| General keys, unbounded range | Comparison sort | Does not need a count array over the key range |
| K = O(n) and sufficient memory | Counting sort | O(n+K) = O(n) |
| Integer keys with w-bit representation | Radix sort may be suitable | Cost depends on number of digit passes and radix |
| K very large compared to n | Comparison sort is usually more suitable | Avoids initializing and scanning a large count range |

## 7. Example 3: searching with multiple queries

Suppose we have an unsorted array of n elements and need to answer q key-search queries. The good choice depends on both n and q, as well as whether the data is allowed to be preprocessed.

### 7.1. Linear scan per query

Each query scans at most n elements:

~~~text
T_linear(n,q) = O(n*q)
~~~

This approach requires no prior sorting and can stop early if the key is found. It is suitable when q is small, the array changes frequently, or only a few queries are needed.

### 7.2. Sort once then binary search

If the data is stable and can be preprocessed, we sort the array once in O(n log n), and then each query uses binary search in O(log n):

~~~text
T_sorted(n,q) = O(n log n + q log n)
~~~

This approach usually wins when q is large enough to offset the sorting cost. Comparing the two expressions:

~~~text
n*q  versus  n*log(n) + q*log(n)
~~~

If using base-2 log in an operation-counting model, the crossover point of the two expressions satisfies q*n = n*log_2(n) + q*log_2(n), or q = n*log_2(n)/(n-log_2(n)). For large n, this threshold is on the order of Theta(log n). If q is significantly smaller than log n, direct scanning usually does less work under this model; if q is significantly larger than log n, sorting preprocessing can pay off. The practical crossover point depends on constants, data-movement costs, and whether the original order must be preserved.

### 7.3. Changing data

If the sorted array must be maintained on every element update, the update cost must also be counted. A choice may be good for q queries on static data but poorly suited when there are many insertions, deletions, or key modifications.

If using a hash table, build time is typically O(n) expected and queries are typically O(1) expected in a suitable hashing model, but it requires extra memory and must state assumptions about the hash function, table load, and collision handling. Expected O(1) must not be treated as a worst-case guarantee for every hash table.

## 8. Example 4: dense matrices and sparse matrices

For a matrix A with r rows and c columns, let z be the number of nonzero elements. We have 0 <= z <= r*c.

### 8.1. Dense storage

Storing the entire matrix requires Theta(r*c) cells. Multiplying the matrix by a c-element vector requires Theta(r*c) multiply-add operations if traversing all cells, including zero cells.

### 8.2. Sparse storage

A sparse representation stores only the coordinates and values of the z nonzero elements. Data storage memory is proportional to Theta(z), plus indices or metadata of the representation.

Multiplying a sparse matrix by a vector can be performed by initializing an r-element output vector and then iterating over each nonzero element and updating the corresponding row. Time is O(r+z) if vector access and output updates have constant cost in the RAM model.

### 8.3. Winning regimes

- If z = Theta(r*c), the sparse representation does not reduce the memory order and may add index overhead; the dense representation is usually simpler and has good locality.
- If z = o(r*c), the sparse representation can substantially reduce memory and the number of operations because zeros are not traversed.
- If the matrix changes continuously, the cost of updating the sparse structure and maintaining indices must also be included.

The number of nonzero elements is the deciding parameter. Stating only that a matrix has size r x c is not enough to choose an algorithm or representation.

## 9. Example 5: string processing and pattern length

Given a text of length n and a pattern of length m, with 1 <= m <= n. A naive pattern-matching algorithm can try every starting position and compare at most m characters at each position, so the worst case is O((n-m+1)m), often written O(nm).

The KMP algorithm preprocesses the pattern in O(m), then scans the text in O(n), for a total of O(n+m).

| Regime | Naive search | KMP |
| --- | --- | --- |
| Small m and only one query | Can be simple, low practical overhead | Preprocessing may be negligible or unnecessary |
| Both n and m grow | Worst-case O(nm) | O(n+m) |
| Linear worst-case guarantee needed | Not guaranteed | Guaranteed O(n+m) |

If searching for multiple patterns in the same text, the number of patterns and total pattern length become parameters. In that case, a multi-pattern algorithm such as Aho-Corasick may be needed; a good choice cannot be inferred from n alone.

## 10. Bit parameters and arithmetic operations

In arithmetic problems, input size should be measured in bits rather than numeric value alone.

If an integer x has bit length w, adding two w-bit numbers can be done in O(w) bit time by processing each bit and carry. Integer multiplication has algorithms with costs depending on w; the computational model and specific multiplication algorithm determine the order.

An operation is considered O(1) in word-RAM only when operands fit within the machine words allowed by the model and that operation is counted as primitive. For arbitrarily long integers, this assumption no longer holds.

### Example: number of elements and key length

Suppose there are n integers, each at most w bits long. If w is fixed by the machine architecture, a number can fit in one word and comparison can be viewed as O(1) in word-RAM. If w grows with n, reading, comparing, or copying keys can take O(w) bit operations. Then the cost of comparison-based sorting may need an extra factor depending on w.

Always state clearly whether the analysis counts key comparisons or bit steps to avoid mixing two models.

## 11. External-memory parameters: N, M, and B

When data does not fit in RAM, CPU operation counts may no longer reflect actual runtime. Transferring data between RAM and storage devices is often much more expensive than processing an element already in RAM.

The external-memory model uses:

- N: total number of data elements.
- M: number of elements that fit in internal memory.
- B: number of elements transferred in one I/O block.

Sequentially scanning N elements requires Theta(1 + N/B) I/Os in the block-transfer model. An algorithm that reads elements one by one from random locations can incur nearly N I/Os if each access lies in a different block.

For external-memory comparison sorting, a typical I/O bound under the condition N >= M >= 2B is:

~~~text
Theta((N/B) * log_(M/B)(N/B)) I/Os
~~~

This bound shows that an external-memory sorting algorithm should form and merge runs block by block, exploiting the capacity to hold M elements rather than reading and writing individual elements separately. When choosing an algorithm, consider N, M, B, and access patterns; do not consider only the number of comparisons.

## 12. Parallel parameters: W, D, and P

A parallel algorithm has at least three quantities to distinguish:

- W: work, the total number of operations summing the work of all processors.
- D: span, the length of the longest dependency path, or the minimum number of steps with unlimited processors in an ideal model.
- P: the actual number of available processors.

Running time T_P must satisfy:

~~~text
T_P >= max(W/P, D)
~~~

W/P is the limit imposed by total work; D is the limit imposed by sequential dependencies. An algorithm with small work but large span may not speed up well as P increases. An algorithm with small span but excessive work can waste resources.

### Example: array sum reduction

Summing n numbers can use a reduction tree:

- Work: Theta(n), because each element participates in a linear number of additions.
- Span: Theta(log n), because additions are organized into a balanced tree.
- With P processors, ideal time has a lower bound of max(n/P, log n).

When P increases beyond the useful level of parallelism, speed cannot increase indefinitely because work and span limits still remain. Communication, synchronization, and data distribution make actual time even larger.

## 13. A special case: analysis in a small parameter k

In algorithm analysis, sometimes a small parameter k determines hardness even though the overall size n is large. This is the idea behind parameterized complexity.

An algorithm is called fixed-parameter tractable (FPT) with respect to k if its running time has the form:

~~~text
T(n,k) = f(k) * n^c
~~~

where c is a constant independent of k, and f(k) depends only on k. For fixed k, the algorithm remains polynomial in n, even though f(k) may grow fast.

A common weaker form is XP:

~~~text
T(n,k) = n^(f(k))
~~~

In XP, the exponent of n depends on k; therefore, as k grows, the polynomial degree can also grow.

### Example: Vertex Cover by solution size k

Vertex Cover asks whether at most k vertices can be chosen so that every edge has at least one endpoint selected. A simple branching algorithm picks an edge (u,v): every vertex cover must contain either u or v. We try both branches, each reducing the budget k by one unit.

The search tree has at most 2^k leaves. Each node can find an edge and update state in time polynomial in V+E, so a simple bound is:

~~~text
T(V,E,k) = O(2^k * (V + E))
~~~

This is FPT in k. If we only wrote O(2^k(V+E)) and treated k as part of n, we would lose the important information that the problem is tractable when the solution size k is small.

Multi-parameter analysis in general means expressing cost in terms of all influential variables. Parameterized complexity is a specific theoretical framework focused on separating a small parameter k from the total size n.

## 14. Trade-offs between time, memory, and other resources

Two algorithms do not necessarily have a single superiority ordering. One algorithm may be faster while using more memory; another may be slower while reading data sequentially with fewer I/Os.

For example:

- Counting sort reduces time when K is small, but requires a count array proportional to K.
- An adjacency matrix allows O(1) edge checks, but requires O(V^2) memory.
- An adjacency list saves memory on sparse graphs, but checking an individual edge may require searching in a list.
- A hash table has O(1) expected queries, but requires auxiliary memory and depends on hashing assumptions.
- A parallel algorithm can reduce time by using more processors, at the trade-off that total work or communication cost may increase.

### Pareto frontier

If an option is no better than another option on any resource and is worse on at least one resource, it is dominated by that other option. Non-dominated options form the Pareto frontier.

When comparing, one can construct a table:

| Option | Time | Memory | I/O | Winning condition |
| --- | --- | --- | --- | --- |
| A | Low | High | Medium | Sufficient RAM, latency prioritized |
| B | Medium | Low | Low | Limited memory, sequential data |
| C | Low when P is large | Medium | Depends on distribution | Many processors available and data is partitionable |

The labels in the table are illustrative only. When evaluating a real system, measured costs or proven bounds for the specific workload must be filled in.

## 15. How to determine the regime where each algorithm wins

A practical workflow can proceed in the following order:

1. **Identify correctness requirements:** output, stability, ordering, latency limits, and data update conditions.
2. **Describe the input:** quantities, structure, value range, density, number of queries, bit length, and data distribution if applicable.
3. **Choose the model:** RAM, bit, comparison, external-memory, streaming, or parallel.
4. **Write cost functions:** retain parameters that affect time, memory, and I/O.
5. **Compare in the same units:** do not compare comparison counts of one algorithm against I/O counts of another.
6. **Find boundaries:** solve equal-cost equations or find inequality regions.
7. **Apply constraints:** eliminate parameter regions that cannot occur or fail to meet memory limits.
8. **Measure empirically:** check constants, initialization costs, cache, memory allocation, and communication overhead.
9. **State the conclusion clearly:** which algorithm wins, on which regime, for which resource, and under which assumptions.

### Example summary decision table

| Problem | Deciding parameters | Usually winning option | Typical regime |
| --- | --- | --- | --- |
| Graph traversal | V, E | Adjacency list | Sparse graphs |
| Continuous edge checks | V, E, number of edge queries | Adjacency matrix or index | Dense graphs or dense edge queries |
| Sorting integer keys | n, K, w | Counting/radix sort | Suitable key range or number of digit passes |
| Many search queries | n, q | Preprocess then binary search or hashing | Stable data, q sufficiently large |
| Matrix-vector multiplication | r, c, z | Sparse representation | z small compared to r*c |
| Processing data larger than RAM | N, M, B | External-memory algorithm | Large N, I/O is the bottleneck |

The table is only a starting point. Update structure, stability, latency limits, and memory requirements can change the choice.

## 16. Designing multi-dimensional benchmarks

A benchmark that only increases n while holding everything else fixed can miss the very parameter that decides which algorithm wins. Design an experimental matrix along the important variables.

### 16.1. Choosing experimental axes

For graphs, for example, one can hold V fixed and vary E from O(V) to Theta(V^2), then repeat at multiple values of V. For sorting, vary n and K/n simultaneously. For search, vary n and q while measuring preprocessing time separately.

| Problem | Axes to vary | Quantities to measure |
| --- | --- | --- |
| Graph | V, E/V or edge density | Traversal time, memory, edge-query time |
| Sorting | n, K/n, w | Time, number of comparisons, auxiliary memory |
| Search | n, q, number of updates | Total time, preprocessing cost, query latency |
| Sparse matrix | r, c, z/(r*c) | Multiplication time, memory, update cost |
| External-memory | N, M, B | Number of block reads/writes, I/O time |
| Parallel | W, D, P | Time, speedup, processor utilization |

### 16.2. Keeping other factors controlled

- Use the same input data when comparing two implementations applicable to the same workload.
- Record the seed if data or algorithms involve randomness.
- Separate preprocessing cost from per-query cost; report both total cost and post-preprocessing cost.
- Measure peak memory and allocated memory, not just the number of elements in use.
- Repeat measurements and report median or appropriate percentiles if timings fluctuate.
- Do not infer worst-case bounds from a finite random sample.

### 16.3. Finding the practical switching threshold

If two options have different asymptotic formulas, benchmarks can determine the size threshold at which practical constants flip the time ordering. This threshold is meaningful only for the measured machine, compiler, libraries, data structures, and workload.

One can use a regime-based algorithm selector, such as:

~~~text
if graph_density is low:
    use adjacency_list
else:
    use adjacency_matrix
~~~

In real code, the threshold is not necessarily a fixed density for all V. Measure on representative sizes and query patterns, and document the applicability conditions.

## 17. Common pitfalls

- **Writing only T(n):** ignoring E, K, q, z, w, M, B, or P even though they determine cost.
- **Premature simplification:** replacing V+E with E when the graph may have many isolated vertices.
- **Comparing outside the valid domain:** treating E and V as independent even though a simple graph has E bounded by O(V^2).
- **Forgetting preprocessing cost:** comparing q binary searches against q scans without counting initial sorting time.
- **Comparing only time:** ignoring O(K), O(V^2) memory, or I/O cost.
- **Confusing models:** using comparison-sort bounds to draw conclusions about counting sort or radix sort.
- **Ignoring bit length:** treating arbitrarily long integers as a single machine word with O(1) cost.
- **Conflating sparse and dense graphs:** using only vertex count V to choose a representation without considering E.
- **Ignoring updates:** using query costs of a static structure for workloads with frequent insertions and deletions.
- **Treating expected as worst-case:** using a hash table's expected O(1) as a worst-case guarantee.
- **Using theoretical crossover points as practical thresholds:** ignoring constants, cache, allocation, and initialization overhead.
- **One-dimensional benchmarks:** varying n while keeping K, q, or density at a single value and making general conclusions.

## 18. Self-check exercises

### Exercise 1: Sparse and dense graphs

A simple undirected graph has V vertices. Compare the time and memory of an adjacency list and an adjacency matrix when E = Theta(V) and when E = Theta(V^2).

**Answer hint:** an adjacency list uses Theta(V+E) memory and Theta(V+E) for BFS/DFS. A matrix uses Theta(V^2) memory and Theta(V^2) for traversal. When E = Theta(V), the adjacency list has a clear advantage. When E = Theta(V^2), both traversal methods have the same order, but the matrix offers O(1) edge queries.

### Exercise 2: Sorting by K

Counting sort takes O(n+K) time, and comparison sort takes O(n log n). In which regime does counting sort have a smaller time order? What conditions besides time must be checked?

**Answer hint:** if K = o(n log n), n+K = o(n log n). One must check O(K) memory, the ability to map keys into a finite range, the cost of initializing the count array, and stability requirements for the result.

### Exercise 3: Number of queries

An unsorted array of n elements receives q search queries. Compare q linear scans against sorting once then binary searching.

**Answer hint:** the two bounds are O(nq) and O(n log n + q log n). For large n and static data, the order-wise crossover lies around q = Theta(log n). Update costs must be included if data changes.

### Exercise 4: Sparse matrix

An r x c matrix has z nonzero elements. When does a sparse representation pay off for matrix-vector multiplication?

**Answer hint:** a sparse representation requires memory proportional to z plus metadata, and multiplication can process the nonzero elements at O(r+z) cost if an r-element output vector must be initialized. It pays off when z is small compared to r*c; when the matrix is dense, a dense representation can be simpler and have better locality.

### Exercise 5: Work and span

An algorithm has W = 1,000,000 operations, D = 10,000 steps, and runs on P = 100 processors. What ideal lower bound applies to T_P?

**Answer hint:** W/P = 10,000 and D = 10,000, so T_P >= max(10,000, 10,000) = 10,000 steps in the ideal model. Actual runtime can be larger due to communication and synchronization.

## Conclusion

Multi-parameter analysis accurately describes the dependence between algorithm cost and input structure. Instead of reducing everything to a single variable n, retain quantities such as V and E, n and K, n and q, r and c and z, bit length w, or N, M, and B until the valid regime is clearly identified.

There is no single best algorithm for all regimes. Adjacency lists generally win on sparse graphs; adjacency matrices fit when graphs are dense or frequent edge checks are needed. Counting sort wins when the key range is small and memory is sufficient; comparison sort suits general keys. Search preprocessing pays off only when the number of queries is sufficiently large and the data is relatively stable. Sparse representations win when the number of nonzero elements is small relative to matrix size.

To make a well-grounded choice, state the parameters, model, cost functions, input regime, resource to optimize, and empirical thresholds. When those conditions are stated explicitly, asymptotic analysis becomes a tool for selecting algorithms by workload rather than a generic ranking table.
