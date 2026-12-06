# Relationship between vertices, edges, and connectivity

In a connected network, the number of objects and the number of links between them are closely related. A network can connect all objects together with very few edges if no loops are formed; conversely, adding edges can create many redundant connection paths. Graph theory describes this relationship precisely. For trees, an important result is that **a tree with \(n\) vertices always has exactly \(n-1\) edges**. That result links the number of vertices, the number of edges, and connectivity, while helping recognize tree structures in many computer science problems.

This lesson belongs to the module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, building mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics. Understanding the relationship between vertex count, edge count, and connectivity helps analyze networks, tree data structures, dependency graphs, and spanning tree construction algorithms.

## 1. Review of graphs and connectivity

An undirected graph is denoted by:

\[
G=(V,E),
\]

where \(V\) is the vertex set and \(E\) is the edge set. Each edge connects a pair of vertices. In this lesson, unless stated otherwise, we consider finite undirected graphs with no loops and no parallel edges.

The number of vertices and the number of edges are denoted respectively by:

\[
n=|V|,\qquad m=|E|.
\]

### Paths and connectivity

A path between two vertices is a sequence of edges connecting the starting vertex to the ending vertex. A graph is called **connected** if between every pair of distinct vertices there exists at least one path.

~~~text
Đồ thị liên thông             Đồ thị không liên thông

    A ----- B                   A ----- B
    |       |                   |
    C ----- D                   C       D
~~~

In the left figure, every vertex is reachable from every other vertex. In the right figure, D is separated from the group A, B, C, so the graph is disconnected.

If a graph is disconnected, it is partitioned into **connected components**. Each component is a maximal connected subgraph: no other vertex of the graph can be added to it while preserving that property.

## 2. A tree is a connected graph with no cycles

A **tree** is an undirected graph that is connected and has no cycles.

- Connectivity ensures that all vertices can reach one another.
- Having no cycles ensures that no closed loops exist.

Example:

~~~text
        A
       / \
      B   C
     /     \
    D       E
~~~

The graph above has 5 vertices and 4 edges. It is connected and has no cycles, so it is a tree.

Conversely, if we add edge B–C, we create the cycle A–B–C–A. The graph remains connected but is no longer a tree.

### Rooted trees and unrooted trees

In graph theory, trees often do not have a designated root vertex. When a vertex is chosen as the root, we obtain a **rooted tree**; the concepts of parent, child, ancestor, and descendant are defined relative to that root.

Choosing a root does not change the number of vertices or edges. An unrooted tree can be oriented from any vertex to provide a rooted-tree view.

## 3. Fundamental theorem: a tree with n vertices has n−1 edges

**Theorem:** Every finite tree with \(n\geq1\) vertices has exactly:

\[
\boxed{m=n-1}
\]

edges.

Examples:

| Number of vertices \(n\) | Number of edges of tree \(m=n-1\) |
|---:|---:|
| 1 | 0 |
| 2 | 1 |
| 3 | 2 |
| 4 | 3 |
| 5 | 4 |
| 10 | 9 |
| 100 | 99 |

The case of a tree with only one vertex still holds: no edge is needed for a vertex to connect to itself, and that graph is connected by definition.

### Intuition

Start from a single isolated vertex. To add a new vertex while preserving the tree structure, connect the new vertex by exactly one edge to an existing vertex. Each addition of a vertex increases the vertex count by 1 and the edge count by 1 as well.

From the initial state of 1 vertex and 0 edges, after \(n-1\) vertex additions we have \(n\) vertices and \(n-1\) edges.

If we add an edge connecting two vertices that are already connected by a path, the new edge creates a cycle. If we add a vertex without an edge connecting it to the existing part, the graph loses connectivity. Thus, adding exactly one edge for each new vertex satisfies both requirements of a tree.

## 4. Proof of the theorem by induction on the number of vertices

We prove that every tree with \(n\geq1\) vertices has \(n-1\) edges.

### Base case

For \(n=1\), the tree has only one vertex and no edges:

\[
m=0=1-1.
\]

The statement holds.

### Inductive step

Assume every tree with \(k\geq1\) vertices has \(k-1\) edges. Consider a tree \(T\) with \(k+1\) vertices.

A finite tree with at least two vertices always has a **leaf vertex**, that is, a vertex of degree 1. We can see this by taking a longest simple path in the tree. An endpoint of the path cannot have a neighbor other than the next vertex on the path:

- If it has a neighbor not yet on the path, we can extend the path, contradicting maximality.
- If it has another neighbor already on the path, we create a cycle, contradicting the definition of a tree.

Hence the endpoint is a leaf vertex.

Let \(v\) be a leaf vertex of \(T\). Delete \(v\) and the unique edge incident to it. The remaining graph:

- Has no cycles because it is a subgraph of an acyclic graph.
- Remains connected: any path between two remaining vertices does not need to pass through the leaf vertex \(v\) in the middle of the path, because \(v\) has only one edge.

Thus the remaining graph is a tree with \(k\) vertices. By the inductive hypothesis, it has \(k-1\) edges. Restoring the deleted leaf vertex \(v\) and edge, we obtain:

\[
m=(k-1)+1=k.
\]

The original graph has \(k+1\) vertices, so:

\[
m=(k+1)-1.
\]

Thus the statement holds for \(k+1\). By the principle of induction, every tree with \(n\geq1\) vertices has exactly \(n-1\) edges.

## 5. Equivalent ways to identify a tree

For a finite undirected graph \(G\) with \(n\geq1\) vertices, the following statements are equivalent:

1. \(G\) is connected and has no cycles.
2. \(G\) is connected and has exactly \(n-1\) edges.
3. \(G\) has no cycles and has exactly \(n-1\) edges.
4. Between each pair of distinct vertices there is a unique simple path.
5. \(G\) is minimally connected: removing any edge causes the graph to lose connectivity.
6. \(G\) is maximally acyclic in the sense that adding any new edge between two non-adjacent vertices creates a cycle.

These descriptions help verify tree structure from different kinds of information: connectivity, edge count, cycles, or paths.

### Why are connectivity and n−1 edges enough to be a tree?

Suppose \(G\) is connected and has \(n-1\) edges. Every finite connected graph contains a spanning tree, that is, a subgraph containing all \(n\) vertices that is a tree.

By the theorem just proved, that spanning tree has \(n-1\) edges. But \(G\) also has only \(n-1\) edges, so there are no other edges outside those of the spanning tree. Therefore \(G\) itself is a tree and has no cycles.

### Why are acyclicity and n−1 edges enough to be connected?

A graph with no cycles is a **forest**. If a forest has \(n\) vertices and \(c\) connected components, each component is a tree. Summing the edge counts of the components gives:

\[
m=n-c.
\]

If \(m=n-1\), we have:

\[
n-1=n-c\implies c=1.
\]

Thus the graph has only one connected component, meaning it is connected. Combined with having no cycles, it is a tree.

## 6. A connected graph needs at least n−1 edges

**Theorem:** Every finite connected undirected graph with \(n\geq1\) vertices satisfies:

\[
\boxed{m\geq n-1.}
\]

One proof is to start from a vertex and follow edges to expand the set of visited vertices. Because the graph is connected, if there are still unvisited vertices, there must be at least one edge connecting the visited set to an unvisited vertex. Each expansion step requires a new edge and adds at least one new vertex. To visit all \(n\) vertices, at least \(n-1\) distinct edges are needed.

Another perspective is that a connected graph has a spanning tree. A spanning tree has \(n-1\) edges and is a subgraph of the original graph, so the original graph must have at least \(n-1\) edges.

### When does equality hold?

For a connected graph:

\[
m=n-1
\]

if and only if the graph is a tree.

- If it is a tree, the fundamental theorem gives \(m=n-1\).
- If it is connected and has \(n-1\) edges, the equivalent characterization in the previous section shows that the graph has no cycles.

Therefore \(n-1\) is the minimum number of edges needed to connect \(n\) vertices into a connected network.

### What if there are more than n−1 edges?

A connected graph with \(m>n-1\) edges has at least one cycle. Indeed, it has a spanning tree with \(n-1\) edges; the remaining edges lie outside the spanning tree. Adding an edge connecting two vertices that already have a path in the spanning tree creates a cycle.

For example, with 5 vertices:

- 4 edges can form a tree.
- 5 edges in a connected graph definitely have a cycle.
- 7 edges also have a cycle and provide extra redundant connections.

Having more than \(n-1\) edges does not by itself tell how many simple cycles the graph has, but for a connected graph it indicates there are excess edges compared to a spanning tree.

## 7. Formula for a forest: m=n−c

A **forest** is an undirected graph with no cycles; each connected component of a forest is a tree. If a forest has:

- \(n\) vertices;
- \(c\) connected components;
- \(m\) edges;

then:

\[
\boxed{m=n-c.}
\]

### Proof

Let the \(i\)-th component have \(n_i\) vertices and \(m_i\) edges. Because each component is a tree:

\[
m_i=n_i-1.
\]

Summing over the \(c\) components:

\[
\begin{aligned}
m
&=\sum_{i=1}^{c}m_i\\
&=\sum_{i=1}^{c}(n_i-1)\\
&=\left(\sum_{i=1}^{c}n_i\right)-c\\
&=n-c.
\end{aligned}
\]

### Example

A forest has 12 vertices and 4 connected components. The number of edges is:

\[
m=12-4=8.
\]

If we add an edge connecting two different components, the number of vertices stays unchanged, the number of edges increases by 1, and the number of components decreases by 1. The formula still holds:

\[
(m+1)=n-(c-1).
\]

If we add an edge between two vertices already in the same component, we create a cycle; the number of components does not change and the graph is no longer a forest.

### Edge bound for a graph with c components

For any graph with \(n\) vertices and \(c\) connected components, we always have:

\[
\boxed{m\geq n-c.}
\]

Each connected component has at least \(n_i-1\) edges. Equality holds if and only if every component is a tree, that is, the graph is a forest.

## 8. Unique path between two vertices in a tree

In a tree, between any two distinct vertices there is a **unique simple path**.

### Existence of a path

Because a tree is connected, between any two vertices there is at least one path.

### Uniqueness

Suppose there are two different simple paths connecting \(u\) and \(v\). The two paths must diverge at some point and meet again at a later point. Combining the two different segments between the two meeting points forms a cycle.

This contradicts the assumption that a tree has no cycles. Hence the simple path is unique.

This property is very useful in tree data structures: between two nodes there is only one path, so operations like finding a common ancestor, distance, or path between two nodes have a clear structure.

## 9. Spanning tree of a connected graph

A **spanning tree** of a connected graph \(G\) is a subgraph:

\[
T=(V,E_T),\qquad E_T\subseteq E,
\]

that contains all vertices of \(G\) and is a tree.

Because a spanning tree has \(n\) vertices, it has exactly \(n-1\) edges. Hence:

- A connected graph has at least \(n-1\) edges.
- Edges can be removed from a connected graph while keeping connectivity until a spanning tree remains.
- Every edge outside the spanning tree is an extra edge that creates a cycle when added to the tree.

~~~text
Đồ thị liên thông có cạnh dư       Một cây khung có thể chọn

       A ----- B                         A ----- B
       | \   /                           |
       |  \ /                            |
       C---D                             C     D
~~~

The figure on the right illustrates one choice of spanning tree: keeping edges A–B, A–C, B–D (other choices can also be valid). A spanning tree connects all vertices without keeping redundant cycle-creating edges.

If the original graph is disconnected, we can take one spanning tree for each component. Their union is a spanning forest with \(n-c\) edges.

## 10. Cycle rank and number of redundant edges

For an undirected graph with \(n\) vertices, \(m\) edges, and \(c\) connected components, the number of edges that need to be removed to obtain a spanning forest is:

\[
m-(n-c)=m-n+c.
\]

The quantity:

\[
\boxed{\mu=m-n+c}
\]

is called the **cyclomatic number** (cycle rank or cyclomatic number). It counts the excess edges relative to a spanning forest and is also the number of independent cycles in the algebraic sense of graphs.

For a connected graph \(c=1\):

\[
\mu=m-n+1.
\]

For example, a connected graph with 6 vertices and 8 edges has:

\[
\mu=8-6+1=3.
\]

This indicates there are 3 edges outside a spanning tree. It does not necessarily mean there are exactly 3 distinct simple cycles, because many simple cycles can be formed from different combinations of edges.

For a tree, \(m=n-1\), \(c=1\), so \(\mu=0\): no cycles.

## 11. Connection to data structures and algorithms

### Trees representing hierarchical data

In directory trees, syntax trees, or search trees:

- Each file, directory, or syntax node can be a vertex.
- Parent–child relationships are edges.
- A tree structure with \(n\) nodes has \(n-1\) parent–child links if every node (except the root) has exactly one parent.

In a rooted tree, every non-root node has exactly one edge connecting it to its parent. There are \(n-1\) non-root nodes, so there are \(n-1\) parent–child edges.

### Minimum spanning tree

In a weighted network, it may be necessary to connect all vertices with the smallest total edge cost. A **minimum spanning tree** (MST) is a spanning tree with the smallest total weight.

Because every spanning tree of a graph with \(n\) vertices has \(n-1\) edges, algorithms such as Kruskal and Prim only need to select \(n-1\) edges such that the graph remains connected and acyclic.

### Union-Find and number of components

In a Disjoint Set Union (DSU) structure, each time two different components are merged by an edge, the number of components decreases by 1. Starting from \(n\) isolated vertices and performing \(n-c\) successful merges yields \(c\) components. The chosen edges form a forest because each edge only connects two different components, creating no cycles.

This is a direct application of the formula:

\[
m=n-c.
\]

## 12. Example algorithm to check if a graph is a tree

For a simple undirected graph with \(n\geq1\) vertices, we can check if it is a tree using two conditions:

1. The graph is connected.
2. It has exactly \(n-1\) edges.

We use depth-first search (DFS) or breadth-first search (BFS) to count the number of vertices reachable from a starting vertex. If all \(n\) vertices are counted and the number of edges equals \(n-1\), the graph is a tree.

### Pseudocode

~~~text
isTree(G):
    n = number of vertices
    m = number of edges

    if n == 0:
        return false

    if m != n - 1:
        return false

    visited = DFS(G, any vertex)
    return number of visited vertices == n
~~~

The condition \(n\geq1\) is used under the convention that a tree has at least one vertex. Some texts have their own convention for the empty graph; in that case, follow the chosen definition.

### Java example

The following code checks a simple undirected graph stored as an adjacency list. The adjacency list must store each edge at both endpoints:

~~~java
import java.util.*;

static boolean isTree(List<List<Integer>> graph, int edgeCount) {
    int n = graph.size();
    if (n == 0 || edgeCount != n - 1) {
        return false;
    }

    boolean[] visited = new boolean[n];
    Deque<Integer> stack = new ArrayDeque<>();
    stack.push(0);
    visited[0] = true;
    int reached = 0;

    while (!stack.isEmpty()) {
        int u = stack.pop();
        reached++;

        for (int v : graph.get(u)) {
            if (!visited[v]) {
                visited[v] = true;
                stack.push(v);
            }
        }
    }

    return reached == n;
}
~~~

The first condition checks the edge count. DFS checks connectivity. For a simple undirected graph, these two conditions are sufficient to conclude it is a tree.

The complexity of DFS with an adjacency list is \(O(n+m)\); checking the edge count takes \(O(1)\) if the edge count is already provided. Total time is \(O(n+m)\), and auxiliary memory for the visited array and stack is \(O(n)\).

The pseudocode and code snippet above assume the input is a valid simple undirected graph with no out-of-range neighbor indices. If the input is a multigraph or has loops, one must standardize how edges are counted and adjust the check according to the definition of a tree being used.

## 13. Common mistakes

- **Assuming \(n-1\) edges are enough to be a tree:** the graph must also be connected or have no cycles. A triangle plus an isolated vertex has 4 vertices and 3 edges, yet is not a tree.
- **Assuming connectivity is enough:** a connected graph may have cycles and more than \(n-1\) edges.
- **Confusing a forest with a tree:** a forest has no cycles, but may have multiple connected components.
- **Forgetting the one-vertex case:** a one-vertex tree has 0 edges and is still connected.
- **Applying \(m=n-c\) to every graph:** this formula holds for forests; for an arbitrary graph, only the bound \(m\geq n-c\) holds.
- **Confusing the number of excess edges with the number of simple cycles:** \(m-n+c\) is the cyclomatic number, not the total number of simple cycles.
- **Counting edges twice in an adjacency list:** an undirected adjacency list stores an edge at both endpoints, but the edge counter is usually incremented only once per added edge.
- **Ignoring the undirected assumption:** the theorems \(m=n-1\) for trees and \(m\geq n-1\) for connected graphs here apply to finite undirected graphs.

## 14. Self-check exercises

**Exercise 1.** A tree has 17 vertices. How many edges does it have?

**Exercise 2.** A connected undirected graph has 12 vertices and 11 edges. What can be concluded about the graph?

**Exercise 3.** A graph has 8 vertices, 6 edges, and no cycles. How many connected components are there?

**Exercise 4.** A graph has 10 vertices and 3 connected components. What is the minimum number of edges for the graph to have exactly 3 connected components?

**Exercise 5.** A connected graph has 9 vertices and 13 edges. How many edges lie outside a spanning tree? What is the cyclomatic number?

**Exercise 6.** Explain why between any two vertices in a tree there is only one simple path.

**Exercise 7.** Why does deleting a leaf vertex and its incident edge from a tree with at least two vertices leave a tree?

**Exercise 8.** A graph has 5 vertices and 4 edges consisting of a triangle together with an edge connecting the remaining two vertices. Is the graph a tree? Explain using connectivity and cycles.

### Suggested answers

1. \(m=17-1=16\) edges.
2. Because the graph is connected and has \(12-1=11\) edges, it is a tree.
3. For a forest \(m=n-c\), so \(c=n-m=8-6=2\) components.
4. The minimum bound is \(m=n-c=10-3=7\) edges; achieved when each component is a tree.
5. A spanning tree has \(9-1=8\) edges. There are \(13-8=5\) excess edges, so the cyclomatic number is \(\mu=13-9+1=5\).
6. Connectivity guarantees at least one path. If there were two different simple paths, the part where they diverge and meet again would form a cycle, contradicting the acyclicity of a tree.
7. A leaf vertex has only one edge. Deleting it cannot break any path between two remaining vertices; the remaining graph stays connected and acyclic.
8. Not a tree. The triangle creates a cycle; at the same time, the graph is disconnected between the two groups of vertices, violating both conditions of the definition of a tree.

## Conclusion

For a finite undirected tree with \(n\geq1\) vertices, the number of edges is always \(n-1\). A connected undirected graph has at least \(n-1\) edges and achieves this exact bound when it is a tree. A forest with \(n\) vertices and \(c\) connected components has \(n-c\) edges; for any graph, \(m\geq n-c\), with equality holding exactly when the graph is a forest. These relationships allow identifying trees, building spanning trees, checking connectivity structures, and understanding redundant edges in networks.
