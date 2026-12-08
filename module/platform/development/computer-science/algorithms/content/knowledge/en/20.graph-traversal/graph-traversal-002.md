# Breadth-First Search (BFS)

## 1. What is BFS?

**Breadth-First Search (BFS)** is a graph traversal algorithm that explores vertices layer by layer starting from one or more source vertices. The algorithm uses a **FIFO (First In, First Out) queue**: vertices added to the queue earlier are popped and processed earlier. That structure differs from the stack/recursion commonly used in DFS, and it is what gives BFS its important distance property.

Typical problems:

- Check whether a vertex is **reachable** from a source vertex.
- List reachable vertices and compute the **minimum number of edges** from the source to each vertex.
- Find and reconstruct **a shortest path** in an unweighted graph.
- Traverse the **connected components** of an undirected graph, including isolated vertices.
- Find the distance to the **nearest source** when there are multiple starting points (multi-source BFS).
- Find paths on a grid, maze, or state space where every move costs one unit.
- Check whether an undirected graph is bipartite, assign vertex levels, or simulate step-by-step propagation over time.

BFS guarantees the shortest path **by edge count** on unweighted graphs or graphs where every edge has the same positive cost. If edges have different weights, a path with fewer edges can be **more expensive** than a path with more edges; standard BFS does not replace Dijkstra or weighted shortest-path algorithms.

### Visualizing by Layers

From a starting vertex s:

~~~text
Layer 0: s itself
Layer 1: unvisited neighbors of s
Layer 2: new vertices requiring two edges from s
Layer 3: new vertices requiring three edges from s
...
~~~

BFS resolves layers 0, 1, 2... in order. The queue holds vertices that have been discovered but whose neighbors have not yet been fully checked. Because every edge costs one unit, vertices at layer d are always processed before the algorithm begins popping vertices at layer d+1.

Do not confuse **traversing the entire graph** with **single-source BFS**: if the graph is disconnected, a single BFS only reaches one part of the graph.

## 2. Graph Representation for Traversal

A graph G=(V,E) consists of vertex set V and edge set E. Vertices are usually indexed 0..n-1 with n=|V|. BFS needs the operation "find the neighbors of u."

**Adjacency list:** for each u, store the set or list of v having an edge u→v. This suits sparse graphs and takes O(V+E) memory. Each vertex is processed at most once, so the total number of adjacent entries scanned is O(E), including both entries of an undirected edge.

**Adjacency matrix:** matrix[u][v] indicates whether an edge exists. It requires O(V²) memory; finding all neighbors of u may require scanning all V columns. When traversing the entire graph, matrix-based BFS typically takes O(V²) time.

### Directed and Undirected Edges

For an **undirected** edge (u,v), when building the adjacency list you must add:

~~~text
adj[u].add(v)
adj[v].add(u)
~~~

For a **directed** edge u→v, only add v to adj[u] unless edge v→u also exists in the input. BFS always respects edge direction. For example, if a graph only contains 0→1, BFS from 0 reaches 1, while BFS from 1 does not reach 0.

BFS on a directed graph reveals **reachability** from the source; it does not automatically find **strongly connected components (SCCs)**. To find SCCs, use Kosaraju or Tarjan; do not confuse them with undirected connected components.

### Graph Used Throughout This Lesson

Consider 7 vertices 0..6 and 6 undirected edges added in order:

~~~text
(0,1) (0,2) (1,3) (2,3) (2,4) (4,5)
~~~

Corresponding adjacency list:

~~~text
0: [1,2]
1: [0,3]
2: [0,3,4]
3: [1,2]
4: [2,5]
5: [4]
6: []
~~~

Vertex 6 is isolated. The graph has two components: {0,1,2,3,4,5} and {6}. BFS from 0 will not see vertex 6 without an outer loop iterating over other sources.

**Neighbor order affects BFS visit order**, but does not change shortest distances. If a specific order is required, specify how the adjacency list is built or sort the adjacency lists.

## 3. State Variables of BFS

A standard implementation maintains:

- **queue:** FIFO queue of vertices that are discovered and waiting to be expanded.
- **visited[v]:** true if vertex v has been discovered.
- **distance[v]:** minimum number of edges from source to v; -1 can represent unreachable.
- **parent[v]:** the vertex that led to the first discovery of v; used to reconstruct a shortest path.

You can use `distance[v] != -1` **instead of** a separate `visited[v]` array to avoid storing an extra array.

Algorithm:

~~~text
bfs(adj, source):
    for v in all vertices:
        distance[v] = -1
        parent[v] = -1

    distance[source] = 0
    queue = FIFO()
    queue.addLast(source)

    while not queue.isEmpty():
        u = queue.removeFirst()

        for v in adj[u]:
            if distance[v] != -1:
                continue

            distance[v] = distance[u] + 1
            parent[v] = u
            queue.addLast(v)

    return distance, parent
~~~

**Crucial point:** mark visited or assign distance **right when adding v to the queue**, without waiting until v is popped. This guarantees each vertex is enqueued once, `parent` is not overwritten by multiple neighbors, and the queue does not bloat with duplicate vertices.

For example, consider a cycle 0–1–2–0. If you enqueue on every edge without checking visited, the algorithm can loop forever; if you mark on dequeue without checking discovered state, the same vertex can be added multiple times.

Standard BFS is an **iterative** algorithm and does not require recursion. In Java, `ArrayDeque<Integer>` provides `addLast` and `removeFirst` with queue semantics; using a `Stack` or pushing/popping at the same end is no longer layered BFS.

## 4. Tracing Queue, Distance, and Parent

BFS starting from 0 on the 7-vertex graph:

~~~text
queue = [0]
distance[0] = 0
parent[0] = -1
~~~

Dequeue steps:

| Popped Vertex | Newly Discovered Vertices | Queue After Processing | Recorded |
| --- | --- | --- | --- |
| 0 | 1,2 | [1,2] | d[1]=1, d[2]=1 |
| 1 | 3 | [2,3] | d[3]=2 |
| 2 | 4 | [3,4] | d[4]=2 |
| 3 | none | [4] | — |
| 4 | 5 | [5] | d[5]=3 |
| 5 | none | [] | — |

Result with the exact adjacency list order above:

~~~text
order    = [0,1,2,3,4,5]
distance = [0,1,1,2,2,3,-1]
parent   = [-1,0,0,1,2,4,-1]
~~~

The layers are:

~~~text
Layer 0: [0]
Layer 1: [1,2]
Layer 2: [3,4]
Layer 3: [5]
Unreachable: [6]
~~~

Vertex 3 is discovered via 1 before BFS inspects edge 2–3; hence `parent[3]=1`. However, the path 0→2→3 also has length two edges and is also a shortest path. If neighbor order changes, `parent[3]` can change; `distance[3]=2` stays the same.

**Visit order depends on tie-breaking**, whereas distances and the reachable set are mathematical properties of the graph and source.

### Tracking Levels Using Queue Size

An alternative to `distance` when you only need level-by-level traversal:

~~~text
level = 0
while queue not empty:
    countThisLevel = queue.size()
    repeat countThisLevel times:
        u = queue.removeFirst()
        process u at level
        enqueue unseen neighbors
    level++
~~~

The subtle point is capturing `queue.size()` **before** starting the level and processing only that many vertices. Vertices added during processing belong to the **next** level. However, if `distance` is already stored, assigning `distance[v]=distance[u]+1` is usually simpler.

## 5. Why Does BFS Guarantee Shortest Distances?

Suppose every edge costs one unit. Consider the number of edges on paths from s to v.

**Base case:** `source` has `distance=0`, and no path has fewer than 0 edges.

**Inductive step by layers:** assume all vertices in layers less than or equal to d have been discovered with exact distances. When BFS pops u with `distance[u]=d`, each undiscovered neighbor v receives `distance[v]=d+1`. That corresponds to an actual path of length d+1 edges. If v had a shorter path, its length would be at most d; the vertices along that shorter path would have been explored in earlier layers, so v would already be marked, contradicting that v is newly discovered.

Because FIFO maintains non-decreasing layer order, the algorithm never skips a path with fewer edges when first assigning distance. Thus **`distance[v]` assigned on the first enqueue is optimal**.

Another perspective: any path from s to a vertex d+1 edges away must have its immediately preceding vertex at distance at most d. BFS has already expanded all vertices in layers ≤d before expanding larger layers, so v cannot first be discovered at distance >d+1.

**Termination:** with finite V, each vertex is enqueued at most once and each dequeue processes finitely many incident edges, so the loop terminates. If any reachable vertex remained undiscovered, consider a path from `source` to it: the start is visited, and each edge expansion along the path must enqueue the next vertex, a contradiction.

This proof **does not carry over verbatim** when edges have varying weights. For example, direct edge s→t with cost 100, and s→a cost 1, a→t cost 1. BFS favors s→t because it has only one edge, even though total cost 100 exceeds 2 for s→a→t. To optimize total weight, use an appropriate weighted algorithm.

## 6. Reconstructing a Shortest Path

Whenever BFS first discovers v from u, record:

~~~text
distance[v] = distance[u] + 1
parent[v] = u
~~~

After BFS finishes, to find a path from `source` to `target`:

1. If `distance[target]=-1`, there is no path: return an empty list or report unreachable.
2. If reachable, start at `target` and follow `parent[v]` repeatedly until reaching -1.
3. Reverse the list because this process collects vertices from target back to source.

Example for `target=5`:

~~~text
parent[5]=4
parent[4]=2
parent[2]=0
parent[0]=-1

Backtrack:     [5,4,2,0]
Reversed:      [0,2,4,5]
Edge count:    3
~~~

For `target=6`, `distance[6]=-1` and the path is empty. For `target=source`, `distance=0` and the path contains only `[source]`; **do not** use `parent[target]==-1` to conclude unreachable because `source` itself also has `parent=-1`.

The `parent` array forms a **BFS tree** over reachable vertices, storing one shortest path to each vertex (except the source). If multiple paths have the same length, it keeps only one. To **count or enumerate all shortest paths**, you must store additional information and cannot rely on a single parent.

## 7. Traversing the Whole Graph and Connected Components

Running BFS only from `source=0` leaves the isolated vertex 6 unvisited. To process every vertex of an **undirected graph**, add an outer loop:

~~~text
visited[v] = false for all vertices
components = []

for start in vertices:
    if visited[start]:
        continue

    component = []
    mark visited[start]
    queue.addLast(start)

    while queue not empty:
        u = queue.removeFirst()
        component.add(u)
        for v in adj[u]:
            if not visited[v]:
                mark visited[v]
                queue.addLast(v)

    components.add(component)
~~~

Each BFS pass expands exactly one undirected connected component because all vertices within a component have paths to one another; vertices in other components have no connecting edges. On the sample graph, the result is:

~~~text
[[0,1,2,3,4,5],[6]]
~~~

An isolated vertex forms a single-vertex component. An empty graph has an empty component list; whether "an empty graph is connected" depends on convention, so any boolean connectivity problem must state its convention clearly.

**Directed graph warning:** this outer loop does not yield SCCs. An SCC is a set of vertices where every pair has directed paths in both directions. Standard BFS reachability only confirms one direction. Never relabel the output as "SCC" unless you used an appropriate algorithm.

## 8. Multi-Source BFS

When there are multiple starting sources and all edges have equal cost, we often want:

~~~text
distance[v] = min(distance(s,v)) for all s in sources
~~~

Instead of running one BFS per source and taking the minimum, **seed all sources into the queue at layer 0**:

~~~text
distance[v] = -1 for all v
parent[v] = -1 for all v
queue = empty

for s in sources:
    if distance[s] == -1:
        distance[s] = 0
        queue.addLast(s)

run the usual FIFO BFS
~~~

This is a single BFS pass. When `v`'s distance is assigned for the first time, `v` has been discovered from the nearest source by edge count. If two sources are equidistant, whichever source's wave expands first can be chosen as parent/owner; **the minimum distance does not change**.

With the sample graph and sources `[0,5]`:

~~~text
source 0, source 5: distance=0
vertices 1,2 are 1 edge from 0
vertex 4 is 1 edge from 5
vertex 3 is 2 edges from nearest source
vertex 6 is unreachable

distance = [0,1,1,2,1,0,-1]
~~~

**Do not run BFS from 0 to completion and then from 5 reusing the same `visited` without allowing updates.** That could preserve distances from 0 even when source 5 is closer. Proper multi-source BFS starts simultaneously from all sources.

If sources start at different times or edges have different weights, setting every source to `distance=0` may not model the problem accurately; you must model the costs and choose a suitable algorithm.

## 9. BFS on Grids and Mazes

An R×C grid is an **implicit graph**. Each walkable cell is a vertex; two cells share an edge if the rules allow moving directly from one to the other. You do not need to build a full adjacency list; just generate neighbor cells when dequeuing a cell.

Standard four directions:

~~~text
dr = [ 1, 0,-1, 0]   // down, right, up, left
dc = [ 0, 1, 0,-1]

for k in 0..3:
    nr = r + dr[k]
    nc = c + dc[k]

    if inBounds(nr,nc) AND notWall(nr,nc)
       AND distance[nr][nc] == -1:
        distance[nr][nc] = distance[r][c] + 1
        parent[nr][nc] = (r,c)
        queue.add((nr,nc))
~~~

**You must check bounds before accessing `grid[nr][nc]`.** With unit-cost steps, BFS finds the minimum number of steps. If cells have different costs, or special teleport moves have costs other than 1, reconsider the state graph and algorithm.

Example 3-row, 4-column grid:

~~~text
S..#
.#..
...T
~~~

S is at (0,0), T is at (2,3), and `#` denotes walls. Trying directions in order **down, right, up, left**, a shortest path is:

~~~text
(0,0) -> (1,0) -> (2,0) -> (2,1) -> (2,2) -> (2,3)
~~~

The path has **6 cells and 5 steps**. The Manhattan distance between start and end is |2-0|+|3-0|=5, so no four-directional path can take fewer than 5 steps; the path above achieves that lower bound.

If the start or target is blocked, return -1 and an empty path; if S=T and unblocked, the step count is 0 and the path contains one cell. If 8 directions are allowed or diagonal corner-cutting across walls is forbidden, neighbor-generation rules must be stated explicitly.

## 10. BFS on Implicit State Spaces

Not every BFS problem has vertices listed explicitly. Each **valid configuration** can be treated as a vertex:

- An integer x with transitions x→x+1, x→x-1, x→2x within a finite domain.
- A character's grid position paired with which keys have been collected.
- Board puzzle states, strings, or toggleable light configurations.
- A robot's position paired with facing direction, remaining jumps, or current vehicle type.

Each valid operation is an edge. If **each operation costs one unit**, BFS finds the minimum number of operations to reach a target state.

### The Visited Key Must Capture Enough Information

Suppose a maze has doors that only open after picking up a key. Two visits to the same cell `(r,c)` can differ:

~~~text
(r,c,hasKey=false)
(r,c,hasKey=true)
~~~

They have different sets of valid next moves. If you only mark `visited[r][c]`, a later visit carrying the key can be wrongly skipped, causing the algorithm to miss valid paths. The state key must include position **and** future-affecting information, e.g., `(row,col,hasKey)`.

With K independent keys, a K-bit bitmask can be used, expanding the potential state space to R×C×2^K. BFS is no longer O(RC) if each cell has multiple tool states; you must analyze the actual explored state space.

### Bidirectional BFS

When finding a path between one source and one target, and **state transitions can be generated appropriately in both directions**, bidirectional BFS expands from both ends and looks for a meeting point. It can reduce the number of visited states in high-branching spaces, but requires proper frontier intersection, a reversed graph for directed edges, and a stopping condition that preserves optimality. Never arbitrarily run two BFS passes and add distances to different points.

## 11. Time and Space Complexity

With an adjacency list, standard BFS has:

~~~text
Time: O(V + E)
Auxiliary space: O(V) for queue, distance, parent/visited
Space to store adjacency list: O(V + E)
~~~

Reason: each vertex enters the queue at most once, so there are at most V dequeues. When dequeuing a vertex u, BFS iterates over u's neighbor list. The total length of all adjacency lists is E for a directed graph or 2E for an undirected graph. Adding initialization of V-element arrays gives O(V+E).

A disconnected graph with an outer loop traversing all components still takes O(V+E), because **global `visited`** ensures no vertex is expanded twice; it is not O(V×(V+E)).

With an adjacency matrix, scanning V cells per row for up to V vertices can take O(V²). For an R×C grid with 4 neighbors per cell, time/auxiliary space is O(RC), excluding expanded state dimensions such as `hasKey`.

### Output Cost

Tracing `parent` for a d-edge path takes O(d+1) time and O(d+1) space to store vertices. If there are multiple target queries from the same source, run BFS once in O(V+E), then each query takes O(1) to look up distance and O(d+1) if outputting the path.

Storing full paths inside the queue is unnecessary and easily costs O(length of path) per expansion. The `parent` array stores one predecessor per vertex, sufficient to reconstruct one shortest path.

### Java Practicalities

`ArrayDeque<Integer>` incurs `Integer` object boxing; for huge graphs, GC overhead can be noticeable. An `int` array queue with `head/tail` pointers can be more efficient, though bounds must be handled carefully. BFS avoids deep recursion stacks and therefore generally handles larger graphs than recursive DFS, provided queue memory suffices.

If a graph has V physical vertices but the implicit state count grows with a bitmask, do not misstate complexity as O(V+E) of the original physical graph. Here V and E must refer to the **actual states and transitions** of the chosen model.

## 12. Java 17 – Complete Program

The Java file below demonstrates four operations: single-source BFS, multi-source BFS, listing undirected components, and finding the shortest path on a grid. All examples use **0-based vertex indexing**. Inputs are structured so outputs have deterministic order.

Save the full code in **BfsTraversalDemo.java**:

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public class BfsTraversalDemo {

    record BfsResult(List<Integer> order, int[] distance,
                     int[] parent) {}

    record GridResult(int steps, List<String> path) {}

    // Build adjacency list for an UNDIRECTED graph.
    static List<List<Integer>> undirectedGraph(
            int n, int[][] edges) {
        if (n < 0) {
            throw new IllegalArgumentException("n must be nonnegative");
        }
        Objects.requireNonNull(edges, "edges");

        List<List<Integer>> graph = new ArrayList<>();
        for (int i = 0; i < n; i++) {
            graph.add(new ArrayList<>());
        }
        for (int[] edge : edges) {
            if (edge == null || edge.length != 2) {
                throw new IllegalArgumentException("invalid edge");
            }
            int u = edge[0], v = edge[1];
            if (u < 0 || u >= n || v < 0 || v >= n) {
                throw new IllegalArgumentException("vertex out of range");
            }
            graph.get(u).add(v);
            graph.get(v).add(u);
        }
        return graph;
    }

    private static void checkSource(int n, int source) {
        if (source < 0 || source >= n) {
            throw new IllegalArgumentException("source out of range");
        }
    }

    static BfsResult bfs(List<List<Integer>> graph, int source) {
        return multiSourceBfs(graph, new int[]{source});
    }

    static BfsResult multiSourceBfs(
            List<List<Integer>> graph, int[] sources) {
        Objects.requireNonNull(graph, "graph");
        Objects.requireNonNull(sources, "sources");

        int n = graph.size();
        int[] distance = new int[n];
        int[] parent = new int[n];
        Arrays.fill(distance, -1);
        Arrays.fill(parent, -1);

        ArrayDeque<Integer> queue = new ArrayDeque<>();
        List<Integer> order = new ArrayList<>();

        for (int source : sources) {
            checkSource(n, source);
            if (distance[source] != -1) {
                continue;
            }
            distance[source] = 0;
            queue.addLast(source);
        }

        while (!queue.isEmpty()) {
            int u = queue.removeFirst();
            order.add(u);
            for (int v : graph.get(u)) {
                if (distance[v] != -1) {
                    continue;
                }
                distance[v] = distance[u] + 1;
                parent[v] = u;
                queue.addLast(v);
            }
        }
        return new BfsResult(List.copyOf(order), distance, parent);
    }

    static List<Integer> restorePath(
            BfsResult result, int target) {
        Objects.requireNonNull(result, "result");
        int[] distance = result.distance();
        if (target < 0 || target >= distance.length) {
            throw new IllegalArgumentException("target out of range");
        }
        if (distance[target] == -1) {
            return List.of();
        }

        List<Integer> reversed = new ArrayList<>();
        for (int v = target; v != -1; v = result.parent()[v]) {
            reversed.add(v);
        }
        Collections.reverse(reversed);
        return List.copyOf(reversed);
    }

    // Call this ONLY for an UNDIRECTED graph.
    static List<List<Integer>> connectedComponentsUndirected(
            List<List<Integer>> graph) {
        Objects.requireNonNull(graph, "graph");
        int n = graph.size();
        boolean[] visited = new boolean[n];
        List<List<Integer>> components = new ArrayList<>();

        for (int start = 0; start < n; start++) {
            if (visited[start]) {
                continue;
            }
            ArrayDeque<Integer> queue = new ArrayDeque<>();
            List<Integer> component = new ArrayList<>();
            visited[start] = true;
            queue.addLast(start);

            while (!queue.isEmpty()) {
                int u = queue.removeFirst();
                component.add(u);
                for (int v : graph.get(u)) {
                    if (!visited[v]) {
                        visited[v] = true;
                        queue.addLast(v);
                    }
                }
            }
            components.add(List.copyOf(component));
        }
        return List.copyOf(components);
    }

    // '#' is a wall, all other cells are walkable.
    // Try neighbors in order: down, right, up, left.
    static GridResult shortestGridPath(
            char[][] grid, int sr, int sc, int tr, int tc) {
        Objects.requireNonNull(grid, "grid");
        if (grid.length == 0 || grid[0] == null
                || grid[0].length == 0) {
            throw new IllegalArgumentException("empty grid");
        }

        int rows = grid.length;
        int cols = grid[0].length;
        for (char[] row : grid) {
            if (row == null || row.length != cols) {
                throw new IllegalArgumentException("nonrectangular grid");
            }
        }
        if (sr < 0 || sr >= rows || tr < 0 || tr >= rows
                || sc < 0 || sc >= cols || tc < 0 || tc >= cols) {
            throw new IllegalArgumentException("cell out of range");
        }
        if (grid[sr][sc] == '#' || grid[tr][tc] == '#') {
            return new GridResult(-1, List.of());
        }

        int[][] distance = new int[rows][cols];
        int[][] parent = new int[rows][cols];
        for (int r = 0; r < rows; r++) {
            Arrays.fill(distance[r], -1);
            Arrays.fill(parent[r], -1);
        }

        int[] dr = {1, 0, -1, 0};
        int[] dc = {0, 1, 0, -1};
        ArrayDeque<Integer> queue = new ArrayDeque<>();

        distance[sr][sc] = 0;
        queue.addLast(sr * cols + sc);

        while (!queue.isEmpty()) {
            int current = queue.removeFirst();
            int r = current / cols;
            int c = current % cols;
            if (r == tr && c == tc) {
                break;
            }
            for (int k = 0; k < 4; k++) {
                int nr = r + dr[k];
                int nc = c + dc[k];
                if (nr < 0 || nr >= rows || nc < 0 || nc >= cols
                        || grid[nr][nc] == '#'
                        || distance[nr][nc] != -1) {
                    continue;
                }
                distance[nr][nc] = distance[r][c] + 1;
                parent[nr][nc] = current;
                queue.addLast(nr * cols + nc);
            }
        }

        if (distance[tr][tc] == -1) {
            return new GridResult(-1, List.of());
        }
        List<String> reversed = new ArrayList<>();
        int current = tr * cols + tc;
        while (current != -1) {
            int r = current / cols;
            int c = current % cols;
            reversed.add("(" + r + "," + c + ")");
            current = parent[r][c];
        }
        Collections.reverse(reversed);
        return new GridResult(
                distance[tr][tc], List.copyOf(reversed));
    }

    public static void main(String[] args) {
        List<List<Integer>> graph = undirectedGraph(7,
                new int[][]{
                        {0, 1}, {0, 2}, {1, 3},
                        {2, 3}, {2, 4}, {4, 5}
                });

        BfsResult single = bfs(graph, 0);
        System.out.println("BFS order = " + single.order());
        System.out.println("distance = " +
                Arrays.toString(single.distance()));
        System.out.println("parent = " +
                Arrays.toString(single.parent()));
        System.out.println("path 0->5 = " + restorePath(single, 5));
        System.out.println("path 0->6 = " + restorePath(single, 6));
        System.out.println("components = " +
                connectedComponentsUndirected(graph));

        BfsResult multi = multiSourceBfs(graph, new int[]{0, 5});
        System.out.println("multi-source distance = " +
                Arrays.toString(multi.distance()));

        char[][] maze = {
                {'S', '.', '.', '#'},
                {'.', '#', '.', '.'},
                {'.', '.', '.', 'T'}
        };
        GridResult grid = shortestGridPath(maze, 0, 0, 2, 3);
        System.out.println("grid steps = " + grid.steps());
        System.out.println("grid path = " + grid.path());

        try {
            bfs(graph, 7);
        } catch (IllegalArgumentException ex) {
            System.out.println("invalid source: " + ex.getMessage());
        }
    }
}
~~~

Compile and run with JDK 17 or higher:

~~~bash
javac BfsTraversalDemo.java
java BfsTraversalDemo
~~~

**Exact Stdout:**

~~~text
BFS order = [0, 1, 2, 3, 4, 5]
distance = [0, 1, 1, 2, 2, 3, -1]
parent = [-1, 0, 0, 1, 2, 4, -1]
path 0->5 = [0, 2, 4, 5]
path 0->6 = []
components = [[0, 1, 2, 3, 4, 5], [6]]
multi-source distance = [0, 1, 1, 2, 1, 0, -1]
grid steps = 5
grid path = [(0,0), (1,0), (2,0), (2,1), (2,2), (2,3)]
invalid source: source out of range
~~~

### Output Explanation and API Contract

- `BfsResult.order` contains the **dequeue** order. With the edge addition order above, the result is `[0,1,2,3,4,5]`.
- `BfsResult.distance` uses `-1` for unreachable. The source vertex has `distance=0` and `parent=-1`; vertex 6 has `distance=-1` and `parent=-1`, so `restorePath` must check **`distance`**.
- BFS from 0 yields `parent[3]=1`, even though there is also a shortest path to 3 through 2.
- `connectedComponentsUndirected` is only for **undirected** graphs like the one built in `main`; it is not an SCC algorithm.
- Multi-source simultaneously assigns distance 0 to 0 and 5; vertex 4 is therefore only one edge away from the nearest source.
- `GridPath` takes 5 steps across 6 cells, matching the Manhattan lower bound. Every cell other than `'#'` is treated as walkable.
- Source 7 is outside `[0,6]`, so `bfs` throws `IllegalArgumentException` and `main` prints the message.

**Notable limitations:** `bfs` and `multiSourceBfs` assume the passed adjacency list already contains valid vertex indices; the `undirectedGraph` builder validates every edge, while a graph constructed from an untrusted source should be validated separately before traversal. `BfsResult` holds `int[]` arrays that could be mutated by callers; the example only reads the arrays. For an immutable API, return defensive copies on access or expose an unmodifiable view.

Duplicate sources are seeded once; empty sources return an all-`-1` distance array. An empty graph has empty components, though `bfs(graph,0)` rejects source 0. `GridPath` checks rectangular grids and coordinates; if the target cell is unreachable, it returns `-1` steps and an empty path.

## 13. Comparing BFS with DFS, Dijkstra, and 0–1 BFS

| Algorithm | Expansion Priority | Optimality Guarantee | Typical Scope |
| --- | --- | --- | --- |
| BFS | FIFO queue | Minimum edges when all edges have equal cost | Unweighted graphs |
| DFS | Stack or recursion | Not distance-optimal in general | Deep search, cycles, structural problems |
| Multi-source BFS | Queue, all sources at layer 0 | Distance to nearest source | Propagation and distances |
| 0–1 BFS | Double-ended deque | Minimum total cost with 0 or 1 edge weights | Binary-weighted graphs |
| Dijkstra | Priority queue by distance | Minimum total cost with non-negative weights | Weighted graphs |
| Bellman–Ford | Repeated edge relaxation | Handles negative edges if no reachable negative cycle destroys finite solutions | Graphs with negative edges |

DFS can go very deep down one branch before backtracking to a branch that leads to a closer target. BFS visits by distance layers and thus fits problems asking for minimum steps.

**0–1 BFS** is not standard FIFO BFS: 0-cost edges push to the **front of the deque**, 1-cost edges push to the **back of the deque**, and distances must be updated when a better path is found. If edges have weights like 2, 5, 100..., 0–1 BFS is not the right algorithm either.

Dijkstra prioritizes by total cost rather than edge count. Bellman–Ford can detect the impact of negative cycles in the reachable region; when a repeatable negative cycle precedes the target, a "shortest path" by total weight may have no finite minimum.

## 14. Important Variants

### Counting Shortest Paths

If you want to know how many shortest paths exist from `source` to `v`, you can maintain `ways[v]`:

~~~text
distance[source] = 0
ways[source] = 1

while queue not empty:
    u = dequeue
    for v in adj[u]:
        if distance[v] == -1:
            distance[v] = distance[u] + 1
            ways[v] = ways[u]
            enqueue(v)
        else if distance[v] == distance[u] + 1:
            ways[v] += ways[u]
~~~

The second condition adds shortest paths arriving through another parent at the same depth. Do not enqueue `v` again; only increment `ways`. If the graph has **parallel edges**, this formula counts distinct edge sequences; if the problem counts paths by vertex sequence, duplicate edges must be deduplicated accordingly. The path count can grow very large, so use `BigInteger` or a required modulus.

If the problem only asks for one path, `parent[v]` suffices; to count all paths, a single `parent` is **insufficient**.

### Bipartite Graph Check

For an **undirected** graph, assign colors 0/1 to each vertex using BFS:

1. Pick an uncolored vertex in a component, color it 0, and enqueue it.
2. For an edge u–v, if v is uncolored, assign `color[v]=1-color[u]`.
3. If v is already colored and `color[v]==color[u]`, the graph is **not bipartite**.
4. If no conflict occurs across all components, the graph is bipartite.

A self-loop causes an immediate conflict because a vertex cannot differ in color from itself; an odd cycle also causes a conflict. You must check **all components**, not just the component containing `source=0`.

### Stopping BFS Early at One Target

If you only need the distance or one path to `target`, you can stop **as soon as `target` is first discovered and enqueued**, because its distance is already optimal; stopping when `target` is dequeued is also correct. However, if computing distances to all vertices, traversing the full component, or counting all shortest paths, early termination can omit needed information.

When counting all shortest paths to `target`, you must finish processing all edges from vertices in layer `distance[target]-1`, as they can contribute additional paths of the same length.

### Multiple Starting Points and Multiple Target Queries

With one source and many targets, run BFS once and look up `distance[target]` in O(1) per query; path reconstruction takes time proportional to path length. With multiple sources asking for the **nearest source**, run multi-source BFS once. With many independent source–target pairs, you may need multiple BFS runs or another preprocessing method depending on graph size and structure.

## 15. Common Pitfalls

| Pitfall | Consequence | How to Avoid |
| --- | --- | --- |
| Using a stack instead of a FIFO queue | Depth-first traversal, loses layer order | Use FIFO |
| Marking visited on dequeue | Duplicate enqueues, wasted memory | Mark immediately on enqueue |
| Not initializing `distance[source]=0` | Wrong root distance | Seed source before `while` loop |
| Initializing all `distance=0` | Cannot distinguish unreachable vertices | Use `-1` for unvisited |
| Overwriting `parent` on every encountered edge | `parent`/path may become inconsistent | Assign only on first discovery |
| Relying on `parent=-1` to detect unreachable | Misclassifies `source` itself | Check `distance` |
| Forgetting to reverse the target-to-source path | Reversed path | Reverse |
| Ignoring isolated vertices | Missing components | Outer loop over all vertices when needed |
| Adding reverse edges to a directed graph | False reachability | Respect edge direction |
| Using BFS as SCC | Wrong vertex grouping | Tarjan/Kosaraju |
| Using FIFO BFS for arbitrary weights | Minimizes edge count instead of cost | Choose appropriate weighted algorithm |
| Running multiple sources sequentially with shared `visited` | Does not yield distance to nearest source | Seed all sources simultaneously |
| Using position-only `visited` when keys exist | Misses distinct states | Include `hasKey` in state |
| Accessing grid before bounds check | Array index out-of-bounds error | Check `r,c` first |
| Treating cell count on path as step count | Off by 1 | Steps = edges = cells - 1 |
| Stopping early when counting all shortest paths | Undercounts paths | Process full predecessor layer |
| Storing entire path in each queue item | Unnecessary large allocations | Store `parent` per vertex |

Post-run consistency check: for every reachable `v` except `source`, `parent[v]` must be a valid neighbor with `distance[parent[v]]=distance[v]-1`; `order` has no duplicates and queue distances are non-decreasing at dequeue time.

## 16. Property-Based Testing and Edge Cases

**General properties:**

- For a valid `source`, `distance[source]=0`; `source` is always reachable.
- Every vertex in `order` appears exactly once.
- If `parent[v]=u`, then edge `u→v` exists and `distance[v]=distance[u]+1`.
- If `distance[v]=-1`, there is no directed path from `source` to `v`.
- For an undirected edge `(u,v)` where both are reachable, `|distance[u]-distance[v]|` never exceeds 1.
- Changing adjacency order can change `order/parent` but never changes `distance`.
- Each returned path starts at `source`, ends at `target`, uses valid edges, and has edge count equal to `distance[target]`.
- If `target` is unreachable, return an empty path.

**Multi-source:**

- Every distinct source has distance 0.
- Vertex `v`'s distance equals the minimum distance from all sources to `v`.
- Duplicate sources do not change distances.
- With empty `sources`, no vertex is reachable from any seeded source.

**Grid:**

- Every cell in the path is in bounds and not a wall.
- Two consecutive cells are separated by one valid move under the movement rules.
- A path of `k` cells has `k-1` steps when reachable.
- `start=target` yields 0 steps; blocked paths return `-1` and an empty path.
- Changing direction order can change the path but not the step count.

### Sample Test Cases Table

| Case | Result |
| --- | --- |
| BFS from 0 on 7-vertex graph | `distance` `[0,1,1,2,2,3,-1]` |
| Path 0→5 | `[0,2,4,5]` |
| Path 0→6 | Unreachable, `[]` |
| Undirected components | `[[0,1,2,3,4,5],[6]]` |
| Multi-source `[0,5]` | `[0,1,1,2,1,0,-1]` |
| Single vertex 0, no edges | `distance` `[0]`, path `[0]` |
| Empty graph, components | `[]` |
| Empty graph, `bfs(0)` | Rejects out-of-range source |
| Self-loop at 0 | Does not enqueue 0 twice |
| Two parallel edges 0–1 | Distance of 1 remains 1 |
| Directed graph 0→1 | BFS from 1 does not reach 0 |
| 3×4 grid in lesson | 5 steps, path as in stdout |
| Grid `start=target` | 0 steps |
| Grid with no path | `-1` and path `[]` |
| BFS with source 7 on 7-vertex graph | `IllegalArgumentException` |

**Independent cross-check:** on small graphs, compare BFS distances from each source with the distance matrix computed by Floyd–Warshall (initialize edge cost 1, diagonal 0, no-edge as infinity). On small grids, you can enumerate all simple paths and compare minimum steps; never brute-force large grids. When multiple shortest paths exist, verify only **length and validity**, without enforcing a single `parent/path` unless neighbor order is specified.

## 17. Practice Exercises

1. Build the adjacency list yourself and trace the queue step by step on the sample graph. List layers, `distance`, and `parent`. Why is vertex 3 not enqueued twice?
2. Swap the order of edges `(0,1)` and `(0,2)`. How do dequeue order and `parent[3]` change? Why do optimal distances remain unchanged?
3. Turn the sample edges into **directed edges** `u→v`. Run BFS from 0 and from 5, and compare reachability; do not call the result SCCs.
4. Write a function returning vertices **by level** as `List<List<Integer>>`, using `distance` or queue size at the start of each pass.
5. Extend the undirected graph with an isolated vertex and a self-loop. Write BFS with an outer loop to count components, verifying each vertex is placed in exactly one group.
6. Modify multi-source BFS to store the **nearest owning source** of each vertex. When two sources tie in distance, define tie-breaking and test it.
7. Add 8-directional grid movement. Explain when diagonal movement across wall corners is permitted, and how changing the edge set can alter optimal step counts.
8. Create a maze with keys and doors. Prove why `visited[row][col]` lacks state; design `visited[row][col][hasKey]`.
9. Count the number of shortest paths from vertex 0 to 3 in the diamond graph `0→1,0→2,1→3,2→3`. Write the `ways[]` logic and explain how parallel edges are handled.
10. Use BFS coloring to determine whether a 3-vertex cycle and a 4-vertex cycle are bipartite.
11. Compare BFS against Dijkstra on a graph with a direct edge of cost 100 and a two-edge path of cost 1+1. Distinguish minimizing edge count from total weight.
12. Given one source and 100 target queries, analyze the benefit of running one BFS and querying `distance/path` versus running BFS 100 times.
13. Write a randomized test suite on small graphs comparing BFS from all sources against Floyd–Warshall; test both directed and undirected graphs.
14. Count enqueues and dequeues on a graph with many parallel edges. Prove neither exceeds the number of reachable vertices when marking on enqueue.
15. Extend grid state with a 10-bit key mask. Estimate the potential state space `R×C×2^10` and queue/visited memory.
16. If asked to output **all shortest paths**, design how to store multiple valid parents and discuss why output cost can grow rapidly.

**Conclusion:** BFS traverses using a **FIFO queue**, marks vertices immediately on enqueue, and explores non-decreasing distance layers. For unweighted graphs, first discovery yields minimum-edge distance; `parent` reconstructs a shortest path. Traversing a whole undirected graph requires iterating over components, and finding nearest sources requires seeding multiple sources simultaneously. When edges are weighted or state depends on history, choose an appropriate state model and algorithm.
