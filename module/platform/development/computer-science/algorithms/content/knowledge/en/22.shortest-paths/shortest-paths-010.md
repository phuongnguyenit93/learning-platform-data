# 0–1 BFS for Zero or One Edge Weights

**0–1 BFS (zero-one breadth-first search)** is an algorithm for finding **shortest paths by total weight** on directed or undirected graphs where **every edge has weight equal to 0 or 1**. The algorithm uses a **deque (double-ended queue)** instead of a pure FIFO queue or a general priority queue:

- Traversing an edge of weight **0**: push the improved vertex to the **front of the deque** (`addFirst`).
- Traversing an edge of weight **1**: push the improved vertex to the **back of the deque** (`addLast`).
- Only update when finding a **strictly smaller total cost** than the known distance, and skip stale entries in the deque.

Thanks to the two special weight values, the deque maintains processing order like a stripped-down Dijkstra without needing a heap. With adjacency lists, 0–1 BFS takes **O(V+E)** time and **O(V+E)** memory when including adjacency lists and deque entries; distance/parent arrays take `O(V)`. This lesson belongs to the **Shortest Paths** group of Computer Science Algorithms.

This lesson explains why standard BFS fails when weight-0 edges exist, proves the front/back insertion principle, shows how to avoid wrong updates or infinite loops, covers path reconstruction, multi-source 0–1 BFS, directed/undirected graphs, grids with free moves, unreachable cases, comparisons with Dijkstra and Bellman–Ford, a standalone Java 17+ example, testing, and exercises with solutions.

## 1. Problem Statement

Given a graph `G=(V,E)`. Each edge/arc `e` has weight `w(e)∈{0,1}`. Given a source vertex `s`, find distances:

`dist(s,v) = min_{P:s→v} Σ_{e∈P} w(e)`

where `P` is a valid path along edge directions. **This is total weight, not edge count.** A path of 10 weight-0 edges has total cost 0, while a path with a single weight-1 edge has total cost 1.

**Conventions in the program:**

- Vertices are numbered `0..n-1`.
- Source `s` has distance 0 to itself.
- Unreachable vertices have `distance=-1` (in place of infinity).
- Weights **must only be 0 or 1**; weights like 2, -1, 100, or fractional values lie outside this algorithm's scope.
- **Parallel edges** and **self-loops** may exist; they do not break the algorithm.
- The problem may be directed or undirected; adjacency lists must be built per the specification.
- The primary objective is **minimum total-weight distance** and optionally reconstructing **one path achieving that cost**, not defaulting to fewest edges among equal-cost paths.

### Crucial Example: Fewest Edges Differs from Lowest Cost

Consider three arcs:

~~~text
0 -> 1     weight 1
0 -> 2     weight 0
2 -> 1     weight 0
~~~

Path `0→1` has only **1 edge** yet costs **1**. Path `0→2→1` has **2 edges** yet costs **0+0=0**. If the problem asks for minimum total weight, the answer from 0 to 1 is **0**, via vertex 2.

A regular unweighted BFS can discover vertex 1 first via the direct edge and assign distance **1 edge**; that answer is right for **edge count**, yet **wrong for total weight**. Hence you cannot simply replace `1` in BFS's formula with edge weights while keeping the “discover once and never revisit” rule.

## 2. Why Does a Deque Suffice Without a Priority Queue?

In general Dijkstra, we pick the vertex with the smallest tentative distance using a **priority queue**. With weights only 0/1, consider a vertex `u` processed at distance `d`:

- Via a 0-edge, the proposed distance for `v` is **d**.
- Via a 1-edge, the proposed distance for `v` is **d+1**.

If deque entries are being popped in **nondecreasing** distance order, newly discovered entries will only have level **d** or **d+1**. Therefore:

- Entries of distance `d` go to the **front** to be processed with the current layer.
- Entries of distance `d+1` go to the **back** to be processed after level-`d` entries.

In this way, the deque always yields the candidate with the smallest distance among pending valid candidates without sorting everything with a heap.

### Update Rule (Relaxation)

Given `distance[u]=d` and edge `u→v` of weight `w`. Compute:

`candidate = distance[u] + w`

If `v` has no distance yet or `candidate < distance[v]`, update:

~~~text
distance[v] = candidate
parent[v] = u

if weight == 0:
    deque.addFirst(v)
else:
    deque.addLast(v)
~~~

If `candidate==distance[v]`, **do not update** when only one shortest path is needed. Updating with `<=` allows zero-weight cycles to push entries into the deque endlessly without improving the result.

### Understanding “Nondecreasing Deque” Precisely

A safe implementation stores **pairs `(vertex, distance at insertion time)`** rather than just vertex IDs. For example, `Entry(vertex, snapshotDistance)`.

If that vertex is later reached with a smaller distance, the older record becomes **stale**. Upon popping from the front of the deque:

~~~text
entry = deque.removeFirst()

if entry.snapshotDistance != distance[entry.vertex]:
    continue                 // Skip stale entry.
~~~

This allows the same vertex to appear temporarily multiple times in the deque while keeping processing accurate. Valid pending entries are processed in nondecreasing distance-level order; stale entries are skipped without scanning their edges. One can implement a vertex-only deque with a suitable invariant, yet snapshot pairs are clearer and easier to test.

**Never use a `visited` array to lock a vertex immediately upon enqueuing.** A vertex can be discovered first via a cost-1 path and later improved to 0 via a free edge. Blocking updates after first discovery yields wrong answers.

## 3. Complete Example with an Isolated Vertex

Consider a **directed** graph with 8 vertices and the following arcs, in declared order:

| Arc | Weight |
| --- | ---: |
| 0→1 | 1 |
| 0→2 | 0 |
| 2→1 | 0 |
| 1→3 | 1 |
| 2→4 | 1 |
| 4→3 | 0 |
| 3→5 | 0 |
| 4→5 | 1 |
| 5→6 | 1 |
| 1→6 | 1 |

Vertex **7 has no edges**. Source is `s=0`.

### Initial Steps

~~~text
distance = [0,-1,-1,-1,-1,-1,-1,-1]
deque = [(0,0)]
~~~

Pop vertex 0:

- Inspect `0→1` with `w=1`: `distance[1]=1`, push `(1,1)` to the back.
- Inspect `0→2` with `w=0`: `distance[2]=0`, push `(2,0)` to the front.

Deque after this step:

~~~text
front [(2,0), (1,1)] back
~~~

Because `(2,0)` is at the front, the algorithm processes 2 before 1 even though 1 was discovered earlier.

Pop vertex 2, inspect:

- `2→1` with `w=0`, giving `candidate=0` **smaller** than old `distance[1]=1`. Update `distance[1]=0`, `parent[1]=2`, and push `(1,0)` to the front of the deque.
- `2→4` with `w=1`, setting `distance[4]=1`, pushing `(4,1)` to the back.

Now the deque contains both the new record `(1,0)` and the old record `(1,1)`. When `(1,1)` is popped later, the snapshot check sees it is stale and **skips it**.

Continuing through the remaining arcs gives:

~~~text
distance = [0,0,0,1,1,1,1,-1]
parent   = [-1,2,0,1,2,3,1,-1]
~~~

The shortest path from 0 to 1 by cost is `0→2→1`, having **2 edges** yet **cost 0**. Path `0→2→1→6` has **3 edges**, total cost **1**. Vertex 7 is unreachable, so `distance[7]=-1` and its returned path is `[]`.

### Comparison Table with Regular BFS

| Target | 0/1 Total-Weight Distance | Fewest Edges (Ignoring Weights) |
| ---: | ---: | ---: |
| 0 | 0 | 0 |
| 1 | 0 | 1 |
| 2 | 0 | 1 |
| 3 | 1 | 2 |
| 4 | 1 | 2 |
| 5 | 1 | 3 |
| 6 | 1 | 2 |
| 7 | Unreachable | Unreachable |

**Different questions can have different answers.** Never use regular BFS results to directly validate minimum total cost, unless **all weights equal 1**.

## 4. Single-Source 0–1 BFS Pseudocode

~~~text
ALGORITHM ZERO_ONE_BFS(graph, source)
    REQUIRE every edge weight is 0 or 1

    distance[v] <- INF for every vertex v
    parent[v] <- NONE for every vertex v

    distance[source] <- 0
    deque <- empty deque
    PUSH_FRONT(deque, (source, 0))

    WHILE deque is not empty DO
        (u, snapshot) <- POP_FRONT(deque)

        IF snapshot != distance[u] THEN
            CONTINUE
        END IF

        FOR EACH edge (u -> v, weight w) DO
            candidate <- distance[u] + w

            IF candidate < distance[v] THEN
                distance[v] <- candidate
                parent[v] <- u

                IF w == 0 THEN
                    PUSH_FRONT(deque, (v, candidate))
                ELSE
                    PUSH_BACK(deque, (v, candidate))
                END IF
            END IF
        END FOR
    END WHILE

    RETURN distance, parent
END ALGORITHM
~~~

**INF** denotes unknown distance. In the Java code in Section 8, for convenient printing, we use **`-1`** as “unreachable” and check `old==-1` separately before comparing. With nonnegative 0/1 weights, all valid distances are nonnegative so `-1` causes no ambiguity.

Improvement condition:

~~~text
old == -1 OR candidate < old
~~~

If there is no improvement, do not push another deque entry; on ties, do not modify `parent`. This method finds **one** shortest solution; if **all shortest paths** are needed, extra logic is required and zero-weight cycles must be handled carefully.

### When Should `visited` Be Marked?

Regular BFS (all edges cost 1) can mark immediately upon enqueuing, because the first discovery is already optimal. Yet **0–1 BFS must not lock a vertex upon first enqueue**: path `0→1` costing 1 and `0→2→1` costing 0 is a counterexample.

A “settled” state can be used **when popping in minimum-distance order** just like Dijkstra; then you must preserve the settling invariant and not break relaxation. The Java example does not need `visited`: it updates whenever distance decreases and discards stale entries.

## 5. Correctness Proof

### 5.1. Assigned Distances Always Have an Actual Path

Initially source `s` has distance 0 corresponding to the empty path. Each relaxation from `u` along edge `u→v` of weight `w`, given a path to `u` costing `distance[u]`, appends the edge to form a path to `v` costing `distance[u]+w`. Thus every assigned finite `distance[v]` is the **cost of a valid path**, never mysteriously lower than the true optimum.

### 5.2. Valid Entries Are Processed in Nondecreasing Distance Order

Suppose a valid entry is popped at level `d`. Since all weights are only 0/1, updates from it have level **`d` or `d+1`**. Level-`d` entries go to the front of the deque, and level-`(d+1)` entries go to the back. Initially the deque has only level 0, so by induction the deque preserves nondecreasing level order among valid entries; stale entries do not alter the processing order of valid entries because they are skipped.

This exact property lets the deque replace a heap: it processes cost levels in Dijkstra-like order, where 0-edges stay in the current level and 1-edges advance to the next level.

### 5.3. When a Vertex Is Processed at Minimum Level, No Better Path Remains

Suppose `u` is popped from the deque at distance `d` and there existed a path from `s` to `u` costing `d'<d`. Along that path, consider the first vertex not yet processed at its optimal distance level; its predecessor already had its optimal distance and was processed earlier in nondecreasing order, so it relaxed the edge leading to it with cost no greater than the optimal path's prefix. Repeating this along prefixes shows `u` must have been discovered/processed at level at most `d'` before reaching `d`—a contradiction.

Therefore, popping from the front of the deque with relaxation is valid: every reachable vertex eventually receives its optimal distance.

### 5.4. Completeness and Termination

Every valid path from `s` is a sequence of edges. Starting from the source, outgoing edges are examined; each time a vertex's distance improves, it is pushed into the deque, so paths that can yield further improvements continue to be explored. Unreachable vertices are never relaxed and remain `-1`.

Weights are nonnegative and finite distances update **strictly decreasingly**, so the algorithm cannot update forever due to zero-weight cycles. In 0–1 BFS, level ordering in the deque ensures each vertex is processed at its optimal level and proposed improvements are finite; the process terminates.

### 5.5. When Can We Stop Early?

If only the **distance value from source `s` to target `t`** is needed, we can stop when `t` is **popped from the deque with a still-valid snapshot** (becoming the minimum-distance entry). Never stop simply **upon first enqueuing `t`**, because `t` may still be improved from 1 down to 0 afterward.

If returning the entire distance array for all vertices or analyzing all shortest paths, run until the deque empties. The arrays at an early-stop point may still contain **non-optimal** distances for other vertices.

## 6. Complexity: Why `O(V+E)`?

Let `V` be the number of vertices and `E` the number of edges/arcs.

- Building adjacency lists: **`O(V+E)`** time and memory.
- Initializing distances and parents: **`O(V)`**.
- Adding/removing at front or back of `ArrayDeque`: **`O(1)` amortized per operation**.
- With proper relaxation and the 0/1 deque order, each vertex is usefully processed at its optimal distance; older entries are caught as stale, and the total entries pushed corresponds only to successful relaxations, bounded by `O(V+E)`.
- Each adjacency list is scanned only during useful pops; total **`O(E)`**.
- Overall algorithm: **`O(V+E)`** time, **`O(V+E)`** memory including graph and deque; the `distance,parent` arrays alone take **`O(V)`**.

Another perspective: 0–1 BFS is **specialized Dijkstra** for weight set `{0,1}`. There is no need for a heap tree costing `O(log V)` per operation because pending candidate distances span only two consecutive levels.

### Pitfalls in Analysis

**Do not conclude the queue always holds at most one entry per vertex** in the snapshot version. A vertex can temporarily exist at two cost levels; the stale one will be discarded. Account for the deque cost rather than assuming its length is always `≤V` at every instant.

**Counting states versus vertices:** graphs with parallel edges cause multiple edge checks, yet relax only on strict improvement. Zero-weight edges forming cycles never push distances negative.

**Do not confuse `O(V+E)` with `O(V²)`:** scanning neighbors via a `V×V` adjacency matrix increases lookup cost to `O(V²)`. For sparse graphs with adjacency lists, `O(V+E)` is a major advantage.

**High-vertex-count memory:** Java adjacency lists have many list and object allocations; if `V,E` are huge, CSR or flat edge arrays save overhead, while the 0–1 BFS relaxation logic remains the same.

## 7. Reconstructing Shortest Paths

Whenever relaxing `u→v` succeeds, set `parent[v]=u`. After the algorithm finishes, if `distance[t]>=0`, start from `t` and trace `parent` back to `-1`; reverse the sequence to get a path from source to `t`.

~~~text
FUNCTION PATH_TO(target)
    IF distance[target] == -1 THEN
        RETURN []
    END IF

    reversed <- []
    cur <- target
    WHILE cur != -1 DO
        APPEND cur TO reversed
        cur <- parent[cur]
    END WHILE

    REVERSE(reversed)
    RETURN reversed
END FUNCTION
~~~

In the example, `parent[1]=2` and `parent[2]=0`, so `pathTo(1)=[0,2,1]`. Its path cost is `w(0,2)+w(2,1)=0`, matching `distance[1]=0`.

**Source equals target:** `pathTo(s)=[s]`, having 1 vertex, **0 edges**, and total cost 0. **Unreachable vertex:** returns `[]`. These are two distinct cases.

**Multiple optimal paths:** if a path of cost 1 takes three edges and another path of cost 1 takes five edges, both are optimal by **cost**. The strict `candidate<old` rule keeps whichever appeared earlier; it **does not guarantee the fewest-edge path among equal-cost paths** or the lexicographically smallest path.

**Zero-weight cycles:** infinitely many optimal-cost *walks* can still exist by looping around 0-cycles arbitrarily often. 0–1 BFS with `parent` returns only **one concrete path**, not all walks. If a problem asks to count shortest paths, clarify simple paths vs walks vs edge-distinct paths and handle 0-cycles; unweighted BFS's path-counting addition **must not be applied blindly**.

## 8. Java 17+: Standalone 0–1 BFS and Testing

The program below uses:

- `Graph` with adjacency lists, a **directed/undirected** option, and validation of endpoints and `0/1` weights.
- `Entry(vertex,snapshot)` to discard stale deque entries.
- `solve(graph,source)` returning distances and parent array; `pathTo` constructs a minimum-cost path.
- `multiSourceDistances` initializing multiple sources simultaneously at cost 0.
- `hopDistances`, regular BFS ignoring weights to show **fewest edges differs from minimum total cost**.
- `bellmanFordReference`, performing `n-1` edge-relaxation rounds to independently verify distances on small graphs.
- `crossCheck` using a fixed seed to generate 200 directed/undirected graphs with self-loops and parallel edges, checking distances and path validity.

Create file **`ZeroOneBfsDemo.java`**:

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;
import java.util.Random;

public class ZeroOneBfsDemo {
    record Edge(int to, int weight) {}
    record Entry(int vertex, int snapshot) {}

    record Result(int[] distance, int[] parent) {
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
                if (reversed.size() > distance.length) {
                    throw new IllegalStateException("Parent cycle");
                }
            }
            Collections.reverse(reversed);
            return List.copyOf(reversed);
        }
    }

    static final class Graph {
        final List<List<Edge>> adjacency = new ArrayList<>();

        Graph(int n, int[][] arcs, boolean directed) {
            Objects.requireNonNull(arcs, "arcs");
            if (n < 0) {
                throw new IllegalArgumentException("Negative n");
            }
            for (int i = 0; i < n; i++) {
                adjacency.add(new ArrayList<>());
            }

            for (int[] arc : arcs) {
                if (arc == null || arc.length != 3) {
                    throw new IllegalArgumentException("Need {u,v,w}");
                }
                int u = arc[0], v = arc[1], w = arc[2];
                if (u < 0 || u >= n || v < 0 || v >= n ||
                        (w != 0 && w != 1)) {
                    throw new IllegalArgumentException(
                            "Invalid endpoint/weight");
                }
                adjacency.get(u).add(new Edge(v, w));
                if (!directed) {
                    adjacency.get(v).add(new Edge(u, w));
                }
            }
        }

        int size() {
            return adjacency.size();
        }
    }

    private static Result run(Graph g, int[] sources) {
        Objects.requireNonNull(g, "graph");
        Objects.requireNonNull(sources, "sources");

        int n = g.size();
        int[] distance = new int[n];
        int[] parent = new int[n];
        Arrays.fill(distance, -1);
        Arrays.fill(parent, -1);
        ArrayDeque<Entry> deque = new ArrayDeque<>();

        for (int s : sources) {
            if (s < 0 || s >= n) {
                throw new IllegalArgumentException("Invalid source");
            }
            if (distance[s] == -1) {
                distance[s] = 0;
                deque.addFirst(new Entry(s, 0));
            }
        }

        while (!deque.isEmpty()) {
            Entry entry = deque.removeFirst();
            int u = entry.vertex();

            if (entry.snapshot() != distance[u]) {
                continue; // Distance of old entry is stale.
            }

            for (Edge edge : g.adjacency.get(u)) {
                int v = edge.to();
                int next = distance[u] + edge.weight();

                if (distance[v] == -1 || next < distance[v]) {
                    distance[v] = next;
                    parent[v] = u;

                    Entry candidate = new Entry(v, next);
                    if (edge.weight() == 0) {
                        deque.addFirst(candidate);
                    } else {
                        deque.addLast(candidate);
                    }
                }
            }
        }
        return new Result(distance, parent);
    }

    public static Result solve(Graph graph, int source) {
        return run(graph, new int[]{source});
    }

    public static int[] multiSourceDistances(
            Graph graph, int[] sources) {
        return run(graph, sources).distance();
    }

    // Regular BFS: EVERY edge counts as 1 step.
    private static int[] hopDistances(Graph g, int source) {
        int n = g.size();
        if (source < 0 || source >= n) {
            throw new IllegalArgumentException("Invalid source");
        }
        int[] hops = new int[n];
        Arrays.fill(hops, -1);
        ArrayDeque<Integer> queue = new ArrayDeque<>();
        hops[source] = 0;
        queue.addLast(source);

        while (!queue.isEmpty()) {
            int u = queue.removeFirst();
            for (Edge e : g.adjacency.get(u)) {
                if (hops[e.to()] == -1) {
                    hops[e.to()] = hops[u] + 1;
                    queue.addLast(e.to());
                }
            }
        }
        return hops;
    }

    // Independent oracle: n-1 edge-relaxation rounds using synchronous copy.
    private static int[] bellmanFordReference(
            Graph g, int source) {
        int n = g.size();
        int[] dist = new int[n];
        Arrays.fill(dist, -1);
        dist[source] = 0;

        for (int round = 0; round < n - 1; round++) {
            int[] next = dist.clone();
            for (int u = 0; u < n; u++) {
                if (dist[u] == -1) {
                    continue;
                }
                for (Edge e : g.adjacency.get(u)) {
                    int candidate = dist[u] + e.weight();
                    if (next[e.to()] == -1 ||
                            candidate < next[e.to()]) {
                        next[e.to()] = candidate;
                    }
                }
            }
            dist = next;
        }
        return dist;
    }

    private static void verifyPaths(
            Graph g, int source, Result r) {
        for (int target = 0; target < g.size(); target++) {
            List<Integer> path = r.pathTo(target);
            int cost = r.distance()[target];

            if (cost == -1) {
                if (!path.isEmpty()) {
                    throw new AssertionError("Unreachable path");
                }
                continue;
            }
            if (path.isEmpty() || path.get(0) != source ||
                    path.get(path.size() - 1) != target ||
                    path.size() > g.size()) {
                throw new AssertionError("Wrong path endpoints");
            }

            int totalCost = 0;
            for (int i = 1; i < path.size(); i++) {
                int u = path.get(i - 1);
                int v = path.get(i);
                int expectedWeight =
                        r.distance()[v] - r.distance()[u];

                boolean foundEdge = false;
                for (Edge e : g.adjacency.get(u)) {
                    if (e.to() == v &&
                            e.weight() == expectedWeight) {
                        foundEdge = true;
                        totalCost += e.weight();
                        break;
                    }
                }
                if (!foundEdge) {
                    throw new AssertionError("Invalid parent edge");
                }
            }

            if (totalCost != cost) {
                throw new AssertionError("Wrong path cost");
            }
        }
    }

    private static void crossCheck() {
        Random random = new Random(2026L);

        for (int test = 0; test < 200; test++) {
            int n = 1 + random.nextInt(8);
            boolean directed = random.nextBoolean();
            int m = random.nextInt(2 * n * n + 1);
            int[][] arcs = new int[m][3];

            for (int i = 0; i < m; i++) {
                arcs[i][0] = random.nextInt(n);
                arcs[i][1] = random.nextInt(n);
                arcs[i][2] = random.nextInt(2);
            }

            Graph g = new Graph(n, arcs, directed);
            int source = random.nextInt(n);
            Result found = solve(g, source);
            int[] expected = bellmanFordReference(g, source);

            if (!Arrays.equals(found.distance(), expected)) {
                throw new AssertionError(
                        "Distance mismatch at test " + test);
            }
            verifyPaths(g, source, found);

            int source2 = random.nextInt(n);
            int[] multiple = multiSourceDistances(
                    g, new int[]{source, source2, source});
            int[] fromSecond = bellmanFordReference(g, source2);

            for (int v = 0; v < n; v++) {
                int x = expected[v], y = fromSecond[v];
                int best = x < 0 ? y : (y < 0 ? x : Math.min(x, y));
                if (multiple[v] != best) {
                    throw new AssertionError(
                            "Multi-source mismatch at test " + test);
                }
            }
        }
        System.out.println("crossCheck=PASS (200 graphs)");
    }

    public static void main(String[] args) {
        Graph directed = new Graph(8, new int[][]{
            {0,1,1}, {0,2,0}, {2,1,0}, {1,3,1},
            {2,4,1}, {4,3,0}, {3,5,0}, {4,5,1},
            {5,6,1}, {1,6,1}
        }, true);

        Result fromZero = solve(directed, 0);
        System.out.println("mainDist=" +
                Arrays.toString(fromZero.distance()));
        System.out.println("mainPath1=" + fromZero.pathTo(1));
        System.out.println("mainPath6=" + fromZero.pathTo(6));
        System.out.println("mainPath7=" + fromZero.pathTo(7));
        System.out.println("mainMulti=" +
                Arrays.toString(multiSourceDistances(
                        directed, new int[]{0,4})));
        System.out.println("fewestEdgesTo1=" +
                hopDistances(directed, 0)[1]);
        System.out.println("zeroOneCostTo1=" +
                fromZero.distance()[1]);

        Graph undirected = new Graph(5, new int[][]{
            {0,1,1}, {1,2,0}, {2,3,0},
            {3,4,1}, {0,4,1}
        }, false);
        Result undirectedResult = solve(undirected, 0);
        System.out.println("undirectedDist=" +
                Arrays.toString(undirectedResult.distance()));
        System.out.println("undirectedPath3=" +
                undirectedResult.pathTo(3));

        Graph loops = new Graph(3, new int[][]{
            {0,0,0}, {0,1,1}, {0,1,0},
            {1,2,0}, {2,1,0}
        }, true);
        Result loopResult = solve(loops, 0);
        System.out.println("loopsAndParallelDist=" +
                Arrays.toString(loopResult.distance()));
        System.out.println("loopsAndParallelPath2=" +
                loopResult.pathTo(2));

        System.out.println("reverseFrom6To0=" +
                solve(directed, 6).distance()[0]);
        System.out.println("emptyGraphSize=" +
                new Graph(0, new int[0][3], true).size());

        crossCheck();
    }
}
~~~

Compile and run with **JDK 17 or later**:

~~~bash
javac ZeroOneBfsDemo.java
java ZeroOneBfsDemo
~~~

**Deterministic output:**

~~~text
mainDist=[0, 0, 0, 1, 1, 1, 1, -1]
mainPath1=[0, 2, 1]
mainPath6=[0, 2, 1, 6]
mainPath7=[]
mainMulti=[0, 0, 0, 0, 0, 0, 1, -1]
fewestEdgesTo1=1
zeroOneCostTo1=0
undirectedDist=[0, 1, 1, 1, 1]
undirectedPath3=[0, 1, 2, 3]
loopsAndParallelDist=[0, 0, 0]
loopsAndParallelPath2=[0, 1, 2]
reverseFrom6To0=-1
emptyGraphSize=0
crossCheck=PASS (200 graphs)
~~~

### Explaining the Java Output

**`mainDist`:** 0 to 1 costs 0 via two free edges `0→2→1`. Vertices 3, 4, 5, 6 have minimum cost 1. Vertex 7 is isolated, hence `-1`.

**`mainPath6`:** `0→2→1→6` has weights `0+0+1=1`; a valid path attaining `distance[6]=1`.

**`mainMulti`:** choosing sources 0 and 4. Since `4→3` has weight 0 and `3→5` has weight 0, vertices 3 and 5 achieve distance 0 to the nearest source; vertex 6 still requires 1.

**`fewestEdgesTo1=1` vs `zeroOneCostTo1=0`:** same graph, two different objectives, matching the opening example.

**`undirectedDist`:** undirected edges are added in **both directions**, so distances from 0 to all vertices are `[0,1,1,1,1]`. Path `0→1→2→3` uses 3 edges yet costs only 1.

**`loopsAndParallelDist`:** self-loop `0→0` weight 0 and arc `2→1` weight 0 form free cycles; they do not keep getting pushed into the deque because updates occur only when `candidate<old`. Two parallel arcs `0→1` have weights 1 and 0; the 0-edge lowers vertex 1's distance to 0.

**`reverseFrom6To0=-1`:** directed graph; from 6 there is no path back to 0.

**`crossCheck`:** 200 small graphs using a fixed seed, possibly containing self-loops and parallel edges; compares single-source distances against reference Bellman–Ford, checks `parent` path edges and path cost, and compares multi-source results against the min of two Bellman–Ford runs. If wrong, throws `AssertionError` before printing `PASS`.

### Implementation Limitations

An `n=0` graph can be constructed and its size 0 printed, yet **`solve(graph,0)` cannot be called** because there is no valid source vertex. `multiSourceDistances` accepts an empty source array and returns all `-1`; with an empty graph and empty sources, it returns an empty array.

All weights must be strictly `0/1`. The constructor intentionally throws `IllegalArgumentException` on out-of-range endpoints or invalid weights; it never silently clamps 2 to 1 or -1 to 0.

## 9. Why Is `n−1` Rounds Enough for the Bellman–Ford Oracle?

On graphs with **nonnegative weights**, any shortest path can be replaced by a **simple path** (not repeating vertices) without **increasing cost**: if there is a cycle, dropping a cycle with total weight `≥0` is no worse. A simple path has at most **`n−1` edges**.

The reference function uses a previous-round array and a simultaneously updated copy:

`d_next[v] = min(d_previous[v], d_previous[u]+w(u,v))`

for arcs `u→v`. After round `k`, costs are exact for paths using **at most `k` edges**; `n-1` rounds suffice for the optimum. When weight-0 cycles yield equal-cost paths, a simple path that is no worse still exists, so the argument holds.

This is a **testing oracle** with complexity potentially `O(V(V+E))`, slower than 0–1 BFS. Agreement on 200 graphs is a strong signal for the implementation; **proof of correctness** still rests on the deque and relaxation invariants.

## 10. Multi-Source 0–1 BFS

If distances from the **nearest source** in a set `S` are needed, do not run BFS separately for each source and combine results. Initialize **all sources to distance 0** and push them into the deque before relaxing:

~~~text
distance[v] <- INF for every vertex
deque <- empty

FOR s IN sources:
    IF distance[s] == INF:
        distance[s] <- 0
        PUSH_FRONT(deque,(s,0))
    END IF

WHILE deque not empty:
    apply usual zero-one BFS relaxation
~~~

Because all sources start at level 0, the result is:

`distance[v]=min_{s∈S} dist(s,v)`

The order in which sources are pushed into the deque does not alter minimum distance values; it can alter which path is chosen on ties.

**Duplicate sources:** push only once. **Empty source set:** no vertex is discovered, all distances are `-1`. **Out-of-range source:** input error.

With `k` sources, initialization takes `O(k)` and traversal remains `O(V+E)`. Multi-source saves work when needing distances to the nearest source on the same graph.

**Difference between “a path from any source” and “visiting all sources”:** multi-source solves the **min over sources** query, not finding a route that passes through every source.

## 11. Applications on Grids, Mazes, and State Transitions

Many grid problems feature two types of moves:

- Stepping to an adjacent cell costs **1** unit.
- Moving along a special route is **free (0)**, such as riding a conveyor belt, a 0-cost teleport, or turning/reversing direction for free.

Each **cell or state** is a vertex, and each valid action creates an edge of weight 0 or 1. Run 0–1 BFS from the start state to find the minimum total cost.

For example, on a grid with `R` rows and `C` columns moving in four directions:

~~~text
dr = [-1, 1, 0, 0]
dc = [0, 0, -1, 1]

For each state (r,c):
    For k from 0 to 3:
        nr = r + dr[k]
        nc = c + dc[k]
        If (nr,nc) inside grid and not blocked:
            weight = 0 or 1 according to move rule
            relax((r,c) -> (nr,nc), weight)
~~~

If facing direction, keys, or remaining free-skill uses matter, **the state may need to be `(r,c,direction,mask,...)`**, not just cell coordinates. Two visits to the same cell with different keys can have different future continuations; merging them into one vertex causes wrong answers.

### Special Transition Example

In a game, walking through a normal door costs 1, whereas sliding through a “slide” costs 0. A route using multiple slides may require more steps yet achieve a lower total cost than the shortest-step path. That is a true 0–1 BFS problem, not regular BFS.

If actions can cost **0, 1, 2**, or more, do not use 0–1 BFS directly: Dijkstra or another suitable technique is needed. If “free” actually consumes a limited voucher count, include remaining vouchers in the state or model resource consumption accurately.

## 12. Comparing 0–1 BFS, Regular BFS, Dijkstra, and Variants

| Feature | Regular BFS | 0–1 BFS | Dijkstra with Heap |
| --- | --- | --- | --- |
| Edge weights to optimize total cost | All `=1` | Only `{0,1}` | General nonnegative |
| Vertex extraction structure | FIFO queue | Double-ended deque | Priority queue |
| Insertion rule | Back of queue | 0→front, 1→back | By tentative distance |
| Can relaxation improve an already discovered vertex? | Unnecessary if all edges 1 | **Yes** | Yes if a better path is found |
| Typical cost with adjacency lists | `O(V+E)` | `O(V+E)` | `O((V+E)log V)` |
| Path reconstruction | `parent` | `parent` | `parent` |
| Common misuse | Applying to 0-edges | Applying to weights other than 0/1 | Using with negative weights |

**Dijkstra** is the right choice for arbitrary **nonnegative** weights, such as 0, 1, 5, 100. It also solves the 0/1 case, though usually paying needless heap overhead.

**Bellman–Ford** handles negative edge weights if no negative cycle leaves distances unbounded below; at higher cost. 0–1 BFS is not for negative weights.

**Dial's algorithm / bucket shortest paths** generalizes part of the level-processing idea to small nonnegative integer weights. Yet with only two levels 0/1, a deque is very simple.

### Counterexample When Weight 2 Exists

~~~text
s -> t       weight 2
s -> a -> t  weights 1 and 0
~~~

The path via `a` totals 1, better than the direct edge totaling 2. Treating weight 2 like 1 and pushing it to the back of the deque under the 0/1 rule means the algorithm **no longer guarantees valid deque ordering**. Never “coerce” 2 into 1 just to reuse 0–1 BFS.

## 13. Common Mistakes

1. **Using regular BFS** and marking vertices on enqueue when weight-0 edges exist.
2. **Using a LIFO stack** instead of a deque, breaking cost-level order.
3. **Pushing both 0-edges and 1-edges to the back of the deque**, losing priority for 0-edges.
4. **Pushing both to the front of the deque**, scrambling different levels.
5. **Pushing a vertex into the deque despite no improvement**, causing needless work.
6. **Using `candidate<=distance[v]`** and re-pushing on ties, easily looping infinitely in 0-cycles.
7. **Locking a vertex upon first discovery**, preventing updates from 1 down to 0.
8. **Not skipping stale entries** in snapshot implementations, scanning redundant edges or breaking bound proofs.
9. **Confusing fewest edges with minimum total weight**; a path with more edges can have better cost.
10. **Confusing 0–1 BFS with bidirectional BFS**; “0–1” refers to **weights**, not number of sources.
11. **Forgetting to set source distance `= 0`**, preventing proper relaxation from starting.
12. **Using `-1` as a real distance and adding weights to it**, failing to separate the unreachable sentinel.
13. **Confusing unreachable vertices (`-1`) with cost-0 vertices**, especially when many 0-edges exist.
14. **Assuming any 0-edge makes the entire graph cost 0**, even when some regions require 1-edges to reach.
15. **Applying the algorithm to negative weights or `≥2`** without changing structure/correctness.
16. **Building an undirected graph by adding only one direction**, causing results not to match the specification.
17. **Adding reverse edges in a directed graph**, creating nonexistent paths.
18. **Not validating vertex IDs/weights in input**, causing invalid accesses or solving the wrong problem.
19. **Stopping as soon as the target is first seen**, even when a free path could still improve it.
20. **Forgetting to reverse the `parent` chain** when reconstructing a path from target to source.
21. **Returning `[]` for source→source**, confusing it with unreachable vertices.
22. **Assuming fewest edges among equal-cost paths**, despite having no tie-breaker.
23. **Counting shortest paths via a single `parent`**, missing equal-cost alternatives.
24. **Counting walks on 0-cycles without defining semantics**, where infinitely many equal-cost walks can exist.
25. **Reading an adjacency matrix while claiming `O(V+E)`**, ignoring matrix scan cost.
26. **Running BFS separately per source when only the nearest source is needed**, missing multi-source deque initialization.
27. **Assuming `PriorityQueue` is mandatory** in all nonnegative shortest-path problems; 0–1 BFS can be faster for its weight set.
28. **Not testing parallel edges/self-loops/0-edges**, letting bugs surface on real data.
29. **Confusing algorithm complexity with deque push count** and concluding duplicate vertex pushes are wrong.
30. **Skipping checks that returned paths use real edges and match total weight**, as comparing only `distance` arrays is insufficient.

## 14. Boundary Cases and Testing

| Input | Expectation |
| --- | --- |
| Single vertex, no edges | Distance from source to itself is 0, `pathTo=[source]`. |
| Unreachable vertex | Distance `-1` and path `[]`. |
| All edges weight 1 | Matches regular BFS edge-count distances. |
| All edges weight 0 in reachable region | Every vertex in that region costs 0. |
| Direct edge 1 vs two edges 0+0 | Picks 0+0 path despite more edges. |
| Two parallel edges weights 1 and 0 | Cost-0 path is better. |
| Weight-0 self-loop | Does not drop below 0, no infinite loop. |
| Weight-0 cycle | Does not update on ties, algorithm terminates. |
| One-way directed graph | Does not traverse backward along arcs. |
| Undirected graph | Must add each edge in both directions. |
| Duplicate sources in multi-source | Initializes each vertex only once. |
| Empty source list | All distances `-1`. |
| Graph `n=0`, empty sources | Returns empty array per multi-source API. |
| Graph `n=0`, source 0 | Input error because vertex 0 does not exist. |
| Weight 2 or -1 | Rejected at graph construction. |
| Multiple equal-cost paths | Exact distances; `parent` records only one path. |

**Independent cross-check:** for small `n`, use an `n-1`-round relaxation algorithm like Bellman–Ford to compute optimal cost distances, comparing against 0–1 BFS at every vertex. Check **`parent` paths**, total weights, source/target, reachability, and multi-source. The Java program performs these checks across 200 reproducible random graphs.

## 15. Exercises with Solutions

**Exercise 1.** Arcs `0→1` weight 1, `0→2` weight 0, `2→1` weight 0. Minimum total cost from 0 to 1? **Solution:** 0 via `0→2→1`, despite using two edges.

**Exercise 2.** A path has 5 edges all of weight 0. Cost? **Solution:** 0; edge count remains 5.

**Exercise 3.** When relaxing a weight-0 edge succeeds, push the new vertex to the front or back of the deque? **Solution:** Front of the deque because the proposed distance does not increase.

**Exercise 4.** When relaxing a weight-1 edge succeeds? **Solution:** Back of the deque because distance increases by one level.

**Exercise 5.** Vertex 1 is first discovered with cost 1, then a cost-0 path is found. Should it update? **Solution:** Must update to 0; locking `visited` on first encounter would be wrong.

**Exercise 6.** If a relaxation yields a cost equal to the current distance, should we enqueue? **Solution:** No in an algorithm finding only one shortest path; use strict `<` to avoid looping on 0-cycles.

**Exercise 7.** Why must a stale entry with snapshot 1 for a vertex already lowered to 0 be skipped? **Solution:** It no longer reflects current distance; reprocessing is redundant and obscures the level-order invariant.

**Exercise 8.** For the sample graph, what is the distance array from 0? **Solution:** `[0,0,0,1,1,1,1,-1]`.

**Exercise 9.** For the sample graph, what is the cost of the `parent` path from 0 to 6? **Solution:** `0→2→1→6` has weights `0+0+1=1`.

**Exercise 10.** What is the distance of isolated vertex 7? **Solution:** `-1` by the unreachable convention.

**Exercise 11.** In the sample graph, what does regular BFS compute for fewest edges from 0 to 1? **Solution:** 1 via the direct edge, differing from optimal cost 0 in 0–1 BFS.

**Exercise 12.** Does a self-loop `u→u` of weight 0 make the algorithm run forever? **Solution:** No; the proposed cost equals the current cost, failing the strict improvement condition.

**Exercise 13.** When all edges have weight 1, does 0–1 BFS return the same distances as regular BFS? **Solution:** Yes, because total weight equals edge count.

**Exercise 14.** If weights are only 0 and 2, can 0–1 BFS code be applied verbatim? **Solution:** Not per specification. Use a proper model/algorithm like Dijkstra; never force 2 to become 1.

**Exercise 15.** Why does `pathTo(source)` contain one vertex instead of being empty? **Solution:** The zero-edge path from the source to itself still includes the source vertex and costs 0.

**Exercise 16.** Can we stop immediately when enqueuing target `t` for the first time? **Solution:** No; `t` may still be improved via weight-0 paths. Stopping is safe when popping a valid minimum-distance entry for `t`.

**Exercise 17.** With two sources `s1,s2`, how are their distances initialized? **Solution:** Both set to 0, then run one pass of 0–1 BFS; the result is the minimum distance from either source along **source-to-target edge direction**.

**Exercise 18.** An undirected graph has edge `(0,1,w=0)`. Distance from 1 to 0? **Solution:** 0 because the edge can be traversed in both directions without needing a separate reverse edge in input.

**Exercise 19.** A directed graph has only `0→1` weight 0. Distance from 1 to 0? **Solution:** `-1` if no other arcs lead back to 0.

**Exercise 20.** Why can 0–1 BFS run in `O(V+E)` while heap Dijkstra takes `O((V+E)logV)`? **Solution:** With 0/1 weights, pending candidate levels differ by at most 1, so a deque suffices to keep nondecreasing order without a heap.

**Exercise 21.** If a problem requires the fewest-edge path among equal-cost optimal paths, does saving `parent` solely on cost improvements suffice? **Solution:** Not automatically; secondary criteria are needed, such as optimizing pairs `(cost, edgeCount)` with an appropriate algorithm/model.

**Exercise 22.** Why be careful when counting all minimum-cost walks on a graph with 0-cycles? **Solution:** A 0-cycle can be repeated infinitely many times without increasing cost, creating infinitely many walks; specify counting simple paths or discounting equivalent loops.

**Exercise 23.** On a grid, is a free slide connecting two cells a cost-0 edge? **Solution:** Yes if that matches the problem model: each slide action costs 0 in total, while normal steps cost 1.

**Exercise 24.** With `V` vertices, `E` arcs, and adjacency lists, what is the time of 0–1 BFS? **Solution:** `O(V+E)` with valid weights, proper relaxation, and a deque; building adjacency lists also takes `O(V+E)`.

## 16. Checklist When Solving 0–1 BFS Problems

1. **Are all weights genuinely in `{0,1}`?** If not, choose another method.
2. **Is the goal minimum total weight or fewest edges?** The two goals can differ.
3. **Is the graph directed or undirected?** Build edges with the right direction and weights.
4. **Are initial distances clear?** Source 0, unreached vertices `-1` or `INF`.
5. **Are you truly using a deque?** 0-edges push to front, 1-edges push to back.
6. **Are you checking strict improvement?** Relax only when `candidate<old` or previously unreached.
7. **Can previously discovered vertices be improved?** Never lock `visited` on enqueue.
8. **If the deque stores snapshots, are stale entries skipped on pop?**
9. **Do you store `parent` if paths are needed and verify total weight of returned paths?**
10. **Are zero-weight cycles handled without enqueuing on ties?**
11. **Do you distinguish source→source, unreachable vertices, and multi-edge cost-0 paths?**
12. **If only one target is needed, do you stop on popping a valid entry rather than on first enqueue?**
13. **If multi-source, do you initialize all sources at cost 0 in a single run?**
14. **Have you tested 0/1 weights, parallel edges, self-loops, disconnected graphs, one-way orientation, and duplicate sources?**
15. **If counting solutions or finding fewest-edge tied paths is required, have you modeled the secondary requirement?**
16. **Have you cross-checked against Bellman–Ford/Dijkstra on small data and verified `O(V+E)`?**

**Takeaway:** 0–1 BFS is a specialized, efficient shortest-path algorithm when all edges have weight **0 or 1**. The key is not “first seeing a vertex” but **distance relaxation**, **pushing front on cost 0, pushing back on cost 1**, and **skipping stale deque states**. The algorithm returns minimum total weight, not fewest edges by default.
