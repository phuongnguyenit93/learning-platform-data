# The Push–Relabel Method

**Push–relabel** (also known as **preflow–push**) is an algorithm for finding the **maximum flow** on a directed network with nonnegative edge capacities. Unlike Ford–Fulkerson or Edmonds–Karp, which repeatedly search for **complete augmenting paths from source s to sink t**, push–relabel permits an intermediate state called a **preflow**: vertices in between may temporarily receive more flow than they have sent out. Step by step, the algorithm **pushes excess** across edges in the **residual graph**, and when unable to push along admissible edges, **raises a vertex's height label** to open up new push edges.

When intermediate vertices have no remaining excess, the preflow becomes a **feasible flow**. At the same time, the height labeling guarantees **no augmenting path exists from s to t in the residual network**, so that flow is **maximum** by the **max-flow min-cut** theorem.

This lesson belongs to the **Network Flows** topic, focusing on the **Push–relabel method**. Contents include the flow model and residual graph, preflow/height invariants, push and relabel operations, FIFO queue with discharge/current arc, a hand-worked example, termination and optimality proofs, complexity, certifying min-cut, reverse-edge structure in Java 17+, parallel/opposing/self-loop edges, overflow risks, independent verification, and practical variants.

**Objectives:** understand why allowing excess at intermediate vertices still leads to the right answer; accurately apply the **admissible residual edge** condition `height[u]=height[v]+1`; relabel an active vertex only when no admissible push edge exists; manage forward/reverse residual capacities; produce a max flow and min cut of **equal value**; and distinguish push–relabel from augmenting-path algorithms.

## 1. Flow Network Model

Given a directed graph `G=(V,E)` with `n=|V|≥2` vertices, source **s**, and sink **t**, `s≠t`. Each directed edge `e=(u,v)` has **nonnegative capacity** `c(e)≥0`. The graph may have multiple edges sharing the same endpoints (**parallel edges**), and may have two edges in opposite directions `u→v` and `v→u` (antiparallel edges). In this lesson's model, self-loops do not help move flow from source to sink and can be skipped when building the residual graph.

A feasible flow `f` must satisfy:

1. **Capacity bounds:** on original edge e, `0≤f(e)≤c(e)`.
2. **Flow conservation:** at every vertex `v≠s,t`, total incoming flow equals total outgoing flow.
3. **Flow value:** net flow leaving s minus flow entering s, equal to flow entering t minus flow leaving t.

The goal is to **maximize** the flow value:

**`|f| = Σ_{(s,v)∈E} f(s,v) − Σ_{(u,s)∈E} f(u,s)`.**

A small example:

~~~text
s(0) --(5)--> a(1) --(3)--> t(2)
~~~

The maximum flow value is **3**, because edge a→t has capacity only 3. Pushing 5 into a and then returning 2 units back to s is an intuitive illustration of a **preflow** state and pushing back across a reverse residual edge.

### Maximum Flow Is Not the Sum of Capacities Leaving the Source

The sum of capacities leaving the source is only an **upper bound** on max flow. Intermediate vertices or edges entering the sink can form bottlenecks. In the example above, the source can emit 5, yet only 3 reaches t; the algorithm must **return or reroute** the 2 excess units rather than reporting 5.

If t is unreachable from s via positive-capacity edges, the maximum value is **0**. When multiple optimal flows exist, the optimal value is still a unique number, although the exact distribution across edges can vary.

## 2. The Residual Graph: Key to Revising Flow

For an original edge `u→v` of capacity c and current flow f, we have:

- **Forward residual edge u→v:** `residualForward=c−f`; represents how much more can be pushed in the original direction.
- **Reverse residual edge v→u:** `residualReverse=f`; represents how much of the previously pushed flow can be **undone**.

The two residual edges are stored as **a linked pair**. When pushing `Δ` along a residual arc u→v:

**`residual(u→v) -= Δ`** and **`residual(reverse) += Δ`**.

Pushing along a reverse residual arc does not increase an invalid backward original flow; it **reduces the flow currently used** on the corresponding original edge. If the original graph genuinely contains an additional edge v→u, that edge must be stored as a **separate residual pair**.

### Reverse-Edge Example

An original edge 0→1 of capacity 8, having just pushed 5:

~~~text
Original: 0 --capacity 8--> 1

Residual:
0 --3--> 1
0 <--5-- 1
~~~

If we later push 2 along reverse residual arc 1→0, original flow becomes 3, forward residual rises to 5, and reverse residual drops to 3.

**Do not omit reverse edges!** Without them, the algorithm cannot undo initial choices and can get trapped in a suboptimal flow.

### Parallel and Antiparallel Edges

Suppose there are two original edges `0→1` with capacities 5 and 4. They are **two separate edges**, each with its **own reverse pair**. Their combined transport capability is 9.

If there is simultaneously an original edge `1→0` of capacity 7, it is a **separate forward edge in the reverse direction**, not to be confused with the reverse residual edges of the first two edges.

In an adjacency-list implementation, the safe pattern gives each `Edge`:

- `to`: opposite endpoint.
- `rev`: **index** of the reverse residual edge in `to`'s adjacency list.
- `residual`: current residual capacity.

When pushing, directly access `graph[e.to].get(e.rev)` to update the exact partner. **Do not look up the reverse edge solely by its two endpoints**, because multiple edges can share a vertex pair.

## 3. Preflow and Excess: How Does It Differ from a Feasible Flow?

A **preflow** still respects edge capacities, yet allows at intermediate vertices:

**`inflow(v) ≥ outflow(v)`.**

Define **excess**:

**`excess(v)=inflow(v)−outflow(v)`.**

For intermediate vertices v, preflow requires `excess(v)≥0`. If `excess(v)>0`, v is called **active** (holding excess needing processing). Source s may have **negative** excess from emitting flow, while sink t is allowed to accumulate excess and is never discharged.

Terminology:

| Concept | Meaning |
|---|---|
| `capacity(e)` | Nonnegative original edge capacity |
| `residual(e)` | Amount that can still be pushed along a residual arc |
| `excess(v)` | Inflow minus outflow at v |
| `height(v)` | Nonnegative integer height label of v |
| Active v | `v≠s,t` and `excess(v)>0` |
| Admissible residual edge | Arc u→v with residual>0 and `height(u)=height(v)+1` |
| Discharge(v) | Repeatedly push/relabel until `excess(v)=0` |

Upon termination, if **every intermediate vertex has excess=0**, the preflow satisfies conservation at those vertices and becomes a **feasible flow**. Excess at the sink is the resulting flow value (the max flow value once the algorithm finishes).

### Why Is Preflow Useful?

In augmenting-path algorithms, before every flow increase we must find an entire residual path **from s to t**. Push–relabel does not wait for a complete path: it pushes flow locally from an active vertex, even without yet knowing whether that flow will reach the sink or return to the source.

This produces local operations that pair easily with heuristics and perform well on certain large networks. However, **height labels** must be maintained properly so operations never cycle aimlessly.

## 4. Height Labels and the Valid Labeling Invariant

The algorithm maintains integer labels `h(v)≥0`, with:

- **`h(s)=n`**.
- **`h(t)=0`**.
- For every **residual arc u→v with residual>0**, the invariant:

**`h(u)≤h(v)+1`.**

This is the **valid labeling** invariant. It does not claim h(v) equals the exact shortest distance from v to t; height values act as a **relative certificate** guiding push direction. Along any residual path from u to t, the invariant implies path length is at least h(u) since h(t)=0; thus if h(u) exceeds the maximum edge count of a simple path, u can no longer have a residual path to t.

A residual arc `u→v` is called **admissible** when:

**`residual(u→v)>0` and `h(u)=h(v)+1`.**

Only push along admissible arcs. Intuitively, flow “flows **downhill by one step**” along height labels.

### Why h(s)=n?

So that after initialization, we can saturate all residual arcs leaving the source while preserving valid labeling. Initially all other vertices have h=0; after saturating every original edge leaving the source, forward residual arcs from the source have residual=0, while reverse residual arcs from neighbors back to the source have h(neighbor)=0 and h(s)=n, satisfying h(u)≤h(v)+1. Other edges have both endpoints at height=0.

More importantly, if a residual path `s⇝t` still existed later, take a simple path of at most n−1 edges. Summing `h(u)≤h(v)+1` along each arc yields:

**`h(s)≤h(t)+(n−1)=n−1`**,

contradicting `h(s)=n`. Therefore **a valid labeling with h(s)=n,h(t)=0 itself proves no residual s→t path exists**.

However, while intermediate vertices still hold excess, we do not yet have a **feasible flow**. Termination requires **both** no active vertices in the preflow and valid labeling, not merely a statement about residual paths.

## 5. Initializing the Preflow: Saturating the Source

Initialization step of push–relabel:

1. Set `h(s)=n` and `h(v)=0` for every other v.
2. Set `excess(v)=0` for all vertices.
3. For **every original edge leaving s** with capacity c>0 and head different from s, **push all c**.
4. Update forward/reverse residual arcs and excess at both endpoints.
5. Enqueue every intermediate vertex with excess>0 into the active queue.

For example, source 0 has two arcs:

`0→1` capacity 16 and `0→2` capacity 13.

After initialization:

- `h(0)=n`; all other heights 0.
- Both forward residual arcs from the source are saturated.
- `excess(0)=−29`.
- `excess(1)=16`, `excess(2)=13`.
- Vertices 1 and 2 are active; other vertices have no excess yet.

**Note:** 29 here **is not yet max flow**. The sink may only accept 23, and 6 units can be pushed back to the source after appropriate relabels.

Original arcs **entering s** produce residual arcs entering s (initial edge capacity) and reverse arcs from s with residual=0. Initialization only saturates **residual arcs with residual>0 leaving the source**; in this implementation, those are original outgoing edges from s with positive capacity, whereas reverse arcs from edges entering s start at 0.

### Arithmetic Limit When Saturating

The total capacity of edges leaving the source can be very large. If `long` stores excess, that total must fit in `long`, or a wider numeric type must be used. The Java code below **pre-checks** the sum of positive capacities leaving the source and rejects input if it exceeds `Long.MAX_VALUE`. This is an **engineering contract** of the demo, not a mathematical limitation of max flow.

## 6. The PUSH Operation: Pushing Excess Along an Admissible Arc

Suppose u is active, and there is a residual arc e=(u,v) satisfying:

**`e.residual>0`, `h(u)=h(v)+1`.**

Set:

**`Δ=min(excess(u),e.residual)`.**

Update:

~~~text
e.residual -= Δ
reverse(e).residual += Δ
excess[u] -= Δ
excess[v] += Δ
if v is a new active intermediate vertex:
    enqueue(v)
~~~

`Δ` is always positive because u is active and the residual arc has positive capacity. There are two cases:

- **Saturating push:** `Δ=e.residual` before the push; arc e becomes saturated, forward residual drops to 0.
- **Non-saturating push:** `Δ=excess(u)` and Δ is less than the prior residual; u runs out of excess and can stop discharging.

Pushing on a **reverse residual arc** undoes part of previously sent flow; the operation remains valid because the reverse pair is explicitly linked.

### How Is Excess Conserved?

With a push u→v:

- u loses Δ units of excess.
- v gains Δ units of excess.
- Total excess across all vertices **is unchanged**.

At intermediate vertex u, choosing Δ≤excess[u] keeps excess[u] nonnegative; other vertices only receive more, so the preflow invariant continues to hold.

If v is the **sink**, Δ accumulates in excess[t] and is never pushed further. If v is the **source**, excess[s] increases, meaning part of the initial preflow has been returned.

### Which Residual Edges Can a Push Change?

A push modifies only **the residual arc pair of that exact edge object**: the pushed arc decreases by Δ, and its reverse increases by Δ. When antiparallel edges are allowed — e.g., both original u→v and original v→u exist — they have **two separate pairs**; never merge arcs merely for sharing endpoints.

## 7. The RELABEL Operation: Raising Height When No Valid Push Remains

If u is still active yet **has no admissible residual arc**, raise u's height to:

**`h(u)=1+min{h(v): residual(u→v)>0}`.**

Consider only **residual arcs with positive capacity**; exclude saturated arcs from the minimum. Never relabel s or t.

Why is the formula right?

- Before relabeling, for every residual arc u→v, valid labeling held: `h(u)≤h(v)+1`.
- After relabeling, setting h(u) to 1 plus the minimum height among neighbors with remaining residual gives for every residual arc u→v:

  `h(u)=1+min h(neighbor)≤h(v)+1`.

- Residual edges **entering u** also do not break the invariant because h(u) **increases**, making the right-hand side of their inequalities larger.
- Because no arc was admissible while u still had excess, relabeling creates at least one admissible arc toward the neighbor achieving the minimum height.

### What If No Positive Residual Arc Leaves u?

In a valid preflow, an active intermediate vertex must have at least one residual arc to return or forward excess, such as the reverse edge of an arc that brought flow into u. Therefore in a valid state the min set is nonempty. The Java code throws an exception if this breaks — a sign of a residual/excess bug, not a normal situation to silently discard excess.

### Relabel Strictly Increases Height

When relabel is called because no admissible arc exists and excess remains, the formula never decreases height; in the standard algorithm, height increases. Height can exceed n for vertices needing to **return excess to the source**, because the source is fixed at height n. An intermediate vertex needs h=n+1 to push into the source across a residual arc.

Do not cap every vertex's height at n−1 like reverse BFS distance from the sink. Doing so would prevent excess that cannot reach t from returning to s.

## 8. DISCHARGE and the FIFO Queue Strategy

`discharge(u)` processes an active intermediate vertex until `excess[u]=0`.

Pseudocode:

~~~text
discharge(u):
    while excess[u] > 0:
        if currentEdge[u] == outResidual[u].size:
            relabel(u)
            currentEdge[u] = 0
        else:
            e = outResidual[u][currentEdge[u]]
            if e.residual > 0 and h[u] == h[e.to] + 1:
                push(u, e)
            else:
                currentEdge[u]++
~~~

Here `currentEdge[u]` is the **currently inspected edge pointer** (current arc). If the current edge is unusable, advance to the next edge. When the entire list is scanned and u still has excess, relabel u and restart from index 0 since u's height changed.

### FIFO Active Queue

The illustrated strategy:

1. When an intermediate vertex v receives positive excess and is not yet in the queue, append v to the tail of the queue.
2. Pop the front vertex u; clear its `inQueue[u]` flag, and call `discharge(u)`.
3. When a push makes another vertex active, append it to the tail of the queue.
4. Repeat until the queue is empty.

Each active vertex appears **at most once in the queue**, thanks to `inQueue[]`. Never enqueue source or sink; neither is discharged.

**No augmenting path s→t is not the direct stopping condition of FIFO.** The algorithm terminates when **no active intermediate vertex remains**, i.e., excess at every intermediate vertex is 0. At that moment we have a feasible flow and an optimality certificate from valid labeling.

### Current Arc Is Not a Flow-Tracking Pointer

`currentEdge[u]` is merely a scan position over u's residual arc list. It does not reorder edges, is not the ID of the heaviest-flow edge, and is not a “next vertex” on an s→t path. After relabeling u, reset it to 0; when a push clears u's excess, `discharge` returns. When u becomes active again later, the pointer can resume from its previous position; correctness holds even though other relabels may occasionally trigger re-scans.

## 9. Standard CLRS Example with Flow Value 23

Network with n=6, source 0, sink 5. Original edges:

| From | To | Capacity |
|---:|---:|---:|
| 0 | 1 | 16 |
| 0 | 2 | 13 |
| 1 | 2 | 10 |
| 2 | 1 | 4 |
| 1 | 3 | 12 |
| 2 | 4 | 14 |
| 3 | 2 | 9 |
| 4 | 3 | 7 |
| 3 | 5 | 20 |
| 4 | 5 | 4 |

This network includes both **opposing** edges 1→2 and 2→1, as well as paths through 3 and 4.

### Initialization

Set `h(0)=6`, all other heights 0. Push all 16 across 0→1 and 13 across 0→2. Result:

- `excess(0)=−29`.
- `excess(1)=16`.
- `excess(2)=13`.
- Other vertices have excess=0.

During each discharge, the active vertex pushes along admissible residual arcs or relabels if none exist. When part of the initial 29 units cannot reach the sink, reverse residuals allow returning it to the source.

### Result

The algorithm returns:

- **Maximum flow value: 23**.
- Source-side vertices reachable in the **final residual network**: `S={0,1,2,4}`.
- Complement: `T={3,5}`.

Original edges **from S to T**:

- 1→3 with capacity 12.
- 4→3 with capacity 7.
- 4→5 with capacity 4.

Thus cut capacity:

**`c(S,T)=12+7+4=23`**.

Edges **from T back to S** such as 3→2 are not added to the S→T cut capacity. The equality **flow=23=cutCapacity** both supplies an upper bound equal to the achieved value and proves optimality by the max-flow min-cut theorem.

### No Need to Print Every Push/Relabel Step

The exact sequence of pushes depends on edge order, FIFO queue order, current arc, and tie-breaking policies. Two valid implementations can take different push counts yet arrive at the same **max flow = 23**. The code below fixes input order so `sourceSide` is reproducible; the core certificate is **flow value equals cut capacity**, not matching a single step-by-step trace across every solver.

## 10. Max-Flow Min-Cut Theorem and Proof of Push–Relabel Correctness

### 10.1. Preflow Invariant

Initially after saturating the source, intermediate vertices receive flow without having sent it yet, so `excess(v)≥0`. In every push, `Δ≤excess(u)` and other vertices only gain flow. Hence every intermediate vertex always keeps nonnegative excess, satisfying the preflow condition.

When the active queue empties and all intermediate vertices have excess=0, we achieve **flow conservation** at all intermediate vertices. Paired residuals continue to enforce capacity bounds on every original edge. The preflow has become a **feasible flow**.

### 10.2. Valid Labeling Invariant

After source initialization, every positive residual arc satisfies `h(u)≤h(v)+1`. Pushing along an admissible arc u→v has `h(u)=h(v)+1`; the reverse arc v→u becomes positive yet also satisfies `h(v)≤h(u)+1`. All other arcs stay unchanged. Relabel sets h(u) to 1 plus minimum neighbor height, preserving the invariant for outgoing arcs from u while making incoming arc inequalities even looser. `height[s]=n` and `height[t]=0` never change.

### 10.3. No Residual Path from Source to Sink

Suppose a **simple** residual path from s to t of length k edges existed, `k≤n−1`. Applying valid labeling along each arc of the path:

`h(s)≤h(t)+k≤n−1`.

Yet `h(s)=n` and `h(t)=0`, a contradiction. Therefore **no residual s→t path remains**.

### 10.4. Optimality

Upon termination, the flow is feasible and no augmenting s→t path exists in the residual graph. By the max-flow min-cut theorem, this is a **maximum flow**.

We can also construct the certificate directly: run BFS/DFS in the final residual network from s over `residual>0` arcs. Call the reachable set S. Since t is unreachable, `s∈S`, `t∉S`. Every original edge from S to V\S is **saturated** (otherwise positive forward residual would make the other endpoint reachable), and every original flow from V\S back to S equals 0 in the standard cut representation. Hence:

**`|f|=c(S,V\S)`**.

Every feasible flow is ≤ the capacity of any cut. The found flow matches this cut and is therefore max flow; the cut is min cut.

### 10.5. Does the Algorithm Terminate?

Height of intermediate vertices is **non-decreasing** and bounded in terms of n in standard push–relabel; relabels increase height and cannot continue forever. Pushes divide into saturating pushes and non-saturating pushes clearing excess at u; operation counts are polynomially bounded under valid discharge strategies. Thus it cannot run forever by aimlessly pushing flow back and forth like a heightless method.

**Note:** correctness of the flow value does not depend on how many relabels FIFO specifically performs; however, proving the time bound requires the exact active-management, current-arc, and vertex-selection rules.

## 11. Complexity and Variants

Let `V=n`, `E=m`, using adjacency lists (DSU is unnecessary since this is a flow problem, not a spanning tree).

For **generic push–relabel**, a classic bound is **`O(V²E)`** time in residual-network operations; this can be tightened with vertex-selection rules, data structures, and heuristics. The **FIFO** version with discharge/current-arc management as implemented here has tighter analyses in the preflow–push literature, commonly reported as O(V³) for FIFO selection under standard assumptions. For a conservative bound without mixing up variants, **`O(V²E)`** holds for the generic algorithm, plus O(V+E) initialization. Do not blindly attach the **highest-label** or **dynamic trees** bounds to a FIFO version that does not implement them.

| Item | Impact |
|---|---|
| Build adjacency lists and reverse arcs | O(V+E) time, O(V+E) memory |
| Initialize source preflow | O(outdegree(s)) |
| FIFO push, relabel, discharge | Polynomial; use conservative bound O(V²E) |
| BFS on residual graph for source side | O(V+E) |
| Compute cut capacity from original edge list | O(E) |
| Height, excess, current arc, queue arrays | O(V) |
| Total memory including residual arcs | **O(V+E)** |

When E=0, O(V) vertex/array initialization is still required, so total time can be written conservatively as **O(V²E+V+E)** to account for edgeless graphs.

### Common Heuristics

**Highest-label:** replace FIFO by prioritizing the active vertex with maximum height. Often speeds up many networks, though it needs a different active-selection structure and corresponding theoretical bound.

**Global relabeling:** periodically run BFS from t on the **reversed residual graph** to reset heights close to residual distances to t. Must maintain valid labeling, properly handle vertices with no path to t, and keep h(s)=n unchanged. The sample code omits this heuristic so the basic push/relabel invariants remain transparent.

**Gap heuristic:** if a height level becomes empty (under appropriate conditions), vertices at higher levels can be lifted to a level representing unreachability to t, helping return excess sooner. Must be implemented carefully because mishandling gaps can break valid labeling.

**Current arc:** keeps the scan position in each vertex's edge list to avoid repeatedly inspecting useless edges within a discharge.

Heuristics **speed up** execution, yet must never alter the definitions of residual/excess or treat an unconserved preflow as a feasible flow.

## 12. Complete Java 17+: FIFO Push–Relabel and Min Cut

The program below uses **Java 17 or newer**, a main class `PushRelabelDemo` with nested classes/records. API:

**`solve(n, source, sink, InputEdge...)`** returns:

- `maxFlow`: maximum flow value as a `long`.
- `sourceSide`: vertices reachable from s via positive-residual arcs, listed in ascending ID order.
- `cutCapacity`: sum of capacities of original edges going from `sourceSide` to the complement.

The program verifies `maxFlow==cutCapacity` before returning, creating an independent final-state certificate.

**Input contract:**

- `n≥2`, `0≤source,sink<n`, and `source≠sink`.
- `InputEdge(from,to,capacity)` has valid endpoints and nonnegative `long` capacity.
- Parallel edges, antiparallel edges, and zero-capacity edges are allowed. **Self-loops are skipped when building the residual network** since they cannot improve max flow.
- To prevent `long[] excess` from overflowing, the program **rejects** inputs where the sum of positive capacities of original edges **leaving the source and not self-loops** exceeds `Long.MAX_VALUE`. Under this contract, initial preflow fits in `long`, total excess across non-source vertices never exceeds that amount, and reverse arcs plus residual pairs never exceed original edge capacities. Sensitive additions also use `Math.addExact` to catch limit violations.
- To handle networks where total source capacity exceeds 64 bits, widen arithmetic for excess/flow or apply a differently bounded formulation; never silently strip overflow checks.

**Design:**

- `Edge.to`, `Edge.reverseIndex`, and `Edge.residual` for the residual network.
- `height[]`, `excess[]`, `currentEdge[]`, `inQueue[]`, and `ArrayDeque<Integer> activeQueue`.
- `enqueue(v)` accepts only `v≠source,sink` with positive excess and not already queued.
- `initializePreflow()` saturates outgoing source edges.
- `discharge(u)` repeats admissible pushes or relabels.
- `sourceSide()` runs BFS on the final residual graph.
- Output prints max flow value and a min cut, without needing to print the full per-edge flow matrix.

Save as **`PushRelabelDemo.java`**:

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public final class PushRelabelDemo {
    private record InputEdge(int from, int to, long capacity) {}

    private record Result(
            long maxFlow, List<Integer> sourceSide, long cutCapacity) {}

    private static final class Edge {
        final int to;
        final int reverseIndex;
        long residual;

        Edge(int to, int reverseIndex, long residual) {
            this.to = to;
            this.reverseIndex = reverseIndex;
            this.residual = residual;
        }
    }

    private static final class Solver {
        private final int n;
        private final int source;
        private final int sink;
        private final List<Edge>[] graph;
        private final int[] height;
        private final int[] currentEdge;
        private final long[] excess;
        private final boolean[] inQueue;
        private final ArrayDeque<Integer> activeQueue =
                new ArrayDeque<>();

        @SuppressWarnings("unchecked")
        Solver(int n, int source, int sink) {
            this.n = n;
            this.source = source;
            this.sink = sink;
            graph = (List<Edge>[]) new List[n];
            for (int v = 0; v < n; v++) {
                graph[v] = new ArrayList<>();
            }
            height = new int[n];
            currentEdge = new int[n];
            excess = new long[n];
            inQueue = new boolean[n];
        }

        void addEdge(int u, int v, long capacity) {
            // A self-loop cannot cross an s-t cut;
            // zero-capacity edges do not affect max flow.
            if (u == v || capacity == 0L) {
                return;
            }

            // Record indices BEFORE adding either residual arc.
            Edge forward =
                    new Edge(v, graph[v].size(), capacity);
            Edge reverse = new Edge(u, graph[u].size(), 0L);
            graph[u].add(forward);
            graph[v].add(reverse);
        }

        private void enqueue(int v) {
            if (v != source && v != sink
                    && excess[v] > 0 && !inQueue[v]) {
                inQueue[v] = true;
                activeQueue.addLast(v);
            }
        }

        void initializePreflow() {
            height[source] = n;

            // Reverse arcs of ORIGINAL incoming edges to source
            // initially have zero residual and are skipped.
            for (Edge edge : graph[source]) {
                if (edge.residual == 0L) {
                    continue;
                }
                long delta = edge.residual;
                edge.residual = 0L;
                Edge reverse = graph[edge.to]
                        .get(edge.reverseIndex);
                reverse.residual =
                        Math.addExact(reverse.residual, delta);

                excess[source] =
                        Math.subtractExact(excess[source], delta);
                excess[edge.to] =
                        Math.addExact(excess[edge.to], delta);
                enqueue(edge.to);
            }
        }

        private void push(int u, Edge edge) {
            long delta = Math.min(excess[u], edge.residual);
            if (delta <= 0) {
                throw new IllegalStateException("Nonpositive push");
            }

            edge.residual -= delta;
            Edge reverse = graph[edge.to]
                    .get(edge.reverseIndex);
            reverse.residual =
                    Math.addExact(reverse.residual, delta);

            excess[u] -= delta;
            excess[edge.to] =
                    Math.addExact(excess[edge.to], delta);
            enqueue(edge.to);
        }

        private void relabel(int u) {
            int minHeight = Integer.MAX_VALUE;
            for (Edge edge : graph[u]) {
                if (edge.residual > 0) {
                    minHeight = Math.min(
                            minHeight, height[edge.to]);
                }
            }
            if (minHeight == Integer.MAX_VALUE) {
                throw new IllegalStateException(
                        "Active vertex has no residual exit");
            }
            height[u] = minHeight + 1;
        }

        private void discharge(int u) {
            while (excess[u] > 0) {
                if (currentEdge[u] == graph[u].size()) {
                    relabel(u);
                    currentEdge[u] = 0;
                } else {
                    Edge edge = graph[u].get(currentEdge[u]);
                    if (edge.residual > 0
                            && height[u] == height[edge.to] + 1) {
                        push(u, edge);
                    } else {
                        currentEdge[u]++;
                    }
                }
            }
        }

        void run() {
            initializePreflow();
            while (!activeQueue.isEmpty()) {
                int u = activeQueue.removeFirst();
                inQueue[u] = false;
                discharge(u);
            }
        }

        List<Integer> sourceSide() {
            boolean[] seen = new boolean[n];
            ArrayDeque<Integer> queue = new ArrayDeque<>();
            seen[source] = true;
            queue.addLast(source);

            while (!queue.isEmpty()) {
                int u = queue.removeFirst();
                for (Edge edge : graph[u]) {
                    if (edge.residual > 0 && !seen[edge.to]) {
                        seen[edge.to] = true;
                        queue.addLast(edge.to);
                    }
                }
            }

            List<Integer> vertices = new ArrayList<>();
            for (int v = 0; v < n; v++) {
                if (seen[v]) {
                    vertices.add(v);
                }
            }
            return List.copyOf(vertices);
        }

        long flowValue() {
            return excess[sink];
        }
    }

    static Result solve(
            int n, int source, int sink, InputEdge... input) {
        if (n < 2 || source < 0 || source >= n
                || sink < 0 || sink >= n || source == sink
                || input == null) {
            throw new IllegalArgumentException(
                    "Invalid vertices/source/sink");
        }

        Solver solver = new Solver(n, source, sink);
        long sourceCapacityBound = 0L;
        for (InputEdge edge : input) {
            if (edge == null
                    || edge.from() < 0 || edge.from() >= n
                    || edge.to() < 0 || edge.to() >= n
                    || edge.capacity() < 0) {
                throw new IllegalArgumentException(
                        "Invalid directed capacity edge");
            }

            if (edge.from() == source
                    && edge.to() != source
                    && edge.capacity() > 0) {
                try {
                    sourceCapacityBound = Math.addExact(
                            sourceCapacityBound, edge.capacity());
                } catch (ArithmeticException exception) {
                    throw new IllegalArgumentException(
                            "Total source capacity exceeds long",
                            exception);
                }
            }
            solver.addEdge(
                    edge.from(), edge.to(), edge.capacity());
        }

        solver.run();
        List<Integer> sourceSide = solver.sourceSide();
        boolean[] inSourceSide = new boolean[n];
        for (int v : sourceSide) {
            inSourceSide[v] = true;
        }

        long cutCapacity = 0L;
        for (InputEdge edge : input) {
            if (inSourceSide[edge.from()]
                    && !inSourceSide[edge.to()]) {
                cutCapacity = Math.addExact(
                        cutCapacity, edge.capacity());
            }
        }

        long maxFlow = solver.flowValue();
        if (maxFlow != cutCapacity) {
            throw new IllegalStateException(
                    "Max-flow / min-cut certificate mismatch");
        }
        return new Result(maxFlow, sourceSide, cutCapacity);
    }

    private static void show(
            String name, int n, int source,
            int sink, InputEdge... edges) {
        Result result = solve(n, source, sink, edges);
        System.out.println(
                name + ": flow=" + result.maxFlow()
                + ", sourceSide=" + result.sourceSide()
                + ", cutCapacity=" + result.cutCapacity());
    }

    public static void main(String[] args) {
        show("CLRS", 6, 0, 5,
                new InputEdge(0, 1, 16),
                new InputEdge(0, 2, 13),
                new InputEdge(1, 2, 10),
                new InputEdge(2, 1, 4),
                new InputEdge(1, 3, 12),
                new InputEdge(2, 4, 14),
                new InputEdge(3, 2, 9),
                new InputEdge(4, 3, 7),
                new InputEdge(3, 5, 20),
                new InputEdge(4, 5, 4));

        show("Parallel", 3, 0, 2,
                new InputEdge(0, 1, 5),
                new InputEdge(0, 1, 4),
                new InputEdge(1, 2, 8));

        show("Antiparallel", 3, 0, 2,
                new InputEdge(0, 1, 5),
                new InputEdge(1, 0, 4),
                new InputEdge(1, 2, 3));

        show("Disconnected", 4, 0, 3,
                new InputEdge(0, 1, 7),
                new InputEdge(2, 3, 5));

        show("Zero capacity", 3, 0, 2,
                new InputEdge(0, 1, 0),
                new InputEdge(1, 2, 6));

        show("Self loops", 3, 0, 2,
                new InputEdge(0, 0, 100),
                new InputEdge(0, 1, 5),
                new InputEdge(1, 1, 7),
                new InputEdge(1, 2, 3));

        show("Two paths", 4, 0, 3,
                new InputEdge(0, 1, 10),
                new InputEdge(0, 2, 5),
                new InputEdge(1, 2, 15),
                new InputEdge(1, 3, 10),
                new InputEdge(2, 3, 10));
    }
}
~~~

Compile/run commands:

~~~bash
javac PushRelabelDemo.java
java PushRelabelDemo
~~~

**Standard output of the program:**

~~~text
CLRS: flow=23, sourceSide=[0, 1, 2, 4], cutCapacity=23
Parallel: flow=8, sourceSide=[0, 1], cutCapacity=8
Antiparallel: flow=3, sourceSide=[0, 1], cutCapacity=3
Disconnected: flow=0, sourceSide=[0, 1], cutCapacity=0
Zero capacity: flow=0, sourceSide=[0], cutCapacity=0
Self loops: flow=3, sourceSide=[0, 1], cutCapacity=3
Two paths: flow=15, sourceSide=[0], cutCapacity=15
~~~

### Output Explanation

**CLRS:** max flow 23 and min cut `S={0,1,2,4}` with capacity 23. Matches the standard value for this network.

**Parallel:** two 0→1 edges have combined capacity 9, yet 1→2 is only 8. Max flow 8; in the residual network capacity remains on 0→1, while no path exists through 1→2. Cut S={0,1}, capacity 8.

**Antiparallel:** original edge 1→0 of capacity 4 does **not** increase flow able to reach 2; bottleneck 1→2 is only 3. Max flow 3. Real edge 1→0 is kept as a separate residual pair, not confused with the reverse of 0→1.

**Disconnected:** there is a path 0→1, but no path from `{0,1}` to sink 3. Preflow pushed into 1 is eventually returned to the source; max flow 0, source side `{0,1}`.

**Zero capacity:** edge 0→1 of capacity 0 transmits no flow; sink is unreachable from source in the positive-capacity network, max flow 0. Source side contains only `{0}`.

**Self loops:** edges 0→0,1→1 cannot contribute to s→t flow; skipping them still gives max flow 3 via 0→1→2.

**Two paths:** source has two edges of capacities 10 and 5, so `|f|≤15`; a total of 15 can be sent to sink across both branches. Max flow 15 and cut `S={0}` has capacity 10+5=15.

### Why Does the Program Count the Cut Using Original Edges?

The residual graph contains both capacity-modified original edges and synthetic reverse arcs. Summing residual capacities by mistake or including T→S edges would violate the definition of cut capacity. The program computes the cut from the **initial `InputEdge` list**:

**`cutCapacity=Σ capacity(e)`** with **`e.from∈S` and `e.to∉S`**.

With multiedges, every original edge crossing the cut is added individually. Self-loops cannot cross a cut; zero-capacity edges add 0.

### Why Check `sourceCapacityBound` Before Full Construction?

In a `long` implementation, initialization can set `excess[source]` to **the negative sum of capacities leaving the source**; if the sum exceeds 2⁶³−1, it overflows. The program checks and rejects **before running the solver**. This is a clear and safe limitation of the instructional version; the mathematical max-flow problem itself has no such restriction.

### Why Not Use Recursive DFS?

Push/relabel operations and `sourceSide` BFS use iterative loops/queues. There is no recursive DFS on potentially very deep paths, avoiding `StackOverflowError` from linear recursion depth. In return, the algorithm can execute many discharge rounds, so complexity and network size bounds still apply.

## 13. Correctness on Edge Cases

| Situation | Exact Behavior |
|---|---|
| No edges | Max flow 0, source side contains at least s |
| t unreachable from s | Max flow 0, excess can return to s |
| Single positive-capacity path | Max flow equals smallest capacity on the path |
| Multiple parallel edges | Keep separate residual pairs, capacities sum appropriately |
| Two opposing edges sharing endpoints | Each original edge spawns a distinct residual pair |
| Self-loop | Skipped when building residual, max flow/cut unchanged |
| Zero capacity | Skipped in residual; still valid in original input |
| s has incoming edges | Never saturate synthetic reverse arcs initially at 0 residual |
| Negative edge | Invalid: capacities must be nonnegative |
| s=t | Outside code contract; rejected |
| n<2 | Outside code contract; rejected |
| `InputEdge` endpoint outside [0,n−1] | Rejected |
| Source with very large outgoing edges | Total must fit in `long` or use wider type |
| Network with multiple min cuts | Returns one valid source side in final residual |
| Multiple distinct max flows | Same value; edge distribution may differ |
| Only flow value requested | Cut extraction can be skipped, though worth keeping in tests |

### Undirected Graphs and Bidirectional Flows

If a problem gives an **undirected** edge of capacity c allowing flow in both directions under some specified model, convert the model to directed arcs **matching whether capacity is shared or separate**. Never assume adding two opposing `InputEdge`s is identical to every definition of “undirected edge of capacity c.” For shared capacity, model/explain the original constraint carefully. The Java version accepts **directed networks**.

### Source and Sink in Graphs with Opposing Edges

In the residual graph, a reverse arc can point opposite to an original edge; that **does not** mean the input graph was altered. It is simply the operation of undoing part of a flow. Updating the exact `reverseIndex` pair preserves the semantics of every edge even when the source has incoming edges and the sink has outgoing edges.

## 14. Independent Verification: Edmonds–Karp and Min-Cut Enumeration

A max-flow problem can have many valid flow distributions, so comparing **which edge carries how much flow** between two algorithms is not a good test. Instead, compare:

- **Max flow value**.
- **Min cut capacity**.
- **Conservation** at intermediate vertices upon termination.
- **No residual s→t path remains**.
- **No negative residuals** or broken reverse pairs.

### 14.1. Edmonds–Karp Oracle

Edmonds–Karp is the Ford–Fulkerson variant that uses **BFS to find an augmenting path** s→t in the residual graph. Each iteration:

1. BFS finds a path where all residual arcs are positive.
2. Take `bottleneck=min residual` on the path.
3. Decrease residuals of forward arcs along the path, increase reverse residuals.
4. Add bottleneck to total flow.

When BFS finds no s→t path, the result is max flow. Edmonds–Karp has an **O(VE²)** bound on directed networks under standard arithmetic. It differs completely from push–relabel's preflow/excess/height mechanics, making it an ideal **independent oracle** for small inputs.

### 14.2. Oracle via Enumerating All s–t Cuts

For n≤8, examine all subsets `S⊆V` satisfying **`s∈S`, `t∉S`**. There are exactly `2^(n−2)` ways to choose the remaining vertices.

For each S, compute:

**`c(S,V\S)=Σ_{(u,v)∈E, u∈S, v∉S}c(u,v)`.**

Take the minimum over all cuts; by the max-flow min-cut theorem, this value must equal max flow. This oracle **never simulates any push/relabel operations**, making it especially effective at catching bugs on opposing edges or omitted parallel edges.

### 14.3. Random Testing

Generate n from 2..8, pick distinct s,t, generate m from 0..24 directed edges with integer capacities 0..14. Allow:

- Duplicate edges with the same endpoints.
- Opposing edges.
- Self-loops.
- Zero capacities.
- Source or sink with multiple incoming/outgoing edges.
- Unreachable sink.
- Multiple cuts with equal optimal capacity.

For each network, check:

1. Push–relabel returns the same value as Edmonds–Karp.
2. That value equals the **min over all enumerated cuts**.
3. Source side extracted from final residual contains s and excludes t.
4. Cut capacity of source side equals max flow.
5. Every vertex v≠s,t has excess=0 when the queue empties.
6. Every residual ≥0 and both arcs in each pair update consistently.
7. Permuting input edge order does not change the **optimal value**, even though push counts and specific `sourceSide` can vary on networks with multiple min cuts.

Also test networks where the source reaches only a vertex with no path to t: push–relabel must **push excess back to the source**, rather than getting stuck forever at an active vertex.

### 14.4. Runtime Label Checking

To hunt subtle bugs, a debug build can verify after every push/relabel:

- `h(s)=n`, `h(t)=0`.
- Every `residual>0` arc satisfies `h(u)≤h(v)+1`.
- Excess at intermediate vertices is nonnegative.
- If `currentEdge[u]` reaches the end while u still has excess, relabel finds a neighbor with `residual>0`.
- Upon termination, all intermediate excesses are 0.

Scanning the entire network after **every** operation slows down tests, so enable it for small graphs or debugging, not unconditionally in production solvers.

## 15. Very Common Mistakes

1. **Confusing preflow with a feasible flow at all times:** intermediate excess can be positive during execution.
2. **Taking the saturated source capacity as max flow:** part of the excess may have to return to the source.
3. **Omitting reverse arcs:** unable to undo flow, easily trapped in a suboptimal state.
4. **Using wrong reverse indices:** updates the wrong edge, especially with parallel/antiparallel edges.
5. **Merging all edges between two vertices without checking the model:** breaks per-edge flow tracking, edge IDs, and certificates.
6. **Confusing a reverse residual arc with an opposing original edge:** two separate objects with different meanings.
7. **Allowing pushes across residual=0:** produces Δ=0 and useless loops.
8. **Pushing without checking `h(u)=h(v)+1`:** breaks valid labeling and the termination/optimality proofs.
9. **Relabeling over saturated residual edges too:** picks a minimum height without a usable push arc, stalling.
10. **Always relabeling to `h(u)+1`:** does not guarantee creating an admissible arc; the standard formula is `1 + min height of residual neighbors`.
11. **Allowing source or sink to be relabeled:** breaks the fixed labels used in the proof.
12. **Setting `h(s)=0` at initialization:** standard preflow–push invariants fail immediately.
13. **Forgetting to push excess back to s:** can terminate improperly or stall at a vertex unable to reach t.
14. **Treating the queue as empty without enqueueing newly active vertices:** preflow is not yet feasible yet the algorithm stops.
15. **Enqueueing the same active vertex multiple times without guarding:** causes redundant discharges and hard-to-reason-about states.
16. **Forgetting to reset `currentEdge` after relabel:** misses arcs that just became admissible.
17. **Forgetting to decrement `excess[u]` or increment `excess[v]` on push:** breaks total conservation and can return flow > cut.
18. **Declaring max flow solely from heights without draining intermediate excess:** not yet a feasible flow.
19. **Extracting min cut from original edges with positive capacity instead of the residual graph:** reachable set can be wrong.
20. **Computing cut capacity from residual arcs or counting T→S:** violates the min-cut definition.
21. **Omitting parallel edges in cut capacity:** breaks the `flow=cut` certificate.
22. **Accepting negative capacities:** breaks the entire model and invariants.
23. **Using `long` without checking total source capacity and additions:** overflow creates bogus negative residuals/excesses.
24. **Assuming source/sink never have opposing incoming/outgoing edges:** real networks can contain such edges.
25. **Claiming FIFO takes the exact same steps as highest-label:** active scheduling differs, producing different intermediate states.
26. **Forgetting to handle `s=t` or `n=1` in the API:** the demo explicitly rejects them to avoid ill-defined s→s flow.
27. **Omitting capacity-0 edges from cuts as if they were errors:** they are valid, just contribute 0.
28. **Assuming residual reachability `sourceSide` is always unique:** min cuts need not be unique, even though optimal value is.
29. **Not testing a disconnected sink:** excess must be returned, not magically vanish.
30. **Thinking push–relabel is a shortest-path algorithm:** height is a push-guiding label, not shortest-path output.

## 16. Design and Submission Checklist

- Is the network **directed**, with nonnegative capacities and distinct source and sink?
- Are original edges and residual arcs represented with **exact `reverseIndex` pairs**?
- Are opposing original edges kept distinct from reverse residual arcs of other edges?
- Does each push use `Δ=min(excess[u],residual)` and traverse only admissible arcs?
- Do all residual updates simultaneously decrement the pushed arc, increment its reverse, subtract `excess[u]`, and add `excess[v]`?
- Before discharging, is u an active intermediate vertex with remaining excess?
- Does relabeling happen only after scanning all edges with excess remaining, using `1+min height` of neighbors with `residual>0`?
- Is source height n, sink height 0, and is valid labeling preserved?
- When a vertex becomes active, is it enqueued at most once?
- After discharge, is `excess[u]` 0, and when the queue empties are all intermediate excesses 0?
- Is excess returned to the source via reverse residuals when t is unreachable?
- If using `long`, are total outgoing source capacity and all intermediate sums overflow-checked?
- Is min cut extracted via BFS/DFS **on the final residual graph from s**, traversing only `residual>0`?
- Does cut capacity sum **original edges from S to T**, excluding reverse residuals and T→S edges?
- Does `maxFlow` equal `cutCapacity`?
- Have you tested CLRS=23, parallel edges, antiparallel edges, self-loops, zero capacity, and disconnected sink?
- Did you compare max flow against **Edmonds–Karp** or **s–t cut enumeration** on small graphs?
- Did you specify this is **FIFO push–relabel**, distinct from highest-label/global-relabel/gap variants?
- Did you distinguish the **unique flow value** from **edge distribution / min-cut non-uniqueness**?

**Conclusion:** push–relabel achieves max flow through **local** operations on the residual network: saturating source edges to form a **preflow**, pushing excess along arcs satisfying `h(u)=h(v)+1`, and relabeling when no admissible arc exists. When all intermediate vertices have zero excess, we have a feasible flow; source label n, sink label 0, and valid labeling prove no augmenting path remains. One BFS on the final residual graph yields a **min cut** whose capacity equals the max flow value. Accurate reverse-arc structures, active-queue management, and arithmetic checks are critical implementation details.
