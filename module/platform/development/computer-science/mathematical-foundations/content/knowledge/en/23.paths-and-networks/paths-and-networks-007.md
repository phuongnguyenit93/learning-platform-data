# Cuts, k-connectivity, and disjoint paths

A network may remain connected when a few links or nodes fail. To quantify that fault tolerance, graph theory studies **cuts**, **connectivity**, and the number of **disjoint paths** between vertices. Cuts describe the edges or vertices that must be removed to break connectivity; connectivity measures the minimum number that must be removed; and disjoint paths describe independent transmission routes.

Menger's theorem connects these two viewpoints: the maximum number of disjoint paths between two vertices equals the size of the corresponding minimum cut. For edge cuts, we count edges; for vertex cuts, we count intermediate vertices. This result is not only a mathematical characterization but also enables using max-flow min-cut algorithms to find independent paths in a network.

In the COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS module, these concepts help model network reliability, analyze bottlenecks, prove connectivity, and select algorithms. This lesson focuses on finite, undirected graphs; conventions on endpoints and special cases are clearly stated when formulating theorems. Directed graphs also have corresponding cut and path concepts, except arc directions must be respected when considering reachability.

## 1. Paths and connectivity

Consider a finite undirected graph \(G=(V,E)\). A **path** from \(s\) to \(t\) is a sequence of vertices:

\[
s=v_0,v_1,\ldots,v_k=t
\]

such that each consecutive pair \(v_{i-1},v_i\) is joined by an edge. The path length is the number of edges \(k\). When there are no repeated vertices, the path is also called a simple path.

Two vertices \(s,t\) are called **connected** if there exists at least one path from \(s\) to \(t\). A graph is **connected** if every pair of vertices is connected. Otherwise, the graph has multiple connected components.

Graph connectivity can be broken by deleting edges or vertices. We distinguish:

- Deleting edges keeps all vertices, yet may destroy connecting routes.
- Deleting a vertex removes that vertex together with all edges incident to it.
- Deleting a set of edges or a set of vertices can split the graph into multiple connected components.

A network with multiple alternative routes usually tolerates faults better than a network where every path must pass through a single edge or vertex.

## 2. Edge cuts

### 2.1. Cut induced by a vertex partition

For a non-empty proper subset of \(V\), i.e., \(\varnothing\ne S\subsetneq V\), denote:

\[
\delta(S)=
\{\{u,v\}\in E\mid u\in S,\ v\in V\setminus S\}
\]

The set \(\delta(S)\) consists of all edges with one endpoint in \(S\) and the other outside \(S\). This is the **edge cut** induced by the partition \((S,V\setminus S)\).

When all edges in \(\delta(S)\) are deleted, no edge connects \(S\) to \(V\setminus S\). Thus no path connects a vertex inside \(S\) to a vertex outside.

The size of the cut is:

\[
|\delta(S)|
\]

For example, if \(S=\{s,a\}\) and the edges leaving \(S\) to the rest are \(\{s,b\}\), \(\{a,c\}\), then the cut has two edges.

### 2.2. Cuts separating two vertices

For two distinct vertices \(s,t\), an edge set \(F\subseteq E\) is an **s-t edge cut** if after deleting \(F\), no path from \(s\) to \(t\) remains.

Every partition cut \(\delta(S)\) with \(s\in S\), \(t\notin S\) is an s-t cut. Conversely, if deleting an edge set \(F\) eliminates all s-t paths, let \(S\) be the set of vertices still reachable from \(s\) after deleting \(F\); every edge from \(S\) to the outside must belong to \(F\). Hence a cut of the form \(\delta(S)\) contained in \(F\) can be found.

The **minimum s-t cut** is a cut with the fewest edges:

\[
\lambda(s,t)=
\min\{|F|\mid F\text{ is an s-t edge cut}\}
\]

In a connected graph, this value is at least 1.

### 2.3. Bridges

An edge \(e\) is a **bridge** if deleting \(e\) increases the number of connected components of the graph.

In a connected graph with at least two vertices, an edge is a bridge if and only if it forms an edge cut of size 1. A bridge is a single link that every path between certain pairs of vertices must use.

For example, in a network with two clusters connected to each other by only one edge, the edge connecting the two clusters is a bridge. If that edge fails, the network splits into two parts.

Not every edge is a bridge. An edge lying on a cycle cannot be a bridge, because when that edge is deleted, one can still go around via the remaining edges of the cycle.

## 3. Vertex cuts

An **s-t vertex separating set** is a set:

\[
X\subseteq V\setminus\{s,t\}
\]

such that after deleting the vertices in \(X\) together with their incident edges, no path from \(s\) to \(t\) remains.

We exclude \(s,t\) from set \(X\) so the problem cannot be trivially solved by deleting the source or destination itself.

The minimum size of a separating set is:

\[
\kappa(s,t)=
\min\{|X|\mid
X\subseteq V\setminus\{s,t\},
\ s,t\text{ are separated in }G-X\}
\]

This definition is used directly when \(s,t\) are non-adjacent. If \(s,t\) have a direct edge connecting them, they cannot be separated by deleting only intermediate vertices; when stating the vertex version of Menger's theorem, we will require the two endpoints to be non-adjacent.

### 3.1. Articulation points

A vertex \(v\) is an **articulation point** (or cut vertex) if deleting \(v\) increases the number of connected components.

An articulation point is a node through which many connecting routes must pass. For example, if two groups of machines communicate with each other only through a single router, that router is an articulation point in the corresponding network model.

A vertex of degree 1 in a connected graph is not an articulation point if the graph still has at least two vertices after deleting it, because removing a leaf does not split the remainder. In a connected graph with at least three vertices, an articulation point is precisely a separating set of one vertex.

## 4. Edge connectivity and vertex connectivity

### 4.1. Edge connectivity

For a connected graph \(G\) with at least two vertices, the **edge connectivity**, denoted \(\lambda(G)\), is the minimum number of edges that must be deleted to make the graph disconnected:

\[
\boxed{
\lambda(G)=
\min_{\varnothing\ne S\subsetneq V}|\delta(S)|
}
\]

A graph is called \(k\)-edge-connected if deleting any fewer than \(k\) edges leaves the graph connected.

Examples:

- \(\lambda(G)=1\) when a connected graph has a bridge.
- \(\lambda(G)\ge2\) means no single edge whose deletion disconnects the graph exists.
- \(\lambda(G)\ge k\) means at least \(k\) edges must be deleted to split the graph.

### 4.2. Vertex connectivity

For a connected graph \(G\) with at least two vertices, the **vertex connectivity**, denoted \(\kappa(G)\), is the minimum number of vertices that must be deleted to make the graph disconnected or leave at most one vertex.

This convention handles the complete graph case: for \(K_n\), \(n-1\) vertices must be deleted to leave only one vertex, so:

\[
\kappa(K_n)=n-1
\]

A graph is called \(k\)-vertex-connected if it has at least \(k+1\) vertices and remains connected after deleting any set of fewer than \(k\) vertices.

Examples:

- A connected graph with an articulation point usually has \(\kappa(G)=1\), if the graph has at least three vertices.
- If \(\kappa(G)\ge2\), no single vertex is a separator.
- If \(\kappa(G)\ge k\), at least \(k\) vertices must be deleted to break connectivity under the convention above.

### 4.3. Comparing the two quantities

Edge connectivity measures link fault tolerance; vertex connectivity measures node fault tolerance. In a finite, simple, undirected connected graph with at least two vertices, we have the inequality:

\[
\boxed{
\kappa(G)\le\lambda(G)\le\delta(G)
}
\]

Where \(\delta(G)\) is the minimum degree of a vertex.

Intuitive explanation:

- To isolate a vertex of minimum degree, we only need to delete all edges incident to it. Hence \(\lambda(G)\le\delta(G)\).
- The inequality \(\kappa(G)\le\lambda(G)\) is a standard result on graph connectivity. The intuition is that a single node can bottleneck multiple links and multiple routes at once.

For example, a cycle \(C_n\) with \(n\ge3\) has every vertex of degree 2, no bridges, and no articulation points. We have:

\[
\kappa(C_n)=\lambda(C_n)=2
\]

Whereas a tree with at least two vertices has:

\[
\lambda(G)=1
\]

because every edge of a tree is a bridge. If the tree has at least three vertices, it has at least one articulation point and \(\kappa(G)=1\).

## 5. Disjoint paths

Two paths are called **edge-disjoint** if they share no edges. They may pass through the same vertex.

Two paths from \(s\) to \(t\) are called **internally vertex-disjoint** if they share no vertices other than the two endpoints \(s,t\). They are allowed to both start at \(s\) and end at \(t\).

These two concepts differ:

- Edge-disjointness focuses on link independence.
- Internal vertex-disjointness focuses on intermediate node independence.

In a simple graph, for two non-adjacent endpoints, two internally vertex-disjoint paths are also edge-disjoint. The converse is not true.

### 5.1. Example of two paths that are edge-disjoint but not vertex-disjoint

Consider the graph with edges:

\[
\{s,a\},\{a,x\},\{s,b\},\{b,x\},
\{x,c\},\{c,t\},\{x,d\},\{d,t\}
\]

The two paths:

\[
P_1:s-a-x-c-t
\]

\[
P_2:s-b-x-d-t
\]

share no edges, so they are edge-disjoint. However, they both pass through the intermediate vertex \(x\), so they are not internally vertex-disjoint.

Every path from \(s\) to \(t\) must pass through \(x\). Hence the vertex set \(\{x\}\) is an s-t separating set of size 1, and there cannot be two internally vertex-disjoint paths.

Meanwhile, the two paths above show there are at least two edge-disjoint paths. This example emphasizes that the number of independent paths depends on the type of resource we wish to avoid sharing.

## 6. Menger's theorem

Menger's theorem is the central result linking minimum cuts with maximum numbers of disjoint paths.

### 6.1. Edge version

For two distinct vertices \(s,t\) in a finite undirected graph:

\[
\boxed{
\begin{aligned}
&\text{Maximum number of pairwise edge-disjoint s-t paths}\\
&=\text{Minimum number of edges in an s-t edge cut}
\end{aligned}
}
\]

Notation:

\[
\max\{\text{number of edge-disjoint s-t paths}\}
=\lambda(s,t)
\]

Meaning: if at least \(k\) edges must be deleted to separate \(s\) from \(t\), then there exist \(k\) pairwise edge-disjoint s-t paths; furthermore, there cannot be more than \(k\) such paths.

### 6.2. Vertex version

For two non-adjacent vertices \(s,t\):

\[
\boxed{
\begin{aligned}
&\text{Maximum number of pairwise internally vertex-disjoint s-t paths}\\
&=\text{Minimum number of vertices to delete to separate s from t}
\end{aligned}
}
\]

Notation:

\[
\max\{\text{number of internally vertex-disjoint s-t paths}\}
=\kappa(s,t)
\]

The condition that \(s,t\) are non-adjacent is crucial: if there is a direct edge \(st\), the path consisting solely of that edge has no intermediate vertices, so it cannot be eliminated by deleting vertices in \(V\setminus\{s,t\}\).

### 6.3. Why must the two sides of the theorem be equal?

One inequality is easy to see:

- If there are \(k\) edge-disjoint s-t paths, every s-t edge cut must delete at least one edge on each path. Since the paths share no edges, the cut must have at least \(k\) edges.
- If there are \(k\) internally vertex-disjoint s-t paths, every vertex separating set must hit each path at a distinct intermediate vertex. Since the paths share no intermediate vertices, the separating set must have at least \(k\) vertices.

Therefore:

\[
\text{number of disjoint paths}\le
\text{minimum cut size}
\]

The deep part of Menger's theorem is the converse: there always exist enough disjoint paths to achieve the exact size of the minimum cut. We not only have an upper bound, but also a path configuration attaining that bound.

## 7. Connection with the max-flow min-cut theorem

One way to compute the number of disjoint paths is to convert the graph into a flow network.

A flow network consists of:

- A directed graph.
- Source \(s\) and sink \(t\).
- Non-negative capacities on each arc.
- Flow not exceeding capacity and conserved at intermediate vertices.

The **max-flow min-cut theorem** states:

\[
\boxed{
\text{Maximum flow value}
=
\text{Minimum s-t cut capacity}
}
\]

If every edge has capacity 1, an integer maximum flow value can be decomposed into unit s-t paths along with some cycles. Removing the cycles does not change the flow value, yielding edge-disjoint paths.

This is the algorithmic bridge between Menger's theorem and the problem of finding independent paths.

### 7.1. Finding edge-disjoint paths

To find the number of edge-disjoint s-t paths in an undirected graph:

1. Treat each edge as a resource of capacity 1.
2. Construct the corresponding flow network.
3. Compute the maximum flow from \(s\) to \(t\).
4. Decompose the integer flow into s-t paths.
5. The maximum flow value equals the maximum number of edge-disjoint paths.

For an undirected graph, an edge can be traversed in both directions. When modeling as a directed network, we use the standard representation for undirected edges with capacity 1 and handle reverse flow in the residual network. One can choose a maximum flow solution that does not carry positive flow simultaneously in opposite directions along the same edge, by canceling out opposing flow.

### 7.2. Unit flow example

In a graph with two independent routes:

\[
P_1:s-a-t,\qquad P_2:s-b-t
\]

if all four edges are distinct, we can send one unit of flow along each route. The flow value is 2.

Every s-t cut must remove at least one edge from \(P_1\) and one edge from \(P_2\), so at least two edges are needed. Deleting the two edges leaving \(s\) separates \(s\) from \(t\). Thus the minimum cut has size 2, equaling the maximum number of edge-disjoint paths.

## 8. Finding vertex-disjoint paths by vertex splitting

To find paths that share no intermediate vertices, we convert vertex limits into edge capacity limits.

For each vertex \(v\) other than source \(s\) and sink \(t\), create two new vertices:

\[
v_{\mathrm{in}},\qquad v_{\mathrm{out}}
\]

and add the arc:

\[
v_{\mathrm{in}}\to v_{\mathrm{out}}
\]

with capacity 1. This arc represents using vertex \(v\); capacity 1 ensures at most one path passes through \(v\). Keep source and sink unchanged, i.e., adopt the convention \(s_{\mathrm{in}}=s_{\mathrm{out}}=s\) and \(t_{\mathrm{in}}=t_{\mathrm{out}}=t\).

For each undirected edge \(\{u,v\}\) of the original graph, add arcs connecting the output of one vertex to the input of the other in both directions, with a sufficiently large capacity \(M\), for instance larger than the number of vertices. The source and sink are not restricted to capacity 1 because all paths are allowed to pass through them together.

Then:

1. Run maximum flow from \(s\) to \(t\) on the vertex-split network.
2. Use the capacity-1 arcs \(v_{\mathrm{in}}\to v_{\mathrm{out}}\) to limit intermediate vertex usage.
3. Decompose the integer flow into paths.
4. The maximum flow value equals the maximum number of internally vertex-disjoint s-t paths, when \(s,t\) are non-adjacent.

Capacity \(M\) must be large enough so that a minimum cut never benefits from cutting an edge-simulating arc instead of a vertex-splitting arc. Choosing \(M>|V|\) suffices in a problem with at most \(|V|-2\) intermediate vertices.

### 8.1. Why does vertex splitting work?

Every original path passing through vertex \(v\) must pass through the arc:

\[
v_{\mathrm{in}}\to v_{\mathrm{out}}
\]

This arc has capacity 1, so the total flow passing through it cannot exceed 1. When decomposing the flow into paths, at most one path uses \(v\).

Conversely, if original paths are internally vertex-disjoint, they can be transformed into paths in the vertex-split network without violating capacity 1 on any vertex-splitting arc.

Therefore the transformation preserves the exact number of paths sought.

## 9. Detecting bridges and articulation points with DFS

Besides max flow, DFS can find fragile connection points in linear time.

In DFS on an undirected graph, each vertex \(v\) has a discovery time:

\[
tin[v]
\]

Define:

\[
low[v]=
\min
\begin{cases}
tin[v],\\
tin[a]\text{ for a back edge from the subtree of }v\text{ to ancestor }a,\\
low[u]\text{ for DFS children }u\text{ of }v
\end{cases}
\]

Intuitively, \(low[v]\) is the earliest discovery time reachable from the subtree rooted at \(v\) using tree edges and at most one back edge.

### 9.1. Bridge detection condition

For a DFS tree edge \((v,u)\), where \(u\) is a child of \(v\):

\[
\boxed{low[u]>tin[v]}
\]

if and only if edge \((v,u)\) is a bridge.

Reason: if \(low[u]\le tin[v]\), \(u\)'s subtree has a path back to \(v\) or an ancestor of \(v\) without needing edge \((v,u)\); deleting that edge still leaves an alternative path. If \(low[u]>tin[v]\), there is no path reaching upward, so edge \((v,u)\) is the sole link between the subtree and the rest.

### 9.2. Articulation point detection condition

A non-root DFS vertex \(v\) is an articulation point if there exists a DFS child \(u\) such that:

\[
\boxed{low[u]\ge tin[v]}
\]

When \(v\) is deleted, the subtree rooted at \(u\) cannot loop back up to a proper ancestor of \(v\), so it becomes detached from the rest.

Separately, a DFS root is an articulation point if and only if it has at least two DFS children. If the root has only one child, deleting the root does not separate different subtrees because there is only one subtree.

### 9.3. Complexity

DFS visits each vertex once and examines each edge a constant number of times. Thus finding all bridges and articulation points takes:

\[
\boxed{O(|V|+|E|)}
\]

Auxiliary memory for discovery times, low values, DFS parents, and visited states is \(O(|V|)\).

## 10. Comprehensive example: network resilience analysis

Consider the network:

\[
V=\{s,a,b,c,t\}
\]

and:

\[
E=\{sa,at,sb,bt,ab,bc,ct\}
\]

We have two paths:

\[
P_1:s-a-t,\qquad P_2:s-b-t
\]

They are edge-disjoint and internally vertex-disjoint. Therefore there are at least two independent paths from \(s\) to \(t\).

On the other hand, the two edges \(sa,sb\) are all the edges leaving \(s\). Deleting them separates \(s\) from \(t\), so there is an edge cut of size 2. By Menger's theorem:

\[
\lambda(s,t)=2
\]

No single vertex whose deletion eliminates all s-t paths exists: deleting \(a\) leaves \(s-b-t\), deleting \(b\) leaves \(s-a-t\), and deleting \(c\) does not affect those two routes. Deleting both \(a\) and \(b\) isolates \(s\), so the minimum vertex separating set has size exactly 2. Thus:

\[
\kappa(s,t)=2
\]

The example shows the same endpoint pair can be analyzed using two types of resources: edges and intermediate vertices. The corresponding number of disjoint paths equals the size of the minimum cut of the same type.

## 11. Applications in network design and reliability

### 11.1. Communication networks

- Vertices represent routers or stations.
- Edges represent transmission links between two nodes.
- A bridge indicates a single link whose failure splits the network.
- Edge connectivity tells the minimum number of links that must fail for the network to lose connection.
- Edge-disjoint paths represent transmission routes that can provide link redundancy.

If node fault tolerance is needed, one must care about internally vertex-disjoint paths and vertex connectivity. Two routes using different links yet sharing an intermediate router can still fail together when that router fails.

### 11.2. Service infrastructure

In a service dependency model:

- Vertices can be servers, services, or data centers.
- Edges are connections or dependency relations.
- An articulation point can represent a single point of failure.
- Small cuts reveal groups of components needing protection or replication.

Cut analysis helps prioritize redundancy investments: increasing parallel links, adding alternative routes, or eliminating a single point of dependency.

### 11.3. Distribution systems

In a transportation network, disjoint paths can describe alternative routes between two regions. If every route must cross a single bridge, the corresponding edge is a bridge in the simple model. If every route must pass through one intersection, that node is an articulation point.

Graph models simplify reality; in systems with differing capacities or costs, we need flow networks with capacity weights rather than merely counting edges.

## 12. Distinguishing the concepts

| Concept | Element removed or avoided sharing | Quantity |
|---|---|---|
| s-t edge cut | Edges | Number of edges to delete to separate s and t |
| s-t vertex cut | Intermediate vertices | Number of vertices to delete to separate s and t |
| Bridge | One edge | An edge whose deletion increases the number of components |
| Articulation point | One vertex | A vertex whose deletion increases the number of components |
| Edge connectivity \(\lambda(G)\) | Edges across the whole graph | Minimum edges to delete to lose connectivity |
| Vertex connectivity \(\kappa(G)\) | Vertices across the whole graph | Minimum vertices to delete to lose connectivity or leave at most one vertex |
| Edge-disjoint paths | Edges | Paths sharing no edges |
| Internally vertex-disjoint paths | Intermediate vertices | Paths sharing only the two endpoints |

Do not use the phrase "disjoint paths" without specifying edge-disjoint or vertex-disjoint. The two requirements can yield different results.

## 13. Procedure for analyzing a network

When needing to evaluate connectivity between two vertices or resilience of the whole network, proceed in order:

1. **Model:** identify vertices, edges, and whether the graph is undirected or directed.
2. **Choose failure type:** can links fail, can nodes fail, or both?
3. **Identify endpoint pair:** protect connectivity between \(s,t\) or maintain global network connectivity?
4. **Find single points of failure:** use DFS to find bridges and articulation points.
5. **Measure connectivity:** find minimum edge or vertex cuts if minimum failure counts are needed.
6. **Count independent routes:** use Menger's theorem to relate to the number of disjoint paths.
7. **Choose algorithm:** max flow for edge cuts; vertex splitting then max flow for vertex cuts; low-link DFS for bridges and articulation points.
8. **Verify certificates:** verify paths share no resources or that the cut genuinely separates the two endpoints.
9. **Interpret limitations:** results depend on the model, such as whether edges have equal capacity or each node has equal criticality.

## 14. Common mistakes

1. **Confusing edge cuts with vertex cuts:** one removes links, the other removes intermediate nodes.
2. **Not excluding the two endpoints from vertex separating sets:** if deleting \(s\) or \(t\) is allowed, the problem becomes meaningless.
3. **Confusing edge-disjoint with vertex-disjoint paths:** paths may share no edges yet still pass through a common intermediate vertex.
4. **Forgetting the non-adjacent endpoints condition in Menger's vertex version:** a direct edge \(st\) cannot be broken by deleting intermediate vertices.
5. **Assuming having multiple paths suffices for every failure mode:** one must check the number of paths disjoint with respect to the exact resource type that can fail.
6. **Confusing bridges with edges having low-degree endpoints:** a bridge is defined by whether deleting the edge increases the number of components.
7. **Confusing articulation points with high-degree vertices:** a high-degree vertex can still be an articulation point if branches depend on it.
8. **Ignoring disconnected graphs:** global connectivity definitions must consider the initial component count and special-case conventions.
9. **Using "infinite" capacity in vertex splitting without choosing a large enough value:** edge-simulating arcs might be cut instead of vertex-limiting arcs.
10. **Concluding from an arbitrary flow instead of a maximum flow:** only a maximum flow equals a minimum cut by the theorem.
11. **Ignoring cycles in flows:** when decomposing an integer flow, cycles must be removed to obtain source–sink paths.
12. **Treating a simple model as an exact replica of a real network:** capacities, failure probabilities, and costs may need separate modeling.

## 15. Self-check exercises

**Exercise 1.** A connected graph has an edge whose deletion splits the graph into two components. What is that edge called?

**Answer:** A bridge. The graph has edge connectivity equal to 1.

**Exercise 2.** Can two s-t paths be edge-disjoint yet not internally vertex-disjoint?

**Answer:** Yes. They can pass through the same intermediate vertex while using different edges before and after that vertex.

**Exercise 3.** State the edge version of Menger's theorem.

**Answer:** The maximum number of pairwise edge-disjoint s-t paths equals the minimum number of edges that must be deleted to separate s from t.

**Exercise 4.** Why does the vertex version of Menger's theorem usually require \(s,t\) to be non-adjacent?

**Answer:** If \(s,t\) have a direct edge, the path consisting of just that edge has no intermediate vertices. This path cannot be eliminated by deleting vertices other than \(s,t\), so a vertex separating set does not exist under the standard definition.

**Exercise 5.** In the vertex-splitting algorithm, why does arc \(v_{\mathrm{in}}\to v_{\mathrm{out}}\) have capacity 1?

**Answer:** Every path passing through \(v\) must traverse that arc. Capacity 1 ensures at most one path can use intermediate vertex \(v\).

**Exercise 6.** Which low-link condition identifies a DFS tree edge \((v,u)\) as a bridge?

**Answer:**

\[
low[u]>tin[v]
\]

There is no path from \(u\)'s subtree back to \(v\) or an ancestor of \(v\) without using that tree edge.

**Exercise 7.** A connected graph has at least three vertices and has an articulation point; what is its vertex connectivity?

**Answer:** Equal to 1, because deleting a single articulation point disconnects the graph, while the original graph was connected.

## Conclusion

Cuts describe sets of edges or vertices that must be removed to break connectivity. Edge connectivity and vertex connectivity measure the minimum quantities of each resource type that must be removed. Bridges and articulation points are single-point-of-failure cases. Edge-disjoint paths and internally vertex-disjoint paths measure the number of independent alternative routes under two different criteria.

Menger's theorem states the equality between the maximum number of disjoint paths and the size of the corresponding minimum cut. The max-flow min-cut theorem turns this result into a computational method: using unit capacities for the edge-disjoint problem and vertex splitting to handle the vertex-disjoint problem. Low-link DFS complements this by finding bridges and articulation points in linear time.

When analyzing a network, clearly specify which component type can fail, which endpoint pair must be protected, and which disjointness criterion must be satisfied. Distinguishing edge cuts, vertex cuts, edge-disjoint paths, and vertex-disjoint paths helps accurately assess bottlenecks and network redundancy levels.
