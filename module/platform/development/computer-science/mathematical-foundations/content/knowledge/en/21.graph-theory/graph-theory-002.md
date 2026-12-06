# Undirected, directed, and weighted graphs

In **Computer Science Mathematical Foundations**, a graph is a mathematical model for representing objects and the relationships between them. A computer network consists of devices and connections, a social network consists of users and relationships, a map consists of locations and routes, and a dependency graph represents the order of task execution. Depending on the meaning of the relationship, we choose an undirected graph, a directed graph, or a weighted graph.

These three characteristics describe different aspects. An undirected graph does not distinguish the direction of an edge; a directed graph stores the direction from one vertex to another; a weighted graph attaches a value to each edge or arc. A graph can be both directed and weighted. Choosing the right model helps represent data accurately and select the appropriate algorithm.

## 1. What components does a graph consist of?

A graph is usually denoted as:

\[
G=(V,E),
\]

where:

- \(V\) is the set of **vertices**, representing the objects.
- \(E\) is the set of **edges** or **arcs**, representing the relationships between the vertices.

For example, in a computer network, each server is a vertex and each direct connection is an edge or arc. On a map, each intersection can be a vertex and each road segment connecting two intersections is an edge.

The size of a graph is usually described by:

\[
|V|=\text{number of vertices},\qquad |E|=\text{number of edges or arcs}.
\]

Two vertices are called **adjacent** if there is an edge or arc connecting them according to the model under consideration. An edge connecting two vertices \(u,v\) is written in a way appropriate to the type of graph.

### Example

Given:

\[
V=\{A,B,C,D\},
\qquad
E=\{\{A,B\},\{A,C\},\{C,D\}\}.
\]

This is an undirected graph with four vertices and three edges. Vertex \(A\) is adjacent to \(B\) and \(C\); vertex \(B\) is only adjacent to \(A\).

## 2. Undirected graphs

In an **undirected graph**, an edge connects two vertices without attaching a direction of travel. The edge between \(u\) and \(v\) is written as:

\[
\{u,v\}=\{v,u\}.
\]

Because the order of the two endpoints does not matter, the edge A–B is the exact same as the edge B–A.

### Example: friendship network

If friendship is viewed as bidirectional, we can model each person as a vertex and each friendship as an undirected edge. If An is a friend of Binh, then Binh is also a friend of An in this model.

A simple undirected graph can be illustrated as follows:

```mermaid
graph LR
    A((A)) --- B((B))
    A --- C((C))
    C --- D((D))
```

In the figure, edges only indicate connection; there are no arrows showing direction.

### Simple graphs, multigraphs, and loops

A **simple graph** has no loops and no multiple duplicate edges between the same pair of vertices.

- A **loop** is an edge connecting a vertex to itself.
- **Parallel edges** are multiple distinct edges connecting the same pair of vertices.

Depending on the problem, we may need a simple graph, a multigraph, or a pseudograph allowing loops. For instance, if two cities have multiple independent routes, a multigraph can represent each route separately; if one only cares whether a connection exists, a simple graph is usually sufficient.

## 3. Vertex degree in an undirected graph

The **degree** of a vertex \(v\), denoted \(\deg(v)\), is the number of edges incident to that vertex. In a simple graph, this is also the number of neighbors of the vertex.

With the example:

\[
V=\{A,B,C,D\},
\quad
E=\{\{A,B\},\{A,C\},\{C,D\}\},
\]

we have:

\[
\deg(A)=2,\quad
\deg(B)=1,\quad
\deg(C)=2,\quad
\deg(D)=1.
\]

A vertex of degree 0 is an **isolated vertex**. A vertex of degree 1 is often called a leaf or pendant vertex in graph contexts.

### Handshaking theorem

In every finite undirected graph:

\[
\boxed{\sum_{v\in V}\deg(v)=2|E|}.
\]

Each edge has two endpoints, so when summing the degrees of all vertices, each edge is counted exactly twice. If there is a loop, the loop contributes two to the degree of the vertex containing it.

A corollary is that the number of vertices with odd degree is always an even number, because the sum of the degrees equals the even number \(2|E|\).

### Regular degree vertices

A graph is **\(k\)-regular** if every vertex has degree \(k\). For example, a cycle with at least three vertices is a 2-regular graph.

## 4. Directed graphs

In a **directed graph** (or digraph), each edge has a definite direction, often called an arc. An arc from \(u\) to \(v\) is denoted:

\[
(u,v)\quad\text{or}\quad u\rightarrow v.
\]

In general:

\[
(u,v)\ne(v,u).
\]

Having the arc \(u\rightarrow v\) does not mean there is an arc \(v\rightarrow u\).

### Example: web page links

If web page A contains a link to page B, we model it with the arc \(A\rightarrow B\). Page B does not necessarily have a link back to A.

```mermaid
flowchart LR
    A["Trang A"] --> B["Trang B"]
    A --> C["Trang C"]
    C --> B
    B --> D["Trang D"]
```

Arrows represent the direction of the links. From the diagram, A can go to B and C, while D receives a link from B.

### In-degree and out-degree

In a directed graph, we distinguish:

- **In-degree** \(\deg^-(v)\): the number of arcs entering \(v\).
- **Out-degree** \(\deg^+(v)\): the number of arcs leaving \(v\).

For the graph in the diagram:

\[
\deg^+(A)=2,\qquad \deg^-(A)=0,
\]

\[
\deg^+(B)=1,\qquad \deg^-(B)=2.
\]

Both the sum of in-degrees and the sum of out-degrees equal the number of arcs:

\[
\boxed{
\sum_{v\in V}\deg^-(v)
=
\sum_{v\in V}\deg^+(v)
=
|E|
}.
\]

Each arc has exactly one starting vertex and one ending vertex, so it contributes once to the sum of out-degrees and once to the sum of in-degrees.

## 5. Paths and connectivity

A **walk** is a sequence of vertices in which each consecutive pair of vertices is connected by an edge or arc; vertices and edges may repeat. A **simple path** is a walk that does not repeat vertices. In a directed graph, each step must follow the direction of the arc. In shortest path analysis, we consider the total weight of valid walks.

For example, if there are:

\[
A\rightarrow B,\quad B\rightarrow C,
\]

then there is a directed path from A to C. If there is only \(A\rightarrow B\), we cannot automatically conclude there is a path from B to A.

In an undirected graph, the graph is **connected** if there exists a path between every pair of vertices. Otherwise, the graph is partitioned into connected components.

For directed graphs, there are two common concepts:

- **Strongly connected**: for every pair of vertices \(u,v\), there is a directed path from \(u\) to \(v\) and from \(v\) to \(u\).
- **Weakly connected**: if the directions of the arcs are ignored, the resulting undirected graph is connected.

A directed graph that is not strongly connected can still be weakly connected.

### Directed acyclic graphs

A **DAG** (directed acyclic graph) is a directed graph that contains no directed cycles. DAGs are commonly used to represent task dependencies, compilation order, course prerequisites, or steps in a workflow.

If A must be completed before B, we can represent this with the arc \(A\rightarrow B\). A valid execution order of a DAG is called a topological order.

## 6. Weighted graphs

In a **weighted graph**, each edge or arc is assigned a value called a **weight**. We can model this with a function:

\[
w:E\rightarrow\mathbb{R}.
\]

Weights can represent:

- Distance between two locations.
- Data transmission time.
- Cost of traversing a route.
- Capacity or capability of a connection.
- Priority level or penalty score.

Weights are not necessarily distances. Their meaning and domain depend on the problem.

### Example: road network

Suppose locations A, B, C, and D are connected by roads with lengths:

\[
w(A,B)=4,\quad w(A,C)=2,\quad
w(C,B)=1,\quad w(B,D)=5,\quad w(C,D)=8.
\]

The graph can be represented as:

```mermaid
flowchart LR
    A((A)) ---|"4"| B((B))
    A ---|"2"| C((C))
    C ---|"1"| B
    B ---|"5"| D((D))
    C ---|"8"| D
```

If we need to find the path from A to D with the smallest total distance, we sum the edge weights on each path. Two choices:

- A–B–D: \(4+5=9\).
- A–C–B–D: \(2+1+5=8\).

The path A–C–B–D has total weight 8, which is smaller than 9.

### Directed and weighted graphs

Both features can appear together. For example, a data transmission network may have allowed transmission directions and each arc has its own latency. Then \(w(u,v)\) and \(w(v,u)\) may differ, or one direction may have no arc.

## 7. How do the three graph types differ?

| Graph type | How edges are described | Main information |
|---|---|---|
| Undirected | \(\{u,v\}\) | Two vertices are connected, no direction |
| Directed | \((u,v)\) or \(u\rightarrow v\) | Direction from starting vertex to ending vertex |
| Weighted | Edge/arc with \(w(e)\) | Cost value, length, capacity, or other attribute |

These are not three mutually exclusive types. A graph can be:

- Undirected, unweighted.
- Directed, unweighted.
- Undirected, weighted.
- Directed, weighted.

When modeling, answer two separate questions: does the relationship have a direction, and does each relationship carry a value?

## 8. Representing graphs with an edge list

An **edge list** stores each edge or arc as a record. For an undirected graph, an edge can be recorded as an unordered pair; in a program, we usually store the two endpoints in a tuple.

Example:

```python
vertices = ["A", "B", "C", "D"]
edges = [
    ("A", "B"),
    ("A", "C"),
    ("C", "B"),
    ("B", "D"),
]
```

For a weighted graph, add the weight to the record:

```python
weighted_edges = [
    ("A", "B", 4),
    ("A", "C", 2),
    ("C", "B", 1),
    ("B", "D", 5),
]
```

An edge list is convenient when needing to iterate over all edges, sort edges by weight, or implement Kruskal's algorithm. Storage space is \(O(|E|)\), aside from storing vertex names.

## 9. Representing with an adjacency list

An **adjacency list** stores the neighbors of each vertex.

For an undirected graph, each edge \(\{u,v\}\) is usually stored in the lists of both \(u\) and \(v\). For a directed graph, an arc \(u\rightarrow v\) is stored in the outgoing list of \(u\).

### Python example: undirected graph

```python
graph = {
    "A": ["B", "C"],
    "B": ["A", "C", "D"],
    "C": ["A", "B"],
    "D": ["B"],
}

# Các đỉnh kề với A
print(graph["A"])  # ["B", "C"]
```

### Python example: directed graph

```python
directed_graph = {
    "A": ["B", "C"],
    "B": ["D"],
    "C": ["B"],
    "D": [],
}

# Các cung đi ra từ A
print(directed_graph["A"])  # ["B", "C"]
```

For sparse graphs, an adjacency list is usually memory-efficient because it requires about \(O(|V|+|E|)\). Traversing the neighbors of a vertex takes time proportional to the degree of that vertex.

### Weighted adjacency list

Each neighbor is stored with a weight:

```python
weighted_graph = {
    "A": [("B", 4), ("C", 2)],
    "B": [("A", 4), ("C", 1), ("D", 5)],
    "C": [("A", 2), ("B", 1), ("D", 8)],
    "D": [("B", 5), ("C", 8)],
}
```

In an undirected graph, edge information is stored at both ends with the same weight. In a directed graph, only arcs in the existing direction are stored.

## 10. Representing with an adjacency matrix

If vertices are numbered from 0 to \(n-1\), an **adjacency matrix** is an \(n\times n\) matrix \(A\). For an unweighted simple graph:

\[
A_{ij}=
\begin{cases}
1,&\text{if there is an edge or arc from }i\text{ to }j,\\
0,&\text{if there is none}.
\end{cases}
\]

In an undirected graph, the adjacency matrix is symmetric:

\[
A_{ij}=A_{ji}.
\]

In a directed graph, the matrix is generally not symmetric because having arc \(i\rightarrow j\) does not guarantee having arc \(j\rightarrow i\).

### Example

For an undirected graph with edges \(\{A,B\},\{A,C\},\{C,D\}\), in vertex order A, B, C, D:

\[
A=
\begin{bmatrix}
0&1&1&0\\
1&0&0&0\\
1&0&0&1\\
0&0&1&0
\end{bmatrix}.
\]

Each row represents the vertices adjacent to the corresponding vertex. The sum of elements in row \(i\) equals the degree of vertex \(i\) in a simple undirected graph.

### Weighted adjacency matrix

For a weighted graph, replace the value 1 with the weight of the edge or arc. If there is no edge, \(\infty\), `None`, or a special sentinel value is usually used.

Do not assume 0 means no edge by default if the problem allows edges of weight 0. An edge with weight 0 is still a valid edge.

An adjacency matrix uses \(O(|V|^2)\) memory. It is suitable when the graph is dense or when quickly checking whether an edge exists between two vertices.

## 11. Comparing representations

| Representation | Typical memory | Checking edge \(u,v\) | Traversing neighbors |
|---|---:|---:|---:|
| Edge list | \(O(|E|)\) | \(O(|E|)\) | Must scan the list |
| Adjacency list | \(O(|V|+|E|)\) | Depends on structure; usually \(O(\deg(u))\) | \(O(\deg(u))\) |
| Adjacency matrix | \(O(|V|^2)\) | \(O(1)\) | \(O(|V|)\) |

For an undirected graph, an adjacency list stores each edge twice. For a directed graph, each arc is usually stored once in the outgoing list of its starting vertex.

A **sparse** graph has a small number of edges compared to \(|V|^2\), so an adjacency list is usually suitable. A **dense** graph has many edges, so an adjacency matrix may be more convenient.

There is no single best representation for every problem. Choose based on the most frequent operations and memory limits.

## 12. Paths in weighted graphs

The weight of a path is the sum of the weights of the edges or arcs on that path. For a path:

\[
P=(v_0,v_1,\ldots,v_k),
\]

we have:

\[
w(P)=\sum_{i=0}^{k-1}w(v_i,v_{i+1}).
\]

The **shortest path problem** finds a path with the minimum total weight between two vertices or from a source vertex to other vertices.

We must distinguish:

- Unweighted graphs: every edge is considered to have equal cost; BFS finds the path with the fewest edges.
- Non-negative weighted graphs: Dijkstra is a common choice.
- Graphs with negative-weight edges: Bellman–Ford can handle them if there is no reachable negative cycle that makes distances unbounded below.

Dijkstra is not suitable for negative-weight edges because the algorithm's greedy assumption can fail. If a negative cycle can be reached from the source, and from that cycle one can continue to a target vertex, then the cost to the target can decrease without bound by repeating the cycle; thus no finite shortest distance exists for that target vertex.

## 13. Minimum spanning tree on weighted undirected graphs

A **spanning tree** of a connected undirected graph is a subgraph that contains all vertices and is a tree. With \(n=|V|\) vertices, a spanning tree has exactly \(n-1\) edges.

If the graph is weighted, a **minimum spanning tree** (MST) is a spanning tree with the smallest total weight.

Two classic algorithms:

- **Kruskal:** sort edges in increasing order of weight, and iteratively pick an edge if it does not form a cycle with the already chosen edges.
- **Prim:** start from one vertex and expand the tree using the lightest edge connecting the current tree to an unchosen vertex.

MST is used in network design that needs to connect all points at a low total cost, such as connecting facilities with cables. MST does not solve the shortest path problem between all pairs of vertices; those two objectives are different.

## 14. Synthesis example: choosing the right model

Consider four servers A, B, C, and D.

- If we only care whether two machines have a direct connection and the connection works both ways, use an undirected graph.
- If A can send data to B but B cannot send back, use a directed graph.
- If each connection has latency, cost, or capacity, attach weights to the edges/arcs.
- If connections have both direction and latency, use a weighted directed graph.

A data model needs to retain enough information for the problem. If direction is dropped, we may create non-existent paths. If weights are dropped, we cannot compare route costs. If meaningless weights are added, an algorithm may optimize the wrong objective.

## 15. Common mistakes

| Mistake | Correct understanding |
|---|---|
| Treating an undirected edge as directed | \(\{u,v\}=\{v,u\}\); there is no separate direction of travel. |
| Assuming arc \(u\rightarrow v\) implies the reverse arc | A directed graph is not automatically bidirectional. |
| Confusing in-degree with out-degree | In-degree counts arcs entering a vertex; out-degree counts arcs leaving a vertex. |
| Summing undirected degrees and forgetting each edge is counted twice | The sum of degrees equals \(2|E|\). |
| Treating weight as always being distance | Weights can be time, cost, capacity, or penalty scores. |
| Using 0 to indicate no edge in every weight matrix | If a 0-weight edge is valid, a separate missing-edge marker is needed. |
| Storing an undirected edge at only one end in an adjacency list | To traverse neighbors from both ends, store the edge in both lists. |
| Using Dijkstra when negative edges exist | Choose an appropriate algorithm, such as Bellman–Ford. |
| Confusing shortest path with minimum spanning tree | One optimizes paths between vertices; the other minimizes total weight to connect all vertices. |
| Using an adjacency matrix for very sparse graphs without considering memory | Adjacency lists are usually more economical for sparse graphs. |

## 16. Self-check

**Question 1.** What components does a graph \(G=(V,E)\) consist of?

**Hint:** \(V\) is the set of vertices, \(E\) is the set of edges or arcs.

**Question 2.** How does an undirected edge connecting A and B differ from a directed arc \(A\rightarrow B\)?

**Hint:** An undirected edge does not distinguish the order of its two endpoints; a directed arc has a direction and does not imply the reverse arc.

**Question 3.** An undirected graph has 5 edges. What is the sum of the degrees of all vertices?

**Hint:** By the handshaking theorem, the sum of degrees is \(2\cdot5=10\).

**Question 4.** In a directed graph with 12 arcs, what are the sum of in-degrees and the sum of out-degrees respectively?

**Hint:** Each sum equals 12.

**Question 5.** Why is the adjacency matrix of an undirected graph symmetric?

**Hint:** If there is an edge between \(i\) and \(j\), then \(i\) is adjacent to \(j\) and at the same time \(j\) is adjacent to \(i\).

**Question 6.** When should an adjacency list be preferred over an adjacency matrix?

**Hint:** When the graph is sparse and we need to store it and traverse neighbors without allocating a \(|V|\times|V|\) matrix.

**Question 7.** Can a graph with negative weights use Dijkstra?

**Hint:** It should not. Dijkstra requires non-negative edge weights; Bellman–Ford can handle negative edges when there are no negative cycles causing distances to be unbounded below.

**Question 8.** What objective does a minimum spanning tree solve?

**Hint:** Connecting all vertices of a connected undirected graph with the smallest total edge weight.

## 17. Connections to subsequent topics

Undirected graphs describe two-way relationships; directed graphs describe directional relationships; weighted graphs add costs or attributes to connections. These characteristics determine how vertex degrees, paths, connectivity, and storage methods are defined.

In computer science, graphs are the foundation for networks, dependency graphs, routing, searching, structural analysis, and connection optimization. When solving a problem, identify vertices, edges/arcs, direction, and weight meaning first; then choose an appropriate edge list, adjacency list, or adjacency matrix. The right model is the basis for an algorithm to answer the real-world question correctly.
