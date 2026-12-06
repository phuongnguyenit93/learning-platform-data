# Planar graphs and Euler's formula

## 1. Planar graphs and drawing on the plane

A graph \(G=(V,E)\) is called a **planar graph** if its vertices can be drawn as points in the plane and its edges as curves connecting their two endpoints such that no two edges meet at an interior point. Edges are only allowed to meet at a shared vertex.

A drawing satisfying this condition is called a **planar representation** or **planar embedding** of the graph. Once a specific planar representation has been chosen, the graph together with that representation is called a **plane graph**.

Two concepts must be distinguished:

- A planar graph is a graph that has at least one drawing with no crossings.
- A plane graph is a specific drawing of that graph. The same graph can have many different planar representations.

For example, drawing a square together with both diagonals causes the two diagonals to intersect at a point that is not a vertex; that drawing is not a planar representation of the corresponding graph. However, crossings in one drawing are not enough to conclude a graph is non-planar. The graph $K_4$ consisting of four vertices and six edges can be drawn planarly by placing three vertices as a triangle, placing the fourth vertex inside, and connecting it to all three outer vertices. What matters is that the new drawing must preserve all vertices and adjacency relationships.

## 2. Faces and face degree

In a planar representation, the edges divide the plane into connected regions. Each such region is called a **face**. The unbounded region on the outside is called the **outer face**. The remaining regions are inner faces.

Notation:

- \(V\): number of vertices.
- \(E\): number of edges.
- \(F\): number of faces, including the outer face.

For example, when drawing a cycle of \(n\ge3\) vertices as a simple polygon:

- There are \(n\) vertices.
- There are \(n\) edges.
- There are 2 faces: the interior region of the polygon and the outer face.

Therefore \(V-E+F=n-n+2=2\).

The **degree of a face** is the length of the face's boundary, counted by the number of times edges appear in the boundary walk. If an edge is a bridge, that edge can appear twice on the same face boundary, once in each direction. Therefore, when summing the degrees of all faces, every edge is always counted exactly twice:

\[
\boxed{\sum_{f\in F}\deg(f)=2E}.
\]

This formula holds even when the graph has bridges. One must count by the number of times edges appear on the boundary, not just the number of distinct edges bordering that face.

## 3. Euler's formula for connected planar graphs

**Euler's Theorem.** For a connected planar graph represented in the plane, the number of vertices \(V\), number of edges \(E\), and number of faces \(F\) satisfy

\[
\boxed{V-E+F=2}.
\]

This formula does not depend on the specific planar drawing of the graph.

### 3.1. Proof using a spanning tree

We prove this by starting from a spanning tree of the graph.

A tree with \(V\) vertices always has exactly \(V-1\) edges. When representing a tree in the plane, the complement of the tree has only one face, i.e., \(F=1\). Therefore,

\[
V-(V-1)+1=2.
\]

Now consider the original connected planar graph. Take a spanning tree \(T\) of it and add back one by one the edges not yet in \(T\), in their exact positions in the planar representation.

Each added edge has its two endpoints already connected by a path in the current part of the graph. The new edge together with that path forms a cycle. Because the representation has no crossings, the new edge divides an existing face into two faces. Therefore, each time an edge is added:

- \(V\) does not change.
- \(E\) increases by 1.
- \(F\) increases by 1.

Hence the quantity \(V-E+F\) does not change. From the value 2 of the spanning tree, we deduce the value of the original graph also equals 2.

### 3.2. Verification with some examples

| Graph | \(V\) | \(E\) | \(F\) | \(V-E+F\) |
|---|---:|---:|---:|---:|
| Tree with 5 vertices | 5 | 4 | 1 | 2 |
| Triangle | 3 | 3 | 2 | 2 |
| Square with one diagonal | 4 | 5 | 3 | 2 |
| Complete graph \(K_4\) drawn planarly | 4 | 6 | 4 | 2 |

For a square with one diagonal, the diagonal divides the interior into two triangles. Together with the outer face, there are three faces.

For \(K_4\), three vertices can be placed as a triangle and the remaining vertex inside, connecting the inner vertex to all three outer vertices. This drawing has 4 triangular faces, so \(4-6+4=2\).

## 4. Corollary: edge-count bound for simple planar graphs

A graph is called **simple** if it has no self-loops (edges connecting a vertex to itself) and no parallel edges connecting the same pair of vertices.

Consider a simple, connected planar graph with \(V\ge3\). Because a simple graph has no self-loops or parallel edges, the boundary of every face has length at least 3. Combining with the sum of face degrees:

\[
3F\le \sum_{f\in F}\deg(f)=2E.
\]

From Euler's formula:

\[
F=2-V+E.
\]

Substituting into the inequality:

\[
\begin{aligned}
3(2-V+E)&\le2E,\\
6-3V+3E&\le2E,\\
E&\le3V-6.
\end{aligned}
\]

We obtain **Euler's inequality for the number of edges**:

\[
\boxed{E\le3V-6\qquad(V\ge3)}.
\]

This is a necessary condition for a simple graph with at least 3 vertices to be planar. If a simple graph has \(E>3V-6\), it is definitely non-planar.

Note: this condition is not a sufficient condition. A graph with fewer edges than the bound can still be non-planar; further reasoning or other theorems are needed to conclude.

### 4.1. Example: complete graph \(K_5\)

The complete graph \(K_5\) has 5 vertices and every pair of vertices is connected by an edge. Therefore,

\[
V=5,\qquad E=\binom52=10.
\]

If \(K_5\) were planar, the inequality above requires

\[
E\le3\cdot5-6=9.
\]

But \(10>9\), a contradiction. Therefore \(K_5\) is non-planar.

## 5. Bipartite planar graphs and a tighter bound

A bipartite graph is a graph whose vertex set can be partitioned into two parts \(A\) and \(B\), such that every edge connects a vertex in \(A\) with a vertex in \(B\). Therefore, a bipartite graph contains no odd cycles.

Consider a simple, connected, bipartite planar graph with \(V\ge3\). Each face boundary walk is a closed walk. In a bipartite graph, every cycle has even length; when a boundary traverses a bridge, the bridge edge is counted twice. Therefore, the degree of every face is at least 4. We have

\[
4F\le\sum_{f\in F}\deg(f)=2E.
\]

Combining with \(F=2-V+E\):

\[
\begin{aligned}
4(2-V+E)&\le2E,\\
8-4V+4E&\le2E,\\
E&\le2V-4.
\end{aligned}
\]

Therefore, for a simple, connected, bipartite planar graph with at least 3 vertices:

\[
\boxed{E\le2V-4}.
\]

This bound is tighter than the \(3V-6\) bound, because a bipartite graph cannot have triangular faces.

### 5.1. Example: complete bipartite graph \(K_{3,3}\)

Graph \(K_{3,3}\) has two vertex sets, each consisting of 3 vertices; every vertex in the first set connects to every vertex in the second set. Therefore,

\[
V=3+3=6,\qquad E=3\cdot3=9.
\]

If \(K_{3,3}\) were planar, the inequality for bipartite graphs requires

\[
E\le2\cdot6-4=8.
\]

But \(9>8\), so \(K_{3,3}\) is non-planar.

The two examples \(K_5\) and \(K_{3,3}\) are fundamental non-planar graphs. They commonly appear when analyzing connection networks, circuit layout, and graph drawing problems.

## 6. How to use Euler's formula to test planarity

When asked whether a graph is planar, one can begin with the following steps:

1. Count the number of vertices \(V\) and number of edges \(E\).
2. Check whether the graph is simple and whether it is connected.
3. If the graph is simple, connected, and \(V\ge3\), check \(E\le3V-6\).
4. If the graph is also bipartite, check the stronger bound \(E\le2V-4\).
5. If one of the necessary bounds is violated, conclude the graph is non-planar.
6. If the bounds are satisfied, one cannot yet conclude planarity. One must find a crossing-free representation or use an appropriate planarity criterion.

An Euler calculation can also help deduce the number of faces. For a connected planar graph with known \(V\) and \(E\),

\[
\boxed{F=2-V+E}.
\]

For example, a connected planar graph with 8 vertices and 12 edges must have

\[
F=2-8+12=6
\]

faces in any planar representation of it.

## 7. Notes when applying

**Euler's formula applies to planar representations of connected graphs.** If a graph has multiple connected components, the formula needs adjustment. For a non-empty planar graph with \(c\) connected components, we have

\[
V-E+F=1+c.
\]

When \(c=1\), the formula returns to the form \(V-E+F=2\).

**The edge-count bounds require the simplicity assumption.** If there are self-loops or parallel edges, the argument that every face has boundary length at least 3 no longer holds in the same way. Do not apply \(E\le3V-6\) mechanically to multigraphs.

**Small vertex counts must be checked.** The inequality \(E\le3V-6\) is stated here for \(V\ge3\). Graphs with one or two vertices must be examined directly.

**Euler gives a necessary condition, not a sufficient condition.** A graph satisfying the edge-count bound can still be non-planar. For instance, simply counting \(V\) and \(E\) is not enough to prove that every connected structure can be drawn in the plane.

## 8. Self-check exercises

**Exercise 1.** A connected planar graph has 9 vertices and 14 edges. How many faces does the graph have?

**Exercise 2.** Prove \(K_5\) is non-planar using Euler's inequality on edge count.

**Exercise 3.** A simple, connected bipartite graph has 7 vertices and 11 edges. Can that graph be planar? Explain.

**Exercise 4.** Why is every edge counted twice when summing the degrees of all faces, even when that edge is a bridge?

**Exercise 5.** A non-empty planar graph has 3 connected components, 10 vertices, and 8 edges. Compute the number of faces.

**Check answers:**

- Exercise 1: \(F=2-9+14=7\).
- Exercise 2: \(K_5\) has \(V=5\), \(E=10\), whereas a simple planar graph must have \(E\le3\cdot5-6=9\). Contradiction, so \(K_5\) is non-planar.
- Exercise 3: Cannot be planar. The bound for a simple bipartite planar graph is \(E\le2V-4=10\), yet \(E=11\).
- Exercise 4: Every edge has two sides. When walking along the boundaries of faces, the edge is recorded along those two sides; if both sides belong to the same face (as with a bridge edge), the edge appears twice on the boundary walk of that face.
- Exercise 5: Using \(V-E+F=1+c\), we deduce \(F=1+3-10+8=2\).

Euler's formula links the structure of vertices, edges, and faces in a planar representation. From this identity, we deduce edge-count bounds to quickly identify many non-planar graphs, while also understanding why bipartite structures are subject to a tighter bound.
