# Disconnected vertices and outer loops covering the entire graph

A single DFS or BFS traversal starting from one vertex can only reach vertices that have a path from the starting vertex along the direction of the edges being considered. For a disconnected undirected graph, vertices lying in other components will not be visited. Therefore, to process the entire graph, we need to combine the traversal procedure with an outer loop: iterating through every vertex in turn and starting a new traversal when encountering an unvisited vertex.

This organization forms a **traversal forest**: each traversal starts from a new root vertex and produces a tree spanning the portion of the graph reachable from that root. For an undirected graph, each tree in the forest corresponds precisely to one connected component. Isolated vertices are also handled: each such vertex forms a tree with only one vertex and no edges.

In the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, we evaluate algorithms through correctness, time, memory, asymptotic notation, loops, recurrence relations, lower bounds, parallel algorithms, I/O cost, and empirical measurement. This lesson belongs to the **Graphs and Representations** chapter; the focus is on distinguishing a single-source traversal from covering every vertex, constructing a DFS/BFS forest, and analyzing cost in terms of the number of vertices and the number of edges.

After this lesson, you can:

- Explain why a single DFS or BFS pass may miss vertices in other components.
- Identify connected components and isolated vertices in an undirected graph.
- Write an outer loop to start traversals from every unvisited vertex.
- Build a DFS or BFS forest and assign a component ID to each vertex.
- Prove that every vertex is visited exactly once and no component is missed.
- Analyze time complexity \(O(V+E)\) with an adjacency list and \(O(V^2)\) with an adjacency matrix.
- Distinguish connected components of an undirected graph from weak connectivity, strong connectivity, and reachability in a directed graph.
- Use a traversal forest to count components, compute size statistics, and process each component independently.

## 1. A single pass does not necessarily cover the entire graph

A graph may consist of multiple groups of vertices with no paths between them. In an undirected graph, two vertices belong to the same connected component if there exists a path connecting them. If there is no path, they belong to two different components.

Consider an undirected graph with vertex set:

\[
V=\{A,B,C,D,E,F,G,H,I,J\}
\]

and edges:

\[
E=\{AB,BC,CA,CD,EF,FG,HI\}
\]

We can visualize the structure as follows:

    Component 1        Component 2        Component 3       Component 4

        A                   E                  H                 J
       / \                  |                  |
      B---C                 F                  I
           \                |
            D               G

The graph has four components:

- \(\{A,B,C,D\}\)
- \(\{E,F,G\}\)
- \(\{H,I\}\)
- \(\{J\}\)

Vertex J has no edges connecting it to any other vertex. It is an isolated vertex and simultaneously forms a connected component of size 1.

### 1.1. What happens when calling DFS only once?

If we start DFS from A, the algorithm only visits A, B, C, and D. There is no path from A to E, F, G, H, I, or J, so those vertices remain unvisited.

Similarly, BFS from A only visits the four vertices in the first component. Replacing DFS with BFS does not solve the issue of missing other components; both only traverse the portion reachable from the source.

This is not a bug in DFS or BFS. Both algorithms are answering a specific question: which vertices can be reached from a given source? If the requirement is to cover the entire graph, the caller must add a loop over the vertex set.

### 1.2. Isolated vertices must still be visited

A vertex with no incident edges has an empty adjacency list. When DFS or BFS starts from that vertex, no neighbors are added to the stack or queue. Nevertheless, the root vertex itself is still a vertex of the graph and must be marked as visited.

If a program only stores vertices that appear in the edge list, isolated vertices can be omitted from the data right from the start. The data model needs to store the vertex set V separately, including vertices that have no edges.

### 1.3. Vertex coverage and edge coverage are two different requirements

Traversing a graph to cover all vertices means every vertex in V is visited. That does not automatically mean every edge is used as a tree edge in the traversal forest.

An edge connecting two already-visited vertices may be examined without yielding a new vertex. In an undirected graph, many edges may connect vertices belonging to the same tree, but only a subset of edges are chosen as parent-child edges of the DFS/BFS tree.

The goal of this lesson is to ensure all vertices are visited. Classifying every edge into tree edges, back edges, or other edge types is a separate DFS analysis problem.

## 2. Connected components of an undirected graph

In an undirected graph, a **connected component** is a maximal set of vertices such that every pair of vertices in the set has a path connecting them.

The word "maximal" means we cannot add an outside vertex to the set while preserving connectivity. Every vertex of the graph belongs to exactly one connected component.

The relation "there is a path connecting two vertices" is an equivalence relation:

- Reflexive: every vertex has a path of length 0 to itself.
- Symmetric: if there is a path from u to v in an undirected graph, then there is a reverse path from v to u.
- Transitive: if there is a path from u to v and from v to w, then concatenating the two paths yields a path from u to w.

Therefore, connected components partition the vertex set V into disjoint groups.

### 2.1. Connected components and isolated vertices

An isolated vertex has no incident edges. No other vertex can be reached from it, so its component consists solely of itself.

If a graph has n isolated vertices and no edges, the number of connected components is n. In the case of an empty graph, \(V=\varnothing\), there are 0 connected components.

Isolated vertices should not be ignored when counting components, counting vertices, or checking graph connectivity.

### 2.2. Connected and disconnected graphs

For a non-empty undirected graph:

- A connected graph has exactly one connected component.
- A disconnected graph has at least two components.
- Every vertex belongs to one component, including isolated vertices.

One way to check connectivity is to run DFS or BFS from any vertex and count the number of visited vertices. If the number of visited vertices equals \(|V|\), the graph is connected. If it is smaller, the graph is disconnected.

This check requires a source when the graph is non-empty. For an empty graph, connectivity may be defined by convention depending on the problem definition; in implementation, the case with no vertices should be handled separately rather than calling traversal with a nonexistent source.

## 3. Outer loop to cover all vertices

The general idea is to maintain a shared **visited** set or array for the entire process:

1. Initialize all vertices to unvisited.
2. Iterate through the vertices in V one by one.
3. If the current vertex is already visited, skip it.
4. If it is unvisited, create a new component or tree and run DFS/BFS from that vertex.
5. Continue until the outer loop has examined all of V.

The key point is that the visited array is shared across traversals. If visited is reinitialized for each source, the program may repeatedly visit already-processed vertices and fail to recognize which components have already been covered.

### 3.1. General pseudocode

    function traverse_all_vertices(G):
        for each vertex v in G.V:
            visited[v] = false

        component_count = 0
        roots = empty list

        for each vertex s in G.V:
            if not visited[s]:
                component_count = component_count + 1
                roots.append(s)
                traverse_from(s, component_count)

        return component_count, roots

    function traverse_from(s, component_id):
        ...

The **traverse_from** procedure can be DFS or BFS. It must mark a vertex before continuing to expand its neighbors, to avoid infinite loops when the graph contains cycles.

For an undirected graph, the outer loop starts exactly one traversal for each connected component. The **roots** list stores one representative vertex for each component.

### 3.2. Why must visited be marked before continuing?

Consider a triangle A-B-C-A. When running DFS from A, if the program only marks a vertex after finishing recursion on its neighbors, going from A to B, B to C, and then C back to A can cause repeated calls.

The safe approach is to mark u as visited immediately upon starting to process u. When an edge leads back to u or to a vertex currently on the stack, the visited check prevents the algorithm from expanding that vertex again.

For BFS, a vertex must be marked immediately when it is enqueued. If it is only marked when dequeued, multiple parent vertices may enqueue the same vertex, increasing duplicates and complicating parent or distance assignment.

## 4. Covering the entire graph with DFS

DFS (*Depth-First Search*) goes deep along a branch before backtracking. Combining DFS with an outer loop produces a DFS forest.

Recursive pseudocode:

    function dfs(u, component_id):
        visited[u] = true
        component[u] = component_id
        preorder.append(u)

        for each v in Adj[u]:
            if not visited[v]:
                parent[v] = u
                dfs(v, component_id)

    function dfs_forest(G):
        for each vertex v in G.V:
            visited[v] = false
            parent[v] = NONE
            component[v] = NONE

        component_count = 0
        roots = empty list
        preorder = empty list

        for each vertex s in G.V:
            if not visited[s]:
                component_count = component_count + 1
                roots.append(s)
                parent[s] = NONE
                dfs(s, component_count)

        return component_count, roots, parent, component, preorder

In each DFS call, the vertex is marked, assigned a component ID, and appended to the preorder sequence. Each unvisited neighbor becomes a child of u in the DFS tree.

### 4.1. DFS forest

A DFS tree starts from a root s and contains the vertices explored during that DFS call. When DFS finishes, every vertex reachable from s in an undirected graph has been visited.

The outer loop finds another unvisited vertex and creates a new tree. For an undirected graph, that new tree belongs to a different connected component from the previously created trees.

The collection of all DFS trees is a **DFS forest**. The forest may have:

- One tree if the graph is non-empty and connected.
- Multiple trees if the graph is disconnected.
- A single-vertex tree for each isolated vertex.
- No trees if the graph is empty.

### 4.2. DFS order can vary

Traversal order depends on the order of neighbors in the adjacency lists. If the adjacency lists are stored in a different order, the preorder and the shape of the DFS tree may differ.

However, for an undirected graph, the vertex sets belonging to each connected component do not change. If reproducible order results are desired, the adjacency lists can be sorted before traversal or a fixed vertex order can be used.

Sorting adjacency lists incurs extra cost and is unnecessary if the problem only requires partitioning into components.

### 4.3. Recursive DFS and stack limits

Recursive DFS is easy to present and typically uses a call stack of maximum depth O(V). For a graph with a very long path, the recursion depth may exceed the runtime environment's stack limit.

In that case, iterative DFS with an explicit stack can be used. To preserve the exact behavior of recursive DFS and avoid marking all siblings at once, the stack needs to store the continuation state for traversing neighbors, such as the pair of vertex and next neighbor index.

Pseudocode using traversal frames:

    function dfs_iterative(root, component_id):
        visited[root] = true
        component[root] = component_id
        parent[root] = NONE
        preorder.append(root)

        stack = empty stack
        stack.push((root, 0))

        while stack is not empty:
            u, next_index = stack.top()

            if next_index == length(Adj[u]):
                stack.pop()
                continue

            v = Adj[u][next_index]
            stack.top().next_index = next_index + 1

            if not visited[v]:
                visited[v] = true
                component[v] = component_id
                parent[v] = u
                preorder.append(v)
                stack.push((v, 0))

Each frame remembers the next neighbor index of the vertex being processed. When a vertex runs out of neighbors, its frame is popped and the algorithm returns to the previous frame. This simulates the recursive call structure and uses O(V) stack frames.

If all neighbors are simply pushed onto a stack and marked immediately when pushed, the algorithm can still produce a spanning tree, but the order and tree structure are no longer equivalent to standard recursive DFS. When edge classification or vertex entry/exit times are needed, explicit frame management must be used.

## 5. Covering the entire graph with BFS

BFS (*Breadth-First Search*) traverses layer by layer in distance from the source. Combining BFS with an outer loop produces a BFS forest.

Pseudocode:

    function bfs_from(root, component_id):
        queue = empty queue

        visited[root] = true
        component[root] = component_id
        parent[root] = NONE
        distance[root] = 0
        enqueue(queue, root)

        while queue is not empty:
            u = dequeue(queue)
            order.append(u)

            for each v in Adj[u]:
                if not visited[v]:
                    visited[v] = true
                    component[v] = component_id
                    parent[v] = u
                    distance[v] = distance[u] + 1
                    enqueue(queue, v)

    function bfs_forest(G):
        for each vertex v in G.V:
            visited[v] = false
            parent[v] = NONE
            component[v] = NONE
            distance[v] = UNDEFINED

        component_count = 0
        roots = empty list
        order = empty list

        for each vertex s in G.V:
            if not visited[s]:
                component_count = component_count + 1
                roots.append(s)
                bfs_from(s, component_count)

        return component_count, roots, parent, component, distance, order

A vertex is marked immediately upon being enqueued. Therefore, each vertex is added to the queue only once and has exactly one parent in the BFS tree, except for the root.

### 5.1. Meaning of distance in each BFS tree

For an unweighted undirected graph, BFS from a root s finds the shortest distance in number of edges from s to every vertex in s's component.

When starting a new BFS in another component, the distance of the new root is reset to 0. The distances of vertices in another component are not distances from the previous root; there is no path between two components.

If the problem asks for distances from one specific source, run BFS only from that source and leave unreachable vertices undefined or infinity. If the problem asks for distances within each component, BFS can be run from each root of the forest and distances stored relative to the component root.

### 5.2. BFS and DFS create different forests

Both algorithms cover the same vertex set and produce the same component partition for an undirected graph. However:

- DFS prioritizes going deep and backtracking.
- BFS prioritizes vertices closer to the root first.
- A DFS tree and a BFS tree can have different parent-child edges.
- Distance in number of edges in a BFS tree equals the shortest distance from the root in an unweighted undirected graph.
- DFS tree depth is not necessarily the shortest distance.

Choosing DFS or BFS depends on the information needed after traversal, not on the ability to cover the entire graph.

## 6. Example trace of the outer loop

Using the graph from section 1, suppose the loop examines vertices in the order:

\[
A,B,C,D,E,F,G,H,I,J
\]

Initially all vertices are unvisited.

| Vertex examined | Status before examination | Action |
|---|---|---|
| A | Unvisited | Create component 1, traverse A, B, C, D |
| B | Visited | Skip |
| C | Visited | Skip |
| D | Visited | Skip |
| E | Unvisited | Create component 2, traverse E, F, G |
| F | Visited | Skip |
| G | Visited | Skip |
| H | Unvisited | Create component 3, traverse H, I |
| I | Visited | Skip |
| J | Unvisited | Create component 4, visit only J |

Results:

- Number of components: 4.
- Roots: A, E, H, J.
- Every vertex is visited.
- Each vertex has exactly one component ID.
- J is processed even though it has no incident edges.

The order within each DFS/BFS pass depends on neighbor order. The table above only describes the set of vertices covered by each new start.

### 6.1. Why do B, C, and D not create new trees?

After DFS from A finishes, visited for B, C, and D is already true. When the outer loop reaches these vertices, the unvisited condition is no longer true, so DFS is not called again.

If the shared visited array is omitted or reset before each outer iteration, the program will repeat already-processed components. Without the outer loop, E, F, G, H, I, and J will be missed.

### 6.2. Component sizes

We can count the number of vertices in each component by incrementing a counter whenever DFS/BFS visits a vertex:

    size[component_id] = size[component_id] + 1

With the example above:

| Component | Root | Vertices | Size |
|---:|---|---|---:|
| 1 | A | A, B, C, D | 4 |
| 2 | E | E, F, G | 3 |
| 3 | H | H, I | 2 |
| 4 | J | J | 1 |

The sum of sizes must equal \(|V|\). This is a useful consistency check for the partitioning result.

## 7. Proof that the traversal forest covers all vertices

We prove this for an undirected graph and a standard DFS or BFS procedure with a shared visited array.

### 7.1. Each vertex is visited at most once

A vertex is only expanded when its visited flag is still false. As soon as it begins processing the vertex, the algorithm sets visited to true.

Any subsequent encounter with that vertex via another edge sees visited as true and does not expand it again. Thus, each vertex enters the expansion process at most once.

With BFS, marking immediately upon enqueue ensures each vertex is placed in the queue at most once. With recursive DFS, marking before recursive calls ensures we do not call again on a vertex already on the traversal path.

### 7.2. One traversal pass only visits vertices in the same component

Each vertex is visited from root s through a sequence of edges. Since the graph is undirected, that sequence of edges forms a path from s to the visited vertex.

Therefore, every vertex marked during the traversal from s belongs to the connected component of s.

This is the **soundness** property of the traversal: the algorithm cannot jump across a gap with no edges to mark a vertex in another component.

### 7.3. One traversal pass visits the root's entire component

Suppose after DFS/BFS from s finishes, there is still an unvisited vertex x that belongs to the same component as s.

Since s and x are in the same component, there exists a path:

\[
s=v_0,v_1,\ldots,v_k=x
\]

On this path, v0=s is visited while x is unvisited. Hence there exists a smallest index i such that \(v_i\) is unvisited; the preceding vertex \(v_{i-1}\) is visited.

When processing \(v_{i-1}\), the algorithm examines the edge connecting to \(v_i\). Since \(v_i\) is unvisited, the algorithm must include it in the traversal. This contradicts the assumption that x or a vertex on the path remains unvisited after the traversal ends.

Therefore, the traversal from s visits the entire connected component of s.

### 7.4. The outer loop misses no component

The loop examines every vertex in V. If vertex s is visited, it belongs to an already-covered component. If s is unvisited, it belongs to an unprocessed component; the algorithm starts a new traversal and, by the argument above, visits that entire component.

When the loop finishes, every vertex in V has been examined. Each vertex was either visited from an earlier root or became the root of a traversal. Thus, the entire graph is covered.

### 7.5. Each component has exactly one root

Each time a new traversal begins, the root is an unvisited vertex. The traversal visits the entire component of that root.

Therefore, the loop cannot start a second tree in the same component. On the other hand, every component has at least one vertex; when the loop encounters the first unvisited vertex of that component, it must start a tree.

It follows that the number of trees in the forest equals the number of connected components of the undirected graph.

## 8. Time analysis with an adjacency list

Let:

- \(V\) be the vertex set.
- \(E\) be the edge set.
- \(n=|V|\) be the number of vertices.
- \(m=|E|\) be the number of edges.

With an adjacency list, each vertex has a list of neighbors. The outer loop examines n vertices, taking O(V) time.

Across all DFS/BFS passes:

- Each vertex is marked and expanded once.
- Each adjacency list is scanned once when its corresponding vertex is processed.
- For an undirected graph, each edge usually appears in the adjacency lists of both endpoints, so the total number of adjacency list entries is \(2E\), except in special representations for self-loops or multiedges.

Therefore:

\[
T(V,E)=O(V+E)
\]

This is the time for the entire traversal forest, not just for one single-source DFS/BFS pass.

### 8.1. Why must there be an O(V) term?

If a graph has many isolated vertices, the number of edges can be 0, yet the algorithm still must examine every vertex to detect them.

For example, with V vertices and E = 0, the outer loop still runs V times and creates V single-vertex trees. The time is \(\Theta(V)\), which cannot be described using only O(E).

### 8.2. Why must there be an O(E) term?

In a dense graph, each vertex can have many neighbors. The algorithm needs to examine adjacency list entries to find unvisited vertices.

For an undirected graph, the total number of scanned entries is proportional to 2E. The factor of 2 does not affect the asymptotic order, so the edge-processing part is O(E).

### 8.3. Comparing one pass and the entire forest

| Task | Adjacency list |
|---|---:|
| DFS/BFS from a single source s | \(O(V+E)\) as a general bound; actually only scans the reachable portion |
| DFS/BFS forest across all vertices | \(O(V+E)\) |
| Initializing visited for all vertices | \(O(V)\) |
| Counting component sizes | Additional O(V) |
| Assigning parent and component for all vertices | Additional O(V) |

For a single pass from a source, if there are only \(V_s\) vertices and \(E_s\) edges in the reachable portion, the cost can be written O(\(V_s+E_s\)). For the entire forest, the reachable portions of the roots form a vertex partition, so the total number of vertices and adjacency entries processed remains linear in the entire graph.

## 9. Analysis with an adjacency matrix

An adjacency matrix stores whether there is an edge between every pair of vertices. With n vertices, the matrix has \(n\times n\) cells.

When processing a vertex u, the algorithm must scan the entire row of u to check which vertices v are adjacent to u. Each row has n positions, even when u has only one or zero neighbors.

If all n vertices are processed, the total number of matrix positions checked is:

\[
n\cdot n=n^2
\]

Therefore:

\[
T(V)=O(V^2)
\]

for a DFS/BFS forest on an adjacency matrix.

### 9.1. Comparing the two representations

| Characteristic | Adjacency list | Adjacency matrix |
|---|---|---|
| Memory to store graph | \(O(V+E)\) | \(O(V^2)\) |
| Scanning neighbors of a vertex | Proportional to number of neighbors | Scans V positions |
| DFS/BFS forest | \(O(V+E)\) | \(O(V^2)\) |
| Suitable for | Sparse graphs | Dense graphs or when fast edge lookup is needed |
| Isolated vertex | Empty list | Row with no edge cells |

Choose the representation based on edge density and the operations to be performed. For sparse graphs, adjacency lists usually save memory and traversal time. For dense graphs, an adjacency matrix can be convenient even though row scanning remains O(V).

## 10. Memory and output data

A DFS/BFS forest requires several auxiliary structures:

- **visited:** O(V) values.
- **component:** O(V) component IDs if each vertex needs to be classified.
- **parent:** O(V) elements if the trees need to be stored.
- **roots:** at most O(V) roots.
- **DFS stack or call stack:** at most O(V).
- **BFS queue:** at most O(V).
- **order:** O(V) if the visit order needs to be stored.

Therefore, auxiliary memory is typically:

\[
S(V)=O(V)
\]

excluding the memory already used to store the input graph. If parent, component, or order do not need to be stored, the memory constant can be reduced, but visited and the working structure still require O(V) in common implementations.

### 10.1. DFS memory

Recursive DFS uses the call stack. The maximum depth can be V, such as when the graph is a long path. Thus, worst-case stack memory is O(V).

Iterative DFS with traversal frames also uses O(V) frames. If using a stack holding all candidate edges without duplicate control, stack size can grow to O(E); an implementation suitable for memory limits should be chosen.

### 10.2. BFS memory

BFS uses a queue containing vertices that have been discovered but not yet processed. In a star graph, the queue can hold nearly V-1 vertices simultaneously. Thus, worst-case queue memory is O(V).

### 10.3. Store the whole forest or just count components?

If only the number of components is needed, we can increment a counter whenever a new root is encountered and skip storing parent lists or visit order.

If querying a vertex's component is needed, component[v] must be stored. If reconstructing paths in the traversal tree is needed, parent[v] must be stored. If each component needs to be processed afterward, vertex lists grouped by component ID can be stored.

Output requirements determine the additional structures; they do not change the asymptotic traversal time.

## 11. Directed graphs: distinguishing the concepts

In a directed graph, an arc from u to v does not imply an arc from v to u. Therefore, the concept of connected components must be defined clearly.

There are three common perspectives:

1. **Reachability:** v is reachable from u if there is a directed path from u to v.
2. **Weak connectivity:** ignore arc directions, then consider the connected components of the resulting undirected graph.
3. **Strong connectivity:** for every pair u, v in the component, there is a directed path from u to v and from v to u.

An outer loop combined with DFS/BFS along outgoing arcs can still ensure all vertices are visited, but the trees of that forest are not necessarily weakly connected components or strongly connected components.

### 11.1. Traversal forest along outgoing arcs

In a directed graph, DFS from s visits the vertices reachable from s along arc directions.

Example:

\[
A\rightarrow B
\]

DFS from A visits both A and B. But B cannot go back to A, so A and B do not belong to the same strongly connected component.

If the outer loop examines A before B, DFS from A may visit B and the loop will skip B afterward. The forest has only one tree, yet that tree is not a strongly connected component.

### 11.2. Weakly connected components

If the goal is to find weakly connected components, we must treat each arc as an undirected edge when evaluating connectivity. A bidirectional adjacency list can be built for this analysis, or when traversing a vertex both outgoing and incoming neighbors can be examined.

Then, the outer loop with DFS/BFS will produce one tree for each weakly connected component.

One should not use only the outgoing arc list and call the resulting trees weakly connected components; doing so can separate vertices that are still connected when directions are ignored.

### 11.3. Strongly connected components

To find strongly connected components, specialized algorithms such as Kosaraju's or Tarjan's are needed. These algorithms use additional information such as DFS finishing order, the transposed graph, or low-link values to identify groups where all vertices reach one another.

A standard DFS/BFS outer loop only ensures all vertices are covered. It does not replace a strongly connected components algorithm.

## 12. Counting and component statistics

Once component IDs are assigned to each vertex, many statistics become straightforward.

Let component[v] be the component ID of v. We can count sizes using an array:

    for each vertex v in G.V:
        size[component[v]] = size[component[v]] + 1

From there we can compute:

- Number of components.
- Largest and smallest sizes.
- Number of isolated vertices.
- Distribution of component sizes.
- The component containing a queried vertex.
- Components with at least k vertices.

### 12.1. Counting isolated vertices

In an undirected graph, vertex u is isolated if its adjacency list is empty. We can count directly:

    isolated_count = 0

    for each vertex u in G.V:
        if length(Adj[u]) == 0:
            isolated_count = isolated_count + 1

If the representation allows self-loops, it should be agreed that a vertex with a self-loop is not an isolated vertex under degree or neighbor definitions. If there are parallel edges, the adjacency list has multiple copies, but we only need to check for emptiness.

Every isolated vertex is a component of size 1, but a component of size 1 can also be represented by a vertex with a self-loop if the connectivity definition allows it; in that case it is not an isolated vertex. One must distinguish the number of single-vertex components from the number of degree-0 vertices.

### 12.2. Checking whether a vertex is in the same component as another

Once the component array is built, two vertices u and v belong to the same undirected connected component if and only if:

\[
component[u]=component[v]
\]

After building the forest once, each component-ID comparison query can be performed in O(1).

If there are only a few queries and the graph changes frequently, re-running full DFS/BFS may be unsuitable. When there are only edge insertions in an undirected graph, a Disjoint Set Union (Union-Find) structure can maintain components in nearly constant amortized cost per operation. If edge deletions occur, the problem is more complex and requires specialized dynamic structures.

## 13. Edge cases and implementation bugs

### 13.1. Forgetting the outer loop

Running DFS/BFS once only covers the source's component. If the entire graph is required, a loop over all unvisited vertices is needed.

### 13.2. Reinitializing visited at each root

Visited must be shared across the entire forest. Creating a new array for each root can cause already-processed components to be traversed again, and the number of trees will no longer reflect the number of components.

### 13.3. Not storing the vertex set separately

If an isolated vertex does not appear in any edge and the program infers V solely from the edge list, that vertex will not be examined. Store the complete vertex set from the input or graph declaration.

### 13.4. Marking too late

DFS needs to mark a vertex when starting to process it, before recursing into neighbors. BFS needs to mark upon enqueue. Marking too late can create duplicate calls or queue entries, especially in graphs with cycles.

### 13.5. Confusing traversal order with component IDs

Component IDs are usually assigned in the order the loop encounters roots. Changing the order of the vertex set can change the ID numbers even though the component partition does not change.

When comparing results between two runs, compare the vertex sets of each component or normalize IDs rather than requiring identical ID numbers.

### 13.6. Treating every DFS tree on a directed graph as a component

In a directed graph, DFS along outgoing arcs creates a tree of vertices reachable from the root. That does not mean the vertices are weakly or strongly connected. The connectivity goal must be identified before choosing the algorithm.

### 13.7. Not distinguishing edges from adjacency list entries

In an undirected graph, each edge is usually stored twice in the adjacency lists. When counting scanned entries, one may observe around 2E entries. In asymptotic analysis, \(O(2E)=O(E)\). Do not conclude there are 2E actual edges in the graph just because there are 2E adjacency entries.

### 13.8. Ignoring the empty graph

If V is empty, the outer loop does not run and the number of components is 0. Do not access an assumed root vertex when there are no vertices.

## 14. Empirical measurement and result verification

Theoretical analysis predicts that a DFS/BFS forest with an adjacency list takes O(V+E) time. The implementation can be verified with counters:

- Number of marked vertices.
- Number of times a vertex is pushed onto the queue or stack.
- Number of adjacency list entries scanned.
- Number of roots created.
- Number of components and size of each component.

For a fully represented undirected graph, after traversal:

\[
\text{Number of visited vertices}=|V|
\]

and:

\[
\sum_{i=1}^{k}\text{size}[i]=|V|
\]

where k is the number of components.

If an adjacency list is used and marking is done at the right time, each vertex is expanded only once. The total number of adjacency entries examined does not exceed the sum of the lengths of the adjacency lists. In a standard undirected representation, this total length equals \(2|E|\).

### 14.1. Creating test datasets

Multiple graph shapes should be tested:

- A single connected graph.
- Multiple components of varying sizes.
- A graph consisting only of isolated vertices.
- A long path.
- A cycle.
- A star component.
- A graph with multiple parallel edges or self-loops if the model allows them.
- An empty graph and a single-vertex graph.

These datasets help detect bugs involving the outer loop, visited, queue, stack, and handling of isolated vertices.

### 14.2. Measuring time in terms of V and E

To observe the \(O(V+E)\) trend, one can keep graph density relatively stable and increase V, or keep V fixed and vary E. The graph generation method, number of components, and representation used in the experiment should be recorded clearly.

With an adjacency matrix, scan time typically grows as \(V^2\), even when E is small. Therefore, the data representation must be recorded, not just the number of vertices and edges.

Actual runtime is also affected by list allocation, memory layout, CPU cache, and input-reading overhead. Vertex/edge counters confirm the amount of work performed by the algorithm, while measured time shows the cost on a specific environment.

## 15. Procedure for applying a DFS/BFS forest

When a problem requires processing the entire graph, the following procedure can be used:

1. **Determine the full vertex set.** Include vertices with no edges.
2. **Determine edge directionality.** Undirected or directed; if directed, clarify whether the question asks about reachability, weak connectivity, or strong connectivity.
3. **Choose a representation.** Adjacency lists generally suit sparse graphs; adjacency matrices can suit dense graphs.
4. **Initialize visited once.** Do not reset it between roots.
5. **Run the outer loop over all vertices.** Only start DFS/BFS if the vertex is unvisited.
6. **Assign component IDs when visiting.** If queries or statistics are needed, assign component for every vertex.
7. **Store parent and order if needed.** Keep tree data only when the problem needs reconstruction or analysis.
8. **Count roots and sizes.** Each new root corresponds to one component in an undirected graph.
9. **Verify total vertex count.** The sum of component sizes must equal \(|V|\).
10. **Analyze cost by representation.** Adjacency list gives O(V+E); adjacency matrix gives O(V²) across the whole traversal.
11. **Check edge cases.** Empty graph, isolated vertices, multiple components, and cycles.
12. **Interpret results correctly.** Do not call a DFS tree along outgoing arcs a strongly connected component.

## 16. Self-check exercises

### Exercise 1: One source does not cover the entire graph

An undirected graph has three connected components. If DFS is run once from a vertex in the first component, does DFS visit the remaining two components?

**Reference answer:** No. DFS only visits vertices with a path from the source. Since there are no edges connecting between components, vertices in the other two components cannot be reached.

### Exercise 2: Role of the outer loop

Why must we iterate through every vertex in V and start DFS when encountering an unvisited vertex?

**Reference answer:** One DFS pass only processes the root's component. The outer loop finds the first unvisited root of each remaining component, ensuring every component is covered.

### Exercise 3: Isolated vertices

A graph has 7 vertices and no edges. How many trees does the DFS forest have?

**Reference answer:** It has 7 trees, each consisting of a single vertex. The number of connected components is 7.

### Exercise 4: Empty graph

If \(V=\varnothing\), how many roots does the outer loop create and what is the number of components?

**Reference answer:** No roots are created; the number of components is 0.

### Exercise 5: Counting time

Why does a DFS forest using an adjacency list take O(V+E) time rather than just O(E)?

**Reference answer:** The outer loop and visited initialization take O(V), even when the graph has no edges. Scanning the adjacency lists takes O(E) total entries for an undirected graph, so the total is O(V+E).

### Exercise 6: Adjacency matrix

A graph has V vertices and uses an adjacency matrix. Why can a DFS forest require O(V²) time even when the graph is very sparse?

**Reference answer:** Each time a vertex is processed, the algorithm scans all V cells in its corresponding row to find neighbors. There are V vertices, making O(V²) checks in total.

### Exercise 7: Correctness of visited

In BFS, why is it necessary to mark a vertex as visited as soon as it is enqueued?

**Reference answer:** A vertex can be discovered from multiple parent vertices. Marking immediately upon enqueue ensures it is added to the queue only once and receives only one parent in the BFS tree.

### Exercise 8: Strongly connected components

In a directed graph containing only the arc \(A\rightarrow B\), DFS from A visits B. Are A and B in the same strongly connected component?

**Reference answer:** No. There is a path from A to B, but no path from B to A. DFS along outgoing arcs only tells us that B is reachable from A.

### Exercise 9: Partition check

An algorithm reports three components of sizes 4, 2, and 5 respectively. What must the total number of vertices in the graph be if the partition is correct?

**Reference answer:** \(4+2+5=11\) vertices. The sum of component sizes must equal \(|V|\).

### Exercise 10: Choosing DFS or BFS

We need to group all vertices by component and simultaneously find the shortest distance in number of edges from the root of each component. Which algorithm should be used?

**Reference answer:** BFS forest. Each BFS tree covers one undirected component and the stored distances are the shortest distances in number of edges from that component's root.

## 17. Key takeaways

A single DFS or BFS pass from one source visits only the vertices reachable from the source. To cover the entire graph, an outer loop is needed to examine every vertex and start a new traversal when encountering an unvisited vertex. The visited array must be shared across the entire process and vertices must be marked at the right moment to prevent duplicate processing.

For an undirected graph, each new traversal covers one entire connected component. The resulting collection of trees is a DFS or BFS forest; the number of trees equals the number of components, and isolated vertices form single-vertex trees. Using an adjacency list, the entire forest is built in \(O(V+E)\) time and O(V) auxiliary memory. Using an adjacency matrix, the scan time is \(O(V^2)\).

For a directed graph, the outer loop can still ensure every vertex is visited, but trees along outgoing arcs represent reachability from the root. To find weakly or strongly connected components, the corresponding definition and algorithm must be used. Always determine the connectivity goal, keep the complete vertex set, and verify that the sum of group sizes equals \(|V|\) before using the results.
