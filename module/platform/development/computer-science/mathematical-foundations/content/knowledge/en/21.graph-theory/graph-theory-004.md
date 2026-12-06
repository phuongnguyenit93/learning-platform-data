# Vertex degree, in-degree, out-degree, and the handshaking lemma

In a network, how many other nodes is each node connected to? In a social network graph, how many direct relationships does a person have? In a directed graph describing a workflow, how many incoming tasks and how many outgoing tasks does a task have? These questions are described by **vertex degree**.

Vertex degree is not just a number describing connectivity. When summing the degrees of all vertices in an undirected graph, each edge is counted exactly twice, once at each endpoint. The result is the **handshaking lemma**: the sum of degrees equals twice the number of edges. From a short equation, we deduce that the number of odd-degree vertices is always even and can verify the validity of a graph description.

This lesson belongs to the **Graph Theory** chapter of the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module. The content focuses on degrees in undirected graphs, in-degrees and out-degrees in directed graphs, how to handle self-loops and parallel edges, proving the handshaking lemma, along with corollaries and applications in network analysis, dependency flows, and algorithms.

After this lesson, you can:

- Determine the degree of a vertex in an undirected graph.
- Compute in-degree and out-degree in a directed graph.
- Explain how self-loops and parallel edges are counted.
- State and prove the handshaking lemma by counting edge endpoints.
- Prove that the number of odd-degree vertices of a finite graph is always even.
- Use the sum of degrees to check edge counts, average degree, and simple graph bounds.
- Distinguish degree-sum formulas in undirected and directed graphs.

## 1. Graphs and vertex degree

A finite undirected graph is denoted:

\[
G=(V,E),
\]

where V is the vertex set and E is the edge set. Each edge connects two endpoints; in a simple graph, the two endpoints are two distinct vertices and there are no duplicate edges.

The **degree** of a vertex v, denoted `deg(v)` or `d(v)`, is the number of edge endpoints attached to v. In a simple graph, this is also the number of vertices adjacent to v.

For example, if v is connected to three vertices u, w, and z, then:

\[
\deg(v)=3.
\]

Two vertices are called adjacent if there is an edge connecting them. An edge is said to be incident to each of its endpoints.

### Isolated vertices and leaf vertices

- An **isolated vertex** is a vertex of degree 0, adjacent to no vertex.
- A **leaf vertex** (or pendant vertex) is a vertex of degree 1, adjacent to only one other vertex.

These concepts commonly appear in trees, connection networks, and graph structural analysis.

## 2. Computing degree in undirected graphs

To compute the degree of a vertex in a simple graph, we count the edges having an endpoint at that vertex. For example, consider:

\[
V=\{A,B,C,D,E\},
\]

\[
E=\{AB,AC,AD,BC,CE\}.
\]

The edges tell us:

- A is adjacent to B, C, D so `deg(A)=3`.
- B is adjacent to A, C so `deg(B)=2`.
- C is adjacent to A, B, E so `deg(C)=3`.
- D is only adjacent to A so `deg(D)=1`.
- E is only adjacent to C so `deg(E)=1`.

| Vertex | Adjacent vertices | Degree |
|---|---|---:|
| A | B, C, D | 3 |
| B | A, C | 2 |
| C | A, B, E | 3 |
| D | A | 1 |
| E | C | 1 |

The graph has 5 edges. The sum of the vertex degrees is:

\[
3+2+3+1+1=10=2\cdot5.
\]

This equality is an example of the handshaking lemma that will be proved in a later section.

### Self-loops and parallel edges

In general graphs, **self-loops** (edges connecting a vertex to itself) and multiple parallel edges connecting the same pair of vertices may be allowed.

Important conventions:

- Each ordinary edge contributes 1 to the degree of each endpoint.
- Each self-loop at v contributes 2 to `deg(v)`, because both endpoints of the edge lie at v.
- Each parallel edge is counted individually; if there are three edges connecting u and v, they contribute 3 to the degree of u and 3 to the degree of v.

For example, if v has two ordinary edges connecting to u and w, together with one self-loop at v, then:

\[
\deg(v)=1+1+2=4.
\]

The rule of counting a self-loop twice is necessary for the handshaking lemma to still hold for undirected multigraphs.

## 3. In-degree and out-degree in directed graphs

A directed graph consists of vertices and arcs. Each arc has a direction from a source vertex to a target vertex. An arc from u to v is written `u→v`.

For a vertex v:

- **Out-degree** `deg⁺(v)` is the number of arcs leaving v.
- **In-degree** `deg⁻(v)` is the number of arcs entering v.

If there are two arcs `v→u` and `v→w`, they contribute 2 to the out-degree of v. If there are arcs `u→v`, `w→v`, they contribute 2 to the in-degree of v.

### Example

Consider a directed graph with the arc set:

\[
A\to B,\quad A\to C,\quad C\to A,\quad
C\to B,\quad B\to C.
\]

We count:

| Vertex | Incoming arcs | In-degree | Outgoing arcs | Out-degree |
|---|---|---:|---|---:|
| A | C→A | 1 | A→B, A→C | 2 |
| B | A→B, C→B | 2 | B→C | 1 |
| C | A→C, B→C | 2 | C→A, C→B | 2 |

The sum of in-degrees is:

\[
1+2+2=5.
\]

The sum of out-degrees is also:

\[
2+1+2=5.
\]

This is the number of arcs in the graph. Each arc has exactly one source vertex and one target vertex, so it contributes once to the sum of out-degrees and once to the sum of in-degrees.

### Self-loops in directed graphs

A directed self-loop at v is the arc `v→v`. It contributes:

\[
1\text{ to }\deg^-(v),\qquad
1\text{ to }\deg^+(v).
\]

If the total degree of a directed vertex is defined as:

\[
\deg(v)=\deg^-(v)+\deg^+(v),
\]

then a self-loop contributes 2 to the total degree. One must clearly state whether in-degree, out-degree, or total degree is being used to avoid miscounting.

## 4. The handshaking lemma

The **Handshaking Lemma** states:

For a finite undirected graph `G=(V,E)`:

\[
\boxed{\sum_{v\in V}\deg(v)=2|E|.}
\]

In other words, the sum of the degrees of all vertices equals twice the number of edges.

### Proof by double counting

Consider the set of pairs `(v,e)` such that vertex v is an endpoint of edge e. We call each such pair a **vertex-edge incidence** or an occurrence of an edge endpoint.

Count the pairs by vertex:

- For a vertex v, the number of edges incident to v, counted by endpoints, is `deg(v)`.
- Summing over all vertices, we get `Σᵥ deg(v)`.

Count the same set of pairs by edge:

- Each edge has exactly two endpoints.
- Therefore each edge contributes exactly two endpoint occurrences.
- There are `|E|` edges, so the total is `2|E|`.

Two ways of counting the same set of objects, therefore:

\[
\sum_{v\in V}\deg(v)=2|E|.
\]

If there are self-loops, the two endpoints of a self-loop share the same vertex name yet are still two edge endpoints; thus a self-loop is counted twice in the degree and the proof still holds.

## 5. Corollary: the number of odd-degree vertices is always even

From the handshaking lemma:

\[
\sum_{v\in V}\deg(v)=2|E|.
\]

The right-hand side is an even number, so the sum of degrees of all vertices is even.

Divide the vertices into two groups:

- Vertices with even degree.
- Vertices with odd degree.

The sum of degrees of the even-degree group is even. Because the sum of degrees of the entire graph is even, the sum of degrees of the odd-degree group must also be even.

Every odd integer has remainder 1 when divided by 2. The sum of a number of odd integers is even if and only if the number of odd integers is even. Therefore:

\[
\boxed{\text{The number of odd-degree vertices in an undirected graph is always even.}}
\]

### Quick conclusions

- A finite graph cannot have exactly one odd-degree vertex.
- A graph may have no odd-degree vertices, or have 2, 4, 6, ... odd-degree vertices.
- The number of odd-degree vertices does not have to be 0; it only needs to be even.
- The result holds for finite undirected graphs, including multigraphs if self-loops are counted twice.

The example in section 2 has degrees `3,2,3,1,1`. The four vertices A, C, D, E have odd degrees, which is indeed an even number.

## 6. Sum of degrees and average degree

If an undirected graph has n vertices and m edges, the handshaking lemma gives:

\[
\sum_{v\in V}\deg(v)=2m.
\]

When `n>0`, the **average degree** is:

\[
\boxed{\overline d=\frac1n\sum_{v\in V}\deg(v)=\frac{2m}{n}.}
\]

This identity helps estimate the average connectivity of a network. For example, a graph with 12 vertices and 18 edges has average degree:

\[
\overline d=\frac{2\cdot18}{12}=3.
\]

That does not mean every vertex has degree 3. Some vertices may have high degree and some may have low degree; only the average equals 3.

### Bounds in simple graphs

In an undirected simple graph with n vertices:

\[
0\le\deg(v)\le n-1.
\]

A vertex cannot be adjacent to itself and can be adjacent to at most `n−1` remaining vertices. Summing the degrees:

\[
2m=\sum_{v\in V}\deg(v)\le n(n-1).
\]

Hence:

\[
\boxed{m\le\frac{n(n-1)}2.}
\]

This is the maximum number of edges of a simple graph, achieved when every pair of distinct vertices is connected to each other, i.e., the complete graph `Kₙ`.

## 7. Sum of degrees in directed graphs

Given a finite directed graph with n vertices and m arcs. Each arc has:

- A source vertex, contributing 1 to the out-degree of that vertex.
- A target vertex, contributing 1 to the in-degree of that vertex.

Therefore:

\[
\boxed{\sum_{v\in V}\deg^+(v)=m,}
\]

and:

\[
\boxed{\sum_{v\in V}\deg^-(v)=m.}
\]

Hence:

\[
\boxed{
\sum_{v\in V}\left(\deg^+(v)+\deg^-(v)\right)=2m.
}
\]

If there is a self-loop, that arc still has one source end and one target end both equal to v; therefore it contributes one to out-degree and one to in-degree, and the formulas remain valid.

### Example checking the number of arcs

If a directed graph has out-degrees `2,1,2` respectively, then the number of arcs must be:

\[
m=2+1+2=5.
\]

The sum of in-degrees of the graph must also equal 5. If a description table gives a sum of in-degrees equal to 4, that table is missing at least one count or has arcs recorded inconsistently.

### Differences between undirected and directed graphs

| Quantity | Undirected graph | Directed graph |
|---|---|---|
| Vertex degree | Number of incident edge endpoints | Has in-degree and out-degree |
| Sum of degrees | `2m` | Sum of in-degrees `m`, sum of out-degrees `m` |
| One edge/arc contributes | 1 to each endpoint | 1 to source and 1 to target |
| Self-loop | Contributes 2 to vertex degree | Contributes 1 to in-degree and 1 to out-degree |
| Odd-degree corollary | Number of odd-degree vertices is even | No similar direct conclusion for in-degree or out-degree alone |

## 8. Some corollaries and validity checks

### The sum of degrees must be even

If given a list of degrees of a finite undirected graph, the sum of the numbers in the list must be even. If the sum is odd, the list definitely cannot be the degree sequence of an undirected graph.

For example, the list `3,2,2,1` has sum 8, which does not violate the parity condition. The list `3,2,2,2` has sum 9, so it cannot be the degree sequence of an undirected graph.

The even-sum condition is a necessary condition, not a sufficient condition. A list with an even sum may still fail to form a simple graph because it may violate degree bounds or other structural constraints.

### Maximum degree and number of vertices

In a simple graph with n vertices, every degree must lie in the range from 0 to `n−1`. If a list has a degree greater than `n−1`, that list cannot belong to a simple graph on n vertices.

If a simple graph has at least two vertices, it cannot simultaneously have a vertex of degree 0 and a vertex of degree `n−1`: the vertex of degree `n−1` must be adjacent to every other vertex, including the degree-0 vertex, a contradiction.

### Odd-degree vertices and paths

When traversing an edge of an undirected graph, we arrive at the other endpoint. In a closed path, each entry into a vertex must be paired with an exit; therefore, vertices appearing in a cycle structure have their traversal incidences paired up. This parity idea is the basis for results on Eulerian paths, where the number of odd-degree vertices determines the ability to traverse every edge exactly once.

At an introductory level, two important conditions can be remembered:

- If a connected graph has a closed Eulerian path (Eulerian circuit/cycle), every vertex has even degree.
- If a connected graph has exactly two odd-degree vertices, it has an open Eulerian path starting at one odd vertex and ending at the other odd vertex.

Full conditions for disconnected graphs require examining vertices of positive degree separately; one should not only check the number of odd vertices while ignoring the connectivity of the edge-containing part of the graph.

## 9. Applications in computer science

### Social network analysis

In an undirected social network, vertices represent users and edges represent bidirectional relationships. The degree of a vertex is the number of users having a direct relationship with that person.

- High degree can indicate a node with many links.
- Low degree can indicate a node with few connections.
- Average degree describes the overall connectivity of the network.

High degree does not automatically imply high influence or a central position by all criteria; other measures such as centrality may be needed.

### Task dependency graphs

In a directed graph describing dependencies, an arc `u→v` can represent that task v depends on u. Then:

- The in-degree of v is the number of direct predecessor tasks.
- The out-degree of u is the number of direct successor tasks.

A task with in-degree 0 can be a starting task; a task with out-degree 0 can be an ending task. This is only true according to the chosen dependency model, and does not mean every directed graph is acyclic.

### Network load analysis

In a communication network, degree can describe the number of direct links of a device. In-degree and out-degree in a directed graph can describe the number of receiving and sending channels connected to a node. These quantities support checking network structure, detecting nodes with unusual connectivity, and estimating the number of links.

### Checking graph data

If a program stores an edge list and a degree list separately, the handshaking lemma provides a consistency check:

- For an undirected graph, the sum of degrees must equal twice the number of edges.
- For a directed graph, both the sum of in-degrees and the sum of out-degrees must equal the number of arcs.
- For an undirected graph, the number of odd-degree vertices must be even.

These checks do not prove the entire data structure is correct, but they can detect edge-counting bugs, degree-update bugs, or missing data.

## 10. Synthesis example

A simple undirected graph has 6 vertices and degrees respectively:

\[
1,2,2,3,3,3.
\]

Sum of degrees:

\[
1+2+2+3+3+3=14.
\]

By the handshaking lemma, the number of edges is:

\[
m=\frac{14}{2}=7.
\]

The odd-degree vertices are four vertices of degree 1 or 3, specifically `1,3,3,3`; the count is 4, consistent with the corollary that the number of odd-degree vertices must be even.

Average degree:

\[
\overline d=\frac{14}{6}=\frac73.
\]

Since the simple graph has 6 vertices, the degree of each vertex does not exceed 5 and the number of edges does not exceed:

\[
\frac{6\cdot5}{2}=15.
\]

An edge count of 7 satisfies the upper bound. These checks show that the degree sequence does not violate the necessary conditions just examined; they do not by themselves prove that a simple graph with that exact degree sequence exists.

## 11. Procedure for computing degrees and using the handshaking lemma

When given a graph or an edge list, follow these steps:

1. **Identify the graph type:** undirected or directed; simple or with self-loops/parallel edges.
2. **List vertices and edges/arcs:** ensure each edge or arc is counted exactly once in the list.
3. **Compute each vertex's degree:** undirected graphs count endpoints; directed graphs separate in-degree and out-degree.
4. **Handle self-loops:** undirected graphs count twice toward degree; directed graphs count once toward in-degree and once toward out-degree.
5. **Sum the degrees:** compare with `2m` in undirected graphs or m for each in/out sum in directed graphs.
6. **Check parity:** the number of odd-degree vertices of an undirected graph must be even.
7. **Compute derived quantities:** number of edges, average degree, or edge-count bounds if sufficient assumptions hold.
8. **Distinguish necessary and sufficient conditions:** passing the degree-sum check does not guarantee the degree sequence can be realized as a graph of the required type.

| Check | Undirected graph | Directed graph |
|---|---|---|
| Sum of degrees | `2m` | Sum of in-degrees `m`, sum of out-degrees `m` |
| Number of odd-degree vertices | Even | No similar inference for in-degree/out-degree alone |
| Maximum degree in simple graph | `n−1` | Max in-degree and out-degree `n−1` if no loops/parallel arcs |
| Number of edges/arcs | `m=Σdeg/2` | `m=Σdeg⁺=Σdeg⁻` |

## 12. Common mistakes

- **Counting each edge once in the sum of degrees:** an undirected edge has two endpoints, so it contributes two to the sum.
- **Counting a self-loop once in undirected degree:** a self-loop contributes two because it has two endpoints coinciding at the same vertex.
- **Confusing in-degree with out-degree:** arc `u→v` contributes to the out-degree of u and the in-degree of v.
- **Thinking the sum of in-degrees equals the sum of out-degrees equals twice the number of edges:** each individual sum equals m; adding the two sums gives 2m.
- **Thinking all vertices have equal degree:** the lemma only constrains the sum of degrees, not forcing individual degrees to be equal.
- **Concluding a degree sequence is valid from an even sum alone:** an even sum is necessary, not sufficient.
- **Forgetting the simple-graph condition:** the bound `deg(v)≤n−1` does not apply to multigraphs with parallel edges or self-loops.
- **Applying the odd-vertex corollary to in-degree alone in directed graphs:** the parity theorem is stated for degrees of undirected graphs.
- **Using the average degree as if every vertex has that degree:** the average does not describe the degree distribution.
- **Ignoring connectivity when talking about Eulerian paths:** the number of odd-degree vertices is not the only condition.

## 13. Self-check exercises

**Exercise 1 – Computing degrees.** An undirected graph has edges `AB, AC, AD, BC, CD, DE`. Compute the degree of each vertex and identify isolated or leaf vertices if any.

**Exercise 2 – Handshaking lemma.** An undirected graph has 9 edges. What is the sum of vertex degrees? If the graph has 6 vertices, what is the average degree?

**Exercise 3 – Parity.** Can a finite undirected graph exist with exactly 3 odd-degree vertices? Prove your answer using the handshaking lemma.

**Exercise 4 – Checking degree sequences.** Does the sequence `3,2,2,1` pass the even degree-sum condition? Can the sequence `3,2,2,2` be the degree sequence of an undirected graph? Explain the necessary condition used.

**Exercise 5 – Self-loops.** A vertex has two incident ordinary edges and one self-loop. Compute the degree of the vertex. Explain why a self-loop contributes two.

**Exercise 6 – Directed graphs.** Given arcs `A→B, A→C, B→C, C→A, C→D, D→B`. Compute the in-degree and out-degree of each vertex; check the sum of in-degrees and sum of out-degrees.

**Exercise 7 – Edge-count bound.** A simple graph has 8 vertices. What is the maximum number of edges? If the sum of degrees equals 30, how many edges does the graph have and what is the average degree?

**Exercise 8 – Dependency application.** In a directed graph representing predecessor tasks, what does a task with in-degree 0 and out-degree 4 mean? State what a task with out-degree 0 can represent.

**Synthesis exercise:** A simple undirected network has 7 vertices. The degree list is recorded as `4,3,3,2,2,1,1`. Compute the sum of degrees and deduce the number of edges; check the number of odd-degree vertices; compute the average degree; confirm the maximum degree does not exceed `n−1`; then explain why these checks are necessary conditions rather than a complete proof that the degree list is realized by a simple graph.

Vertex degree measures the number of edge endpoints attached to a vertex; in directed graphs, the number of incoming and outgoing arcs must be separated clearly. The handshaking lemma arises from the fact that each undirected edge has two endpoints, so the sum of degrees equals twice the number of edges and the number of odd-degree vertices is always even. Always identify the graph type and self-loop convention before applying these formulas.
