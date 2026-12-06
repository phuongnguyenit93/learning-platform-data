# Vertex coloring, edge coloring, and conflict modeling

## 1. Modeling conflicts with graphs

In scheduling, resource allocation, and network design, we often have to place tasks into groups so that two conflicting tasks are not scheduled together. For example, two exams with overlapping enrolled students cannot take place at the same time; two tasks needing the same shared device cannot run simultaneously; two transmission channels sharing an endpoint may have to use different time slots.

Graphs provide a compact model for this type of constraint. Each object is represented by a vertex, and an edge connects two vertices if the two corresponding objects conflict. Assigning colors to vertices so that adjacent vertices receive different colors corresponds to partitioning the objects into internally conflict-free groups.

In other problems, the items to be scheduled may lie on the edges of a graph. When two tasks corresponding to two edges sharing an endpoint cannot be executed at the same time, we need edge coloring: two adjacent edges must receive different colors.

These two models lead to two fundamental problems in graph theory: **vertex coloring** and **edge coloring**.

## 2. Vertex coloring

### 2.1. Definition

Given an undirected graph \(G=(V,E)\). A vertex coloring is a function

\[
c:V\rightarrow\{1,2,\ldots,k\}.
\]

A coloring is called **valid** (or proper) if for every edge \(uv\in E\), we have

\[
c(u)\ne c(v).
\]

In other words, the two endpoints of every edge must have different colors. A color class is the set of vertices receiving the same color; the valid coloring condition ensures each color class is an independent set, i.e., contains no two adjacent vertices.

The minimum number of colors needed to validly color graph \(G\) is called the **chromatic number**, denoted \(\chi(G)\):

\[
\boxed{\chi(G)=\min\{k:\ G\text{ has a valid vertex coloring with }k\text{ colors}\}}.
\]

By convention, the empty graph with no vertices has chromatic number 0. For a graph with at least one vertex and no edges, the chromatic number equals 1.

### 2.2. Examples

**Paths and cycles.** A path with at least one vertex can be colored with two alternating colors; if the path has edges, exactly two colors are needed. For cycle \(C_n\):

- If \(n\) is even, we alternate two colors and the color at the last vertex differs from the color at the first vertex, so \(\chi(C_n)=2\).
- If \(n\) is odd, alternating two colors causes the last and first vertices of the cycle to need the same color even though they are adjacent. Thus three colors are needed, and three colors suffice: \(\chi(C_n)=3\).

**Complete graphs.** In the complete graph \(K_n\), every pair of distinct vertices is adjacent. Therefore no two vertices may share a color, implying

\[
\chi(K_n)=n.
\]

**Bipartite graphs.** A bipartite graph is a graph whose vertex set can be partitioned into two sets \(U,W\) such that every edge connects a vertex in \(U\) with a vertex in \(W\). Coloring all of \(U\) one color and \(W\) the remaining color gives a valid coloring. If the graph has at least one edge, the chromatic number is 2; if it has no edges and has vertices, the chromatic number is 1.

### 2.3. Relationship between 2-coloring and odd cycles

An undirected graph is bipartite if and only if it contains no odd cycles. Thus checking whether a graph can be colored with two colors is equivalent to checking whether it has an odd cycle.

The necessary direction can be understood as follows: if we have a valid 2-coloring, when walking along a cycle, the color must change after each edge. To return to the starting vertex with the same color, the number of color changes must be even; therefore the cycle must have even length.

Conversely, if the graph has no odd cycles, we can pick a root vertex in each connected component and color according to the parity of distance from the root. If there were an edge connecting two vertices of the same parity, two shortest paths from the root to them together with that edge would create an odd cycle, contradicting the assumption. Thus coloring by parity is valid.

## 3. Bounds for the chromatic number

Finding the exact chromatic number can be hard, yet many bounds help check or limit the number of colors to try.

### 3.1. Lower bounds

If a graph contains a complete graph \(K_r\) as a subgraph, then its \(r\) vertices are pairwise adjacent and require \(r\) distinct colors. Therefore

\[
\chi(G)\ge \omega(G),
\]

where \(\omega(G)\) is the size of the largest clique of \(G\).

Another lower bound is based on the largest independent set. If \(\alpha(G)\) is the maximum number of vertices in an independent set, each color can cover at most \(\alpha(G)\) vertices. With \(n=|V|\), we have

\[
\chi(G)\ge \left\lceil\frac{n}{\alpha(G)}\right\rceil.
\]

### 3.2. Upper bound from the greedy algorithm

Let \(\Delta(G)\) be the maximum degree of a vertex. Consider any ordering of the vertices and successively color each vertex with the smallest-indexed color not yet used by its already-colored neighbors. A vertex has at most \(\Delta(G)\) neighbors, so at the time of coloring it has at most \(\Delta(G)\) forbidden colors. Among \(\Delta(G)+1\) colors, at least one usable color always remains.

Therefore the greedy algorithm always produces a valid coloring using at most

\[
\boxed{\Delta(G)+1}
\]

colors. This is an upper bound; the actual result may use fewer colors and depends on the vertex processing order.

### 3.3. Example of greedy ordering

Consider the path \(v_1-v_2-v_3-v_4\). If processed in the order \(v_1,v_2,v_3,v_4\), the greedy algorithm can use two alternating colors:

| Vertex | Assigned color |
|---|---|
| \(v_1\) | 1 |
| \(v_2\) | 2 |
| \(v_3\) | 1 |
| \(v_4\) | 2 |

For this graph, two colors are optimal because edges exist and two endpoints of an edge must differ in color. On general graphs, an unfavorable order can cause the greedy algorithm to use more colors than the chromatic number.

## 4. Edge coloring

### 4.1. Definition

Given an undirected graph \(G=(V,E)\). An edge coloring is a function

\[
c_E:E\rightarrow\{1,2,\ldots,k\}.
\]

An edge coloring is valid if every pair of distinct edges sharing an endpoint receives different colors. A set of edges of the same color is called a **matching** (a set of pairwise non-adjacent edges).

The minimum number of colors needed to validly color all edges is called the **chromatic index**, denoted \(\chi'(G)\):

\[
\boxed{\chi'(G)=\min\{k:\ G\text{ has a valid edge coloring with }k\text{ colors}\}}.
\]

### 4.2. Lower bound from vertex degree

If a vertex has degree \(d\), all \(d\) edges incident to that vertex are pairwise adjacent. They must receive \(d\) distinct colors. Applying this to the vertex of maximum degree:

\[
\boxed{\chi'(G)\ge\Delta(G)}.
\]

A practical interpretation is that at one endpoint, two tasks attached to that endpoint cannot use the same time slot if they conflict at that resource.

### 4.3. Important theorems

For a finite simple graph (no self-loops and no parallel edges), **Vizing's theorem** states that

\[
\boxed{\Delta(G)\le\chi'(G)\le\Delta(G)+1}.
\]

Therefore the edge-coloring number of a simple graph can only equal the maximum degree or be larger by exactly one unit. This theorem does not by itself tell which case a specific graph belongs to; determining the exact value may still require further analysis.

For bipartite graphs, **Kőnig's edge coloring theorem** gives a stronger result:

\[
\boxed{\chi'(G)=\Delta(G)}.
\]

This result applies even to bipartite graphs with parallel edges if there are no self-loops. In most basic models, we work with simple graphs and can directly apply the theorems above.

### 4.4. Examples

**Star graph \(K_{1,3}\).** The center vertex has three incident edges, so at least three colors are needed. Assigning a separate color to each edge suffices, hence \(\chi'(K_{1,3})=3=\Delta\).

**Cycles.** For an even cycle, alternating two edge colors around the cycle is valid, so \(\chi'(C_{2r})=2\). For an odd cycle, alternating two colors causes the last edge and first edge to share the same color even though they are adjacent; three colors are needed and suffice, so \(\chi'(C_{2r+1})=3\).

**Complete graphs.** In \(K_n\), each vertex has degree \(n-1\), so \(\chi'(K_n)\ge n-1\). If \(n\) is even, the edges can be decomposed into \(n-1\) perfect matchings, so \(\chi'(K_n)=n-1\). If \(n\) is odd, each matching has at most \((n-1)/2\) edges whereas \(K_n\) has \(n(n-1)/2\) edges; thus at least \(n\) colors are needed. Vizing's theorem gives the upper bound \(n\), so \(\chi'(K_n)=n\).

## 5. Distinguishing vertex coloring and edge coloring

| Aspect | Vertex coloring | Edge coloring |
|---|---|---|
| Objects receiving colors | Vertices | Edges |
| When is there a conflict? | Two vertices directly connected by an edge | Two edges sharing an endpoint |
| A valid color class is | Independent set | Matching |
| Minimum quantity | Chromatic number \(\chi(G)\) | Chromatic index \(\chi'(G)\) |
| Basic bound | \(\chi(G)\le\Delta(G)+1\) | \(\chi'(G)\ge\Delta(G)\) |

An edge coloring problem can be converted into a vertex coloring problem on the **line graph** \(L(G)\). Each vertex of \(L(G)\) represents an edge of \(G\); two vertices in \(L(G)\) are connected if the two corresponding edges of \(G\) share an endpoint. Then

\[
\chi'(G)=\chi(L(G)).
\]

This transformation is useful for applying vertex coloring algorithms to edge problems, though the line graph may be larger than the original graph.

## 6. Modeling conflict problems

### 6.1. Exam scheduling

Suppose there is a set of exam subjects. Create one vertex for each subject. Connect two subjects if at least one student must take both exams. One color corresponds to one exam session. A valid vertex coloring ensures no student has to attend two exams in the same session.

For example, there are four subjects \(A,B,C,D\), with conflicts \(AB, AC, BC, CD\). The graph contains the triangle \(A,B,C\), so at least three sessions are needed. We can assign:

| Subject | Exam session |
|---|---|
| \(A\) | 1 |
| \(B\) | 2 |
| \(C\) | 3 |
| \(D\) | 1 |

Subject \(D\) only conflicts with \(C\), so it can be scheduled in the same session as \(A\). The schedule uses three sessions and achieves the lower bound from the triangle, hence it is optimal under the given conflict model.

### 6.2. Frequency assignment

Each transmitter or coverage zone is represented by a vertex. Connect two vertices if two transmitters are close enough to cause interference when using the same frequency. A valid vertex coloring assigns frequencies so that two conflicting transmitters use different frequencies.

The chromatic number is the minimum number of frequencies in the model. In real systems, there may also be constraints on bandwidth, power, coverage area, or frequency separation; those conditions must be modeled additionally if the problem requires them.

### 6.3. Scheduling tasks on resources sharing endpoints

Suppose vertices represent resources or devices, and each edge represents a task requiring both resources at its two endpoints simultaneously. If two tasks sharing a resource cannot run at the same time, edges sharing an endpoint conflict. Edge coloring assigns time slots to each task.

For example, in a star network with a central controller connected to three peripheral devices, three tasks on the three links all require the controller. They pairwise conflict at the central vertex, so three distinct time slots are needed. This matches \(\Delta=3\) and \(\chi'=3\).

## 7. Algorithms for checking and finding colorings

### 7.1. Checking 2-coloring with BFS

To check whether a graph is bipartite, we can use breadth-first search (BFS). Each uncolored vertex is assigned color 0 when starting a connected component. When examining edge \(uv\):

- If \(v\) is uncolored, assign \(v\) the opposite color of \(u\).
- If \(v\) already has the same color as \(u\), a conflict is detected; the graph cannot be 2-colored.

BFS must be launched from every unvisited vertex to handle disconnected graphs as well. With adjacency lists, the algorithm runs in \(O(|V|+|E|)\) time and \(O(|V|)\) memory.

Pseudocode:

    twoColor(G):
        color[v] = UNCOLORED for every vertex v

        for each vertex s:
            if color[s] is UNCOLORED:
                color[s] = 0
                enqueue(s)

                while queue is not empty:
                    u = dequeue()
                    for each neighbor v of u:
                        if color[v] is UNCOLORED:
                            color[v] = 1 - color[u]
                            enqueue(v)
                        else if color[v] == color[u]:
                            return false

        return true

If the algorithm returns true, the color array is a valid coloring using at most two colors. If it returns false, an edge with two endpoints of the same color existed during propagation, corresponding to the existence of an odd cycle in the component under consideration.

### 7.2. Greedy coloring with multiple colors

When a general valid coloring is needed, the greedy algorithm can be used:

    greedyColor(G, order):
        for each vertex v in order:
            used = colors assigned to already-colored neighbors of v
            color[v] = smallest positive integer not in used
        return color

The algorithm is always valid because before assigning a color to \(v\), it excludes all colors currently appearing at already-colored neighbors. The upper bound \(\Delta(G)+1\) guarantees a color is always found. However, the greedy algorithm does not guarantee using the fewest colors.

### 7.3. Computational hardness

Checking whether a graph can be colored with two colors is solvable in linear time using BFS or DFS. For a constant \(k\ge3\), the decision problem of whether a general graph can be colored with at most \(k\) colors is NP-complete. Therefore, finding the exact chromatic number for general graphs can be very time-consuming when input sizes are large.

In practice, algorithm designers often use lower bounds, upper bounds, greedy algorithms, backtracking with pruning, or approximation algorithms depending on solution quality requirements and graph size.

## 8. Procedure for solving coloring problems

When turning a conflict problem into a coloring problem, check in sequence:

1. Identify which objects are vertices and which objects are edges.
2. Clearly write the condition for creating an edge or the condition for two edges to be considered adjacent.
3. Determine what each color represents: exam session, frequency, machine, channel, or resource group.
4. Check whether a coloring is valid by iterating over each edge (for vertex coloring) or each pair of adjacent edges (for edge coloring).
5. Find lower bounds from cliques or vertex degrees; find upper bounds using greedy algorithms or appropriate theorems.
6. If the lower bound and upper bound are equal, the minimum number of colors has been proved. Otherwise, additional reasoning or algorithms are needed to determine optimality.
7. Examine practical constraints not yet modeled, such as task duration, number of resources, or precedence conditions.

## 9. Self-check exercises

**Exercise 1.** At least how many colors does a cycle \(C_7\) need for a valid vertex coloring?

Because the cycle has odd length, two alternating colors cannot close around validly. Three colors suffice, so

\[
\chi(C_7)=3.
\]

**Exercise 2.** A bipartite graph has at least one edge and maximum degree 4. What is its chromatic index?

By Kőnig's edge coloring theorem for bipartite graphs,

\[
\chi'(G)=\Delta(G)=4.
\]

**Exercise 3.** A graph has a clique of 5 vertices and maximum degree 6. What bounds can we deduce for the chromatic number?

The clique gives the lower bound \(\chi(G)\ge5\). The greedy algorithm gives the upper bound \(\chi(G)\le6+1=7\). Therefore

\[
5\le\chi(G)\le7.
\]

From these two facts alone, one cannot conclude whether the chromatic number is 5, 6, or 7.

**Exercise 4.** A star network has 6 leaves. If each link is a task and two tasks sharing the central controller cannot run at the same time, at least how many time slots are needed?

All six edges meet at the center vertex, so they must have six distinct colors. Thus \(\chi'(K_{1,6})=6\), and 6 time slots are needed.

The exercises respectively test odd cycles, the edge coloring theorem for bipartite graphs, combining lower bounds with upper bounds, and how to interpret edge coloring as a resource schedule.
