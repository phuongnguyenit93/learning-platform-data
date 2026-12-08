# Bellman–Ford Algorithm

## 1. Shortest-Path Problem When Edges Can Have Negative Weights

Given a **directed** graph `G=(V,E)`, where each edge `u→v` has weight `w(u,v)`, and a source vertex `s`. We want to determine the **minimum cost** of a path from `s` to each vertex `v`, where cost is the sum of edge weights along the path.

For undirected graphs, an undirected edge `{u,v}` can be modeled by two arcs `u→v` and `v→u` with the same weight. However, an undirected edge with **negative weight** creates a two-arc negative cycle if traversing back and forth is allowed, so pay careful attention to problem semantics and path rules.

Special issue: weights can be **negative**. This means traversing an edge **decreases** total cost instead of increasing it. Example:

~~~text
0 -> 1 (cost 4)
0 -> 2 (cost 5)
1 -> 2 (cost -2)

Direct path 0 -> 2: cost 5
Path 0 -> 1 -> 2: cost 4 + (-2) = 2
~~~

A path with **more edges** has a smaller total weight. Therefore standard BFS (minimizing edge count) does not suffice. Dijkstra's algorithm is also not guaranteed to be correct when negative edges exist, because settling a vertex too early can miss a path improved by a negative edge processed later.

**Bellman–Ford** solves **single-source** shortest paths with positive, zero, and negative edge weights. The algorithm can also detect **negative-weight cycles reachable from the source**, in which case some vertices lack a finite minimum distance.

### Three Outcome Categories to Distinguish

For each vertex `v`, the outcome falls into one of three categories:

1. **FINITE:** a path exists from `s` to `v`, and the minimum cost is a finite value.
2. **UNREACHABLE:** no directed path exists from `s` to `v`; usually displayed as `INF` or `∞`.
3. **NEGATIVE_INFINITY:** a negative cycle is reachable from `s` and `v` is reachable from that cycle; repeating the negative cycle lets the path cost to `v` be arbitrarily low, denoted `-INF` or `-∞`.

Vertices **on** the negative cycle certainly fall into the third case if the cycle is reachable from the source; vertices **downstream** from the cycle along directed edges do as well. A vertex not on a negative cycle can still have value `-∞`.

**Do not confuse `INF` with `-INF`:** `INF` means completely **unreachable**, whereas `-INF` means **reachable yet with no finite lower bound** on path cost.

## 2. Edge Relaxation

Let `dist[v]` be the best cost estimate known so far to reach vertex `v`. Initialization:

~~~text
dist[s] = 0
dist[v] = INF for every v != s
parent[v] = -1 for every v
~~~

For a directed edge `u→v` of weight `w`, if `dist[u]` is finite, a path to `u` is known and appending edge `u→v` yields a way to reach `v` costing:

~~~text
candidate = dist[u] + w
~~~

If `candidate` is smaller than the current `dist[v]`, we **relax** the edge:

~~~text
if dist[u] != INF AND dist[u] + w < dist[v]:
    dist[v] = dist[u] + w
    parent[v] = u
~~~

Meaning: a **cheaper** path from the source to `v` than previously known has been found via `u`. Then `parent[v]` records the vertex immediately preceding `v` on the chosen path.

### Example of One Relaxation

Initially we know:

~~~text
dist[0] = 0
dist[1] = 4
dist[2] = 5

Edge 1 -> 2 has w = -2

candidate = 4 + (-2) = 2
2 < 5, update:
dist[2] = 2
parent[2] = 1
~~~

One pass over edges can improve multiple vertices. **Bellman–Ford attempts to relax all edges across multiple passes**, giving improvement information a chance to propagate along long paths.

### Never Relax from `INF`

If `u` is not reachable yet, adding `INF+w` does not represent an actual path. In integer code using a huge sentinel, adding a negative number can produce a fake finite number or overflow; check reachability before computing `candidate`.

In the Java sample below, we use **`BigInteger` and `null` for unreachable vertices**, avoiding misusing a special number as infinity and avoiding overflow when summing weights repeatedly.

## 3. Why Repeat Up to `V-1` Passes?

Let `n=|V|`. If there is no negative cycle **reachable from the source**, every vertex with a finite shortest distance can achieve that distance via a **simple path** (not repeating vertices).

A simple path on `n` vertices has at most `n-1` edges. Thus Bellman–Ford only needs **`n-1` passes relaxing the entire edge set** to find all finite shortest paths.

The theoretical foundation is the **synchronous** version of relaxation:

~~~text
D_0[s] = 0
D_0[v != s] = INF

D_k[v] = min(
    D_(k-1)[v],
    min over edges (u,v) of D_(k-1)[u] + w(u,v)
)
~~~

When using separate arrays for the previous pass and the current pass, `D_k[v]` equals the minimum cost among **walks from `s` to `v` with at most `k` edges**, if any exist. At `k=n-1`, every simple path has been accounted for, so finite shortest distances are reached.

### How Does the In-Place Version Work?

Practical implementations usually relax directly onto the current `dist` array:

~~~text
repeat up to n-1 times:
    changed = false
    for every edge (u,v,w):
        if dist[u] finite and dist[u]+w < dist[v]:
            dist[v] = dist[u]+w
            parent[v] = u
            changed = true
~~~

An in-place pass sometimes propagates updates across **multiple edges on the same path** if edge order is favorable. Hence the results of individual in-place passes **need not match `D_k` of the synchronous version**.

However, the in-place version still guarantees that after `k` passes every path of at most `k` edges has been accounted for: improvements can propagate earlier without losing valid paths. Thus after `n-1` passes, all necessary finite distances have stabilized when no reachable negative cycle exists.

### Why Allow Up to `n-1` Passes Even with Few Edges?

The maximum number of passes depends on vertex count, not edge count. Consider a chain `s→a→b→c→t` whose edges are listed in **reverse propagation order**. One pass may push information only one step further because edges at the end of the path are inspected before the `dist` of their tail vertices has improved.

Conversely, if edges are listed in path order, one pass can suffice for the whole chain. The algorithm **must not rely on accidental input order** to reduce passes without verification.

## 4. Basic Bellman–Ford Pseudocode

First problem: finding finite distances when **there is no reachable negative cycle**.

~~~text
bellmanFord(n, edges, source):
    dist = [INF] * n
    parent = [-1] * n
    dist[source] = 0

    for pass from 1 to n-1:
        changed = false

        for edge in edges:
            u = edge.from
            v = edge.to
            w = edge.weight

            if dist[u] == INF:
                continue

            if dist[u] + w < dist[v]:
                dist[v] = dist[u] + w
                parent[v] = u
                changed = true

        if not changed:
            break

    return dist, parent
~~~

**Input:** `n` vertices numbered `0..n-1`, list of **directed** edges `(u,v,w)`, valid `source`.

**Output:** `dist` and `parent`, when every vertex has a finite shortest path or is unreachable; when a reachable negative cycle exists, `dist` at the end of `n-1` passes is only a **tentative estimate** and must not be reported as true shortest distances.

Some variants return `false` upon detecting **any** reachable negative cycle. That is valid if the problem only asks “does the entire instance have finite distances?”. Yet if answers per vertex are needed, finite vertices must be distinguished from `-∞`-affected vertices as shown next.

### Early Stopping

If a pass scanning all edges produces **no successful relaxation at all**, `dist` values have stabilized. Repeating further passes would make no new updates, so we can stop early.

In a graph with a reachable negative cycle, continual cost reduction around the cycle guarantees it cannot genuinely stabilize once the cycle is reached. Thus early stopping is safe; it never hides a reachable negative cycle present in the model.

**Never stop merely because a few edges did not relax.** The stopping condition is **an entire pass** with zero improvements.

## 5. Example with Negative Edges Yet No Negative Cycles

Consider a **directed** graph with 6 vertices `0..5`, source 0, edges in order:

~~~text
0 -> 1  weight =  4
0 -> 2  weight =  5
1 -> 2  weight = -2
1 -> 3  weight =  6
2 -> 3  weight =  3
3 -> 4  weight =  2
2 -> 4  weight = 10

Vertex 5 is isolated.
~~~

This graph has no directed cycles, so it certainly has no negative cycles. Yet it has a negative edge `1→2` that improves paths.

### Tracing One Relaxation Pass

Initialization:

~~~text
dist = [0, INF, INF, INF, INF, INF]
parent = [-1, -1, -1, -1, -1, -1]
~~~

Scanning edges in the order above:

| Edge | candidate | Result |
| --- | ---: | --- |
| 0→1 (4) | 0+4=4 | `dist[1]=4` |
| 0→2 (5) | 0+5=5 | `dist[2]=5` |
| 1→2 (-2) | 4-2=2 | `dist[2]` improves from 5 to 2 |
| 1→3 (6) | 4+6=10 | `dist[3]=10` |
| 2→3 (3) | 2+3=5 | `dist[3]` improves from 10 to 5 |
| 3→4 (2) | 5+2=7 | `dist[4]=7` |
| 2→4 (10) | 2+10=12 | Does not improve `dist[4]=7` |

In the very first pass, thanks to favorable edge ordering, we already get:

~~~text
dist   = [0, 4, 2, 5, 7, INF]
parent = [-1, 0, 1, 2, 3, -1]
~~~

The second pass makes no updates, so the program stops with **`passes=2` and `relaxations=6`** under the counting convention in the Java code. This pass count is not constant across all graph representations; reordering edges can change how many passes are needed.

A shortest path from 0 to 4:

~~~text
0 -> 1 -> 2 -> 3 -> 4
cost = 4 + (-2) + 3 + 2 = 7
~~~

Vertex 5 has value `INF` because no path exists from 0 to 5. This result is **not affected by any negative cycle** since the sample graph is acyclic.

## 6. Reachable Negative Cycle: Why Is There No Finite Minimum?

A **negative-weight cycle** is a directed cycle whose edge weights sum to **less than 0**.

Suppose there is a path from source `s` to a negative cycle `C`, and from `C` a path to `v`. Traversing `C` one more time lowers total cost by a fixed positive amount. We can loop around `C` `1, 2, 3, ...` times before leaving the cycle for `v`.

Thus the cost from `s` to `v` can be made arbitrarily low:

~~~text
cost(k) = cost(toCycle) + k * cycleWeight + cost(fromCycleToV)

cycleWeight < 0
k can grow without bound

lim cost(k) as k -> +infinity = -infinity
~~~

In other words, **no finite minimum cost exists** for `v`; we denote `dist[v]=-INF`.

### Reachable Negative-Cycle Example

7 vertices, source 0, edges:

~~~text
0 -> 1  cost +2
1 -> 2  cost +2
2 -> 3  cost +2
3 -> 1  cost -7
3 -> 4  cost +1
4 -> 5  cost +1
0 -> 6  cost +10
~~~

Cycle:

~~~text
1 -> 2 -> 3 -> 1
total = 2 + 2 - 7 = -3
~~~

Source 0 reaches the cycle via `0→1`. From the cycle, 4 and 5 are reachable. Therefore:

- Vertices 1, 2, 3: `-INF` because they lie on the reachable negative cycle.
- Vertices 4, 5: `-INF` because paths exist **from the cycle** to them.
- Vertex 0: `FINITE=0`, because no path leads from the cycle back to 0.
- Vertex 6: `FINITE=10`, because edge `0→6` exists yet no path leads from the cycle to 6.

Per-vertex results:

~~~text
[0, -INF, -INF, -INF, -INF, -INF, 10]
~~~

This example underscores: **detecting a reachable negative cycle does not make every reachable vertex `-INF`**. Only vertices that can receive influence from a negative cycle have unboundedly low cost.

### Negative Cycle Yet Unreachable from the Source

If a negative cycle sits in a component **unreachable from `s`**, it does not affect paths starting from `s`.

Example:

~~~text
0 -> 1 cost 3

2 -> 3 cost -2
3 -> 2 cost -1
3 -> 4 cost +2
~~~

With `s=0`:

~~~text
dist[0] = 0
dist[1] = 3
dist[2] = INF
dist[3] = INF
dist[4] = INF
~~~

There is a negative cycle `2→3→2`, yet **single-source** Bellman–Ford from 0 does not count it as a reachable negative cycle. To detect a negative cycle anywhere in the graph, a **super-source** variant is needed, presented in Section 16.

## 7. Detecting Negative Cycles with the `n`-th Relaxation Pass

After `n-1` relaxation passes, inspect **one more pass** over all edges:

~~~text
for (u,v,w) in edges:
    if dist[u] != INF and dist[u] + w < dist[v]:
        negativeCycleReachable = true
~~~

If an improvement remains for a vertex with a path from `source`, there exists a **reachable negative cycle**. Because if there were no reachable negative cycle, an optimal simple path with at most `n-1` edges would already exist, leaving no room for improvement after `n-1` passes.

Note: **this check pass can merely read `dist` after `n-1` passes without necessarily mutating `dist`**. That is convenient when keeping the estimates frozen at `n-1` passes to continue classifying affected vertices.

If a **cycle witness** must be constructed, you can run an `n`-th relaxation pass on copies of `dist` and `parent`, record an improved vertex, and trace predecessors. Details are in Section 9.

### Why Only Inspect Edges with Reachable Tail?

If `dist[u]` is still `INF`, edge `u→v` does not lie on any path from `s` known to BFS/relaxation, and has no right to improve a reachable vertex.

Omitting the reachable-tail check can trigger **false negative-cycle detection** when using an `INF` sentinel and negative numbers; with fixed-width integers, it also risks overflow. The Java sample uses `BigInteger` and `null` for unreachable to avoid both.

### An Edge Still Relaxable Is Not Necessarily on the Cycle

In the Section 6 example, after `n-1` passes edge `3→4` or `4→5` may still improve, even though vertices 4 and 5 **do not lie on the negative cycle**. Therefore:

- A relaxable edge is evidence of a **reachable negative cycle somewhere that can affect it**.
- The destination of a relaxable edge is a **reliable seed for propagating `-INF`**.
- Do not treat every vertex updated in pass `n` as a **vertex lying on the cycle**.

Obtaining the exact set of vertices **on negative cycles** requires deeper analysis. To find all vertices with **distance `-INF`**, propagating from vertices that can still improve suffices.

## 8. Marking All Vertices Affected by `-INF`

If only a boolean “does the graph have a reachable negative cycle?” is needed, checking pass `n` suffices. But if the problem asks for distances to **each vertex**, we must find every vertex reachable **from a reachable negative cycle**.

Two-phase procedure:

**Phase A – find affected seeds.** After `n-1` relaxation passes, scan all edges `u→v`:

~~~text
if dist[u] != INF and dist[u] + w < dist[v]:
    mark v as affected
    queue.add(v)
~~~

If `dist[v]` is `INF` and an edge exists from a reachable `u` to `v`, also treat it as an update, even though after `n-1` standard passes on a finite graph such a reachable `v` would already have been discovered.

**Phase B – propagate along edge direction.** Run BFS/DFS from all marked `v`:

~~~text
while queue not empty:
    u = queue.removeFirst()
    for each outgoing edge u -> v:
        if not affected[v]:
            affected[v] = true
            queue.add(v)
~~~

**Every marked vertex** has shortest value `-INF`. Unmarked vertices may still have finite values or be unreachable.

### Explaining Why Propagation Is Correct

If `u`'s cost can be lowered without bound and edge `u→v` has finite weight, then the cost to `v` can also be lowered without bound by reaching `u` arbitrarily cheaply and taking `u→v`. Likewise, every vertex reachable from `u` is affected.

Conversely, a vertex not lying on any path originating from a reachable negative cycle cannot use that cycle to lower its cost. Unless affected by another negative cycle, its shortest distance remains finite if reachable.

### States Where `parent` Cannot Build an Optimal Path

For an affected vertex, **no path of minimum finite cost exists**, so asking to “reconstruct a shortest path” in the sense of optimal cost is undefined. A specific path from `s` to it may exist, yet a cheaper walk always exists by going around the negative cycle once more.

In the Java code, `pathTo(v)` **throws** if `v` is affected, rather than returning a path and calling it shortest. For unreachable `v`, `pathTo` returns an empty list; for finite `v`, `parent` yields an optimal path.

## 9. Extracting a Negative Cycle as a Witness

Sometimes you must not only detect a negative cycle but also **print a concrete cycle** to explain invalid input data.

Classic predecessor-based method:

1. Run `n` relaxation passes (or `n-1` passes and then pass `n` **on copies of `dist`/`parent`**).
2. Record vertex `x` updated **last** on pass `n`.
3. If there is no update, there is no reachable negative cycle.
4. If `x` exists, follow `parent[x]` **exactly `n` times** to guarantee entering a cycle.
5. From that vertex on the cycle, keep following `parent` until returning to the starting vertex.
6. Reverse the predecessor-ordered list to print vertices **in edge direction**, repeating the start vertex at the end.

Pseudocode:

~~~text
x = lastUpdatedOnNthPass
if x == -1:
    return empty witness

repeat n times:
    x = parent[x]

cycleBackward = []
at = x
do:
    cycleBackward.add(at)
    at = parent[at]
while at != x

cycleBackward.add(x)
reverse(cycleBackward)
return cycleBackward
~~~

### Why Jump `n` Times?

The vertex `x` just improved may lie **downstream** of the cycle, not necessarily on the cycle itself. The `parent` array may contain a “tail” leading back into the cycle; with `n` vertices, jumping `n` times along `parent` guarantees landing inside the repeating region if an `n`-th pass update came from a reachable negative cycle.

Example:

~~~text
0 -> 1 -> 2 -> 3 -> 1
               |
               -> 4 -> 5
~~~

If pass `n` updates vertex 5, tracing `parent` `5→4→3→2→1→3...` eventually settles inside cycle `1,2,3`. Backtracking and reversing yields witness:

~~~text
[1,2,3,1]
~~~

This is a cycle with total cost `2+2-7=-3` in the Section 6 example.

**Parallel edges:** if two vertices have multiple edges with differing weights, a list of **vertices** alone may not suffice to verify the cycle's exact **total weight**. When edge-by-edge negative cost verification is needed, store the **predecessor edge index (`parentEdge`)** alongside `parent`, and sum the exact relaxed edges. In the demo code, the witness shows a vertex list; all edges in the negative-cycle examples are unambiguous in weight.

## 10. Output States and Managing `parent`

Separate two concepts:

- **Tentative `dist[v]` value** after `n-1` relaxation passes.
- **Final status** of `v`: `UNREACHABLE`, `FINITE`, or `NEGATIVE_INFINITY`.

If `v` is `NEGATIVE_INFINITY`, the tentative number in `dist[v]` **is not a shortest-path answer**, nor a meaningful stable finite approximation. Never print it as a valid “distance” merely because it happens to be an integer.

### Appropriate API Contract

A computed result can expose:

~~~text
status(v):
    UNREACHABLE       -> no path from source
    FINITE            -> dist[v] is the minimum cost
    NEGATIVE_INFINITY -> cost is unbounded below

pathTo(v):
    UNREACHABLE       -> empty list
    FINITE            -> an optimal path
    NEGATIVE_INFINITY -> error: no finite optimal path
~~~

If source `s` is affected by a reachable negative cycle returning to `s`, `status(s)` must also be `NEGATIVE_INFINITY`, rather than hardcoding `s` to always have distance 0 in every graph. The length-0 path costing 0 still exists, yet it is **not minimal** if one can go from `s` through a negative cycle and back to `s` with negative total cost.

### Verifying Finite Paths

For a `FINITE` vertex `v`, trace `parent` back to `source`. Every `parent[v]=u` must correspond to an actual edge `u→v`, and the sum of edge weights along the path must equal `dist[v]`. If `v` is `source` and `FINITE`, the path is simply `[source]`.

For inputs with multiple equal-cost paths, `parent` selection can depend on edge scan order; **never assume a shortest path is unique**.

To guard against predecessor loops caused by bugs or inconsistent data, the Java code caps the step count when building a path and errors if the `parent` chain fails to terminate as expected.

## 11. Java 17 – Full Overflow-Safe Bellman–Ford Program

The standalone program below uses:

- **`Edge(from,to,weight)`:** directed edge with `long` weight.
- **`BigInteger[] distance`:** accumulated cost, avoiding `long` overflow on long paths or huge weights.
- **`null`:** represents no path from source to vertex; avoids picking an arbitrary `long` sentinel for `INF`.
- **`int[] parent`:** used to build finite paths and the cycle witness.
- **`boolean[] negativeInfinity`:** marks all vertices reachable from a reachable negative cycle.
- **`List<Integer> cycle`:** a reachable negative cycle serving as a witness.
- **`passes, relaxations`:** counts edge-scan passes and relaxations across the `n-1` passes for learning observation.

Java 17 supports records and switch expressions. The program deliberately prioritizes **clarity and arithmetic safety**; `BigInteger` has higher overhead than `long`, and records holding Java arrays are not deeply immutable if callers mutate those arrays.

Save the complete code in **`BellmanFordDemo.java`**:

~~~java
import java.math.BigInteger;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public class BellmanFordDemo {

    record Edge(int from, int to, long weight) {}

    enum Status {
        UNREACHABLE,
        FINITE,
        NEGATIVE_INFINITY
    }

    record Result(
            BigInteger[] distance,
            int[] parent,
            boolean[] negativeInfinity,
            List<Integer> cycle,
            int passes,
            long relaxations) {

        Status status(int v) {
            if (v < 0 || v >= distance.length) {
                throw new IllegalArgumentException("vertex out of range");
            }
            if (negativeInfinity[v]) {
                return Status.NEGATIVE_INFINITY;
            }
            return distance[v] == null
                    ? Status.UNREACHABLE : Status.FINITE;
        }

        String value(int v) {
            return switch (status(v)) {
                case UNREACHABLE -> "INF";
                case NEGATIVE_INFINITY -> "-INF";
                case FINITE -> distance[v].toString();
            };
        }

        List<Integer> pathTo(int target) {
            Status state = status(target);
            if (state == Status.UNREACHABLE) {
                return List.of();
            }
            if (state == Status.NEGATIVE_INFINITY) {
                throw new IllegalStateException(
                        "no finite shortest path");
            }

            List<Integer> reversed = new ArrayList<>();
            int at = target;
            for (int steps = 0;
                    at != -1 && steps <= parent.length;
                    steps++) {
                reversed.add(at);
                at = parent[at];
            }
            if (at != -1) {
                throw new IllegalStateException(
                        "invalid predecessor chain");
            }
            Collections.reverse(reversed);
            return List.copyOf(reversed);
        }
    }

    static Result solve(int n, List<Edge> edges, int source) {
        if (n <= 0) {
            throw new IllegalArgumentException(
                    "n must be positive");
        }
        if (source < 0 || source >= n) {
            throw new IllegalArgumentException(
                    "source out of range");
        }
        Objects.requireNonNull(edges, "edges");

        List<List<Integer>> adj = new ArrayList<>();
        for (int v = 0; v < n; v++) {
            adj.add(new ArrayList<>());
        }

        for (Edge e : edges) {
            if (e == null
                    || e.from() < 0 || e.from() >= n
                    || e.to() < 0 || e.to() >= n) {
                throw new IllegalArgumentException("invalid edge");
            }
            adj.get(e.from()).add(e.to());
        }

        BigInteger[] dist = new BigInteger[n];
        int[] parent = new int[n];
        Arrays.fill(parent, -1);
        dist[source] = BigInteger.ZERO;

        // V-1 passes; stop if an entire pass changes nothing.
        int passes = 0;
        long relaxations = 0;
        for (int pass = 1; pass < n; pass++) {
            passes++;
            boolean changed = false;

            for (Edge e : edges) {
                int u = e.from();
                int v = e.to();
                if (dist[u] == null) {
                    continue;
                }

                BigInteger candidate = dist[u].add(
                        BigInteger.valueOf(e.weight()));
                if (dist[v] == null
                        || candidate.compareTo(dist[v]) < 0) {
                    dist[v] = candidate;
                    parent[v] = u;
                    changed = true;
                    relaxations++;
                }
            }

            if (!changed) {
                break;
            }
        }

        // Detection on the frozen values after V-1 passes.
        // Each relaxable destination seeds NEGATIVE_INFINITY.
        boolean[] affected = new boolean[n];
        ArrayDeque<Integer> queue = new ArrayDeque<>();
        for (Edge e : edges) {
            int u = e.from();
            int v = e.to();
            if (dist[u] == null) {
                continue;
            }
            BigInteger candidate = dist[u].add(
                    BigInteger.valueOf(e.weight()));
            if (dist[v] == null
                    || candidate.compareTo(dist[v]) < 0) {
                if (!affected[v]) {
                    affected[v] = true;
                    queue.addLast(v);
                }
            }
        }

        // Propagate -INF through all outgoing reachable edges.
        while (!queue.isEmpty()) {
            int u = queue.removeFirst();
            for (int v : adj.get(u)) {
                if (!affected[v]) {
                    affected[v] = true;
                    queue.addLast(v);
                }
            }
        }

        // Separate Nth pass on copies to get one cycle witness.
        BigInteger[] probe = dist.clone();
        int[] pred = parent.clone();
        int lastUpdated = -1;

        for (Edge e : edges) {
            int u = e.from();
            int v = e.to();
            if (probe[u] == null) {
                continue;
            }
            BigInteger candidate = probe[u].add(
                    BigInteger.valueOf(e.weight()));
            if (probe[v] == null
                    || candidate.compareTo(probe[v]) < 0) {
                probe[v] = candidate;
                pred[v] = u;
                lastUpdated = v;
            }
        }

        List<Integer> witness = List.of();
        if (lastUpdated != -1) {
            int x = lastUpdated;

            // Enter a predecessor cycle.
            for (int i = 0; i < n; i++) {
                x = pred[x];
            }

            List<Integer> reversed = new ArrayList<>();
            int at = x;
            do {
                reversed.add(at);
                at = pred[at];
            } while (at != x);
            reversed.add(x);
            Collections.reverse(reversed);
            witness = List.copyOf(reversed);
        }

        return new Result(
                dist, parent, affected, witness,
                passes, relaxations);
    }

    static String show(Result result) {
        List<String> values = new ArrayList<>();
        for (int v = 0; v < result.distance().length; v++) {
            values.add(result.value(v));
        }
        return values.toString();
    }

    static List<Integer> affectedVertices(Result result) {
        List<Integer> answer = new ArrayList<>();
        for (int v = 0; v < result.negativeInfinity().length; v++) {
            if (result.negativeInfinity()[v]) {
                answer.add(v);
            }
        }
        return List.copyOf(answer);
    }

    public static void main(String[] args) {
        Result finite = solve(6, List.of(
                new Edge(0, 1, 4),
                new Edge(0, 2, 5),
                new Edge(1, 2, -2),
                new Edge(1, 3, 6),
                new Edge(2, 3, 3),
                new Edge(3, 4, 2),
                new Edge(2, 4, 10)), 0);

        System.out.println("finite distances = " + show(finite));
        System.out.println("finite parents = " +
                Arrays.toString(finite.parent()));
        System.out.println("finite path 0->4 = " +
                finite.pathTo(4));
        System.out.println("finite status 5 = " +
                finite.status(5));
        System.out.println("finite passes = " + finite.passes()
                + ", relaxations = " + finite.relaxations());

        Result negative = solve(7, List.of(
                new Edge(0, 1, 2),
                new Edge(1, 2, 2),
                new Edge(2, 3, 2),
                new Edge(3, 1, -7),
                new Edge(3, 4, 1),
                new Edge(4, 5, 1),
                new Edge(0, 6, 10)), 0);

        System.out.println("cycle states = " + show(negative));
        System.out.println("cycle affected = " +
                affectedVertices(negative));
        System.out.println("cycle witness = " + negative.cycle());
        System.out.println("safe path 0->6 = " +
                negative.pathTo(6));

        Result unreachableCycle = solve(5, List.of(
                new Edge(0, 1, 3),
                new Edge(2, 3, -2),
                new Edge(3, 2, -1),
                new Edge(3, 4, 2)), 0);

        System.out.println("unreachable cycle states = " +
                show(unreachableCycle));
        System.out.println("unreachable cycle witness = " +
                unreachableCycle.cycle());

        Result selfLoop = solve(2, List.of(
                new Edge(0, 1, 2),
                new Edge(1, 1, -1)), 0);
        System.out.println("negative self-loop states = " +
                show(selfLoop));
        System.out.println("negative self-loop witness = " +
                selfLoop.cycle());

        try {
            negative.pathTo(5);
        } catch (IllegalStateException ex) {
            System.out.println("affected path: " + ex.getMessage());
        }

        try {
            solve(2, List.of(new Edge(0, 2, 4)), 0);
        } catch (IllegalArgumentException ex) {
            System.out.println("invalid input: " + ex.getMessage());
        }
    }
}
~~~

Compile and run with **JDK 17 or later**:

~~~bash
javac BellmanFordDemo.java
java BellmanFordDemo
~~~

**Exact stdout** for the edge order in the program:

~~~text
finite distances = [0, 4, 2, 5, 7, INF]
finite parents = [-1, 0, 1, 2, 3, -1]
finite path 0->4 = [0, 1, 2, 3, 4]
finite status 5 = UNREACHABLE
finite passes = 2, relaxations = 6
cycle states = [0, -INF, -INF, -INF, -INF, -INF, 10]
cycle affected = [1, 2, 3, 4, 5]
cycle witness = [1, 2, 3, 1]
safe path 0->6 = [0, 6]
unreachable cycle states = [0, 3, INF, INF, INF]
unreachable cycle witness = []
negative self-loop states = [0, -INF]
negative self-loop witness = [1, 1]
affected path: no finite shortest path
invalid input: invalid edge
~~~

### Key Code Details to Read Carefully

**`BigInteger` instead of an `INF` sentinel:** the Java demo uses `null` for an unreached vertex. Only when `dist[u]!=null` is `candidate` computed. Adding `BigInteger` with a weight converted from `long` never overflows even when accumulating over many edges. However, `BigInteger` has bit-length computational cost, rather than O(1) addition in all models.

**Directed edge scanning:** each `Edge(u,v,w)` only permits `u→v`. No reverse edge is automatically added. If modeling nonnegative undirected edges, create two `Edge`s per edge; whereas negative-weight undirected edges can turn shortest walks into `-∞` as explained earlier.

**At most `n-1` relaxation passes:** `passes` counts actual edge-scan passes. If a pass makes no changes, it breaks; hence `passes` can be smaller than `n-1`. `relaxations` counts **`dist` changes** during the `n-1` passes, excluding the negative-cycle check pass and the witness probe.

**Separating detection from witness:** the detection phase reads `dist` stabilized at `n-1` passes without updating, then propagates `affected`. The witness phase uses `probe`/`pred` copies and performs one extra relaxation pass to build a concrete cycle. Thus witness construction **does not corrupt** values or `parent`s used in the main result.

**Not printing tentative values of affected vertices:** `show(result)` checks `negativeInfinity[v]` before printing `BigInteger`; affected `v` displays `-INF`. For unreachable, it displays `INF`; only `FINITE` vertices print integers.

**`pathTo` function:** returns an empty list for unreachable, throws `IllegalStateException` for `-INF`, and for finite vertices traces `parent` down to `-1`. The program caps predecessor steps as a safeguard against inconsistent data. For an actual finite shortest path, the `parent` chain must lead back to the source without cycling.

**Cycle witness:** list `[1,2,3,1]` has been reversed to match edge direction, and the cycle's total weight equals `-3`. If multiple reachable negative cycles exist, the function returns **one** witness found according to input relaxation order, not all cycles.

### Limitations and Practical Interface

- `solve` requires `n>0`, `source` in `[0,n)`, and all endpoints in range. For `n=0`, no valid source exists for the single-source problem; so it rejects rather than picking a source automatically.
- Input weights use `long`; `BigInteger` is used for **sums**, imposing no `long` limit on path totals. If individual edge weights exceed `long`, change the input type to `BigInteger`.
- `Result` contains Java arrays that external code could mutate even though `record` itself is concise; this is a teaching example, not a full deeply immutable API.
- For graphs with huge vertex counts and long edge lists, array and list memory can be substantial; the program does not use specialized optimizations for massive sparse graphs.
- The witness result is a sequence of **vertices**. If parallel edges of differing weights exist between the same two vertices, store `parentEdge` to print the exact edges of the negative cycle.

## 12. Proof of Correctness When There Is No Reachable Negative Cycle

### Relaxation Invariant

Whenever `dist[v]` is assigned a finite number, there exists **a directed walk from `source` to `v`** whose total weight equals that number at assignment time. Proof by induction over relaxations:

- Initially `dist[source]=0` corresponds to the length-0 walk.
- If `dist[u]` corresponds to a walk to `u`, appending edge `u→v` produces a walk to `v` with cost `dist[u]+w(u,v)`.
- Assigning `dist[v]` to `candidate` sets it to the cost of an actual walk.

Thus the algorithm **never fabricates** a cost lower than actual paths via invalid arithmetic. Every improvement always has a witnessing walk.

### Guaranteeing Coverage of Every Simple Path

After `k` passes scanning all edges, every path of length at most `k` edges has had the chance to propagate cost information to its target. In the in-place version, some longer paths can even propagate within the same pass; that only helps progress faster. We can induct on path edge count to establish that after `n-1` passes, all simple paths have been covered.

If there is no reachable negative cycle, any walk from `s` to `v` can drop repeated nonnegative cycles without **increasing** cost. Therefore an optimal simple path exists, having at most `n-1` edges.

Combining both arguments: after `n-1` passes, `dist[v]` is no larger than the optimal simple path's cost; simultaneously, it is the cost of a real walk, so it cannot be smaller than the optimum. Hence `dist[v]` equals the finite shortest distance.

### If Relaxation Still Occurs After `n-1` Passes

Suppose `dist[u]+w<dist[v]` after `n-1` passes with `u` reachable. If there were no reachable negative cycle, all finite `dist` values would already equal optimal distances; the triangle inequality for shortest paths requires `dist[v]≤dist[u]+w` for every reachable edge, a contradiction. Hence a reachable negative cycle exists.

Conversely, a reachable negative cycle allows lowering costs unboundedly to vertices on the cycle, so it is impossible to reach a state where all reachable edges satisfy the non-improvement condition. Check pass `n` will detect at least one possible relaxation.

**Significance:** this is the exact criterion for “is there a negative cycle reachable from the source?”, not for “does the graph have any cycle?” or “does the graph have a negative cycle in any component?”.

## 13. Proof of `-INF` Assignment for Downstream Vertices

Both directions must be guaranteed: never **miss** a vertex costing `-∞` and never **mislabel** a finite vertex.

**Completeness (no misses):** suppose negative cycle `C` is reachable from `s`, and vertex `v` is reachable from `C`. One can reach `C`, loop around the cycle to lower cost arbitrarily, and then walk from `C` to `v`. Thus `v` truly has cost `-∞`. After `n-1` passes, at least one edge in `C`'s affected region remains relaxable; such edge targets are seeded, and BFS along edge directions reaches every downstream vertex that can be affected.

**Soundness (no mislabeling):** a vertex is seeded only when a reachable edge still improves after `n-1` passes. By the `n-1`-pass principle, this improvement is a consequence of a path using a reachable negative cycle, so the seed vertex lies in the region reachable from a reachable negative cycle. Every vertex reached from a seed also lies in that region. Hence no unaffected vertex is ever added to `affected`.

In summary: boolean `negativeInfinity[v]` is true precisely when there exists a negative cycle `C` with `s⇝C` and `C⇝v`.

If a graph has multiple reachable negative cycles on separate branches, you must **seed all relaxable edge targets**, not just the first edge; only then are all distinct downstream regions marked. The Java function scans all `edges` to seed before propagating.

**Do not equate `-INF` with a data type's minimum numeric value.** `-INF` is a mathematical classification; in code, `boolean[]` represents the condition, not `Long.MIN_VALUE` or any finite `BigInteger`.

## 14. Time and Memory Complexity

Let `V=n` be the number of vertices, `E=m` the number of directed edges.

**Standard Bellman–Ford:** at most `V-1` passes, each scanning `E` edges, so:

~~~text
Time = O(V * E)
Extra space = O(V) for dist and parent,
              if edges are already provided.
~~~

Including input data, storing the edge list takes `O(E)`. For graphs without reachable negative cycles and favorably ordered edges, early stopping can cut actual passes, yet **does not change the worst-case upper bound** `O(VE)`.

**`-INF` detection and propagation step:** detection edge scan `O(E)`, then BFS/DFS on adjacency lists `O(V+E)`. Propagation needs outgoing adjacency lists `O(V+E)`, which can be built from `edges`.

**Witness construction step:** one relaxation pass on copies `O(E)` and `n` predecessor steps `O(V)`, plus cycle extraction `O(V)`. The total remains **`O(VE+V+E)`**, typically written `O(VE)` when `V` and `E` are large enough, plus input reading cost.

**Memory of the demo:**

- `O(V)` for `dist`, `parent`, `affected`, `probe`, `pred`, `queue`, and `witness`.
- `O(V+E)` for adjacency lists used in propagation.
- `O(E)` for the input edge list.

Because **`BigInteger`** is used, each addition and comparison also consumes resources proportional to bit length. Stating `O(VE)` typically assumes `O(1)` weight operations. With multi-bit `BigInteger` weights, arithmetic cost must be accounted for; in return, overflow and sentinel bugs are avoided.

### Comparison with Dijkstra

Dijkstra with a priority queue typically takes `O((V+E) log V)` time on sparse graphs with nonnegative weights, which can be significantly faster than Bellman–Ford. However, with negative edges, standard Dijkstra lacks a correctness guarantee.

If a graph has reachable negative cycles and `-INF` vertex classification is needed, Bellman–Ford provides a natural mechanism; Dijkstra is not designed for this case.

## 15. Comparison with BFS, DAG Shortest Path, SPFA, and Johnson

| Method | Supported Weights | Strengths | Limitations |
| --- | --- | --- | --- |
| BFS | Unweighted or all edges equal cost | `O(V+E)`, simple | Does not optimize arbitrary total weights |
| 0–1 BFS | Every edge has weight 0 or 1 | `O(V+E)` with deque | Not for negative weights or weights outside 0,1 |
| Dijkstra | Nonnegative weights | Efficient on sparse graphs | Not standardly usable for negative edges |
| Bellman–Ford | Positive, 0, and negative | Detects reachable negative cycles | `O(VE)` worst case |
| Shortest path on DAG | Negative edges allowed | Topo + relax `O(V+E)` | Valid only when graph is a DAG |
| SPFA | Negative edges allowed | Often improves practical runtime on some graphs | Has very slow worst cases; needs careful negative-cycle check |
| Johnson | Negative edges allowed if no negative cycles | Useful for multi-query / all-pairs on sparse graphs | Needs Bellman–Ford for potentials; inapplicable with negative cycles |

### Negative Edges Do Not Imply Negative Cycles

A DAG can contain many negative edges while **having no cycles at all**, so it has well-defined finite shortest distances on all reachable vertices. For DAGs, the **topological-order** shortest-path algorithm is usually faster than Bellman–Ford.

Bellman–Ford is the general tool when edges can be negative and the graph may contain cycles. Do not use it merely because “the graph is weighted” when weights are nonnegative and Dijkstra fits better.

### SPFA and Misconceptions About Complexity

SPFA uses a queue to relax only outgoing edges from recently improved vertices; many practical inputs run fast. However, there is no guarantee it is always fast; inputs exist where SPFA becomes very slow (degrading to an order equivalent to many relaxation passes). If using SPFA, negative-cycle detection must have a careful proof; simply counting enqueues is not always a valid proof across all implementation variants.

### Johnson Uses Bellman–Ford as Preprocessing

In Johnson's all-pairs shortest paths, a **super-source** is connected to every vertex with weight-0 edges, and Bellman–Ford runs to find potentials `h[v]`. If a negative cycle exists, valid reweighting for Dijkstra is impossible. If there is no negative cycle, reweighting `w'(u,v)=w(u,v)+h[u]-h[v]` makes all edges nonnegative; Dijkstra then runs from multiple sources.

This is a different application of Bellman–Ford and does not alter the `-INF` classification rules of the single-source problem.

## 16. Super-Source and Detecting Negative Cycles Anywhere

Single-source Bellman–Ford only detects negative cycles **reachable from the chosen source**. If a problem asks only “**does a negative cycle exist in any component of the graph?**”, running from one source can miss a cycle in another component.

A safe solution:

1. Create a new **super-source `S`**.
2. Add weight-0 edges from `S` to **every original vertex**.
3. Run Bellman–Ford on the extended graph with `V+1` vertices, source `S`.
4. Since every original vertex is reachable from `S`, any negative cycle in the original graph becomes reachable and will be detected.

An equivalent shortcut when only global negative-cycle existence is needed: initialize `dist[v]=0` for every vertex and run `V` relaxation passes. This is equivalent to having a super-source with weight-0 edges to every vertex without actually creating an extra vertex.

**Do not mix up the two questions:**

- From a specific `source s`, which vertices are `-INF`? You must seed only `source s`; negative cycles unreachable from `s` do not affect the result.
- Is there a negative cycle anywhere in the graph? Use super-source or its equivalent.

### Multiple Sources Where Some Hit Negative Cycles

If a problem gives a set of sources, all starting with initial cost 0, you can connect a super-source to each corresponding source. Then `-INF` vertices are those reachable from **at least one negative cycle reachable from some source in the set**.

If different sources have **different initial costs**, the edge weights from the super-source must reflect those costs; do not seed all with 0 if starting costs differ. With negative weights and multiple sources, a super-source unifies the model while preserving weight semantics.

## 17. Common Implementation Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Relaxing from an `INF` vertex | Nonexistent paths treated as valid | Check reachability before adding |
| Using an `INF` sentinel that is too small | Real paths exceeding `INF` treated as unreachable | `BigInteger`/`null`, or proven sentinel bounds |
| `long` addition overflow | Wrong comparison order and results | `BigInteger` or `Math.addExact` with handling |
| Confusing edge `u→v` with `v→u` | Computes on wrong graph orientation | Preserve directed edges |
| Running only one relaxation pass | Misses long paths or reversed edge lists | Up to `V-1` passes |
| Running `V` passes and printing finite numbers despite a cycle | Publishes tentative values as optimal | Detect/propagate `-INF` |
| Checking negative cycles in unreachable parts | False positive in single-source problems | Inspect only reachable `dist[u]` |
| Treating every negative edge as a negative cycle | Errors on DAGs with negative edges | Check pass `V` |
| Treating every reachable vertex as `-INF` when one cycle exists | Mislabels safe branches | Propagate only from reachable cycles |
| Marking only vertices directly relaxed in pass `V` | Misses further downstream vertices | BFS/DFS propagation along edge direction |
| Seeding only one cycle when multiple distinct cycles exist | May miss `-INF` regions | Scan all relaxable edges |
| Printing `parent` path when `target=-INF` | Returns non-optimal path | Classify status before restoring |
| Using `parent=-1` to mean unreachable | Confuses finite source with unreachable | Use `dist`/status |
| Reordering edges and expecting fixed `passes` count | Brittle false test failure | Check mathematical values, don't assume order |
| Using `BigInteger` yet forgetting unreachable check | Encounters `null`/spurious values | Use `null` guard |
| Unproven early stopping | Stops before new paths reach target | Stop only when an entire pass makes no change |
| Confusing walks with simple paths | Wrong `-INF` reasoning | Negative cycles must be repeatable in walks |
| Undirected graph with negative edge yet demanding finite shortest walk | Can traverse negative edge back and forth endlessly | Clarify model or edge conditions |
| Witness extraction not jumping `V` times via `parent` | Picks downstream vertex instead of cycle | Jump `V` times before collecting loop |
| Not validating `parentEdge` with parallel edges | Wrong witness total weight | Store relaxed edge ID |
| Confusing global vs single-source cycles | Misses disconnected cycles or false-alarms | Choose super-source appropriately per question |

**Most dangerous conceptual mistake:** “There are negative edges so Dijkstra cannot run, therefore Bellman–Ford always returns a number.” In fact, Bellman–Ford may discover that **no finite minimum exists** due to a reachable negative cycle. In that case the output must reflect **`-INF`** or report the error condition depending on problem requirements.

## 18. Property Testing and Independent Verification

### Testing on Graphs Without Reachable Negative Cycles

- `dist[source]=0` unless `source` itself is affected by `-INF`.
- Every finite reachable vertex has an actual path from `source` with total cost matching `dist[v]`.
- For every edge `u→v` where both vertices have finite distances and `u` is reachable, **`dist[v] ≤ dist[u] + w(u,v)`**. If `v` is affected, the finite inequality does not apply the same way.
- For vertices with valid `parent`, edge `parent[v]→v` must exist, and the reconstructed path is valid and properly oriented.
- A vertex with no path from `source` must have status `UNREACHABLE` and not be `affected`.
- Reordering `edges` may change `passes`/`parent`, yet never changes **status labels and shortest distances**.
- A DAG with negative weights must match an independent topological-relaxation shortest path.

### Testing Reachable Negative Cycles

- A graph with cycle `1→2→3→1` totaling `-3`; all vertices reachable from the cycle must be `-INF`.
- Reachable vertices **not** reachable from the cycle can remain `FINITE`.
- A cycle witness must be closed, every consecutive pair must be an actual directed edge, and for the chosen edges the total weight must be negative.
- For a reachable negative-weight self-loop, the witness can be `[v,v]`.
- Negative cycles in components disconnected from the source **do not** alter single-source results.
- When two reachable negative cycles lie on two branches, both downstream regions must be marked, even though the witness reports only one cycle.

### Standard Test Cases

| Data | Expected Result |
| --- | --- |
| 6-vertex graph from Section 5 | `[0,4,2,5,7,INF]` |
| 7-vertex graph with `-3` cycle from Section 6 | `[0,-INF,-INF,-INF,-INF,-INF,10]` |
| Reachable cycle `1→2→3→1` | A witness `[1,2,3,1]` |
| Graph with cycle `2↔3` unreachable from 0 | `[0,3,INF,INF,INF]` |
| Self-loop `1→1` weight `-1` reachable from 0 | `[0,-INF]` and witness `[1,1]` |
| Single vertex `s`, no edges | `[0]`, no cycle |
| Single vertex `s`, self-loop `w=0` | `[0]`, no negative cycle |
| Single vertex `s`, self-loop `w=-1` | `[-INF]`, cycle `[s,s]` |
| Graph with two parallel edges `u→v` | Relax each edge and pick smaller cost |
| Nonnegative edges only | Cross-check against Dijkstra |
| DAG with negative edges | Cross-check against topological shortest path |
| `n=0` or out-of-range `source` in demo API | Reject input |
| Edge with endpoint outside `[0,n)` | Reject input |
| Very large `long` weights over many edges | Sum does not overflow thanks to `BigInteger` |

### Floyd–Warshall Cross-Check on Small Graphs

For `V≤8`, all-pairs distances can be computed using Floyd–Warshall, using wide integers or `BigInteger` with explicit `INF` states. After relaxation, a vertex `k` with `distAll[k][k]<0` proves a negative cycle reachable from `k` and returning to `k`.

For source `s` and target `v`, `-INF` occurs when there exists `k` with:

~~~text
reachable(s,k)
AND distAll[k][k] < 0
AND reachable(k,v)
~~~

If no such `k` exists and `v` is reachable, the finite distance is compared against Bellman–Ford. If unreachable, both methods must agree on `INF`.

This is an **implementation-independent oracle** compared to `V-1`-pass relaxation and BFS `affected` marking; very effective for catching bugs that only mark one cycle or miss downstream vertices.

### Random Testing

Generate small graphs with weights in `[-5,5]`, including self-loops, parallel edges, and disconnected components. Run Bellman–Ford from each source and compare the three-state results against the Floyd–Warshall oracle. Separately validate finite paths by summing edge weights.

To avoid false alarms when multiple optimal paths exist, do not require `parent`/path to match **one** fixed sequence unless the problem specifies tie-breaking. Check edge orientation, total cost, and finiteness of the result.

## 19. Self-Practice Exercises

1. With edges `0→1 (4)`, `0→2 (5)`, `1→2 (-2)`, compute `dist` and `parent` after each relaxation. Explain why the path through 1 is shorter than the direct edge.
2. Reverse the edge order of the 6-vertex graph in Section 5. Count how many relaxation passes are needed; prove the final result is unchanged.
3. Write Bellman–Ford with **two `prev/next` arrays** per pass, prove `D_k` represents paths of at most `k` edges, and compare with the in-place version.
4. With `n=5` and chain `0→1→2→3→4`, order `edges` so information travels from 0 to 4 as slowly as possible. Why are up to `V-1` passes needed?
5. With cycle `1→2 (+2)`, `2→3 (+2)`, `3→1 (-7)`, compute total weight and explain precisely why costs to downstream vertices can decrease without bound.
6. Add edge `5→0` to the negative-cycle graph in Section 6. Explain why **source 0 also becomes `-INF`** once a path exists from the cycle back to 0.
7. Construct a graph with two reachable negative cycles on disconnected branches. Why can seeding only one relaxable edge miss the other affected region?
8. Using a graph with a negative cycle disconnected from the source, compare single-source Bellman–Ford with the super-source variant. How do the two questions differ in conclusion?
9. Write `pathTo` accepting only `FINITE` vertices; returning `[]` for `UNREACHABLE`, and throwing a clear error for `NEGATIVE_INFINITY`. Test all three cases.
10. Extend the API to print **vertex names** instead of IDs, using a name→ID map and reverse list. Preserve edge direction semantics.
11. Add `parentEdge` storage so a cycle witness can still verify a **negative total cost** when parallel edges have different weights.
12. Use `BigInteger` in Java to test multi-edge paths with weights near `Long.MAX_VALUE`. Compare against a `long` version without overflow checks.
13. Given an undirected graph and an edge of weight `-4`, describe the two equivalent arcs and explain why shortest-walk cost can become `-INF` for vertices reachable from that arc.
14. Use topological DAG shortest path as an oracle for Bellman–Ford on acyclic graphs with negative weights; analyze `O(V+E)` versus `O(VE)`.
15. Implement a correctness check: when a vertex is `FINITE`, the reconstructed path must have finitely many steps, all edges properly oriented, and total weight equal to `dist`.
16. Create a random test suite for `n≤8` comparing Bellman–Ford against Floyd–Warshall, including cases where a negative cycle affects only part of the graph.
17. Analyze the validity condition for early stopping. If a pass has no relaxations, can the next pass have a relaxation? Explain using an invariant.
18. From a cycle witness, find all vertices reachable along outgoing edges via BFS. Why may multiple seeds be needed to mark all `-INF` vertices when there are **multiple mutually disconnected negative cycles**?
19. Explain why Bellman–Ford is not “weighted BFS”, even though both scan edge lists and update path information.
20. Given a graph with positive, zero, and negative cycles, distinguish the effect of each cycle type on the existence of finite shortest paths from a source.

## 20. Application Checklist and Conclusion

Before selecting Bellman–Ford for a problem:

- Identify whether the graph is **directed or undirected**, edge semantics, and whether weights can be negative.
- Identify whether the problem asks for **single source**, multiple sources, or **negative cycle anywhere**.
- If there are negative edges and the graph is not a DAG, Bellman–Ford is the standard choice for single-source shortest paths.
- Initialize correctly: `source=0`, others unreachable; **never relax from `INF`**.
- Scan up to `V-1` passes; stop early only when an **entire pass** makes no updates.
- Check the **`V`-th pass** to detect reachable negative cycles if negative-cycle handling is required.
- If answering per vertex, **seed all still-relaxable edges and propagate `-INF`** along outgoing edges.
- For `FINITE` vertices, use `parent` to reconstruct an optimal path; for `-INF`, **never** pretend a finite minimum path exists.
- If using `long` and an `INF` sentinel, audit **overflow, signs, and weight range**; `BigInteger` and `null` can be used as in the teaching code.
- Distinguish **reachable negative cycles** from unreachable negative cycles, and **negative cycles** from isolated negative edges.
- Test negative cycles, self-loops, disconnected components, parallel edges, multiple cycles, affected source, and non-unique optimal paths.

**Conclusion:** Bellman–Ford relaxes all edges up to `V-1` passes to find shortest paths even with **negative weights**. One extra pass detects **negative cycles reachable from the source**; propagating from still-improving vertices accurately identifies all **`-INF`** vertices. For vertices unaffected by negative cycles, the algorithm still returns finite distances and builds a shortest path. The core is understanding relaxation, proving the `V-1`-edge bound, and **never conflating** unreachable, finite, and negative infinity.
