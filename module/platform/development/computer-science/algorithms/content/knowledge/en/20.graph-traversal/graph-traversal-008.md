# Shortest Edge Distance in Unweighted Graphs

**Edge-count distance in an unweighted graph** is the **minimum number of edges** needed to travel from a starting vertex to a target vertex. The standard algorithm for finding this distance is **BFS — Breadth-First Search**. BFS visits vertices in **distance layers**: first the starting vertex, then vertices one edge away, then two edges, three edges, and so on. Because every edge costs the same **single step**, the very first time BFS discovers a vertex is when the **shortest path length** from the source to that vertex is determined.

This lesson belongs to **Graph Traversal**. It covers modeling directed/undirected graphs, path length definitions, FIFO queues, the `dist[v]=dist[u]+1` formula, invariants and correctness proofs, path reconstruction, handling unreachable vertices, multi-source BFS, O(V+E) complexity, grid-to-graph modeling, and differences from DFS, Dijkstra, and 0-1 BFS. The **Java 17+** program compiles and runs standalone, prints exact output, and cross-checks against a reference algorithm.

## 1. Understanding "Edge-Count Distance" Precisely

A **graph** has vertex set `V` and edge set `E`. In an undirected graph, an edge `(u,v)` permits moving both `u→v` and `v→u`. In a directed graph, an arc `u→v` only permits moving along the arrow direction, unless a reverse arc also exists.

A **path** from `s` to `t` has the form:

~~~text
s = v0 -> v1 -> v2 -> ... -> vk = t
~~~

where each step `v_(i-1) -> v_i` is a valid edge/arc. The **edge-count length** of the path is **k**, not k+1. If a path contains 5 consecutive vertices, it has 4 edges.

The shortest edge-count distance, denoted `dist(s,t)`, is:

~~~text
dist(s,t) = min(k) over all paths s -> t using k edges
~~~

If **no valid path exists** from s to t, theoretical distance is **infinity**; in implementations, **-1** is commonly stored to mean "unreachable."

### Important Edge Cases

- `dist(s,s)=0`: from a vertex to itself requires zero edges, even if the graph has cycles.
- If a direct edge `s→t` exists, `dist(s,t)=1`, provided s differs from t and the path is valid.
- If the shortest path goes through `s→a→b→t`, the distance is **3**, even though the sequence has 4 vertices.
- In **directed** graphs, `dist(s,t)` may differ from `dist(t,s)` or one direction may not exist.
- In **undirected** graphs, distance between two connected vertices is symmetric: `dist(s,t)=dist(t,s)`.
- If multiple shortest paths of the same length exist, BFS still computes **the unique shortest distance**, while the reconstructed path depends on neighbor traversal order.

"Unweighted" here means every edge counts as **one unit of length**, not **0 cost**. If an edge has weight 0, traversing it may not increase cost distance, and plain BFS is generally **no longer valid** for minimizing total weight.

## 2. Why Does Breadth-First Traversal Solve This Problem?

BFS uses a **FIFO (First In, First Out) queue**:

1. Push source `s` into the queue; set `dist[s]=0`.
2. Pop vertex `u` from the front of the queue.
3. Inspect all reachable neighbors `v` of u.
4. If v is **undiscovered**, set `dist[v]=dist[u]+1` and push v to the back of the queue.
5. Repeat until the queue is empty.

FIFO maintains vertices by **layer (level)**:

~~~text
L0: all vertices with dist = 0       -> only source s
L1: all vertices with dist = 1       -> direct neighbors
L2: all vertices with dist = 2       -> reached from an L1 vertex
L3: all vertices with dist = 3       -> reached from an L2 vertex
...
~~~

When a vertex in layer k is popped from the queue, all vertices in layers smaller than k have already been processed, and newly discovered vertices from it get distance k+1.

**What not to confuse:** BFS does not necessarily visit vertices within the same layer in a fixed global order, nor does it necessarily select the same **specific path** if adjacency lists are reordered. It guarantees **minimum length** because distance layers increase monotonically, not because vertices are sorted by ID.

### State to Maintain

With `n` vertices numbered `0..n-1`:

- `distance[v]`: shortest path length from source s to v, initially -1.
- `parent[v]`: the vertex immediately before v on **one shortest path** discovered by BFS, initially -1.
- `queue`: queue of vertices discovered whose outgoing edges have not yet been fully scanned.

One `distance` array alone tells whether a vertex is **visited**: `distance[v]!=-1`. No separate `visited` array is needed when -1 cannot collide with a valid distance. Path lengths are non-negative, so -1 is a safe sentinel.

## 3. Manual Trace on an Undirected Graph

Consider a graph of **7 vertices** with edges:

~~~text
(0,1), (0,2), (1,3), (2,3), (3,4), (2,5)

        0
      /   \
     1     2 ---- 5
      \   /
        3 ---- 4

     6 (isolated vertex)
~~~

Source `s=0`. Adjacency lists in **edge insertion order**:

~~~text
adj[0] = [1,2]
adj[1] = [0,3]
adj[2] = [0,3,5]
adj[3] = [1,2,4]
adj[4] = [3]
adj[5] = [2]
adj[6] = []
~~~

Initially:

~~~text
distance = [0,-1,-1,-1,-1,-1,-1]
parent   = [-1,-1,-1,-1,-1,-1,-1]
queue    = [0]
~~~

Step-by-step discovery of new vertices:

| Step | Vertex Popped from Front | Newly Discovered Vertices (distance) | Queue After Step |
| ---: | ---: | --- | --- |
| 1 | 0 | 1 (1), 2 (1) | [1,2] |
| 2 | 1 | 3 (2) | [2,3] |
| 3 | 2 | 5 (2); 3 already discovered so skipped | [3,5] |
| 4 | 3 | 4 (3) | [5,4] |
| 5 | 5 | No new vertices | [4] |
| 6 | 4 | No new vertices | [] |

Vertex 6 does not lie in the connected component of 0, so it is never discovered.

Result:

~~~text
distance = [0,1,1,2,3,2,-1]
parent   = [-1,0,0,1,3,2,-1]
~~~

From this:

- `dist(0,4)=3`, with one shortest path `0→1→3→4`.
- `dist(0,5)=2`, with shortest path `0→2→5`.
- `dist(0,6)=-1` by implementation convention: **unreachable**.
- `dist(0,0)=0`; reconstructed path is `[0]`, not an empty list.
- Vertex 3 has **two** shortest paths of length 2: `0→1→3` and `0→2→3`. Because the adjacency list enqueues 1 before 2, `parent[3]=1` in this run.

The graph specifies no rule preferring `0→1→3` over `0→2→3`. If a **lexicographically smallest path** under some definition is required, you must state and handle that ordering constraint explicitly; basic BFS guarantees only length.

## 4. Single-Source BFS Pseudocode

~~~text
ALGORITHM BFS_SHORTEST_EDGE_DISTANCE(graph, source)
    REQUIRE graph has n vertices indexed 0..n-1
    REQUIRE 0 <= source < n
    REQUIRE every edge contributes exactly one step

    distance[0..n-1] <- -1
    parent[0..n-1] <- -1

    queue <- empty FIFO queue
    distance[source] <- 0
    ENQUEUE(queue, source)

    WHILE queue is not empty DO
        u <- DEQUEUE_FRONT(queue)

        FOR EACH edge u -> v IN adjacency[u] DO
            IF distance[v] = -1 THEN
                distance[v] <- distance[u] + 1
                parent[v] <- u
                ENQUEUE_BACK(queue, v)
            END IF
        END FOR
    END WHILE

    RETURN distance, parent
END ALGORITHM
~~~

**Mark immediately on ENQUEUE, do not wait for DEQUEUE.** Upon seeing v for the first time, set its distance and parent right away before pushing onto the queue. Other edges reaching v will not re-enqueue v, so **each vertex enters the queue at most once**. Marking only on pop lets v enter the queue repeatedly along multiple edges, wasting time/memory and risking inconsistent `parent` overwrites.

**Source's `parent` value:** `parent[source]=-1` because the source has no predecessor. Unreachable vertices also have `parent=-1`, distinguished via `distance`: the source has distance 0, unreachable vertices have distance -1.

**Undirected graphs:** when building adjacency lists, each edge `(u,v)` must add both `u→v` and `v→u`. Adding only one direction solves a **different directed graph** from the problem specification.

**Directed graphs:** add edges only in their given direction. BFS never traverses arcs backward on its own.

## 5. Proof That BFS Returns Shortest Distances

You should not merely say "BFS uses a queue so it works." Understand **why first discovery is shortest**.

### 5.1. Every Assigned Distance Comes from a Real Path

**Base case:** `distance[source]=0` corresponds to the empty 0-edge path.

**Inductive step:** if vertex u already has a path from s of length `distance[u]`, and BFS discovers v via edge `u→v`, appending that edge produces a path from s to v of length `distance[u]+1`. Thus every distance assigned to v is the length of **a valid path**, never a guess.

Hence `distance[v]` can never be **smaller** than the true shortest distance.

### 5.2. FIFO Maintains Non-Decreasing Layer Order

As BFS pops vertices from the FIFO queue, popped distances form a **non-decreasing** sequence. From a vertex in layer k, newly discovered vertices are in layer k+1 and placed at the **back** of the queue. Therefore, vertices in larger layers cannot overtake vertices already waiting in smaller layers.

In other words, BFS finishes processing all vertices at distance k-1 before completing discovery/processing of farther layers via the queue structure.

### 5.3. No Shorter Path Can Exist

Suppose BFS discovers v for the first time and sets `distance[v]=d` via a vertex u at distance d-1. If a path from s to v of length `k<d` actually existed, let x be the vertex immediately preceding v on that shorter path. Then there is a path to x of length k-1. By the BFS layer property, x must have been processed **before** every vertex in layer d-1. When processing edge `x→v`, BFS would have discovered v at distance at most k—contradicting that v was first discovered at distance d.

Thus the first-assigned value is the **minimum distance**.

### 5.4. Every Reachable Vertex Is Discovered

Take any path `s=v0→v1→...→vk=t`. Source v0 is enqueued. When any vertex vi along the path is processed, BFS inspects edge `vi→v_(i+1)`, so the next vertex is discovered if not already discovered earlier. By induction along the path's edges, t is eventually discovered.

Therefore, once the queue empties:

- `distance[v]>=0` **if and only if** v is reachable from s;
- if reachable, `distance[v]` equals the edge count of a shortest path;
- `parent` defines **a BFS tree** over reachable vertices, each parent edge decreasing distance by 1.

### 5.5. Why Does the Algorithm Terminate?

Each vertex is enqueued **at most once** due to marking on enqueue. Each dequeue scans a finite adjacency list. With n vertices and m edges, execution finishes in finite steps.

## 6. Reconstructing a Shortest Path

When BFS first discovers v from u, save `parent[v]=u`. For a target t with `distance[t]>=0`:

1. Start at t.
2. Repeat `t=parent[t]` until -1, recording visited vertices.
3. Reverse the sequence to get the path from source s to target t.

~~~text
ALGORITHM RECONSTRUCT(parent, distance, target)
    IF distance[target] == -1 THEN
        RETURN []  // Unreachable.
    END IF

    reversed <- []
    cur <- target
    WHILE cur != -1 DO
        APPEND cur TO reversed
        cur <- parent[cur]
    END WHILE
    REVERSE(reversed)
    RETURN reversed
END ALGORITHM
~~~

**Example:** with `parent[4]=3`, `parent[3]=1`, `parent[1]=0`, and `parent[0]=-1`, backtracking collects `[4,3,1,0]`; reversing gives `[0,1,3,4]`, of length **3 edges**.

If s=t, the result is `[s]`; **edge count is 0**. If t is unreachable, the implementation returns an empty list. Do not confuse an empty list with the path from s to s itself: `s=t` has **one vertex**.

### When Multiple Shortest Paths Exist

BFS keeps whichever `parent` discovered v first. If v has several potential parents in the previous layer, `distance[v]` remains the same; never overwrite `distance[v]` with a larger value from another branch.

To **count the number of shortest paths**, maintain an additional array `ways[v]`. For graphs without parallel edges, or once edge-based path counting is clarified:

~~~text
ways[source] = 1

When v is first discovered from u:
    distance[v] = distance[u] + 1
    ways[v] = ways[u]

When inspecting edge u -> v where distance[v] == distance[u] + 1:
    ways[v] += ways[u]
~~~

Be careful to distinguish the **newly discovered** branch from the **already at next layer** branch so you do not double-count on the same edge inspection. In graphs with **parallel edges**, counting "paths by vertex sequence" versus "paths by distinct edge sequence" are two different problems. The number of shortest paths can grow huge, often requiring `long`, `BigInteger`, or a problem-specified modulus.

## 7. Multi-Source BFS

Sometimes there is no single starting vertex. For instance: finding minimum steps from **any rescue station** to every location, or from **any exit** to every room.

Given source set `S={s1,s2,...,sk}`, we want:

`distance[v] = min(dist(s_i,v))` over all `s_i` in S.

Method: **push all valid sources into the queue at distance 0** upfront, then run standard BFS:

~~~text
distance[v] <- -1 for all v
queue <- empty

FOR EACH source s IN sources DO
    IF distance[s] == -1 THEN
        distance[s] <- 0
        ENQUEUE(queue, s)
    END IF
END FOR

WHILE queue not empty DO
    u <- DEQUEUE(queue)
    FOR EACH edge u -> v DO
        IF distance[v] == -1 THEN
            distance[v] <- distance[u] + 1
            ENQUEUE(queue, v)
        END IF
    END FOR
END WHILE
~~~

**Note on duplicate sources:** if the source list repeats a vertex, enqueue it only once. If the source set is empty, by convention there is no source to start from, so all vertices stay at -1.

On Section 3's 7-vertex graph, choosing sources `{1,3}`, edge-count distances to the **nearest source** are:

~~~text
[1, 0, 1, 0, 1, 2, -1]
~~~

Vertex 6 remains unreachable, while vertex 2 is one edge from vertex 3. Both sources have distance 0 and expand layer by layer together.

**Mistake:** running separate BFS passes from each source and summing distances does not solve **nearest source**. Taking the minimum of separate runs works, yet k passes take `O(k(V+E))`, whereas multi-source BFS needs only **O(V+E+k)** to seed k sources and traverse the graph once.

You can imagine adding a **super-source** with **0-cost** edges to every real source and running an appropriate model; however, adding those edges and counting them as 1 step shifts answers by 1. Initializing all sources at distance 0 is simpler and exact.

## 8. Java 17+ — BFS, Path Reconstruction, and Multi-Source

The program below uses `ArrayDeque<Integer>` for FIFO instead of `ArrayList.remove(0)`, because removing the front of an `ArrayList` shifts elements. Graphs are stored in `List<List<Integer>>` adjacency lists.

It provides:

- `buildGraph(n,edges,directed)` to construct a directed or undirected graph and validate indices.
- `bfs(graph,source)` returning `distance` and `parent`.
- `BfsResult.pathTo(target)` reconstructing a shortest path, returning `[]` when unreachable.
- `multiSourceDistances(graph,sources)` finding distances to the nearest source.
- `referenceDistances` using **n-1 edge-relaxation rounds** as an independent oracle on small graphs; not a performance replacement for BFS.
- `randomCrossCheck` generating 200 small random graphs (directed or undirected, allowing self-loops and parallel edges) and verifying distances and path validity.

Create **`UnweightedEdgeDistanceDemo.java`**:

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;
import java.util.Random;

public class UnweightedEdgeDistanceDemo {
    record BfsResult(int source, int[] distance, int[] parent) {
        List<Integer> pathTo(int target) {
            if (target < 0 || target >= distance.length) {
                throw new IllegalArgumentException("Invalid target");
            }
            if (distance[target] == -1) {
                return List.of();
            }

            List<Integer> reversed = new ArrayList<>();
            for (int cur = target; cur != -1; cur = parent[cur]) {
                reversed.add(cur);
            }
            Collections.reverse(reversed);
            return List.copyOf(reversed);
        }
    }

    public static List<List<Integer>> buildGraph(
            int n, int[][] edges, boolean directed) {
        Objects.requireNonNull(edges, "edges");
        if (n < 0) {
            throw new IllegalArgumentException("Negative vertex count");
        }

        List<List<Integer>> graph = new ArrayList<>();
        for (int i = 0; i < n; i++) {
            graph.add(new ArrayList<>());
        }

        for (int[] edge : edges) {
            if (edge == null || edge.length != 2) {
                throw new IllegalArgumentException("Invalid edge");
            }
            int from = edge[0];
            int to = edge[1];
            if (from < 0 || from >= n || to < 0 || to >= n) {
                throw new IllegalArgumentException("Invalid endpoint");
            }

            graph.get(from).add(to);
            if (!directed) {
                graph.get(to).add(from);
            }
        }
        return graph;
    }

    public static BfsResult bfs(
            List<List<Integer>> graph, int source) {
        Objects.requireNonNull(graph, "graph");
        int n = graph.size();
        if (source < 0 || source >= n) {
            throw new IllegalArgumentException("Invalid source");
        }

        int[] distance = new int[n];
        int[] parent = new int[n];
        Arrays.fill(distance, -1);
        Arrays.fill(parent, -1);

        ArrayDeque<Integer> queue = new ArrayDeque<>();
        distance[source] = 0;
        queue.addLast(source);

        while (!queue.isEmpty()) {
            int u = queue.removeFirst();

            for (int v : graph.get(u)) {
                if (distance[v] != -1) {
                    continue;
                }
                distance[v] = distance[u] + 1;
                parent[v] = u;
                queue.addLast(v);
            }
        }

        return new BfsResult(source, distance, parent);
    }

    public static int[] multiSourceDistances(
            List<List<Integer>> graph, int[] sources) {
        Objects.requireNonNull(graph, "graph");
        Objects.requireNonNull(sources, "sources");
        int n = graph.size();
        int[] distance = new int[n];
        Arrays.fill(distance, -1);

        ArrayDeque<Integer> queue = new ArrayDeque<>();
        for (int source : sources) {
            if (source < 0 || source >= n) {
                throw new IllegalArgumentException("Invalid source");
            }
            if (distance[source] == -1) {
                distance[source] = 0;
                queue.addLast(source);
            }
        }

        while (!queue.isEmpty()) {
            int u = queue.removeFirst();
            for (int v : graph.get(u)) {
                if (distance[v] == -1) {
                    distance[v] = distance[u] + 1;
                    queue.addLast(v);
                }
            }
        }
        return distance;
    }

    // Independent reference for unit tests:
    // with n vertices, a shortest path can be chosen simple
    // and thus uses at most n-1 edges.
    private static int[] referenceDistances(
            List<List<Integer>> graph, int source) {
        int n = graph.size();
        int inf = 1_000_000_000;
        int[] current = new int[n];
        Arrays.fill(current, inf);
        current[source] = 0;

        for (int round = 0; round < n - 1; round++) {
            int[] next = current.clone();
            for (int u = 0; u < n; u++) {
                if (current[u] == inf) {
                    continue;
                }
                for (int v : graph.get(u)) {
                    next[v] = Math.min(next[v], current[u] + 1);
                }
            }
            current = next;
        }

        for (int i = 0; i < n; i++) {
            if (current[i] == inf) {
                current[i] = -1;
            }
        }
        return current;
    }

    private static void checkPaths(
            List<List<Integer>> graph, BfsResult result) {
        int n = graph.size();
        int source = result.source();

        for (int target = 0; target < n; target++) {
            List<Integer> path = result.pathTo(target);
            int distance = result.distance()[target];

            if (distance == -1) {
                if (!path.isEmpty()) {
                    throw new AssertionError("Unreachable path exists");
                }
                continue;
            }
            if (path.size() != distance + 1 ||
                    path.get(0) != source ||
                    path.get(path.size() - 1) != target) {
                throw new AssertionError("Wrong path endpoints/length");
            }

            for (int i = 1; i < path.size(); i++) {
                int from = path.get(i - 1);
                int to = path.get(i);
                if (!graph.get(from).contains(to)) {
                    throw new AssertionError("Non-edge in path");
                }
            }
        }
    }

    private static void randomCrossCheck() {
        Random random = new Random(2026L);

        for (int test = 0; test < 200; test++) {
            int n = 1 + random.nextInt(9);
            boolean directed = random.nextBoolean();
            int m = random.nextInt(2 * n * n + 1);
            int[][] edges = new int[m][2];

            for (int e = 0; e < m; e++) {
                edges[e][0] = random.nextInt(n);
                edges[e][1] = random.nextInt(n);
            }

            List<List<Integer>> graph =
                    buildGraph(n, edges, directed);
            int source = random.nextInt(n);
            BfsResult found = bfs(graph, source);
            int[] expected = referenceDistances(graph, source);

            if (!Arrays.equals(found.distance(), expected)) {
                throw new AssertionError(
                        "Distance mismatch at test " + test);
            }
            checkPaths(graph, found);
        }
        System.out.println("randomCrossCheck=PASS (200 graphs)");
    }

    public static void main(String[] args) {
        int[][] undirectedEdges = {
            {0,1}, {0,2}, {1,3},
            {2,3}, {3,4}, {2,5}
        };
        List<List<Integer>> undirected =
                buildGraph(7, undirectedEdges, false);

        BfsResult fromZero = bfs(undirected, 0);
        System.out.println("undirectedDist=" +
                Arrays.toString(fromZero.distance()));
        System.out.println("pathTo4=" + fromZero.pathTo(4));
        System.out.println("pathTo5=" + fromZero.pathTo(5));
        System.out.println("pathTo6=" + fromZero.pathTo(6));
        System.out.println("pathTo0=" + fromZero.pathTo(0));

        System.out.println("multiSource=" +
                Arrays.toString(multiSourceDistances(
                        undirected, new int[]{1,3})));

        int[][] directedEdges = {
            {0,1}, {1,2}, {2,4},
            {0,3}, {3,4}, {4,5}
        };
        List<List<Integer>> directed =
                buildGraph(6, directedEdges, true);
        BfsResult directedBfs = bfs(directed, 0);
        System.out.println("directedDist=" +
                Arrays.toString(directedBfs.distance()));
        System.out.println("directedPath4=" +
                directedBfs.pathTo(4));
        System.out.println("reverseReach=" +
                bfs(directed, 4).distance()[0]);

        List<List<Integer>> single =
                buildGraph(1, new int[0][2], false);
        System.out.println("singleDist=" +
                Arrays.toString(bfs(single, 0).distance()));

        int[][] duplicateAndLoop = {
            {0,0}, {0,1}, {0,1}
        };
        System.out.println("selfLoopDist=" +
                Arrays.toString(bfs(buildGraph(2,
                        duplicateAndLoop, false), 0).distance()));

        System.out.println("emptyGraphSize=" +
                buildGraph(0, new int[0][2], false).size());

        randomCrossCheck();
    }
}
~~~

Compile and run with **JDK 17 or newer**:

~~~bash
javac UnweightedEdgeDistanceDemo.java
java UnweightedEdgeDistanceDemo
~~~

**Deterministic Output:**

~~~text
undirectedDist=[0, 1, 1, 2, 3, 2, -1]
pathTo4=[0, 1, 3, 4]
pathTo5=[0, 2, 5]
pathTo6=[]
pathTo0=[0]
multiSource=[1, 0, 1, 0, 1, 2, -1]
directedDist=[0, 1, 2, 1, 2, 3]
directedPath4=[0, 3, 4]
reverseReach=-1
singleDist=[0]
selfLoopDist=[0, 1]
emptyGraphSize=0
randomCrossCheck=PASS (200 graphs)
~~~

### Reading the Program Output

**Undirected graph:** source 0 has distances `[0,1,1,2,3,2,-1]`. Vertex 4 is 3 edges away, vertex 5 is 2 edges away. Vertex 6 is isolated and unreachable from 0. `pathTo0=[0]` contains **one vertex and zero edges**.

**Multi-source:** seeding vertices 1 and 3 at distance 0 yields `[1,0,1,0,1,2,-1]`. Vertex 5 has distance 2 via its shortest path to source 3 (`5–2–3`).

**Directed graph:** from 0 you can reach 4 via `0→3→4` in 2 edges. From 4 there is no path back to 0 along the declared arcs, so `reverseReach=-1`.

**Self-loops and parallel edges:** a 2-vertex graph with self-loop `0→0` and two parallel edges `0–1` still yields `[0,1]` from 0. Because BFS marks on enqueue, duplicate edges do not push vertex 1 repeatedly.

**Empty graph:** `buildGraph(0,...)` creates an empty adjacency list, yet no valid source exists to call `bfs`. Thus the example prints size 0 rather than calling BFS from 0 on an empty graph.

**Testing 200 graphs:** on each small graph, the program compares BFS distances with round-by-round edge relaxation, then verifies every `pathTo` path uses real edges and has edge count equal to `distance`. Any failure throws `AssertionError` before printing PASS.

## 9. Why Is the `n-1` Relaxation Reference Valid?

In a graph where every edge has **positive cost 1**, a shortest path can be chosen to be a **simple path** without repeated vertices. If any segment repeated into a cycle, removing the cycle would reduce the edge count, so a cyclic walk cannot be shortest.

A simple path on n vertices uses at most **n-1 edges**. Setting `d_0[source]=0`, others to infinity, and updating simultaneously:

~~~text
d_next[v] = min(
    d_previous[v],
    d_previous[u] + 1 for every edge u -> v
)
~~~

means after k rounds, `d_k[v]` is the minimum length among all paths from source to v using **at most k edges**. Thus n-1 rounds suffice to find shortest paths to all reachable vertices.

This reference method is for **verification**. Scanning all n vertices and m edges per round can take **O(n(n+m))**, slower than BFS's O(n+m), yet on small graphs it is a convenient oracle with a completely different mechanism.

**Note:** a valid BFS program still requires proving layer lengths and discovery-time marking. Two algorithms matching on some graphs do not replace a general proof.

## 10. Complexity and Storage Structures

Let `V` be the number of vertices and `E` the number of edges/arcs. With adjacency lists:

- Initializing `distance` and `parent`: **O(V)**.
- Each vertex is enqueued and dequeued **at most once**: O(V).
- Each directed edge is scanned in adjacency lists once; each undirected edge appears twice, and the constant factor 2 does not change asymptotic order: **O(E)**.
- Total BFS time: **O(V+E)**.
- Auxiliary memory for queue, distance, parent: **O(V)**.
- Graph adjacency list storage: **O(V+E)** space.

**Do not confuse path edge count with whole-graph edge count.** A path may have k edges, yet BFS may have to explore nearly every reachable vertex and edge to compute distances to **all** vertices.

**Early stopping for a single target:** if only the distance or one path from s to t is needed, you can stop **right when t is first discovered** after assigning `distance[t]` and `parent[t]` (or when t is popped). Correctness holds by the first-discovery theorem. However, distances of other **unexpanded** vertices are no longer complete BFS results.

**Early stopping cannot naively help counting all shortest paths:** to count every shortest path to the target, you must finish inspecting all edges from the layer before the target to sum all contributions; stopping right when first encountering the target misses equal-length paths.

### Adjacency Lists vs. Adjacency Matrix

If using a **V×V adjacency matrix**, each dequeue of u must scan all V columns to find neighbors, raising total time to **O(V²)** and matrix space to **O(V²)**. This can suit very dense graphs or inputs already given as matrices, whereas for sparse graphs, adjacency lists are usually much more economical.

If a graph has `V=10^5` vertices and `E≈V` edges, a V² matrix is impractical while adjacency lists fit comfortably in memory. Choose structures based on input scale, not just the algorithm.

## 11. BFS vs. DFS, Dijkstra, and 0-1 BFS

### DFS Does Not Guarantee Shortest Distance on First Visit

DFS (Depth-First Search) explores deep along one branch before backtracking. It excels at connectivity checks, component traversal, conditional cycle detection, or structural analysis, yet **standard DFS does not guarantee that first reaching a vertex yields the shortest path**.

Consider the **directed** graph:

~~~text
0 -> 1 -> 2 -> 3
 \-------------> 3
~~~

If DFS explores 1 before 3 and marks on discovery, it can first assign 3 a length of **3** via `0→1→2→3`. Yet direct edge `0→3` exists, so the true distance is **1**. BFS discovers 3 from layer 0 and immediately assigns 1.

**That does not mean DFS can never find shortest paths.** Exhaustive DFS over all simple paths or updating/relaxing distances whenever a shorter path is found can return the right answer, but lacks BFS's simple linear-time guarantee.

### Which Algorithm to Use When?

| Edge Type / Goal | Usually Appropriate Algorithm | Reason |
| --- | --- | --- |
| Every edge counts as 1 step | **BFS** | Layer-by-layer by edge count, O(V+E). |
| Positive or non-negative weights | **Dijkstra** (for total weight) | Priority queue ordered by tentative total cost, not edge count. |
| Weights only in {0,1} | **0-1 BFS** | Deque pushing 0-edges to front and 1-edges to back, typically O(V+E). |
| Negative edges without harmful negative cycles | **Bellman–Ford** or suitable algorithm | Dijkstra is not guaranteed with negative weights. |
| Only checking path existence | **BFS or DFS** | Shortest length not necessarily required. |
| Unweighted edges, multiple sources | **Multi-source BFS** | Seed all sources at layer 0, one pass. |

**"Minimum edges" and "minimum cost" are different problems:** if edges have weights, a path with fewer edges can be costlier than one with more edges. If asked for **fewest edges regardless of weight**, edge-count BFS still solves that goal provided each edge counts as one step; if asked for **minimum total weight**, use an algorithm suited to edge weights.

### Weight Counterexample

~~~text
s -> t          weight = 100
s -> a -> t     weights = 1 and 1
~~~

By **edge count**, `s→t` has length 1 and beats the 2-edge path through a. By **total cost**, the path through a costs 2 and beats the direct edge costing 100. On the same graph, two different objective functions yield two different answers.

## 12. From Grids and Mazes to Unweighted Graphs

BFS is widely used for boards, mazes, and grid maps:

- Each **walkable cell** is a vertex.
- Two cells share an edge if moving directly from one to the other in **one step** is allowed.
- If only up, down, left, right are permitted, a cell has at most 4 neighbors.
- If a cell is a wall, exclude it from walkable cells or do not generate edges into/out of walls.

With R rows and C columns, cell `(r,c)` maps to ID `r*C+c`. Four-directional moves:

~~~text
dr = [-1, 1, 0, 0]
dc = [0, 0, -1, 1]

For each direction k:
    nr = r + dr[k]
    nc = c + dc[k]
    accept if inside grid and not blocked[nr][nc]
~~~

Then run BFS from the starting cell. `distance[r][c]` is the **minimum number of moves** to that cell, because each step to an adjacent cell is **one edge**.

**Example:**

~~~text
S . . #
# # . .
. . . T
~~~

Under 4-directional rules, you must check actual paths; seeing T geometrically "close" to S does not guarantee reachability when walls intervene. BFS automatically finds the minimum steps around obstacles.

### Grid Modeling Pitfalls

- If **diagonal** moves are permitted, add those edges; otherwise 4-way BFS solves a different problem.
- If cells have **varying movement costs**, BFS computes **step count**, not total cost.
- If start or target is blocked, specify returning "unreachable" or an input error per problem spec.
- If **portals** teleport from A to B in one action, add edge `A→B`; if teleporting is free, that is a 0-weight edge and total-cost minimization may require 0-1 BFS.
- If movement state depends on collected keys, opened doors, or facing direction, **the state vertex is not just `(r,c)`**. Use `(r,c,mask)` or equivalent metadata to distinguish future options.

For R×C cells and constant direction count, BFS runs in **O(RC)** time and space when each valid cell/state is processed a constant number of times.

## 13. Special Cases to Handle

### 13.1. Disconnected Graphs

BFS from s visits only the **connected component containing s** in undirected graphs, or vertices **reachable along directed arcs** from s in directed graphs. Other vertices retain `distance=-1`. Never turn -1 into 0: 0 is reserved for the source (and seeded sources in multi-source BFS).

To visit **all components**, restart BFS at each unvisited vertex. However, that no longer produces **one distance array from a single initial source**; distinguish component-finding from single-source shortest paths.

### 13.2. Graphs with Self-Loops or Duplicate Edges

A **self-loop** `u→u` never improves distance because `distance[u]` is already known, so BFS skips it. **Parallel edges** lead to the same neighbor repeatedly, yet marking on enqueue ensures each vertex is enqueued once. Shortest distances **do not change**.

If switching to **counting paths**, parallel edges make "edge-sequence paths" differ from "vertex-sequence paths" as noted earlier; keep a consistent definition.

### 13.3. Single-Vertex and Empty Graphs

With `V=1`, if the source is the sole vertex 0, the distance array is `[0]` even with no edges.

With `V=0`, no **valid source index** exists. The example's graph builder returns an empty adjacency list, while `bfs(graph,0)` throws an input error. If a problem permits "empty graphs," decide explicitly whether the API returns empty arrays or rejects source queries; never read `distance[0]` on an empty array.

### 13.4. Multiple Edges, Different Traversal Orders

Neighbor listing order can alter `parent` and which tied shortest path is selected. It **must never** change `distance`. If changing neighbor order alters distances, there is likely a bug in queueing, marking, or distance updates.

### 13.5. Early Target Discovery

If only asking for distance from s to t, the value is already optimal as soon as `distance[t]` is first set. You can exit early to save time. However, if returning the full distance array as if BFS completed, reachable but unvisited vertices will still hold -1; clarify that early-stop results are **valid only for the queried target**.

### 13.6. Large Vertex Counts

In a graph of V vertices, a simple shortest path has at most V-1 edges. `int` suffices for distances when V fits in a normal Java array, though object-based adjacency lists may take substantial memory. For very large data, `head/to/next` arrays or CSR reduce object overhead without changing the BFS algorithm or its correctness.

## 14. Common Mistakes

1. **Using single-mark DFS for shortest paths** on general graphs; DFS's first visit does not guarantee minimum edges.
2. **Using a LIFO stack instead of a FIFO queue**, destroying distance-layer ordering.
3. **Marking visited on dequeue** and pushing duplicates repeatedly, increasing cost and scrambling `parent`.
4. **Reassigning `distance[v]` on later edges**, even though v was already discovered along a shortest path.
5. **Initializing all distances to 0**, losing distinction between source and unreachable vertices.
6. **Forgetting to set `distance[source]=0`** before enqueueing.
7. **Confusing path length with vertex count** instead of edge count.
8. **Writing `distance[v]=distance[u]`** instead of `distance[u]+1`.
9. **Treating a directed graph as undirected**, inventing nonexistent reverse edges.
10. **Forgetting reverse edges** when the graph is undirected.
11. **Stopping early when distances to all vertices are still required**, leaving false -1 values.
12. **Returning an empty list for source→source**, confusing it with unreachable.
13. **Reconstructing from `parent` without reversing**, outputting target-to-source instead of source-to-target.
14. **Not checking `distance[target]==-1` before reconstruction**, treating an unreachable vertex as a valid path.
15. **Reusing an un-reset global `visited` array** when running BFS for a new source.
16. **Using `ArrayList.remove(0)` as a queue** on large inputs, paying element-shift overhead.
17. **Thinking BFS solves every weighted shortest-path problem**, including 0-cost or 100-cost edges.
18. **Confusing 0-1 BFS with ordinary BFS** when weight-0 edges exist.
19. **Computing grid distances while forgetting blocked cells or move rules**, solving the wrong model.
20. **Running separate BFS passes per source for nearest-source queries**, missing single-pass multi-source BFS.
21. **Assuming `parent` is unique**; multiple shortest paths may exist.
22. **Confusing shortest-path count with one reconstructed path**, since storing only `parent` does not count all paths.
23. **Forgetting to validate vertex indices** when building adjacency lists.
24. **Stating O(V²) BFS time for all storage models**, overlooking O(V+E) for adjacency lists.
25. **Using Manhattan distance for mazes with walls**, where paths must detour around obstacles.
26. **Adding 1-step super-source edges without subtracting the offset** in nearest-source problems, shifting answers by 1.
27. **Forgetting the `source==target` case**, where the answer must immediately be 0.
28. **Confusing edge weights with minimum-edge objectives**; the algorithm must solve the actual objective function.

## 15. Self-Test Exercises with Solutions

**Exercise 1.** How many edges are in path `0→2→5→7`? **Answer:** 3 edges, even though there are 4 vertices.

**Exercise 2.** What is `dist(s,s)` for a valid s? **Answer:** 0, via the empty path crossing zero edges.

**Exercise 3.** What should be stored for a vertex t unreachable from s? **Answer:** by convention `distance[t]=-1`; theoretically infinite/no finite distance.

**Exercise 4.** An undirected graph has edges `(0,1),(1,2),(0,2)`. What is the distance from 0 to 2? **Answer:** 1 via direct edge `0–2`, not 2 through vertex 1.

**Exercise 5.** A directed graph has arc `0→1` and no arc `1→0`. Can you go from 1 to 0? **Answer:** no, unless another path of arcs leads back to 0.

**Exercise 6.** Why does BFS need FIFO? **Answer:** to discover/process vertices in non-decreasing distance layers, ensuring first discovery is a shortest path.

**Exercise 7.** In the 7-vertex example, starting from 0, what is `distance[4]`? **Answer:** 3; one path is `0→1→3→4`.

**Exercise 8.** In the same example, why can `parent[3]` be either 1 or 2? **Answer:** both are at distance 1 from source and adjacent to 3; paths to 3 through either are 2 edges long.

**Exercise 9.** Given `parent[4]=3, parent[3]=1, parent[1]=0`, how do you reconstruct the path from 0 to 4? **Answer:** walk backward from 4 to get `[4,3,1,0]`, then reverse to `[0,1,3,4]`.

**Exercise 10.** With two sources 1 and 3 in the example graph, what is vertex 5's distance to the nearest source? **Answer:** 2 via `5–2–3`.

**Exercise 11.** What initial distance does multi-source BFS assign to each source? **Answer:** 0, placing all of them into the queue at layer 0 simultaneously.

**Exercise 12.** On the same graph, if the source list is empty, what is the distance array? **Answer:** all -1 by convention since no source exists to start from.

**Exercise 13.** Why can DFS visiting 3 via `0→1→2→3` fail if `0→3` exists? **Answer:** DFS hits 3 at length 3 first, whereas the shortest path has 1 edge; BFS avoids this mistake.

**Exercise 14.** Direct edge `s→t` costs 100, and path `s→a→t` costs 1+1. Which is chosen for **minimum edges**? **Answer:** the direct edge, 1 edge long. Which for **minimum total cost**? The path through a with cost 2.

**Exercise 15.** If a graph has self-loop `0→0`, does that make the distance from 0 to 0 equal to 1? **Answer:** no, the distance remains 0 via the empty path.

**Exercise 16.** If only the distance to one target t is needed, when can BFS stop? **Answer:** right when t is first discovered after setting its distance, or when t is dequeued; do not treat unvisited vertices' distances as final.

**Exercise 17.** For an adjacency list with V vertices and E edges, what is BFS's complexity? **Answer:** O(V+E) time, O(V) auxiliary space for the queue and state arrays.

**Exercise 18.** On an R×C grid with 4-way movement and walls, what problem does BFS solve? **Answer:** minimum movement steps from the start cell to every reachable cell obeying the 4-way rules and walls.

**Exercise 19.** If a cell is both source and target and unblocked, how many edges are on the path? **Answer:** 0.

**Exercise 20.** Why doesn't `distance[v]` need updating a second time when another path to v is encountered? **Answer:** BFS discovers v first along a minimum-edge path thanks to layer order; no later discovery can yield a shorter path.

**Exercise 21.** To count **all** shortest paths, is storing only `parent[v]` enough? **Answer:** no. `parent` records one path; you also need path-count sums across all edges from the preceding shortest-path layer.

**Exercise 22.** If edge weights are only 0 and 1, which algorithm finds minimum total weight? **Answer:** 0-1 BFS or an appropriate shortest-path algorithm, not `dist[v]=dist[u]+1` for every edge.

## 16. Edge-Count Distance BFS Implementation Checklist

1. **Directed or undirected?** Build only permitted edges.
2. **Minimum edges or minimum total weight?** BFS directly solves only unit-cost steps.
3. **Are vertices indexed in bounds?** Validate source, target, and all edge endpoints.
4. **Initialized `distance=-1`, `parent=-1`?** Source must have distance 0.
5. **Is the queue FIFO?** Use `ArrayDeque` or an appropriate queue.
6. **Marked right on enqueue?** Each vertex enters the queue at most once.
7. **On newly discovered `u→v`, did you set `distance[v]=distance[u]+1`?**
8. **Saved `parent[v]=u` if reconstructing paths?** Reversed the chain after backtracking?
9. **Distinguished unreachable (-1), source→source (0), and positive distances?**
10. **If multi-source, seeded all sources at distance 0 in one BFS?**
11. **If stopping early for one target, avoided presenting incomplete distances as whole-graph results?**
12. **On grids, accurately handled walls, bounds, move directions, weights, and extra state?**
13. **Tested duplicate edges, self-loops, disconnected graphs, single-vertex, and empty graphs?**
14. **Tested graphs with multiple shortest paths and one-way directed graphs?**
15. **Verified layer invariant and O(V+E) complexity with adjacency lists?**

**Key takeaway:** in unweighted graphs, BFS finds shortest distances by **edge count** via a FIFO queue and the **mark-on-discovery** rule. `distance[v]` gives minimum steps, `parent[v]` reconstructs a shortest path, and -1 denotes unreachable. When edges have unequal weights, special movement rules, or extra state dependencies, reformulate the model and pick an appropriate algorithm rather than applying BFS mechanically.
