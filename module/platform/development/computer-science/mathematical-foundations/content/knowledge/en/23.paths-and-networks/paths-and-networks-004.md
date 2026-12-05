# Hamiltonian paths, cycles, and differences from Eulerian graphs

In the **Paths and Networks** chapter, this lesson distinguishes two common goals when traversing a graph: visiting every vertex exactly once and traversing every edge exactly once. A Hamiltonian path visits all vertices without repeating any vertex; a Hamiltonian cycle also returns to the starting point. Meanwhile, an Eulerian trail uses every edge exactly once and may pass through a vertex multiple times. Clearly understanding whether the target to be traversed is vertices or edges helps select the right model and algorithm for a network problem.

This lesson belongs to the `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS` module. The module builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; at the same time, it develops the ability to reason about correctness, analyze algorithmic growth, and model problems using mathematical notation and structures. Hamiltonian and Eulerian concepts are tools for modeling routes, state-visiting orders, connection verification, and movement optimization in networks.

After this lesson, learners can:

- Define Hamiltonian paths and Hamiltonian cycles in finite graphs.
- Distinguish Hamiltonian paths/cycles from Eulerian trails/circuits.
- Identify necessary conditions for a graph to have a Hamiltonian cycle.
- Apply Dirac's theorem and Ore's theorem as sufficient conditions.
- Use bipartiteness and cut vertices to reason about Hamiltonicity.
- Describe algorithms to find a Hamiltonian cycle using backtracking or subset dynamic programming.
- Explain why the Hamiltonian problem is harder than the Eulerian problem on general graphs.
- Choose an appropriate Hamiltonian or Eulerian model for a practical network problem.

## 1. Graphs, paths, and cycles

In this lesson, we consider a finite undirected simple graph:

\[
G=(V,E),
\]

where `V` is the set of vertices and `E` is the set of edges. A **path** is a sequence of consecutive vertices such that each pair of adjacent vertices in the sequence is connected by an edge. A **cycle** is a closed path whose starting vertex coincides with its ending vertex.

When considering a simple path, vertices do not repeat. For a simple cycle in a simple graph, vertices appear only once, except that the starting vertex is repeated at the end to close the cycle.

Two different counting questions lead to the two core concepts:

- Do we need to visit all **vertices**?
- Do we need to use all **edges**?

Hamiltonian focuses on vertices; Eulerian focuses on edges.

## 2. Hamiltonian paths

A **Hamiltonian path** in a graph `G` is a path that visits every vertex of `G` exactly once.

If the graph has `n` vertices, a Hamiltonian path has exactly `n` vertices and `n−1` edges. The sequence of vertices can be written:

\[
v_1,v_2,\ldots,v_n,
\]

where:

- Every vertex of `G` appears exactly once.
- For each `i=1,...,n−1`, the edge `{vᵢ,vᵢ₊₁}` belongs to `E`.

A Hamiltonian path is not required to start or end at a specified vertex, unless the problem adds that condition.

### Example

The path graph `P₄` has vertices `a,b,c,d` and edges `ab,bc,cd`. The sequence:

\[
a\to b\to c\to d
\]

is a Hamiltonian path because it visits all four vertices exactly once.

A graph can have multiple different Hamiltonian paths, or no Hamiltonian path at all.

## 3. Hamiltonian cycles

A **Hamiltonian cycle** is a cycle that visits every vertex of the graph exactly once and returns to the starting vertex.

For a simple graph with at least 3 vertices, a Hamiltonian cycle has the form:

\[
v_1\to v_2\to\cdots\to v_n\to v_1,
\]

where `v₁,...,vₙ` are all the distinct vertices of `G`, and every consecutive pair including `{vₙ,v₁}` is an edge.

A graph that has a Hamiltonian cycle is called a **Hamiltonian graph**. Every graph with a Hamiltonian cycle has a Hamiltonian path: simply remove one edge of the cycle. The converse is not true; having a Hamiltonian path does not guarantee having a Hamiltonian cycle.

### Example

The cycle graph `C₄` has a Hamiltonian cycle:

\[
a\to b\to c\to d\to a.
\]

Meanwhile `P₄` has a Hamiltonian path but no Hamiltonian cycle because its two endpoints are not connected to each other.

## 4. Eulerian trails and Eulerian circuits

An **Eulerian trail** (*Euler trail* or *Eulerian trail*) is a walk that traverses each edge of the graph exactly once. The walk may repeat vertices.

An **Eulerian circuit** (*Euler circuit* or *Eulerian circuit*) is a closed Eulerian trail: it starts and ends at the same vertex while using each edge exactly once.

A graph with an Eulerian circuit is called an **Eulerian graph**. A graph with an open Eulerian trail but no Eulerian circuit is usually called semi-Eulerian (*semi-Eulerian*).

Key point:

- Hamiltonian: every vertex is visited exactly once.
- Eulerian: every edge is traversed exactly once.

In an Eulerian trail, a vertex can appear multiple times in the sequence because the walk can enter and leave the same vertex via different edges.

## 5. Table distinguishing Hamiltonian and Eulerian

| Feature | Hamiltonian | Eulerian |
|---|---|---|
| Objects to traverse | All vertices | All edges |
| Repetition rule | Each vertex exactly once (except closing the cycle) | Each edge exactly once; vertices may repeat |
| Path / Trail | Start and end may differ | Can be open if there are exactly two odd-degree vertices |
| Cycle / Circuit | Visits each vertex once and returns to start | Uses every edge once and returns to start |
| Easy-to-check characterization | No simple general necessary-and-sufficient criterion for simple graphs | Based on connectivity and number of odd-degree vertices |
| General difficulty | Finding a Hamiltonian cycle is NP-complete | Finding an Eulerian trail/circuit has a linear-time algorithm |

Do not infer that a Hamiltonian graph must be Eulerian or vice versa. The two properties impose different requirements.

## 6. Examples showing the two concepts differ

### Path graph `P₄`

The graph `P₄` has the sequence:

\[
a-b-c-d.
\]

It has a Hamiltonian path `a→b→c→d`. It also has an Eulerian trail because this walk uses every edge exactly once. However:

- There is no Hamiltonian cycle because there is no edge `da` to close it.
- There is no Eulerian circuit because the two vertices `a,d` have odd degree.

### Two triangles sharing one vertex

Consider a graph consisting of two triangles `a-b-c-a` and `a-d-e-a`, sharing only vertex `a`:

```mermaid
graph LR
    B((b)) --- A((a))
    A --- C((c))
    C --- B
    A --- D((d))
    D --- E((e))
    E --- A
```

The graph has an Eulerian circuit:

\[
a\to b\to c\to a\to d\to e\to a.
\]

Each edge is used exactly once and every vertex has even degree. Yet the graph has no Hamiltonian cycle. Vertex `a` is a cut vertex: removing `a` splits the graph into two components. A simple cycle cannot pass through `a` twice to connect both triangles while still visiting every vertex exactly once.

This example proves a graph can be Eulerian without being Hamiltonian.

## 7. Necessary conditions for a Hamiltonian cycle

The following conditions are **necessary**, meaning a Hamiltonian graph must satisfy them. However, satisfying one or more of these conditions does not guarantee a Hamiltonian cycle.

### 7.1. The graph must be connected

If a graph has a cycle visiting every vertex, all vertices lie on the same cycle and thus the graph must be connected.

### 7.2. Every vertex must have degree at least 2

In a Hamiltonian cycle, each vertex must have two edges of the cycle entering and leaving it. Therefore:

\[
\boxed{deg(v)\ge2\quad\text{for all }v\in V.}
\]

If there is a vertex of degree 0 or 1, the graph cannot have a Hamiltonian cycle.

### 7.3. No cut vertices

A **cut vertex** is a vertex such that removing it along with its incident edges increases the number of connected components of the graph.

A graph with a Hamiltonian cycle has no cut vertices. Intuition: a cycle visiting every vertex still provides an alternative detour; removing one vertex from the cycle leaves a path connecting all remaining vertices. Therefore the remaining graph stays connected.

This condition can also be stated as: a Hamiltonian graph is 2-connected (for graphs with at least 3 vertices).

### 7.4. A bipartite graph must have equal parts

In a bipartite graph `G=(U∪W,E)`, every edge connects a vertex in `U` with a vertex in `W`. When walking along a cycle, one must alternate between the two parts.

A Hamiltonian cycle contains all vertices, so the numbers of vertices in the two parts must be equal:

\[
\boxed{|U|=|W|.}
\]

Thus, a bipartite graph with different numbers of vertices in the two parts cannot have a Hamiltonian cycle.

Similarly, if a bipartite graph has a Hamiltonian path, then:

\[
\boxed{\bigl||U|-|W|\bigr|\le1.}
\]

Because a path alternates between the two parts, the counts of occurrences in the two parts can only be equal or differ by one vertex.

## 8. Sufficient condition: Dirac's theorem

A well-known sufficient condition guaranteeing a Hamiltonian cycle is **Dirac's theorem**:

> If `G` is a simple graph with `n≥3` vertices and minimum degree satisfying
> 
> \[
> \delta(G)\ge\frac n2,
> \]
> 
> then `G` has a Hamiltonian cycle.

Here `δ(G)=min{deg(v):v∈V}` is the minimum degree of the graph.

### Example

Consider a simple graph with 8 vertices where every vertex has degree at least 4. We have:

\[
\delta(G)\ge4=\frac82.
\]

By Dirac's theorem, the graph has a Hamiltonian cycle.

Dirac's is a **sufficient** condition, not a necessary condition. If `δ(G)<n/2`, we only know the theorem does not apply; we cannot conclude the graph is non-Hamiltonian.

## 9. Sufficient condition: Ore's theorem

Another sufficient criterion is **Ore's theorem**:

> If `G` is a simple graph with `n≥3` vertices and for every pair of distinct non-adjacent vertices `u,v` we have
> 
> \[
> deg(u)+deg(v)\ge n,
> \]
> 
> then `G` has a Hamiltonian cycle.

Ore's theorem is more general than Dirac's in the sense that the degree condition is checked on pairs of non-adjacent vertices, rather than requiring every individual vertex to have degree at least `n/2`.

If `G` satisfies Dirac's condition, then for every pair of non-adjacent vertices `u,v`:

\[
deg(u)+deg(v)\ge\frac n2+\frac n2=n,
\]

so Ore's condition is also satisfied.

As with Dirac's, Ore's condition is sufficient but not necessary. Failing Ore's condition does not imply there is no Hamiltonian cycle.

## 10. Eulerian conditions in undirected graphs

Eulerian properties have a simple necessary-and-sufficient criterion based on vertex degrees.

For a finite undirected graph with at least one edge, ignoring isolated vertices when checking connectivity:

- The graph has an **Eulerian circuit** if and only if all positive-degree vertices lie in the same connected component and every vertex has even degree.
- The graph has an **open Eulerian trail** if and only if all positive-degree vertices lie in the same connected component and there are exactly two odd-degree vertices.

If the graph is connected (ignoring isolated vertices when considering edge traversal), the familiar statement is:

- 0 odd-degree vertices: has an Eulerian circuit.
- 2 odd-degree vertices: has an open Eulerian trail, starting at one odd vertex and ending at the other odd vertex.
- More than 2 odd-degree vertices: no Eulerian trail.

### Why does the number of odd-degree vertices decide?

In a closed Eulerian walk, each entry into a vertex must have a corresponding exit, so edges incident to the vertex are paired up. The degree of every vertex is therefore even.

In an open Eulerian walk, only the two endpoints have an unpaired entry/exit; they have odd degree. Intermediate vertices still have even degree.

The handshaking lemma guarantees the total number of odd-degree vertices is even, yet to have an Eulerian trail, that count must be 0 or 2 and the graph must be connected on vertices with edges.

## 11. Comparison of Hamiltonian and Eulerian conditions

| Question | Hamiltonian | Eulerian |
|---|---|---|
| Is connectivity needed? | Yes, if there is a Hamiltonian cycle | Positive-degree vertices must lie in one connected component |
| Simple degree condition | Cycle requires `deg(v)≥2` for every vertex | Circuit requires all even degrees; open trail requires exactly 2 odd-degree vertices |
| Cut vertices | A Hamiltonian cycle cannot have cut vertices | An Eulerian graph can have cut vertices |
| Bipartite graphs | A Hamiltonian cycle requires equal parts | No analogous bipartite balance condition |
| General criterion | No simple necessary-and-sufficient degree criterion | Necessary-and-sufficient degree and connectivity criterion |
| General algorithm | Decision problem is NP-complete | Hierholzer finds trail/circuit in `O(|V|+|E|)` |

The conditions in the table apply to undirected graphs within the stated scope. For directed graphs, Eulerian and Hamiltonian criteria must be formulated in terms of in-degree, out-degree, and arc direction.

## 12. Finding a Hamiltonian path or cycle by backtracking

A direct approach is to build the vertex sequence step by step. At each step, choose an unvisited vertex adjacent to the current last vertex. If all vertices have been visited, additionally check the edge connecting the last vertex to the first vertex if a cycle is required.

Pseudocode for finding a Hamiltonian cycle:

```text
hamiltonian_cycle(G):
    choose a start vertex s
    path = [s]
    used = {s}

    search(current):
        if length(path) == number_of_vertices(G):
            return edge(current, s)

        for v in neighbors(current):
            if v not in used:
                add v to used and path
                if search(v):
                    return true
                remove v from path and used

        return false

    return search(s)
```

To find a Hamiltonian path, there is no need to check the edge back to `s`; one can try different starting vertices or add a dummy source vertex connected to every vertex to turn the path problem into a cycle problem in an appropriately extended graph.

Backtracking can prune a branch early when no valid extension remains. However, the number of vertex orderings to examine can grow factorially, so this method is not efficient for large graphs in the worst case.

## 13. Subset dynamic programming for Hamiltonian cycles

For a graph with `n` vertices, subset dynamic programming (the Held–Karp algorithm) can be used. Fix a starting vertex `s` to avoid re-examining the same cycle via rotations of the starting point.

Define:

\[
DP[S][v]=\text{true}
\]

if there exists a path starting at `s`, visiting exactly the vertex subset `S`, and ending at `v`. We only consider `s∈S`.

Base condition:

\[
DP[\{s\}][s]=true.
\]

State transition, for `v∈S` and `v≠s`:

\[
DP[S][v]=\bigvee_{u\in S\setminus\{v\}}
\bigl(DP[S\setminus\{v\}][u]\land\{u,v\}\in E\bigr).
\]

There is a Hamiltonian cycle if and only if there exists `v≠s` such that:

\[
DP[V][v]=true\quad\text{and}\quad\{v,s\}\in E.
\]

There are `O(2ⁿ)` subsets and at most `n` ending vertices; each state examines at most `n` previous vertices. The typical complexity is:

\[
O(n^2 2^n)\text{ time},\qquad
O(n2^n)\text{ memory}.
\]

This method still grows exponentially but is usually better than enumerating all permutations when `n` is moderate.

## 14. Finding an Eulerian trail using Hierholzer's algorithm

For an undirected graph satisfying Eulerian conditions, **Hierholzer's** algorithm finds an Eulerian circuit in linear time in the size of the graph.

Idea:

1. Start from a vertex with edges (or an odd-degree vertex if finding an open Eulerian trail).
2. Follow an unused edge and mark that edge as used.
3. Continue until returning to the starting point or no unused edge remains at the current vertex.
4. If unused edges remain attached to a vertex on the walk, create a new cycle from that vertex and splice it into the old walk.
5. Repeat until all edges are used.

Concise pseudocode:

```text
hierholzer(G, start):
    stack = [start]
    circuit = []

    while stack is not empty:
        v = top(stack)
        if v has an unused incident edge (v, u):
            mark edge (v, u) as used
            push u onto stack
        else:
            append pop(stack) to circuit

    reverse(circuit)
    return circuit
```

Each edge is marked and processed a constant number of times, and each vertex is pushed onto and popped from the stack a number of times proportional to the edges traversed. With an adjacency list representation and a suitable edge-marking structure, the time is:

\[
O(|V|+|E|).
\]

Unlike Hamiltonian, Eulerian trails can be found efficiently after checking degree and connectivity conditions.

## 15. Computational hardness: why is Hamiltonian harder than Eulerian?

The decision problem **whether a Hamiltonian cycle exists** is NP-complete for general graphs. This means:

- If given a candidate cycle, one can verify in polynomial time that it visits each vertex exactly once and every consecutive edge exists.
- No polynomial-time algorithm is known to solve all instances of the problem on general graphs; if such an algorithm were found, we would have `P=NP`.

The problem of finding a Hamiltonian path is also hard in the general case. Practical methods typically use backtracking with pruning, subset dynamic programming, heuristics, or exploit special graph structures.

In contrast, the Eulerian problem has simple structural criteria and Hierholzer's algorithm in `O(|V|+|E|)` time. This is an important difference when designing systems that need to visit vertices versus traverse every link.

## 16. Modeling applications

### 16.1. Route visiting locations

If each location is a vertex and there is an edge when two locations can be traveled directly between each other, a route visiting all locations exactly once is a Hamiltonian path problem. If one must return to the starting place, a Hamiltonian cycle is needed.

If every road needs to be inspected or traversed exactly once, the problem is closer to an Eulerian trail. In practice, weights, road directions, time, and vehicle constraints can make the model more complex than the two basic concepts.

### 16.2. Testing links

Suppose a system has devices as vertices and links to test as edges. If the goal is to test each link exactly once, the Eulerian model is appropriate. If the goal is to visit each device exactly once, the Hamiltonian model is appropriate.

### 16.3. Task execution order

If each task is a vertex and an edge indicates two tasks can be performed consecutively, an order executing each task exactly once is a Hamiltonian path. If there are directed dependency constraints, a directed graph must be used and adjacency checked according to direction; undirected graph results cannot be applied verbatim.

## 17. Common mistakes

| Mistake | Why wrong or insufficient? | How to fix |
|---|---|---|
| Confusing Hamiltonian with Eulerian | One concept requires visiting vertices, the other requires using edges | Clearly identify the objects to traverse |
| Assuming a Hamiltonian path must return to start | Only a Hamiltonian cycle has the closed condition | Check whether the problem asks for a path or a cycle |
| Assuming Eulerian cannot repeat vertices | Eulerian only forbids reusing edges; vertices can repeat | Track used edges rather than only tracking vertices |
| Assuming `deg(v)≥2` suffices for a Hamiltonian cycle | This is only a necessary condition | Use it to rule out impossible cases, not to conclude a cycle exists |
| Applying Dirac or Ore in reverse | These theorems are sufficient conditions, not necessary | If conditions do not hold, use another method |
| Using odd-degree vertex count to decide Hamiltonicity | Degree parity is an Eulerian criterion | Apply odd-degree parity criterion only to Eulerian |
| Choosing the wrong target object in the model | Might solve edge traversal when the problem asks to visit vertices | Define the meaning of vertices and edges before choosing an algorithm |
| Using an Eulerian algorithm to find a Hamiltonian cycle | The two problems have different constraints | Choose the algorithm based on vertex vs. edge goal |

## 18. Procedure for identifying and solving the problem

When encountering a network traversal problem, proceed as follows:

1. **Build the graph:** identify what vertices represent and what edges represent.
2. **Determine the goal:** visit all vertices or use all edges?
3. **Determine walk type:** open path/trail or closed cycle/circuit?
4. **If Hamiltonian:** check connectivity, minimum degree, cut vertices, and bipartite structure; see if Dirac or Ore applies.
5. **If Eulerian:** check connectivity on positive-degree vertices and count odd-degree vertices.
6. **Choose an algorithm:** Hierholzer for Eulerian; backtracking or subset dynamic programming for Hamiltonian when size permits.
7. **Verify the result:** Hamiltonian must visit every vertex exactly once; Eulerian must use every edge exactly once.
8. **State limitations:** specify assumptions on simple graphs, edge directions, weights, or additional constraints.

Before concluding, ask yourself:

- Does the problem ask to traverse all vertices or all edges?
- Is returning to the starting point required?
- If checking Hamiltonian, do the necessary conditions rule out the graph?
- If using Dirac or Ore, was the condition checked in the right direction?
- If checking Eulerian, is the graph connected on vertices with edges and does it have the right number of odd-degree vertices?
- Does the final walk satisfy all constraints of the problem?

## 19. Key takeaways

- A Hamiltonian path visits every vertex exactly once; a Hamiltonian cycle visits every vertex and returns to the start vertex.
- An Eulerian trail uses every edge exactly once; an Eulerian circuit uses every edge exactly once and is closed. Vertices may repeat in an Eulerian walk.
- If a Hamiltonian cycle exists, the graph is connected, every vertex has degree at least 2, and there are no cut vertices.
- In a bipartite graph, a Hamiltonian cycle requires both parts to have the same number of vertices; a Hamiltonian path requires the part sizes to differ by at most 1.
- Dirac's and Ore's theorems are sufficient conditions for a Hamiltonian cycle, not necessary conditions.
- An undirected graph has an Eulerian circuit when all positive-degree vertices are connected and all degrees are even; it has an open Eulerian trail when there are exactly two odd-degree vertices.
- Finding a Hamiltonian cycle is NP-complete on general graphs; finding an Eulerian trail has a linear-time algorithm.
- Choose the Hamiltonian model when needing to visit vertices; choose the Eulerian model when needing to traverse edges.
