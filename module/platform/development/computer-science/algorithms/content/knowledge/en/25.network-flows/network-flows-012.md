# Minimum-Cost Flow with Augmenting Paths

**Minimum-cost flow by successive shortest augmenting paths** seeks to send a quantity of goods/flow units through a **directed network** while obeying **capacity constraints** and **flow conservation**, and **minimizing total cost**. A foundational approach repeatedly finds a **minimum-total-cost s→t path in the residual network**, augments flow by the bottleneck, and updates both forward and reverse edges.

Unlike **maximum flow**, which only seeks to send *as much as possible*, **min-cost flow** distinguishes between **units delivered** and **cost incurred**. We may ask to:
- **Send exact F units if possible:** among flows of value F, choose the one with minimum cost.
- **Min-cost max-flow:** first achieve the *maximum flow value* from s to t, then among solutions achieving that value, choose minimum cost.
- **Send up to F units prioritizing flow quantity before cost:** if F is unreachable, send as much as possible up to F; minimize cost at **that actual flow value**. This is the convention implemented by the Java program in this lesson.

This lesson belongs to the **Network Flows** topic in Computer Science Algorithms. Contents progress from definitions, constraints, negative-cost residual edges and flow cancellation, to the successive shortest augmenting path algorithm using **Bellman–Ford**, optimizing with **potentials + Dijkstra**, the exact **negative-cost cycle** condition, a hand-worked example, a standalone **Java 17** program, brute-force verification, and exercises.

## 1. Model: Capacity Differs from Cost

A network consists of vertices `V`, **directed** edges `E`, and distinct **source s** and **sink t**. Each real edge e=(u,v) has three separate quantities:

| Symbol | Meaning | Condition |
| --- | --- | --- |
| `U(e)` | **Capacity**: maximum units that can be sent across e | `U(e)\ge0` |
| `a(e)` | **Unit cost** on e | May be negative, 0, or positive |
| `x(e)` | **Real flow** currently sent on e | `0\le x(e)\le U(e)` |

The cost of a flow configuration is:

\[
\boxed{Cost(x)=\sum_{e\in E}x(e)\,a(e).}
\]

Do not confuse **cost** with **capacity**. For example, edge `1→2` with capacity 7 and cost −3 means 0 to 7 units may be sent; *each unit* reduces total cost by 3. It does **not** have negative capacity and does not allow sending negative real flow.

This is a **linear per-unit cost** model: sending k units along the same edge costs k×cost. If there is a **fixed opening charge** or nonlinear cost per quantity, a different model is needed; you cannot blindly apply the same formula and expect accuracy.

### Feasibility Conditions

**Capacity constraint** for every real edge e:

\[
\boxed{0\le x(e)\le U(e).}
\]

**Flow conservation** at every intermediate vertex v, i.e., `v\ne s,t`:

\[
\boxed{\sum_{e:\,to(e)=v}x(e)=
\sum_{e:\,from(e)=v}x(e).}
\]

An intermediate vertex neither generates nor loses flow. Source is allowed net outflow and sink is allowed net inflow.

**Flow value** is:

\[
|x|=\sum_{e:\,from(e)=s}x(e)-
\sum_{e:\,to(e)=s}x(e).
\]

Equivalently:

\[
|x|=\sum_{e:\,to(e)=t}x(e)-
\sum_{e:\,from(e)=t}x(e).
\]

If the source has real incoming edges or the sink has real outgoing edges, compute **net value**, never merely total outgoing at s or total incoming at t.

### Optimizing at Value F

For `F\ge0`, the **minimum-cost flow of value F** problem is:

\[
\min_x\ \sum_{e\in E}x(e)a(e)
\]

subject to:
- `0\le x(e)\le U(e)` for every edge;
- conservation at all vertices other than s,t;
- `|x|=F`.

**Zero flow is a feasible flow**, yet is not always the **cheapest flow of value 0** if the network allows **negative-cost cycles**: pushing a circulation around a negative cycle can lower total cost without changing `|x|`. This is why a simple algorithm starting from 0 must explicitly state its assumption regarding negative cycles.

## 2. Why Not Use Fewest-Edge Paths or Real Edges Only?

The **cheapest** augmenting path is one with the minimum sum of **residual edge costs**, not the fewest edges.

Example:
- Path s→a→t has two edges, total cost 9.
- Path s→b→c→t has three edges, total cost 4.

If both still have capacity, sending one unit most cheaply must pick the three-edge path of cost 4. **BFS** by edge count does not solve min-cost flow when costs differ.

Nor can we simply look for cheapest paths on **remaining real edges**. After one push, we may need to **cancel an earlier decision** and shift part of the flow onto another route to reduce total cost. That requires a **residual network with opposite-signed reverse edge costs**.

### Can Dijkstra Be Used Directly?

Not in general. Even if **all initial real edge costs are nonnegative**, every edge carrying flow spawns a reverse residual edge with **negative cost**. Standard Dijkstra requires **nonnegative weights**, and can return wrong answers if run directly on a residual network with negative edges.

Two standard options:
1. Run **Bellman–Ford** on the residual network for each augmenting path; simple, handles negative edges, yet slower.
2. Use **Johnson potentials** to convert **reduced costs** to nonnegative values and then run Dijkstra; faster on large networks when the potential invariant is preserved.

The full program in this lesson chooses **Bellman–Ford**, paired with a negative-cost cycle check, so learners can trace every calculation easily.

## 3. Residual Network and Negative-Cost Reverse Edges

For a **real edge** e=u→v with capacity U, unit cost a, and current flow x, the residual pair is:

**Forward residual edge u→v:**
- `residual=U-x`;
- `cost=+a`;
- represents room to send more on the real edge.

**Reverse residual edge v→u:**
- `residual=x`;
- `cost=-a`;
- represents room to **cancel** flow previously sent on real edge u→v.

Augmenting `\Delta` through the forward residual edge increases x by \Delta and real cost by `\Delta a`. Augmenting `\Delta` through the reverse residual edge decreases x by \Delta and real cost changes by `-\Delta a`, equivalent to adding `\Delta(-a)`. Hence **a reverse residual edge always has the negated unit cost of the original edge**, whether the original cost is positive or negative.

For every residual pair associated with a real edge:

\[
res_f+res_r=U,\quad
x=U-res_f=res_r.
\]

Update rule when traversing any residual edge z with bottleneck \Delta:

~~~text
z.residual         -= delta
z.reverse.residual += delta
~~~

This update holds for both forward z and reverse z. If z is a reverse residual edge, it automatically retracts real flow on the original edge.

### Why Store Edge Objects Instead of Just Two Vertices?

If there are **two parallel edges** u→v with different capacities and costs, they have two distinct residual pairs. If real edge v→u also exists, its residual pair is **not** the residual pair of u→v.

A safe implementation creates **two Edge objects** linked via `reverse` for **every real edge**, and stores the exact **parent edge** during path search. Storing only `parentVertex[v]=u` is insufficient to tell which edge was chosen in a multigraph.

### Self-Loops and Zero Capacity

An edge `u→u` can have capacity and cost; if it forms a **negative-cost cycle** with positive capacity, it violates the no-negative-cycle assumption of simple augmenting-path algorithms. A self-loop with nonnegative unit cost cannot help increase s–t value; a simple s→t path never needs a self-loop.

A capacity-0 edge **has no positive forward residual** and carries nothing, even with negative unit cost.

## 4. Cheapest Augmenting Path: Single-Step Calculations

Suppose the current residual network has a path `P:s\leadsto t` on which every edge has positive residual.

**Per-unit cost of the path:**

\[
unitCost(P)=\sum_{z\in P}cost(z).
\]

**Bottleneck:**

\[
bottleneck(P)=\min_{z\in P}residual(z).
\]

If `remaining=F-sent` units are still needed, augment only by:

\[
\boxed{\Delta=\min(bottleneck(P),remaining).}
\]

**Added cost:**

\[
\boxed{\Delta Cost=\Delta\cdot unitCost(P).}
\]

Path unit cost **may be negative**, because the residual network can have negative edges or negative real edge costs. Total cost across augmentations can rise or fall; never enforce `totalCost\ge0`.

### Two Quantities to Track Separately

- `sent` increases by exact \Delta units on each s–t path.
- `totalCost` increases by exact `\Delta\cdot unitCost(P)`.

Being able to push 3 units says nothing directly about cost without knowing the path's unit cost. Similarly, a negative unit-cost path **does not mean infinite flow can be sent**, because residual/capacities remain finite.

## 5. Example Requiring a Reverse Edge of Cost −4

Consider a 6-vertex network, source 0, sink 5, all capacities equal to 1:

| Real edge | Capacity | Cost/unit |
| --- | ---: | ---: |
| 0→1 | 1 | 0 |
| 0→2 | 1 | 0 |
| 1→3 | 1 | 4 |
| 1→4 | 1 | 5 |
| 2→3 | 1 | 6 |
| 3→5 | 1 | 0 |
| 4→5 | 1 | 0 |

Goal: send **F=2** units at minimum cost.

### First Augmenting Path

The initially cheapest path is:

~~~text
0 → 1 → 3 → 5
unit cost = 0 + 4 + 0 = 4
bottleneck = 1
~~~

Send one unit. Result:
- `sent=1`, `totalCost=4`.
- Real edge 1→3 carries flow=1, so reverse residual edge **3→1 gets residual=1 and cost=−4**.
- Path through 1→4 is unused, 2→3 is unused.

### Second Augmenting Path in the Residual Network

The next cheapest path is:

~~~text
0 → 2 → 3 → 1 → 4 → 5
            ^
      edge 3→1 is the REVERSE residual edge of 1→3

cost = 0 + 6 + (-4) + 5 + 0 = 7
bottleneck = 1
~~~

Send one unit along this residual path:
- f(0→2) increases 0→1.
- f(2→3) increases 0→1.
- f(1→3) **decreases 1→0** by traversing residual edge 3→1.
- f(1→4) increases 0→1.
- f(4→5) increases 0→1.
- f(3→5) stays 1.

After two augmenting paths:

\[
sent=1+1=2,\quad totalCost=4+7=\boxed{11}.
\]

### Final Real Flow and Cost

| Real edge | f/capacity | Cost contribution |
| --- | --- | ---: |
| 0→1 | 1/1 | 0 |
| 0→2 | 1/1 | 0 |
| 1→3 | **0/1** | **0** |
| 1→4 | 1/1 | 5 |
| 2→3 | 1/1 | 6 |
| 3→5 | 1/1 | 0 |
| 4→5 | 1/1 | 0 |
| **Total** | **sent=2** | **11** |

One decomposition into real paths is:
- `0→1→4→5`, one unit, cost 5.
- `0→2→3→5`, one unit, cost 6.

Total is 11. **The second augmenting path is not a real path** because of reverse step 3→1; it is precisely the **rerouting** operation on earlier flow.

### With Different Demand Levels

| Demand F | Actual sent | Min cost at actual sent | Demand met? |
| ---: | ---: | ---: | --- |
| 1 | 1 | 4 | Yes |
| 2 | 2 | 11 | Yes |
| 3 | 2 | 11 | **No** |

Reason F=3 is unreachable: total capacity of the two edges leaving source 0 is 1+1=2, so max flow value is only 2. Cost 11 remains optimal among flows sending **exact 2 units**, yet cannot be called a solution for a demand of exact 3 units.

### Quantity Certificates Differ from Cost Certificates

After sending 2:
- Flow attains maximum value 2, certified by source cut `S=\{0\}` of capacity 2.
- Cost is minimum **among flows of value 2**, certified by the **absence of negative-cost cycles in the residual network** of the solution.

**Max-flow min-cut only certifies maximum throughput**, not that the distribution has **minimum cost**. The two goals require separate proofs.

## 6. Successive Shortest Augmenting Path (SSP) Algorithm

**SSP** starts from 0 flow, repeating:
1. Find a minimum-cost path from s to t in the residual network over positive-residual edges.
2. If no s→t path exists, stop: no more flow can be sent.
3. Take bottleneck along the path; if demand F is given, cap further by `F-sent`.
4. Augment flow along each residual edge and update its reverse.
5. Add \Delta to `sent`, add `\Delta×unitCost` to `totalCost`.
6. Repeat until F is reached or no augmenting path remains.

~~~text
minCostUpTo(graph, s, t, F):
    residual = forward/reverse edge pairs from input
    assert input capacity >= 0
    assert s != t
    assert initial residual has NO negative-cost cycle

    sent = 0
    totalCost = 0

    while sent < F:
        P = shortestCostPath(residual, s, t)
        if P does not exist:
            break

        bottleneck = min residual(z) on P
        delta = min(bottleneck, F - sent)

        for z in P:
            z.residual -= delta
            z.reverse.residual += delta

        sent += delta
        totalCost += delta * unitCost(P)

    return sent, totalCost, (sent == F)
~~~

**Mandatory assumption of the simple SSP version in this lesson:** the initial residual network **has no negative-total-cost cycle** in any component with positive capacity. This holds automatically if all initial real edge costs are **nonnegative**, though this lesson also allows **negative-cost real edges** provided they form no negative cycle. If an initial negative cycle exists, you must use an algorithm supporting **cycle canceling**, construct a feasible flow and optimize appropriately, or reformulate; never silently run SSP as if the assumption held.

### Why Check for Negative Cycles Globally?

Even a negative cycle **unreachable from s** can carry a **circulation** that lowers total cost while leaving the s–t value unchanged. For example, edge 0→3 cost 5 sends one unit, while a disconnected component `1→2 cost−3`, `2→1 cost0`, each capacity 1, can add a 1-unit circulation of cost −3, reducing total from 5 to 2. Searching only s→t paths and ignoring disconnected components would miss global optimality under the general flow model.

The program therefore runs Bellman–Ford as if from a **virtual super-source** (initializing `dist=0` at every vertex) to detect negative cycles across the **entire residual network**, not just the part reachable from s. If detected, the program **rejects** the input per its stated contract rather than reporting an unguaranteed min-cost answer.

### When F Cannot Be Reached

If demand `F > max-flow value`:
- The algorithm stops when no residual s→t path remains.
- Returns **actual** units sent and minimum cost for **that value**.
- Returns `metDemand=false`, signaling that sending **exact F** is infeasible.

Never call the cost of a flow sending less than F the cost of a solution for exact F. If the problem strictly requires F, the caller must handle the unmet state (e.g., report “infeasible”).

## 7. Bellman–Ford for Finding the Cheapest Residual Path

After a few steps, the residual network often has **negative** edges from `reverse cost=−cost`. Bellman–Ford handles negative weights whenever **no negative cycle is reachable from the source**.

For each path search:
- Set `dist[s]=0`, all other vertices unreachable.
- Run up to `V−1` relaxation passes over all residual edges with `residual>0`.
- For residual edge u→v of cost a: if u is reachable and `dist[u]+a` improves `dist[v]`, update.
- If t is unreachable after relaxing, no augmenting path remains.
- If t is reached, `dist[t]` is the **minimum unit cost** of a residual s→t path.

Negative edge costs do not break Bellman–Ford **when no negative cycle exists**, whereas running Dijkstra directly is unsafe.

### Safe Parent-Tracking Implementation Detail

After computing `dist`, the program **does not blindly trust parent pointers that could be affected by relaxation order**. Instead, it runs one additional BFS over **tight** edges:

\[
dist[u]+cost(u,v)=dist[v],\quad residual(u,v)>0.
\]

Every tight edge lies on a shortest-path-preserving route. Since t is known reachable and no negative cycle exists, an s→t path of tight edges exists. BFS on the tight-edge subgraph finds a **simple path** and stores the **chosen edge objects**, even when zero-cost cycles exist in the residual graph.

Why not rely solely on `parentVertex`? In networks with parallel edges, the same u,v can have different costs, and we must update the exact **residual edge pair** used. `Edge[] parent` captures the specific object, while BFS `visited` prevents cycles on the augmenting path.

### Verifying No Negative Cycle Remains After Each Augmentation

Standard SSP preserves cost optimality for the sent amount, so it creates no negative residual cycle when starting without one. The demo program runs an extra **global Bellman–Ford check** after every augmentation, both clarifying the invariant and catching implementation bugs.

This check has the same `O(VE)` order as one Bellman–Ford path search, leaving the Big-O of the Bellman–Ford implementation unchanged.

## 8. Proof of Correctness and Bounds

### A. Every Augmentation Preserves Flow Feasibility

Consider a real edge u→v with capacity U and flow x. Its residual pair maintains:

\[
res_f=U-x,\quad res_r=x.
\]

When augmenting by `\Delta` not exceeding the bottleneck:
- If the path uses the forward residual edge, x increases by \Delta without exceeding U.
- If the path uses the reverse residual edge, x decreases by \Delta without becoming negative.

Hence **0≤x≤U** is preserved. At every intermediate vertex on the simple residual path, `\Delta` enters and `\Delta` exits in net flow; this preserves total inflow equal to total outflow. Source increases net outflow by \Delta, and sink increases net inflow by \Delta.

### B. Cost Computed Along Residual Path Matches Real Edge Cost

One step across a forward residual edge of cost +a increases real flow x by \Delta, increasing real cost by `\Delta a`. One step across a reverse residual edge of cost −a decreases x by \Delta, changing real cost by `−\Delta a`. Summing \Delta times the cost of every residual edge on the path equals the exact change in:

\[
Cost(x)=\sum_{e\in E}x(e)a(e).
\]

This remains true even when an augmenting path **cancels an edge** to reroute flow while increasing total flow value by \Delta.

### C. Why Does the Shortest Residual Path Optimize Cost at the New Value?

Given a feasible flow x of fixed value k, if its residual network contains a **negative-cost cycle**, pushing a positive amount around the cycle **reduces cost** without changing value k. Conversely, if x is not optimal, the difference between x and a cheaper flow of the same value decomposes into cycles in the residual network, which must contain at least one negative cycle. Hence:

\[
\boxed{x\text{ is min-cost at value }k
\iff \text{residual network of }x\text{ has no negative-cost cycle}.}
\]

Starting from 0 flow and assuming no global negative cycle, the condition holds. Augmenting along a **minimum-cost residual path** from s to t preserves the no-negative-cycle property (proved via reduced costs and tightness of the augmenting path); thus the new flow has minimum cost for the **new value**.

This is the foundation of SSP. If an initial negative residual cycle exists, simply finding s→t paths without handling circulations can miss optimality, so the code **rejects that case**.

### D. Why Is Max-Flow Reached When No s→t Path Remains?

Finding no augmenting path in the residual network is the stopping condition of augmenting-path algorithms; by the **max-flow min-cut** theorem, the flow then attains its **maximum value**. SSP also maintains cost optimality at every achieved value, so the result is **min-cost max-flow** if augmentation continues until no s→t path remains.

If stopping early because demand F was met, the result is **min-cost at value F**, not necessarily the network's max-flow.

### E. Integrality

With integer capacities, residuals start integral; integer bottlenecks and integer demands keep every `\Delta` integral. Therefore flow on every edge stays integral. This is a practical advantage for indivisible quantities of goods/people/tasks; the algorithm needs no floating-point arithmetic and avoids tiny comparison errors.

## 9. Faster Updates with Johnson Potentials and Dijkstra

Bellman–Ford takes O(VE) each step. On large networks, a standard technique assigns **vertex potentials** `\pi[v]` to replace cost a(u,v) with **reduced cost**:

\[
\boxed{a_\pi(u,v)=a(u,v)+\pi[u]-\pi[v].}
\]

If potentials are valid on residual edges reachable from s, then `a_\pi(u,v)\ge0`. We can then use **Dijkstra** to find a path with **minimum reduced-cost sum**.

### Why Does Reweighting Preserve Optimal Paths?

For any path P from s to t:

\[
\sum_{(u,v)\in P}a_\pi(u,v)
=\sum_{(u,v)\in P}a(u,v)+\pi[s]-\pi[t].
\]

Both s and t are fixed, so `\pi[s]-\pi[t]` is the exact same constant for every path. Therefore the cheapest path by reduced cost **is also** the cheapest path by original cost.

### Common Optimization Procedure

1. **Initialize potentials** via Bellman–Ford when the initial network has negative costs (or an appropriate verification method). Using a virtual super-source with no negative cycles, potentials can be chosen so all initial positive residual arcs have nonnegative reduced cost.
2. Run Dijkstra on the residual network using reduced costs.
3. For every vertex reachable in Dijkstra, update `\pi[v]\gets\pi[v]+distReduced[v]`.
4. Augment along the chosen path and update residual pairs; newly created reverse arcs on tight path edges have reduced cost 0.
5. Repeat until demand is met or no augmenting path remains.

A common bug is **mishandling potential updates on unreachable vertices** or miscomputing path cost from reduced cost. Handle unreachable vertices carefully; many implementations add `distReduced` only to reachable vertices. Edges from the unreachable region into the reachable region may not keep nonnegative reduced cost **globally**, though Dijkstra from s cannot reach them until the reachable set changes appropriately. Never use an unproven potential update.

With a binary heap and valid potential updates, each path search typically takes `O(E\log V)` (plus O(V) terms) after initialization. Over K augmentations, time can be expressed as **O(VE+K(E+V)\log V)** in a common implementation, instead of Bellman–Ford's O(KVE).

**The program below omits potentials** to avoid mixing two proofs/structures in a single example. To optimize performance, first get all residual and augmenting-path invariants right, then swap the shortest-path engine to potentials + Dijkstra.

## 10. Java 17: Standalone Program

Features of the demo program:
- Each real edge is an `Edge` object with capacity, cost, and residual; paired with a `reverse` edge having **negated cost**. Supports parallel edges, opposing real edges, self-loops, and capacity 0.
- `checkNoNegativeCycle` runs Bellman–Ford starting with distance 0 at **every vertex** (equivalent to a super-source connected to all vertices with cost 0). Considers only residual edges with positive residual.
- `shortestPath` uses Bellman–Ford to find minimum costs from s to all reachable vertices, then BFS over **tight edges** to build a simple augmenting path storing `parent Edge[]`.
- `minCostUpTo` runs **only once on a fresh Network**; returns actual `flow` sent, `cost`, `metDemand`, and `maximal`.
- `validSolution` checks capacities, conservation, flow value, cost recomputed from **real edges**, and min-cut capacity if max-flow was reached.
- Test suite `verifySmallNetworks` uses an oracle brute-forcing **all per-edge flows** in small networks across multiple demand levels.

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.StringJoiner;

public class MinCostAugmentingPathsDemo {
    static final class Edge {
        final int from;
        final int to;
        final long capacity;
        final long unitCost;
        final boolean original;
        long residual;
        Edge reverse;

        Edge(int from, int to, long capacity,
                long unitCost, long residual, boolean original) {
            this.from = from;
            this.to = to;
            this.capacity = capacity;
            this.unitCost = unitCost;
            this.residual = residual;
            this.original = original;
        }
    }

    record Shortest(Edge[] parent, long unitCost) {}

    record Result(
            long requested, long flow, long cost,
            boolean metDemand, boolean maximal,
            boolean[] sourceSide, List<String> steps) {}

    static final class Network {
        final int n;
        final List<List<Edge>> adj;
        final List<Edge> original = new ArrayList<>();
        boolean used;

        Network(int n) {
            if (n <= 0) {
                throw new IllegalArgumentException(
                        "Network needs vertices");
            }
            this.n = n;
            this.adj = new ArrayList<>();
            for (int u = 0; u < n; u++) {
                adj.add(new ArrayList<>());
            }
        }

        void addArc(int u, int v, long capacity, long cost) {
            if (u < 0 || u >= n || v < 0 || v >= n) {
                throw new IllegalArgumentException(
                        "Invalid endpoint");
            }
            if (capacity < 0) {
                throw new IllegalArgumentException(
                        "Capacity must be nonnegative");
            }
            long reverseCost = Math.negateExact(cost);
            Edge forward = new Edge(
                    u, v, capacity, cost, capacity, true);
            Edge backward = new Edge(
                    v, u, 0, reverseCost, 0, false);
            forward.reverse = backward;
            backward.reverse = forward;
            adj.get(u).add(forward);
            adj.get(v).add(backward);
            original.add(forward);
        }

        // Bellman-Ford with virtual super-source:
        // dist=0 at EVERY vertex, no need to add a virtual node.
        // Inspect only residual edges with residual>0.
        void checkNoNegativeCycle() {
            long[] dist = new long[n];
            for (int pass = 0; pass < n; pass++) {
                boolean changed = false;
                for (int u = 0; u < n; u++) {
                    for (Edge e : adj.get(u)) {
                        if (e.residual <= 0) continue;
                        long candidate = Math.addExact(
                                dist[u], e.unitCost);
                        if (candidate < dist[e.to]) {
                            dist[e.to] = candidate;
                            changed = true;
                            if (pass == n - 1) {
                                throw new IllegalArgumentException(
                                        "Negative-cost cycle");
                            }
                        }
                    }
                }
                if (!changed) break;
            }
        }

        Shortest shortestPath(int s, int t) {
            long[] dist = new long[n];
            boolean[] reachable = new boolean[n];
            reachable[s] = true;

            // Bellman-Ford: at most n-1 passes.
            for (int pass = 1; pass < n; pass++) {
                boolean changed = false;
                for (int u = 0; u < n; u++) {
                    if (!reachable[u]) continue;
                    for (Edge e : adj.get(u)) {
                        if (e.residual <= 0) continue;
                        long candidate = Math.addExact(
                                dist[u], e.unitCost);
                        if (!reachable[e.to]
                                || candidate < dist[e.to]) {
                            reachable[e.to] = true;
                            dist[e.to] = candidate;
                            changed = true;
                        }
                    }
                }
                if (!changed) break;
            }
            if (!reachable[t]) return null;

            // Pick one SIMPLE path via BFS on tight edges.
            Edge[] parent = new Edge[n];
            boolean[] seen = new boolean[n];
            ArrayDeque<Integer> queue = new ArrayDeque<>();
            seen[s] = true;
            queue.addLast(s);

            while (!queue.isEmpty() && !seen[t]) {
                int u = queue.removeFirst();
                for (Edge e : adj.get(u)) {
                    if (e.residual <= 0
                            || !reachable[e.to] || seen[e.to]) {
                        continue;
                    }
                    long candidate = Math.addExact(
                            dist[u], e.unitCost);
                    if (candidate != dist[e.to]) continue;

                    seen[e.to] = true;
                    parent[e.to] = e;
                    queue.addLast(e.to);
                    if (e.to == t) break;
                }
            }
            if (!seen[t]) {
                throw new IllegalStateException(
                        "No tight shortest path");
            }
            return new Shortest(parent, dist[t]);
        }

        boolean[] reachableResidual(int s) {
            boolean[] seen = new boolean[n];
            ArrayDeque<Integer> queue = new ArrayDeque<>();
            seen[s] = true;
            queue.addLast(s);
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

        Result minCostUpTo(int s, int t, long requested) {
            if (s < 0 || s >= n || t < 0 || t >= n
                    || s == t) {
                throw new IllegalArgumentException(
                        "Invalid source/sink");
            }
            if (requested < 0) {
                throw new IllegalArgumentException(
                        "Requested flow must be nonnegative");
            }
            if (used) {
                throw new IllegalStateException(
                        "Network already solved");
            }
            used = true;
            checkNoNegativeCycle();

            long sent = 0, totalCost = 0;
            List<String> steps = new ArrayList<>();

            while (sent < requested) {
                Shortest sp = shortestPath(s, t);
                if (sp == null) break;

                long delta = Math.subtractExact(requested, sent);
                List<Integer> pathReverse = new ArrayList<>();
                List<String> reverseSteps = new ArrayList<>();
                pathReverse.add(t);

                for (int v = t; v != s; ) {
                    Edge e = sp.parent()[v];
                    delta = Math.min(delta, e.residual);
                    if (!e.original) {
                        reverseSteps.add(e.from + "->" + e.to);
                    }
                    v = e.from;
                    pathReverse.add(v);
                }
                java.util.Collections.reverse(pathReverse);
                java.util.Collections.reverse(reverseSteps);

                // Compute cost BEFORE mutating residual,
                // catching candidate overflow.
                long newCost = Math.addExact(
                        totalCost,
                        Math.multiplyExact(delta, sp.unitCost()));
                long newSent = Math.addExact(sent, delta);

                for (int v = t; v != s; ) {
                    Edge e = sp.parent()[v];
                    e.residual =
                            Math.subtractExact(e.residual, delta);
                    e.reverse.residual = Math.addExact(
                            e.reverse.residual, delta);
                    v = e.from;
                }

                sent = newSent;
                totalCost = newCost;
                steps.add("path=" + showPath(pathReverse)
                        + " delta=" + delta
                        + " unitCost=" + sp.unitCost()
                        + " reverse=" + (reverseSteps.isEmpty()
                           ? "none" : String.join(",", reverseSteps)));

                // Preserve optimal invariant for sent value.
                checkNoNegativeCycle();
            }

            boolean[] sourceSide = reachableResidual(s);
            boolean maximal = !sourceSide[t];
            return new Result(
                    requested, sent, totalCost,
                    sent == requested, maximal,
                    sourceSide, List.copyOf(steps));
        }

        boolean validSolution(int s, int t, Result r) {
            long[] balance = new long[n];
            long computedCost = 0;
            for (Edge e : original) {
                long flow = Math.subtractExact(
                        e.capacity, e.residual);
                if (flow < 0 || flow > e.capacity
                        || e.reverse.reverse != e
                        || e.reverse.residual != flow) {
                    return false;
                }
                balance[e.from] =
                        Math.addExact(balance[e.from], flow);
                balance[e.to] =
                        Math.subtractExact(balance[e.to], flow);
                computedCost = Math.addExact(
                        computedCost,
                        Math.multiplyExact(flow, e.unitCost));
            }

            if (computedCost != r.cost()
                    || balance[s] != r.flow()
                    || balance[t] != -r.flow()
                    || r.metDemand() != (r.flow() == r.requested())) {
                return false;
            }
            for (int u = 0; u < n; u++) {
                if (u != s && u != t && balance[u] != 0) {
                    return false;
                }
            }

            if (r.maximal()) {
                long cutCapacity = 0;
                for (Edge e : original) {
                    if (r.sourceSide()[e.from]
                            && !r.sourceSide()[e.to]) {
                        cutCapacity = Math.addExact(
                                cutCapacity, e.capacity);
                    }
                }
                if (cutCapacity != r.flow()) return false;
            }
            return !r.maximal() || !r.sourceSide()[t];
        }

        String realArcs() {
            StringJoiner out = new StringJoiner(
                    ", ", "[", "]");
            for (Edge e : original) {
                long flow = Math.subtractExact(
                        e.capacity, e.residual);
                out.add(e.from + "->" + e.to
                        + ":" + flow + "/" + e.capacity
                        + "@" + e.unitCost);
            }
            return out.toString();
        }
    }

    static Network network(int n, long[][] arcs) {
        Network net = new Network(n);
        for (long[] a : arcs) {
            net.addArc((int) a[0], (int) a[1], a[2], a[3]);
        }
        return net;
    }

    static String showSide(boolean[] side) {
        StringJoiner out = new StringJoiner(
                ", ", "[", "]");
        for (int u = 0; u < side.length; u++) {
            if (side[u]) out.add(Integer.toString(u));
        }
        return out.toString();
    }

    static void report(String label, Result r) {
        System.out.println(label
                + " flow=" + r.flow()
                + " cost=" + r.cost()
                + " met=" + r.metDemand()
                + " maximal=" + r.maximal());
    }

    // Independent oracle: TRY EVERY FLOW f(e)=0..capacity
    // on each real edge, without using residual/shortest paths.
    static Map<Long, Long> enumerateFlows(
            int n, List<long[]> arcs, int s, int t) {
        Map<Long, Long> bestByValue = new HashMap<>();
        long[] balance = new long[n];
        enumerateRec(arcs, 0, balance, 0,
                s, t, bestByValue);
        return bestByValue;
    }

    static void enumerateRec(
            List<long[]> arcs, int at, long[] balance,
            long cost, int s, int t,
            Map<Long, Long> bestByValue) {
        if (at == arcs.size()) {
            if (balance[s] < 0 || balance[s] != -balance[t]) {
                return;
            }
            for (int u = 0; u < balance.length; u++) {
                if (u != s && u != t && balance[u] != 0) {
                    return;
                }
            }
            bestByValue.merge(balance[s], cost, Math::min);
            return;
        }

        long[] e = arcs.get(at);
        int u = (int) e[0], v = (int) e[1];
        long capacity = e[2], unitCost = e[3];
        for (long f = 0; f <= capacity; f++) {
            balance[u] += f;
            balance[v] -= f;
            enumerateRec(arcs, at + 1, balance,
                    cost + f * unitCost, s, t, bestByValue);
            balance[u] -= f;
            balance[v] += f;
        }
    }

    static boolean inputNegativeCycle(
            int n, List<long[]> arcs) {
        Network net = new Network(n);
        for (long[] e : arcs) {
            net.addArc((int) e[0], (int) e[1], e[2], e[3]);
        }
        try {
            net.checkNoNegativeCycle();
            return false;
        } catch (IllegalArgumentException ex) {
            if (!"Negative-cost cycle".equals(ex.getMessage())) {
                throw ex;
            }
            return true;
        }
    }

    static Network build(int n, List<long[]> arcs) {
        Network net = new Network(n);
        for (long[] e : arcs) {
            net.addArc((int) e[0], (int) e[1], e[2], e[3]);
        }
        return net;
    }

    static int rngState = 20261110;

    // Deterministic unsigned 32-bit LCG.
    static int randomInt(int bound) {
        rngState = rngState * 1664525 + 1013904223;
        return (int) (Integer.toUnsignedLong(rngState) % bound);
    }

    record Checks(
            int networks, int accepted, int rejected, int demands) {}

    static final class Counter {
        int networks, accepted, rejected, demands;
    }

    static void checkCase(
            int n, List<long[]> arcs, Counter c) {
        c.networks++;

        if (inputNegativeCycle(n, arcs)) {
            c.rejected++;
            try {
                build(n, arcs).minCostUpTo(0, n - 1, 1);
                throw new AssertionError("Negative cycle accepted");
            } catch (IllegalArgumentException ex) {
                if (!"Negative-cost cycle".equals(ex.getMessage())) {
                    throw ex;
                }
            }
            return;
        }

        c.accepted++;
        Map<Long, Long> oracle =
                enumerateFlows(n, arcs, 0, n - 1);

        for (int limit = 0; limit <= 3; limit++) {
            Network net = build(n, arcs);
            Result actual = net.minCostUpTo(0, n - 1, limit);

            long desiredFlow = -1;
            long desiredCost = 0;
            for (Map.Entry<Long, Long> entry
                    : oracle.entrySet()) {
                long value = entry.getKey();
                if (value <= limit && value > desiredFlow) {
                    desiredFlow = value;
                    desiredCost = entry.getValue();
                }
            }
            if (actual.flow() != desiredFlow
                    || actual.cost() != desiredCost
                    || !net.validSolution(0, n - 1, actual)) {
                throw new AssertionError(
                        "Mismatch n=" + n
                        + " demand=" + limit
                        + " flow=" + actual.flow()
                        + " cost=" + actual.cost()
                        + " expected=" + desiredFlow
                        + "/" + desiredCost);
            }
            c.demands++;
        }
    }

    static Checks verifySmallNetworks() {
        Counter c = new Counter();

        // n=2,3: each directed edge u!=v has 3 choices:
        // absent; cap=1,cost=-1; cap=2,cost=2.
        for (int n = 2; n <= 3; n++) {
            int directedPairs = n * (n - 1);
            int total = 1;
            for (int j = 0; j < directedPairs; j++) {
                total *= 3;
            }
            for (int code = 0; code < total; code++) {
                List<long[]> arcs = new ArrayList<>();
                int x = code;
                for (int u = 0; u < n; u++) {
                    for (int v = 0; v < n; v++) {
                        if (u == v) continue;
                        int k = x % 3;
                        x /= 3;
                        if (k > 0) {
                            arcs.add(new long[]{
                                u, v, k, k == 1 ? -1 : 2
                            });
                        }
                    }
                }
                checkCase(n, arcs, c);
            }
        }

        // n=4 DAG: each edge u<v has 4 choices:
        // absent; cap=1/cost=-2,0,3.
        int[] costs = {0, -2, 0, 3};
        for (int code = 0; code < 4096; code++) {
            List<long[]> arcs = new ArrayList<>();
            int x = code;
            for (int u = 0; u < 4; u++) {
                for (int v = u + 1; v < 4; v++) {
                    int k = x % 4;
                    x /= 4;
                    if (k > 0) {
                        arcs.add(new long[]{u, v, 1, costs[k]});
                    }
                }
            }
            checkCase(4, arcs, c);
        }

        // 700 networks n=2..5, 1..6 edges, cap=0..2,
        // cost=-3..3, possibly containing self-loops/parallel edges.
        for (int test = 0; test < 700; test++) {
            int n = 2 + randomInt(4);
            int m = 1 + randomInt(6);
            List<long[]> arcs = new ArrayList<>();
            for (int i = 0; i < m; i++) {
                arcs.add(new long[]{
                    randomInt(n), randomInt(n),
                    randomInt(3), randomInt(7) - 3
                });
            }
            checkCase(n, arcs, c);
        }

        return new Checks(c.networks, c.accepted,
                c.rejected, c.demands);
    }

    public static void main(String[] args) {
        long[][] rerouteEdges = {
            {0,1,1,0}, {0,2,1,0},
            {1,3,1,4}, {1,4,1,5}, {2,3,1,6},
            {3,5,1,0}, {4,5,1,0}
        };
        Network reroute = network(6, rerouteEdges);
        Result r = reroute.minCostUpTo(0, 5, 2);
        report("reroute", r);
        for (int i = 0; i < r.steps().size(); i++) {
            System.out.println("reroute step" + (i + 1)
                    + " " + r.steps().get(i));
        }
        System.out.println("reroute arcs=" + reroute.realArcs());
        System.out.println("reroute sourceSide="
                + showSide(r.sourceSide()));
        System.out.println("reroute valid="
                + reroute.validSolution(0, 5, r));

        report("reroute1",
                network(6, rerouteEdges).minCostUpTo(0, 5, 1));
        report("reroute3",
                network(6, rerouteEdges).minCostUpTo(0, 5, 3));

        long[][] negativeEdges = {
            {0,1,2,-3}, {1,3,2,2},
            {0,2,2,2}, {2,3,2,0}
        };
        report("negative3",
                network(4, negativeEdges).minCostUpTo(0, 3, 3));
        report("negative4",
                network(4, negativeEdges).minCostUpTo(0, 3, 4));

        long[][] parallelEdges = {
            {0,1,2,2}, {0,1,1,1},
            {1,2,2,0}, {0,2,2,5}
        };
        report("parallel3",
                network(3, parallelEdges).minCostUpTo(0, 2, 3));
        report("parallel4",
                network(3, parallelEdges).minCostUpTo(0, 2, 4));

        report("antiparallel3",
                network(3, new long[][]{
                    {0,1,2,1}, {1,0,1,2},
                    {1,2,2,1}, {0,2,1,5}
                }).minCostUpTo(0, 2, 3));

        report("disconnected1",
                network(4, new long[][]{
                    {0,1,3,1}, {2,3,4,1}
                }).minCostUpTo(0, 3, 1));

        report("selfLoop1",
                network(3, new long[][]{
                    {0,0,3,1}, {0,1,1,0}, {1,2,1,2}
                }).minCostUpTo(0, 2, 1));

        try {
            network(3, new long[][]{
                {0,1,1,1}, {1,0,1,-3}, {0,2,1,5}
            }).minCostUpTo(0, 2, 1);
            throw new AssertionError("Negative cycle accepted");
        } catch (IllegalArgumentException ex) {
            System.out.println("negativeCycleRejected="
                    + ex.getMessage());
        }

        try {
            network(4, new long[][]{
                {0,3,1,5}, {1,2,1,-3}, {2,1,1,0}
            }).minCostUpTo(0, 3, 1);
            throw new AssertionError(
                    "Disconnected negative cycle accepted");
        } catch (IllegalArgumentException ex) {
            System.out.println("disconnectedNegativeCycleRejected="
                    + ex.getMessage());
        }

        Checks checked = verifySmallNetworks();
        System.out.println("testedNetworks=" + checked.networks());
        System.out.println("acceptedNetworks=" + checked.accepted());
        System.out.println("rejectedNetworks=" + checked.rejected());
        System.out.println("testedDemands=" + checked.demands());
    }
}
~~~

Save as **MinCostAugmentingPathsDemo.java**. Run with **JDK 17 or newer**:

~~~bash
javac MinCostAugmentingPathsDemo.java
java MinCostAugmentingPathsDemo
~~~

**Expected output for the edge order in the code:**

~~~text
reroute flow=2 cost=11 met=true maximal=true
reroute step1 path=0->1->3->5 delta=1 unitCost=4 reverse=none
reroute step2 path=0->2->3->1->4->5 delta=1 unitCost=7 reverse=3->1
reroute arcs=[0->1:1/1@0, 0->2:1/1@0, 1->3:0/1@4, 1->4:1/1@5, 2->3:1/1@6, 3->5:1/1@0, 4->5:1/1@0]
reroute sourceSide=[0]
reroute valid=true
reroute1 flow=1 cost=4 met=true maximal=false
reroute3 flow=2 cost=11 met=false maximal=true
negative3 flow=3 cost=0 met=true maximal=false
negative4 flow=4 cost=2 met=true maximal=true
parallel3 flow=3 cost=8 met=true maximal=false
parallel4 flow=4 cost=13 met=true maximal=true
antiparallel3 flow=3 cost=9 met=true maximal=true
disconnected1 flow=0 cost=0 met=false maximal=true
selfLoop1 flow=1 cost=2 met=true maximal=true
negativeCycleRejected=Negative-cost cycle
disconnectedNegativeCycleRejected=Negative-cost cycle
testedNetworks=5534
acceptedNetworks=5141
rejectedNetworks=393
testedDemands=20564
~~~

### Reading Result Fields

- `flow` is the actual number of units sent, **not assumed equal to demand**.
- `cost` is the sum `sum(flowOnRealEdge × unitCost)` over **each real edge**.
- `met` indicates whether demand was completely satisfied `flow==requested`.
- `maximal` means **no s→t path remains in the residual network** of the final solution; this field can be false when stopping early because demand was met.
- `sourceSide` is the set of vertices still reachable from s in the final residual graph. When `maximal=true`, it defines a min-cut whose capacity equals `flow`.
- `step path` is a **path in the residual network**, which may include reverse edges absent from the input graph.
- `reverse=3->1` in step 2 **cancels flow on real edge 1→3**, not transports a unit along a real 3→1 route.
- `cost` may be negative; e.g., `negative3` sends two units via a path of unit cost −1 and one unit via a path of unit cost 2, totaling −2+2=0.
- `parallel3` and `parallel4` test two real 0→1 edges with different costs; the program keeps them as two separate residual pairs.
- `selfLoop1` has a positive-cost self-loop with no effect on s–t value; if a self-loop has negative cost and positive capacity, the algorithm **rejects** it due to creating a negative cycle.

### Single-Use API Limit and Overflow

The sample `Network` supports only **one `minCostUpTo` call per object**. The residual network is mutated after solving; calling it again starting at `sent=0` would mix stale state and misreport flow/cost. The code uses `used` to guard against this misuse. To solve another demand, create a fresh `Network` with the **same initial real edges**.

Costs can be negative integers, yet `Math.negateExact(cost)` rejects `Long.MIN_VALUE` because its negation cannot be represented in `long`. Additions and multiplications use `Math.addExact` and `Math.multiplyExact` to **detect overflow** rather than silently corrupting optimality. For very large values, use a wider exact numeric type (such as `BigInteger`) and adapt the arithmetic accordingly. If an arithmetic error occurs mid-update, the demo does not automatically roll back the whole state; do not reuse that object as a valid result.

## 11. Independent Verification by Brute-Forcing All Flow Assignments

The `verifySmallNetworks` suite does not merely compare costs against an identical SSP solver. It uses an **independent oracle** that tests every flow assignment per **real edge** in `0..capacity` and directly verifies:
- each flow lies in `[0,capacity]`;
- conservation at all vertices other than s,t;
- net value at source/sink;
- total cost = sum of `flow×unitCost`;
- for each sendable value, what the minimum cost is.

For each demand level L, the oracle selects the **largest sendable flow value not exceeding L**, then takes the **minimum cost among flows having that exact value**. That matches the `minCostUpTo` contract, even when L is unreachable.

### Tested Datasets

| Group | Networks |
| --- | ---: |
| n=2, two directed edge pairs u≠v, three states each | 9 |
| n=3, six directed edge pairs u≠v, three states each | 729 |
| n=4 DAG, six pairs u<v, four states each | 4,096 |
| Deterministic pseudorandom networks n=2..5, possibly with self-loops/parallel | 700 |
| **Total** | **5,534** |

For n=2,3, the three states per pair are: absent; capacity 1 cost −1; or capacity 2 cost 2. For the n=4 DAG, the four states are: absent; capacity 1 cost −2; capacity 1 cost 0; capacity 1 cost 3.

The 700 additional networks have 1..6 edges, capacities 0..2, unit costs −3..3, generated deterministically. This group can include parallel edges, bidirectional real edges, or self-loops.

Before comparing against the oracle, both the model and the program **classify negative-cost cycles** in the initial residual network. Networks with negative cycles are **rejected per contract**, rather than mistakenly treated as valid simple SSP min-cost instances.

Independent comparison results:

- **5,534** configurations examined.
- **5,141** configurations satisfied the no-negative-cost-cycle assumption.
- **393** configurations had a negative-cost cycle and were rejected.
- For each valid configuration, tested demands `L=0,1,2,3`, totaling **20,564 demand queries**, with both flow values and costs matching the oracle.

Tests also verify per result: valid forward/reverse residuals, per-vertex conservation, total cost recomputed from real edges, and the min-cut certificate when `maximal=true`.

**Why is proof still needed?** Brute-forcing small networks catches code bugs — especially **negative reverse edges**, **0-cycles**, **0 capacity**, **disconnected networks**, **unmet demand**, and **negative costs**. Yet 5,534 finite networks cannot replace conservation arguments, shortest-path optimality, and the no-negative-residual-cycle theorem for arbitrary networks.

## 12. Comparison with Related Problems

| Problem | Objective | Difference from SSP Min-Cost |
| --- | --- | --- |
| **Max-flow** | Maximize throughput | Ignores cost |
| **Min-cut** | Find minimum-capacity cut | Certifies max-flow value, does not solve min cost |
| **Shortest path** | Find one cheapest path | Does not handle multi-unit capacity, bottlenecks, rerouting |
| **Min-cost flow fixed demand** | Send exact F at min total cost | Reports infeasible if max-flow < F |
| **Min-cost max-flow** | Maximum flow value, min cost among those | Continues augmenting until no s→t path remains |
| **Circulation** | Balance at every vertex, often no separate s,t | May optimize around cycles; needs extra constraints |
| **Lower-bounded flow** | Both lower and upper bounds per edge | Must transform problem and balance demands |
| **Weighted assignment / matching** | Pair objects to minimize cost | Can be modeled as min-cost flow, or solved via Hungarian, etc. |

### When Should SSP Be Chosen?

SSP is intuitive when:
- the network is not huge;
- understanding each incremental flow decision is valuable;
- capacities are integers and the number of augmentations is moderate;
- initial absence of negative cycles in the residual graph can be guaranteed or handled/rejected per specification.

On large networks with many augmentations, per-round Bellman–Ford can be slow; potentials + Dijkstra, cost scaling, and specialized algorithms can perform better. When only max-flow without costs is needed, Dinic or Edmonds–Karp is simpler.

## 13. Edge Cases and Common Mistakes

| Case | Handling |
| --- | --- |
| Demand F=0 | Send 0, cost 0 **assuming no initial negative cycle** |
| No s→t path | Send 0, `met=false` if F>0, `maximal=true` |
| Demand exceeds max-flow | Send max-flow, min cost for actual sent value, `met=false` |
| Capacity-0 edge | Cannot be used to augment, even with negative cost |
| Cost-0 edge | Handled normally; tied paths may exist |
| Negative-cost edge without negative cycle | Handled validly by Bellman–Ford |
| Negative-cost cycle with positive residual | **Rejected** by this SSP version |
| Negative-cost cycle in component unreachable from s | Still rejected to avoid missing cost-reducing circulations |
| Self-loop with negative cost and positive capacity | Forms a negative cycle, rejected |
| Self-loop with nonnegative cost | Cannot increase s–t flow; can be skipped in augmenting paths |
| Two parallel edges | Store/update each Edge and reverse separately |
| Both real u→v and v→u | Do not confuse with reverse residual edge of the other |
| Huge costs | Detect overflow via `Math.addExact`/`multiplyExact` |
| `Cost=Long.MIN_VALUE` | `negateExact` cannot represent reversed edge in `long` |
| Calling solver twice on mutated residual | Must deliberately reset or create a new `Network` |
| Source equals sink | Reject under s–t flow contract |
| Dijkstra when residual still has negative cost | Incorrect without reweighting |
| Demand met before max-flow reached | `met=true` yet `maximal` can be `false` |
| No residual path remains | `maximal=true`, min-cut can certify flow value |

Typical mistakes:
1. **Confusing unit cost with capacity**, allowing negative costs while inconsistently rejecting negative capacities.
2. **Picking the fewest-edge path instead of the cheapest** by total cost.
3. **Running Dijkstra directly** when the residual graph contains negative-cost edges.
4. **Forgetting reverse residual edges or failing to negate reverse cost**.
5. **Updating forward residual without updating reverse**, unable to cancel prior flow.
6. **Storing parent vertex instead of parent edge**, updating the wrong edge in a multigraph.
7. **Failing to cap delta by remaining demand**, overshooting F.
8. **Taking path unit cost without multiplying by bottleneck**, wrong when `delta>1`.
9. **Treating an augmenting path with reverse edges as a real physical path**, leading to wrong explanations.
10. **Failing to verify conservation** when validating a flow assignment.
11. **Confusing total cost with total sent flow**, or reporting `met=true` when only partially satisfied.
12. **Ignoring initial negative cycles**, missing cost reductions via circulations.
13. **Detecting negative cycles only reachable from s**, missing negative cycles in other components.
14. **Thinking min-cut certifies min-cost**, whereas a cut certifies only max-flow value.
15. **Counting reverse residual edges into total cost as real edges**, double-counting cost.
16. **Merging opposing real edges with reverse residual edges**, breaking cancellation semantics.
17. **Ignoring overflow in `capacity×cost` products**, flipping total cost's sign.
18. **Calling the solver again on a mutated residual network with `sent` starting at 0**, producing inconsistent results.
19. **Assuming all costs must be nonnegative**, ignoring profit/discount edges.
20. **Trusting parent pointers from a relaxation pass affected by 0-cost cycles without verifying a simple path**, instead of building a simple path over tight edges.

## 14. Guided Practice Exercises

**Exercise 1 — Capacity and cost.** An edge has capacity 5 and unit cost −2. Is sending 3 units valid for capacity alone? What is the cost contribution?

*Answer:* Capacity-valid since 0≤3≤5; cost = 3×(−2)=**−6**. The whole network must still conserve flow.

**Exercise 2 — Conservation.** Intermediate vertex x receives 2 units from a, 3 from b, and sends 4 to c. Is this a feasible flow?

*Answer:* No. Inflow=5, outflow=4, missing 1 unit.

**Exercise 3 — Bottleneck.** Residual path has residuals [8,3,5], remaining demand is 2. How much to augment?

*Answer:* Min(8,3,5,2)=**2**.

**Exercise 4 — Added cost.** A residual path has unit cost −4, augmenting by `\Delta=3`. How does `totalCost` change?

*Answer:* 3×(−4)=**−12**.

**Exercise 5 — Reverse edge.** Real edge 1→3 capacity 1 cost 4 currently has flow 1. What are forward/reverse residuals and costs?

*Answer:* Forward residual 0 cost +4; reverse 3→1 residual 1 cost −4. Traversing 1 unit in reverse sets real flow 1→3 back to 0 and reduces cost by 4.

**Exercise 6 — Rerouting example.** After path `0→1→3→5` cost 4, why does the second path use `0→2→3→1→4→5` cost 7?

*Answer:* Edge 3→1 is the reverse residual of cost −4, canceling 1→3 flow and shifting to 1→4. Total 0+6−4+5+0=7; flow value increases by 1.

**Exercise 7 — Final cost.** Given two augmenting paths of unit costs 4 and 7, each with bottleneck 1, what is `totalCost`?

*Answer:* 1×4+1×7=**11**. Can be cross-checked via the two real paths 0→1→4→5 cost 5 and 0→2→3→5 cost 6.

**Exercise 8 — Unreachable demand.** If a network can send at most 2 units while F=3 is requested, what is the `minCostUpTo` contract result?

*Answer:* Returns `flow=2`, `met=false`, and minimum cost for a flow of value 2; never call it a solution for sending exact 3.

**Exercise 9 — Negative-cost edge.** Does a real edge of cost −3 automatically make the problem invalid?

*Answer:* No. We only require no **negative-cost cycle with positive residual capacity** in the initial network. Isolated negative edges are handled by Bellman–Ford.

**Exercise 10 — Negative cycle outside source component.** There is a negative cycle on two vertices unreachable from s. Why does this lesson still consider it significant?

*Answer:* A circulation can be pushed around that cycle to reduce total cost without altering the s–t flow value. A simple s–t augmenting-path solver does not handle it automatically, so it must be rejected or solved via cycle-canceling.

**Exercise 11 — Cheapest path.** Path A has 2 edges with total cost 9; path B has 3 edges with total cost 4. Both have enough residual. Which should be chosen to send one more unit?

*Answer:* B, because **cost 4** is lower than cost 9; edge count is not the objective.

**Exercise 12 — Potentials.** If `a_\pi(u,v)=a(u,v)+\pi[u]-\pi[v]`, by what amount does total reduced cost along an s→t path differ from real cost?

*Answer:* Constant `\pi[s]-\pi[t]`. Since the constant is identical for every s→t path, optimal paths are preserved.

**Exercise 13 — Min-cut.** A flow has value 5 and a min-cut has capacity 5. Is it guaranteed to have min-cost among flows of value 5?

*Answer:* **Not yet**. A cut certifies throughput is maximum, not that cost is minimum. A cost-optimality condition such as no negative-cost residual cycle is also needed.

**Exercise 14 — Time complexity.** Using O(VE) Bellman–Ford per augmenting path across K augmentations, what is the complexity?

*Answer:* O(KVE), plus initialization/checking costs. With integer capacities and each `\Delta\ge1`, K≤F when sending up to F units, giving O(FVE) — a **value-dependent** bound, not necessarily good for huge capacities.

**Exercise 15 — Bidirectional real edges.** Given two real edges u→v cost 3 and v→u cost 5. What is the cost of the reverse residual edge of u→v?

*Answer:* **−3**, not +5. Real edge v→u cost +5 is a **different** edge from reverse residual v→u cost −3.

## 15. Checklist for Writing Solutions and Reading Output

1. **Clarify the goal:** exact F or min-cost max-flow; when F is unreachable, should it report infeasible or maximum flow up to F?
2. **Distinguish capacity, unit cost, actual flow**; capacities are nonnegative whereas costs can be negative.
3. **Model conservation** at all intermediate vertices and net flow value at s/t.
4. **Verify negative-cycle assumptions.** If data has an initial negative-cost residual cycle, simple SSP from 0 flow is insufficient for global optimality.
5. **Build residual Edge pairs** with forward capacity U, reverse 0, and forward cost +a, reverse −a.
6. **Search paths by cost, not edge count.** Bellman–Ford handles negative edges; if using Dijkstra, ensure valid nonnegative reduced costs.
7. **Store parent edge** and choose a simple s→t path with positive residual on all edges.
8. **Compute `delta=min(bottleneck,F−sent)`** and update both residual and reverse.
9. **Accumulate `sent` and `totalCost` separately**, where `deltaCost=delta×unitCost(path)` can be negative.
10. **Stop when reaching F or running out of s→t residual paths**, noting `metDemand` and `maximal` are not synonyms.
11. **Recompute cost from real edges**, check `0≤flow≤capacity` and conservation after solving.
12. **If max-flow is reached**, use a residual cut to certify value; use no-negative-residual-cycle to certify min-cost.
13. **Test edge cases:** cap 0, negative cost, self-loops, parallel edges, bidirectional edges, disconnected, F=0, F exceeding max, overflow.
14. **Separate cost optimization from throughput optimization** in reports, avoiding calling a smaller F'<F flow a solution to demand F.
15. **Use a brute-force oracle** on small graphs, comparing value, cost, and feasibility rather than only total throughput.

## Key Takeaways

- **Min-cost flow** optimizes `sum(flow×unitCost)` subject to capacity and conservation; **min-cost max-flow** also maximizes flow value.
- The **residual network** allows both adding flow along forward edges and **canceling flow** along reverse edges with **negated cost**.
- **Successive shortest augmenting path:** find the cheapest s→t path in the residual network, augment by `delta=min(bottleneck,remaining)`, update the residual pair, and update `totalCost+=delta×pathCost`.
- **Bellman–Ford** works with negative edges; **Dijkstra** should be used only after ensuring nonnegative reduced costs via valid potentials.
- **Critical assumption:** this 0-flow-start SSP variant requires the initial residual network to have **no global negative-cost cycles**; negative cycles can host circulations lowering cost without changing value.
- **No s→t path remaining** certifies max-flow; **no negative-cost residual cycle remaining** certifies min-cost at the current value. Min-cut **does not by itself certify min-cost**.
- **Bottleneck governs flow increment**, while **residual path cost governs added cost**, including flow-cancellation steps via reverse edges.
- With the Bellman–Ford Java 17 implementation, time is O(KVE) for K augmentations; use potentials + Dijkstra to improve performance on large networks.
