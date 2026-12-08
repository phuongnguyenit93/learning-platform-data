# Edge Relaxation and Distance Maintenance Conditions

> **Topic:** Computer Science Algorithms → Shortest Paths.  
> **Goal:** Understand **edge relaxation** accurately, the invariant “a stored distance has a witnessing path”, the conditions for maintaining/improving `dist`, the triangle inequality relationship, unreachable state, `parent` backtracking, termination conditions, and the correctness conditions of BFS, Dijkstra, Bellman–Ford, DAG shortest path, and 0-1 BFS. Includes six standalone Java 17+ programs with run commands and stdout, along with tests, counterexamples, and exercises.

## 1. What Quantity Is the Shortest Path?

Given a directed graph `G=(V,E)`; each edge `(u,v)` has weight `w(u,v)` (negative, zero, or positive depending on the problem). A **path** from source `s` to vertex `v` is a sequence of vertices starting at `s` and ending at `v` such that every consecutive pair is a valid edge. The total weight is the sum of the weights of the edges along the path.

We denote:

`δ(s,v) = minimum weight of a path from s to v`.

Some important conventions:

- `δ(s,s)=0` if there is no **negative cycle reachable from s and returning to s**; the empty path of length 0 is always a candidate.
- If there is **no path** from `s` to `v`: `δ(s,v)=+∞` by mathematical convention.
- If from `s` one can reach a cycle with **negative total weight**, and from that cycle one can continue to `v`, then one can traverse the negative cycle arbitrarily many times before reaching `v`. In that case no finite shortest distance exists: the infimum is `−∞`.
- Paths of equal weight may not be unique. An algorithm may return **any** shortest path if the problem does not require a tie-breaking rule.

### 1.1. Why Use the Notation `dist` Instead of Calling It the True Distance Immediately?

Algorithms typically store `dist[v]`: **the best value known so far**, which is not always equal to `δ(s,v)`.

For example, source `S` has a direct edge to `A` of weight 10, but there is also a path `S→B→A` with total weight `3+4=7`.

Immediately after seeing edge `S→A`, we may assign `dist[A]=10`. This is **a feasible path** from `S` to `A`, but not yet the shortest path. When `S→B→A` is explored, we replace it with 7.

We must distinguish:

- **Candidate value:** `candidate=dist[u]+w(u,v)`.
- **Best currently stored value:** `dist[v]`.
- **True shortest distance:** `δ(s,v)`.

During an incomplete stage, typically:

`dist[v] >= δ(s,v)`

for vertices with finite shortest distances, and `dist[v]` is the length of a **walk** (a traversal that may repeat vertices) that has actually been found. Because a shortest path cannot be longer than a valid walk, `dist` is a **witnessed upper bound**, not a lower bound.

### 1.2. Directed and Undirected Edges

For a directed edge `u→v`, this relaxation only helps travel **from u to v**. You must not automatically relax the reverse `v→u` if the graph does not provide that edge.

For an undirected edge `{u,v}` of weight `w`, represent it using **both directions** `u→v` and `v→u` when running algorithms on a directed edge list.

**Special warning:** an undirected edge with negative weight forms a back-and-forth loop with negative total `2w`. If edge repetition is allowed, the shortest-walk problem will have a negative cycle; Dijkstra must not be applied.

## 2. Edge Relaxation — The Fundamental Formula

Given a directed edge `(u,v)` of weight `w`. If a path from `s` to `u` of length `dist[u]` is already known, we can append `(u,v)` to obtain a path from `s` to `v` of length:

`candidate = dist[u] + w`.

If `candidate` is **smaller** than the best value currently at `v`, we update:

`dist[v] = candidate`.

At the same time, if path reconstruction is needed:

`parent[v] = u`.

Pseudocode:

```text
relax(u, v, w):
    if u is not reachable yet:
        return false

    candidate = dist[u] + w  // addition with overflow check

    if v is not reachable yet OR candidate < dist[v]:
        dist[v] = candidate
        parent[v] = u
        mark v as reachable
        return true

    return false
```

**Relaxation only takes effect when a better path is found.** An edge examined earlier can still become useful after `dist[u]` decreases. Therefore, the number of times edges are examined and the order of edge examination depend on the algorithm.

### 2.1. “Relaxation” Does Not Mean Increasing Distance

The term *relaxation* can be misleading. In shortest-path algorithms, relaxation **decreases** `dist[v]` when a better path exists, or leaves it unchanged. No standard relaxation step increases a finite stored distance.

Invariant after each operation:

`dist_new[v] <= dist_old[v]`

if the unreachable state is treated as `+∞`. Other vertices remain unchanged.

### 2.2. Do Not Relax from an Unreachable Vertex

If `dist[u]=+∞` mathematically, the expression `+∞ + w` is not a discovered path from `s` to `v`. In integer code, using a sentinel value `INF` and adding `w` can cause overflow or create a **spurious** candidate.

Therefore, **check whether u is reachable** first. In the Java programs below, we use a separate `boolean[] reachable`, avoiding any special `long` number being confused with `+∞`.

### 2.3. On Equality, Typically Do Not Update

If `candidate == dist[v]`, we already have a path of the same length. When only **one** shortest path is needed, the rule:

`candidate < dist[v]`

keeps the old `parent[v]`, making the result deterministic with respect to edge processing order.

If you use `<=` and always update `parent` on ties, on a graph with **zero-weight edges** this can create cycles in the `parent` relation. If you need to enumerate **all** shortest paths, you must design a dedicated structure, such as edges satisfying `dist[u]+w=dist[v]`, and note that zero-weight cycles can make the number of shortest **walks** infinite.

### 2.4. Relaxation Does Not Decide Visitation Order by Itself

A `relax` function is not a complete algorithm. A shortest-path problem needs a policy:

- **Which edge is relaxed when?**
- **Is repeated relaxation needed?**
- **When is a `dist[v]` confirmed to be optimal?**
- **When can we conclude there is no path or there is a negative cycle?**

BFS, Dijkstra, Bellman–Ford, DAG shortest path, and 0-1 BFS differ mainly in their **edge/state processing schedule** and the conditions guaranteeing correctness.

## 3. Crucial Invariant: Every Finite `dist` Has a Witness

Set `reachable[s]=true`, `dist[s]=0`, and all other vertices `reachable=false`.

**Invariant A — feasibility:** if `reachable[v]=true`, there exists a **walk from s to v** with total weight equal to `dist[v]`.

**Proof by induction:**

1. Initially `s` has the empty path of weight 0; other vertices are unassigned, so the invariant holds.
2. Suppose `dist[u]` is the length of a walk from `s` to `u`.
3. When relaxing `u→v` using `dist[u]+w(u,v)`, appending edge `(u,v)` forms an actual walk from `s` to `v` with weight equal to `candidate`.
4. If `candidate` is better, we update. Thus the new value at `v` still has a witnessing walk.

If no negative cycle affects `v`, no valid walk can have weight smaller than the shortest distance `δ(s,v)`. Thus for every reachable vertex with finite distance:

`dist[v] >= δ(s,v)`.

Provided the algorithm only prunes/marks under valid conditions, this invariant does not depend on whether edges have been examined in a good order yet.

### 3.1. Actual Paths and the `parent` Array

When updating `parent[v]=u` together with `dist[v]`, we record how the candidate was formed. However, in algorithms that allow vertices to be **improved again**, a predecessor `parent[u]` changing later can cause the total weight of the **current parent chain** to temporarily no longer match `dist[v]`.

Therefore, one should distinguish:

- **Witnessed distance invariant:** the value `dist[v]` was once produced by a valid walk; holds after every `relax`.
- **Validity of the final parent tree:** typically guaranteed after the algorithm completes properly and no negative cycle affects it. While still running, one should not treat the current `parent` pointers as an independent certificate for every vertex without verification.

For Dijkstra with nonnegative weights and the **strictly less** update rule, the final `parent` pointers describe shortest paths. For Bellman–Ford with a reachable negative cycle, you must not blindly use `parent` to construct a “shortest path”, because a finite distance may not exist.

### 3.2. Unreachable Is Not the Same as Distance 0

`reachable[v]=false` means the algorithm **has not yet found** a walk from `s` to `v`. Only after the algorithm finishes and has examined everything thoroughly does this represent the conclusion **no path exists**.

Conversely, `reachable[v]=true`, `dist[v]=0` can be completely valid—for instance, the source, zero-weight edges, or a path sum where positive and negative edges cancel out.

Do not use `0` as a sentinel for “unreachable” if 0 can be an actual distance.

## 4. Step-by-Step Relaxation Example

Suppose we examine edges **in the deliberately chosen order** below, with source vertex 0:

| Step | Edge | Result |
|---:|---|---|
| 1 | `0→1 (10)` | `dist[1]: ∞→10` |
| 2 | `0→2 (3)` | `dist[2]: ∞→3` |
| 3 | `2→1 (4)` | `dist[1]: 10→7` |
| 4 | `1→3 (2)` | `dist[3]: ∞→9` |
| 5 | `2→3 (9)` | Candidate `3+9=12`, **not** better than 9 |
| 6 | `3→4 (1)` | `dist[4]: ∞→10` |
| 7 | `0→4 (50)` | Candidate 50, not better than 10 |
| 8 | `1→3 (2)` | Equal to 9; keep old parent |
| 9 | `5→2 (−100)` | Vertex 5 is unreachable; **skip** |

Result:

`dist=[0,7,3,9,10,∞]`.

`parent=[-1,2,0,1,3,-1]`.

The path from 0 to 4 traced via `parent` is:

`0→2→1→3→4`,

with weight `3+4+2+1=10`.

Vertex 5 has not been discovered; even a heavily negative edge `5→2` **does not** decrease distances from source 0 if there is no path from 0 to 5.

This illustrates the **operation**, not a proof that a single pass over edges in an arbitrary order suffices to compute shortest paths on **every** graph. In this example, the processing order happened to propagate the necessary improvements.

## 5. Java 17 — Program to Observe Each Relaxation

Save as **EdgeRelaxationTraceDemo.java**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class EdgeRelaxationTraceDemo {
    record Edge(int from, int to, long weight) {}

    static boolean relax(Edge e, long[] dist,
                         boolean[] reachable, int[] parent) {
        int u = e.from();
        int v = e.to();

        if (!reachable[u]) {
            return false;
        }

        long candidate = Math.addExact(dist[u], e.weight());

        if (!reachable[v] || candidate < dist[v]) {
            reachable[v] = true;
            dist[v] = candidate;
            parent[v] = u;
            return true;
        }

        return false;
    }

    static List<String> showDistances(long[] dist, boolean[] reachable) {
        List<String> result = new ArrayList<>();

        for (int i = 0; i < dist.length; i++) {
            result.add(reachable[i] ? Long.toString(dist[i]) : "INF");
        }

        return result;
    }

    public static void main(String[] args) {
        int n = 6;
        long[] dist = new long[n];
        boolean[] reachable = new boolean[n];
        int[] parent = new int[n];
        Arrays.fill(parent, -1);

        reachable[0] = true;
        dist[0] = 0L;

        Edge[] sequence = {
            new Edge(0, 1, 10),
            new Edge(0, 2, 3),
            new Edge(2, 1, 4),
            new Edge(1, 3, 2),
            new Edge(2, 3, 9),
            new Edge(3, 4, 1),
            new Edge(0, 4, 50),
            new Edge(1, 3, 2),
            new Edge(5, 2, -100)
        };

        for (Edge e : sequence) {
            boolean changed = relax(e, dist, reachable, parent);
            System.out.println(e.from() + "->" + e.to()
                    + " (" + e.weight() + "): " + changed);
        }

        System.out.println("Distances: "
                + showDistances(dist, reachable));
        System.out.println("Parents: "
                + Arrays.toString(parent));
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 EdgeRelaxationTraceDemo.java
java EdgeRelaxationTraceDemo
```

Stdout:

```text
0->1 (10): true
0->2 (3): true
2->1 (4): true
1->3 (2): true
2->3 (9): false
3->4 (1): true
0->4 (50): false
1->3 (2): false
5->2 (-100): false
Distances: [0, 7, 3, 9, 10, INF]
Parents: [-1, 2, 0, 1, 3, -1]
```

### 5.1. Key Details Ensuring Correctness

- Uses `boolean[] reachable`: zero or negative numbers can still be valid distances.
- Uses `Math.addExact`: if the sum exceeds `long` bounds, the program throws `ArithmeticException` instead of silently overflowing.
- `parent[v]` only changes when `candidate` is **strictly smaller**.
- When `reachable[u]==false`, **do not add** the weight to `dist[u]`, because `dist[u]` defaults to 0 in a Java array yet **does not represent a path from the source**.
- This snippet is a **simulator of specified relaxation steps**, not an algorithm that scans all edges until convergence; solving general graphs requires an appropriate algorithmic schedule.

## 6. Optimality Condition After Convergence: Triangle Inequality

For a graph without a negative cycle reachable from `s` that makes the distance unbounded below, the true shortest distances satisfy, for every edge `(u,v)`:

`δ(s,v) <= δ(s,u) + w(u,v)`,

if `u` is reachable. This is the **edge triangle inequality**: going to `u` via a shortest path and then taking `(u,v)` is one way to reach `v`; the shortest path to `v` cannot be more expensive than that option.

At a given point, an edge is **still relaxable** if:

`reachable[u] && (!reachable[v] || dist[v] > dist[u] + w)`.

When **no edge can be relaxed anymore**, `dist` satisfies the conditions:

`dist[v] <= dist[u] + w(u,v)` for every edge whose `u` is reachable.

Combined with the witness invariant and source `dist[s]=0`, one can prove `dist=δ` at reachable vertices, **provided** there is no reachable negative cycle and states/values were maintained validly.

### 6.1. Proof via an Optimal Path

Pick a reachable vertex `v` and a shortest path:

`P: s=v0→v1→...→vk=v`.

Since no edge can improve anymore:

`dist[v1] <= dist[v0]+w(v0,v1)`.

Continuing along the path:

`dist[vk] <= dist[s] + Σ edges on P = δ(s,v)`.

On the other hand, the invariant that every `dist[v]` has a walk from `s` to `v` tells us:

`dist[v] >= δ(s,v)`.

Therefore:

`dist[v] = δ(s,v)`.

For completely unreachable vertices, no relaxation can fabricate a fake walk from the source; once thoroughly explored, `reachable=false` corresponds to `+∞`.

### 6.2. Why a “Converged” State Is Not Possible When a Negative Cycle Exists

Suppose a reachable cycle has negative total weight. If every edge on the cycle satisfied:

`dist[next] <= dist[current]+w`,

summing the inequalities around the cycle would yield:

`0 <= total cycle weight`.

This is a contradiction when the sum is negative. Therefore, there cannot exist a finite distance assignment satisfying all edge inequalities on a reachable negative cycle.

In that case, Bellman–Ford detects an edge that still improves after `|V|−1` full passes over all edges (with exact arithmetic and proper implementation), reporting a **reachable negative cycle**. The `dist` values at that point must not be treated as finite shortest distances for all vertices.

## 7. BFS: Distance Assignment When All Edges Cost 1

If every edge has the same weight 1, BFS with a **FIFO queue** is a special case of relaxation:

`dist[v] = dist[u] + 1` when `v` is discovered **for the first time**.

Why is only the first time needed? Because BFS expands level by level:

- The source has distance 0.
- All vertices 1 edge away are discovered before vertices 2 edges away.
- Similarly, the entire layer `d` appears before layer `d+1`.

When `v` is first enqueued from `u` at layer `d`, there cannot exist an unexplored path to `v` with fewer edges. Therefore, **there is no need to update v again**.

### 7.1. Queue Invariant

Mark `v` visited **immediately upon enqueuing**, without waiting for dequeuing. Then:

- Each vertex is added to the queue at most once.
- `dist[v]` after its initial assignment is the shortest distance measured in **number of edges**.
- `parent[v]=u` at discovery records a shortest path.

If only the step count is needed, computing `parent` is unnecessary. If the path must be printed, maintain `parent` and trace backward from the target.

### 7.2. Why BFS Cannot Be Used for Weights 2 or −1

By default, BFS optimizes **edge count**, not the sum of varying weights. A two-edge path costing 100 per edge can be more expensive than a five-edge path costing 1 per edge.

When weights vary, you must not keep the policy “lock a vertex forever after its first discovery”. You may need to **re-relax** the same vertex if a path with a better total cost appears, according to the appropriate algorithm.

## 8. Java 17 — BFS with `dist=-1` Representing Undiscovered

Save as **BfsUnitDistanceDemo.java**:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

public class BfsUnitDistanceDemo {
    record Result(int[] dist, int[] parent) {}

    static Result bfs(List<List<Integer>> graph, int source) {
        int n = graph.size();
        if (source < 0 || source >= n) {
            throw new IllegalArgumentException("Invalid source");
        }

        int[] dist = new int[n];
        int[] parent = new int[n];
        Arrays.fill(dist, -1);
        Arrays.fill(parent, -1);

        ArrayDeque<Integer> queue = new ArrayDeque<>();
        dist[source] = 0;
        queue.addLast(source);

        while (!queue.isEmpty()) {
            int u = queue.removeFirst();

            for (int v : graph.get(u)) {
                if (dist[v] == -1) {
                    dist[v] = dist[u] + 1;
                    parent[v] = u;
                    queue.addLast(v);
                }
            }
        }

        return new Result(dist, parent);
    }

    static List<Integer> pathTo(int target, int[] dist, int[] parent) {
        if (dist[target] == -1) {
            return List.of();
        }

        List<Integer> path = new ArrayList<>();
        for (int v = target; v != -1; v = parent[v]) {
            path.add(v);
        }
        Collections.reverse(path);
        return path;
    }

    public static void main(String[] args) {
        List<List<Integer>> graph = List.of(
            List.of(1, 2),  // 0
            List.of(3),     // 1
            List.of(1, 3),  // 2
            List.of(4),     // 3
            List.of(),      // 4
            List.of()       // 5, unreachable from 0
        );

        Result r = bfs(graph, 0);
        System.out.println("Distances: "
                + Arrays.toString(r.dist()));
        System.out.println("Path to 4: "
                + pathTo(4, r.dist(), r.parent()));
        System.out.println("Unreachable 5: " + r.dist()[5]);
    }
}
```

Run:

```bash
javac -encoding UTF-8 BfsUnitDistanceDemo.java
java BfsUnitDistanceDemo
```

Stdout:

```text
Distances: [0, 1, 1, 2, 3, -1]
Path to 4: [0, 1, 3, 4]
Unreachable 5: -1
```

**Cost:** `O(V+E)` time, `O(V)` auxiliary memory for `dist`, `parent`, and the queue, excluding the input adjacency list.

This is a stronger case than “keep relaxing until stable”: a level-order queue guarantees `dist` is **correct as soon as it is discovered**.

## 9. Dijkstra: Selecting the Vertex with the Smallest Tentative Distance

Dijkstra applies to edges with **nonnegative** weights. It maintains estimates `dist`; repeatedly **settles** (*finalizes*) the unsettled vertex with the smallest `dist`, then relaxes its outgoing edges.

### 9.1. Two-Layer Invariant

Let `S` be the set of settled vertices.

- For every `u∈S`, `dist[u]=δ(s,u)` (proven shortest).
- For unsettled yet discovered vertices, `dist[v]` is the length of a path from `s` to `v` found during expansion; it is not necessarily optimal yet.

**Proof of safe settling:** suppose `u` has the smallest tentative distance among unsettled vertices. If there were a shorter path to `u`, consider the first vertex on that path outside `S` and the vertex immediately preceding it in `S`. When the preceding vertex was settled, relaxing its outgoing edge provided an estimate no greater than the prefix of that shorter path. Since all weights are nonnegative, the remainder cannot make the path shorter than the prefix. This contradicts `u` being the smallest unsettled vertex.

The **nonnegativity** condition is crucial. With negative edges, a settled vertex could be improved later via a path discovered afterward, breaking the proof.

### 9.2. PriorityQueue and Stale Entries

In Java, `PriorityQueue` does not provide a direct *decrease-key* operation for an element already in the heap. The common approach:

1. When `dist[v]` decreases, **insert a new entry** `(newDist,v)` into the queue.
2. When popping `(d,u)`, if `d != dist[u]`, it is a **stale entry**; skip it.
3. If `u` is already settled, skip duplicate entries.
4. Otherwise settle `u` and relax its outgoing edges.

Do not settle an entry the moment it is added to the queue: only settle when **popped with the current minimum key**.

### 9.3. Example of an Optimal Path Through Multiple Improvements

Edges of the directed graph:

```text
S(0) -> A(1) : 4
S(0) -> B(2) : 2
S(0) -> D(4) : 20
B(2) -> A(1) : 1
A(1) -> C(3) : 3
B(2) -> C(3) : 7
B(2) -> D(4) : 10
C(3) -> D(4) : 1
```

Initially `A` has value 4 via the direct edge from `S`. When processing `B` at `dist` 2, relaxing `B→A (1)` produces candidate `2+1=3`, lowering `A` to 3. When processing `A`, `C` decreases to 6; from `C`, `D` decreases to 7.

Result:

`dist[S,A,B,C,D] = [0,3,2,6,7]`.

An optimal path to `D`:

`S→B→A→C→D`, weight `2+1+3+1=7`.

## 10. Java 17 — Dijkstra with Stale Entry Check and `parent`

Save as **DijkstraRelaxationDemo.java**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;

public class DijkstraRelaxationDemo {
    record Edge(int to, long weight) {}
    record State(int vertex, long distance) {}

    static final String[] NAMES = {"S", "A", "B", "C", "D"};

    static final class Result {
        long[] dist;
        boolean[] reached;
        int[] parent;
        List<String> settledOrder = new ArrayList<>();
        int updates;
        int staleSkipped;

        Result(int n) {
            dist = new long[n];
            reached = new boolean[n];
            parent = new int[n];
            Arrays.fill(parent, -1);
        }
    }

    static List<List<Edge>> newGraph(int n) {
        List<List<Edge>> graph = new ArrayList<>();
        for (int i = 0; i < n; i++) {
            graph.add(new ArrayList<>());
        }
        return graph;
    }

    static void addEdge(List<List<Edge>> graph,
                        int from, int to, long weight) {
        if (weight < 0) {
            throw new IllegalArgumentException(
                    "Dijkstra requires nonnegative weights");
        }
        graph.get(from).add(new Edge(to, weight));
    }

    static Result dijkstra(List<List<Edge>> graph, int source) {
        int n = graph.size();
        if (source < 0 || source >= n) {
            throw new IllegalArgumentException("Invalid source");
        }

        Result result = new Result(n);
        boolean[] settled = new boolean[n];

        PriorityQueue<State> pq = new PriorityQueue<>(
                Comparator.comparingLong(State::distance)
                        .thenComparingInt(State::vertex));

        result.reached[source] = true;
        result.dist[source] = 0L;
        pq.add(new State(source, 0L));

        while (!pq.isEmpty()) {
            State state = pq.remove();
            int u = state.vertex();

            if (settled[u] || state.distance() != result.dist[u]) {
                result.staleSkipped++;
                continue;
            }

            settled[u] = true;
            result.settledOrder.add(NAMES[u]);

            for (Edge edge : graph.get(u)) {
                int v = edge.to();
                long candidate = Math.addExact(
                        result.dist[u], edge.weight());

                if (!result.reached[v] || candidate < result.dist[v]) {
                    result.reached[v] = true;
                    result.dist[v] = candidate;
                    result.parent[v] = u;
                    result.updates++;
                    pq.add(new State(v, candidate));
                }
            }
        }

        return result;
    }

    static String showPath(int target, Result result) {
        if (!result.reached[target]) {
            return "unreachable";
        }

        List<String> names = new ArrayList<>();
        for (int v = target; v != -1; v = result.parent[v]) {
            names.add(NAMES[v]);
        }
        Collections.reverse(names);
        return String.join(" -> ", names);
    }

    public static void main(String[] args) {
        List<List<Edge>> graph = newGraph(5);

        addEdge(graph, 0, 1, 4);
        addEdge(graph, 0, 2, 2);
        addEdge(graph, 0, 4, 20);
        addEdge(graph, 2, 1, 1);
        addEdge(graph, 1, 3, 3);
        addEdge(graph, 2, 3, 7);
        addEdge(graph, 2, 4, 10);
        addEdge(graph, 3, 4, 1);

        Result r = dijkstra(graph, 0);
        System.out.println("Distances [S,A,B,C,D]: "
                + Arrays.toString(r.dist));
        System.out.println("Settled order: " + r.settledOrder);
        System.out.println("Path to D: " + showPath(4, r));
        System.out.println("Improving relaxations: " + r.updates);
        System.out.println("Stale entries skipped: " + r.staleSkipped);
    }
}
```

Run:

```bash
javac -encoding UTF-8 DijkstraRelaxationDemo.java
java DijkstraRelaxationDemo
```

Stdout:

```text
Distances [S,A,B,C,D]: [0, 3, 2, 6, 7]
Settled order: [S, B, A, C, D]
Path to D: S -> B -> A -> C -> D
Improving relaxations: 8
Stale entries skipped: 4
```

### 10.1. Interpreting the Results

- `A` once had `dist` 4 and then decreased to 3; `C` once had 9 and then decreased to 6; `D` once had 20 and 12 and then decreased to 7.
- The queue contained stale entries for `A`, `C`, and `D`. `staleSkipped=4` for this dataset, reflecting the heap mechanism without decrease-key.
- Whenever relaxation **genuinely improves**, `parent` is updated together with `dist`.
- `NAMES` is a display table for the fixed five-vertex graph. If adapted into a general graph library, do not apply a five-element name list to graphs with a different vertex count.

### 10.2. Can Dijkstra Be Used with Weight 0?

**Yes.** The condition is `w>=0`, not `w>0`.

With zero-weight edges, two vertices can have equal distances. The comparator and strict `<` update rule avoid futile `parent` updates on ties; Dijkstra still settles safely because weights are nonnegative.

### 10.3. Do Not Use Dijkstra with Arbitrary Negative Edges

A classic counterexample:

```text
S -> A: 2
S -> B: 5
B -> A: -10
```

The path `S→B→A` has total `5−10=−5`, smaller than the direct path `S→A` of weight 2.

If Dijkstra settles `A` at distance 2 before `B`, it will **never** reconsider improving `A` via the negative edge according to the settling invariant. You must use Bellman–Ford, DAG shortest path if the graph is acyclic, or a specialized technique with a proof.

**Do not** patch this by “still allowing negative weights and letting the priority queue handle it”, because Dijkstra's proof condition has already been violated.

## 11. Bellman–Ford: Repeated Relaxation to Propagate Across Negative Edges

Bellman–Ford allows negative edge weights and detects **negative cycles reachable from the source**.

Idea:

1. `dist[s]=0`, other vertices unreachable.
2. Repeat up to `|V|−1` passes; each pass scans **all edges**, relaxing if better.
3. Can stop early if a pass produces **no updates**.
4. After the passes, scan all edges once more: if an edge from a reachable vertex can still improve, there is a **reachable negative cycle**.

### 11.1. Why Are Up to `|V|−1` Passes Needed?

If no negative cycle affects the source, a simple shortest path has at most `|V|−1` edges: if it contained a cycle of nonnegative total weight, the cycle could be removed without increasing the weight.

Consider a shortest path with `k` edges. Even when edges are scanned in an unfavorable order, after **each full pass over all edges** we can guarantee that optimal path information propagates at least one more edge along that path. Because `k<=|V|−1`, after `|V|−1` passes all simple shortest paths have been sufficiently processed.

Some edges may relax multiple steps **within the same pass** if the order is favorable; that is why the loop can stop early.

### 11.2. A Negative Edge Does Not Mean a Negative Cycle

An edge `u→v` of weight `-2` can perfectly well appear in a graph **with no negative cycles**. In that case shortest paths are still well-defined.

Example:

```text
0 -> 1: 4
1 -> 2: -2
2 -> 3: 3
3 -> 4: 1
0 -> 2: 7
```

The shortest path from 0 to 4 is `0→1→2→3→4` with weight:

`4−2+3+1 = 6`.

Bellman–Ford handles negative edges without modifying the relaxation formula.

### 11.3. Negative-Cycle Detection Must Consider Reachability

If a negative cycle lies in a **component unreachable from s**, it does not affect shortest paths starting from `s`. The extra check pass must only inspect edges whose **start u is reachable**.

If a reachable negative cycle exists, there is no finite distance for vertices reachable **after** that cycle. Bellman–Ford reporting `negativeCycle=true` does not mean every vertex in the graph has distance `−∞`: unaffected vertices can still have finite distances.

### 11.4. Why Does an Edge Updating After `|V|−1` Passes Prove a Negative Cycle?

If every finite optimal path could be chosen as a simple path with at most `|V|−1` edges, then after the Bellman–Ford passes all values would be exact and no edge would improve anymore. If an edge from the reachable portion still improves, there exists a better walk using more edges, which requires exploiting a cycle that reduces total weight; that is a reachable negative cycle.

This assumes a finite graph and no **overflow**, precision loss, or omitted edges.

## 12. Java 17 — Bellman–Ford with Negative Edges and Cycle Detection

Save as **BellmanFordRelaxationDemo.java**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

public class BellmanFordRelaxationDemo {
    record Edge(int from, int to, long weight) {}

    record Result(long[] dist, boolean[] reached, int[] parent,
                  List<Integer> improvements, boolean negativeCycle) {}

    static Result solve(int n, Edge[] edges, int source) {
        if (n <= 0 || source < 0 || source >= n) {
            throw new IllegalArgumentException("Invalid graph/source");
        }

        long[] dist = new long[n];
        boolean[] reached = new boolean[n];
        int[] parent = new int[n];
        Arrays.fill(parent, -1);

        reached[source] = true;
        dist[source] = 0L;

        List<Integer> improvements = new ArrayList<>();

        for (int pass = 1; pass <= n - 1; pass++) {
            int changes = 0;

            for (Edge e : edges) {
                int u = e.from();
                int v = e.to();

                if (!reached[u]) {
                    continue;
                }

                long candidate = Math.addExact(dist[u], e.weight());

                if (!reached[v] || candidate < dist[v]) {
                    dist[v] = candidate;
                    reached[v] = true;
                    parent[v] = u;
                    changes++;
                }
            }

            improvements.add(changes);
            if (changes == 0) {
                break;
            }
        }

        boolean negativeCycle = false;

        for (Edge e : edges) {
            if (!reached[e.from()]) {
                continue;
            }

            long candidate = Math.addExact(
                    dist[e.from()], e.weight());

            if (!reached[e.to()] || candidate < dist[e.to()]) {
                negativeCycle = true;
                break;
            }
        }

        return new Result(dist, reached, parent,
                List.copyOf(improvements), negativeCycle);
    }

    static String showDistances(Result r) {
        List<String> values = new ArrayList<>();
        for (int v = 0; v < r.dist().length; v++) {
            values.add(r.reached()[v]
                    ? Long.toString(r.dist()[v]) : "INF");
        }
        return values.toString();
    }

    static List<Integer> pathTo(Result r, int target) {
        if (r.negativeCycle() || !r.reached()[target]) {
            return List.of();
        }

        List<Integer> path = new ArrayList<>();
        for (int at = target; at != -1; at = r.parent()[at]) {
            path.add(at);
        }
        Collections.reverse(path);
        return path;
    }

    public static void main(String[] args) {
        // Unfavorable edge order, requiring four propagation passes.
        Edge[] normal = {
            new Edge(3, 4, 1),
            new Edge(2, 3, 3),
            new Edge(1, 2, -2),
            new Edge(0, 1, 4),
            new Edge(0, 2, 7)
        };

        Result good = solve(5, normal, 0);
        System.out.println("Pass improvements: "
                + good.improvements());
        System.out.println("Distances: " + showDistances(good));
        System.out.println("Path to 4: " + pathTo(good, 4));
        System.out.println("Reachable negative cycle: "
                + good.negativeCycle());

        Edge[] reachableCycle = {
            new Edge(0, 1, 1),
            new Edge(1, 2, -3),
            new Edge(2, 1, 1)
        };
        System.out.println("Reachable cycle detected: "
                + solve(3, reachableCycle, 0).negativeCycle());

        Edge[] unreachableCycle = {
            new Edge(0, 1, 2),
            new Edge(3, 4, -5),
            new Edge(4, 3, 4)
        };
        System.out.println("Unreachable cycle detected: "
                + solve(5, unreachableCycle, 0).negativeCycle());
    }
}
```

Run:

```bash
javac -encoding UTF-8 BellmanFordRelaxationDemo.java
java BellmanFordRelaxationDemo
```

Stdout:

```text
Pass improvements: [2, 2, 2, 1]
Distances: [0, 4, 2, 5, 6]
Path to 4: [0, 1, 2, 3, 4]
Reachable negative cycle: false
Reachable cycle detected: true
Unreachable cycle detected: false
```

### 12.1. Why Are the Improvement Counts `[2,2,2,1]`?

In pass 1, the edges from 0 are at the **end of the list**, so only vertices 1 and 2 are assigned (4 and 7 respectively). In pass 2, edge `2→3` sets 10 before `1→2` lowers vertex 2 from 7 to 2. In pass 3, 4 and then 3 are improved; pass 4 updates vertex 4 down to 6.

The example shows that **a single pass over edges is not always enough**, and edge ordering can affect intermediate update counts, while not changing the final answer when the algorithm finishes properly.

### 12.2. Correctness Regarding `pathTo` and Negative Cycles

The sample `pathTo` method only returns a path when **there is no reachable negative cycle at all**. This is a conservative policy: a graph with a reachable negative cycle can still have **unaffected** vertices with finite shortest paths, though the demo does not classify those vertices in detail.

For the general problem, one must determine the affected set by marking vertices that can still improve after `n−1` passes and propagating reachability from them. **Do not** use the `parent` pointers of an affected vertex to reconstruct a “shortest” path.

### 12.3. Cost of Bellman–Ford

- Each pass scans `E` edges.
- At most `V−1` passes, plus one pass to check for negative cycles.
- Time `O(VE)`.
- Auxiliary memory `O(V)` for `dist`, `reached`, `parent`, and the improvement counts list.

When `n` is very large and there are many edges, Bellman–Ford can be slower than Dijkstra; in return, it supports negative edges and provides the ability to detect reachable negative cycles.

## 13. Shortest Path on a DAG: Relax in Topological Order

A **DAG** (*directed acyclic graph*) is a directed graph **with no cycles**. On a DAG, shortest paths from `s` can be computed by visiting vertices in **topological order** and relaxing all outgoing edges of each vertex.

Key point: on a DAG, this approach is correct **even when some edges have negative weights**, because there are no cycles to repeat in order to decrease path cost infinitely.

### 13.1. Why Is a Single Pass in Topological Order Enough?

In a topological order, for every edge `u→v`, `u` appears before `v`. Therefore, when it is `v`'s turn to be processed, all **predecessors** that can provide a better path to `v` have already been processed and have already relaxed their edges to `v`.

By induction along the topological order, when `v` is processed, `dist[v]` already equals the shortest path from `s` to `v`. Relaxing `v`'s outgoing edges afterward suffices; there is no need to revisit `v`.

This differs from Bellman–Ford, where an arbitrary edge order may require multiple passes to push an improvement far along.

### 13.2. Topological Order Is Not Vertex ID Order in Every Graph

A DAG input may have edges from higher-ID vertices to lower-ID vertices. Never assume visiting `0,1,2,...` is a topological order without checking.

An order can be generated with Kahn's algorithm:

1. Count the indegree of each vertex.
2. Push vertices with indegree 0 into a queue.
3. Pop a vertex, append it to the order; decrement the indegree of vertices receiving edges from it.
4. Enqueue any vertex whose indegree just became 0.
5. If fewer than `V` vertices are popped, the graph **has a cycle**, and DAG shortest path must not be run.

### 13.3. Example

Six-vertex graph:

```text
0→1 (+2), 0→2 (+4)
1→2 (−3), 1→3 (+3)
2→3 (+2), 2→4 (+5)
3→4 (−1), 3→5 (+6)
4→5 (+2)
```

Topological order `[0,1,2,3,4,5]` is valid. From 0:

`dist = [0,2,-1,1,0,2]`.

Path to 5:

`0→1→2→3→4→5`

with total weight:

`2−3+2−1+2=2`.

## 14. Java 17 — Topological Relaxation on a DAG with Negative Edges

Save as **DagShortestPathRelaxationDemo.java**:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

public class DagShortestPathRelaxationDemo {
    record Edge(int from, int to, long weight) {}
    record Result(long[] dist, boolean[] reached,
                  int[] parent, List<Integer> topo) {}

    static Result shortestPath(int n, Edge[] edges, int source) {
        if (n <= 0 || source < 0 || source >= n) {
            throw new IllegalArgumentException("Invalid graph/source");
        }

        List<List<Edge>> outgoing = new ArrayList<>();
        for (int i = 0; i < n; i++) {
            outgoing.add(new ArrayList<>());
        }

        int[] indegree = new int[n];
        for (Edge edge : edges) {
            outgoing.get(edge.from()).add(edge);
            indegree[edge.to()]++;
        }

        ArrayDeque<Integer> queue = new ArrayDeque<>();
        for (int v = 0; v < n; v++) {
            if (indegree[v] == 0) {
                queue.addLast(v);
            }
        }

        List<Integer> topo = new ArrayList<>();
        while (!queue.isEmpty()) {
            int u = queue.removeFirst();
            topo.add(u);

            for (Edge edge : outgoing.get(u)) {
                int v = edge.to();
                indegree[v]--;
                if (indegree[v] == 0) {
                    queue.addLast(v);
                }
            }
        }

        if (topo.size() != n) {
            throw new IllegalArgumentException("Graph is not a DAG");
        }

        long[] dist = new long[n];
        boolean[] reached = new boolean[n];
        int[] parent = new int[n];
        Arrays.fill(parent, -1);

        reached[source] = true;
        dist[source] = 0L;

        for (int u : topo) {
            if (!reached[u]) {
                continue;
            }

            for (Edge edge : outgoing.get(u)) {
                int v = edge.to();
                long candidate = Math.addExact(
                        dist[u], edge.weight());

                if (!reached[v] || candidate < dist[v]) {
                    reached[v] = true;
                    dist[v] = candidate;
                    parent[v] = u;
                }
            }
        }

        return new Result(dist, reached, parent, List.copyOf(topo));
    }

    static List<Integer> pathTo(Result result, int target) {
        if (!result.reached()[target]) {
            return List.of();
        }

        List<Integer> path = new ArrayList<>();
        for (int v = target; v != -1; v = result.parent()[v]) {
            path.add(v);
        }
        Collections.reverse(path);
        return path;
    }

    public static void main(String[] args) {
        Edge[] edges = {
            new Edge(0, 1, 2),
            new Edge(0, 2, 4),
            new Edge(1, 2, -3),
            new Edge(1, 3, 3),
            new Edge(2, 3, 2),
            new Edge(2, 4, 5),
            new Edge(3, 4, -1),
            new Edge(3, 5, 6),
            new Edge(4, 5, 2)
        };

        Result r = shortestPath(6, edges, 0);
        System.out.println("Topo: " + r.topo());
        System.out.println("Distances: " + Arrays.toString(r.dist()));
        System.out.println("Path to 5: " + pathTo(r, 5));

        Edge[] cycle = {
            new Edge(0, 1, 1),
            new Edge(1, 2, 1),
            new Edge(2, 0, -3)
        };

        boolean rejected = false;
        try {
            shortestPath(3, cycle, 0);
        } catch (IllegalArgumentException ex) {
            rejected = true;
        }
        System.out.println("Cycle rejected: " + rejected);
    }
}
```

Run:

```bash
javac -encoding UTF-8 DagShortestPathRelaxationDemo.java
java DagShortestPathRelaxationDemo
```

Stdout:

```text
Topo: [0, 1, 2, 3, 4, 5]
Distances: [0, 2, -1, 1, 0, 2]
Path to 5: [0, 1, 2, 3, 4, 5]
Cycle rejected: true
```

### 14.1. Why Is the Example's Topological Order the Printed Sequence?

Vertex 0's initial indegree is 0, while every other vertex has incoming edges from an earlier vertex. Once 0 is removed, vertex 1 reaches indegree 0; then 2, 3, 4, 5. Since the queue holds newly zero-indegree vertices in order of discovery, the result is `[0,1,2,3,4,5]`.

The code **does not trust** the input to be a DAG: if Kahn's algorithm cannot order all `V` vertices, it throws an exception.

### 14.2. Cost

Computing indegrees, topological order, and relaxing each edge exactly once:

- Time **`O(V+E)`**.
- Auxiliary memory **`O(V+E)`** for adjacency, indegree, queue, topo, `dist`, and `parent`.

Negative weights are genuinely allowed because **there are no cycles**. This is one reason to identify special graph structure before choosing Bellman–Ford solely upon seeing negative weights.

## 15. 0-1 BFS: When Weights Are Only 0 and 1

**0-1 BFS** handles graphs where every edge weight belongs to `{0,1}` using a **deque**:

- When `dist[v]` decreases via a weight-0 edge, push `v` to the **front of the deque**.
- When `dist[v]` decreases via a weight-1 edge, push `v` to the **back of the deque**.
- If there is a stale entry in the deque, skip it when its snapshot distance differs from `dist[v]`.

This is a special case that can be viewed as Dijkstra with a queue structure optimized for two weight values instead of using a general heap.

### 15.1. Deque Invariant

When popping an entry with distance `d` from the front of the deque:

- A weight-0 edge produces a candidate also equal to `d`, so the new state must be processed promptly.
- A weight-1 edge produces a candidate `d+1`, so the new state goes to the back.
- Pending distance values are kept across adjacent levels fitting the processing mechanism.

Whenever `dist[v]` improves, we **must be able to reprocess v**. Do not set a permanent `visited[v]=true` the first time `v` is pushed into the queue, as in unit-weight BFS.

### 15.2. Counterexample to “Once Reached, Never Update Again”

Graph:

```text
0→1 (1)
0→2 (0)
2→1 (0)
2→3 (1)
1→3 (1)
```

If edge `0→1 (1)` is examined first, initially `dist[1]=1`. However, via `0→2→1` we get `0+0=0`, which is better. An algorithm that locks vertex 1 on first encounter will keep the wrong distance.

Correct result:

`dist[0,1,2,3] = [0,0,0,1]`.

### 15.3. Java 17 — 0-1 BFS with Deque and True Relaxation

Save as **ZeroOneBfsRelaxationDemo.java**:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

public class ZeroOneBfsRelaxationDemo {
    record Edge(int to, int weight) {}
    record Entry(int vertex, long distance) {}
    record Result(long[] dist, boolean[] reached, int[] parent) {}

    static List<List<Edge>> newGraph(int n) {
        List<List<Edge>> graph = new ArrayList<>();
        for (int i = 0; i < n; i++) {
            graph.add(new ArrayList<>());
        }
        return graph;
    }

    static void add(List<List<Edge>> graph, int u, int v, int weight) {
        if (weight != 0 && weight != 1) {
            throw new IllegalArgumentException("Only 0/1 weights");
        }
        graph.get(u).add(new Edge(v, weight));
    }

    static Result solve(List<List<Edge>> graph, int source) {
        int n = graph.size();
        if (source < 0 || source >= n) {
            throw new IllegalArgumentException("Invalid source");
        }

        long[] dist = new long[n];
        boolean[] reached = new boolean[n];
        int[] parent = new int[n];
        Arrays.fill(parent, -1);

        ArrayDeque<Entry> deque = new ArrayDeque<>();
        reached[source] = true;
        deque.addFirst(new Entry(source, 0L));

        while (!deque.isEmpty()) {
            Entry entry = deque.removeFirst();
            int u = entry.vertex();

            if (entry.distance() != dist[u]) {
                continue; // Stale entry already superseded by another improvement.
            }

            for (Edge edge : graph.get(u)) {
                int v = edge.to();
                long candidate = Math.addExact(
                        dist[u], (long) edge.weight());

                if (!reached[v] || candidate < dist[v]) {
                    reached[v] = true;
                    dist[v] = candidate;
                    parent[v] = u;

                    Entry next = new Entry(v, candidate);
                    if (edge.weight() == 0) {
                        deque.addFirst(next);
                    } else {
                        deque.addLast(next);
                    }
                }
            }
        }

        return new Result(dist, reached, parent);
    }

    static List<Integer> pathTo(Result r, int target) {
        if (!r.reached()[target]) {
            return List.of();
        }

        List<Integer> path = new ArrayList<>();
        for (int u = target; u != -1; u = r.parent()[u]) {
            path.add(u);
        }
        Collections.reverse(path);
        return path;
    }

    public static void main(String[] args) {
        List<List<Edge>> graph = newGraph(4);
        add(graph, 0, 1, 1);
        add(graph, 0, 2, 0);
        add(graph, 2, 1, 0);
        add(graph, 2, 3, 1);
        add(graph, 1, 3, 1);

        Result result = solve(graph, 0);
        System.out.println("Distances: "
                + Arrays.toString(result.dist()));
        System.out.println("Path to 3: "
                + pathTo(result, 3));

        List<List<Edge>> freeEdge = newGraph(2);
        add(freeEdge, 0, 1, 0);
        System.out.println("Zero-cost edge: "
                + solve(freeEdge, 0).dist()[1]);
    }
}
```

Run:

```bash
javac -encoding UTF-8 ZeroOneBfsRelaxationDemo.java
java ZeroOneBfsRelaxationDemo
```

Stdout:

```text
Distances: [0, 0, 0, 1]
Path to 3: [0, 2, 3]
Zero-cost edge: 0
```

**Cost:** with standard 0-1 BFS, `O(V+E)` time under constant-time deque operations, `O(V+E)` memory when storing duplicate snapshot entries in the deque (on finite graphs), along with `O(V)` distance/parent arrays.

**Do not directly apply** the front/back deque rule when weights can be 2, 5, or negative. For arbitrary nonnegative weights, use Dijkstra; for negative edges with cycles, consider Bellman–Ford; for a DAG, one topological pass.

## 16. Comparing Distance Maintenance Conditions Across Algorithms

| Algorithm | Allowed Weights | State Selection Policy | When Is `dist` Considered Optimal? | Standard Time |
|---|---|---|---|---|
| BFS | All edges cost 1 | Level-order FIFO queue | Upon first enqueue | `O(V+E)` |
| 0-1 BFS | Only 0/1 | Deque, cost 0 to front | When prior relaxations have been processed in distance order; not locked on first sight | `O(V+E)` |
| Dijkstra | Nonnegative | Min-priority queue | When popped as minimum and `u` is settled | `O((V+E)log V)` with binary heap, representation-dependent |
| Bellman–Ford | May be negative | Scan all edges repeatedly | After at most `V−1` passes if no reachable negative cycle | `O(VE)` |
| DAG shortest path | May be negative, DAG | Topological order | When vertex is processed in topological order | `O(V+E)` |

**All of them** share the candidate principle `dist[u]+w`. Not all of them have the same **right to settle dist**. This is the single most important reason to choose an algorithm according to edge properties and graph structure.

### 16.1. Priority Rules for Problem Conditions

1. **Is the graph a DAG** and single-source shortest paths needed? Topological DP handles negative edges too.
2. **Do all edges cost 1**? BFS is simple and fast.
3. **Are weights only 0/1**? 0-1 BFS.
4. **General nonnegative weights**? Dijkstra.
5. **Negative edges and possible cycles**? Bellman–Ford or a proven-appropriate algorithm.
6. **Reachable negative cycle exists**? Finite distances do not exist for affected vertices; they must be reported/marked separately.

An algorithm label does not replace its proof conditions. For example, using Dijkstra “because the graph is sparse” when weights are negative is still wrong.

## 17. Distinguishing Update, Finalization, and Termination Conditions

Three different questions are often conflated:

### 17.1. Update Condition (*relaxation*)

`candidate < dist[v]`.

It merely states “a cheaper walk to `v` was just found”. An updated value can still decrease further.

### 17.2. Finalization Condition (*finalization*)

Dijkstra settles `u` when `u` is **popped from the min-heap with the best current key** and all edges are nonnegative.

Unweighted BFS settles length immediately upon **discovery** layer by layer.

Bellman–Ford **does not settle vertices in increasing order of dist**; it keeps scanning edges until shortest paths have enough steps or a negative cycle is detected.

DAG traverses in topological order, relying on all predecessors having already been processed.

### 17.3. Termination Condition (*termination*)

- BFS can stop when popping the target if only the distance from one source to one target is needed.
- Dijkstra can stop when **settling the target** if only one target is needed, not when the target is first enqueued.
- Bellman–Ford can stop early when a scan pass makes **no updates**; if reachable negative-cycle detection is required, apply the right check policy so nothing is missed.
- DAG shortest path must process according to topological order (unreachable vertices can be skipped).
- For 0-1 BFS with stale entries, be careful with termination conditions and deque invariants; do not stop simply on **first seeing the target**.

**Never treat “a path to the target exists” as the condition to conclude shortest path** while the algorithm can still make improvements.

## 18. Numeric Safety: INF, Overflow, and Floating Point

### 18.1. Why Can an `INF` Sentinel Cause Bugs?

A common pattern:

```java
long INF = Long.MAX_VALUE;
long[] dist = new long[n];
Arrays.fill(dist, INF);
dist[source] = 0L;
```

If you write:

```text
candidate = dist[u] + weight
```

when `dist[u]==INF`, adding a positive number can overflow to negative, creating a spurious “very good” candidate.

**Safe approach:** check `dist[u]!=INF` first; use `Math.addExact` or check bounds before addition. The programs above use a **separate `reachable[]`**, avoiding confusion between valid integer distances and a sentinel.

### 18.2. Even Two Finite Numbers Can Overflow

If `dist[u]=Long.MAX_VALUE−5` and an edge has weight 10, the sum exceeds `long`. Java's default integer arithmetic **wraps around**, potentially turning into a large negative number, making a positive edge produce a fake “cheapest path”.

`Math.addExact` throws `ArithmeticException`; if the problem guarantees sums stay within `long`, the exception does not occur. If larger sums must be supported, design with `BigInteger` and account for memory/time cost.

### 18.3. Negative Weights

Negative weights themselves are **not** an arithmetic error, and Bellman–Ford handles them. However, if there is a reachable negative cycle, the optimal value is not finite at affected vertices; repeated relaxation rounds can keep decreasing until the numeric type overflows if not stopped by the algorithm.

### 18.4. Floating-Point Numbers and Comparisons

When weights are `double`, accumulation can introduce precision error:

`candidate < dist[v]`

can still work in many applications if precision is designed appropriately, but you must not arbitrarily change it to `candidate+epsilon<dist[v]` when absolute path optimality needs to be proven: epsilon can **drop a genuine improvement**.

If the problem uses integer weights, prefer `long`/`BigInteger` with sufficient range for exact comparisons. If using `double`, establish deliberate policies for `NaN`, `±Infinity`, and floating-point comparisons.

### 18.5. Very Large Weights and Many Edges

A simple path has at most `V−1` edges. If each edge weight has magnitude at most `B`, the sum can require on the order of `O(VB)` in absolute bound. You must check the **path sum**, not merely whether each individual `weight` fits in `int`.

Using `int` for `dist` in large graphs can fail even if each edge costs only a few million. Using `long` is an improvement, though still finite.

## 19. `parent` Backtracking, Tied Paths, and Cycles

### 19.1. When to Update `parent`?

On each distance update:

```text
if candidate < dist[v]:
    dist[v] = candidate
    parent[v] = u
```

Distance and `parent` must be updated **in sync**. If you update `dist` yet forget `parent`, the printed path may fail to achieve the reported value.

### 19.2. How to Reconstruct the Path After Termination

If target `t` is reachable and **not affected by a negative cycle**:

1. Set `current=t`.
2. Record `current` into a list.
3. Replace `current` with `parent[current]` until reaching the source or sentinel.
4. Reverse the list to obtain source → target.
5. Verify every edge on the path exists and the total weight equals `dist[t]`.

In the demo code, the source has `parent = −1` and path construction stops there. In a general library, keep a step-count guard `<=V` and report an error if an unexpected `parent` cycle occurs.

### 19.3. Multiple Shortest Paths

If two paths both sum to 7, strict `<` relaxation only records **the path discovered first** at that length; the algorithm does not need to store every parent.

If a problem requires:

- **Counting shortest paths:** typically requires handling “tight” edges and accounting for 0-cycles, especially in graphs with weight 0.
- **Finding the lexicographically smallest path:** requires an explicit path-selection rule; do not assume the first parent in input order is lexicographically optimal.
- **Listing all simple shortest paths:** is a different problem and can have an enormous number of solutions.
- **Counting shortest walks:** can be infinite if a zero-weight cycle lies on shortest walks and repetition is allowed.

### 19.4. Multi-Source Shortest Paths

Given a set of sources `S0`, we can set `dist[s]=0` for **all sources** and run BFS (all edges 1), Dijkstra (nonnegative edges), or the appropriate method.

The invariant then becomes: `dist[v]` corresponds to the length of a path from **one of the sources in `S0`** to `v`. Backtracking can terminate at **any source**, not necessarily the first listed one.

With Dijkstra, all sources are pushed into the heap with key 0. With Bellman–Ford, one can use a **super-source** connected to each source via a weight-0 edge.

## 20. Implicit Graphs and State Structures

Relaxation does not depend on whether data is stored as an edge list or generated on the fly.

For example, in a grid where cells incur cost upon **entering**, we have state `u=(r,c)` and for each valid direction generate `v=(nr,nc)` with edge weight `w(u,v)=cost[nr][nc]`. Then apply:

`candidate=dist[r][c]+cost[nr][nc]`.

However, if cells have keys, facing directions, or even/odd time deciding valid transitions, the state must include them—for example `(r,c,mask)` or `(r,c,parity)`. Sharing `dist[r][c]` between two states that have different future options can **erroneously merge vertices** and produce the wrong optimal path.

On an `R×C` grid with `k` keys, state `(r,c,mask)` can have up to `R*C*2^k` configurations. Having implicitly generated edges does not mean the state space is small.

## 21. Common Mistakes

### Mistake 1 — Relaxing from INF

Adding `INF + weight` can overflow or produce spurious candidates. **Fix:** check reachability before adding.

### Mistake 2 — Reversing the `>` Comparison

Shortest-path problems update when `candidate < dist[v]`, not `candidate > dist[v]` (that is for maximization, such as longest path in a DAG).

### Mistake 3 — Not Updating `parent` Alongside `dist`

If `dist` of `v` improves via `u`, `parent[v]` must also become `u` if you want to reconstruct the corresponding path.

### Mistake 4 — Using `<=` and Creating Parent Cycles on Zero-Weight Edges

If you keep changing `parent` on ties, two vertices connected by zero-cost edges can become each other's parent. **Fix:** strict `<` when only one path is needed.

### Mistake 5 — Treating the First Value as Optimal

Dijkstra does not settle upon enqueuing; Bellman–Ford can lower a vertex after several passes. Do not stop on first reaching the target if the algorithm's policy does not yet guarantee optimality.

### Mistake 6 — Using BFS for Varying Weights

BFS finds the fewest edges, not necessarily the minimum total weight. **Fix:** identify weight types first.

### Mistake 7 — Using Dijkstra on Negative Edges

Nonnegativity is essential for the vertex-settling argument. With negative edges, Bellman–Ford or topological order (if DAG) may be required.

### Mistake 8 — Confusing Negative Edges with Negative Cycles

A negative edge alone does not prove no shortest path exists. What breaks finite optimality is a **reachable negative cycle that can lead to the vertex in question**.

### Mistake 9 — Detecting an Unreachable Negative Cycle and Concluding Wrongly

A negative cycle in a component unreachable from the source does not affect shortest paths from the source. Bellman–Ford must inspect edges only from already reachable `u`.

### Mistake 10 — Running Only One Edge Pass in Bellman–Ford

Improvements may need to propagate against edge list order, requiring up to `V−1` passes or stopping when no updates occur.

### Mistake 11 — Skipping the Negative-Cycle Check Pass

After `V−1` passes, if an edge can still relax, a reachable negative cycle may exist. If the problem requires detection, that check pass is necessary.

### Mistake 12 — Wrong Topological Order

Do not iterate vertices by increasing ID if IDs are not a topological order. Use Kahn/DFS topological sort and confirm the graph is acyclic.

### Mistake 13 — 0-1 BFS Locking `visited` on First Enqueue

A cost-0 edge can improve a vertex previously discovered with cost 1. Relaxation must occur whenever a smaller candidate is found.

### Mistake 14 — Allowing Weight 2 in 0-1 BFS

The front/back deque rule is only proven for weights 0 or 1. For arbitrary nonnegative weights, general Dijkstra is appropriate.

### Mistake 15 — Not Skipping Stale Entries in Heap/Deque

If a vertex has multiple entries with different `dist` values, expanding stale entries wastes work; and if settling logic is wrong, it can break correctness. Check the entry's key against `dist[vertex]`.

### Mistake 16 — Overflow When Adding Weights

`long` can still overflow. Use `Math.addExact` or range checks; for large inputs, arbitrary-precision integers can be used.

### Mistake 17 — Using Value 0 to Represent Unreachable

Weight 0 and paths totaling 0 are completely valid. Use `reachable[]` or a properly handled dedicated sentinel.

### Mistake 18 — Forgetting Reverse Edges for Undirected Graphs

If the problem defines bidirectional roads yet you only add `u→v`, the result can falsely report no path in the reverse direction. Add both directions when the model is truly undirected.

### Mistake 19 — Merging Distinct States

Paths reaching the same coordinates with different key sets can have different futures. Use the full state to mark visited and store `dist`.

### Mistake 20 — Not Verifying the Final `parent` Pointers

If `parent` does not lead back to the source or the total weight of the parent path does not match `dist`, there is a state-synchronization bug, especially with negative edges/cycles.

### Mistake 21 — Equating “No Edge Can Relax” with “Ran Correctly”

The convergence condition is only a strong certificate if `dist` has valid witnesses, the source is set to 0, and there are no reachable negative cycles. A random `dist` array satisfying a few inequalities is not a valid solution.

### Mistake 22 — Measuring Complexity by Vertex Count Alone

BFS/Dijkstra/Bellman–Ford also depend on edge count, adjacency representation, and relaxation counts. For implicit graphs, include the cost of **generating neighbors**.

## 22. Testing and Independent Oracles

### 22.1. QA Conditions for a Shortest-Path Result

For every `v` with `reachable[v]=true` and a well-defined result:

1. There exists a valid walk from `s` to `v` totaling `dist[v]`.
2. If `parent` is used, the parent chain must reach the source and every edge must be in the graph.
3. The total weight along the parent path must equal `dist[v]`.
4. For every reachable edge `u→v` without an affecting negative cycle, the inequality:

   `dist[v] <= dist[u] + w(u,v)`

   must hold.
5. Unreachable vertices must be reported clearly, never using a default `dist` of 0 as the result.
6. When an algorithm declares “done”, the weight/structure assumptions required by that algorithm must hold.

Checking only `dist` without checking `parent` can miss backtracking bugs. Checking only `parent` without checking optimality can print a valid path that is not shortest.

### 22.2. Comparing Algorithms on Overlapping Domains

- **All nonnegative weights**: compare Dijkstra against Bellman–Ford; if both find a path, distances must match.
- **Only 0/1 weights**: compare 0-1 BFS against Dijkstra.
- **DAG with negative or positive weights**: compare topological shortest path against Bellman–Ford.
- **All edges cost 1**: compare BFS against Dijkstra/Bellman–Ford.
- **Very small graphs**: build a matrix and use **Floyd–Warshall** as an all-pairs oracle; check for negative cycles if present.

### 22.3. High-Value Edge Tests for Catching Bugs

| Case | Expectation |
|---|---|
| Single vertex, no edges, source is itself | `dist[source]=0` |
| Another vertex completely unreachable | `INF` or unreachable state |
| Weight-0 edge from source | Target vertex can have `dist` 0 |
| Two equal-cost paths | Same optimum; `parent` may depend on traversal order |
| Negative edges, DAG | Topo/Bellman–Ford correct; Dijkstra must not be used unconditionally |
| Reachable negative cycle | Bellman–Ford reports cycle |
| Unreachable negative cycle | Does not corrupt shortest paths from source |
| Bellman–Ford edge order reversed | Needs more passes; final result unchanged |
| Edge producing larger candidate | Does not update `dist`/`parent` |
| Edge producing equal candidate | With strict `<`, does not change `parent` |
| Multiple updates to same vertex | Only best candidate kept |
| Accumulation exceeding `long` bounds | Must handle/error, never accept wraparound |
| Undirected graph | Correctly model two directed edges per undirected edge |
| State graph with keys | `dist`/`visited` indexed by full state |
| Graph with 0/1 weights | 0-1 BFS or Dijkstra correct |
| Graph with weight 2 | Do not use 0-1 BFS verbatim |

### 22.4. Direct Convergence Check

After Bellman–Ford succeeds, scan all reachable edges and confirm no edge can improve anymore. If one can, either there is a reachable negative cycle or an implementation bug/too few passes.

After Dijkstra succeeds with nonnegative weights, you can also verify the triangle condition on all reachable edges.

When testing small random inputs, compare **every vertex**, not just one sample target. You can include a completely isolated vertex to test sentinel handling.

## 23. Self-Practice Exercises with Answers

### Exercise 1 — Simple Relax

`dist[u]=7`, edge `u→v` weight 4, `dist[v]=15`. Does it update?

**Answer:** Yes. Candidate `7+4=11 <15`, so `dist[v]=11` and `parent[v]=u`.

### Exercise 2 — No Update on Equality

`dist[u]=3`, `w(u,v)=5`, `dist[v]=8`. With strict `<` relaxation, does `parent[v]` change?

**Answer:** No. Candidate 8 equals `dist[v]`; the current path already achieves the same value.

### Exercise 3 — Unreachable Vertex

`reachable[u]=false`, even if edge `u→v` has weight `−1000`, can it be used to decrease `dist[v]`?

**Answer:** No. There is no path from the source to `u` yet, so there is no valid walk `source→u→v` to witness it.

### Exercise 4 — Tentative Distance Can Exceed True Distance

From `s` to `A` there is a direct edge of 10 and a path `s→B→A` costing `3+4=7`. After examining only the direct edge, what is `dist[A]`? After examining the path through `B`?

**Answer:** First 10, then reduced to 7.

### Exercise 5 — Triangle Inequality

If `dist` values are optimal, edge `u→v` has weight 6, and `δ(s,u)=4`, what upper bound on `δ(s,v)` follows from that edge?

**Answer:** `δ(s,v) <= 4+6=10`. Another path could still be shorter.

### Exercise 6 — Dijkstra Counterexample

`S→A=2`, `S→B=5`, `B→A=−10`. What is the shortest distance to `A`?

**Answer:** `−5` via `S→B→A`, not 2. Dijkstra must not be used for general negative weights.

### Exercise 7 — Bellman–Ford Pass Count

A graph has `V` vertices and no reachable negative cycle. At most how many passes scanning `E` edges are needed to obtain exact `dist` values?

**Answer:** `V−1` passes, plus one pass to check for negative cycles if detection is required.

### Exercise 8 — Negative Cycle

There is a reachable cycle `1→2` weight `−3`, `2→1` weight `1`. Cycle total?

**Answer:** `−3+1=−2`. It can be repeated to lower total cost unboundedly to vertices reachable after the cycle; impact must be detected.

### Exercise 9 — Unreachable Negative Cycle

Source `s` lies in another component; a negative cycle exists, but `s` cannot reach it. Should Bellman–Ford from `s` report a reachable negative cycle?

**Answer:** No. The cycle does not affect distances from `s`.

### Exercise 10 — DAG with Negative Edges

A DAG has negative edges and no cycles. Which algorithm runs in `O(V+E)`?

**Answer:** Process vertices in topological order, relaxing outgoing edges once.

### Exercise 11 — 0-1 BFS

When successfully relaxing a weight-0 edge in 0-1 BFS, where is the vertex placed?

**Answer:** At the **front of the deque**. Weight-1 edges go to the back.

### Exercise 12 — BFS and Edge Count

All edges have weight 1, and a path from source to `v` consists of 5 edges. What is `dist[v]` computed by BFS if that is a shortest path?

**Answer:** 5, not 6 (6 is the number of vertices on the path).

### Exercise 13 — Stale Heap Entry

Dijkstra previously enqueued `(A,10)`, then improved `dist[A]=7` and enqueued `(A,7)`. When popping entry `(A,10)`, what should be done?

**Answer:** Skip it because the entry's key 10 differs from `dist[A]=7`; do not settle or relax using the stale entry.

### Exercise 14 — Backtracking

If `parent[4]=3`, `parent[3]=1`, `parent[1]=2`, `parent[2]=0`, `parent[0]=-1`, what is the path from 0 to 4?

**Answer:** `[0,2,1,3,4]` after tracing `parent` backward from 4 and reversing.

### Exercise 15 — Overflow on Addition

`dist[u]=Long.MAX_VALUE−3`, `w=10`. With standard `long` addition, what can happen?

**Answer:** Wraparound to a negative number, causing erroneous updates. Use `Math.addExact`, bounds checks, or `BigInteger`.

### Exercise 16 — Early Stopping

Dijkstra has **enqueued** the target at `dist` 20, while other vertices remain in the queue. Is the target's `dist` guaranteed optimal yet?

**Answer:** Not yet. Only when the target is **popped and settled** under the min-heap rule with nonnegative weights do we have the guarantee.

### Exercise 17 — `dist` Array and Mask

In a grid with locked doors requiring keys, can two arrivals at the same cell with different key sets share one `dist[r][c]`?

**Answer:** Not in general. The state needs `(r,c,mask)` because future transitions differ.

### Exercise 18 — Counting Multiple Shortest Paths

A graph has a zero-weight cycle on a path achieving the optimum. How many **walks** can share the shortest cost?

**Answer:** Potentially **infinite** if the zero-weight cycle may be repeated arbitrarily many times. Counting simple paths is a different problem and requires clear modeling.

### Exercise 19 — Verifying Convergence

After an algorithm finishes, an edge `u→v` is found with `dist[u]=8`, `w=−2`, `dist[v]=9`, and `u` reachable. Is the current `dist` assignment optimal?

**Answer:** Not yet, because candidate `8−2=6 <9`; the edge can still be relaxed.

### Exercise 20 — Multiple Sources

If three sources are all initialized with `dist` 0, what does `dist[v]` represent?

**Answer:** The shortest distance **from one of the three sources** to `v` (under the appropriate algorithm/weights), equivalent to a virtual source connected to the three sources with cost-0 edges.

## 24. Pre-Submission Checklist for Shortest-Path Algorithms

1. **Are vertices and edges properly defined?** Directed/undirected, one-way/two-way?
2. **What kind of weights?** All 1, 0/1, nonnegative, negative, or DAG?
3. **Is there a reachable negative cycle?** If so, affected vertices have no finite shortest distance.
4. **Is `dist[source]` initialized to 0?** Are other vertices unreachable/INF?
5. **Does every `relax` check `reachable[u]` before adding?**
6. **Is the update condition strict `<` when only one path is needed?**
7. **When `dist` improves, is `parent` updated alongside it?**
8. **Is `dist[u]+w` protected against arithmetic overflow?**
9. **Was the algorithm chosen by edge type?** BFS, 0-1 BFS, Dijkstra, Bellman–Ford, or DAG?
10. **For Dijkstra, do you only settle upon popping a valid minimum?** Never settle on enqueue.
11. **For Dijkstra, are stale heap entries skipped?**
12. **For Bellman–Ford, are up to `V−1` passes scanned?**
13. **If negative-cycle detection is needed, is the extra pass checked only from reachable vertices?**
14. **For a DAG, is the topological order truly valid and cycle-checked?**
15. **For 0-1 BFS, can `relax` re-update a vertex?** Cost-0 to front, cost-1 to back?
16. **If `visited` is used, does it match the algorithm's semantics?** Do not lock prematurely with nonuniform edge weights.
17. **Does every traced path actually exist, sum to `dist`, and end at the source?**
18. **Are unreachable vertices clearly reported, not confused with distance 0?**
19. **With multiple sources or expanded states, are all `dist`/`visited` indexed with full state info?**
20. **Have you tested negative-edge counterexamples, weight 0, equal paths, stale queue entries, unreachable vertices, and overflow?**
21. **Upon completion, is no reachable edge still relaxable when there is no negative cycle?**
22. **Have you cross-checked against an independent oracle on small graphs?** Dijkstra vs Bellman–Ford/Floyd–Warshall; 0-1 BFS vs Dijkstra; DAG vs Bellman–Ford.
23. **Did you account properly for V/E, heap/deque overhead, and implicit neighbor generation?**
24. **Does the problem require the lexicographically smallest path or all optimal paths?** In that case, strict `parent` and default tie-breaking may not suffice.

**Takeaway:** relaxing edge `u→v` proposes a new path to `v` of cost `dist[u]+w`; update only if `v` is not yet reachable or the candidate is **strictly smaller** than `dist[v]`. Each update must have a **valid witnessing walk**, so a finite `dist` is an **upper bound on the true distance**, not an arbitrary guess. When no edge can improve and no reachable negative cycle exists, the triangle inequalities together with the witness invariant prove the distances are exact. The differences among BFS, Dijkstra, Bellman–Ford, DAG shortest path, and 0-1 BFS lie in **edge processing order** and **when a distance may be finalized**.
