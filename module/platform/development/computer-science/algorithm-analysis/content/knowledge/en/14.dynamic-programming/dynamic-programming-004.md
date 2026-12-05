# Counting dependency graph edges when transition counts vary

In dynamic programming, a state is typically computed from a number of preceding states. The number of dependent states is not necessarily the same everywhere: some states only need one previous result, some need to combine dozens of results, and some have no predecessor states at all. If we simply multiply the number of states by the maximum number of transitions of a single state, we may obtain an overly loose bound. If we assume every state always has the same number of transitions, we may miss the worst case.

An accurate way to analyze this is to represent dependencies between states as a directed acyclic graph. Each vertex represents a dynamic programming state; each edge represents a dependency relation or a valid transition. When the number of incoming edges per vertex varies, the total number of transition operations processed equals the sum of the in-degrees of all vertices:

\[
E=\sum_{v\in\mathcal V}\deg^-(v).
\]

If each vertex and each edge is processed in constant time, the time to evaluate the entire dynamic programming solution is \(\Theta(V+E)\). This result accurately describes both sparse and dense graphs, while clarifying why the number of candidates checked when generating edges can make the actual running time larger than the number of valid edges.

## 1. Learning objectives

After this lesson, you can:

- Model dynamic programming states and dependency relations as a directed graph.
- Explain why the dependency graph usually must be a DAG to compute states in topological order.
- Distinguish the number of vertices, number of edges, in-degree, out-degree, and number of transitions examined at each state.
- Compute the total number of edges as the sum of in-degrees or the sum of out-degrees.
- Derive the \(\Theta(V+E)\) running time when each state and each edge is processed in constant time.
- Analyze cases with varying transition counts using the sum \(\sum_v k(v)\), instead of assuming a fixed number of transitions.
- Distinguish valid edges from transition candidates checked when constructing the graph.
- Compare adjacency list and adjacency matrix representations.
- Analyze memory for storing states, edge lists, and auxiliary data.
- Apply edge counting to counting paths in a DAG and longest increasing subsequence.
- Recognize the effects of duplicate edges, state/transition merging operations, and per-edge processing costs.

## 2. Dynamic programming states and dependency graphs

Dynamic programming divides a problem into smaller states. Each state stores the result of a subproblem; the current state is computed from the results of several dependent states.

We represent these relations by a directed graph:

\[
G=(\mathcal V,\mathcal E).
\]

Where:

- \(\mathcal V\) is the set of states to compute.
- \(\mathcal E\) is the set of dependency edges.
- \(V=|\mathcal V|\) is the number of states.
- \(E=|\mathcal E|\) is the number of represented dependency relations.

To keep edge orientation consistent throughout the lesson, we use the convention:

\[
u\to v
\]

meaning that state \(v\) needs the result of state \(u\). Therefore \(u\) must be computed before \(v\).

An edge can represent a valid transition from a predecessor state \(u\) to the current state \(v\). If several different choices use the same predecessor state, we need to determine whether they are a single dependency relation or multiple separate transitions; this issue will be analyzed in section 8.

### 2.1. Small example

Suppose there are five states \(s,a,b,c,d\) and the dependencies:

\[
s\to a,\quad s\to b,\quad
a\to c,\quad b\to c,
\]

\[
a\to d,\quad b\to d,\quad c\to d.
\]

The graph has:

\[
V=5,\qquad E=7.
\]

The in-degrees of the vertices are:

| State | Predecessor states | In-degree |
|---|---|---:|
| \(s\) | None | 0 |
| \(a\) | \(s\) | 1 |
| \(b\) | \(s\) | 1 |
| \(c\) | \(a,b\) | 2 |
| \(d\) | \(a,b,c\) | 3 |
| **Total** | | **7** |

We see that the number of dependencies per state varies. The sum of in-degrees still equals the total number of edges:

\[
0+1+1+2+3=7=E.
\]

### 2.2. Why must the graph be acyclic?

If state \(v\) depends on \(u\), we need to compute \(u\) before \(v\). If there is a cycle:

\[
v_1\to v_2\to\cdots\to v_k\to v_1,
\]

then each state in turn needs an uncomputed state within that same cycle. There is no topological order to compute the states sequentially under the standard rule.

Therefore, dynamic programming on a DAG suits problems whose dependency relations progress according to a clear decreasing or increasing order. For example, if each transition reduces the sum of indices, the number of remaining elements, or a non-negative measure, dependency cycles cannot appear.

If the graph has cycles, a different model is required, such as strongly connected components, dynamic programming on the condensation graph, or an iterative fixed-point algorithm; the direct topological evaluation of a DAG cannot be applied.

## 3. Counting transitions when dependency counts vary

For each state \(v\), let:

\[
k(v)=\deg^-(v)
\]

be the number of predecessor states that the formula for \(v\) needs to examine.

If a state has no predecessors, \(k(v)=0\). If it depends on three states, \(k(v)=3\). The total number of edges is:

\[
E=\sum_{v\in\mathcal V}k(v).
\]

This is the most important formula when transition counts vary.

### 3.1. From per-state transition counts to total edge count

Suppose there are \(V\) states. Instead of assuming every state has the same \(k\) transitions, we write them separately:

\[
k(v_1),k(v_2),\ldots,k(v_V).
\]

The total number of edge-processing steps is:

\[
E=k(v_1)+k(v_2)+\cdots+k(v_V).
\]

If each state takes \(O(1)\) time to initialize and each edge takes \(O(1)\) time to examine, the total time is:

\[
T(V,E)=O(V+E).
\]

The term \(V\) accounts for the cost of initializing and processing each state. The term \(E\) accounts for the cost of traversing and processing each dependency relation. If the algorithm actually must process every state and every edge, with each step's cost bounded below by a positive constant, the tight bound is \(\Theta(V+E)\).

### 3.2. Example where transition counts vary by state

Suppose there are six states with predecessor counts:

\[
k(v_1)=0,\quad k(v_2)=1,\quad k(v_3)=1,
\]

\[
k(v_4)=2,\quad k(v_5)=4,\quad k(v_6)=7.
\]

Then:

\[
E=0+1+1+2+4+7=15.
\]

If each state has a constant initialization and each edge is processed once, the total units of work are proportional to:

\[
V+E=6+15=21.
\]

A fixed transition count per state is not needed to compute the total.

### 3.3. Using average degree and maximum degree

The average in-degree is:

\[
\overline{k}=\frac EV.
\]

Therefore:

\[
E=V\overline{k}.
\]

If we know each state has at most \(K\) predecessors:

\[
k(v)\le K,
\]

then:

\[
E\le VK.
\]

It follows that:

\[
T(V,E)=O(V+VK)=O(V(1+K)).
\]

However, if we only know the maximum degree \(K\), the \(O(V+VK)\) bound can be loose. The average degree or the actual sum of degrees usually describes the cost more accurately. For instance, if one state has \(V-1\) predecessors while all remaining states have at most one predecessor, the total number of edges is still only \(O(V)\), not \(O(V^2)\).

## 4. Edge-counting theorem

**Proposition.** For a finite directed graph \(G=(\mathcal V,\mathcal E)\), the sum of the in-degrees of all vertices equals the number of edges:

\[
\boxed{\sum_{v\in\mathcal V}\deg^-(v)=E}.
\]

Similarly:

\[
\boxed{\sum_{v\in\mathcal V}\deg^+(v)=E}.
\]

**Explanation.** Each edge has exactly one tail and one head. When summing the in-degrees of all vertices, each edge is counted exactly once at its head. When summing the out-degrees, each edge is also counted exactly once at its tail.

The proposition does not require vertex degrees to be equal. It still holds when there are degree-0 vertices, high-degree vertices, or a highly skewed degree distribution.

### 4.1. Consequence for dynamic programming

If state \(v\) needs to combine results from all its predecessor states, the number of combining steps across all states is:

\[
\sum_{v\in\mathcal V}k(v)=E.
\]

If each combination takes \(O(1)\), the transition-traversal work is \(O(E)\). Adding the cost of processing states gives:

\[
T(V,E)=O(V+E).
\]

If every state must be initialized and every valid edge must be examined, the corresponding lower bound is \(\Omega(V+E)\). Thus:

\[
\boxed{T(V,E)=\Theta(V+E)}.
\]

This lower bound applies to general evaluation that must read every state and every relevant edge. If a problem has special structure allowing many dependencies to be skipped or the recurrence to be simplified, the reduced algorithm must be analyzed separately.

## 5. Evaluating dynamic programming in topological order

A DAG has a topological ordering such that for every edge \(u\to v\), vertex \(u\) appears before \(v\). Evaluating states in this order guarantees all predecessor values are ready when the current state needs to be computed.

Kahn's algorithm can be used to find a topological order:

1. Compute the in-degree of each vertex.
2. Push all vertices with in-degree 0 into a queue.
3. Pop a vertex and append it to the topological order.
4. For each outgoing edge from that vertex, decrement the target vertex's in-degree.
5. When a vertex's in-degree reaches 0, push it into the queue.
6. If all \(V\) vertices have been popped, the topological order is valid; otherwise, the graph contains a cycle.

### 5.1. Pseudocode for DP on a DAG

Suppose each edge \(u\to v\) has weight \(w(u,v)\), and we need to find the longest path from the sources to each vertex:

~~~text
for each vertex v:
    dp[v] = NEGATIVE_INFINITY

for each source s:
    dp[s] = 0

order = topological_sort(G)

for each vertex u in order:
    for each edge (u, v, weight) in outgoing[u]:
        if dp[u] is reachable:
            dp[v] = max(dp[v], dp[u] + weight)
~~~

Each vertex is initialized once. Each edge in the adjacency list is traversed once. Therefore:

\[
T(V,E)=O(V+E).
\]

Topological sorting also runs in \(O(V+E)\) time, so if the topological order must be computed in the same pipeline, the total time remains \(O(V+E)\).

### 5.2. A general recurrence

For each state \(v\), the recurrence can be written as:

\[
dp[v]=F_v\left(
\{dp[u]\mid (u,v)\in\mathcal E\}
\right).
\]

If \(F_v\) can be computed by iterating over each predecessor once, the total time is:

\[
T=
\sum_{v\in\mathcal V}O(1+k(v))
=
O(V+E).
\]

If the aggregation is sum, min, max, or a constant-time combining operation on machine integers, the \(O(1)\) per-edge time assumption is appropriate. For arbitrary-precision numbers, arithmetic cost must also be accounted for in terms of bit length.

## 6. Full example: counting paths in a DAG

Consider a DAG with five vertices:

\[
\mathcal V=\{s,a,b,c,d\}
\]

and seven edges:

\[
\mathcal E=\{
(s,a),(s,b),(a,c),(b,c),
(a,d),(b,d),(c,d)
\}.
\]

We want to count the number of paths from source \(s\) to each vertex.

Set:

\[
dp[s]=1
\]

and for every other vertex:

\[
dp[v]=\sum_{u:(u,v)\in\mathcal E}dp[u].
\]

In topological order \(s,a,b,c,d\):

- \(dp[s]=1\).
- \(dp[a]=dp[s]=1\).
- \(dp[b]=dp[s]=1\).
- \(dp[c]=dp[a]+dp[b]=2\).
- \(dp[d]=dp[a]+dp[b]+dp[c]=4\).

Summary table:

| Vertex | In-degree | Formula | Value |
|---|---:|---|---:|
| \(s\) | 0 | Source | 1 |
| \(a\) | 1 | \(dp[s]\) | 1 |
| \(b\) | 1 | \(dp[s]\) | 1 |
| \(c\) | 2 | \(dp[a]+dp[b]\) | 2 |
| \(d\) | 3 | \(dp[a]+dp[b]+dp[c]\) | 4 |

Total number of edges:

\[
E=1+1+2+3=7.
\]

We process five states and seven edges, so the time is:

\[
\Theta(V+E)=\Theta(5+7).
\]

As graph size grows, the general bound is \(\Theta(V+E)\), assuming each addition takes constant time.

### 6.1. The number of paths can be very large

A DAG can have a number of paths from source to target that grows exponentially with the number of vertices. However, the algorithm above does not enumerate individual paths. It only stores the count of paths to each state and adds predecessor values.

Hence the number of transitions remains \(E\), even though the values \(dp[v]\) can become very large. If the path count exceeds machine integer limits, addition is no longer \(O(1)\) in the bit model; the binary representation length of the numbers must be included.

## 7. Example: longest increasing subsequence and varying edge counts

Given the sequence:

\[
A=[3,1,2,5,4].
\]

Build one state for each position \(i\). There is an edge:

\[
j\to i
\]

when:

\[
j<i\quad\text{and}\quad A[j]<A[i].
\]

This edge represents that the element at position \(i\) can extend an increasing subsequence ending at \(j\).

Let \(dp[i]\) be the length of the longest increasing subsequence ending at position \(i\). Then:

\[
dp[i]=1+
\max\left(
\{dp[j]\mid j<i,\ A[j]<A[i]\}\cup\{0\}
\right).
\]

The predecessor counts of each state are:

| Position \(i\) | Value \(A[i]\) | Valid predecessors | \(k(i)\) |
|---:|---:|---|---:|
| 1 | 3 | None | 0 |
| 2 | 1 | None | 0 |
| 3 | 2 | 2 | 1 |
| 4 | 5 | 1, 2, 3 | 3 |
| 5 | 4 | 1, 2, 3 | 3 |

Thus:

\[
E=0+0+1+3+3=7.
\]

The DP values are:

\[
dp=[1,1,2,3,3].
\]

The length of the longest increasing subsequence is:

\[
\max_i dp[i]=3.
\]

### 7.1. General bounds

For a sequence of \(n\) elements, the number of states is:

\[
V=n.
\]

Each pair of indices \(j<i\) can form at most one edge, so:

\[
E\le\frac{n(n-1)}2=O(n^2).
\]

If the elements are strictly increasing, every pair \(j<i\) forms an edge and:

\[
E=\frac{n(n-1)}2=\Theta(n^2).
\]

If the sequence is strictly decreasing, there are no edges and \(E=0\).

If we already have the list of valid predecessors, evaluating DP along that list takes:

\[
O(n+E).
\]

However, the common implementation uses two loops to check every pair \(j<i\). This method inspects:

\[
C=\frac{n(n-1)}2
\]

candidates, regardless of how many edges are valid. Thus the time of that implementation is \(\Theta(n^2)\), even when the actual dependency graph is very sparse.

This is an important distinction between the number of valid edges \(E\) and the number of checked transition candidates \(C\).

## 8. Valid edges and transition candidates

In practical algorithms, edges are often not given upfront. The program must generate or check possibilities to determine which transitions are valid.

Let:

- \(E\): number of valid edges retained in the graph.
- \(C\): total number of transition candidates checked.
- \(c_{\mathrm{check}}\): cost to check one candidate.
- \(c_{\mathrm{edge}}\): cost to process one valid edge.

If the algorithm checks \(C\) candidates and then processes \(E\) edges, the running time has the form:

\[
T=O(V+C c_{\mathrm{check}}+E c_{\mathrm{edge}}).
\]

When both costs are constant:

\[
T=O(V+C+E).
\]

Since \(E\le C\) if each edge is produced from at least one candidate and each candidate produces at most one edge, we often write simply:

\[
T=O(V+C).
\]

### 8.1. Example of scanning all pairs

In the longest increasing subsequence problem, the implementation:

~~~text
for i = 1 to n:
    dp[i] = 1
    for j = 1 to i - 1:
        if A[j] < A[i]:
            dp[i] = max(dp[i], dp[j] + 1)
~~~

examines every pair \(j<i\). Even when a pair does not form an edge because the value condition is false, the program still has to read and compare it.

Therefore:

\[
C=\sum_{i=1}^{n}(i-1)=\frac{n(n-1)}2.
\]

The time is:

\[
\Theta(n^2).
\]

We must not conclude this algorithm runs in \(O(n+E)\) just because the dependency graph has \(E\) edges. Edge generation itself consumed \(O(C)\).

### 8.2. When is \(O(V+E)\) achieved?

The \(O(V+E)\) bound is achieved when:

- The graph is given as an edge list or adjacency list; or
- Valid transitions can be enumerated directly without scanning a much larger candidate set; and
- Each state and each edge is processed a constant number of times.

If there is no way to enumerate directly, we must analyze the cost of finding valid predecessors. It may require data structures, sorting, search trees, or another optimized algorithm. The time bound may then be \(O(n\log n)\), \(O(n\sqrt n)\), or another form depending on the problem.

## 9. Sparse and dense graphs

A sparse graph has a number of edges close to linear in the number of vertices. A dense graph has a number of edges close to quadratic in the number of vertices.

| Type of simple directed acyclic graph | Number of edges | Edge-based DP time |
|---|---:|---:|
| Sparse, each vertex has average in-degree \(O(1)\) | \(O(V)\) | \(O(V)\) |
| Average degree \(O(\log V)\) | \(O(V\log V)\) | \(O(V\log V)\) |
| Dense, many vertex pairs related | \(\Theta(V^2)\) | \(\Theta(V^2)\) |

For a simple DAG without parallel edges, the maximum number of edges is:

\[
E\le\frac{V(V-1)}2.
\]

This bound is achieved when vertices are ordered and there is an edge from every earlier vertex to every later vertex.

Consequently, an \(O(V+E)\) algorithm can be linear on sparse graphs while still being quadratic on dense DAGs. This is not a contradiction: running time depends on the size of the dependency representation.

### 9.1. Do not use maximum degree instead of sum of degrees

Suppose there are \(V\) vertices, one vertex has in-degree \(V-1\), and the remaining vertices have in-degree at most 1. Then:

\[
E\le(V-1)+(V-1)=O(V).
\]

The maximum degree is \(\Theta(V)\), yet the total number of edges is only \(O(V)\). The bound \(O(V\cdot\Delta)\), where \(\Delta\) is the maximum degree, gives \(O(V^2)\), which is overly loose in this example.

The more accurate counting method is to sum individual degrees:

\[
E=\sum_{v\in\mathcal V}k(v).
\]

## 10. Graph representations and memory cost

How the graph is stored affects both memory and traversal time.

### 10.1. Adjacency list

For each vertex, store a list of adjacent vertices. The total number of entries across the lists equals \(E\), so:

\[
S_{\mathrm{adj}}=O(V+E).
\]

Advantages:

- Traverses outgoing or incoming edges in time proportional to the degree if an adjacency list in the corresponding direction is stored. To traverse predecessors efficiently, one must store incoming edge lists or build a reversed edge list.
- Suitable for sparse graphs.
- Total time to traverse all edges is \(O(E)\).

### 10.2. Adjacency matrix

Uses a \(V\times V\) matrix where each cell indicates whether an edge exists. Memory is:

\[
S_{\mathrm{matrix}}=\Theta(V^2).
\]

If we scan an entire row to find outgoing edges, each vertex may take \(O(V)\) time, totaling \(O(V^2)\), even when the graph has very few edges.

An adjacency matrix is suitable when the graph is dense or when fast existence checks between two arbitrary vertices are needed. For sparse graphs, an adjacency list is usually more economical.

### 10.3. Storing only DP values and generating edges on the fly

It is not always necessary to store the entire graph. We can generate the predecessors of state \(v\) when computing that state.

In that case, memory may only require:

\[
O(V)
\]

for the DP table and auxiliary structures, but the time to generate edges must still be counted. If generating predecessors scans \(C\) candidates, the time is \(O(V+C)\), not automatically \(O(V+E)\).

## 11. Duplicate edges and how transitions are defined

A dependency graph can be interpreted in two ways.

**Simple graph:** stores only one edge \(u\to v\) if \(v\) needs the value of \(u\), regardless of how many choices lead to the same pair of states.

**Transition multigraph:** each individual choice or action is stored as an edge, even when two transitions share the same start and end vertices.

For example, from state \(u\) to \(v\) there may be two different operations with costs 3 and 5, respectively. If the DP recurrence must consider both options, two parallel transitions may need to be kept.

In that case \(E\) must be understood as the number of transitions processed, not merely the number of distinct state pairs.

If two options are equivalent and can be merged without changing the result, we can collapse them into a single dependency relation. However, the merging step also has a cost and must be included in the analysis.

### 11.1. Avoiding unintended double counting

When a state is generated from multiple branches, we must determine:

- Are they the exact same DP state?
- Do the transitions have different weights or actions?
- Can the transitions be combined into one aggregate operation?
- Does the memoization table prevent recomputing the same state?

Without distinguishing these clearly, one may count function calls instead of states, or overlook transitions that actually have to be processed.

## 12. Per-edge cost is not necessarily uniform

The formula \(\Theta(V+E)\) assumes each edge is processed in constant time. In some problems, each transition requires a more complex operation.

Let \(c(v)\) be the cost of processing state \(v\) itself, and \(c(u,v)\) be the cost of processing edge \(u\to v\). The total cost has the form:

\[
T=
\Theta\left(
\sum_{v\in\mathcal V}c(v)
+
\sum_{(u,v)\in\mathcal E}c(u,v)
\right).
\]

If all \(c(v)=O(1)\) and all \(c(u,v)=O(1)\), we obtain \(O(V+E)\).

If each edge needs to compare two strings of length \(L\), the edge cost can be \(O(L)\), leading to:

\[
O(V+EL).
\]

If each state needs to sort a list of \(k(v)\) predecessors, the cost can be:

\[
\sum_{v\in\mathcal V}O(k(v)\log k(v)),
\]

instead of just \(O(E)\).

Therefore, counting edges is an important step, though not the entire analysis. One must multiply the number of processing steps by the cost of each step.

## 13. Memoized recursion and the state graph

A recursive formula may call the same state many times. Without memoization, the number of calls can be far larger than the number of distinct states.

Let:

- \(V_r\): number of distinct states actually visited.
- \(E_r\): number of transitions examined within those states.

With memoization, each state is computed only once. If each transition is processed once inside each memoized state, the time is:

\[
O(V_r+E_r)
\]

plus the cost of generating transitions.

Without memoization, a state can be recomputed along many paths in the call tree. In that case, the number of calls \(R\) can be much larger than \(V_r\), and analyzing only by the edge count of the state graph is insufficient to describe actual running time.

### 13.1. Distinguishing three sizes

| Quantity | Meaning |
|---|---|
| \(R\) | Total number of function calls in the recursion tree |
| \(V_r\) | Number of distinct states visited |
| \(E_r\) | Number of transitions between states processed |

Memoization typically turns computation over a call tree into a single-pass traversal of the state graph. However, if enumerating transitions still scans many invalid candidates, the candidate cost must still be counted separately.

## 14. Lower bounds and interpreting results

If the graph is given explicitly as an edge list, an algorithm that must read the entire list takes at least:

\[
\Omega(V+E)
\]

in a model where each vertex or edge occupies one input unit.

Topological evaluation and DP computation traverse each vertex and each edge a constant number of times, achieving:

\[
O(V+E).
\]

Combining both sides, when the entire graph must be processed:

\[
\boxed{T(V,E)=\Theta(V+E)}.
\]

However, if the graph is not given explicitly, or the algorithm can deduce the answer without reading every edge, the \(\Omega(E)\) lower bound does not necessarily apply. One must specify the input and output requirements before claiming a tight bound.

### 14.1. Reporting in terms of states and edges

Instead of immediately writing \(O(n^2)\), keep the result:

\[
O(V+E).
\]

Then use the problem structure to bound \(V\) and \(E\) in terms of input size \(n\).

For example:

- If \(V=n\) and \(E=O(n)\), the time is \(O(n)\).
- If \(V=n\) and \(E=O(n\log n)\), the time is \(O(n\log n)\).
- If \(V=n\) and \(E=\Theta(n^2)\), the time is \(\Theta(n^2)\).

Expressing the bound as \(O(V+E)\) preserves information about graph sparsity and is often more informative than a bound in terms of \(n\) alone.

## 15. Procedure for analyzing a DP problem with varying transition counts

The following procedure can be applied:

1. **Identify states.** Each vertex represents a subproblem or a configuration whose result must be stored.
2. **Determine dependency direction.** Use edge \(u\to v\) when \(v\) needs the value of \(u\).
3. **Prove acyclicity.** Find an ordering or decreasing quantity to guarantee a topological order exists.
4. **Count states.** Compute \(V\), counting only states actually needed or visited under the stated model.
5. **Count predecessors per state.** Denote that count as \(k(v)\).
6. **Sum the edges.** Use \(E=\sum_v k(v)\).
7. **Separate edge generation from edge processing.** Count the number of candidates \(C\) if the algorithm must test possible transitions.
8. **Determine per-state and per-edge cost.** Do not assume every combining operation is constant-time.
9. **Specify the representation.** Adjacency list, adjacency matrix, or on-the-fly edge generation will affect time and memory.
10. **Check memoization.** Distinguish distinct states from recursive calls.
11. **Compute total time.** Use \(O(V+E)\) when each vertex and edge is processed in constant time, or the detailed sum of costs otherwise.
12. **Reduce in terms of input size.** Only substitute \(V,E\) with functions of \(n\) after proving the bounds.

## 16. Common mistakes

- **Assuming every state has the same number of transitions.** Predecessor counts can vary from 0 to thousands.
- **Multiplying the number of states by the maximum degree and treating it as tight.** The actual degree sum can be much smaller.
- **Forgetting the degree-sum formula.** Both the sum of in-degrees and the sum of out-degrees equal \(E\).
- **Confusing the number of edges with the number of paths.** A DAG can have very many paths yet only a few edges.
- **Counting valid edges while ignoring checked candidates.** Finding edges can cost more than traversing them.
- **Using an adjacency matrix but reporting \(O(V+E)\).** Scanning a matrix typically takes \(O(V^2)\).
- **Failing to prove the graph is a DAG.** A topological order only exists when there are no cycles.
- **Double-counting duplicate states.** One must determine whether memoization guarantees each state is computed once.
- **Ignoring parallel edges.** Multiple choices from the same start state to the same end state may need to be processed separately.
- **Assuming every edge takes \(O(1)\).** String comparisons, big integers, or complex merges can increase the cost.
- **Equating DP memory with graph memory.** The value table may take \(O(V)\), whereas an edge list needs \(O(V+E)\).
- **Claiming an \(\Omega(E)\) lower bound without checking the input representation.** If edges are not given explicitly, re-analysis is required.

## 17. Self-check exercises

### Exercise 1: Computing edge count from in-degrees

A DAG has six vertices with in-degrees:

\[
0,1,2,2,4,5.
\]

Compute the number of edges.

**Solution.**

\[
E=0+1+2+2+4+5=14.
\]

### Exercise 2: Time bound

A DP algorithm processes \(V\) states. Each state is initialized in \(O(1)\), and each dependency edge is processed exactly once in \(O(1)\). State the running time.

**Solution.** Total initialization work is \(O(V)\), and total edge-processing work is \(O(E)\). Therefore:

\[
T(V,E)=O(V+E).
\]

If every state and edge must be read, the bound is \(\Theta(V+E)\).

### Exercise 3: Maximum degree and sum of degrees

There are \(V\) vertices. One vertex has in-degree \(V-1\), and the remaining vertices have in-degree at most 1. Can the bound \(O(V\Delta)\), where \(\Delta\) is the maximum degree, be loose?

**Solution.** Yes. \(\Delta=V-1\) so this bound is \(O(V^2)\). However, the sum of in-degrees does not exceed \((V-1)+(V-1)=2V-2\), so \(E=O(V)\). The edge-sum bound is \(O(V+E)=O(V)\), which is tighter.

### Exercise 4: Edges and candidates

An algorithm checks every pair of indices \(j<i\) to decide whether to create edge \(j\to i\). Can we conclude the time is \(O(V+E)\) if the number of valid edges is very small?

**Solution.** No. The algorithm still checks \(V(V-1)/2\) pairs. The number of candidates is \(C=\Theta(V^2)\), so the checking time is \(\Theta(V^2)\), even if \(E\) might be 0.

### Exercise 5: Dense graph

A simple DAG has \(V\) vertices and \(\Theta(V^2)\) edges. What is the running time of an algorithm that visits each vertex and edge exactly once?

**Solution.**

\[
T(V,E)=\Theta(V+E)=\Theta(V^2).
\]

The dense graph causes the number of edges to dominate.

### Exercise 6: Counting paths

In the DAG from section 6, how many paths are there from \(s\) to \(d\)?

**Solution.** We have \(dp[a]=1\), \(dp[b]=1\), \(dp[c]=2\). Therefore:

\[
dp[d]=dp[a]+dp[b]+dp[c]=1+1+2=4.
\]

The algorithm only processes seven edges to compute the value 4; it does not need to enumerate individual paths.

### Exercise 7: Non-constant per-edge cost

A DP has \(V\) states and \(E\) edges. Each edge needs to compare two strings of length at most \(L\). Give the time bound if each comparison takes \(O(L)\).

**Solution.** State cost is \(O(V)\). Edge-processing cost is \(O(EL)\). Total:

\[
T=O(V+EL).
\]

The factor \(L\) cannot be dropped if the comparison is not constant-time.

## 18. Conclusion

When transition counts of dynamic programming states vary, total work must be computed as the sum of actual dependencies. Representing states as DAG vertices and transitions as edges gives the formula:

\[
E=\sum_{v\in\mathcal V}\deg^-(v)
=\sum_{v\in\mathcal V}\deg^+(v).
\]

If each state and each edge is processed in constant time, and edges are already provided or directly enumerated, the time to evaluate DP in topological order is \(\Theta(V+E)\). This bound captures both sparse and dense graphs without needing to assume equal transition counts.

When analyzing a practical implementation, separate the number of valid edges \(E\) from the number of candidates \(C\) checked to generate edges. A graph with few edges can still require quadratic time if the program scans all pairs of states. Also account separately for per-edge cost, graph representation memory, state memoization, and the DAG condition. Counting states, edges, and candidates properly keeps complexity conclusions aligned with the work the algorithm actually performs.
