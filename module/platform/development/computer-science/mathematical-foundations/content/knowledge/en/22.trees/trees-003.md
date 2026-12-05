# Uniqueness of paths in a tree

A tree is an important graph structure because between any two vertices there is always a unique simple path. This property makes trees different from general graphs: given a starting point and an ending point, we do not have to choose among multiple different simple routes. Path uniqueness also helps define parent–child relationships in rooted trees, construct file paths in file systems, and reconstruct paths in data structures.

To understand and use this property, one needs to distinguish paths from walks that repeat vertices, prove both existence and uniqueness, and know the consequences of adding or removing an edge. This lesson focuses on why a tree has only one simple path between two vertices and how to apply that in proofs, modeling, and algorithms.

This lesson belongs to the **Trees** chapter of the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module. The module builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; learners practice reasoning about correctness, analyzing algorithm growth, and modeling problems using mathematical notation and structures.

After this lesson, learners can:

- Distinguish walks, simple paths, and cycles in graphs.
- State the definition of a tree using connectivity and acyclicity.
- Prove that a simple path exists between any two vertices of a tree.
- Prove that the simple path is unique by contradiction.
- Recognize the relationship between path uniqueness, connectivity, and acyclicity.
- Explain why every edge of a tree is a bridge and why adding a new edge creates a unique cycle.
- Apply uniqueness to determine parents, ancestors, descendants, and paths in rooted trees.
- Reconstruct paths using BFS or DFS and evaluate the execution cost.

## 1. Walks, simple paths, and cycles

Before stating uniqueness, we need to standardize the terminology for sequences of vertices and edges in an undirected graph.

Given a graph \(G=(V,E)\). A **walk** from \(u\) to \(v\) is a sequence:

\[
v_0,e_1,v_1,e_2,\ldots,e_k,v_k
\]

where \(v_0=u\), \(v_k=v\), and edge \(e_i\) connects \(v_{i-1}\) and \(v_i\). A walk may pass through a vertex or an edge multiple times.

A **simple path** is a walk that does not repeat vertices. If the vertices of the path are:

\[
v_0,v_1,\ldots,v_k,
\]

then all vertices in the sequence are distinct. The length of the path is the number of edges \(k\).

A **cycle** is a closed walk that starts and ends at the same vertex, without repeating other vertices besides the start/end vertex by the convention for simple cycles. In a simple graph, a cycle has at least three edges.

### 1.1. Why distinguish walks from simple paths?

Consider an edge connecting \(A\) and \(B\). We have the walk:

\[
A,B,A,B
\]

but this walk repeats vertices \(A\) and \(B\), so it is not a simple path.

In a tree, between two vertices there is a unique simple path. However, if walks are allowed to repeat edges, infinitely many walks can be created by going back and forth along an edge before continuing. Therefore, the statement "unique path" in the tree theorem always refers to a **simple path**.

### 1.2. Connected graphs

An undirected graph is called **connected** if for every pair of vertices \(u,v\), there exists a path from \(u\) to \(v\).

If a graph is connected, a walk connecting \(u\) and \(v\) can always be shortened into a simple path by removing repeated loop segments. Thus, in a finite graph, connectivity guarantees the existence of at least one simple path between any two vertices.

### 1.3. Trees

A **tree** is a simple undirected graph that is connected and has no cycles.

- Connectivity guarantees that there is a path between every pair of vertices.
- Having no cycles guarantees that a second simple path cannot exist between the same two vertices.

Together, these two conditions create the core property of a tree.

Example:

~~~text
A --- B --- C
      |
      D
~~~

The graph above is a tree. From \(A\) to \(D\), the unique simple path is:

\[
A\to B\to D.
\]

There is no other simple route connecting those two vertices.

## 2. Theorem on path uniqueness in a tree

**Theorem.** In a tree \(T=(V,E)\), for any two vertices \(u,v\in V\), there exists a unique simple path connecting \(u\) and \(v\).

The theorem has two separate parts:

1. **Existence:** there is at least one simple path from \(u\) to \(v\).
2. **Uniqueness:** there cannot be two different simple paths from \(u\) to \(v\).

One should not prove only one of the two parts. Connectivity of the tree gives existence; acyclicity gives uniqueness.

### 2.1. Proof of existence

Because \(T\) is connected, for any \(u,v\in V\), there is a walk connecting \(u\) and \(v\).

If that walk repeats a vertex, we can remove the segment going from the first occurrence to the next occurrence of that vertex. Removing the repeated segment preserves the starting and ending points.

Repeat the operation until no vertex appears twice. Because the graph is finite, the process terminates and yields a simple path from \(u\) to \(v\).

Therefore, between any two vertices of a tree there always exists at least one simple path.

### 2.2. Proof of uniqueness by contradiction

Suppose there exist two different simple paths from \(u\) to \(v\), called \(P\) and \(Q\).

Both paths start at \(u\). Following them from \(u\), we find the last common vertex before they diverge into two different branches; call that vertex \(x\).

Because both paths end at \(v\), after diverging they must meet again at least at \(v\). Choose \(y\) to be the first vertex where the segment of \(P\) after \(x\) meets path \(Q\) again.

Then:

- The segment from \(x\) to \(y\) on \(P\) and the segment from \(x\) to \(y\) on \(Q\) have different first edges.
- The two segments have no internal vertices in common; otherwise, they would have met earlier at a vertex before \(y\).
- Combining the first segment with the second segment traversed in reverse forms a cycle.

Thus, the graph contains a cycle. This contradicts the assumption that \(T\) is an acyclic tree.

Therefore, there cannot be two different simple paths between \(u\) and \(v\). The simple path is unique.

### 2.3. Conclusion from the two parts of the proof

We have proved:

- Connectivity produces at least one simple path.
- Acyclicity rules out the possibility of a second simple path.

Thus, between any two vertices in a tree there is a unique simple path.

## 3. Another view: two different paths create a cycle

One can understand the uniqueness part of the theorem by observing two different routes.

Suppose from \(u\) to \(v\) there are two simple paths:

~~~text
       a ----- b
      /         \
u ---             --- v
      \         /
       c ----- d
~~~

When two routes diverge from a common vertex and later meet again, we can follow the first route to the meeting point, and then go back along the second route to return to the divergence point. The two segments form a cycle.

This is a cycle. Because a tree contains no cycles, two such simple routes cannot coexist.

This argument also tells us that in any connected graph:

- If there are two different simple paths between a pair of vertices, the graph has a cycle.
- If the graph has no cycles, there cannot be two different simple paths between the same pair of vertices.

Combined with connectivity, we obtain an equivalent definition of a tree.

## 4. Equivalent characterization of a tree

For a finite, non-empty undirected graph \(G\), the following statements are equivalent:

1. \(G\) is connected and has no cycles.
2. Between each pair of distinct vertices there is a unique simple path.
3. \(G\) is connected and has \(|V|-1\) edges.
4. \(G\) has no cycles and has \(|V|-1\) edges.

In this lesson, we focus on the relationship between (1) and (2). The two edge-count criteria are useful equivalent characterizations when checking whether a structure is a tree.

### 4.1. Tree implies a unique simple path

This is the theorem already proved:

- Connectivity gives existence.
- Acyclicity gives uniqueness.

### 4.2. Uniqueness implies a tree

Suppose between every pair of distinct vertices of \(G\) there is a unique simple path.

- Because there is a path between every pair of vertices, \(G\) is connected.
- If \(G\) has a cycle, choose two different vertices on the cycle. The two directions around the cycle create two different simple paths between those two vertices, contradicting the assumption.

Hence \(G\) has no cycles. Thus \(G\) is a tree.

### 4.3. Note on a one-vertex graph

If \(G\) has only one vertex and no edges, the condition "between every pair of distinct vertices there is a unique simple path" holds vacuously because there is no pair of distinct vertices to check.

This graph is connected by convention and has no cycles, so it is a tree. When stating the unique-path criterion, remember this boundary case.

## 5. Every edge of a tree is a bridge

An edge \(e\) of a connected graph is called a **bridge** if deleting that edge causes the graph to lose connectivity.

**Corollary.** Every edge of a tree is a bridge.

### 5.1. Proof

Take an edge \(e=\{u,v\}\) in a tree \(T\).

Suppose deleting \(e\) leaves the graph connected. Then, in the remaining graph there exists a path from \(u\) to \(v\) not using \(e\).

However, before deletion, edge \(e\) itself is a direct simple path from \(u\) to \(v\). We have two different simple paths:

- The path consisting solely of edge \(e\).
- The path from \(u\) to \(v\) in the graph with \(e\) deleted.

This contradicts path uniqueness in a tree. Therefore deleting \(e\) must cause the graph to lose connectivity; \(e\) is a bridge.

### 5.2. Consequence of deleting an edge

If a tree has \(n\) vertices and any edge is deleted:

- The number of vertices remains \(n\).
- The number of edges decreases by 1.
- The graph splits into exactly two connected components.

To see that the graph splits into exactly two components, consider any vertex \(x\). The unique simple path from \(x\) to \(u\) either does not use \(e\), in which case \(x\) is still connected to \(u\); or uses \(e\), in which case the segment from \(x\) to \(v\) of the path does not use \(e\), so \(x\) is still connected to \(v\). Thus every vertex remains connected to \(u\) or \(v\). Vertices \(u,v\) are no longer connected to each other after deleting \(e\), so there are exactly two connected components.

## 6. Adding a new edge creates a unique cycle

A converse corollary is also very useful.

**Theorem.** If a new edge is added connecting two distinct non-adjacent vertices \(u,v\) of a tree \(T\), the resulting graph has a unique simple cycle.

### 6.1. Proof

Before adding the edge, in the tree there is a unique simple path from \(u\) to \(v\), call it \(P\).

Add the new edge \(e=\{u,v\}\). Combining \(e\) with path \(P\) forms a cycle.

We prove this is the unique cycle. If there were another cycle, that cycle would also have to use the new edge \(e\), because the original graph had no cycles. Removing edge \(e\) from that cycle would yield another simple path from \(u\) to \(v\) in the original tree.

This contradicts path uniqueness in a tree. Thus there is a unique cycle.

### 6.2. Application to data validation

Suppose an initial structure is a tree representing a hierarchical relationship. If a link is added between two nodes that already have a path connecting them, a cycle is created.

That may be an error if the structure must always remain a tree. If the application needs to represent additional links, the updated structure must be treated as a general graph rather than a tree.

## 7. Unique paths in rooted trees

A **rooted tree** is a tree in which one vertex is chosen as the root \(r\). Path uniqueness allows defining hierarchical relationships.

For each vertex \(v\ne r\), the simple path from the root \(r\) to \(v\) is unique. The vertex immediately preceding \(v\) on that path is called the **parent** of \(v\).

Subsequent vertices farther from the root can be children, grandchildren, or descendants of a vertex.

### 7.1. Every non-root vertex has a unique parent

Because the simple path from \(r\) to \(v\) is unique, the vertex immediately before \(v\) on the path is also uniquely determined. Therefore, every non-root vertex has a unique parent.

If a vertex \(v\) had two different parents \(p_1,p_2\), we would have two paths from the root to \(v\) ending through two different vertices. This contradicts the uniqueness of the path from the root to \(v\).

The root has no parent by definition.

### 7.2. Ancestors and descendants

A vertex \(a\) is an **ancestor** of \(v\) if \(a\) appears on the unique path from the root to \(v\). Vertex \(v\) is a **descendant** of \(a\).

Usually, a vertex is considered an ancestor of itself if the definition allows a reflexive relation; in many contexts, "proper ancestor" excludes the vertex itself. When using the terminology, one should state the convention clearly.

### 7.3. Path between two vertices via the lowest common ancestor

In a rooted tree, the path between two vertices \(u,v\) is unique. This path can be described using their **lowest common ancestor** (LCA).

The LCA is the common ancestor farthest from the root. Let \(w=\operatorname{LCA}(u,v)\); the path from \(u\) to \(v\) consists of:

1. Going up from \(u\) through parents to \(w\).
2. Going down from \(w\) through children along the path to \(v\).

The two segments combine to form the unique simple path between \(u\) and \(v\).

Example:

~~~text
          R
        /   \
       A     B
      / \     \
     C   D     E
        /
       F
~~~

The path from \(F\) to \(E\) is:

\[
F\to D\to A\to R\to B\to E.
\]

The LCA of \(F\) and \(E\) is \(R\). There is no other simple route connecting these two vertices.

## 8. Unique paths and distances in trees

In an unweighted graph, the distance \(d(u,v)\) is the number of edges on a shortest path from \(u\) to \(v\).

In a tree, there is only one simple path between two vertices, so the distance is simply the number of edges on that unique path.

If the tree is rooted and vertex depths are known, where:

\[
\operatorname{depth}(x)
\]

is the number of edges from the root to \(x\), and \(w=\operatorname{LCA}(u,v)\), then:

\[
\boxed{
d(u,v)=
\operatorname{depth}(u)+\operatorname{depth}(v)
-2\operatorname{depth}(w).
}
\]

### 8.1. Explaining the distance formula

The path from \(u\) to \(v\) goes up from \(u\) to \(w\), then down from \(w\) to \(v\).

The number of edges from \(u\) up to \(w\) is:

\[
\operatorname{depth}(u)-\operatorname{depth}(w).
\]

The number of edges from \(w\) down to \(v\) is:

\[
\operatorname{depth}(v)-\operatorname{depth}(w).
\]

Adding the two segments:

\[
\begin{aligned}
d(u,v)
&=\operatorname{depth}(u)-\operatorname{depth}(w)\\
&\quad+\operatorname{depth}(v)-\operatorname{depth}(w)\\
&=\operatorname{depth}(u)+\operatorname{depth}(v)
-2\operatorname{depth}(w).
\end{aligned}
\]

The formula holds because the two segments meet only at \(w\); if there were another common vertex, \(w\) would not be the lowest common ancestor.

## 9. Finding the unique path using BFS or DFS

Given two vertices \(s,t\) in a tree, the unique path can be found using breadth-first search (BFS) or depth-first search (DFS).

Idea:

1. Start from \(s\).
2. Traverse adjacent vertices and record the vertex from which each was reached.
3. Stop when \(t\) has been visited.
4. Backtrack along the parent map from \(t\) to \(s\).
5. Reverse the resulting sequence to obtain the path from \(s\) to \(t\).

Because a tree has only one simple path between two vertices, the parent map built from a single traversal determines that exact path.

### 9.1. Pseudocode

~~~text
findPath(tree, source, target):
    parent = map with every vertex marked UNVISITED
    parent[source] = NONE
    queue = [source]

    while queue is not empty:
        u = removeFront(queue)

        if u == target:
            break

        for each neighbor v of u:
            if parent[v] == UNVISITED:
                parent[v] = u
                addBack(queue, v)

    if parent[target] == UNVISITED:
        return NO_PATH

    path = empty list
    current = target

    while current != NONE:
        append current to path
        current = parent[current]

    reverse(path)
    return path
~~~

With a tree, if source and target belong to the same tree, NO_PATH does not occur. The pseudocode retains this check so it can be reused for general graphs.

### 9.2. Python implementation

~~~python
from collections import deque


def find_tree_path(adjacency, source, target):
    parent = {source: None}
    queue = deque([source])

    while queue:
        current = queue.popleft()

        if current == target:
            break

        for neighbor in adjacency[current]:
            if neighbor not in parent:
                parent[neighbor] = current
                queue.append(neighbor)

    if target not in parent:
        return None

    path = []
    current = target

    while current is not None:
        path.append(current)
        current = parent[current]

    path.reverse()
    return path


tree = {
    "R": ["A", "B"],
    "A": ["R", "C", "D"],
    "B": ["R", "E"],
    "C": ["A"],
    "D": ["A", "F"],
    "E": ["B"],
    "F": ["D"],
}

print(find_tree_path(tree, "F", "E"))
~~~

Output:

~~~text
['F', 'D', 'A', 'R', 'B', 'E']
~~~

The adjacency list in the example stores edges in both directions because a tree is an undirected graph. If the input structure is a rooted tree storing only child lists, parent information must be added or traversal must follow the appropriate direction.

### 9.3. Complexity

BFS or DFS on a graph using an adjacency list takes time:

\[
O(|V|+|E|).
\]

For a tree with \(n\) vertices, the number of edges is \(n-1\), so:

\[
O(n+(n-1))=O(n).
\]

Auxiliary memory for the queue/stack and parent map in the worst case is also \(O(n)\). If only the final path is needed, the result list has an additional \(O(\ell)\) elements, where \(\ell\) is the number of edges on the path.

## 10. How does path uniqueness help in computer science?

### 10.1. File systems

Directories and files can be modeled as a rooted tree. If every item (except the root) has a unique parent directory, the path from the root directory to a file is unique.

For example, the path:

~~~text
/
└── home
    └── student
        └── notes
            └── graph.md
~~~

gives the unique sequence of directories to traverse to reach graph.md, under a directory-tree model without additional links.

Some file systems support hard links or symbolic links, in which case the model may no longer be a pure tree. One should not apply tree path uniqueness to a structure with additional links without checking first.

### 10.2. Syntax trees and hierarchical structures

In a syntax tree, each node (except the root) has one parent node. The path from the root to a node uniquely determines the hierarchical context of that node.

Uniqueness helps algorithms find ancestor nodes, compute depth, traverse trees, and determine containment relations.

### 10.3. Tree-structured networks

If a physical network has a tree structure, between any two devices there is always a unique simple route. When an edge fails, the network splits into two parts, because that edge is a bridge.

This characteristic helps predict the affected region, but also shows that a tree network has no backup route between two regions. If fault tolerance is needed, designers may add connections; then the structure is no longer a tree and cycles may appear.

### 10.4. Spanning trees of a graph

A connected graph can have many different spanning trees. Each spanning tree keeps all vertices but selects an edge set sufficient for connectivity and acyclicity.

Within a specific spanning tree, between two vertices there is a unique simple path. Two different spanning trees of the same graph may produce different paths. Therefore, uniqueness holds within each tree, which does not mean the original graph has only one route.

## 11. Common confusions

**Confusing walks with simple paths.** A walk is allowed to repeat vertices and edges; a simple path does not repeat vertices. Uniqueness in a tree refers to simple paths.

**Proving only existence.** Connectivity guarantees there is a path, but does not by itself guarantee there is only one path. Acyclicity must be used to prove uniqueness.

**Proving only acyclicity.** A graph with no cycles may consist of multiple disjoint components. Connectivity is also needed to guarantee a path exists between every pair of vertices.

**Thinking two different paths do not necessarily form a cycle.** For two different simple paths connecting two vertices, the segments between their divergence point and their first meeting point form a cycle.

**Saying every walk in a tree is unique.** If moving back and forth on an edge is allowed, there are infinitely many walks. Only the simple path between two vertices is unique.

**Confusing a unique path with a unique shortest path in an arbitrary graph.** A graph can have a unique shortest path while still having many other longer simple paths. In a tree, the unique simple path is also the unique simple route.

**Forgetting that every non-root vertex has a unique parent.** This comes from the unique path from the root to the vertex. If a node has two parents in a hierarchy model, the structure may be a directed graph or a DAG rather than an ordinary rooted tree.

**Applying LCA when no root exists.** Ancestor and LCA concepts require choosing a root. An unrooted undirected tree still has unique paths, but does not yet have a fixed parent–child relation.

**Assuming adding a new edge still preserves the tree.** Adding an edge connecting two vertices already in the same tree creates a unique cycle.

**Assuming deleting an edge only removes a local connection.** Every edge in a tree is a bridge; deleting any edge splits the tree into two components.

**Applying uniqueness to graphs that already have extra links.** A file system with symbolic links or a network with redundant routes may contain multiple simple paths. One must check the actual structure before applying tree theorems.

## 12. Self-check exercises

**Exercise 1 — Stating the theorem.** State the two parts that must be proved to establish that between any two vertices of a tree there is a unique simple path.

**Exercise 2 — Distinguishing concepts.** Is the sequence \(A,B,A,C\) a simple path? Can it be a walk? Give reasons.

**Exercise 3 — Choosing conditions.** Why is connectivity alone not enough to conclude that a simple path is unique?

**Exercise 4 — Proof by contradiction.** Suppose there are two different simple paths between \(u\) and \(v\). Explain how to form a cycle from those two paths.

**Exercise 5 — Checking a tree.** A connected undirected graph has a cycle. Can it be a tree? Why?

**Exercise 6 — Bridge edges.** Prove that deleting any edge of a tree causes the graph to lose connectivity.

**Exercise 7 — Adding an edge.** A new edge connecting two distinct non-adjacent vertices \(u,v\) of a tree is added. How many new simple cycles are created? Explain.

**Exercise 8 — Rooted trees.** Why does every non-root vertex have a unique parent?

**Exercise 9 — Computing distance.** In a rooted tree, the depth of \(u\) is 5, the depth of \(v\) is 4, and the depth of their LCA is 2. Compute the distance between \(u\) and \(v\).

**Exercise 10 — Reconstructing a path.** Given a tree with edges \(RA, RB, AC, AD, BE, DF\). Write the simple path from \(F\) to \(E\).

**Exercise 11 — Algorithms.** When using BFS to find a path in a tree, why is storing only the parent of each visited vertex enough to reconstruct the path from source to target?

**Exercise 12 — Distinguishing trees and general graphs.** A graph has a unique shortest path between two vertices \(u,v\), but also has another longer simple path. Can that graph be a tree? Explain.

**Suggested answers:**

1. Prove that at least one simple path exists and prove that two different simple paths cannot exist.
2. The sequence repeats \(A\), so it is not a simple path. It can be a walk if edges \(AB,BA,AC\) all exist.
3. A connected graph may contain a cycle; two vertices on the cycle can be connected by two different arcs of the cycle.
4. Find the common divergence point \(x\), then the first re-meeting point \(y\). The two segments from \(x\) to \(y\) share no internal vertices; combining them creates a cycle.
5. No. A tree must be connected and have no cycles.
6. If deleting edge \(uv\) still left a path connecting \(u,v\), that path together with edge \(uv\) would form a cycle, contradicting the definition of a tree.
7. Exactly one simple cycle: the new edge combined with the old unique simple path between \(u,v\). Every new cycle must contain the new edge.
8. The path from the root to the vertex is unique, so the vertex immediately before it on the path is also unique.
9. \(d(u,v)=5+4-2\cdot2=5\) edges.
10. \(F\to D\to A\to R\to B\to E\).
11. The parent array records the edge the algorithm first used to discover each vertex. Backtracking from the target through parents follows the search tree back to the source; in the original tree, that simple route is unique.
12. It cannot be a tree. In a tree there is only one simple path between two vertices, so an additional longer simple path cannot exist.

## 13. Learning conclusion

In a tree, between any two vertices there is a unique simple path. Connectivity ensures the path exists; acyclicity ensures that path cannot have another simple version. This is a property that is both a consequence of the tree definition and usable as an equivalent criterion to identify a tree.

Uniqueness entails several consequences: every edge is a bridge, adding a new edge between two vertices of a tree creates a unique cycle, and in a rooted tree every non-root vertex has a unique parent. It also allows uniquely determining the path between two nodes, computing distances via the lowest common ancestor, and reconstructing paths with BFS or DFS.

When applying this, one must clearly check whether the structure under consideration is truly a tree or already has extra links creating cycles. One must also distinguish simple paths from walks that may repeat edges. Mastering those two points helps use the theorem accurately in proofs, algorithms, and modeling hierarchical structures.
