# The Edmonds–Karp Algorithm

## 1. Maximum Flow in Directed Networks

**Edmonds–Karp** is a concrete implementation of the **Ford–Fulkerson** method for finding **maximum flow** on a directed network. Its distinguishing feature is that Edmonds–Karp always selects a **shortest augmenting path by edge count via BFS on the residual network**. The BFS rule yields a polynomial time guarantee of **O(VE²)**, independent of the numerical magnitude of the flow value.

A flow network G=(V,E) consists of:

- Vertex set V and **directed edges** E.
- Each edge (u,v) has a **nonnegative capacity** c(u,v).
- A source vertex s and a sink vertex t, with **s distinct from t**.
- A flow f giving the amount of goods/data/water sent along each edge, subject to capacity and conservation constraints.

Problem: find the **largest net flow** from s to t without violating any capacity or flow conservation condition.

Example applications: how many packets can traverse a transmission system, flow through pipes, maximum orders shipped across routes, or bipartite matching via flow networks. Edmonds–Karp answers “at most how many units can be moved from s to t?”, not “which path is shortest?” or “what is the minimum total shipping cost?”.

### Model of a Feasible Flow

For each original edge e=(u,v) with capacity c(e), the model stores nonnegative flow individually per edge:

~~~text
0 <= f(e) <= c(e)
~~~

For every vertex v other than s,t, total incoming flow must equal total outgoing flow:

~~~text
SUM incoming f(e) = SUM outgoing f(e)
~~~

The flow value equals the **net flow leaving the source**:

~~~text
value(f)
  = SUM flow(s -> x) - SUM flow(x -> s)
  = SUM flow(x -> t) - SUM flow(t -> x)
~~~

The formula subtracts reverse flow returning to the source or leaving the sink if the network contains such edges. In many simple examples there are no edges entering s or leaving t, so the flow value is simply the sum of flow leaving s.

### Capacity Is Not Cost

A capacity of 10 means an edge can carry at most 10 units of flow; it is **not** a length weight of 10 or cost of 10. The Edmonds–Karp algorithm optimizes **flow amount**, not total cost. **Min-cost max-flow** is a different problem requiring both capacity and cost plus dedicated algorithms.

## 2. Intuition: Augmenting Flow Along an s→t Path

Initially set flow on all edges to 0. If a path from s to t still exists where every edge has capacity to carry an additional positive amount, we can **augment flow** along the entire path.

For a path P, the maximum amount we can augment in one step is:

~~~text
bottleneck(P) = MIN residualCapacity(e)
                for every edge on P.
~~~

This is the **bottleneck** of the path. If one edge only has 3 residual units left while the others have 8 and 20, we can only push **3** units along the entire path.

Example:

~~~text
s --(8)--> a --(3)--> b --(20)--> t
~~~

First pass on that path gives bottleneck=min(8,3,20)=3. After augmenting 3, edge a→b has no remaining capability in that direction, so we must find another path to increase further.

**Key issue:** pushing flow early along one path can sometimes be a suboptimal choice for later steps. The algorithm must be able to **adjust or cancel part of the flow already sent on an edge** to redistribute efficiently. Residual networks and reverse edges solve this problem.

## 3. What Is a Residual Graph?

The residual graph G_f reflects **the flow adjustments still possible** given the current flow f.

For a **directed original edge** u→v with capacity c and current flow f:

- **Forward residual edge u→v:** additional capacity is c-f.
- **Reverse residual edge v→u:** capacity to **reduce earlier flow** on u→v is f.

This is a **paired residual edge couple** in the data structure. For example, an original edge of capacity 10 currently carrying flow 6:

~~~text
Original:
    u --capacity 10, flow 6--> v

Residual:
    u --remaining 4--> v
    v --remaining 6--> u
~~~

If 2 more units go through the **forward** residual edge, original flow grows from 6 to 8, forward residual drops to 2, and reverse residual grows to 8.

If an augmenting path follows the **reverse** residual edge v→u by 2 units, we effectively reduce original flow from 6 to 4, forward residual grows back to 6, and reverse residual drops to 4.

### Residual Update Rules

For residual edge e=u→v currently having remaining≥delta, and its inverse e.rev=v→u in the same pair:

~~~text
e.remaining     -= delta
reverse.remaining += delta
~~~

**Both updates must occur together**. Subtracting forward remaining without increasing the reverse edge strips the algorithm of the ability to revise old flow and can trap it in a non-maximum solution.

### Do Not Confuse a Reverse Residual Edge with an Opposing Original Edge

If the original input also has an independent **v→u** edge with its own capacity, it must get **its own residual edge pair**. Consequently, the adjacency list at v may hold multiple v→u arcs:

1. A reverse residual arc to cancel flow on original edge u→v.
2. A forward residual arc of **original edge v→u**.
3. Additional arcs if the input contains parallel edges.

They may share endpoints yet carry **different meanings**, and must not be carelessly merged if per-original-edge flow tracking is needed.

## 4. Residual Data Structure with Adjacency Lists

An efficient implementation stores each residual edge as an object:

~~~text
Edge {
    to: destination vertex
    rev: index of the reverse edge inside adj[to]
    remaining: current residual capacity
}
~~~

When adding an original edge u→v with capacity c≥0, for u!=v:

~~~text
forward = Edge(to=v,
               rev=index of reverse in adj[v],
               remaining=c)

reverse = Edge(to=u,
               rev=index of forward in adj[u],
               remaining=0)

adj[u].add(forward)
adj[v].add(reverse)
~~~

Each original edge spawns **two residual objects**, so if the original graph has E edges, residual adjacency has O(E) edge objects.

### What Is the `rev` Index For?

When BFS or path augmentation uses edge e in adj[u], its exact reverse counterpart is located at:

~~~text
adj[e.to].get(e.rev)
~~~

No linear scan of the adjacency list is needed, and parallel edges are never confused. Updating a residual pair via `rev` therefore takes O(1).

### Self-Loops

A self-loop u→u **never helps increase net flow from s to t**: looping around the same vertex moves nothing between distinct vertices. In the Java code, self-loops are **skipped when building the residual graph** after validating capacities and endpoints; they affect neither max flow nor min cut.

If you want to keep self-loops for flow auditing or another model, set the `rev` pair carefully because both edges sit in **the same adjacency list**. Writing `addEdge` for u==v without accounting for the two indices easily mispoints the reverse edge.

### Zero Capacity

An edge with capacity=0 can still appear in the input and residual graph, but BFS **cannot traverse residual edges with remaining=0**. Such edges contribute no flow. The sample code displays only **positive-capacity original edges** in the cut-edge list for cleaner output; capacity 0 does not change the cut total.

## 5. BFS for Shortest Augmenting Path by Edge Count

The core of Edmonds–Karp is **BFS on the residual graph**, not BFS on original edges alone.

BFS is permitted to traverse a residual edge e if and only if:

~~~text
e.remaining > 0
~~~

BFS starts at s. Whenever vertex v is discovered from u via residual edge e, record:

~~~text
prevVertex[v] = u
prevEdgeIndex[v] = index of e inside adj[u]
~~~

Store the **edge index**, not just the parent vertex, because the input may contain parallel edges or bidirectional edges between a pair of vertices.

Pseudocode:

~~~text
bfsResidual(s,t):
    prevVertex = [-1] * V
    prevEdge = [-1] * V

    queue.add(s)
    prevVertex[s] = s

    while queue not empty:
        u = queue.removeFirst()
        for index i and edge e in adj[u]:
            if e.remaining <= 0:
                continue
            if prevVertex[e.to] != -1:
                continue

            prevVertex[e.to] = u
            prevEdge[e.to] = i
            queue.addLast(e.to)

            if e.to == t:
                return FOUND

    return NOT_FOUND
~~~

BFS with a FIFO queue guarantees the discovered path has the **fewest residual edges**, not the smallest capacity sum or minimum weight. Each BFS inspects O(V+E) objects, including reverse residual edges.

### Reconstructing the Path Backward from t to s

If BFS reaches t, use `prevVertex` and `prevEdgeIndex` to reconstruct the path:

~~~text
v = t
bottleneck = +INF

while v != s:
    u = prevVertex[v]
    e = adj[u][prevEdgeIndex[v]]
    bottleneck = min(bottleneck, e.remaining)
    v = u
~~~

After computing the bottleneck, walk the path backward a second time to update `e` and `e.rev`. Total path length cannot exceed V-1 edges because BFS marks each vertex once.

**Note:** BFS runs on the **latest residual state after previous augmentations**. Never run BFS once and reuse old paths without checking `remaining`.

## 6. Full Edmonds–Karp Pseudocode

~~~text
edmondsKarp(G, source, sink):
    validate source != sink
    validate every original capacity >= 0
    build residual adjacency with paired reverse edges

    maxFlow = 0

    loop:
        run BFS on residual arcs with remaining > 0
        if sink not reached:
            break

        delta = minimum remaining on the found s->t path

        v = sink
        while v != source:
            u = prevVertex[v]
            edge = adj[u][prevEdgeIndex[v]]
            reverse = adj[v][edge.rev]

            edge.remaining -= delta
            reverse.remaining += delta

            v = u

        maxFlow += delta

    sourceSide = vertices reachable from source
                 using positive residual arcs

    minCut = original directed edges u->v
             with u in sourceSide and v outside sourceSide

    return maxFlow, minCut
~~~

No arbitrary cap on iterations is needed. The BFS rule and complexity theorem guarantee Edmonds–Karp terminates in at most O(VE) augmentations when V,E are finite.

### How Much Does Flow Increase per Iteration?

If bottleneck=delta>0, the flow value increases by exact delta, even if the augmenting path includes reverse edges. Every internal vertex on the path has one incoming residual arc and one outgoing residual arc, so net flow at intermediate vertices remains balanced. At source, net outflow increases by delta, and at sink, net inflow increases by delta.

### When Does It Stop?

When BFS finds **no s→t path** using only residual edges with remaining>0. This is the global optimality condition, not merely “no original edge has enough capacity.”

Searching only original edges while omitting reverse arcs can cause the algorithm to stop prematurely with a suboptimal flow.

## 7. Standard Six-Vertex Network Example: Max Flow = 23

Consider a directed network with source=0, sink=5, and edge capacities:

~~~text
0 -> 1 : 16
0 -> 2 : 13
1 -> 2 : 10
2 -> 1 :  4
1 -> 3 : 12
3 -> 2 :  9
2 -> 4 : 14
4 -> 3 :  7
3 -> 5 : 20
4 -> 5 :  4
~~~

Edges 1→2 and 2→1 are **two distinct original edges**; do not delete one just because the other was seen.

With adjacency lists built in the input order above, Edmonds–Karp BFS finds three augmenting paths:

| Step | Residual augmenting path | Bottleneck | Total flow after step |
| ---: | --- | ---: | ---: |
| 1 | 0→1→3→5 | 12 | 12 |
| 2 | 0→2→4→5 | 4 | 16 |
| 3 | 0→2→4→3→5 | 7 | 23 |

After step 1, edge 1→3 is saturated. After step 2, edge 4→5 is saturated. After step 3, edge 4→3 is saturated. No residual path remains from 0 to 5.

**Result maxFlow=23**.

### Checking the Minimum Cut

On the final residual graph, BFS from source 0 reaches only the vertices:

~~~text
S = {0,1,2,4}
T = {3,5}
~~~

Original edges going **from S to T**:

~~~text
1 -> 3 : 12
4 -> 3 :  7
4 -> 5 :  4
~~~

Total cut capacity:

~~~text
cutCapacity = 12 + 7 + 4 = 23
~~~

Since we have a flow of value 23 and a cut of capacity 23, the **max-flow min-cut** theorem certifies **23 is optimal**.

Do not include edge 3→2 in the S→T cut because it goes **from T back to S**. The definition of `capacity(S,T)` sums only edges from S to T, not edges going in reverse.

### How Is Vertex Set S Computed?

After augmentation finishes, run **BFS/DFS on the final residual network** from source, traversing only edges with remaining>0. Do not run BFS on original edges, because saturated edges still exist in the input yet are **untraversable** in the residual graph.

From S here we clearly obtain the cut using original edges. Edges crossing from S to T must be saturated; otherwise the residual graph would still have a positive-capacity arc allowing BFS to reach the T side.

## 8. Example Requiring a Reverse Edge to Fix Earlier Flow

Consider a six-vertex network, source=0, sink=5, all capacities equal to 1:

~~~text
0 -> 1
0 -> 2
1 -> 3
1 -> 4
2 -> 3
3 -> 5
4 -> 5
~~~

With this edge order, BFS first finds:

~~~text
0 -> 1 -> 3 -> 5
delta=1
~~~

This flow exhausts capacity on edges 1→3 and 3→5. To send a second unit from 0 through 2, we need 2→3, but 3→5 is already saturated.

The residual network now contains **reverse edge 3→1 with capacity 1** from pushing 1 unit on original edge 1→3. The next BFS finds:

~~~text
0 -> 2 -> 3 -> 1 -> 4 -> 5
delta=1
~~~

On segment 3→1, the algorithm **cancels 1 unit** that was running along original edge 1→3, redirecting that flow through 1→4→5. The final flow can be viewed as two original paths:

~~~text
0 -> 1 -> 4 -> 5
0 -> 2 -> 3 -> 5
~~~

Total maxFlow=2. Flow is not “going back in time”; the reverse edge simply represents a **valid adjustment of the current flow solution**.

If an implementation only searches for paths on original edges with remaining capacity, it could stop after the first unit, unable to find a second augmenting path without canceling the old allocation. This is a key counterexample showing why residual reverse arcs are necessary.

## 9. s–t Cuts and the Max-Flow Min-Cut Theorem

An **s–t cut** partitions V into two sets S,T such that:

~~~text
source in S
sink in T
S union T = V
S intersect T = empty
~~~

Cut capacity is the sum of capacities of **original directed edges from S to T**:

~~~text
capacity(S,T) = SUM c(u,v)
                with u in S and v in T.
~~~

Do not add edges from T to S, even if the input is bidirectional. Do not add edges internal to S or T. If there are multiple parallel edges from S to T, **sum the capacity of each original edge**.

### Why Is Every Flow ≤ Every Cut Capacity?

Flow conservation at vertices inside S gives:

~~~text
value(flow)
  = total flow(S->T) - total flow(T->S)
  <= total flow(S->T)
  <= capacity(S,T).
~~~

Therefore **any cut is an upper bound** on the value of any feasible flow.

### Why Is the Cut Extracted from Residual When BFS Fails Optimal?

Let S be the vertices reachable from s via residual paths of positive capacity, and T=V\S. BFS stopping means t is not in S.

If an original edge u→v with u∈S,v∈T had forward remaining >0, BFS could have crossed from u to v, contradicting v∈T. Hence **every original edge from S to T is saturated**. Similarly, any flow running from T back to S must be 0 at optimality with respect to the paired residual edges; if there were positive flow on original edge v→u (v∈T,u∈S), reverse residual arc u→v would have positive capacity, a contradiction.

Thus the net flow across the cut equals the exact cut capacity. Since every flow is upper-bounded by the capacity of every cut, and the current flow meets this upper bound, it is a **maximum flow** and the cut is also a **minimum cut**.

This is how the algorithm both **finds an optimal solution** and provides a verifiable **optimality certificate**: `maxFlow` equals `minCutCapacity`.

## 10. Why Doesn't Edmonds–Karp Depend on Capacity Magnitude?

The general Ford–Fulkerson method only requires choosing **any residual augmenting path**. When capacities are integers, each step augments by at least 1, yielding a bound in terms of the **maximum flow value**, which is not strongly polynomial if capacities are huge. With irrational real capacities, arbitrary path choice can also cause termination issues for some strategies.

Edmonds–Karp replaces “any path” with **shortest path by residual edge count** via BFS. This rule enforces a structural invariant bounding the number of augmentations in terms of V,E rather than total capacity.

### Residual BFS Distances Are Non-Decreasing

Let `dist_f(v)` be the minimum number of edges from s to v in the residual network corresponding to flow state f, or +∞ if unreachable.

When augmenting flow along a **shortest BFS path**, BFS distances from s to vertices that remain reachable in subsequent states **never decrease**. A new residual arc with positive capacity can only appear via increasing the capacity of a **reverse edge along the augmenting path**, so using that new arc to form a shorter path would contradict the shortest-path property of the path just chosen.

This property is specific to Edmonds–Karp and does not hold in the same way when picking arbitrary paths each round.

### Bounded Occurrences of Critical Saturated Edges

On each augmentation, at least one residual edge on the path hits remaining=0: a **critical edge** whose capacity equals the bottleneck.

For a specific residual direction u→v, if it becomes critical and then becomes critical again later, an intervening augmentation must have used its reverse edge v→u to restore capacity on u→v. Combining the shortest-path BFS rule and the non-decreasing distance property, one can prove **the distance to u increases by at least 2** between two critical occurrences of u→v.

Since the distance to any reachable vertex cannot exceed V-1, a residual direction can be critical only O(V) times. There are O(E) residual edge pairs, so the maximum number of augmentations is **O(VE)**.

Each BFS visits O(V+E) using adjacency lists. Total time is **O(VE²)** under the standard bound for nontrivial networks; updating one path in O(V) fits within the same bound.

**Note:** E in analysis usually denotes the original edge count; the residual network has at most 2E objects, still O(E). Capacities are compared and added in constant-time arithmetic in the standard model.

## 11. Complexity and Memory Tradeoffs

With V vertices and E original edges:

| Operation | Time | Auxiliary Memory |
| --- | --- | --- |
| Initialize residual adjacency | O(V+E) | O(V+E) |
| One BFS for augmenting path | O(V+E) | O(V) for queue and parent |
| Reconstruct/update path | O(V) | O(V) for path |
| Edmonds–Karp augmentations | O(VE) | Depends on whether log is stored |
| Full max-flow search | O(VE²) | O(V+E) if paths are not logged |
| Final BFS for source side | O(V+E) | O(V) |
| List cut from original edges | O(E) | O(E) max for list |

In the lesson's code, we store **all augmenting paths** to explain the output. If there are A augmentations and each path contains up to V vertices, the log alone can take **O(AV)=O(V²E)** elements in the worst case. Hence total memory of the **logged demo** is O(V+E+AV); one should not claim the entire program uses O(V+E) while keeping an unbounded trace.

In production systems, you can disable logging, or record only **the step count**, bottleneck values, and final output. Then the residual graph, queue, and parent arrays occupy O(V+E).

### Cost of Using BigInteger

The Java code uses `long` for **a single edge's capacity** and `BigInteger` for **total max flow**. Reason: even when each edge fits in `long`, many parallel edges can sum beyond `Long.MAX_VALUE`. `BigInteger` prevents total overflow.

The `O(VE²)` analysis above assumes constant-time capacity operations. If bit complexity of `BigInteger` additions on gigantic total flows is accounted for, there is an additional factor in bit length; this does not alter algorithm correctness.

## 12. Java 17 – Complete Edmonds–Karp with Reverse Edges

The following standalone program:

1. Checks n≥2, source/sink IDs, `source!=sink`, valid endpoints, and nonnegative capacities.
2. Builds residual adjacency using forward/reverse `Edge` pairs with **exact `rev` indices**.
3. Skips original self-loops since they do not help move flow from source to sink.
4. Runs BFS along positive residual capacities and records `prevVertex`/`prevEdgeIndex`.
5. Computes bottleneck, updates forward/reverse, and accumulates total using `BigInteger`.
6. Computes `sourceSide` from the final residual graph; determines cut and capacity from the original edge list.
7. Logs each augmentation for illustration, including cases traversing reverse edges.

**Save the full code in `EdmondsKarpDemo.java`:**

~~~java
import java.math.BigInteger;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public class EdmondsKarpDemo {

    record InputEdge(int from, int to, long capacity) {
        @Override
        public String toString() {
            return "(" + from + "->" + to + ":" + capacity + ")";
        }
    }

    // One residual arc. The opposite arc has index rev
    // inside the adjacency list of vertex 'to'.
    private static final class Edge {
        final int to;
        final int rev;
        long remaining;

        Edge(int to, int rev, long remaining) {
            this.to = to;
            this.rev = rev;
            this.remaining = remaining;
        }
    }

    record Augmentation(List<Integer> path, long delta) {}

    record Result(
            BigInteger maxFlow,
            List<Augmentation> augmentations,
            List<Integer> sourceSide,
            List<InputEdge> cutEdges,
            BigInteger minCutCapacity) {}

    private static void addEdge(
            List<List<Edge>> graph,
            int u, int v, long capacity) {

        // Self-loops cannot help an s-t flow or cut.
        if (u == v) {
            return;
        }

        Edge forward = new Edge(
                v, graph.get(v).size(), capacity);
        Edge reverse = new Edge(
                u, graph.get(u).size(), 0L);

        graph.get(u).add(forward);
        graph.get(v).add(reverse);
    }

    static Result solve(
            int n, int source, int sink,
            List<InputEdge> input) {

        if (n < 2) {
            throw new IllegalArgumentException(
                    "n must be at least 2");
        }
        if (source < 0 || source >= n
                || sink < 0 || sink >= n) {
            throw new IllegalArgumentException(
                    "terminal out of range");
        }
        if (source == sink) {
            throw new IllegalArgumentException(
                    "source and sink must differ");
        }
        Objects.requireNonNull(input, "input");

        List<List<Edge>> graph = new ArrayList<>();
        for (int v = 0; v < n; v++) {
            graph.add(new ArrayList<>());
        }

        for (InputEdge e : input) {
            if (e == null) {
                throw new IllegalArgumentException(
                        "invalid edge");
            }
            if (e.from() < 0 || e.from() >= n
                    || e.to() < 0 || e.to() >= n) {
                throw new IllegalArgumentException(
                        "vertex out of range");
            }
            if (e.capacity() < 0L) {
                throw new IllegalArgumentException(
                        "capacity must be nonnegative");
            }
            addEdge(graph, e.from(), e.to(), e.capacity());
        }

        BigInteger maxFlow = BigInteger.ZERO;
        List<Augmentation> steps = new ArrayList<>();

        for (;;) {
            int[] prevVertex = new int[n];
            int[] prevEdge = new int[n];
            Arrays.fill(prevVertex, -1);
            Arrays.fill(prevEdge, -1);

            ArrayDeque<Integer> queue = new ArrayDeque<>();
            prevVertex[source] = source;
            queue.addLast(source);

            // BFS finds a minimum-edge s->t residual path.
            while (!queue.isEmpty() && prevVertex[sink] == -1) {
                int u = queue.removeFirst();
                List<Edge> outgoing = graph.get(u);

                for (int i = 0; i < outgoing.size(); i++) {
                    Edge e = outgoing.get(i);
                    if (e.remaining <= 0
                            || prevVertex[e.to] != -1) {
                        continue;
                    }
                    prevVertex[e.to] = u;
                    prevEdge[e.to] = i;
                    queue.addLast(e.to);

                    if (e.to == sink) {
                        break;
                    }
                }
            }

            if (prevVertex[sink] == -1) {
                break;
            }

            long delta = Long.MAX_VALUE;
            List<Integer> reversed = new ArrayList<>();

            int v = sink;
            reversed.add(v);
            while (v != source) {
                int u = prevVertex[v];
                Edge e = graph.get(u).get(prevEdge[v]);
                delta = Math.min(delta, e.remaining);
                v = u;
                reversed.add(v);
            }

            Collections.reverse(reversed);
            steps.add(new Augmentation(
                    List.copyOf(reversed), delta));

            // Move delta along the chosen residual path.
            v = sink;
            while (v != source) {
                int u = prevVertex[v];
                Edge e = graph.get(u).get(prevEdge[v]);
                Edge reverse = graph.get(v).get(e.rev);

                e.remaining -= delta;
                reverse.remaining =
                        Math.addExact(reverse.remaining, delta);
                v = u;
            }

            maxFlow = maxFlow.add(BigInteger.valueOf(delta));
        }

        // Residual reachable set S; sink is not reachable.
        boolean[] reachable = new boolean[n];
        ArrayDeque<Integer> queue = new ArrayDeque<>();
        reachable[source] = true;
        queue.addLast(source);

        while (!queue.isEmpty()) {
            int u = queue.removeFirst();
            for (Edge e : graph.get(u)) {
                if (e.remaining > 0 && !reachable[e.to]) {
                    reachable[e.to] = true;
                    queue.addLast(e.to);
                }
            }
        }

        List<Integer> sourceSide = new ArrayList<>();
        for (int v = 0; v < n; v++) {
            if (reachable[v]) {
                sourceSide.add(v);
            }
        }

        // Original directed edges crossing S -> T.
        // Zero-capacity edges are omitted from the printed list.
        List<InputEdge> cutEdges = new ArrayList<>();
        BigInteger minCut = BigInteger.ZERO;
        for (InputEdge e : input) {
            if (reachable[e.from()] && !reachable[e.to()]
                    && e.capacity() > 0L) {
                cutEdges.add(e);
                minCut = minCut.add(
                        BigInteger.valueOf(e.capacity()));
            }
        }

        return new Result(
                maxFlow,
                List.copyOf(steps),
                List.copyOf(sourceSide),
                List.copyOf(cutEdges),
                minCut);
    }

    public static void main(String[] args) {
        Result standard = solve(6, 0, 5, List.of(
                new InputEdge(0, 1, 16),
                new InputEdge(0, 2, 13),
                new InputEdge(1, 2, 10),
                new InputEdge(2, 1, 4),
                new InputEdge(1, 3, 12),
                new InputEdge(3, 2, 9),
                new InputEdge(2, 4, 14),
                new InputEdge(4, 3, 7),
                new InputEdge(3, 5, 20),
                new InputEdge(4, 5, 4)));

        System.out.println("standard max flow = " +
                standard.maxFlow());
        System.out.println("standard augmentations = " +
                standard.augmentations().size());
        for (int i = 0; i < standard.augmentations().size(); i++) {
            Augmentation a = standard.augmentations().get(i);
            System.out.println("augmentation " + (i + 1) + " = "
                    + a.path() + " / " + a.delta());
        }
        System.out.println("standard S = " +
                standard.sourceSide());
        System.out.println("standard min-cut edges = " +
                standard.cutEdges());
        System.out.println("standard min-cut capacity = " +
                standard.minCutCapacity());

        // The second augmenting path uses a reverse residual arc.
        Result reroute = solve(6, 0, 5, List.of(
                new InputEdge(0, 1, 1),
                new InputEdge(0, 2, 1),
                new InputEdge(1, 3, 1),
                new InputEdge(1, 4, 1),
                new InputEdge(2, 3, 1),
                new InputEdge(3, 5, 1),
                new InputEdge(4, 5, 1)));
        System.out.println("reroute max flow = " +
                reroute.maxFlow());
        System.out.println("reroute path 1 = " +
                reroute.augmentations().get(0).path());
        System.out.println("reroute path 2 = " +
                reroute.augmentations().get(1).path());

        // Parallel edges, plus a self-loop that must not matter.
        Result parallel = solve(4, 0, 3, List.of(
                new InputEdge(0, 1, 3),
                new InputEdge(0, 1, 4),
                new InputEdge(1, 3, 6),
                new InputEdge(0, 2, 2),
                new InputEdge(2, 3, 2),
                new InputEdge(0, 0, 99)));
        System.out.println("parallel + loop max flow = " +
                parallel.maxFlow());
        System.out.println("parallel + loop S = " +
                parallel.sourceSide());
        System.out.println("parallel + loop min-cut = " +
                parallel.minCutCapacity());

        Result disconnected = solve(4, 0, 3, List.of(
                new InputEdge(0, 1, 5),
                new InputEdge(2, 3, 7)));
        System.out.println("disconnected max flow = " +
                disconnected.maxFlow());
        System.out.println("disconnected S = " +
                disconnected.sourceSide());

        Result antiParallel = solve(3, 0, 2, List.of(
                new InputEdge(0, 1, 5),
                new InputEdge(1, 0, 2),
                new InputEdge(1, 2, 4),
                new InputEdge(0, 2, 1)));
        System.out.println("antiparallel max flow = " +
                antiParallel.maxFlow());

        Result zero = solve(3, 0, 2, List.of(
                new InputEdge(0, 1, 0),
                new InputEdge(1, 2, 1)));
        System.out.println("zero capacity max flow = " +
                zero.maxFlow());

        Result huge = solve(2, 0, 1, List.of(
                new InputEdge(0, 1, Long.MAX_VALUE),
                new InputEdge(0, 1, Long.MAX_VALUE)));
        System.out.println("huge parallel max flow = " +
                huge.maxFlow());

        try {
            solve(2, 0, 1, List.of(
                    new InputEdge(0, 1, -1)));
        } catch (IllegalArgumentException ex) {
            System.out.println("invalid negative: " +
                    ex.getMessage());
        }
        try {
            solve(2, 0, 0, List.of());
        } catch (IllegalArgumentException ex) {
            System.out.println("same terminals: " +
                    ex.getMessage());
        }
        try {
            solve(2, 0, 1, List.of(
                    new InputEdge(0, 2, 1)));
        } catch (IllegalArgumentException ex) {
            System.out.println("invalid endpoint: " +
                    ex.getMessage());
        }
    }
}
~~~

Compile and run with **JDK 17 or newer**:

~~~bash
javac EdmondsKarpDemo.java
java EdmondsKarpDemo
~~~

**Exact stdout** for the declared edge traversal order:

~~~text
standard max flow = 23
standard augmentations = 3
augmentation 1 = [0, 1, 3, 5] / 12
augmentation 2 = [0, 2, 4, 5] / 4
augmentation 3 = [0, 2, 4, 3, 5] / 7
standard S = [0, 1, 2, 4]
standard min-cut edges = [(1->3:12), (4->3:7), (4->5:4)]
standard min-cut capacity = 23
reroute max flow = 2
reroute path 1 = [0, 1, 3, 5]
reroute path 2 = [0, 2, 3, 1, 4, 5]
parallel + loop max flow = 8
parallel + loop S = [0, 1]
parallel + loop min-cut = 8
disconnected max flow = 0
disconnected S = [0, 1]
antiparallel max flow = 5
zero capacity max flow = 0
huge parallel max flow = 18446744073709551614
invalid negative: capacity must be nonnegative
same terminals: source and sink must differ
invalid endpoint: vertex out of range
~~~

### Reading the Java Output

- **Standard:** three augmenting paths totaling 12+4+7=23. Source side and min-cut edges match the analysis; `maxFlow=minCutCapacity`.
- **Reroute:** the second path goes 3→1 across the **reverse residual edge** of original edge 1→3. There is no original 3→1 edge in this input, yet the residual graph has the opposite arc and uses it to adjust flow.
- **Parallel + loop:** two independent 0→1 original edges with capacities 3 and 4, totaling 7; edge 1→3 allows at most 6, branch 0→2→3 adds 2, so `maxFlow=8`. Self-loop 0→0 of capacity 99 adds no net flow.
- **Disconnected:** from 0 only 1 is reachable; no residual path to 3 exists so `maxFlow=0`. Cut S={0,1} has no positive original edge crossing to the rest, so capacity=0.
- **Antiparallel:** original edge 1→0 capacity 2 is kept as a separate edge, **without** corrupting the reverse pairing of original edge 0→1; `maxFlow=5`.
- **Zero capacity:** edge 0→1 has residual 0, so BFS cannot cross it; no path to sink exists.
- **Huge parallel:** sum of two `Long.MAX_VALUE` edges exceeds `long`, and `BigInteger` accurately returns 18446744073709551614.
- Inputs with negative capacity, source equal to sink, or invalid endpoints are explicitly rejected before solving.

### Why Does the Java Demo Use `long` per Edge and `BigInteger` for Totals?

The `remaining` values of a residual edge pair always lie in `[0, original capacity of that pair]`. When each original capacity fits in nonnegative `long`, `reverse.remaining` after adding `delta` never exceeds the original capacity. `Math.addExact` provides an extra safety check.

Total `maxFlow` can exceed `Long.MAX_VALUE` due to multiple parallel edges or parallel branches. `BigInteger` handles this. If **each individual edge capacity** also exceeds `long`, `InputEdge.capacity` and `Edge.remaining` must be changed to `BigInteger` with corresponding comparisons and subtractions.

**Note on records:** `Result` uses `List.copyOf` for result lists, disallowing unintended external mutation. Mutable residual `Edge` objects exist only internally to the solver. The code keeps the `augmentations` log for educational use; production builds can disable logging.

## 13. Verifying Feasible Flow and Min-Cut Results

A reliable max-flow program does not just print a number; it needs independent verification criteria.

### Capacity Constraint

For every original edge e, we must have:

~~~text
0 <= flow(e) <= capacity(e)
~~~

If per-**original-edge** flow must be printed, store a reference or ID to the corresponding forward residual edge when building the graph. Then:

~~~text
flow(e) = originalCapacity(e) - forward.remaining
~~~

or equivalently the `remaining` of the reverse residual edge in the same pair. If original antiparallel edges exist, apply the formula **to each original edge's exact residual pair**, rather than unconditionally summing all edges sharing endpoints.

The demo code omits printing every `flow(e)` to keep stdout concise, though it can be extended with a `forwardEdgeForInputId` reference list.

### Conservation at Intermediate Vertices

For every v other than s,t:

~~~text
SUM flow(u->v) = SUM flow(v->w)
~~~

Every augmenting path has one incoming edge and one outgoing edge at each intermediate vertex. A reverse residual edge reduces an original flow, so net values change consistently; this is why using reverse edges **never breaks** conservation.

### Max Flow Equals Min Cut

When BFS fails to reach t, take S as the residual-reachable vertices, T=V\S. The sum of capacities of original S→T edges must equal `maxFlow`; this is an **optimality certificate**. On the standard example:

~~~text
maxFlow = 23
minCutCapacity = 12 + 7 + 4 = 23
~~~

If printed `maxFlow` differs from `minCutCapacity`, inspect `rev` pointers, bidirectional capacity updates, cut definitions, or accidental addition of T→S edges.

### Do Not Check the Cut Using the Original Graph

In the original graph, many edges u→v may still exist even when saturated. Only the **final residual graph** shows which vertices the source can still reach. Running BFS on the original graph might still reach the sink despite no residual path remaining, producing an invalid cut.

## 14. Flow Network Edge Cases

| Case | Correct Handling |
| --- | --- |
| No edges | Max flow=0, residual reachable contains only source |
| Source and sink disconnected | Max flow=0, min cut=0 |
| Single edge s→t capacity C | Max flow=C |
| Edge with capacity 0 | BFS cannot traverse that edge |
| Edge with negative capacity | Invalid input for the model; must reject |
| Source==sink | Standard s–t flow spec requires distinct vertices; demo rejects |
| Graph with self-loops | Adds no net flow; demo skips after validation |
| Multiple parallel edges | Store individually or merge with overflow checks preserving input semantics |
| Original edges in both directions | Must maintain separate reverse pairs for each original edge |
| Augmenting path needs reverse arc | Valid; used to cancel/revise earlier flow allocation |
| Sink has outgoing edges | Still compute net flow and residuals normally |
| Source has incoming edges | Still use net flow model, not just raw outgoing sum |
| Multiple optimal min cuts | S from final residual gives one optimal cut, not necessarily unique |
| Total flow exceeds `long` | Use `BigInteger` for `maxFlow` |
| Single capacity exceeds `long` | Need big-integer type for residual capacities as well |
| Very large vertex count | BFS/adjacency lists fit, though O(VE²) can be slow |
| Requirement to log all augmentations | Account for additional log memory |
| Non-integer capacities | Use appropriate numeric type and comparisons; avoid floating-point drift |
| Input n<2 or invalid endpoint | Reject per API contract |

### Difference with Undirected Graphs

If a problem specifies an undirected edge with capacity C, clarify the model: does the edge allow net flow in **both directions under one shared cap**, or allow **two independent arcs each of capacity C**? The two encodings do not represent per-direction flow identically, even if some single-commodity s–t max-flow problems can be converted.

Do not automatically add two directed edges just out of habit from undirected graphs. Carefully read the problem's capacity and per-edge net flow definitions.

## 15. Comparing Edmonds–Karp with Other Flow Algorithms

| Algorithm | Idea | Common Time Bound |
| --- | --- | --- |
| General Ford–Fulkerson | Choose any residual augmenting path | May depend on max-flow value with integer capacities |
| Edmonds–Karp | Always pick fewest-edge augmenting path via BFS | O(VE²) |
| Dinic | BFS builds level graph, DFS pushes blocking flow | O(V²E) general; faster on many networks |
| Push–Relabel | Uses preflow and push/relabel operations | Several variants have polynomial bounds; strong on large networks |
| Min-cost max-flow | Maximizes flow while accounting for cost | Different problem; requires edge costs |

### Edmonds–Karp vs. Ford–Fulkerson

Edmonds–Karp **is a variant** of the Ford–Fulkerson method. It is not merely “the same thing under another name”; the BFS rule is a crucial improvement yielding the polynomial O(VE²) guarantee even when capacities are very large.

### Edmonds–Karp vs. Dinic

Dinic also uses BFS on the residual graph, but uses BFS to construct a **level graph**, and then within each phase finds a **blocking flow** across multiple valid paths before rebuilding levels. Consequently, Dinic often performs better on many problems with large E,V.

Edmonds–Karp remains suitable when you want short, easy-to-prove code, an illustrative demo of reverse edges and cuts, or moderate input sizes.

### Do Not Confuse with Shortest-Path Routing

BFS in Edmonds–Karp only chooses an **augmenting path** with the fewest residual edges to guide flow optimization; it does not solve end-to-end shortest path by cost. A path with fewer edges and a tiny bottleneck capacity may be chosen before a longer path with a large bottleneck; that **does not affect the correctness** of Edmonds–Karp.

## 16. Modeling Problems with Flow Networks

### Super-Source and Super-Sink

When there are multiple supply nodes and multiple demand nodes, you can create:

~~~text
superSource -> every supply node
every demand node -> superSink
~~~

Capacities on edges from `superSource` reflect supply limits, and capacities into `superSink` reflect reception limits. Do not pick an arbitrary “infinity” smaller than valid flows; when INF is needed, choose a safe bound from the data and check for overflow.

### Bipartite Matching

Given a bipartite graph with parts U,W:

1. Add source→u capacity 1 for every u in U.
2. For each allowed pair (u,w), add u→w capacity 1.
3. Add w→sink capacity 1 for every w in W.

An integral maximum flow corresponds to a **maximum matching**. When all capacities are integers, augmenting-path algorithms using integral deltas preserve integrality of the result. For large matching instances, Hopcroft–Karp is a specialized algorithm often more suitable, though flow networks offer a very intuitive model.

### Vertex Capacities

Edmonds–Karp by default places capacities on **edges**. If a station v can process at most C_v units, you can **split the vertex** into v_in and v_out, add edge v_in→v_out of capacity C_v, and connect incoming/outgoing edges to the respective halves.

Specify how source, sink, and unconstrained vertices are handled per the specification. You cannot simply attach vertex capacity to an arbitrary outgoing edge and assume it constrains every path through v.

### Commodity-Specific Routing

If different item types interact or have per-type flow requirements, the **single-commodity max-flow** model may be insufficient. Multi-commodity flow is a harder problem; do not collapse distinct commodities into one stream when per-commodity constraints exist.

## 17. Common Mistakes and How to Fix Them

| Bug | Consequence | Fix |
| --- | --- | --- |
| BFS on original edges instead of residual | Unable to revise old flow | Traverse full residual edges |
| Forgetting reverse edge in `addEdge` | Cannot undo flow allocations | Add forward/reverse pair |
| Forgetting to update `reverse.remaining` | Residual balance breaks | Subtract forward, add reverse by same delta |
| Wrong `rev` index with parallel edges | Updates wrong edge, wrong flow | Record exact reverse edge index |
| Sharing `rev` across bidirectional original edges | Mixes flows of two edges | Give each `InputEdge` its own pair |
| Forgetting `remaining>0` check in BFS | Traverses saturated edges | Traverse only positive edges |
| Using arbitrary DFS and calling it Edmonds–Karp | Loses BFS O(VE²) guarantee | Use FIFO queue BFS |
| Picking bottleneck from original capacity | May augment beyond current residual | Take min `remaining` along path |
| Marking visited upon dequeue instead of enqueue | Can duplicate/overwrite parents | Mark visited when enqueueing |
| Storing only `prevVertex` on multigraphs | Unknown which edge was used | Store `prevEdgeIndex` |
| Not resetting parent arrays each iteration | Reconstructs paths from stale state | Reallocate/refill every BFS |
| Updating wrong reverse direction | Breaks conservation | Pair residuals with exact `rev` indices |
| Adding T→S edges to cut capacity | Wrong cut capacity | Sum only original S→T edges |
| Computing S from original graph | Wrong cut side | Run BFS on final residual |
| Treating self-loops as increasing s–t flow | Counts bogus flow | Skip or handle properly |
| Allowing negative capacities | Residual loses standard meaning | Reject input |
| Treating capacity as cost | Solves wrong problem | Distinguish max-flow and min-cost |
| Accumulating total flow in unchecked `long` | Overflow | `BigInteger` or `addExact` |
| Storing unbounded logs while claiming O(V+E) memory | Underestimates memory | Omit log or include log term |
| Checking only `maxFlow` without checking `minCut` | Subtle bugs go unnoticed | Verify `maxFlow=minCutCapacity` |
| Assuming min cut is unique | Hardcodes a single set S | Check capacity and valid partition |
| Not checking `source!=sink` | Algorithm may hit meaningless edge handling | Validate and enforce in contract |

**Most crucial insight:** positive capacity on a reverse residual edge is **not** permission to ship backward along a directed original edge. It is the right to **cancel part of an old flow**, an equivalent transformation preserving flow conservation.

## 18. Independent Testing and Key Invariants

### Per-Augmentation Invariants

- Every residual `remaining` is nonnegative.
- For each forward/reverse pair of **one original edge**, the sum of both `remaining` values equals the edge's original capacity.
- `delta` is positive and does not exceed `remaining` of any residual arc on the chosen path.
- BFS paths do not repeat vertices due to `visited`/`prevVertex`.
- `maxFlow` increases by exact `delta`.
- Original flow lies in `[0,capacity]` for every edge.
- Flow is conserved at all vertices other than source and sink.

### Termination Invariants

- No path of positive residual capacity remains from source to sink.
- Source is in S, sink is not in S.
- Set S is computed by final residual reachability.
- Every original edge from S to T has forward `remaining` equal to 0.
- Every flow from T to S must be 0 when checked per original edge.
- **`maxFlow == minCutCapacity`**.
- No feasible flow can exceed `minCutCapacity`, so the current flow is optimal.

### Cross-Checking with Brute-Force Min Cut on Small Graphs

For V≤8, enumerate every subset S containing source and excluding sink, at most 2^(V-2) subsets. Compute `capacity(S,V\S)` by scanning original directed edges from S out of S, and take the minimum.

The brute-force **min-cut capacity** must equal Edmonds–Karp `maxFlow`. This is an oracle independent of running residual BFS/augmentations.

For small integer capacities and small graphs, you can also cross-check against an independent max-flow implementation (such as Dinic). Do not rename the same Edmonds–Karp code as your oracle.

### Fixed Test Cases

| Input | Expected Result |
| --- | --- |
| Standard 6-vertex network | maxFlow=23, minCut=23 |
| 6-vertex reroute network | maxFlow=2, second path uses reverse arc 3→1 |
| Network with parallel edges and self-loop | maxFlow=8, minCut=8 |
| Source cannot reach sink | maxFlow=0, minCut=0 |
| 3-vertex antiparallel graph | maxFlow=5 |
| Single edge s→t capacity 0 | maxFlow=0 |
| Two parallel edges s→t capacity `Long.MAX_VALUE` | maxFlow=18446744073709551614 |
| Source equals sink | Rejected |
| Negative capacity | Rejected |
| Endpoint outside [0,n) | Rejected |
| No edges from source | maxFlow=0 |
| Tied multiple min cuts | Any valid cut with capacity=maxFlow, without forcing a fixed S |

### Metamorphic / Property Tests

1. **Reordering input edges:** may change the list of augmenting paths, yet **`maxFlow` stays invariant**. A min cut may differ if multiple optimal cuts exist.
2. **Relabeling vertices via permutation** along with source/sink and endpoints: `maxFlow` stays invariant.
3. **Adding a self-loop of any nonnegative capacity:** `maxFlow` stays invariant.
4. **Adding a capacity-0 edge:** `maxFlow` stays invariant.
5. **Splitting an edge u→v of capacity C into two parallel edges C1,C2 with C1+C2=C:** `maxFlow` stays invariant if no overflow occurs and other edges remain unchanged.
6. **Increasing an edge capacity:** `maxFlow` cannot decrease.
7. **Scaling all capacities by positive integer k:** `maxFlow` scales by k, provided the numeric range holds.
8. **Reversing all edges and swapping source/sink:** `maxFlow` stays invariant because any flow from s to t reverses into a flow from t to s in the reversed network.
9. **Checking brute-force cut:** on small networks, `minCutCapacity` from the algorithm must equal the minimum over all cuts.
10. **Checking the trace:** every augmenting path must exist in the residual graph immediately before its augmentation step, and `bottleneck` must equal the minimum `remaining` along the path at that moment.

### Verifying Weights and Directions

On a network containing both u→v and v→u as separate original edges, do not sum their capacities in one direction when computing min cut. Include only edges with tail in S and head in T. If multiple parallel edges go in direction S→T, each contributes its own capacity.

## 19. Practice Exercises

1. On network s→a capacity 8, a→b capacity 3, b→t capacity 20, find the bottleneck and update both forward and reverse edges after augmenting.
2. Compute by hand the three augmenting paths and maxFlow=23 on the standard six-vertex network. Build the final residual graph and verify S={0,1,2,4}.
3. Using the standard network, compute cut S→T and explain why edge 3→2 is not added to cut capacity.
4. Simulate the reroute example: after first step 0→1→3→5, find `remaining` of residual edge 3→1; after the second step, explain how original flow on 1→3 decreases.
5. Write BFS traversing only `remaining>0`, storing `prevVertex` and `prevEdgeIndex`. Why can't you store only `prevVertex` when parallel edges exist?
6. Add original edge 1→0 with capacity 5 to a network already containing 0→1. Draw the four residual objects of the two original edges and explain the `rev` indices.
7. Write a checker verifying the invariant `forward.remaining+reverse.remaining==originalCapacity` after every augmentation.
8. Print flow on every original edge via `originalCapacity-forward.remaining`; when antiparallel edges exist, check each pair separately.
9. Create a network with capacity-0 edges and a large self-loop. Run the algorithm and explain why `maxFlow` is unchanged if those edges are removed.
10. For V≤7, enumerate all s–t cuts and compare brute-force min cut against Edmonds–Karp across 100 random networks.
11. Generate a network with several parallel edges of varying capacities. Split/merge capacities of two edges and verify `maxFlow` stays unchanged.
12. Prove every feasible flow ≤ `capacity(S,T)` for any s–t cut via flow conservation inside S.
13. Prove S being the reachable set in the final residual graph produces a cut whose capacity equals the flow value.
14. Explain why arbitrary path selection in Ford–Fulkerson can be slower than the BFS rule of Edmonds–Karp; state the O(VE²) bound.
15. Implement a Dinic version and compare `maxFlow` and `minCut` across sparse networks, dense networks, and multigraphs.
16. Model a bipartite matching problem as a flow network with capacity 1, matching `maxFlow` against maximum matching size.
17. An intermediate station has vertex capacity 4. Split the vertex into v_in,v_out and add edge v_in→v_out capacity 4. Why is capping a single arbitrary outgoing edge insufficient?
18. Create multiple sources/sinks, adding `superSource`/`superSink` with supply/demand capacities; compute flow and state the role of each edge type.
19. With two parallel edges both `Long.MAX_VALUE`, prove total `maxFlow` cannot fit in `long`. Test `BigInteger` versus a `long`-only version.
20. Disable the augmentations log in the Java code and analyze the difference between O(V+E) core memory and O(V+E+AV) when storing A full paths.
21. Construct a network with multiple tied minimum cuts; reverse edge order and check whether `sourceSide` changes while `maxFlow` remains identical.
22. Explain why Edmonds–Karp solves **maximum flow** rather than **minimum-cost maximum flow**, even though BFS picks fewest-edge paths.
23. Distinguish a reverse residual edge from an antiparallel original edge; explain how the code tags and updates them properly.
24. Write `validateFlow` accepting per-edge flows, checking capacities, conservation, and net source/sink flow, and use it to verify solver outputs.

## 20. Summary and Checklist

Before applying Edmonds–Karp:

- Is the model a **directed network** with **nonnegative** capacities and distinct source and sink?
- Is the question asking for **max flow** rather than shortest path, min cost, matching, or multi-commodity demands?
- Has each original edge received **a forward/reverse residual pair** with valid `rev` indices?
- Are **parallel**, **antiparallel**, self-loop, and zero-capacity edges handled explicitly?
- Does BFS traverse only residual edges with `remaining>0`, rather than fixed original edges?
- Are both `prevVertex` and `prevEdgeIndex` stored to reconstruct the exact augmenting path?
- Is the bottleneck the **min remaining** across all edges on the path?
- Are **forward -= delta** and **reverse += delta** updated simultaneously?
- When no residual s→t path remains, is `sourceSide` extracted from the **final residual graph**?
- Does min cut sum only **original edges oriented S→T**, excluding the reverse direction?
- Was **`maxFlow == minCutCapacity`** verified as an optimality certificate?
- Is there any risk of total-flow overflow, log-memory bloat, or graph size too large for O(VE²)?
- Was it cross-checked against brute-force min cut on small networks and checked for conservation/capacity?

**Conclusion:** Edmonds–Karp is the Ford–Fulkerson method choosing a **shortest augmenting path by edge count via BFS on the residual network**. On each augmentation, it uses the bottleneck and updates both directions of each residual pair so **prior flow allocations can be revised**. When BFS can no longer reach the sink, the final reachable set yields an **s–t min cut** whose capacity equals the max flow value; this is both the optimal result and a verifiable proof. With adjacency lists, Edmonds–Karp has an **O(VE²)** time bound and O(V+E) core memory when not storing full traces.
