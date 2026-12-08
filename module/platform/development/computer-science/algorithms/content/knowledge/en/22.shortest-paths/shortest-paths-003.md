# Dijkstra's Algorithm and the Nonnegative Weight Assumption

## Learning Objectives

**Dijkstra's algorithm** solves the **single-source shortest paths** problem on graphs with **nonnegative** edge weights. The algorithm uses **edge relaxation** and a **greedy** choice: repeatedly take an unsettled vertex with the smallest tentative distance, confirm that distance as optimal, and try improving subsequent vertices.

The assumption **`w(u,v)≥0`** is the key requirement for the **correctness proof**, not an implementation detail. A weight of **0 is allowed**, but with **negative** weights, Dijkstra permanently settling vertices can produce wrong answers even when there are no negative cycles.

After this lesson, you will:

1. State precisely `dist[v]`, shortest distance, valid paths, unreachable vertices, and the role of `parent[v]`.
2. Explain the **relax rule `dist[v] > dist[u]+w(u,v)`** and the meaning of tentative distances.
3. Prove the invariant: **every settled vertex has the exact distance** when all edges are nonnegative.
4. Distinguish **vertices inserted into the heap** from **settled vertices**; handle stale entries in `PriorityQueue`.
5. Implement in Java 17+ with `long`, an `INF` sentinel, weight validation, path reconstruction, and exact output.
6. Analyze time and memory using arrays, adjacency lists, and heaps with or without `decrease-key`.
7. Understand negative-edge counterexamples, zero-weight edges, equal-cost paths, directed graphs, parallel edges, self-loops, and disconnected graphs.
8. Choose properly among **BFS**, **0–1 BFS**, **Dijkstra**, **Bellman–Ford**, and shortest paths on a **DAG**.
9. Build tests using an independent oracle and avoid common bugs involving heaps, marking, edge direction, overflow, and backtracking.

---

## 1. The Shortest-Path Problem

Given a graph `G=(V,E)`; each edge `(u,v)∈E` has weight `w(u,v)`. A path from source `s` to target `t` is a sequence of vertices:

\[
s=v_0\to v_1\to\cdots\to v_k=t
\]

where every consecutive edge exists. The cost of path `P` is the sum of edge weights:

\[
\operatorname{cost}(P)=\sum_{i=0}^{k-1}w(v_i,v_{i+1}).
\]

**Shortest distance**:

\[
\delta(s,v)=\min_{P:s\leadsto v}\operatorname{cost}(P).
\]

If there is no path from `s` to `v`, by convention `\delta(s,v)=+\infty`. The path from `s` to `s` itself uses zero edges and costs 0; in the nonnegative weight domain, `\delta(s,s)=0`.

Dijkstra takes a source `s` and computes `\delta(s,v)` for **every vertex reachable from s**; unreachable vertices retain distance `INF`. If `parent[]` is stored, we can trace back **an actual shortest path**, not just a number.

### 1.1. Directed and Undirected Graphs

In a **directed graph**, an edge `u→v` does not automatically imply `v→u`. If the problem has one-way roads, direction must be preserved; adding reverse edges yourself creates invalid paths.

In an **undirected graph**, an edge `{u,v}` with weight `c` is typically added to adjacency lists as two entries:

```text
u -> v (c)
v -> u (c)
```

Dijkstra applies to both types provided **all edge weights under consideration are nonnegative**.

### 1.2. Nonnegative, Not Strictly Positive

The condition is:

\[
\boxed{w(u,v)\ge0}
\]

rather than `w(u,v)>0`. An edge of weight **0 is valid**; it can represent a free transition. Never use `0` to mean “no edge” if the problem allows cost-0 edges. With adjacency lists, only **edges that actually exist** are stored, so no special value is needed for missing edges.

### 1.3. Dijkstra Is Not BFS

**BFS** optimizes the number of **edges** on a path in an unweighted graph, whereas Dijkstra optimizes **total weight**. Example:

```text
0 -> 1 (cost 100)
0 -> 2 (cost 1)
2 -> 1 (cost 1)
```

BFS may find the direct one-edge path `0→1`; Dijkstra finds `0→2→1` with total cost **2**, smaller than 100. When all edges share the same positive cost, minimizing edge count and total cost are equivalent; in general, they are not.

---

## 2. Running Example: Seven Vertices

Directed graph with edges:

| Edge | Weight |
| --- | ---: |
| `0→1` | 4 |
| `0→2` | 1 |
| `1→3` | 1 |
| `1→4` | 7 |
| `2→1` | 2 |
| `2→3` | 7 |
| `3→4` | 3 |
| `4→5` | **0** |

Vertex 6 is unreachable from 0.

A direct path from 0 to 1 costs 4, yet path:

```text
0 -> 2 -> 1
1 + 2 = 3
```

is cheaper. To reach 5, a shortest path is:

```text
0 -> 2 -> 1 -> 3 -> 4 -> 5
1 + 2 + 1 + 3 + 0 = 7
```

Exact results from source 0:

| Vertex `v` | Shortest Distance | A Shortest Path |
| ---: | ---: | --- |
| 0 | 0 | `[0]` |
| 1 | 3 | `[0,2,1]` |
| 2 | 1 | `[0,2]` |
| 3 | 4 | `[0,2,1,3]` |
| 4 | 7 | `[0,2,1,3,4]` |
| 5 | 7 | `[0,2,1,3,4,5]` |
| 6 | INF | No path |

We will compare these values against a complete Java 17 program in Section 9.

---

## 3. Greedy Idea: Tentative Distances and Settled Vertices

Dijkstra maintains two kinds of information:

- **`dist[v]`:** best cost of a path **found so far** from `s` to `v`, initially `INF`.
- **`settled[v]`:** whether vertex `v` has been finalized with its optimal distance.

Initialization:

\[
dist[s]=0,\qquad dist[v]=INF\quad(v\ne s).
\]

Then:

1. Select an unsettled vertex `u` with minimum `dist[u]`.
2. **Settle `u`**, meaning `dist[u]=\delta(s,u)` from this point onward.
3. Inspect each edge `u→v`; if going through `u` yields a better path, update `dist[v]`.
4. Repeat until no unsettled vertex has a finite label.

### 3.1. Relaxation — Edge Relaxation

For edge `u→v` of weight `w`, try:

\[
candidate=dist[u]+w(u,v).
\]

If:

\[
candidate<dist[v],
\]

then:

\[
dist[v]\leftarrow candidate,\qquad parent[v]\leftarrow u.
\]

For example, `0→1` is initially discovered with `dist[1]=4`. When processing vertex 2 with `dist[2]=1`, edge `2→1` of weight 2 gives:

\[
candidate=1+2=3<4.
\]

Hence `dist[1]=3` and `parent[1]=2`.

If `candidate==dist[v]`, we can **keep the old `parent`** when only one shortest path is needed. To pick the path with fewest edges among equal-cost paths or the lexicographically smallest path, additional secondary criteria must be designed and the update rule proven.

### 3.2. Finite `dist` Is an Upper Bound on True Distance

At each update, `dist[v]` equals the cost of **an already discovered path**. Therefore:

\[
dist[v]\ge\delta(s,v).
\]

This is an **upper bound** on the true shortest distance (when finite), not an arbitrary guess or lower bound. During execution, `dist` can only **decrease** as better new paths are discovered, while labels of settled vertices never change again.

### 3.3. Why Can the Minimum Vertex Be Settled?

If all edges have nonnegative weights, appending edges to a path cannot make its total cost **decrease**. Therefore, when `u` currently has the smallest label among unsettled vertices, it is impossible to find a cheaper path to `u` by going through another unsettled vertex with a larger label and continuing along nonnegative edges.

This argument will be proven by induction in Section 7. It **ceases to hold** if a later edge has negative weight.

### 3.4. Do Not Settle When Pushing into the Queue

Suppose:

```text
0 -> 1 (4)
0 -> 2 (1)
2 -> 1 (2)
```

If code sees edge `0→1` and immediately sets `visited[1]=true`, disallowing further updates, it returns 4 instead of 3. A vertex should only be **settled when popped validly with the smallest label**, not when first inserted into the queue.

Distinguish:

- **Discovered / queued:** a path to the vertex is known; its label can still decrease.
- **Settled / finalized:** its label is proven equal to the shortest distance and will never change again.

---

## 4. Dijkstra with a Priority Queue (`PriorityQueue`)

Instead of scanning `V` vertices for the minimum label at each step, we can use a **min-heap**. In Java:

```java
PriorityQueue<State> pq = new PriorityQueue<>(
        Comparator.comparingLong(State::distance));
```

Each `State` holds a **vertex** and **the distance value at push time**.

### 4.1. Why Store a Snapshot of Distance?

An error-prone approach:

```java
PriorityQueue<Integer> pq = new PriorityQueue<>(
        (a, b) -> Long.compare(dist[a], dist[b]));
```

If vertices are already in the queue and external `dist[]` changes, Java's heap structure **does not automatically reposition** the corresponding elements. A comparator reading a mutable key causes the heap ordering to become inconsistent.

A common, easily verified solution:

- Push `new State(v,newDistance)` whenever `dist[v]` improves.
- Leave old `State` entries in the heap and **skip them when popped**.

### 4.2. Stale Entries

Suppose the queue contains:

```text
(vertex=1, distance=4)    // discovered via 0 -> 1
(vertex=1, distance=3)    // after finding 0 -> 2 -> 1
```

While `dist[1]=3`, entry `(1,4)` is **stale**.

Rule:

```java
State state = pq.poll();
int u = state.vertex();
long d = state.distance();

if (d != dist[u] || settled[u]) {
    continue;
}
settled[u] = true;
```

Set `settled[u]=true` **after** the check condition. Thus an outdated entry can never settle a vertex with a stale label.

### 4.3. Is `decrease-key` Required?

In some heaps that support decreasing keys, you can keep exactly one key per vertex and call `decreaseKey(v,newValue)`. Java's standard `PriorityQueue` lacks such a convenient, efficient indexed `decrease-key` operation.

The **lazy duplicates** version simply `offer`s a new entry upon improvement and `continue`s upon seeing a stale entry. It is simple and usually fast enough for shortest-path problems.

### 4.4. Zero Weights and Tied Keys

A weight-0 edge can produce `candidate=dist[u]` for a neighbor. The priority queue can hold multiple vertices with equal labels; labels need not be **strictly increasing**, only **nondecreasing** across validly settled entries.

If two `State`s have equal `distance`, Java `PriorityQueue` makes no promise to pop by increasing vertex index or insertion order. This **never corrupts distances** in the nonnegative domain; it can affect `parent` selection among multiple optimal paths.

---

## 5. Execution Trace on the Seven-Vertex Dataset

Before starting:

```text
dist   = [0, INF, INF, INF, INF, INF, INF]
parent = [-1,-1,-1,-1,-1,-1,-1]
pq     = [(0,0)]
```

In the trace, queue entries are written as `(vertex,distance)`.

### Step 1: Settle Vertex 0

Edges `0→1` of weight 4 and `0→2` of weight 1:

```text
dist   = [0, 4, 1, INF, INF, INF, INF]
parent = [-1,0,0,-1,-1,-1,-1]
pq contains (1,4) and (2,1)
```

### Step 2: Settle Vertex 2

Smallest entry `(2,1)` is polled. Two outgoing edges:

- `2→1` weight 2: `1+2=3<4` → `dist[1]=3`, `parent[1]=2`.
- `2→3` weight 7: `1+7=8` → `dist[3]=8`, `parent[3]=2`.

```text
dist = [0, 3, 1, 8, INF, INF, INF]

pq contains:
(1,3) currently valid
(1,4) stale
(3,8) currently valid
```

### Step 3: Settle Vertex 1

Poll valid entry `(1,3)`:

- `1→3`: `3+1=4<8` → `dist[3]=4` and `parent[3]=1`.
- `1→4`: `3+7=10` → `dist[4]=10` and `parent[4]=1`.

```text
dist = [0, 3, 1, 4, 10, INF, INF]
```

Now the queue holds old and new entries, where `(1,4)` is stale and `(3,4)` is valid. Two entries with key 4 may be polled in heap-dependent order; the stale check skips `1:4` without affecting the result.

### Step 4: Settle Vertex 3

With `dist[3]=4`, edge `3→4` weight 3 gives `candidate=7<10`. Update `dist[4]=7`, `parent[4]=3`. Stale entry `(4,10)` remains in the heap and is skipped later.

### Step 5: Settle Vertices 4 and 5

Vertex 4 has `dist[4]=7`. Edge `4→5` of weight **0** gives:

\[
candidate=7+0=7.
\]

So `dist[5]=7`, `parent[5]=4`. Vertex 5 is then settled with label 7, having no outgoing edges to relax.

Vertex 6 is never pushed into the heap because no path reaches it from 0.

### Result

```text
dist   = [0, 3, 1, 4, 7, 7, INF]
parent = [-1,2,0,1,3,4,-1]
```

The path to 5 is reconstructed backward:

```text
5 <- 4 <- 3 <- 1 <- 2 <- 0
```

Reversing gives:

```text
0 -> 2 -> 1 -> 3 -> 4 -> 5
cost = 1 + 2 + 1 + 3 + 0 = 7
```

**Do not add `INF` to a weight** to generate candidates. An `INF` vertex has no path from the source yet, so there is no valid path segment to extend; the code only relaxes from a vertex popped from the heap with a finite label.

---

## 6. Standard Pseudocode

```text
DIJKSTRA(graph, s):
    require: 0 <= s < V
             every edge u->v has w >= 0

    dist[0..V-1] = INF
    parent[0..V-1] = -1
    settled[0..V-1] = false

    dist[s] = 0
    pq.push((distance=0, vertex=s))

    while pq is not empty:
        (du, u) = pq.popMin()

        if du != dist[u] or settled[u]:
            continue

        settled[u] = true

        for each edge (u,v,w):
            if settled[v]:
                continue

            candidate = dist[u] + w
            // Addition must be safe in the arithmetic domain.

            if candidate < dist[v]:
                dist[v] = candidate
                parent[v] = u
                pq.push((candidate,v))

    return (dist,parent)
```

With nonnegative weights and safe addition, each vertex is settled at most once. Stale entries may still be popped, but they do not re-expand an already finalized vertex.

### 6.1. Why Not Mark `visited` on Relaxation?

The first relaxation only discovers **one path** to `v`. A cheaper path may still appear later. Hence `settled[v]` cannot be turned on yet. Turning it on too early can cause the algorithm to return a value larger than optimal even on a nonnegative graph.

### 6.2. When Can We Stop Early?

If only the distance to a single target `t` is needed, we can stop **after `t` is popped from the queue via a valid entry and settled**. Do not stop when `t` is first pushed: a better path may be found before `t`'s turn to be settled.

If the queue becomes empty without `t` being settled, `t` is unreachable from the source.

---

## 7. Proof That Dijkstra Is Correct When All Weights Are Nonnegative

### 7.1. Invariant A: Every Finite Label Corresponds to an Actual Path

Initially `dist[s]=0` is the empty path from `s` to `s`. Other `INF` vertices have no known path yet.

If `dist[u]` is the cost of an actual path to `u`, updating `dist[v]=dist[u]+w(u,v)` uses the real edge `u→v` to form an actual path to `v`. Therefore every finite label is `≥` the true distance:

\[
dist[v]\ge\delta(s,v).
\]

This guarantees the algorithm cannot fabricate a value “cheaper than all real paths” when addition and inputs are valid.

### 7.2. Invariant B: Every Settled Vertex Is Optimal

Let `S` be the set of settled vertices. Claim:

\[
\forall u\in S,\quad dist[u]=\delta(s,u).
\]

**Base case:** source `s` has `dist[s]=0`, which is also the true distance because every cycle has nonnegative total weight. It is settled first.

**Inductive step:** assume every vertex in `S` is already exact. Let `u` be the unsettled vertex with the smallest finite label, chosen to be settled. Suppose there were a path `P` from `s` to `u` cheaper than `dist[u]`:

\[
\operatorname{cost}(P)=\delta(s,u)<dist[u].
\]

Along path `P`, take the **first unsettled** vertex `x`. Let `y` be the vertex immediately before `x`, so `y` is settled. When `y` was processed, the algorithm examined edge `y→x`. Since `dist[y]` is exact and no greater than the cost of `P`'s prefix to `y`:

\[
dist[x]\le dist[y]+w(y,x)
\le\operatorname{cost}(P_{s\to x}).
\]

The segment from `x` to `u` has **nonnegative** total weight, so:

\[
\operatorname{cost}(P_{s\to x})
\le\operatorname{cost}(P)
=\delta(s,u).
\]

Combining these:

\[
dist[x]\le\delta(s,u)<dist[u].
\]

Yet `x` is still unsettled, contradicting that `u` is the **unsettled vertex with the smallest label**. Hence no cheaper `P` can exist; therefore:

\[
\boxed{dist[u]=\delta(s,u).}
\]

That is why the greedy choice is always safe with nonnegative weights.

### 7.3. Where Is the Nonnegativity Assumption Used?

The crucial step is:

\[
\operatorname{cost}(P_{s\to x})
\le\operatorname{cost}(P_{s\to u}).
\]

If the portion from `x` to `u` has **negative weight**, the total path cost to `u` can be **lower** than the prefix cost to `x`. Then the chain of inequalities breaks; settling `u` can no longer be concluded safe.

### 7.4. Termination and Unreachability

Each vertex is settled at most once, and each edge is relaxed when its tail is settled. The number of finite label updates is finite, so finitely many `State` entries are pushed into the queue.

If a vertex is reachable yet still `INF` when the queue empties, on a path from `s` to it there must be an edge from a reached vertex to an unlabeled vertex. When processing the earlier vertex, Dijkstra examined that edge—a contradiction. Thus vertices remaining `INF` are genuinely unreachable.

---

## 8. Counterexample with Negative Weights

Consider the directed graph:

```text
0 -> 1 (  2)
0 -> 2 (  5)
2 -> 1 (-10)
1 -> 3 (  1)
```

The cheapest path to 1 is:

\[
0\to2\to1,\qquad 5-10=-5.
\]

The cheapest path to 3 is:

\[
0\to2\to1\to3,\qquad 5-10+1=-4.
\]

Yet Dijkstra with the **permanent settling** rule:

1. From 0, gets `dist[1]=2`, `dist[2]=5`.
2. Settles 1 first because 2 is smaller than 5; updates `dist[3]=3`.
3. May settle 3 with value 3 before processing 2.
4. When processing 2, edge `2→1` gives candidate `5-10=-5`, yet **1 is already settled**.
5. Skipping updates to settled vertices leaves the results to 1 and 3 as 2 and 3, **wrong** compared to −5 and −4.

This graph **has no negative cycle**. A single negative edge suffices to break standard Dijkstra's correctness.

### 8.1. Why Does Some “Dijkstra” Code Still Fix Negative Edges?

If you remove `settled[]` and allow a vertex to be re-inserted into the queue upon improvement, some graphs with negative edges and no negative cycles may still yield the right answer. However, that is no longer the **greedy label-setting** algorithm proven in Section 7; performance and termination must be analyzed under an appropriate label-correcting algorithm.

If there is a **reachable negative cycle**, path costs can decrease infinitely by looping; an algorithm that keeps pushing decreasing labels may not terminate. Never rely on luck (“the code passed a few tests”) to use Dijkstra when the input allows negative edges.

### 8.2. Weight 0 Does Not Break the Proof

With a weight-0 edge, the appended segment **does not decrease** the existing cost; it can leave it equal. The claim only needs “nonnegative”, not “strictly positive”. Thus Dijkstra handles 0-edges and 0-cost cycles correctly, provided code avoids futile updates on equal labels.

### 8.3. What Should Be Used Instead?

If the graph has **negative edges**, consider **Bellman–Ford** for single-source shortest paths and reachable negative-cycle detection, or the **topological-order algorithm on a DAG** if the graph is acyclic. Not every problem with negative weights needs an `O(VE)` algorithm: DAG structure allows faster processing.

---

## 9. Complete Java 17+: `PriorityQueue` and Backtracking

The example uses:

- `List<List<Edge>>`: directed adjacency lists.
- `Edge(to,weight)`: edge with nonnegative `long` weight.
- `State(vertex,distance)`: **immutable** heap entry, enabling stale skipping.
- `Result(dist,parent)`: distances and parent vertices on a shortest path.
- `settled[]`: settled only when polling a valid entry.
- `INF=Long.MAX_VALUE/4`, plus checking a safe weight range to avoid overflow/sentinel collisions.
- Vertex 6 unreachable and edge `4→5` having weight **0**.

Save the file as **`DijkstraNonnegativeDemo.java`**.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.PriorityQueue;

public class DijkstraNonnegativeDemo {

    private static final long INF = Long.MAX_VALUE / 4;

    public record Edge(int to, long weight) {
    }

    public record State(int vertex, long distance) {
    }

    public record Result(long[] dist, int[] parent) {
    }

    private static List<List<Edge>> createGraph(int n) {
        if (n < 0) {
            throw new IllegalArgumentException("negative n");
        }

        List<List<Edge>> graph = new ArrayList<>();
        for (int i = 0; i < n; i++) {
            graph.add(new ArrayList<>());
        }
        return graph;
    }

    private static void addEdge(
            List<List<Edge>> graph,
            int from, int to, long weight) {
        graph.get(from).add(new Edge(to, weight));
    }

    public static Result dijkstra(
            List<List<Edge>> graph, int source) {

        Objects.requireNonNull(graph, "graph");
        int n = graph.size();

        if (source < 0 || source >= n) {
            throw new IllegalArgumentException(
                    "source must be a graph vertex");
        }

        // Reserve INF for unreachable vertices. Bounding each
        // edge ensures that every simple-path cost and every
        // one-edge extension remain strictly below INF.
        long maxEdgeExclusive = INF / (n + 1L);

        for (int u = 0; u < n; u++) {
            List<Edge> edges =
                    Objects.requireNonNull(
                            graph.get(u), "null adjacency list");

            for (Edge e : edges) {
                if (e == null
                        || e.to() < 0 || e.to() >= n
                        || e.weight() < 0
                        || e.weight() >= maxEdgeExclusive) {
                    throw new IllegalArgumentException(
                            "invalid edge or unsupported weight");
                }
            }
        }

        long[] dist = new long[n];
        Arrays.fill(dist, INF);

        int[] parent = new int[n];
        Arrays.fill(parent, -1);

        boolean[] settled = new boolean[n];

        PriorityQueue<State> pq = new PriorityQueue<>(
                Comparator.comparingLong(State::distance));

        dist[source] = 0;
        pq.offer(new State(source, 0));

        while (!pq.isEmpty()) {
            State entry = pq.poll();
            int u = entry.vertex();
            long du = entry.distance();

            if (du != dist[u] || settled[u]) {
                continue; // Old entry or already finalized.
            }

            settled[u] = true;

            for (Edge edge : graph.get(u)) {
                int v = edge.to();
                if (settled[v]) {
                    continue;
                }

                long candidate = du + edge.weight();

                if (candidate < dist[v]) {
                    dist[v] = candidate;
                    parent[v] = u;
                    pq.offer(new State(v, candidate));
                }
            }
        }

        return new Result(dist, parent);
    }

    public static List<Integer> pathTo(
            Result result, int source, int target) {

        Objects.requireNonNull(result, "result");

        int n = result.dist().length;
        if (source < 0 || source >= n
                || target < 0 || target >= n) {
            throw new IllegalArgumentException(
                    "source or target out of range");
        }

        if (result.dist()[target] == INF) {
            return List.of();
        }

        List<Integer> reversed = new ArrayList<>();

        for (int at = target; at != -1;
                at = result.parent()[at]) {
            reversed.add(at);
            if (at == source) {
                break;
            }
        }

        if (reversed.get(reversed.size() - 1) != source) {
            throw new IllegalStateException(
                    "parent chain does not reach source");
        }

        Collections.reverse(reversed);
        return reversed;
    }

    public static void main(String[] args) {
        List<List<Edge>> graph = createGraph(7);

        addEdge(graph, 0, 1, 4);
        addEdge(graph, 0, 2, 1);
        addEdge(graph, 1, 3, 1);
        addEdge(graph, 1, 4, 7);
        addEdge(graph, 2, 1, 2);
        addEdge(graph, 2, 3, 7);
        addEdge(graph, 3, 4, 3);
        addEdge(graph, 4, 5, 0); // Zero is a valid edge.
        // Vertex 6 is unreachable.

        int source = 0;
        Result result = dijkstra(graph, source);

        for (int v = 0; v < graph.size(); v++) {
            String distance = result.dist()[v] == INF
                    ? "INF"
                    : Long.toString(result.dist()[v]);

            System.out.println(
                    "to " + v + ": " + distance
                            + ", path " + pathTo(result, source, v));
        }

        List<List<Edge>> negative = createGraph(3);
        addEdge(negative, 0, 1, 2);
        addEdge(negative, 0, 2, 5);
        addEdge(negative, 2, 1, -10);

        boolean rejected = false;
        try {
            dijkstra(negative, 0);
        } catch (IllegalArgumentException ex) {
            rejected = true;
        }
        System.out.println("Negative edge rejected: " + rejected);

        List<List<Edge>> singleGraph = createGraph(1);
        Result single = dijkstra(singleGraph, 0);
        System.out.println(
                "Single vertex: " + single.dist()[0]
                        + ", path " + pathTo(single, 0, 0));

        boolean emptyRejected = false;
        try {
            dijkstra(createGraph(0), 0);
        } catch (IllegalArgumentException ex) {
            emptyRejected = true;
        }
        System.out.println(
                "Empty source rejected: " + emptyRejected);
    }
}
```

Compile and run on **JDK 17+**:

```bash
javac DijkstraNonnegativeDemo.java
java DijkstraNonnegativeDemo
```

**Exact standard output:**

```text
to 0: 0, path [0]
to 1: 3, path [0, 2, 1]
to 2: 1, path [0, 2]
to 3: 4, path [0, 2, 1, 3]
to 4: 7, path [0, 2, 1, 3, 4]
to 5: 7, path [0, 2, 1, 3, 4, 5]
to 6: INF, path []
Negative edge rejected: true
Single vertex: 0, path [0]
Empty source rejected: true
```

### 9.1. Why Does the Code Match the Algorithm?

- `PriorityQueue` compares **immutable `State.distance`**, not mutable external `dist[]`.
- When a cheaper path is found, the code inserts **a new `State` entry** into the queue; old entries are automatically skipped via `du != dist[u]`.
- `settled[u]` is turned on **after** polling a valid entry, not upon first discovering `u`.
- Only relaxes toward unsettled `v`; this is sound by Dijkstra's proof with nonnegative weights.
- `parent[v]` is modified only when `candidate` is **strictly smaller**, preserving a valid parent chain even with zero-weight cycles.
- Negative edges are rejected by contract rather than running and potentially returning wrong distances.

### 9.2. Why Use `long` and the Weight Bound?

The code uses:

```java
private static final long INF = Long.MAX_VALUE / 4;
long maxEdgeExclusive = INF / (n + 1L);
```

Every valid edge must satisfy:

\[
0\le w<INF/(n+1).
\]

A **simple** path has at most `n−1` edges. During relaxation, extending a settled optimal path by **one** edge produces a candidate within the bound of `n` edge weights; thus every computed candidate lies **strictly below `INF`**, does not overflow `long`, and cannot be confused with the sentinel.

This is an **arithmetic limitation of the demonstration program**, not a requirement of Dijkstra's theory. For larger weights, a practical library should check overflow with `Math.addExact`, use separate reachability instead of a sentinel that could collide with real costs, or use `BigInteger` when sums can exceed 64 bits.

### 9.3. Why No Infinite Loop with Weight-0 Edges?

Because updates only occur when `candidate<dist[v]`, a cost-0 loop only generates candidates **equal** to the existing label, producing no spurious improvements. Each vertex is settled once and stale entries are skipped.

### 9.4. Properties of `Result`

`pathTo(result,source,target)` returns:

- `[source]` if `target` is `source`.
- A shortest path if `target` is reachable.
- `[]` if `target` is unreachable.

The function expects `source` to be the exact source used when computing `result`. Java 17 records **do not deep-copy** arrays; callers should not mutate `result.dist()` or `result.parent()` after execution if accurate backtracking is desired. An API requiring full immutability should make defensive copies.

### 9.5. Boundary Cases `n=0`, `n=1`

With one vertex and no edges, the distance from 0 to 0 is 0 and the path is `[0]`. With a 0-vertex graph, there is no valid source; the code **rejects** calling `dijkstra(empty,0)` instead of accessing a zero-length array.

---

## 10. Time and Memory Analysis

Let `V` be the number of vertices and `E` the number of edge entries in the adjacency list. For undirected graphs stored bidirectionally, the total edge entries is `2E` under undirected edge-counting conventions, which does not change the `O(V+E)` order.

### 10.1. Array-Scan Min-Selection Version

If each step scans all `V` unsettled vertices for the smallest label:

- At most `V` min selections, each scanning `V` vertices → `O(V²)`.
- Relaxing `E` edges in total → `O(E)`.

Hence:

\[
T=O(V^2+E).
\]

With an **adjacency matrix**, every slot in a row must be inspected to find edges, so the total is typically `O(V²)`. This approach is simple and can rival heaps when `V` is small or the graph is very dense.

### 10.2. Binary Heap with `decrease-key`

If using a priority queue supporting efficient vertex key updates, the familiar time bound is:

\[
O((V+E)\log V)
\]

for `V≥2` with appropriate heap operations. Heap memory is `O(V)` excluding adjacency lists.

### 10.3. Java `PriorityQueue` with the Lazy Approach

Each edge is examined when its tail vertex is settled, at most once in this algorithm; each successful relaxation pushes one `State`. Hence total `State` entries created is `O(E+1)` and the heap can hold `O(E)` entries.

Each `offer/poll` on a heap of size up to `O(E+1)` takes `O(\log(E+1))`. Total time, including input validation and list traversal:

\[
O(V+E+(E+1)\log(E+1)),
\]

commonly written concisely as:

\[
\boxed{O((V+E)\log(V+E)).}
\]

For simple graphs with `E≤O(V²)`, this expression simplifies to `O((V+E)\log V)`. With heavy multigraphs, `\log(E+1)` reflects the heap size more accurately.

Auxiliary memory:

- `dist[]`, `parent[]`, `settled[]`: `O(V)`.
- `PriorityQueue` holding `State`s, up to `O(E)`.
- Thus `O(V+E)` auxiliary memory, excluding input adjacency lists.

### 10.4. Large Weights

Asymptotic bounds typically assume constant-cost numeric addition/comparison. In Java, `long` is a 64-bit integer; if total weight can exceed its representable range, overflow must be handled. The program above enforces an edge range contract to keep additions safe.

---

## 11. Edge Cases and Essential Properties

### 11.1. Zero-Weight Edges

Dijkstra is **correct** with 0-edges. For instance, `dist[u]=5`, edge `u→v` has weight 0, and `dist[v]=INF`: relaxation sets `dist[v]=5`. Do not skip an edge because `weight==0`.

### 11.2. Parallel Edges

Two edges in the same direction `0→1` may have weights 10 and 3. Dijkstra checks both and keeps distance 3. Deduplicating edges is not mandatory, though if deduplicating in a cost-only problem, keep the cheapest edge rather than adding weights.

### 11.3. Self-Loops and Zero-Weight Cycles

A self-loop `u→u` of weight 0 does not improve any label. A cycle of total weight 0 can create multiple equal-cost walks, yet since the code only updates when **strictly smaller**, there is no infinite relaxation loop. Negative self-loops are forbidden and constitute a negative cycle.

### 11.4. Multiple Tied Shortest Paths

Two paths both totaling 7 are equally optimal. Dijkstra only guarantees the **distance** and one valid reconstructed path. For the fewest-edges path among tied costs, store edge counts or design a lexicographic criterion. To count all optimal paths, clarify whether counting **walks** or **simple paths**: zero-cycles can yield infinitely many equal-cost walks.

### 11.5. Disconnected Graphs

Vertices unreachable from `s` stay `INF`. This is the exact answer for **single-source shortest paths**; do not launch fresh DFS/Dijkstra runs from remaining vertices just to force every vertex to have a finite value.

### 11.6. Negative Edges in Components Unreachable from `s`

Mathematically, a negative edge unreachable from `s` does not affect paths from `s`. However, the sample program **validates all graph edges** and rejects the entire input if it encounters a negative edge anywhere, keeping Dijkstra's application contract clear and easy to verify.

### 11.7. Multiple Sources Simultaneously

If you need distances from the **nearest source** in a set `S`:

\[
dist[v]=\min_{s\in S}\delta(s,v),
\]

you can set `dist[s]=0` for every `s∈S` and push all sources into the queue. This is equivalent to adding a super-source with weight-0 edges to each source in `S`. If the problem asks for paths from **one specific source**, do not substitute multi-source as the semantics differ.

### 11.8. Only One Target Needed

For a single target `t`, you may stop when `t` is **validly polled and finalized**. Do not stop when `t` is first pushed, because a cheaper path may be found before `t` is settled.

### 11.9. Grid Graphs

Each valid cell can be treated as a vertex, and valid moves as edges. Dijkstra applies if **each step's cost is nonnegative**. However, clarify whether cost is paid **upon leaving a cell** or **upon entering a cell**, whether the starting cell is counted, and whether diagonal moves are allowed; each choice defines a different graph and outcome.

---

## 12. Choosing Alternatives When Data Differs

| Problem Type | Appropriate Choice | Notes |
| --- | --- | --- |
| Unweighted or uniform cost 1 edges | **BFS** | Finds fewest-edge path; `O(V+E)` |
| Weights only **0 or 1** | **0–1 BFS** | Deque; `O(V+E)` |
| **General nonnegative** weights | **Dijkstra** | Heap or array min-selection |
| **Negative edges**, no reachable negative cycle | **Bellman–Ford** | Also detects negative cycles; `O(VE)` |
| Directed **acyclic graph (DAG)**, negative edges allowed | **Topo shortest path** | `O(V+E)` |
| Many pairs on small-`V` graph | **Floyd–Warshall** | `O(V³)` or repeated SSSP depending on data |
| Many sources, negative edges, no negative cycles | **Johnson** (advanced) | Reweights then runs Dijkstra multiple times |

### 12.1. Bellman–Ford

Bellman–Ford attempts to relax all edges for up to `V−1` passes. When no negative cycle affects a target, an optimal path can be chosen without repeating vertices, hence at most `V−1` edges. An extra check pass detects labels still decreasing due to a **reachable negative cycle**.

If a negative cycle is reachable from the source and leads to a vertex `v`, the distance to `v` can decrease without bound when cyclic walks are allowed. One should not return a finite “shortest path” number without reporting that condition.

### 12.2. DAGs Allow Negative Weights

In a DAG, topological order ensures all predecessors are processed before a vertex needs their results. Relaxing each edge once in topological order gives `O(V+E)`, **even with negative weights**, because there are no cycles.

### 12.3. Why Is 0–1 BFS Faster Than a Heap in Its Special Case?

When every edge has weight 0 or 1, a **deque** can be used: relaxing a 0-edge pushes the vertex to the front of the deque; a 1-edge pushes to the back. With proper implementation, time is `O(V+E)`. Dijkstra is still correct, yet fails to exploit the special weight structure.

### 12.4. Multiple Targets with the Same Source

One run of Dijkstra from `s` returns `dist` to every `v`, so if there are multiple queries `(s,t_1),(s,t_2),...` sharing the source, **run once** and look up results. Do not re-run per target if the graph does not change.

---

## 13. Testing Dijkstra with Properties and Oracles

### 13.1. Minimal Test Suite

| Input | Expectation |
| --- | --- |
| Seven-vertex graph from Section 2 | `[0,3,1,4,7,7,INF]` |
| `n=1`, `source=0`, no edges | `dist[0]=0`, path `[0]` |
| `n=0`, `source=0` | Reports invalid source |
| `n=3`, no edges, `source=0` | `[0,INF,INF]` |
| Single edge `0→1` weight 0 | `dist[1]=0` |
| Parallel edges `0→1` weights 8 and 2 | `dist[1]=2` |
| Self-loop `0→0` weight 0 | `dist[0]=0`, no loop |
| Two paths to `v` with equal cost | Exact `dist`, `parent` may differ |
| Only edge `1→0`, `source=0` | `1` unreachable |
| Negative edge `2→1` weight −10 | Sample code reports input error |
| Neighbor outside `[0,V)` | Sample code reports error |
| Null adjacency list | Sample code reports error |
| Weight `≥` demo's safe bound | Sample code reports error |
| Negative source or source `≥ V` | Sample code reports error |

### 13.2. Properties of `dist` and `path`

For every reachable vertex `v`:

1. `dist[v]` is finite and nonnegative.
2. `dist[source]=0`.
3. `pathTo` must start with `source` and end with `v`.
4. Consecutive vertex pairs on the path must have valid edges in the proper direction.
5. Total weight of **edges used** must equal `dist[v]`. With parallel edges, exact verification requires knowing which edge was chosen or checking an edge matching the label difference.
6. For every edge `u→v` with `u` reachable, distances must satisfy:

\[
dist[v]\le dist[u]+w(u,v).
\]

7. Unreachable vertices have `dist=INF`, `parent=−1`, and empty path.

The edge inequality is a **necessary condition** of shortest distances; proving global optimality still requires Dijkstra's invariant or comparison against a trusted oracle.

### 13.3. Cross-Checking with Bellman–Ford

For small `n`, generate many directed graphs with weights in `[0,20]`, including 0-edges, multiedges, cycles, and isolated vertices:

1. Run Dijkstra from the same source `s`.
2. Run independent Bellman–Ford for `n−1` relaxation passes.
3. Compare all `dist[v]`; unreachable statuses must agree.
4. For reachable vertices, verify `parent` path validity and exact cost sum.
5. When multiple equal-cost paths exist, do not force both algorithms to return identical `parent`s; enforce equal distances and path validity.

Small random testing helps expose subtle bugs: wrong stale checks, premature marking, adding only one direction of an undirected edge, unsafe comparators, or confusing `INF` with weight-0 edges.

---

## 14. Common Mistakes

1. **Using Dijkstra on graphs with negative edges** and still claiming optimality.
2. **Confusing “nonnegative” with “positive”** and discarding weight-0 edges.
3. **Marking `settled` upon pushing**, preventing a vertex from being updated by a better path later.
4. **Skipping stale entry checks** when using `PriorityQueue` with multiple `State`s per vertex.
5. **Comparator reading mutable `dist[]`** while elements already sit in the heap without re-ordering.
6. **Comparing `State`s by subtracting and casting to `int`**, which can overflow and invert ordering.
7. **Adding `INF` to a weight** or choosing `INF` smaller than a valid path sum.
8. **Using `int` for total weights that can reach billions**, causing overflow.
9. **Using `0` to denote a missing edge** when valid cost-0 edges exist.
10. **Forgetting `parent` on successful relaxation**, yielding right distances yet failing backtracking.
11. **Replacing `parent` on equal labels** in graphs with 0-cycles without analyzing `parent`-cycle risk.
12. **Stopping when `target` is first pushed into the heap** instead of when `target` is validly settled.
13. **Ignoring edge orientation** when data contains one-way edges.
14. **Forgetting reverse edges** when building adjacency lists for undirected graphs.
15. **Assuming all vertices in the graph are reachable** from the chosen source.
16. **Calling a label-correcting variant allowing vertex reprocessing on negative edges “standard Dijkstra”**, lacking proofs or negative-cycle handling.
17. **Assuming `parent` is unique** or always represents the fewest-edge path.
18. **Using lazy `PriorityQueue` yet claiming `O(V)` heap memory** when it can hold `O(E)` entries.
19. **Stating `O((V+E)\log V)` for all multigraphs** without accounting for heap size depending on `E`.
20. **Not validating `source`, neighbors, null adjacency lists, weights, and arithmetic bounds**.
21. **Omitting self-loops/multiedges** in tests, leaving logic bugs undetected.
22. **Using BFS when edge weights are nonuniform** and still calling the output minimum total cost.
23. **Assuming only negative edges inside cycles are dangerous**, even though a single negative edge can break settling order.
24. **Counting all shortest paths as walks** without considering potentially infinitely many walks from cost-0 cycles.

---

## 15. Self-Test Exercises

### Exercise 1 — Relaxation

Given `dist[u]=7`, `dist[v]=15`, and edge `u→v` of weight 5. After relaxation, how do `dist[v]` and `parent[v]` change?

### Exercise 2 — Path Cheaper Than Direct Edge

On graph `0→1:4`, `0→2:1`, `2→1:2`, find the shortest distance to 1. Why must 1 not be settled right after pushing from 0?

### Exercise 3 — Seven-Vertex Trace

For the graph in Section 2, write the final `dist` and `parent`; reconstruct the path to 5.

### Exercise 4 — Stale Entry

The queue contains `(vertex=1,distance=4)` and `(vertex=1,distance=3)`; `dist[1]=3`. What should be done when polling each?

### Exercise 5 — Zero-Weight Edge

If `dist[u]=5`, edge `u→v` has weight 0, and `dist[v]=INF`, what is the relaxation result? Does that edge break Dijkstra?

### Exercise 6 — Negative Counterexample

With `0→1:2`, `0→2:5`, `2→1:−10`, `1→3:1`, what are the true distances to 1 and 3? At which step does permanently-settling Dijkstra go wrong?

### Exercise 7 — Greedy Proof

Point out which inequality in the minimum unsettled vertex proof requires all weights to be nonnegative.

### Exercise 8 — Tied Paths

If two paths to `v` both sum to 7, is keeping the existing `parent` when `candidate==dist[v]` a bug? When is a tie-breaking mechanism needed?

### Exercise 9 — Complexity

With adjacency lists and lazy `PriorityQueue`, why can `O(E)` `State`s be created? Analyze time and memory.

### Exercise 10 — Algorithm Selection

Pick an appropriate algorithm for: (a) unweighted edges; (b) weights only 0 or 1; (c) arbitrary nonnegative weights; (d) negative edges; (e) DAG with negative edges.

### Exercise 11 — Unreachable Vertex

A graph has source 0 and only edges `0→1`, `1→2`. Vertex 3 has no path from 0. What should `dist`, `parent`, and `path` of 3 be?

### Exercise 12 — One-Way Graph

Only edge `1→0` exists, not `0→1`. Can 1 be reached from source 0? If converted into an undirected graph, how have you changed the problem?

### Exercise 13 — Early Stopping

When a path to `t` of cost 10 is pushed, can we stop and return 10? When is it safe to stop?

### Exercise 14 — Overflow

Why use `long` and check overflow when paths have many large edges? Why is adding `INF+w` invalid?

### Exercise 15 — Multi-Source

Compute the distance from the nearest source in `{s_1,s_2,s_3}` to every vertex with nonnegative weights. How do you initialize the queue?

### Exercise 16 — Testing

Design a Bellman–Ford oracle for small random graphs with nonnegative weights and parallel edges. What should be compared besides `dist`?

### Exercise 17 — Self-Loops and Parallel Edges

There is a self-loop `1→1` of cost 0 and two edges `0→1` of costs 10 and 3. What does Dijkstra from 0 give for `dist[1]`? Is there an update loop?

### Exercise 18 — Fewest Edges vs Lowest Cost

There is a path `0→1` costing 100 and `0→2→1` costing 2. How do BFS and Dijkstra optimize these two different objectives?

### Exercise 19 — Why Can a DAG Handle Negative Edges?

Explain the role of topological order and why the DAG algorithm does not need the nonnegative weight assumption.

### Exercise 20 — Boundary `n=0`

For a graph with 0 vertices, should calling `dijkstra(graph,0)` return an empty result or throw an error per the sample code? Why?

### Suggested Answers

1. `candidate=7+5=12<15`, so set `dist[v]=12` and `parent[v]=u`.
2. `dist[1]=3` via `0→2→1`. Settling on push would wrongly lock label 4 before seeing the cheaper path.
3. `dist=[0,3,1,4,7,7,INF]`, `parent=[-1,2,0,1,3,4,-1]`. Path to 5: `0→2→1→3→4→5`, total 7.
4. `(1,3)` is the current entry; `(1,4)` is stale because 4 differs from `dist[1]`, and must be skipped.
5. `dist[v]=5`; weight 0 is nonnegative, so Dijkstra remains correct.
6. `\delta(0,1)=-5`, `\delta(0,3)=-4`. Vertex 1 gets settled at 2 before negative edge `2→1` is examined.
7. The prefix cost to the first unsettled vertex must be `≤` the full path cost; this requires the remaining segment weights to be nonnegative.
8. Not a bug when only one shortest path is needed; if the problem asks for secondary criteria, a dedicated tie-breaking rule and proof are needed.
9. Each successful relaxation pushes a new `State`, bounded by edge count. The heap can hold `O(E)` entries; time `O((V+E)\log(V+E))`, auxiliary memory `O(V+E)`.
10. (a) BFS, (b) 0–1 BFS, (c) Dijkstra, (d) Bellman–Ford (if negative-cycle detection is wanted), (e) DAG shortest paths in topological order.
11. `dist[3]=INF`, `parent[3]=-1`, path `[]`.
12. No. Adding edge `0→1` invents a nonexistent path and turns the graph undirected.
13. Not yet; wait until `t` is polled with its current label and settled, as a cheaper path may be discovered.
14. Sums can exceed `int`; use `long` and range controls. `INF` is a sentinel for “no known path”, not a cost number to add.
15. Set `dist[s_i]=0`, push all `(s_i,0)`; equivalent to a super-source with weight-0 edges to each `s_i`.
16. Compare all `dist`, reachability, validity of `parent` paths, and total cost; do not force matching `parent`s on ties.
17. `dist[1]=3`; the cost-0 self-loop only generates a candidate equal to the label, so no infinite updates occur.
18. BFS optimizes edge count and may pick the cost-100 edge; Dijkstra optimizes total cost and chooses the cost-2 path via 2.
19. A DAG has no cycles, and topological order allows processing all predecessors before a vertex needs results, so each edge relaxes once despite negative weights.
20. Throws `IllegalArgumentException`: source 0 does not exist in an empty vertex set.

---

## Takeaway

**Dijkstra greedily settles the unsettled vertex with the smallest tentative distance**. That **is guaranteed correct only when all edges have nonnegative weights**. Weight **0 is still valid**; **negative** edges can cause wrong answers even without negative cycles. A finite label `dist[v]` represents an actual path, and after settling `u`, `dist[u]=\delta(s,u)`. In Java, use a `PriorityQueue` containing immutable `State(vertex,distance)` records, **push a new `State` when decreasing a label**, and **skip stale entries** upon polling. Store `parent[]` if path reconstruction is needed; use `INF` for unreachable vertices and control arithmetic to prevent overflow. The lazy heap version on adjacency lists typically takes `O((V+E)\log(V+E))` time and `O(V+E)` auxiliary memory. When data contains negative edges, use another algorithm with an appropriate proof such as **Bellman–Ford**, or topological shortest path if the graph is a **DAG**.
