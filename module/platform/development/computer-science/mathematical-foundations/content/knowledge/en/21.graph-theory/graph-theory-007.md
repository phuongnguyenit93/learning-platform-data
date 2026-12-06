# Walks, trails, paths, and cycles

In graph theory, we often need to describe how to move from one vertex to another. A route can pass through a vertex multiple times, reuse an edge, or return to the starting point. These possibilities lead to closely related yet distinct concepts: **walk**, **trail**, **simple path**, and **cycle**.

Distinguishing these concepts is very important when modeling networks, checking connectivity, finding a route that traverses every edge or every vertex, and proving graph properties. This lesson uses the common convention for simple undirected graphs: a walk is allowed to repeat vertices and edges; a trail does not repeat edges; a simple path does not repeat vertices; a cycle is a closed path, repeating only the starting vertex at the end. For directed graphs or multigraphs, we will explicitly state how to adjust.

## 1. Graphs and sequences of adjacent vertices

An undirected graph \(G=(V,E)\) consists of:

- \(V\) is the vertex set.
- \(E\) is the edge set, where each edge connects two vertices.

A walk can be written in the form:

\[
v_0,e_1,v_1,e_2,\ldots,e_k,v_k
\]

where edge \(e_i\) connects \(v_{i-1}\) with \(v_i\). If the graph is simple and undirected, we usually write the vertex sequence concisely:

\[
v_0,v_1,\ldots,v_k
\]

provided each consecutive pair of vertices is adjacent.

The **length** of a walk is the number of edges traversed, i.e., \(k\), not the number of vertices appearing in the sequence. A walk consisting of a single vertex \(v_0\), traversing no edges, has length 0.

### A graph used throughout the lesson

Consider the simple undirected graph:

\[
V=\{A,B,C,D,E\}
\]

and:

\[
E=\{AB,BC,CA,AD,DE,EA\}
\]

The graph consists of two triangles \(A-B-C-A\) and \(A-D-E-A\), sharing vertex \(A\).

~~~text
       B
      / \
     A---C
    / \
   E---D
~~~

Each edge is treated as undirected: going from \(A\) to \(B\) or from \(B\) to \(A\) both use the same edge \(AB\).

## 2. Walk

A **walk** is a sequence of consecutively adjacent vertices. In a walk, both vertices and edges may appear multiple times.

In the undirected graph, the sequence:

\[
A,B,C,B,A
\]

is a walk because:

- \(A\) is adjacent to \(B\) via edge \(AB\).
- \(B\) is adjacent to \(C\) via edge \(BC\).
- \(C\) is adjacent to \(B\) via the same edge \(BC\).
- \(B\) is adjacent to \(A\) via the same edge \(AB\).

This walk has length 4. It passes through vertices \(A,B,C\), in which \(B\) appears twice and edges \(AB,BC\) are both reused.

### Closed and open walks

A walk \(v_0,\ldots,v_k\) is **closed** if:

\[
v_0=v_k
\]

If \(v_0\ne v_k\), it is an **open** walk.

Examples:

- \(A,B,C,B,A\) is a closed walk.
- \(A,B,C,D\) is an open walk if the consecutive edges exist.

Every trail, path, or cycle can be viewed as a walk with additional conditions.

## 3. Trail

A **trail** is a walk that does not repeat edges. A trail can still pass through the same vertex multiple times, as long as each edge is used at most once.

In the graph under consideration, the sequence:

\[
A,B,C,A,D,E
\]

is a trail:

- The edges used in order are \(AB,BC,CA,AD,DE\).
- No edge is repeated.
- Vertex \(A\) appears twice.

This trail has length 5 and is an open trail because it starts at \(A\) and ends at \(E\).

### Closed trails

A trail is a **closed trail** if the starting vertex coincides with the ending vertex. In many sources, a closed trail is also called a **circuit**, depending on terminology conventions. The term "Eulerian cycle" (or Eulerian circuit) is usually reserved for a circuit that uses every edge of the graph exactly once.

Example:

\[
A,B,C,A,D,E,A
\]

is a closed trail of length 6. The edges \(AB,BC,CA,AD,DE,EA\) are all distinct, yet vertex \(A\) appears at the beginning, middle, and end of the sequence.

This closed trail is not a simple cycle because vertex \(A\) repeats at an intermediate position in addition to appearing at the start and end.

## 4. Simple path

In this lesson, **path** is understood in the sense of a simple path: a walk that does not repeat vertices. Because vertices do not repeat, the edges of a path do not repeat either.

Example:

\[
B,A,D,E
\]

is a simple path of length 3. The vertices \(B,A,D,E\) are all distinct and the edges are \(BA,AD,DE\) respectively.

Conversely:

\[
A,B,C,A,D
\]

is not a simple path because vertex \(A\) appears twice. This sequence is still a walk and is also a trail if consecutive edges are valid and non-repeating.

### Trivial path

A single vertex \(v\) is considered a trivial path of length 0. No edges are traversed and the vertex set of the path contains only \(v\).

### Path between two vertices

A path from \(u\) to \(v\) is a sequence starting at \(u\), ending at \(v\), and satisfying the simple path condition. If there is at least one path from \(u\) to \(v\), the two vertices are said to be connected to each other in an undirected graph.

If one only needs to prove it is possible to go from \(u\) to \(v\), any walk suffices. If the walk repeats vertices, one can remove the loop segments to obtain a simple path with the same two endpoints.

## 5. Cycle

A **cycle** is a closed path: starting and ending at the same vertex, while not repeating any other vertex besides the coincidence between the starting and ending vertex.

In a simple undirected graph, a cycle typically has length at least 3:

\[
v_0,v_1,\ldots,v_{k-1},v_k
\]

with:

- \(v_k=v_0\).
- Vertices \(v_0,v_1,\ldots,v_{k-1}\) are pairwise distinct.
- Consecutive vertices are connected by an edge.

Example:

\[
A,B,C,A
\]

is a cycle of length 3. Similarly:

\[
A,D,E,A
\]

is also a cycle of length 3.

### How does a cycle differ from a closed trail?

A cycle does not repeat internal vertices. A closed trail only requires not repeating edges and returning to the starting vertex; it may repeat other vertices.

Therefore:

- Every cycle is a closed trail.
- Not every closed trail is a cycle.

Example:

\[
A,B,C,A,D,E,A
\]

is a closed trail but not a cycle because vertex \(A\) appears in the middle of the sequence.

## 6. Comparison table of the concepts

| Concept | Repeat vertices? | Repeat edges? | Start and end |
|---|---|---|---|
| Walk | Allowed | Allowed | Can differ or coincide |
| Trail | Allowed | No | Can differ or coincide |
| Simple path | No | No | Can differ; non-trivial closed path is treated as a cycle |
| Closed trail (circuit) | Allowed to repeat internal vertices | No | Coincide |
| Cycle | Only starting vertex repeats at end | No | Coincide |

One can remember the inclusion relationships:

\[
\text{Cycle}\subseteq
\text{Closed trail}\subseteq
\text{Closed walk}
\]

and:

\[
\text{Simple path}\subseteq
\text{Trail}\subseteq
\text{Walk}
\]

These relationships use the terminology conventions stated at the beginning of the lesson. Some sources use the word "path" in a broader sense, so when reading other sources one should check the definition being used.

## 7. How to check which type a sequence belongs to

Suppose we have a vertex sequence \(v_0,v_1,\ldots,v_k\). We can check in order:

1. **Check adjacency:** is every consecutive pair connected by a valid edge? If not, the sequence is not a walk.
2. **Check repeated edges:** if no edge is repeated, the sequence is a trail.
3. **Check repeated vertices:** if no vertex is repeated, the sequence is a simple path.
4. **Check closedness:** if the starting vertex equals the ending vertex, the walk is closed; if it also does not repeat edges, it is a closed trail.
5. **Check cycle:** if closed and internal vertices are pairwise distinct, we have a cycle under the simple-graph convention.

Note: edge checking must be based on the actual edges of the graph. In an undirected graph, going \(u\to v\) then \(v\to u\) reuses the same edge. In a directed graph, two opposite arcs are two different arcs if both exist.

## 8. Classification examples on the same graph

With the graph having edges \(AB,BC,CA,AD,DE,EA\):

| Vertex sequence | Length | Classification | Reason |
|---|---:|---|---|
| \(A,B,C,B,A\) | 4 | Closed walk | Repeats edges \(AB,BC\) |
| \(A,B,C,A,D,E\) | 5 | Open trail | No repeated edges, but repeats vertex \(A\) |
| \(B,A,D,E\) | 3 | Simple path | No repeated vertices |
| \(A,B,C,A\) | 3 | Cycle | Closed and no repeated internal vertices |
| \(A,B,C,A,D,E,A\) | 6 | Closed trail | No repeated edges, but repeats vertex \(A\) internally |

The examples help show that length does not determine the type of sequence. A long sequence can be a walk, trail, or path; one must check vertex repetition, edge repetition, and the closedness condition.

## 9. Directed graphs

In a directed graph, an edge is called an **arc** and has a direction from a starting vertex to an ending vertex. A sequence:

\[
v_0,v_1,\ldots,v_k
\]

is valid only if for each \(i\), the arc \(v_{i-1}\to v_i\) exists.

The definitions are still based on vertex repetition and arc repetition:

- Directed walk: allowed to repeat vertices and arcs.
- Directed trail: does not repeat arcs.
- Directed path (simple): does not repeat vertices.
- Directed cycle: closed and does not repeat vertices other than the starting vertex at the end.

One cannot arbitrarily reverse the direction of an arc. If there is an arc \(A\to B\) but no arc \(B\to A\), the sequence \(A,B\) is valid while \(B,A\) is not.

### Example

Given the arcs:

\[
A\to B,\quad B\to C,\quad C\to A,\quad A\to D
\]

The sequence \(A,B,C,A\) is a directed cycle. The sequence \(A,D\) is a directed path of length 1. The sequence \(D,A\) is not a directed walk if there is no arc \(D\to A\).

## 10. Paths and connectivity

In an undirected graph, two vertices \(u,v\) are connected if there exists a path from \(u\) to \(v\). A graph is called **connected** if every pair of vertices is connected.

Some properties:

- If there is a walk from \(u\) to \(v\), then there is a simple path from \(u\) to \(v\).
- The relation "there is a path between two vertices" is an equivalence relation on the vertex set of an undirected graph.
- The equivalence classes of this relation form the connected components.
- A connected graph has exactly one connected component.

In directed graphs, two concepts are commonly used:

- **Strongly connected:** for every pair of vertices \(u,v\), there is a directed path from \(u\) to \(v\) and from \(v\) to \(u\).
- **Weakly connected:** if the directions of the arcs are ignored, the resulting undirected graph is connected.

Paths are a tool for describing reachability; merely having a walk suffices to prove reachability, whereas simple paths remove unnecessary loops.

## 11. Connection to Eulerian and Hamiltonian paths

Two famous problems in graph theory focus on two different objects.

### Eulerian paths

An **Eulerian path** (or Eulerian trail) is a trail that uses each edge exactly once. If an Eulerian trail starts and ends at the same vertex, it is an **Eulerian cycle** (or Eulerian circuit).

The important feature is the condition on edges:

- No edge may be left out.
- No edge may be reused.
- Vertices may appear multiple times.

For a finite undirected graph, ignoring isolated vertices, the graph has an Eulerian cycle if and only if the graph is connected and every vertex has even degree. The graph has an open Eulerian trail if and only if the graph is connected and has exactly two odd-degree vertices. If there are no odd-degree vertices, an Eulerian cycle exists; if there are exactly two odd-degree vertices, an open Eulerian trail starts at one odd-degree vertex and ends at the other.

### Hamiltonian paths

A **Hamiltonian path** is a simple path that visits every vertex exactly once. A **Hamiltonian cycle** is a cycle that passes through every vertex of the graph.

The important feature is the condition on vertices:

- Every vertex must be visited.
- No vertex is repeated in the path.
- It is not required to use every edge.

Euler's theorem has a simple degree criterion as above, whereas the general Hamiltonian problem is much harder; there is no simple criterion based solely on vertex degrees that applies to all graphs.

### Comparing Eulerian and Hamiltonian

| Problem | Objects that must be used/visited | Repetition allowed |
|---|---|---|
| Eulerian | Each edge exactly once | Vertices may repeat |
| Hamiltonian | Each vertex exactly once | No repeated vertices in a cycle except start/end |

Confusing the two problems often leads to applying the wrong definition: Eulerian focuses on edges, while Hamiltonian focuses on vertices.

## 12. Trees and unique paths

A tree is a connected, acyclic undirected graph. A fundamental property:

> Between any two vertices of a tree there is exactly one simple path.

If there existed two distinct simple paths between the same two vertices, the part where they differ would form a cycle. That contradicts the assumption that a tree has no cycles.

Conversely, if a graph is connected yet has no cycles, it is a tree. The unique-path property is useful in directory trees, hierarchical structures, minimal connection networks, and search trees.

For example, in the tree:

~~~text
      A
     / \
    B   C
   /     \
  D       E
~~~

the simple path from \(D\) to \(E\) is unique:

\[
D,B,A,C,E
\]

## 13. Applications in computer science

### Network routing

Routers and network devices are modeled as vertices, and links as edges. A data transmission route can be described as a simple path to avoid loops. If the system allows a packet to pass through a node multiple times, the forwarding history can be a walk.

### Graph traversal

BFS and DFS algorithms build or explore paths through a graph. During traversal, the algorithm typically uses a visited state to avoid infinite repeated processing when the graph has cycles.

### Checking dependency loops

In a dependency graph, a cycle represents a chain of dependencies returning to the initial component. For example, if task \(A\) depends on \(B\), \(B\) depends on \(C\), and \(C\) depends on \(A\), the graph has the cycle:

\[
A\to B\to C\to A
\]

Cycles can signal circular dependencies that prevent completing an execution schedule in topological order.

### Scheduling and topological order

A directed acyclic graph (DAG) has no directed cycles. In a DAG, a topological order arranges the vertices so that every arc goes from an earlier vertex to a later vertex. If the graph has a cycle, no topological order exists.

### State testing and exploration

In a state graph, each vertex represents a state and each edge represents a transition step. A walk describes an execution sequence; a simple path describes a non-repeating sequence of states; a cycle indicates the system's ability to return to a previous state.

## 14. Procedure for solving path problems

When encountering a problem that asks whether a vertex sequence is valid, do the following:

1. **Identify the graph type:** undirected or directed, simple graph or multigraph, whether self-loops exist.
2. **Write down the vertex sequence and edges/arcs clearly:** do not rely solely on the drawing; list the edges used in order.
3. **Check adjacency:** each transition step must be an existing edge or arc.
4. **Compute the length:** count the number of edges/arcs traversed.
5. **Mark visited vertices:** detect repeated vertices.
6. **Mark used edges:** detect repeated edges; for directed graphs, distinguish two opposite arcs.
7. **Check start and end points:** determine whether the sequence is open or closed.
8. **Apply the strictest definition:** classify as walk, trail, simple path, closed trail, or cycle.
9. **If the problem has special objects:** check separately for Eulerian (every edge) or Hamiltonian (every vertex) requirements.

## 15. Common mistakes

- **Confusing length with number of vertices:** length is the number of edges/arcs traversed; a sequence of \(k+1\) consecutive vertices has length \(k\).
- **Thinking a trail cannot repeat vertices:** a trail only forbids repeating edges; vertices can still appear multiple times.
- **Thinking a walk cannot repeat edges:** a walk allows repeating both vertices and edges.
- **Calling every closed trail a cycle:** a cycle also requires not repeating internal vertices.
- **Confusing simple path with walk:** a simple path does not repeat vertices; a walk does not have this condition.
- **In an undirected graph, treating \(u,v\) and \(v,u\) as two different edges:** they are the exact same edge.
- **In a directed graph, reversing an arc's direction:** one may only follow the direction of existing arcs.
- **Confusing Eulerian with Hamiltonian:** Eulerian uses each edge exactly once; Hamiltonian visits each vertex exactly once.
- **Concluding a graph is connected from just a few paths:** all pairs of vertices must be considered or all vertices proved to belong to the same component.
- **Ignoring terminology conventions:** some sources use "path" in a broad sense; state the definition before proving.

## 16. Self-check

**Exercise 1.** Can a walk repeat an edge?

Yes. A walk only requires two consecutive vertices to be connected by an edge; it allows repeating vertices and edges.

**Exercise 2.** Can a trail pass through the same vertex twice?

Yes. A trail forbids repeating edges but does not forbid repeating vertices.

**Exercise 3.** What type does the sequence \(A,B,C,A\) belong to in the graph under consideration?

This is a cycle of length 3: consecutive vertices are adjacent, the starting vertex equals the ending vertex, and there are no repeated internal vertices.

**Exercise 4.** Is the sequence \(A,B,C,A,D,E,A\) a cycle or a closed trail?

This is a closed trail because it does not repeat edges and starts/ends at \(A\). It is not a cycle because \(A\) appears again in the middle.

**Exercise 5.** How do an Eulerian path and a Hamiltonian path differ?

Eulerian requires using each edge exactly once and may repeat vertices. Hamiltonian requires visiting each vertex exactly once and does not need to use every edge.

**Exercise 6.** If there is a walk from \(u\) to \(v\), can we conclude there is a simple path from \(u\) to \(v\) in an undirected graph?

Yes. We remove the loop segments caused by vertices appearing multiple times; this process preserves the two endpoints and eventually yields a path without repeated vertices.

**Exercise 7.** Why can an arc in a directed graph not be reversed when checking a walk?

Because a directed arc only allows moving from the starting vertex to the ending vertex. The reverse direction is only valid if a separate reverse arc exists.

Walks, trails, simple paths, and cycles differ in vertex repetition, edge repetition, and returning to the starting vertex. When these conditions are identified accurately, we can check connectivity, detect dependency cycles, analyze Eulerian and Hamiltonian paths, as well as accurately describe state transition sequences in computational systems.
