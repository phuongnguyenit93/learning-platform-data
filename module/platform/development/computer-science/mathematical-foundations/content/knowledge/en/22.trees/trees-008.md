# Spanning trees and their relationship to the underlying graph

## 1. Why do we need spanning trees?

In a communication network, road system, or device connection network, we often want to preserve the ability to travel from every point to every other point while removing redundant connections. A network with cycles remains connected if some edges on cycles are removed. We can continue removing edges until the network has no cycles while keeping all vertices connected to one another.

The result is a **spanning tree**: a tree containing all vertices of the original graph and using only edges originally present in that graph. A spanning tree retains the core connectivity structure while eliminating cycles.

This concept is useful in network design, discovering connectivity structure, building routing systems, broadcasting messages, and finding minimum spanning trees when connections have different costs.

## 2. Definition of a spanning tree

Consider a finite undirected graph \(G=(V,E)\). A subgraph \(T=(V,E_T)\) is called a **spanning tree of \(G\)** if:

1. \(E_T\subseteq E\): every edge of \(T\) is an edge of the underlying graph.
2. \(T\) contains all vertices of \(G\), meaning the vertex set remains \(V\).
3. \(T\) is connected.
4. \(T\) contains no cycles.

Because \(T\) is both connected and acyclic, it is a tree. A spanning tree has the same vertex set as the underlying graph, but usually has fewer edges.

A graph has a spanning tree if and only if it is connected. If \(G\) is connected, we can choose a spanning tree. If \(G\) is disconnected, there cannot be a single spanning tree containing all vertices because there is no edge in the underlying graph connecting the connected components to one another.

For a disconnected graph, the corresponding concept is a **spanning forest**: an acyclic subgraph containing all vertices and having the same connected components as the underlying graph. Each component of the spanning forest is a spanning tree of the corresponding connected component in \(G\).

## 3. Basic properties

Suppose \(G\) is connected with \(n\) vertices and \(T\) is a spanning tree of \(G\).

### 3.1. A spanning tree has exactly \(n-1\) edges

Every tree with \(n\) vertices has exactly

\[
|E_T|=n-1
\]

edges. Therefore, every spanning tree of the same connected graph has the same number of edges, even though the chosen edge sets may differ.

This can be proved by induction on the number of vertices. For \(n=1\), the tree has only one vertex and no edges, so the number of edges is \(0=n-1\). For a tree with at least two vertices, there always exists a leaf (a vertex of degree 1). Removing the leaf along with the edge connecting it to the rest leaves a tree with \(n-1\) vertices. By the inductive hypothesis, the smaller tree has \(n-2\) edges; adding back the edge connecting the leaf gives \(n-1\) edges for the original tree.

### 3.2. There is a unique simple path between two vertices

For any two vertices \(u,v\in V\), in the spanning tree \(T\) there exists a unique simple path connecting \(u\) and \(v\).

- Connectivity guarantees the existence of at least one path.
- If there were two different simple paths between the same two vertices, their union would contain a cycle, contradicting the condition that \(T\) has no cycles.

This is an important difference between a spanning tree and the underlying graph: in \(G\), two vertices may have many different paths; in \(T\), the simple path between them is unique.

### 3.3. Removing an edge of a spanning tree breaks connectivity

Every edge of a tree is a bridge of that tree itself. If an edge \(e\in E_T\) is removed, the two endpoints of the edge no longer have an alternative path in \(T\), so the tree splits into exactly two connected components.

Therefore, no further edge can be removed from \(T\) while keeping all vertices connected. A spanning tree is a connected subgraph that is **minimal under edge inclusion**.

This does not mean that every edge of a spanning tree is a bridge in the underlying graph \(G\). An edge can be a bridge in \(T\) without being a bridge in \(G\), because the underlying graph may contain an alternative path through edges that were excluded from the spanning tree.

### 3.4. Adding an edge outside the tree creates a unique cycle

If \(e=uv\in E\setminus E_T\), in \(T\) there is already a unique simple path connecting \(u\) and \(v\). Adding edge \(e\) to \(T\) closes that path into a cycle. This cycle is unique because the path in the tree is unique.

Therefore, each edge not belonging to the spanning tree corresponds to a fundamental cycle when that edge is added to the tree. This property helps analyze redundant edges and alternative routes in networks.

### 3.5. Every cycle of the underlying graph must have an omitted edge

Because a spanning tree contains no cycles, it cannot retain all edges of any cycle in \(G\). In other words, for every cycle of the underlying graph, at least one edge of the cycle does not lie in the spanning tree.

Conversely, an edge of \(G\) not chosen for \(T\) is not necessarily unimportant for the whole network; it may provide a backup route that the spanning tree does not retain.

## 4. Example of constructing a spanning tree

Consider a graph \(G\) with

\[
V=\{A,B,C,D,E\}
\]

and

\[
E=\{AB,AC,BC,BD,CD,DE\}.
\]

The underlying graph has three simple cycles: triangle \(A-B-C-A\), triangle \(B-C-D-B\), and cycle \(A-B-D-C-A\). We can choose the edge set

\[
E_T=\{AB,AC,BD,DE\}.
\]

The subgraph \(T=(V,E_T)\) contains all 5 vertices, is connected, and has no cycles. It has \(5-1=4\) edges, so it is a spanning tree.

| Edge | In the spanning tree? | Role |
|---|---|---|
| \(AB\) | Yes | Connects \(A\) and \(B\) |
| \(AC\) | Yes | Connects \(A\) and \(C\) |
| \(BC\) | No | Redundant edge forming a triangle when added to \(T\) |
| \(BD\) | Yes | Connects \(B\) and \(D\) |
| \(CD\) | No | Adding to \(T\) creates cycle \(C-A-B-D-C\) |
| \(DE\) | Yes | Connects vertex \(E\) |

In tree \(T\), the simple path from \(C\) to \(D\) is \(C-A-B-D\). In the underlying graph, besides that path there is also the direct edge \(CD\). Edge \(CD\) is an alternative route; if added to the tree, it creates a cycle.

A graph can have many different spanning trees. For example, we can replace \(AB\) with \(BC\) in the example above and still obtain a spanning tree. The important condition is keeping all vertices, preserving connectivity, and creating no cycles.

## 5. Finding a spanning tree using BFS and DFS

For a connected graph, both breadth-first search (BFS) and depth-first search (DFS) can produce a spanning tree.

### 5.1. General idea

Choose a starting vertex \(s\) and mark it as visited. Whenever the algorithm moves from a visited vertex \(u\) to an unvisited vertex \(v\), we:

1. Mark \(v\) as visited.
2. Add edge \(uv\) to the spanning tree edge set.
3. Continue traversing from \(v\) according to BFS or DFS rules.

Every vertex other than the starting vertex is discovered exactly once, so exactly one edge is chosen to bring that vertex into the tree. When the graph is connected, every vertex is visited and the resulting tree has \(n-1\) edges.

### 5.2. BFS pseudocode for building a spanning tree

~~~text
bfsSpanningTree(G, s):
    mark every vertex as unvisited
    mark s as visited
    enqueue(s)
    treeEdges = empty set

    while queue is not empty:
        u = dequeue()
        for each neighbor v of u:
            if v is unvisited:
                mark v as visited
                add edge (u, v) to treeEdges
                enqueue(v)

    return treeEdges
~~~

BFS explores vertices in layers of distance from \(s\). Therefore, the BFS tree also has the property that the path from \(s\) to a vertex \(v\) in the tree has a number of edges equal to the shortest distance from \(s\) to \(v\) in the unweighted graph.

### 5.3. DFS pseudocode for building a spanning tree

~~~text
dfsSpanningTree(G, s):
    mark s as visited
    treeEdges = empty set

    for each neighbor v of s:
        if v is unvisited:
            add edge (s, v) to treeEdges
            dfs(v)

    return treeEdges

dfs(v):
    mark v as visited
    for each neighbor u of v:
        if u is unvisited:
            add edge (v, u) to treeEdges
            dfs(u)
~~~

In practical implementations, the DFS function can receive treeEdges and the visited array as parameters or store them in a shared context. For large graphs, DFS using an explicit stack can avoid recursion depth limits.

### 5.4. Complexity

With an adjacency list representation, both BFS and DFS run in

\[
O(|V|+|E|)
\]

time and require \(O(|V|)\) auxiliary memory for the visited array, queue or stack, and tree edge set. If an adjacency matrix is used, scanning the neighbors of each vertex can increase the time to \(O(|V|^2)\).

If the graph is disconnected, running BFS or DFS from any single vertex only creates a spanning tree for the component containing that vertex. To build a spanning forest for the entire graph, start traversals successively from each unvisited vertex.

## 6. Spanning trees and minimum spanning trees

When edges have weights, we can assign a cost \(w(e)\) to each connection. A spanning tree must still contain all vertices and maintain connectivity, yet different spanning trees may have different total weights.

A **minimum spanning tree** (MST) is a spanning tree with the smallest total weight:

\[
\boxed{
T^*=\arg\min_{T\text{ is a spanning tree of }G}
\sum_{e\in E_T}w(e)
}.
\]

Every MST is a spanning tree, but not every spanning tree is an MST. BFS and DFS produce spanning trees according to traversal order; they do not guarantee minimizing total weight.

### 6.1. Example

Suppose a network has three vertices \(A,B,C\) and three edges with weights:

| Edge | Weight |
|---|---:|
| \(AB\) | 1 |
| \(BC\) | 2 |
| \(AC\) | 5 |

The underlying graph is a triangle. A spanning tree needs to choose exactly two edges:

- Choosing \(AB,BC\): total weight \(1+2=3\).
- Choosing \(AB,AC\): total weight \(1+5=6\).
- Choosing \(BC,AC\): total weight \(2+5=7\).

Thus the MST consists of \(AB\) and \(BC\), with total weight 3. All three choices are spanning trees, but only the first choice has the smallest cost.

### 6.2. Kruskal's algorithm

Kruskal's algorithm sorts edges in nondecreasing order of weight and then adds each edge one by one if that edge connects two different connected components in the forest being constructed. If an edge creates a cycle, it is skipped. A **Disjoint Set Union (DSU)** structure can be used to check and merge components.

~~~text
kruskal(G):
    sort edges by nondecreasing weight
    make a separate DSU set for each vertex
    T = empty set

    for each edge (u, v) in sorted edges:
        if find(u) != find(v):
            add (u, v) to T
            union(u, v)
            if T has |V| - 1 edges:
                break

    return T
~~~

If the graph is connected, the algorithm stops when \(n-1\) edges have been chosen. For a disconnected graph, it produces a minimum spanning forest. The main cost is usually sorting the edges, so the complexity is \(O(|E|\log |E|)\), plus DSU operations that are nearly linear in the total number of operations.

### 6.3. Prim's algorithm

Prim's algorithm starts from one vertex and expands a single tree under construction. At each step, the algorithm chooses the lightest edge connecting a vertex already in the tree to a vertex not yet in the tree, then adds the new vertex and that edge. With a priority queue and an adjacency list, the standard implementation runs in \(O(|E|\log |V|)\).

Kruskal selects edges in global weight order and manages multiple components; Prim maintains a single growing tree. Both find an MST of a connected weighted undirected graph. If weights can be equal, a graph may have multiple MSTs with the same minimum total cost.

## 7. Properties for verifying a spanning tree

Given a subgraph \(T=(V,E_T)\), we can check whether it is a spanning tree of \(G\) using the following conditions:

1. **Correct vertex set:** every vertex of \(G\) appears in \(T\).
2. **Uses only original edges:** every edge in \(E_T\) belongs to \(E\).
3. **Connected:** from any vertex of \(T\), BFS or DFS must visit all \(n\) vertices.
4. **Correct edge count:** if \(T\) is connected and has exactly \(n-1\) edges, then \(T\) is a tree. Equivalently, one can check that \(T\) has no cycles and has \(n-1\) edges.

For a simple graph with \(n\) vertices, \(n-1\) edges is a necessary condition for a tree, yet the edge count alone is not enough to conclude it is a tree. For example, a graph consisting of a triangle and an isolated vertex has 4 vertices and 3 edges, but is disconnected.

Another useful criterion: a graph with \(n\) vertices is a tree if and only if it is connected and has \(n-1\) edges; equivalently, it has no cycles and has \(n-1\) edges.

## 8. Role of bridges and non-tree edges

An edge \(e\) is a **bridge** of a graph \(G\) if deleting \(e\) increases the number of connected components. Every bridge of a connected underlying graph must appear in every spanning tree: if a bridge were omitted from a spanning tree, the two sides of the partition created by the bridge would have no edge of the underlying graph connecting across.

Conversely, a non-bridge edge of \(G\) may or may not be chosen in a specific spanning tree. If that edge does not belong to \(T\), adding it to \(T\) creates a fundamental cycle as described earlier.

This shows that a spanning tree stores a set of connections sufficient to maintain connectivity, while non-tree edges represent alternative connections. In network design, using only a spanning tree leaves the network without backup paths through omitted edges; to increase fault tolerance, additional non-tree connections must be retained or designed.

## 9. Procedure for solving spanning tree problems

When encountering a spanning tree problem, follow these steps:

1. Determine whether the graph is undirected and connected; if disconnected, consider a spanning forest.
2. Determine whether the requirement is to find any spanning tree or to find a minimum spanning tree by weight.
3. If any spanning tree is needed, use BFS or DFS and record edges that discover new vertices.
4. If an MST is needed, choose Kruskal or Prim suited to the graph representation.
5. Check that the resulting tree contains all vertices, has \(n-1\) edges, and is connected.
6. If weights are present, compute the total weight and compare against the optimality requirement.
7. Distinguish bridges of the underlying graph from edges that are only bridges in the spanning tree; evaluate non-tree edges if backup paths are needed.

## 10. Self-check exercises

**Exercise 1.** A connected graph has 12 vertices. How many edges does each of its spanning trees have?

Every tree with \(n\) vertices has exactly \(n-1\) edges. Thus a spanning tree has

\[
12-1=11
\]

edges.

**Exercise 2.** A graph has 8 vertices and 7 edges. Can we conclude it is a tree?

We cannot conclude from the edge count alone. We must also check connectivity or acyclicity. If the graph is connected and has 7 edges, then it is a tree; if it is disconnected, it may contain a cycle in one component.

**Exercise 3.** If an edge not belonging to a spanning tree \(T\) is added to \(T\), what happens?

The two endpoints of the new edge already have a unique simple path in \(T\). The new edge closes that path into a unique cycle.

**Exercise 4.** Why does BFS not guarantee finding a minimum spanning tree in a weighted graph?

BFS prioritizes the number of edges on paths and vertex discovery order, not minimizing the total weight of chosen edges. To find a minimum spanning tree, an algorithm such as Kruskal or Prim is needed.

The questions above test definitions, tree identification criteria, the edge-addition property, and the difference between an arbitrary spanning tree and a minimum spanning tree.
