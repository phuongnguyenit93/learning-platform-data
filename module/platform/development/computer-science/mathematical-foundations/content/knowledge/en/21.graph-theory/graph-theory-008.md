# Connectivity and connected components

In graph theory, connectivity describes the ability to travel from one vertex to another using edges. An undirected graph is connected if every pair of vertices can be linked by a path. If the graph is disconnected, the vertex set is partitioned into **connected components**: groups of vertices that can reach one another within the group and cannot be expanded while keeping that property.

This concept appears in many computer science models: servers that can communicate with one another, web pages in the same connected region, image pixels belonging to the same region, or vertices of a dependency network that can reach each other. This lesson belongs to the `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS` module, where graph theory is used to model discrete structures and reason about algorithms. We will define connectivity, prove that components form a partition, and then find them using BFS, DFS, and the Disjoint Set Union data structure.

## 1. Undirected graphs and paths

An undirected graph is a pair:

\[
G=(V,E),
\]

where `V` is the vertex set and `E` is the edge set. Each edge connects two vertices and has no direction, so the edge `{u,v}` is the exact same as the edge `{v,u}`.

A **path** from `u` to `v` is a sequence of vertices starting at `u` and ending at `v`, such that consecutive vertices in the sequence are connected by an edge. If a path from `u` to `v` exists, we say `u` and `v` are connected to each other.

A path can have length 0: every vertex has a path from itself to itself. A path that does not repeat vertices is usually called a simple path. If a sequence passes through repeated edges or vertices, we can remove the loop segments to obtain a simple path between the two endpoints when the two endpoints are reachable from each other.

For example, with the edges:

\[
E=\{\{A,B\},\{B,C\},\{C,D\}\},
\]

we have the path `A → B → C → D`, so `A` and `D` are connected. There does not need to be a direct edge `{A,D}`; a chain of edges connecting the two vertices suffices.

## 2. Definition of a connected graph

An undirected graph `G=(V,E)` is called **connected** if for every pair of vertices `u,v∈V`, there exists a path from `u` to `v`.

If there is at least one pair of vertices that cannot be connected to each other, the graph is **disconnected**.

Examples:

- A graph with vertices `A,B,C` and edges `AB,BC` is connected: one can go from every vertex to every other vertex.
- If vertex `D` is added without any edge connecting `D` to the remaining vertices, the graph is disconnected.
- An isolated vertex, i.e., a vertex incident to no edges, still forms its own connected component.

By common convention, a graph with only one vertex is connected because that vertex has a path of length 0 to itself. The empty graph with no vertices is usually handled separately: the condition "every pair of vertices" holds vacuously in logic, yet in many documents and APIs, the empty graph is not called connected. When solving a problem or writing a program, state the convention for the case `|V|=0`.

## 3. The connectivity relation is an equivalence relation

On the vertex set `V` of an undirected graph, define the relation:

\[
u\sim v\quad\Longleftrightarrow\quad
\text{there is a path from }u\text{ to }v.
\]

This relation has three properties.

**Reflexive:** For every vertex `u`, the path of length 0 connects `u` to itself. Therefore `u~u`.

**Symmetric:** If there is a path from `u` to `v`, because the graph is undirected we can traverse the edges on that path in reverse to go from `v` to `u`. Therefore `u~v` implies `v~u`.

**Transitive:** If there is a path from `u` to `v` and a path from `v` to `w`, concatenating the two paths at `v` yields a walk from `u` to `w`. After removing loops if needed, we have a path from `u` to `w`. Therefore `u~v` and `v~w` imply `u~w`.

Because the connectivity relation is reflexive, symmetric, and transitive, it is an **equivalence relation**. The equivalence classes of this relation are precisely the connected components.

This result explains why connected components do not overlap and cover the entire vertex set.

## 4. Connected components

A **connected component** of an undirected graph is a maximal set of vertices such that every pair of vertices in the set is connected to each other. "Maximal" means no external vertex can be added while still preserving connectivity of the set.

Equivalently, a connected component is an equivalence class of the relation `~` in the previous section.

For example, consider:

\[
V=\{A,B,C,D,E,F,G\}
\]

and:

\[
E=\{\{A,B\},\{B,C\},\{D,E\},\{E,F\}\}.
\]

The connected components are:

\[
C_1=\{A,B,C\},\qquad
C_2=\{D,E,F\},\qquad
C_3=\{G\}.
\]

Vertex `G` stands alone yet is still a component. There is no path from a vertex in `C₁` to a vertex in `C₂` or `C₃`.

```text
A --- B --- C       D --- E --- F       G
      C1                  C2             C3
```

## 5. Components form a partition

A partition of a set `V` is a family of non-empty, pairwise disjoint subsets whose union equals `V`.

The connected components `C₁,...,C_c` satisfy:

1. **Non-empty:** each component contains at least one vertex.
2. **Pairwise disjoint:** if two components share a vertex, transitivity of the connectivity relation causes all their vertices to be connected to each other; by maximality, they must be the same component.
3. **Covering:** every vertex is connected to itself, so it belongs to an equivalence class and thus belongs to a component.

Therefore:

\[
\boxed{V=C_1\mathbin{\dot\cup}C_2\mathbin{\dot\cup}\cdots\mathbin{\dot\cup}C_c.}
\]

The notation `\dot\cup` emphasizes disjoint union. Each vertex belongs to exactly one connected component.

If a graph has `n>0` vertices and `c` components, then:

\[
1\le c\le n.
\]

- `c=1` if and only if the graph is connected.
- `c=n` if and only if there are no edges connecting two distinct vertices (an edgeless graph in the simple undirected graph model).

For an empty graph, we can adopt the convention `c=0` components.

## 6. Counting components with Breadth-First Search (BFS)

BFS (*Breadth-First Search*) starts from a vertex and successively visits unvisited adjacent vertices layer by layer in distance. In an undirected graph, BFS from `s` visits exactly every vertex connected to `s`.

To find all components:

1. Mark all vertices as unvisited.
2. Iterate through the vertices in any order.
3. If an unvisited vertex is encountered, increment the component count by 1 and run BFS from that vertex.
4. Mark the vertices visited by BFS; they belong to the same component.
5. Continue until every vertex has been visited.

Pseudocode:

```text
countComponents(G):
    visited[v] = false for every vertex v
    count = 0

    for each vertex s in V:
        if not visited[s]:
            count = count + 1
            BFS(s, visited)

    return count
```

Each time BFS is launched from an unvisited vertex, it explores the entire component containing that vertex. No vertex belonging to that component is left for a later launch.

### Java implementation

The following code takes an adjacency list of an undirected graph. Vertices are numbered from `0` to `n-1`; the adjacency list must represent undirected edges at both ends.

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.List;
import java.util.Queue;

static List<List<Integer>> connectedComponents(
        List<List<Integer>> graph) {
    int n = graph.size();
    boolean[] visited = new boolean[n];
    List<List<Integer>> components = new ArrayList<>();

    for (int start = 0; start < n; start++) {
        if (visited[start]) {
            continue;
        }

        List<Integer> component = new ArrayList<>();
        Queue<Integer> queue = new ArrayDeque<>();
        visited[start] = true;
        queue.add(start);

        while (!queue.isEmpty()) {
            int u = queue.remove();
            component.add(u);

            for (int v : graph.get(u)) {
                if (!visited[v]) {
                    visited[v] = true;
                    queue.add(v);
                }
            }
        }

        components.add(component);
    }

    return components;
}
```

The function returns a list of components, where each component is a list of vertices. If only the count is needed, one can return `components.size()` or increment a counter each time BFS begins. For an empty graph, the function returns an empty list and the component count is 0.

## 7. Finding components with DFS

DFS (*Depth-First Search*) goes deep along an unvisited branch before backtracking. Like BFS, DFS from a vertex in an undirected graph visits exactly the entire connected component containing that vertex.

Pseudocode using a stack:

```text
exploreDFS(start):
    stack.push(start)
    visited[start] = true

    while stack is not empty:
        u = stack.pop()
        add u to currentComponent

        for each neighbor v of u:
            if not visited[v]:
                visited[v] = true
                stack.push(v)
```

Then use an outer loop over all unvisited vertices just like BFS. Each DFS call produces a new connected component.

Recursive DFS can also be used, yet for graphs with very long paths, recursion depth can reach `O(V)` and cause stack overflow. An explicit-stack version or BFS avoids relying on the runtime's call-stack limit.

### Do BFS and DFS give different component results?

No. The vertex visitation order may differ, yet the set of vertices in each component is the same. BFS is convenient when shortest distances by edge count in an unweighted graph are also needed; DFS is convenient for many structural problems such as detecting bridges, articulation points, and deep structural traversal.

## 8. Correctness of the component-finding algorithm

We need to prove the algorithm does not miss any vertex, does not merge two distinct components, and does not split one component into smaller parts.

**Invariant:** before each iteration of the outer loop, every vertex marked `visited` belongs to a fully explored component; unvisited vertices do not yet belong to any recorded component.

When starting BFS from an unvisited vertex `s`:

- Every visited vertex is connected to `s`, because BFS only moves from a vertex to an adjacent vertex. Thus the algorithm does not merge two distinct components.
- Every vertex connected to `s` is visited. Indeed, consider a path from `s` to a vertex `v`. BFS starts at `s`; if a vertex on the path has been visited, when processing it, the algorithm inspects the next vertex on the path and enqueues it if unvisited. Repeating this argument along the path shows that `v` is visited.

Therefore BFS visits the exact entire component containing `s`. Marking `visited` prevents the algorithm from re-exploring that component. When the outer loop finishes, every vertex has been visited and each component has been created exactly once. The algorithm returns the exact connected components.

## 9. Complexity with adjacency lists

Let `V=|V|` be the number of vertices and `E=|E|` be the number of edges. With an adjacency list of an undirected graph:

- Each vertex is pushed onto the queue or stack at most once.
- Each vertex is popped and processed at most once.
- Each adjacency list is traversed once. The total number of entries across all adjacency lists is `2E` excluding other auxiliary entries.

Therefore the running time is:

\[
\boxed{T(|V|,|E|)=O(V+E)}
\]

Wait—let's check the exact math block in VI! In VI line 255 it is:
`\[ \boxed{O(V+E).} \]`
Let's keep the exact formula `\[ \boxed{O(V+E).} \]` so it matches faithfully! Let's read the next paragraph:

The `visited` array requires `O(V)` memory. The queue or stack can hold at most `O(V)` vertices; the result list, if storing all components, also requires `O(V)`. If the graph is already stored in an adjacency list, the auxiliary memory besides the graph is `O(V)`.

With an adjacency matrix, to find the adjacent vertices of a vertex, the algorithm must scan an entire row of `V` entries. When processing the entire graph, the time is usually `O(V²)`, even when the number of edges is small. Therefore adjacency lists are better suited for sparse graphs.

## 10. Spanning forests and minimum number of edges

A **spanning tree** of a connected graph is a subgraph that contains all vertices, is connected, and is acyclic. Every finite connected graph has a spanning tree: start from one vertex and keep an edge whenever that edge leads to an unvisited vertex.

If a graph has `n` vertices and is connected, a spanning tree has exactly `n-1` edges. Because a spanning tree is a subgraph, the original graph must have at least `n-1` edges:

\[
\boxed{G\text{ is connected}\Rightarrow |E|\ge |V|-1.}
\]

For a graph with `c` connected components, each component can have its own spanning tree. The union of those trees is a **spanning forest** with:

\[
\boxed{|V|-c\text{ edges}.}
\]

Therefore:

\[
\boxed{|E|\ge |V|-c.}
\]

Equality holds if and only if each component is a tree, i.e., the graph is a forest. This is a necessary condition to check the number of edges and number of components, though the inequality alone is not sufficient to prove a graph is connected.

## 11. Bridges and articulation points in relation to connectivity

An edge `e` is called a **bridge** if deleting that edge increases the number of connected components of the graph. A vertex `v` is called an **articulation point** (or cut vertex) if deleting that vertex together with its incident edges increases the number of connected components of the graph. For a connected graph, this means the remaining graph is split into at least two components.

For example, in the path:

\[
A-B-C-D,
\]

all three edges are bridges; the two vertices `B` and `C` are articulation points. If edge `B-C` is deleted, the graph splits into two parts; if vertex `B` is deleted, vertex `A` is separated from the rest.

Conversely, an edge lying on a cycle is not a bridge because one can go around via the remaining edges of the cycle. Bridges and articulation points help identify locations prone to fragmenting a network. They can be found using DFS with discovery times and low-link values in `O(V+E)`.

## 12. Updating connectivity with Disjoint Set Union

When a graph is built incrementally by adding edges, the **Disjoint Set Union** (DSU) data structure, also called Union-Find, can be used to maintain connected components.

DSU supports two main operations:

- `find(x)`: find the representative of the set containing `x`.
- `union(a,b)`: merge the two sets containing `a` and `b` if they are different.

Initially, each vertex is a separate set, so the number of components equals `V`. When adding an edge `{u,v}`:

1. Find the representatives `ru=find(u)` and `rv=find(v)`.
2. If `ru≠rv`, the two components are joined; merge them and decrease the component count by 1.
3. If `ru=rv`, the two vertices already belong to the same component; adding the edge does not change the component count (that edge creates a cycle if it is a new edge in a simple graph).

With union by rank/size and path compression, a sequence of operations has nearly constant amortized time `O(α(V))` per operation, where `α` is the extremely slowly growing inverse Ackermann function.

### Java implementation of DSU

```java
class DSU {
    private final int[] parent;
    private final int[] size;
    private int components;

    DSU(int n) {
        parent = new int[n];
        size = new int[n];
        components = n;
        for (int i = 0; i < n; i++) {
            parent[i] = i;
            size[i] = 1;
        }
    }

    int find(int x) {
        if (parent[x] != x) {
            parent[x] = find(parent[x]);
        }
        return parent[x];
    }

    boolean union(int a, int b) {
        int ra = find(a);
        int rb = find(b);
        if (ra == rb) {
            return false;
        }

        if (size[ra] < size[rb]) {
            int temp = ra;
            ra = rb;
            rb = temp;
        }

        parent[rb] = ra;
        size[ra] += size[rb];
        components--;
        return true;
    }

    int componentCount() {
        return components;
    }
}
```

Usage example:

```java
DSU dsu = new DSU(5);
dsu.union(0, 1);
dsu.union(1, 2);
dsu.union(3, 4);

System.out.println(dsu.componentCount()); // 2
```

After three edge additions, the components are `{0,1,2}` and `{3,4}`, so the number of components is 2.

DSU is suitable for sequences of edge-addition-only operations. The basic structure does not directly handle edge deletion because a deletion can split a component into multiple parts and cannot be restored simply by changing a single representative. Dynamic connectivity with both edge additions and deletions requires specialized structures or algorithms.

## 13. Connectivity in directed graphs

For a directed graph, an edge `(u,v)` only allows traveling from `u` to `v`; one cannot automatically go backward. Therefore there are two commonly used concepts.

### Weak connectivity

A directed graph is **weakly connected** if ignoring the directions of all edges yields a connected undirected graph. Weakly connected components are the components of the undirected graph after ignoring directions.

### Strong connectivity

A directed graph is **strongly connected** if for every ordered pair of vertices `u,v`, there exists a directed path from `u` to `v`. Because the condition checks every ordered pair, this means every pair of vertices can reach each other in both directions.

A **strongly connected component** (SCC) is a maximal set of vertices such that every vertex in the set can reach every other vertex via a directed path.

For example, with directed edges:

\[
A\to B,\quad B\to C,\quad C\to A,\quad C\to D,
\]

the three vertices `A,B,C` form one strongly connected component because they reach one another along a cycle. Vertex `D` is a separate SCC if there is no directed path returning from `D` to the earlier vertices.

### Finding strongly connected components

Two common algorithms are:

- **Kosaraju:** run DFS to get finishing order, reverse all edges, then run DFS in decreasing finishing order. Time `O(V+E)`.
- **Tarjan:** use a single DFS pass with discovery indices and low-link values to identify SCCs. Time `O(V+E)`.

One must not run an ordinary BFS/DFS pass on a directed graph and treat the visited vertices as an SCC. A single search only identifies the set of vertices reachable from the starting point; an SCC requires mutual reachability.

## 14. Application examples in computer science

### Computer networks

Treat computers or routers as vertices, and transmission links as edges. Connected components tell which groups of devices still have communication paths connecting them. An isolated vertex can represent a device that has lost all connections in the model.

### Image segmentation

In a binary image, each pixel is treated as a vertex. Connect two pixels if they are adjacent according to the 4-neighbor or 8-neighbor rule. Connected components are contiguous regions belonging to an object. Choosing the adjacency rule changes the segmentation result.

### User or entity groups

In an undirected social network, each person is a vertex and a connection relationship is an edge. Connected components represent groups where a chain of connections exists between every pair of members. That does not mean every pair is directly connected.

### Dependency analysis

If edge directions are ignored, weakly connected components indicate groups of modules related within the same network. If direction represents call or dependency relationships, SCCs help detect groups of mutually circularly dependent modules.

## 15. Common mistakes

**Equating connectivity with having a direct edge.** Two vertices are connected when there is a path, possibly through multiple intermediate vertices.

**Ignoring isolated vertices.** A vertex with no edges is still a connected component consisting of one vertex.

**Running BFS only once and concluding all components have been found.** One BFS only visits the component containing the starting vertex. To find all components, iterate over all unvisited vertices.

**Marking visited too late.** Mark immediately when pushing a vertex onto the queue or stack to avoid adding the same vertex multiple times from different neighbors.

**Using an asymmetric adjacency list for an undirected graph.** Each edge `{u,v}` must appear in the adjacency lists of both `u` and `v`, unless the storage structure has a specific convention and the algorithm handles it accordingly.

**Confusing component count with edge count.** The number of components depends on path structure; the inequality `E≥V-c` is a necessary condition, insufficient to deduce exact `c` from `V,E` alone.

**Using DSU for arbitrary edge deletions.** Basic DSU efficiently supports set merging but does not support splitting a set after an edge deletion.

**Confusing weak connectivity and strong connectivity.** For directed graphs, ignoring directions only checks weak connectivity; strong connectivity requires directed paths between every pair of vertices.

**Thinking every component has size at least two.** An isolated vertex is a valid component.

## 16. Procedure for solving connectivity problems

1. **Identify the graph type:** undirected or directed; simple or multigraph; whether isolated vertices exist.
2. **Choose the concept:** ordinary connectivity, weak connectivity, or strong connectivity.
3. **Choose the representation:** adjacency lists are suitable for sparse graphs; adjacency matrices are suitable when fast edge checks are needed and graphs are dense.
4. **Choose the algorithm:** BFS/DFS for static graphs; DSU for edge-addition sequences; Kosaraju/Tarjan for SCCs.
5. **Initialize state:** all vertices unvisited or each vertex as a separate set.
6. **Traverse all vertices:** do not stop after the first component if the requirement is to find all components.
7. **Verify the result:** each vertex must belong to exactly one component; components are pairwise disjoint and their union equals `V`.
8. **Analyze complexity:** with adjacency lists, whole-graph BFS/DFS is `O(V+E)`; DSU has nearly constant amortized cost per union/find operation.

## 17. Self-check

1. Define a connected undirected graph.
2. Why is the relation "there is a path from `u` to `v`" an equivalence relation in an undirected graph?
3. How many connected components does an isolated vertex create?
4. Given `V={1,2,3,4,5,6}` and `E={{1,2},{2,3},{4,5}}`. List the connected components.
5. If a graph has `n>0` vertices and `c` components, at least how many edges must it have?
6. Why is one BFS pass not enough to find all components of a disconnected graph?
7. What is the complexity of whole-graph BFS/DFS with adjacency lists?
8. How does DSU change the component count when adding an edge connecting two different components?
9. Distinguish weak connectivity and strong connectivity in a directed graph.
10. With directed edges `A→B`, `B→C`, `C→A`, `C→D`, what are the SCCs?

**Suggested answers:**

1. Every pair of vertices has a path connecting them.
2. The relation is reflexive due to the length-0 path, symmetric by reversing a path in an undirected graph, and transitive by concatenating two paths.
3. One component consisting of that isolated vertex itself.
4. `{1,2,3}`, `{4,5}`, `{6}`.
5. At least `n-c` edges, because each component with `nᵢ` vertices needs at least `nᵢ-1` edges to be connected.
6. BFS only visits vertices reachable from the starting point; other components have no connecting path to that point.
7. `O(V+E)` because each vertex and each entry in the adjacency lists is processed a constant number of times.
8. Decreases by 1; if both endpoints are already in the same component, it does not change.
9. Weak connectivity ignores edge directions before checking; strong connectivity requires directed paths between every pair of vertices in both directions.
10. `{A,B,C}` and `{D}`.

## Conclusion

In an undirected graph, two vertices belong to the same component if and only if there is a path connecting them. The connectivity relation is an equivalence relation, so components form a unique partition of the vertex set; isolated vertices form separate components. BFS or DFS can find all components in `O(V+E)` with adjacency lists, while DSU efficiently maintains components when only adding edges. For directed graphs, weak connectivity must be distinguished from strong connectivity, and SCC algorithms such as Kosaraju or Tarjan must be used. These concepts help model networks, partition data, and analyze dependency structures in computer science.
