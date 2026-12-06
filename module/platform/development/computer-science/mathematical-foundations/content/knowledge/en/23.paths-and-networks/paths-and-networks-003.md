# Eulerian trails, Eulerian circuits, and existence conditions

In a network of vertices and edges, sometimes the goal is not to visit every vertex, but to traverse **every edge exactly once**. Such a walk is called an Eulerian trail; if the walk returns to the starting vertex, it is an Eulerian circuit. This problem arises when needing to inspect every road segment, every connection, or every link without repeating edges.

Existence conditions for an Eulerian trail can be checked using the number of edges incident to each vertex and the connectivity of the graph. For undirected graphs, the number of vertices with odd degree determines whether the walk can be open or must be closed. For directed graphs, we consider in-degree and out-degree separately. This lesson belongs to the `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS` module, where discrete structures are used to model networks and analyze algorithms.

## 1. Eulerian trails and circuits

Given a graph `G=(V,E)`.

- An **Eulerian trail** (*Euler trail* or *Euler path*) is a walk that traverses each edge of the graph exactly once. Vertices may be visited multiple times.
- An **Eulerian circuit** (*Euler circuit* or *Euler cycle*) is an Eulerian trail that starts and ends at the same vertex.
- An **Eulerian graph** is a graph that has an Eulerian circuit.
- A **semi-Eulerian graph** is commonly used to refer to a graph that has an Eulerian trail but no Eulerian circuit.

If an Eulerian trail is not closed, it has two distinct endpoints. In an undirected graph, these two endpoints are precisely the two odd-degree vertices.

For example, the path graph `A—B—C` has an Eulerian trail `A → B → C`: each edge is traversed exactly once. It does not have an Eulerian circuit because it is impossible to return to `A` without retracing an edge.

A graph with cycle `A—B—C—A` has an Eulerian circuit `A → B → C → A`, using each edge exactly once.

## 2. Eulerian vs. Hamiltonian

Two concepts are often confused:

| Concept | Objects to visit/traverse exactly once | What can repeat or be omitted |
|---|---|---|
| Eulerian | Every edge | Vertices may repeat |
| Hamiltonian | Every vertex | Not all edges need to be used |

Eulerian trails focus on edges; Hamiltonian paths focus on vertices. The even/odd degree conditions of Euler's theorem are not existence conditions for Hamiltonian paths.

For example, a star graph has a central vertex connected to many leaves. The graph cannot have a Hamiltonian path if there are more than two leaves, yet we can still check for an Eulerian trail using vertex degrees and connectivity.

## 3. Vertex degree in undirected graphs

The degree `deg(v)` of vertex `v` is the number of edges incident to `v`. In a multigraph, parallel edges are counted separately. A loop (an edge connecting a vertex to itself) contributes 2 to the degree of that vertex because it has two endpoints at the same vertex.

A vertex has even degree if `deg(v)` is divisible by 2; it has odd degree if `deg(v)` is not divisible by 2.

Example:

```text
A --- B --- C
      |
      D
```

We have:

- `deg(A)=1`.
- `deg(B)=3`.
- `deg(C)=1`.
- `deg(D)=1`.

The graph has four vertices of odd degree, so it has no Eulerian trail. To have an Eulerian trail in an undirected graph, the number of odd-degree vertices can only be 0 or 2.

## 4. Euler's theorem for undirected graphs

Suppose a finite undirected graph has at least one edge. Let `V⁺={v∈V:deg(v)>0}` be the set of vertices with positive degree. Then:

**Theorem:**

1. The graph has an **Eulerian circuit** if and only if the subgraph on `V⁺` is connected and every vertex in `V⁺` has even degree.
2. The graph has an **Eulerian trail** if and only if the subgraph on `V⁺` is connected and has exactly 0 or 2 vertices of odd degree.

If there are exactly 2 vertices of odd degree, any open Eulerian trail must start at one of those two vertices and end at the other. If there are no vertices of odd degree, the Eulerian trail can be closed and is an Eulerian circuit.

The connectivity condition requires only that vertices with participating edges lie in the same component. Isolated vertices do not affect traversing all edges, so a graph does not need to be disqualified just because it has an isolated vertex.

## 5. Why must the number of odd-degree vertices be 0 or 2?

We prove that the degree condition is necessary.

When passing through a vertex in the middle of an Eulerian walk, each entry via one edge must be followed by an exit via another edge. Edges are paired into entry/exit pairs, so the number of incident edges used at that vertex is even.

- For an Eulerian circuit, every vertex appearing in the walk has equal numbers of entries and exits. Because the walk is closed, every vertex with positive degree must have even degree.
- For an open Eulerian trail, the starting vertex has one exit not paired with a preceding entry; the ending vertex has one entry not paired with a subsequent exit. The two endpoint vertices have odd degree, while all other vertices have even degree.

Therefore the number of odd-degree vertices is 0 in the circuit case and exactly 2 in the open trail case.

An additional check is the handshaking lemma:

\[
\boxed{\sum_{v\in V}\deg(v)=2|E|.}
\]

The right-hand side is even, so the total number of odd-degree vertices is always even. The handshaking lemma tells us the number of odd-degree vertices cannot be 1, 3, 5,...; Euler's theorem narrows the counts compatible with an Eulerian trail down to 0 or 2, while also requiring connectivity.

## 6. Why is the connectivity condition necessary?

A continuous walk can only transition from one edge to another at a shared vertex. If edges lie in different connected components, there is no way to move from one component to another.

Because an Eulerian trail must use all edges, all vertices with positive degree must lie in the same connected component. Isolated vertices of degree 0 contain no edges to traverse and can be ignored when checking.

For example, two disjoint triangles each have every vertex of degree 2, yet the whole graph has no Eulerian trail because one cannot move from the first triangle to the second triangle. The "all even degrees" condition alone is insufficient; the connectivity condition is also mandatory.

## 7. Why are the conditions also sufficient?

We sketch the sufficiency argument for an Eulerian circuit in a connected undirected graph where every vertex has even degree.

1. Start at a vertex with positive degree and follow unused edges.
2. Because every vertex has even degree, upon reaching a vertex other than the starting point, the edges already used to enter cannot exhaust all edges there without leaving an edge to exit. Thus the walk can only terminate at the starting point, forming a cycle.
3. If the current cycle has not used all edges, connectivity ensures there exists a vertex on the cycle with unused edges leading to the remaining edges.
4. Start a new cycle from that vertex using unused edges. The even-degree argument still applies, so the new cycle closes.
5. Splice the new cycle into the old cycle at the shared vertex. Repeat until no unused edges remain.

The result is a single circuit using each edge exactly once. This is the idea behind Hierholzer's algorithm.

With exactly two odd-degree vertices `s,t`, add a dummy edge connecting `s` and `t`. Then every vertex has even degree and the graph remains connected on vertices of positive degree, so the new graph has an Eulerian circuit. Removing the dummy edge from the circuit yields an open Eulerian trail in the original graph, with endpoints `s,t`.

## 8. Example of checking Eulerian conditions

Consider the graph with edges:

\[
E=\{AB,BC,CD,DA,AC\}.
\]

Degrees:

| Vertex | Incident edges | Degree |
|---|---|---:|
| A | AB, DA, AC | 3 |
| B | AB, BC | 2 |
| C | BC, CD, AC | 3 |
| D | CD, DA | 2 |

The graph is connected and has exactly two odd-degree vertices, `A` and `C`. Therefore an open Eulerian trail exists, starting at `A` and ending at `C` or vice versa.

A concrete trail is:

\[
A\to B\to C\to D\to A\to C.
\]

The trail uses `AB,BC,CD,DA,AC` in order, each edge exactly once.

If edge `BD` is added, the degrees of `B` and `D` increase to 3, while `A,C` remain degree 3. Then there are four odd-degree vertices and no Eulerian trail exists.

## 9. Directed graphs: in-degree and out-degree

In a directed graph, each edge is an arc `u→v`.

- **Out-degree** `outdeg(v)` is the number of arcs leaving `v`.
- **In-degree** `indeg(v)` is the number of arcs entering `v`.

A loop `v→v` contributes 1 to the in-degree and 1 to the out-degree of `v`.

When passing through a vertex in the middle of a directed walk, each incoming arc is paired with an outgoing arc. Therefore intermediate vertices must balance in-degree and out-degree.

## 10. Eulerian conditions for directed graphs

Consider a finite directed graph with at least one arc. Ignore vertices with both in-degree and out-degree equal to 0.

### Directed Eulerian circuit

The graph has an Eulerian circuit if and only if:

1. Every vertex with positive degree satisfies `indeg(v)=outdeg(v)`.
2. All vertices with positive degree belong to the same strongly connected component (SCC).

The SCC condition guarantees one can move along arc directions between parts of the graph. Degree balance ensures each entry into a vertex has an unused arc to exit until the circuit is completed.

A commonly used equivalent formulation is: all vertices with positive degree lie in the same weakly connected component and every vertex balances in-degree and out-degree. Under the degree-balance condition, weak connectivity on vertices with arcs implies they lie in the same SCC.

### Directed open Eulerian trail

The graph has an open Eulerian trail from `s` to `t` (`s≠t`) if and only if:

- `outdeg(s)=indeg(s)+1`.
- `indeg(t)=outdeg(t)+1`.
- Every vertex `v` other than `s,t` has `indeg(v)=outdeg(v)`.
- All vertices with positive degree belong to the same weakly connected component.

The starting vertex has exactly one more outgoing arc than incoming arc; the ending vertex has exactly one more incoming arc than outgoing arc. Intermediate vertices are balanced.

Sufficiency can be understood by adding a dummy arc `t→s`. Then every vertex is balanced and the graph is weakly connected on active vertices; we find an Eulerian circuit and remove the dummy arc to obtain an Eulerian trail from `s` to `t`.

## 11. Directed graph example

Consider the arcs:

\[
A\to B,\quad B\to C,\quad C\to A,\quad A\to D,\quad D\to A.
\]

Each vertex has in-degree equal to out-degree:

| Vertex | In-degree | Out-degree |
|---|---:|---:|
| A | 2 | 2 |
| B | 1 | 1 |
| C | 1 | 1 |
| D | 1 | 1 |

All vertices belong to the same SCC. Thus the graph has an Eulerian circuit, for example:

\[
A\to B\to C\to A\to D\to A.
\]

Each arc is used exactly once and the walk returns to `A`.

If arc `D→A` is removed, vertex `A` has out-degree 1 greater than in-degree, while `D` has in-degree 1 greater than out-degree. Other vertices remain balanced. The graph has an open Eulerian trail starting at `A` and ending at `D`:

\[
A\to B\to C\to A\to D.
\]

## 12. Hierholzer's algorithm

Euler's theorem tells when a trail exists. **Hierholzer's** algorithm directly constructs the trail or circuit by successively splicing sub-cycles.

Idea:

1. Choose a starting vertex matching the degree conditions.
2. Follow unused edges/arcs until no choice remains.
3. If a vertex on the current walk still has unused edges, start a new loop from that vertex.
4. Splice the new loop into the old walk.
5. Repeat until all edges have been used.

An iterative implementation using a stack:

```text
hierholzer(start):
    stack = [start]
    route = []

    while stack is not empty:
        v = stack.top()

        if v has an unused incident edge (undirected)
           or an unused outgoing arc (directed):
            choose one unused edge/arc e from v
            mark e as used
            w = the other endpoint (undirected)
                or destination (directed)
            stack.push(w)
        else:
            route.append(stack.pop())

    reverse(route)
    return route
```

To apply this to an open Eulerian trail, choose the proper starting vertex from the degree conditions. It can be implemented directly with a stack as above; an equivalent approach is to add a dummy edge/arc from the ending vertex back to the starting vertex, find an Eulerian circuit, and cut the circuit at the dummy edge/arc.

### Implementation details for undirected graphs

In an adjacency list, each undirected edge typically appears in two adjacency lists. A unique `edgeId` should be assigned to each edge and `used[edgeId]` marked so the edge is not traversed twice. In a multigraph, two parallel edges must have two distinct IDs. For a loop, both endpoints of the same edge must be represented appropriately so that degree is counted as 2 while the edge is used only once.

In a directed graph, each arc is stored once in the adjacency list of the source vertex; when taking an arc, move to the destination vertex.

## 13. Complexity of Hierholzer's algorithm

With an adjacency list and edge-marking scheme:

- Each edge or arc is taken and used exactly once.
- Each vertex is pushed onto and popped from the stack a number of times proportional to its incident edges plus its occurrences in the resulting route.
- Each adjacency list entry is examined a constant number of times if a position pointer is used or processed entries are removed.

Therefore the running time is:

\[
\boxed{O(V+E).}
\]

The stack and resulting route require `O(V+E)` memory when storing the entire vertex/edge sequence. If only existence checking is needed, degrees and connectivity can be checked without storing the full route.

## 14. How to quickly check if a graph has an Eulerian trail

For an undirected graph with at least one edge:

1. Compute the degree of every vertex.
2. Ignore degree-0 vertices when checking connectivity.
3. Run BFS/DFS from a vertex with positive degree to check that all positive-degree vertices are visited.
4. Count the number of odd-degree vertices.
5. Conclude: 0 odd vertices gives an Eulerian circuit; 2 odd vertices gives an open Eulerian trail; otherwise no Eulerian trail exists.

For a directed graph:

1. Compute `indeg(v)` and `outdeg(v)` for every vertex.
2. Check degree-balance conditions for a circuit or two-endpoint conditions for an open trail.
3. Check the appropriate connectivity: SCC for a circuit; weak connectivity on vertices with arcs for an open trail.
4. If conditions hold, choose the starting vertex according to degrees and run Hierholzer.

Do not check only degrees and skip connectivity. A graph can have all even degrees yet consist of multiple components containing edges, so it still has no single Eulerian circuit traversing all edges.

## 15. The Seven Bridges of Königsberg problem

The Seven Bridges of Königsberg problem is the historical example that led to graph theory. Model each land mass as a vertex and each bridge as an edge. The question is whether it is possible to cross each bridge exactly once.

In that model there are four odd-degree vertices. By Euler's theorem, an undirected graph has an Eulerian trail only when there are 0 or 2 odd-degree vertices. Thus a walk crossing every bridge exactly once is impossible.

The key point of modeling is that the actual physical shape of the map does not affect the conclusion; only the structure of vertices, edges, and degrees determines the existence of an Eulerian trail.

## 16. Applications in computer science and networks

### Inspecting every link

In a cable network or pipeline system, if each connection needs to be inspected exactly once, the Eulerian model tells whether a continuous inspection route can be designed.

### Route planning for mail carriers or inspection vehicles

A worker needs to traverse every street segment in an area. If the street graph has an Eulerian circuit, one can start and return to the same place without repeating street segments. If there are two odd-degree vertices, one can start at one vertex and end at the other.

If there are more than two odd-degree vertices, the problem may require repeating some edges. This motivates the *Chinese Postman Problem*, which finds the shortest route traversing every edge at least once.

### Sequence generation and testing

Some sequence-construction or link-testing problems can be represented by a graph where edges represent transitions to be executed. An Eulerian circuit helps produce a walk covering each transition exactly once, if the graph satisfies existence conditions.

## 17. Common mistakes

**Confusing Eulerian with Hamiltonian.** Eulerian requires traversing every edge exactly once; Hamiltonian requires visiting every vertex exactly once.

**Assuming all even degrees are sufficient.** Connectivity on positive-degree vertices is also required. Two disjoint cycles both have even degrees but have no single shared Eulerian circuit.

**Counting isolated vertices as a component breaking the condition.** Isolated vertices contain no edges to traverse; when checking Eulerian properties, ignore them and check connectivity of positive-degree vertices.

**Assuming an open Eulerian trail has one odd-degree vertex.** By the handshaking lemma, the number of odd-degree vertices is always even; an open Eulerian trail has exactly two odd-degree vertices.

**Counting loops with the wrong degree.** In an undirected graph, a loop contributes 2 to degree; in a directed graph, it contributes 1 to in-degree and 1 to out-degree.

**Not distinguishing parallel edges.** In a multigraph, two edges connecting the same pair of vertices are still two separate edges and must each be used once separately.

**Using undirected conditions for directed graphs.** For directed graphs, in/out-degree balance and appropriate directed or weak connectivity must be checked.

**Marking edges by vertex pair in a multigraph.** If there are parallel edges, the pair `(u,v)` does not uniquely identify a single edge. Use `edgeId` instead.

**Finding only one cycle and stopping.** A graph may have multiple sub-cycles; Hierholzer must splice them until all edges are used.

## 18. Procedure for solving Eulerian problems

1. **Identify graph type:** undirected or directed; whether loops or parallel edges exist.
2. **Identify requirement:** open trail or closed circuit; whether a concrete route needs to be output.
3. **Compute degrees:** undirected graphs use `deg`; directed graphs use `indeg` and `outdeg`.
4. **Check connectivity:** consider only positive-degree vertices; for directed graphs, choose SCC or weak connectivity check depending on walk type.
5. **Compare with theorem:** check odd-vertex count or degree-balance conditions.
6. **Choose starting point:** circuits can start at any vertex with edges; open trails start at an odd vertex or a vertex with `outdeg-indeg=1`.
7. **Run Hierholzer:** use a stack and mark each edge/arc once.
8. **Verify result:** the route must have `|E|+1` vertices if there are `|E|` edges, start/end properly, and each edge/arc must appear exactly once.

## 19. Self-check

1. How does an Eulerian trail differ from an Eulerian circuit?
2. Which object must be visited/traversed exactly once in an Eulerian trail vs. a Hamiltonian path?
3. An undirected connected graph has degrees `2,2,4,4`. Does it have an Eulerian circuit?
4. A connected graph has exactly two odd-degree vertices. What kind of Eulerian walk does it have?
5. Why does a graph consisting of two disjoint triangles have no Eulerian circuit even though every vertex has degree 2?
6. What degree conditions must a directed graph satisfy to have an open Eulerian trail from `s` to `t`?
7. How much does a loop contribute to a vertex's degree in an undirected graph?
8. Why does Hierholzer need edge IDs in a graph with parallel edges?
9. What is the complexity of Hierholzer with an adjacency list?
10. In the Seven Bridges of Königsberg problem, why does no Eulerian trail exist?

**Suggested answers:**

1. An Eulerian trail uses each edge exactly once; an Eulerian circuit also uses each edge exactly once but starts and ends at the same vertex.
2. Eulerian requires every edge once; Hamiltonian requires every vertex once.
3. Yes. All positive-degree vertices are connected and have even degree.
4. It has an open Eulerian trail, starting at one odd vertex and ending at the other odd vertex.
5. The edges lie in two different components; there is no continuous walk transitioning between the two triangles.
6. `outdeg(s)=indeg(s)+1`, `indeg(t)=outdeg(t)+1`, all other vertices balanced, and vertices with arcs belong to the same weakly connected component.
7. 2.
8. Because two parallel edges share the same two endpoints yet remain two distinct edges that must be marked and used separately.
9. `O(V+E)`.
10. The graph has four odd-degree vertices, whereas an undirected Eulerian trail can only have 0 or 2 odd-degree vertices.

## Conclusion

An Eulerian trail uses each edge exactly once; an Eulerian circuit additionally requires the start and end points to coincide. For an undirected graph with at least one edge, the existence condition is that positive-degree vertices lie in the same connected component and there are 0 or 2 odd-degree vertices; 0 odd vertices yields a circuit, and 2 odd vertices yields an open trail. For a directed graph, a circuit requires every active vertex to balance in-degree and out-degree and lie in the same SCC; an open trail has exactly one vertex with out-degree surplus `+1`, one vertex with in-degree surplus `+1`, all remaining vertices balanced, and the active subgraph weakly connected. Hierholzer's algorithm constructs the Eulerian route in `O(V+E)`. These conditions determine the feasibility of covering all links in a network and form the basis for many routing, testing, and route-optimization problems.
