# Complete graphs, regular graphs, and standard graph families

In the **Graph Theory** chapter, this lesson introduces common graph classes: complete graphs, regular graphs, paths, cycles, complete bipartite graphs, stars, wheels, and hypercubes. We will describe each family by its vertex count, edge count, and vertex degrees, while using the handshaking theorem to check the existence of regular graphs. These structures serve as foundational models for computer networks, connections between components, dependency relationships, and state spaces in computer science.

This lesson belongs to the `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS` module. The module builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; at the same time, it develops skills in reasoning about correctness, analyzing algorithm growth, and modeling problems using mathematical notation and structures. Graph theory turns objects and links into a finite mathematical model, helping analyze the structure, connectivity, paths, and cost of networks.

After this lesson, learners can:

- Define simple undirected graphs, vertex degree, and subgraphs.
- Describe the complete graph `Kₙ` and compute its edge count `n(n−1)/2`.
- Define `r`-regular graphs and apply the handshaking theorem.
- State the necessary and sufficient condition for the existence of a simple `r`-regular graph on `n` vertices.
- Compute degrees and edge counts of basic graph families.
- Recognize relationships among complete graphs, regular graphs, bipartite graphs, and complement graphs.
- Use an adjacency matrix or adjacency list to represent a graph.
- Choose an appropriate graph family to model a network or relationship in computer science.

## 1. Basic graphs and notation

A **simple undirected graph** is a pair:

\[
G=(V,E),
\]

where:

- `V` is a finite set of **vertices**.
- `E` is a set of **edges**, where each edge is an unordered pair of two distinct vertices.

Because edges have no direction, the edge connecting `u` with `v` is also the edge connecting `v` with `u`; we denote it `{u,v}` or write briefly `uv`. A simple graph has no self-loops (edges connecting a vertex to itself) and no multiple duplicate edges between the same pair of vertices.

The number of vertices and the number of edges are denoted respectively:

\[
n=|V|,\qquad m=|E|.
\]

Two vertices `u,v` are called **adjacent** if `{u,v}∈E`. An edge has two endpoints, which are the two vertices it connects.

In this lesson, formulas apply by default to finite simple undirected graphs. Directed graphs, multigraphs, or graphs with self-loops require defining degrees and counting edges according to specific conventions.

## 2. Degree of a vertex

The **degree** of a vertex `v`, denoted `deg(v)` or `d(v)`, is the number of edges incident to `v`. In a simple undirected graph, it is also the number of vertices adjacent to `v`.

For a simple graph with `n` vertices:

\[
0\le deg(v)\le n-1.
\]

- A vertex of degree 0 is an isolated vertex.
- A vertex of degree 1 is a pendant vertex.
- A vertex of degree `n−1` is adjacent to every other vertex.

For example, in the graph with vertex set `{a,b,c,d}` and edge set `{ab,ac,bc,cd}`, we have:

\[
deg(a)=2,\quad deg(b)=2,\quad
deg(c)=3,\quad deg(d)=1.
\]

Vertex `c` has the largest degree in the graph; `d` is a pendant vertex.

## 3. Handshaking theorem

The sum of degrees of all vertices in a simple undirected graph equals twice the number of edges:

\[
\boxed{\sum_{v\in V}deg(v)=2|E|=2m.}
\]

This is the **handshaking lemma**. Each edge has exactly two endpoints and thus contributes 1 to the degree of each endpoint, contributing a total of 2 to the sum of degrees.

An important corollary is that the number of vertices with odd degree is always an even number. Indeed, the sum of degrees equals the even number `2m`; the sum of a collection of integers can only be even if the number of odd terms in it is even.

### Example checking a degree sequence

A simple graph with 5 vertices is said to have degree sequence `3,3,2,2,1`. The sum of degrees is:

\[
3+3+2+2+1=11.
\]

Because the sum of degrees must be even, no simple undirected graph with this degree sequence exists.

The handshaking theorem is a necessary check, yet for an arbitrary degree sequence, the even-sum condition is not enough to conclude the sequence is the degree sequence of a simple graph. Other constraints still need to be checked, for example via the Havel–Hakimi algorithm.

## 4. Complete graphs

A simple undirected graph is called a **complete graph** if every pair of distinct vertices is connected by an edge. The complete graph with `n` vertices is denoted `Kₙ`.

Every vertex of `Kₙ` is adjacent to all `n−1` remaining vertices, so:

\[
\boxed{deg(v)=n-1\quad\text{for all }v\in V.}
\]

To count edges, we choose two distinct vertices out of `n` vertices. Each pair forms exactly one edge, therefore:

\[
\boxed{|E(K_n)|=\binom n2=\frac{n(n-1)}2.}
\]

### Examples

- `K₁` has 1 vertex, 0 edges.
- `K₂` has 2 vertices, 1 edge.
- `K₃` is a triangle, with 3 vertices and 3 edges.
- `K₄` has 4 vertices and 6 edges.
- `K₅` has 5 vertices and 10 edges.

```mermaid
graph LR
    A((1)) --- B((2))
    B --- C((3))
    C --- A
```

The diagram illustrates `K₃`: all three pairs of vertices have an edge. For `K₄`, there must be all six edges connecting every pair among four vertices.

The graph `Kₙ` is `(n−1)`-regular. It contains the largest possible number of edges of a simple graph on the same set of `n` vertices.

### Applications

Complete graphs model a group of objects where every pair has a direct relationship, such as a hypothetical network in which every machine has a direct connection to every other machine. In practice, full-mesh networks typically cost many connections: the number of edges grows quadratically with the number of vertices, approximately `n²/2`.

## 5. Regular graphs

A graph is called an **`r`-regular graph** if every vertex has the same degree `r`:

\[
\boxed{deg(v)=r\quad\text{for all }v\in V.}
\]

Examples:

- An edgeless graph on `n` vertices is 0-regular.
- A cycle `Cₙ` with `n≥3` is 2-regular.
- The complete graph `Kₙ` is `(n−1)`-regular.
- The cube graph `Q₃` is 3-regular.

Regular graphs can have very different structures. Having the same number of vertices and the same degree does not mean two graphs must be isomorphic.

### Number of edges of a regular graph

If `G` is an `r`-regular graph with `n` vertices and `m` edges, the handshaking theorem gives:

\[
nr=2m.
\]

Therefore:

\[
\boxed{m=\frac{nr}{2}.}
\]

Corollary: the product `nr` must be an even number. If `n` and `r` are both odd, then no simple undirected `r`-regular graph on `n` vertices can exist.

### Example

A 3-regular graph with 8 vertices must have edge count:

\[
m=\frac{8\cdot3}{2}=12.
\]

If someone describes a 3-regular graph with 7 vertices, the sum of degrees would be `7·3=21`, which is odd. That description cannot be true for a simple undirected graph.

## 6. Existence condition for regular graphs

For `n≥1` and `0≤r≤n−1`, there exists a simple undirected `r`-regular graph on `n` vertices **if and only if**:

\[
\boxed{nr\text{ is even}.}
\]

The necessary condition comes from the handshaking theorem. This condition is also sufficient; a graph can be constructed in two cases:

- If `r` is even, number vertices modulo `n` and connect each vertex `i` to `i±1,i±2,...,i±r/2` (taken modulo `n`). Each vertex has exactly `r` neighbors.
- If `r` is odd, the condition `nr` even forces `n` to be even. Connect each vertex `i` to `i±1,...,i±(r−1)/2`, and also connect it to the opposite vertex `i+n/2` (modulo `n`). Each vertex has `r−1` neighbors from the nearby pairs plus one opposite neighbor.

Both constructions yield a simple graph because `r≤n−1` ensures the chosen neighbors are distinct vertices and there are no self-loops.

### Examples of the existence condition

| Number of vertices `n` | Degree `r` | `nr` | Conclusion |
|---:|---:|---:|---|
| 6 | 3 | 18 | Can exist |
| 5 | 3 | 15 | Cannot exist |
| 7 | 2 | 14 | Can exist |
| 4 | 4 | 16 | Cannot exist because `r>n−1` |
| 4 | 3 | 12 | Can exist (`K₄`) |

The condition `nr` even must be accompanied by the bound `0≤r≤n−1`. For instance, `n=4,r=4` gives an even product yet degree 4 exceeds the maximum degree 3 of a simple graph with 4 vertices.

## 7. Complement graphs

Given a simple graph `G=(V,E)`. The **complement** of `G`, denoted `\overline G`, has the same vertex set and contains precisely the edges not present in `G`:

\[
E(\overline G)=\binom{V}{2}\setminus E(G).
\]

where `\binom{V}{2}` is the set of all two-element subsets of `V`.

For each vertex `v`:

\[
deg_{\overline G}(v)=n-1-deg_G(v).
\]

Therefore, if `G` is `r`-regular then its complement is `(n−1−r)`-regular.

The edge counts of the two graphs sum to the edge count of `Kₙ`:

\[
|E(G)|+|E(\overline G)|=\binom n2.
\]

For example, the complement of `C₅` is also a 5-vertex cycle (edges connect pairs of vertices two steps apart on the original cycle). Since `C₅` is 2-regular and `n−1−r=5−1−2=2`, the result matches the formula.

## 8. Path graphs `Pₙ`

A **path graph** `Pₙ` has `n` vertices arranged in a sequence with edges only between consecutive vertices:

\[
v_1-v_2-v_3-\cdots-v_n.
\]

For `n≥1`:

\[
|V(P_n)|=n,\qquad |E(P_n)|=n-1.
\]

If `n≥2`, the two endpoints have degree 1, while internal vertices have degree 2. Thus `Pₙ` is not regular when `n≥3`; `P₂` is 1-regular and `P₁` is 0-regular.

Paths model a linear chain: steps in a workflow, nodes on a cable line, or sequential dependency chains.

## 9. Cycle graphs `Cₙ`

A **cycle graph** `Cₙ`, with `n≥3`, has `n` vertices connected in a closed ring:

\[
v_1-v_2-\cdots-v_n-v_1.
\]

Every vertex has exactly two neighbors, therefore:

\[
\boxed{|V(C_n)|=n,\quad |E(C_n)|=n,\quad deg(v)=2.}
\]

Thus `Cₙ` is a 2-regular graph.

Cycles model a connection ring, such as machines connected in a ring, state cycles, or routes returning to the starting point. If `n` is even, `Cₙ` is bipartite; if `n` is odd, vertices cannot be partitioned into two parts so that every edge connects two different parts.

## 10. Bipartite graphs and complete bipartite graphs

A graph `G=(V,E)` is a **bipartite graph** if its vertex set can be partitioned into two disjoint sets `U` and `W` such that every edge has one endpoint in `U` and the other in `W`:

\[
V=U\cup W,\quad U\cap W=\varnothing,
\]

\[
E\subseteq\{\{u,w\}:u\in U,w\in W\}.
\]

No edge connects two vertices in the same part. The complete bipartite graph `K_{m,n}` has `m` vertices in the first part, `n` vertices in the second part, and every pair of vertices from different parts is connected.

Number of vertices and edges:

\[
|V(K_{m,n})|=m+n,
\qquad |E(K_{m,n})|=mn.
\]

Each vertex in the part with `m` vertices is adjacent to all `n` vertices in the other part, so its degree equals `n`. Similarly, each vertex in the `n` part has degree `m`.

Therefore `K_{m,n}` is regular if and only if `m=n` (with both parts non-empty). Then it is `m`-regular.

### Example: `K₃,₃`

Graph `K₃,₃` has 6 vertices, 9 edges, and every vertex has degree 3. This is a 3-regular and bipartite graph.

Complete bipartite graphs model matching problems, such as people with jobs, servers with services, or students with courses. An edge represents an allowed pairing.

## 11. Star graphs

A **star graph** with `n` leaves, denoted `K_{1,n}`, is a complete bipartite graph with one center vertex and `n` leaf vertices. Every leaf connects only to the center, with no edges between leaves.

Number of vertices and edges:

\[
|V|=n+1,\qquad |E|=n.
\]

The center vertex has degree `n`; each leaf has degree 1. Hence stars are not regular when `n>1`. The case `n=1` is `K₂`, a 1-regular graph.

Stars describe a structure with one central node connected to many peripheral nodes, such as a star network in communication systems or a one-level hierarchy.

## 12. Wheel graphs

In this lesson, by convention `Wₙ` is the graph with `n` vertices consisting of:

- One center vertex.
- An outer rim cycle `C_{n−1}` consisting of `n−1` rim vertices, with `n≥4`.
- Spokes connecting the center vertex to all vertices on the rim.

Therefore:

\[
|V(W_n)|=n,
\qquad |E(W_n)|=(n-1)+(n-1)=2(n-1).
\]

The center vertex has degree `n−1`, while each rim vertex has degree 3. Thus `W₄=K₄` is 3-regular; for `n>4`, wheels are not regular.

Wheel graphs model a central node having direct links to nodes on a peripheral ring, while peripheral nodes are also connected in a cycle.

## 13. Hypercube graphs `Q_d`

The **hypercube graph** `Q_d`, with `d≥1`, has vertices equal to all bit strings of length `d`:

\[
V(Q_d)=\{0,1\}^d.
\]

Two bit strings are adjacent if they differ in exactly one position (Hamming distance 1).

Each string can flip one of the `d` bits to reach an adjacent vertex, so every vertex has degree `d`. The number of vertices is `2ᵈ`; by the handshaking theorem, the number of edges is:

\[
\boxed{|V(Q_d)|=2^d,\quad
|E(Q_d)|=d2^{d-1},\quad
deg(v)=d.}
\]

Examples:

- `Q₁` is a single edge with 2 vertices.
- `Q₂` is the square `C₄`.
- `Q₃` is the cube graph with 8 vertices, 12 edges, and degree 3 at every vertex.

Graph `Q_d` is `d`-regular and bipartite: partition the strings by the parity of the number of 1 bits. Each edge flips exactly one bit and thus always moves from the even part to the odd part.

Hypercubes model bit states and single-bit transitions, for example the state space of a system with `d` binary switches.

## 14. Comparison table of basic graph families

In the table, `n` is the number of vertices of the path, cycle, complete graph, or wheel under the stated convention; `m,n` are the sizes of the two parts of `K_{m,n}`; `d` is the dimension of the hypercube.

| Graph family | Vertices | Edges | Vertex degree | Regular? |
|---|---:|---:|---|---|
| `Kₙ` | `n` | `n(n−1)/2` | `n−1` | Yes, `(n−1)`-regular |
| `Pₙ` | `n` | `n−1` | Endpoints 1, internal 2 | Only for `n≤2` |
| `Cₙ` | `n` | `n` | 2 | Yes, 2-regular |
| `K_{m,n}` | `m+n` | `mn` | `n` on `m` side, `m` on `n` side | When `m=n` |
| `K_{1,n}` | `n+1` | `n` | Center `n`, leaves 1 | Only when `n=1` |
| `Wₙ` | `n` | `2(n−1)` | Center `n−1`, rim 3 | Only `W₄` under this convention |
| `Q_d` | `2ᵈ` | `d2^{d−1}` | `d` | Yes, `d`-regular |

Formulas in the table assume simple undirected graphs and the index conditions stated in each section.

## 15. Adjacency matrices and adjacency lists

Graphs can be represented by many data structures. Two common methods are **adjacency matrices** and **adjacency lists**.

### Adjacency matrix

For a graph with vertex ordering `v₁,...,vₙ`, the adjacency matrix `A` is an `n×n` matrix:

\[
A_{ij}=\begin{cases}
1,&\text{if }v_i\text{ is adjacent to }v_j,\\
0,&\text{otherwise.}
\end{cases}
\]

For a simple undirected graph, `A` is symmetric and its main diagonal is 0. The sum of entries in row `i` equals the degree of `vᵢ`.

For the complete graph `Kₙ`, the adjacency matrix is:

\[
A=J-I,
\]

where `J` is the all-ones matrix and `I` is the identity matrix.

### Adjacency list

For each vertex `v`, store the set of vertices adjacent to it. In a simple undirected graph, each edge appears in the lists of both endpoints.

Example of a graph with edges `{ab,ac,bc,cd}`:

```text
a: b, c
b: a, c
c: a, b, d
d: c
```

An adjacency matrix uses `O(n²)` memory, convenient for quickly checking whether a pair of vertices is adjacent. An adjacency list uses `O(n+m)` memory, usually better suited for sparse graphs.

## 16. Counting edges and checking regularity in code

With an adjacency list of a simple undirected graph, the degree of each vertex is the length of its corresponding list. We can check regularity and count edges in a single pass:

```text
is_regular(adjacency):
    if adjacency has no vertices:
        return true, 0

    degrees = []
    for vertex in adjacency:
        degrees.append(length(adjacency[vertex]))

    r = degrees[0]
    for degree in degrees:
        if degree != r:
            return false, null

    edge_count = sum(degrees) / 2
    return true, (r, edge_count)
```

The pseudocode assumes the adjacency list is stored symmetrically, with no duplicate neighbors and no self-loops. For inputs not guaranteeing those conditions, validity checks are needed before applying the handshaking theorem.

If the graph has `n` vertices and `m` edges, traversing the entire adjacency list takes `O(n+m)` time. Checking whether all degrees are equal can therefore be performed in linear time in the size of the graph representation.

## 17. Graph isomorphism and graph families

Two graphs `G₁=(V₁,E₁)` and `G₂=(V₂,E₂)` are called **isomorphic** if there exists a bijection:

\[
f:V_1\to V_2
\]

such that two vertices `u,v` are adjacent in `G₁` if and only if `f(u),f(v)` are adjacent in `G₂`.

Isomorphism only changes vertex names, without changing the adjacency structure. Therefore two drawings differing in position or labeling can still represent the same graph.

Vertex count, edge count, and degree sequence are invariants under isomorphism: if two graphs are isomorphic, they have the same values for these quantities. However, having the same vertex count, edge count, and degree sequence is not enough to conclude two graphs are isomorphic.

For example, `C₆` and the disjoint union of two triangles `K₃∪K₃` both have 6 vertices, 6 edges, and every vertex of degree 2, yet they are not isomorphic: `C₆` is connected, whereas `K₃∪K₃` has two connected components.

## 18. Applications of graph families in computer science

Basic graph families are models with clear structures that aid algorithm analysis and system design.

| Structure | Suitable model | Analytical significance |
|---|---|---|
| `Kₙ` | All-pairs connected network | Edge count grows as `Θ(n²)` |
| `Pₙ` | Sequence of steps or linear pipeline | Has `n−1` links |
| `Cₙ` | Ring network or cycle | Every vertex has degree 2 |
| `K_{m,n}` | Matching between two groups | Has `mn` possible connection pairs |
| `K_{1,n}` | Star network | Central node has high degree |
| `Wₙ` | Center connected to outer ring | Has ring routes and radial edges |
| `Q_d` | States of `d` bits | Has `2ᵈ` states, each with `d` single-bit neighbors |

For example, if a system has `d` binary switches and each operation flips only one switch, the natural state space is `Q_d`. If every pair of machines must be directly connected, the model is `Kₙ`, though connection cost grows rapidly with the number of machines.

Choosing the right graph family lets us deduce edge counts, degrees, connectivity, and state-space size without enumerating every edge.

## 19. Common mistakes

| Mistake | Why is it wrong or insufficient? | How to fix |
|---|---|---|
| Counting edges of `Kₙ` as `n(n−1)` | Each edge is counted twice when choosing ordered endpoints | Use `C(n,2)=n(n−1)/2` |
| Thinking the sum of degrees equals the edge count | Each edge contributes 2 to the sum of degrees | Use `Σdeg(v)=2m` |
| Concluding `nr` even is sufficient while forgetting `r≤n−1` | A vertex's degree cannot exceed the remaining vertices | Check `0≤r≤n−1` and `nr` even |
| Thinking every complete bipartite graph is regular | The two parts have degrees `n` and `m` respectively | Only `K_{m,m}` is regular when both parts are non-empty |
| Confusing star graphs with complete graphs | Leaves are not adjacent to each other in a star | Remember a star is `K_{1,n}` |
| Not stating the wheel notation convention | Some sources use `Wₙ` for the number of rim vertices instead of total vertices | State the convention clearly before using formulas |
| Inferring isomorphism from degree sequence alone | Degree sequence is a necessary invariant, not sufficient | Also check connectivity and adjacency structure |
| Using an asymmetric adjacency list for an undirected graph | Can distort degrees and edge counts | Ensure each edge is recorded at both endpoints |

## 20. Procedure for analyzing a graph

When given a graph or a modeling problem, do the following:

1. **Identify the graph type:** simple or multi, directed or undirected, with or without self-loops.
2. **Identify vertex and edge sets:** state `V`, `E`, `n=|V|`, and `m=|E|` clearly.
3. **Compute degrees:** write the degree sequence or degree list of each vertex.
4. **Check the handshaking theorem:** confirm the sum of degrees equals `2m`.
5. **Recognize the graph family:** compare the structure against `Kₙ`, `Pₙ`, `Cₙ`, `K_{m,n}`, star, wheel, or `Q_d`.
6. **Check regularity:** determine whether there is a common value `r` for all degrees.
7. **Use appropriate formulas:** compute edge counts, vertex counts, degrees, and related quantities.
8. **Choose representation:** use an adjacency matrix for small/dense graphs or an adjacency list for sparse graphs.
9. **Interpret the model:** explain which components and relationships of the problem are represented by vertices and edges.

Before concluding, ask yourself:

- Is the graph a simple undirected graph as assumed by the formula?
- Has each edge been counted exactly once?
- Does the sum of degrees equal twice the number of edges?
- Do expected degrees lie within the range `0` to `n−1`?
- If the graph is regular, is the product `nr` even?
- Does the graph family notation use the right vertex-count convention?
- Is the information being considered sufficient for isomorphism or only necessary invariants?

## 21. Key takeaways

- A simple undirected graph is `G=(V,E)` where edges are unordered pairs of distinct vertices.
- Handshaking theorem: `Σ_{v∈V}deg(v)=2|E|`; the number of odd-degree vertices is always even.
- Complete graph `Kₙ` has `n(n−1)/2` edges and is `(n−1)`-regular.
- An `r`-regular graph with `n` vertices has `nr/2` edges; it exists if and only if `0≤r≤n−1` and `nr` is even.
- The complement of an `r`-regular graph on `n` vertices is `(n−1−r)`-regular.
- `Pₙ` has `n−1` edges; `Cₙ` has `n` edges and is 2-regular.
- `K_{m,n}` has `mn` edges; it is regular when `m=n`.
- A star is `K_{1,n}`; a wheel consists of a cycle and a center vertex; `Q_d` has `2ᵈ` vertices and degree `d`.
- An adjacency matrix has `O(n²)` entries; an adjacency list has size `O(n+m)`.
- Graph families are mathematical models for networks, matchings, dependency chains, and bit state spaces.
