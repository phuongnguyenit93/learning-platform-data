# Simple graphs, multigraphs, and self-loops

Graph theory models objects and the relationships between them. In this model, **vertices** represent objects, while **edges** represent relationships between objects. When building a model, we must determine whether two objects can be connected by multiple distinct edges and whether an object can connect to itself. Those two possibilities lead to the distinction between simple graphs, multigraphs, and graphs with self-loops.

Modeling choices directly affect how edges are counted, how vertex degrees are calculated, how data is stored, and how algorithms are designed. Merging multiple parallel edges into one edge or ignoring self-loops can lose problem information. Conversely, allowing edges that do not exist in the application domain also makes the model inaccurate.

This lesson belongs to the **Graph Theory** chapter of the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module. The module builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; learners practice reasoning about correctness, analyzing algorithm growth, and modeling problems using mathematical notation and structures.

After this lesson, learners can:

- Describe a graph using a vertex set and an edge set.
- Distinguish simple graphs, multigraphs, and graphs with self-loops.
- Identify parallel edges and self-loops in a model.
- Compute vertex degrees, including when self-loops and repeated edges are present.
- Apply the handshaking theorem to check the sum of degrees and the number of edges.
- Represent graphs using edge lists, adjacency lists, adjacency matrices, and incidence matrices.
- Choose a graph type and representation suitable for the problem data.
- Avoid modeling mistakes when converting a real-world network into a graph structure.

## 1. A graph consists of vertices and edges

An undirected graph is described by:

\[
G=(V,E),
\]

where:

- \(V\) is the set of **vertices**.
- \(E\) is a set or family of **edges**, where each edge connects two endpoints that are vertices in \(V\).

For example, if:

\[
V=\{A,B,C,D\}
\]

and:

\[
E=\{\{A,B\},\{B,C\},\{C,D\}\},
\]

then the graph has four vertices and three edges. One can imagine the vertices as four computers and the edges as direct connections between two machines.

For an undirected graph, an edge connecting \(u\) and \(v\) is usually denoted \(\{u,v\}\), because the order of the two endpoints does not matter:

\[
\{u,v\}=\{v,u\}.
\]

In most of this lesson, graphs are finite and undirected. When an application has a data transmission direction, we need to use a directed graph; that case will be distinguished at the end.

### 1.1. Two adjacent vertices

Two vertices \(u\) and \(v\) are called **adjacent** if there is at least one edge connecting them. That edge is then said to be incident to both \(u\) and \(v\).

In a simple graph, there is at most one edge between two distinct vertices. In a multigraph, there can be multiple edges connecting \(u\) and \(v\). Therefore, the concept of adjacency only answers whether there is a connecting edge; it does not tell how many edges connect the two vertices.

### 1.2. Self-loops

A **loop** (or self-loop) is an edge whose two endpoints coincide. A loop at vertex \(v\) is denoted:

\[
\{v,v\}
\]

or briefly \((v,v)\), depending on how edges are described.

For example, in a service dependency network, a loop can represent a service calling itself. In a state transition model, a loop can represent an operation that keeps the system in the same state.

A loop differs from an edge connecting two distinct vertices: it has only one vertex as an endpoint in the vertex-set sense, yet has two edge endpoints attached to that same vertex. This difference matters when computing degrees.

## 2. Simple graphs

A **simple graph** is an undirected graph satisfying two conditions:

1. No self-loops.
2. No two distinct edges connecting the same pair of vertices.

For a simple graph, every edge connects two distinct vertices and any pair of vertices appears at most once.

This can be defined precisely as:

\[
G=(V,E),\qquad
E\subseteq\{\{u,v\}\mid u,v\in V,\ u\ne v\}.
\]

Because \(E\) is a set of unordered pairs, an edge is not repeated.

### 2.1. Example of a simple graph

Given:

\[
V=\{A,B,C,D\}
\]

and:

\[
E=\{\{A,B\},\{A,C\},\{B,C\},\{C,D\}\}.
\]

The graph has four edges. No edge connects a vertex to itself, and no pair of vertices is connected by more than one edge.

In a simple social network model, each person is a vertex and an edge represents a friendship. If the relationship is viewed as symmetric and we only care whether two people are friends, one pair of people only needs one edge.

### 2.2. Maximum number of edges in a simple graph

With \(n\) vertices, each edge can connect a pair of distinct vertices. The number of unordered pairs of vertices is:

\[
\binom n2=\frac{n(n-1)}2.
\]

Therefore, a simple graph with \(n\) vertices has a number of edges \(m\) satisfying:

\[
\boxed{0\leq m\leq\binom n2.}
\]

A simple graph containing all possible pairs of vertices is called a **complete graph**, denoted \(K_n\). It has:

\[
|E(K_n)|=\binom n2.
\]

For example, \(K_4\) has:

\[
\binom42=6
\]

edges. Each vertex is adjacent to the other three vertices, so the degree of every vertex equals 3.

### 2.3. Number of labeled simple graphs

On a fixed set of \(n\) vertices, there are \(\binom n2\) potential pairs of vertices. For each pair, we have two independent choices: having an edge or not having an edge.

By the product rule, the number of labeled undirected simple graphs is:

\[
\boxed{2^{\binom n2}.}
\]

This formula counts distinct graphs on the same labeled vertex set. If vertex names are not distinguished and isomorphic graphs are considered the same, the counting problem is different.

## 3. Multigraphs and parallel edges

A **multigraph** allows multiple distinct edges connecting the same pair of vertices. Those edges are called **parallel edges**.

For example, if two servers have two independent physical connections, we can represent them with two parallel edges between the two server vertices. If only one edge is stored, the model loses information about the number of connections.

To describe this precisely, we can assign each edge a unique identifier:

\[
e_1=(A,B),\qquad e_2=(A,B).
\]

Even though the two edges have the same endpoints, \(e_1\) and \(e_2\) are two distinct edges because they represent two separate connections.

### 3.1. Loop-free multigraphs

A common convention in some textbooks is that a **multigraph** allows parallel edges but does not allow self-loops. Then between two distinct vertices there can be multiple edges, yet every edge has two distinct endpoints.

Example:

\[
V=\{A,B,C\},
\]

\[
E=\{e_1=(A,B),e_2=(A,B),e_3=(B,C)\}.
\]

There are three edges, of which \(e_1,e_2\) are parallel. The graph has no self-loops.

### 3.2. Terminology for multigraphs may vary across sources

Terminology is not completely uniform across books:

- Some sources use *multigraph* for graphs allowing parallel edges but no loops.
- Some sources allow both parallel edges and loops in a *multigraph*.
- Some sources call a graph allowing both a **pseudograph** (*pseudograph*).

In this lesson, to avoid ambiguity, we use the convention:

| Graph type | Parallel edges | Self-loops |
|---|---:|---:|
| Simple graph | No | No |
| Multigraph by lesson convention | Yes | No |
| Pseudograph | Yes | Yes |

When reading a document or API, check the definition used by that document rather than relying solely on the name.

### 3.3. Representing parallel edges

If one simply writes a set of vertex pairs:

\[
\{\{A,B\},\{A,B\}\},
\]

the two duplicate elements are merged because a set does not contain repeated elements. Therefore, a multigraph needs to represent edges using unique identifiers, a list that can contain duplicates, or a multiplicity counting function.

A multiplicity function can be used:

\[
m(u,v)=\text{number of edges connecting }u\text{ and }v.
\]

For a loop-free multigraph:

\[
m(u,u)=0,\qquad u\in V.
\]

If \(m(A,B)=2\), that means there are two parallel edges connecting \(A\) and \(B\).

## 4. Graphs with self-loops and pseudographs

A graph allowing self-loops has edges connecting a vertex to itself. If parallel edges are also allowed, we have a pseudograph by the convention in this lesson.

Example:

\[
V=\{A,B,C\}
\]

and the edges:

- \(e_1\) connects \(A\) and \(B\).
- \(e_2\) also connects \(A\) and \(B\).
- \(e_3\) connects \(B\) and \(C\).
- \(e_4\) is a loop at \(C\).

This is a pseudograph because it has parallel edges and a self-loop.

### 4.1. What can self-loops model?

Self-loops are useful when self-referential relationships are meaningful:

- A state in a state machine has a transition operation that remains in the same state.
- A service sends a request to itself.
- A node in a dependency diagram has a direct self-dependency.
- A vertex in an interaction network has a self-link.

However, one should not add a self-loop just because the data has a record with a duplicate name. One must determine whether it is genuinely a relationship from an object to itself or merely a data error.

### 4.2. Description using a multiplicity function

For an undirected pseudograph, we can use:

\[
m:V\times V\to\mathbb{N}_0
\]

with:

\[
m(u,v)=m(v,u).
\]

- If \(u\ne v\), \(m(u,v)\) is the number of parallel edges connecting \(u\) and \(v\).
- If \(u=v\), \(m(v,v)\) is the number of self-loops at \(v\).

This is a compact mathematical model, but when computing degrees and building an adjacency matrix, the way self-loops are counted must be clearly stated.

## 5. Degree of a vertex

In an undirected graph, the **degree** of a vertex \(v\), denoted \(\deg(v)\), is the number of edge endpoints attached to \(v\), counted by the number of endpoint occurrences.

- Each edge connecting two distinct vertices contributes 1 to the degree of each endpoint.
- Each self-loop contributes 2 to the degree of the vertex to which the loop is attached.
- Parallel edges are counted individually.

Therefore, degrees in multigraphs and pseudographs must account for both edge multiplicity and the number of endpoint occurrences.

### 5.1. Example of computing degree with parallel edges and self-loops

Consider a pseudograph having:

- Two parallel edges connecting \(A\) and \(B\).
- One edge connecting \(B\) and \(C\).
- One self-loop at \(C\).

Then:

\[
\deg(A)=2,
\]

because there are two edges connecting \(A\) and \(B\).

Vertex \(B\) has two edges connecting to \(A\) and one edge connecting to \(C\):

\[
\deg(B)=3.
\]

Vertex \(C\) has one edge connecting to \(B\), plus the two endpoints of the self-loop:

\[
\deg(C)=1+2=3.
\]

Sum of degrees:

\[
\deg(A)+\deg(B)+\deg(C)=2+3+3=8.
\]

The graph has four edges, so twice the number of edges is \(2\cdot4=8\). The result agrees with the handshaking theorem.

### 5.2. Isolated vertices and pendant vertices

- An **isolated vertex** is a vertex with degree 0.
- A **pendant vertex** is a vertex with degree 1.

In a simple graph, an isolated vertex has no incident edges. In a multigraph, a vertex with multiple parallel edges usually has degree greater than 1. In a pseudograph, a single loop already increases the vertex degree by 2, so a vertex with a loop cannot be an isolated vertex or a pendant vertex under the standard degree definition.

### 5.3. Handshaking theorem

For every finite undirected graph, including multigraphs and pseudographs if each self-loop is counted as 2 toward the degree:

\[
\boxed{
\sum_{v\in V}\deg(v)=2|E|.
}
\]

Here \(|E|\) counts each distinct edge, including every parallel edge and every self-loop.

**Proof.** Each edge connecting two distinct vertices contributes 1 to the degree of each endpoint, totaling 2. Each self-loop has both endpoints attached to the same vertex, so it contributes 2 to that vertex's degree. Because every edge contributes exactly 2 to the total degree, the sum of degrees equals \(2|E|\).

Important corollary: the sum of the degrees of all vertices in an undirected graph is always an even number.

### 5.4. Checking the plausibility of a degree sequence

If a graph has degrees listed as:

\[
2,3,3,
\]

the sum of degrees equals 8. By the handshaking theorem, the number of edges must be:

\[
|E|=\frac82=4.
\]

If a data table records a total degree of 9 for an undirected graph, at least one piece of information about the degrees or edge types is wrong, or the degree-counting convention is inconsistent.

The handshaking theorem is a necessary condition for checking data. A sequence of numbers with an even sum is not guaranteed to be the degree sequence of a graph of the type being considered.

## 6. Adjacency matrix

An adjacency matrix represents relationships between each pair of vertices. Choosing a vertex ordering \(v_1,\ldots,v_n\), the adjacency matrix \(A=[a_{ij}]\) has size \(n\times n\).

### 6.1. Adjacency matrix of a simple graph

For an undirected simple graph:

\[
a_{ij}=
\begin{cases}
1,&\text{if there is an edge connecting }v_i\text{ and }v_j,\\
0,&\text{if there is no edge.}
\end{cases}
\]

The matrix has the properties:

- Symmetric: \(a_{ij}=a_{ji}\).
- Main diagonal equals 0 because there are no self-loops.
- Each entry is only 0 or 1 because there are no parallel edges.

For example, a graph with vertices \(A,B,C\) and edges \(AB,BC\) has an adjacency matrix in the order \(A,B,C\):

\[
A=
\begin{bmatrix}
0&1&0\\
1&0&1\\
0&1&0
\end{bmatrix}.
\]

The sum of entries in row \(i\) equals the degree of vertex \(v_i\).

### 6.2. Adjacency matrix of a multigraph

For a loop-free multigraph, we can set:

\[
a_{ij}=m(v_i,v_j),
\]

which is the number of edges connecting \(v_i\) and \(v_j\).

The matrix is still symmetric with main diagonal 0, but entries can be integers greater than 1.

For example, if there are two edges connecting \(A,B\) and three edges connecting \(B,C\):

\[
A=
\begin{bmatrix}
0&2&0\\
2&0&3\\
0&3&0
\end{bmatrix}.
\]

The corresponding row sums are 2, 5, and 3, which are the degrees of \(A,B,C\).

### 6.3. Adjacency matrix when self-loops exist

For a pseudograph, a convention for recording diagonal entries is needed. In this lesson, we use the convention:

\[
a_{ii}=2m(v_i,v_i),
\]

meaning the diagonal records twice the number of self-loops at that vertex. For \(i\ne j\), \(a_{ij}=m(v_i,v_j)\).

This convention ensures that the row sum still equals the vertex degree:

\[
\deg(v_i)=\sum_{j=1}^{n}a_{ij}.
\]

For example, a pseudograph with two edges \(AB\), one edge \(BC\), and one loop at \(C\) has the matrix:

\[
A=
\begin{bmatrix}
0&2&0\\
2&0&1\\
0&1&2
\end{bmatrix}.
\]

The row sums are:

\[
\deg(A)=2,\quad\deg(B)=3,\quad\deg(C)=3.
\]

Some sources record the number of self-loops on the diagonal once instead of twice. When using that convention, the row sum does not directly equal the vertex degree without adding the number of self-loops one more time. Therefore, one must read the matrix convention carefully before inferring degrees.

## 7. Edge list and adjacency list

An adjacency matrix is convenient when the graph is dense or when fast checks of the relationship between two vertices are needed. For sparse graphs or graphs with many parallel edges, lists are usually more memory-efficient.

### 7.1. Edge list

An edge list stores each distinct edge along with its two endpoints. Example:

~~~text
Vertices: A, B, C

Edges:
e1: A -- B
e2: A -- B
e3: B -- C
e4: C -- C
~~~

This list clearly represents two parallel edges \(e_1,e_2\) and the self-loop \(e_4\) at \(C\).

For multigraphs, lines with the same two endpoints must not be removed if they represent different edges.

### 7.2. Adjacency list

An adjacency list records the adjacent vertices for each vertex. To preserve edge multiplicity, one can list the adjacent vertex repeatedly or store a pair consisting of the adjacent vertex and edge count.

For example, with two edges \(AB\), one edge \(BC\), and one self-loop at \(C\), one can write:

~~~text
A: B, B
B: A, A, C
C: B, C, C
~~~

In the representation above, the loop at \(C\) appears twice in the adjacency list of \(C\), matching the two endpoints of the loop and the degree calculation. Another implementation might store each edge by identifier and handle loops separately; the key is that the storage convention and degree calculation must be consistent.

### 7.3. Comparing storage costs

Let \(n=|V|\) be the number of vertices and \(m=|E|\) be the number of edges, where \(m\) counts both parallel edges and self-loops.

| Representation | Typical memory | Suitable when |
|---|---:|---|
| Adjacency matrix | \(O(n^2)\) | Dense graphs, fast edge checks needed |
| Edge list | \(O(n+m)\) | Iterating over edges, keeping edge identifiers |
| Adjacency list | \(O(n+m)\) | Sparse graphs, traversing adjacent vertices |
| Incidence matrix | \(O(nm)\) | Analyzing vertex-edge relationships |

For a simple graph, \(m\leq n(n-1)/2\). For a multigraph with unbounded edge multiplicity, \(m\) can be much larger than \(n^2\), so an edge list or adjacency list is usually more suitable than a matrix.

## 8. Incidence matrix

An incidence matrix represents the relationship between vertices and edges. With \(n\) vertices and \(m\) edges, the matrix has \(n\) rows and \(m\) columns.

In an undirected graph:

- An edge connecting two distinct vertices has two values of 1 in the two endpoint rows.
- A self-loop has both endpoints at one vertex, so under the endpoint-counting incidence convention, the loop's column has the value 2 in that vertex's row.
- Parallel edges have separate columns, even when their endpoints are identical.

For example, a graph with edges \(e_1=AB\), \(e_2=AB\), \(e_3=BC\), \(e_4=CC\). The incidence matrix is:

\[
M=
\begin{array}{c|cccc}
 &e_1&e_2&e_3&e_4\\
\hline
A&1&1&0&0\\
B&1&1&1&0\\
C&0&0&1&2
\end{array}.
\]

The sums of the entries in rows \(A,B,C\) are 2, 3, 3 respectively, which equal the degrees of the vertices.

The incidence matrix preserves the identity of each parallel edge. This is an advantage when an application needs to distinguish two connections with the same endpoints that have different attributes.

## 9. Distinguishing the three graph types on the same vertex set

Consider \(V=\{A,B,C\}\).

| Type | Edges | Edge count | Degrees \((A,B,C)\) |
|---|---|---:|---|
| Simple graph | \(AB,BC\) | 2 | \((1,2,1)\) |
| Loop-free multigraph | \(AB,AB,BC\) | 3 | \((2,3,1)\) |
| Pseudograph | \(AB,AB,BC,CC\) | 4 | \((2,3,3)\) |

In the last row, \(CC\) is a self-loop at \(C\), contributing 2 to the degree of \(C\).

The edge count in the table always counts each individual edge. One must not simply count the number of distinct connected vertex pairs, as that would lose edge multiplicity.

### 9.1. Same data, different models

Suppose a system records two connections between server \(A\) and server \(B\).

- If the question only cares whether the two machines are connected, a simple graph is enough.
- If it is necessary to know there are two independent connection channels, a multigraph preserves that information.
- If the system has a self-connection from server \(C\) back to itself, a model allowing self-loops is needed.

A good model retains the exact information the problem needs while avoiding adding structures that have no meaning in the application domain.

## 10. Directed graphs and self-loops

In a directed graph, each edge has a direction from a source vertex to a target vertex, often called an arc or directed edge:

\[
(u,v).
\]

A directed self-loop at \(v\) is the arc \((v,v)\).

For directed graphs:

- In-degree \(\deg^-(v)\) is the number of arcs entering \(v\).
- Out-degree \(\deg^+(v)\) is the number of arcs leaving \(v\).
- A self-loop at \(v\) contributes 1 to in-degree and 1 to out-degree.

Therefore, both the sum of in-degrees and the sum of out-degrees equal the number of arcs:

\[
\sum_{v\in V}\deg^-(v)=|E|,
\qquad
\sum_{v\in V}\deg^+(v)=|E|.
\]

Do not apply the undirected degree sum formula \(2|E|\) to the in-degrees or out-degrees alone of a directed graph. If both in-degrees and out-degrees are summed together, each arc is counted twice.

For example, in a service request tracking network, the arc \(A\to B\) can represent \(A\) calling \(B\). The two arcs \(A\to B\) and \(B\to A\) are two different directions; a loop \(A\to A\) represents a self-call.

## 11. Applications and model selection

### 11.1. Computer networks

Vertices represent devices, edges represent connections.

- Simple graphs are suitable if one only cares whether there is a connection between two devices.
- Multigraphs are suitable if one needs to distinguish multiple physical transmission lines between the same two devices.
- Self-loops can represent an internal connection or loopback test, if that relationship is meaningful in the system.

### 11.2. Transportation networks

Vertices can be intersections, edges are routes.

Two intersections can be connected by multiple different routes. If one only needs to know whether a direct route exists, a simple graph may suffice. If one needs to distinguish routes, costs, lengths, or load limits, we need to keep separate edges or use a weighted graph with edge identifiers.

Self-loops are only appropriate when there is a route that starts and ends at the same node that the model needs to record.

### 11.3. Interaction and dependency networks

Vertices represent services, modules, or components. Edges represent calls, dependencies, or interactions.

- Multiple calls between the same two components can be merged if one only cares whether a dependency exists.
- If one needs to count the number of connection types or the number of calls, parallel edges are meaningful.
- A component depending on itself can be represented by a self-loop.

If the relationship is directed, directed arcs must be used instead of undirected edges.

### 11.4. Data modeling

Before choosing a graph type, answer:

1. Can two objects have multiple independent relationships of the same type?
2. Can an object have a relationship with itself?
3. Is the relationship symmetric?
4. Is it necessary to store separate attributes for each relationship?
5. Does the problem need to count the number of relationships, the number of related object pairs, or just check whether a relationship exists?

The answers determine whether to use a simple graph, multigraph, pseudograph, directed graph, or weighted graph. Features can be combined: for instance, a directed multigraph can contain multiple arcs in the same direction and directed self-loops.

## 12. Process for checking a graph model

When constructing or reading graph data, perform sequentially:

1. **List the vertex set.** Ensure each object has a unique identifier.
2. **List each edge.** Record the two endpoints and an identifier if edges need to be distinguished.
3. **Check for self-loops.** Which edges have identical endpoints?
4. **Check for parallel edges.** Are there multiple distinct edges connecting the same pair of vertices?
5. **Choose the graph type.** Based on whether the model allows self-loops, parallel edges, and direction.
6. **Compute degrees.** Regular edges contribute 1 at each endpoint; undirected loops contribute 2 at their vertex.
7. **Check the handshaking theorem.** For an undirected graph, the sum of degrees must equal twice the number of edges.
8. **Choose the representation.** Use an adjacency matrix, adjacency list, edge list, or incidence matrix depending on the main operations.
9. **Check consistency.** Cross-check the edge count, matrix, and adjacency list; ensure no parallel edges or self-loops are lost.

### 12.1. Example of checking graph data

Given three vertices \(A,B,C\) and the edge records:

~~~text
e1: A -- B
e2: A -- B
e3: B -- C
e4: C -- C
~~~

We determine:

- There are two parallel edges between \(A\) and \(B\).
- There is one self-loop at \(C\).
- The model is a pseudograph according to the lesson's convention.
- The number of edges is 4.
- The vertex degrees are \(2,3,3\).
- The sum of degrees is 8, equal to \(2\cdot4\).

If a program returns degree \(C=2\), the program may have skipped edge \(BC\) or counted the self-loop only once. If the sum of degrees does not equal 8, one should check how parallel edges are stored and the self-loop degree convention.

## 13. Common misconceptions

**Confusing a simple graph with an arbitrary graph.** A simple graph has no self-loops and no parallel edges. A model with either of those features is not a simple graph.

**Merging parallel edges into one edge.** This loses information about the number of connections if the problem needs to distinguish each edge.

**Assuming two edges with the same endpoints are the same edge.** In a multigraph, each edge can have its own identifier and be counted separately.

**Counting a self-loop as contributing 1 to the degree.** In an undirected graph, a self-loop has two endpoints attached to the same vertex, so it contributes 2.

**Counting vertex pairs instead of edges.** One pair of vertices can have multiple parallel edges; the number of connected pairs does not necessarily equal the number of edges.

**Using a set of vertex pairs to store a multigraph.** A set eliminates duplicate elements, so it cannot preserve edge multiplicity. Use an edge list with identifiers or a multiplicity function.

**Using an adjacency matrix without stating the diagonal convention.** When self-loops exist, the diagonal value can be recorded once or twice. The convention must be defined before inferring degrees from row sums.

**Applying the bound \(\binom n2\) to a multigraph.** This bound only holds for undirected simple graphs. If parallel edges are allowed, the number of edges is not bounded by the number of vertex pairs.

**Applying the handshaking theorem to directed graphs in the wrong way.** For directed graphs, the sum of in-degrees equals the number of arcs and the sum of out-degrees also equals the number of arcs.

**Ignoring the direction of a relationship.** The relationship "A calls B" does not necessarily mean "B calls A". If direction is meaningful, a directed graph is needed.

**Using self-loops to represent duplicate records.** Duplicate records may be repeated data or data entry errors; only use self-loops when a self-relationship is genuinely meaningful.

## 14. Self-check exercises

**Exercise 1 — Identifying graph type.** An undirected graph has edges \(AB,BC,CD\). Is the graph a simple graph? Explain.

**Exercise 2 — Parallel edges.** A network has two independent connections between servers \(A\) and \(B\), along with one connection between \(B\) and \(C\). If information about each connection needs to be retained, what type of graph should be used?

**Exercise 3 — Identifying a self-loop.** An edge has both endpoints equal to \(C\). What is that edge called? Is a graph containing that edge a simple graph?

**Exercise 4 — Computing degrees.** A pseudograph has two edges connecting \(A,B\), one edge connecting \(B,C\), and one self-loop at \(C\). Compute the degrees of \(A,B,C\).

**Exercise 5 — Handshaking theorem.** For the graph in exercise 4, verify whether the sum of degrees equals twice the number of edges.

**Exercise 6 — Maximum number of edges.** At most how many edges can a simple graph with 7 vertices have? Which type of graph achieves the maximum number of edges?

**Exercise 7 — Number of simple graphs.** On a fixed labeled set of 4 vertices, how many distinct undirected simple graphs are there?

**Exercise 8 — Adjacency matrix.** Write the adjacency matrix of the simple graph with vertex order \(A,B,C\) and edges \(AB,BC\).

**Exercise 9 — Adjacency matrix with multiplicity.** A loop-free multigraph has two edges connecting \(A,B\), three edges connecting \(B,C\), and no edge connecting \(A,C\). Write the adjacency matrix in the order \(A,B,C\) and compute each vertex's degree.

**Exercise 10 — Self-loops on the diagonal.** Under the convention of this lesson, what value is recorded at the diagonal entry \(a_{CC}\) of the adjacency matrix for one self-loop at \(C\)? Why?

**Exercise 11 — Edge list data.** Given edges \(e_1=AB,e_2=AB,e_3=BC,e_4=CC\). Determine the graph type, number of edges, and sum of degrees.

**Exercise 12 — Choosing a model.** State the appropriate graph type for each case:
- A symmetric friendship network where one only needs to know whether two people are connected.
- Two servers that can have multiple independent transmission lines.
- A service that can call itself.
- A service call relationship that is directed and can make repeated calls.

**Suggested answers:**

1. Yes. There are no self-loops and each pair of vertices has at most one edge.
2. A loop-free multigraph; the two edges \(AB\) are stored separately.
3. That is a self-loop at \(C\). The graph is not a simple graph.
4. \(\deg(A)=2\), \(\deg(B)=3\), \(\deg(C)=3\), because the self-loop contributes 2.
5. Sum of degrees \(2+3+3=8\). There are 4 edges so \(2|E|=8\), both sides are equal.
6. \(\binom72=21\) edges; the complete graph \(K_7\) achieves the maximum.
7. There are \(2^{\binom42}=2^6=64\) simple graphs.
8. \(\begin{bmatrix}0&1&0\\1&0&1\\0&1&0\end{bmatrix}\).
9. \(\begin{bmatrix}0&2&0\\2&0&3\\0&3&0\end{bmatrix}\); degrees are 2, 5, 3 respectively.
10. Record 2, because a self-loop has two endpoints attached to \(C\), and this convention makes the row sum equal the degree.
11. Pseudograph; 4 edges; degrees are \((2,3,3)\), sum of degrees 8.
12. Respectively: simple graph; multigraph; pseudograph or graph with self-loops depending on document convention; directed multigraph for directed and repeated calls.

## 15. Learning takeaways

A simple graph allows at most one edge between two distinct vertices and has no self-loops. A multigraph preserves multiple parallel edges between the same pair of vertices. A pseudograph under the convention of this lesson allows both parallel edges and self-loops. Since terminology can vary between sources, always check the definitions being used.

In an undirected graph, every edge contributes two to the sum of degrees: a normal edge contributes one at each endpoint, while a self-loop contributes two at the same vertex. Therefore, the handshaking theorem still holds when parallel edges and self-loops are present, provided each self-loop is counted as two toward the degree.

Adjacency matrices, edge lists, adjacency lists, and incidence matrices can all represent graphs, but the storage method must preserve edge multiplicity and self-loop conventions. When modeling a real-world network, decide beforehand whether the relationship is directed, whether parallel edges are allowed, and whether it makes sense for a vertex to connect to itself. Those decisions keep the data, counting, and algorithms consistent.
