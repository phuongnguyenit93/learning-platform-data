# Vertices, edges, and modeling relationships as graphs

In computer science, many objects have relationships with one another: users connect with other users, cities are linked to other cities by roads, tasks depend on earlier tasks, or web pages lead to other web pages. **Graph theory** provides a simple mathematical model to represent those objects and relationships. The two core components of the model are the **vertex** and the **edge**.

This lesson belongs to the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, which builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics. Knowing how to turn a relationship into a graph helps clearly describe data structures, networks, dependencies, and search problems.

## 1. What is a graph?

A graph is denoted as:

\[
G=(V,E),
\]

where:

- \(V\) is the set of **vertices**, representing the objects.
- \(E\) is the set of **edges**, representing the connection relationships between the vertices.

For example, consider:

\[
V=\{A,B,C,D\},\qquad
E=\{\{A,B\},\{A,C\},\{B,C\}\}.
\]

Three edges connect A with B, A with C, and B with C. Vertex D is not connected to any vertex.

~~~text
      A
     / \
    B---C       D
~~~

In the figure, each letter is a vertex and each line segment is an edge. A graph does not need to place vertices according to real-world coordinates; the drawing positions only make it easy to observe. What matters is which pairs of vertices are connected to each other.

An edge represents a chosen relationship in the model. For example, if vertices are users and edges represent the "following" relationship, then an edge expresses a following relationship rather than necessarily a two-way friendship.

## 2. Vertices and edges

### Vertices

A vertex is a unit representing an object in a problem. Depending on the context, a vertex can represent:

- A user in a social network.
- A city or intersection in a road network.
- A computer or router in a computer network.
- A task, module, or software package.
- A state in a finite state machine.

Vertex names are usually symbols, integers, or identifiers. We can attach additional data such as name, type, coordinates, or status to each vertex.

### Edges

An edge represents a connection between two vertices. In a simple undirected graph, the edge connecting \(u\) and \(v\) is written as:

\[
\{u,v\}.
\]

Because this pair is unordered:

\[
\{u,v\}=\{v,u\}.
\]

Therefore, the edge \(\{A,B\}\) is the exact same edge connecting B with A.

In a directed graph, an edge is called an arc and is written as an ordered pair:

\[
(u,v)\quad\text{or}\quad u\to v.
\]

Then \(u\to v\) represents a relationship from \(u\) to \(v\), and in general:

\[
(u,v)\neq(v,u).
\]

If there is an arc \(A\to B\), one cannot automatically conclude that there is an arc \(B\to A\).

## 3. Undirected graphs and directed graphs

### Undirected graphs

In an **undirected graph**, edges have no direction. If \(u\) is connected to \(v\), then \(v\) is also connected to \(u\).

For example, the relationship "two computers are directly connected by a bidirectional link" can be modeled using undirected edges:

~~~text
Router A ----- Router B
    |              |
    |              |
Router C ----- Router D
~~~

Undirected graphs are suitable for symmetric relationships such as:

- Two people are friends with each other according to a bidirectional relationship definition.
- Two intersections have a connecting road that allows travel in both directions.
- Two terminals are connected by an undirected wire.

### Directed graphs

In a **directed graph** (or digraph), each edge has a definite direction.

For example, the relationship "page A contains a link leading to page B" can be represented as:

~~~text
Page A -----> Page B
   |             |
   v             v
Page C <----- Page D
~~~

Directed graphs are suitable for asymmetric relationships:

- User A follows user B.
- Task B depends on task A.
- A web page links to another page.
- A state transitions to the next state.

When modeling dependencies, a consistent direction must be chosen. For instance, if the edge \(A\to B\) means "B requires A to finish first", use that same convention for all edges.

### Comparison

| Feature | Undirected graph | Directed graph |
|---|---|---|
| Edge | Unordered pair \(\{u,v\}\) | Ordered pair \((u,v)\) |
| Meaning | Bidirectional relationship | Directed relationship |
| Swapping the two endpoints | Does not create a new edge | May create a different arc |
| Examples | Two-way roads, friendships | Following, web links, dependencies |

## 4. Simple graphs, loops, and parallel edges

A **simple graph** is an undirected graph with no loops and no parallel edges:

- There is no edge connecting a vertex to itself.
- Between any two distinct vertices, there is at most one edge.

In some models, we need to allow other structures:

- **Loop**: an edge connecting a vertex to itself, for instance a state that can transition back to itself.
- **Parallel edges**: multiple distinct edges connecting the same pair of vertices, for instance two cities having multiple independent routes.
- **Multigraph**: a model that allows parallel edges; depending on convention, loops may also be allowed.

If multiple connections between the same two vertices have different attributes, merging them into a single edge can lose information. In that case, one should use a multigraph or store each edge as a separate object.

Not every problem needs loops or parallel edges. Choose the type of graph that matches the meaning of the data.

## 5. Weighted graphs

In a **weighted graph**, each edge is assigned a value called a weight:

\[
w:E\to\mathbb{R}.
\]

Weights can represent distance, time, cost, capacity, or reliability. For example:

~~~text
       5
   A ------- B
    \       /
   2 \     / 3
      \   /
        C
~~~

Here edge A–B has weight 5, A–C has weight 2, and C–B has weight 3. If weights are distances, the route A–C–B has total length \(2+3=5\).

Weights do not by themselves determine whether edges are directed or undirected. We can have weighted undirected graphs or weighted directed graphs.

When building a model, the units and interpretation of weights must be specified. For example, time weights measured in minutes cannot be added directly to cost weights measured in currency without a conversion rule.

## 6. Degree of a vertex

In an undirected graph, the **degree** of a vertex \(v\), denoted \(\deg(v)\), is the number of edges incident to that vertex. Put simply, the degree tells how many connections touch the vertex.

For the graph:

\[
V=\{A,B,C,D\},\quad
E=\{\{A,B\},\{A,C\},\{B,C\}\},
\]

we have:

\[
\deg(A)=2,\quad
\deg(B)=2,\quad
\deg(C)=2,\quad
\deg(D)=0.
\]

A vertex of degree \(0\) is called an **isolated vertex**. A vertex of degree \(1\) is sometimes called a leaf.

### Handshaking theorem

For a finite undirected graph:

\[
\boxed{\sum_{v\in V}\deg(v)=2|E|.}
\]

Each edge has two endpoints and contributes \(1\) to the degree of each endpoint, so when summing the degrees of all vertices, each edge is counted twice.

In the example above:

\[
2+2+2+0=6=2\cdot3.
\]

Corollary: the sum of the degrees of all vertices in an undirected graph is always an even number. Therefore, the number of vertices with odd degree is always even.

If the graph has loops, the standard degree convention must be used: one loop contributes \(2\) to the degree of the vertex it connects. Then the handshaking theorem still holds.

### Degree in a directed graph

For a directed graph, we distinguish:

- **In-degree** \(\deg^-(v)\): the number of arcs entering \(v\).
- **Out-degree** \(\deg^+(v)\): the number of arcs leaving \(v\).

Example:

~~~text
A -----> B -----> C
 \                 ^
  \--------------/
~~~

The arcs are \(A\to B\), \(B\to C\), \(A\to C\). Then:

| Vertex | In-degree | Out-degree |
|---|---:|---:|
| A | 0 | 2 |
| B | 1 | 1 |
| C | 2 | 0 |

In every finite directed graph:

\[
\sum_{v\in V}\deg^-(v)
=
\sum_{v\in V}\deg^+(v)
=|E|.
\]

Each arc has exactly one starting vertex and one ending vertex, so it is counted once in the sum of out-degrees and once in the sum of in-degrees.

## 7. Paths, cycles, and connectivity

### Paths

A **simple path** is a sequence of non-repeating vertices in which each consecutive pair of vertices is connected by an edge; for a directed graph, the arcs must follow the correct direction. For example:

\[
A\to B\to C
\]

is a directed path if the two arcs \(A\to B\) and \(B\to C\) exist.

The length of a path is the number of edges or arcs traversed. In a weighted graph, the total weight of a path is the sum of the weights of the edges or arcs on that path.

### Cycles

A **simple cycle** is a closed walk that starts and ends at the same vertex without repeating intermediate vertices. For example:

\[
A\to B\to C\to A.
\]

A cycle can represent a dependency loop, a connection ring, or a route returning to the starting point.

### Connectivity in undirected graphs

An undirected graph is called **connected** if for every pair of distinct vertices, there exists a path connecting them. If not connected, the graph is divided into **connected components**.

In the example, A, B, and C form one connected component, while D is a separate component because D is isolated.

### Connectivity in directed graphs

For directed graphs, we distinguish:

- **Strongly connected:** from every vertex there is a directed path to every other vertex.
- **Weakly connected:** if the directions of the arcs are ignored, the resulting undirected graph is connected.

These two concepts are different. A graph can be weakly connected without being strongly connected because some pairs of vertices cannot reach each other following the arc directions.

## 8. Relations and graphs

A binary relation \(R\) from set \(A\) to set \(B\) is a subset of the Cartesian product:

\[
R\subseteq A\times B.
\]

If \(A=B=V\), we have a relation on set \(V\). Each pair \((u,v)\in R\) can be represented by an arc \(u\to v\) in a directed graph.

Therefore, a relation on a single set can be viewed as a directed graph:

\[
G_R=(V,E),\qquad
E=\{(u,v)\mid uRv\}.
\]

### Symmetric relations and undirected graphs

A relation \(R\) is symmetric if:

\[
uRv\implies vRu.
\]

When a relation is symmetric and pairs \((u,u)\) are not considered, we can represent it using an undirected graph: two arcs \(u\to v\) and \(v\to u\) are merged into a single edge \(\{u,v\}\).

For example, if the relation "participates in the same group" is defined symmetrically, an undirected edge can represent two people belonging to that group.

### Reflexive relations and loops

A relation \(R\) is reflexive if:

\[
\forall u\in V,\quad uRu.
\]

In a directed graph fully representing a relation, reflexivity corresponds to each vertex having a loop \(u\to u\).

If loops are omitted for a cleaner drawing, it must be clearly stated that the diagram only shows relationships between distinct vertices; the reflexive pairs still belong to the mathematical relation.

### Transitive relations

A relation \(R\) is transitive if:

\[
uRv\land vRw\implies uRw.
\]

In a directed graph, if there are arcs \(u\to v\) and \(v\to w\), transitivity requires that the arc \(u\to w\) also exists. For example, the relation "is an ancestor of" is transitive: if A is an ancestor of B and B is an ancestor of C, then A is an ancestor of C.

Graphs help visualize the structure of a relation, while reflexivity, symmetry, and transitivity are logical conditions that need to be checked on pairs of vertices.

## 9. Examples of turning real-world problems into graphs

### Friendship network

Suppose each person is a vertex. Connect two vertices with an undirected edge if the two people are defined as friends of each other under a two-way relationship.

- Vertices: users.
- Edges: friendship relationship.
- Degree: number of direct friends of a person.
- Path: chain of connections through intermediaries.
- Connected component: a group of people who can connect with one another through friendship relationships.

If the data is "A follows B", directed arcs must be used because A following B does not mean B follows A.

### Road traffic network

- Vertices: intersections or locations.
- Edges: road segments connecting two locations.
- Direction: undirected if travel is allowed in both directions; directed if one-way street.
- Weight: distance, travel time, or cost.

A route is a path. Finding the shortest route by distance or fastest route by time are problems on weighted graphs.

### Dependencies between tasks

Suppose task B can only be executed after A completes. We represent this with the arc:

\[
A\to B.
\]

Vertices represent tasks; arcs represent precedence constraints. If the dependency graph has a cycle, no linear order exists that satisfies all precedence constraints. A directed acyclic graph (DAG) is a commonly used model for schedulable dependencies.

### Links between web pages

Each page is a vertex; the arc \(A\to B\) indicates that page A has a link to page B. Out-degree is the number of outgoing links, and in-degree is the number of links pointing to the page. This is a natural example of a directed graph.

## 10. Representing graphs in a computer

There are many ways to store a graph. Two common structures are the **adjacency list** and the **adjacency matrix**.

### Adjacency list

For each vertex, store the list of vertices adjacent to it. For example, the undirected graph:

\[
V=\{A,B,C,D\},\quad
E=\{\{A,B\},\{A,C\},\{B,C\}\}
\]

can be represented as:

~~~text
A: B, C
B: A, C
C: A, B
D: (rỗng)
~~~

In an undirected graph, each edge \(\{u,v\}\) appears in the lists of both \(u\) and \(v\). In a directed graph, the adjacency list usually stores the destination vertices of outgoing arcs.

Adjacency lists are usually suitable for sparse graphs, meaning the number of edges is small compared to the maximum possible number of edges.

### Adjacency matrix

With \(n=|V|\) vertices numbered from \(0\) to \(n-1\), the adjacency matrix \(A\) is an \(n\times n\) matrix:

\[
A[i][j]=
\begin{cases}
1 & \text{if there is an edge or arc }i\to j,\\
0 & \text{if there is none.}
\end{cases}
\]

For a simple undirected graph, the adjacency matrix is symmetric:

\[
A[i][j]=A[j][i].
\]

For example, in vertex order A, B, C, D:

\[
A=
\begin{bmatrix}
0&1&1&0\\
1&0&1&0\\
1&1&0&0\\
0&0&0&0
\end{bmatrix}.
\]

For a directed graph, the matrix is not necessarily symmetric. For a weighted graph, one can store the weight instead of \(1\), and use a special value to represent the absence of an edge.

### Comparing the two representations

| Criterion | Adjacency list | Adjacency matrix |
|---|---|---|
| Memory | \(O(|V|+|E|)\) | \(O(|V|^2)\) |
| Traversing adjacent vertices | Efficient when edges are few | Must scan the entire row |
| Checking a specific edge | Depends on list structure | \(O(1)\) |
| Suitable for | Sparse graphs | Dense graphs or frequent edge queries |

Choosing a storage structure depends on the number of vertices, the number of edges, and the operations the program needs to perform.

### Java example with an adjacency list

The following code creates a simple undirected graph using Map and Set:

~~~java
import java.util.*;

class UndirectedGraph {
    private final Map<String, Set<String>> graph = new HashMap<>();

    void addVertex(String vertex) {
        graph.putIfAbsent(vertex, new HashSet<>());
    }

    void addUndirectedEdge(String u, String v) {
        if (u.equals(v)) {
            throw new IllegalArgumentException("Simple graph has no self-loop");
        }
        addVertex(u);
        addVertex(v);
        graph.get(u).add(v);
        graph.get(v).add(u);
    }
}
~~~

Both directions are added to the adjacency list to represent an undirected edge. Using Set avoids storing duplicate edges between the same two vertices in a simple graph model. If the problem allows parallel edges, a structure that stores multiple edges must be used instead of Set.

## 11. Process for modeling a relationship as a graph

When converting a real-world problem into a graph, follow this sequence:

1. **Identify the objects:** which types of objects will become vertices?
2. **Define the relationship:** when are two objects considered connected?
3. **Choose the direction:** is the relationship symmetric? If not, what meaning does the arc direction represent?
4. **Determine repetition and loops:** can two vertices have multiple distinct connections? Can an object relate to itself?
5. **Determine weights:** do edges carry distance, time, cost, or any quantitative attribute?
6. **Choose the representation:** adjacency list, adjacency matrix, or a dedicated edge structure.
7. **Test with a small example:** list the real-world vertices and relationships, then verify each edge against the definition.

A good model must preserve the meaning of the relationship. If an edge represents "can travel directly from A to B", it must not be interpreted as "A and B can communicate bidirectionally" when the graph is directed.

## 12. Common mistakes

- **Confusing vertices with edges:** vertices are objects; edges are relationships between objects.
- **Assuming every edge is undirected by default:** following, dependency, and web page link relationships are usually directed.
- **Reversing arc direction:** \(u\to v\) and \(v\to u\) can have different meanings.
- **Losing parallel edges:** multiple independent routes or links may need to be stored separately.
- **Not specifying the meaning of weights:** the unit and quantity that a weight measures must be clearly stated.
- **Confusing a path with a direct edge:** two vertices can be connected through multiple edges even if there is no direct edge connecting them.
- **Confusing weak connectivity with strong connectivity:** in a directed graph, the direction of the arcs must be considered.
- **Using a matrix for large and sparse graphs without considering memory:** a matrix always requires \(O(|V|^2)\) cells.
- **Treating the drawing as the definition:** the positions of vertices on the page do not change the graph; only the vertex set and edge set determine the structure.

## 13. Self-check exercises

**Exercise 1.** Given \(V=\{A,B,C,D\}\) and \(E=\{\{A,B\},\{A,C\},\{B,C\}\}\). How many vertices and how many edges are there? Which vertex is isolated?

**Exercise 2.** Compute the degree of each vertex in the graph from Exercise 1 and verify the handshaking theorem.

**Exercise 3.** Should the relationship "A sends an email to B" be modeled with a directed or undirected graph? Explain.

**Exercise 4.** A directed graph has the arcs \(A\to B\), \(A\to C\), \(C\to B\). Compute the in-degree and out-degree of A, B, and C.

**Exercise 5.** Write the adjacency list and adjacency matrix of the undirected graph with \(V=\{A,B,C\}\), \(E=\{\{A,B\},\{B,C\}\}\).

**Exercise 6.** A system has 6 tasks; B depends on A, C depends on A, D depends on B and C. Describe the arcs under the convention "predecessor task \(\to\) successor task".

**Exercise 7.** Distinguish between strong connectivity and weak connectivity in a directed graph.

### Suggested answers

1. There are 4 vertices and 3 edges. D is the isolated vertex.
2. \(\deg(A)=2,\deg(B)=2,\deg(C)=2,\deg(D)=0\). Sum of degrees \(=6=2|E|=2\cdot3\).
3. Use a directed graph, because A sending to B does not imply B sends to A.
4. A: in-degree 0, out-degree 2; B: in-degree 2, out-degree 0; C: in-degree 1, out-degree 1.
5. Adjacency list: A: B; B: A, C; C: B. The matrix in the order A, B, C is \(\begin{bmatrix}0&1&0\\1&0&1\\0&1&0\end{bmatrix}\).
6. The arcs are: \(A\to B\), \(A\to C\), \(B\to D\), \(C\to D\). The remaining two tasks have no stated dependency relationships.
7. Strong connectivity requires a directed path between every pair of vertices in both directions; weak connectivity only requires the graph obtained after ignoring directions to be connected.

## Conclusion

A graph \(G=(V,E)\) represents objects as vertices and connection relationships as edges. Undirected graphs fit two-way relationships; directed graphs preserve the direction of relationships; weighted graphs add quantitative information to edges. Vertex degrees, paths, and connectivity describe the connection structure. A binary relation on a set can be represented by a directed graph, from which properties such as reflexivity, symmetry, and transitivity can be studied through edge structure. When modeling, the exact meanings of vertices, edges, directions, weights, and constraints must be determined so that the graph accurately reflects the problem.
