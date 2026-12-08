# Multi-Source BFS

## 1. What Problems Does Multi-Source BFS Solve?

**Multi-source breadth-first search** is a breadth-first traversal algorithm starting **simultaneously from multiple source vertices**. It is especially useful when finding the **shortest distance from each vertex to its nearest source**, assuming all edges cost one step.

Examples:
- On a grid map with multiple rescue stations: how many steps is each cell from the **nearest station**?
- In a social network, who is the fewest connection hops away from **any initial seed account**?
- Fire/fluid spreading from **multiple initial locations**: what is the earliest time each location is reached?
- On a graph, assigning each vertex to **a nearest source** and reconstructing a path.
- In a maze with multiple exits, how many steps from each cell to the nearest exit? Watch edge directions if the graph is directed.

Core idea: **place all sources into the queue with distance 0 before starting to dequeue and process elements**. BFS then propagates outward layer by layer:

~~~text
Layer 0: all initial sources
Layer 1: vertices exactly 1 edge from a source
Layer 2: vertices exactly 2 edges from a source
...
~~~

BFS does not run one source to completion before starting another. All sources are equal starting points; the FIFO queue ensures vertices with smaller distances are processed first.

**Most important result:** for every vertex v, the returned distance is the **minimum** number of edges on a path from **any source** to v. Ties between multiple equidistant sources must be handled explicitly if the problem specifies a particular tie-breaking rule.

## 2. Mathematical Specification and Scope

Given a graph \(G=(V,E)\) with N vertices numbered 0..N−1 and a source set \(S\subseteq V\). Assume:
- Every edge costs **1 step** (unweighted or uniform-weight graph).
- We want distances along the **direction from sources to target vertices**.
- The graph may be **disconnected**; some vertices may be unreachable from any source.
- The source set may contain one or more vertices; the input source list may contain **duplicates**, which are deduplicated.

Let \(\delta(s,v)\) denote the minimum number of edges on a path from s to v; if no path exists, \(\delta(s,v)=+\infty\). The value to compute is:

\[
\boxed{dist[v]=\min_{s\in S}\delta(s,v)}.
\]

If S is empty, no paths originate from any source: every `dist[v]` is treated as infinite. In Java arrays, this lesson uses **−1** to represent "unreachable" instead of infinity.

Optional fields:
- **`dist[v]`:** shortest distance to a source.
- **`origin[v]`:** one source achieving that distance; −1 if unreachable.
- **`parent[v]`:** the vertex immediately preceding v on **one shortest path from `origin[v]` to v**; −1 for sources or unreachable vertices.
- **`maxDistance`:** maximum distance among reachable vertices; −1 if none are reachable.
- **`unreachableCount`:** count of vertices with `dist[v]=−1`.

Note on terminology "nearest source" in **directed** graphs: BFS along edges u→v computes \(\min_{s\in S}\delta(s,v)\). If the problem asks for steps from v **to reach** the nearest source, i.e., \(\min_{s\in S}\delta(v,s)\), run BFS on the **reversed-edge graph**, not along the original edge direction.

Queue-based BFS is generally **incorrect** when edges have varying weights. In that case consider **multi-source Dijkstra** for non-negative weights, or **0–1 BFS** if weights are only in {0,1}.

## 3. Why Must All Sources Be Initialized Simultaneously?

Normal single-source BFS:
1. Set `dist[source]=0`.
2. Push `source` into the queue.
3. Pop the front vertex and inspect unvisited neighbors.

Multi-source BFS changes only the initialization step:

~~~text
for each vertex v:
    dist[v] = -1
    origin[v] = -1
    parent[v] = -1

queue = empty FIFO

for each source s:
    if dist[s] == -1:             // Deduplicate sources
        dist[s] = 0
        origin[s] = s
        queue.pushBack(s)

while queue not empty:
    u = queue.popFront()
    for each neighbor v of u:
        if dist[v] != -1:
            continue             // Already discovered
        dist[v] = dist[u] + 1
        origin[v] = origin[u]
        parent[v] = u
        queue.pushBack(v)
~~~

**All sources must be added to the queue before the `while` loop.** Running BFS from source A until the queue empties, then trying source B reusing the same `visited/dist` arrays, leaves vertices visited by A un-updated even if they are actually closer to B. That is not valid multi-source BFS.

Example on a path graph:

~~~text
0 -- 1 -- 2 -- 3 -- 4 -- 5 -- 6

Sources S = {0, 6}
Correct distances: [0, 1, 2, 3, 2, 1, 0]
~~~

Running source 0 to completion without letting source 6 update distances yields `[0,1,2,3,4,5,6]`, which is **wrong** at vertices 4, 5, 6. Initializing both 0 and 6 upfront causes the two waves to meet in the middle, producing minimum distances to either source.

### Mark Upon Discovery, Do Not Wait Until Dequeue

Set `dist[v]` and `origin[v]` **right before `enqueue(v)`**. That is the moment v is **first discovered** via a shortest path. Consequently:
- Each vertex is enqueued **at most once**.
- No duplicate copies of the same vertex accumulate in the queue.
- The parent tree is not overwritten by a longer path or a later tie.

If `visited` is marked only on dequeue, multiple neighbors can enqueue the same v before it is popped. Time/space can worsen and `parent/origin` become inconsistent without extra filtering.

## 4. Comparing Single-Source BFS, Running K Times, and Multi-Source BFS

Suppose there are K sources and the graph has N vertices and M edges.

| Method | Natural Result | Time |
|---|---|---|
| BFS from one source s | Distances from s to all vertices | O(N+M) |
| Separate BFS per source | Distance matrix from each source, can take min afterward | O(K(N+M)) |
| One-pass multi-source BFS | Distance to **nearest source** | **O(N+M+K)** |

If the goal is only \(\min_{s\in S}\delta(s,v)\) for every v, running K separate passes is wasteful. Multi-source BFS solves the exact same goal with **one** queue.

Conversely, if you need **distances from each individual source** to every vertex, multi-source BFS keeps only the minimum distance and therefore **lacks sufficient information**. Then K BFS passes or another specialized method is needed.

**One multi-source BFS does not compute all-pairs distances.** Do not treat `dist[v]` as a full `dist[s][v]` table or `origin[v]` as a list of all optimal sources.

## 5. Layer-Wave Interpretation

Right after initialization, the queue holds all sources at `dist=0`.

Each time a vertex u with `dist[u]=d` is popped:
- Undiscovered neighbors receive `dist=d+1`.
- They are appended to the **back of the queue**, behind waiting vertices of distance ≤d+1.
- Before processing any vertex at layer d+1, all vertices at layer d have already been popped.

Think of multiple **wavefronts expanding together** from the sources. Whichever wave reaches a vertex first sets that vertex's distance and origin.

When multiple sources tie for the shortest distance:
- **`dist[v]` does not depend on source/edge order**.
- **`origin[v]` and `parent[v]` can depend on order** when ties occur.
- The program records **one** source and **one** shortest path, not all tied choices.

This distinction matters when comparing "distance to the nearest station" against "smallest ID of the nearest station." The two requirements behave differently when multiple stations are equidistant.

## 6. Graph Example with Two Sources, Tied Paths, and an Isolated Vertex

Consider an **undirected** graph with 9 vertices 0..8. Edges are added to the adjacency list in order:

~~~text
(0,1), (1,2), (2,3),
(0,4), (4,5), (5,3),
(3,6), (2,7), (5,7), (4,7)
~~~

Vertex **8** has no edges; it is an isolated component. Set two sources:

~~~text
S = [0, 3]
initial queue = [0, 3]
dist[0] = dist[3] = 0
~~~

Sources do not need to be directly connected. Vertex 7 has multiple length-2 paths:
- From source 0: **0 → 4 → 7**.
- From source 3: **3 → 2 → 7** or **3 → 5 → 7**.

Thus `dist[7]=2` regardless of which source is assigned. Using source order `[0,3]` and the listed edge order, vertex 7 is first discovered from source 0's branch.

### Queue Trace per Dequeue Step

| Step | Popped | Newly Discovered Vertices (in order) | Notes |
|---:|---:|---|---|
| Init | — | 0, 3 | Both sources have dist 0 |
| 1 | 0 | 1, 4 | dist=1, origin=0 |
| 2 | 3 | 2, 5, 6 | dist=1, origin=3 |
| 3 | 1 | None | 2 already discovered from source 3 |
| 4 | 4 | 7 | dist=2, origin=0, parent=4 |
| 5 | 2 | None | 7 already discovered |
| 6 | 5 | None | 7 already discovered |
| 7 | 6 | None | No new vertices |
| 8 | 7 | None | No new vertices |

**Dequeue order:** `[0,3,1,4,2,5,6,7]`. Vertex 8 is never enqueued.

### Per-Vertex Results

| v | `dist[v]` | `origin[v]` | `parent[v]` | Interpretation |
|---:|---:|---:|---:|---|
| 0 | 0 | 0 | −1 | Initial source |
| 1 | 1 | 0 | 0 | 0→1 |
| 2 | 1 | 3 | 3 | 3→2 |
| 3 | 0 | 3 | −1 | Initial source |
| 4 | 1 | 0 | 0 | 0→4 |
| 5 | 1 | 3 | 3 | 3→5 |
| 6 | 1 | 3 | 3 | 3→6 |
| 7 | 2 | 0 | 4 | 0→4→7 |
| 8 | −1 | −1 | −1 | Unreachable |

With source order `[0,3]`:

~~~text
dist   = [0, 1, 1, 0, 1, 1, 1, 2, -1]
origin = [0, 0, 3, 3, 0, 3, 3, 0, -1]
parent = [-1, 0, 3, -1, 0, 3, 3, 4, -1]
~~~

The maximum distance among **reachable** vertices is 2. There is **1 unreachable vertex**, vertex 8.

### What If the Two Sources Are Reversed?

If **3 is enqueued before 0** (keeping the same edges and neighbor order):
- Distances stay identical.
- Vertex 7 is discovered first by source 3's branch via **3→2→7**.
- Then `origin[7]=3`, `parent[7]=2`.

Both outputs are valid if the specification only asks for a nearest source. If the specification requires **returning the smallest source ID among all nearest sources**, you cannot rely arbitrarily on input order; you must design a proven tie-break (such as layer-based ordering and proper source-assignment updates).

## 7. Proof of Correctness of Multi-Source BFS

### 7.1. Every Assigned Distance Is the Length of a Real Path

Each source s receives `dist[s]=0`, matching the empty path from s to s. Each vertex v newly discovered across edge `(u,v)` receives `dist[v]=dist[u]+1` and `origin[v]=origin[u]`. If `parent` describes a path from a source to u of length `dist[u]`, appending edge `(u,v)` creates a path to v of length `dist[v]`.

By induction on discovery order, for every assigned vertex we **have a real path** from `origin[v]` to v of length `dist[v]`. Hence `dist[v]` **cannot be smaller than the true shortest distance**.

### 7.2. No Path Is Shorter Than the One Found by BFS

At initialization, the queue holds **all** sources at layer 0. With a FIFO queue and unit-cost edges, whenever a layer-d vertex is processed, newly discovered vertices lie at layer d+1 and enter the back of the queue.

Therefore vertices are dequeued in **non-decreasing distance order**. Suppose some vertex v was assigned `dist[v]=d`, yet actually has a path from some source to v of length \(\ell<d\). On that path, the vertex immediately preceding v must have distance at most \(\ell-1<d-1\); BFS processes that vertex before the layer-(d−1) vertex that discovered v, so v must have been discovered with distance at most \(\ell\). Contradiction.

Stated more tightly by induction on layers: all vertices at shortest distance d are discovered from vertices at distance d−1 before the algorithm begins expanding longer paths. Because every source starts at layer 0, the argument applies to the **minimum across all sources** rather than a single source.

Combining both directions, for every reachable v:

\[
\boxed{dist[v]=\min_{s\in S}\delta(s,v).}
\]

### 7.3. When Is Returning −1 Correct?

If v is never discovered, no path can exist from any source to v: suppose such a path existed, starting from a source with `dist=0`; stepping along the path, each vertex gets processed and discovers the next, so eventually v must be discovered. Contradiction.

Thus `dist[v]=−1` **means precisely that no path exists from any source to v** respecting edge direction.

### 7.4. Correctness of `parent` and `origin`

A non-source vertex v is only discovered via an edge `u→v` with `dist[v]=dist[u]+1`. Setting `parent[v]=u` and `origin[v]=origin[u]` ensures walking backward via `parent`:
- Decreases distance by 1 at each step.
- Eventually reaches a source with `dist=0`, `parent=−1`.
- Reverses into a shortest path from a source to v.

However, `parent/origin` represent **one** shortest path, not necessarily all paths or a unique source achieving that distance.

## 8. Reconstructing a Shortest Path Back to Its Source

Given `result` containing `dist`, `origin`, and `parent`, to get a path to `target`:
1. If `target` is out of valid bounds, report an error.
2. If `dist[target]==−1`, return an empty list representing **no path from any source to `target`**.
3. From `target`, follow `parent` backward until −1, recording vertices.
4. Reverse the list to obtain a path from source to target.

Pseudocode:

~~~text
pathTo(target):
    if dist[target] == -1:
        return []

    reversedPath = []
    at = target

    while at != -1:
        reversedPath.add(at)
        at = parent[at]

    reverse(reversedPath)
    return reversedPath
~~~

With the data above:
- `target=7`, sources `[0,3]` → `[0,4,7]`.
- `target=8` → `[]`, since unreachable.
- `target=0` → `[0]`, a 0-length path.

Do not return just `parent[7]=4` as the **entire path**: you must keep walking `parent[4]=0`. And do not confuse `origin[7]=0` with `parent[7]=4`; one is the **starting source**, the other is the **immediate predecessor**.

Reconstructing a path of length d edges takes O(d+1) time and O(d+1) space for the result list.

## 9. Multi-Source BFS on Grids with Obstacles

An R×C grid can also be viewed as a graph:
- Each walkable cell is a vertex.
- An edge connects two adjacent cells if movement between them is permitted.
- With **4 directions** (up, down, left, right), each step costs 1.
- `'#'` cells: walls, impassable.
- `'S'` cells: **sources**, all having `dist=0`.
- `'.'` cells: walkable.

Example 3×5 grid:

~~~text
S..#.
.#..S
...#.
~~~

Sources are at (0,0) and (1,4). Running 4-directional multi-source BFS with −1 for walls/unreachable cells yields:

~~~text
[0, 1, 2, -1, 1]
[1, -1, 2, 1, 0]
[2, 3, 3, -1, 1]
~~~

Explanation:
- Cell (0,2) is 2 steps from source (0,0) via (0,1).
- Cell (1,3) is 1 step from source (1,4).
- Cell (2,2) from source (0,0) along `(0,0)→(1,0)→(2,0)→(2,1)→(2,2)` takes **four** steps; another route `(0,0)→(0,1)→(0,2)→(1,2)→(2,2)` also takes **four** steps. Checking the other source: `(1,4)→(1,3)→(1,2)→(2,2)` takes **three** steps, so `dist[2][2]=3`.
- Walls keep `dist=−1` because they are not walkable vertices and are never enqueued.

**Distinction needed:** when sharing sentinel `−1` for walls and unreachable walkable cells, check the **original character of the cell** to distinguish the two causes. If asked to count unreachable walkable cells, count only `'.'`/`'S'` cells with `dist=−1`, not walls.

If **8 directions** are allowed, grid edges differ and distances can decrease; never reuse 4-directional BFS results for an 8-directional specification. If cells have unequal travel times, switch to an appropriate weighted shortest-path algorithm.

## 10. Standalone Java 17+: Graphs and Grids

The program below provides two APIs:
- `solveUndirected(vertexCount, edges, sources)`: multi-source BFS on an undirected graph; returns distances, assigned origins, parents, maximum reachable distance, and unreachable count.
- `gridDistances(grid)`: multi-source BFS on a character grid with walls `'#'`, sources `'S'`, open cells `'.'`, using **4 directions**.

`pathTo` reconstructs a path from the assigned source to the target vertex. The code preserves **edge input order** in adjacency lists so tie examples produce deterministic outputs; changing edge order can change the path or origin of tied vertices.

Save as **MultiSourceBfsDemo.java**:

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

public final class MultiSourceBfsDemo {
    private MultiSourceBfsDemo() {
    }

    public record Result(
            int[] distance,
            int[] origin,
            int[] parent,
            int maxDistance,
            int unreachableCount) {
    }

    public static Result solveUndirected(
            int vertexCount, int[][] edges, int[] sources) {
        if (vertexCount < 0 || edges == null || sources == null) {
            throw new IllegalArgumentException("Invalid graph input");
        }

        List<List<Integer>> graph = new ArrayList<>();
        for (int v = 0; v < vertexCount; v++) {
            graph.add(new ArrayList<>());
        }

        for (int[] edge : edges) {
            if (edge == null || edge.length != 2) {
                throw new IllegalArgumentException("Invalid edge");
            }
            int u = edge[0];
            int v = edge[1];
            if (u < 0 || v < 0 || u >= vertexCount
                    || v >= vertexCount) {
                throw new IllegalArgumentException("Vertex out of range");
            }
            graph.get(u).add(v);
            graph.get(v).add(u);
        }

        int[] distance = new int[vertexCount];
        int[] origin = new int[vertexCount];
        int[] parent = new int[vertexCount];

        Arrays.fill(distance, -1);
        Arrays.fill(origin, -1);
        Arrays.fill(parent, -1);

        ArrayDeque<Integer> queue = new ArrayDeque<>();

        // Initialize ALL sources before processing the queue.
        for (int s : sources) {
            if (s < 0 || s >= vertexCount) {
                throw new IllegalArgumentException("Source out of range");
            }
            if (distance[s] != -1) {
                continue; // Duplicate source: do not enqueue twice.
            }
            distance[s] = 0;
            origin[s] = s;
            queue.addLast(s);
        }

        while (!queue.isEmpty()) {
            int u = queue.removeFirst();

            for (int v : graph.get(u)) {
                if (distance[v] != -1) {
                    continue;
                }

                // Record on discovery, without waiting for dequeue.
                distance[v] = distance[u] + 1;
                origin[v] = origin[u];
                parent[v] = u;
                queue.addLast(v);
            }
        }

        int maxDistance = -1;
        int unreachableCount = 0;

        for (int d : distance) {
            if (d == -1) {
                unreachableCount++;
            } else {
                maxDistance = Math.max(maxDistance, d);
            }
        }

        return new Result(
                distance, origin, parent, maxDistance, unreachableCount);
    }

    public static List<Integer> pathTo(Result result, int target) {
        if (result == null || target < 0
                || target >= result.distance().length) {
            throw new IllegalArgumentException("Invalid target");
        }
        if (result.distance()[target] == -1) {
            return List.of();
        }

        List<Integer> reversed = new ArrayList<>();
        for (int at = target; at != -1; at = result.parent()[at]) {
            reversed.add(at);
        }

        Collections.reverse(reversed);
        return List.copyOf(reversed);
    }

    public static int[][] gridDistances(String[] grid) {
        if (grid == null) {
            throw new IllegalArgumentException("Null grid");
        }

        int rows = grid.length;
        if (rows == 0) {
            return new int[0][0];
        }
        if (grid[0] == null) {
            throw new IllegalArgumentException("Null row");
        }

        int cols = grid[0].length();
        int[][] dist = new int[rows][cols];
        ArrayDeque<int[]> queue = new ArrayDeque<>();

        for (int r = 0; r < rows; r++) {
            if (grid[r] == null || grid[r].length() != cols) {
                throw new IllegalArgumentException("Nonrectangular grid");
            }
            Arrays.fill(dist[r], -1);

            for (int c = 0; c < cols; c++) {
                char cell = grid[r].charAt(c);
                if (cell != 'S' && cell != '.' && cell != '#') {
                    throw new IllegalArgumentException("Unknown cell");
                }
                if (cell == 'S') {
                    dist[r][c] = 0;
                    queue.addLast(new int[] {r, c});
                }
            }
        }

        int[] dr = {-1, 1, 0, 0};
        int[] dc = {0, 0, -1, 1};

        while (!queue.isEmpty()) {
            int[] cell = queue.removeFirst();
            int r = cell[0];
            int c = cell[1];

            for (int k = 0; k < 4; k++) {
                int nr = r + dr[k];
                int nc = c + dc[k];

                if (nr < 0 || nr >= rows || nc < 0 || nc >= cols) {
                    continue;
                }
                if (grid[nr].charAt(nc) == '#'
                        || dist[nr][nc] != -1) {
                    continue;
                }

                dist[nr][nc] = dist[r][c] + 1;
                queue.addLast(new int[] {nr, nc});
            }
        }

        return dist;
    }

    public static void main(String[] args) {
        int[][] edges = {
                {0, 1}, {1, 2}, {2, 3},
                {0, 4}, {4, 5}, {5, 3},
                {3, 6}, {2, 7}, {5, 7}, {4, 7}
        };

        Result first = solveUndirected(9, edges, new int[] {0, 3});
        System.out.println("Sources: [0, 3]");
        System.out.println("Distance: "
                + Arrays.toString(first.distance()));
        System.out.println("Origin: "
                + Arrays.toString(first.origin()));
        System.out.println("Parent: "
                + Arrays.toString(first.parent()));
        System.out.println("Max distance: " + first.maxDistance());
        System.out.println("Unreachable: " + first.unreachableCount());
        System.out.println("Path to 7: " + pathTo(first, 7));
        System.out.println("Path to 8: " + pathTo(first, 8));

        Result reversed = solveUndirected(
                9, edges, new int[] {3, 0});
        System.out.println("Reverse sources origin[7]: "
                + reversed.origin()[7]);
        System.out.println("Reverse sources path to 7: "
                + pathTo(reversed, 7));

        Result duplicate = solveUndirected(
                9, edges, new int[] {0, 0, 3});
        System.out.println("Duplicate sources same distances: "
                + Arrays.equals(first.distance(),
                                duplicate.distance()));

        Result noSources = solveUndirected(
                3, new int[][] {{0, 1}}, new int[] {});
        System.out.println("No sources: "
                + Arrays.toString(noSources.distance()));

        Result empty = solveUndirected(
                0, new int[][] {}, new int[] {});
        System.out.println("Empty graph: "
                + Arrays.toString(empty.distance()));

        System.out.println("Grid distances:");
        int[][] gridDist = gridDistances(
                new String[] {"S..#.", ".#..S", "...#."});
        for (int[] row : gridDist) {
            System.out.println(Arrays.toString(row));
        }
    }
}
~~~

Compile/run with **JDK 17 or newer**:

~~~bash
javac -encoding UTF-8 MultiSourceBfsDemo.java
java MultiSourceBfsDemo
~~~

**Program Stdout:**

~~~text
Sources: [0, 3]
Distance: [0, 1, 1, 0, 1, 1, 1, 2, -1]
Origin: [0, 0, 3, 3, 0, 3, 3, 0, -1]
Parent: [-1, 0, 3, -1, 0, 3, 3, 4, -1]
Max distance: 2
Unreachable: 1
Path to 7: [0, 4, 7]
Path to 8: []
Reverse sources origin[7]: 3
Reverse sources path to 7: [3, 2, 7]
Duplicate sources same distances: true
No sources: [-1, -1, -1]
Empty graph: []
Grid distances:
[0, 1, 2, -1, 1]
[1, -1, 2, 1, 0]
[2, 3, 3, -1, 1]
~~~

### Implementation Explanation

**1. Three separate array roles.** `distance` returns step counts; `origin` records **a nearest source**; `parent` records **a predecessor vertex** on the shortest path. For vertex 7, `origin=0` yet `parent=4`.

**2. Initial −1 values.** This marks **undiscovered/unreachable**, distinct from a source's distance 0. Initializing all distances to 0 would make sources indistinguishable from unvisited vertices.

**3. Duplicate-source filtering.** If `sources=[0,0,3]`, source 0 is enqueued once. `dist` values match `[0,3]`.

**4. Adjacency order preserves edge order.** The program adds both `u→v` and `v→u` for every input edge, making this an **undirected** graph. For directed graphs, add only `u→v` and interpret distances in the source-to-target direction.

**5. Path reconstruction.** `pathTo` walks `parent` back to −1 and reverses the list. When unreachable, it returns `List.of()`, i.e. `[]`; when `target` is itself a source, it returns a single-vertex list.

**6. Multi-source grid.** `gridDistances` seeds **all `'S'` cells** into the queue at 0 before expanding, checks bounds, and skips walls. It does not assign owners or parents on the grid because the example only requests distances; those two arrays can be added if paths are needed.

**7. Preserving input.** Fresh adjacency lists are constructed; `edges`, `sources`, and `grid` arrays are never modified.

**8. Arrays inside records remain mutable.** Java records make field references `final`, yet **do not make array elements immutable**. In production code, if `Result` must be shielded from unintended mutation, make defensive copies or use read-only wrappers. The educational code here only reads the arrays.

**9. Boundary handling.** Functions reject out-of-range vertex/source IDs, malformed edges, null inputs, and non-rectangular grids. A 0-vertex graph with empty sources returns empty arrays; 3 vertices with no sources returns all −1 distances.

## 11. Time and Space Complexity

For a graph with N vertices, M edges, and a list of K sources:
- Building adjacency lists: **O(N+M)** time and O(N+M) space.
- Initializing `dist/origin/parent`: **O(N)**.
- Processing the K-source list: **O(K)**; duplicate sources are skipped without re-enqueuing.
- Each vertex is enqueued/dequeued at most once; each adjacency entry is checked once per direction in an undirected graph: **O(N+M)** total.
- Total time **O(N+M+K)**; space **O(N+M)** including adjacency lists, or O(N) auxiliary space if adjacency lists are already provided.

Scanning for `maxDistance` and `unreachableCount` takes an extra O(N), not changing the asymptotic order.

For an R×C grid:
- At most RC cells/vertices.
- Each cell is processed at most once and checks up to four directions.
- Total time **O(RC)**, worst-case space O(RC) for the `dist` grid and queue.

**Compared to running BFS K times:** O(K(N+M)) can be much slower when K is large. Multi-source BFS needs only a single traversal, at the trade-off that it returns only **min distance to the source set**, not individual per-source distances.

## 12. Interpreting Results as Propagation Time

In simultaneous propagation problems where **each step takes one unit of time**:
- The time vertex/cell v is first reached is `dist[v]`.
- Initial sources have time 0.
- Any region unreachable from every source has `dist=−1` and is **never reached**.

If asked "how long until **every required vertex** is reached?":
- First check whether **all required vertices** have `dist≥0`.
- If any required vertex is unreachable, return **impossible** (often −1 per problem contract) rather than merely taking the max over reached vertices.
- If all required vertices are reachable, the time is \(\max_v dist[v]\) over those required vertices.

In the 9-vertex example above, `maxDistance=2`, yet vertex 8 is unreachable. If required to reach **all 9 vertices**, the answer is **impossible**, not time 2. If only required to reach the component containing the sources, 2 is the appropriate maximum time.

If `sources` is **empty** while required target vertices exist, no completion time exists. If no vertices are required, follow problem conventions to determine whether the answer is 0 or an empty state.

## 13. Relation to a Super-Source

Another helpful perspective for proofs is adding a **virtual vertex T** connected to every source s.

If every new edge `T→s` has weight **1**, single-source BFS from T returns:

\[
dist_T(v)=1+\min_{s\in S}\delta(s,v)
\]

for reachable vertices; you can **subtract 1** to recover the desired multi-source distances. However, do not subtract 1 from the unreachable sentinel.

If `T→s` edges are given weight **0**, distances from T equal multi-source distances directly, yet the graph now has both 0 and 1 weights; ordinary FIFO BFS is **no longer guaranteed correct** on non-uniform edge weights. You would need 0–1 BFS or another suitable shortest-path algorithm.

Initializing all sources with `dist=0` and enqueuing them upfront **simulates a 0-cost super-source without adding any virtual edges**. That explains intuitively why changing only the initialization of single-source BFS suffices.

## 14. Advanced Considerations and Variants

### 14.1. Which Source Is Nearest on Ties?

`origin[v]` in the example is whichever source achieves the minimum and was discovered **first**. It does not automatically mean "smallest ID" or "highest-priority source" unless queue/edge ordering is designed to enforce that.

If a problem asks for:
- **Any nearest source:** storing `origin` as in standard BFS suffices.
- **Nearest source breaking ties by priority:** you need a consistent rule (such as ordering sources by priority with a proof that layer order preserves tie-breaking, or resolving equidistant sources in a separate pass).
- **All tied nearest sources:** a single `origin` array is insufficient; you must store multiple sources or use another method, whose output size can grow with the number of vertex–source pairs.

Never replace `dist[v]` with "distance to a pre-chosen source" if that source is not actually nearest; when both tie-breaking and distance are required, **minimum distance** must remain the primary priority.

### 14.2. Directed Graphs: Reversing Edges When Needed

Suppose edge `A→B` exists and B is a source:
- Going **from B to A** is impossible without edge `B→A`.
- Going **from A to B** takes one edge.

Hence, for the goal "how many steps for each vertex **to reach** a source," run multi-source BFS from the sources on the **reversed graph** (replacing every `u→v` with `v→u`). Distance from s to v in the reversed graph equals distance from v to s in the original graph.

### 14.3. Weighted Edges

If edges have varying **non-negative** weights, use **multi-source Dijkstra**: set `dist[s]=0` for all sources, push all sources into a priority queue with key 0, then relax edges by weight. Do not mark `visited` on enqueue like BFS when shorter paths can still be found later; Dijkstra must handle distance updates properly with the heap.

If weights are only in {0,1}, use **0–1 BFS** with a deque: push 0-edges to the front and 1-edges to the back during relaxation. With negative weights, Dijkstra does not apply in general; use an appropriate algorithm and watch for negative cycles.

### 14.4. Dynamic BFS When Adding/Removing Sources

Basic multi-source BFS assumes sources and the graph are **fixed during one run**. Adding a new source can decrease many distances; removing a source can require reassigning vertices that depended on it. You cannot simply remove a source from the queue and assume the old `dist` table remains valid.

For infrequent updates at moderate scale, recomputing BFS from scratch is usually simpler and more reliable than an unproven custom dynamic algorithm.

## 15. Very Common Mistakes

1. **Running BFS from source A to completion, then pushing source B onto the same `visited` state.** Distances already locked in for A may be wrong relative to B; seed all sources upfront.
2. **Setting `dist=0` only for the first source.** Other sources get treated like ordinary vertices, skewing results.
3. **Initializing `dist` to 0 for all vertices.** Fails to distinguish sources from unvisited vertices; use sentinel `−1` or a separate `visited` array.
4. **Using a LIFO stack instead of a FIFO queue.** Switching to DFS destroys the guarantee that first discovery is shortest.
5. **Marking on dequeue instead of enqueue without controlling duplicates.** Causes duplicate enqueues and inconsistent `parent/origin` overwrites.
6. **Thinking each source requires a separate BFS.** True if **per-source** results are needed, suboptimal if only min distance is needed.
7. **Overwriting `dist` on tied paths without a tie policy.** Distances might stay right, yet `parent/origin` become inconsistent unless updated together.
8. **Confusing `parent` with `origin`.** `parent` is the immediate predecessor, `origin` is the path's starting source; you must follow `parent` multiple steps to reach the source.
9. **Forgetting disconnected vertices.** Not every vertex gets reached; `−1` is meaningful output.
10. **Reading `maxDistance` and claiming the entire graph was reached.** If any required vertex is unreachable, completion is impossible.
11. **Not deduplicating sources.** Can enqueue the same vertex repeatedly and distort counts or queue behavior.
12. **Not validating source IDs and edges.** Risks out-of-bounds array access or meaningless results.
13. **Confusing undirected and directed graphs.** Do not add reverse edges if the problem defines one-way edges.
14. **Traversing in the opposite direction of the question.** Asking from v to sources in a directed graph requires reversed edges.
15. **Using BFS for arbitrary edge weights.** When costs differ, minimum edge count may not minimize total cost.
16. **Assuming first discovery always picks the smallest source ID without proving tie-breaking.** It depends on source and neighbor order in the queue.
17. **Thinking `origin` stores all nearest sources.** It stores only one; listing all tied sources requires extra storage.
18. **Using wrong grid movement directions.** 4-way differs from 8-way; moving diagonally when prohibited yields falsely small distances.
19. **Counting walls as unreachable open cells.** Walls are not valid target cells; distinguish cell types.
20. **Confusing empty sources with a single source `{0}`.** An empty source list yields zero distance-0 vertices.
21. **Not copying data when results could be mutated externally.** Records containing arrays are not deeply immutable; defend at API boundaries if immutability is required.
22. **Failing to define `dist` for `n=0`.** An empty graph returns empty result arrays; do not access index 0.
23. **Forgetting self-loops / parallel edges.** Checking `distance[v]!=−1` keeps correctness intact, though duplicate edges increase edge inspections.
24. **Comparing speeds while ignoring adjacency-list construction cost.** O(N+M) includes building the graph if input is an edge list.

## 16. Systematic Test Suite

A multi-source BFS implementation should be tested across diverse graph shapes:
- **Single source:** output must match standard single-source BFS.
- **Two sources at opposite ends of a line:** waves meet in the middle; for n=7 and sources 0,6, result `[0,1,2,3,2,1,0]`.
- **Adjacent sources:** both still have `dist=0`, never bumped to 1.
- **Duplicate sources:** `[0,0,3]` yields the same distances as `[0,3]`.
- **Reversed source order:** `dist` stays unchanged; `origin/parent` at tied vertices may change.
- **Empty sources:** all vertices have `dist=−1`.
- **Empty graph:** empty result arrays, never accessing nonexistent vertices.
- **Isolated vertex:** if not a source, unreachable with `dist=−1`; if itself a source, `dist=0`.
- **Multiple connected components:** components with sources propagate independently; components without sources stay `dist=−1`.
- **Graphs with duplicate edges/self-loops:** no infinite enqueueing thanks to discovery-time marking.
- **Grid with walls:** never crosses `'#'`; coordinate-close cells may be far by path distance.
- **All-wall grid with no sources:** no walkable cells to reach; reporting policy depends on problem spec.
- **Directed graphs:** check both source-to-v and v-to-source queries so directions are never swapped.

### Cross-Checking with Multiple Single-Source BFS Runs on Small Graphs

For small n, build a simple oracle:
1. Run an individual BFS from each source s.
2. For each vertex v, take the **minimum** of finite distances \(\delta(s,v)\).
3. Compare against `dist[v]` from multi-source BFS.

If no source reaches v, the oracle outputs −1. This check is **slower for large K**, yet great for catching source initialization, edge direction, and tie-handling bugs.

Verify parent paths separately:
- The path must start at `origin[v]` and end at v.
- Consecutive vertices must form valid edges in the **proper direction**.
- Edge count must equal `dist[v]`.
- If v is unreachable, `origin[v]=parent[v]=−1`.

These invariants verify **path validity**, not just distance values.

## 17. Self-Check Questions

**Question 1.** What is the key difference between multi-source BFS and single-source BFS?

**Answer:** Initializing all sources with `dist=0` and enqueuing **all of them** before processing the queue. The queue traversal loop afterward is identical to single-source BFS.

**Question 2.** Why not run BFS from the first source to completion and then enqueue the second source?

**Answer:** Because already-marked vertices could have a shorter path from the second source yet would not be updated. Simultaneous initialization ensures every source participates from layer 0.

**Question 3.** On path `0--1--2--3--4--5--6` with sources `{0,6}`, what is `dist[5]`?

**Answer:** 1, due to edge `6--5`. The full array is `[0,1,2,3,2,1,0]`.

**Question 4.** With two sources 0 and 3 in the 9-vertex example, what are `dist[7]` and `origin[7]`?

**Answer:** `dist[7]=2` always holds. With source order `[0,3]` and the given adjacency order, `origin[7]=0`. Reversing sources to `[3,0]` can make `origin[7]=3` while `dist` stays 2.

**Question 5.** Why does `parent[7]` not necessarily equal `origin[7]`?

**Answer:** `parent` is the vertex immediately before 7 on the shortest path, whereas `origin` is the starting source; if the path has multiple edges they differ, e.g., `parent[7]=4`, `origin[7]=0`.

**Question 6.** A graph has `maxDistance=2`, yet a required vertex is unreachable. Is the propagation time to all required vertices 2 or impossible?

**Answer:** Impossible. `maxDistance=2` only describes **reached** vertices and does not prove all required vertices were reached.

**Question 7.** What is the complexity of multi-source BFS?

**Answer:** O(N+M+K) time for N vertices, M edges, and K entries in the source list; O(N+M) space if building adjacency lists, or O(N) extra space when adjacency lists already exist.

**Question 8.** If edges have varying positive weights, is FIFO multi-source BFS still valid?

**Answer:** Not in general. Use multi-source Dijkstra for non-negative weights; if weights are only 0 or 1, 0–1 BFS can be used.

**Question 9.** In a directed graph, how do you find the shortest path from each vertex v **to** any source?

**Answer:** Reverse edge directions and run multi-source BFS starting from the sources, because a path `s→v` in the reversed graph corresponds to `v→s` in the original graph.

**Question 10.** Why must `visited/dist` be checked right at enqueue time?

**Answer:** So each vertex enters the queue at most once and is not overwritten by longer paths; layered BFS guarantees first discovery achieves the shortest distance.

**Question 11.** Does one multi-source BFS return distances from **each individual source**?

**Answer:** No. It returns the minimum across all sources. To obtain individual distances per source, run separate per-source BFS passes or use another suitable method.

**Question 12.** If a grid cell has `dist=−1`, is it definitely an unreachable walkable cell?

**Answer:** Not necessarily under "walkable cell": in the example, the same sentinel `−1` is used for walls `'#'`. Inspect the original character to distinguish **walls** from **unreachable walkable cells**.

**Key takeaway:** Multi-source BFS is **one BFS initialized with multiple vertices at layer 0**. The FIFO queue expands simultaneously, so `dist[v]` equals the **minimum number of edges from any source** to v. Seed all sources upfront, mark on enqueue, track `parent/origin` for path reconstruction, and stay alert to **source ties, unreachable components, edge directions, and edge weights**.
