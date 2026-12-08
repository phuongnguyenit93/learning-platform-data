# Adjacency Matrix and Vertex-Count Cost

An **adjacency matrix** represents a graph as a square V × V table where each cell indicates whether an edge exists from vertex i to vertex j, or stores that edge's weight. Because an edge's location is directly determined by two indices, an adjacency matrix checks edge existence in O(1), making it well suited when the graph is dense or a program frequently asks whether two vertices are directly connected. In return, the matrix always requires O(V²) storage cells, even when the graph has very few edges.

This lesson belongs to the **Graph Representations** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. We will establish row/column conventions, distinguish directed and undirected graphs, represent weighted graphs, handle parallel edges and self-loops, analyze operation costs in terms of vertex count V and edge count E, and implement an adjacency matrix in Python. The central focus is understanding why **many matrix operations cost in terms of V rather than E**, and when O(V²) memory is a reasonable trade-off.

## 1. Graphs and the Two Quantities V, E

A graph is commonly denoted:

\[
G=(V,E)
\]

Where:

- **V** is the set of vertices, representing objects.
- **E** is the set of edges, representing relationships between objects.
- **|V|** is the number of vertices; throughout this lesson we write V for brevity when referring to size.
- **|E|** is the number of edges; we write E for brevity.

For example, in a social network, vertices can be users and edges are follow relationships. In a map, vertices are intersections and edges are road segments connecting two intersections. In a computer network, vertices are devices and edges are connections.

An adjacency matrix allocates one row and one column per vertex. Hence matrix size depends on **V × V**, not directly on the edge count E.

## 2. Idea Behind the Adjacency Matrix

With V vertices numbered from 0 to V − 1, the adjacency matrix A has V rows and V columns:

\[
A[i][j]=
\begin{cases}
1 & \text{if there is an edge from } i \text{ to } j,\\
0 & \text{if there is no edge.}
\end{cases}
\]

Undirected graph example:

~~~text
       A ----- B
        \       |
         \      |
            C  |
             \ |
               D
~~~

Suppose the edges are A—B, A—C, B—D, and C—D. Using vertex order A, B, C, D:

| A[i][j] | A | B | C | D |
| --- | ---: | ---: | ---: | ---: |
| **A** | 0 | 1 | 1 | 0 |
| **B** | 1 | 0 | 0 | 1 |
| **C** | 1 | 0 | 0 | 1 |
| **D** | 0 | 1 | 1 | 0 |

The cell in row A, column B is 1 because edge A—B exists. The cell in row B, column A is also 1 because an undirected graph allows traversal in both directions.

## 3. Row and Column Convention

We need a consistent convention throughout:

- **Row i** is the source vertex.
- **Column j** is the target vertex.
- `A[i][j]` describes edge **i → j**.

For an undirected graph, i—j is equivalent to j—i, so:

\[
A[i][j]=A[j][i].
\]

An undirected matrix is symmetric across the main diagonal.

For a directed graph, i → j does not imply j → i. Therefore, the matrix can be asymmetric.

~~~text
Directed graph:

A ----> B
 \       ^
  \      |
   v     |
    C ---+

Edges: A -> B, A -> C, C -> B

       A  B  C
A      0  1  1
B      0  0  0
C      0  1  0
~~~

Flipping the row/column convention between functions can silently reverse edge directions. Always document row-as-source and column-as-target in both documentation and APIs.

## 4. Adjacency Matrix for Undirected Graphs

In a simple undirected graph, each edge connecting two distinct vertices u and v is recorded in both cells:

~~~python
matrix[u][v] = 1
matrix[v][u] = 1
~~~

Example adding edge B—D:

~~~text
Before:
       A  B  C  D
A      0  1  1  0
B      1  0  0  0
C      1  0  0  1
D      0  0  1  0

After adding B--D:
       A  B  C  D
A      0  1  1  0
B      1  0  0  1
C      1  0  0  1
D      0  1  1  0
~~~

The two symmetric cells must always be updated together. Writing only `A[u][v]` while forgetting `A[v][u]` breaks the undirected graph representation.

## 5. Adjacency Matrix for Directed Graphs

For a directed graph, an edge u → v updates only the cell at row u, column v:

~~~python
matrix[u][v] = 1
~~~

Do not automatically write `matrix[v][u]`.

Example:

~~~text
Edges: 0 -> 1, 0 -> 2, 2 -> 1

       0  1  2
0      0  1  1
1      0  0  0
2      0  1  0
~~~

Row 0 has two 1s, so vertex 0 has two outgoing edges. Column 1 has two 1s, so vertex 1 has two incoming edges.

A directed matrix may be asymmetric; this is normal, not an error.

## 6. Main Diagonal and Self-Loops

Cell `A[i][i]` represents an edge connecting vertex i to itself, called a **self-loop**.

- If the graph disallows self-loops, diagonal cells remain 0 (or the "no edge" sentinel).
- If self-loops are allowed, `A[i][i]` represents a self-loop at i.
- In a directed graph, a self-loop is the edge i → i.
- In an undirected graph, a self-loop connects i to itself.

When computing vertex degree in an undirected graph, a self-loop typically contributes **2** to degree by graph theory convention. Thus, if a boolean matrix stores `A[i][i] = 1`, the degree formula must add the diagonal cell one extra time. If an application adopts a custom convention for self-loops, state it clearly.

## 7. Weighted Graphs

If each edge carries a cost or weight, instead of 0/1 we store the weight:

\[
A[i][j]=
\begin{cases}
w(i,j) & \text{if edge } i\to j \text{ exists,}\\
\text{no edge} & \text{if no edge exists.}
\end{cases}
\]

Example:

~~~text
Weighted edges:
A --5-- B
A --2-- C
B --4-- D
C --7-- D

       A    B    C    D
A    none   5    2   none
B      5  none none   4
C      2  none none   7
D    none  4    7   none
~~~

In the table above, `none` means no edge. Do not default to using weight 0 to represent "no edge", because an edge with weight 0 may still be valid.

Common sentinel choices:

- `None`: no edge; preserves weight 0 as well as negative numeric values.
- `math.inf`: convenient for some shortest-path algorithms; requires explicitly forbidding infinity as a real edge weight.
- A value outside the guaranteed weight domain, if that domain is strictly enforced.

In this lesson's Python examples, weighted matrices use `None` to represent no edge.

## 8. Counting Degrees from a Matrix

### Undirected Graph

For a simple graph without self-loops, the degree of vertex i equals the sum of row i:

\[
degree(i)=\sum_{j=0}^{V-1} A[i][j].
\]

If self-loops exist and each loop contributes 2 by convention:

\[
degree(i)=\sum_{j\ne i} A[i][j]+2A[i][i].
\]

### Directed Graph

- **Out-degree** is the sum of row i: number of edges leaving i.
- **In-degree** is the sum of column i: number of edges entering i.

\[
outdegree(i)=\sum_j A[i][j],\qquad
indegree(i)=\sum_j A[j][i].
\]

A self-loop in a directed graph contributes 1 to out-degree and 1 to in-degree of the same vertex.

With a weighted matrix, the row/column weight sum is called weighted degree or strength in some contexts; it differs from edge count. To count edges, check whether each cell contains an edge rather than summing weights.

## 9. Data Structure and Lookup Mapping

When vertices are strings or objects, we typically maintain:

- `vertices`: an array storing vertex order.
- `index`: a map from vertex name to index 0..V−1.
- `matrix`: the V × V matrix.
- `directed`: whether the graph is directed or undirected.
- `weighted`: whether matrix cells store Booleans or weights.

When `add_edge("A", "B")` is called, `index` tells us which row and column correspond to the two vertices. Reading or writing the matrix cell is then O(1).

If vertices are already numbered as contiguous integers, the `index` dictionary can be omitted and indices used directly. With arbitrary vertex names, the dictionary provides expected O(1) index lookup.

## 10. Implementing an Adjacency Matrix in Python

The class below supports directed/undirected and unweighted/weighted graphs. It models a **simple graph**: re-adding an edge overwrites its current presence or weight rather than creating parallel edges.

~~~python
class GraphMatrix:
    def __init__(self, vertices, directed=False, weighted=False):
        self.vertices = list(vertices)
        if len(set(self.vertices)) != len(self.vertices):
            raise ValueError("Vertex names must be unique")

        self.index = {
            vertex: i for i, vertex in enumerate(self.vertices)
        }
        self.directed = directed
        self.weighted = weighted

        absent = None if weighted else False
        n = len(self.vertices)
        self.matrix = [
            [absent for _ in range(n)]
            for _ in range(n)
        ]

    def _position(self, vertex):
        try:
            return self.index[vertex]
        except KeyError:
            raise KeyError(f"Vertex does not exist: {vertex!r}")

    def _present(self, value):
        return value is not None if self.weighted else bool(value)

    def add_edge(self, source, target, weight=1):
        i = self._position(source)
        j = self._position(target)
        if self.weighted and weight is None:
            raise ValueError("None is reserved to represent no edge")
        value = weight if self.weighted else True

        self.matrix[i][j] = value
        if not self.directed:
            self.matrix[j][i] = value

    def remove_edge(self, source, target):
        i = self._position(source)
        j = self._position(target)
        absent = None if self.weighted else False

        self.matrix[i][j] = absent
        if not self.directed:
            self.matrix[j][i] = absent

    def has_edge(self, source, target):
        i = self._position(source)
        j = self._position(target)
        return self._present(self.matrix[i][j])

    def edge_value(self, source, target):
        i = self._position(source)
        j = self._position(target)
        value = self.matrix[i][j]
        if not self._present(value):
            return None
        return value

    def neighbors(self, vertex):
        i = self._position(vertex)
        result = []
        for j, value in enumerate(self.matrix[i]):
            if self._present(value):
                if self.weighted:
                    result.append((self.vertices[j], value))
                else:
                    result.append(self.vertices[j])
        return result

    def out_degree(self, vertex):
        i = self._position(vertex)
        return sum(self._present(value) for value in self.matrix[i])

    def in_degree(self, vertex):
        j = self._position(vertex)
        return sum(
            self._present(self.matrix[i][j])
            for i in range(len(self.vertices))
        )

    def degree_undirected(self, vertex):
        if self.directed:
            raise ValueError("degree_undirected is only for undirected graphs")

        i = self._position(vertex)
        degree = 0
        for j, value in enumerate(self.matrix[i]):
            if self._present(value):
                degree += 2 if i == j else 1
        return degree


g = GraphMatrix(["A", "B", "C", "D"], directed=False)
g.add_edge("A", "B")
g.add_edge("A", "C")
g.add_edge("B", "D")
g.add_edge("C", "D")

assert g.has_edge("A", "B")
assert g.has_edge("B", "A")
assert not g.has_edge("A", "D")
assert set(g.neighbors("A")) == {"B", "C"}
assert g.degree_undirected("A") == 2

weighted = GraphMatrix(["A", "B", "C"], weighted=True)
weighted.add_edge("A", "B", 0)  # Weight 0 is still an edge.
weighted.add_edge("B", "C", 4)
assert weighted.has_edge("A", "B")
assert weighted.edge_value("A", "B") == 0
assert weighted.neighbors("B") == [("A", 0), ("C", 4)]
~~~

For undirected graphs, `degree_undirected` counts a self-loop as 2. For directed graphs, use `out_degree` and `in_degree` separately. The class does not dynamically add or remove vertices; the next section analyzes the cost of changing the vertex set.

## 11. Basic Operations and Costs in V

The matrix reserves a slot for every vertex pair. Therefore:

| Operation | Adjacency matrix cost |
| --- | --- |
| Check if edge u → v exists | O(1) |
| Get weight of edge u → v | O(1) |
| Add edge | O(1) |
| Remove edge | O(1) |
| Update weight | O(1) |
| List neighbors of u | O(V) |
| Compute degree by scanning row/column | O(V) |
| Scan entire matrix | O(V²) |

Edge lookup is a direct `matrix[i][j]` access. However, to find all neighbors of u, we must inspect every column in row u, even if only one outgoing edge exists. That is why listing neighbors costs O(V), not O(degree(u)).

If a program frequently queries specific edges, O(1) lookup is a clear advantage. If a program frequently iterates neighbors of many vertices in a sparse graph, scanning empty cells can be very expensive.

## 12. Adding and Removing Vertices

An adjacency matrix's size is tied to the vertex count. Changing V requires modifying both rows and columns:

- **Adding a vertex:** requires adding a new row and a new column.
- **Removing a vertex:** requires removing its row and column; indices of subsequent vertices may need to be updated.

In a contiguous 2D array reallocation, adding a vertex can require allocating a new matrix and copying O(V²) cells. With Python's list-of-lists representation where each row can grow, appending one cell to each row and appending a new row takes O(V) operations on average, though internal list reallocations may still occur. Deleting a column usually shifts elements in every row, totaling O(V²).

Thus, when vertex count changes constantly, weigh reallocation costs and vertex-to-index remapping. Many systems use matrices for relatively stable vertex sets.

## 13. BFS and DFS Traversal Using a Matrix

With an adjacency list, BFS/DFS typically visits each vertex and each edge in O(V + E). With an adjacency matrix, when processing vertex u, we scan all V columns to find neighbors:

~~~python
from collections import deque


def bfs_matrix(graph, start):
    start_index = graph._position(start)
    n = len(graph.vertices)
    visited = [False] * n
    order = []

    queue = deque([start_index])
    visited[start_index] = True

    while queue:
        u = queue.popleft()
        order.append(graph.vertices[u])

        for v in range(n):
            if (
                graph._present(graph.matrix[u][v])
                and not visited[v]
            ):
                visited[v] = True
                queue.append(v)

    return order


def dfs_matrix(graph, start):
    start_index = graph._position(start)
    n = len(graph.vertices)
    visited = [False] * n
    order = []
    visited[start_index] = True
    order.append(graph.vertices[start_index])
    # Each frame holds the current vertex and the next column to check.
    stack = [(start_index, 0)]

    while stack:
        u, next_neighbor = stack[-1]

        while (
            next_neighbor < n
            and (
                not graph._present(graph.matrix[u][next_neighbor])
                or visited[next_neighbor]
            )
        ):
            next_neighbor += 1

        if next_neighbor == n:
            stack.pop()
            continue

        stack[-1] = (u, next_neighbor + 1)
        visited[next_neighbor] = True
        order.append(graph.vertices[next_neighbor])
        stack.append((next_neighbor, 0))

    return order
~~~

Each vertex is popped from the queue/stack at most once, but each processing step scans V cells. In the worst case, BFS/DFS on a matrix takes **O(V²)** time and O(V) auxiliary space for `visited` plus the queue/stack.

If only a small component is visited, the cost is O(V · V_r), where V_r is the number of processed vertices, because each scanned row still has V cells. In whole-graph worst-case analysis, V_r = V, giving O(V²).

## 14. Adjacency Matrix vs. Adjacency List

The two common representations offer different trade-offs:

| Criterion | Adjacency matrix | Adjacency list |
| --- | --- | --- |
| Space | O(V²) | O(V + E) |
| Check edge u-v | O(1) | Typically O(degree(u)) |
| Add edge | O(1) | O(1) amortized when appending appropriately |
| Remove edge | O(1) | O(degree(u)) when element must be searched |
| List neighbors | O(V) | O(degree(u)) |
| BFS/DFS | O(V²) | O(V + E) |
| Dense graph | Usually suitable | Lists may hold nearly V² entries |
| Sparse graph | Wastes many empty cells | Usually more economical |

An adjacency list directly stores existing neighbors. An adjacency matrix also stores **non-edges**. Therefore, adjacency lists usually win for sparse graphs, while matrices are attractive when graphs are dense or edge lookups happen continuously.

## 15. Graph Density and Break-Even Point

For a simple undirected graph without self-loops, the maximum number of edges is:

\[
E_{\max}=\frac{V(V-1)}2.
\]

For a simple directed graph without self-loops:

\[
E_{\max}=V(V-1).
\]

Density can be defined as:

\[
\rho=\frac{E}{E_{\max}}.
\]

When \(\rho\) is close to 1, most vertex pairs have edges; a matrix wastes few empty cells and O(1) edge access is convenient. When E is much smaller than V², a matrix holds mostly zeros or sentinels, while an adjacency list stores only actual edges.

There is no single fixed density threshold across all systems. The break-even point depends on vertex count, weights, container type, cache behavior, edge-query frequency, and traversal patterns.

## 16. Memory Analysis by Vertex Count

A matrix always contains V² cells:

\[
Space(V)=O(V^2).
\]

This holds even when E = 0. A graph with 10,000 vertices requires 100,000,000 matrix cells under a one-cell-per-ordered-pair model.

With a bit-packed Boolean array, one cell can take just one bit (excluding metadata and padding), yet it still needs O(V²) bits. With Python list-of-lists, each cell is typically an object reference and each row is a separate list; real memory consumption is substantially higher than a bit matrix.

For a weighted matrix, each cell stores a numeric value or sentinel. With 64-bit floats in a dense array, the payload alone is roughly 8V² bytes; with Python objects, overhead can be much higher.

Before choosing a matrix, estimate V² cells and actual storage representation. Doubling the number of vertices quadruples the number of cells.

## 17. Algorithms That Leverage Matrices

Adjacency matrices suit algorithms that access many vertex pairs:

- **Floyd–Warshall:** typically uses a V × V distance matrix updated across intermediate vertices; O(V³) time, O(V²) space.
- **Matrix-based Dijkstra:** selecting the next unprocessed vertex by linear scan achieves O(V²), fitting dense graphs.
- **Adjacency matrix exponentiation:** under an appropriate semiring/algebra, entries of A^k relate to paths of length k between two vertices; standard matrix multiplication costs O(V³) per step.
- **Direct relationship checks:** reading `A[u][v]` in O(1).

Not every algorithm runs faster on a matrix than on an adjacency list. Heap-based Dijkstra with an adjacency list typically wins on sparse graphs; Floyd–Warshall solves all-pairs shortest paths and inherently costs O(V³).

## 18. Parallel Edges and Multigraphs

A standard Boolean matrix only records presence/absence of an edge. If the same pair of vertices has multiple parallel edges, writing `1` repeatedly still only says an edge exists; the edge count is lost.

Options:

1. **Count matrix:** `A[u][v]` stores the count of parallel edges.
2. **Optimal-weight matrix:** if only the cheapest edge between two vertices matters, store the minimum weight.
3. **List matrix:** each cell stores a list of edges/IDs/weights.
4. **Use an adjacency list:** usually more natural if a multigraph has many parallel edges.

For undirected graphs, cells `A[u][v]` and `A[v][u]` must hold the same multi-edge information. If storing an edge list inside each cell, define whether the symmetric cells share a reference or hold separate copies; avoid updating one side while forgetting the other.

## 19. Common Mistakes and Verification

### Common Mistakes

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Confusing row as target, column as source | Reads reversed edge directions | Standardize row as source, column as target |
| Updating only one cell in undirected graph | Matrix loses symmetry | Write both `A[u][v]` and `A[v][u]` |
| Automatically writing symmetric cell in directed graph | Adds non-existent reverse edges | Write only `A[u][v]` |
| Using 0 as sentinel in weighted graph | Cannot represent weight-0 edges | Use `None` or an out-of-domain sentinel |
| Summing weights to compute degree | Returns total weight instead of edge count | Count cells containing edges |
| Ignoring self-loop degree convention | Undirected degree can be short by 1 | Self-loops contribute 2 to undirected degree |
| Assuming listing neighbors is O(1) | Underestimates cost since whole row is scanned | Account for O(V), unless an auxiliary index exists |
| Assuming matrix BFS/DFS is O(V+E) | Ignores scanning empty cells | Use O(V²) worst-case |
| Using matrix for very sparse graph without estimating V² | Wastes memory | Consider an adjacency list |
| Assuming Boolean matrix preserves parallel edges | Loses individual counts/weights | Use a count matrix or multigraph structure |
| Treating negative weights as non-existent edges | Corrupts data | Use a dedicated sentinel, never rely on weight sign |
| Reordering vertices without updating rows/columns | Breaks vertex mapping | Manage `vertices` and `index` consistently |

### Verification Checklist

For a matrix A:

1. Exactly V rows exist and each row has exactly V cells.
2. `vertices` and `index` map the exact same order.
3. For undirected graphs, `A[i][j]` and `A[j][i]` represent the same edge/weight.
4. For directed graphs, each cell reflects strictly the row → column direction.
5. The sentinel cannot be confused with any valid edge weight, especially 0.
6. Diagonal cells obey the self-loop policy.
7. Degree functions distinguish edge count from weight sum.
8. If multi-edges are supported, the matrix cell data type preserves the required information.

## 20. Adjacency Matrix Selection Workflow and Self-Check Questions

When deciding whether to use an adjacency matrix:

1. **Count vertices V:** estimate V² cells and memory footprint for the actual storage type.
2. **Determine direction:** undirected graphs require symmetry; directed graphs do not.
3. **Determine weights:** use Booleans for unweighted graphs; use numbers with an explicit sentinel for weighted graphs.
4. **Define self-loops and parallel edges:** decide whether they are supported and how they are stored.
5. **Identify primary operations:** O(1) edge query, O(V) neighbor listing, O(V²) BFS/DFS.
6. **Compare with adjacency list:** weigh E, density, memory, and operation frequencies.
7. **Keep vertex mapping stable:** update both rows and columns when modifying the vertex set.
8. **Verify invariants:** symmetry when undirected, proper direction when directed, non-conflicting sentinel.

### Self-Check Questions

1. Why does an adjacency matrix have size V × V?
2. Which edge does `A[i][j]` represent under the row-source, column-target convention?
3. Why is the matrix of an undirected graph symmetric?
4. Why can the matrix of a directed graph be asymmetric?
5. What do diagonal cells represent?
6. Why shouldn't 0 be used as a sentinel for a weighted matrix?
7. For an undirected graph without self-loops, how is `degree(i)` computed from row i?
8. How much does a self-loop contribute to the degree of an undirected graph?
9. Why is checking an edge O(1) while listing neighbors is O(V)?
10. Why does matrix-based BFS/DFS have worst-case O(V²)?
11. How do an adjacency matrix and an adjacency list differ in memory?
12. How does graph density relate to choosing a representation?
13. Why can adding a vertex to a matrix require reallocating many cells?
14. How does a Boolean matrix handle parallel edges and what information is lost?
15. When is matrix-based Dijkstra a reasonable choice?

**Key Takeaway:** An adjacency matrix stores one cell per ordered pair of vertices, thus requiring **O(V²) memory**. It enables checking, adding, removing edges, and reading weights in **O(1)**; in return, listing neighbors and worst-case BFS/DFS take **O(V)** per scanned row and **O(V²)** for the entire graph. Matrices fit dense graphs, stable vertex sets, or workloads needing fast edge queries; adjacency lists are usually more economical for sparse graphs. Define edge direction, weight sentinel, self-loops, and parallel edges clearly before implementing.
