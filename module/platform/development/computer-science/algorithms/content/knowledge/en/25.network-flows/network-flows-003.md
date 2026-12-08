# The Max-Flow Min-Cut Theorem

The **Max-Flow Min-Cut Theorem** is the foundational result of **network flow**. It states that **the maximum flow value that can be sent from source s to sink t equals the minimum capacity of a cut separating s from t**:

`max |f| = min_{(S,T)} c(S,T)`

This statement connects two very different viewpoints: a **flow** is a transport plan across arcs, whereas a **cut** is a structural bottleneck of the network. Any feasible flow provides a **lower bound** on the maximum flow; any cut provides an **upper bound**. When we find a flow and a cut **with the same value**, we obtain an **optimality certificate**, without having to trust the algorithm as a “black box.”

This lesson belongs to the **Network Flows** topic of Computer Science Algorithms. The following sections progress from definitions of capacity, flow conservation, cuts, residual networks, and augmenting paths to the **proof of the theorem**, the **Ford–Fulkerson / Edmonds–Karp** algorithms, how to extract a minimum cut after finding maximum flow, a worked example of value **23**, pitfalls with reverse arcs, parallel edges, and zero capacity, standalone **Java 17+** code, verification via exhaustive cut enumeration on small graphs, and self-practice exercises with solutions.

## 1. Flow Network Specification

A **flow network** is a **directed** graph `G=(V,E)` with two distinct vertices:

- `s` (*source*): the origin emitting flow.
- `t` (*sink*): the destination receiving flow; requires `s≠t`.
- Each arc `(u,v)` has a nonnegative **capacity** `c(u,v)≥0`.
- Multiple parallel arcs from u to v may exist; if the model keeps each arc separate, each has its own capacity.
- Both u→v and v→u may coexist; these are **two distinct original arcs**, not automatically a residual edge pair.
- A self-loop u→u does not help net transport from s to t. In this lesson and sample code, self-loops are accepted but do not increase flow or cut capacity.

**Capacity** is the maximum number of units transportable along **a single arc**, not the flow currently passing through it. If s→a has capacity 10 and a→t has capacity 3, we cannot send 10 units to t through a; the bottleneck a→t limits this route to 3.

### Feasible Flow

For each **original arc** e, choose a value `f(e)` satisfying two groups of constraints:

**(1) Capacity / nonnegativity:**

`0 ≤ f(e) ≤ c(e)`

**(2) Conservation at every intermediate vertex v≠s,t:**

`Σ_{e entering v} f(e) = Σ_{e leaving v} f(e)`

At the source and sink, net emission/reception is allowed. The flow value is the **net amount emitted from s**:

`|f| = Σ_{e leaving s} f(e) − Σ_{e entering s} f(e)`

By conservation at intermediate vertices, it also equals the **net amount arriving at t**:

`|f| = Σ_{e entering t} f(e) − Σ_{e leaving t} f(e)`

**Max flow objective:** find a feasible flow f with the largest `|f|`.

### Why Use “Net” Instead of Just Summing Outgoing Arcs from the Source?

If the network has arcs going **back into source s**, a general solution might carry flow on those arcs. The true emission is **out minus in**, not merely total outgoing flow. Similarly, one must take **in minus out** at the sink. Simple flow algorithms usually do not push flow back into the source, but the mathematical definition must hold for every feasible flow.

For parallel edges, each edge is counted independently in the sums. For a self-loop u→u, inflow and outflow at the same vertex cancel out; a self-loop cannot cross any cut.

## 2. s–t Cuts and Cut Capacity

An **s–t cut** is a partition of the vertices into two sets:

`S ∪ T = V, S ∩ T = ∅, s∈S, t∈T`.

**Cut capacity** sums only the capacities of **original arcs going from S to T**:

`c(S,T) = Σ_{u∈S, v∈T, e=(u,v)} c(e)`.

**Do not add arcs going from T back to S.** This is especially important in **directed** networks. An arc T→S may exist and carry huge capacity, yet **contributes nothing to c(S,T)** by definition.

A **minimum cut** is a cut with the smallest capacity among all valid partitions with s∈S and t∈T.

### Small Example

~~~text
s --(5)--> a --(3)--> t
 \----------------(2)--> t

Arc s->a capacity 5
Arc a->t capacity 3
Arc s->t capacity 2
~~~

If we choose `S={s,a}`, `T={t}`, the arcs going from S to T are a→t (3) and s→t (2), so:

`c(S,T)=3+2=5`.

If we choose `S={s}`, `T={a,t}`, the arcs leaving S are s→a (5) and s→t (2), so `c(S,T)=7`.

We can send 3 units along s→a→t and 2 units along s→t, totaling **5**. This is a maximum flow because it reaches the upper bound of the capacity-5 cut.

**Do not confuse “number of cut edges” with “total capacity of cut edges.”** Cutting two arcs of capacities 3 and 2 has value 5, not 2.

## 3. Fundamental Inequality: Every Flow Is Bounded by Every Cut

For **any feasible flow f** and **any cut (S,T)**, conservation at all vertices in S other than the source gives:

`|f| = Σ_{u∈S,v∈T} f(u,v) − Σ_{u∈T,v∈S} f(u,v)`.

This is called the **net flow across the cut**. Arcs with both endpoints in S cancel out when summing inflow/outflow over all of S; only arcs crossing the boundary remain.

Because `f(u,v)≤c(u,v)` on S→T arcs and `f(u,v)≥0` on T→S arcs, we deduce:

`|f| ≤ Σ_{S→T} f(e) ≤ Σ_{S→T} c(e) = c(S,T)`.

Thus:

`|f| ≤ c(S,T)` for **every** feasible flow and valid cut.

Taking the maximum on the left and minimum on the right:

`maxflow ≤ mincut`.

This is the **easy direction** of the theorem. It shows that a cut of capacity K is proof that **no more than K units can be sent** from s to t.

To prove **equality**, we must construct a flow f and a cut with `|f|=c(S,T)`. The tool for this is the **residual network**.

## 4. Residual Network and the Meaning of Reverse Arcs

Suppose original arc `e=(u,v)` has capacity c and currently carries f.

**Forward residual arc u→v** has capacity:

`r_forward = c−f`

It indicates how many more units can be **added** on the original arc.

**Reverse residual arc v→u** has capacity:

`r_reverse = f`

It indicates how much previously sent flow along the original arc can be **canceled/reduced**, to redistribute it onto a better route.

A residual arc is **usable** when its residual capacity is **strictly greater than 0**. Residual arcs with capacity 0 cannot be traversed in an augmenting path.

### Single-Arc Example

~~~text
Original arc:   u -- capacity 9 --> v
Currently sent: f = 4

In residual network:
u -- residual 5 --> v
v -- residual 4 --> u
~~~

If we augment by 3 through the forward arc, f becomes 7; forward residual becomes 2 and reverse residual becomes 7.

If we traverse the **reverse residual arc** by 2, original flow drops from 4 to 2; forward residual rises to 7, reverse residual drops to 2. The reverse arc **does not mean** a new original arc v→u appeared: it is the operation of **undoing** part of the flow on arc u→v.

**If the original graph also has a separate v→u arc**, the residual network must contain the residual pairs corresponding to **both distinct original arcs**. When implementing, link each forward arc to **its exact reverse residual arc**; do not mistakenly merge antiparallel arcs.

### Why Are Reverse Residual Arcs Essential?

Consider four vertices s,a,b,t, each arc having capacity 1:

~~~text
s -> a
s -> b
a -> b
a -> t
b -> t
~~~

If an augmenting-path finder **first selects** `s→a→b→t`, it sends 1 unit and fills edge a→b. If augmentation were only allowed along forward original arcs, one might falsely think no more flow can be sent.

Yet in the residual network, reverse residual arc **b→a** of a→b appears. The next augmenting path is:

`s→b→a→t`

Using b→a **cancels** the previous flow on a→b while simultaneously sending through s→b and a→t. The final result is two routes:

- s→a→t: 1 unit.
- s→b→t: 1 unit.

Optimal total flow is **2**, not 1.

This example illustrates the necessity of reverse arcs for the **augmenting-path method in general**. Edmonds–Karp BFS might pick shorter paths from the start on this small graph; this does **not** claim BFS necessarily follows the “wrong” order just described.

## 5. Augmenting Paths and Bottleneck Amount

An **augmenting path** is a path from s to t in the residual network on which **every residual arc has capacity >0**.

For an augmenting path P, the maximum augmentation along the path is:

`Δ = min_{e∈P} residual(e)`

This is called the **bottleneck capacity**.

Augment the flow by Δ by updating, for **every residual arc e on P**:

~~~text
e.residual         -= delta
e.reverse.residual += delta
~~~

These two operations apply uniformly to both forward and reverse residual arcs. If e is a reverse residual arc, decreasing residual(e) and increasing residual(e.reverse) corresponds to **reducing the previously sent original flow**.

### Three Invariants After Each Augmentation

1. **Capacity bounds:** every original arc still satisfies `0≤f(e)≤c(e)`.
2. **Conservation at intermediate vertices:** P traverses one incoming arc and one outgoing arc at each intermediate vertex, so the net flow change at that vertex is 0.
3. **Flow value increases by exactly Δ:** at s, net outflow increases by Δ; at t, net inflow increases by Δ.

Thus, starting from the **zero flow**, every valid augmentation produces a new feasible flow with a larger value. If capacities are **integers**, Δ is a positive integer and all post-augmentation flows remain integral.

**Note:** an augmenting path in the residual network may use reverse arcs, so the path found does not necessarily correspond to a single path made solely of original arcs. It describes a **flow-adjustment plan**, not merely shipping along one new route.

## 6. The Max-Flow Min-Cut Theorem

### Full Statement

Given a directed network with finite nonnegative capacities, and distinct source s and sink t. For a feasible flow f, the following three statements are **equivalent**:

1. **f is a maximum flow.**
2. **There is no augmenting path s→t in the residual network of f.**
3. **There exists a cut (S,T) such that `|f|=c(S,T)`.**

Direct corollary:

`max_{feasible f} |f| = min_{S∋s, t∉S} c(S,V∖S)`.

### Proof of (3) ⇒ (1)

If there exists a flow f and a cut of capacity K with `|f|=K`, and by the inequality in Section 3 **every flow** is ≤K, then no flow can have a larger value than f. Therefore f is maximum and that cut is minimum.

This is an extremely useful way to **verify a solution**: simply compare two numbers and check that the flow and cut are valid.

### Proof of (2) ⇒ (3): Constructing a Cut from the Residual Network

Suppose no augmenting path remains from s to t. Consider the set:

`S = {v∈V : there is a path from s to v via positive residual arcs}`.

Set `T=V∖S`. Source s belongs to S via a 0-edge path; sink t does **not** belong to S by the assumption that no augmenting path exists. Hence (S,T) is a valid s–t cut.

**Consider an original arc u→v with u∈S and v∈T.** If its forward residual `c−f>0`, we could go from s to u and then across u→v, putting v in S — a contradiction. Therefore `c−f=0`, i.e., **f=c**: every original arc crossing **from S to T** is **saturated**.

**Consider an original arc v→u with v∈T and u∈S.** If it carried flow `f>0`, then the residual network would contain reverse arc u→v with capacity f>0; going from s to u and then to v would put v in S — a contradiction. Therefore **every original arc from T to S has f=0**.

The net flow value across the cut satisfies:

`|f| = Σ_{S→T} f(e) − Σ_{T→S} f(e)`

`= Σ_{S→T} c(e) − 0 = c(S,T)`.

By (3) ⇒ (1), f is maximum and (S,T) is minimum. This is precisely how to **extract a minimum cut after computing max flow**: run BFS/DFS in the residual network from s, traversing only arcs with positive residual capacity.

### Proof of (1) ⇒ (2)

If an augmenting path P with bottleneck Δ>0 existed, we could increase the flow value from `|f|` to `|f|+Δ` while preserving feasibility (Section 5), contradicting that f was already maximum. Hence a maximum flow cannot have any remaining augmenting path.

Combining all three directions: **optimal flow ⇔ no augmenting path remains ⇔ flow equals a cut's capacity**.

### Saturation Conditions on a Minimum Cut

When f is maximum and (S,T) is a minimum cut:

- Every original arc S→T must be **saturated**: `f(e)=c(e)`.
- Every original arc T→S must carry **0 flow**.
- Internal arcs S→S or T→T do not directly affect cut capacity.

Do not evaluate a cut by checking “whether each crossing arc was used”; arcs from **T to S** contribute with a **minus** sign to net flow but are **not** added to cut capacity.

## 7. Standard Example: Maximum Value 23

Consider a directed network with 6 vertices `0..5`; source `s=0`, sink `t=5`. Each `u→v:capacity` entry is a **directed** arc:

| Arc | Capacity | Arc | Capacity |
| --- | ---: | --- | ---: |
| 0→1 | 16 | 0→2 | 13 |
| 1→2 | 10 | 2→1 | 4 |
| 1→3 | 12 | 3→2 | 9 |
| 2→4 | 14 | 4→3 | 7 |
| 3→5 | 20 | 4→5 | 4 |

**Do not merge** arc 1→2 with arc 2→1: they are two independent original arcs.

With Edmonds–Karp (BFS on the residual network) and the adjacency list order matching the input table of the program below, three augmentations proceed as follows:

| Augmentation | Augmenting path | Bottleneck Δ | Total flow |
| ---: | --- | ---: | ---: |
| 1 | 0→1→3→5 | 12 | 12 |
| 2 | 0→2→4→5 | 4 | 16 |
| 3 | 0→2→4→3→5 | 7 | 23 |

Finally, no augmenting path 0→5 remains. In the residual network, the vertices still **reachable from 0** are:

`S={0,1,2,4}`.

The complement:

`T={3,5}`.

The original arcs going **from S to T** are:

~~~text
1 -> 3    capacity 12
4 -> 3    capacity 7
4 -> 5    capacity 4
------------------------
cut capacity       23
~~~

Arc `3→2` goes from T back to S, so its capacity of 9 is **not added** to the cut. All S→T arcs are saturated, and the net flow across the cut is 23.

Because we have constructed a **feasible flow of value 23** and a **cut of capacity 23**, the theorem confirms:

`maxflow(0,5)=mincut(0,5)=23`.

A different augmentation history can produce different **per-edge flow distributions**. Total max flow is always 23; the minimum cut may also be non-unique when capacities tie. **There is not necessarily a unique flow solution.**

## 8. Ford–Fulkerson and Edmonds–Karp

### Ford–Fulkerson: The Augmenting-Path Framework

The Ford–Fulkerson method starts with **zero flow**, repeatedly:

1. Builds/maintains the residual network.
2. Finds **any** augmenting path from s to t.
3. Computes bottleneck Δ and updates forward/reverse residuals.
4. Stops when no augmenting path remains.

With **integer capacities** and arbitrary path selection, each augmentation increases total flow by at least 1 unit, so the algorithm terminates; a commonly cited bound is **O(E·|f*|)** if each path search takes O(E) and the max value `|f*|` is counted in integer units. This is a **pseudo-polynomial** bound: it depends on the numerical value of the answer, not just the input encoding length. With real/irrational capacities and poor path choices, arbitrary selection has termination issues in the number of augmentations, so a specific rule is required.

### Edmonds–Karp: Always Picking Shortest Augmenting Path by Residual Arc Count

**Edmonds–Karp** implements Ford–Fulkerson using **BFS** over residual arcs with positive capacity. Each selected augmenting path has the **fewest residual arcs**, not the largest bottleneck or largest total capacity.

~~~text
EDMONDS_KARP(G, s, t)
    REQUIRE s != t
    initialize residual network: forward=c, reverse=0
    totalFlow <- 0

    LOOP
        parentEdge <- BFS from s using residual edges > 0
        IF t was not discovered:
            BREAK

        delta <- min residual over recovered s->t path
        FOR each residual arc e along the path:
            e.residual -= delta
            e.reverse.residual += delta

        totalFlow += delta
    END LOOP

    reachable <- BFS from s using final residual arcs > 0
    S <- all reachable vertices
    T <- all other vertices
    cutCapacity <- sum capacity of original arcs S->T

    ASSERT totalFlow == cutCapacity
    RETURN totalFlow, S, T, cutCapacity
END
~~~

**Mark visited as soon as a vertex is enqueued during *one augmenting-path BFS*.** This differs from marking a vertex permanently across the entire algorithm: across augmentations, the residual network **changes**, and each iteration needs a fresh BFS with fresh visited/parent arrays.

**You must record the parent edge as a reference to the specific residual arc**, not just the parent vertex, because there may be parallel edges with different capacities as well as reverse residual arcs. After finding t, trace each arc object backward to update the right residual pair.

### Complexity Analysis

One augmenting-path BFS on the residual network takes **O(V+E)** time. Edmonds–Karp performs **O(VE)** augmentations, because the BFS path length by arc count is non-decreasing, and an arc can become a “critical bottleneck arc” only O(V) times with corresponding length increases.

Hence the standard total bound:

`O(VE²)` **time** for Edmonds–Karp (with E original arcs, covering graphs dense enough to have paths). Memory for the residual network, parent array, and queue is **O(V+E)**.

If performance on large networks matters, **Dinic** uses BFS to build a level graph and DFS/blocking flow per layer, typically having a general bound of **O(V²E)** and better bounds on special network classes. **Push–relabel** is another family of methods. However, the **max-flow min-cut theorem** does not depend on which algorithm you choose; it is a property of every valid flow network.

### Why Can We Stop?

When BFS fails to find t from s in the residual network, the set S is determined. The proof in Section 6 immediately yields a cut whose capacity equals the total flow. That is a **provably optimal stopping condition**, not a heuristic threshold.

## 9. Java 17+ — Computing Max Flow and Outputting a Cut Certificate

The following program implements Edmonds–Karp using **two directly linked residual arc objects**. This cleanly supports:

- **Parallel arcs**: each input tuple creates its own residual pair.
- **Opposing arcs**: original arc v→u gets its own residual pair, never overwriting original arc u→v.
- **Self-loops and 0 capacity**: allowed; BFS only traverses residual >0, so self-loops form no augmenting path and cross no cut.
- **Nonnegative `long` capacities**; total flow and total cut capacity use `Math.addExact` to avoid silent overflow.
- **Source and sink must be distinct and valid**; constructor requires n≥2.
- After finding max flow, queries all vertices **still reachable in the residual network** and prints `S`, `T`, original arcs crossing from S→T, and cut capacity.
- Checks **flow conservation, capacity bounds, residual consistency**, and the maxflow=mincut certificate.
- On small graphs, **enumerates all S/T partitions** to serve as an oracle completely independent of augmenting-path algorithms.

**Create file `MaxFlowMinCutDemo.java`**, matching the public class name:

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Random;

public class MaxFlowMinCutDemo {
    static final class Edge {
        final int from;
        final int to;
        long residual;
        Edge reverse;

        Edge(int from, int to, long residual) {
            this.from = from;
            this.to = to;
            this.residual = residual;
        }
    }

    record Original(int from, int to, long capacity, Edge forward) {}

    static final class Graph {
        final int n;
        final List<List<Edge>> adjacency = new ArrayList<>();
        final List<Original> originals = new ArrayList<>();

        Graph(int n, long[][] arcs) {
            Objects.requireNonNull(arcs, "arcs");
            if (n < 2) {
                throw new IllegalArgumentException(
                        "Require at least two vertices");
            }
            this.n = n;
            for (int v = 0; v < n; v++) {
                adjacency.add(new ArrayList<>());
            }

            for (long[] arc : arcs) {
                if (arc == null || arc.length != 3) {
                    throw new IllegalArgumentException(
                            "Expected {from,to,capacity}");
                }
                long u = arc[0], v = arc[1], c = arc[2];
                if (u < 0 || u >= n || v < 0 || v >= n || c < 0) {
                    throw new IllegalArgumentException(
                            "Invalid endpoint or negative capacity");
                }
                addArc((int) u, (int) v, c);
            }
        }

        private void addArc(int u, int v, long capacity) {
            Edge forward = new Edge(u, v, capacity);
            Edge backward = new Edge(v, u, 0L);
            forward.reverse = backward;
            backward.reverse = forward;

            adjacency.get(u).add(forward);
            adjacency.get(v).add(backward);

            originals.add(new Original(u, v, capacity, forward));
        }
    }

    record Result(
            long maxFlow,
            long cutCapacity,
            List<Integer> sourceSide,
            List<Integer> sinkSide,
            List<String> cutEdges,
            int augmentations) {}

    private static Edge[] bfsAugmentingPath(
            Graph graph, int source, int sink) {
        Edge[] parent = new Edge[graph.n];
        boolean[] visited = new boolean[graph.n];
        ArrayDeque<Integer> queue = new ArrayDeque<>();

        visited[source] = true;
        queue.addLast(source);

        while (!queue.isEmpty() && !visited[sink]) {
            int u = queue.removeFirst();
            for (Edge edge : graph.adjacency.get(u)) {
                int v = edge.to;
                if (edge.residual <= 0 || visited[v]) {
                    continue;
                }
                visited[v] = true;
                parent[v] = edge;
                queue.addLast(v);
                if (v == sink) {
                    break;
                }
            }
        }
        return visited[sink] ? parent : null;
    }

    private static boolean[] residualReachable(
            Graph graph, int source) {
        boolean[] visited = new boolean[graph.n];
        ArrayDeque<Integer> queue = new ArrayDeque<>();
        visited[source] = true;
        queue.addLast(source);

        while (!queue.isEmpty()) {
            int u = queue.removeFirst();
            for (Edge edge : graph.adjacency.get(u)) {
                if (edge.residual > 0 && !visited[edge.to]) {
                    visited[edge.to] = true;
                    queue.addLast(edge.to);
                }
            }
        }
        return visited;
    }

    public static Result edmondsKarp(
            Graph graph, int source, int sink) {
        Objects.requireNonNull(graph, "graph");
        if (source < 0 || source >= graph.n
                || sink < 0 || sink >= graph.n
                || source == sink) {
            throw new IllegalArgumentException(
                    "Distinct valid source and sink required");
        }

        long totalFlow = 0L;
        int augmentations = 0;

        while (true) {
            Edge[] parent = bfsAugmentingPath(
                    graph, source, sink);
            if (parent == null) {
                break;
            }

            long delta = Long.MAX_VALUE;
            for (int v = sink; v != source; ) {
                Edge edge = parent[v];
                delta = Math.min(delta, edge.residual);
                v = edge.from;
            }

            for (int v = sink; v != source; ) {
                Edge edge = parent[v];
                edge.residual -= delta;
                edge.reverse.residual = Math.addExact(
                        edge.reverse.residual, delta);
                v = edge.from;
            }

            totalFlow = Math.addExact(totalFlow, delta);
            augmentations++;
        }

        boolean[] inSourceSide =
                residualReachable(graph, source);

        List<Integer> sourceSide = new ArrayList<>();
        List<Integer> sinkSide = new ArrayList<>();
        for (int v = 0; v < graph.n; v++) {
            if (inSourceSide[v]) {
                sourceSide.add(v);
            } else {
                sinkSide.add(v);
            }
        }

        long cutCapacity = 0L;
        List<String> cutEdges = new ArrayList<>();
        for (Original edge : graph.originals) {
            if (inSourceSide[edge.from()]
                    && !inSourceSide[edge.to()]) {
                cutCapacity = Math.addExact(
                        cutCapacity, edge.capacity());
                cutEdges.add(edge.from() + "->" + edge.to()
                        + "(" + edge.capacity() + ")");
            }
        }

        if (inSourceSide[sink] || totalFlow != cutCapacity) {
            throw new AssertionError("Invalid maxflow/mincut");
        }

        return new Result(totalFlow, cutCapacity,
                List.copyOf(sourceSide), List.copyOf(sinkSide),
                List.copyOf(cutEdges), augmentations);
    }

    private static void verifyCertificate(
            Graph graph, int source, int sink, Result result) {
        long[] incoming = new long[graph.n];
        long[] outgoing = new long[graph.n];

        for (Original edge : graph.originals) {
            long used = Math.subtractExact(
                    edge.capacity(), edge.forward().residual);

            if (used < 0 || used > edge.capacity()
                    || edge.forward().reverse.residual != used) {
                throw new AssertionError("Capacity/residual mismatch");
            }

            outgoing[edge.from()] = Math.addExact(
                    outgoing[edge.from()], used);
            incoming[edge.to()] = Math.addExact(
                    incoming[edge.to()], used);
        }

        for (int v = 0; v < graph.n; v++) {
            long net = Math.subtractExact(
                    outgoing[v], incoming[v]);
            long expected = v == source ? result.maxFlow()
                    : v == sink ? -result.maxFlow() : 0L;

            if (net != expected) {
                throw new AssertionError(
                        "Flow conservation failed");
            }
        }

        boolean[] reachable = residualReachable(graph, source);
        List<Integer> expectedSourceSide = new ArrayList<>();
        long actualCut = 0L;
        List<String> expectedEdges = new ArrayList<>();

        for (int v = 0; v < graph.n; v++) {
            if (reachable[v]) {
                expectedSourceSide.add(v);
            }
        }

        for (Original edge : graph.originals) {
            if (reachable[edge.from()] && !reachable[edge.to()]) {
                actualCut = Math.addExact(
                        actualCut, edge.capacity());
                expectedEdges.add(edge.from() + "->" + edge.to()
                        + "(" + edge.capacity() + ")");
                if (edge.forward().residual != 0) {
                    throw new AssertionError(
                            "Crossing arc not saturated");
                }
            } else if (!reachable[edge.from()]
                    && reachable[edge.to()]
                    && edge.forward().reverse.residual != 0) {
                throw new AssertionError(
                        "Reverse crossing carries flow");
            }
        }

        if (!expectedSourceSide.equals(result.sourceSide())
                || !expectedEdges.equals(result.cutEdges())
                || actualCut != result.cutCapacity()
                || result.maxFlow() != actualCut) {
            throw new AssertionError("Bad cut certificate");
        }
    }

    // Brute-force oracle: check all S containing source, excluding sink.
    // Only used for n <= 10 in tests.
    private static long bruteMinCut(
            Graph graph, int source, int sink) {
        if (graph.n > 10) {
            throw new IllegalArgumentException(
                    "Brute cut only for small graphs");
        }

        long best = Long.MAX_VALUE;
        int masks = 1 << graph.n;

        for (int mask = 0; mask < masks; mask++) {
            if ((mask & (1 << source)) == 0
                    || (mask & (1 << sink)) != 0) {
                continue;
            }

            long capacity = 0L;
            for (Original edge : graph.originals) {
                boolean fromS =
                        (mask & (1 << edge.from())) != 0;
                boolean toS =
                        (mask & (1 << edge.to())) != 0;
                if (fromS && !toS) {
                    capacity = Math.addExact(
                            capacity, edge.capacity());
                }
            }
            best = Math.min(best, capacity);
        }
        return best;
    }

    private static void show(
            String name, int n, long[][] arcs, int source,
            int sink) {
        Graph graph = new Graph(n, arcs);
        Result result = edmondsKarp(graph, source, sink);

        verifyCertificate(graph, source, sink, result);
        if (result.maxFlow() != bruteMinCut(
                graph, source, sink)) {
            throw new AssertionError("Wrong optimum in " + name);
        }

        System.out.println(name
                + " flow=" + result.maxFlow()
                + " cut=" + result.cutCapacity()
                + " S=" + result.sourceSide()
                + " T=" + result.sinkSide()
                + " cutEdges=" + result.cutEdges()
                + " augmentations=" + result.augmentations());
    }

    private static void randomCrossCheck() {
        Random random = new Random(2026L);
        for (int test = 0; test < 300; test++) {
            int n = 2 + random.nextInt(7); // 2..8 vertices.
            int m = random.nextInt(2 * n * n + 1);
            long[][] arcs = new long[m][3];

            for (int i = 0; i < m; i++) {
                arcs[i][0] = random.nextInt(n);
                arcs[i][1] = random.nextInt(n);
                arcs[i][2] = random.nextInt(21);
            }

            int source = random.nextInt(n);
            int sink = random.nextInt(n - 1);
            if (sink >= source) {
                sink++;
            }

            Graph graph = new Graph(n, arcs);
            Result result = edmondsKarp(
                    graph, source, sink);

            verifyCertificate(graph, source, sink, result);
            if (result.maxFlow() != bruteMinCut(
                    graph, source, sink)) {
                throw new AssertionError(
                        "Random mismatch at " + test);
            }
        }
        System.out.println("randomCrossCheck=PASS (300 networks)");
    }

    public static void main(String[] args) {
        show("classic", 6, new long[][]{
            {0,1,16}, {0,2,13}, {1,2,10}, {2,1,4},
            {1,3,12}, {3,2,9}, {2,4,14}, {4,3,7},
            {3,5,20}, {4,5,4}
        }, 0, 5);

        show("parallel", 3, new long[][]{
            {0,1,5}, {0,1,4}, {1,2,6},
            {0,2,2}, {1,1,100}, {1,0,3}
        }, 0, 2);

        show("diamond", 4, new long[][]{
            {0,1,3}, {0,2,2}, {1,3,2},
            {2,3,4}, {1,2,1}
        }, 0, 3);

        show("bottleneck", 4, new long[][]{
            {0,1,10}, {1,3,1},
            {0,2,2}, {2,3,2}
        }, 0, 3);

        show("disconnected", 5, new long[][]{
            {0,1,8}, {1,2,3}, {3,4,9}
        }, 0, 4);

        show("zero", 3, new long[][]{
            {0,1,0}, {0,2,0}, {1,2,5}
        }, 0, 2);

        show("singleEdge", 2, new long[][]{
            {0,1,7}
        }, 0, 1);

        show("noEdges", 2, new long[0][3], 0, 1);

        show("bigCapacity", 2, new long[][]{
            {0,1,5_000_000_000L}
        }, 0, 1);

        try {
            new Graph(2, new long[][]{{0,1,-1}});
            throw new AssertionError("Expected rejection");
        } catch (IllegalArgumentException expected) {
            System.out.println("negativeCapacity=rejected");
        }

        try {
            edmondsKarp(new Graph(2, new long[0][3]), 0, 0);
            throw new AssertionError("Expected rejection");
        } catch (IllegalArgumentException expected) {
            System.out.println("sameSourceSink=rejected");
        }

        randomCrossCheck();
    }
}
~~~

### Compile and Run

Use **JDK 17 or newer**:

~~~bash
javac MaxFlowMinCutDemo.java
java MaxFlowMinCutDemo
~~~

**Deterministic output** — lists formatted according to Java's default `List.toString()`:

~~~text
classic flow=23 cut=23 S=[0, 1, 2, 4] T=[3, 5] cutEdges=[1->3(12), 4->3(7), 4->5(4)] augmentations=3
parallel flow=8 cut=8 S=[0, 1] T=[2] cutEdges=[1->2(6), 0->2(2)] augmentations=3
diamond flow=5 cut=5 S=[0] T=[1, 2, 3] cutEdges=[0->1(3), 0->2(2)] augmentations=3
bottleneck flow=3 cut=3 S=[0, 1] T=[2, 3] cutEdges=[1->3(1), 0->2(2)] augmentations=2
disconnected flow=0 cut=0 S=[0, 1, 2] T=[3, 4] cutEdges=[] augmentations=0
zero flow=0 cut=0 S=[0] T=[1, 2] cutEdges=[0->1(0), 0->2(0)] augmentations=0
singleEdge flow=7 cut=7 S=[0] T=[1] cutEdges=[0->1(7)] augmentations=1
noEdges flow=0 cut=0 S=[0] T=[1] cutEdges=[] augmentations=0
bigCapacity flow=5000000000 cut=5000000000 S=[0] T=[1] cutEdges=[0->1(5000000000)] augmentations=1
negativeCapacity=rejected
sameSourceSink=rejected
randomCrossCheck=PASS (300 networks)
~~~

### Reading the Results and Verification

**classic:** three BFS augmentations, total flow 23. Final cut `S=[0,1,2,4]`, `T=[3,5]` has exactly the three crossing arcs listed, capacity 12+7+4=23. Opposing original arc 3→2 is not counted in cut capacity.

**parallel:** two 0→1 arcs with capacities 5 and 4; they must be managed separately. Arc 1→2 of capacity 6 plus arc 0→2 of capacity 2 form a cut of 8. Self-loop 1→1 of capacity 100 contributes nothing, and original arc 1→0 is a separate valid opposing arc.

**diamond:** various s→t paths give a max flow of 5; a minimum cut right after the source is 3+2=5. Edges inside the T side are not summed.

**bottleneck:** total capacity leaving the source is 12, yet cut `S={0,1}`, `T={2,3}` has capacity only 1+2=3; no more than 3 can be sent because of the two smaller bottlenecks.

**disconnected:** no path from 0 to 4 with positive residual capacity, so max flow is 0 and a min cut of capacity 0 exists. **An empty cut-edge set** is a completely valid case.

**zero:** there are original arcs from S to T with capacity **0**. The program still lists them in `cutEdges`, while both cut capacity and flow are 0. The residual network does not traverse 0-capacity arcs.

**singleEdge, noEdges:** max values are 7 and 0 respectively; they illustrate base cases.

**bigCapacity:** capacity 5 billion exceeds the `int` limit, but `long` holds it. This is why `long` is used for capacities and total flow instead of `int`.

**randomCrossCheck:** runs 300 small networks with random source/sink, integer capacities 0..20, potentially containing self-loops, duplicate arcs, and opposing arcs. Each run compares Edmonds–Karp against an **exhaustive oracle over all S containing source and excluding sink** and verifies flow conservation. Any failure throws `AssertionError`; PASS appears only when all checks succeed.

**API note:** `edmondsKarp` mutates **the residual network in-place on the passed Graph object**. To solve the same input again with a different source/sink, you must create a **new Graph from the original arc list**, rather than reusing a previously solved Graph as if it were in its initial state. Do not call this method twice on the same Graph expecting to “re-retrieve” max flow; the second call starts from the mutated residual network.

## 10. Verifying a Solution as an Independent Certificate

To trust a max-flow result, check **both sides**:

### Flow Side

- Every original arc has used amount `f(e)=c(e)−residualForward(e)` in `[0,c(e)]`.
- Vertices other than s,t satisfy **inflow = outflow**.
- **Net emission at source** equals **net reception at sink**.
- Flow value is nonnegative and matches the reported number.

### Cut Side

- S and T partition all of V, s∈S and t∈T.
- Cut capacity is computed **solely from original S→T arcs**.
- Original S→T arcs are saturated, while original T→S arcs carry no flow.
- Flow value equals cut capacity.

If both hold, the result is optimal **by the theorem**, even without knowing how the program found the solution.

### Why Is the Brute-Force Oracle Independent?

With n vertices and fixed s,t, there are **2^(n−2)** ways to assign each remaining vertex to S or T. For each cut, sum the capacities of original S→T arcs and take the minimum. This method does not use augmenting paths, residual BFS, or the termination theorem to **compute** the oracle answer, making it useful for catching implementation bugs.

Drawback: **O(2^n·E)** time, unsuitable for large networks. Therefore the program uses brute force only when n≤10, on 300 generated networks with n≤8.

**Do not confuse brute force with the main solver:** Edmonds–Karp remains polynomial-time; cut enumeration is solely for unit testing.

## 11. Integrality of Optimal Flow

If all capacities are **nonnegative integers**, starting at 0 flow and augmenting by positive integer bottlenecks preserves integrality of all flow values. Edmonds–Karp returns an **integral** maximum flow.

This is the **integrality theorem** of max flow. It is very useful when one unit of flow represents **an indivisible object**, such as a delivery trip, a unit of work, or a matched pair.

**Do not assume the optimal solution is unique**: there may be multiple distinct integral max flows, and fractional optimal flows may also exist if continuous flow is permitted. Integrality guarantees **there exists an integral solution**, not that all optimal solutions are integral.

With non-integer real capacities, the max-flow min-cut theorem still holds under appropriate mathematical assumptions, but floating-point implementations must address rounding error, near-zero conditions, and termination; the Java program above **accepts only `long` integers** to avoid approximation issues.

## 12. A Cut Is Not Merely a “Blocking Set” of Few Edges

A cut is a **vertex partition**, not a path and not an arbitrary list of chosen edges. The set of cut arcs is determined **from S to T** by that partition.

If you merely pick some edges with small total capacity whose removal **fails to block every s→t path**, that is **not** a valid s–t cut.

If you only count the number of cut arcs, you are solving the **minimum-cardinality cut** problem, which differs from minimum-capacity cut unless all capacities are uniform.

### An Example of Edge Count vs. Capacity

~~~text
Cut A: a single arc of capacity 100
Cut B: three arcs of capacities 2,2,2
~~~

If both are valid s–t cuts of the same network, Cut B has **total capacity 6**, better than Cut A with capacity 100, even though it cuts more arcs. The max flow value is bounded by **6**, not by the arc count 3.

With capacity 1 on every arc, max-flow min-cut becomes a bridge to results on **edge-disjoint paths**, though the exact notion of “disjoint” and how it is modeled must be specified carefully.

## 13. Applications and Model Reductions

### 13.1. Edge-Disjoint Paths

If every original arc has capacity 1, every unit of integral flow can be decomposed into s→t paths. Maximum flow corresponds to the **maximum number of arc-disjoint paths from s to t**, and cut capacity is the minimum number of arcs to remove to block all such paths.

**Be careful with undirected edges:** if each undirected edge may be used **at most once total**, do not blindly replace it with two independent arcs of capacity 1 each and interpret everything as two separate resources. For many single-commodity s–t objectives a valid reduction exists, yet you must verify the shared-capacity model (especially with multiple flows or commodities).

### 13.2. Bipartite Matching

Given two sets L and R, connect super-source s→each vertex in L with capacity 1, each compatible edge L→R with capacity 1, and each vertex in R→t with capacity 1. Each unit of integral flow corresponds to one matched pair; conservation and capacity ensure no vertex is matched more than once.

`maximumMatchingSize = maxflow` in that transformed network. The min-cut theorem also helps interpret optimality certificates related to vertex-cover structures in bipartite graphs when further properties are leveraged.

### 13.3. Multiple Sources and Multiple Sinks

Add a **super-source** connected to the original sources and/or a **super-sink** receiving from the original sinks, with capacities large enough not to artificially throttle the problem.

**Do not blindly set “INF=10^9”** if the real total capacity could exceed it. Choose a safe bound from the input and guard against overflow, or redesign the model. When individual sources/sinks have quotas, the super-source/super-sink arc capacities must represent those exact limits, not necessarily infinity.

### 13.4. Vertex Capacities

If an intermediate vertex v can process at most k units, replace it with **v_in→v_out** of capacity k, redirecting incoming arcs to v_in and outgoing arcs from v_out. This is the **vertex splitting** technique.

If the sink or source also has a quota, handle it per its own specification. A cut in the transformed network may pass through edge v_in→v_out, corresponding to “cutting” a vertex.

### 13.5. Minimum-Cost Problems Differ from Max Flow

Max flow optimizes **throughput**, not **cost per unit of flow**. If arcs also have a per-unit price, **min-cost max-flow** or **minimum-cost flow** requires additional objective terms and a different algorithm.

Similarly, **minimum-capacity cut** differs from weighted **shortest path**: a cut partitions vertices, whereas a path selects a sequence of arcs connecting s→t.

## 14. Edge Cases to Handle

### 14.1. No Path from s to t

If t is unreachable from s via arcs with **positive** capacity, max flow is **0**. In the initial residual network, S is the set of vertices reachable from s; no original S→T arc will have positive capacity, so cut capacity is 0. S may contain multiple vertices, not necessarily only the source.

### 14.2. Zero Capacity

A capacity-0 arc is a **valid arc in the input**, though useless for augmenting paths. It may lie on the boundary of a cut and be listed as a cut arc of **value 0**, leaving the sum unchanged. Dropping these edges when computing residual paths is still correct, but if you want to report all original arcs crossing the cut, you may retain them.

### 14.3. Self-Loops

A self-loop u→u cannot move net flow from s to t; it always lies **internal** to every cut and cannot increase max flow. In implementations using directly linked residual object pairs, a self-loop still forms a valid forward/reverse pair and is automatically skipped by BFS since u is already marked visited during that traversal.

### 14.4. Parallel Arcs and Opposing Arcs

Do not assume `capacity[u][v]` is a single number if the input has parallel arcs and you need per-arc tracking. Parallel capacities can be **summed** for max flow if separate IDs are not needed, but when reporting cut edges or individual flows, keep each arc with its ID.

Original arc u→v and original arc v→u must be recorded as **two independent transport capacities**, in addition to each arc's reverse residual arc.

### 14.5. Source Equals Sink or Missing Terminals

The standard s–t max-flow formulation assumes **s≠t**. If s=t, the notion of “net emitted and received flow” requires a different convention; do not run augmentation from a vertex to itself. The Java code **throws an exception**. For n<2, no valid distinct source/sink pair exists under the API.

### 14.6. Very Large Capacities and Overflow

A single arc may exceed the `int` limit; thus the code uses `long`. Yet **summing multiple arcs** can still exceed `Long.MAX_VALUE`. Then `Math.addExact` throws `ArithmeticException`; a big-integer type like `BigInteger` or bounded totals/values is needed. **Never silently overflow `long`** into negative total flow or wrong cut capacity.

### 14.7. Multiple Maximum Flows or Multiple Minimum Cuts

The theorem guarantees the **optimal value**, not uniqueness of the solution. Two flows may distribute differently across cycles/intermediate nodes while sharing the same |f|; cuts may also have multiple distinct partitions with the same minimum capacity.

When comparing two implementations, compare **max flow value**, **min cut capacity**, and the validity of each solution; do not require every arc to carry the exact same amount or S to be identical unless the problem specifies tie-breaking.

### 14.8. Undirected Graphs

Flow networks in this lesson are directed. When a problem describes an **undirected edge with shared capacity**, clarify the model: does it permit net flow in **both directions subject to one shared limit**, or **two independent arcs each of capacity C**? These two encodings do not represent per-direction flow identically, though some single-commodity s–t max-flow problems can be converted. **Do not apply directed cut-capacity summation without specifying the mapping.**

## 15. Common Mistakes

1. **Counting cut edges instead of summing capacities**.
2. **Adding T→S arcs** into c(S,T), wrong because directed cuts sum only S→T.
3. **Defining |f| as total outgoing arcs from source while forgetting to subtract incoming arcs**.
4. **Forgetting flow conservation at intermediate vertices**; arbitrary amounts on arcs do not guarantee a feasible flow.
5. **Allowing f(e)>c(e)** and still calling it a valid flow.
6. **Allowing f(e)<0 on an original arc** even though the model specifies nonnegative f.
7. **Equating a reverse residual arc with an opposing original arc**, easily overwriting/miscounting in bidirectional inputs.
8. **Failing to create reverse residual arcs**, preventing the algorithm from undoing prior flow allocations.
9. **Failing to update both residual sides after augmentation**, breaking the invariant `forward+reverse=capacity`.
10. **Allowing an augmenting path through an arc with residual=0**, giving Δ=0 and potential infinite loops.
11. **Taking the bottleneck as the maximum capacity**, when it must be the **minimum** on the augmenting path.
12. **Augmenting every arc by the same amount without handling reverse residual direction**, breaking original flow bounds.
13. **Claiming one augmenting path is optimal** without checking for remaining augmenting paths.
14. **Stopping as soon as some arcs from the source are saturated**, without a cut certificate.
15. **Reusing the same visited array across all BFS iterations**, missing newly opened paths when the residual network changes.
16. **Storing only parent vertex** when parallel arcs exist, losing which arc to update.
17. **Computing min cut from post-run residual edges** instead of capacities of **original S→T arcs**.
18. **Taking S as vertices reachable in the original graph** instead of the final residual network.
19. **Thinking an unsaturated S→T arc can exist while t is unreachable**, contradicting reachability of S.
20. **Assuming arbitrary-path Ford–Fulkerson is always polynomial in V,E**, ignoring its pseudo-polynomial bound depending on |f*|.
21. **Running BFS by largest capacity** and calling it Edmonds–Karp; Edmonds–Karp uses fewest **arcs**.
22. **Concluding maxflow=mincut just because two numbers match without verifying valid flow and valid cut**.
23. **Mistaking the capacity (min of edges) of one s→t path for the entire network's max flow**, valid only for a single path with no parallel/other routes.
24. **Treating a shortest s→t path as the optimal flow route**, two different objectives.
25. **Omitting capacity-0 arcs when printing all original cut arcs** without stating the reporting convention.
26. **Failing to handle self-loops and parallel arcs** when building residual pairs.
27. **Calling solve again on a mutated residual network as if it were fresh input**, losing the meaning of measuring from 0 flow.
28. **Not handling source equal to sink**, causing loops or meaningless output.
29. **Using `int` for total flow** when total capacity is very large.
30. **Brute-forcing all cuts on large graphs** as the main solver, leading to exponential time.
31. **Confusing cut capacity with min-cost flow**, whereas min cut is total *capacity* across the boundary.
32. **Treating any arc of a min cut as removable regardless of direction**, whereas directed networks must follow the S→T partition.

## 16. Exercises with Solutions

**Exercise 1.** What does the Max-Flow Min-Cut Theorem state? **Answer:** the maximum value of an s–t flow equals the minimum capacity of an s–t cut.

**Exercise 2.** If a feasible flow of value 11 and a valid cut of capacity 11 are found, do we need to keep searching? **Answer:** no; the inequality |f|≤c(S,T) together with equality proves both are optimal.

**Exercise 3.** Given a cut with S→T arcs of capacities 3 and 7, and a T→S arc of capacity 100. What is the cut capacity? **Answer:** 3+7=10, do not add 100.

**Exercise 4.** Original arc u→v has capacity 12 and flow 5. Forward/reverse residual capacities? **Answer:** forward 7, reverse 5.

**Exercise 5.** If 3 units traverse the reverse residual arc in Exercise 4, what remains of the original flow? **Answer:** 2, because traversing reverse residual corresponds to canceling 3 units of prior flow.

**Exercise 6.** An augmenting path has residual capacities `[8,4,6]`. Largest Δ to augment uniformly along the path? **Answer:** 4, the smallest bottleneck.

**Exercise 7.** Why cannot an augmenting path include an arc with residual=0? **Answer:** the bottleneck would be 0, yielding no increase in flow value.

**Exercise 8.** In the standard 6-vertex network, what is the max flow? **Answer:** 23.

**Exercise 9.** What is the capacity of final cut `S={0,1,2,4}`, `T={3,5}`? **Answer:** `12+7+4=23`.

**Exercise 10.** Is arc 3→2 of capacity 9 added to the cut in Exercise 9? **Answer:** no; it goes from T back to S.

**Exercise 11.** Why does the set reachable from source in the **final residual network** yield a min cut? **Answer:** no positive S→T residual arc remains; original S→T arcs are saturated, original T→S arcs carry no flow; net flow equals cut capacity.

**Exercise 12.** In the code, does BFS traverse arcs with residual 0? **Answer:** no; only `residual>0`.

**Exercise 13.** When does Edmonds–Karp stop? **Answer:** when BFS can no longer find an augmenting path from s to t.

**Exercise 14.** How is Edmonds–Karp time complexity usually written? **Answer:** O(VE²), with O(V+E) memory.

**Exercise 15.** If a network has two parallel arcs 0→1 with capacities 5 and 4, can total flow through them be 9 if the rest has enough capacity? **Answer:** yes; the two arcs are separate resources, total capacity 9.

**Exercise 16.** If arc 1→2 only has capacity 6 and direct arc 0→2 has capacity 2, with the rest as in the parallel example, what is max flow? **Answer:** 8, certified by the cut consisting of 1→2 (6) and 0→2 (2).

**Exercise 17.** Does a self-loop s→s of capacity 1000 increase max flow to t? **Answer:** no; it moves no net flow across a cut or to the sink.

**Exercise 18.** If no s→t path of positive residual arcs exists from the start, what is max flow? **Answer:** 0.

**Exercise 19.** Why store a reference to the exact residual arc as parent when parallel arcs exist? **Answer:** because each arc has its own residual and reverse arc; knowing only the parent vertex does not identify which arc to update.

**Exercise 20.** Must every S→T arc of a min cut after max flow be saturated? **Answer:** yes, for a valid max flow and min cut, because any positive remaining residual would make net flow strictly less than cut capacity.

**Exercise 21.** Why must an original T→S arc carry 0 flow on a min cut after max flow? **Answer:** reverse flow across the boundary reduces net flow, so to equal cut capacity it must be 0.

**Exercise 22.** Does Edmonds–Karp require integer capacities to terminate? **Answer:** no; augmentation count has a polynomial bound in graph structure via shortest-path BFS, unlike arbitrary path selection. The Java code here uses `long` integers for exact representation.

**Exercise 23.** If all capacities are integers, does an integral max-flow solution exist? **Answer:** yes, because starting from integral 0 flow preserves integrality across integral bottlenecks.

**Exercise 24.** With n vertices and fixed s,t, how many candidate sets S exist when enumerating all cuts? **Answer:** `2^(n−2)`, since s is always in S, t is always in T, and the remaining n−2 vertices are chosen independently.

**Exercise 25.** A program prints flow=9, cut=9 yet violates conservation at an intermediate vertex. Is optimality proved? **Answer:** no; that “flow” is not a feasible flow, so the theorem does not apply.

**Exercise 26.** How to cap throughput through an intermediate vertex at k? **Answer:** split v into v_in and v_out, add arc v_in→v_out with capacity k, and route original arcs through the new vertex pair.

**Exercise 27.** Do max flow and min-cost max-flow share the same objective? **Answer:** no; one maximizes throughput, while the other also minimizes cost among flows meeting the requirement.

**Exercise 28.** If after max flow we take S as vertices reachable from s in the **original graph** instead of the residual network, do we always get a min cut? **Answer:** no. You must use **the final positive residual arcs** to ensure S→T arcs are saturated.

## 17. Theorem and Implementation Checklist

1. **Directed graph and nonnegative capacities?** If undirected or with lower bounds, remodel accordingly.
2. **Source s and sink t distinct and within vertex range?**
3. **Capacity c and flow f distinguished on every arc?**
4. **Flow conservation satisfied at every vertex other than s,t?**
5. **Flow value defined as net emission from source, not merely outgoing sum?**
6. **Cut S/T has s in S and t in T?**
7. **Cut capacity sums only original S→T arcs, not T→S?**
8. **Paired forward and reverse residual arcs created for every original arc?**
9. **Parallel and opposing arcs kept independent and paired with exact reverse?**
10. **BFS finds augmenting paths only via residual>0 and resets visited each iteration?**
11. **Bottleneck takes min over residual arcs on the exact augmenting path?**
12. **When augmenting, subtract from traversed arc's residual and add to its reverse?**
13. **Stop only when no augmenting path remains, not arbitrarily?**
14. **After stopping, is S computed by BFS/DFS in the positive residual network?**
15. **Is cut recomputed from original capacities and maxFlow=cutCapacity verified?**
16. **Are flow capacity/conservation and cut validity verified before claiming optimality?**
17. **Tested small n, disconnected, capacity=0, parallel, antiparallel, self-loop, invalid terminals, and large capacities?**
18. **Considered O(VE²) complexity, O(V+E) memory, and `long` overflow?**
19. **With multiple sources/sinks or vertex caps, transformed via super-source/sink or vertex splitting with exact capacities?**
20. **Distinguished max flow from shortest path, minimum-cardinality cut, and min-cost flow?**

**Key Takeaway:** every **feasible flow** never exceeds the capacity of **any s–t cut**. After augmenting along paths in the **residual network** until **no augmenting path remains**, the vertices reachable from the source in the residual network form a **minimum cut**, whose capacity **equals the maximum flow**. Reverse residual arcs allow revising earlier choices; cuts are measured by the **capacity of original S→T arcs**, not by counting edges or adding reverse T→S arcs.
