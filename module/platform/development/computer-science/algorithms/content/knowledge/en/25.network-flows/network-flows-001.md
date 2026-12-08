# Flow Networks, Capacity, and the Conservation Condition

A **flow network** is a **directed graph** with capacities on its edges. We want to transport a quantity of resource — water, goods, data, or units of work — from a **source s** to a **sink t** without exceeding the transport capability of each edge. Crucially: at every intermediate vertex, the total **incoming flow must equal the total outgoing flow**. An assignment of values to edges is a **feasible flow** only if it simultaneously satisfies the **capacity constraint** and **flow conservation**.

This is the foundation for learning **Ford–Fulkerson, Edmonds–Karp, Dinic, min-cut, bipartite matching**, and constrained transportation problems. This lesson belongs to the **Network Flows** topic in Computer Science Algorithms and thoroughly covers the meaning of flow, verification formulas, the residual network with reverse edges, how flow is augmented, and a Java 17 program verifying correctness.

## 1. Mathematical Model

A standard flow network consists of:

- A vertex set `V` and a **directed edge** set `E`.
- Two distinct vertices: a **source s** and a **sink t**, `s\ne t`.
- A **capacity** `c(e)\ge0` for each edge `e\in E`. Capacity specifies the **upper bound** on the amount of resource traveling along that edge.
- A **flow** `f(e)` on each edge, representing the amount of resource **actually sent** through the edge.

In this lesson and program, `c(e)` is a **nonnegative `long` integer**; residual-network-based algorithms still apply to certain real-valued capacity models provided arithmetic precision and termination conditions are handled appropriately. With integer capacities, every augmentation step uses an integer bottleneck and an optimal solution can take **integer values**.

**Capacity is not flow.** An edge `u\to v` having capacity 10 does not mean 10 units are already being sent: you may send 0, 3, or 10, as long as the whole network satisfies the constraints.

### Edge Direction Matters

If the input has an edge `u\to v`, you may send flow **from u to v**. You must not infer a real edge `v\to u` with the same capacity. The algorithm will have a **reverse edge in the residual network** used to **cancel previously sent flow**, but that edge is **not** a new transport route granted real capacity in the input data.

If the input contains both `u\to v` and `v\to u`, they are **two independent real edges**, each with its own capacity and flow. If there are multiple parallel edges `u\to v`, they must also be handled as separate edges, or have their capacities merged deliberately and arithmetic-safely.

## 2. Two Conditions of a Feasible Flow

We use the **per-edge flow** model `f(e)` for each real edge e. A network may contain parallel edges, so summation notation must be understood as **summing over each edge**, not merely over each vertex pair.

### Condition 1 — Capacity Constraint

For every real edge `e`:

\[
\boxed{0\le f(e)\le c(e).}
\]

For example, for an edge `1\to3` with `c=5`:
- `f=0` is capacity-valid, though conservation across the network must still be checked.
- `f=4` is capacity-valid.
- `f=5` is **saturated**.
- `f=6` violates capacity.
- `f=-1` violates the per-real-edge flow model.

If an edge has `c=0`, then `f=0` is forced; this edge cannot transport any resource. If there is a self-loop `u\to u`, the incoming and outgoing amounts at the same vertex are equal; it does not contribute to increasing net flow from s to t. The sample program accepts self-loops, but residual-network BFS does not use them to advance to another vertex.

### Condition 2 — Flow Conservation at Intermediate Vertices

For every vertex `v\notin\{s,t\}`:

\[
\boxed{\sum_{e:\,to(e)=v} f(e)
=\sum_{e:\,from(e)=v} f(e).}
\]

That is, **total inflow = total outflow**. An intermediate vertex cannot generate or lose resource on its own.

For example, at vertex 3:
- It receives 2 units from 1 and 3 units from 2, for a total inflow of 5.
- It must send out a total of 5, for instance 4 to 4 and 1 to t.
- If it only sends out 4, the configuration is **not a feasible flow**, even if no edge exceeds its capacity.

**Conservation does not mean individual edges carry equal amounts.** A vertex can split or merge streams. Only the **total** inflow and **total** outflow must be equal.

### The Two Special Vertices s and t

The source s is allowed to have a **net outflow**; the sink t is allowed to have a **net inflow**. You should not simply take total flow leaving s when s has real incoming edges, or simply take total flow entering t when t has real outgoing edges.

Definition of **flow value**:

\[
\boxed{|f|=
\sum_{e:\,from(e)=s}f(e)
-\sum_{e:\,to(e)=s}f(e).}
\]

At the same time, from conservation at the other vertices:

\[
\boxed{|f|=
\sum_{e:\,to(e)=t}f(e)
-\sum_{e:\,from(e)=t}f(e).}
\]

To understand this formula, define `balance[v] = outflow(v)-inflow(v)`. Then:

| Vertex | Condition |
| --- | --- |
| Source s | `balance[s]=|f|` |
| Sink t | `balance[t]=−|f|` |
| Every other vertex | `balance[v]=0` |

We are usually interested in s-to-t flows with `|f|\ge0`. The initial state where **all f(e)=0** is always a feasible flow, with value 0.

### Why Does Net Flow at s Equal Net Flow at t?

In the sum:

\[
\sum_{v\in V}\big(outflow(v)-inflow(v)\big),
\]

each edge e contributes `+f(e)` once at its tail and `−f(e)` once at its head, so the sum equals 0. All intermediate vertices have balance 0, which implies `balance[s]+balance[t]=0`, meaning the two flow value formulas are equal.

This argument still holds when the network has parallel edges, edges entering the source or leaving the sink, or self-loops.

## 3. Distinguishing “Can Pass Through” from “Feasible Flow”

A beginner might only check `0\le f(e)\le c(e)` on each edge and conclude it is valid. This is **not enough**, because edges are also coupled **through intermediate vertices**.

Example:

~~~text
s=0 --(capacity 5)--> 1 --(capacity 3)--> t=2
~~~

If we set `f(0\to1)=5` and `f(1\to2)=3`:
- Neither edge exceeds its capacity.
- But vertex 1 receives 5 and only sends out 3: **violating conservation**.

A feasible flow can set **both edges to 3**, giving a value of 3. The total amount that can be sent from s to t is limited by the narrowest edge along the path.

### Paths and Bottlenecks

If there is an augmenting path `P` along which every residual edge still has capacity, we can only augment flow along the path by:

\[
\Delta=\min_{e\in P}c_f(e).
\]

`\Delta` is called the **bottleneck**. If the residual capacities along the path are [7,4,5], the bottleneck is 4; we cannot augment by 5 or 7 because the second edge only has 4 remaining.

The conservation condition explains why we augment by **the same amount \Delta** along the entire path from s to t: at each intermediate vertex on the path, an incoming amount is offset by the exact same outgoing amount.

## 4. The Maximum Flow Problem

Once we understand what a feasible flow is, we can ask the optimization question:

> Among all flow assignments satisfying capacity and conservation, find a flow with the **maximum value |f|** from s to t.

**A feasible flow is not necessarily maximum.** For instance, at the start f=0 is always feasible; if there is a path from s to t with positive residual capacity, we can increase the value.

In the simple network `s\to1` of capacity 5, `1\to t` of capacity 3:
- Flow 0 is feasible.
- Flow 2 is feasible, but **not yet maximum**.
- Flow 3 is feasible and **maximum**.

The question “what is the maximum total?” differs from “how much is each edge allowed to carry?”; having only capacities without a flow configuration does not allow checking conservation.

### Circulations Can Exist

A feasible flow in a general network may include cycles (**circulations**) while intermediate vertices still conserve flow. Such circulations do not necessarily increase the s–t flow value; for instance, sending 1 unit around a cycle a→b→c→a leaves the balance of all three vertices equal to 0.

Augmenting-path algorithms starting from 0 flow typically do not need to deliberately create flow cycles; however, when defining the set of feasible flows, one must not assume that every edge carrying positive flow belongs to a simple path from s to t.

## 5. The Residual Network — The Ability to Adjust Flow

This is the crucial concept for both preserving feasibility and being able to **revise a previous decision**.

For each **real edge** e = u→v with capacity c and current flow f, create two **residual edges**:

1. **Forward direction u→v**, residual capacity:

\[
c_f^{forward}(u,v)=c-f.
\]

   This is the maximum amount by which flow on the real edge can still be **increased**.

2. **Reverse direction v→u**, residual capacity:

\[
c_f^{reverse}(v,u)=f.
\]

   This is the maximum amount of flow previously sent on real edge u→v that can be **canceled**.

**Initially f=0:** forward residual equals c, and reverse residual equals 0. When augmenting by \Delta across a forward residual edge, real flow f increases by \Delta; when augmenting across a reverse residual edge, real flow f decreases by \Delta.

### Two Updates on a Residual Edge Pair

Suppose a residual edge `e` is used on an augmenting path with amount \Delta:

~~~text
e.residual -= delta
e.reverse.residual += delta
~~~

This applies to both forward **and** reverse residual edges. In particular, if e is the reverse edge of a real edge, the update above automatically **reduces the real flow** on the original edge.

For a pair of edges associated with an original real edge of capacity c:

\[
residual_{forward}+residual_{reverse}=c.
\]

We deduce:

\[
f=c-residual_{forward}=residual_{reverse}.
\]

Both quantities remain nonnegative when we only augment along residual edges with `residual>0` and do not exceed the bottleneck.

### A Reverse Residual Edge Is Not a Real Input Edge

If the network **does not have a real edge v→u**, the residual network can still contain an edge v→u after flow is sent on u→v. It **does not allow freely shipping goods along a new route**; it only represents the right to **retract** part of the already-sent flow.

If the network **has both real edges u→v and v→u**, we must distinguish:
- the forward residual edge of real edge u→v;
- the reverse residual edge of real edge u→v;
- the forward residual edge of real edge v→u;
- the reverse residual edge of real edge v→u.

A safe implementation creates a **separate reverse-linked object pair for each real edge**, rather than relying on looking up a single opposite edge by the two endpoints. This supports parallel edges and opposing real edges without mixing up capacities.

## 6. Example Where a Reverse Edge Is Required to Reroute Flow

Consider a 6-vertex network, s=0 and t=5:

~~~text
0 → 1 (1) → 3 (1) → 5 (1)
|     \
|      → 4 (1) → 5 (1)
↓
2 (1) → 3 (1)
~~~

Real edges in exact insertion order:

| Edge | Capacity |
| --- | ---: |
| 0→1 | 1 |
| 0→2 | 1 |
| 1→3 | 1 |
| 1→4 | 1 |
| 2→3 | 1 |
| 3→5 | 1 |
| 4→5 | 1 |

### First Augmenting Path

BFS on the residual network finds a shortest path by edge count:

~~~text
0 → 1 → 3 → 5
~~~

Bottleneck = 1. Send one unit:
- f(0→1)=1.
- f(1→3)=1.
- f(3→5)=1.

The current flow value is **1**. This configuration satisfies capacity and conservation, yet is not maximum.

### Looking Only at Remaining Forward Edges

After the first step, edge 0→2 still has capacity 1 and edge 2→3 also has 1, but 3→5 is already saturated. If we **do not allow canceling/adjusting** the flow on 1→3, it appears no further path from 0 to 5 can be found.

This is why the algorithm **cannot simply delete used capacities and move on**. It must build a residual network with reverse edges.

### Second Augmenting Path

Since f(1→3)=1, there exists a **reverse residual edge 3→1 with residual capacity 1**. The next BFS finds:

~~~text
0 → 2 → 3 → 1 → 4 → 5
             ^
      3→1 is the REVERSE residual edge of 1→3
~~~

Bottleneck = 1. Augment along the path:
- Real flow f(0→2) increases from 0 to 1.
- f(2→3) increases from 0 to 1.
- Traversing reverse residual edge **3→1** **decreases f(1→3) from 1 to 0**.
- f(1→4) increases from 0 to 1.
- f(4→5) increases from 0 to 1.

Real edge 3→5 keeps flow 1. Flow is **rerouted**, without ever creating a negative flow on real edge 1→3.

### Final Flow Configuration

| Real edge | f/c after two augmentations |
| --- | --- |
| 0→1 | 1/1 |
| 0→2 | 1/1 |
| 1→3 | 0/1 |
| 1→4 | 1/1 |
| 2→3 | 1/1 |
| 3→5 | 1/1 |
| 4→5 | 1/1 |

There are two flow-carrying paths:
- `0→1→4→5`: 1 unit.
- `0→2→3→5`: 1 unit.

Total value from s is **2**. At every intermediate vertex 1,2,3,4, inflow = outflow = 1. Source 0 has outflow 2, and sink 5 has inflow 2.

The total capacity of edges leaving source 0 is `1+1=2`, so no flow greater than 2 can exist. Having reached 2, this is a **maximum flow**.

### What Must Not Be Misunderstood

The second augmenting path `0→2→3→1→4→5` is a **path in the residual network**, not an original physical transport path. Edge 3→1 in it **only cancels flow on real edge 1→3**. The final flow decomposes into the two real paths above and fully satisfies both feasibility conditions.

## 7. Augmenting Flow Along a Residual Path and Conservation

Suppose f is initially a feasible flow. Choose a directed path in the residual network from s to t with all positive residual capacities. Set:

\[
\Delta=\min\{residual(e):e\text{ is on the path}\}>0.
\]

Update each traversed residual edge pair by subtracting \Delta from the used edge and adding \Delta to its reverse counterpart.

**Capacity preserved:** since \Delta is no greater than the residual capacity of any used edge, its new residual is nonnegative. The forward/reverse residual pair still sums to c, so the real flow stays in `[0,c]`.

**Conservation preserved:** at each intermediate vertex on the augmenting path, exactly one path edge enters and one path edge leaves (if BFS takes a simple path). The net effect at the vertex is 0, even when a step across a reverse residual edge corresponds to **decreasing** a real flow. The source increases net outflow by \Delta, and the sink increases net inflow by \Delta.

**Value increases:** after one augmentation:

\[
|f_{new}|=|f_{old}|+\Delta.
\]

Starting from the zero flow, every step preserves feasibility. This explains augmenting-path algorithms without needing to re-check every vertex at each step; nevertheless, verifying after completion is very useful for catching implementation bugs.

## 8. s–t Cuts and the Upper Bound on Every Flow

An **s–t cut** partitions the vertices into two disjoint sets `S` and `T=V\setminus S` such that `s\in S` and `t\in T`.

**Cut capacity**:

\[
\boxed{c(S,T)=\sum_{\substack{e=(u,v)\in E\\u\in S,\,v\in T}}c(e).}
\]

**Only count real edges going from S to T.** Do not add edges going from T to S when computing the capacity of a cut. Self-loops cannot cross the boundary and therefore contribute no cut capacity.

In the two-path network 0→1 and 0→2 from Section 6, choose:
- `S=\{0\}`,
- `T=\{1,2,3,4,5\}`.

Only the two real edges 0→1 and 0→2 go from S to T, each of capacity 1, so **c(S,T)=2**.

### Why Is Every Flow Bounded by Every Cut?

Total net flow going from S to T:

\[
|f|=\sum_{e:S\to T}f(e)-\sum_{e:T\to S}f(e).
\]

Every real flow is nonnegative, so:

\[
|f|\le\sum_{e:S\to T}f(e)
\le\sum_{e:S\to T}c(e)=c(S,T).
\]

Therefore:

\[
\boxed{|f|\le c(S,T)\text{ for every }s-t\text{ cut}.}
\]

This is a **global upper bound**, independent of how augmenting paths are chosen. A feasible flow that achieves the capacity of **some cut** is guaranteed to be maximum.

### Max-Flow Min-Cut Theorem

In a network with nonnegative capacities:

\[
\boxed{\max\{|f|:f\text{ feasible}\}
=\min\{c(S,T):(S,T)\text{ is an }s-t\text{ cut}\}.}
\]

It is not merely “no forward path found”; the true stopping condition is **no augmenting path remains from s to t in the entire residual network**, including reverse edges.

When no augmenting path remains, let S be the set of vertices **still reachable from s via positive residual edges**, and T be the rest. Sink t belongs to T. For each real edge from S to T, its forward residual must be 0, so that edge is **saturated**. For each real edge from T to S, if it carried positive flow then the reverse residual from S to T would be positive, contradicting the construction of S; thus these edges carry 0 flow. Therefore:

\[
|f|=c(S,T).
\]

Combined with the upper bound over all cuts, f is a maximum flow and (S,T) is a minimum cut. This is a directly verifiable optimality certificate.

## 9. From Concepts to the Edmonds–Karp Algorithm

**Edmonds–Karp** is an implementation of the Ford–Fulkerson method that always uses **BFS to select a shortest augmenting path by edge count in the residual network**.

Procedure:

1. Initialize all real flows to 0. For each real edge of capacity c, create forward residual c and reverse residual 0.
2. Run BFS from s over residual edges with `residual>0`, storing the **residual edge used to reach each vertex** (*parent edge*), not just the parent vertex.
3. If BFS does not reach t, stop.
4. Trace back from t to s via parent edges, taking the smallest bottleneck on the path.
5. For each residual edge e on the path: `e.residual-=bottleneck`, `e.reverse.residual+=bottleneck`.
6. Add bottleneck to the flow value, then run BFS again.
7. Upon stopping, find the vertices reachable from s in the residual network. That is the set S of a **min-cut**.

### Why Store the Parent Edge Instead of Only the Parent Vertex?

Because there may be **multiple parallel edges** `u→v` with distinct capacities. Each residual edge has its own reverse object. Storing the **edge object** itself allows updating the exact residual pair during augmentation; knowing only `parent[v]=u` is insufficient to determine which edge was used.

In a network with **both real edges u→v and v→u**, storing the parent edge also avoids confusing an opposing real edge with a **reverse residual edge**.

### Complexity

One BFS over an adjacency list takes `O(V+E)`. The Edmonds–Karp theorem guarantees `O(VE)` augmentations, so:

\[
\boxed{T_{\text{Edmonds–Karp}}=O(VE^2)}
\]

in standard notation for a graph with V vertices and E edges (counting the residual network within a constant factor). Memory for the residual network, queue, and parent array is **O(V+E)**.

The bound `O(VE^2)` differs from basic Ford–Fulkerson with arbitrary path selection, which typically has an `O(E|f^*|)` bound for integer capacities when each augmentation sends at least one unit. Using BFS gives Edmonds–Karp a polynomial guarantee **independent of the numerical values of capacities**. For very large networks, one can study **Dinic** or **push–relabel** algorithms next.

## 10. Java 17: Residual Network with Paired Edges and Conservation Check

The following code is a **standalone program**:

- Each real edge creates **two Edge objects** linked via the `reverse` field. Opposing or parallel real edges **are never conflated**.
- Maintains a separate `original` list of **real** edges to compute actual flow, verify capacity bounds, and compute min-cut.
- BFS in the residual network only traverses edges with `residual>0`. Array `parentEdge[]` stores the specific residual edge object.
- After finding max flow, constructs `sourceSide` containing vertices still reachable from s in the residual network and computes the cut capacity.
- `validFlow` checks `0<=f<=c` for every real edge, flow conservation at every vertex, source/sink values, and the min-cut certificate.
- Tests examples requiring flow cancellation, bidirectional real edges, parallel edges, self-loops, graphs with no s–t path, negative capacity, and source equal to sink.
- A small test suite compares max-flow against a **brute-force min-cut oracle over all subsets S**.

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.StringJoiner;

public class FlowCapacityConservationDemo {
    static final class Edge {
        final int from;
        final int to;
        final long capacity;
        final boolean original;
        long residual;
        Edge reverse;

        Edge(int from, int to, long capacity,
                long residual, boolean original) {
            this.from = from;
            this.to = to;
            this.capacity = capacity;
            this.residual = residual;
            this.original = original;
        }
    }

    record Result(long value, long cutCapacity,
            boolean[] sourceSide, List<String> steps) {}

    static final class Network {
        final int n;
        final List<List<Edge>> adj;
        final List<Edge> original = new ArrayList<>();

        Network(int n) {
            if (n <= 0) {
                throw new IllegalArgumentException(
                        "Network needs vertices");
            }
            this.n = n;
            this.adj = new ArrayList<>();
            for (int i = 0; i < n; i++) {
                adj.add(new ArrayList<>());
            }
        }

        void addArc(int from, int to, long capacity) {
            if (from < 0 || from >= n
                    || to < 0 || to >= n) {
                throw new IllegalArgumentException("Invalid vertex");
            }
            if (capacity < 0) {
                throw new IllegalArgumentException(
                        "Capacity must be nonnegative");
            }

            Edge forward = new Edge(
                    from, to, capacity, capacity, true);
            Edge backward = new Edge(
                    to, from, 0, 0, false);
            forward.reverse = backward;
            backward.reverse = forward;

            // Ke ca self-loop va cap canh song song.
            adj.get(from).add(forward);
            adj.get(to).add(backward);
            original.add(forward);
        }

        void checkTerminals(int s, int t) {
            if (s < 0 || s >= n || t < 0 || t >= n) {
                throw new IllegalArgumentException(
                        "Invalid source or sink");
            }
            if (s == t) {
                throw new IllegalArgumentException(
                        "Source and sink must differ");
            }
        }

        Edge[] bfsParent(int s, int t) {
            Edge[] parent = new Edge[n];
            boolean[] seen = new boolean[n];
            ArrayDeque<Integer> queue = new ArrayDeque<>();

            seen[s] = true;
            queue.addLast(s);
            while (!queue.isEmpty() && !seen[t]) {
                int u = queue.removeFirst();
                for (Edge e : adj.get(u)) {
                    if (e.residual <= 0 || seen[e.to]) {
                        continue;
                    }
                    seen[e.to] = true;
                    parent[e.to] = e;
                    queue.addLast(e.to);
                    if (e.to == t) break;
                }
            }
            return seen[t] ? parent : null;
        }

        boolean[] reachableInResidual(int s) {
            boolean[] seen = new boolean[n];
            ArrayDeque<Integer> queue = new ArrayDeque<>();
            queue.addLast(s);
            seen[s] = true;

            while (!queue.isEmpty()) {
                int u = queue.removeFirst();
                for (Edge e : adj.get(u)) {
                    if (e.residual > 0 && !seen[e.to]) {
                        seen[e.to] = true;
                        queue.addLast(e.to);
                    }
                }
            }
            return seen;
        }

        static String showPath(List<Integer> path) {
            StringJoiner out = new StringJoiner("->");
            for (int v : path) out.add(Integer.toString(v));
            return out.toString();
        }

        Result maxFlow(int s, int t) {
            checkTerminals(s, t);
            long value = 0;
            List<String> steps = new ArrayList<>();

            while (true) {
                Edge[] parent = bfsParent(s, t);
                if (parent == null) break;

                long delta = Long.MAX_VALUE;
                List<Integer> reversedPath = new ArrayList<>();
                List<String> reversedBackwardSteps =
                        new ArrayList<>();
                reversedPath.add(t);

                for (int v = t; v != s; ) {
                    Edge e = parent[v];
                    delta = Math.min(delta, e.residual);
                    if (!e.original) {
                        reversedBackwardSteps.add(
                                e.from + "->" + e.to);
                    }
                    v = e.from;
                    reversedPath.add(v);
                }
                Collections.reverse(reversedPath);
                Collections.reverse(reversedBackwardSteps);

                for (int v = t; v != s; ) {
                    Edge e = parent[v];
                    e.residual =
                            Math.subtractExact(e.residual, delta);
                    e.reverse.residual = Math.addExact(
                            e.reverse.residual, delta);
                    v = e.from;
                }
                value = Math.addExact(value, delta);

                steps.add("path=" + showPath(reversedPath)
                        + " delta=" + delta + " reverse="
                        + (reversedBackwardSteps.isEmpty()
                           ? "none"
                           : String.join(",", reversedBackwardSteps)));
            }

            boolean[] side = reachableInResidual(s);
            long cutCapacity = 0;
            for (Edge e : original) {
                if (side[e.from] && !side[e.to]) {
                    cutCapacity = Math.addExact(
                            cutCapacity, e.capacity);
                }
            }
            return new Result(
                    value, cutCapacity, side, List.copyOf(steps));
        }

        // Chi duyet CANH THAT, khong tinh canh du 2 lan.
        boolean validFlow(int s, int t, Result result) {
            long[] balance = new long[n];
            for (Edge e : original) {
                long f = Math.subtractExact(
                        e.capacity, e.residual);
                if (f < 0 || f > e.capacity
                        || e.reverse.reverse != e
                        || e.reverse.residual != f) {
                    return false;
                }
                balance[e.from] = Math.addExact(
                        balance[e.from], f);
                balance[e.to] = Math.subtractExact(
                        balance[e.to], f);
            }

            for (int v = 0; v < n; v++) {
                if (v != s && v != t && balance[v] != 0) {
                    return false;
                }
            }
            return balance[s] == result.value()
                    && balance[t] == -result.value()
                    && !result.sourceSide()[t]
                    && result.cutCapacity() == result.value();
        }

        String originalFlows() {
            StringJoiner out = new StringJoiner(
                    ", ", "[", "]");
            for (Edge e : original) {
                long f = Math.subtractExact(
                        e.capacity, e.residual);
                out.add(e.from + "->" + e.to
                        + ":" + f + "/" + e.capacity);
            }
            return out.toString();
        }
    }

    static String showSide(boolean[] side) {
        StringJoiner out = new StringJoiner(
                ", ", "[", "]");
        for (int v = 0; v < side.length; v++) {
            if (side[v]) out.add(Integer.toString(v));
        }
        return out.toString();
    }

    // Oracle min-cut doc lap: thu tat ca tap S chua s,
    // khong chua t. Dung chi cho mang nho n <= 7.
    static long minCutOracle(
            Network net, int s, int t) {
        long best = Long.MAX_VALUE;
        for (int mask = 0; mask < (1 << net.n); mask++) {
            if ((mask & (1 << s)) == 0
                    || (mask & (1 << t)) != 0) {
                continue;
            }
            long cut = 0;
            for (Edge e : net.original) {
                boolean insideU =
                        (mask & (1 << e.from)) != 0;
                boolean insideV =
                        (mask & (1 << e.to)) != 0;
                if (insideU && !insideV) {
                    cut = Math.addExact(cut, e.capacity);
                }
            }
            best = Math.min(best, cut);
        }
        return best;
    }

    static int randomState = 20261110;

    // LCG xac dinh, tinh theo so nguyen 32-bit khong dau.
    static int randomInt(int bound) {
        randomState = randomState * 1664525 + 1013904223;
        return (int) (Integer.toUnsignedLong(randomState)
                % bound);
    }

    static int verifySmallNetworks() {
        int checked = 0;

        // n=2,3: moi canh u->v (u!=v) co cap 0,1,2.
        // n=4: tat ca 2^12 tap canh, cap duong
        // duoc chon xac dinh tu hai dau mut.
        for (int n = 2; n <= 4; n++) {
            int pairs = n * (n - 1);
            int base = n <= 3 ? 3 : 2;
            int total = 1;
            for (int i = 0; i < pairs; i++) total *= base;

            for (int code = 0; code < total; code++) {
                Network net = new Network(n);
                int x = code;
                for (int u = 0; u < n; u++) {
                    for (int v = 0; v < n; v++) {
                        if (u == v) continue;
                        int digit = x % base;
                        x /= base;
                        int capacity = n <= 3
                                ? digit
                                : digit * (1 + (u * 7 + v * 3) % 4);
                        if (capacity > 0) {
                            net.addArc(u, v, capacity);
                        }
                    }
                }

                Result actual = net.maxFlow(0, n - 1);
                if (!net.validFlow(0, n - 1, actual)
                        || actual.value()
                           != minCutOracle(net, 0, n - 1)) {
                    throw new AssertionError(
                            "Mismatch n=" + n + " code=" + code);
                }
                checked++;
            }
        }

        // Them 1.600 mang xac dinh, co cap 0,
        // self-loop, canh song song va canh nguoc chieu.
        for (int test = 0; test < 1600; test++) {
            int n = 2 + randomInt(6);
            int m = randomInt(24);
            Network net = new Network(n);
            for (int i = 0; i < m; i++) {
                int u = randomInt(n);
                int v = randomInt(n);
                int capacity = randomInt(13);
                net.addArc(u, v, capacity);
            }

            Result actual = net.maxFlow(0, n - 1);
            if (!net.validFlow(0, n - 1, actual)
                    || actual.value()
                       != minCutOracle(net, 0, n - 1)) {
                throw new AssertionError(
                        "Random mismatch test=" + test);
            }
            checked++;
        }
        return checked;
    }

    static Network make(int n, long[][] arcs) {
        Network net = new Network(n);
        for (long[] arc : arcs) {
            net.addArc((int) arc[0], (int) arc[1], arc[2]);
        }
        return net;
    }

    static Result report(String name, Network net,
            int s, int t) {
        Result result = net.maxFlow(s, t);
        System.out.println(name + " maxFlow=" + result.value()
                + " cut=" + result.cutCapacity()
                + " sourceSide=" + showSide(result.sourceSide()));
        System.out.println(name + " valid="
                + net.validFlow(s, t, result));
        return result;
    }

    public static void main(String[] args) {
        Network reroute = make(6, new long[][]{
            {0,1,1}, {0,2,1}, {1,3,1}, {1,4,1},
            {2,3,1}, {3,5,1}, {4,5,1}
        });
        Result first = report("reroute", reroute, 0, 5);
        for (int i = 0; i < first.steps().size(); i++) {
            System.out.println("reroute augment" + (i + 1)
                    + " " + first.steps().get(i));
        }
        System.out.println("reroute arcs="
                + reroute.originalFlows());

        report("antiparallel", make(4, new long[][]{
            {0,1,5}, {0,2,3}, {1,2,2}, {2,1,4},
            {1,3,4}, {2,3,4}, {0,3,0}
        }), 0, 3);

        report("parallel", make(3, new long[][]{
            {0,1,2}, {0,1,3}, {1,2,4}, {0,2,1}
        }), 0, 2);

        report("selfLoop", make(3, new long[][]{
            {0,0,99}, {0,1,3}, {1,2,2}, {0,2,1}
        }), 0, 2);

        report("disconnected", make(4, new long[][]{
            {0,1,4}, {2,3,7}, {1,0,9}
        }), 0, 3);

        try {
            Network invalid = new Network(2);
            invalid.addArc(0, 1, -1);
            throw new AssertionError("Negative cap accepted");
        } catch (IllegalArgumentException ex) {
            System.out.println("negativeRejected=" + ex.getMessage());
        }

        try {
            Network invalid = new Network(1);
            invalid.maxFlow(0, 0);
            throw new AssertionError("Same s/t accepted");
        } catch (IllegalArgumentException ex) {
            System.out.println("sameEndpointRejected="
                    + ex.getMessage());
        }

        System.out.println(
                "testedNetworks=" + verifySmallNetworks());
    }
}
~~~

Save as **FlowCapacityConservationDemo.java**. Run with **JDK 17 or newer**:

~~~bash
javac FlowCapacityConservationDemo.java
java FlowCapacityConservationDemo
~~~

**Exact output given the edge order in the code:**

~~~text
reroute maxFlow=2 cut=2 sourceSide=[0]
reroute valid=true
reroute augment1 path=0->1->3->5 delta=1 reverse=none
reroute augment2 path=0->2->3->1->4->5 delta=1 reverse=3->1
reroute arcs=[0->1:1/1, 0->2:1/1, 1->3:0/1, 1->4:1/1, 2->3:1/1, 3->5:1/1, 4->5:1/1]
antiparallel maxFlow=8 cut=8 sourceSide=[0]
antiparallel valid=true
parallel maxFlow=5 cut=5 sourceSide=[0, 1]
parallel valid=true
selfLoop maxFlow=3 cut=3 sourceSide=[0, 1]
selfLoop valid=true
disconnected maxFlow=0 cut=0 sourceSide=[0, 1]
disconnected valid=true
negativeRejected=Capacity must be nonnegative
sameEndpointRejected=Source and sink must differ
testedNetworks=6434
~~~

### How to Read the Output

- `reroute augment2` contains `reverse=3->1`: this step **cancels one unit of flow on real edge 1→3**, not uses an original 3→1 edge.
- `reroute arcs` prints **each real edge** in the format `from->to:flow/capacity`. Edge 1→3 has a final value of 0/1, proving flow can be retracted and rerouted to 1→4.
- `antiparallel` has both real edges 1→2 and 2→1; their separate residual pairs work properly. Max-flow 8 matches the two outgoing edges from the source with total capacity 5+3.
- `parallel` keeps the two 0→1 edges separate; max-flow is 5 and min-cut is 5. The final reachable set `[0,1]` gives a cut with edge 1→2 of capacity 4 and 0→2 of capacity 1.
- `selfLoop` has edge 0→0 of capacity 99, which cannot increase the s–t flow value via the self-loop alone; max-flow is 3 via directed edges toward t.
- `disconnected` has the source and sink in two components not connected by positive residual edges; max-flow is 0, min-cut is 0, and the reachable set from s is `[0,1]`.
- `valid=true` is the result of checking capacity on each real edge, conservation at intermediate vertices, balance at source/sink, and equality between flow value and cut capacity.
- The checks use **nonnegative integers small enough** to avoid overflow; if input capacities are very large, the numeric range and error-handling policy must be considered.

### Why Does the Code Support Self-Loops, Parallel Edges, and Opposing Real Edges?

For each `addArc(u,v,c)` call, the code creates **two distinct Edge objects** linked directly to each other via `reverse`. It does not look up an opposite edge by searching `adj[v]` to guess a pair.

If u=v, both objects still live in the same adjacency list of u, yet remain **separately linked**; BFS already has seen[u] and thus does not use the self-loop to discover a new vertex. The real flow on the self-loop remains 0 in all examples.

If `0→1` is added twice, each edge gets its own forward residual, reverse residual, and appears once in `original`. The algorithm checks each real edge when summing flows and cut capacity.

If both `u→v` and `v→u` are added, those are **two independent addArc operations** creating four residual objects. A reverse residual object is used to cancel flow on the **exact original edge it references**, and is never merged with the forward object of the opposing real edge.

### Notes on API Scope and Arithmetic

`maxFlow` is designed for a **single run on a freshly initialized network with 0 flow**. Calling it a second time on the same Network after max-flow has mutated the residual graph will not return the previous total flow value as a “recompute from scratch” result: the augmentation loop may add nothing and the new `value` variable starts at 0 again. To run again, **create a new Network** or define an API that continues augmenting from the existing flow and initializes the starting value properly.

`Math.addExact`/`subtractExact` detect 64-bit overflow instead of silently wrapping around. If an arithmetic error occurs mid-update, the demo code does not guarantee automatic rollback; do not continue using that state without restoring it. When capacities or total flow exceed the range of `long`, use a wider numeric type or restrict input bounds.

When source equals sink, the standard s–t max flow problem no longer means augmenting along paths from one vertex to another; the program explicitly rejects it with `IllegalArgumentException`. A single-vertex network can still be constructed, though it has no valid distinct source–sink pair.

## 11. Testing with an Independent Min-Cut Oracle

Beyond the examples, `verifySmallNetworks` checks **6,434 small networks** with integer capacities.

### Exhaustive Suite

- **n=2**: two ordered vertex pairs with distinct endpoints; each edge has capacity 0, 1, or 2. There are `3^2=9` networks.
- **n=3**: six distinct directed pairs; each edge has capacity 0, 1, or 2. There are `3^6=729` networks.
- **n=4**: 12 distinct directed pairs. Tests all `2^12=4096` edge presence subsets; selected edges receive deterministic capacity `1+((7u+3v) mod 4)`.
- **1,600 additional networks** with n from 2 to 7, edge counts and integer capacities generated by a deterministic PRNG. These networks allow capacity-0 edges, self-loops, parallel edges, and bidirectional real edges.

Total:

\[
9+729+4096+1600=\boxed{6434}.
\]

### What Does the Oracle Check?

For small n, enumerate all subsets `S\subseteq V` such that `s\in S` and `t\notin S`. Compute cut capacity c(S,T) **solely from real edges** going from S to T, then take the **minimum value**.

This is a verification method independent of BFS augmenting-path search: it **iterates over every cut** rather than simulating the max-flow algorithm itself. It has exponential cost in n and is therefore only suitable for small inputs.

Each test also verifies:
1. Every real edge satisfies `0<=f<=c`.
2. Forward and reverse residuals of the same real edge correspond properly.
3. Every intermediate vertex has balance=0.
4. Source has balance equal to value, and sink has balance equal to negative value.
5. t is no longer reachable from s via positive residuals.
6. The final cut capacity equals the flow value.
7. Value matches the brute-force oracle over **all cuts**.

Cross-checking 6,434 small networks helps catch bugs in reverse-edge updates, parallel-edge counting, self-loops, conservation, and min-cut computation. It **does not replace** the proof of the max-flow min-cut theorem in Section 8.

## 12. Fundamental Questions Often Misunderstood

### Does One Saturated Edge Prove Maximum Flow?

No. A single edge may be saturated while the network still has other paths from s to t. Only when **no augmenting path remains in the residual network** (or a cut certificate equals the flow value) can you conclude optimality.

### If No Edge Exceeds Capacity, Is the Flow Valid?

Not yet. You must check **conservation at every intermediate vertex** and net values at s/t. A network can have every individual edge within capacity yet accidentally “create” or “lose” resource at an intermediate vertex.

### If No Real Path Remains from s to t Using Unsaturated Forward Edges, Is It Maximum?

Not necessarily. The example in Section 6 had to use the **reverse residual edge 3→1** to cancel flow on 1→3, after which another unit could be augmented. You must search in the **entire residual network**, not just forward edges.

### Can Flow and Capacity Be Negative?

The standard per-real-edge model uses `c(e)>=0` and `0<=f(e)<=c(e)`. Negative capacity is **invalid input**. A reverse residual edge object has a **nonnegative** residual variable; it represents the right to cancel original flow, not a “negative real flow” on an input edge.

Some textbooks use flow variables `f(u,v)=-f(v,u)` under the **skew-symmetry** model. That is a different mathematical representation; if used, capacity and inflow/outflow definitions must be applied consistently. The Java program in this lesson uses **nonnegative per-real-edge flow**, which is especially suited to multigraphs.

### Must the Source Have No Incoming Edges and the Sink No Outgoing Edges?

Many diagrams assume this for visual clarity, but the general value formula **does not require it**. The source may receive incoming flow, and the sink may have outgoing flow; in that case, **value is computed as net flow**, not simply total out(s) or in(t).

### Is the Optimal Flow Unique?

Not necessarily. There can be multiple real flow assignments with the same maximum value. Algorithms sensitive to edge ordering and BFS paths may return a different yet valid solution; the **maximum value** and **min-cut capacity** still match.

### What If Edges Have Cost Weights?

This lesson optimizes **flow value**, not transport cost. If each edge also has a **cost** and the problem asks to minimize total cost when sending a given amount of flow, that is **min-cost flow**. Capacity, flow, and conservation remain foundational, but an objective function and appropriate algorithm must be added.

## 13. Edge Cases and Common Pitfalls

| Situation | Correct Interpretation / Check |
| --- | --- |
| No edges | Flow 0 is valid and maximum, cut 0 |
| Edge with capacity 0 | Flow on that edge must be 0 |
| s and t not connected by residual path | Max-flow 0 (when starting from 0 flow) |
| Self-loop u→u | Does not increase s–t value; may exist in the network |
| Two parallel edges u→v | Each edge has its own capacity and flow; may be merged deliberately |
| Two opposing real edges | Two independent edges; do not confuse with reverse residual edge |
| Negative capacity | Reject input |
| Source equals sink | Reject under standard max-flow contract |
| Intermediate vertex receives 7, sends 6 | Violates conservation even if no edge exceeds capacity |
| Intermediate vertex receives 7, sends 7 | Satisfies conservation; still must check individual capacities |
| One saturated edge | Not sufficient to conclude maximum |
| BFS does not reach t in residual | Edmonds–Karp termination certificate |
| Cut capacity equals value | Maximum flow certificate |
| Cut includes edges from T→S | Those edges do **not** contribute to c(S,T) |
| Weighted/costed edges | Min-cost flow problem, not pure max-flow |
| Total capacity exceeds long | Need a wider numeric type or input bounds |

Common implementation mistakes:
1. **Checking only the capacity upper bound while ignoring conservation.**
2. **Using total out(s) instead of net out(s)** when s has incoming edges.
3. **Using total in(t) instead of net in(t)** when t has outgoing edges.
4. **Summing each vertex pair only once**, accidentally dropping parallel edges.
5. **Creating a real reverse edge with capacity c** just because u→v exists, altering the input network.
6. **Failing to create reverse residual edges**, making it impossible to cancel/reroute flow.
7. **Confusing a reverse residual edge with a real edge v→u** when the input has both directions.
8. **Tracking parent by vertex and updating an arbitrary edge** in a multigraph.
9. **Augmenting by more than the bottleneck**, making residual negative or exceeding capacity.
10. **Forgetting to subtract from the traversed edge's residual** when augmenting.
11. **Forgetting to add to the reverse edge's residual**, losing the ability to retract earlier decisions.
12. **Counting residual edges as real edges** when computing cut or checking flow.
13. **Adding T→S edges into cut capacity**, violating the min-cut definition.
14. **Assuming one saturated edge or no forward path means maximum is reached.**
15. **Failing to filter `residual>0` in BFS**, traversing edges that cannot be augmented.
16. **Forgetting to check `s!=t`**, which can cause meaningless processing loops.
17. **Treating negative capacity as normal data**, breaking foundational constraints.
18. **Ignoring disconnected components**, leading to wrong reachability/cut conclusions.
19. **Printing only value without verifying flow/cut**, making update bugs hard to detect.
20. **Accumulating sums in `int` or `long` without checking for overflow.**
21. **Calling maxFlow again on a mutated residual network** as if it were a fresh run without restoring state.
22. **Thinking every residual augmenting path is also a real physical transport path**, forgetting the cancellation semantics of reverse edges.

## 14. Practice Exercises with Answers

**Exercise 1 — Capacity.** Edge `u→v` has capacity 8. Among flow values 0, 6, 8, 9, −1: which satisfy the capacity condition alone?

*Answer:* 0, 6, 8. Value 9 exceeds capacity; −1 violates nonnegativity of real flow.

**Exercise 2 — Conservation.** Intermediate vertex x receives 4 from a and 3 from b. It sends 2 to c and 4 to d. Is this configuration valid?

*Answer:* No. Total inflow is 7, total outflow is 6. Missing 1 unit; flows on the incident edges must be adjusted.

**Exercise 3 — Flow value.** At source s, outflow=11 and inflow=2. What is the flow value?

*Answer:* `|f|=11−2=9`, not 11. Sink t must have inflow−outflow equal to 9 if intermediate vertices conserve flow.

**Exercise 4 — Sink t.** Sink t receives 12 and sends out 3. What is the net value into t?

*Answer:* 9.

**Exercise 5 — Bottleneck.** An augmenting path has residual capacities [7,4,5]. What is the maximum augmentation?

*Answer:* 4. Augmenting by 5 would exceed the residual capacity of the middle edge.

**Exercise 6 — Reverse residual edge.** Real edge 1→3 with capacity 5 currently carries flow 2. What are its forward and reverse residuals?

*Answer:* Forward 5−2=3; reverse 2. Sending one unit along residual 3→1 reduces real flow 1→3 from 2 to 1.

**Exercise 7 — Invalid configuration.** Network s→x capacity 5, x→t capacity 3. If f(s→x)=5 and f(x→t)=3, what is the error?

*Answer:* x violates conservation: 5 in, 3 out. A valid maximum configuration sets both flows to 3.

**Exercise 8 — Rerouting.** In the 6-vertex network, why does residual edge 3→1 have residual 1 after the first step?

*Answer:* Because we sent one unit on real edge 1→3. The reverse residual edge allows canceling up to one unit; the second step uses it to divert flow through 1→4.

**Exercise 9 — Min-cut.** Choose S={0} in the main example. Which edges contribute to cut capacity and what is the cut value?

*Answer:* Only 0→1 of capacity 1 and 0→2 of capacity 1, so cut=2. The remaining edges lie on the T side or do not cross the boundary.

**Exercise 10 — Optimality proof.** Given a feasible flow with value=2 and a cut with capacity=2, do we need to try every other augmenting path to confirm optimality?

*Answer:* No. Every flow <= capacity of every cut; the current flow achieves cut=2 and thus cannot be improved.

**Exercise 11 — Bidirectional edges.** Input has real edges u→v capacity 5 and v→u capacity 3. Can a single residual pair replace both real edges?

*Answer:* No, if you want to store full per-edge flow/capacity. Each real edge needs its own residual pair, or an equivalent merge with proof must be designed.

**Exercise 12 — Parallel edges.** There are two real edges s→x with capacities 2 and 3. What is the combined capacity of these edges?

*Answer:* 5, though the maximum flow to t is still constrained by subsequent edges and other cuts.

**Exercise 13 — Self-loop.** Edge u→u has capacity 100. Can it by itself increase the s–t flow value by 100?

*Answer:* No. It contributes equally to inflow and outflow of the same vertex u and does not help transport from s to t.

**Exercise 14 — No more augmenting paths.** If residual BFS can no longer reach t from s, what is S defined as and what follows?

*Answer:* S is the set of vertices still reachable from s via positive residual edges. Cut (S,V\S) has capacity equal to the current flow value; hence max-flow=min-cut is achieved.

**Exercise 15 — Concept.** If a problem asks to send exactly 10 units at minimum total cost over capacitated edges, is that pure max-flow?

*Answer:* No. It requires a **min-cost flow** model with a cost objective in addition to capacity and conservation constraints.

## 15. Network Flow Problem-Solving Checklist

1. **Identify the model:** vertices, **directed** edges, per-edge capacities, and distinct source s and sink t.
2. **Distinguish capacity and flow:** capacity is the limit, flow is the amount actually used.
3. **Verify feasibility:** `0<=f(e)<=c(e)` for every real edge; `in(v)=out(v)` for all v other than s,t.
4. **Compute value properly as net flow** at s or t, especially when edges enter s or leave t.
5. **Initialize forward residual to capacity and reverse to 0**, explicitly pairing each original edge.
6. **With parallel or bidirectional edges**, do not conflate the residual counterparts of different real edges.
7. **Find augmenting paths in the residual network**, not only along forward edges; compute bottleneck and update both residual directions.
8. **Use Edmonds–Karp BFS when a polynomial guarantee is needed**, storing parent **edge** to identify the exact edge chosen.
9. **After no augmenting path remains**, construct S reachable in the residual network and compute cut capacity from real edges S→T.
10. **Verify the certificate:** value=cut capacity, all intermediate vertices have balance=0, all real edges satisfy 0<=f<=c.
11. **Handle edge cases:** capacity 0, self-loops, opposing edges, disconnected networks, large capacities, invalid terminals.
12. **Choose the right problem variant:** max-flow, min-cut, circulation, matching, or min-cost flow with cost constraints.

## Key Takeaways

- A **feasible flow** must satisfy **two independent conditions**: capacity bounds `0<=f(e)<=c(e)` and **conservation** `in(v)=out(v)` at every intermediate vertex.
- **Flow value** is **out(s)−in(s)=in(t)−out(t)**, not always just total out(s).
- The **residual network** captures both the ability to increase flow along forward edges `c−f` and the ability to **cancel flow along reverse edges f**.
- An **augmenting path** must lie in the residual network; the bottleneck is the minimum residual on the path, and both paired edges are updated.
- One **saturated edge** does not prove maximum flow. **No remaining augmenting path** in the residual network is the true termination condition.
- **Every cut** upper-bounds the flow value: `|f|<=c(S,T)`. When Edmonds–Karp finishes, the reachable cut in the residual network has capacity equal to the flow value; that is the **max-flow min-cut** theorem.
- With **Edmonds–Karp**, runtime is upper-bounded by `O(VE²)` using adjacency lists; choose BFS and store parent edge to handle **parallel edges, bidirectional real edges, and reverse residuals**.
