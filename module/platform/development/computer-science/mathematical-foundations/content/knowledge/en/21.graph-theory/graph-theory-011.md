# Adjacency matrices, incidence matrices, and relational interpretation

Graphs can be described by vertex and edge lists, yet when computing on a computer or studying relationships among many objects, matrix representations are often more convenient. Two fundamental representations are the **adjacency matrix**, which records relationships between pairs of vertices, and the **incidence matrix**, which records relationships between vertices and edges.

An adjacency matrix can also be understood as the matrix of a binary relation on the vertex set. This viewpoint connects graph theory with relations, relation composition, paths, and reachability in discrete mathematics. Those structures support modeling computer networks, links between web pages, dependency relationships, and many data problems.

## 1. Fixing the ordering of vertices and edges

Before constructing matrices, an ordering must be chosen for the vertices. Suppose:

\[
V=\{v_1,v_2,\ldots,v_n\}.
\]

The \(i\)-th row and column of the adjacency matrix both correspond to vertex \(v_i\). If the graph has edges:

\[
E=\{e_1,e_2,\ldots,e_m\},
\]

then the \(j\)-th column of the incidence matrix corresponds to edge \(e_j\).

This ordering must be kept consistent throughout the calculation. If the vertex ordering is changed, the adjacency matrix reorders its rows and columns accordingly, yet the represented graph remains unchanged. Similarly, changing the edge ordering only permutes the columns of the incidence matrix.

## 2. Adjacency matrix of an undirected graph

Given a simple undirected graph \(G=(V,E)\) with \(n\) vertices. The **adjacency matrix** \(A=(a_{ij})\) is an \(n\times n\) square matrix defined by:

\[
a_{ij}=
\begin{cases}
1,&\text{if }\{v_i,v_j\}\in E,\\
0,&\text{if the two vertices are not adjacent.}
\end{cases}
\]

Because undirected edges have no direction, if \(v_i\) is adjacent to \(v_j\), then \(v_j\) is also adjacent to \(v_i\). Therefore:

\[
A=A^{T}.
\]

A simple graph has no self-loops (edges connecting a vertex to itself), so the entries on the main diagonal equal 0:

\[
a_{ii}=0.
\]

### Example

Consider the graph with:

\[
V=\{A,B,C,D\},\qquad
E=\{\{A,B\},\{A,C\},\{B,C\},\{C,D\}\}.
\]

In vertex order \(A,B,C,D\), the adjacency matrix is:

\[
A=
\begin{bmatrix}
0&1&1&0\\
1&0&1&0\\
1&1&0&1\\
0&0&1&0
\end{bmatrix}.
\]

For instance, \(a_{13}=1\) because \(A\) is adjacent to \(C\), while \(a_{14}=0\) because \(A\) is not adjacent to \(D\).

### Reading vertex degrees from the adjacency matrix

In a simple undirected graph, the sum of entries in row \(i\) equals the degree of vertex \(v_i\):

\[
\deg(v_i)=\sum_{j=1}^{n}a_{ij}.
\]

In the example above:

\[
\deg(A)=2,\quad
\deg(B)=2,\quad
\deg(C)=3,\quad
\deg(D)=1.
\]

The sum of all entries of the adjacency matrix equals twice the number of edges, because each edge \(\{v_i,v_j\}\) is recorded at both \(a_{ij}\) and \(a_{ji}\):

\[
\sum_{i=1}^{n}\sum_{j=1}^{n}a_{ij}=2|E|.
\]

This is the matrix form of the handshaking theorem:

\[
\sum_{v\in V}\deg(v)=2|E|.
\]

## 3. Adjacency matrix of a directed graph

For a directed graph, each edge is an ordered arc. We adopt the convention \(a_{ij}=1\) if there is an arc going from \(v_i\) to \(v_j\):

\[
a_{ij}=
\begin{cases}
1,&\text{if }(v_i,v_j)\in E,\\
0,&\text{if there is no arc from }v_i\text{ to }v_j.
\end{cases}
\]

The adjacency matrix of a directed graph is generally not symmetric. Entry \(a_{ij}\) describes arc \(v_i\to v_j\), while \(a_{ji}\) describes the reverse arc \(v_j\to v_i\); these two arcs are two separate possibilities.

With the convention that rows are starting vertices and columns are target vertices:

- The sum of row \(i\) is the out-degree of \(v_i\), denoted \(\deg^+(v_i)\).
- The sum of column \(j\) is the in-degree of \(v_j\), denoted \(\deg^-(v_j)\).

\[
\deg^+(v_i)=\sum_j a_{ij},
\qquad
\deg^-(v_j)=\sum_i a_{ij}.
\]

For example, consider the arcs \(A\to B\), \(A\to C\), \(B\to C\), and \(C\to A\). In the order \(A,B,C\):

\[
A=
\begin{bmatrix}
0&1&1\\
0&0&1\\
1&0&0
\end{bmatrix}.
\]

Vertex \(A\) has out-degree 2 and in-degree 1. The sum of out-degrees equals the sum of in-degrees and both equal the number of arcs:

\[
\sum_{v\in V}\deg^+(v)
=\sum_{v\in V}\deg^-(v)=|E|.
\]

If the graph has multiple arcs in the same direction between a pair of vertices, an adjacency matrix with \(a_{ij}\) equal to the number of arcs from \(v_i\) to \(v_j\) can be used instead of only 0 and 1. For a weighted graph, \(a_{ij}\) usually stores the weight of the edge or arc; when there is no link, a separate convention is needed to distinguish it from weight 0.

## 4. Vertex–edge incidence matrix

An adjacency matrix focuses on pairs of vertices. An **incidence matrix** represents the relationship between vertices and edges. For an undirected graph, the incidence matrix \(B=(b_{ij})\) has \(n\) rows and \(m\) columns:

\[
b_{ij}=
\begin{cases}
1,&\text{if vertex }v_i\text{ is an endpoint of edge }e_j,\\
0,&\text{otherwise.}
\end{cases}
\]

For a simple undirected graph, each edge has exactly two distinct endpoints, so each column has exactly two 1s.

### Example

Still using the graph with edges:

\[
e_1=\{A,B\},\quad
e_2=\{A,C\},\quad
e_3=\{B,C\},\quad
e_4=\{C,D\}.
\]

In row order \(A,B,C,D\) and column order \(e_1,e_2,e_3,e_4\), the incidence matrix is:

\[
B=
\begin{bmatrix}
1&1&0&0\\
1&0&1&0\\
0&1&1&1\\
0&0&0&1
\end{bmatrix}.
\]

The first column has 1s in rows \(A\) and \(B\), indicating that edge \(e_1\) connects these two vertices. The third row has three 1s, indicating that vertex \(C\) belongs to three edges.

### Reading vertex degrees from the incidence matrix

In a simple undirected graph:

\[
\deg(v_i)=\sum_{j=1}^{m}b_{ij}.
\]

Because each edge has two endpoints:

\[
\sum_{i=1}^{n}\sum_{j=1}^{m}b_{ij}=2m=2|E|.
\]

Thus, the row sums of the incidence matrix give vertex degrees, while column sums equal 2 in the case of a simple undirected graph.

For a multigraph with parallel edges, each edge still has its own column. Two columns can be identical if two edges connect the same pair of vertices. Therefore the incidence matrix preserves information about each individual edge, whereas a counting adjacency matrix only records the number of edges between two vertices.

If there are self-loops, a clear convention must be stated. Under the undirected vertex degree convention, a self-loop contributes 2 to the vertex degree. A 0–1 incidence matrix usually records one 1 at the vertex carrying the loop; then the row sum no longer directly equals the degree without adjustment. One can record the value 2 in the corresponding entry to reflect this convention.

## 5. Directed incidence matrix

For a directed graph, a signed incidence matrix can be used. Each arc is oriented from a tail vertex to a head vertex. We adopt the convention:

\[
b_{ij}=
\begin{cases}
-1,&v_i\text{ is the tail of }e_j,\\
+1,&v_i\text{ is the head of }e_j,\\
0,&v_i\text{ is not incident to arc }e_j.
\end{cases}
\]

For an arc that is not a self-loop, the corresponding column has exactly one \(-1\) and one \(+1\). The sum of entries in each column equals 0.

For example, with three arcs \(A\to B\), \(A\to C\), \(B\to C\), in row order \(A,B,C\) and column order \(e_1,e_2,e_3\):

\[
B=
\begin{bmatrix}
-1&-1&0\\
+1&0&-1\\
0&+1&+1
\end{bmatrix}.
\]

If a vector \(x\) assigns a flow value to each arc, the product \(Bx\) represents flow balance at the vertices according to the chosen sign convention: negative values correspond to net outgoing flow, and positive values correspond to net incoming flow. This is the foundation for network flow models.

For a directed self-loop, the tail and head coincide so the two signs cancel out in the same row; the incidence column may become an all-zero column. Therefore, if self-loops need to be stored separately, that information must be kept in the edge structure or an additional representation convention.

## 6. Interpreting an adjacency matrix as the matrix of a relation

A **binary relation** \(R\) on set \(V\) is a subset of the Cartesian product:

\[
R\subseteq V\times V.
\]

Once the ordering of elements of \(V\) has been fixed, we build the relation matrix \(M_R=(r_{ij})\):

\[
r_{ij}=
\begin{cases}
1,&(v_i,v_j)\in R,\\
0,&(v_i,v_j)\notin R.
\end{cases}
\]

This is precisely the adjacency matrix of the directed graph representing relation \(R\). Each pair \((v_i,v_j)\) corresponds to a possibility of being related from \(v_i\) to \(v_j\).

For a simple undirected graph, the adjacency relation is symmetric and has no self-related elements:

\[
r_{ij}=r_{ji},\qquad r_{ii}=0.
\]

Conversely, a symmetric 0–1 matrix with zero diagonal defines a simple undirected graph on the chosen vertex set.

### Properties of a relation viewed through its matrix

With a 0–1 matrix representing a relation on \(V\):

| Property | Matrix interpretation |
|---|---|
| Reflexive | Every entry on the main diagonal equals 1 |
| Irreflexive | Every entry on the main diagonal equals 0 |
| Symmetric | \(M_R=M_R^T\) |
| Antisymmetric | For \(i\neq j\), it does not hold simultaneously that \(r_{ij}=1\) and \(r_{ji}=1\) |
| Transitive | If \(r_{ij}=1\) and \(r_{jk}=1\), then \(r_{ik}=1\) for all \(i,j,k\) |

An equivalence relation is a relation that is reflexive, symmetric, and transitive. Its equivalence classes form a partition of set \(V\). This is a way to turn a relation into groups of elements sharing the same characteristic.

## 7. Matrix multiplication and paths

An adjacency matrix allows reading path information through matrix multiplication.

### Ordinary matrix multiplication

For adjacency matrix \(A\), the \((i,j)\) entry of \(A^2\) is:

\[
(A^2)_{ij}=\sum_{k=1}^{n}a_{ik}a_{kj}.
\]

Each product \(a_{ik}a_{kj}\) equals 1 when there is an edge or arc \(v_i\to v_k\) and \(v_k\to v_j\). Therefore \((A^2)_{ij}\) counts the number of walks of length 2 from \(v_i\) to \(v_j\), i.e., the number of ways to choose an intermediate vertex \(v_k\).

In general, for \(t\geq1\):

\[
(A^t)_{ij}
=\text{number of walks of length }t\text{ from }v_i\text{ to }v_j.
\]

Here, a walk is a sequence of vertices in which consecutive vertices are connected by an edge or arc; a walk may repeat vertices and edges. Hence the number of walks does not necessarily equal the number of simple paths.

### Small example

With the directed graph \(A\to B\), \(A\to C\), \(B\to C\), \(C\to A\), the adjacency matrix is:

\[
A=
\begin{bmatrix}
0&1&1\\
0&0&1\\
1&0&0
\end{bmatrix}.
\]

Squaring the matrix:

\[
A^2=
\begin{bmatrix}
1&0&1\\
1&0&0\\
0&1&1
\end{bmatrix}.
\]

Entry \((A^2)_{11}=1\) indicates there is one walk of length 2 from \(A\) back to \(A\), specifically \(A\to C\to A\). Entry \((A^2)_{13}=1\) records the walk \(A\to B\to C\).

### Boolean multiplication and reachability

If we only need to know whether a walk exists, we use Boolean multiplication. In this operation:

- Addition is replaced by OR (\(\lor\)).
- Multiplication is replaced by AND (\(\land\)).

The Boolean product of two matrices \(P,Q\) has entry:

\[
(P\odot Q)_{ij}
=\bigvee_{k=1}^{n}(p_{ik}\land q_{kj}).
\]

This entry equals 1 when there exists at least one intermediate vertex \(v_k\) such that there is a step from \(v_i\) to \(v_k\), then from \(v_k\) to \(v_j\). The \(t\)-th Boolean power of the adjacency matrix tells whether a walk of exact length \(t\) exists.

If we need to determine all pairs of vertices that can reach one another by a walk of any length, we can take the Boolean union of:

\[
I\lor A\lor A^{[2]}\lor\cdots\lor A^{[n-1]},
\]

where \(A^{[t]}\) is the Boolean power and \(I\) is the identity matrix. For two distinct vertices that can reach each other, a simple path of length at most \(n-1\) always exists, because a simple path does not repeat vertices. If only reachability between two distinct vertices is considered, \(I\) can be omitted; if a reflexive reachability relation is desired, keep \(I\).

## 8. Comparing adjacency matrices and incidence matrices

| Feature | Adjacency matrix | Incidence matrix |
|---|---|---|
| Dimensions | \(n\times n\) | \(n\times m\) |
| Describes | Relationships between vertex pairs | Relationships between vertices and edges |
| How to read | Cell \((i,j)\) indicates a link from \(v_i\) to \(v_j\) | Cell \((i,j)\) indicates whether \(v_i\) belongs to edge \(e_j\) |
| Vertex degree | Row sum (undirected); row/column sum (directed) | Row sum under the incidence convention |
| Parallel edge information | Can store edge count in cells | Each edge has its own column |
| Storage space | \(O(n^2)\) | \(O(nm)\) if storing the full matrix |

An adjacency matrix is convenient when needing to quickly check whether two vertices are adjacent or perform matrix multiplication. An incidence matrix is convenient when needing to work directly with the edge set, flow models, or vertex–edge structural descriptions.

For sparse graphs with many vertices yet few edges, both full matrices can be memory-intensive. Adjacency lists or edge lists are usually more economical. Matrices remain useful mathematically and in algebraic graph computations.

## 9. Programmatic representation

The following code builds the adjacency matrix of a simple undirected graph from an edge list. Each vertex is mapped to an index in the matrix.

~~~python
def adjacency_matrix(vertices, edges):
    index = {vertex: i for i, vertex in enumerate(vertices)}
    n = len(vertices)
    matrix = [[0] * n for _ in range(n)]

    for u, v in edges:
        i, j = index[u], index[v]
        matrix[i][j] = 1
        matrix[j][i] = 1

    return matrix


vertices = ["A", "B", "C", "D"]
edges = [("A", "B"), ("A", "C"), ("B", "C"), ("C", "D")]
for row in adjacency_matrix(vertices, edges):
    print(row)
~~~

To create an incidence matrix, we use one column for each edge:

~~~python
def incidence_matrix(vertices, edges):
    index = {vertex: i for i, vertex in enumerate(vertices)}
    matrix = [[0] * len(edges) for _ in vertices]

    for edge_index, (u, v) in enumerate(edges):
        matrix[index[u]][edge_index] = 1
        matrix[index[v]][edge_index] = 1

    return matrix
~~~

Both code snippets assume a simple undirected graph with no self-loops. If handling multigraphs, each parallel edge needs to be kept in a separate list; if handling directed graphs, the adjacency matrix only records the cell from the source vertex to the target vertex, and the signed incidence matrix uses \(-1,+1\) according to the stated convention.

## 10. Applications and common mistakes

### Applications

- **Computer networks:** adjacency matrices describe which devices connect directly to which devices; out-degree and in-degree can describe the number of sending and receiving connections in a directed network.
- **Social networks:** directed following relationships are represented by matrices that are not necessarily symmetric; two-way friendships usually produce symmetric matrices.
- **Dependency relationships:** if one task depends on another, the adjacency matrix of the directed graph represents direct dependencies; Boolean multiplication supports analyzing indirect dependencies.
- **Flow analysis:** signed incidence matrices describe flow balance at vertices in a network.
- **Grouping by equivalence relation:** equivalence classes are the blocks of a partition, which can be derived from a relation represented as a matrix.

### Common mistakes

- **Changing vertex order while forgetting to reorder rows and columns:** every index in the matrix must follow the exact same vertex ordering.
- **Assuming the adjacency matrix of a directed graph is symmetric:** only undirected graphs are required to be symmetric.
- **Confusing row sums and column sums:** under the convention where rows are starting vertices, rows give out-degree and columns give in-degree.
- **Confusing the incidence matrix with the adjacency matrix:** the incidence matrix has columns corresponding to edges, so its dimensions are \(n\times m\).
- **Ignoring parallel edges:** in a multigraph, each edge needs to be kept separately if using an incidence matrix; an adjacency matrix can store edge counts instead of 0–1 values.
- **Using arithmetic multiplication when only existence is needed:** ordinary matrix multiplication counts the number of walks; Boolean multiplication only records whether at least one walk exists.
- **Equating walks with simple paths:** a walk may repeat vertices, whereas a simple path does not repeat vertices.

## 11. Self-check exercises

**Exercise 1.** A simple undirected graph has vertex order \(A,B,C\) and edges \(\{A,B\}\), \(\{B,C\}\). Write the adjacency matrix and determine the degree of each vertex.

**Answer:**

\[
A=
\begin{bmatrix}
0&1&0\\
1&0&1\\
0&1&0
\end{bmatrix},
\qquad
\deg(A)=1,\ \deg(B)=2,\ \deg(C)=1.
\]

**Exercise 2.** A directed graph has arcs \(A\to B\), \(C\to B\), \(B\to C\). In the order \(A,B,C\), determine the in-degrees and out-degrees.

**Answer:** The adjacency matrix is:

\[
A=
\begin{bmatrix}
0&1&0\\
0&0&1\\
0&1&0
\end{bmatrix}.
\]

Out-degrees are \(1,1,1\) respectively; in-degrees are \(0,2,1\) respectively.

**Exercise 3.** A simple undirected graph has 5 vertices and 4 edges. What is the sum of all entries of its adjacency matrix?

**Answer:** \(2|E|=2\cdot4=8\).

**Exercise 4.** A simple undirected graph has 4 vertices and 3 edges. What are the dimensions of the full incidence matrix and how many 1s does it contain?

**Answer:** The matrix has dimensions \(4\times3\). Each column has two 1s, so the entire matrix has \(2\cdot3=6\) 1s.

**Exercise 5.** Given relation \(R\) on set \(\{1,2,3\}\) with \(R=\{(1,1),(2,2),(3,3),(1,2),(2,1)\}\). Write the relation matrix and determine the reflexive and symmetric properties.

**Answer:**

\[
M_R=
\begin{bmatrix}
1&1&0\\
1&1&0\\
0&0&1
\end{bmatrix}.
\]

The main diagonal is all 1s, so the relation is reflexive. The matrix is symmetric across the main diagonal, so the relation is symmetric.

**Exercise 6.** In a directed graph, if \((A^2)_{ij}=3\), what does that indicate?

**Answer:** There are exactly 3 walks of length 2 from vertex \(v_i\) to vertex \(v_j\), i.e., there are 3 choices of intermediate vertex forming two consecutive arcs.

When reading or constructing graph matrices, identify the graph type, vertex ordering, edge ordering, and the meaning of each entry before computing. That way, adjacency matrices, incidence matrices, and relation matrices become consistent representations for analyzing graph structure.
