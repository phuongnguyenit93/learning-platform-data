# Floyd-Warshall and three nested vertex loops

Floyd–Warshall is a dynamic programming algorithm used to find shortest paths between all pairs of vertices in a weighted graph. The algorithm represents state using a distance matrix and successively allows each vertex to become an intermediate vertex on the path. Organizing three nested loops over the number of vertices directly expresses the ordering of the dynamic programming states.

The algorithm takes \(\Theta(n^3)\) time and uses \(\Theta(n^2)\) memory for the matrix, where \(n\) is the number of vertices. It handles negative-weight edges if the graph contains no negative cycles. In addition to distances, a next-vertex matrix can be stored to reconstruct specific paths.

This lesson derives the transition formula, explains why the loop over the intermediate vertex must be outermost, proves correctness using an invariant, analyzes the operation count in terms of graph size, and presents important edge cases in implementation.

## 1. Learning Objectives

After this lesson, you can:

- State the all-pairs shortest paths problem.
- Initialize the distance matrix from an edge list or an adjacency matrix.
- Define the state in terms of the set of allowed intermediate vertices.
- Derive the Floyd–Warshall transition formula.
- Write the three loops in the correct order and explain the role of each index.
- Prove the algorithm's correctness using an invariant over the number of intermediate vertices.
- Analyze the \(\Theta(n^3)\) time and \(\Theta(n^2)\) space complexity.
- Distinguish between a graph with negative edges and a graph with negative cycles.
- Recognize and detect negative cycles using the matrix diagonal.
- Reconstruct paths using the next-vertex matrix.
- Avoid bugs when using infinity values, bounded integers, and loop ordering.

## 2. The All-Pairs Shortest Paths Problem

Given a weighted graph:

\[
G=(V,E),
\]

where \(V\) is the vertex set, \(E\) is the edge set, and each edge has a weight. Let:

\[
n=|V|,\qquad m=|E|.
\]

For each pair of vertices \(i,j\), we want to find the minimum total weight of a path from \(i\) to \(j\).

Denote the shortest-path distance by:

\[
\delta(i,j).
\]

If there is no path from \(i\) to \(j\), we adopt the convention:

\[
\delta(i,j)=+\infty.
\]

If \(i=j\) and there is no negative cycle reducing the cost infinitely, the distance is 0 because the empty path has weight 0.

Floyd–Warshall solves all \(n^2\) pairs of vertices in a single run. The output is the matrix:

\[
D[i][j]=\delta(i,j).
\]

The algorithm works with directed or undirected graphs. For an undirected graph, each edge \(\{u,v\}\) is treated as two directed arcs \(u\to v\) and \(v\to u\) with the same weight.

### 2.1. Example of the Need for All-Pairs Paths

In a transportation network, we may need the shortest travel cost between every pair of cities to:

- Quickly look up many source and destination queries.
- Compute travel costs between points in a workflow.
- Identify disconnected pairs of vertices.
- Analyze proximity between nodes in the network.
- Detect cycles with negative total weight when the model allows negative weights.

If only paths from a single source to other vertices are needed, a single-source shortest path algorithm may be more suitable. Floyd–Warshall is especially convenient when the entire distance matrix is needed or the graph has a moderate number of vertices and a matrix representation is appropriate.

## 3. Dynamic Programming Idea: Restricting Intermediate Vertices

The core idea of Floyd–Warshall is to build the solution by the set of vertices allowed to appear inside a path.

Number the vertices from 0 to \(n-1\). For \(k\) from 0 to \(n\), define:

\[
D^{(k)}[i][j]
\]

as the length of the shortest path from \(i\) to \(j\), subject to the condition that every intermediate vertex on the path can only be taken from the set:

\[
\{0,1,\ldots,k-1\}.
\]

The start vertex \(i\) and end vertex \(j\) are still allowed to be any vertices. The restriction applies only to vertices lying in the middle of the path.

### 3.1. Initial State

When \(k=0\), no intermediate vertices may be used. Therefore, a valid path can only be:

- A direct path from \(i\) to \(j\) if an edge exists.
- The empty path if \(i=j\).
- No path if there is no direct edge and \(i\ne j\).

Hence:

\[
D^{(0)}[i][j]=
\begin{cases}
0 & \text{if } i=j,\\
w(i,j) & \text{if there is a direct edge } i\to j,\\
+\infty & \text{if there is no direct edge.}
\end{cases}
\]

If there are multiple parallel edges from \(i\) to \(j\), the smallest weight must be taken:

\[
D^{(0)}[i][j]=\min_{e:i\to j}w(e).
\]

If there is a self-loop \(i\to i\) with negative weight, the negative value smaller than 0 must be kept for the diagonal entry; the general initialization is to start with 0 and then take the min with every input edge, including self-loops.

Pseudocode for initializing the distance matrix and the next-vertex matrix:

~~~text
initialize(n, edges, directed):
    for i = 0 to n - 1:
        for j = 0 to n - 1:
            D[i][j] = INF
            next[i][j] = NIL

        D[i][i] = 0
        next[i][i] = i

    for each edge (u, v, w) in edges:
        if w < D[u][v]:
            D[u][v] = w
            next[u][v] = v

        if not directed and w < D[v][u]:
            D[v][u] = w
            next[v][u] = u

    return D, next
~~~

Comparing against the current value handles parallel edges correctly. For a negative self-loop, the negative weight is smaller than 0, so it replaces the empty-path value on the diagonal and leaves a sign of a negative cycle.

### 3.2. Step of Adding One Intermediate Vertex

Suppose \(D^{(k)}\) is already known, that is, the optimal distances when only intermediate vertices from 0 to \(k-1\) are allowed.

When allowing vertex \(k\) in addition, a shortest path from \(i\) to \(j\) falls into one of two cases:

1. The path does not use \(k\) as an intermediate vertex. In that case, the best cost remains \(D^{(k)}[i][j]\).
2. The path uses \(k\). In that case, we can split the path into a segment from \(i\) to \(k\) and a segment from \(k\) to \(j\). Both segments only need to use intermediate vertices in 0 to \(k-1\).

The best cost of the second case is:

\[
D^{(k)}[i][k]+D^{(k)}[k][j].
\]

We choose the smaller option:

\[
\boxed{
D^{(k+1)}[i][j]
=
\min\left(
D^{(k)}[i][j],
D^{(k)}[i][k]+D^{(k)}[k][j]
\right)
}
\]

This is the transition formula of Floyd–Warshall with 0-based indexing.

### 3.3. Why Is It Only Necessary to Consider Passing Through \(k\) Once in the Formula?

Under the assumption of no negative cycles, a shortest path can be chosen so that it does not repeat vertices. If the path passes through \(k\), we split at the occurrence of \(k\) into two segments. The intermediate vertices in each segment all belong to the set allowed in the previous stage.

If there is a negative cycle, one can traverse that cycle multiple times to make the total weight decrease forever; in that case, no finite shortest distance exists for some pairs. The algorithm can still detect this sign, but it cannot turn an unbounded-below value into a valid finite distance.

## 4. Three Loops Over the Number of Vertices

The transition formula has three indices:

- \(k\): the newly allowed intermediate vertex.
- \(i\): the start vertex.
- \(j\): the destination vertex.

Since each stage \(k\) updates every pair \((i,j)\), the algorithm has three nested loops.

~~~text
floyd_warshall(D, n):
    for k = 0 to n - 1:
        for i = 0 to n - 1:
            for j = 0 to n - 1:
                if D[i][k] != INF and D[k][j] != INF:
                    candidate = D[i][k] + D[k][j]

                    if candidate < D[i][j]:
                        D[i][j] = candidate

    return D
~~~

The pseudocode above assumes the matrix has been initialized properly. Indices start from 0, so stage \(k\) successively allows vertices 0, 1, ..., \(n-1\) as intermediate vertices.

### 4.1. Role of the Outermost Loop

The loop over \(k\) must enclose the two loops \(i,j\). At the start of a stage \(k\), the matrix represents paths using only intermediate vertices processed previously.

In this stage, the algorithm checks whether it is better to concatenate the path \(i\to k\) with the path \(k\to j\).

After completing all pairs \((i,j)\), the matrix reflects allowing vertex \(k\) as an intermediate vertex. Only in the next stage may vertex \(k+1\) be added.

If \(i\) or \(j\) is placed in the outermost loop instead of \(k\), we no longer execute the state layers sequentially according to the proven transition formula. A different loop order might require a different proof and update rule; one cannot arbitrarily swap the three loops and assume the algorithm remains correct.

### 4.2. Why Can We Update Directly in a Single Matrix?

The theoretical formula uses two consecutive matrices \(D^{(k)}\) and \(D^{(k+1)}\). In implementation, we usually use only one matrix \(D\) and update it in place.

During stage \(k\), the values \(D[i][k]\) and \(D[k][j]\) act as already known path segments. If there is no negative cycle, updating according to the formula does not cause a better path to need to repeat vertex \(k\) to keep decreasing distances within the same stage. Therefore, updating in place gives the same result as using two matrices per state layer.

This also explains why the condition of having no negative cycles is important for the finite-distance interpretation.

## 5. Step-by-Step Example

Consider a directed graph with three vertices \(0,1,2\) and edges:

\[
0\to1:4,\qquad
1\to2:2,\qquad
0\to2:11,\qquad
2\to0:3.
\]

There is no direct edge from 1 to 0 or from 2 to 1.

### 5.1. Initial Matrix

Let \(INF\) denote the symbol for no direct path. The initial matrix:

\[
D^{(0)}=
\begin{bmatrix}
0 & 4 & 11\\
INF & 0 & 2\\
3 & INF & 0
\end{bmatrix}.
\]

The diagonal entries are 0 because the empty path from a vertex to itself has weight 0.

### 5.2. Allowing Vertex 0 as an Intermediate Vertex

When \(k=0\), check whether going from \(i\) to 0 and then from 0 to \(j\) is better than the current path.

For example, the path \(2\to0\to1\) has cost:

\[
3+4=7.
\]

Previously there was no direct path from 2 to 1, so:

\[
D[2][1]=7.
\]

The matrix after this stage:

\[
D^{(1)}=
\begin{bmatrix}
0 & 4 & 11\\
INF & 0 & 2\\
3 & 7 & 0
\end{bmatrix}.
\]

### 5.3. Allowing Vertex 1 as an Intermediate Vertex

When \(k=1\), the path from 0 to 2 can go through 1:

\[
0\to1\to2.
\]

Cost:

\[
4+2=6.
\]

Since \(6<11\), update:

\[
D[0][2]=6.
\]

Matrix:

\[
D^{(2)}=
\begin{bmatrix}
0 & 4 & 6\\
INF & 0 & 2\\
3 & 7 & 0
\end{bmatrix}.
\]

### 5.4. Allowing Vertex 2 as an Intermediate Vertex

When \(k=2\), the path from 1 to 0 can go through 2:

\[
1\to2\to0.
\]

Cost:

\[
2+3=5.
\]

Therefore:

\[
D[1][0]=5.
\]

Final matrix:

\[
D^{(3)}=
\begin{bmatrix}
0 & 4 & 6\\
5 & 0 & 2\\
3 & 7 & 0
\end{bmatrix}.
\]

### 5.5. Reading the Results

- The distance from 0 to 2 is 6, via 1.
- The distance from 1 to 0 is 5, via 2.
- The distance from 2 to 1 is 7, via 0.
- All pairs of vertices are connected along directed paths in this example graph.

The example shows that a shortest path may not be a direct edge. The algorithm gradually discovers composite paths built from already known segments.

## 6. Correctness Proof by Invariant

We prove this by induction on the number of allowed intermediate vertices.

**Invariant:** After completing stage \(k\), for every pair \(i,j\), the value \(D[i][j]\) is the length of the shortest path from \(i\) to \(j\) whose intermediate vertices all belong to the set \(\{0,1,\ldots,k\}\), assuming there is no negative cycle that can decrease the distance infinitely.

### 6.1. Base Case

Before processing any intermediate vertex, the matrix contains:

- 0 on the diagonal.
- The smallest direct edge weight at pairs that have an edge.
- \(INF\) if there is no direct edge.

Those are precisely the shortest paths when no intermediate vertices are allowed. The invariant holds at the initial state.

### 6.2. Inductive Step

Suppose the invariant holds after vertices 0 to \(k-1\) have been allowed. Consider a pair \(i,j\) when adding vertex \(k\).

A valid path after adding \(k\) might not use \(k\) as an intermediate vertex. In that case, the best path is already represented by \(D[i][j]\) before the update.

If the path uses \(k\), we split it at \(k\) into two segments:

\[
i\leadsto k,\qquad k\leadsto j.
\]

All intermediate vertices in both segments belong to the set 0 to \(k-1\). By the inductive hypothesis, the optimal costs of the two segments are \(D[i][k]\) and \(D[k][j]\), respectively.

Therefore, the best path in the case that passes through \(k\) has cost:

\[
D[i][k]+D[k][j].
\]

Taking the min between the case not passing through \(k\) and the case passing through \(k\) is exactly the transition formula. Thus the invariant continues to hold after stage \(k\).

### 6.3. Termination

After processing all \(n\) vertices, every vertex is allowed as an intermediate vertex. Every path in the graph uses only vertices belonging to that set.

Since the invariant holds at the final stage:

\[
D[i][j]=\delta(i,j)
\]

for all pairs of vertices with finite shortest-path distances. If a negative cycle exists that can be reached and exited in the corresponding journey, the notion of shortest-path distance is no longer a finite number; that case is analyzed separately in a later section.

## 7. Time Analysis of the Three Loops

Let \(n\) be the number of vertices.

The outermost loop runs \(n\) times. For each value of \(k\), the \(i\) loop runs \(n\) times. For each pair \((k,i)\), the \(j\) loop runs \(n\) times.

The total number of index-triple checks is:

\[
n\cdot n\cdot n=n^3.
\]

Each iteration performs only a constant number of operations:

- Checking whether two distances are finite.
- Adding two distances.
- Comparing the candidate with the current distance.
- Possibly updating one matrix cell.

Therefore, the time of the loop part is:

\[
\boxed{T(n)=\Theta(n^3)}.
\]

This is a tight bound because the standard algorithm executes all three loops across every triple \((k,i,j)\), regardless of whether the graph has few or many edges.

### 7.1. Initialization Cost

If the input is an edge list, we initialize an \(n\times n\) matrix and then scan \(m\) edges to update the minimum weights. Cost:

\[
O(n^2+m).
\]

If the input is already an adjacency matrix, normalizing the matrix typically takes \(O(n^2)\).

The total time remains:

\[
O(n^3+n^2+m)=O(n^3)
\]

for simple graphs with \(m=O(n^2)\) and sufficiently large \(n\).

### 7.2. Why Does the Number of Edges Not Appear in the Loop Part?

Floyd–Warshall uses a distance matrix and checks every pair of vertices through each intermediate vertex. The loop part does not directly iterate over edges in an adjacency list.

Therefore, the main running time depends on \(n\), not directly on \(m\). A sparse graph still requires about \(n^3\) triple checks if standard Floyd–Warshall is used.

This is why other algorithms should be considered when the graph has very many vertices but few edges.

## 8. Space Analysis

The distance matrix has \(n\) rows and \(n\) columns:

\[
n^2
\]

memory cells. Each cell stores a weight or the value \(INF\).

The algorithm updates the matrix in place, needing only a few extra variables such as \(i,j,k\) and the candidate value. Therefore:

- Memory for the distance matrix: \(\Theta(n^2)\).
- Auxiliary memory outside the matrix: \(O(1)\) for the iterative version that does not store paths.

The total memory of this implementation is:

\[
\boxed{S(n)=\Theta(n^2)}.
\]

If an additional next-vertex matrix or predecessor matrix is stored to reconstruct paths, an extra \(O(n^2)\) cells are needed. The overall order remains \(\Theta(n^2)\), though the memory constant increases.

### 8.1. Scale Example

If there are \(n=1000\) vertices, the matrix contains:

\[
1000^2=1\,000\,000
\]

cells. With each cell using 8 bytes, the matrix alone takes about 8 MB in decimal units, excluding auxiliary data structures and extra matrices.

If the number of vertices increases to 10,000, the number of cells increases to 100 million. Memory grows quadratically with the number of vertices, so memory limits can become a bottleneck even before running time.

## 9. Graphs with Negative Weights

Floyd–Warshall can handle negative-weight edges. The transition formula does not require all edges to be non-negative.

Example:

\[
A\to B: 5,\qquad
B\to C: -3,\qquad
A\to C: 7.
\]

The direct path from A to C has cost 7. The path via B has cost:

\[
5+(-3)=2.
\]

The algorithm updates the distance from A to C to 2.

### 9.1. Negative Edges and Negative Cycles Are Different

- **Negative edge:** an individual edge with weight less than 0.
- **Negative cycle:** a closed cycle with total weight less than 0.

Having negative edges does not imply having negative cycles. If there are no negative cycles, shortest paths between relevant pairs can still be determined.

### 9.2. Detecting Negative Cycles

After running Floyd–Warshall, if there is a vertex \(v\) satisfying:

\[
D[v][v]<0,
\]

then there exists a negative cycle going from \(v\) back to \(v\).

In a graph without negative cycles, the final diagonal must be 0 if there are no negative self-loops.

If there is a negative cycle, traversing that cycle multiple times makes the total weight decrease forever. No finite shortest-path value exists for pairs that can reach the cycle and continue from the cycle to the destination.

### 9.3. Effect of Negative Cycles on Other Pairs

A negative cycle makes the distance from \(i\) to \(j\) unbounded below only if:

- There is a path from \(i\) to a vertex of the negative cycle.
- There is a path from the negative cycle to \(j\).

Therefore, not every pair of vertices in the graph is affected by a negative cycle located in a region unreachable from them.

Standard Floyd–Warshall can detect vertices lying on a negative cycle via negative diagonal entries. To classify all affected pairs, additional reachability information can be used: a pair \((i,j)\) is affected if there exists \(v\) with \(D[v][v]<0\) such that \(i\) can reach \(v\) and \(v\) can reach \(j\).

## 10. Reconstructing Concrete Paths

The distance matrix only gives path lengths. In many applications, we also need to know the vertices to traverse.

We can store a next matrix, where:

\[
next[i][j]
\]

is the next vertex to visit after \(i\) on a shortest path from \(i\) to \(j\).

### 10.1. Initializing the next Matrix

- If there is a direct edge \(i\to j\), set \(next[i][j]=j\).
- If there is no direct path, set \(next[i][j]=NIL\).
- One can set \(next[i][i]=i\) to represent the empty path, but when tracing back, the case \(i=j\) must be handled separately.

If there are multiple parallel edges, set next only according to the minimum-weight edge kept in the distance matrix.

### 10.2. Updating When a Better Path Is Found

When a path through \(k\) is better than the current path:

\[
D[i][k]+D[k][j]<D[i][j],
\]

we update:

\[
D[i][j]\leftarrow D[i][k]+D[k][j],
\]

and:

\[
next[i][j]\leftarrow next[i][k].
\]

Reason: the new path starts with the segment from \(i\) to \(k\), so the first step from \(i\) is also the first step of the shortest path from \(i\) to \(k\).

Pseudocode:

~~~text
if D[i][k] != INF and D[k][j] != INF:
    candidate = D[i][k] + D[k][j]

    if candidate < D[i][j]:
        D[i][j] = candidate
        next[i][j] = next[i][k]
~~~

### 10.3. Tracing the Path

To reconstruct the path from \(u\) to \(v\):

~~~text
reconstruct_path(next, u, v):
    if next[u][v] == NIL:
        return no path

    path = [u]
    current = u

    while current != v:
        current = next[current][v]
        if current == NIL:
            return no path
        append current to path

    return path
~~~

If there are no negative cycles and the next matrix is updated in sync with the distance matrix, the traceback process will follow the steps of a shortest path.

In practical implementations, a step-count limit or vertex-repetition check should be added to avoid an infinite loop if the data is corrupted, the next matrix is inconsistent, or the graph has a negative cycle.

## 11. Safe Implementation with Infinity Values

In pseudocode, \(+\infty\) is a mathematical notation. In programs, we often use a large integer value to represent no path.

Two INF values should not be added directly, because bounded integer addition may overflow.

The condition:

~~~text
if D[i][k] != INF and D[k][j] != INF:
    candidate = D[i][k] + D[k][j]
~~~

ensures addition is performed only when both path segments exist.

### 11.1. Choosing the INF Value

If using a bounded integer type, INF must be chosen large enough to exceed any finite distance that can occur, yet small enough so that valid additions do not overflow.

One can use a wider numeric type, overflow-checked addition, or saturating addition. One should not arbitrarily set INF to the maximum value of the type and then add weights to it.

If edge weights can be negative, one must also ensure the value range is wide enough to hold the negative sum of many edges.

### 11.2. Comparisons When Using Floating-Point Numbers

If weights are floating-point numbers, representation error can affect comparisons. In some applications, an appropriate tolerance threshold is needed when comparing two close values. However, the threshold must not be chosen arbitrarily because it could skip a genuinely better path.

If exactness is required, consider integer representation in the smallest unit or an appropriate exact numeric type.

### 11.3. Parallel Edges and Self-Loops

When initializing from an edge list:

- For parallel edges \(u\to v\), keep the smallest weight.
- For a positive self-loop, the empty path value 0 is still better.
- For a negative self-loop, update the diagonal to the negative value to reflect a negative cycle.
- For an undirected graph, record both directions of each edge.

These initialization details determine whether the initial matrix accurately represents the graph.

## 12. Why Do the Three Loops Have Cubic Cost?

We can view the algorithm in terms of the number of states and transitions:

- There are \(n\) choices for the intermediate vertex \(k\).
- For each \(k\), there are \(n\) choices for the start vertex \(i\).
- For each pair \(k,i\), there are \(n\) choices for the destination vertex \(j\).

Each triple \((k,i,j)\) corresponds to one check for potentially shortening the path through \(k\).

The number of checks is:

\[
\sum_{k=1}^{n}\sum_{i=1}^{n}\sum_{j=1}^{n}1
=n^3.
\]

No loop depends on the number of edges. Therefore, the complexity of the update phase is \(\Theta(n^3)\).

If one wants to reduce running time by skipping some cells that cannot improve, additional conditions or data structures can be used. However, the bound of standard Floyd–Warshall remains \(\Theta(n^3)\), and practical optimizations need to be evaluated separately.

## 13. Comparison with Other Shortest Path Algorithms

Floyd–Warshall is not the only choice for the shortest path problem.

| Algorithm | Main Problem | Weight Condition | Notes |
|---|---|---|---|
| BFS | Single-source on unweighted graphs | Edges have equal cost | Time \(O(n+m)\) |
| Dijkstra | Single-source | Non-negative edge weights | Can be run repeatedly from multiple sources |
| Bellman–Ford | Single-source | Allows negative edges, detects reachable negative cycles | Typically \(O(nm)\) |
| Floyd–Warshall | All-pairs | Allows negative edges if no negative cycles | \(O(n^3)\), matrix \(O(n^2)\) |

If running Dijkstra from every vertex, the total cost depends on the priority queue implementation and graph density. For sparse graphs, that approach can be better than Floyd–Warshall. For dense graphs or when the full distance matrix is needed and the number of vertices is not too large, Floyd–Warshall has the advantage of simplicity and a regular matrix structure.

One should not compare solely by a single asymptotic expression while ignoring:

- The number of vertices and edges.
- Whether negative weights appear.
- Whether a single source or all pairs are needed.
- Memory allocated for the matrix.
- The number of queries to answer.
- Practical cost of operations on the data structures.

## 14. Variants and Extensions

### 14.1. Undirected Graphs

For each undirected edge \(\{u,v\}\) with weight \(w\), initialize:

\[
D[u][v]=w,\qquad D[v][u]=w.
\]

Then run the same algorithm. The final distance matrix is symmetric if the graph has no negative cycles.

### 14.2. Unweighted Graphs

Each edge can be treated as having weight 1. Floyd–Warshall still gives distances by minimum edge count, but BFS from each source is usually more efficient if only distances on an unweighted graph are needed.

### 14.3. Reachability Matrix

If we only need to know whether a path exists from \(i\) to \(j\), addition and min can be replaced by logical operations.

Let \(R[i][j]\) be true if there is a direct path or an empty path. The transition formula:

\[
R[i][j]\leftarrow
R[i][j]\lor(R[i][k]\land R[k][j]).
\]

This is the transitive closure of the edge relation and also has three loops over intermediate, start, and destination vertices. The loop structure matches Floyd–Warshall, but the quantity computed is reachability instead of distance.

### 14.4. Bit-Level Optimization

For the reachability matrix, each row can be represented as a bitset. When \(R[i][k]\) is true, we merge row \(k\) into row \(i\) using bitwise OR over bit blocks. This approach can reduce actual machine operations, but needs to be analyzed in terms of machine word width and bitset size.

## 15. Common Mistakes

- **Putting the \(k\) loop innermost.** This breaks the ordering of state layers by intermediate vertex.
- **Initializing the diagonal incorrectly.** The empty path has weight 0; negative self-loops must be preserved.
- **Using INF and adding directly.** This can produce wrong results or integer overflow.
- **Ignoring parallel edges.** The smallest weight between the same pair of vertices must be kept.
- **Assuming negative edges cause the algorithm to fail.** Floyd–Warshall supports negative edges if there are no negative cycles.
- **Not checking for negative cycles.** Shortest paths may not exist as finite values.
- **Assuming every pair is affected by a negative cycle.** Only pairs that can reach the cycle and continue from the cycle have distances unbounded below.
- **Forgetting to synchronize the next matrix.** Distances may be correct while reconstructed paths are wrong.
- **Using \(O(n)\) memory for the matrix.** \(n^2\) cells are needed to store all distances.
- **Assuming sparse graphs automatically reduce the three loops.** Standard Floyd–Warshall still checks \(n^3\) triples.
- **Using Floyd–Warshall for a single-source query without considering alternatives.** BFS or Dijkstra may be more suitable depending on weights.
- **Not specifying the weight model.** It is necessary to know whether weights are integer or floating-point, whether negative weights exist, and the reachable sum range.

## 16. Self-Check Exercises

### Exercise 1: Transition Formula

Write the formula to compute \(D^{(k+1)}[i][j]\) from the matrix at stage \(k\).

**Solution.**

\[
D^{(k+1)}[i][j]
=
\min\left(
D^{(k)}[i][j],
D^{(k)}[i][k]+D^{(k)}[k][j]
\right).
\]

### Exercise 2: Number of Triple Checks

A graph has 40 vertices. How many triples \((k,i,j)\) does standard Floyd–Warshall check?

**Solution.**

\[
40^3=64\,000.
\]

Each triple corresponds to one check of a path passing through the intermediate vertex under consideration.

### Exercise 3: Complexity

Why is the running time of Floyd–Warshall \(\Theta(n^3)\), even when the graph has very few edges?

**Solution.** All three loops run over the number of vertices and check all \(n^3\) triples. The update phase does not traverse an edge list, so the number of edges does not reduce the standard iteration count.

### Exercise 4: Negative Edges

A graph has an edge of weight \(-2\) but no negative cycles. Can Floyd–Warshall compute shortest distances?

**Solution.** Yes. The algorithm allows negative edges; the required condition is that there is no negative cycle causing paths to decrease infinitely.

### Exercise 5: Negative Cycle Detection

After running Floyd–Warshall, if \(D[v][v]=-3\), what do we conclude?

**Solution.** There is a negative cycle going from \(v\) back to \(v\). Pairs that can reach the cycle and continue from the cycle have distances unbounded below.

### Exercise 6: Space

If only the distance matrix is stored for \(n\) vertices, how much memory is used?

**Solution.**

\[
\Theta(n^2).
\]

There are \(n^2\) pairs of vertices whose distances need to be stored.

### Exercise 7: Path Reconstruction

When a path through \(k\) improves the distance from \(i\) to \(j\), how is next updated?

**Solution.**

\[
next[i][j]\leftarrow next[i][k].
\]

The new path starts with the segment from \(i\) to \(k\), so the first step from \(i\) is taken from the path from \(i\) to \(k\).

### Exercise 8: Loop Order

Why must the \(k\) loop be outermost in the standard implementation?

**Solution.** Each stage \(k\) expands the set of allowed intermediate vertices from 0 to \(k-1\) to 0 to \(k\). Completing all pairs \((i,j)\) before moving to \(k+1\) ensures the input matrix for each state layer has been computed correctly.

## 17. Conclusion

Floyd–Warshall solves the all-pairs shortest paths problem by successively allowing each vertex to become an intermediate vertex. The state \(D^{(k)}[i][j]\) describes the best distance when using only intermediate vertices in the already-processed set. The transition formula chooses between the path not passing through \(k\) and the composite path passing through \(k\).

The three loops in order \(k,i,j\) perform \(n^3\) triple checks, giving \(\Theta(n^3)\) time. The distance matrix requires \(\Theta(n^2)\) memory. The algorithm supports negative edges if there are no negative cycles; a negative diagonal entry after running is a sign for detecting negative cycles. A next matrix can also be stored to reconstruct paths, but it must be updated in sync with the distances.

When choosing Floyd–Warshall, consider the number of vertices, the need for all-pairs results, matrix memory, the weight domain, and the possibility of negative cycles. Infinity values and addition must be implemented carefully to avoid overflow.
