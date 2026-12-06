# Articulation points, bridges, and network resilience

A network can be connected yet still very vulnerable to disconnection if a single node or a single link fails. In graph theory, an **articulation point** (cut vertex) is a vertex whose removal increases the number of connected components. A **bridge** (cut edge) is an edge whose removal increases the number of connected components.

These two concepts help identify critical locations in a network: a router that many routes must pass through, a single junction connecting two regions, or a single link connecting two computer clusters. They also form the foundation for evaluating connection resilience and designing networks with redundant paths.

In the COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS module, this lesson uses graph models to define and prove these properties, then builds a linear-time DFS algorithm to find all articulation points and bridges.

## Learning objectives

After this lesson, learners can:

- Define articulation points and bridges via the number of connected components.
- Distinguish deleting a vertex from deleting an edge.
- Prove that an edge is a bridge if and only if it does not lie on any cycle.
- Identify articulation points by examining the remaining components after removing a vertex.
- Explain the role of entry time `tin` and `low` value in DFS.
- State the conditions for finding bridges and articulation points in a DFS tree.
- Handle the root of a DFS tree separately.
- Implement the algorithm to find articulation points and bridges in \(O(V+E)\).
- Interpret results to assess weak points and propose improvements to network resilience.

## 1. Graph model and connected components

We consider a finite, simple, undirected graph:

\[
G=(V,E)
\]

Where V is the set of vertices and E is the set of edges. A simple graph has no loops and no parallel edges. Suppose:

\[
n=|V|,\qquad m=|E|
\]

A path connecting two vertices is a sequence of consecutive vertices where each consecutive pair is joined by an edge. Two vertices belong to the same connected component if there is a path connecting them.

Denote \(c(G)\) as the number of connected components of G. For a connected graph, \(c(G)=1\). For a graph with multiple disjoint clusters, c(G) is greater than 1.

### 1.1. Vertex deletion

When deleting a vertex v, we remove:

- Vertex v from the vertex set.
- All edges incident to v from the edge set.

The remaining graph is denoted \(G-v\).

### 1.2. Edge deletion

When deleting an edge e, we only remove that edge; both endpoints of the edge still remain. The remaining graph is denoted \(G-e\).

Distinguishing these two operations is very important. A vertex can be an articulation point because multiple branches meet only at that vertex; an edge can be a bridge because it is the sole link between two sides.

## 2. Articulation points

### 2.1. Definition

A vertex v of G is called an **articulation point** if:

\[
\boxed{c(G-v)>c(G)}
\]

In other words, removing v along with its incident edges increases the number of connected components.

For an initially connected graph, removing an articulation point leaves at least two connected components. If G is already disconnected, the definition still compares the number of components before and after deleting v; an articulation point is a vertex that causes the number of components to increase.

A vertex is not an articulation point if deleting it does not increase the number of connected components.

### 2.2. Example: vertex in the middle of a path

Consider a path consisting of three vertices:

~~~mermaid
graph LR
    A((A)) --- B((B))
    B --- C((C))
~~~

Initially the graph is connected, so \(c(G)=1\). Deleting B disconnects A and C from each other:

~~~mermaid
graph LR
    A((A))
    C((C))
~~~

Then:

\[
c(G-B)=2>1=c(G)
\]

Therefore B is an articulation point.

### 2.3. Example: vertex that is not an articulation point

Consider a triangle:

~~~mermaid
graph LR
    A((A)) --- B((B))
    B --- C((C))
    C --- A
~~~

Deleting A still leaves an edge connecting B and C. The remaining graph is connected:

\[
c(G-A)=1=c(G)
\]

Hence A is not an articulation point. Similarly, B and C are not articulation points either.

### 2.4. Articulation points in networks

Imagine a network with two device clusters connected to each other only through a router R. If R fails, the two clusters have no communication path. R is an articulation point in the graph model of the network.

If a device is only a leaf, i.e. connected to the rest by a single edge, deleting that device usually does not split the remaining network into multiple clusters. Thus not every vertex with few connections is an articulation point.

## 3. Bridges

### 3.1. Definition

An edge e of G is called a **bridge** if:

\[
\boxed{c(G-e)>c(G)}
\]

When deleting a bridge, the two endpoints of the edge are no longer connected by any other path, and the connected component containing that edge is split into multiple components.

In a connected graph, deleting a bridge makes the graph disconnected.

### 3.2. Bridge example

Consider the graph:

~~~mermaid
graph LR
    A((A)) --- B((B))
    B --- C((C))
    C --- D((D))
    B --- E((E))
~~~

If edge BC is deleted, vertices A, B, E lie on one side while C, D lie on the other side. There is no other path connecting the two sides, so BC is a bridge.

### 3.3. Non-bridge example

In a triangle, deleting edge AB still leaves the alternative path A–C–B. The graph remains connected:

\[
c(G-AB)=c(G)=1
\]

Thus AB is not a bridge. Any edge of a cycle is not a bridge, because the remainder of the cycle provides an alternative path for the deleted edge.

## 4. Cycle characterization of bridges

For an edge e in an undirected graph:

\[
\boxed{e\text{ is a bridge}\iff e\text{ does not lie on any cycle}}
\]

### 4.1. If an edge lies on a cycle, it is not a bridge

Suppose e = uv lies on a cycle. When e is deleted, the rest of the cycle still forms a path from u to v.

Any path previously using e can be replaced by the remaining detour between u and v. Therefore deleting e does not separate previously connected vertices:

\[
c(G-e)=c(G)
\]

Hence e is not a bridge.

### 4.2. If an edge does not lie on any cycle, it is a bridge

Suppose e = uv does not lie on any cycle. If after deleting e there still exists a path from u to v, we can take a simple path between u and v in \(G-e\). Combining that path with edge e forms a cycle containing e.

This contradicts the assumption that e does not lie on any cycle. Thus after deleting e, u and v can no longer reach each other; the original connected component is split and the number of components increases.

It follows that e is a bridge.

### 4.3. Corollary for trees

In a tree, there are no cycles. Therefore every edge of a tree is a bridge.

Conversely, if a connected graph has all edges as bridges, then the graph cannot contain any cycle, because an edge on a cycle is not a bridge. Thus the graph is a tree.

## 5. DFS and the depth-first search tree

To find articulation points and bridges efficiently, we use depth-first search (DFS). DFS builds a DFS forest: each connected component of the graph has a DFS tree.

When visiting a vertex u for the first time, we assign it an entry time:

\[
tin[u]
\]

This value is a counter increasing in the order DFS discovers vertices.

### 5.1. Tree edges and back edges

In DFS on an undirected graph:

- A **tree edge** connects u to an unvisited vertex v; DFS moves from u to v and v becomes a child of u in the DFS tree.
- A **back edge** connects a vertex to an already visited ancestor in the DFS tree, other than the edge to its parent.

For an undirected graph, every edge not in the DFS tree connects a vertex to one of its ancestors. There are no cross edges between two different DFS branches as in the classification of general directed graphs.

### 5.2. The low value

For each vertex u, define low[u] as the smallest entry time of an ancestor that u or descendants of u can reach by going down tree edges and then using at most one back edge. This value includes u itself.

We compute low using the formula:

\[
low[u]=\min\left(
tin[u],
\min_{\text{back edge }(u,w)}tin[w],
\min_{\text{child }v}low[v]
\right)
\]

Here only back edges going to ancestors are considered; the edge connecting to the parent is skipped.

### 5.3. Updating low during DFS

When DFS from u processes a neighbor v:

- If v is unvisited, this is a tree edge. Call DFS(v), then update:

\[
low[u]=\min(low[u],low[v])
\]

- If v is already visited and is an ancestor of u, this is a back edge. Update:

\[
low[u]=\min(low[u],tin[v])
\]

In a simple graph, we skip the edge connecting u to its parent. In a graph with parallel edges, edges must be identified by ID so as to skip only the exact parent edge used in DFS; another parallel edge can serve as an alternative path and affect bridge detection.

## 6. Bridge condition using low

Consider a tree edge \((u,v)\), where u is the DFS parent and v is the DFS child.

We have:

\[
\boxed{(u,v)\text{ is a bridge}\iff low[v]>tin[u]}
\]

### 6.1. Explaining the condition

If:

\[
low[v]>tin[u]
\]

then v and every vertex in the subtree of v have no back edge reaching u or an ancestor of u. Any connection from v's subtree to the rest of the graph must pass through edge \((u,v)\). Deleting this edge detaches v's subtree, so it is a bridge.

Conversely, if:

\[
low[v]\leq tin[u]
\]

then v's subtree can go back up to u or an ancestor of u via a back edge. Thus an alternative path exists for edge \((u,v)\), so this edge is not a bridge.

### 6.2. Why use strict greater-than?

If \(low[v]=tin[u]\), v's subtree can return to u itself via a back edge. When deleting tree edge \((u,v)\), the path back to u remains, so the subtree is not separated from the side containing u.

Therefore the bridge condition must be:

\[
low[v]>tin[u]
\]

and not \(low[v]\geq tin[u]\).

### 6.3. Example

~~~mermaid
graph TD
    A((A)) --- B((B))
    B --- C((C))
    C --- D((D))
    D --- B
    C --- E((E))
~~~

Suppose DFS visits in order A, B, C, D, then E. Edge CD is not a bridge because D has a back edge to B, which is an ancestor of C. Meanwhile AB is a bridge if there is no other edge connecting the subtree containing B back toward A.

The example shows that a tree edge is not automatically a bridge. We must check whether the subtree below has a path back to ancestors.

## 7. Articulation point condition using low

Consider a vertex u in the DFS tree.

### 7.1. Non-root vertices

Suppose u is not a DFS root and has a DFS child v satisfying:

\[
\boxed{low[v]\geq tin[u]}
\]

Then u is an articulation point.

Reason: v's subtree has no back edge up to an ancestor strictly before u. If u is deleted, v's subtree cannot connect to the part containing u's parent. Hence the connected component splits.

If \(low[v]<tin[u]\), v's subtree has a back edge going to a proper ancestor of u. When removing u, that subtree can still connect to the upper part via the detour, so branch v alone does not prove u is an articulation point.

### 7.2. Why use greater-than-or-equal?

Unlike the bridge problem, when deleting vertex u, all edges incident to u are deleted. If \(low[v]=tin[u]\), the back path from v's subtree back to u itself is lost as well. Thus v's subtree is still detached from the upper part.

Therefore the articulation point condition uses:

\[
low[v]\geq tin[u]
\]

Whereas the bridge condition uses strict greater-than.

### 7.3. The DFS root case

The root r of a DFS tree is handled separately:

\[
\boxed{r\text{ is an articulation point}\iff r\text{ has at least two DFS children}}
\]

If the root has only one DFS child, deleting the root only removes it and the child branch remains a single component; no two DFS branches are separated from each other.

If the root has at least two DFS children, those subtrees have no cross edges between each other in an undirected graph under DFS structure. Deleting the root turns the subtrees into separate components, so the root is an articulation point.

### 7.4. Example distinguishing root and internal vertices

Suppose DFS starts at A:

~~~mermaid
graph TD
    A((A: gốc)) --- B((B))
    A --- C((C))
    B --- D((D))
    C --- E((E))
~~~

A has two DFS children B and C, so A is an articulation point. B and C are non-root vertices; each can be an articulation point if there exists a child v satisfying \(low[v]\geq tin[u]\). The "at least two children" rule must not be applied to B or C.

## 8. Algorithm to find all articulation points and bridges

We can find both types of elements in a single DFS traversal. Each vertex is visited once and each edge is examined a constant number of times.

### 8.1. Arrays and variables

We maintain:

- tin[u]: discovery time of u; value −1 means unvisited.
- low[u]: earliest ancestor time reachable from u's subtree.
- parent[u]: parent of u in the DFS tree.
- isArticulation[u]: marks whether u is an articulation point.
- bridges: list of bridge edges.
- timer: DFS timestamp counter.

### 8.2. Pseudocode

~~~text
dfs(u):
    tin[u] = low[u] = timer
    timer = timer + 1
    childCount = 0

    for each neighbor v of u:
        if v == parent[u]:
            continue

        if tin[v] == -1:
            parent[v] = u
            childCount = childCount + 1
            dfs(v)

            low[u] = min(low[u], low[v])

            if low[v] > tin[u]:
                add edge (u, v) to bridges

            if parent[u] != NIL and low[v] >= tin[u]:
                isArticulation[u] = true

        else if tin[v] < tin[u]:
            low[u] = min(low[u], tin[v])

    if parent[u] == NIL and childCount >= 2:
        isArticulation[u] = true
~~~

Initialization and handling potentially disconnected graphs:

~~~text
findCriticalElements(G):
    for each vertex u:
        tin[u] = -1
        parent[u] = NIL
        isArticulation[u] = false

    timer = 0
    bridges = empty list

    for each vertex u:
        if tin[u] == -1:
            dfs(u)

    return all u with isArticulation[u],
           bridges
~~~

The outer loop launches DFS from each unvisited vertex, so every connected component is processed. An isolated vertex has no DFS children, so it is not marked as an articulation point.

### 8.3. Why is the algorithm correct?

For each tree edge \((u,v)\), DFS has already finished computing low[v] when returning to u. By the bridge characterization, that edge is a bridge precisely when \(low[v]>tin[u]\). The algorithm checks this exact condition.

For a non-root vertex u, every subtree v with \(low[v]\geq tin[u]\) cannot connect via a back edge to an ancestor strictly before u. When u is removed, that subtree detaches from the rest. Having just one such subtree makes u an articulation point.

For a DFS root, different subtrees are not connected to each other by edges outside the root; therefore the root is an articulation point only when it has at least two DFS children. The algorithm applies this condition separately.

Since the checks are equivalent to the definitions, the algorithm accurately finds all articulation points and bridges.

### 8.4. Complexity

With an adjacency list representation:

- Each vertex is discovered exactly once.
- Each undirected edge is examined in two adjacency lists, so the number of inspections is linear in m.
- Each low update or condition check takes constant time.

Therefore:

\[
\boxed{T(V,E)=O(V+E)}
\]

The arrays tin, low, parent, and isArticulation require \(O(V)\) memory; the adjacency list takes \(O(V+E)\). The recursion stack can be up to \(O(V)\) deep in the worst case.

## 9. Biconnected components and network resilience

Articulation points and bridges reveal whether a single failure can split the network. We can use them to describe different levels of resilience.

### 9.1. 2-vertex-connectivity

A connected graph with at least three vertices is called **2-vertex-connected** (or biconnected in common usage) if deleting any single vertex leaves the remaining graph connected.

For a connected graph with at least three vertices:

\[
\boxed{\text{No articulation point}\iff\text{2-vertex-connected}}
\]

A 2-vertex-connected graph has at least two internally vertex-disjoint paths between every pair of distinct vertices. This is stated more precisely in Menger's theorem.

### 9.2. 2-edge-connectivity

A connected graph with at least two vertices is called **2-edge-connected** if deleting any single edge does not disconnect the graph.

Therefore:

\[
\boxed{\text{No bridge}\iff\text{2-edge-connected}}
\]

This condition guarantees the network can survive losing any single link while preserving paths between all pairs of vertices.

### 9.3. Articulation points and bridges are not equivalent

The two concepts measure two different failure modes:

- Articulation points relate to losing a vertex and all links incident to it.
- Bridges relate to losing a single link while its two endpoints remain.

A graph can have an articulation point without having any bridges. For example, two triangles sharing only one vertex:

~~~mermaid
graph LR
    A((A)) --- B((B))
    B --- C((C))
    C --- A
    B --- D((D))
    D --- E((E))
    E --- B
~~~

Vertex B is an articulation point because deleting B separates the two triangles. Yet no edge is a bridge because every edge lies on one of the two cycles.

Conversely, a tree with at least two vertices has every edge as a bridge. Every internal vertex of the tree can be an articulation point, while a leaf is not an articulation point if the tree has at least two vertices.

### 9.4. Biconnected components

A **biconnected component** (or block, depending on definition convention) is a part of the graph that cannot be split into smaller parts by removing a single vertex. These components may intersect at articulation points.

In the example of two triangles sharing vertex B, each triangle forms a biconnected block; B is the shared articulation point of the two blocks.

One way to represent this decomposition structure is a **block-cut tree**:

- One type of node represents each block.
- The other type of node represents each articulation point.
- Connect a block node to an articulation point node when the articulation point belongs to that block.

For a connected graph, this structure is a tree under standard conventions for blocks. It shows how the network is assembled from more resilient regions at articulation points.

## 10. Vertex connectivity and edge connectivity

Articulation points and bridges detect vulnerability to disconnection by a single failure. To measure the minimum number of failures needed to break connectivity, we use two more general quantities.

### 10.1. Vertex connectivity

For a connected graph with at least two vertices, the vertex connectivity \(\kappa(G)\) is the minimum number of vertices that must be deleted for the graph to become disconnected or have at most one vertex remaining. Under this convention, the complete graph \(K_n\) has \(\kappa(K_n)=n-1\).

A connected graph with an articulation point can be disconnected by deleting one vertex, so it has:

\[
\kappa(G)=1
\]

For a connected graph with at least three vertices, having no articulation points is equivalent to \(\kappa(G)\geq2\).

### 10.2. Edge connectivity

The edge connectivity \(\lambda(G)\) is the minimum number of edges that must be deleted to make the graph disconnected.

If G has a bridge, then:

\[
\lambda(G)=1
\]

If G is connected and has no bridges, at least two edges must be deleted to disconnect it:

\[
\lambda(G)\geq2
\]

### 10.3. Relationship between the two quantities

For a finite undirected graph with at least two vertices, we have the standard inequality:

\[
\boxed{\kappa(G)\leq\lambda(G)\leq\delta(G)}
\]

Where \(\delta(G)\) is the minimum degree of a vertex.

Meaning:

- The minimum number of vertices needed to split the network is no greater than the minimum number of edges needed.
- The minimum number of edges needed is no greater than the degree of the least-connected vertex, because deleting all edges incident to that vertex isolates it.

Very small or complete graphs need to be interpreted under standard connectivity conventions; the inequality is a general tool for common finite graph models.

### 10.4. Menger's theorem intuitively

Menger's theorem relates the number of disjoint paths to the number of elements that must be removed to block connection between two vertices:

- For two non-adjacent vertices u and v, the maximum number of internally vertex-disjoint paths between them equals the minimum number of intermediate vertices needed to separate u from v.
- The maximum number of edge-disjoint paths between u and v equals the minimum number of edges needed to separate u from v.

This explains why redundant paths increase fault tolerance. If two vertices have only one path, a single element on that path can become a bottleneck. If there are multiple disjoint paths, more independent failures are required to break connectivity between them.

## 11. Assessing and improving network resilience

### 11.1. Assessment procedure

For a network modeled as a graph:

1. Identify vertices representing devices, locations, or services.
2. Identify edges representing usable links.
3. Check the initial number of connected components.
4. Find all articulation points to identify nodes where a single failure can split the network.
5. Find all bridges to identify links where a single failure can split the network.
6. If multiple simultaneous failures must be evaluated, consider \(\kappa(G)\), \(\lambda(G)\), disjoint paths, or simulate failure sets.
7. Propose redundant links or nodes and re-run the analysis.

### 11.2. Improving when bridges exist

If edge uv is a bridge, the graph splits into two sides when that edge is deleted. One improvement is to add a new link connecting a vertex on u's side to a vertex on v's side.

The new link creates an alternative path for uv. Then edge uv lies on a cycle and is no longer a bridge.

In real networks, redundant paths must be infrastructure-independent. Two links passing through the same cable conduit, power source, or single physical route can still fail together even though the graph model shows two distinct edges.

### 11.3. Improving when articulation points exist

If v is an articulation point, simply adding an edge between two vertices already in the same branch may not solve the problem. Connections must be created between the components that separate when v is removed.

Depending on the system, solutions may include:

- Adding links between two branches that currently meet only at v.
- Adding a redundant node connected to multiple sides.
- Replicating the function of the central node and distributing load.
- Eliminating shared physical dependencies between routes.

After changes, recompute articulation points and check disjoint paths.

### 11.4. Example of a network with an articulation point but no bridges

Two triangle clusters share a central node B. Each cluster has an internal loop so losing any single edge still preserves connectivity. However, losing B separates the two clusters.

An appropriate solution is to create a connection between the two clusters without going through B, or add an intermediate node connected to both clusters. Only adding an edge inside one triangle does not eliminate articulation point B.

### 11.5. Model limitations

The simple graph model assumes each edge is an independent link and every link is usable. Real networks may have:

- Parallel links.
- Different weights or capacities.
- Data transmission directions.
- Failure probabilities and common-cause failures.
- Latency, bandwidth, or cost constraints.

With parallel links, a multigraph model is needed and DFS must track edge IDs rather than merely skipping the parent vertex. For directed graphs, definitions of articulation points and bridges must be adapted to reachability along arcs. Results on a simple model are an initial structural analysis step, not a complete engineering reliability assessment.

## 12. Example computing tin, low, and identifying articulation points

Consider a graph consisting of a triangle B–C–D–B, plus leaf A connected to B and leaf E connected to C:

~~~mermaid
graph LR
    A((A)) --- B((B))
    B --- C((C))
    C --- D((D))
    D --- B
    C --- E((E))
~~~

Suppose DFS starts at A and visits neighbors in an order giving discovery order:

\[
A,\ B,\ C,\ D,\ E
\]

We can assign timestamps:

| Vertex | tin | low | Explanation |
|---|---:|---:|---|
| A | 0 | 0 | No back edge |
| B | 1 | 1 | Branch D returns to B |
| C | 2 | 1 | Subtree D reaches B |
| D | 3 | 1 | Has back edge D–B |
| E | 4 | 4 | E connects only to C via tree edge |

### 12.1. Identifying bridges

For tree edge A–B:

\[
low[B]=1>tin[A]=0
\]

Thus AB is a bridge.

For tree edge B–C:

\[
low[C]=1=tin[B]
\]

The bridge condition does not hold. Edge BC is not a bridge because cycle B–C–D–B creates an alternative path.

For tree edge C–D:

\[
low[D]=1<tin[C]=2
\]

CD is not a bridge because D has a back edge to B.

For tree edge C–E:

\[
low[E]=4>tin[C]=2
\]

CE is a bridge.

Hence the bridges are AB and CE.

### 12.2. Identifying articulation points

B is not a DFS root. B has child C with:

\[
low[C]=1\geq tin[B]=1
\]

Therefore B is an articulation point.

C is also not a root. C has child E with:

\[
low[E]=4\geq tin[C]=2
\]

Therefore C is an articulation point.

A is the DFS root yet has only one DFS tree child, B, so A is not an articulation point.

Final result:

- Articulation points: B and C.
- Bridges: AB and CE.
- Edges in triangle B–C–D are not bridges because each lies on a cycle.

This example illustrates why two different conditions must be used: strict greater-than for bridges, greater-than-or-equal for non-root articulation points.

## 13. Common mistakes

**Confusing articulation points with high-degree vertices.** High degree does not automatically make a vertex an articulation point. A degree-2 vertex can be an articulation point if it connects two branches with no alternative path; a high-degree vertex in a dense graph might not be an articulation point.

**Confusing bridges with high-weight edges.** Bridges are determined by connectivity role, not edge cost or length.

**Assuming every DFS tree edge is a bridge.** A tree edge can have a detour via a back edge from the subtree to an ancestor. Must check low.

**Using the wrong inequality sign in the bridge condition.** Edge \((u,v)\) is a bridge when \(low[v]>tin[u]\), not when \(low[v]\geq tin[u]\).

**Using the wrong inequality sign in the articulation point condition.** For non-root vertices, the condition is \(low[v]\geq tin[u]\). The equality case still causes the subtree to detach when u is deleted.

**Applying the internal-vertex condition to the root.** A DFS root is an articulation point when it has at least two DFS children. Do not apply the non-root low condition directly.

**Marking the root as an articulation point just because it has one child.** A root with exactly one DFS subtree does not split branches into multiple parts when deleted.

**Forgetting to handle disconnected graphs.** DFS must be run from every unvisited vertex; running from only one vertex misses other components.

**Updating low with the wrong timestamp.** For a back edge to an ancestor, use tin of the ancestor vertex; upon returning from a child, use low of the child.

**Skipping parent edges incorrectly in multigraphs.** With parallel edges, skipping all edges going to the parent vertex misses alternative paths. Edge IDs must be compared.

**Assuming an alternative path suffices without checking endpoints.** A bridge requires another path connecting its two endpoints after removing the edge. An articulation point requires examining components after removing the vertex and all incident edges.

**Concluding a real network is completely safe because there are no bridges.** Having no bridges only guarantees no disconnection by a single edge failure in the model. It does not account for common-cause failures, simultaneous multi-edge failures, capacity, or transmission direction.

## 14. Procedure for analyzing articulation points and bridges

When solving problems or evaluating networks, follow these steps:

1. **Define the model.** Specify undirected or directed graph, simple or multigraph, and what vertices/edges represent.
2. **Identify connected components.** Compute \(c(G)\) to know the initial state.
3. **Distinguish failure types.** Delete vertices to find articulation points; delete edges to find bridges.
4. **If the graph is small, test directly.** Compute component counts before and after deleting each element to understand the definition.
5. **If the graph is large, run low-link DFS.** Record tin, update low, and check conditions.
6. **Handle roots separately.** Count DFS children of each component root.
7. **Interpret results.** Point out which vertices or edges are single points of failure that can split the network.
8. **Propose redundancy.** Create alternative paths or independent redundant components and re-analyze.
9. **State limitations.** Distinguish single failures in the graph model from simultaneous or common-cause failures in real systems.

## 15. Self-check exercises

### Exercise 1: Identifying articulation points

A graph is the path A–B–C–D. Which vertices are articulation points?

**Answer:** B and C. Deleting either of these vertices splits the remaining graph into multiple components; deleting A or D only removes a leaf.

### Exercise 2: Identifying bridges

In the path A–B–C–D, which edges are bridges?

**Answer:** All of AB, BC, and CD. Each edge is the sole link between two sides of the path.

### Exercise 3: Edge in a cycle

An edge e lies on a cycle. Can e be a bridge?

**Answer:** No. The remainder of the cycle forms an alternative path between the two endpoints after deleting e.

### Exercise 4: Triangle

In a triangle graph, are there any articulation points or bridges?

**Answer:** None. Deleting a vertex still leaves an edge connecting the remaining two vertices; deleting an edge still leaves a path through the third vertex.

### Exercise 5: Tree

A tree has at least two vertices. Is every edge of it a bridge?

**Answer:** Yes. A tree has no cycles, so no edge has an alternative path.

### Exercise 6: Bridge condition

In a DFS tree, u is the parent of v, \(tin[u]=3\) and \(low[v]=5\). Is edge uv a bridge?

**Answer:** Yes, because \(low[v]=5>3=tin[u]\).

### Exercise 7: Equality case

In a DFS tree, u is the parent of v, \(tin[u]=4\) and \(low[v]=4\). Is edge uv a bridge?

**Answer:** No. Subtree v can return to u via a back edge; the bridge condition uses strict greater-than.

### Exercise 8: Articulation point condition

u is not a DFS root, has child v with \(tin[u]=6\) and \(low[v]=6\). Is u an articulation point?

**Answer:** Yes. \(low[v]\geq tin[u]\), so when u is deleted, subtree v has no path connecting upward to the parent's side.

### Exercise 9: DFS root

A DFS root has one DFS child. Is the root an articulation point according to the root condition?

**Answer:** No. A root is an articulation point only when it has at least two DFS children.

### Exercise 10: Root with multiple children

A DFS root has three DFS children. Is the root an articulation point?

**Answer:** Yes. Deleting the root turns the three subtrees into separate components.

### Exercise 11: Complexity

How much time does the DFS algorithm for finding all articulation points and bridges on a graph with V vertices and E edges take with an adjacency list?

**Answer:** \(O(V+E)\), because each vertex and each edge is processed a constant number of times.

### Exercise 12: Distinguishing two resilience types

A connected graph has an articulation point but no bridges. Can that happen? Give an example structure.

**Answer:** Yes. Two triangles sharing one vertex B have B as an articulation point, yet every edge lies on a cycle so there are no bridges.

### Exercise 13: Inference from trees

A connected graph has all edges as bridges. What can be concluded about the graph?

**Answer:** It is a tree. If it had a cycle, the edges on the cycle could not be bridges; thus the graph has no cycles and is connected.

### Exercise 14: Proposing redundancy

A link uv is a bridge and deleting it splits the network into two sides. What effect does adding a new link between the two sides have?

**Answer:** It creates an alternative path between the two sides; edge uv then lies on a cycle and is no longer a bridge, assuming the new link operates independently.

## Conclusion

An articulation point is a vertex whose deletion increases the number of connected components; a bridge is an edge with the same effect when deleted. An edge is a bridge if and only if it does not lie on any cycle. DFS finds these elements in \(O(V+E)\) using entry time `tin` and `low` values: tree edge \((u,v)\) is a bridge when \(low[v]>tin[u]\); non-root vertex u is an articulation point if it has a child v with \(low[v]\geq tin[u]\); a root is an articulation point when it has at least two DFS children. The concepts of 2-vertex-connectivity, 2-edge-connectivity, connectivity numbers, and disjoint paths broaden the perspective from single failures to tolerance of multiple failures. When applying to real networks, graph structure must be combined with information about capacity, direction, failure probabilities, and shared infrastructure dependencies.
