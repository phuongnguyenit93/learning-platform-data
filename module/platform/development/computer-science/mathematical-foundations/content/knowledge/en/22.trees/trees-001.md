# Trees, forests, and equivalent characterizations

In graph theory, a **tree** is a simple structure yet has many equivalent descriptions: a connected graph with no cycles; a graph in which there is a unique simple path between any two vertices; or a connected graph with one fewer edge than the number of vertices. These perspectives allow proving that a graph is a tree using many different kinds of information.

A **forest** is a graph with no cycles; each connected component of a forest is a tree. A tree describes a connectivity relation with a branching structure and no closed loops, whereas a forest allows multiple disconnected components.

In the module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, trees and forests help model hierarchical structures, connected networks, spanning trees, and graph algorithms. Equivalent characterizations are tools for reasoning about connectivity, cycle detection, edge counting, and proving algorithm correctness.

## Learning objectives

After this lesson, learners can:

- Define tree and forest graphs in the model of finite, simple, undirected graphs.
- Distinguish trees, forests, connected graphs, and graphs with cycles.
- Explain why there is a unique simple path between any two vertices of a tree.
- Use equivalent characterizations to prove that a graph is a tree.
- Prove that a tree with n vertices has exactly n−1 edges.
- Deduce that a forest with n vertices and c connected components has n−c edges.
- Recognize minimal connectivity and maximal acyclicity.
- Distinguish a spanning tree from an arbitrary tree and from a spanning forest.
- Apply properties of trees to graph traversal, data structures, and network modeling.

## 1. Graph model

We consider a finite, simple, undirected graph:

\[
G=(V,E)
\]

where:

- V is a finite set of vertices.
- E is a set of edges, each connecting two distinct vertices.
- Edges are undirected, so an edge connecting u and v is also an edge connecting v and u.
- There are no loops (edges connecting a vertex to itself) and no multiple parallel edges connecting the same pair of vertices.

Let:

\[
n=|V|,\qquad m=|E|
\]

be the number of vertices and the number of edges, respectively.

### 1.1. Paths and simple paths

A path from u to v is a sequence of consecutive vertices such that each pair of adjacent vertices in the sequence is connected by an edge.

A path is called a **simple path** if it does not repeat vertices. The length of a path is the number of edges traversed.

Example:

\[
v_1-v_2-v_3-v_4
\]

is a simple path of length 3 if the corresponding edges exist.

Two vertices are called connected if there exists a path connecting them. A graph is connected if every pair of distinct vertices is connected.

### 1.2. Cycles

A **cycle** is a closed path that starts and ends at the same vertex, while the other vertices on the cycle are not repeated. In a simple undirected graph, a cycle has at least 3 edges.

Example:

\[
u-v-w-u
\]

is a cycle if all three edges \(uv\), \(vw\), \(wu\) are in the graph.

A graph **with no cycles** is also called an acyclic graph.

### 1.3. Connected components

A connected component is a maximal set of vertices in which every pair of vertices in the set can be connected to each other by a path. The connected components partition the vertex set of the graph.

An isolated vertex forms its own connected component with exactly one vertex and no edges.

## 2. Definition of trees and forests

### 2.1. Tree

A finite, simple, undirected graph that is **connected and has no cycles** is called a **tree**.

The commonly used notation is T. If T has n vertices, then:

\[
|E(T)|=n-1
\]

This edge-count property is an important consequence of the definition and is also a way to identify a tree when combined with connectivity or acyclicity.

By common convention, a tree has at least one vertex. A graph with only one vertex and no edges is a tree: it is connected in the sense that there is no pair of distinct vertices that needs to be connected, and it has no cycles.

### 2.2. Forest

A finite, simple, undirected graph that **has no cycles** is called a **forest**.

A forest may be connected or disconnected. Each connected component of a forest is a tree. If a forest has n vertices and c connected components, the number of edges is:

\[
\boxed{m=n-c}
\]

If c = 1 and n is positive, the forest has only one connected component, so it is a tree and has n−1 edges.

If c is greater than 1, the forest consists of multiple disjoint trees. An isolated vertex is viewed as a component tree with one vertex.

### 2.3. Illustration of a tree and a forest

Example of a tree with 7 vertices:

~~~mermaid
graph TD
    A((A)) --- B((B))
    A --- C((C))
    B --- D((D))
    B --- E((E))
    C --- F((F))
    C --- G((G))
~~~

This graph is connected and has no cycles; it has 7 vertices and 6 edges.

Example of a forest with three components:

~~~mermaid
graph TD
    A((A)) --- B((B))
    A --- C((C))
    D((D)) --- E((E))
    E --- F((F))
    G((G))
~~~

This forest has 7 vertices, 4 edges, and 3 connected components:

\[
m=n-c=7-3=4
\]

## 3. Equivalent characterizations of a tree

For a finite, simple, undirected graph G with n vertices, where n is at least 1, the following statements are equivalent:

1. G is connected and has no cycles.
2. Between every pair of distinct vertices there is a unique simple path.
3. G is connected and has exactly n−1 edges.
4. G has no cycles and has exactly n−1 edges.
5. G is minimally connected: removing any edge causes the graph to lose connectivity.
6. G is maximally acyclic on the vertex set V: adding any missing edge between two distinct vertices creates a cycle.

Each statement emphasizes a different aspect of a tree. Statement 1 is the definition; statement 2 addresses path uniqueness; statements 3 and 4 combine structure with edge count; statements 5 and 6 describe minimality and maximality.

## 4. Proofs of the equivalent characterizations

### 4.1. A tree has a unique simple path between two vertices

Suppose G is connected and has no cycles.

Because G is connected, between any two vertices u and v there is at least one path. If a path repeats a vertex, we can remove the closed segment between two occurrences of that vertex to shorten it; repeating this operation yields a simple path.

We prove that the simple path is unique. Suppose there are two different simple paths from u to v. Starting from u, follow the two paths until the first position where they diverge, and then follow them to the next first point where they meet again. The two different segments between these two meeting points form a cycle. That contradicts the assumption that G has no cycles.

Thus, between u and v there is a unique simple path.

### 4.2. Having a unique simple path implies the graph is a tree

If between every pair of vertices there is a unique simple path, then every pair of vertices can be connected, so G is connected.

If G has a cycle, choose two distinct vertices on the cycle. Following the cycle in the two directions creates two different simple paths between them. This contradicts uniqueness.

Therefore G has no cycles. G is both connected and acyclic, so it is a tree.

### 4.3. A tree has n−1 edges

We prove this by induction on the number of vertices n.

**Base case:** For n = 1, the tree has only one vertex and no edges:

\[
m=0=1-1
\]

**Inductive step:** Suppose every tree with n−1 vertices has n−2 edges. Consider a tree T with n vertices.

A finite tree with at least two vertices always has a leaf vertex, that is, a vertex of degree 1. This can be seen by choosing a longest simple path: an endpoint of the path cannot have a new neighbor outside the path, because then the path could be extended; nor can it connect back to another existing vertex on the path other than the preceding edge, because that would create a cycle. Therefore, the endpoint has exactly one neighbor.

Delete a leaf vertex and the unique edge incident to it. The remaining graph is still connected: any path between remaining vertices does not need to pass through the leaf in the middle of the path, because the leaf has only one edge. The remaining graph also has no cycles because T originally had no cycles. Hence, the remaining part is a tree with n−1 vertices.

By the inductive hypothesis, the remaining part has n−2 edges. Restoring the deleted leaf vertex and edge, we obtain:

\[
m=(n-2)+1=n-1
\]

Thus, every tree with n vertices has exactly n−1 edges.

### 4.4. A connected graph with n−1 edges is a tree

First, every connected graph with n vertices has at least n−1 edges. We can start from any vertex and visit unvisited vertices one by one. Whenever a new vertex is discovered, keep one edge connecting it to an already visited vertex. To discover all n vertices, exactly n−1 edges must be chosen. The chosen edges form a spanning tree, so the original graph has at least n−1 edges.

Now suppose G is connected and has exactly n−1 edges. If G contains a cycle, remove one edge on the cycle. The two endpoints of the removed edge can still reach each other through the remaining part of the cycle, so the graph remains connected. The new graph has n−2 edges, contradicting the result that every connected graph with n vertices must have at least n−1 edges.

Thus, G has no cycles. G is connected and has no cycles, so it is a tree.

### 4.5. An acyclic graph with n−1 edges is a tree

Suppose G has no cycles. Then each connected component of G is a tree. Let the components have vertex counts \(n_1,\ldots,n_c\), respectively. By the tree property, the i-th component has \(n_i-1\) edges.

The total numbers of vertices and edges are:

\[
n=n_1+\cdots+n_c
\]

\[
m=(n_1-1)+\cdots+(n_c-1)=n-c
\]

If \(m=n-1\), we have:

\[
n-c=n-1\quad\Longrightarrow\quad c=1
\]

Because there is only one connected component, G is connected. Combined with the acyclicity assumption, G is a tree.

### 4.6. A tree is minimally connected

Suppose T is a tree and e = uv is an edge of T. Because there is a unique simple path between u and v, edge e is the unique path between its two endpoints. If removing e still left the two endpoints connected, we would have another path from u to v in T, contradicting uniqueness.

Therefore, removing any edge of T causes the graph to lose connectivity.

Conversely, suppose G is connected and removing any edge causes G to lose connectivity. If G has a cycle, removing an edge on the cycle still leaves a path around the remaining edges, so G remains connected. Contradiction.

Therefore G has no cycles and is a tree.

### 4.7. A tree is maximally acyclic

We consider maximality on the same vertex set V: no new edge can be added between two distinct vertices while keeping the graph acyclic.

Suppose T is a tree. For two vertices u, v not yet directly connected by an edge, T has a unique simple path from u to v. Adding the edge uv creates a cycle consisting of the new edge and the already existing path. Therefore, no edge can be added while remaining acyclic.

Conversely, suppose G is acyclic but not connected. Choose two vertices belonging to two different connected components and add an edge connecting them. The new edge connects two components and cannot create a cycle because previously there was no path between its two endpoints. This shows that G is not maximal.

Thus, a maximally acyclic graph on V must be connected; hence it is a tree.

## 5. Summary table of equivalent characterizations

| Characterization | Condition to check | Meaning |
|---|---|---|
| Definition | Connected and acyclic | Every vertex is reachable, no loops |
| Unique path | Each pair of vertices has a unique simple path | No alternative path choices |
| Edge count and connectivity | Connected, \(m=n-1\) | Connects all vertices with the minimum number of edges |
| Edge count and acyclicity | Acyclic, \(m=n-1\) | No redundant edges and only one component |
| Minimally connected | Removing any edge breaks connectivity | Every edge is necessary |
| Maximally acyclic | Adding any missing edge creates a cycle | Cannot add an edge while remaining acyclic |

The conditions are equivalent when applied to a finite, simple, undirected graph with at least one vertex. When proving, one only needs to verify one characterization suitable for the given problem data.

## 6. Edge-count formula for a forest

A forest has n vertices and c connected components. Each component is a tree. If the i-th component has \(n_i\) vertices, it has \(n_i-1\) edges.

Because the components have no edges connecting one another:

\[
n=n_1+n_2+\cdots+n_c
\]

and:

\[
\begin{aligned}
m&=(n_1-1)+(n_2-1)+\cdots+(n_c-1)\\
&=(n_1+n_2+\cdots+n_c)-c\\
&=n-c
\end{aligned}
\]

Therefore:

\[
\boxed{m=n-c}
\]

### 6.1. Edge-count example

A forest has 12 vertices and 4 connected components. The number of edges is:

\[
m=12-4=8
\]

If we connect the components by adding one edge between two components at a time, after adding 3 edges we get a tree on the same 12 vertices:

\[
m=8+3=11=12-1
\]

### 6.2. Deducing the number of components from vertices and edges

For a graph already known to be a forest:

\[
\boxed{c=n-m}
\]

For example, a forest with 20 vertices and 15 edges has:

\[
c=20-15=5
\]

connected components.

### 6.3. Checking the forest condition

If a graph is known to have n vertices, m edges, and c connected components, the equality:

\[
m=n-c
\]

is a necessary and sufficient condition for that finite undirected graph to be a forest. If the equality holds, each connected component has at least its number of vertices minus one edges. The total number of edges equals n−c only when each component has exactly that minimum number of edges; by the equivalent characterization, each component is a tree. Conversely, if the graph is a forest, the formula was proved above.

In particular, for a graph with c components:

- If \(m<n-c\), the data cannot describe a graph with n vertices and exactly c connected components; at least one count is incorrect.
- If \(m=n-c\), the graph is a forest.
- If \(m>n-c\), the graph has at least one cycle.

The last conclusion is based on the fact that each connected component has at least \(n_i-1\) edges; having an extra edge outside a spanning tree in a component creates a cycle.

## 7. Vertex degrees and leaves in a tree

The **degree** of a vertex is the number of edges incident to that vertex. A vertex of degree 1 is called a **leaf**. A vertex of degree greater than 1 is usually called an internal vertex; a vertex of degree 0 is an isolated vertex.

In a tree with at least two vertices:

- There are no isolated vertices, because a tree is connected.
- There are at least two leaves.
- The sum of vertex degrees equals twice the number of edges.

### 7.1. Sum of degrees in a tree

For any undirected graph:

\[
\sum_{v\in V}\deg(v)=2m
\]

Each edge contributes 1 to the degree of each of its endpoints, so it contributes 2 in total.

For a tree with n vertices:

\[
\boxed{\sum_{v\in V}\deg(v)=2(n-1)}
\]

This is a consequence of combining the handshaking lemma with the edge-count formula for a tree.

### 7.2. A tree has at least two leaves

Consider a longest simple path in the tree:

\[
v_0-v_1-\cdots-v_k
\]

We prove \(v_0\) is a leaf. If \(v_0\) had a neighbor other than \(v_1\) outside the path, we could prepend that neighbor to the start of the path and obtain a longer path, contradicting maximality.

If \(v_0\) had a neighbor other than \(v_1\) already on the path, that connecting edge together with the path segment between the two vertices would form a cycle, contradicting acyclicity.

Because the tree is connected and \(v_0\) has at least one neighbor, it only has neighbor \(v_1\), so the degree of \(v_0\) is 1. A similar argument holds for \(v_k\). The two endpoints are distinct when the path has at least one edge, so the tree has at least two leaves.

### 7.3. Example using the sum of degrees

A tree with 8 vertices has total degree:

\[
2(8-1)=14
\]

If 3 vertices are known to have degrees 3, 2, 2 respectively and the remaining vertices have total degree 7, the total sum is:

\[
3+2+2+7=14
\]

The result matches the formula. The degree sum is a consistency check for the degree list of a tree.

## 8. Spanning trees and spanning forests

### 8.1. Spanning tree

A **spanning tree** of a connected graph G is a subgraph that:

- Contains all vertices of G.
- Is a tree.
- Uses only edges already present in G.

If G has n vertices, every spanning tree of G has n−1 edges. Different spanning trees may choose different edge sets while preserving all vertices and connectivity.

A connected graph always has at least one spanning tree. A spanning tree can be constructed by running BFS or DFS and keeping only the edge that first discovers each new vertex.

### 8.2. Minimum spanning tree

If each edge has a weight, a **minimum spanning tree** (MST) is a spanning tree with the smallest total edge weight among all spanning trees of the graph.

An MST still has exactly n−1 edges; the optimization objective is the total weight, not the number of edges. Kruskal's and Prim's algorithms find an MST in a connected weighted graph.

If some edges have equal weights, multiple minimum spanning trees may exist with the same minimum total weight.

### 8.3. Spanning forest

For a possibly disconnected graph, a **spanning forest** is a forest containing all vertices and having one spanning tree for each connected component of the original graph.

If the original graph has n vertices and c connected components, a spanning forest has:

\[
n-c
\]

edges. It preserves the connected components while removing redundant edges that can form cycles.

### 8.4. Building a spanning tree by removing edges on cycles

If G is connected and has a cycle, choose an edge on the cycle and delete it. The graph remains connected because the two endpoints of the edge are still connected through the rest of the cycle.

Repeat until no cycles remain. The process terminates because the graph is finite and each deletion reduces the number of edges. The result is a connected, acyclic graph containing all vertices: a spanning tree.

This also explains why every connected graph can be reduced to a spanning tree by removing redundant edges.

## 9. Rooted trees and unrooted trees

The equivalent characterizations in the previous sections apply to unrooted undirected trees. In computer science, we often choose a vertex as the **root** to represent a hierarchical relation.

When a tree is rooted:

- The root is the starting vertex and has no parent.
- Every other vertex has a unique parent: the vertex immediately preceding it on the unique path from the root.
- Adjacent vertices farther from the root are called children.
- Ancestors of a vertex are the vertices lying on the path from the root to it.
- Descendants are the vertices whose path from the root passes through that vertex.
- A leaf in a rooted tree is usually a vertex with no children.

Choosing a root does not change the vertex set or edge set of the undirected tree. It only adds a directional interpretation from the root down the branches.

### 9.1. Rooted tree example

~~~mermaid
graph TD
    R((R: gốc)) --> A((A))
    R --> B((B))
    A --> C((C))
    A --> D((D))
    B --> E((E))
~~~

In the diagram, R is the root; A and B are children of R; C and D are children of A; E is a child of B. Vertices C, D, E are leaves according to rooted-tree terminology.

### 9.2. Do not confuse rooted trees with arbitrary directed graphs

When representing a rooted tree with edges directed from parent to child, every non-root vertex has exactly one incoming edge from its parent. However, the equivalent characterizations of connectivity, acyclicity, and n−1 edges in this lesson are stated for the underlying undirected graph.

Directed graphs have their own conventions for out-trees, in-trees, and reachability along arcs. One should not apply statements about undirected trees verbatim to all directed graphs.

## 10. Testing whether a graph is a tree

For a finite, simple, undirected graph with at least one vertex, we can use the characterization:

\[
G\text{ is a tree}
\iff
G\text{ is connected and }m=n-1
\]

### 10.1. Graph traversal algorithm

~~~text
isTree(G):
    n = number of vertices in G
    m = number of edges in G

    if n == 0:
        return false

    if m != n - 1:
        return false

    start = any vertex in G
    visited = DFS(G, start)

    return (number of visited vertices == n)
~~~

If m differs from n−1, the graph cannot be a tree. If m = n−1, we only need to check connectivity. DFS or BFS visits all n vertices if and only if the graph is connected.

With an adjacency list, DFS/BFS takes \(O(n+m)\) time. Counting edges can be done while reading the input or iterating over the edge list.

### 10.2. Cycle detection with DFS

~~~text
hasCycle(u, parent):
    mark u as visited

    for each neighbor v of u:
        if v is not visited:
            if hasCycle(v, u):
                return true
        else if v != parent:
            return true

    return false
~~~

In a simple undirected graph, if we encounter a visited vertex that is not the parent of the current vertex, we have found an edge connecting back to the already traversed part of the graph and thus have a cycle.

To check for a tree, we must simultaneously ensure there is no cycle and only one connected component. If traversing from one vertex finds no cycle but leaves unvisited vertices, the graph is a forest with multiple components, not a tree.

### 10.3. Checking with a Disjoint Set Union structure

Disjoint Set Union (DSU), also called Union-Find, maintains disjoint component sets:

- The function find(u) returns the representative of the component containing u.
- The function union(u, v) merges two components if they are different.

When processing an edge uv:

1. If the representatives of u and v are the same, u and v are already connected by previous edges. Adding uv creates a cycle.
2. If the two representatives are different, merge the two components.

After processing all edges:

- No cycle-creating edge detected: the graph is a forest.
- No cycles and only one component remains: the graph is a tree.

With DSU using path compression and union by rank or size, the total cost for n vertices and m edges is \(O((n+m)\alpha(n))\) in amortized analysis, where \(\alpha\) is the inverse Ackermann function and grows very slowly.

### 10.4. Pseudocode for tree checking with DSU

~~~text
isTreeDSU(n, edges):
    if n == 0:
        return false

    initialize DSU with n singleton sets

    for each edge (u, v) in edges:
        if find(u) == find(v):
            return false
        union(u, v)

    return number_of_components == 1
~~~

The pseudocode assumes the input is a valid simple undirected graph with vertices indexed validly. If the graph has loops or parallel edges, they must be normalized or handled according to the graph model in use.

## 11. Examples of classifying trees and forests

### 11.1. A connected graph with exactly n−1 edges

Consider the path:

\[
v_1-v_2-v_3-v_4-v_5
\]

The graph has 5 vertices, 4 edges, and is connected. Because:

\[
m=4=5-1=n-1
\]

the graph is a tree. Between any two vertices there is only one simple path.

### 11.2. Having n−1 edges does not guarantee a tree

Consider a graph consisting of a triangle on three vertices A, B, C and an isolated vertex D:

~~~mermaid
graph TD
    A((A)) --- B((B))
    B --- C((C))
    C --- A
    D((D))
~~~

The graph has:

\[
n=4,\qquad m=3=n-1
\]

but is disconnected and has a cycle. Therefore, the condition "has n−1 edges" alone is not sufficient to conclude it is a tree.

### 11.3. A forest with multiple components

Suppose a forest has 9 vertices, consisting of 3 components:

- The first component has 4 vertices, so it has 3 edges.
- The second component has 3 vertices, so it has 2 edges.
- The third component has 2 vertices, so it has 1 edge.

Total number of edges:

\[
m=3+2+1=6=9-3
\]

The graph is disconnected but has no cycles, so it is a forest rather than a tree.

### 11.4. A connected graph with more than n−1 edges

A connected graph with n vertices and at least n edges definitely contains a cycle. If it had no cycles, it would be a tree and would have only n−1 edges, a contradiction.

For example, a connected graph with 6 vertices and 6 edges cannot be a tree; at least one edge belongs to a cycle.

## 12. Applications of trees and forests

### 12.1. Modeling hierarchical structures

Rooted trees are used to represent:

- Directory trees and file systems.
- Syntax trees in compilers.
- Organizational hierarchies.
- Decision trees.
- Arithmetic expression trees.

Each node usually represents an entity; parent–child edges represent hierarchical relationships. Acyclicity ensures that the hierarchy does not loop back to an ancestor through a child path.

### 12.2. Minimal connected networks

In a network that needs to connect all n locations, a spanning tree uses exactly n−1 links. If one only needs to guarantee a path between every pair of locations without redundant paths, a spanning tree is a minimal connected structure in terms of edge count.

If each link has a weight, a **minimum spanning tree** (MST) is a spanning tree with the smallest total edge weight among all spanning trees of the graph.

An MST still has exactly n−1 edges; the optimization goal is total weight, not edge count. Kruskal's and Prim's algorithms find an MST in a connected weighted graph. If some edges have equal weights, multiple minimum spanning trees may exist with the same minimum total weight.

### 12.3. Spanning forests

For a possibly disconnected graph, a **spanning forest** is a forest containing all vertices and having one spanning tree for each connected component of the original graph.

If the original graph has n vertices and c connected components, a spanning forest has:

\[
n-c
\]

edges. It preserves the connected components while removing redundant edges that can form cycles.

### 12.4. Building a spanning tree by removing edges on cycles

If G is connected and has a cycle, choose an edge on the cycle and delete it. The graph remains connected because the two endpoints of the edge are still connected through the rest of the cycle.

Repeat until no cycles remain. The process terminates because the graph is finite and each deletion reduces the number of edges. The result is a connected, acyclic graph containing all vertices: a spanning tree.

This also explains why every connected graph can be reduced to a spanning tree by removing redundant edges.

### 12.5. Graph traversal and path finding

In a tree, between two vertices there is a unique simple path. Therefore, given the tree and two endpoints, there is no need to choose among multiple different paths.

DFS and BFS can find that unique path. In a rooted tree, the path from the root to a node also uniquely determines the node's chain of ancestors.

### 12.6. Data structures

Binary search trees, heaps, tries, and syntax trees are all based on parent–child or branch relationships. These structures may have additional rules on ordering, balance, or maximum number of children; they are still built on the acyclic idea of a tree.

Not every tree is a binary tree. General trees allow a node to have any number of children; binary trees restrict each node to at most two children.

## 13. Common mistakes

**Assuming a graph with n−1 edges is always a tree.** Connectivity or acyclicity must also hold. A triangle plus an isolated vertex has 4 vertices, 3 edges, but is not a tree.

**Confusing a forest with a tree.** A forest only requires no cycles; it may have multiple connected components. A tree must also be connected.

**Forgetting to count isolated vertices.** An isolated vertex is a connected component and also a one-vertex tree in a forest. It contributes 1 to n and 0 to m.

**Assuming there is always only one path between two vertices in a connected graph.** A connected graph may have multiple simple paths between the same two vertices. Uniqueness is guaranteed only in a tree.

**Confusing paths with simple paths.** A path may repeat vertices; a simple path does not. The equivalent characterization of a tree refers to a unique simple path.

**Using minimality without specifying the test.** "Minimally connected" means the graph is connected and removing any edge causes it to lose connectivity.

**Using maximality without fixing the vertex set.** "Maximally acyclic" is considered on the same vertex set V: no new edge can be added between two existing vertices while remaining acyclic.

**Applying the formula n−c to an arbitrary graph.** The formula \(m=n-c\) holds when the graph is a forest. For a graph with cycles, the number of edges is greater than n−c.

**Applying undirected characterizations to directed graphs.** Directed trees have various conventions for roots and edge directions. One must determine the model before applying theorems.

**Forgetting the finiteness condition.** The proofs of n−1 edges and induction on the number of vertices in this lesson assume finite graphs.

**Confusing a spanning tree with an arbitrary subtree.** A spanning tree must contain all vertices of the original graph and choose only a subset of its edges.

**Confusing a minimum spanning tree with the tree with the fewest edges in every graph.** Every spanning tree of the same connected graph has n−1 edges; an MST minimizes total edge weight.

## 14. Procedure for proving a graph is a tree

When solving a problem, choose the characterization best suited to the given data:

1. **Identify the model.** Check that the graph is undirected, simple, finite, and has at least one vertex.
2. **Count n and m.** Determine the number of vertices and edges, avoiding counting edges twice when using an adjacency list.
3. **Check connectivity.** Use BFS/DFS or prove every pair of vertices is connected.
4. **Check for cycles.** One can use DFS, DSU, or structural reasoning.
5. **Choose an equivalent characterization.** If connectivity is already known, only prove \(m=n-1\); if acyclicity is already known, also only prove \(m=n-1\).
6. **If considering a forest, count components.** With c components, check \(m=n-c\).
7. **Conclude within the proper scope.** State clearly whether the graph is a tree, a forest, or neither, and indicate which proposition was used.

## 15. Self-check exercises

### Exercise 1: Definition of a tree

A finite undirected graph is connected and has no cycles. What is that graph called?

**Answer:** It is a tree.

### Exercise 2: Number of edges of a tree

A tree has 15 vertices. How many edges does it have?

**Answer:**

\[
m=n-1=15-1=14
\]

### Exercise 3: Number of edges of a forest

A forest has 18 vertices and 5 connected components. Compute the number of edges.

**Answer:**

\[
m=n-c=18-5=13
\]

### Exercise 4: Deducing the number of components

A graph known to be a forest has 24 vertices and 19 edges. How many connected components does it have?

**Answer:**

\[
c=n-m=24-19=5
\]

### Exercise 5: Using the connectivity characterization

A graph has 9 vertices, is connected, and has 8 edges. Prove the graph is a tree.

**Answer:** With n = 9, we have \(n-1=8=m\). The graph is connected and has n−1 edges, so it is a tree by the equivalent characterization.

### Exercise 6: Using the acyclicity characterization

A graph has 10 vertices, no cycles, and 9 edges. What can be concluded?

**Answer:** The graph is acyclic and has n−1 edges, so it is connected; therefore it is a tree.

### Exercise 7: Counting neighbors and total degree

A tree has 11 vertices. What is the sum of degrees of all vertices?

**Answer:**

\[
\sum_{v\in V}\deg(v)=2m=2(11-1)=20
\]

### Exercise 8: Counterexample for the n−1 edges condition

Describe a graph with n−1 edges that is not a tree.

**Answer:** Take a triangle and add an isolated vertex. Then n = 4, m = 3 = n−1, but the graph is both disconnected and has a cycle.

### Exercise 9: Spanning tree

A connected graph has 20 vertices. How many edges does each of its spanning trees have?

**Answer:** Each spanning tree is a tree on the same 20 vertices, so it has \(20-1=19\) edges.

### Exercise 10: Path property

In a tree, can there exist two different simple paths between the same two vertices u and v?

**Answer:** No. If there were two different simple paths, the part where they diverge and meet again would form a cycle, contradicting the definition of a tree.

### Exercise 11: Classification by edge count and components

A graph has 12 vertices and 4 connected components. If it has 8 edges, what can be concluded?

**Answer:** Since \(m=n-c=12-4=8\), the graph is a forest.

### Exercise 12: Cycle detection

When processing an edge uv using DSU, vertices u and v already have the same representative. What does that indicate?

**Answer:** There is already a path between u and v through previously processed edges. Adding edge uv creates a cycle, so the graph is no longer a forest.

## Conclusion

A tree is a finite, simple, undirected graph that is connected and has no cycles; a forest is an acyclic graph that may consist of multiple components, each of which is a tree. For a tree with n vertices, the number of edges is n−1; for a forest with n vertices and c components, the number of edges is n−c. Being connected–acyclic, having a unique simple path, having n−1 edges combined with connectivity or acyclicity, being minimally connected, and being maximally acyclic are equivalent characterizations of a tree. They provide multiple ways to prove and verify tree structures in graph theory, spanning trees, graph traversal, and hierarchical models.
