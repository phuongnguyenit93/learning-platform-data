# Menger's theorem linking disjoint paths and cuts

## 1. The connectivity problem between two vertices

In a network, we often want to know how many independent routes connect two points \(s\) and \(t\). For instance, in a communication network, multiple independent routes help the system keep operating when one link fails. In graphs, this question is described using paths and cuts.

Given a finite undirected graph \(G=(V,E)\), along with two distinct vertices \(s,t\).

- An **\(s-t\) path** is a sequence of vertices starting at \(s\) and ending at \(t\), in which two consecutive vertices are joined by an edge. We may assume paths do not repeat vertices.
- Two paths are **edge-disjoint** if no edge appears in both paths.
- Two paths are **internally vertex-disjoint** if they share no vertices other than the two endpoints \(s,t\). The paths are allowed to both start at \(s\) and end at \(t\).
- An **\(s-t\) edge cut** is a set of edges whose deletion leaves no path connecting \(s\) to \(t\).
- An **\(s-t\) vertex separating set** is a set of vertices other than \(s,t\) such that deleting those vertices together with their incident edges leaves \(s\) and \(t\) disconnected.

The two ways of breaking connectivity have different meanings. Deleting edges removes specific links; deleting an intermediate vertex removes all links passing through that point.

## 2. Two versions of Menger's theorem

Menger's theorem relates the maximum number of independent paths to the minimum cut size. There are two important versions depending on whether we want paths to be edge-disjoint or internally vertex-disjoint.

### 2.1. Edge version

**Menger's theorem (edge version).** For two distinct vertices \(s,t\) in a finite undirected graph, the maximum number of pairwise edge-disjoint \(s-t\) paths equals the minimum number of edges that must be deleted to disconnect \(s\) and \(t\).

Notation:

\[
\boxed{
\max\{\text{number of pairwise edge-disjoint }s-t\text{ paths}\}
=
\min\{|C|: C\text{ is an }s-t\text{ edge cut}\}.
}
\]

Here, the paths may pass through the same intermediate vertex, as long as they do not share any edge.

This version is appropriate when each link is a component that can fail independently. If at least \(k\) edge-disjoint routes between \(s\) and \(t\) are required, then at least \(k\) edges must be deleted to break connectivity between those two vertices.

### 2.2. Vertex version

**Menger's theorem (vertex version).** For two non-adjacent vertices \(s,t\) in a finite undirected graph, the maximum number of pairwise internally vertex-disjoint \(s-t\) paths equals the minimum number of intermediate vertices that must be deleted to disconnect \(s\) and \(t\).

Notation:

\[
\boxed{
\max\{\text{number of pairwise internally vertex-disjoint }s-t\text{ paths}\}
=
\min\{|S|: S\subseteq V\setminus\{s,t\},\
G-S\text{ has no }s-t\text{ path}\}.
}
\]

The condition that \(s,t\) are non-adjacent ensures that a separating set consisting solely of intermediate vertices exists. If there is a direct edge \(st\), deleting vertices other than \(s,t\) cannot break the connection across that edge; thus a statement of this form must be restricted as above.

The vertex version is appropriate when intermediate nodes are the components that can fail. It measures the number of routes that can be maintained even when some intermediate nodes are removed.

## 3. Understanding the relationship between paths and cuts

The two sides of the theorem answer two dual questions:

- **Path side:** how many independent routes connecting \(s\) to \(t\) can we find?
- **Cut side:** how many elements at minimum must be removed so that no route connects \(s\) to \(t\)?

Because a cut must block every path, the number of element-disjoint routes cannot exceed the cut size. Menger's theorem tells us this bound is always achieved: a family with the maximum number of paths has size equal to a cut with the minimum number of edges or vertices.

One must distinguish "maximal/minimal" with respect to set inclusion from "maximum/minimum" with respect to cardinality. A set of paths is **inclusion-maximal** if no more independent paths can be added to it, yet that set might not have the maximum number of paths. Similarly, a cut is **inclusion-minimal** if no element can be removed from it while remaining a cut, yet it might not have the minimum size.

Menger's theorem states that the maximum number of paths equals the minimum cut size. The theorem does not say every inclusion-maximal family of paths or every inclusion-minimal cut has the same size.

## 4. Example 1: three independent routes

Consider a network with vertices \(s,t,a,b,c\) and six edges:

\[
\{sa,at,sb,bt,sc,ct\}.
\]

The network has three paths:

\[
s-a-t,\qquad s-b-t,\qquad s-c-t.
\]

These three paths are pairwise edge-disjoint and also internally vertex-disjoint. To break all connections from \(s\) to \(t\), we can delete the three edges \(sa,sb,sc\). Deleting only one or two edges cannot suffice because at least one branch remains intact.

Similarly, all three intermediate vertices \(a,b,c\) must be deleted to eliminate all \(s-t\) paths. Therefore:

- The maximum number of edge-disjoint paths is 3; the minimum edge cut has 3 edges.
- The maximum number of internally vertex-disjoint paths is 3; the minimum vertex separating set has 3 vertices.

Both versions of Menger's theorem are illustrated in this example.

## 5. Example 2: edge-disjoint differs from vertex-disjoint

Consider a graph with vertices

\[
\{s,x,z,a,y,w,t\}
\]

and edges forming two paths:

\[
s-x-a-y-t,\qquad s-z-a-w-t.
\]

The two paths share no edges, yet both pass through vertex \(a\). Therefore:

- 2 edge-disjoint paths can be found.
- 2 internally vertex-disjoint paths cannot be found, because every path from \(s\) to \(t\) must pass through \(a\).

The minimum edge cut has 2 edges, for instance deleting \(sx\) and \(sz\). The minimum vertex separating set has only one vertex, \(\{a\}\).

Hence the two values differ:

\[
\lambda(s,t)=2,\qquad \kappa(s,t)=1,
\]

where \(\lambda(s,t)\) is local edge connectivity and \(\kappa(s,t)\) is local vertex connectivity.

This example shows a network can survive losing a single link yet still remain vulnerable to disruption if a critical intermediate node fails.

## 6. Proof idea via the max-flow min-cut theorem

Menger's theorem can be derived from the max-flow min-cut theorem. The idea is to transform the path problem into a flow problem in a network with integer capacities.

### 6.1. Edge version

For each undirected edge, create two directed arcs in opposite directions, each with capacity 1. Choose \(s\) as the source and \(t\) as the sink.

By the max-flow min-cut theorem, the maximum flow value equals the minimum cut capacity. Because all capacities are integers, an integer maximum flow exists. An integer flow can be decomposed into unit \(s-t\) paths together with some cycles; removing the cycles does not change the flow value.

If the flow uses both opposite arcs on the same undirected edge, cancel the opposing flow. After normalization, each edge is used at most once. We obtain edge-disjoint paths.

A cut of the flow network corresponds to the set of graph edges going from the side containing \(s\) to the side containing \(t\). Since each edge has capacity 1, the cut capacity is precisely the number of cut edges. Thus, the maximum flow equals the minimum edge cut, which is the edge version of Menger's theorem.

### 6.2. Vertex version

To limit the usage of an intermediate vertex, we **split each vertex** \(v\ne s,t\) into two vertices \(v_{\mathrm{in}}\) and \(v_{\mathrm{out}}\), joined by an arc

\[
v_{\mathrm{in}}\to v_{\mathrm{out}}
\]

of capacity 1.

Each original edge is replaced by arcs connecting the out-part of one endpoint to the in-part of the other endpoint in both directions. Choose the capacity of edge-representing arcs large enough, such as \(M>|V|\). The two endpoints \(s,t\) are not split. Because \(s,t\) are non-adjacent, deleting all intermediate vertices always yields a separating set of size strictly less than \(M\).

In the new network, every unit path from \(s\) to \(t\) must pass through the split arc of each intermediate vertex it uses. Capacity 1 on this arc guarantees each intermediate vertex is used by at most one path in an integer flow. Thus, an integer maximum flow corresponds to internally vertex-disjoint paths.

On the cut side, a minimum cut does not need to cut an edge-representing arc of capacity \(M\), because a finite cut smaller than \(M\) already exists by cutting all intermediate vertex split arcs. Therefore, a minimum cut consists solely of capacity-1 arcs \(v_{\mathrm{in}}\to v_{\mathrm{out}}\). These arcs correspond to a set of intermediate vertices whose deletion cuts all \(s-t\) paths.

Applying max-flow min-cut, the maximum number of internally vertex-disjoint paths equals the minimum number of separating vertices. This is the vertex version of Menger's theorem.

## 7. Local connectivity and network resilience

Two commonly used local quantities are:

- \(\lambda(s,t)\): maximum number of edge-disjoint \(s-t\) paths, also the size of the minimum \(s-t\) edge cut.
- \(\kappa(s,t)\): maximum number of internally vertex-disjoint \(s-t\) paths, also the size of the minimum vertex separating set when \(s,t\) are non-adjacent.

For a network, these two quantities describe two different forms of redundancy. \(\lambda(s,t)\) measures the ability to maintain connectivity when links are removed; \(\kappa(s,t)\) measures the ability to maintain connectivity when intermediate nodes are removed.

For example, if \(\lambda(s,t)=4\), at least four edges are needed to break all connections between the two endpoints. If \(\kappa(s,t)=2\), deleting just two suitable intermediate vertices can disconnect them. A network with many edge-disjoint paths can still depend on a few shared nodes.

In a connected graph with at least three vertices, global edge connectivity is defined as the minimum of \(\lambda(s,t)\) over all distinct pairs of vertices. For a non-complete graph, global vertex connectivity corresponds to the minimum of \(\kappa(s,t)\) over all non-adjacent pairs of vertices; for the complete graph \(K_n\), this value is defined as \(n-1\). Global versions of Menger's theorem express that the minimum connectivity level of a network equals the minimum number of independent routes available between pairs of vertices under the edge or vertex criterion.

## 8. Procedure for applying Menger's theorem

When solving a path-and-cut problem, follow this sequence:

1. Identify the two endpoints \(s,t\) to be connected.
2. Determine whether the independence requirement is edge-disjoint or internally vertex-disjoint.
3. If considering the vertex version, check that \(s,t\) are non-adjacent or handle the direct-edge case separately.
4. Find a family of independent paths to get a lower bound on the number of paths.
5. Find an edge cut or vertex separating set to get an upper bound.
6. If the two values are equal, Menger's theorem confirms both are optimal.
7. If using algorithms, transform the problem into a maximum flow problem with appropriate capacities.

A concise proof typically consists of two parts: exhibit \(k\) independent paths, then exhibit a cut with exactly \(k\) elements. These two parts combined with Menger's theorem prove the optimal value equals \(k\).

## 9. Self-check exercises

**Exercise 1.** State the difference between the edge and vertex versions of Menger's theorem. Why can two paths be edge-disjoint yet still share an internal vertex?

**Exercise 2.** A network has three paths \(s-a-t\), \(s-b-t\), \(s-c-t\), and no other edges. Compute the maximum number of edge-disjoint paths and the minimum vertex separating set size.

**Exercise 3.** Consider a network consisting of two paths \(s-x-a-y-t\) and \(s-z-a-w-t\), with no other edges. Find \(\lambda(s,t)\) and \(\kappa(s,t)\).

**Exercise 4.** Explain the role of the capacity-1 arc from \(v_{\mathrm{in}}\) to \(v_{\mathrm{out}}\) in the vertex-splitting transformation.

**Exercise 5.** A graph has 4 pairwise edge-disjoint \(s-t\) paths. Can one conclude that at least 4 intermediate vertices are needed to disconnect \(s,t\)? Explain.

**Check answers:**

- Exercise 1: The edge version compares the number of edge-disjoint paths with the minimum edge cut. The vertex version compares the number of internally vertex-disjoint paths with the minimum vertex separating set. Paths can use different edges yet meet at a shared intermediate node.
- Exercise 2: There are 3 edge-disjoint paths; deleting the three edges connecting \(s\) to \(a,b,c\) is a minimum cut. The minimum vertex separating set is \(\{a,b,c\}\), of size 3.
- Exercise 3: \(\lambda(s,t)=2\), because the two paths are edge-disjoint and at least two edges are needed to cut the branches from \(s\). \(\kappa(s,t)=1\), because every path passes through \(a\).
- Exercise 4: The vertex-splitting arc of capacity 1 limits each unit of flow passing through that intermediate vertex to at most once, thereby ensuring the resulting paths are internally vertex-disjoint.
- Exercise 5: No. The edge version of Menger's theorem only tells us the minimum edge cut has at least 4 edges. The paths may still pass through a common intermediate vertex; to conclude about the number of separating vertices, one must apply the vertex version and verify its conditions.

Menger's theorem provides an exact bridge between path redundancy and disconnection vulnerability. Correctly identifying the unit of independence—edges or vertices—enables accurately modeling network resilience and reducing the problem to cuts or maximum flow to solve.
