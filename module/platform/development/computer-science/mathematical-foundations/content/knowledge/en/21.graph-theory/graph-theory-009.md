# Bipartite graphs and mathematical characterizations

A bipartite graph is a graph whose vertices can be divided into two groups such that every edge connects a vertex from one group to a vertex from the other group. That division is called a **bipartite partition**. An equivalent view is coloring each vertex with one of two colors so that the two ends of every edge always have different colors.

The coloring condition leads to an important characterization: an undirected graph is bipartite if and only if it contains no cycle of odd length. Therefore, we can recognize a bipartite graph by finding a partition, checking 2-colorability, checking for odd cycles, or running BFS/DFS to detect color conflicts.

In the COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS module, graph theory provides mathematical models for relations, connection networks, assignments, and algorithms. This lesson establishes the definition of a bipartite graph, proves its equivalent characterizations, presents a linear-time testing algorithm in the number of vertices and edges, and relates it to adjacency matrices, matchings, and assignment problems.

## 1. Definition of a bipartite graph

Consider an undirected graph:

\[
G=(V,E)
\]

where \(V\) is the vertex set and \(E\) is the edge set. In this lesson, we consider finite, undirected graphs with no self-loops (edges connecting a vertex to itself). Edges have no direction so \(\{u,v\}\) and \(\{v,u\}\) are the exact same edge.

Graph \(G\) is called a **bipartite graph** if there exist two sets \(V_0,V_1\) satisfying:

\[
V_0\cap V_1=\varnothing,\qquad
V_0\cup V_1=V
\]

and every edge has one endpoint in \(V_0\) and the other endpoint in \(V_1\). In other words:

\[
\boxed{
\forall\{u,v\}\in E,\quad
(u\in V_0\land v\in V_1)
\ \lor\
(u\in V_1\land v\in V_0)
}
\]

We call \((V_0,V_1)\) a **bipartite partition** of \(G\).

This condition can also be written as:

\[
E\subseteq
\{\{u,v\}\mid u\in V_0,\ v\in V_1\}
\]

No edge connects two vertices both in \(V_0\), or both in \(V_1\).

### 1.1. Basic example

Consider:

\[
V=\{a,b,c,d,e\}
\]

and:

\[
E=\{\{a,b\},\{a,c\},\{b,d\},\{c,d\},\{c,e\}\}
\]

We choose:

\[
V_0=\{a,d,e\},\qquad V_1=\{b,c\}
\]

Each edge connects the two sets:

- \(a-b\): \(a\in V_0\), \(b\in V_1\).
- \(a-c\): \(a\in V_0\), \(c\in V_1\).
- \(b-d\): \(b\in V_1\), \(d\in V_0\).
- \(c-d\): \(c\in V_1\), \(d\in V_0\).
- \(c-e\): \(c\in V_1\), \(e\in V_0\).

Thus \(G\) is a bipartite graph.

If edge \(\{b,c\}\) is added, the two vertices \(b,c\) both belong to \(V_1\), so the partition above is no longer valid. Moreover, edges \(a-b\), \(b-c\), \(c-a\) form a cycle of length 3. The new graph cannot be bipartite.

### 1.2. A bipartite graph does not necessarily have two connected components

The word "bipartite" refers to two groups of vertices in a partition, not the number of connected components of the graph.

A bipartite graph can be connected or disconnected. Each connected component can be 2-colored independently. Isolated vertices have no edges so they can be placed in either part.

## 2. Two-coloring perspective

We can assign each vertex one of two colors, denoted 0 and 1. A coloring is called a **valid coloring** if every edge has two endpoints of different colors:

\[
\boxed{
\forall\{u,v\}\in E,\quad
color(u)\ne color(v)
}
\]

A bipartite graph is precisely a graph that can be colored with two colors according to this rule.

If we set:

\[
V_0=\{v\in V\mid color(v)=0\}
\]

and:

\[
V_1=\{v\in V\mid color(v)=1\}
\]

then a valid coloring produces a bipartite partition. Conversely, from a bipartite partition, we color all vertices in \(V_0\) with color 0 and all vertices in \(V_1\) with color 1.

Therefore:

\[
\boxed{
G\text{ is bipartite}
\iff
G\text{ is 2-colorable}
}
\]

This is a direct criterion, commonly used in BFS or DFS algorithms.

### 2.1. Coloring by distance parity

In a connected component, choose a root vertex \(s\). If the graph is bipartite, every path from \(s\) to a vertex \(v\) has length of the same parity.

We can partition:

\[
V_0=\{v\mid dist(s,v)\text{ is even}\}
\]

\[
V_1=\{v\mid dist(s,v)\text{ is odd}\}
\]

where \(dist(s,v)\) is the length of a shortest path from \(s\) to \(v\).

Because each edge connects two distance layers of opposite parity, the two endpoints of an edge receive two different colors. If there is an edge connecting two vertices of the same parity, the graph cannot be 2-colored this way; in a graph without odd cycles, that conflict cannot occur.

For disconnected graphs, we choose a separate root in each component.

## 3. Characterization via even and odd cycles

A **cycle** is a closed path without repeated vertices, except that the starting vertex is also the ending vertex. The length of a cycle is the number of edges on the cycle.

The most important characterization of bipartite graphs is:

\[
\boxed{
G\text{ is bipartite}
\iff
G\text{ contains no odd-length cycle}
}
\]

Equivalently, every cycle in a bipartite graph has even length.

### 3.1. Forward direction: a bipartite graph has no odd cycles

Suppose \(G\) has partition \((V_0,V_1)\). When walking along an edge, we always move from \(V_0\) to \(V_1\), or from \(V_1\) to \(V_0\).

Therefore, when walking around a cycle, the vertices alternate between the two parts:

\[
V_0,V_1,V_0,V_1,\ldots
\]

To return to the starting vertex and the initial part, the number of part switches must be even. Each switch corresponds to one edge, so the cycle has even length.

Therefore, a bipartite graph cannot contain an odd cycle.

### 3.2. Converse direction: no odd cycles implies the graph is bipartite

Suppose \(G\) has no odd cycles. We prove it can be 2-colored.

Consider each connected component separately and choose a root vertex \(s\). Color a vertex \(v\) according to the parity of its shortest distance from \(s\):

- Color 0 if \(dist(s,v)\) is even.
- Color 1 if \(dist(s,v)\) is odd.

We need to prove every edge \(\{u,v\}\) connects two vertices of different colors.

Suppose to the contrary that \(u,v\) have the same color. Then \(dist(s,u)\) and \(dist(s,v)\) have the same parity.

Take a BFS tree of the component under consideration. The unique path in the BFS tree connecting \(u\) and \(v\) has even length, because the length of this path equals:

\[
dist(s,u)+dist(s,v)-2dist(s,w)
\]

where \(w\) is the lowest common ancestor of \(u,v\) in the BFS tree. The expression above is even because the first two distances have the same parity.

Edge \(\{u,v\}\) cannot be a BFS tree edge because tree edges always connect two consecutive levels, i.e., two vertices of different colors. Combining edge \(\{u,v\}\) with the even path in the tree forms an odd cycle. This contradicts the assumption that the graph has no odd cycles.

Thus every edge connects two different colors. We obtain a valid coloring and a bipartite partition.

Hence the graph is bipartite.

### 3.3. Corollaries

- Having one odd cycle is sufficient to conclude a graph is not bipartite.
- Having no odd cycles is a necessary and sufficient condition for a graph to be bipartite.
- Checking only for no triangles is not enough: a 5-edge cycle is also an odd cycle.
- Even cycles do not prevent bipartiteness.

## 4. Examples of recognition via cycles

### 4.1. Cycle \(C_4\)

Consider the cycle:

\[
v_1-v_2-v_3-v_4-v_1
\]

We can choose:

\[
V_0=\{v_1,v_3\},\qquad
V_1=\{v_2,v_4\}
\]

Every edge connects the two sets, so \(C_4\) is a bipartite graph.

### 4.2. Cycle \(C_5\)

Consider the cycle:

\[
v_1-v_2-v_3-v_4-v_5-v_1
\]

If \(v_1\) is colored 0, then successively we must color:

\[
v_2:1,\quad v_3:0,\quad v_4:1,\quad v_5:0
\]

Yet the final edge \(v_5-v_1\) connects two vertices both colored 0. Contradiction. Because \(C_5\) is an odd cycle, it is not a bipartite graph.

### 4.3. Trees are always bipartite graphs

A tree is a connected, acyclic graph. Because a tree has no cycles at all, it naturally has no odd cycles. By the characterization above, every tree is a bipartite graph.

A tree can be colored by choosing a root and coloring by depth parity:

- Vertices at even depth belong to part 0.
- Vertices at odd depth belong to part 1.

For example, a tree with root \(r\) has children of \(r\) in part 1, grandchildren in part 0, and so on alternatingly.

A forest (disjoint union of multiple trees) is also a bipartite graph.

## 5. Complete bipartite graphs

The complete bipartite graph denoted:

\[
K_{m,n}
\]

is a graph with two parts consisting of \(m\) and \(n\) vertices, in which every vertex in the first part is connected to every vertex in the second part, and there are no internal edges within either part.

The number of edges is:

\[
\boxed{|E|=mn}
\]

Each vertex in the first part has degree \(n\), while each vertex in the second part has degree \(m\).

For example, \(K_{2,3}\) has:

- First part: \(u_1,u_2\).
- Second part: \(v_1,v_2,v_3\).
- Six edges: \(u_i v_j\) with \(i\in\{1,2\}\), \(j\in\{1,2,3\}\).

Graph \(K_{m,n}\) is bipartite by definition. If \(m,n\ge2\), the graph has a 4-edge cycle. If \(m=1\) or \(n=1\), the graph is a star and has no cycles.

Any bipartite graph is a subgraph of a complete bipartite graph \(K_{m,n}\) on the same two parts: it may miss some cross edges, yet cannot add edges inside a single part.

## 6. Recognition via adjacency matrix

For an undirected graph with a fixed vertex ordering, the **adjacency matrix** \(A\) is defined as:

\[
A_{ij}=
\begin{cases}
1,&\text{if there is an edge connecting }v_i\text{ and }v_j\\
0,&\text{if there is no edge}
\end{cases}
\]

If a bipartite graph has partition \(V_0,V_1\), we order the vertices so that vertices in part 0 come first and part 1 come second. Then the adjacency matrix has block form:

\[
\boxed{
A=
\begin{bmatrix}
0&B\\
B^T&0
\end{bmatrix}
}
\]

where:

- The 0 block in the top-left corner indicates no edges among vertices of \(V_0\).
- The 0 block in the bottom-right corner indicates no edges among vertices of \(V_1\).
- \(B\) describes edges connecting from \(V_0\) to \(V_1\).
- \(B^T\) appears because an undirected graph has a symmetric adjacency matrix.

Therefore, an undirected graph is bipartite if and only if its adjacency matrix's rows and columns can be simultaneously permuted to bring the matrix into the block form above.

The matrix criterion is useful when representing graphs using linear algebra. However, to find the vertex ordering that creates the block form, we still need to determine the two parts, usually via BFS or DFS.

## 7. Testing bipartiteness with BFS

BFS (Breadth-First Search) traverses a graph layer by layer in distance. We can use two colors to check every edge.

### 7.1. Idea

- Initialize all vertices in an uncolored state.
- Pick an uncolored vertex as root, assign color 0.
- Run BFS from that vertex.
- For each edge \(u-v\):
  - If \(v\) is uncolored, assign the opposite color from \(u\).
  - If \(v\) is already colored the same color as \(u\), detect a conflict and conclude not bipartite.
- Continue with another uncolored vertex to handle all connected components.
- If there are no conflicts, the assigned colors form a bipartite partition.

### 7.2. Pseudocode

~~~text
isBipartite(G):
    for each vertex v in V:
        color[v] = UNCOLORED

    for each vertex s in V:
        if color[s] == UNCOLORED:
            color[s] = 0
            queue = [s]

            while queue is not empty:
                u = queue.pop_front()

                for each v in Adj[u]:
                    if color[v] == UNCOLORED:
                        color[v] = 1 - color[u]
                        queue.push_back(v)
                    else if color[v] == color[u]:
                        return false

    return true
~~~

After the algorithm returns true, the sets:

\[
V_0=\{v\mid color[v]=0\},\qquad
V_1=\{v\mid color[v]=1\}
\]

form a bipartite partition.

### 7.3. Proof of correctness

**If the algorithm returns true:** Whenever an edge \(u-v\) is encountered, if \(v\) is uncolored then it is assigned color \(1-color[u]\). If already colored, the algorithm only continues when the color of \(v\) differs from the color of \(u\). Thus no edge connects two vertices of the same color. The coloring forms a bipartite partition.

**If the graph is bipartite:** In each component, choose root \(s\). Every path from \(s\) to a vertex ends in the part determined by the parity of the path length, because every edge always switches parts. Thus the shortest distance from \(s\) also has the corresponding parity. BFS coloring by distance layers can never encounter an edge with two endpoints of the same color. Therefore the algorithm does not return false.

Hence the algorithm returns true if and only if the graph is bipartite.

### 7.4. Complexity

With an adjacency list representation:

- Each vertex is enqueued at most once.
- Each undirected edge is checked at most twice, once from each endpoint.

Therefore:

\[
\boxed{T(|V|,|E|)=O(|V|+|E|)}
\]

The color array, queue, and traversal state require:

\[
\boxed{S(|V|)=O(|V|)}
\]

excluding the memory to store the graph.

If an adjacency matrix is used, traversing the neighbors of a vertex requires scanning an entire row, so the time can be \(O(|V|^2)\).

## 8. Testing with DFS

DFS (Depth-First Search) can also test whether a graph is bipartite by coloring recursively or with a stack.

For each uncolored vertex:

1. Assign color 0 and start DFS.
2. For each uncolored neighbor, assign the opposite color from the current vertex and continue DFS.
3. If an already-colored neighbor with the same color is encountered, conclude not bipartite.
4. If all components are traversed without conflict, conclude bipartite.

Pseudocode:

~~~text
dfsColor(u):
    for each v in Adj[u]:
        if color[v] == UNCOLORED:
            color[v] = 1 - color[u]
            if not dfsColor(v):
                return false
        else if color[v] == color[u]:
            return false

    return true

isBipartite(G):
    set every color to UNCOLORED

    for each vertex s in V:
        if color[s] == UNCOLORED:
            color[s] = 0
            if not dfsColor(s):
                return false

    return true
~~~

DFS and BFS have the same complexity \(O(|V|+|E|)\) with adjacency lists. BFS is usually more convenient when wanting to explicitly use distance layers; DFS is convenient if the system already has a stack-based or recursive traversal mechanism.

## 9. Detecting and outputting an odd cycle

When BFS/DFS encounters an edge \(\{u,v\}\) whose two endpoints have the same color, we can use the traversal tree to recover an odd cycle as a certificate.

In the BFS tree of the component:

- Find the lowest common ancestor \(w\) of \(u\) and \(v\).
- Take the tree path from \(u\) up to \(w\), then from \(w\) down to \(v\).
- Add edge \(\{v,u\}\) to close it.

Because \(u,v\) have the same color, the tree path between them has even length. Adding one edge produces an odd cycle.

An algorithm can store a parent array for each vertex when assigning colors. When a conflict is detected, trace back the parent chains of the two edge endpoints to find the common ancestor and construct the cycle. Outputting the cycle is unnecessary if only a yes/no answer is needed, yet very useful when explaining why a graph is not bipartite.

A short certificate for the result:

- **Bipartite graph:** provide the two sets \(V_0,V_1\) or a valid 2-coloring.
- **Non-bipartite graph:** provide an odd cycle.

Both forms of certificates can be verified directly from the vertex and edge lists.

## 10. Important properties

### 10.1. Every subgraph of a bipartite graph is bipartite

If \(G\) has partition \((V_0,V_1)\), when deleting some vertices or edges, the remainder still has no internal edges within either part. Therefore every subgraph of \(G\) remains bipartite, with the correspondingly restricted partition.

### 10.2. The disjoint union of bipartite graphs is bipartite

If every connected component is bipartite, we can color each component independently. Therefore a disconnected graph is bipartite if and only if all of its connected components are bipartite.

### 10.3. Trees and forests are bipartite

Trees contain no cycles and hence cannot have odd cycles. A forest is a disjoint union of trees, so both trees and forests are bipartite.

### 10.4. Every cycle in a bipartite graph is even

When traversing a cycle, the part of the vertices must alternate. To return to the starting part, the number of edges must be even.

The converse is also true: if every cycle has even length, the graph contains no odd cycles and is therefore bipartite.

### 10.5. A bipartite graph is not necessarily a complete bipartite graph

A bipartite graph only requires edges to lie between the two parts. It is not required to have all cross edges. \(K_{m,n}\) is the special case with all cross edges present.

### 10.6. Partitions may not be unique

For a connected component with at least one vertex, once a 2-coloring is determined, swapping the two colors globally still produces a valid coloring. Within one connected component, the two parts are uniquely determined up to renaming the two parts. For a disconnected graph, colors can be swapped independently in each component.

## 11. Applications in assignment and matching

Bipartite graphs naturally arise when there are two types of objects and edges represent compatibility relationships between them.

Examples:

- One side is employees, the other side is work shifts.
- One side is machines, the other side is tasks.
- One side is students, the other side is project topics.
- One side is buyers, the other side is items.
- One side is variables, the other side is constraints or resources.

If edges represent possible assignments, a **matching** is a set of edges in which no two edges share a vertex. Each vertex is matched with at most one vertex on the opposite side.

The objective can be finding a maximum matching, or a matching covering all vertices on one side.

### 11.1. Assignment example

Suppose there are three employees \(A,B,C\) and three jobs \(X,Y,Z\). Edges represent jobs that each employee can perform:

\[
E=\{AX,AY,BY,CY,CZ\}
\]

The graph has two parts:

\[
L=\{A,B,C\},\qquad R=\{X,Y,Z\}
\]

A matching is:

\[
M=\{AX,BY,CZ\}
\]

Each employee is assigned exactly one job and each job is assigned to only one employee. Without edge \(CZ\), a matching cannot be used to assign all three jobs.

### 11.2. Hall's theorem

For a finite bipartite graph \(G=(L\cup R,E)\), there exists a matching that matches every vertex in \(L\) if and only if:

\[
\boxed{
|N(S)|\ge|S|
\quad\text{for all }S\subseteq L
}
\]

where \(N(S)\) is the set of vertices in \(R\) adjacent to at least one vertex in \(S\).

Meaning: any group \(S\) of employees must have at least \(|S|\) jobs they can take. If three employees can only perform two shared jobs, all three cannot be given separate assignments.

Hall's theorem is a criterion for perfect/complete-side matching after a bipartite graph model is already formed. It differs from the bipartiteness recognition criterion: a graph can be bipartite yet still lack a matching covering an entire side.

## 12. Distinguishing bipartite graphs from similar concepts

| Concept | Condition | Relationship to bipartite graphs |
|---|---|---|
| Bipartite graph | Has a vertex partition into two sets, all edges cross between them | Main definition |
| 2-colorable graph | Two ends of every edge have different colors | Equivalent |
| Odd-cycle-free graph | No cycle of odd length exists | Equivalent |
| Triangle-free graph | No cycle of length 3 | Not sufficient |
| Complete bipartite graph \(K_{m,n}\) | Has all edges between the two parts | Special case |
| Connected graph | Has a path between every pair of vertices | Does not determine bipartiteness |
| Matching | Set of pairwise vertex-disjoint edges | A structure that can be sought on bipartite graphs |

For example, cycle \(C_5\) is triangle-free yet still not bipartite. Therefore checking for triangles cannot replace checking for odd cycles.

A connected graph can be bipartite, like a path or tree; or non-bipartite, like a triangle. The number of connected components is not a recognition criterion.

## 13. Procedure for recognizing a bipartite graph

When given a graph \(G=(V,E)\), choose one of the following methods:

**Method 1 — Find a partition directly**

- Propose two sets \(V_0,V_1\).
- Check that they are disjoint and their union equals \(V\).
- Check that every edge goes from one set to the other.

This method is suitable when the graph is small or a partition is already suggested.

**Method 2 — Two-coloring**

- Pick a root vertex.
- Color alternatingly along edges.
- Continue across all components.
- If an edge connects two vertices of the same color, conclude not bipartite.

This method is suitable for intuitive presentation and is the basis for BFS/DFS.

**Method 3 — Check for odd cycles**

- If an odd cycle is found, conclude not bipartite.
- If proved that no odd cycles exist, conclude bipartite.

This is the strongest mathematical criterion, yet enumerating all cycles is not an efficient way to implement.

**Method 4 — Use BFS or DFS**

- Run the coloring algorithm across all connected components.
- Return false when an edge connects two vertices of the same color.
- If traversal completes with no conflicts, return true.

This is the practical method, with linear complexity \(O(|V|+|E|)\) using adjacency lists.

**Method 5 — Check adjacency matrix block form**

- Order vertices according to the two parts.
- Check that the two diagonal blocks are 0.
- This method is useful when graphs are processed using matrices or linear algebra.

## 14. Common mistakes

1. **Confusing two parts with two connected components:** the two parts are two sets in a vertex partition, whereas connected components are parts of the graph reachable within themselves.
2. **Checking only for triangles:** a graph can be triangle-free yet still have odd cycles of length 5, 7, or more.
3. **Thinking even cycles make a graph non-bipartite:** an even cycle can always be 2-colored alternatingly.
4. **Skipping disconnected components:** BFS/DFS must start from every uncolored vertex, not just from a single root vertex.
5. **Forgetting isolated vertices:** an isolated vertex can be placed in either part without breaking the partition.
6. **Confusing bipartite graphs with complete bipartite graphs:** not all cross edges need to exist.
7. **Thinking a bipartite graph always has a perfect matching:** Hall's theorem requires a neighborhood condition on every subset of one side.
8. **Not distinguishing criterion from algorithm:** "no odd cycles" is a mathematical characterization; BFS/DFS is an efficient checking method.
9. **Using one color for the root of every component without checking structure:** color 0 can be chosen for each root, because each component is colored independently.
10. **Concluding from an incomplete trial coloring:** one may conclude bipartite only after checking every edge and every component.

## 15. Self-check exercises

**Exercise 1.** Is the cycle graph \(C_6\) a bipartite graph? Provide a partition.

**Answer:** Yes. If the vertices in order are \(v_1,\ldots,v_6\), choose:

\[
V_0=\{v_1,v_3,v_5\},\qquad
V_1=\{v_2,v_4,v_6\}
\]

Every edge connects the two sets.

**Exercise 2.** Why is the cycle \(C_7\) not a bipartite graph?

**Answer:** \(C_7\) is an odd cycle. In a cycle, colors must alternate; after an odd number of edges we return to the starting vertex with the opposite color, creating a contradiction.

**Exercise 3.** Is a forest a bipartite graph?

**Answer:** Yes. A forest has no cycles, so it has no odd cycles. It can be colored by parity of distance from each tree's root.

**Exercise 4.** If BFS encounters an edge connecting two vertices of the same color, what does that prove?

**Answer:** The graph is not bipartite. The conflicting edge together with the BFS-tree path between its two endpoints creates an odd cycle.

**Exercise 5.** How many edges does \(K_{3,4}\) have and what is the degree of each vertex on each side?

**Answer:** There are \(3\cdot4=12\) edges. Each vertex on the 3-vertex side has degree 4; each vertex on the 4-vertex side has degree 3.

**Exercise 6.** Does a bipartite graph necessarily have a matching covering every vertex on the left side?

**Answer:** No. Hall's condition is required: for every \(S\subseteq L\), the number of neighbors \(|N(S)|\) must be at least \(|S|\).

## Conclusion

A bipartite graph is a graph whose vertex set can be partitioned into two disjoint sets such that every edge crosses between the two parts. This definition is equivalent to 2-colorability and to the condition of containing no odd cycles:

\[
\boxed{
G\text{ is bipartite}
\iff
G\text{ is 2-colorable}
\iff
G\text{ has no odd cycles}
}
\]

BFS and DFS test this property in \(O(|V|+|E|)\) time with adjacency lists, while also producing a partition when the graph is valid. The adjacency matrix has a block form according to the two parts, and prominent applications include modeling relationships between two types of objects, assignment, and matching problems.

When solving a problem, check all connected components, distinguish odd cycles from triangles, and distinguish bipartiteness from having a complete matching. These conditions help turn a network model into a clear mathematical argument and select the right algorithm.
