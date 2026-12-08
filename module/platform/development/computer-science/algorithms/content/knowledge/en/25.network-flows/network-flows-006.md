# Dinic's Algorithm with Level Graphs and Blocking Flows

## Learning Objectives

In the **Network Flows** topic, **Dinic** (also spelled Dinitz) is an algorithm for finding **maximum flow** from source `s` to sink `t` on a **directed graph with nonnegative edge capacities**. Dinic's hallmark is that instead of augmenting along just **one** arbitrary path per step, it iterates in **phases**:

1. Use **BFS on the residual graph** to build a **level graph** consisting of edges that advance by exactly one level.
2. Within that level graph, use **DFS with current-arc optimization** to push a **blocking flow**.
3. When no more flow can be pushed in the current phase's level graph, run a fresh BFS; if no residual path from s to t remains, **the current flow is maximum**.

This lesson thoroughly explains the flow model, correctness of residual and reverse-edge updates, Dinic's invariants, why BFS must be rebuilt per phase, why **a blocking flow is not necessarily a global maximum flow**, the max-flow/min-cut proof, general complexity, and a **standalone Java 17+ program**.

After this lesson, you will be able to:

- State the **capacity**, **flow conservation**, **flow value** constraints, and the maximization problem.
- Build a **residual graph** with forward and reverse edges, understanding **canceling/rerouting flow**.
- Compute the `level[]` array via BFS over positive-residual edges only.
- Distinguish **augmenting path**, **level graph**, and **blocking flow**.
- Implement DFS `sendFlow` with `ptr[]` and understand why pointers reset **only once per phase**.
- Explain why Dinic terminates and has **`O(V^2E)`** total time in the general case.
- Extract a **min-cut** from the post-run residual graph; verify `maxFlow=minCutCapacity`.
- Properly handle **parallel edges**, **independent opposing edges**, **self-loops**, **zero-capacity edges**, **networks disconnected from t**, and large `long` values.
- Avoid common bugs involving reverse edges, BFS on the original graph, DFS ignoring levels, negative flows, integer overflow, and recursive stack overflow.

---

## 1. What Is the Maximum Flow Problem?

Given a directed network:

\[
G=(V,E),\quad s,t\in V,\quad s\ne t,
\]

where each edge e=(u,v) has **capacity** `c(u,v)\ge0`. Capacity is the upper limit on the amount of goods, data, water, work units, or resource passing through the edge per unit time.

We want to send as much flow as possible from **source s** to **sink t**, without violating capacities and without intermediate vertices creating or consuming flow.

### 1.1. Capacity Constraint

Let `f(u,v)` be the flow on original edge `u→v`:

\[
0\le f(u,v)\le c(u,v).
\]

For an edge of capacity 10, flow sent along it can be 0, 3, or 10, never 11. An edge of capacity 0 can still exist in the data, though it initially permits no flow in the forward direction.

### 1.2. Flow Conservation at Intermediate Vertices

For every vertex `v\ne s,t`:

\[
\sum_{(u,v)\in E} f(u,v)
=
\sum_{(v,w)\in E} f(v,w).
\]

Flow **entering** an intermediate vertex equals flow **leaving** it. An intermediate vertex may sit on multiple paths and split/merge streams, yet cannot generate extra flow.

### 1.3. Value of a Flow

The flow value is the net amount leaving the source:

\[
|f|=\sum_{(s,v)\in E}f(s,v)
-\sum_{(u,s)\in E}f(u,s).
\]

By conservation at intermediate vertices, it also equals the net amount entering the sink. The problem is:

\[
\max |f|
\]

over all assignments f satisfying the constraints above.

### 1.4. Do Not Confuse with Shortest-Path Problems

A shortest path seeks the **minimum** total weight from s to t. Max flow seeks the **maximum total throughput** across **multiple paths simultaneously**, potentially using many routes while respecting shared edge capacities.

If a path s→a→t contains a bottleneck edge of capacity 3, you cannot send 10 along that path merely because the first edge has capacity 10. Flow pushed along a path is limited by the **minimum residual capacity** along the path (*bottleneck*).

### 1.5. Capacity Model and Directed Graphs

In a flow network, edges `u→v` and `v→u` are **two independent original edges** if both appear in the input. They can have different capacities. Beyond original edges, the algorithm creates **reverse residual edges** to support undoing flow; a reverse residual edge **must not be confused** with an opposing original edge.

---

## 2. Residual Network: The Mechanism to Revise Decisions

If original edge u→v has capacity c and currently carries flow f, we have:

- **Forward residual capacity**: `c-f` — how much more can be sent.
- **Reverse residual capacity**: `f` — how much earlier flow on the original edge can be **canceled**.

That is the meaning of a **residual edge**.

### 2.1. Example of a Capacity-8 Edge

Initially:

```text
u --(8)--> v

residual u -> v = 8
residual v -> u = 0
```

If 5 units are sent along u→v:

```text
flow on original edge u -> v = 5

residual u -> v = 3
residual v -> u = 5
```

If later an augmenting path uses residual edge `v→u` to cancel 2 units, then:

```text
residual u -> v = 5
residual v -> u = 3

net flow on original edge u -> v = 3
```

**A reverse edge is the ability to revise earlier allocations**, not merely an edge that “sprouts on its own” to increase physical capacity.

### 2.2. Bidirectional Update Rule

If `pushed` units are pushed through residual edge e:

\[
residual(e)\leftarrow residual(e)-pushed,
\]

\[
residual(reverse(e))\leftarrow
residual(reverse(e))+pushed.
\]

Both updates must happen **together**. Subtracting from the forward residual without adding to the reverse edge prevents the algorithm from revising prior augmentation decisions and can make it return a suboptimal result.

### 2.3. Augmenting Paths

An **augmenting path** is a path from s to t in the residual graph where **every edge has positive residual capacity**.

Maximum additional flow through path P:

\[
b(P)=\min_{e\in P} residual(e).
\]

We can increase the flow value by `b(P)>0` by updating all forward/reverse residual edges along that path.

Example path:

```text
s --(7)--> a --(4)--> b --(9)--> t
```

has bottleneck 4. Pushing 4 **saturates** edge a→b, reducing its residual capacity to 0.

### 2.4. Why Can Residual Paths Use Reverse Edges?

Suppose goods were sent along s→a→b→t. Later a better routing is found where a sends via c while b receives from another branch. Residual edge b→a allows **retracting** the a→b allocation and redistributing without violating flow conservation.

Without reverse edges, a greedy “first-path” approach can get locked into a bad assignment even though the network has higher transport capacity.

### 2.5. Parallel and Opposing Edges

If the input has two independent edges:

```text
u -> v (capacity 3)
u -> v (capacity 5)
```

they can jointly contribute 8 units if downstream capacity allows. They can be merged into one edge of capacity 8 if only total flow is needed and per-original-edge flow tracking is not required.

If the input also has an original edge v→u of capacity 4, **do not** use the reverse edge of an u→v edge in place of that original edge. The safe way is **each original edge gets its own forward/reverse residual pair**.

---

## 3. From Ford–Fulkerson to Dinic

### 3.1. Basic Ford–Fulkerson

Loop skeleton:

```text
flow = 0

while an augmenting path P is found in the residual graph:
    delta = min residual on P
    update all residual and reverse edges of P
    flow += delta

return flow
```

The idea is structurally sound, but iteration count and path choice strongly affect performance. If capacities are integers and each step augments by at least 1, we get a bound depending on the maximum flow value; with real capacities and arbitrary path selection, convergence issues require careful analysis.

### 3.2. Edmonds–Karp

Edmonds–Karp picks a **shortest augmenting path by edge count** via BFS on the residual graph. General bound:

\[
O(VE^2).
\]

This is a polynomial-time method independent of capacity magnitudes under an appropriate arithmetic model.

### 3.3. Motivation Behind Dinic

Edmonds–Karp runs BFS to extract **one path** each time. Dinic exploits BFS results much further: it builds **the entire level layering**, then pushes flow along **multiple shortest paths still valid** until forming a **blocking flow** on that layering.

Instead of recomputing BFS after every single augmenting path, Dinic recomputes BFS only when **no s→t path remains in the current level graph**.

### 3.4. Dinic's Two-Level Strategy

- BFS determines the **fewest-edge distance** from s to every vertex in the residual graph.
- DFS traverses only residual edges advancing **by exactly one level**, so every s→t path used in the phase has the phase's minimum edge length.

Its strength comes not from “picking a single largest-bottleneck path,” but from **blocking all s→t paths of the current level graph** before rebuilding BFS.

---

## 4. Level Graph via BFS

At the start of each phase, run BFS from source s, traversing only **residual edges with residual > 0**.

Set:

\[
level[s]=0.
\]

For other vertices, initially `level[v]=-1` (unreachable). When BFS is at u and sees a positive-residual edge u→v with v unvisited:

\[
level[v]=level[u]+1.
\]

Because BFS explores layer by layer, `level[v]` equals the **minimum** edge count of a residual path from s to v.

### 4.1. Which Edges Belong to the Level Graph?

A residual edge `u→v` is allowed in the phase when **both conditions** hold:

\[
\boxed{residual(u,v)>0}
\]

and:

\[
\boxed{level[v]=level[u]+1.}
\]

That is an **admissible edge** — a valid edge for pushing flow in the level graph.

### 4.2. Do Not Use Arbitrary Edges Between Reachable Vertices

An edge from level 3 back to level 2 may have positive residual capacity, yet must not be traversed in the current phase's DFS. Likewise, an edge connecting **two vertices at the same level** is not admissible.

Because every step increases `level` by 1, the level graph **has no directed cycles along admissible edges**. This makes finding shortest paths and blocking flows much cleaner.

### 4.3. What If level[t] = -1?

When BFS cannot reach sink t via any positive residual edge, **no augmenting path exists**. By the max-flow min-cut theorem, the current flow is **maximum** and the algorithm stops.

Never run BFS on the **original graph** after flow is present: a saturated original edge may have zero residual, while a reverse residual edge may become crucial.

### 4.4. Should BFS Stop as Soon as t Is Seen?

For clarity and to guarantee building all useful level assignments for the phase, the sample program **runs BFS until the queue empties** before checking `level[t]`.

An early-stop BFS optimization can be correct if designed carefully, yet stopping the instant t is discovered without finishing the relevant layer could prevent DFS from exploiting all paths in the same phase, breaking the **blocking flow** argument or degrading performance. The full BFS is simpler and easier to prove.

---

## 5. What Is a Blocking Flow?

Given a **fixed level graph** of the current phase, a flow on admissible edges is called a **blocking flow** when **every s→t path in the initial level graph has at least one edge that becomes saturated during the phase**, or equivalently:

> After pushing finishes, **no augmenting path s→t remains using only edges that advance by one level** in the current layering.

### 5.1. Distinguishing Three Concepts

- **An augmenting path:** a single s→t path with positive bottleneck that increases flow.
- **A blocking flow:** the result of multiple augmentations along admissible edges in **the same level graph**, until the level graph has no s→t path left.
- **Maximum flow:** no s→t augmenting path remains in the **entire residual graph**, including longer paths or edges inadmissible in the old layering.

**A blocking flow in one phase is not necessarily max flow**. It only blocks augmenting paths of the current BFS length. Subsequent phases may find longer paths.

### 5.2. Not Every Edge Must Be Saturated

The name “blocking flow” does **not** mean saturating every edge leaving s or every edge in the graph. It only requires every valid s→t path in the current level graph to be **blocked** by at least one saturated edge.

Many edges with positive residual may remain if they do not form a level-advancing s→t path in the phase.

### 5.3. Why Can Multiple Paths Be Pushed Without Rerunning BFS?

BFS defines a layered structure. After each augmentation, only residual capacities change, while the phase's **`level[]` array stays intact**.

DFS tries further level-advancing paths from s to t. Only when no more can be pushed do we run another BFS to discover new shortest paths, which are strictly longer.

Do not arbitrarily modify `level[]` while finding a blocking flow.

---

## 6. Current-Arc Optimization

If a vertex u has a very long adjacency list, each DFS call should not restart from the first edge when earlier edges are already known **unable to reach t in the current phase**.

Dinic typically maintains:

```text
ptr[u] = index of the first non-discarded edge
         in u's adjacency list for the current phase
```

When DFS inspects an edge e of u:

- If `residual(e)=0` or `level[to]!=level[u]+1`, skip the edge and advance `ptr[u]`.
- If the edge is admissible, yet recursing from the next vertex **pushes nothing**, discard this edge for the phase and advance `ptr[u]`.
- If DFS **pushes** a positive amount, update residuals and **return immediately** without advancing `ptr[u]`: that edge may still have residual capacity and push more in the next DFS call.
- If an edge just became saturated, the next attempt will skip it due to `residual=0`.

### 6.1. Why Reset ptr[] Only After a New BFS?

Within one phase, `level[]` is fixed and edges traversed by DFS only **advance levels**. Once an edge is discarded because it can no longer contribute to a path to t in the current level graph, subsequent pushes cannot make that edge useful again within the current layering.

In a new phase, residuals and levels can change, so **`ptr[u]=0` must be reset** for all u; a previously inadmissible edge may become admissible in the new level graph.

### 6.2. How Much Does DFS Push?

A recursive function from u to t takes an upper bound `limit`:

```text
sendFlow(u,limit):
    if u == t:
        return limit

    for edge e starting from ptr[u]:
        if e not admissible: skip
        pushed = sendFlow(e.to, min(limit, e.residual))
        if pushed > 0:
            e.residual -= pushed
            reverse(e).residual += pushed
            return pushed

    return 0
```

The initial call at the source can pass `Long.MAX_VALUE` as the limit, and `min` along the path automatically captures the true bottleneck.

### 6.3. Why Loop Over DFS Multiple Times?

A single call `sendFlow(s,∞)` in this pattern pushes along **one path** and returns. To build a blocking flow, we need:

```text
while true:
    pushed = sendFlow(s, infinity)
    if pushed == 0:
        break
    flow += pushed
```

Crucially, **do not reset `ptr[]` between these iterations**, because they belong to the **same phase**.

### 6.4. Recursion Pitfall

DFS depth in Dinic can reach `O(V)`. Networks with augmenting paths hundreds of thousands of vertices long can cause Java to throw `StackOverflowError` with recursive DFS.

The program below prioritizes readability and proof clarity. For very large V and long-path networks, use an **explicit-stack iterative DFS** or an **iterative** blocking-flow implementation rather than bumping stack size without assessing stability.

---

## 7. Complete Dinic Procedure

Pseudocode:

```text
DINIC(G, source, sink):
    build residual graph with forward/reverse edges
    flow = 0

    while BFS_LEVEL_GRAPH(source, sink) reaches sink:
        for u in V: ptr[u] = 0

        while true:
            pushed = DFS_BLOCKING_FLOW(
                source, sink, +INF, level, ptr)
            if pushed == 0:
                break
            flow += pushed

    return flow
```

**BFS_LEVEL_GRAPH**:

```text
level[all] = -1
level[source] = 0
queue.push(source)

while queue not empty:
    u = queue.pop()
    for residual edge e from u:
        if e.residual > 0
           and level[e.to] == -1:
            level[e.to] = level[u] + 1
            queue.push(e.to)

return level[sink] != -1
```

**DFS_BLOCKING_FLOW** traverses only edges satisfying:

```text
e.residual > 0
level[e.to] == level[u] + 1
```

### 7.1. Key Invariants

1. Residual capacity of every edge is nonnegative.
2. For a forward/reverse residual pair of an original edge of capacity c:

\[
residualForward+residualReverse=c.
\]

3. Every augmentation preserves flow conservation at intermediate vertices and increases net flow from s to t by `pushed`.
4. DFS uses only level-advancing edges, so every augmenting path in a phase is a **shortest path by edge count** in the residual graph at the time of that phase's BFS.
5. When a phase finishes, no s→t path remains in the **old level graph**.
6. When BFS can no longer reach t in the **entire residual graph**, the flow is maximum.

### 7.2. Can Flow Go Backward on an Original Edge?

The residual variable of a reverse edge can grow, representing the ability to **cancel** flow on the original edge. This does not mean violating `0≤f≤c`: the sum of forward and reverse residuals for an original edge stays c, and the actual flow on the original edge is `f=residualReverse` when the pair starts from f=0.

If the input also has a real opposing edge, it gets a **different residual pair**; never mix information across those two pairs.

---

## 8. Classic Example: Max Flow Equals 23

Using the 6-vertex network (s=0, t=5):

| Directed edge | Capacity |
| --- | ---: |
| `0→1` | 16 |
| `0→2` | 13 |
| `1→2` | 10 |
| `2→1` | 4 |
| `1→3` | 12 |
| `3→2` | 9 |
| `2→4` | 14 |
| `4→3` | 7 |
| `3→5` | 20 |
| `4→5` | 4 |

This is a small network yet includes **both original edges 1→2 and 2→1**, paths sharing edges, and requires more than one Dinic phase to reach optimality.

### 8.1. Phase 1: BFS on Initial Residual Graph

Initially all forward edges have residual equal to original capacity; reverse edges have residual 0.

BFS from s=0 gives:

```text
vertex: 0  1  2  3  4  5
level:  0  1  1  2  2  3
```

Paths from 0 to 5 **advancing by exactly one level** have length 3 edges:

```text
0 -> 1 -> 3 -> 5
0 -> 2 -> 4 -> 5
```

Edges 1→2 and 2→1 both connect **two vertices at level 1**, so they are inadmissible in this phase, even though both have positive capacity.

### 8.2. Pushing Phase 1 Blocking Flow

Following the edge order in the Java example in Section 12, DFS finds:

**First path:**

```text
0 -> 1 -> 3 -> 5
capacity: 16, 12, 20
bottleneck = min(16,12,20) = 12
```

Push **12**. Edge 1→3 becomes saturated.

**Second path:**

```text
0 -> 2 -> 4 -> 5
capacity: 13, 14, 4
bottleneck = 4
```

Push **4**. Edge 4→5 becomes saturated.

After two paths, no s→t path remains in **Phase 1's level graph**. Phase total:

\[
12+4=\boxed{16}.
\]

**This is not yet max flow.** The residual graph still allows taking a longer path.

### 8.3. Phase 2: BFS After Residual Updates

A fresh BFS from 0 (on residuals after Phase 1) gives:

```text
vertex: 0  1  2  3  4  5
level:  0  1  1  3  2  4
```

Because 1→3 is saturated, the shortest available path to sink has length **4 edges**:

```text
0 -> 2 -> 4 -> 3 -> 5
```

Bottleneck of that path:

- 0→2 has 9 left.
- 2→4 has 10 left.
- 4→3 has 7 left.
- 3→5 has 8 left (12 used in Phase 1).

Hence push:

\[
\min(9,10,7,8)=7.
\]

Total after Phase 2:

\[
16+7=\boxed{23}.
\]

Traversing 4→3 is a **level-advancing** edge in Phase 2, even though it did not lie on a shortest s→t path in Phase 1.

### 8.4. Termination: No Augmenting Path Remains in the Residual Graph

BFS after Phase 2 **does not reach sink 5**, so the algorithm terminates. Vertices still reachable from source via positive residual edges are:

\[
S=\{0,1,2,4\},
\]

and on the other side:

\[
T=\{3,5\}.
\]

**Original edges** crossing from S to T:

| Cut edge | Original capacity |
| --- | ---: |
| `1→3` | 12 |
| `4→3` | 7 |
| `4→5` | 4 |

Total cut capacity:

\[
12+7+4=\boxed{23}.
\]

We found a flow of value 23 and a cut of capacity 23. Because no flow can exceed the capacity of any s–t cut, both certificates match:

\[
\boxed{\text{max flow}=23=\text{min cut capacity}}.
\]

### 8.5. Why Might Path Orders Differ?

Another Dinic implementation may inspect adjacent edges in a different order, or choose different augmenting paths within each phase. When multiple flow allocations exist, the **maximum flow value stays the same** and always equals the min-cut capacity.

Per-step augmenting paths and individual `f(e)` values are not necessarily unique. Tests should enforce **the max flow value**, residual/cut validity, and ordering details only when fixed by the example, rather than forcing one path sequence on every implementation.

---

## 9. Why Is Dinic Correct?

### 9.1. Feasibility Invariant

Starting at 0 flow satisfies all capacity and conservation constraints.

Every DFS traverses only residual edges with `residual>0`, and the pushed amount never exceeds the bottleneck. Decreasing forward residual and increasing reverse residual corresponds to increasing or canceling part of the flow on original edges, so:

- Original edge capacity bounds are never violated.
- Every intermediate vertex on an augmenting path receives an extra amount equal to what it sends onward.
- Source→sink flow value increases by exact `pushed`.

Hence the flow stays feasible across all phases.

### 9.2. Level Graph Invariant

BFS computes shortest-path length by edge count in the current residual graph:

\[
level[v]=dist_{\text{edges,residual}}(s,v)
\]

for every reachable v. DFS traverses only `level[to]=level[from]+1`, so the level graph contains no directed cycles and every s→t path used by DFS has exact length `level[t]` edges for that phase.

### 9.3. Blocking Flow Property

With current-arc pointers `ptr[]`, DFS tries admissible edges until no further push is possible. When `sendFlow(s,∞)` returns 0 after successful augmentations, no s→t augmenting path remains **in the fixed level graph**.

If an admissible path with positive residual still existed, DFS obeying exhaustive inspection and pointer rules could not return failure at the source; a contradiction. Therefore the phase's total push forms a **blocking flow**.

### 9.4. Distance to t Strictly Increases After Each Successful Phase

A key Dinic result: after constructing a blocking flow on a level graph, if t remains reachable in the new residual graph, the edge-count distance from s to t **must strictly increase** compared to the previous phase.

Intuition:

- Residual edges along which flow increased during the phase were **advancing by exactly one level**.
- Any remaining s→t path of the old length or shorter could only use level-advancing edges from the previous phase; yet the blocking flow already blocked all such paths.
- Newly created reverse residual edges go **backward by one level** relative to the forward edges just used, so they cannot form a new path of the old length or shorter.

Since a simple s→t path has length at most V−1, the number of successful BFS phases is **O(V)**.

### 9.5. Stopping Condition Guarantees Optimality

When BFS finds no residual s→t path, let S be the set of vertices reachable from s and T be the complement. Then:

- Every original edge from S to T has forward residual **0**, because if positive, its head would also be reachable.
- Every original edge from T to S has flow **0**: if it had positive flow, its reverse residual edge from S to T would be positive, making its tail reachable, a contradiction.

Thus net flow across the cut equals the exact sum of capacities of original S→T edges:

\[
|f|
=\sum_{u\in S,v\in T}c(u,v).
\]

On the other hand, for **every** feasible flow and every s–t cut, `|f|≤capacity(S,T)`. Since we have a flow and a cut of equal value, the flow is **maximum** and the cut is **minimum**.

This verifies optimality via the **max-flow/min-cut theorem**, rather than merely relying on “DFS ran out of paths.”

---

## 10. Complexity

Let V be the number of vertices and E the number of **directed original edges**. In the residual graph, each original edge spawns two residual edges, so the residual edge count is `2E`; the factor of 2 does not change asymptotic order.

### 10.1. BFS Cost per Phase

BFS visits each vertex at most once and scans residual edges out of reachable vertices:

\[
O(V+E).
\]

### 10.2. Cost of Finding One Blocking Flow

With **current-arc optimization**, within a single phase each `ptr[u]` only increments, so total edge-skip work is `O(E)`.

Each successful augmenting DFS typically **saturates at least one edge** on the found path. A phase has at most O(E) useful augmentations; a path has at most O(V) edges, yielding a general blocking-flow bound of:

\[
O(VE).
\]

This is a conservative upper bound, yet suffices to derive Dinic's general runtime.

### 10.3. Number of Phases

After each successful blocking flow, BFS distance from s to t **strictly increases**, if t remains reachable. That distance cannot exceed V−1, so the number of successful phases is:

\[
O(V).
\]

### 10.4. Total General Time

Combining:

\[
\boxed{
T_{\text{Dinic}}=O(V^2E)
}
\]

in the worst case for general directed graphs, under the constant-time arithmetic model.

This bound is **independent of max-flow value or capacity magnitudes**, unlike basic Ford–Fulkerson augmentation counts. In practice, Dinic is often much faster than its worst-case bound on sparse/medium networks.

### 10.5. Memory

- Residual adjacency lists: `O(V+E)`.
- `level[]` array: `O(V)`.
- `ptr[]` array: `O(V)`.
- BFS queue: `O(V)`.
- Recursive DFS call stack in the sample implementation: up to `O(V)` depth.

Total:

\[
\boxed{O(V+E)}
\]

for core algorithm memory, excluding the original edge list if the caller retains it to print a cut certificate.

### 10.6. Special Networks

On certain structures such as **unit networks** used in bipartite matching, Dinic has tighter bounds, notably `O(E\sqrt V)` under specialized unit-network assumptions. Do not blindly apply that bound to **every** graph just because all edge capacities happen to be 1.

For bipartite matching specifically, the **Hopcroft–Karp** algorithm shares a similar layering and phased augmentation mindset, tailored to matching networks.

---

## 11. Implementation Details for Correct Java Code

### 11.1. Storing Residual Edges as Paired Objects

A common option is storing:

```java
class Edge {
    int to;
    int revIndex;
    long residual;
}
```

and using `revIndex` to index the reverse edge inside the opposite vertex's adjacency list. This is fast, but indices must be computed very carefully, especially for **self-loops `u==v`**.

The demo below uses another, easier-to-verify approach:

```java
class Edge {
    int to;
    long residual;
    Edge reverse;
}
```

When adding an original edge, create **two objects** and wire mutual reverse references:

```java
Edge f = new Edge(to, capacity);
Edge r = new Edge(from, 0);
f.reverse = r;
r.reverse = f;
graph.get(from).add(f);
graph.get(to).add(r);
```

With direct references, **parallel edges**, **self-loops**, and **opposing original edges** all get accurate reverse pairs without manual adjacency-index arithmetic.

### 11.2. `long` and Overflow

Edge capacities, bottlenecks, and total flow in the program use `long`. However, summing multiple supply paths can exceed `Long.MAX_VALUE` even when each edge capacity fits in `long`.

The code uses:

```java
totalFlow = Math.addExact(totalFlow, pushed);
```

to throw an error when the sum is unrepresentable, instead of silently overflowing. Reverse residual updates also use `Math.addExact`.

If a problem truly allows total flow larger than 64 bits, consider `BigInteger` or explicit data limits. Any “INF” sentinel must also fit the numeric domain; here `Long.MAX_VALUE` is only an **initial DFS upper limit**, not a fake edge capacity added into sums.

### 11.3. Source Equals Sink

Most max-flow specifications assume `s≠t`. If DFS immediately returns `limit` when `u==t` and `main` keeps calling DFS with `s==t`, it could loop infinitely adding bogus flow.

Hence the sample API **rejects `source==sink`** with `IllegalArgumentException` rather than allowing an invalid loop. If a convention returning 0 is desired for this case, handle it early before running the algorithm.

### 11.4. Single Call on the Same Residual Network

One call to `maxFlow(s,t)` **mutates the residual graph**. It is not a pure function. The sample marks the object as solved to prevent:

- Accidentally calling `maxFlow` again on an already-mutated residual graph as if it were original.
- Adding edges after solving and still using an old cut certificate.
- Querying **min-cut for a different source than the one solved**.

To solve another instance, create a new `Dinic` object and reload the original edges.

---

## 12. Complete Java 17+: Dinic, Blocking Flow, and Min-Cut

Standalone runnable file: **`DinicLevelBlockingFlowDemo.java`**.

The program uses `ArrayList` for residual adjacency, `ArrayDeque` for BFS, `int[] level` and `int[] ptr`, DFS traversing only single-level-advancing edges, records total flow per phase to verify **[16, 7]** on the 6-vertex example, and prints the **reachable set from s** and original edges crossing the min-cut.

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

public class DinicLevelBlockingFlowDemo {

    public record Arc(int from, int to, long capacity) {
    }

    public static final class Dinic {
        private static final class Edge {
            final int to;
            long residual;
            Edge reverse;

            Edge(int to, long residual) {
                this.to = to;
                this.residual = residual;
            }
        }

        private final int n;
        private final List<List<Edge>> graph;
        private final int[] level;
        private final int[] ptr;
        private final List<Long> phaseFlows = new ArrayList<>();

        private boolean solved;
        private int solvedSource = -1;

        public Dinic(int n) {
            if (n < 0) {
                throw new IllegalArgumentException(
                        "negative vertex count");
            }

            this.n = n;
            this.level = new int[n];
            this.ptr = new int[n];
            this.graph = new ArrayList<>(n);

            for (int i = 0; i < n; i++) {
                graph.add(new ArrayList<>());
            }
        }

        private void checkVertex(int v) {
            if (v < 0 || v >= n) {
                throw new IllegalArgumentException(
                        "vertex out of range: " + v);
            }
        }

        public void addEdge(int from, int to, long capacity) {
            if (solved) {
                throw new IllegalStateException(
                        "network already solved");
            }

            checkVertex(from);
            checkVertex(to);

            if (capacity < 0) {
                throw new IllegalArgumentException(
                        "negative capacity");
            }

            // One reverse pair per original directed edge.
            // References also work for parallel edges, self-
            // loops and original edges in both directions.
            Edge forward = new Edge(to, capacity);
            Edge backward = new Edge(from, 0L);

            forward.reverse = backward;
            backward.reverse = forward;

            graph.get(from).add(forward);
            graph.get(to).add(backward);
        }

        private boolean buildLevels(int source, int sink) {
            Arrays.fill(level, -1);

            ArrayDeque<Integer> queue = new ArrayDeque<>();
            queue.addLast(source);
            level[source] = 0;

            while (!queue.isEmpty()) {
                int u = queue.removeFirst();

                for (Edge e : graph.get(u)) {
                    if (e.residual > 0
                            && level[e.to] == -1) {
                        level[e.to] = level[u] + 1;
                        queue.addLast(e.to);
                    }
                }
            }

            return level[sink] != -1;
        }

        private long sendFlow(
                int u, int sink, long limit) {
            if (u == sink) {
                return limit;
            }

            List<Edge> edges = graph.get(u);

            for (; ptr[u] < edges.size(); ptr[u]++) {
                Edge e = edges.get(ptr[u]);

                if (e.residual <= 0
                        || level[e.to] != level[u] + 1) {
                    continue;
                }

                long pushed = sendFlow(
                        e.to, sink,
                        Math.min(limit, e.residual));

                if (pushed > 0) {
                    e.residual -= pushed;
                    e.reverse.residual = Math.addExact(
                            e.reverse.residual, pushed);
                    return pushed;
                }
            }

            return 0L;
        }

        public long maxFlow(int source, int sink) {
            if (solved) {
                throw new IllegalStateException(
                        "maxFlow was already called");
            }

            checkVertex(source);
            checkVertex(sink);

            if (source == sink) {
                throw new IllegalArgumentException(
                        "source and sink must differ");
            }

            long totalFlow = 0L;

            while (buildLevels(source, sink)) {
                Arrays.fill(ptr, 0);
                long phaseFlow = 0L;

                while (true) {
                    long pushed = sendFlow(
                            source, sink, Long.MAX_VALUE);

                    if (pushed == 0) {
                        break;
                    }

                    totalFlow = Math.addExact(
                            totalFlow, pushed);
                    phaseFlow = Math.addExact(
                            phaseFlow, pushed);
                }

                phaseFlows.add(phaseFlow);
            }

            solved = true;
            solvedSource = source;
            return totalFlow;
        }

        public List<Long> phaseFlows() {
            if (!solved) {
                throw new IllegalStateException(
                        "solve the network first");
            }
            return List.copyOf(phaseFlows);
        }

        // Reachable vertices in the final residual graph.
        public boolean[] minCutSourceSide(int source) {
            if (!solved || source != solvedSource) {
                throw new IllegalStateException(
                        "no completed maxFlow for this source");
            }

            boolean[] reachable = new boolean[n];
            ArrayDeque<Integer> queue = new ArrayDeque<>();

            reachable[source] = true;
            queue.addLast(source);

            while (!queue.isEmpty()) {
                int u = queue.removeFirst();

                for (Edge e : graph.get(u)) {
                    if (e.residual > 0
                            && !reachable[e.to]) {
                        reachable[e.to] = true;
                        queue.addLast(e.to);
                    }
                }
            }

            return reachable;
        }
    }

    private static String sourceSideString(boolean[] side) {
        List<Integer> result = new ArrayList<>();

        for (int v = 0; v < side.length; v++) {
            if (side[v]) {
                result.add(v);
            }
        }

        return result.toString();
    }

    private static String cutEdgesString(
            List<Arc> original, boolean[] sourceSide) {

        List<String> result = new ArrayList<>();

        for (Arc e : original) {
            if (sourceSide[e.from()]
                    && !sourceSide[e.to()]) {
                result.add(
                        e.from() + "->" + e.to()
                                + "(" + e.capacity() + ")");
            }
        }

        return result.toString();
    }

    private static long cutCapacity(
            List<Arc> original, boolean[] sourceSide) {

        long result = 0;

        for (Arc e : original) {
            if (sourceSide[e.from()]
                    && !sourceSide[e.to()]) {
                result = Math.addExact(
                        result, e.capacity());
            }
        }

        return result;
    }

    public static void main(String[] args) {
        List<Arc> original = List.of(
                new Arc(0, 1, 16),
                new Arc(0, 2, 13),
                new Arc(1, 2, 10),
                new Arc(2, 1, 4),
                new Arc(1, 3, 12),
                new Arc(3, 2, 9),
                new Arc(2, 4, 14),
                new Arc(4, 3, 7),
                new Arc(3, 5, 20),
                new Arc(4, 5, 4));

        Dinic network = new Dinic(6);

        for (Arc e : original) {
            network.addEdge(
                    e.from(), e.to(), e.capacity());
        }

        long maxFlow = network.maxFlow(0, 5);
        boolean[] sourceSide =
                network.minCutSourceSide(0);
        long minCut = cutCapacity(original, sourceSide);

        System.out.println("Max flow: " + maxFlow);
        System.out.println(
                "Phase flows: " + network.phaseFlows());
        System.out.println(
                "Source side: "
                        + sourceSideString(sourceSide));
        System.out.println(
                "Min-cut edges: "
                        + cutEdgesString(original, sourceSide));
        System.out.println("Min-cut capacity: " + minCut);
        System.out.println(
                "Flow equals cut: " + (maxFlow == minCut));

        // Parallel edges are independent capacities.
        Dinic parallel = new Dinic(3);
        parallel.addEdge(0, 1, 3);
        parallel.addEdge(0, 1, 5);
        parallel.addEdge(1, 2, 7);
        System.out.println(
                "Parallel flow: " + parallel.maxFlow(0, 2));

        // A zero-capacity edge cannot carry flow.
        Dinic zero = new Dinic(2);
        zero.addEdge(0, 1, 0);
        System.out.println(
                "Zero-capacity flow: " + zero.maxFlow(0, 1));

        // Self-loop is supported and cannot help 0->1.
        Dinic loop = new Dinic(2);
        loop.addEdge(0, 0, 100);
        loop.addEdge(0, 1, 2);
        System.out.println(
                "Self-loop flow: " + loop.maxFlow(0, 1));

        // No residual path from 0 to 3.
        Dinic disconnected = new Dinic(4);
        disconnected.addEdge(0, 1, 8);
        disconnected.addEdge(2, 3, 9);
        System.out.println(
                "Disconnected flow: "
                        + disconnected.maxFlow(0, 3));

        boolean negativeRejected = false;
        try {
            new Dinic(2).addEdge(0, 1, -2);
        } catch (IllegalArgumentException ex) {
            negativeRejected = true;
        }
        System.out.println(
                "Negative capacity rejected: "
                        + negativeRejected);

        boolean sameVertexRejected = false;
        try {
            new Dinic(2).maxFlow(0, 0);
        } catch (IllegalArgumentException ex) {
            sameVertexRejected = true;
        }
        System.out.println(
                "Same source/sink rejected: "
                        + sameVertexRejected);

        boolean emptyGraphRejected = false;
        try {
            new Dinic(0).maxFlow(0, 1);
        } catch (IllegalArgumentException ex) {
            emptyGraphRejected = true;
        }
        System.out.println(
                "Empty graph query rejected: "
                        + emptyGraphRejected);
    }
}
```

Compile and run with **JDK 17+**:

```bash
javac DinicLevelBlockingFlowDemo.java
java DinicLevelBlockingFlowDemo
```

**Exact expected output** for the declared edge order and code above:

```text
Max flow: 23
Phase flows: [16, 7]
Source side: [0, 1, 2, 4]
Min-cut edges: [1->3(12), 4->3(7), 4->5(4)]
Min-cut capacity: 23
Flow equals cut: true
Parallel flow: 7
Zero-capacity flow: 0
Self-loop flow: 2
Disconnected flow: 0
Negative capacity rejected: true
Same source/sink rejected: true
Empty graph query rejected: true
```

### 12.1. Code Walkthrough

**Bidirectionally linked Edge pairs:** One input edge u→v creates two Edge objects; each holds a `reverse` reference to the other. During augmentation, update both simultaneously:

```java
e.residual -= pushed;
e.reverse.residual =
        Math.addExact(e.reverse.residual, pushed);
```

This structure keeps reverse links accurate even when `u==v`, with parallel edges, and with bidirectional original edges.

**BFS:** Traverses only edges with `e.residual>0`, building `level[]`. If t is unreachable, the entire algorithm ends.

**DFS:** Traverses only edges with `level[e.to]==level[u]+1` and positive residual. `ptr[]` remembers the current candidate edge index; reset once before each phase's blocking flow.

**Per phase:** Loops DFS until it returns 0. `phaseFlows` records total sent in that phase for pedagogical verification against 16 then 7.

**Min-cut:** After `maxFlow` completes, runs BFS on the residual graph from the **exact solved source s**. Reachable vertices belong to S; sum original capacities of **original edges from S to T** to obtain the min-cut certificate. Do not sum current capacities of residual edges and do not add original edges oriented T→S.

### 12.2. Why Not Store Current Flow Separately per Edge?

The forward/reverse residual pair suffices for augmentation and undoing. To print flow on **each original edge**, keep a reference to its forward `Edge`. For an original edge of capacity c:

\[
f(e)=c-residualForward(e)
=residualReverse(e).
\]

Parallel original edges need separate references so their flows are not confused. In this sample, we only need total flow and min-cut, so a separate original `flow[]` array is unnecessary.

### 12.3. Why Use `long`?

Individual capacities can exceed `Integer.MAX_VALUE`. The code uses `long` for residuals, bottlenecks, and totals; `Math.addExact` throws on out-of-range totals. Do not use negative values to denote “infinity” or “nonexistent edge” because capacities are required to be nonnegative.

### 12.4. Cannot Edit Input After Solving and Expect Valid Results

Dinic mutates residual state. The sample blocks calling `maxFlow` again and blocks `addEdge` after solving. To solve a new problem or change capacities, construct a **new object** from the original edge data.

### 12.5. Limitation on Very Deep Paths

`sendFlow` uses recursion. Recursion depth equals the length of an s→t path in the level graph, which can reach V−1. For a very long chain, the JVM can throw `StackOverflowError`. When very large V is required, switch to **iterative DFS with an explicit stack** while keeping `ptr`, `level`, bottleneck, and rollback intact.

---

## 13. From Max Flow to Min Cut

An **s–t cut** partitions V into S and T such that:

\[
s\in S,\quad t\in T.
\]

**Cut capacity** is the sum of original capacities of edges directed **from S to T**:

\[
c(S,T)=\sum_{u\in S,v\in T}c(u,v).
\]

Edges directed **T→S are not added** into the capacity of cut S→T, even though they affect internal flow constraints in the network.

### 13.1. Inequality flow ≤ cut

Every unit of net flow from s to t must cross the S→T cut. Since edges crossing forward have total capacity at most `c(S,T)`, for any feasible flow:

\[
|f|\le c(S,T).
\]

This is an **upper bound** on the maximum flow value.

### 13.2. Post-Termination Certificate

When no augmenting path remains, S is the reachable set in the residual graph from s. All original S→T edges are **saturated** (forward residual 0), and all original T→S edges carry zero flow (otherwise a reverse residual from S to T would exist). Hence:

\[
|f|=c(S,T).
\]

We simultaneously have:

- A **feasible** flow of value F.
- A cut of **capacity F**.

These two objects immediately certify optimality: no flow can exceed F, as it would surpass the cut's upper bound.

### 13.3. Not Every Cut Is a Min Cut

Picking an arbitrary S containing source and excluding sink gives only an **upper bound**, which may exceed max flow. Choosing the **set reachable from s in the final residual graph** is the reliable way to extract **a min-cut**.

When multiple min-cuts share the same capacity, the S found is not necessarily the unique min-cut. The **min-cut capacity** value always equals max flow, though the S/T partition need not be unique.

### 13.4. Cuts with Zero-Capacity Edges

An edge with original capacity 0 crossing a cut counts with contribution 0. Whether it exists in the input or not does not change the cut capacity, though an API may keep 0-capacity edges to preserve input structure.

---

## 14. Important Edge Cases

### 14.1. No Path from s to t

The very first BFS returns `level[t]=-1`. Max flow is 0. Set S reachable from s (via positive residual edges) may contain several vertices besides s, yet t is not in S. A min-cut of capacity 0 is a valid certificate.

### 14.2. Zero-Capacity Edges

An original edge of capacity 0 is accepted in input, yet its initial forward residual is 0, so BFS/DFS never use it. Do not confuse a “0-capacity edge” with an edge having **0 flow yet positive capacity**: the latter can still carry push flow.

### 14.3. Parallel Edges

Each edge gets its own residual pair. For instance, `0→1` capacities 3 and 5, and `1→2` capacity 7 give max flow from 0 to 2 equal to **7**, not 8, because 1→2 is the bottleneck.

### 14.4. Self-Loops

An edge `u→u` cannot help form a level-advancing s→t path, since `level[u]` can never equal `level[u]+1`. It may appear in the input yet contributes nothing to max flow. Paired mutual Edge references still remain valid when self-loops appear.

### 14.5. Opposing Original Edges

Having both `u→v` and `v→u` in the input does not make them a single forward/reverse pair. **Each original edge must get its own reverse**, since the two original capacities are independent and undoing flow must affect only the edge actually used earlier.

### 14.6. Source==Sink

Standard max flow requires source and sink to be distinct. Otherwise, DFS could return an “infinite” bottleneck immediately without traversing any edge. Choose an error or 0 convention, but handle it **before** the loop. The sample code throws an error.

### 14.7. Disconnected Components

The graph need not be connected in an undirected sense. Only residual paths from s to t matter for augmentation. Isolated vertices or disconnected components do not affect max flow; they simply land on the T side of the cut as unreachable from s.

### 14.8. Negative Capacities

Capacity `c<0` does not fit the standard problem definition. Reject it rather than trying to pass it into BFS or reinterpreting edge direction. If a problem has **negative costs** on edges with **nonnegative capacities**, that is **min-cost flow**, not negative-capacity max-flow.

### 14.9. Very Large Capacities

Do not use `int` for totals when multiple edges have capacities in the billions. `long` is safer, yet still bounded. Avoid subtraction in comparators or adding into sentinels that can overflow; the sample code uses overflow-checked addition.

### 14.10. Graph Mutated During Execution

Adding/removing edges or editing capacities mid-Dinic breaks residual, level, and blocking-flow invariants. This algorithm targets **a static network at runtime**; to solve a modified network, typically reconstruct it or use an incremental algorithm with its own proof.

---

## 15. Why Can't Reverse Edges Be Omitted?

Suppose two branches are initially available:

```text
s -> a -> b -> t
s -> b
a -> t
```

All relevant edges have capacity 1. If we first sent 1 unit along `s→a→b→t`, we might want to revise it into two paths:

```text
s -> a -> t
s -> b -> t
```

However, edge b→t in the second path was already occupied by the old path. To fix it, use a residual augmenting path containing step **b→a** — the reverse of a→b — to **cancel** the old flow on a→b, then redistribute.

A residual graph keeping only forward edges cannot perform cancellation and easily gets stuck at flow 1 even though flow 2 exists.

### 15.1. What Makes This Example Valid?

Original edges:

```text
s -> a (1)
s -> b (1)
a -> b (1)
a -> t (1)
b -> t (1)
```

The first path `s→a→b→t` sends 1, saturating s→a, a→b, b→t. In the residual graph, there is a path:

```text
s -> b -> a -> t
```

where edge b→a is the **reverse** of a→b. Pushing 1 along this path:

- Increases flow on s→b and a→t.
- Cancels flow on a→b.
- The final two paths correspond to s→a→t and s→b→t, totaling 2.

The new assignment still satisfies conservation and capacities.

### 15.2. Why Doesn't Dinic Immediately Use Reverse Edges in Phase 1?

In Dinic, DFS only traverses edges advancing exactly one level. A new reverse edge appearing after an augmentation typically goes **backward one level** in the current layering; it cannot be used immediately in the same phase if inadmissible. In a later phase, BFS can uncover another path where that reverse edge becomes a newly level-advancing edge.

Do not view reverse edges as “unused in Dinic”; they are an indispensable part of the **residual graph** and optimality.

---

## 16. Comparing Dinic with Related Algorithms

| Algorithm | Path Selection or Improvement | Common General Bound |
| --- | --- | --- |
| Basic Ford–Fulkerson | Any augmenting path with residual | Depends on data/path choice; flow-value bound for integer capacities |
| Edmonds–Karp | BFS picks **one** shortest path per step | `O(VE²)` |
| **Dinic** | Level BFS, DFS pushes **blocking flow** per phase | **`O(V²E)`** |
| Push–relabel | Local residual pushes and height relabeling | Various variants/bounds |
| Hopcroft–Karp | Leveling and phased augmentation on bipartite matching | `O(E√V)` for bipartite matching |

### 16.1. When Is Dinic Typically a Good Choice?

- Most max-flow problems on medium to large graphs with integer `long` capacities.
- Networks with layered structure or needing many augmenting paths per phase.
- Problems reducible to max flow: matching, task assignment, project selection with dependencies, network cuts, resource allocation.
- When both **max flow** and a certifying **min-cut** are needed.

### 16.2. When to Consider Alternatives?

- **Pure bipartite matching:** Hopcroft–Karp has a specialized implementation and very strong bound.
- **Minimum-cost flow:** Dinic maximizes quantity, not optimizes **cost** for a given flow value.
- **Huge graphs with deep paths:** need iterative DFS or an optimized library to avoid `StackOverflowError`.
- **Frequent capacity updates and re-queries:** an incremental structure or rebuilding may be more suitable.
- **Real-valued capacities or >64-bit totals:** require appropriate numeric types and stability proofs.

---

## 17. Reliable Testing Process

### 17.1. Testing the Sample with the Min-Cut Theorem

On the 6-vertex network:

1. Run Dinic, obtaining `F=23`.
2. From s on the final residual graph, find S = `\{0,1,2,4\}`.
3. Sum capacities of **original** edges from S to T: `12+7+4=23`.
4. Verify `F==cutCapacity`.
5. Verify sink is not in S.
6. If per-edge flows are tracked, check 0≤f≤c and conservation at intermediate vertices.

**Flow==cut** is a strong certificate when the flow is feasible and the cut direction is right.

### 17.2. Cases to Test

| Network | Expectation |
| --- | --- |
| No path from s to t | Max flow 0 |
| Single edge s→t capacity 5 | Max flow 5 |
| Two parallel edges 3,5 from s→t | Max flow 8 |
| `s→a(3),a→t(2)` | Max flow 2 |
| `s→a(0),a→t(5)` | Max flow 0 |
| Large self-loop alongside small s→t path | Self-loop does not increase result |
| Bidirectional original edges u↔v | Never conflate reverse residual pairs |
| 6-vertex sample network | Max flow 23, min cut 23 |
| Two components with no s→t path | Max flow 0 |
| Very large capacities | Accurate `long` result or explicit overflow error |
| Source equals sink | Error per code contract |
| Vertex outside `[0,V)` | Error |
| Negative capacity | Error |
| Empty graph V=0 | No valid source/sink query |

### 17.3. Independent Oracle for Small Networks

For small graphs (V≤10), compute **min-cut via brute force**:

1. Keep s in S and t outside S.
2. Iterate over all ways to assign the remaining V−2 vertices to S or T (`2^{V-2}` choices).
3. For each cut, sum capacities of **original directed S→T edges**.
4. Take the minimum capacity.
5. Compare against Dinic's max flow value.

By the max-flow/min-cut theorem, the brute-force cut oracle gives the exact max flow. This method **differs completely from Dinic's computation** and helps catch bugs in BFS, DFS, reverse edges, orientation, or overflow across many small random networks.

### 17.4. Feasible-Flow Oracle

For very small networks with tiny integer capacities, you can enumerate allocations f(e) on each original edge in `0..c(e)`, retain only those conserving flow at all intermediate vertices, and take the maximum value. This is expensive, yet conceptually independent and checks every residual update.

### 17.5. Random Testing

Generate networks with:

- V from 2 to 8.
- Capacities from 0 to 10.
- Multiple parallel edges.
- Some self-loops.
- Bidirectional original edges.
- Edges to/from source/sink in various patterns.
- Isolated vertices.

Compare `Dinic.maxFlow` against brute-force min-cut and verify `minCutSourceSide`. Use moderate numbers so the oracle neither overflows nor runs too slowly.

---

## 18. Common Mistakes

1. **Running BFS on original edges with c>0** instead of edges with **current residual >0**.
2. **Omitting reverse edges**, making it impossible to undo misallocated flow.
3. **Creating reverse edges yet updating the wrong object**, leaving residual pairs inconsistent.
4. **Confusing an opposing original edge with another edge's reverse**, especially when input contains both u→v and v→u.
5. **Mishandling self-loops when storing `revIndex`**; direct reverse references help avoid this bug.
6. **Running DFS over any edge with remaining capacity**, omitting `level[to]=level[u]+1`.
7. **Traversing edges going down levels** during phase DFS, breaking blocking-flow structure and complexity analysis.
8. **Failing to reset `ptr[]` after a new BFS**, missing admissible edges in the next phase.
9. **Resetting `ptr[]` after every augmenting path** inside the same phase, causing repeated edge scans and losing the optimization.
10. **Calling DFS only once per BFS**, failing to form a blocking flow while claiming all paths are blocked.
11. **Claiming a blocking flow is max flow**, even though longer paths may still exist.
12. **Confusing saturating one outgoing source edge with completing a blocking flow**, when other paths remain.
13. **Failing to check `residual>0`**, using already-saturated edges in BFS/DFS.
14. **Updating forward residual while forgetting to add to reverse**, losing undo capability.
15. **Pushing beyond the bottleneck** on a path, turning residuals negative.
16. **Failing to reject `source==sink`**, causing DFS to return `limit` immediately without traversing an edge.
17. **Using `int` for large total flow**, causing overflow.
18. **Adding into `long` without range control** when totals may exceed 64 bits.
19. **Counting original T→S edges in min-cut capacity**, violating the directed cut definition.
20. **Computing min-cut from an earlier phase's BFS** instead of BFS on the **final** residual graph after termination.
21. **Assuming every unreachable edge is saturated**, when that property applies to **S→T cut-crossing** edges, not every edge inside T.
22. **Keeping the original graph while forgetting to update residuals after augmentation**, looping on the same path repeatedly.
23. **Confusing shortest path by edge count with largest-bottleneck path**, two distinct objectives.
24. **Forgetting t is unreachable**, attempting DFS even after BFS reports no path.
25. **Failing to distinguish capacity 0 from a missing edge**, misprocessing input.
26. **Setting initial reverse capacity equal to original capacity**, fabricating ability to undo flow that does not exist yet.
27. **Silently converting a directed graph to undirected**, altering transportable flow.
28. **Failing to verify flow conservation** across multiple augmentations.
29. **Using recursive DFS on graphs with extremely long paths** without accounting for `StackOverflowError`.
30. **Querying min-cut without verifying it matches the solved source**, risking the wrong side S.
31. **Calling `maxFlow` multiple times on the same residual graph** and treating the second call as total flow from scratch.
32. **Applying the unit-network O(E√V) bound to all Dinic graphs**, violating assumptions.
33. **Testing only linear/chain graphs**, missing bugs with reverse edges, parallel paths, self-loops, or second phases.
34. **Concluding optimality merely because no path remains in one phase's level graph**; must rerun BFS on the full residual graph.
35. **Not checking net flow entering/leaving the source** when auditing per-edge flows.
36. **Treating one specific augmenting-path order as the algorithm spec**, whereas valid implementations may take different orders with the same max flow.

---

## 19. Self-Check Exercises

### Exercise 1 — Capacity and Conservation

An intermediate vertex v receives 3 and 5 units from two incoming edges. Can it send out a total of 9 units? Why?

### Exercise 2 — Bottleneck

Path `s→a→b→t` has residual capacities `[7,4,9]`. What is the maximum push? Which edge becomes saturated after pushing the maximum?

### Exercise 3 — Reverse Edge

Original edge u→v capacity 8 has sent 5. What are the forward and reverse residual capacities? If 2 units are canceled, how do they change?

### Exercise 4 — Level Graph

BFS from s gives `level[u]=2`, `level[v]=3`. Is residual edge u→v of capacity 4 admissible? What if `level[v]=2`?

### Exercise 5 — Reverse Edge in Level Graph

Why is a newly created reverse residual edge opposite to an edge used in the current phase usually inadmissible **within that same phase**?

### Exercise 6 — Blocking Flow

A phase pushed 10 units and blocked every s→t path in the level graph. Is there enough basis to conclude maxflow=10? What must be done next?

### Exercise 7 — Six-Vertex Sample Network

In Phase 1 of the network in Section 8, what `level` array does BFS produce? What are the two main augmenting paths and push values?

### Exercise 8 — Next Phase

On the sample network, why does Phase 2 have path `0→2→4→3→5`? What is its bottleneck and the final total flow?

### Exercise 9 — Min-Cut

After Dinic stops on the sample network, what is set S reachable from 0? Which original edges go from S to T and what is total capacity?

### Exercise 10 — Max-Flow/Min-Cut Theorem

Given a feasible flow of value 23 and a cut of capacity 23, explain why that flow is maximum and that cut is minimum.

### Exercise 11 — Current Arc

Why can `ptr[u]` be preserved across multiple DFS calls within the same phase? When must `ptr` be reset and why?

### Exercise 12 — Two Parallel Edges

There are two original edges s→a of capacities 3 and 5, plus edge a→t of capacity 7. What is max flow?

### Exercise 13 — Opposing Edges

If input has original edge u→v capacity 4 and v→u capacity 6, can they share a single Edge/reverse pair? Explain.

### Exercise 14 — Zero Capacity

A network has only one edge s→t of capacity 0. Does BFS reach t? What is max flow?

### Exercise 15 — Self-Loop

Does an edge u→u of capacity 100 help increase the flow value from s to t? Can it satisfy `level[to]=level[u]+1` in the level graph?

### Exercise 16 — Time Complexity

Derive Dinic's general `O(V²E)` bound from the number of phases, blocking-flow cost, and BFS. Why shouldn't O(VE) be assumed blindly as the general bound?

### Exercise 17 — Counting Cut Capacity

Given cut S,T. There is an original S→T edge of capacity 5 and an original T→S edge of capacity 8. How do these two edges enter the cut capacity?

### Exercise 18 — No Path

If the initial BFS cannot reach the sink despite a few edges near the source, what are the max flow and min-cut capacity?

### Exercise 19 — Independent Testing

For V=6, describe a brute-force algorithm over all s–t cuts that can verify Dinic's value. How many choices exist to assign vertices other than s and t to S/T?

### Exercise 20 — Difference from Shortest Path

Dinic finds shortest paths by edge count in the residual graph. Does that mean it minimizes total **transport cost**? If a problem requires both maximum flow and minimum cost, what is needed?

### Exercise 21 — Java `long`

Why is `Math.addExact` used when adding `totalFlow`? What does it guarantee, and how can an API handle totals exceeding `long`?

### Exercise 22 — Network Needing Reverse

On a network with edges `s→a`, `s→b`, `a→b`, `a→t`, `b→t` all capacity 1, if `s→a→b→t` was pushed first, can flow 2 still be reached? Show the residual path using a reverse edge.

### Exercise 23 — Directed Graph

Why must you not automatically add an opposite edge with the same capacity and call it the original edge's reverse residual? What is the right way to create reverse edges?

### Exercise 24 — Distinguishing Phase BFS Runs

What proves that the shortest s→t residual path length **increases** when moving from a Dinic phase that reached blocking flow to the next phase?

### Exercise 25 — Source Equals Sink

If s==t, why cannot a DFS with `if(u==t) return limit` be placed into the standard `maxFlow` loop without boundary handling?

### Suggested Answers

1. No. By flow conservation, total outflow must equal total inflow =8, if v is neither source nor sink.
2. Bottleneck 4; edge a→b with residual capacity 4 becomes saturated.
3. After sending 5: forward residual 3, reverse residual 5. After canceling 2: forward residual 5, reverse residual 3.
4. Admissible when residual is positive and v is at level 3. If v is at level 2, the edge does not advance by one level, so it is not admissible.
5. The reverse edge of an edge advancing from level j→j+1 typically goes from j+1 back to j, not advancing levels in the old phase.
6. Not yet. Must rerun BFS on the full residual graph; longer s→t paths may still exist.
7. Levels `[0,1,1,2,2,3]`. Push 12 on 0→1→3→5 and 4 on 0→2→4→5; phase total 16.
8. After Phase 1, residual edges along 0→2→4→3→5 have bottleneck 7. Push 7 more, totaling 23.
9. `S={0,1,2,4}`. S→T edges: 1→3(12), 4→3(7), 4→5(4), capacity 23.
10. Any flow is ≤capacity of every cut. Flow 23 and cut 23 match the upper bound, so both are optimal.
11. Within a phase, an edge that can no longer push under fixed levels can be skipped thereafter; reset `ptr` after a new BFS because levels and residuals changed.
12. Max flow 7, limited by a→t.
13. No. Each original edge is its own capacity resource and must get its own forward/reverse residual pair; merging both directions confuses sent flow with cancelable flow.
14. BFS does not reach sink across a 0-residual edge; max flow 0.
15. No. A self-loop always has equal tail and head, so `level[u]=level[u]+1` is impossible.
16. O(V) phases since augmenting path length increases; each blocking-flow phase O(VE), BFS O(V+E), total O(V²E).
17. Add only the S→T edge of capacity 5; the T→S edge of capacity 8 does not belong to cut S→T capacity.
18. Max flow 0; reachable set yields a cut of capacity 0 since no positive residual edge crosses S→T.
19. There are `2^{V-2}=2^4=16` cuts: keep s∈S, t∈T, freely choose sides for the four remaining vertices; take minimum capacity.
20. No. BFS length counts only edges on the augmenting path. To optimize cost alongside maximum flow, use a proper **min-cost max-flow** algorithm, not pure Dinic.
21. `Math.addExact` detects `long` sum overflow and throws `ArithmeticException`, avoiding silent wraparound. If totals exceed 64 bits, consider `BigInteger` or input bounds.
22. Yes. Next residual path `s→b→a→t` uses b→a, the reverse of a→b; ultimately yields s→a→t and s→b→t, totaling 2.
23. Original edge u→v of capacity c creates **forward residual c** and **reverse residual 0** in direction v→u, increasing reverse only as flow is sent. Never add a physical edge v→u of capacity c.
24. Blocking flow saturated all shortest paths in the old level graph; newly created reverse edges step backward in levels, so any remaining path must be strictly longer.
25. If s==t, DFS returns `limit` without traversing any edge, causing the augmentation loop to add “infinity” repeatedly. The API should reject or return 0 beforehand.

---

## Key Takeaways

**Dinic = BFS building level graph + DFS pushing blocking flow + repeating phases.** BFS traverses only **positive** residual edges, setting `level[s]=0`. DFS traverses only residual edges with `level[to]=level[from]+1`, using `ptr[]` to avoid uselessly rescanning within the same phase. A phase ends when **no augmenting path remains in the fixed level graph**, yet **BFS must rerun** because longer paths may remain. Every push updates a **forward/reverse residual pair**, allowing earlier allocations to be revised. When the final BFS fails to reach t, the vertices still reachable from s give a **min-cut**, and:

\[
\boxed{\text{maximum flow value}=\text{minimum cut capacity}.}
\]

For general graphs, the standard time bound is **`O(V^2E)`**, with **`O(V+E)`** core memory. The illustrative Java 17 program uses `long`, `ArrayDeque`, `ArrayList`, and current-edge pointers to find max flow **23** and min-cut **23** on a 6-vertex network, while handling parallel edges, self-loops, zero capacities, disconnected s–t graphs, and invalid inputs.
