# Johnson's Algorithm and Reweighting

**Johnson's algorithm** solves the **all-pairs shortest paths (APSP)** problem on directed graphs, allowing **negative-weight** edges as long as the graph **contains no negative-weight cycles**. Johnson combines:

1. **Bellman–Ford** run once from a **virtual super-source** to compute **vertex potentials** \(h[v]\) and detect negative cycles.
2. **Reweighting** \(w'(u,v)=w(u,v)+h[u]-h[v]\) turning every edge **nonnegative** while **preserving the set of shortest paths** between every source–target pair.
3. **Dijkstra** run from each vertex on the reweighted graph to obtain APSP fast on **sparse graphs**.
4. **Restoring distances** via \(d(s,t)=d'(s,t)-h[s]+h[t]\).

The point is not “erasing minus signs to look pretty.” Johnson chooses a transformation backed by an **inequality proof and path invariance**, allowing Dijkstra to run without altering the optimal solutions of the original problem.

This lesson presents the mechanism, proofs, numerical trace, applicability conditions, complexity, and a **standalone Java 17+ program** supporting path reconstruction, negative-cycle detection, unreachable vertices, parallel edges, and self-loops.

## 1. The APSP Problem and Why Johnson Is Needed

Given a directed graph \(G=(V,E)\), each edge \(u\to v\) has weight \(w(u,v)\), which can be negative, zero, or positive. Path weight is the **sum of weights on its edges**. For every pair `s` and `t`, find:

\[
d(s,t)=\min_{\text{path }P:s\leadsto t}\ \sum_{e\in P}w(e).
\]

If `t` is unreachable from `s`, by convention \(d(s,t)=+\infty\). When `s=t`, the **empty path** sums to 0; if there is no negative cycle, the shortest value from `s` to `s` is 0.

### Why Not Run Dijkstra Directly When Negative Edges Exist?

Dijkstra relies on appended path segments having **nonnegative** weight, so a vertex with the smallest current distance can be safely finalized. Negative edges break that reasoning.

Example:

~~~text
s --(2)--> a
|          ^
|          |
+--(5)--> b --(-4)--> a
~~~

The direct path `s→a` costs 2, yet path `s→b→a` costs \(5-4=1\). A Dijkstra implementation **settling `a` too early** can conclude wrongly. Priority-queue variants that keep re-updating may still find the answer on some negative-edge graphs, yet they are **not** Dijkstra backed by the standard proof; do not substitute them arbitrarily for an algorithm that supports negative edges.

**Bellman–Ford** solves single-source even with negative edges (and detects negative cycles reachable from the source), yet running Bellman–Ford separately from every vertex can be very slow.

**Floyd–Warshall** solves APSP in \(O(V^3)\), suited when `V` is moderate or the graph is dense; it also supports negative weights without negative cycles when finite distances are desired.

**Johnson** is especially useful when `E` is significantly smaller than \(V^2\): pay Bellman–Ford's cost **once**, then leverage Dijkstra runs on edges that have become nonnegative.

### How Do Negative Cycles Change the Problem?

A cycle with negative total weight allows looping repeatedly to **decrease total weight without bound**. For pairs `s,t` that can reach the negative cycle and then reach `t`, **no finite shortest distance exists**; the infimum is \(-\infty\).

Standard Johnson **does not return a normal distance matrix** if the graph contains **any negative cycle**, even in a component unreachable from some source we happened to pick. The virtual super-source connects to **every vertex**, so Bellman–Ford detects negative cycles anywhere.

Never assign an arbitrary large negative number as the “distance” for a negative cycle; it does not have the same mathematical meaning as \(-\infty\).

## 2. Core Idea: Reweighting Without Changing Optimal Paths

Johnson assigns a number \(h[v]\), called a **potential**, to each vertex. For edge \(u\to v\), define:

\[
\boxed{w'(u,v)=w(u,v)+h[u]-h[v].}
\]

At first glance, weights change based on **edge endpoints**. Why can the total weight of one path still be compared against another?

Consider a path \(P:s=v_0\to v_1\to\cdots\to v_k=t\). Its new total weight is:

\[
\begin{aligned}
w'(P)
&=\sum_{i=0}^{k-1}\left(w(v_i,v_{i+1})+h[v_i]-h[v_{i+1}]\right)\\
&=w(P)+\underbrace{h[v_0]-h[v_1]+h[v_1]-\cdots-h[v_k]}_{\text{pairwise cancellation}}\\
&=\boxed{w(P)+h[s]-h[t].}
\end{aligned}
\]

This cancellation is called a **telescoping sum**. Every path from the same `s` to the same `t` has **the exact same constant \(h[s]-h[t]\)** added.

Therefore, for any two paths `P` and `Q` both from `s` to `t`:

\[
w(P)<w(Q)\quad\Longleftrightarrow\quad w'(P)<w'(Q).
\]

Likewise, two paths tied before reweighting remain tied afterward. **Relative ordering and the set of shortest paths are preserved**. This is the most important property of reweighting.

### Restoring Distances

If \(d'(s,t)\) is the shortest distance in the reweighted graph, then:

\[
d'(s,t)=d(s,t)+h[s]-h[t].
\]

Rearranging:

\[
\boxed{d(s,t)=d'(s,t)-h[s]+h[t].}
\]

Remember the signs of the two potentials:

- Reweighting an edge: **add `h` of the edge's tail, subtract `h` of its head**.
- Restoring a distance: **subtract `h` of the path's source, add `h` of its target**.

Using \(+h[s]-h[t]\) by mistake during **restoration** transforms distances wrongly even though Dijkstra inside is completely right.

If `t` is **unreachable** from `s`, reweighting **neither adds nor removes edges**, so `t` stays unreachable. Keep \(+\infty\) as “unreachable”; never add/subtract finite `h` values with an arbitrary sentinel.

## 3. Choosing Potentials `h` with Bellman–Ford

The reweighting formula works with Dijkstra only if all new weights are **nonnegative**:

\[
w'(u,v)=w(u,v)+h[u]-h[v]\ge0.
\]

Rearranging:

\[
\boxed{h[v]\le h[u]+w(u,v).}
\]

This is precisely the **triangle inequality** satisfied by shortest distances from a single source to every vertex in a graph **without negative cycles**.

Create a **virtual super-source** `q` and add edge \(q\to v\) of weight 0 for **every vertex `v`**. Run Bellman–Ford from `q`, and set:

\[
\boxed{h[v]=d_G(q,v).}
\]

Because `q` has an edge to every `v`, all `h[v]` are finite when there are no negative cycles. For every original edge \(u\to v\), going from `q` to `u` and then along `u→v` is a candidate path to `v`, hence:

\[
h[v]\le h[u]+w(u,v).
\]

Therefore:

\[
w'(u,v)=w(u,v)+h[u]-h[v]\ge0.
\]

**Thus two things are guaranteed simultaneously:**

1. Every edge of the new graph has nonnegative weight ⇒ Dijkstra applies.
2. Each `s→t` path shifts total weight only by a constant depending on `s,t` ⇒ optimal paths are unchanged.

### Super-Source Is a Potential-Computation Tool, Not a Query Source

Super-source `q` serves only **Bellman–Ford preprocessing**. When computing APSP, Johnson runs Dijkstra from **each original vertex of `G`**; it does not run Dijkstra from `q` and does not include `q` in the `V×V` result matrix.

Do not confuse `q` “reaching every vertex” with all pairs in the original graph reaching each other. Edges \(q\to v\) are used only for computing `h` and are excluded from the graph passed to Dijkstra.

## 4. Implementation Optimization: No Need to Actually Create Vertex `q`

Textbook descriptions often construct \(G'=(V\cup\{q\}, E\cup\{q\to v: v\in V\})\) and run Bellman–Ford from `q`. However, we can simulate the exact same result without **creating any extra vertex or edge**:

~~~text
for each vertex v:
    h[v] = 0

repeat up to V-1 passes:
    for each edge u -> v of weight w:
        if h[u] + w < h[v]:
            h[v] = h[u] + w

for each edge u -> v of weight w:
    if h[u] + w < h[v]:
        report negative-weight cycle
~~~

**Why is initializing all `h` to 0 valid?** With super-source `q`, each vertex `v` has a path `q→v` costing 0. Initializing `h[v]=0` is equivalent to having already relaxed all virtual edges `q→v` **right at the start**.

Afterward only original edges need scanning. Without negative cycles, every simple shortest path between two vertices of `G` has at most \(V-1\) original edges; hence \(V-1\) passes relaxing original edges suffice to obtain exact potentials. One extra check pass detects negative cycles.

**Both implementation choices are valid:**

- Create an actual `q`, running Bellman–Ford on \(V+1\) vertices and \(E+V\) edges.
- Omit `q`, initialize all `h[v]=0`, and relax original edges up to \(V-1\) passes, as in this lesson's Java code.

The second approach reduces auxiliary structures without **changing the proof** or negative-cycle detection condition.

### Early Stopping

If a pass scanning all edges makes no further updates to `h`, we can stop before \(V-1\) passes. Early stopping does not change the outcome, because all inequalities \(h[v]\le h[u]+w(u,v)\) already hold.

However, after the passes finish, **still check the negative-cycle condition** per the algorithm's contract. If any edge still lowers `h`, do not proceed to Dijkstra.

## 5. Complete Johnson Procedure

~~~text
JOHNSON(graph G with V vertices, directed weighted edges E):
    // Step 1: potentials, equivalent to a virtual super-source
    for v in V: h[v] = 0
    repeat at most V-1 times:
        changed = false
        for edge (u, v, w) in E:
            if h[u] + w < h[v]:
                h[v] = h[u] + w
                changed = true
        if not changed: break

    // Step 2: negative-cycle check
    for edge (u, v, w) in E:
        if h[u] + w < h[v]:
            report NEGATIVE_WEIGHT_CYCLE

    // Step 3: reweight every original edge
    for edge (u, v, w) in E:
        newWeight = w + h[u] - h[v]
        assert newWeight >= 0
        add edge (u, v, newWeight) to reweighted graph

    // Step 4: Dijkstra from every original vertex
    for source s in V:
        distPrime, predecessor = DIJKSTRA(reweightedGraph, s)
        for target t in V:
            if distPrime[t] is INF:
                dist[s][t] = INF
            else:
                dist[s][t] = distPrime[t] - h[s] + h[t]
        save predecessor for path reconstruction if needed

    return dist, predecessors, h
~~~

### Stage-by-Stage Invariants

**Bellman–Ford:** each relaxation pass keeps `h` as the cost of a path from the virtual super-source; after sufficient passes and the negative check, `h` satisfies the inequality for every edge.

**Reweighting:** all edges keep identical endpoints, changing only weights, so reachability is unchanged. Every new edge is nonnegative.

**Dijkstra:** on the new graph, `distPrime` distances are optimal with respect to new total weights. Predecessors are recorded when a relaxation decreases distance.

**Restoration:** `distPrime-h[source]+h[target]` recovers exact optimal values on the original graph.

Each step has its own contract. For instance, a program could run Dijkstra properly on reweighted edges yet return a wrong matrix by flipping signs during restoration.

## 6. Full Example: Five Vertices, Negative Edges Without Negative Cycles

Consider vertices `0..4` with directed edges:

| Edge `u→v` | `w(u,v)` |
|---|---:|
| 0 → 1 | 3 |
| 0 → 2 | 8 |
| 0 → 4 | -4 |
| 1 → 3 | 1 |
| 1 → 4 | 7 |
| 2 → 1 | 4 |
| 3 → 0 | 2 |
| 3 → 2 | -5 |
| 4 → 3 | 6 |

There are **two negative edges**, `0→4=-4` and `3→2=-5`. This **does not automatically mean a negative cycle**: a cycle's sum must be computed over **all** edges in that cycle. Bellman–Ford with the virtual super-source confirms this graph **contains no negative cycles**.

### Step 1 — Bellman–Ford Potentials

Result:

~~~text
Vertex:     0   1   2   3   4
h[v]:       0  -1  -5   0  -4
~~~

To see why `h` makes sense:

- `h[4]=-4` is reached from virtual edge `q→0` weight 0, then edge `0→4` weight -4.
- `h[2]=-5` is reached from `q→3` (0), then `3→2` (-5).
- `h[1]=-1` is reached from `q→3` (0), `3→2` (-5), `2→1` (+4), sum -1.
- `h[0]=0` and `h[3]=0` because direct virtual edges cost 0 and no path from `q` to these vertices is cheaper than 0.

When multiple paths exist from `q` to a vertex, `h` is the **minimum value** among all of them; not an arbitrarily chosen `h`.

### Step 2 — Reweight Every Edge

Apply `w' = w + h[u] - h[v]`:

| Edge | Original Weight `w` | Tail/Head Potentials | New Weight `w'` |
|---|---:|---|---:|
| 0→1 | 3 | 0, -1 | **4** |
| 0→2 | 8 | 0, -5 | **13** |
| 0→4 | -4 | 0, -4 | **0** |
| 1→3 | 1 | -1, 0 | **0** |
| 1→4 | 7 | -1, -4 | **10** |
| 2→1 | 4 | -5, -1 | **0** |
| 3→0 | 2 | 0, 0 | **2** |
| 3→2 | -5 | 0, -5 | **0** |
| 4→3 | 6 | -4, 0 | **2** |

All new weights are **nonnegative**, including the originally negative edges. The graph still has the exact five vertices and nine original edges; only weights changed.

### Step 3 — Dijkstra from Vertex 0

On the new graph, there is path:

~~~text
0 --(0)--> 4 --(2)--> 3 --(0)--> 2
~~~

The new total is \(d'(0,2)=0+2+0=2\). Restore:

\[
d(0,2)=d'(0,2)-h[0]+h[2]=2-0-5=\boxed{-3}.
\]

On the **original** graph, that same path sums to:

\[
w(0\to4\to3\to2)=-4+6-5=\boxed{-3}.
\]

Reweighting turned edges nonnegative yet **left the optimal path unchanged**. Dijkstra from 0 may record `parent[4]=0`, `parent[3]=4`, `parent[2]=3`; tracing back from 2 to 0 yields `[0,4,3,2]`.

### Step 4 — Original APSP Matrix

Running Dijkstra from all five vertices, then restoring, produces:

| Source \ Target | 0 | 1 | 2 | 3 | 4 |
|---:|---:|---:|---:|---:|---:|
| **0** | 0 | 1 | -3 | 2 | -4 |
| **1** | 3 | 0 | -4 | 1 | -1 |
| **2** | 7 | 4 | 0 | 5 | 3 |
| **3** | 2 | -1 | -5 | 0 | -2 |
| **4** | 8 | 5 | 1 | 6 | 0 |

This is the **original graph's distance matrix**, so it **contains negative numbers** even though each internal Dijkstra ran on a **nonnegative** graph. Johnson **does not make final distances nonnegative**; it only creates an equivalent nonnegative-edge problem for Dijkstra.

For instance `d(1,2)=-4` via `1→3` (+1), `3→2` (-5). Distance `d(2,0)=7` via `2→1` (+4), `1→3` (+1), `3→0` (+2).

## 7. Invariants and Correctness Proof

Johnson can be proven via three lemmas.

### Lemma 1 — Every Reweighted Edge Is Nonnegative

Bellman–Ford returns `h` satisfying:

\[
h[v]\le h[u]+w(u,v)\quad\forall(u,v)\in E
\]

when there are no negative cycles.

Hence:

\[
w'(u,v)=w(u,v)+h[u]-h[v]\ge0.
\]

The proof does not rely on most weights being positive; it applies to **every edge**, including originally negative and zero edges.

### Lemma 2 — Every Path from `s` to `t` Shifts by the Same Constant

For every path `P` from `s` to `t`:

\[
w'(P)=w(P)+h[s]-h[t].
\]

For two paths `P,Q` with the same endpoints, the difference is:

\[
w'(P)-w'(Q)=w(P)-w(Q).
\]

Every \(\le\), \(<\), \(=\) relation on total weight between paths sharing endpoints is preserved. Thus shortest paths of `G` are also shortest paths of reweighted `G'`, and vice versa.

**Important:** never compare paths **with different endpoint pairs** using only new weights and assume the same ordering as before; the offset constant depends on `s` and `t`.

### Lemma 3 — Dijkstra Finds Exact Distances on `G'`

By Lemma 1, all edges of `G'` have **nonnegative** weights. When Dijkstra is implemented correctly without overflow, it finds \(d'(s,t)\) for every target `t` from source `s`. For unreachable `t`, it returns **INF**.

By Lemma 2, \(d(s,t)=d'(s,t)-h[s]+h[t]\) is the exact original shortest distance. Running from all `s` produces the complete APSP matrix.

**Path corollary:** if Dijkstra records predecessor `parent_s[t]` when relaxing to a strictly better distance, backtracking still returns an **optimal path of `G`**. There is no need to re-solve paths on the original graph; optimal solution vertex/edge sequences are preserved under reweighting.

### Why Can't Negative Cycles Be “Fixed” by Potentials?

Consider a closed cycle \(C:v_0\to v_1\to\cdots\to v_0\). Its new weight is:

\[
w'(C)=w(C)+h[v_0]-h[v_0]=w(C).
\]

**Every cycle's sum is invariant** under reweighting. If a negative cycle exists, it stays negative under any transformation of the form `w+h[u]-h[v]`; one cannot turn **every edge** nonnegative with any finite `h` as Dijkstra requires. That is why Bellman–Ford must check and abort before reweighting.

## 8. Path Reconstruction in Johnson

If the problem only asks for the **distance matrix**, storing `parent` for every source is unnecessary. Yet if concrete paths must also be output, keep `parent[source][vertex]` during each Dijkstra run.

Relaxation rule on the reweighted graph:

~~~text
if dist[u] + newWeight(u,v) < dist[v]:
    dist[v] = dist[u] + newWeight(u,v)
    parent[v] = u
~~~

Reassign `parent` only when a **strictly better** distance is found, never arbitrarily on edges from processed vertices. If multiple shortest paths tie, the algorithm may return **any one** of them depending on edge order and tie rules.

Backtracking from target `t` up to source `s`:

~~~text
if distOriginal[s][t] is INF:
    return []                   // unreachable

path = []
v = t
while v != s:
    path.add(v)
    v = parent[s][v]
    if v invalid:
        report parent tree error

path.add(s)
reverse(path)
return path
~~~

The path from source to itself is represented as `[source]` with total weight 0 when no negative cycle exists. When unreachable, return the empty list `[]`.

### Can the Parent Tree Built on Reweighted Edges Be Used on the Original Graph?

**Yes**, because vertex and edge sets **do not change** during reweighting. Dijkstra merely compares paths using transformed numbers; Lemma 2 states that optimal paths **between the same `s,t`** remain optimal on the original graph.

What not to do: use **`dist'` as original `dist`** when printing path lengths, or recompute `parent` by comparing original weights without updating distances consistently.

## 9. Java 17+: Johnson APSP, Paths, and Negative-Cycle Rejection

The program below uses an **edge list** for Bellman–Ford and **adjacency lists** for Dijkstra.

Deliberate design choices:

- Uses `record Edge(int from,int to,long weight)` to represent **directed arcs**; parallel edges between the same vertex pair are allowed.
- Does not create an actual super-source; initializing `h[v]=0` for all `v` is equivalent to weight-0 edges from a super-source.
- Uses `Math.addExact`/`Math.subtractExact` to **detect overflow** instead of letting `long` overflow silently and corrupt bounds/paths.
- Uses `Long` **`null`** to denote **unreachable**, avoiding `Long.MAX_VALUE` as a sentinel that could collide with valid very large distances.
- Dijkstra uses `PriorityQueue`, allowing multiple records per vertex (*lazy decrease-key*) and skipping stale records on pop.
- Stores `predecessor` per source to reconstruct optimal paths; updates only on strict improvement.
- If Bellman–Ford still has a relaxable edge after the passes, throws `IllegalArgumentException` with message **`negative-weight cycle`**.
- Every input edge is validated for indices in `0..V-1`. `V=0` produces an empty matrix.

Save as **JohnsonReweightingDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.PriorityQueue;

public class JohnsonReweightingDemo {
    record Edge(int from, int to, long weight) {}
    record State(int vertex, long distance) {}
    record OneSource(Long[] distance, int[] parent) {}
    record Result(long[] potential, Long[][] distance, int[][] parent) {}

    static Result johnson(int vertices, List<Edge> edges) {
        Objects.requireNonNull(edges, "edges");
        if (vertices < 0) {
            throw new IllegalArgumentException("negative vertex count");
        }
        for (Edge e : edges) {
            if (e == null || e.from() < 0 || e.from() >= vertices
                    || e.to() < 0 || e.to() >= vertices) {
                throw new IllegalArgumentException("invalid directed edge");
            }
        }

        // Bellman-Ford from a virtual super-source:
        // h[v]=0 represents its zero-weight edge to every v.
        long[] h = new long[vertices];
        for (int pass = 0; pass < vertices - 1; pass++) {
            boolean changed = false;
            for (Edge e : edges) {
                long candidate = Math.addExact(h[e.from()], e.weight());
                if (candidate < h[e.to()]) {
                    h[e.to()] = candidate;
                    changed = true;
                }
            }
            if (!changed) {
                break;
            }
        }

        // Any further relaxation proves a negative-weight cycle.
        for (Edge e : edges) {
            long candidate = Math.addExact(h[e.from()], e.weight());
            if (candidate < h[e.to()]) {
                throw new IllegalArgumentException("negative-weight cycle");
            }
        }

        // Reweight the SAME directed edges; do not add super-source.
        List<List<Edge>> nonnegative = new ArrayList<>();
        for (int v = 0; v < vertices; v++) {
            nonnegative.add(new ArrayList<>());
        }
        for (Edge e : edges) {
            long adjusted = Math.subtractExact(
                Math.addExact(e.weight(), h[e.from()]), h[e.to()]
            );
            if (adjusted < 0) {
                throw new IllegalStateException("negative reweighted edge");
            }
            nonnegative.get(e.from()).add(
                new Edge(e.from(), e.to(), adjusted)
            );
        }

        Long[][] resultDistance = new Long[vertices][vertices];
        int[][] resultParent = new int[vertices][vertices];

        for (int source = 0; source < vertices; source++) {
            OneSource out = dijkstra(nonnegative, source);
            resultParent[source] = out.parent();
            for (int target = 0; target < vertices; target++) {
                Long reweightedDistance = out.distance()[target];
                if (reweightedDistance == null) {
                    resultDistance[source][target] = null;
                    continue;
                }

                // d(s,t) = d'(s,t) - h[s] + h[t].
                long restored = Math.addExact(
                    Math.subtractExact(reweightedDistance, h[source]),
                    h[target]
                );
                resultDistance[source][target] = restored;
            }
        }
        return new Result(h.clone(), resultDistance, resultParent);
    }

    private static OneSource dijkstra(
        List<List<Edge>> graph, int source
    ) {
        int n = graph.size();
        Long[] distance = new Long[n];
        int[] parent = new int[n];
        Arrays.fill(parent, -1);

        PriorityQueue<State> pq = new PriorityQueue<>(
            Comparator.comparingLong(State::distance)
                      .thenComparingInt(State::vertex)
        );
        distance[source] = 0L;
        pq.add(new State(source, 0L));

        while (!pq.isEmpty()) {
            State cur = pq.poll();
            int u = cur.vertex();

            // Ignore an outdated heap entry after a better route.
            if (distance[u] == null
                    || cur.distance() != distance[u]) {
                continue;
            }

            for (Edge e : graph.get(u)) {
                long candidate = Math.addExact(
                    cur.distance(), e.weight()
                );
                if (distance[e.to()] == null
                        || candidate < distance[e.to()]) {
                    distance[e.to()] = candidate;
                    parent[e.to()] = u;
                    pq.add(new State(e.to(), candidate));
                }
            }
        }
        return new OneSource(distance, parent);
    }

    static List<Integer> restorePath(
        Result result, int source, int target
    ) {
        Objects.requireNonNull(result, "result");
        int n = result.distance().length;
        if (source < 0 || source >= n
                || target < 0 || target >= n) {
            throw new IllegalArgumentException("invalid path endpoint");
        }
        if (result.distance()[source][target] == null) {
            return List.of();
        }

        List<Integer> backwards = new ArrayList<>();
        int v = target;
        for (int count = 0; count < n && v != -1; count++) {
            backwards.add(v);
            if (v == source) {
                break;
            }
            v = result.parent()[source][v];
        }

        if (backwards.isEmpty()
                || backwards.get(backwards.size() - 1) != source) {
            throw new IllegalStateException("invalid predecessor chain");
        }
        Collections.reverse(backwards);
        return List.copyOf(backwards);
    }

    private static String showDistances(Long[] row) {
        List<String> fields = new ArrayList<>();
        for (Long value : row) {
            fields.add(value == null ? "INF" : value.toString());
        }
        return fields.toString();
    }

    public static void main(String[] args) {
        List<Edge> edges = List.of(
            new Edge(0, 1, 3),
            new Edge(0, 2, 8),
            new Edge(0, 4, -4),
            new Edge(1, 3, 1),
            new Edge(1, 4, 7),
            new Edge(2, 1, 4),
            new Edge(3, 0, 2),
            new Edge(3, 2, -5),
            new Edge(4, 3, 6)
        );

        Result all = johnson(5, edges);
        System.out.println("Potentials: "
            + Arrays.toString(all.potential()));
        System.out.println("All-pairs original distances:");
        for (int source = 0; source < 5; source++) {
            System.out.println("from " + source + ": "
                + showDistances(all.distance()[source]));
        }
        System.out.println("Shortest path 0 -> 2: "
            + restorePath(all, 0, 2));
        System.out.println("Distance 0 -> 2: "
            + all.distance()[0][2]);
        System.out.println("Self path 3 -> 3: "
            + restorePath(all, 3, 3));

        Result isolated = johnson(3, List.of(new Edge(0, 1, 2)));
        System.out.println("Unreachable 0 -> 2: "
            + showDistances(new Long[] {isolated.distance()[0][2]}));
        System.out.println("Unreachable path 0 -> 2: "
            + restorePath(isolated, 0, 2));

        Result parallel = johnson(3, List.of(
            new Edge(0, 1, 5), new Edge(0, 1, 2),
            new Edge(1, 2, -1), new Edge(2, 2, 0)
        ));
        System.out.println("Parallel/self-loop 0 -> 2: "
            + parallel.distance()[0][2]);
        System.out.println("Empty graph vertices: "
            + johnson(0, List.of()).distance().length);

        try {
            johnson(3, List.of(
                new Edge(0, 1, 1),
                new Edge(1, 2, -3),
                new Edge(2, 0, 1)
            ));
        } catch (IllegalArgumentException ex) {
            System.out.println("Negative cycle rejected: "
                + ex.getMessage());
        }
    }
}
~~~

Compile and run with **JDK 17 or later**:

~~~bash
javac JohnsonReweightingDemo.java
java JohnsonReweightingDemo
~~~

**Exact stdout for the sample data:**

~~~text
Potentials: [0, -1, -5, 0, -4]
All-pairs original distances:
from 0: [0, 1, -3, 2, -4]
from 1: [3, 0, -4, 1, -1]
from 2: [7, 4, 0, 5, 3]
from 3: [2, -1, -5, 0, -2]
from 4: [8, 5, 1, 6, 0]
Shortest path 0 -> 2: [0, 4, 3, 2]
Distance 0 -> 2: -3
Self path 3 -> 3: [3]
Unreachable 0 -> 2: [INF]
Unreachable path 0 -> 2: []
Parallel/self-loop 0 -> 2: 1
Empty graph vertices: 0
Negative cycle rejected: negative-weight cycle
~~~

### Reading the Code and Matching Against the Formulas

**Virtual Bellman–Ford.** `new long[vertices]` initializes all `h=0`. Scans each edge to relax \(h[v]\) via \(h[u]+w\), up to \(V-1\) passes; checks one more pass before building the new graph. If a negative cycle is detected, **no Dijkstra**.

**Reweighting.** `Math.addExact(w,h[from])` followed by `Math.subtractExact(...,h[to])` is literally \(w+h[u]-h[v]\). Checking `adjusted<0` asserts **correctness of Bellman–Ford/potentials** without overflow.

**Priority queue.** `State(vertex,distance)` records a snapshot at heap insertion time. If a better path is found later, the heap still holds the old record, yet `if (cur.distance()!=distance[u]) continue` skips it safely. Inserting into the heap only on **strictly smaller** distance avoids infinite loops from 0-edges.

**Paths.** `parent[v]=u` is assigned only when relaxation lowers distance. After Johnson, the parent tree from `s` describes shortest paths in **original total weight**, even though parents were found on the reweighted graph.

**Unreachable.** `Long` `null` represents `INF`. This avoids ambiguity with a finite distance equal to `Long.MAX_VALUE`, and performs no arithmetic on `INF`.

**Large sums.** `Math.addExact` and `Math.subtractExact` can throw `ArithmeticException` if an **intermediate step** exceeds `long` range, even if under some mathematical rearrangement the final value fits. This is a **safe design choice**: never return wrong distances due to overflow. For huge ranges needing exact representation, use `BigInteger` or define input weight limits before running the algorithm.

**Record results and arrays.** `record Result` does not make `Long[][]` and `int[][]` arrays immutable. The demo reads data after returning; in a public library, defend with deep copies or read-only query methods if callers might mutate arrays.

## 10. Negative-Edge Variant: Why Is Dijkstra Inside Still Correct?

A frequent question: “Johnson runs Bellman–Ford only once, so how can it solve shortest paths from every source when the graph has negative edges?”

Because Bellman–Ford **does not compute APSP directly**. It computes a **global potential vector `h`** satisfying the inequality for **every original edge**, independent of source `s`:

\[
w(u,v)+h[u]-h[v]\ge0\quad\forall(u,v).
\]

Once every new edge is nonnegative, Dijkstra can run **from any `s`** on **the same graph `G'`**. Every source reuses the computed `h`; Bellman–Ford need not run again.

The restoration formula **varies by source and target**:

\[
d(s,t)=d'(s,t)-h[s]+h[t],
\]

yet **no new `h` needs computing**. This is where Johnson saves work on sparse graphs compared to running Bellman–Ford from each source.

### What If `h` Is Not Unique?

Multiple distinct potential assignments can make all \(w'\) nonnegative. Johnson chooses `h` from super-source distances because it is **easy to construct and prove**.

If we add the same constant `c` to **every** `h[v]`, we get:

\[
w+h[u]+c-(h[v]+c)=w+h[u]-h[v].
\]

New weights are **unchanged**. Thus absolute `h` values need not carry standalone meaning; **potential differences between endpoints** govern reweighting.

### What If the Graph Is Disconnected?

The virtual super-source has weight-0 edges to every vertex, so Bellman–Ford still computes `h` across all components. Yet Johnson **adds no edges connecting original vertices** when constructing `G'` for Dijkstra. Hence:

- Vertices unreachable from `s` in `G` remain **unreachable in `G'`**.
- The matrix can have many `INF` entries.
- A negative cycle in any component is still caught before Dijkstra runs.

One-way directed graphs are handled faithfully; never add reverse arcs automatically.

## 11. Time and Memory Complexity Analysis

Let \(V=|V|\), \(E=|E|\). Use an **edge list** for Bellman–Ford and **adjacency lists** for Dijkstra.

### Bellman–Ford Phase

Initializing `h` takes `O(V)`. Each pass scans `E` edges; at most \(V-1\) passes, plus one check pass. Thus:

\[
T_{BF}=O(VE+V).
\]

If constructing a real super-source with \(V+1\) vertices and \(E+V\) edges, the general bound is \(O(V(E+V))\). Virtual `h=0` initialization avoids scanning `V` virtual edges in every pass, yet **does not alter the fundamental** Bellman–Ford cost over original edges.

### Reweighting Phase

Each edge is reweighted and inserted into an adjacency list once, besides `O(V)` to initialize lists:

\[
T_{\text{reweight}}=O(V+E).
\]

### `V` Dijkstra Runs Phase

One Dijkstra run with adjacency lists and a binary heap has the common bound:

\[
O((V+E)\log V)
\]

(for \(V\ge2\), interpreting \(\log V\) to avoid 0 on tiny graphs). A lazy heap may hold multiple entries per vertex, yet successful relaxations are bounded by edge inspections; the `\log V` bound still applies asymptotically for simple/sparse graphs, or use \(\log(V+E)\) to reflect heap size explicitly in multigraphs with many parallel edges.

Running from all `V` vertices:

\[
T_{\text{Dijkstra all}}=O\big(V(V+E)\log V\big)
\]

in standard binary-heap notation.

Overall:

\[
\boxed{T_{\text{Johnson}}=
O\big(VE+V(V+E)\log V\big)}
\]

(including `O(V^2)` to construct the output matrix if all pairs are stored; it is already absorbed by \(V(V+E)\log V\) for large enough `V`).

If the graph is sparse with \(E=O(V)\), time is commonly simplified to:

\[
O(V^2\log V)
\]

for binary heaps. With a heap supporting better theoretical `decrease-key`, one can achieve \(O(VE+V^2\log V)\) using a Fibonacci heap; however, do not quote that figure for Java's `PriorityQueue` because `PriorityQueue` **does not support direct `decrease-key`**.

### Memory

- Original graph, edge/adjacency lists, and reweighted graph: **O(V+E)**.
- `h`, temporary Dijkstra arrays, heap, and predecessors for **one source**: `O(V+E)` in the typical lazy-heap bound.
- Storing **all distances**: **`O(V²)`** matrix.
- Storing **all predecessors** to reconstruct every pair: an extra **`O(V²)`** matrix.

Thus the Java program uses **`O(V²+V+E)`** total memory. When only one source is needed or rows are streamed out, storing all predecessors can be avoided or distance rows streamed to save memory; yet if the contract requires returning the entire APSP matrix, output alone takes `O(V²)`.

### Comparison with Other Algorithms

| Algorithm | Negative Edges? | Negative Cycles | Typical Complexity | When to Consider |
|---|---|---|---|---|
| BFS from each source | Cannot handle varying weights | Unsuitable | `O(V(V+E))` | Unweighted graphs |
| Dijkstra from each source | **No negative edges** | Inapplicable | `O(V(V+E)log V)` with heap | Nonnegative graphs |
| Bellman–Ford from each source | Yes | Detects negative cycles **reachable per source** | `O(V²E)` typical bound | Negative-weight support / witnesses |
| Floyd–Warshall | Yes | Can detect via negative diagonal | **`O(V³)`**, `O(V²)` memory | Small `V`, dense graphs |
| Johnson | Yes, **no negative cycles** | Whole-graph check via super-source | **`O(VE+V(V+E)log V)`** | APSP on sparse graphs with negative edges |

Choose an algorithm by **objective, graph representation, `V`/`E`, weight signs, and path-reconstruction needs**, not merely a generic “fastest” label.

## 12. Correctness with Parallel Edges, Self-Loops, and Isolated Vertices

### Parallel Edges

If two edges both go from `u` to `v` with differing weights, both must be kept or redundant edges removed via a proven optimization step.

Example:

~~~text
0 -> 1 (5)
0 -> 1 (2)
1 -> 2 (-1)
~~~

The best path `0→1→2` uses **edge `0→1` weight 2**, totaling \(2-1=1\). The Java code keeps both edges in the list; Dijkstra picks the edge yielding better distance.

Merging parallel edges by **minimum weight** before Bellman–Ford preserves shortest vertex-to-vertex distances for total-weight paths, yet if the application needs **edge IDs**, route counts, or distinct multi-edge paths, merging may be inappropriate.

### Self-Loops

An edge \(u\to u\) has new weight:

\[
w'(u,u)=w(u,u)+h[u]-h[u]=w(u,u).
\]

- A **negative** self-loop is a length-1 negative cycle ⇒ Johnson must reject.
- A **0** self-loop brings no benefit in lowering distances; it will not loop Dijkstra infinitely if updates occur only on **strictly smaller** distance.
- A **positive** self-loop likewise helps nothing toward shortest paths from `u` to `u` when the empty path costs 0.

### Isolated Vertices

A vertex with no incoming/outgoing edges is still counted in `V`. Virtual Bellman–Ford gives `h=0` at that vertex, Dijkstra from it reaches only itself at distance 0, and other pairs remain unreachable. Never treat `INF` as 0 or use the empty path between two distinct vertices.

### Zero-Sum Cycles

Cycles summing to 0 **are allowed**. They do not reduce distances by repeating; Johnson can still make all edges nonnegative, and Dijkstra handles 0-edges. A 0-cycle can create multiple paths of equal total weight (if repeated-edge walks are allowed), yet we can still store one optimal **simple path** via predecessors by updating only when distance strictly decreases.

## 13. Arithmetic Reliability and `long` Limits

In weighted path problems, **overflow can break correctness** even when the algorithm's formulas are exact.

For instance, `h[u]+w` in Bellman–Ford can exceed `long` range. If Java wraps silently, a large positive value can turn negative and cause **false negative-cycle reports** or bogus negative reweighted edges.

Likewise, `w+h[u]-h[v]` can have intermediate steps exceeding range, and `d'-h[s]+h[t]` also needs sufficient range.

The sample code uses **`Math.addExact` and `Math.subtractExact`**. If an intermediate arithmetic step cannot be represented in `long`, it throws `ArithmeticException` instead of silently returning wrong data.

This **does not mean Java `long` is always sufficient**; designers must know input limits. If weights, vertex counts, and path sums can exceed 64 bits, a **`BigInteger`** solution or problem-specific range enforcement may be necessary.

### Never Mix `INF` with Real Numbers

Some implementations use `INF=Long.MAX_VALUE/4` and clamp results at `INF` to lower overflow risk. That is easy to code yet **can lose valid finite distances exceeding the sentinel**, unless there is a proven bound on the maximum valid path cost.

In the Java example, `Long[] distance` uses **`null`** for unreachable vertices. This is not mandatory, yet clearly separates **no path** from **a very long path**. When printing tables, `null` renders as `INF`.

### Negative Cycles and Negative Distances Differ

- **Negative edges:** completely possible in valid Johnson graphs.
- **Negative shortest distances:** completely normal when the graph has no negative cycles.
- **Negative cycles:** deprive some pairs of finite shortest solutions and force standard Johnson to reject.

Never write “if `dist<0` then error,” because the standard example validly has distances `-5` and `-4`.

## 14. Common Implementation Mistakes

1. **Running Dijkstra directly on negative weights**, without a proven reweighting transformation.
2. **Running Bellman–Ford from just one arbitrary original vertex**, missing negative cycles in other components. Johnson needs a super-source to **all vertices**.
3. **Adding super-source edges into the graph passed to Dijkstra**, accidentally creating new reachability among original vertices.
4. **Wrong reweighting sign:** using `w-h[u]+h[v]` instead of `w+h[u]-h[v]`.
5. **Wrong restoration sign:** using `d'+h[s]-h[t]` instead of `d'-h[s]+h[t]`.
6. **Skipping the negative-cycle check** after Bellman–Ford and continuing into Dijkstra, even though `h` fails the condition.
7. **Thinking Johnson can eliminate a negative cycle** via reweighting, whereas cycle sums are invariant.
8. **Assuming nonnegative `d'` implies nonnegative original `d`**, and printing `dist'` directly as the answer.
9. **Not marking `INF` separately** and adding/subtracting `h` with a sentinel, causing overflow or fake distances.
10. **Dropping isolated vertices** by building adjacency lists only for vertices appearing in edges.
11. **Ignoring edge orientation**, accidentally adding reverse arcs.
12. **Reordering edges or merging parallel edges** when the problem needs edge IDs or all distinct paths.
13. **Using Dijkstra with a min-heap without skipping stale entries**, wasting work, or using wrong update criteria leading to inconsistent `parent`s.
14. **Relaxing on equality and always replacing `parent`**, potentially creating hard-to-trace predecessor chains on weight-0 cycles.
15. **Forgetting `source→source`**, seeing `parent[source]=-1` and treating it as unreachable.
16. **Backtracking `parent` for unreachable vertices**, indexing `-1` or entering loops.
17. **Changing `h` per source without matching `graph'`**, whereas Johnson uses one global `h`.
18. **Not proving all `w'≥0`**, especially when writing heuristic potentials instead of Bellman–Ford.
19. **Using `double` and losing rounding precision** when integer weights and exact results are required.
20. **Using silently overflowing `long`** during Bellman–Ford, reweighting, or restoration.
21. **Calling Johnson `O(VE)` total**, forgetting the `V` Dijkstra runs.
22. **Claiming \(O(V^2\log V)\) for every graph**, when that is the simplified form for **sparse graphs** with `E=O(V)`.
23. **Not distinguishing negative cycles from negative self-loops**, letting `V=1` cases fail unnoticed.
24. **Keeping distance results yet forgetting predecessors** when the specification asks to output routes.
25. **Comparing new weights of paths with differing sources/targets** and assuming original ordering, forgetting distinct shift constants.
26. **Assuming Java `record` makes arrays immutable**, whereas accessors return mutable arrays.
27. **Failing to budget `O(V²)` memory for the APSP matrix**, even when the original graph is very sparse.

## 15. Procedure for Solving an APSP Problem with Johnson

1. Identify whether the graph is **directed or undirected**, vertex range, `E`, weights, duplicate edges, self-loops, and isolated vertices.
2. Check whether the problem needs **all pairs** or just a single source. If single source with negative edges, Bellman–Ford may suffice without Johnson.
3. Determine **negative-cycle conditions**: Johnson returns finite APSP only when no negative cycle exists anywhere.
4. Create a virtual super-source with weight-0 edges to every vertex or **initialize `h[v]=0`** and relax original edges.
5. Run Bellman–Ford for the right number of passes and **check an extra pass** to detect negative cycles.
6. Only after confirming validity, compute \(w'=w+h[u]-h[v]\) for **each edge in its true direction**.
7. Verify all \(w'\ge0\) as an invariant assertion.
8. Build adjacency lists for `G'`, without adding `q` or virtual edges connecting original vertices.
9. Run Dijkstra from every `s`; use a priority queue and stale-entry skipping.
10. If concrete paths are needed, maintain `parent[s][t]` during relaxations.
11. For every reachable `t`, restore `d(s,t)=d'(s,t)-h[s]+h[t]`; for unreachable `t`, keep `INF`.
12. If paths are needed, trace `parent` backward from `target` to `source` and reverse; confirm every edge exists.
13. Verify no overflow; if inputs are huge, use appropriate numeric representations.
14. On small graphs, **cross-check against Floyd–Warshall or per-source Bellman–Ford** as an oracle for the APSP matrix.
15. Test acyclic negative edges, disconnected graphs, parallel edges, 0/negative self-loops, tied paths, and empty graphs.
16. Benchmark for large `V/E`, mindful of sparse/dense `E`, Dijkstra iterations, and `V²` memory.

## 16. Self-Check Exercises

**Exercise 1 — Formula.** Edge `2→3` has weight -5, potentials `h[2]=-5` and `h[3]=0`. What is the reweighted edge?

*Answer:* \(w'=-5+(-5)-0=-10\), **invalid** with those potentials. In the standard example, the weight `-5` edge is **`3→2`**, meaning `h[3]=0`, `h[2]=-5`, giving \(w'= -5+0-(-5)=0\). This highlights that **edge direction and the order of `h[u],h[v]` determine signs**; if potentials produce a negative edge, they are not valid Bellman–Ford potentials for that graph.

**Exercise 2 — Restoration.** Dijkstra on the new graph gives `d'(0,2)=2`, `h[0]=0`, `h[2]=-5`. What is the original distance?

*Answer:* \(2-h[0]+h[2]=2-0-5=\boxed{-3}\).

**Exercise 3 — Path.** If vertex sequence `0→4→3→2` has original weights `-4,+6,-5`, what is the original sum?

*Answer:* **-3**. After reweighting, edges become `0,+2,0` summing to 2, corresponding to adding `h[0]-h[2]=5`.

**Exercise 4 — Super-source.** Why does Johnson add a super-source `q` with weight-0 edges to every vertex?

*Answer:* So every vertex is **reachable from `q`**, letting Bellman–Ford compute finite `h` across the whole graph and detect **negative cycles in every component**.

**Exercise 5 — Omitting actual `q`.** Initializing all `h[v]=0` and relaxing original edges corresponds to what operation on the graph with `q`?

*Answer:* It corresponds to **pre-relaxing all virtual edges `q→v` of weight 0** at the start. Without negative cycles, up to `V-1` passes relaxing original edges then suffice.

**Exercise 6 — Negative cycle.** If a graph has cycle `0→1` weight 1, `1→2` weight -3, `2→0` weight 1, does Johnson return a finite matrix?

*Answer:* **No**. Cycle total is \(1-3+1=-1\), negative; Bellman–Ford from the super-source detects it and the algorithm rejects.

**Exercise 7 — Negative edges.** Can a graph with edge -4 yet no negative cycles use Johnson?

*Answer:* **Yes**. Negative edges are what Johnson is built for; only **negative-sum cycles** prevent computing full finite APSP via the standard method.

**Exercise 8 — Parallel edges.** With two edges `0→1` of weights 5 and 2, plus edge `1→2` of weight -1, what is the best sum `0→2`?

*Answer:* **1**, using edge `0→1` weight 2 and edge `1→2` weight -1.

**Exercise 9 — `INF`.** If `t` is unreachable from `s` before reweighting, can it become reachable after reweighting and running Dijkstra?

*Answer:* **No**. Reweighting only changes numbers on edges without adding new edges between original vertices; the result must remain **INF**.

**Exercise 10 — Preserving optimal paths.** Why do two paths `P,Q` sharing `s,t` keep the same total-weight order after reweighting?

*Answer:* Both receive the exact same constant \(h[s]-h[t]\); the difference \(w(P)-w(Q)\) is unchanged.

**Exercise 11 — Cycles.** Does reweighting change the total weight of a cycle?

*Answer:* **No.** The start and end vertices of a cycle coincide, so potentials cancel out as `h[v]-h[v]=0`.

**Exercise 12 — Memory.** Why can returning the full APSP matrix still consume substantial memory even on sparse graphs?

*Answer:* Because the `V×V` matrix has **`V²` cells**; if keeping `parent` for all pairs, another `V×V` matrix is required.

**Exercise 13 — Algorithm selection.** A graph has nonnegative weights and only single-source shortest paths are needed; must Johnson be run?

*Answer:* **No.** Single-source Dijkstra is the direct choice. Johnson is primarily useful for **APSP** on sparse graphs that may have negative edges.

**Exercise 14 — Complexity.** Why doesn't Johnson with binary heaps take only `O(VE)`?

*Answer:* `O(VE)` is the Bellman–Ford portion in typical bounds; there are also **`V` Dijkstra runs**, each costing around `O((V+E)log V)`.

**Exercise 15 — Arithmetic.** If `h[u]+w` exceeds `long` bounds, can we trust Java's overflowed result and proceed?

*Answer:* **No.** Overflow can flip signs and break the proof. The code uses `Math.addExact` to error; for huge ranges, wider exact arithmetic is required.

**Exercise 16 — Dijkstra and tied paths.** If multiple paths from `s` to `t` share the same optimal total weight, must Johnson return all of them?

*Answer:* **No** if only distances or one path is needed. Reweighting preserves all tied paths; predecessors from one Dijkstra run usually store **one path** depending on relaxation/tie order.

**Summary:** Johnson solves **APSP on directed graphs that may contain negative edges yet no negative cycles**. Bellman–Ford from a virtual super-source produces potentials `h` satisfying \(h[v]\le h[u]+w(u,v)\). Thus reweighting \(w'(u,v)=w(u,v)+h[u]-h[v]\) creates **nonnegative** edges, while every `s→t` path shifts by the same constant \(h[s]-h[t]\), leaving **shortest paths unchanged**. Running Dijkstra from every source on the new graph, then restoring \(d(s,t)=d'(s,t)-h[s]+h[t]\), preserves `INF` for unreachable vertices and rejects graphs with negative cycles.
