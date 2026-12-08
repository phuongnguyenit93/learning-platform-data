# Depth-First Search (DFS)

**Depth-First Search (DFS)** is a graph exploration technique that **goes as deep as possible along one branch**, then **backtracks** when no unvisited adjacent vertices remain. DFS can be written naturally using **recursion** or implemented with an **explicit stack**. When a graph is represented as an adjacency list, one full-graph DFS pass takes **O(V+E)** time, where V is the number of vertices and E is the number of edges.

DFS underpins many problems: checking reachability from a source, finding **a path**, partitioning connected components of an **undirected graph**, detecting **directed cycles**, producing topological orders on a DAG, classifying edges, and advanced algorithms such as finding strongly connected components, bridges, and articulation points. However, **DFS does not guarantee minimum-edge paths** on unweighted graphs; that is typically the role of BFS.

This lesson focuses on vertex selection mechanics, marking visited, discovery/finish timing, stack management, correctness proofs, handling disconnected graphs, and common pitfalls when switching between undirected and directed graphs. The practical section provides a standalone **Java 17+** program demonstrating recursive DFS, iterative DFS preserving recursive order, path tracing, undirected connected components, directed cycle detection, and topological ordering.

## 1. What is DFS Traversing?

Given a graph \(G=(V,E)\). A **vertex** is a state/location; an **edge** indicates that you can move from one vertex to another.

- **Undirected graph:** an edge \(\{u,v\}\) allows moving from u to v and vice versa.
- **Directed graph:** an edge \(u\to v\) only guarantees moving from u to v. You cannot move backward unless edge \(v\to u\) also exists.
- **Adjacency list:** `adj[u]` stores vertices v with an edge from u to v. For an undirected graph, each edge is normally added to the adjacency lists of **both endpoints**.
- **Visited vertex:** `visited[u]` indicates whether the algorithm has already **discovered** u, preventing redundant work and stopping infinite loops on cyclic graphs.

Consider the directed graph:

~~~text
0 -> 1 -> 3 -> 4
|              ^
+----> 2 ------+
|
+----------> 4

5 -> 6
~~~

The exact edges are:

~~~text
0 -> 1
0 -> 2
0 -> 4
1 -> 3
2 -> 3
3 -> 4
5 -> 6
~~~

If neighbors are explored in the **order they appear in the adjacency list**, DFS from 0 discovers:

~~~text
0, 1, 3, 4, 2
~~~

Trace: from 0 to 1, from 1 to 3, from 3 to 4; vertex 4 has no new outgoing path, so it backtracks to 3, 1, 0; next it checks 0→2. Vertex 2 has edge 2→3, but 3 is **already visited**, so it does not recurse again.

Vertices **5 and 6 are unreachable from 0**, because there is no directed path from 0's component to them. Starting DFS at 0 **does not automatically visit every vertex in the graph**.

### Is a DFS Order Unique?

**No.** Discovery order depends on the **listing order of adjacent vertices**. If `adj[0]` starts with 2 instead of 1, DFS from 0 can discover 2 and 3 before 1. Multiple valid orders can describe DFS on the same graph.

Therefore, when a problem specifies a **particular order**, you must declare how neighbors are scanned (input order, ascending, descending...). The Java code in this lesson **keeps the insertion order of edges** in the adjacency lists; it does not silently re-sort them.

## 2. The Recursive DFS Idea

When DFS is at u:

1. **Mark u visited immediately upon discovery**.
2. Perform work at u, such as recording u in the traversal order.
3. Inspect each v in `adj[u]` in turn.
4. If v is unvisited, recursively call `DFS(v)`.
5. Once all neighbors are checked, **return** to the parent call.

Pseudocode:

~~~text
dfs(u):
    visited[u] = true
    discoveryOrder.append(u)

    for v in adj[u]:
        if not visited[v]:
            parent[v] = u       // if path reconstruction is needed
            dfs(v)
~~~

To traverse **every vertex**, including those unreachable from a single source:

~~~text
for u = 0 .. V-1:
    if not visited[u]:
        dfs(u)
~~~

The outer loop produces a **DFS forest**: each time an unvisited vertex is found, a new DFS tree starts. Specifically in **directed graphs**, the number of trees in a DFS forest **does not necessarily** equal the number of weakly or strongly connected components; never use it as an SCC counting algorithm.

### Why Mark Immediately Upon Visit?

On cycle `0→1→2→0`, if DFS fails to check/mark, it can recurse endlessly 0→1→2→0→... without stopping. Marking **before iterating over neighbors** guarantees no vertex is opened recursively in a new call more than once.

In recursive DFS, call state (current vertex, current neighbor position, return address) is stored on Java's **call stack**. Even though we do not write explicit push/pop calls, the algorithm still operates in **LIFO – Last In, First Out** stack order.

## 3. Discovery and Finish: Two Distinct Moments

A vertex u has two key events:

- **Discovery / entry:** u is visited for the first time, before descending into DFS children.
- **Finish / exit:** all discoverable neighbors from u have been processed, and the call at u is about to return.

If logical timestamps are needed, increment a counter at each event:

~~~text
enter[u] = ++timer
... process neighbors ...
exit[u] = ++timer
~~~

Example of a DFS tree chain:

~~~text
0
|
1
|
3
|
4
~~~

Discovery order along the chain is `0,1,3,4`, whereas finish order is `4,3,1,0`. The "first in, last out" intuition is precisely the stack property.

**Discovery order** is useful for listing vertices and tracing the DFS tree. **Finish order** is especially useful for topological sorting and many advanced graph algorithms. Never take discovery order and assume it is a topological order: in directed graphs, cross-connecting edges can prevent discovery order from satisfying the all-edges-forward condition.

### White–Gray–Black States

When only reachability is needed, a boolean `visited` array usually suffices. When you need to distinguish vertices **currently on the recursion stack** from finished vertices, use three colors:

| Color | Illustrative Value | Meaning |
|---|---:|---|
| **WHITE** | 0 | Undiscovered |
| **GRAY** | 1 | Discovered, currently active; **not finished** |
| **BLACK** | 2 | Finished processing all neighbors |

When DFS enters u: `color[u]=GRAY`. When all neighbors are processed: `color[u]=BLACK`.

In a **directed graph**, encountering edge \(u\to v\) with **v currently GRAY** is a **back edge** to an ancestor on the DFS stack, proving a **directed cycle** exists. Encountering BLACK v does not imply a cycle; v finished earlier.

**Be careful with undirected graphs:** an edge leading back to the **DFS parent** is normal, because an undirected edge appears in both adjacency lists. Applying "seeing GRAY means a cycle" blindly to an undirected graph would falsely flag even a single edge `0—1` as a cycle. In a simple undirected graph, skip the **edge to the parent**; an edge to a visited vertex other than the parent indicates a cycle. If **parallel edges** exist, distinguish **edge IDs** when skipping the parent edge rather than skipping every edge to the same vertex.

## 4. DFS Using an Explicit Stack

Recursive DFS is easy to read, but on a long path of tens or hundreds of thousands of vertices, **deep recursion** can cause a `StackOverflowError` in Java. An alternative is using `ArrayDeque` as a stack.

A common simple approach:

~~~text
stack.push(start)
while stack not empty:
    u = stack.pop()
    if visited[u]: continue
    visited[u] = true
    for v in adj[u]:
        if not visited[v]:
            stack.push(v)
~~~

This still produces a **valid DFS**. However, because a stack is LIFO, neighbors pushed in order 1,2,3 are typically popped in order **3,2,1**. Each vertex can also be pushed onto the stack **multiple times** before being marked at pop; pending entries can grow with the number of edges on some graphs.

Another approach is **mark on push** and push neighbors in reverse order, yet on graphs with cross-connecting edges, vertices can be marked too early, changing discovery order from recursive DFS. **Reversing neighbor push order alone does not guarantee** identical output to recursion across all graphs.

### Accurately Simulating the Recursion Frame

To make iterative DFS have the **exact same discovery order as recursive DFS**, store a **frame** for each active call:

~~~text
Frame:
    vertex      // current vertex
    nextIndex   // next unchecked neighbor

mark start visited
record start
push Frame(start, 0)

while stack not empty:
    f = stack.peek()
    if f.nextIndex == adj[f.vertex].size:
        stack.pop()    // vertex finished
        continue

    v = adj[f.vertex][f.nextIndex]
    f.nextIndex++

    if not visited[v]:
        visited[v] = true
        record v
        stack.push(Frame(v, 0))
~~~

The frame of u **remains on the stack** while DFS descends into v; when v finishes and pops, execution resumes at the exact next neighbor position of u. This is what Java recursive calls do automatically.

Advantages of frames:

- Vertices are **marked immediately upon discovery**.
- Each vertex creates **at most one frame**.
- Each vertex's adjacency list is read **exactly once**.
- Discovery order matches recursive DFS when both use the same neighbor order.
- The explicit stack has size O(V) and does not depend on the JVM's recursive call stack limit.

The Java code below uses this frame approach.

## 5. Finding a Path Using the DFS Parent Tree

When first discovering v from u, set:

\[
parent[v]=u.
\]

Every discovered vertex (except source s) has a **DFS parent**. After traversing from s, if target t is visited, trace backward:

~~~text
t -> parent[t] -> parent[parent[t]] -> ... -> s
~~~

and reverse to get a path **from s to t**, with edges following the graph's direction.

On the illustrative graph, traversing neighbors in input order:

~~~text
DFS path 0 -> 4 = [0, 1, 3, 4]
~~~

Yet the graph **has direct edge 0→4**, so the shortest path by **edge count** is `[0,4]`, only 1 edge long. The DFS path found has 3 edges; it is **a valid path**, **not** the shortest path.

To find minimum-edge shortest paths on **unweighted graphs**, use **BFS**, because BFS explores in increasing edge-distance layers. On weighted graphs, consider the weight type and appropriate algorithm (Dijkstra for non-negative weights, Bellman–Ford for some negative-edge cases, topological DP on a DAG...), rather than plain DFS alone.

### Unreachable Case

If t cannot be reached from s, `visited[t]=false`. A path-finding function can return an **empty list**, but clearly distinguish this from `s==t`: a 0-length path can still be represented by the single-element list `[s]`.

Never follow `parent[t]` on an undiscovered vertex and treat some default value as a path. The sample code uses `-1` to denote **no parent** and only builds the path when `visited[target]` is true.

## 6. Traversing One Component or the Whole Graph?

If the problem asks "which vertices are reachable from source s?", **one `DFS(s)`** suffices. If it asks about a property of the **whole graph**, loop over all vertices and start DFS at unvisited vertices.

### Connected Components of an Undirected Graph

A **connected component** in an undirected graph is a maximal set of vertices where every pair has a connecting path.

Example:

~~~text
0 -- 1 -- 2       3 -- 4 -- 5        6
~~~

There are three components:

~~~text
[0,1,2]
[3,4,5]
[6]
~~~

Algorithm:

~~~text
visited[*] = false
components = []

for u = 0 .. V-1:
    if not visited[u]:
        component = []
        dfsCollect(u, component)
        components.add(component)
~~~

Each time DFS starts at an unvisited vertex, it discovers the **entire undirected connected component** containing that vertex and cannot cross into another component. Counting how many times DFS starts counts the components.

### Directed Graphs: Three Concepts Not to Confuse

- **Reachability from s:** vertices v having a directed path from s to v.
- **Weakly connected components:** treat directed edges as undirected and find connected components.
- **Strongly connected components (SCCs):** two vertices u,v are in the same component if there exist **directed paths u→v and v→u**.

For example, with only edge `0→1`: DFS from 0 visits both 0 and 1, whereas DFS from 1 does not visit 0. This is one **weakly connected component** containing both vertices, but **two separate SCCs**.

You cannot take the number of trees in an arbitrary directed DFS forest and conclude the SCC count. To find SCCs, use **Kosaraju** or **Tarjan** (both built on DFS with extra metadata), not just a plain DFS loop.

## 7. Detecting Directed Cycles with Three-Color DFS

Given a directed graph, use `color[u]` with three states:

~~~text
WHITE = undiscovered
GRAY  = currently on stack
BLACK = finished
~~~

Pseudocode:

~~~text
cycleDfs(u):
    color[u] = GRAY
    for v in adj[u]:
        if color[v] == GRAY:
            return true          // back edge -> cycle
        if color[v] == WHITE and cycleDfs(v):
            return true
    color[u] = BLACK
    return false

for u in 0 .. V-1:
    if color[u] == WHITE and cycleDfs(u):
        return true
return false
~~~

Encountering edge \(u\to v\) with v GRAY means v is an active ancestor of u in the DFS tree. The tree path from v to u, plus edge u→v, forms a directed cycle. Conversely, any directed cycle must produce at least one back edge in a full-graph DFS, so the algorithm detects it.

**Do not use boolean `visited[v]` alone to detect directed cycles.** Encountering a **BLACK** visited vertex does not prove a cycle. For example, DAG `0→1`, `0→2`, `1→3`, `2→3`: moving from 2 to 3 sees 3 already visited, yet there is no cycle.

To **detect undirected cycles**, use separate parent/parent-edge logic as described in Section 3. Do not reuse the three-color check verbatim for undirected graphs.

## 8. Topological Order from Finish Times

For a **DAG** – a Directed Acyclic Graph – a **topological order** is a sequence of vertices such that for every edge \(u\to v\), u appears **before** v.

DFS can generate this order by:

1. Traversing all vertices (starting DFS from every unvisited vertex).
2. **Adding u to `finishOrder` only after finishing all neighbors of u**.
3. If an edge to a GRAY vertex is encountered, reporting that the graph **has a cycle** and has no valid topological order.
4. Reversing `finishOrder` to obtain the topological order.

~~~text
topoDfs(u):
    color[u] = GRAY

    for v in adj[u]:
        if color[v] == GRAY:
            error: cycle detected
        if color[v] == WHITE:
            topoDfs(v)

    color[u] = BLACK
    finishOrder.append(u)

for every unvisited vertex u:
    topoDfs(u)
reverse(finishOrder)
return finishOrder
~~~

### Why Is Reversing Finish Order Correct?

For any edge \(u\to v\) in a DAG:

- If DFS from u visits unvisited v, v **must finish before u** because it is a descendant in the DFS tree.
- If v had already finished before edge u→v was inspected, v also **finished before u**.
- The case where v is GRAY would create a cycle and **cannot occur in a DAG**.

Thus in a DAG, u's finish time is always **after** v's finish time for every edge u→v. Reversing the finish list places u **before** v, satisfying the topological condition.

In the 7-vertex graph from the beginning, a topological order produced by the Java code is:

~~~text
[5, 6, 0, 2, 1, 3, 4]
~~~

This order is valid even though 5 and 6 are unreachable from 0: topological sorting must cover **all vertices**. Other valid topological orders may also exist. A cyclic directed graph **has no** topological order over the whole graph; you cannot just reverse `finishOrder` and omit cycle checking.

### Applications

Topological order is useful when tasks have **prerequisite** dependencies, or when DP on a DAG requires every predecessor to be computed before evaluating a vertex. Depending on the problem, **Kahn's algorithm** (indegree counting) can be used instead of DFS: both run in O(V+E) on adjacency lists, with different memory organization and cycle-checking mechanics.

## 9. Java 17+: Recursive DFS, Stack Frames, and Applications

The program below implements:

- **`buildGraph`:** builds an adjacency list for a directed or undirected graph; validates vertex indices and edges.
- **`dfsRecursive`:** records discovery order from a source.
- **`dfsIterative`:** uses `Frame(vertex,nextIndex)` to mimic recursive calls; preserves the **exact same discovery order** on a given adjacency list.
- **`dfsPath`:** builds a parent tree to return one directed path from source to target.
- **`componentsUndirected`:** collects connected components when the input graph is **undirected**.
- **`hasDirectedCycle`:** detects directed cycles using three-color DFS.
- **`topologicalOrder`:** reverses finish order and rejects cyclic graphs.

The program does not automatically sort neighbors, so output order depends on the **edge insertion order**; all outputs below are reproducible with the sample data.

Save as **DfsGraphDemo.java**:

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public class DfsGraphDemo {
    static List<List<Integer>> buildGraph(
        int vertices, int[][] edges, boolean directed
    ) {
        Objects.requireNonNull(edges, "edges");
        if (vertices < 0) {
            throw new IllegalArgumentException("negative vertex count");
        }
        List<List<Integer>> g = new ArrayList<>();
        for (int u = 0; u < vertices; u++) {
            g.add(new ArrayList<>());
        }
        for (int[] edge : edges) {
            if (edge == null || edge.length != 2 ||
                    edge[0] < 0 || edge[0] >= vertices ||
                    edge[1] < 0 || edge[1] >= vertices) {
                throw new IllegalArgumentException("invalid edge");
            }
            int u = edge[0];
            int v = edge[1];
            g.get(u).add(v);
            if (!directed && u != v) {
                g.get(v).add(u);
            }
        }
        return g;
    }

    static void checkVertex(List<List<Integer>> g, int v) {
        Objects.requireNonNull(g, "graph");
        if (v < 0 || v >= g.size()) {
            throw new IllegalArgumentException("invalid vertex");
        }
    }

    static List<Integer> dfsRecursive(
        List<List<Integer>> g, int start
    ) {
        checkVertex(g, start);
        boolean[] visited = new boolean[g.size()];
        List<Integer> order = new ArrayList<>();
        visit(start, g, visited, order);
        return List.copyOf(order);
    }

    private static void visit(
        int u, List<List<Integer>> g,
        boolean[] visited, List<Integer> order
    ) {
        visited[u] = true;
        order.add(u);
        for (int v : g.get(u)) {
            if (!visited[v]) {
                visit(v, g, visited, order);
            }
        }
    }

    // A frame is an active recursive call plus its next neighbor.
    static final class Frame {
        final int vertex;
        int nextIndex;

        Frame(int vertex) {
            this.vertex = vertex;
        }
    }

    static List<Integer> dfsIterative(
        List<List<Integer>> g, int start
    ) {
        checkVertex(g, start);
        boolean[] visited = new boolean[g.size()];
        List<Integer> order = new ArrayList<>();
        ArrayDeque<Frame> stack = new ArrayDeque<>();

        visited[start] = true;
        order.add(start);
        stack.push(new Frame(start));

        while (!stack.isEmpty()) {
            Frame f = stack.peek();
            List<Integer> next = g.get(f.vertex);
            if (f.nextIndex >= next.size()) {
                stack.pop();
                continue;
            }

            int v = next.get(f.nextIndex++);
            if (!visited[v]) {
                visited[v] = true;
                order.add(v);
                stack.push(new Frame(v));
            }
        }
        return List.copyOf(order);
    }

    static List<Integer> dfsPath(
        List<List<Integer>> g, int start, int target
    ) {
        checkVertex(g, start);
        checkVertex(g, target);
        boolean[] visited = new boolean[g.size()];
        int[] parent = new int[g.size()];
        Arrays.fill(parent, -1);
        visitWithParent(start, g, visited, parent);

        if (!visited[target]) {
            return List.of();
        }
        List<Integer> path = new ArrayList<>();
        for (int v = target; v != -1; v = parent[v]) {
            path.add(v);
        }
        Collections.reverse(path);
        return List.copyOf(path);
    }

    private static void visitWithParent(
        int u, List<List<Integer>> g,
        boolean[] visited, int[] parent
    ) {
        visited[u] = true;
        for (int v : g.get(u)) {
            if (!visited[v]) {
                parent[v] = u;
                visitWithParent(v, g, visited, parent);
            }
        }
    }

    // Use ONLY on an undirected graph.
    static List<List<Integer>> componentsUndirected(
        List<List<Integer>> g
    ) {
        Objects.requireNonNull(g, "graph");
        boolean[] visited = new boolean[g.size()];
        List<List<Integer>> components = new ArrayList<>();

        for (int u = 0; u < g.size(); u++) {
            if (!visited[u]) {
                List<Integer> component = new ArrayList<>();
                visit(u, g, visited, component);
                components.add(List.copyOf(component));
            }
        }
        return List.copyOf(components);
    }

    static boolean hasDirectedCycle(List<List<Integer>> g) {
        Objects.requireNonNull(g, "graph");
        int[] color = new int[g.size()];
        for (int u = 0; u < g.size(); u++) {
            if (color[u] == 0 && cycleVisit(u, g, color)) {
                return true;
            }
        }
        return false;
    }

    private static boolean cycleVisit(
        int u, List<List<Integer>> g, int[] color
    ) {
        color[u] = 1; // GRAY: currently on recursion stack.
        for (int v : g.get(u)) {
            if (color[v] == 1) {
                return true; // Back edge => directed cycle.
            }
            if (color[v] == 0 && cycleVisit(v, g, color)) {
                return true;
            }
        }
        color[u] = 2; // BLACK: fully processed.
        return false;
    }

    static List<Integer> topologicalOrder(List<List<Integer>> g) {
        Objects.requireNonNull(g, "graph");
        int[] color = new int[g.size()];
        List<Integer> finishOrder = new ArrayList<>();
        for (int u = 0; u < g.size(); u++) {
            if (color[u] == 0) {
                topoVisit(u, g, color, finishOrder);
            }
        }
        Collections.reverse(finishOrder);
        return List.copyOf(finishOrder);
    }

    private static void topoVisit(
        int u, List<List<Integer>> g, int[] color,
        List<Integer> finishOrder
    ) {
        color[u] = 1;
        for (int v : g.get(u)) {
            if (color[v] == 1) {
                throw new IllegalArgumentException(
                    "graph has directed cycle"
                );
            }
            if (color[v] == 0) {
                topoVisit(v, g, color, finishOrder);
            }
        }
        color[u] = 2;
        finishOrder.add(u);
    }

    public static void main(String[] args) {
        int[][] dagEdges = {
            {0, 1}, {0, 2}, {0, 4},
            {1, 3}, {2, 3}, {3, 4},
            {5, 6}
        };
        List<List<Integer>> dag = buildGraph(7, dagEdges, true);

        System.out.println("Recursive DFS from 0: "
            + dfsRecursive(dag, 0));
        System.out.println("Iterative DFS from 0: "
            + dfsIterative(dag, 0));
        System.out.println("DFS path 0 -> 4: "
            + dfsPath(dag, 0, 4));
        System.out.println("DFS path 0 -> 6: "
            + dfsPath(dag, 0, 6));
        System.out.println("Topological order: "
            + topologicalOrder(dag));
        System.out.println("Directed cycle in DAG: "
            + hasDirectedCycle(dag));

        int[][] undirectedEdges = {
            {0, 1}, {1, 2}, {3, 4}, {4, 5}
        };
        List<List<Integer>> undirected =
            buildGraph(7, undirectedEdges, false);
        System.out.println("Undirected components: "
            + componentsUndirected(undirected));

        List<List<Integer>> cyclic = buildGraph(3, new int[][] {
            {0, 1}, {1, 2}, {2, 0}
        }, true);
        System.out.println("Directed cycle in triangle: "
            + hasDirectedCycle(cyclic));
        try {
            topologicalOrder(cyclic);
        } catch (IllegalArgumentException ex) {
            System.out.println("Cycle rejected: " + ex.getMessage());
        }
    }
}
~~~

Compile and run with **JDK 17 or newer**:

~~~bash
javac DfsGraphDemo.java
java DfsGraphDemo
~~~

**Exact Stdout:**

~~~text
Recursive DFS from 0: [0, 1, 3, 4, 2]
Iterative DFS from 0: [0, 1, 3, 4, 2]
DFS path 0 -> 4: [0, 1, 3, 4]
DFS path 0 -> 6: []
Topological order: [5, 6, 0, 2, 1, 3, 4]
Directed cycle in DAG: false
Undirected components: [[0, 1, 2], [3, 4, 5], [6]]
Directed cycle in triangle: true
Cycle rejected: graph has directed cycle
~~~

### Program Design Analysis

**Validated edge reading.** `buildGraph` rejects negative vertex counts, edges lacking two endpoints, or indices outside `[0,V-1]`. With `directed=false`, it adds reverse edges; an undirected self-loop is added once to the vertex's own adjacency list. Subsequent functions assume the constructed adjacency list has valid indices.

**Recursion and stack frames produce the same order.** `dfsRecursive` marks upon entering a visit; `dfsIterative` marks when pushing a frame and stores `nextIndex` per active call. When a child frame completes, the parent frame resumes at the exact next unchecked neighbor. Since both read the same adjacency list, the two discovery lists in stdout are **identical**.

**Directed path, not necessarily shortest.** `dfsPath` sets `parent[v]` only when first discovering v. Despite direct edge 0→4 existing, it returns `[0,1,3,4]` because, by neighbor order, DFS goes deep through 1 first. For minimum edges, use BFS.

**Undirected connected components.** `componentsUndirected` uses the same basic DFS while starting from all unvisited vertices. From `[[0,1,2],[3,4,5],[6]]`, there are **3 components**; vertex 6 is a single-vertex component. This function only means "connected components" in this sense when the **graph is undirected**.

**Directed cycle checking.** `hasDirectedCycle` uses three colors `0,1,2`. For a DAG, every edge points to a finished or unvisited vertex, never to GRAY. For cycle `0→1→2→0`, edge 2→0 points to GRAY and reports true.

**Topological ordering.** `topologicalOrder` appends vertices **after finishing**, then reverses the order. It processes all 7 vertices, including 5 and 6 unreachable from 0; the result still respects every edge. If a cycle is encountered, it throws `IllegalArgumentException` instead of returning a seemingly valid list.

**Recursion limits.** Three features—`dfsRecursive`, `dfsPath`, and cycle/topo analysis—currently use recursive calls, risking `StackOverflowError` on very deep graphs. Only `dfsIterative` demonstrates the call-stack-independent version. When inputs may contain very long edge chains, **all** remaining functions can be converted to explicit frames while preserving the same enter/exit rules.

## 10. Complexity Analysis

Let V be the number of vertices and E the number of edges in the graph (undirected edges are stored twice in adjacency lists, which is still O(E)).

| Operation | Time | Auxiliary Space (excluding graph data) |
|---|---:|---:|
| Build adjacency list | **O(V+E)** | **O(V+E)** to hold graph |
| Single-source DFS | O(V_r+E_r) | O(V) visited and up to O(V) stack |
| Full-graph DFS | **O(V+E)** | **O(V)** visited + stack |
| DFS path reconstruction | **O(V+E)** upper bound | **O(V)** parent, visited + stack |
| Find undirected connected components | **O(V+E)** | **O(V)** visited, stack; O(V) output |
| Directed cycle detection | **O(V+E)** | **O(V)** color + stack |
| Topological order via DFS | **O(V+E)** | **O(V)** color, order, stack |

In the single-source DFS row, \(V_r\) is the number of vertices reachable from the source, and \(E_r\) is the number of edges **outgoing from those vertices inspected by the algorithm**. Including the allocation of `visited[V]` in the Java program, total execution time is **O(V+V_r+E_r)** because initializing an array of length V is needed; the O(V+E) bound still holds. Writing \(O(V_r+E_r)\) typically describes the **traversal work** after initialization.

**Why O(V+E)?** Each vertex is marked discovered at most once. When DFS processes a vertex u, it iterates through `adj[u]`; across the whole run, each adjacency entry is checked once. Total neighbor checks are O(E) for directed graphs or O(2E)=O(E) for undirected graphs.

**Recursion depth:** on a path graph of V vertices, depth can reach O(V), so call stack memory is O(V) and can exceed the JVM's actual stack limit. Iterative frame-based implementation uses O(V) explicit heap memory, avoiding call stack limits at the same depth.

**Storing full order/results:** if recording a V-element list, the output list itself takes O(V) space. If only checking a boolean condition, some result structures can be omitted; the visited array remains necessary in general problems to prevent infinite loops.

Note: if the graph is represented by a **V×V adjacency matrix**, each neighbor lookup may scan V columns, so full-graph traversal typically takes **O(V²)** instead of O(V+E); the O(V+E) advantage here relies on **adjacency lists**.

## 11. How Does DFS Differ from BFS?

| Criterion | DFS | BFS |
|---|---|---|
| Control structure | Stack / recursion | Queue |
| Exploration style | Go deep along one branch, then backtrack | Explore by increasing edge count from source |
| Finding one directed path | Possible | Possible |
| Minimum-edge path on unweighted graph | **Not guaranteed** | **Guaranteed** when marked properly |
| Reachability check | Yes | Yes |
| Undirected connected components | Yes | Yes |
| Directed cycle detection via GRAY/BACK | Well suited | Needs different organization |
| Topological sort via reverse finish | Well suited on DAG | Can use alternatives like Kahn with queue |
| Adjacency list complexity | O(V+E) | O(V+E) |

There is no "DFS is always better than BFS." Choose based on what needs to be computed: DFS fits **ancestor–descendant structure, entry/exit times, and backtracking**; BFS fits **minimum-edge distances** or level-by-level search.

In weighted problems, neither plain DFS nor plain BFS generally solves minimum total-weight shortest paths; choose an algorithm suited to the weights and graph properties.

## 12. Edge Cases and Assumptions to Pin Down

| Situation | Correct Result / Handling |
|---|---|
| Zero-vertex graph, V=0 | All-components traversal can return an empty list; no valid source exists for `DFS(s)` |
| One vertex, no edges | DFS from that vertex returns one element; topological order also has one element |
| Isolated vertex in multi-vertex graph | Unreachable from other sources; forms its own undirected component |
| Undirected graph with one edge | Bidirectional path exists, **not a cycle** merely because the edge is stored twice |
| Self-loop u→u (directed self-loop) | Has a directed cycle |
| Directed graph with only edge 0→1 | 0 reaches 1; 1 does not necessarily reach 0; may be two SCCs |
| DAG with multiple edges converging at v | v is discovered once; multiple parents do not make a cycle |
| Graph with parallel edges u→v | Reachability and topo remain valid; neighbor list repeats, but `visited` prevents reopening v |
| Source equals target | Valid 0-length path `[source]` |
| Unreachable target | Return `[]`; do not trace parent from uninitialized values |
| Different neighbor order | Discovery order/parents can differ; reachability stays the same |
| Very long edge chain | Java recursion can overflow stack; prefer iterative DFS |
| Cyclic directed graph | No full-graph topological order exists; must reject or revise requirement |
| Data contains IDs outside `0..V-1` | Must validate or map labels to valid IDs |

**Isolated vertices are easy to overlook** when code starts only from vertices appearing in the edge list. For example, a graph has V=7 but the edge list never mentions vertex 6: if computing all components or a topological order, vertex 6 must still be included in the graph structure and outer loop.

### Undirected Graphs with Parallel Edges

In an undirected **multigraph**, two distinct edges connecting the same pair u,v can form a length-2 cycle under definitions that distinguish **edges**. When detecting cycles with DFS, merely skipping all occurrences of `v==parent[u]` would also skip the **second edge to the parent**, failing to detect that cycle.

If the problem permits multigraphs and requires cycle/bridge/articulation-point analysis, assign **edge IDs** when building the adjacency list and skip only **the exact tree edge used to enter u**, not all edges to the same neighbor. The Java code currently uses three colors only for **directed graphs**, avoiding this confusion.

## 13. Common Mistakes

1. **Not marking `visited` before recursing**, causing cyclic graphs to loop infinitely.
2. **Not checking `visited` when iterating neighbors**, processing a vertex repeatedly and risking stack overflow.
3. **Calling DFS only from vertex 0** and concluding the whole graph was traversed, missing unreachable components.
4. **Equating directed reachability with undirected connected components**, failing when reverse edges do not exist.
5. **Using DFS tree count to count SCCs**, even though directed graphs have one-way reachability.
6. **Using boolean `visited` to detect directed cycles**, confusing edges to finished vertices with back edges.
7. **Using three-color cycle detection on undirected graphs without handling the parent edge**.
8. **Reversing discovery order to make a topological order**, instead of reversing **finish** order and checking acyclicity.
9. **Attempting topological sort on a cyclic graph** without throwing an error.
10. **Using DFS for minimum-edge paths**, even though DFS can take a long detour before a direct edge.
11. **Setting `parent[v]` every time v is seen**, rather than when v is **newly discovered**, potentially breaking the parent tree and creating loops during reconstruction.
12. **Not checking whether target was visited** before tracing parent from an unreachable vertex.
13. **Confusing a LIFO stack with a FIFO queue** or using the wrong end of `ArrayDeque`, turning traversal into BFS or an unintended order.
14. **Pushing neighbors in forward order and expecting exact recursive DFS order**, forgetting that a stack reverses pop order.
15. **Marking all neighbors on push in a simple vertex stack** and assuming order always matches recursion, even on graphs with cross edges.
16. **Forgetting to reset `visited` between independent DFS queries**, causing subsequent runs to see vertices from the earlier run as "visited."
17. **Dropping isolated vertices from the graph** by creating adjacency lists only for IDs present in edges.
18. **Silently sorting neighbors without stating it**, causing stdout to differ from specified traversal order.
19. **Ignoring Java recursion limits**, triggering `StackOverflowError` on long paths.
20. **Assuming O(V+E) time for all representations**, forgetting that an adjacency matrix can cost O(V) per vertex scan.
21. **Conflating parallel edges with a single edge** in problems requiring edge IDs, breaking cycle/bridge analysis.
22. **Counting time solely by vertices**, ignoring the total number of edges scanned.

## 14. When to Extend DFS into Other Algorithms?

Basic DFS only marks, records order, traverses, and backtracks. Many algorithms add just a few variables:

- **Directed cycles:** add WHITE/GRAY/BLACK colors, look for edges to GRAY.
- **Topological sort on DAG:** record into output at **finish time**, then reverse and reject cycles.
- **Bridges and articulation points in undirected graphs:** add discovery times `tin[u]` and `low[u]` values, distinguish tree/back edges, and check cut conditions; be especially careful with parallel edges.
- **SCC:** Kosaraju uses DFS finish order and the transpose graph; Tarjan tracks discovery/lowlink indices plus a component stack. This is an advanced algorithm and cannot be replaced by boolean `visited` alone.
- **Path finding and tracing:** add `parent[v]` for newly discovered vertices; returns one path with no optimality guarantee.
- **State-space graphs of other problems:** if each configuration is a vertex, DFS checks reachability; design state marking properly to avoid repeats.

These extensions share the **go deep, then finish** mechanism, yet each problem has its own **invariants and correctness conditions**. Do not copy a DFS template while ignoring the meaning of `low`, `color`, `parent`, or finish timing.

## 15. Workflow for Solving a New DFS Problem

1. **Read the graph specification:** directed or undirected, simple or multigraph, self-loops allowed, what range are vertex labels?
2. **Choose representation:** adjacency list is usually efficient for sparse graphs and gives O(V+E); decide neighbor order.
3. **Determine scope:** only from source s or all vertices? Are isolated vertices considered?
4. **Determine required outputs:** reachability, discovery order, path, components, cycles, topological order... each needs specific state.
5. **Choose recursive or iterative DFS:** account for maximum depth and JVM stack limits.
6. **State the `visited` invariant:** mark once at discovery; inspect all neighbors in valid edge directions.
7. **If `parent` is needed:** assign only when meeting an unvisited vertex, keep unchanged until tracing.
8. **If finish/color is needed:** record events at the right moment, distinguish GRAY and BLACK in directed graphs.
9. **If returning a path:** verify target is reachable and reverse the parent chain; do not label DFS output "shortest."
10. **Test graphs with cycles, multiple components, isolated vertices, self-loops, and converging edges**.
11. **Cross-check output with a small oracle:** verify each vertex is discovered once, every edge in returned paths actually exists, and topological order respects every edge.
12. **Account for cost in V and E**, including graph representation, `visited` arrays, stack, and result lists.

## 16. Self-Check Exercises

**Exercise 1 — DFS Order.** Given edges `0→1`, `0→2`, `1→3`, `2→3` and `adj[0]=[1,2]`, in what order does recursive DFS from 0 discover vertices?

*Answer:* **[0,1,3,2]**. From 0 it visits 1 first, reaching 3; upon returning to 0 it checks 2. Edge 2→3 does not trigger a second discovery of 3.

**Exercise 2 — Non-Optimal Path.** In the main example there is a direct edge 0→4. Why can `dfsPath(0,4)` still return `[0,1,3,4]`?

*Answer:* Because DFS visits neighbor 1 before neighbor 4, so 4 is first discovered via 1→3. `parent` records a path along the discovery tree, not optimizing edge count.

**Exercise 3 — Disconnected Graph.** If DFS from 0 visits only 5 out of 7 vertices, what must be done to analyze the whole graph?

*Answer:* Iterate u from 0 to V-1; at each **unvisited** u, start a new DFS. Note that for directed graphs, the number of DFS trees is not necessarily the number of SCCs.

**Exercise 4 — GRAY vs BLACK.** In a directed graph, how do an edge to GRAY v and an edge to BLACK v differ when detecting cycles?

*Answer:* An edge to **GRAY** points back to an active ancestor, confirming a directed cycle. An edge to **BLACK** only points to a finished vertex; it is not enough to conclude a cycle.

**Exercise 5 — Topological Sort.** Can you take discovery order and reverse it to obtain a topological order? Which list should be used?

*Answer:* **Not in general.** You must use the **finish list** (vertices recorded once all neighbors are processed), reverse it, and report no valid topological order if a cycle is found.

**Exercise 6 — Iterative Stack.** Why can pushing neighbors 1,2,3 and popping with a stack yield order 3,2,1?

*Answer:* Stacks are **LIFO**, so vertices pushed later are popped earlier. To reliably match recursive DFS even with cross edges, use frames storing the **next neighbor** as in the Java code, rather than only reversing push order.

**Exercise 7 — Undirected Components.** A graph has edges 0—1, 1—2, 3—4 and an isolated vertex 5. How many connected components does it have?

*Answer:* **3**: `{0,1,2}`, `{3,4}`, `{5}`.

**Exercise 8 — Bidirectional.** A directed graph has only edge 0→1. Do the two vertices belong to the same SCC?

*Answer:* **No.** There is path 0→1 but no path 1→0. They are in the same **weakly** connected component when edge direction is ignored.

**Exercise 9 — Complexity.** Why does adjacency-list DFS take O(V+E) rather than O(VE)?

*Answer:* Each vertex is expanded once; all adjacency lists combined have O(E) entries (or 2E undirected), and each entry is inspected once. Total is O(V+E), excluding output proportional to vertex count.

**Exercise 10 — Deep Chain.** If a graph is a path of hundreds of thousands of vertices, which DFS version should be considered in Java?

*Answer:* **Iterative DFS with an explicit stack**, because recursive DFS can cause `StackOverflowError`. If recursive order must be preserved, use a frame stack storing the neighbor position.

**Summary:** DFS explores graphs with a **go deep first, backtrack later** strategy, governed by the core rule: **mark vertices immediately upon discovery**. Both recursion and frame stacks traverse in **O(V+E)** on adjacency lists; DFS from a single source alone does not cover a disconnected graph. **`parent`** yields a path without guaranteeing shortest length; **GRAY/BLACK** detects directed cycles; **reversing finish order** produces a topological order on a DAG. To use DFS correctly, always fix **edge direction, neighbor order, discovery/finish timing, and the exact meaning of visited state**.
