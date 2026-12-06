# Graph distance and metric properties

In a network, the distance between two points is not necessarily the straight-line length connecting them. A route must follow available links, so the natural distance is the length of the shortest route. In graph theory, this concept is called **graph distance**.

Graph distance helps answer many questions: how many steps apart two vertices are, how many links at minimum are needed to transmit information, how far a vertex is from all other vertices at most, or which location can reach the entire network fastest. The properties of distance also allow proving conclusions about networks, constructing distance matrices, and choosing shortest path algorithms.

This lesson defines distance in unweighted and weighted graphs, distinguishes undirected and directed cases, proves basic properties, introduces eccentricity, radius, diameter, and graph center, and connects them with BFS, Dijkstra, and shortest path algorithms.

## 1. Path length and graph distance

Given a graph \(G=(V,E)\). A path from \(u\) to \(v\) is a sequence of consecutively adjacent vertices starting at \(u\) and ending at \(v\).

In an **unweighted** graph, each edge is considered to have length 1. The length of a path is the number of edges the path uses.

The graph distance between two vertices \(u,v\), denoted \(d(u,v)\), is the minimum length among all paths from \(u\) to \(v\):

\[
d(u,v)=\min\{|P|:P\text{ is a path from }u\text{ to }v\}
\]

Where \(|P|\) is the number of edges in path \(P\).

If \(u=v\), the trivial path consisting only of vertex \(u\) has length 0, therefore:

\[
d(u,u)=0
\]

If no path exists from \(u\) to \(v\), by convention we set:

\[
d(u,v)=\infty
\]

Some references define finite distance only on connected pairs of vertices. Using \(\infty\) helps represent the unreachable case under the same notation.

### Simple example

Consider the graph:

~~~text
    A --- B --- C
     \         /
       --- D --
~~~

Suppose the edges are \(AB,BC,AD,DC\). Then:

- \(d(A,B)=1\), because there is a direct edge \(AB\).
- \(d(A,C)=2\), via \(A-B-C\) or \(A-D-C\).
- \(d(B,D)=2\), via \(B-A-D\) or \(B-C-D\).

The example shows that distance is the minimum number of edges, not the number of vertices appearing in the sequence.

## 2. Weighted graphs

In many real-world networks, links have different costs. An edge may represent:

- Geographic distance or travel time.
- Data transmission cost.
- Fee level, latency, or energy consumption.
- Connection cost between two components.

Then the graph is assigned edge weights \(w(e)\). For a path:

\[
P=(v_0,e_1,v_1,\ldots,e_k,v_k)
\]

the weighted length is the sum of edge weights:

\[
\ell(P)=\sum_{i=1}^{k}w(e_i)
\]

Weighted distance is defined as:

\[
\boxed{d(u,v)=\min_{P:u\leadsto v}\ell(P)}
\]

If there is no path, the distance equals \(\infty\).

In most basic shortest path problems, we assume non-negative weights:

\[
w(e)\ge0
\]

This assumption ensures that adding a loop cannot decrease the total cost of a route. If negative weights exist, additional algorithms and conditions are needed; negative cycles can cause path costs to have no lower bound.

### Weighted example

Consider a network with edges:

| Edge | Weight |
|---|---:|
| \(AB\) | 2 |
| \(AC\) | 5 |
| \(BC\) | 1 |
| \(BD\) | 4 |
| \(CD\) | 2 |
| \(DE\) | 1 |
| \(CE\) | 6 |

We want to find the distance from \(A\) to \(D\). There are several routes:

- \(A-B-D\): cost \(2+4=6\).
- \(A-C-D\): cost \(5+2=7\).
- \(A-B-C-D\): cost \(2+1+2=5\).

Therefore:

\[
d(A,D)=5
\]

The shortest path is \(A-B-C-D\). A route with fewer edges does not necessarily have a smaller total weight; total costs must be compared.

## 3. Basic properties of distance

For a connected undirected graph that is unweighted or has positive edge weights, graph distance satisfies the four properties of a **metric** (metric distance).

For all \(u,v,w\in V\):

### 3.1. Non-negativity

\[
d(u,v)\ge0
\]

Path length is a non-negative number of edges in an unweighted graph, or a sum of non-negative weights in a weighted graph.

### 3.2. Identity

\[
d(u,v)=0\iff u=v
\]

If \(u=v\), the trivial path has length 0. If \(u\ne v\), any path from \(u\) to \(v\) must use at least one edge of positive length, so the distance is positive.

In an unweighted graph, each edge has length 1, so this property always holds on connected pairs of vertices. For weighted graphs, positive edge weights are needed to guarantee that distinct vertices have positive distance.

### 3.3. Symmetry

For an undirected graph:

\[
d(u,v)=d(v,u)
\]

Indeed, if \(P\) is a path from \(u\) to \(v\), reversing the order of vertices in \(P\) yields a path from \(v\) to \(u\) of the same length. Every path in one direction has a corresponding reverse path, so the two minimum values are equal.

Symmetry does not necessarily hold in a directed graph.

### 3.4. Triangle inequality

For all \(u,v,w\):

\[
\boxed{d(u,w)\le d(u,v)+d(v,w)}
\]

To go from \(u\) to \(w\), we can go from \(u\) to \(v\) along a shortest path and then from \(v\) to \(w\) along a shortest path. Concatenating these two paths forms a walk from \(u\) to \(w\) with total length \(d(u,v)+d(v,w)\). The shortest path cannot be longer than the constructed walk, so the inequality holds.

If the two concatenated segments create a cycle, we can remove that cycle in the non-negative weight case; removing a cycle does not increase the length.

## 4. When is graph distance a metric?

A metric on a set \(V\) is a function:

\[
d:V\times V\to\mathbb{R}_{\ge0}
\]

satisfying:

1. \(d(u,v)\ge0\).
2. \(d(u,v)=0\) if and only if \(u=v\).
3. \(d(u,v)=d(v,u)\).
4. \(d(u,w)\le d(u,v)+d(v,w)\).

Path distance in a connected undirected graph, where each edge has positive weight, is a metric on the vertex set.

### Disconnected graphs

If the graph is disconnected, there are pairs of vertices with no path. When setting \(d(u,v)=\infty\), the distance function is no longer a finite real-valued metric on all of \(V\times V\).

We can:

- Consider each connected component separately; distance on each component is a metric if edge weights are positive.
- Use an extended metric taking values in \([0,\infty]\), where disconnected pairs have infinite distance.

One should not replace \(\infty\) with 0 or an arbitrary number, as that distorts the meaning of distance.

### Zero weights

If edges with weight 0 are allowed, two distinct vertices can have distance 0. Then the identity property of a metric is violated, although non-negativity, symmetry, and the triangle inequality may still hold.

Such a function is usually called a **pseudometric**. A metric can be formed on equivalence classes by merging vertices at distance 0 from each other, if the zero-distance relation defines appropriate classes.

### Negative weights

Negative weights change the problem significantly:

- If there is a negative cycle that can be entered and exited on the considered route, repeating the cycle can decrease the total weight without bound; then no finite minimum distance exists.
- If there is no relevant negative cycle, shortest paths may still be defined, but algorithms using the non-negative weight assumption like Dijkstra are no longer guaranteed to be correct.

Therefore, when using metric properties and shortest path algorithms, assumptions about direction and weights must be stated clearly.

## 5. Distance in directed graphs

In a directed graph, a path from \(u\) to \(v\) may only use arcs in the correct direction. We define:

\[
d(u,v)=\min\{\ell(P):P\text{ is a directed path from }u\text{ to }v\}
\]

Directed distance may be asymmetric:

\[
d(u,v)\ne d(v,u)
\]

For example, if there is only arc \(A\to B\) with weight 1, then:

\[
d(A,B)=1,\qquad d(B,A)=\infty
\]

In a directed graph with non-negative weights, the triangle inequality still holds when the distances are finite: concatenating a path from \(u\) to \(v\) with a path from \(v\) to \(w\) yields a directed walk from \(u\) to \(w\).

Due to the lack of symmetry, directed distance is usually not a metric. A structure that satisfies only non-negativity, identity, and the triangle inequality without requiring symmetry is sometimes called a **quasi-metric**; exact terminology varies by reference.

## 6. Distance matrix

For a finite graph with \(n\) vertices \(v_1,\ldots,v_n\), we can represent all distances using a **distance matrix**:

\[
D=(d(v_i,v_j))_{n\times n}
\]

The entry in row \(i\), column \(j\) is the distance from \(v_i\) to \(v_j\).

For an undirected graph, the distance matrix is symmetric:

\[
d(v_i,v_j)=d(v_j,v_i)
\]

All entries on the main diagonal equal 0. For a disconnected graph, some off-diagonal entries may equal \(\infty\).

### Distance matrix example

For the weighted graph in section 2, the shortest distances are:

| From/To | A | B | C | D | E |
|---|---:|---:|---:|---:|---:|
| **A** | 0 | 2 | 3 | 5 | 6 |
| **B** | 2 | 0 | 1 | 3 | 4 |
| **C** | 3 | 1 | 0 | 2 | 3 |
| **D** | 5 | 3 | 2 | 0 | 1 |
| **E** | 6 | 4 | 3 | 1 | 0 |

For instance, \(d(B,E)=4\) along the path \(B-C-D-E\), with weight \(1+2+1=4\). The matrix is symmetric because the graph is undirected.

A distance matrix is useful when needing to look up many vertex pairs, analyze central positions, or compare network structures.

## 7. Eccentricity, radius, and diameter

Pairwise distances allow describing the position of a vertex relative to the entire network.

### Eccentricity

For a finite connected graph, the **eccentricity** of vertex \(v\) is the maximum distance from \(v\) to any vertex:

\[
\boxed{e(v)=\max_{u\in V}d(v,u)}
\]

Eccentricity tells how far vertex \(v\) is from the farthest other vertex. In a weighted graph, the value is computed by total weight; in an unweighted graph, it is the number of edges.

### Radius

The **radius** of the graph is the minimum eccentricity:

\[
\boxed{\operatorname{rad}(G)=\min_{v\in V}e(v)}
\]

The radius measures the best worst-case farthest distance achievable if one vertex is chosen as a central location.

### Diameter

The **diameter** is the maximum eccentricity:

\[
\boxed{\operatorname{diam}(G)=\max_{v\in V}e(v)}
\]

Equivalently:

\[
\operatorname{diam}(G)=\max_{u,v\in V}d(u,v)
\]

The diameter is the largest distance between two vertices in the graph.

### Center and periphery

- The **graph center** is the set of vertices whose eccentricity equals the radius.
- The **periphery** is the set of vertices whose eccentricity equals the diameter.

A graph may have multiple center vertices or multiple peripheral vertices.

## 8. Example computing eccentricity, radius, and diameter

Using the distance matrix from section 6:

| Vertex | Farthest distance | Eccentricity |
|---|---|---:|
| A | \(d(A,E)=6\) | 6 |
| B | \(d(B,E)=4\) | 4 |
| C | \(d(C,A)=3\) or \(d(C,E)=3\) | 3 |
| D | \(d(D,A)=5\) | 5 |
| E | \(d(E,A)=6\) | 6 |

Therefore:

\[
\operatorname{rad}(G)=\min\{6,4,3,5,6\}=3
\]

and:

\[
\operatorname{diam}(G)=\max\{6,4,3,5,6\}=6
\]

The graph center consists only of vertex \(C\), while the periphery consists of \(A,E\).

We have the general inequality:

\[
\operatorname{rad}(G)\le\operatorname{diam}(G)
\le2\operatorname{rad}(G)
\]

The second inequality can be proved as follows. Let \(c\) be a center vertex, so \(e(c)=\operatorname{rad}(G)\). For any two vertices \(u,v\), the triangle inequality gives:

\[
d(u,v)\le d(u,c)+d(c,v)
\le2\operatorname{rad}(G)
\]

Taking the maximum over all \(u,v\), we obtain:

\[
\operatorname{diam}(G)\le2\operatorname{rad}(G)
\]

## 9. Characteristics of distance in trees

In a tree, between any two vertices there is exactly one simple path. Therefore, the distance between two vertices equals the length of that unique path (or the sum of weights on that path if the tree has non-negative weights).

Example:

~~~text
        A
       / \
      B   C
     /     \
    D       E
~~~

In this tree:

- \(d(D,B)=1\).
- \(d(D,A)=2\).
- \(d(D,E)=4\), along the path \(D-B-A-C-E\).

Vertex \(A\) has eccentricity 2; vertices \(B,C\) have eccentricity 3; vertices \(D,E\) have eccentricity 4. Thus the center is \(A\), the radius is 2, and the diameter is 4.

In a tree, a diameter is a longest path between two vertices. For an unweighted tree, the center lies in the middle of the diameter; depending on the number of edges on the diameter, a tree may have one center or two adjacent centers. For a weighted tree, the center's location also depends on edge lengths and may lie inside an edge if choosing a point along an edge is permitted.

## 10. Finding distances using BFS

For an unweighted graph, **BFS** (Breadth-First Search) finds the shortest distance from a source vertex to every reachable vertex.

BFS traverses the graph layer by layer:

- Layer 0 consists of the source vertex.
- Layer 1 consists of vertices adjacent to the source.
- Layer 2 consists of vertices at distance exactly 2 edges from the source.
- Subsequent layers are expanded in increasing order of distance.

Because the queue processes vertices in the order they are discovered, the first time BFS visits a vertex is precisely when the shortest distance to that vertex is found in an unweighted graph.

~~~text
BFS(G, source):
    for each vertex v:
        distance[v] = infinity

    distance[source] = 0
    queue = [source]

    while queue is not empty:
        u = queue.pop_front()
        for each neighbor v of u:
            if distance[v] == infinity:
                distance[v] = distance[u] + 1
                parent[v] = u
                queue.push_back(v)

    return distance, parent
~~~

If an adjacency list is used, BFS runs in:

\[
O(|V|+|E|)
\]

time. The parent array allows reconstructing a shortest path by backtracking from destination to source.

## 11. Finding distances in weighted graphs

### Dijkstra

Dijkstra's algorithm finds the shortest path from a single source to the remaining vertices when all edge weights are non-negative.

The idea is to always select the unprocessed vertex with the smallest tentative distance, then try to improve distances to adjacent vertices via relaxation:

\[
d[v]\leftarrow\min(d[v],d[u]+w(u,v))
\]

With a priority queue and an adjacency list, the common implementation has complexity:

\[
O((|V|+|E|)\log|V|)
\]

Do not use Dijkstra when there are negative-weight edges because greedily selecting the vertex with the smallest tentative distance may lock in a value before a cheaper path is discovered.

### Bellman–Ford

Bellman–Ford allows negative-weight edges and can detect negative cycles reachable from the source. The algorithm repeatedly relaxes edges for at most \(|V|-1\) passes; if there is still an edge that can be relaxed afterward, a negative cycle reachable from the source exists.

The time complexity is typically:

\[
O(|V||E|)
\]

If a reachable negative cycle exists and can reach the target destination, the distance to the destination has no finite minimum value.

### Floyd–Warshall

If distances between all pairs of vertices are needed, the Floyd–Warshall algorithm uses dynamic programming to sequentially allow intermediate vertices:

\[
D_{ij}\leftarrow\min(D_{ij},D_{ik}+D_{kj})
\]

The time complexity is \(O(|V|^3)\), memory \(O(|V|^2)\). The algorithm supports negative edges but cannot produce correct finite distances if a negative cycle exists; negative diagonal entries after execution can signal a negative cycle.

## 12. Comparing distance algorithms

| Algorithm | Graph type | Weights | Common problem |
|---|---|---|---|
| BFS | Directed or undirected | Unweighted / all edges equal weight | Single source to many vertices |
| Dijkstra | Directed or undirected | Non-negative | Single source to many vertices |
| Bellman–Ford | Directed or undirected | Can be negative, no affecting negative cycle | Single source to many vertices, negative cycle detection |
| Floyd–Warshall | Directed or undirected | Can be negative, no negative cycle | All pairs of vertices |

Choose an algorithm based on graph structure, sign of weights, and number of source/destination queries needed. One should not choose an algorithm based solely on the problem name "shortest path".

## 13. Applications of graph distance

### Routing and transportation

Vertices represent intersections or devices, and edges represent connecting routes. Weights can be length, time, or cost. Shortest paths help choose routes with the lowest total cost according to the modeled quantity.

### Social networks

Users are vertices, and connection relations are edges. The distance between two people is the minimum number of links that must be traversed. Eccentricity and graph center can help analyze closeness to the network center.

### Computer networks

Routers or servers are vertices, and links are edges. Weights can represent latency, cost, or resource consumption. Weighted shortest distance supports selecting transmission routes.

### Data structure analysis

In trees or state graphs, distance measures the minimum number of transition steps between two states. BFS finds the fewest steps in an unweighted state space; Dijkstra is suitable when each step has different but non-negative cost.

### Service placement

If we want to choose a vertex such that the farthest distance to all other vertices is minimized, we find the graph center:

\[
\arg\min_{v\in V}\max_{u\in V}d(v,u)
\]

This is the basic model for placing a service center, warehouse, or support point so that the worst-case distance is minimized.

## 14. Procedure for solving distance problems

When encountering a graph distance problem:

1. **Identify graph type:** undirected or directed; connected or not.
2. **Identify measured quantity:** edge count, length, time, cost, or another weight.
3. **Check weights:** unweighted, non-negative, or possibly negative.
4. **Write the distance definition clearly:** minimum value over all valid paths.
5. **Choose an algorithm:** BFS, Dijkstra, Bellman–Ford, or Floyd–Warshall according to assumptions and query requirements.
6. **Compute distances:** record tentative distances and relaxation steps to avoid missing better paths.
7. **Verify paths:** reconstruct the corresponding path and sum its weights again to confirm.
8. **If global graph characteristics are needed:** compute eccentricity, radius, diameter, center, and periphery.
9. **Check properties:** symmetry applies only to undirected graphs; the triangle inequality applies when distances are properly defined.

## 15. Common mistakes

- **Counting vertices instead of edges:** a path with \(k\) edges contains \(k+1\) vertices, so length is not the number of vertices.
- **Using the route with fewest edges in a weighted graph:** distance depends on total weight, not only edge count.
- **Assuming directed graphs are symmetric:** it may be possible to go from \(u\) to \(v\) but not back.
- **Treating infinite distance as a finite number:** \(\infty\) denotes that no path exists.
- **Claiming a metric when 0-weight edges exist:** two distinct vertices can have distance 0.
- **Using Dijkstra with negative weights:** the non-negativity condition is essential for the algorithm's correctness.
- **Ignoring negative cycles:** a finite minimum distance may not exist.
- **Confusing radius and diameter:** radius is the minimum eccentricity; diameter is the maximum eccentricity.
- **Finding the center by maximum vertex degree:** the center is determined by the smallest maximum distance, not the number of directly incident edges.
- **Computing only a few rows of the matrix when diameter is needed:** diameter requires considering the maximum distance over all pairs of vertices.

## 16. Self-check

**Exercise 1.** In an unweighted graph, what is the length of a path with 4 edges?

Length equals 4, regardless of whether the sequence has 5 vertices or some vertex repetitions in a walk.

**Exercise 2.** If \(d(A,B)=3\) and \(d(B,C)=4\), what bound is implied for \(d(A,C)\)?

By the triangle inequality:

\[
d(A,C)\le d(A,B)+d(B,C)=7
\]

This is an upper bound; the actual distance may be less than 7.

**Exercise 3.** Why is \(d(u,v)=d(v,u)\) in an undirected graph with positive weights?

Because reversing a path from \(u\) to \(v\) creates a path from \(v\) to \(u\) with the same total weight.

**Exercise 4.** Is a disconnected graph a finite metric on the entire vertex set?

No. There are pairs of vertices with no path, so the distance is \(\infty\). A metric can be considered separately on each connected component.

**Exercise 5.** Given eccentricities \(e(A)=6,e(B)=4,e(C)=3,e(D)=5,e(E)=6\), what are the radius and diameter?

\[
\operatorname{rad}(G)=3,\qquad
\operatorname{diam}(G)=6
\]

The center is \(C\), and the periphery is \(A,E\).

**Exercise 6.** Which algorithm should be chosen to find single-source distances in an unweighted graph?

Use BFS, with time \(O(|V|+|E|)\) when represented by an adjacency list.

**Exercise 7.** When can Dijkstra be used safely?

When all edge weights are non-negative. If negative weights exist, consider Bellman–Ford or another suitable algorithm.

Graph distance is the minimum length of a valid path between two vertices. In a connected undirected graph with positive weights, it forms a metric thanks to non-negativity, identity, symmetry, and the triangle inequality. Understanding assumptions about direction, weights, and connectivity helps choose the right algorithm, compute characteristics like radius and diameter, and accurately model reachability costs in networks.
