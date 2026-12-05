# Data sparsity and actually reachable state counts

A problem can be described over a very large space yet use only a small fraction of that space. An \(n\times m\) matrix has \(nm\) cells, yet may contain only \(z\) nonzero values. A graph may declare millions of vertices, yet from the start vertex only a small region is reachable. A dynamic programming problem may have billions of formal states, yet for a specific input only a small number of states can appear.

If analysis relies solely on nominal size, we may overestimate actual work. Conversely, merely counting the states processed in a single run can underestimate worst-case cost. One must clearly determine how data is represented, which states are reachable, how many states the algorithm actually visits or expands, and how many transitions are inspected.

Sparsity describes how few elements or relations exist relative to the maximum possible size. Reachable state count describes the portion of the state space that can be generated from initial states according to transition rules. The two concepts are related but not identical: a sparse data structure can still lead to many visited states; a large state space can have only a small actually reachable region.

This lesson develops measures for sparsity and reachable states, distinguishes nominal size from actual size, analyzes graph traversal and sparse dynamic programming costs, and shows how to choose suitable data structures and complexity models.

## 1. Learning objectives

After this lesson, you can:

- Define the number of nonzero elements and density of a data structure.
- Distinguish nominal size, representation size, and the number of actually present elements.
- Distinguish reachable states, discovered states, and expanded states.
- Write complexity in terms of visited states and inspected transitions.
- Explain why sparse representations can save time and memory.
- Compare dense matrix representations with sparse lists or tables.
- Analyze dynamic programming when only a small subset of formal states occurs.
- Recognize when a sparse structure yields no benefit because the algorithm still scans the entire domain.
- Account for index and pointer storage overhead in sparse structures.
- Choose appropriate input parameters for an output-sensitive or parameterized analysis.

## 2. Nominal size and sparsity

### 2.1. Maximum size and present elements

Consider a matrix \(A\) with \(n\) rows and \(m\) columns. The matrix has:

\[
N=nm
\]

positions that can hold data.

Let \(z\) be the number of nonzero elements (abbreviated **nnz**). We have:

\[
0\le z\le nm.
\]

The density of the matrix is defined as:

\[
\rho=\frac{z}{nm}
\]

when \(nm>0\).

- If \(\rho\) is close to 1, the matrix is dense.
- If \(\rho\) is very small, the matrix is sparse.
- If \(z=0\), the matrix has no nonzero elements.

For example, a \(10\,000\times10\,000\) matrix has \(10^8\) positions. If there are only \(2\times10^5\) nonzero elements, the density is:

\[
\rho=\frac{2\times10^5}{10^8}=0.002.
\]

Only 0.2% of positions hold nonzero values.

### 2.2. Sparsity does not apply only to matrices

The same idea can be used for many structures:

| Structure | Nominal size | Actual quantity |
|---|---|---|
| Matrix | \(nm\) cells | \(z\) nonzero elements |
| Simple graph | At most \(\Theta(V^2)\) edges | \(E\) actual edges |
| Vector | \(n\) positions | \(z\) nonzero elements |
| Relation set | Cartesian product of domains | Number of pairs actually present |
| State space | \(S\) states | \(R\) reachable states |
| Hash table | Table capacity | \(q\) stored keys |

When analyzing, state which quantity is input size and which quantity measures present elements.

### 2.3. Sparsity and file size

A structure with few nonzero elements does not mean the input file is always small in exact proportion \(\rho\).

For example, a sparse matrix can be stored as a list of triples:

\[
(row,\ column,\ value).
\]

Each element must store row index, column index, and value. If indices use many bits or wide data types, index overhead can be substantial.

Therefore, one must distinguish:

- Logical size of the data domain.
- Number of actually nonzero elements.
- Number of bytes of the encoding.
- Cost of reading and decoding the representation.

## 3. Dense and sparse representations

### 3.1. Dense matrix representation

A dense matrix stores every position, including zero values.

Memory:

\[
S_{\mathrm{dense}}=\Theta(nm).
\]

Accessing a cell by index is typically \(O(1)\). Scanning the entire matrix takes \(\Theta(nm)\).

Advantages:

- Simple direct access.
- Little overhead for indices.
- Easy to leverage vectorized operations and specialized hardware.
- Can be faster than sparse representations when density is high.

The disadvantage is having to store and often process cells containing no useful information.

### 3.2. List of nonzero elements

A sparse representation can store each nonzero element along with its coordinates.

Memory in machine words:

\[
S_{\mathrm{COO}}=\Theta(z)
\]

if each record uses a fixed number of words for two indices and one value. If matrix dimensions must also be stored, the extra cost is constant.

Scanning all nonzero elements takes:

\[
\Theta(z).
\]

However, finding an arbitrary cell may no longer be \(O(1)\). If the list is unsorted or unindexed, an \(O(z)\) scan may be required.

### 3.3. CSR representation

Compressed Sparse Row (CSR) stores a matrix row by row, typically consisting of:

- Array **values**: the nonzero values.
- Array **col_idx**: the corresponding column indices.
- Array **row_ptr**: the starting position of each row in the two arrays above.

For a matrix with \(n\) rows and \(z\) nonzero elements, memory is:

\[
S_{\mathrm{CSR}}=\Theta(n+z).
\]

CSR allows efficient traversal of the nonzero elements of a row. It is particularly useful for sparse matrix-vector multiplication and algorithms that need row scans.

### 3.4. When does a sparse representation win?

Compare memory orders:

\[
\Theta(nm)
\quad\text{versus}\quad
\Theta(n+z).
\]

If \(z\ll nm\), a sparse representation typically saves substantial memory. However, if \(z\) is close to \(nm\), index and pointer arrays can cause the sparse representation to consume more memory than a dense matrix.

For example, for a \(1000\times1000\) matrix:

- Dense: stores one million values.
- CSR: stores \(z\) values, \(z\) column indices, and 1001 row pointers.

If \(z=10\,000\), CSR can be much smaller. If \(z=900\,000\), index storage overhead can make CSR unattractive.

### 3.5. Cost depends on operation type

No single sparse representation is optimal for every operation.

- Traversing all nonzero elements: CSR or COO can be good.
- Random access to a cell: dense matrix is usually more convenient; sparse structures need an index.
- Continuous element insertion: dynamic structures or hash tables may be suitable.
- Traversing by column: CSC may suit better than CSR.
- Matrix-vector multiplication: must consider row access pattern and nonzero count.

Analysis must be tied to actual operations, not just structure names.

## 4. Sparse graphs and dense graphs

For a simple undirected graph with \(V\) vertices, the maximum number of edges is:

\[
\frac{V(V-1)}{2}=\Theta(V^2).
\]

For a directed graph without self-loops, the maximum number of arcs is:

\[
V(V-1)=\Theta(V^2).
\]

Let \(E\) be the actual number of edges or arcs.

- Sparse graphs typically have \(E=O(V)\), or more broadly \(E\ll V^2\).
- Dense graphs have \(E=\Theta(V^2)\).

### 4.1. Adjacency list

An adjacency list stores the neighbors of each vertex.

Memory:

\[
\Theta(V+E).
\]

Traversing all neighbors of a vertex \(u\) takes time proportional to the degree of \(u\):

\[
\Theta(\deg(u)).
\]

Traversing the entire graph with BFS or DFS takes:

\[
O(V+E).
\]

### 4.2. Adjacency matrix

An adjacency matrix stores one cell for each pair of vertices.

Memory:

\[
\Theta(V^2).
\]

Checking whether an edge exists from \(u\) to \(v\) typically takes \(O(1)\). However, to list all neighbors of \(u\), the algorithm must scan the entire row, taking \(O(V)\).

BFS or DFS using an adjacency matrix can take:

\[
O(V^2)
\]

in the general case, even when the actual graph is very sparse.

### 4.3. Example

A network has \(V=1\,000\,000\) vertices and \(E=3\,000\,000\) edges.

An adjacency list requires memory proportional to a few million edges and one million vertex lists. An adjacency matrix requires memory proportional to \(10^{12}\) cells.

For single-source traversal problems, an adjacency list is usually much more suitable because it only needs to traverse actual edges.

## 5. State space: nominal and reachable

An algorithm can be modeled as a directed state graph:

\[
G_S=(S,T),
\]

where:

- \(S\) is the set of formal states.
- \(T\) is the valid transitions between states.
- \(I\subseteq S\) is the set of initial states.

A state \(v\) is reachable if there exists a path from an initial state in \(I\) to \(v\).

The set of reachable states is denoted \(R\):

\[
R=\{v\in S\mid v\text{ is reachable from }I\}.
\]

We have:

\[
R\subseteq S,
\qquad
|R|\le|S|.
\]

Let:

- \(S_0=|S|\): number of nominal states.
- \(R_0=|R|\): number of reachable states.
- \(X\): number of states the algorithm actually discovers or records in a run.
- \(U\): number of expanded states, i.e., states whose outgoing transitions the algorithm has enumerated.

These quantities are not necessarily equal.

### 5.1. Reachable states and expanded states

A state may be reachable yet not need to be visited by the algorithm because a solution was found and execution stopped early.

A state may have been discovered and placed in a queue, yet not expanded when the algorithm terminates.

Therefore, in a run we typically have:

\[
U\le X\le R_0\le S_0
\]

if the algorithm does not discover states outside the reachable set.

For early-stopping algorithms, \(U\) can be much smaller than \(R_0\).

### 5.2. Example of a large space with a small reachable region

Suppose a program has \(n\) binary variables. The maximum configuration space is:

\[
S_0=2^n.
\]

However, transition rules allow flipping only one bit in a fixed order and stop after at most \(n\) steps. Then the number of actually reachable configurations may be only \(n+1\).

If the algorithm directly scans all \(2^n\) configurations, it ignores the restrictive structure of the problem. If the algorithm generates states via transitions from the initial state, it may process only \(O(n)\) states.

The important condition is proving that no valid transition path leads to the remaining states.

## 6. Cost of traversing reachable states

Suppose the algorithm traverses the state graph using BFS or DFS, generating successor states on demand.

Let:

- \(X\) be the number of discovered states.
- \(U\) be the number of expanded states.
- \(A_U\) be the total number of transitions inspected from expanded states.

When each state is marked visited and not processed infinitely repeatedly, the core cost typically has the form:

\[
T=O(X+A_U).
\]

This formula assumes checking and recording a state has constant cost, such as hash table lookup in expectation. If using a balanced search tree, each lookup may take \(O(\log X)\), introducing an extra logarithmic factor for state operations. If state keys have large length, key comparison or hashing costs must also be counted.

If the algorithm expands every reachable state and enumerates all their transitions, we have:

\[
T=O(R_0+T_R),
\]

where \(T_R\) is the number of outgoing transitions from reachable states.

Memory for the visited set and queue or stack is typically:

\[
S=O(X).
\]

If storing the entire transition graph before traversal, representation storage cost must be added.

### 6.1. Why not count only states?

A single state can have very many transitions. Two state graphs can have the same \(R_0\) yet very different numbers of transitions.

Example:

- The first graph has \(R_0\) states and each state averages two edges.
- The second graph has \(R_0\) states and nearly every pair of states is connected.

Traversal cost depends on both the number of states and the number of transitions.

### 6.2. Generating transitions has its own cost

If from a state \(s\), the algorithm must run a procedure taking \(g(s)\) to generate successor states, then:

\[
T=
O\left(
\sum_{s\text{ expanded}}g(s)
+
A_U
\right)
\]

if \(A_U\) is the cost of processing each transition after generation.

If each transition has a check or update cost \(c(s,t)\), those costs must be added:

\[
T=
O\left(
\sum_{s\in U}g(s)
+
\sum_{(s,t)\text{ examined}}c(s,t)
\right).
\]

Generating a new state should not always be assumed \(O(1)\) if it must copy a large structure or solve a subproblem.

## 7. Example: BFS only on the connected region from a source

Given a graph \(G=(V,E)\), choose a source vertex \(s\). BFS visits only vertices reachable via a path from \(s\).

Let:

- \(V_s\) be the number of vertices reachable from \(s\).
- \(E_s\) be the number of edges scanned from reachable vertices.

With an adjacency list:

\[
T_{\mathrm{BFS}}=O(V_s+E_s)
\]

and auxiliary memory for the queue, visited markers, and distances is:

\[
S_{\mathrm{aux}}=O(V_s)
\]

if storing only discovered vertices; a marker array of size full \(V\) would require \(O(V)\).

Note: if the input is an adjacency list already stored in memory with direct per-vertex access, BFS does not need to scan unrelated components. However, if input data must be read sequentially from a file, file-reading cost may still be \(O(V+E)\) before BFS begins.

### 7.1. Numerical example

A graph has:

\[
V=10^7,\qquad E=2\times10^7.
\]

From source \(s\), only:

\[
V_s=1000,\qquad E_s=2500
\]

vertices and edges belong to the reachable component.

If the adjacency list already has a direct-access structure, the BFS traversal part only needs to process a few thousand elements. However, if the program must load the entire graph file from disk, loading time still depends on the full dataset.

Performance conclusions must state clearly whether they measure:

- Input loading and decoding time.
- Traversal time from the source.
- Total time from receiving the file to returning the answer.

## 8. Dynamic programming with actually occurring states

Dynamic programming typically defines a formal state set \(S\), then computes values for each state according to a recurrence relation.

If a full table is used, the algorithm usually takes time proportional to the entire state count:

\[
T_{\mathrm{dense}}=O(S+\text{number of formal transitions}).
\]

However, in some problems, only a small subset of states may be needed or reachable. Top-down memoization or a sparse table can compute only the necessary states.

Let:

- \(R\) be the number of computed states.
- \(A_R\) be the number of transition edges examined from those states.
- \(c\) be the local computation cost per state.

Then a commonly used cost model is:

\[
T_{\mathrm{sparseDP}}
=
O(Rc+A_R).
\]

Memoization memory is typically \(O(R)\), plus recursion or queue memory.

### 8.1. Example: subset sum problem

Given \(n\) positive integers \(a_1,\ldots,a_n\), determine whether any subset has sum exactly equal to \(W\).

A state can be:

\[
DP(i,s):
\]

whether sum \(s\) can be formed by choosing from the first \(i\) elements.

The nominal state space has:

\[
S_0=(n+1)(W+1)=\Theta(nW).
\]

The transition formula typically considers two choices:

\[
DP(i,s)
=
DP(i-1,s)
\lor
DP(i-1,s-a_i)
\]

subject to valid indices.

If a dense table is used, nearly all \(nW\) states are computed.

If using the set of sums actually achieved at each step, let \(R_i\) be the number of distinct sums reached after considering \(i\) elements; the total number of stored states is:

\[
R=\sum_{i=0}^{n}R_i.
\]

Because each sum can produce at most two next sums, the number of examined transitions is \(O(R)\). An implementation using a set or hash table has expected time:

\[
O(R)
\]

if each insert/lookup operation takes \(O(1)\) expected time, and memory \(O(\max_i R_i)\) if keeping only two consecutive layers, or \(O(R)\) if the entire history must be saved.

### 8.2. When does sparse dynamic programming win?

If \(R\ll nW\), storing achieved sums can substantially reduce time and memory.

For example, if input numbers are large and the number of possible sums is small, the actual state set can be sparse.

However, if the numbers \(a_i\) generate nearly every sum from 0 to \(W\), then:

\[
R=\Theta(nW)
\]

and sparse storage does not improve the asymptotic order. It can even be slower due to hashing, allocation, and index-storage overhead.

### 8.3. Early stopping reduces computed states even further

If only a yes/no answer is needed and sum \(W\) is found early, the algorithm can stop before computing all reachable states.

Then one must distinguish:

- \(R\): number of states reachable under the transition relation.
- \(X\): number of states actually computed before stopping.

The cost of a run depends on \(X\), while the worst-case bound must consider inputs forcing the algorithm to process the most states.

## 9. Nominal, reachable, discovered, and expanded states

These terms must be used consistently.

| Quantity | Meaning | In which bound can it be used? |
|---|---|---|
| \(S_0\) | Total number of formal states | Bound for algorithms scanning the entire space |
| \(R_0\) | Number of states reachable from initial states | Bound when the algorithm must traverse the entire reachable region |
| \(X\) | Number of states discovered/recorded in a run | Empirical cost or early-stopping analysis |
| \(U\) | Number of expanded states | Number of transition generation steps |
| \(A_U\) | Number of inspected transitions | Cost of processing relations between states |

A statement like “the algorithm runs in \(O(R)\)” must specify whether R is reachable states or visited states, and whether transition-processing cost is included.

### 9.1. Why can the reachable state count depend on the input?

A different input can:

- Trigger more conditional branches.
- Cause additional sub-states to appear.
- Change the number of duplicate elements.
- Generate more distinct intermediate values.
- Give the graph a larger connected component.

Therefore, \(R\) is often an input-dependent parameter. In worst-case analysis in \(n\), one must find:

\[
R_{\max}(n)=
\max_{|x|=n}R(x).
\]

If \(R_{\max}(n)=\Theta(S_0(n))\), sparse representation does not improve the worst-case bound, even though it may improve practical data significantly.

## 10. Sparsity and output-sensitive algorithms

An output-sensitive algorithm has time expressed in terms of both input size and output size.

For example, if the algorithm must list \(k\) objects satisfying a condition, merely writing the result already requires \(\Omega(k)\) time.

A bound typically has the form:

\[
T(n,k)=O(f(n)+k).
\]

For sparse data, the number of nonzero elements \(z\) or the number of reachable states \(R\) can serve as an output or structural parameter.

For example:

- Listing all edges of a graph: at least \(\Omega(E)\) time.
- Listing all nonzero elements of a matrix: at least \(\Omega(z)\) time.
- Outputting all reachable states: at least \(\Omega(R)\) time.
- Finding all qualifying paths: cost must include total output length.

### 10.1. Do not confuse output-sensitive with average-case

A bound \(O(n+z)\) in terms of the number of nonzero elements is not necessarily an average-case bound. It can hold for every input when z is measured on that very input.

Average-case requires a probability distribution. Output-sensitive simply states that cost depends on the actual output amount or structure.

### 10.2. Output can be larger than input

An algorithm can have an output size much larger than the input, such as enumerating all subsets of an \(n\)-element set. Then the output count can be \(2^n\), so any complete enumeration algorithm needs at least \(\Omega(2^n)\) time merely to write the result.

Bounds in terms of output size describe this more accurately than merely calling the algorithm “slow.”

## 11. Connection to parameterized analysis

In parameterized analysis, we express time in terms of overall size \(n\) and a parameter \(k\) reflecting specific structure or difficulty.

For example:

\[
T(n,k)=O(n+k^2)
\]

can be efficient when \(k\) is small compared to \(n\), even if the worst-case bound in n alone may be larger.

The nonzero element count \(z\), edge count \(E\), reachable state count \(R\), or transition count \(A_R\) can be used as structural parameters.

### 11.1. Parameters must be defined from the input

One cannot simply name an observed small number \(R\) and conclude the algorithm is efficient. R must be defined independently of the algorithm having finished running, such as:

- Number of states reachable from the initial set.
- Number of edges in the graph.
- Number of nonzero elements in the matrix.
- Number of relation pairs actually present.

Then prove that the algorithm has running time depending on that parameter.

### 11.2. Bounds in R and bounds in n answer two different questions

An algorithm can run in:

\[
O(R+A_R)
\]

with \(R\le 2^n\). This bound is very useful if R is small in the application.

However, if a worst-case bound in terms of n alone is required, we must consider the largest possible \(R\). Then an \(O(2^n)\) bound may be obtained.

The two statements do not contradict each other; they use different parameters and serve different goals.

## 12. Sparse structures do not always make algorithms faster

Sparsity helps only when the algorithm can exploit it.

### 12.1. Algorithm still scans the entire domain

If a matrix is stored densely and the algorithm runs two loops over every cell, time remains:

\[
\Theta(nm)
\]

even when nearly every cell is zero.

To achieve time in z, both the representation and the algorithm must allow skipping cells without data.

### 12.2. Index and lookup overhead

A sparse structure may need to:

- Store row and column indices.
- Search in lists or trees.
- Hash keys.
- Allocate objects.
- Manage pointers.

These overheads can make operations on a sparse representation slower than operations on a dense array at moderate or high density.

### 12.3. Hardware and locality

Dense arrays typically have contiguous memory layout, helping leverage cache and SIMD. Sparse structures may have to jump between non-contiguous locations, increasing cache misses and memory access costs.

Therefore, comparisons based solely on abstract operation counts may fail to predict actual runtime accurately.

### 12.4. Sparsity can change during computation

A sparse input matrix can become dense after a transformation. For example, multiplying two sparse matrices can produce many more nonzero elements than either initial matrix.

Similarly, a small initial state set can generate a large state region after many steps.

One must analyze the sparsity of intermediate structures and results, not only of the initial input.

## 13. Synthesis example: finding reachable states

Suppose we have a state system with:

\[
|S|=10^9
\]

formal states. From the initial state, the algorithm can reach only a region of \(R=50\,000\) states. Each expanded state has an average of 3 transitions.

When using a transition list or generating transitions on demand, the number of examined transitions is approximately:

\[
A_R=3R=150\,000.
\]

The traversal cost has the form:

\[
T=O(R+A_R)
\]

in terms of state and transition operations. With these illustrative numbers, the algorithm processes roughly 200,000 states and transitions, instead of scanning \(10^9\) states.

Memory for the visited set and queue is \(O(R)\).

However, to conclude this is a worst-case bound, one must prove that for every valid input of the size under consideration, the reachable state count does not exceed the stated level. If R is merely the observed count on one favorable input, this is only a description of that run.

## 14. Workflow for analyzing a problem with sparse data or states

The following steps can be applied.

**Step 1: Define the nominal domain.**

State the maximum number of positions, vertices, states, or relations. Call that size N or S.

**Step 2: Define the actual quantity.**

Choose an appropriate quantity such as z, E, R, X, or A_R. Do not use one symbol for multiple meanings.

**Step 3: Identify the encoding.**

Describe the dense array, list, CSR, hash table, tree, or on-demand state generation method.

**Step 4: Count actual work.**

Count scanned elements, discovered states, expanded states, and examined transitions.

**Step 5: Add local costs.**

If each state has a processing cost \(c(s)\), use:

\[
T=\sum_{s\text{ processed}}c(s)+
\text{transition cost}.
\]

**Step 6: Analyze memory.**

Account for input data, indices, visited tables, queues, and intermediate structures.

**Step 7: Determine the type of guarantee.**

Is this a worst-case bound in n, a bound in z/R, an expectation under a distribution, or empirical timing?

**Step 8: Check the densest case.**

Find the input maximizing z or R. This gives the worst-case bound in terms of nominal size.

**Step 9: Compare representations and hardware.**

If the goal is actual runtime, examine index overhead, cache, allocation, and I/O.

## 15. Common pitfalls

- **Equating nominal size with present element count.** An \(n\times m\) matrix has \(nm\) cells even with only z nonzero elements.
- **Calling every graph with few edges sparse without stating criteria.** Compare E against the \(\Theta(V^2)\) limit.
- **Confusing reachable states with expanded states.** The algorithm may stop before processing the entire reachable region.
- **Counting only states while ignoring transitions.** A state can have very many outgoing edges.
- **Using \(O(R)\) when each state has high cost.** Transition generation and processing costs must be added.
- **Assuming sparse representations are always faster.** Index, lookup, and cache costs can make them slower.
- **Ignoring input-reading cost.** Traversing a small component does not mean loading the entire file is free.
- **Using one run's state count as a worst-case bound.** Must take the maximum over all inputs of the corresponding size.
- **Confusing output-sensitive with average-case.** One depends on output size; the other depends on a probability distribution.
- **Failing to examine intermediate structures.** Sparse inputs can produce dense states or results.
- **Failing to state size units.** Vertex count, edge count, byte count, and state count are different quantities.
- **Forgetting auxiliary memory.** A marker table over the entire domain can cost \(O(S)\) even when visiting only R states.

## 16. Self-check exercises

### Exercise 1: Matrix density

A matrix has \(2000\) rows, \(3000\) columns, and \(12\,000\) nonzero elements. What is the density?

**Solution.**

Total number of positions is:

\[
2000\cdot3000=6\,000\,000.
\]

Density:

\[
\rho=\frac{12\,000}{6\,000\,000}=0.002=0.2\%.
\]

### Exercise 2: CSR memory

A matrix has \(n\) rows and \(z\) nonzero elements. Ignoring constant word sizes, what order is CSR memory?

**Solution.** CSR stores z values, z column indices, and \(n+1\) row pointers, so memory is:

\[
\Theta(n+z).
\]

### Exercise 3: BFS on the reachable region

A graph has \(V=10^6\), yet from the source only \(V_s=500\) vertices are reachable and a total of \(E_s=1200\) edges are scanned. What is the traversal cost of BFS using an adjacency list?

**Solution.**

\[
O(V_s+E_s)=O(500+1200).
\]

The cost of reading all data must be added if the graph has not been loaded or cannot be accessed directly.

### Exercise 4: Dynamic programming states

A DP table has \((n+1)(W+1)\) nominal states. A memoization approach computes only R states and examines A_R transitions. What is the general time bound if the local cost per state is O(1)?

**Solution.**

\[
O(R+A_R).
\]

If each state has a constant-bounded number of transitions, \(A_R=O(R)\) and time is \(O(R)\).

### Exercise 5: Miscounting states

A search algorithm stops as soon as it finds the target. The number of expanded states in the run is 100, yet 10,000 states are reachable. Can we say the entire reachable region has size 100?

**Solution.** No. 100 is the number of expanded states in that run. The reachable state set can be much larger.

### Exercise 6: When sparse representation does not win

An \(n\times n\) matrix has 90% nonzero elements. Why might CSR not save memory or time?

**Solution.** CSR must additionally store column indices and row pointers. At high density, the index portion can make memory larger than a dense matrix; indirect accesses and cache misses can also make time slower.

### Exercise 7: Output-sensitive

An algorithm lists every edge of a graph with E edges. Why can time not be less than \(\Omega(E)\) if all edges must be output?

**Solution.** Merely writing E edges already requires at least time proportional to the output size, yielding an \(\Omega(E)\) bound.

### Exercise 8: Worst-case bound in R

An algorithm has time \(O(R+A_R)\). To write a bound solely in terms of size n, what must be done?

**Solution.** One must find the maximum upper bound of R and A_R over all inputs of size n. If the reachable state count can equal the entire formal space, the bound in n must reflect that case.

### Exercise 9: Input cost

BFS visits only a small component, yet the program must sequentially read the entire edge file before starting. How can total time be described?

**Solution.** Separate the data-loading time \(O(V+E)\) from the component-traversal time \(O(V_s+E_s)\). Total time includes both parts.

## 17. Conclusion

Sparsity and actually reachable state counts help describe an algorithm's work closely aligned with data structures and execution paths. For matrices, the nonzero element count z can be much smaller than \(nm\). For graphs or state spaces, the number of reachable vertices and inspected transitions can be much smaller than the entire nominal domain.

A clear analysis must distinguish nominal size, representation size, reachable states, discovered states, expanded states, and examined transitions. When an algorithm exploits sparse structure, time can be expressed in terms of z, R, or A_R rather than only the maximum size.

However, the benefit depends on representation and operations. An algorithm scanning the entire matrix still costs \(O(nm)\); sparse structures have index and indirection costs; sparse inputs can produce dense states or results. Finally, bounds in terms of actual state counts do not replace worst-case bounds: one must determine the maximum values sparse parameters can attain over valid inputs.
