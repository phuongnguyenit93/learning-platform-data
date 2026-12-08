# Parallel Graph Traversal and Visited-State Coordination

**Parallel graph traversal** allows multiple threads to process vertices and edges concurrently—for example, to find vertices reachable from a source or compute shortest paths in an **unweighted graph**. However, you cannot simply turn a BFS loop into multiple threads and expect right answers: workers can simultaneously discover **the same vertex**, race on `visited`, duplicate work, or overwrite `parent` and `distance`.

The focus of this lesson is **visited-state coordination**. We build a **level-synchronous parallel BFS** in Java 17:

1. Maintain a `frontier`—the vertices at **equal distance** from the source.
2. Partition frontier vertices across multiple workers.
3. Use **compare-and-set (CAS)** on an atomic distance array so that **exactly one worker claims discovery of each vertex**.
4. Append newly claimed vertices to **worker-local lists**, avoiding concurrent writes to a shared `ArrayList`.
5. Wait until **all workers for the current level finish** before advancing to the next level.
6. Verify outputs against an **independent sequential BFS** and validate parent–child edge invariants.

The algorithm preserves the exact **shortest distances** of sequential BFS, though **a vertex's parent can vary across runs** when multiple shortest paths exist. That is a valid schedule-dependent difference, not a bug.

Beyond BFS, the lesson examines parallelizing **DFS/reachability**, work-queue termination conditions, graph immutability, atomic contention, load imbalance, work/span, and edge cases like cycles, self-loops, parallel edges, and isolated vertices. Never equate "running multiple threads" with "guaranteed faster," and never accept a parallel program as correct without analyzing **consistency and synchronization**.

## 1. Graph Model and Scope

Consider graph:

\[
G=(V,E),\qquad |V|=n,\quad |E|=m.
\]

Vertices are numbered:

\[
0,1,\ldots,n-1.
\]

In Java code, the graph is `int[][] graph`; `graph[u]` lists vertices v with a **directed edge** \((u,v)\).

Example:

~~~text
graph[0] = [1, 2, 1]
graph[1] = [3, 4]
graph[2] = [4, 5]
...
~~~

This allows **duplicate edges** (`0→1` listed twice) and **self-loops** (`u→u`). All vertex IDs must lie in \([0,n-1]\); adjacency rows must be non-null. The code treats `graph` as **directed**: edge `u→v` does not imply `v→u`.

For an **undirected** graph, store both directions for every edge or use an appropriate representation. If edges are **weighted**, edge-count BFS **does not guarantee minimum total weight paths**; instead use Dijkstra, 0–1 BFS, or a parallel algorithm matching the weight model.

This lesson implements BFS from a **single source s**, with:

\[
0\le s<n,\quad n\ge1.
\]

Vertices unreachable from s have distance \(-1\) and parent \(-1\).

## 2. Sequential Graph Traversal: The Baseline We Cannot Skip

Sequential BFS (*breadth-first search*) uses a queue:

~~~text
distance[all] = -1
distance[source] = 0
queue.offer(source)

while queue not empty:
    u = queue.poll()
    for v in adjacency[u]:
        if distance[v] == -1:
            distance[v] = distance[u] + 1
            parent[v] = u
            queue.offer(v)
~~~

For a graph with n vertices and m edges, adjacency-list BFS runs in:

\[
\boxed{O(n+m)}
\]

time and O(n) auxiliary space, excluding graph storage.

**Distance** `distance[v]` is the minimum edge count along a path from s to v; \(-1\) means unreachable. When discovering v for the first time from u, `distance[v]=distance[u]+1`.

### Why Is BFS Correct?

BFS processes vertices in **increasing distance layers**:

- Layer 0: source s.
- Layer 1: all vertices with a one-edge shortest path from s.
- Layer 2: all vertices with a two-edge shortest path.
- And so on.

A vertex first discovered from layer d must belong to layer d+1; if a shorter path existed, it would already have been discovered in an earlier layer.

This **layered** structure is what enables a correct parallel BFS design. A parallel traversal that **ignores layer boundaries** cannot claim to be shortest-path BFS.

## 3. Why Parallel Traversal Is Harder Than Sequential Traversal

On multicore CPUs, we want workers to process frontier vertices concurrently. However, two or more distinct vertices can have edges pointing to **the same vertex v**.

Example:

~~~text
    0
   / \
  1   2
   \ /
    3
~~~

Workers processing 1 and 2 concurrently both inspect an edge to 3. If they use a plain check:

~~~java
if (!visited[3]) {
    visited[3] = true;
    nextFrontier.add(3);
}
~~~

the following interleaving can occur:

~~~text
Worker A reads visited[3] = false
Worker B reads visited[3] = false
Worker A writes visited[3] = true and enqueues 3
Worker B writes visited[3] = true and enqueues 3
~~~

Vertex 3 is enqueued **twice**. If both also write `parent[3]`, parent info can be overwritten; without synchronization, the program also contains a **data race** under the Java Memory Model.

This is a **non-atomic check-then-act** bug. Using `volatile` for freshness **does not turn a read-then-write pair into an atomic transaction**.

### Three Concurrent Problems to Solve Together

1. **Discovery ownership:** exactly one worker claims v for the first time.
2. **Data-structure safety:** workers appending discoveries must not corrupt a shared list or queue.
3. **Inter-layer ordering:** never process layer d+1 before all of layer d completes when shortest-path BFS distances are needed.

A `ConcurrentLinkedQueue` alone only synchronizes queue operations; it **does not solve** discovery ownership or layer ordering.

## 4. How Should Visited State Be Represented?

Several options exist:

| Representation | Synchronization | Pros | Caveats |
|---|---|---|---|
| `boolean[] visited` | None | Compact, fast sequentially | Unsafe under concurrent unsynchronized reads/writes |
| `AtomicIntegerArray visited` | Per-slot CAS | Claims v uniquely | Must clearly define unseen/seen states |
| `AtomicIntegerArray distance` | CAS \(-1\to d+1\) | Claims and sets distance at once | Must enforce layer barriers |
| `ConcurrentHashMap.newKeySet()` | Thread-safe add | Good for sparse IDs | Hashing/boxing/memory cost can be high |
| `synchronized` around `visited` | Global lock | Easy to reason about initially | Global lock causes contention |
| Atomic bitset / segmented bitmap | Word-level CAS | Compact for huge graphs | Must manage contention and bit masks carefully |

This lesson uses an `AtomicIntegerArray distance` with the convention:

\[
\boxed{distance[v]=-1\iff v\text{ is undiscovered}.}
\]

For the source:

\[
distance[s]=0.
\]

While processing layer d, each worker attempts:

~~~java
if (distance.compareAndSet(v, -1, d + 1)) {
    // Only the winning worker adds v to the next frontier.
}
~~~

**CAS** is an **atomic** compare-and-update: if `distance[v]` still equals `-1`, set it to `d+1` and return `true`; otherwise leave it untouched and return `false`.

Because at most one CAS can transition a slot from \(-1\) to a non-negative value, **each vertex is claimed by at most one worker**.

## 5. Successful CAS vs. Failed CAS

Consider the edges to vertex 3 from the earlier example. Workers A and B race to claim it:

~~~text
distance[3] = -1

Worker A: CAS(3, -1, 2) -> true
Worker B: CAS(3, -1, 2) -> false
~~~

Or B wins and A loses. Regardless of order:

\[
\boxed{distance[3]=2}
\]

and **only one worker** appends vertex 3 to the next frontier.

### What Not to Do

Do not write:

~~~java
if (distance.get(v) == -1) {
    distance.set(v, depth + 1);
    localNext.add(v);
}
~~~

`get` and `set` are **two separate operations**; another worker can write between them. Individual atomic operations do not make **the combined check-and-update** atomic.

### Claim First, Write Parent After

After winning CAS, the worker owns the right to write:

~~~java
parent.set(v, u);
localNext.add(v);
~~~

Only the CAS-winning worker writes `parent[v]`, so no two workers race to write the parent of a newly discovered vertex.

In the program, `parent` is also an `AtomicIntegerArray` to simplify state publication. **All workers in the level must finish** before subsequent-level workers or callers read `parent`. Through synchronization barriers (`Future.get`), a claimed `distance[v]` is never observed alongside an unpublished `parent[v]` in this algorithm.

## 6. Partitioning Work via the Frontier

The **frontier** at layer d is the set of vertices queued for expansion that already satisfy:

\[
distance[u]=d.
\]

In the Java implementation, the frontier is stored in a `List<Integer>` constructed solely by the coordinator thread and **unmodified while workers run**.

With P workers and a frontier of F vertices, the task count for the layer is:

\[
\boxed{T=\min(P,F).}
\]

Worker with lane index \(t\in[0,T-1]\) processes frontier positions:

\[
t,\ t+T,\ t+2T,\ldots
\]

Example:

~~~text
frontier = [10, 11, 12, 13, 14, 15, 16]
T = 3

worker 0: [10, 13, 16]
worker 1: [11, 14]
worker 2: [12, 15]
~~~

This round-robin distribution is simple and lock-free for fetching frontier items. However, it **does not balance edge counts**: one vertex with a million neighbors can leave one worker far busier than all others.

### Per-Task Local Next-Frontier Lists

Each worker creates:

~~~java
List<Integer> localNext = new ArrayList<>();
~~~

Only that task writes to `localNext`. Whenever CAS claims a vertex v, the task appends v to its own list.

This eliminates contention on shared collection structures. **No** multiple workers ever call `add` on an unprotected `ArrayList`.

Once all tasks finish, the coordinator merges the local lists into the next frontier.

## 7. An Inter-Level Synchronization Barrier Is Essential

An **unbreakable rule**:

> Do not begin expanding layer d+1 vertices until **every edge out of the entire layer-d frontier** has been inspected.

In Java:

~~~java
List<Future<List<Integer>>> futures =
    pool.invokeAll(tasks);

for (Future<List<Integer>> future : futures) {
    nextFrontier.addAll(future.get());
}
~~~

`invokeAll` waits for all tasks in the collection to finish; `Future.get()` retrieves each result or throws `ExecutionException` if a task failed. Under Java's `Future` memory semantics, actions inside a completed task **happen-before** reading the result after `get()`.

Only after merging do we update:

~~~text
frontier = nextFrontier
depth++
~~~

### Dropping the Barrier Can Yield Wrong BFS Distances

Consider two paths from 0 to 4:

~~~text
Short path: 0 -> 2 -> 4             (2 edges)
Long path:  0 -> 1 -> 3 -> 4        (3 edges)
~~~

If a worker races down the longer path in an unrestricted work queue and claims 4 first, `distance[4]` gets set to 3. When a worker on the short path reaches 4, CAS \(-1\to2\) fails because 4 is already visited. The output **is no longer the shortest distance**.

CAS **alone** prevents **duplicate discovery**, not **suboptimal distances** under arbitrary schedules.

Enforcing inter-layer barriers ensures every path of d edges is explored **before** any path of d+1 edges, guaranteeing the first claim always records the optimal distance.

## 8. Invariants of Level-Synchronous Parallel BFS

Let \(\mathcal{F}_d\) be the frontier at the start of layer d's loop.

We maintain:

1. **Pre-layer distance accuracy:** every claimed vertex has shortest distance ≤d; every vertex in \(\mathcal{F}_d\) has `distance=d`.
2. **Uniqueness:** no vertex enters the next frontier more than once, since CAS succeeds at most once per vertex.
3. **Complete edge coverage:** every u in the frontier is processed by one task, and every outgoing edge from u is inspected once at the current layer.
4. **Barrier:** all edges of \(\mathcal{F}_d\) finish before \(\mathcal{F}_{d+1}\) begins.

### Base Case

Initially only source s is claimed:

\[
\mathcal{F}_0=\{s\},\quad distance[s]=0.
\]

Distance 0 is optimal and all other vertices start at `-1`.

### Inductive Step

Assume the invariants hold at the start of layer d. For each edge \((u,v)\) from u in layer d, if v is unclaimed and CAS succeeds, we set:

\[
distance[v]=d+1.
\]

There exists a path of length d+1 from s through u to v, so v's shortest distance is **at most d+1**.

If v had a path shorter than d+1, it would already have been discovered at an earlier layer (by induction and the barrier), contradicting the CAS from `-1` succeeding. Thus v's shortest distance is **exactly d+1**.

CAS prevents two tasks from claiming v simultaneously. Every frontier edge is traversed, so every unclaimed vertex at shortest distance d+1 is discovered.

Once all tasks complete, the merged list holds precisely the vertices discovered at layer d+1, preserving all invariants.

### Conclusion

When the frontier becomes empty, no further vertices are reachable from s. Every reachable vertex holds its exact shortest distance and every unreachable vertex remains `-1`.

\[
\boxed{\text{Parallel BFS distance}=
\text{Sequential BFS distance}.}
\]

The proof does not rely on a **fixed worker order**, but does require the graph to **remain unmodified**, CAS to work atomically, the frontier to be completely processed, and layer barriers to hold.

## 9. The Parent Tree Need Not Be Deterministic

In BFS, `parent[v]` is a vertex u satisfying:

\[
(u,v)\in E,\qquad distance[u]+1=distance[v].
\]

If multiple shortest paths reach v, multiple vertices u satisfy this condition. Whichever worker wins CAS sets `parent[v]`.

Example:

~~~text
0 -> 1 -> 3
 \-> 2 -> 3
~~~

Both `0→1→3` and `0→2→3` have length 2. Hence:

~~~text
parent[3] = 1
~~~

and:

~~~text
parent[3] = 2
~~~

are both **valid**. A unit test asserting `parent[3] == 1` will fail spuriously due to nondeterminism.

### What Should Be Verified?

Instead of comparing the entire `parent` array against sequential BFS, verify:

- `distance` **matches** sequential BFS exactly.
- `parent[source]=source`.
- Every unreachable vertex has `parent=-1`.
- For every visited vertex other than source, `parent[v]` is a **valid vertex**.
- Edge \((parent[v],v)\) exists in the graph.
- `distance[parent[v]]+1=distance[v]`.

These conditions guarantee that walking `parent` pointers backward traces a shortest path to the source with no parent cycles, since distance decreases by 1 at each step.

### Need Deterministic Parents?

You can enforce a rule such as choosing the smallest parent ID or fixed edge order, but that requires an explicit **safe tie-breaking** mechanism. For instance, after distances are known, scan edges to pick the smallest-ID neighbor in layer d−1, or use an appropriate atomic `min` reduction. That adds extra work and changes algorithm behavior; it is **not the default** of claim-first CAS.

## 10. Example with Duplicate Edges, Multiple Parents, and Unreachable Vertices

Use a ten-vertex directed graph:

~~~text
0 -> [1, 2, 1]       (repeated 0->1 edge)
1 -> [3, 4]
2 -> [4, 5]
3 -> [6]
4 -> [6, 7]
5 -> [7]
6 -> [8]
7 -> [8]
8 -> []
9 -> []              (vertex 9 unreachable from 0)
~~~

From source s=0, the layers are:

| Layer | Vertices |
|---:|---|
| 0 | {0} |
| 1 | {1,2} |
| 2 | {3,4,5} |
| 3 | {6,7} |
| 4 | {8} |
| Unreachable | {9} |

Distances:

~~~text
[0, 1, 1, 2, 2, 2, 3, 3, 4, -1]
~~~

Vertex 4 may be claimed first by the worker handling 1 or 2. Vertex 6 may get parent 3 or 4; vertex 7 may get 4 or 5; vertex 8 may get 6 or 7. Even so, every valid parent path to 8 has **4 edges**.

Edge `0→1` appears twice yet never inserts 1 into the frontier twice. After the first CAS succeeds, subsequent CAS calls see `distance[1] != -1`.

The Java code prints **the distance array and path length**, avoiding printing a specific `parent` list so it never promises a thread schedule that `ExecutorService` does not guarantee.

## 11. Controlled Implementation Steps

**Step 1 — Validate input.** Graph must have ≥1 vertex; `source` in `[0,n−1]`; every adjacency row non-null with valid neighbor IDs; positive worker count. The graph must not be mutated during BFS.

**Step 2 — Initialize atomic state.**

~~~text
distance[*] = -1
parent[*] = -1
distance[source] = 0
parent[source] = source
frontier = [source]
depth = 0
~~~

**Step 3 — Create thread pool.** Use `Executors.newFixedThreadPool` capped at requested workers (the demo caps at `n`).

**Step 4 — Create frontier tasks.** If the frontier has F vertices, create \(T=\min(P,F)\) callables; distribute frontier indices round-robin so no two tasks touch the same frontier slot.

**Step 5 — Process edges in parallel.** In each task, for every edge `u→v`:

~~~text
if CAS(distance[v], -1, depth+1) succeeds:
    parent[v] = u
    localNext.add(v)
~~~

**Step 6 — Barrier and merge.** Wait for all `Future`s; propagate exceptions via `Future.get()` rather than swallowing failures; merge local lists on the coordinator thread.

**Step 7 — Advance depth.** Replace `frontier` with `next`, increment `depth`, and repeat until `frontier` is empty.

**Step 8 — Publish results.** Snapshot `distance` and `parent` after the final barrier into plain `int[]` arrays to return, rather than exposing structures tied to workers.

**Step 9 — Shut down pool.** `finally` calls `shutdownNow()` to interrupt/stop remaining work if an error occurs. On normal completion, all tasks have already finished. On interruption/error, the method **never** returns an incomplete BFS result as valid.

## 12. Java 17+: Complete Parallel BFS Program

Save the program as **ParallelGraphTraversalDemo.java**. It uses only the Java Standard Library with no external concurrency frameworks.

The program includes:

- `sequentialBfs`: sequential oracle for exact shortest distances.
- `parallelBfs`: parallel BFS using `AtomicIntegerArray.compareAndSet`, level-synchronous frontiers, task-local lists, and `ExecutorService.invokeAll`.
- `BfsResult`: `distance` and `parent` arrays.
- `pathTo`: backtracks along `parent` pointers to build **one** shortest path.
- `checkResult`: compares `distance` against the oracle, verifies every `parent` corresponds to a graph edge, and checks depth drops by 1 per step.
- Exhaustive check over **all 512 directed graphs on three vertices** (including self-loops) from source 0.
- Randomized check over **180 seeded multigraphs (seed 527)** with 1, 2, and 4 workers, allowing parallel edges, cycles, and unreachable vertices.
- Deterministic stdout: independent of which worker wins CAS on multi-parent vertices.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Random;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicIntegerArray;

public class ParallelGraphTraversalDemo {

    record BfsResult(int[] distance, int[] parent) {}

    static void validateGraph(int[][] graph, int source, int workers) {
        if (graph == null || graph.length == 0) {
            throw new IllegalArgumentException(
                "graph must contain at least one vertex"
            );
        }
        if (workers < 1) {
            throw new IllegalArgumentException(
                "workers must be >= 1"
            );
        }
        int n = graph.length;
        if (source < 0 || source >= n) {
            throw new IllegalArgumentException(
                "source index out of range"
            );
        }
        for (int u = 0; u < n; u++) {
            if (graph[u] == null) {
                throw new IllegalArgumentException(
                    "null adjacency row at " + u
                );
            }
            for (int v : graph[u]) {
                if (v < 0 || v >= n) {
                    throw new IllegalArgumentException(
                        "neighbor index out of bounds"
                    );
                }
            }
        }
    }

    // Independent sequential reference for unweighted graphs.
    static int[] sequentialBfs(int[][] graph, int source) {
        validateGraph(graph, source, 1);
        int n = graph.length;
        int[] distance = new int[n];
        Arrays.fill(distance, -1);

        int[] queue = new int[n];
        int head = 0;
        int tail = 0;

        distance[source] = 0;
        queue[tail++] = source;

        while (head < tail) {
            int u = queue[head++];
            for (int v : graph[u]) {
                if (distance[v] == -1) {
                    distance[v] = distance[u] + 1;
                    queue[tail++] = v;
                }
            }
        }
        return distance;
    }

    // Level-synchronous BFS. Atomic CAS claims each vertex once.
    static BfsResult parallelBfs(
        int[][] graph, int source, int workers
    ) throws InterruptedException, ExecutionException {

        validateGraph(graph, source, workers);
        int n = graph.length;

        AtomicIntegerArray distance = new AtomicIntegerArray(n);
        AtomicIntegerArray parent = new AtomicIntegerArray(n);
        for (int i = 0; i < n; i++) {
            distance.set(i, -1);
            parent.set(i, -1);
        }

        distance.set(source, 0);
        parent.set(source, source);

        int poolSize = Math.min(workers, n);
        ExecutorService pool =
            Executors.newFixedThreadPool(poolSize);

        try {
            List<Integer> frontier = new ArrayList<>();
            frontier.add(source);
            int depth = 0;

            while (!frontier.isEmpty()) {
                // This list is never modified while workers use it.
                final List<Integer> current = frontier;
                final int taskCount =
                    Math.min(poolSize, current.size());
                final int nextDepth = depth + 1;

                List<Callable<List<Integer>>> tasks =
                    new ArrayList<>(taskCount);

                for (int lane = 0; lane < taskCount; lane++) {
                    final int taskLane = lane;

                    tasks.add(() -> {
                        // Only this task writes to its localNext.
                        List<Integer> localNext = new ArrayList<>();

                        for (int i = taskLane;
                                i < current.size();
                                i += taskCount) {
                            int u = current.get(i);

                            for (int v : graph[u]) {
                                // Compare-and-set is ONE atomic
                                // check+write; no get-then-set race.
                                if (distance.compareAndSet(
                                        v, -1, nextDepth)) {
                                    parent.set(v, u);
                                    localNext.add(v);
                                }
                            }
                        }
                        return localNext;
                    });
                }

                // Barrier: all tasks of depth finish before next.
                List<Future<List<Integer>>> done =
                    pool.invokeAll(tasks);

                // Only coordinator writes the combined frontier.
                List<Integer> nextFrontier = new ArrayList<>();
                for (Future<List<Integer>> future : done) {
                    nextFrontier.addAll(future.get());
                }

                frontier = nextFrontier;
                depth++;
            }
        } finally {
            // In a successful run, all tasks are already finished.
            // In an interrupted/error run, no partial BFS is returned.
            pool.shutdownNow();
        }

        int[] finalDistance = new int[n];
        int[] finalParent = new int[n];
        for (int i = 0; i < n; i++) {
            finalDistance[i] = distance.get(i);
            finalParent[i] = parent.get(i);
        }

        return new BfsResult(finalDistance, finalParent);
    }

    // Reconstruct ONE valid shortest path; parent tie is not
    // deterministic if multiple shortest paths exist.
    static List<Integer> pathTo(BfsResult result, int target) {
        int[] distance = result.distance();
        int[] parent = result.parent();

        if (target < 0 || target >= distance.length) {
            throw new IllegalArgumentException(
                "target index out of range"
            );
        }
        if (distance[target] == -1) {
            return List.of();
        }

        List<Integer> reverse = new ArrayList<>();
        int v = target;

        for (int steps = 0; steps < parent.length; steps++) {
            reverse.add(v);
            if (parent[v] == v) {
                Collections.reverse(reverse);
                return reverse;
            }
            v = parent[v];
            if (v < 0 || v >= parent.length) {
                throw new AssertionError("invalid parent chain");
            }
        }
        throw new AssertionError("parent cycle detected");
    }

    // Check full distances AND validate each chosen parent edge.
    static void checkResult(
        int[][] graph, int source,
        BfsResult result, int[] expected
    ) {
        if (!Arrays.equals(result.distance(), expected)) {
            throw new AssertionError(
                "distance differs: expected="
                + Arrays.toString(expected)
                + ", actual="
                + Arrays.toString(result.distance())
            );
        }

        int[] distance = result.distance();
        int[] parent = result.parent();

        if (parent.length != graph.length
                || parent[source] != source
                || distance[source] != 0) {
            throw new AssertionError(
                "source/parent length invariant failed"
            );
        }

        for (int v = 0; v < graph.length; v++) {
            if (v == source) {
                continue;
            }
            if (distance[v] == -1) {
                if (parent[v] != -1) {
                    throw new AssertionError(
                        "unreachable vertex has parent"
                    );
                }
                continue;
            }

            int p = parent[v];
            if (p < 0 || p >= graph.length
                    || distance[p] != distance[v] - 1) {
                throw new AssertionError(
                    "parent not in preceding layer"
                );
            }

            boolean foundEdge = false;
            for (int neighbor : graph[p]) {
                if (neighbor == v) {
                    foundEdge = true;
                    break;
                }
            }
            if (!foundEdge) {
                throw new AssertionError(
                    "parent edge missing from graph"
                );
            }
            List<Integer> path = pathTo(result, v);
            if (path.size() - 1 != distance[v]
                    || path.get(0) != source
                    || path.get(path.size() - 1) != v) {
                throw new AssertionError(
                    "reconstructed shortest path invalid"
                );
            }
        }
    }

    // Every simple directed graph on 3 vertices:
    // 3*3 = 9 possible ordered edges, including self-loops.
    static void exhaustiveTinyGraphs()
            throws InterruptedException, ExecutionException {

        int checked = 0;
        for (int mask = 0; mask < (1 << 9); mask++) {
            int[][] graph = new int[3][];

            for (int u = 0; u < 3; u++) {
                int degree = 0;
                for (int v = 0; v < 3; v++) {
                    if ((mask & (1 << (u * 3 + v))) != 0) {
                        degree++;
                    }
                }

                graph[u] = new int[degree];
                int out = 0;
                for (int v = 0; v < 3; v++) {
                    if ((mask & (1 << (u * 3 + v))) != 0) {
                        graph[u][out++] = v;
                    }
                }
            }

            int[] oracle = sequentialBfs(graph, 0);
            BfsResult result = parallelBfs(graph, 0, 2);
            checkResult(graph, 0, result, oracle);
            checked++;
        }
        System.out.println(
            "Exhaustive tiny digraphs: PASS ("
            + checked + " graphs)"
        );
    }

    // Cycles, duplicates, self-loops, different sources and
    // disconnected vertices are allowed by this generator.
    static void randomGraphs()
            throws InterruptedException, ExecutionException {

        Random random = new Random(527L);
        int cases = 180;
        int[] workerCounts = {1, 2, 4};

        for (int test = 0; test < cases; test++) {
            int n = 1 + random.nextInt(35);
            int[][] graph = new int[n][];

            for (int u = 0; u < n; u++) {
                int degree = random.nextInt(n + 1);
                graph[u] = new int[degree];

                for (int i = 0; i < degree; i++) {
                    graph[u][i] = random.nextInt(n);
                }
            }

            int source = random.nextInt(n);
            int[] oracle = sequentialBfs(graph, source);

            for (int workers : workerCounts) {
                BfsResult result =
                    parallelBfs(graph, source, workers);
                checkResult(graph, source, result, oracle);
            }
        }
        System.out.println(
            "Random directed multigraphs: PASS ("
            + cases + " graphs x "
            + workerCounts.length + " worker counts)"
        );
    }

    public static void main(String[] args) throws Exception {
        int[][] graph = {
            {1, 2, 1}, // 0: duplicate edge to 1
            {3, 4},    // 1
            {4, 5},    // 2
            {6},       // 3
            {6, 7},    // 4
            {7},       // 5
            {8},       // 6
            {8},       // 7
            {},        // 8
            {}         // 9: unreachable from 0
        };

        int[] oracle = sequentialBfs(graph, 0);
        BfsResult parallel = parallelBfs(graph, 0, 4);
        checkResult(graph, 0, parallel, oracle);

        System.out.println(
            "Sequential distances: "
            + Arrays.toString(oracle)
        );
        System.out.println(
            "Parallel distances:   "
            + Arrays.toString(parallel.distance())
        );
        System.out.println(
            "Equal distances: "
            + Arrays.equals(oracle, parallel.distance())
        );
        System.out.println(
            "Path length to vertex 8: "
            + (pathTo(parallel, 8).size() - 1)
        );
        System.out.println(
            "Unreachable vertex 9: " + parallel.distance()[9]
        );

        int[][] selfLoop = {{0, 0}};
        BfsResult single = parallelBfs(selfLoop, 0, 2);
        System.out.println(
            "Self-loop graph: "
            + Arrays.toString(single.distance())
        );

        try {
            parallelBfs(graph, 0, 0);
        } catch (IllegalArgumentException e) {
            System.out.println(
                "Invalid worker count rejected: " + e.getMessage()
            );
        }

        try {
            parallelBfs(new int[0][], 0, 2);
        } catch (IllegalArgumentException e) {
            System.out.println(
                "Empty graph rejected: " + e.getMessage()
            );
        }

        exhaustiveTinyGraphs();
        randomGraphs();
    }
}
~~~

Compile and run on **JDK 17 or later**:

~~~bash
javac -encoding UTF-8 ParallelGraphTraversalDemo.java
java ParallelGraphTraversalDemo
~~~

**Exact expected stdout** (independent of CAS win order):

~~~text
Sequential distances: [0, 1, 1, 2, 2, 2, 3, 3, 4, -1]
Parallel distances:   [0, 1, 1, 2, 2, 2, 3, 3, 4, -1]
Equal distances: true
Path length to vertex 8: 4
Unreachable vertex 9: -1
Self-loop graph: [0]
Invalid worker count rejected: workers must be >= 1
Empty graph rejected: graph must contain at least one vertex
Exhaustive tiny digraphs: PASS (512 graphs)
Random directed multigraphs: PASS (180 graphs x 3 worker counts)
~~~

In `main`, parents of vertices like 4, 6, 7, 8 can change from run to run. However, `pathTo(parallel,8)` always traverses **four edges** and ends at vertex 8. That is why stdout prints only **path length**, not a specific parent.

## 13. What Cases Does Verification Cover?

### A. All Small Directed Graphs with n=3

With three vertices, there are:

\[
3\cdot3=9
\]

ordered vertex pairs \((u,v)\) that could form edges, including three self-loops. Each pair has two choices (present or absent), so the number of simple directed graphs is:

\[
\boxed{2^9=512.}
\]

The code iterates all 512 masks, builds adjacency lists, and runs BFS from source 0 using:

- Sequential queue-based BFS.
- Level-synchronous parallel BFS with two workers and CAS.

Each case compares the full `distance` array and validates parent chains. Duplicate edges do not appear in this **exhaustive** suite because each \((u,v)\) is either on or off; duplicate edges are tested in the main example and randomized suite.

### B. Random Directed Multigraphs

With seed `527L`, Java's `Random` generates 180 graphs:

- Vertex count in `[1,35]`.
- Each vertex has 0..n outgoing edges, allowing repeated endpoints.
- Random valid source vertex.
- Self-loops, cycles, and unreachable components permitted.
- Executed per graph with **1, 2, and 4** workers.

Total parallel BFS comparisons in this section:

\[
\boxed{180\cdot3=540.}
\]

Scheduler order is unfixed, so multiple runs may produce different parents. Yet **distances and parent invariants** must always hold.

### C. Simulated Claim-Order Interleaving Tests

Beyond live Java multithreaded execution under OS scheduling, when independently validating the algorithm design one can simulate **multiple worker interleavings** within a single level:

- Lowest-indexed worker processes edges first.
- Highest-indexed worker processes edges first.
- Workers interleave individual edge checks in varied orders.

CAS and barrier invariants ensure identical **distances**, while parents can vary. Simulated interleaving uncovers order dependencies, though it **does not replace** real multithreaded runs, Java Memory Model analysis, and race-detection tools.

### D. Correctness Conditions to Assert

A solid test suite must verify:

1. All distances match sequential BFS.
2. Every visited parent points to a vertex with an edge to v.
3. Parent's distance equals `distance[v]−1`.
4. Source has `distance=0` and `parent=source`.
5. Unreachable vertices have `distance=−1` and `parent=−1`.
6. Reconstructed paths contain exactly `distance[v]` edges.
7. Duplicate edges and self-loops never discover a vertex twice.
8. Worker exceptions are never silently dropped.

Never run one sample that happens to print right and declare the program concurrency-safe.

## 14. Time Analysis: Work and Span

Sequentially, BFS performs at most O(n+m) work.

For parallel BFS, consider at least two metrics:

**Work:** total operations across all workers and the coordinator.

**Span / critical path:** minimum execution time even with unlimited processors, imposed by inter-layer dependencies and inherently sequential steps.

### Total Work

Each reachable vertex enters at most one frontier because CAS succeeds at most once. Each outgoing edge from a reachable vertex is examined once at its layer. Graph validation scans n+m; result snapshotting scans n.

Hence traversal work is:

\[
O(n+m)
\]

**excluding task-coordination overhead**.

If P is maximum workers and L is the number of non-empty layers, each layer spawns up to P tasks, so task creation and barriers can add:

\[
O(PL).
\]

For this simple implementation:

\[
\boxed{W_{\text{total}}=O(n+m+PL)}
\]

in an O(1)-adjacency/CAS operation model, plus actual allocation and thread-management costs.

### Do Not Mechanically Divide by P

A naive expectation is:

\[
T_P\approx\frac{n+m}{P}+\text{overhead}.
\]

Yet **this is no timing guarantee** for the Java code:

- A layer with 1 vertex runs only \(\min(P,1)=1\) task.
- Skewed vertex degrees create **load imbalance**.
- CAS on hot vertices causes cache contention.
- Each barrier waits for the **slowest** worker in that layer.
- The coordinator merges local lists into the next frontier, adding O(n) sequential work overall.
- Thread pool, `Future`, `Integer` boxing, list allocations, and memory bandwidth all cost time.

Adding workers can therefore make traversal **slower** than sequential BFS on small graphs or narrow frontiers. Always benchmark in practice rather than deriving runtime purely from core count.

### Diameter and Layer Count

Let D be the maximum shortest distance from source to any reachable vertex. The number of non-empty layers is:

\[
L=D+1.
\]

A long path graph has frontiers of size 1, so L≈n and little per-layer vertex parallelism exists. A wide graph with large intermediate frontiers parallelizes much better if edges distribute evenly.

## 15. Optimizing Vertex-Based vs. Edge-Based Splitting

The Java code partitions **frontier vertices** by lane:

~~~text
worker 0: u0, uP, u2P, ...
worker 1: u1, u(P+1), ...
~~~

This works well when vertex degrees are relatively uniform.

However, if one hub vertex has a million edges while every other vertex has two edges, the task owning the hub becomes a bottleneck. Optimizations include:

- **Edge-based splitting:** chunk adjacency lists of high-degree vertices across multiple workers, all performing CAS on `distance[v]`.
- **Dynamic scheduling:** break the frontier into smaller tasks pulled by idle workers.
- **Work stealing:** workers steal remaining work from peers.
- **Compact CSR:** replace nested arrays/objects with contiguous `offsets` and `neighbors` arrays to improve cache locality.
- **Avoid boxing:** use primitive `int[]` buffers instead of `List<Integer>` to cut object allocation.
- **Direction-optimizing BFS:** when frontiers grow huge, consider bottom-up BFS using reverse adjacency to check whether any neighbor is already in the frontier, provided the graph format and analysis support it.

These techniques require separate code and proofs. The lesson implementation keeps the model **simple, correct, and verifiable**, without claiming to be the fastest possible parallel BFS.

## 16. Memory Footprint

The Java code stores:

- Adjacency graph `int[][]`: O(n+m) ints plus sub-array object headers.
- `AtomicIntegerArray distance`: O(n).
- `AtomicIntegerArray parent`: O(n).
- Two consecutive frontiers and local lists: at most O(n) vertex IDs live, since each vertex is claimed at most once.
- Task/`Future` lists: O(P) per layer.
- Thread stacks and runtime structures.

Ignoring detailed object and stack overheads:

\[
\boxed{\text{Total algorithm space}=O(n+m+P).}
\]

Excluding the input graph, auxiliary memory is O(n+P).

**Note:** `AtomicIntegerArray` does not allocate an entry per **edge**; it holds one slot per **vertex**. CAS contention, however, scales with how many edges target the same vertex.

### Do We Need a Separate `boolean` Visited Array?

Not in this design. The condition:

\[
distance[v]=-1
\]

already encodes "unvisited." Adding a separate `boolean[] visited` risks **two inconsistent state arrays** if workers update them in differing orders.

For richer lifecycles, define an explicit **state machine** (`UNSEEN`, `CLAIMED`, `PROCESSED`) with atomic transitions; never add extra flags without a strict synchronization contract.

## 17. Parallel DFS: Same Visited Issue, Different Semantics

Sequential DFS (*depth-first search*) explores deep along one branch before backtracking. If you only need **reachability** from s, workers can pull vertices from a concurrent worklist/stack and use CAS so each vertex is processed once.

However:

- Traversal order is **no longer deterministic sequential DFS order**.
- The parent tree differs and no longer satisfies sequential DFS entry/exit interval nesting.
- `discoveryTime`, `finishTime`, white–gray–black coloring, and algorithms relying on DFS order require dedicated parallel designs.
- Never claim "visited all reachable vertices" proves correctness for **Tarjan SCC, low-link, articulation points**, or DFS topological sort from the sequential algorithm.

### Sketch of Parallel Reachability

~~~text
atomic state[*] = UNSEEN
concurrent queue of work
CAS(state[source], UNSEEN, SEEN)
enqueue(source)

workers:
    obtain vertex u from queue
    for each neighbor v of u:
        if CAS(state[v], UNSEEN, SEEN):
            enqueue(v)
    announce that task u has completed
~~~

In this barrier-free design, CAS still ensures **each vertex is claimed once**, yet **pop order cannot be treated as BFS distance**. Workers may expand long paths before short ones.

### Termination Detection Is Harder Than "Queue Is Empty"

A concurrent queue can look empty **while a worker is still processing u** and about to enqueue neighbors. If all threads exit on seeing an empty queue, reachable vertices will be missed.

A correct worklist needs a **termination detection** protocol—for instance, an outstanding-work counter where new tasks are **registered before publishing into the queue**, and the active task decrements the counter only after registering its children. Polling for work and deciding to terminate must coordinate to avoid races between "no tasks visible" and "tasks about to be published."

This is a separate problem from visited CAS. Level-synchronous BFS avoids it using `invokeAll`/`Future.get`: a level finishes only when all its tasks finish, and BFS finishes only when the merged frontier is truly empty.

## 18. Visited State in Dynamic Graphs and Multi-Source Traversal

### Mutating Graphs

The code assumes the graph is **immutable throughout BFS**. If another thread inserts or deletes edges while workers iterate `graph[u]`, results may correspond to no valid snapshot, and replacing adjacency arrays can introduce data races.

For dynamic graphs, choose one of:

- Take an **immutable snapshot** before traversal.
- Use a concurrent graph structure with clear snapshot semantics.
- Use a dedicated dynamic/incremental graph algorithm with documented consistency.

Using atomic CAS on `visited` **does not make a concurrently mutated input graph safe**.

### Multi-Source BFS

Given a source set \(S\), initialize:

\[
distance[s]=0\quad\text{for all }s\in S
\]

with the initial frontier containing the deduplicated sources. Each vertex's distance is then the fewest edges from **any source**.

Deduplicate duplicate sources properly and set each source's parent to itself. CAS and level barriers continue to hold once all sources are initialized before workers start.

The Java demo illustrates **single-source** BFS and does not claim multi-source support.

### Multiple Connected Components

BFS from s visits only vertices reachable from s. To scan **every vertex in the graph** for connected components, coordinate unvisited roots and distinguish undirected from directed connectivity.

In directed graphs, **SCCs** (strongly connected components) are strictly harder than single-source reachability. You cannot find SCCs simply by running BFS from each source without proper algorithmic design and cost analysis.

## 19. Consequences for Ordering and Reproducibility

Parallelism makes **completion order** and **CAS race winners** nondeterministic.

What remains **invariant** on static graphs under the proved algorithm:

- Reachable vertex set.
- Exact shortest-distance array.
- Reachable layer count.
- Each vertex claimed at most once.

What **can vary**:

- Vertex ordering inside `nextFrontier`.
- Which worker claims and processes each vertex.
- Parent assigned to vertices with multiple shortest paths.
- Order in which edges are inspected.

If a system demands **byte-for-byte identical output across runs**, separate deterministic data (`distance`) from schedule-dependent data (`parent`). Sorting `nextFrontier` after a barrier stabilizes print order, yet **does not make `parent` deterministic**, since CAS already picked parents earlier.

### Impact on Testing

Do not write:

~~~java
assertEquals(sequentialParents, parallelParents);
~~~

when multiple shortest paths exist, unless the algorithm implements a proven deterministic tie-breaker.

Instead, assert:

~~~text
assert distance arrays equal
assert each visited parent is a valid edge
assert parent distance = child distance - 1
~~~

This verifies the algorithmic specification without tying tests to thread scheduling.

## 20. Java Memory Model and Safe Result Publication

Multithreaded coordination has two aspects:

1. **Atomicity:** compound updates cannot interleave between check and write.
2. **Visibility/ordering:** writes performed by workers are visible when subsequent threads read them.

`AtomicIntegerArray.compareAndSet` handles atomic vertex claiming on `distance`.

`AtomicIntegerArray.set` publishes `parent` under exclusive claim ownership.

`Future.get()` after task completion creates synchronization points for the coordinator to read `localNext` lists and, at the end, snapshot `distance` and `parent`.

Java guarantees happens-before edges through `ExecutorService` and `Future` contracts—far safer than vague assumptions that "CPU caches sync fast enough."

### Do Not Mutate Frontiers While Workers Read Them

If the coordinator modified `current` while tasks called `current.get(i)` or `current.size()`, races or index errors would follow. The Java code keeps `current` immutable during each level and swaps `frontier` only after all `Future`s complete.

### Do Not Share a Mutable `ArrayList` for Output

`ArrayList.add` is not thread-safe. Concurrent appends can drop elements or corrupt internal state. Per-task local lists eliminate write sharing completely, with the coordinator merging after the barrier.

`ConcurrentLinkedQueue` is another valid option for `nextFrontier`, though it incurs synchronization/contention overhead and still requires CAS to prevent duplicate enqueues.

## 21. Edge Cases

| Case | Expected behavior |
|---|---|
| Single-vertex graph | Source distance is 0 |
| Self-loop `s→s` | CAS fails since source is already visited; no extra layer |
| Duplicate edge `u→v` | Only one CAS from `-1` succeeds |
| Cycle `u→v→u` | No infinite loop; each vertex claimed at most once |
| Multiple shortest paths | Distances identical; parents may vary |
| Unreachable vertex | `distance=-1`, `parent=-1` |
| Directed graph | Follows listed directed edges only |
| Undirected graph | Both directions must appear in adjacency |
| Very high out-degree vertex | Vertex-level splitting can cause load imbalance |
| Single-vertex frontier | Only one task runs at that layer |
| `workers=1` | Valid BFS distances, with `ExecutorService` overhead |
| `workers>n` | Java code caps `poolSize` at `n` |
| `workers≤0` | Throws `IllegalArgumentException` |
| Empty graph `n=0` | Rejected; no valid source exists |
| Neighbor outside `[0,n−1]` | Input validation rejects |
| Null adjacency row | Input validation rejects |
| Graph mutated mid-run | Out of contract; requires snapshot/sync |
| Unequal edge weights | Do not use unweighted BFS for weighted shortest paths |
| Worker throws mid-layer | Never returns partial result; `Future.get` propagates error |
| Thread interrupted | Never treats partial run as completed BFS |
| Multiple valid parents | Check edge/layer invariant instead of sequential parent equality |

## 22. Comparing Synchronization Strategies

| Strategy | Claiming | Output contention | Best fit |
|---|---|---|---|
| Global `synchronized` lock | Correct if wrapping check+set | Separate handling | Easy proof, high contention |
| `AtomicIntegerArray.compareAndSet` | One winner per v | Local buffers | Contiguous `0..n-1` vertex IDs, level BFS |
| `ConcurrentHashMap.newKeySet().add(v)` | One winner on `true` | Local buffers or queue | Sparse or object vertex IDs |
| `AtomicBoolean[]` per-slot CAS | One winner | Local buffers | Simple, higher per-object overhead |
| Unsynchronized `boolean[]` | Broken | Duplicates even with thread-safe queue | **Never use** in concurrent traversal |
| Word-level CAS bitmap | One winner with proper bit ops | Local buffers | Huge graphs optimizing RAM |
| Barrier-free worklist queue | One winner with CAS | Concurrent queue | Reachability; does not preserve BFS shortest paths |

**Selection criteria:**

- Are vertex IDs dense in `0..n−1`?
- Do you need shortest distances or mere reachability?
- Is any valid parent acceptable or must parents be deterministic?
- Are frontiers large or small, and how skewed are degrees?
- Can the graph mutate concurrently?
- Are you optimizing for RAM, CPU, latency, or throughput?
- Do cache/NUMA effects and CAS contention dominate?

Thread-safe collections do not replace algorithmic proofs. A design using exclusively concurrent collections can still produce **wrong distances** if layer ordering is broken.

## 23. Common Mistakes

1. **Using `if (!visited[v]) visited[v]=true` across workers**, a non-atomic check-then-act race.
2. **Believing `volatile boolean` makes check-then-set atomic**, when it only governs visibility/ordering.
3. **Only swapping the queue for `ConcurrentLinkedQueue`** while leaving `visited` unsynchronized.
4. **Adding v to the next frontier even when CAS fails**, creating duplicates.
5. **Writing `parent` before claiming ownership**, allowing workers to overwrite parents.
6. **Comparing CAS-chosen parents byte-for-byte against sequential BFS**, breaking tests when multiple shortest paths exist.
7. **Removing inter-layer barriers while keeping first-visit CAS distances**, letting long paths claim vertices before short paths.
8. **Using an unordered work queue and calling recorded distances "shortest paths"**, violating semantics.
9. **Letting workers start the next frontier while current-layer workers still run**, breaking level-synchronous invariants.
10. **Reading `parent` immediately from another thread after CAS without a barrier**, risking incomplete state.
11. **Letting multiple threads call `add` on a shared `ArrayList`**, dropping items or corrupting state.
12. **Calling an `ArrayList` read-only while mutating it concurrently**, causing data races.
13. **Skipping `Future.get()`**, silently ignoring worker exceptions and dropping edges.
14. **Calling `shutdownNow()` before tasks finish**, aborting BFS prematurely.
15. **Forgetting to shut down the `ExecutorService`**, leaking threads per traversal.
16. **Initializing `distance` to 0 for all vertices**, colliding with source/visited; use a clear sentinel.
17. **Treating `-1` as a real distance**, when unweighted reachable distances are non-negative.
18. **Forgetting to mark `source` before enqueueing**, letting self-loops or back-edges reclaim `source`.
19. **Omitting self-loops in tests**, missing infinite-loop risks.
20. **Omitting duplicate edges**, failing to test frontier deduplication.
21. **Marking `visited` on pop instead of on enqueue without re-analyzing**, queuing duplicate work.
22. **Assuming the graph is undirected when adjacency stores only `u→v`**, missing reverse edges.
23. **Treating unweighted BFS as Dijkstra for weighted graphs**, solving the wrong problem.
24. **Skipping source bounds checks**, triggering index errors or bogus results.
25. **Skipping null checks on graph or adjacency rows**, causing obscure runtime failures.
26. **Failing to enforce graph immutability during traversal**, reading torn updates.
27. **Giving each worker equal vertex counts and assuming balanced load**, ignoring degree skew.
28. **Ignoring barrier overhead on path-like graphs**, where parallel runs get slower.
29. **Assuming more workers always reduce runtime**, ignoring contention and memory limits.
30. **Confusing O(n+m) total work with O((n+m)/P) latency**, ignoring the critical path.
31. **Failing to tie `parent` write access to claim ownership**, causing invalid parent trees.
32. **Treating repeated O(n+m) validation scans as free** on large graphs.
33. **Allocating an `int[]` queue smaller than reachable vertices in sequential BFS**, risking overflow.
34. **Spawning one thread per edge or vertex**, exhausting system resources.
35. **Trying to preserve sequential DFS order with a concurrent queue**, which are incompatible.
36. **Using unconstrained parallel DFS for sequential discovery/finish times**, breaking dependent graph algorithms.
37. **Concluding an empty work queue means all workers are done**, missing active tasks about to enqueue neighbors.
38. **Failing to register new tasks before publishing in termination detection**, causing premature termination.
39. **Testing only acyclic cases and concluding CAS is unnecessary**, missing claim races.
40. **Setting `parent=-1` for `source` while backtracking until `parent[v]==v`**, breaking path reconstruction.
41. **Checking `v` bounds only after indexing `distance` with `v`**, triggering out-of-bounds errors.
42. **Omitting layer depth tracking in BFS**, incrementing distances erroneously by task/recursion depth.
43. **Using DFS reachability to infer shortest distances**, wrong on general graphs.
44. **Expecting every parallel output to be completely deterministic** when multiple shortest-path parents exist.
45. **Confusing safety and liveness**: code can be race-free yet hang or terminate prematurely.
46. **Confusing "processed" with "claimed"**, letting another worker re-expand a vertex queued for the next frontier.
47. **Updating two independent atomics and reading midway without a protocol**, observing torn snapshots.
48. **Lacking an independent sequential BFS oracle**, trusting a broken yet consistent parallel run.
49. **Testing only graphs with unique shortest paths**, hiding parent nondeterminism.
50. **Measuring speedup without JVM warm-up or excluding pool startup inconsistently**, invalidating benchmarks.

## 24. Review Questions and Exercises

**Exercise 1.** What is a BFS frontier?

*Answer:* The set of discovered vertices awaiting expansion **at the same distance layer**.

**Exercise 2.** Why is CAS needed on `visited` or `distance`?

*Answer:* To ensure **only one worker** claims each vertex even when multiple workers discover edges to it simultaneously.

**Exercise 3.** Why are `get()==-1` followed by `set` insufficient?

*Answer:* Two separate operations do not form an atomic check-and-write; another worker can interleave between them.

**Exercise 4.** In the program, what does `distance == -1` mean?

*Answer:* The vertex is **undiscovered**, or unreachable once the algorithm finishes.

**Exercise 5.** What is the initial value of `distance[source]`?

*Answer:* 0.

**Exercise 6.** While processing layer d, what does a successful CAS write to `distance[v]`?

*Answer:* `d+1`.

**Exercise 7.** Why wait for all layer-d tasks before starting layer d+1?

*Answer:* So shorter paths are explored first, ensuring the first claim records the **shortest** distance.

**Exercise 8.** Can we keep CAS, drop the barrier, and still guarantee shortest paths?

*Answer:* No in a first-claim design; a longer path could claim a vertex before a shorter path reaches it.

**Exercise 9.** Why maintain a `localNext` list per task?

*Answer:* To avoid multiple threads concurrently mutating a non-thread-safe `ArrayList`.

**Exercise 10.** Can two CAS calls from `-1` on the same vertex both succeed?

*Answer:* No; CAS is atomic and the first winner changes the value away from `-1`.

**Exercise 11.** Must the parent of a vertex with two shortest paths stay identical across runs?

*Answer:* No; it depends on which worker wins the CAS race.

**Exercise 12.** Which parent invariants should tests verify?

*Answer:* Edge `parent→v` exists and `distance[parent]+1=distance[v]`, alongside the conventions for source and unreachable vertices.

**Exercise 13.** In the example graph, what is `distance[8]`?

*Answer:* 4.

**Exercise 14.** In that example, what is `distance[9]`?

*Answer:* `-1`.

**Exercise 15.** Does the repeated edge `0→1` put 1 into the next frontier twice?

*Answer:* No; CAS succeeds only once.

**Exercise 16.** If the graph has a self-loop `s→s`, does BFS re-enqueue `s`?

*Answer:* No; `source` already has `distance=0`.

**Exercise 17.** What is the auxiliary space order for `distance`, `parent`, and frontiers?

*Answer:* O(n), plus O(P) for tasks/`Future`s and thread overhead.

**Exercise 18.** How much edge-traversal work occurs if each vertex is claimed once?

*Answer:* O(n+m), excluding task/barrier coordination overhead.

**Exercise 19.** Why can coordination overhead be O(PL)?

*Answer:* Up to P tasks are created across each of the L layers.

**Exercise 20.** Does a long path graph benefit from vertex-level parallelism?

*Answer:* Very little; each frontier typically has one vertex, leaving minimal per-layer work to parallelize.

**Exercise 21.** When one vertex has huge degree, what partitioning strategy improves on vertex splitting?

*Answer:* **Edge-chunk splitting** or dynamic scheduling.

**Exercise 22.** Does `ConcurrentLinkedQueue` automatically prevent duplicate discovery?

*Answer:* No; a thread-safe queue does not replace claiming via CAS.

**Exercise 23.** How should multi-source BFS initialize state?

*Answer:* Set `distance=0` for each unique source before expansion, with the initial frontier containing those sources.

**Exercise 24.** Can unweighted parallel BFS directly find minimum-weight paths on positive-weighted graphs?

*Answer:* No; BFS minimizes **edge count**, not total edge weight.

**Exercise 25.** On a concurrently mutated graph, is CAS on `visited` enough for safety?

*Answer:* No; you need an immutable snapshot or a concurrent graph with clear consistency semantics.

**Exercise 26.** Why does parallel DFS not naturally produce sequential DFS finish times?

*Answer:* Concurrent branch exploration breaks sequential depth-first recursion and backtracking order.

**Exercise 27.** Why is an empty queue insufficient for termination detection in a barrier-free worklist?

*Answer:* Active workers may still be processing vertices and about to enqueue new work.

**Exercise 28.** What does `Future.get()` provide beyond returning `localNext`?

*Answer:* Waits for task completion, propagates exceptions, and establishes happens-before visibility for the receiver.

**Exercise 29.** Why vary worker count across 1, 2, 4 in randomized tests?

*Answer:* To ensure correctness does not depend on a single schedule or task split.

**Exercise 30.** When should you benchmark rather than inferring performance from O(n+m)?

*Answer:* Whenever evaluating real speedup, since thread/barrier costs, contention, load balance, and memory bandwidth matter.

**Exercise 31.** To find SCCs, can you simply collect all nodes with `distance≥0` from source and call that the source's SCC?

*Answer:* No; forward reachability from source differs from mutual two-way strong connectivity.

**Exercise 32.** If tests compare only `distance` arrays without checking `parent`, what bugs can slip through?

*Answer:* Missing edges in `parent`, parents from wrong layers, or invalid parent chains.

**Exercise 33.** Why avoid asserting exact `parent` equality against sequential BFS?

*Answer:* Multiple shortest paths allow different valid parents depending on CAS winner order.

**Exercise 34.** Which outputs of level-synchronous parallel BFS are deterministic on a static graph?

*Answer:* **The reachable vertex set and exact shortest distances** from source.

**Exercise 35.** Does using exclusively thread-safe collections guarantee BFS correctness?

*Answer:* No; algorithmic invariants such as **layer ordering** must also be enforced.

**Summary:** Parallel graph traversal is more than spawning threads over adjacency lists. Correct unweighted BFS requires **atomic CAS to claim each vertex once**, **task-local frontiers to avoid collection contention**, and **inter-layer barriers** so shorter paths always execute before longer ones. Under these invariants, parallel distances match sequential BFS; parents may vary across tied shortest paths while still pointing along valid edges from the previous layer. The Java 17 demo uses `AtomicIntegerArray`, `ExecutorService.invokeAll`, and `Future.get`, verified exhaustively across all 512 three-vertex digraphs and 180 random multigraphs across three worker counts. Traversal work is O(n+m) plus coordination overhead, yet latency does not divide linearly by core count due to frontier width, degree skew, CAS contention, and synchronization. Moving to parallel DFS, barrier-free worklists, or dynamic graphs requires dedicated analysis of **termination detection, traversal order, and state consistency**, rather than casually reusing BFS shortest-path guarantees.
