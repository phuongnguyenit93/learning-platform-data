# Potentials and Reweighting in Cost Flow Problems

## 1. Context: Why Does Min-Cost Flow Need Potentials?

A flow network has **capacities** and **costs per unit of flow**. For the same flow value from source to sink, we can distribute it along different paths with **different total costs**. The **minimum-cost flow** problem requires both satisfying the required flow amount and minimizing cost; the **minimum-cost maximum-flow** variant first maximizes the flow value, and then among maximum flows chooses the one with the minimum cost.

A difficulty arises when implementing the **successive shortest augmenting path** (SSP) algorithm:

- The residual network contains **forward edges** and **reverse edges**.
- A reverse edge has the **opposite sign of cost** from its original forward edge, so even when input costs are nonnegative, the residual network after one augmentation can contain **negative-cost arcs**.
- Standard Dijkstra is **not guaranteed to be correct** if applied directly on arcs with negative costs.
- Using Bellman–Ford to find a path in **every augmentation** can be slow.

The solution is to assign each vertex a **potential** `\pi[v]` and use **reduced cost**:

\[
\boxed{c_{\pi}(u,v)=c(u,v)+\pi[u]-\pi[v].}
\]

If we maintain `c_{\pi}(u,v)\ge0` on every **residual arc with positive capacity**, we are allowed to use Dijkstra to find an augmenting path by **reduced cost**, while the optimal ordering of `s\to t` paths by **original cost** remains unchanged.

**Core takeaway of the lesson:** potentials do not change the flow problem, do not eliminate original negative costs, and are not an “extra fee” to add to the solution. They are an algebraic transformation to find shortest paths faster, while the final total cost must still be computed using the **original cost on each physical edge**.

The lesson presents the formulas, invariant proofs, Bellman–Ford for initializing potentials, Dijkstra on the residual network, updating potentials after each augmentation, the role of reverse edges, limitations when negative cycles exist, a **standalone Java 17+ example**, and exhaustive verification testing.

## 2. Mathematical Model and Two Objective Variants

Consider a directed network `G=(V,E)`, source `s`, sink `t`, `s\ne t`. Each original edge `e=(u,v)` has:

- **Capacity** `cap_e\ge0`.
- **Unit cost** `cost_e`, which may be negative, `0`, or positive.
- **Original flow** `f_e` satisfying `0\le f_e\le cap_e`.

Each unit sent through original edge `e` contributes `cost_e` to the total cost:

\[
\boxed{Cost(f)=\sum_{e\in E}f_e\,cost_e.}
\]

The flow must satisfy **conservation** at every vertex other than `s,t`:

\[
\sum_{e:\,to(e)=v}f_e
=
\sum_{e:\,from(e)=v}f_e.
\]

The flow value is the net amount leaving the source:

\[
|f|=\sum_{e:\,from(e)=s}f_e
-\sum_{e:\,to(e)=s}f_e.
\]

### 2.1. Min-Cost Flow with Required Amount F

Given a required value `F\ge0`, we want to find a feasible flow satisfying `|f|=F` with the **smallest `Cost(f)`**. If the network lacks capacity, **there is no solution for exact requirement `F`**, even though we can still find the optimal flow for a smaller amount.

In the sample API, parameter `limit=F` means “send **at most `F`** in an optimal way.” If the algorithm can only send `x<F`, it returns `flow=x` and a status of **not fully meeting the requirement**; it must not claim to have solved the *exact-F* problem.

### 2.2. Minimum-Cost Maximum-Flow

This is lexicographic optimization by two criteria:

1. Maximize `|f|`.
2. Among flows with that maximum value, minimize `Cost(f)`.

It is not simply finding a flow with the **smallest total cost regardless of amount**. If all edges have positive costs, the `0` flow has cost `0`, but it is not a max flow.

The program uses `limit=null` to keep sending until no augmenting path remains, thereby finding **min-cost max-flow**. If a limit `F` is given, the program stops when enough has been sent or no path remains.

### 2.3. Cost on Paths Differs from Simple Shortest Path

A single path with minimum unit cost is not enough to describe the final solution. When sending `\Delta` units along path `P`, total cost changes by:

\[
\Delta Cost=\Delta\sum_{a\in P}cost(a).
\]

The algorithm may have to choose **multiple augmenting paths**, and an augmenting path may contain **reverse edges to undo old flow**. Each time, we must find the shortest path in the **current residual network**, not always on the original graph.

## 3. Residual Network with Both Capacity and Cost

For each original directed edge `e=(u,v)` with capacity `cap_e`, unit cost `cost_e`, and flow `f_e`, create **two separate residual arcs**.

**Forward residual arc** `u\to v`:

\[
r_{\mathrm{forward}}(e)=cap_e-f_e,
\qquad c_{\mathrm{forward}}(e)=cost_e.
\]

**Reverse residual arc** `v\to u`:

\[
r_{\mathrm{reverse}}(e)=f_e,
\qquad c_{\mathrm{reverse}}(e)=-cost_e.
\]

When augmenting `\Delta` along the forward residual arc, original flow `f_e` **increases** by `\Delta` and cost increases by `\Delta\,cost_e`.

When augmenting `\Delta` along the reverse residual arc, original flow `f_e` **decreases** by `\Delta` and cost changes by:

\[
\Delta Cost=-\Delta\,cost_e.
\]

This explains why **the reverse cost must have the opposite sign**, rather than `0` or the same sign.

### 3.1. Example of a Negative-Cost Edge

Original edge `A\to B` has capacity `5` and cost `-4`/unit. If `3` units have already been sent:

```text
Original edge A -> B:
  capacity = 5, flow = 3, unit cost = -4

Residual arc A -> B:
  residual = 2, unit cost = -4

Residual arc B -> A:
  residual = 3, unit cost = +4
```

Using reverse arc `B\to A` with `\Delta=2` reduces the flow on the original edge from `3\to1`, so total cost increases by `2\cdot4=8` (giving back two units of negative-cost benefit). That is the **correct** calculation according to original costs.

### 3.2. A Residual Reverse Arc Is Not an Opposite Original Edge

If the input has both `u\to v` and `v\to u` as **two independent physical edges**, each edge still creates **its own pair of residual arcs**. You must not treat original edge `v\to u` as the reverse object of original edge `u\to v`.

Example:

```text
ID 0: u -> v, cap 5, cost 2
ID 1: v -> u, cap 7, cost 9
```

We have a total of **4 residual arc objects**:

- ID 0 forward: `u\to v` cost `+2`; ID 0 reverse: `v\to u` cost `-2`.
- ID 1 forward: `v\to u` cost `+9`; ID 1 reverse: `u\to v` cost `-9`.

In the same direction `v\to u`, two different arcs can appear with **costs `-2` and `+9`**. If you merge them by vertex pair, you can corrupt capacities, costs, and the undo operation.

### 3.3. Invariant of a Residual Arc Pair

For each physical edge:

\[
r_{\mathrm{forward}}+r_{\mathrm{reverse}}=cap_e.
\]

The two original costs of the pair sum to `0`:

\[
c_{\mathrm{forward}}+c_{\mathrm{reverse}}=0.
\]

The second formula also holds **after reweighting**, because:

\[
[c+\pi[u]-\pi[v]]
+[-c+\pi[v]-\pi[u]]=0.
\]

Therefore, if both a forward residual arc and its reverse arc **have positive residual capacity**, we cannot require **both reduced costs to be strictly positive**. If we maintain **both as nonnegative**, they are forced to both equal `0`. This is an important property of an optimal flow solution for the current flow value.

## 4. Vertex Potentials and Reduced Cost

Choose a number `\pi[v]` for each vertex `v`. For **each residual arc** `a=(u,v)` (forward or reverse), define:

\[
\boxed{c_{\pi}(a)=c(a)+\pi[u]-\pi[v].}
\]

Some references choose the opposite sign convention:

\[
c'_{\pi}(u,v)=c(u,v)-\pi[u]+\pi[v].
\]

**Both can be correct**, but the potential update formula must use the exact **same convention**. This lesson standardizes on:

\[
\color{#333}{c_{\pi}=c+\pi[\mathrm{from}]-\pi[\mathrm{to}].}
\]

Therefore, the update later on is **`\pi[v]\gets\pi[v]+dist_{\pi}(s,v)`**, not subtracting the distance.

### 4.1. Why Does Reweighting Not Change Shortest Paths?

Consider a residual path `P` from `s=v_0` to `t=v_k`. Total reduced cost:

\[
\begin{aligned}
c_{\pi}(P)
&=\sum_{i=0}^{k-1}\bigl(
 c(v_i,v_{i+1})+\pi[v_i]-\pi[v_{i+1}]
\bigr)\\
&=c(P)+\pi[s]-\pi[t].
\end{aligned}
\]

Intermediate potentials **cancel out as a telescoping sum**. Hence:

\[
\boxed{c(P)=c_{\pi}(P)-\pi[s]+\pi[t].}
\]

For **all paths starting at `s` and ending at `t`**, the adjustment `\pi[s]-\pi[t]` is a **constant**. Therefore:

\[
\operatorname*{arg\,min}_{P:s\to t} c(P)
=
\operatorname*{arg\,min}_{P:s\to t} c_{\pi}(P).
\]

This is why we can find an augmenting path using reduced costs and still pick the **exact path with minimum original cost**.

**Do not conclude** that `c_{\pi}(P)=c(P)`; they differ by a constant depending on the path endpoints. When accumulating the solution cost, you must use **original `c(P)`** or convert back using the formula above.

### 4.2. Example of Reweighting a Path

Suppose a path has three arcs:

```text
s -> a : cost  4
a -> b : cost -6
b -> t : cost  5

Potentials:
pi[s] = 0, pi[a] = 2, pi[b] = -3, pi[t] = 1
```

Reduced cost of each arc:

\[
c_{\pi}(s,a)=4+0-2=2,
\]

\[
c_{\pi}(a,b)=-6+2-(-3)=-1,
\]

\[
c_{\pi}(b,t)=5+(-3)-1=1.
\]

The total reduced cost is `2-1+1=2`, while the original sum is `4-6+5=3`. The telescoping formula gives:

\[
2=3+\pi[s]-\pi[t]=3+0-1.
\]

**This example only illustrates preservation of path ordering.** The arbitrary potentials here produce a negative reduced-cost arc, so they **are not yet valid for Dijkstra**. We need **feasible potentials** in the next section.

## 5. Feasible Potential

A potential `\pi` is called **feasible for the current residual network** if for **every residual arc with positive capacity**:

\[
\boxed{c(a)+\pi[from(a)]-\pi[to(a)]\ge0.}
\]

Written equivalently:

\[
\pi[v]\le\pi[u]+c(u,v)
\]

for every positive residual arc `u\to v`.

This is precisely the system of **shortest-path distance inequalities**. When satisfied, every reduced cost usable in Dijkstra is **nonnegative**.

### 5.1. The Condition Applies Only to Positive Residual Arcs

The residual network always stores both forward and reverse arcs of each original edge, but some arcs have **residual capacity `0`**. Those arcs **cannot be used** in an augmenting path and do not need to guarantee nonnegative reduced cost at that moment.

For example, when `f_e=0`, the reverse arc has residual `0`; its reverse cost may be negative, yet it **is not traversed by Dijkstra**. When an augmentation creates positive residual capacity on a reverse arc, the potential update must ensure that the newly usable arc's reduced cost remains nonnegative.

### 5.2. Why Is Feasible Potential Connected to Negative Cycles?

The sum of differences `\pi[u]-\pi[v]` along a cycle equals `0`. Therefore:

\[
c_{\pi}(C)=c(C)
\]

for every cycle `C`.

If the residual network has a **negative-cost cycle**, the total reduced cost around the cycle remains negative. It is impossible for all reduced costs of arcs on that cycle to be nonnegative. Thus:

\[
\boxed{\text{Negative cycle in residual network}
\implies\text{no global feasible potential exists}.}
\]

Conversely, if a finite residual network has **no negative cycles**, a feasible potential can be constructed using **shortest-path distances from a super-source** with `0`-cost edges to every vertex. Bellman–Ford is one way to compute those distances.

### 5.3. Connecting Potentials to Problem Duality

We can view `\pi[v]` as a **dual variable** associated with the flow conservation constraint at vertex `v`. Reduced cost acts as a measure of marginal cost after adjusting for vertex potentials.

- If a residual arc has negative reduced cost, shifting flow in that direction may signal an opportunity for cost improvement not yet handled by the current potential representation.
- If **every positive residual arc has nonnegative reduced cost**, the residual network has no negative cycles; hence the current flow has **minimum cost for the amount currently sent**.
- Arcs with reduced cost `0` are directions where flow can be changed without increasing potential-adjusted cost, notably occurring when activating reverse arcs of a shortest augmenting path.

One should not oversimplify by saying “all reduced costs must be `0` to be optimal.” Unused residual arcs can certainly have positive reduced costs; we only need **no negative reduced costs on positive residual arcs** to guarantee optimality for the fixed flow value.

## 6. Initializing Potentials with Bellman–Ford

### 6.1. Case Where All Original Costs Are Nonnegative

When initialized with `f=0`, the only positive residual arcs are forward arcs of original edges with positive capacity.

If all original edges have costs `\ge0`, setting:

\[
\boxed{\pi[v]=0\text{ for all }v}
\]

is immediately a feasible potential. No Bellman–Ford initialization is needed.

After the first augmentation, reverse arcs may have negative original costs; however, with proper potential updates, their **reduced costs** remain nonnegative.

### 6.2. If There Are Negative-Cost Original Edges

If we set all `\pi=0`, reduced costs equal original costs; Dijkstra may fail if an arc has negative cost.

A common approach: run **Bellman–Ford from source `s`** on the initial residual network to obtain `dist(s,v)` and set `\pi[v]=dist(s,v)` for reachable vertices. For unreachable vertices, a separate convention and proof are required if you want to maintain nonnegative reduced costs **globally**.

In the sample program, we choose a clearer and stronger approach:

> Add an **imaginary super-source** `q`, connecting `q\to v` with cost `0` to **every vertex** `v`. Run Bellman–Ford from `q` to obtain potentials `\pi[v]`.

There is no need to create an actual super-source vertex or edges in code. We simply initialize:

```text
pi[v] = 0 for all v
repeatedly relax original edges with capacity > 0
```

Because every vertex already has a `0`-cost path from the super-source, every vertex has a finite distance; negative-cost edges can pull vertex potentials below `0`.

### 6.3. Bellman–Ford Invariant

For an initial network containing no negative-cost cycle on positive residual arcs:

\[
\pi[v]\le\pi[u]+c(u,v)
\]

on every positive residual arc, meaning:

\[
c_{\pi}(u,v)\ge0.
\]

Therefore, after initializing potentials, we can invoke Dijkstra for the first flow augmentation.

### 6.4. If Bellman–Ford Detects a Negative Cycle

The demonstration program **rejects** a network that has a negative-cost cycle with positive capacity **at the initial zero-flow state**. This is an **intentional limitation** of the SSP variant using global feasible potentials.

Why not just ignore the negative cycle?

For example, with `s=0,t=3`, suppose there is a negative cycle `1\to2\to1` not lying on any `s\to t` path. If the model allows **circulation** (flow circulating in a loop without changing the `s\to t` flow value), we can push the maximum allowed amount around the negative cycle to lower total cost without changing `|f|`. An algorithm that only adds `s\to t` paths without handling negative cycles can miss the global min-cost solution.

Other techniques exist, such as **cycle canceling** or min-cost circulation variants, to handle the more general problem. This program does not claim to solve that case; it explicitly reports an error.

**Single negative-cost edges are not a reason for rejection.** A DAG can have many negative edges without forming any cycle, and Bellman–Ford can still initialize feasible potentials.

## 7. Dijkstra on the Reweighted Residual Network

Once feasible potentials are available, each time we need an augmenting path from `s` to `t`:

1. Consider only **residual arcs `r(a)>0`**.
2. Compute the arc's reduced cost:

\[
c_{\pi}(a)=c(a)+\pi[from]-\pi[to].
\]

3. Run **Dijkstra** with weights `c_{\pi}(a)\ge0`.
4. Store the **specific parent arc object** `parentArc[v]` for each vertex `v`.
5. If `t` is unreachable, no augmenting path remains.
6. If `t` is reachable, trace back `parentArc` to obtain path `P` with the **minimum original cost** in the current residual network.

### 7.1. Why parentArc Instead of Just parentVertex?

The network may have:

- Multiple parallel original edges in the same direction.
- An original edge in direction `u\to v` and another original edge `v\to u`.
- The reverse residual arc of one edge sharing the same direction as the forward residual arc of another edge.

Storing only `parentVertex[v]` cannot identify which **specific arc** was chosen and which pair's residual capacities need adjustment.

The Java sample stores both `from` in each residual arc and `parentArc[to]`, tracing the exact arc object, exact cost, and exact reverse counterpart.

### 7.2. Dijkstra Must Run Across All Reachable Vertices

In many shortest-path problems, Dijkstra can stop as soon as vertex `t` is popped from the priority queue. However, with the potential update rule in this lesson, we need **distances to all vertices reachable from `s`**, not only `t`.

Therefore, the program **does not stop early at `t`**. It computes the full `dist_{\pi}[v]` array to use in the **global** potential update.

Stopping early and using **unfinalized** distances can break the nonnegative reduced-cost invariant on some residual arcs, making the next Dijkstra pass invalid.

## 8. Updating Potentials After Dijkstra

Let `d[v]` be the shortest distance from `s` to `v` using the **current reduced costs** in the residual network, for reachable vertices.

For reachable vertices, the core update is:

\[
\boxed{\pi_{\mathrm{new}}[v]
=\pi_{\mathrm{old}}[v]+d[v].}
\]

Under convention `c_{\pi}=c+\pi[u]-\pi[v]`, **adding** `d[v]` has the right sign.

### 8.1. Proof That New Reduced Costs Are Nonnegative on Reachable Arcs

For a positive residual arc `u\to v` where both endpoints are reachable from `s`, the shortest-path property gives:

\[
d[v]\le d[u]+c_{\pi_{\mathrm{old}}}(u,v).
\]

Hence:

\[
\begin{aligned}
c_{\pi_{\mathrm{new}}}(u,v)
&=c_{\pi_{\mathrm{old}}}(u,v)+d[u]-d[v]\\
&\ge0.
\end{aligned}
\]

Thus, after adding Dijkstra distances, reduced costs on arcs usable within the reachable region remain nonnegative.

### 8.2. Unreachable Vertices: An Implementation Trap

A common implementation only updates:

```text
if dist[v] is finite:
    pi[v] += dist[v]
```

This suffices in certain proofs and designs that **only require nonnegative reduced costs in the region reachable from s**. However, it does not automatically guarantee that all positive residual arcs across the **entire graph** have nonnegative reduced costs, especially arcs going from the unreachable region into the reachable region.

To preserve a **global** invariant, the code in this lesson uses a uniform rule:

Let:

\[
M=\max_{\{v:d[v]\text{ finite}\}}d[v].
\]

Since reduced costs are nonnegative and `d[s]=0`, we have `M\ge0`. Update:

\[
\boxed{
\pi_{\mathrm{new}}[v]=
\begin{cases}
\pi_{\mathrm{old}}[v]+d[v],
&v\text{ reachable},\\
\pi_{\mathrm{old}}[v]+M,
&v\text{ unreachable}.
\end{cases}
}
\]

### 8.3. Why Updating Unreachable Vertices Preserves Global Feasibility

Consider a positive residual arc `u\to v`. There are four cases:

1. **Both `u,v` reachable:** by Dijkstra's triangle inequality, the new reduced cost is nonnegative.
2. **Both `u,v` unreachable:** both potentials increase by `M`, so the reduced cost **is unchanged**.
3. **`u` unreachable, `v` reachable:** the new reduced cost equals the old reduced cost plus `M-d[v]\ge0`. Since both terms are nonnegative, it remains valid.
4. **`u` reachable, `v` unreachable:** **no such positive residual arc can exist**. If it did, reaching `u` from the source and crossing that arc would reach `v`, contradicting that `v` is unreachable.

Therefore, after updating with rule `M`, **all residual arcs currently having positive capacity** still have nonnegative reduced costs.

### 8.4. What About Reverse Arcs Activated After Augmentation?

An augmenting path `P` found by Dijkstra consists of arcs currently having positive residual capacity. For each arc `u\to v` lying on the **shortest path** according to the parent tree:

\[
d[v]=d[u]+c_{\pi_{\mathrm{old}}}(u,v).
\]

After updating potentials:

\[
c_{\pi_{\mathrm{new}}}(u,v)
=c_{\pi_{\mathrm{old}}}(u,v)+d[u]-d[v]=0.
\]

When we augment flow, this arc's residual capacity decreases and its **reverse arc's** capacity increases. Because the two reduced costs of a pair are negatives of each other, the **newly activated reverse arc also has reduced cost `0`**.

This is why creating reverse arcs with **negative original costs** does not break Dijkstra: what Dijkstra sees on the next iteration is a **nonnegative reduced cost**, not the original cost.

### 8.5. Correct Order of Operations in One Augmentation

```text
1. Run Dijkstra on current residual network using reduced costs.
2. If sink unreachable: terminate.
3. Extract parent path, bottleneck, and original total path cost.
4. Update potentials using all Dijkstra distances.
5. Subtract delta from residual capacities of path arcs.
6. Add delta to residual capacities of reverse arcs.
7. flow += delta
8. totalCost += delta * originalPathCost
```

Some steps can be reordered if equivalence is proven, but you must never use **stale Dijkstra distances** after mutating the residual network or compute solution cost from reduced costs while forgetting to adjust for potentials.

## 9. An Example with a Negative Edge Requiring Flow Undo

Consider a four-vertex network `s=0`, `a=1`, `b=2`, `t=3`, where each edge has capacity `1`:

| ID | Original edge | Capacity | Unit cost |
|---:|---|---:|---:|
| 0 | `0\to1` | 1 | 0 |
| 1 | `0\to2` | 1 | 0 |
| 2 | `1\to2` | 1 | -2 |
| 3 | `1\to3` | 1 | 0 |
| 4 | `2\to3` | 1 | 0 |

The network allows sending **2 units** in total, as there are two edges leaving the source and two entering the sink, each of capacity `1`.

### 9.1. Initial Potentials via Bellman–Ford

Initialize super-source distances to `0` at all vertices, then relax the negative-cost edge `1\to2`:

```text
pi[0]=0, pi[1]=0, pi[2]=-2, pi[3]=-2.
```

The value `pi[3]=-2` comes from path `1\to2\to3` after the imaginary super-source connects with cost `0` to `1`.

Reduced costs of original edges currently having residual capacity:

| ID | Original cost | Reduced cost |
|---:|---:|---:|
| 0: `0→1` | 0 | `0+0-0=0` |
| 1: `0→2` | 0 | `0+0-(-2)=2` |
| 2: `1→2` | -2 | `-2+0-(-2)=0` |
| 3: `1→3` | 0 | `0+0-(-2)=2` |
| 4: `2→3` | 0 | `0+(-2)-(-2)=0` |

All reduced costs are **nonnegative**, so Dijkstra is valid.

### 9.2. First Augmenting Path: Negative Cost

Dijkstra finds:

\[
P_1=0\to1\to2\to3,
\]

with total reduced cost `0`, yet **total original cost**:

\[
c(P_1)=0+(-2)+0=-2.
\]

By the reweighting formula:

\[
c(P_1)=c_{\pi}(P_1)-\pi[0]+\pi[3]
=0-0-2=-2.
\]

Bottleneck `\Delta_1=1`, so:

\[
flow=1,\qquad totalCost=-2.
\]

Edge ID 2 `1\to2` becomes saturated and creates **reverse residual arc `2\to1` with original cost `+2`**.

### 9.3. Second Augmenting Path: Using a Reverse Edge

After the first step, to augment further, the remaining feasible residual path is:

\[
P_2=0\to2\to1\to3,
\]

where step **`2\to1` is the reverse residual arc of ID 2**, with original cost `+2`.

Total original cost:

\[
c(P_2)=0+(+2)+0=+2.
\]

Augmenting by `\Delta_2=1`:

\[
flow=2,\qquad totalCost=-2+2=0.
\]

Final flows on original edges are:

```text
ID 0 (0->1): 1
ID 1 (0->2): 1
ID 2 (1->2): 0   <- undone
ID 3 (1->3): 1
ID 4 (2->3): 1

Total flow value = 2
Total original cost = 0
```

Effectively, the two final flow units travel along:

```text
0 -> 1 -> 3 : 1 unit, cost 0
0 -> 2 -> 3 : 1 unit, cost 0
```

It is impossible to keep the `-2` path and still send the second unit, because `1\to2` consumes distribution capacity across the two branches. The reverse arc allows **reversing part of an earlier choice** to maximize flow value.

### 9.4. Potentials After the Second Augmentation

After the first step, potentials are still `[0,0,-2,-2]`. In the second Dijkstra pass, reduced-cost distances from the source are:

```text
d[0]=0, d[2]=2, d[1]=2, d[3]=4.
```

Updating gives:

\[
\pi_{\mathrm{new}}=[0,2,0,2].
\]

Reverse arc `2\to1` used in the augmenting path has reduced cost `0` under the new potentials. All remaining positive residual arcs continue to have nonnegative reduced costs.

### 9.5. Why Can Total Cost Increase When Increasing Flow Value?

The optimal cost function by flow amount `F` is not necessarily decreasing in `F`. Example:

| Amount sent | Minimum cost for that exact amount |
|---:|---:|
| 0 | 0 |
| 1 | -2 |
| 2 | 0 |

The second augmenting path has marginal cost `+2`. Thus, to reach max flow `2`, we must accept total cost increasing from `-2` to `0`. Do not confuse the **min-cost max-flow** objective with “stopping when an augmenting path has positive cost” — doing so can yield a cheap flow that is **not yet maximum**.

## 10. Fixed-Flow Optimality Invariant and Proof of the SSP Algorithm

### 10.1. Residual Network Invariants

After every augmentation:

1. Original flow is valid: `0\le f_e\le cap_e`.
2. Flow conservation holds at every intermediate vertex.
3. Each edge's residual pair has `r_{\rm forward}=cap_e-f_e` and `r_{\rm reverse}=f_e`.
4. Each arc's reverse cost is the negation of its forward cost; reduced costs of the pair are also negatives of each other.
5. Feasible potentials: every positive residual arc satisfies `c_{\pi}\ge0`.
6. Among flows with the **same sent value**, the current flow has the **minimum cost**.

Invariant (6) is stronger than mere feasibility and is the central goal of min-cost flow.

### 10.2. Base Case at Zero Flow

This lesson assumes the **initial network has no negative-cost cycle with positive capacity**, so the `0` flow with cost `0` is optimal among all value-`0` flows. If a negative-cost circulation existed, a value-`0` flow could achieve negative total cost by circulating around it; hence the “no negative cycles” assumption is essential.

Bellman–Ford from the super-source finds a feasible potential. There are no residual arcs with negative reduced cost, establishing the initial invariant.

### 10.3. Shortest-Path Augmentation Step

Suppose the current flow is optimal for value `F` and we want to increase it by `\Delta`. The residual network represents all valid flow modifications, including sending more on original edges and undoing flow on reverse arcs.

Dijkstra by reduced cost finds an `s\to t` path with **minimum original cost** (since intermediate potential differences cancel). We augment by `\Delta` equal to the bottleneck, or less if nearing the required flow limit.

Updating potentials with Dijkstra distances keeps all positive residual reduced costs nonnegative; newly activated reverse arcs along the shortest path get reduced cost `0`. Therefore, the residual network after augmentation has **no negative-cost cycles**.

A standard theorem on min-cost flow states:

\[
\boxed{
f\text{ is optimal for a fixed flow value}
\iff
\text{the residual network of }f
\text{ contains no negative-cost cycle}.
}
\]

**Direction ⇒:** if there is a negative cycle with positive residual capacity, pushing a positive amount around the cycle leaves the flow value unchanged while reducing cost, contradicting optimality.

**Direction ⇐:** suppose there is a cheaper flow `g` of the same value. The difference `g-f` represents a **circulation in the residual network** of `f`, which can be decomposed into directed cycles with nonnegative amounts. If the total cost difference is negative, at least one cycle in the decomposition must have negative cost, a contradiction.

By maintaining feasible potentials, the residual network after each augmentation contains no negative cycles, so the new flow is optimal for value `F+\Delta`.

### 10.4. Terminating When No Residual Path Remains

If no `s\to t` augmenting path remains in the residual network, by the **max-flow/min-cut theorem**, the current value is a **max flow**.

Combining both facts:

- No augmenting path left ⇒ **maximum value**.
- No negative-cost cycle ⇒ **minimum cost among flows of that value**.

Therefore, the final solution is a **min-cost maximum-flow**.

If termination occurs solely because `limit=F` was reached, we have a **min-cost flow for exact value `F`** provided the full amount was sent, but we must not claim it is a max flow without verifying that no residual path remains.

## 11. Complete Java 17+ Code: Dijkstra, Potentials, and Reverse Edges

The program below implements a **successive shortest augmenting path variant with global feasible potentials**:

- Each original edge has **its own forward/reverse Arc pair**, supporting parallel edges, true opposing edges, and self-loops.
- Input capacities are `long\ge0`; input unit costs are signed `long`.
- Uses **`BigInteger`** for residual capacities, potentials, distances, bottleneck, path cost, and total cost. This avoids overflow when total flow exceeds `Long.MAX_VALUE` or when negating a cost of `Long.MIN_VALUE`.
- Bellman–Ford starting with all `\pi[v]=0` is equivalent to a super-source connected to all vertices with cost `0`; rejects initial negative-cost cycles.
- Dijkstra uses `c_{\pi}\ge0` and computes distances to **all reachable vertices**, without stopping early at the sink.
- Updates `\pi[v]` by `d[v]` for reachable vertices and `M=\max d[v]` for unreachable vertices, maintaining **global** feasible potentials.
- When augmenting, records path history with markers **F** (forward) and **R** (reverse), original edge ID, and original unit cost of the path.
- After each augmentation, checks nonnegative reduced costs; at the end of the algorithm, verifies capacities, conservation, and total cost recomputed from original edges.
- When no augmenting path remains, extracts a min-cut from the reachable source set and checks `flow=cutCapacity`. When stopping early at `limit`, it does **not** falsely claim maximality.
- Includes a brute-force oracle on small networks to cross-check both **flow value** and **minimum cost**.

**Contract:** `n\ge2`, `s,t` valid and distinct; capacities nonnegative; total cost not bounded by `long`. If the input contains a negative-cost cycle with positive capacity, the solver **throws an exception** to avoid incorrectly solving cases that require cycle canceling. `limit=null` means find min-cost max-flow; `limit=F\ge0` means send at most `F` units, prioritizing reaching the largest flow within the limit and then optimizing cost.

Filename **`MinCostFlowPotentialsDemo.java`**:

```java
import java.math.BigInteger;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.PriorityQueue;
import java.util.Random;

public final class MinCostFlowPotentialsDemo {
    private MinCostFlowPotentialsDemo() {
    }

    public record InputEdge(
            int from, int to, long capacity, long unitCost) {
    }

    public record Step(
            int from, int to, int edgeId, boolean reverse) {
    }

    public record Augment(
            BigInteger delta,
            BigInteger pathUnitCost,
            List<Step> path) {
        public Augment {
            path = List.copyOf(path);
        }
    }

    public record Result(
            BigInteger flow,
            BigInteger totalCost,
            List<BigInteger> edgeFlows,
            List<Augment> history,
            List<BigInteger> finalPotential,
            boolean maximal,
            List<Integer> sourceSide,
            BigInteger cutCapacity) {
        public Result {
            edgeFlows = List.copyOf(edgeFlows);
            history = List.copyOf(history);
            finalPotential = List.copyOf(finalPotential);
            sourceSide = List.copyOf(sourceSide);
        }
    }

    private static final class Arc {
        final int from;
        final int to;
        final int edgeId;
        final boolean original;
        final BigInteger cost;
        BigInteger residual;
        Arc reverse;

        Arc(int from, int to, int edgeId,
                boolean original,
                BigInteger residual, BigInteger cost) {
            this.from = from;
            this.to = to;
            this.edgeId = edgeId;
            this.original = original;
            this.residual = residual;
            this.cost = cost;
        }
    }

    private record State(int vertex, BigInteger distance) {
    }

    private record Search(BigInteger[] dist, Arc[] parent) {
    }

    private static void validate(
            int n, List<InputEdge> input,
            int s, int t, BigInteger limit) {
        Objects.requireNonNull(input, "input");
        if (n < 2 || s < 0 || s >= n
                || t < 0 || t >= n || s == t) {
            throw new IllegalArgumentException(
                "invalid source, sink or vertex count"
            );
        }
        if (limit != null && limit.signum() < 0) {
            throw new IllegalArgumentException(
                "flow limit must be nonnegative"
            );
        }
        for (InputEdge e : input) {
            Objects.requireNonNull(e, "input edge");
            if (e.from() < 0 || e.from() >= n
                    || e.to() < 0 || e.to() >= n
                    || e.capacity() < 0) {
                throw new IllegalArgumentException(
                    "invalid edge endpoint or capacity"
                );
            }
        }
    }

    // Equivalent to Bellman-Ford from super-source q
    // with 0-cost edges q->v to every vertex.
    private static BigInteger[] initialPotential(
            int n, List<Arc> originals) {
        BigInteger[] pi = new BigInteger[n];
        Arrays.fill(pi, BigInteger.ZERO);

        for (int pass = 0; pass < n; pass++) {
            boolean changed = false;

            for (Arc a : originals) {
                if (a.residual.signum() == 0) {
                    continue;
                }
                BigInteger candidate =
                    pi[a.from].add(a.cost);

                if (candidate.compareTo(pi[a.to]) < 0) {
                    pi[a.to] = candidate;
                    changed = true;
                }
            }

            if (!changed) {
                return pi;
            }
            if (pass == n - 1) {
                throw new IllegalArgumentException(
                    "negative-cost cycle in initial network"
                );
            }
        }
        return pi;
    }

    private static BigInteger reducedCost(
            Arc a, BigInteger[] pi) {
        return a.cost
            .add(pi[a.from])
            .subtract(pi[a.to]);
    }

    // Ensure every positive residual arc has reduced cost >= 0.
    private static void assertFeasiblePotential(
            List<List<Arc>> graph, BigInteger[] pi) {
        for (List<Arc> arcs : graph) {
            for (Arc a : arcs) {
                if (a.residual.signum() > 0
                        && reducedCost(a, pi).signum() < 0) {
                    throw new IllegalStateException(
                        "negative reduced cost on usable arc"
                    );
                }
            }
        }
    }

    private static Search dijkstra(
            List<List<Arc>> graph, int source,
            BigInteger[] pi) {
        int n = graph.size();
        BigInteger[] dist = new BigInteger[n];
        Arc[] parent = new Arc[n];

        Comparator<State> byDistance = (a, b) -> {
            int cmp =
                a.distance().compareTo(b.distance());
            return cmp != 0
                ? cmp
                : Integer.compare(a.vertex(), b.vertex());
        };

        PriorityQueue<State> pq =
            new PriorityQueue<>(byDistance);
        dist[source] = BigInteger.ZERO;
        pq.add(new State(source, BigInteger.ZERO));

        // Do not stop early at sink: need every finite dist[v].
        while (!pq.isEmpty()) {
            State current = pq.poll();
            int u = current.vertex();

            if (!current.distance().equals(dist[u])) {
                continue;
            }

            for (Arc a : graph.get(u)) {
                if (a.residual.signum() <= 0) {
                    continue;
                }
                BigInteger w = reducedCost(a, pi);
                if (w.signum() < 0) {
                    throw new IllegalStateException(
                        "Dijkstra requires nonnegative weights"
                    );
                }

                BigInteger candidate = dist[u].add(w);
                if (dist[a.to] == null
                        || candidate.compareTo(
                            dist[a.to]) < 0) {
                    dist[a.to] = candidate;
                    parent[a.to] = a;
                    pq.add(new State(a.to, candidate));
                }
            }
        }
        return new Search(dist, parent);
    }

    private static boolean[] reachable(
            List<List<Arc>> graph, int source) {
        boolean[] seen = new boolean[graph.size()];
        ArrayDeque<Integer> q = new ArrayDeque<>();
        seen[source] = true;
        q.addLast(source);

        while (!q.isEmpty()) {
            int u = q.removeFirst();
            for (Arc a : graph.get(u)) {
                if (a.residual.signum() > 0
                        && !seen[a.to]) {
                    seen[a.to] = true;
                    q.addLast(a.to);
                }
            }
        }
        return seen;
    }

    public static Result solve(
            int n, List<InputEdge> input,
            int s, int t, BigInteger limit) {
        validate(n, input, s, t, limit);

        List<List<Arc>> graph = new ArrayList<>();
        for (int u = 0; u < n; u++) {
            graph.add(new ArrayList<>());
        }

        List<Arc> originals = new ArrayList<>();
        for (int id = 0; id < input.size(); id++) {
            InputEdge e = input.get(id);
            BigInteger cost =
                BigInteger.valueOf(e.unitCost());

            Arc forward = new Arc(
                e.from(), e.to(), id, true,
                BigInteger.valueOf(e.capacity()), cost
            );
            Arc backward = new Arc(
                e.to(), e.from(), id, false,
                BigInteger.ZERO, cost.negate()
            );

            forward.reverse = backward;
            backward.reverse = forward;
            graph.get(e.from()).add(forward);
            graph.get(e.to()).add(backward);
            originals.add(forward);
        }

        BigInteger[] pi = initialPotential(
            n, originals
        );
        assertFeasiblePotential(graph, pi);

        BigInteger flow = BigInteger.ZERO;
        BigInteger totalCost = BigInteger.ZERO;
        List<Augment> history = new ArrayList<>();
        boolean maximal = false;

        while (limit == null
                || flow.compareTo(limit) < 0) {
            Search search = dijkstra(graph, s, pi);

            if (search.dist()[t] == null) {
                maximal = true;
                break;
            }

            BigInteger delta = null;
            BigInteger pathUnitCost = BigInteger.ZERO;
            List<Step> reverseOrder = new ArrayList<>();

            for (int v = t; v != s; ) {
                Arc a = search.parent()[v];
                if (a == null) {
                    throw new IllegalStateException(
                        "missing parent arc"
                    );
                }

                if (delta == null
                        || a.residual.compareTo(delta) < 0) {
                    delta = a.residual;
                }
                pathUnitCost =
                    pathUnitCost.add(a.cost);
                reverseOrder.add(new Step(
                    a.from, a.to, a.edgeId, !a.original
                ));
                v = a.from;
            }

            if (delta == null || delta.signum() <= 0) {
                throw new IllegalStateException(
                    "invalid bottleneck"
                );
            }
            if (limit != null) {
                BigInteger remaining = limit.subtract(flow);
                if (remaining.compareTo(delta) < 0) {
                    delta = remaining;
                }
            }

            // Verify telescoping rule before updating potentials.
            BigInteger fromReduced =
                search.dist()[t]
                    .subtract(pi[s]).add(pi[t]);
            if (!pathUnitCost.equals(fromReduced)) {
                throw new IllegalStateException(
                    "wrong reduced-cost conversion"
                );
            }

            // Global update: add M to unreachable vertices.
            BigInteger maxDistance = BigInteger.ZERO;
            for (BigInteger d : search.dist()) {
                if (d != null
                        && d.compareTo(maxDistance) > 0) {
                    maxDistance = d;
                }
            }

            for (int v = 0; v < n; v++) {
                BigInteger shift = search.dist()[v] != null
                    ? search.dist()[v] : maxDistance;
                pi[v] = pi[v].add(shift);
            }

            Collections.reverse(reverseOrder);
            for (int v = t; v != s; ) {
                Arc a = search.parent()[v];
                a.residual = a.residual.subtract(delta);
                a.reverse.residual =
                    a.reverse.residual.add(delta);
                v = a.from;
            }

            flow = flow.add(delta);
            totalCost = totalCost.add(
                delta.multiply(pathUnitCost)
            );
            history.add(new Augment(
                delta, pathUnitCost, reverseOrder
            ));

            assertFeasiblePotential(graph, pi);
        }

        List<BigInteger> edgeFlows = new ArrayList<>();
        BigInteger[] net = new BigInteger[n];
        Arrays.fill(net, BigInteger.ZERO);
        BigInteger recomputedCost = BigInteger.ZERO;

        for (int id = 0; id < input.size(); id++) {
            InputEdge e = input.get(id);
            Arc a = originals.get(id);
            BigInteger f = a.reverse.residual;
            BigInteger cap =
                BigInteger.valueOf(e.capacity());

            if (f.signum() < 0 || f.compareTo(cap) > 0) {
                throw new IllegalStateException(
                    "capacity invariant violated"
                );
            }
            edgeFlows.add(f);
            net[e.from()] = net[e.from()].add(f);
            net[e.to()] = net[e.to()].subtract(f);

            recomputedCost = recomputedCost.add(
                f.multiply(BigInteger.valueOf(e.unitCost()))
            );
        }

        for (int v = 0; v < n; v++) {
            BigInteger expected = v == s
                ? flow
                : v == t ? flow.negate() : BigInteger.ZERO;
            if (!net[v].equals(expected)) {
                throw new IllegalStateException(
                    "flow conservation violated"
                );
            }
        }
        if (!recomputedCost.equals(totalCost)) {
            throw new IllegalStateException(
                "total cost does not match original edges"
            );
        }

        List<Integer> sourceSide = new ArrayList<>();
        BigInteger cutCapacity = null;

        if (maximal) {
            boolean[] seen = reachable(graph, s);
            if (seen[t]) {
                throw new IllegalStateException(
                    "sink still reachable"
                );
            }

            cutCapacity = BigInteger.ZERO;
            for (int v = 0; v < n; v++) {
                if (seen[v]) {
                    sourceSide.add(v);
                }
            }
            for (InputEdge e : input) {
                if (seen[e.from()] && !seen[e.to()]) {
                    cutCapacity = cutCapacity.add(
                        BigInteger.valueOf(e.capacity())
                    );
                }
            }
            if (!flow.equals(cutCapacity)) {
                throw new IllegalStateException(
                    "max-flow/min-cut mismatch"
                );
            }
        }

        return new Result(
            flow, totalCost, edgeFlows, history,
            Arrays.asList(pi.clone()),
            maximal, sourceSide, cutCapacity
        );
    }

    private static String pathText(List<Step> path) {
        List<String> parts = new ArrayList<>();
        for (Step step : path) {
            parts.add(
                step.from() + "->" + step.to()
                + "[" + (step.reverse() ? "R" : "F")
                + step.edgeId() + "]"
            );
        }
        return String.join(" ", parts);
    }

    // Independent oracle for tiny inputs: enumerate all
    // integer flow assignments on physical edges.
    private static void enumerate(
            int id, List<InputEdge> edges,
            long[] net, long cost,
            int s, int t, Map<Long, Long> best) {
        if (id == edges.size()) {
            long value = net[s];
            if (value < 0 || net[t] != -value) {
                return;
            }
            for (int v = 0; v < net.length; v++) {
                if (v != s && v != t && net[v] != 0) {
                    return;
                }
            }
            best.merge(value, cost, Math::min);
            return;
        }

        InputEdge e = edges.get(id);
        for (int f = 0; f <= e.capacity(); f++) {
            net[e.from()] += f;
            net[e.to()] -= f;

            enumerate(
                id + 1, edges, net,
                cost + f * e.unitCost(), s, t, best
            );

            net[e.from()] -= f;
            net[e.to()] += f;
        }
    }

    private static Map<Long, Long> bruteCosts(
            int n, List<InputEdge> edges, int s, int t) {
        if (edges.size() > 8) {
            throw new IllegalArgumentException(
                "brute force: at most 8 edges"
            );
        }
        for (InputEdge e : edges) {
            if (e.capacity() > 2) {
                throw new IllegalArgumentException(
                    "brute force: capacity <= 2"
                );
            }
        }
        Map<Long, Long> best = new HashMap<>();
        enumerate(
            0, edges, new long[n], 0L, s, t, best
        );
        return best;
    }

    public static void main(String[] args) {
        List<InputEdge> main = List.of(
            new InputEdge(0, 1, 1, 0),  // ID 0
            new InputEdge(0, 2, 1, 0),  // ID 1
            new InputEdge(1, 2, 1, -2), // ID 2
            new InputEdge(1, 3, 1, 0),  // ID 3
            new InputEdge(2, 3, 1, 0)   // ID 4
        );

        Result full = solve(4, main, 0, 3, null);
        System.out.println(
            "Main: flow=" + full.flow()
            + " cost=" + full.totalCost()
            + " maximal=" + full.maximal()
        );
        for (int i = 0; i < full.history().size(); i++) {
            Augment a = full.history().get(i);
            System.out.println(
                "Augment " + (i + 1)
                + ": delta=" + a.delta()
                + " pathCost=" + a.pathUnitCost()
                + " path=" + pathText(a.path())
            );
        }
        System.out.println(
            "Main edge flows: " + full.edgeFlows()
        );
        System.out.println(
            "Main final potential: " + full.finalPotential()
        );
        System.out.println(
            "Main min-cut side: " + full.sourceSide()
        );
        System.out.println(
            "Main min-cut capacity: " + full.cutCapacity()
        );

        Result one = solve(
            4, main, 0, 3, BigInteger.ONE
        );
        System.out.println(
            "Limit 1: flow=" + one.flow()
            + " cost=" + one.totalCost()
        );

        Result needThree = solve(
            4, main, 0, 3, BigInteger.valueOf(3)
        );
        System.out.println(
            "Demand 3: flow=" + needThree.flow()
            + " cost=" + needThree.totalCost()
            + " complete=" + needThree.flow().equals(
                BigInteger.valueOf(3)
            )
        );

        List<InputEdge> mixed = List.of(
            new InputEdge(0, 1, 2, 5),
            new InputEdge(0, 1, 1, -1),
            new InputEdge(1, 2, 3, 2),
            new InputEdge(2, 1, 4, 7),
            new InputEdge(1, 1, 1, 0)
        );
        Result mixedResult = solve(3, mixed, 0, 2, null);
        System.out.println(
            "Mixed: flow=" + mixedResult.flow()
            + " cost=" + mixedResult.totalCost()
        );
        System.out.println(
            "Mixed edge flows: " + mixedResult.edgeFlows()
        );

        List<InputEdge> huge = List.of(
            new InputEdge(0, 1, Long.MAX_VALUE, -3),
            new InputEdge(0, 1, Long.MAX_VALUE, -3)
        );
        Result big = solve(2, huge, 0, 1, null);
        System.out.println(
            "Huge: flow=" + big.flow()
            + " cost=" + big.totalCost()
        );

        Result empty = solve(
            3, List.of(), 0, 2, null
        );
        System.out.println(
            "Empty: flow=" + empty.flow()
            + " cost=" + empty.totalCost()
            + " maximal=" + empty.maximal()
        );

        boolean cycleRejected = false;
        try {
            solve(3, List.of(
                new InputEdge(0, 1, 1, -4),
                new InputEdge(1, 0, 1, 1)
            ), 0, 2, null);
        } catch (IllegalArgumentException expected) {
            cycleRejected = true;
        }
        System.out.println(
            "Negative cycle rejected: " + cycleRejected
        );

        boolean capacityRejected = false;
        try {
            solve(2, List.of(
                new InputEdge(0, 1, -1, 0)
            ), 0, 1, null);
        } catch (IllegalArgumentException expected) {
            capacityRejected = true;
        }
        System.out.println(
            "Invalid capacity rejected: " + capacityRejected
        );

        // 280 small networks: DAGs with negative costs and general networks
        // with potentials guaranteeing no negative cycles.
        Random random = new Random(339L);
        int checked = 0;

        for (int trial = 0; trial < 280; trial++) {
            int n = 2 + random.nextInt(4);
            int m = random.nextInt(8);
            int[] presetPotential = new int[n];
            for (int v = 0; v < n; v++) {
                presetPotential[v] =
                    random.nextInt(9) - 4;
            }

            List<InputEdge> edges = new ArrayList<>();
            for (int id = 0; id < m; id++) {
                int u, v;
                long cost;
                if (trial % 3 == 0) {
                    // DAG: can have arbitrary negative costs.
                    u = random.nextInt(n - 1);
                    v = u + 1 + random.nextInt(n - u - 1);
                    cost = random.nextInt(11) - 5L;
                } else if (trial % 3 == 1) {
                    u = random.nextInt(n);
                    v = random.nextInt(n);
                    cost = random.nextInt(7);
                } else {
                    u = random.nextInt(n);
                    v = random.nextInt(n);
                    long nonnegative = random.nextInt(7);
                    cost = nonnegative
                        + presetPotential[v]
                        - presetPotential[u];
                    // Cycle cost sum equals sum of
                    // 'nonnegative', so no negative cycle.
                }

                long cap = random.nextInt(3);
                edges.add(new InputEdge(u, v, cap, cost));
            }

            Map<Long, Long> oracle =
                bruteCosts(n, edges, 0, n - 1);
            long bestFlow =
                Collections.max(oracle.keySet());

            Result got = solve(
                n, edges, 0, n - 1, null
            );
            if (!got.flow().equals(
                        BigInteger.valueOf(bestFlow))
                    || !got.totalCost().equals(
                        BigInteger.valueOf(
                            oracle.get(bestFlow)))
                    || !got.maximal()) {
                throw new AssertionError(
                    "max flow/min cost mismatch trial=" + trial
                );
            }

            for (int requested = 0; requested <= 3;
                    requested++) {
                long want = Math.min(bestFlow, requested);
                Result limited = solve(
                    n, edges, 0, n - 1,
                    BigInteger.valueOf(requested)
                );
                if (!limited.flow().equals(
                            BigInteger.valueOf(want))
                        || !limited.totalCost().equals(
                            BigInteger.valueOf(
                                oracle.get(want)))) {
                    throw new AssertionError(
                        "limited min-cost mismatch trial="
                        + trial + ", limit=" + requested
                    );
                }
            }
            checked++;
        }
        System.out.println(
            "Random exhaustive checks: " + checked
        );
    }
}
```

Compile and run with **JDK 17+**:

```bash
javac -encoding UTF-8 MinCostFlowPotentialsDemo.java
java MinCostFlowPotentialsDemo
```

**Expected standard output** with the code and edge ordering shown above:

```text
Main: flow=2 cost=0 maximal=true
Augment 1: delta=1 pathCost=-2 path=0->1[F0] 1->2[F2] 2->3[F4]
Augment 2: delta=1 pathCost=2 path=0->2[F1] 2->1[R2] 1->3[F3]
Main edge flows: [1, 1, 0, 1, 1]
Main final potential: [0, 2, 0, 2]
Main min-cut side: [0]
Main min-cut capacity: 2
Limit 1: flow=1 cost=-2
Demand 3: flow=2 cost=0 complete=false
Mixed: flow=3 cost=15
Mixed edge flows: [2, 1, 3, 0, 0]
Huge: flow=18446744073709551614 cost=-55340232221128654842
Empty: flow=0 cost=0 maximal=true
Negative cycle rejected: true
Invalid capacity rejected: true
Random exhaustive checks: 280
```

### 11.1. Why Does Main Have Cost 0 Even Though the First Path Costs -2?

Because with `limit=null`, the objective is **max flow first**, not stopping at the cheapest flow of `1`. Achieving flow `2` requires adjusting the first path choice. Reverse residual arc `2\to1` undoes ID 2, increasing cost by `2`. Total `-2+2=0` is the minimum among maximum flows of value `2`.

### 11.2. Meaning of the F/R Notation

```text
1->2[F2]  : uses the forward residual arc of original edge ID 2.
2->1[R2]  : uses the reverse residual arc of that same ID 2.
```

The two steps occur in **two different augmentations**. `R2` reduces the original flow on ID 2, without creating a new physical edge in the input network.

### 11.3. Why Is finalPotential Printed as [0,2,0,2]?

When Dijkstra first finds the negative-cost path, Bellman–Ford has reweighted costs so positive residual arcs have reduced weights `\ge0`. After the first augmentation, reduced distances to vertices needed for the second path change. Adding the distances from the second pass produces potentials `[0,2,0,2]`.

Potentials do not need to “look like original costs.” A potential is just a reweighting offset; every `s\to t` path receives the **same difference `\pi[s]-\pi[t]`**, and the solution still has its cost evaluated on original costs.

### 11.4. Why Does the Code Check pathUnitCost?

The code sums the **original costs** of the Arcs on the augmenting path:

```java
pathUnitCost = pathUnitCost.add(a.cost);
```

At the same time, from Dijkstra's reduced distance:

```java
fromReduced = dist[t] - pi[s] + pi[t];
```

The two values must be equal by potential telescoping. If they differ, there is very likely a sign error on reverse edges or a sign error in the potential update.

### 11.5. Why Are Huge Numbers Still Exact?

In the `huge` test case there are two parallel edges from `0` to `1`, each with capacity `Long.MAX_VALUE` and cost `-3`. The max flow value is:

\[
2\cdot 9223372036854775807
=18446744073709551614.
\]

The total original cost is:

\[
-3\cdot18446744073709551614
=-55340232221128654842.
\]

Both exceed the signed `long` range. The code uses `BigInteger` for flow values and costs, so no overflow occurs.

In addition, if an original cost is `Long.MIN_VALUE`, the reverse arc has cost `-Long.MIN_VALUE`, which also exceeds `Long.MAX_VALUE`. The code calls `BigInteger.valueOf(cost).negate()` instead of `-cost` on `long`.

### 11.6. Why Not Use Reduced Cost to Accumulate totalCost?

A reweighted path has total:

\[
c_{\pi}(P)=c(P)+\pi[s]-\pi[t].
\]

If you add `c_{\pi}(P)` directly into totalCost, the result is usually wrong because potentials change between augmentations. The code multiplies **original `pathUnitCost`** by `\Delta`, then cross-checks the final total against:

\[
\sum_e f_e\,cost_e.
\]

This is a very useful QA step for any min-cost flow implementation.

### 11.7. Meaning of maximal and Flow Limits

- `maximal=true`: the residual path search confirmed **no `s\to t` path remains**, so a min-cut certificate exists.
- `maximal=false`: the program may have stopped only because `limit` was reached. You must not infer that total flow is already maximum.
- `Demand 3: flow=2 ... complete=false`: the network can only send at most `2`, so it cannot meet an exact demand of `3`.

## 12. Negative Costs, Negative Cycles, and Algorithm Scope

### 12.1. Having Negative-Cost Arcs Is Completely Normal

An original edge with cost `-2` in a DAG can be a cheap option. After Bellman–Ford initializes potentials, its reduced cost can be `0`. Dijkstra runs on nonnegative reduced costs, so it handles negative edges accurately without dropping edges.

What must be avoided is **running Dijkstra directly on negative original costs**, and assuming the result is always right.

### 12.2. Negative Cycles and Min-Cost Circulation

A residual cycle with **negative total cost** means you can push a positive amount around that cycle and decrease total cost **without changing the flow value**. Therefore, for a current flow to be optimal for its present value, the residual network must contain no negative cycles.

Example:

```text
0 -> 1 : cap 1, cost -4
1 -> 0 : cap 1, cost +1

Cycle 0->1->0 has total cost -3.
```

You can send one unit around the cycle and decrease total cost by `3` without changing net flow at the source/sink. Searching only for `s\to t` paths is insufficient to capture this modification.

The program **rejects** initial inputs containing a negative-cost cycle with positive capacity. This is a transparent scope boundary, not a claim that every min-cost flow instance with negative cycles has “no solution.”

**Important:** unlike shortest walk with negative cycles which can repeat infinitely, in min-cost flow the edges have **finite capacities**, so the optimization problem may still have a finite solution. Solving it may require **cycle canceling** or reducing to **min-cost circulation**, rather than simply reporting `-\infty` merely because a finite-capacity negative cycle exists.

### 12.3. Negative Cycles After Augmentations?

If we initialize with a flow optimal for value `0` and each time augment along a shortest path with properly updated potentials, the residual network after each augmentation has feasible potentials. Because the total reduced cost of any cycle equals its original cost and every positive residual arc has nonnegative reduced cost, **no negative cycle** is ever created in the usable residual network.

If an assertion detects a positive residual arc with negative reduced cost after an update, that signals an **implementation bug or violated input assumption**, and you must not blindly continue running Dijkstra.

### 12.4. Problems with Lower Bounds, Multiple Sources/Sinks, or Vertex Balances

The model in this program has `0\le f_e\le cap_e` and a single pair `s,t`. If a problem requires **lower bounds `low_e\le f_e\le cap_e`**, supplies/demands at multiple vertices, or min-cost feasible circulation, you must transform constraints, update vertex balances, and build an appropriate auxiliary network. You cannot simply replace `capacity` with `capacity-low` while forgetting vertex balance requirements.

Potentials and reduced costs remain useful tools in those related algorithms, but this API does not claim to solve all of those variants directly.

## 13. Practical Complexity of the Algorithm

Let `V=|V|`, `E=|E|` (initial physical edges), and `A` be the number of successful augmentations.

- Building residual arc pairs: **`O(V+E)`** time and memory.
- Bellman–Ford initialization from super-source: **`O(VE)`** relaxations; uses only positive residual arcs of original edges at zero flow.
- One Dijkstra with binary heap over `2E` residual arcs: **`O((V+E)\log V)`** queue/edge operations.
- Potential update: **`O(V)`**.
- Path augmentation update: at most **`O(V)`** for a simple path.
- Feasible potential check in the example: **`O(E)`** per augmentation.
- Total time in standard operations:

\[
\boxed{O(VE+A(V+E)\log V).}
\]

If all capacities are integers and each augmentation has `\Delta\ge1`, the number of augmentations `A` cannot exceed the **sent flow value** `F`. When `F` is huge, this bound depends on the numeric magnitude of capacities and is not automatically strongly polynomial in the input encoding size. The **successive shortest path** algorithm is very practical for small/medium networks or when the required flow is not huge, though it may not suit every ultra-large scale instance.

Core memory:

\[
\boxed{O(V+E)}
\]

for graph, potentials, distances, parents, and priority queue (even allowing stale duplicate entries in the heap stays within `O(E)`). If **storing the entire history of `A` augmenting paths**, an extra `O(AV)` Step entries may be used at most. The program deliberately stores history for demonstration.

When using `BigInteger`, addition, subtraction, multiplication, and comparison depend on the bit lengths of the numbers. The bounds above count structural operations, not exact bit complexity for arbitrary-precision integers.

### When Should You Consider Another Algorithm?

- Only need **max flow without cost**: Edmonds–Karp, Dinic, or push–relabel may be more suitable.
- Only need **static shortest path**: Dijkstra/Bellman–Ford without residual flow management.
- Very large min-cost flow networks or many constraints: consider advanced techniques such as capacity scaling, cost scaling, primal–dual, or min-cost circulation solvers.
- **Initial negative-cost cycles** present: need a more general solver rather than calling this one directly.

## 14. Independent Oracle: Exhaustive Enumeration on Small Graphs

A truly independent way to test min-cost flow is **not using Dijkstra, potentials, or augmenting paths** to compute expected answers.

Suppose a small network has at most `8` edges, each with capacity `0,1,2`. We enumerate all combinations:

\[
f_e\in\{0,1,\ldots,cap_e\}.
\]

For each combination:

1. Verify every `0\le f_e\le cap_e`.
2. Compute **net outflow** at each vertex.
3. Keep only combinations with conservation at intermediate vertices and `net[s]=-net[t]\ge0`.
4. Record `F=net[s]` and `Cost=\sum_e f_e\,cost_e`.
5. For each `F`, keep the **smallest cost** among all valid combinations.
6. Pick the largest `F` for min-cost max-flow; or pick `\min(F,F_{\rm limit})` to check the limited variant.

In this way, we simultaneously verify:

- Maximum flow value.
- Optimal cost **within each flow value**.
- Correct reverse edge signs, because a solver can miscompute cost while still finding the right flow value.
- Networks with parallel edges, self-loops, opposing original edges, valid negative costs, and `0` capacities.

### 14.1. Generating Networks with Negative Costs but No Negative Cycles

You should not generate only networks with all nonnegative costs; doing so rarely exercises Bellman–Ford and reduced-cost logic.

Three useful test families:

1. **DAGs with arbitrary negative costs:** generate edges `u\to v` with `u<v`. Because there are no cycles, negative-cost cycles cannot exist despite negative edges.
2. **General graphs with nonnegative costs:** can include self-loops, parallel edges, and cycles whose total cycle costs are nonnegative.
3. **General directed graphs with controlled negative costs:** preselect an arbitrary synthetic potential `h[v]`, then set:

\[
cost(u,v)=base(u,v)+h[v]-h[u]
\]

with `base(u,v)\ge0`. On every cycle, the `h[v]-h[u]` differences cancel out, so the total cost equals the sum of `base\ge0`. Thus we generate networks with **negative edges and directed cycles** yet **no negative-cost cycles**.

This is a strong testing technique because it does not rely on the solver's own Bellman–Ford routine to validate the precondition.

### 14.2. Testing Flow Limits

For each network, invoke the solver with:

```text
limit = null    -> min-cost max-flow
limit = 0       -> flow 0, cost 0 (if no negative cycle)
limit = 1       -> send at most 1 unit, optimal cost
limit = 2       -> send at most 2 units, optimal cost
limit > maxFlow -> sends only maxFlow, reports incomplete
```

The brute-force oracle records the **minimum cost for every flow value**, so it can also verify early-stopping cases without confusing them with max-flow solutions.

### 14.3. Checking Invariants Between Augmentations

Besides comparing the final answer, check:

- Every `Arc.residual\ge0`.
- `forward.residual+reverse.residual=capacity` for each physical edge.
- Reverse cost equals the **negation** of forward cost.
- Every positive residual arc has **nonnegative** reduced cost.
- If an arc lies on the shortest path, its reduced cost after the potential update is `0`.
- Every augmenting path has a positive bottleneck and `delta\le bottleneck`.
- `flow` increases by exactly `delta`, and total cost increases by exactly `delta\cdot originalPathCost`.
- Total cost recomputed from individual edge flows equals the accumulated sum from history.
- At max-flow termination: `flow=cutCapacity` on a min-cut found from residual reachability.

The Java program checks many of these invariants in `assertFeasiblePotential`, the path update loop, and `recomputedCost` verification.

## 15. Common Mistakes and How to Avoid Them

| Mistake | Consequence | Fix |
|---|---|---|
| Running Dijkstra directly on original costs with negative edges | May pick the wrong shortest augmenting path | Initialize and maintain feasible potentials, use reduced costs |
| Using `c+\pi[v]-\pi[u]` while updating potentials under `c+\pi[u]-\pi[v]` | Reduced costs can become negative, breaking correctness | Lock down **one single sign convention** |
| Using reduced cost as original totalCost | Reports wrong solution cost | Use original costs or adjust by `-\pi[s]+\pi[t]` |
| Omitting reverse arcs | Cannot undo or reroute previous flow | Create a forward–reverse residual pair for each original edge |
| Setting reverse arc cost to `0` or same sign as forward cost | Wrong cost delta when canceling flow | Reverse cost `=-original cost` |
| Merging a reverse residual arc with an opposing original edge | Corrupts per-edge data, flow, and cost | Separate Arc pair per physical edge ID |
| Merging parallel edges into one entry | Loses capacity or mixes up costs | Keep each edge and reverse pair separate |
| Letting Dijkstra traverse arcs with residual `0` | Invalid augmenting paths, bottleneck `0` | Only consider residual `>0` |
| Storing only parent vertex when parallel edges exist | Unclear which Arc pair to update | Store specific **`parentArc`** |
| Treating unreachable `dist[v]` as `0` | Corrupts potential updates | Use null/INF and the proven `M` rule |
| Stopping Dijkstra early at `t` then updating all potentials | Other vertices' distances are unfinalized, breaking feasibility | Run Dijkstra across all reachable vertices |
| Updating unreachable potentials inconsistently while expecting global feasibility | Negative reduced cost can appear on U→R arcs | Prove scope or use `M=max reachable distance` |
| Updating potentials after mutating the network using stale distances without proof | Can violate invariants | Follow a clean, consistent order |
| Forgetting that newly activated reverse arcs get reduced cost 0 after update | Harder to verify correctness | Use shortest-path property and telescoping |
| Skipping initial negative-cost cycle checks | Global feasible potentials may not exist | Run Bellman–Ford from super-source or use negative-cycle algorithm |
| Assuming a negative-cost cycle ⇒ cost `-\infty` | False when capacities are finite | Consider min-cost circulation/cycle canceling; do not assume unboundedness |
| Minimizing cost while ignoring max-flow value | Stops prematurely on a cheap flow | Min-cost max-flow maximizes flow **first** |
| Stopping when path cost turns positive in min-cost max-flow | Fails to reach max flow | Keep augmenting while an s→t path exists |
| Treating reaching `limit` as global max flow | False if residual paths still exist | Distinguish limit termination from exhaustion |
| Not checking net flow at intermediate vertices | Can return infeasible flow | Re-verify conservation |
| Accumulating costs with `long` on large capacities | Overflow on `flow*cost` or total sum | Use `BigInteger`, `Math.multiplyExact`, or proven bounds |
| Writing `-cost` on `long` when cost=Long.MIN_VALUE | Overflows, giving wrong reverse cost | Convert to BigInteger **before** negating |
| Using an oracle based on the same SSP algorithm | Can share the same bug | Brute-force flow/cost assignments on small graphs |
| Confusing min-cost flow with shortest path | Ignores capacities and flow undoing | Distinguish augmenting paths in residual networks |
| Confusing min-cost flow with pure max-flow | Optimizes the wrong objective | Distinguish value and cost |
| Thinking every valid potential equals true distances from `s` | False in general | Potentials only need nonnegative reduced costs on positive residual arcs |

## 16. Practice Exercises with Answers

**Exercise 1 — Reduced cost.** Given residual arc `u\to v` with original cost `7`, `\pi[u]=-2`, `\pi[v]=3`. Compute its reduced cost.

*Answer:* `7+(-2)-3=2`. The arc has nonnegative reduced cost, so it is valid for Dijkstra if all other usable arcs are also nonnegative.

**Exercise 2 — Sign of potentials.** Under convention `c_{\pi}=c+\pi[u]-\pi[v]`, Dijkstra gives `d[v]=5`. Do we update `\pi[v]` by adding or subtracting?

*Answer:* **add** `5`, i.e. `\pi_{\rm new}[v]=\pi_{\rm old}[v]+5`.

**Exercise 3 — Telescoping.** Path `s\to a\to t` has total original cost `9`, `\pi[s]=3`, and `\pi[t]=-1`. What is the total reduced cost?

*Answer:* `9+3-(-1)=13`. Every `s\to t` path gets shifted by the same difference `4`, so shortest-path ordering does not change.

**Exercise 4 — Inverse formula.** If Dijkstra returns `dist_{\pi}[t]=8` and `\pi[s]=2,\pi[t]=-3`, what is the path's original cost?

*Answer:* `8-2+(-3)=3`.

**Exercise 5 — Reverse cost.** Original edge `A\to B` with cost `-5` currently carries flow `2`. What is the cost of residual arc `B\to A` and its reverse residual capacity?

*Answer:* reverse cost `+5`, reverse residual capacity `2`.

**Exercise 6 — Augmenting through reverse.** If we augment `1` along the reverse arc in Exercise 5, how do original flow and totalCost change?

*Answer:* original flow decreases `2\to1`; totalCost increases by `5` (giving up one unit of `-5` cost).

**Exercise 7 — Dijkstra with negative original edges.** Initial network has negative costs but no negative-cost cycles. Can Dijkstra be run directly on original costs?

*Answer:* no guarantee of correctness; run Bellman–Ford to obtain feasible potentials, then run Dijkstra on nonnegative reduced costs.

**Exercise 8 — Super-source.** Why is initializing `\pi[v]=0` for all vertices and relaxing original edges via Bellman–Ford equivalent to adding a super-source with `0`-cost edges to all vertices?

*Answer:* from the super-source, every vertex initially has a `0`-cost path. Bellman–Ford finds cheaper (possibly negative) paths through original edges and ensures `\pi[v]\le\pi[u]+cost(u,v)`.

**Exercise 9 — Negative edges vs negative cycles.** Must a DAG with a `-10` cost edge be rejected by the solver?

*Answer:* no. A DAG has no cycles at all; Bellman–Ford still produces feasible potentials.

**Exercise 10 — Updating unreachable vertices.** After Dijkstra, finite `d` values are `[0,3,7]` on three reachable vertices, while vertex `x` is unreachable. By the rule in this lesson, how much is added to `x`'s potential?

*Answer:* add `M=\max(0,3,7)=7`. This rule preserves nonnegative reduced costs even on residual arcs from the unreachable region to the reachable region.

**Exercise 11 — Newly activated arcs.** Why does a reverse arc gaining positive residual capacity after augmenting along a shortest path have reduced cost `0`?

*Answer:* every arc on the shortest path satisfies `d[v]=d[u]+c_\pi(u,v)`, so after updating, `c_{\pi_{\rm new}}(u,v)=0`. Its reverse arc has negated reduced cost, also `0`.

**Exercise 12 — Amounts 1 and 2.** For the network in Section 9, what are the optimal costs for sending `1` and `2` units respectively?

*Answer:* `-2` and `0`.

**Exercise 13 — Why does the second path use R2?** In Section 9's network, after path `0\to1\to2\to3`, what is the next augmenting path and why?

*Answer:* `0\to2\to1\to3`; step `2\to1` is reverse ID 2, undoing flow on `1\to2` to redistribute two units across both branches to the sink.

**Exercise 14 — Total cost.** Two parallel edges s→t each with capacity `Long.MAX_VALUE`, cost `-3`. Compute max flow and min cost.

*Answer:* flow `18446744073709551614`, cost `-55340232221128654842`, exceeding signed `long`.

**Exercise 15 — Negative cycle with finite capacity.** Suppose there is a negative-cost cycle with finite capacity. Can we assume the min-cost answer is `-\infty`?

*Answer:* no. Capacities limit circular flow; a finite optimal solution can exist. However, SSP augmenting only s-t paths cannot handle negative-cost circulations; a corresponding algorithm or contract-based rejection is needed.

**Exercise 16 — Proof.** Why do all paths from `s` to `t` get shifted by the same value during reweighting?

*Answer:* along a path, intermediate potentials cancel out, leaving only `\pi[s]-\pi[t]`. Hence relative cost ordering among paths does not change.

**Exercise 17 — Flow limit.** If demand `F=5` yet max flow is only `3`, how should the program report?

*Answer:* report `3` sent and **not meeting `F=5`**. Do not call that result an exact-F solution.

**Exercise 18 — Oracle.** Construct a small network `m\le8`, capacities `0..2`, signed costs with no negative cycles; enumerate all edge flow assignments, check conservation, and record min cost per flow value.

*Expected outcome:* SSP min-cost flow must match brute-force min cost for **every feasible flow value**, not just max-flow value.

**Exercise 19 — Algorithm distinction.** Can Dijkstra be used after a negative original-cost arc appears in the residual network?

*Answer:* yes, **if the reduced costs of all positive residual arcs examined by Dijkstra remain nonnegative** via feasible potentials. Never run directly on original costs.

**Exercise 20 — Termination certificate.** If `limit=null`, Dijkstra cannot reach the sink, and potentials remain feasible, what do we conclude?

*Answer:* the flow has **maximum value** (no augmenting paths remain) and **minimum cost for that maximum value** (no negative-cost cycles in the residual network). This is a min-cost max-flow.

## 17. Checklist for Exams and Production Systems

1. Does the problem ask for **exact F**, “at most F”, or **min-cost max-flow**? Lock down the objective and shortfall handling.
2. Is the network **directed**? Are capacities **nonnegative**? Can costs be negative?
3. Are there **parallel original edges, true opposing edges, self-loops**? Does each original edge ID have its own residual Arc pair?
4. For each original edge, have you set `forward residual=cap-flow` and `reverse residual=flow`?
5. Is the reverse arc's cost exactly **`-original cost`**, computed with an overflow-safe numeric type?
6. Is your reduced cost convention `c+\pi[u]-\pi[v]` or the opposite sign? Is the `pi` update consistent with it?
7. If original costs can be negative, did you **initialize feasible potentials** (Bellman–Ford or proven method) before Dijkstra?
8. Does the initial network have **negative-cost cycles**? Does your solver truly support cycle canceling or should it reject them?
9. Does Dijkstra **traverse only positive residual arcs**, use **nonnegative reduced costs**, and store **specific parent Arcs**?
10. Do you compute all `d[v]` needed for the potential update without stopping early with unfinalized distances?
11. For unreachable vertices, do you use a proven potential update rule such as **adding `M=maxDist`** to maintain global feasibility?
12. Do all arcs along the shortest path have new reduced cost `0` before activating reverse arcs?
13. Is the bottleneck the exact minimum residual? Near `limit`, is `\Delta` capped by the remaining amount?
14. Does every augmentation update **both residuals** of the Arc pair?
15. Do you add **original cost** `\Delta\cdot pathUnitCost`, rather than accidentally adding reduced cost?
16. Do you verify `0\le f_e\le cap_e`, conservation, and `totalCost` recomputed from individual edges?
17. When no path remains, do you verify the min-cut certificate for max-flow? When stopping on `limit`, do you avoid claiming maximality?
18. Can `long` weights, negated costs, or `flow\cdot cost` products overflow? Do you use `BigInteger` or proven bounds?
19. Have you tested networks requiring **reverse rerouting**, networks with negative costs but no negative cycles, empty networks, and huge capacities?
20. Do you have an **independent brute-force oracle** on small graphs comparing both **flow value and optimal cost**?

## Key Takeaways

In a min-cost flow residual network, each original edge `e=(u,v)` produces:

\[
\boxed{
r_f=cap_e-f_e,\quad c_f=cost_e;\qquad
r_r=f_e,\quad c_r=-cost_e.
}
\]

With this lesson's potential convention `\pi`:

\[
\boxed{
c_{\pi}(u,v)=c(u,v)+\pi[u]-\pi[v].
}
\]

The total along any `s\to t` path shifts by a constant:

\[
\boxed{c_{\pi}(P)=c(P)+\pi[s]-\pi[t],}
\]

so **shortest paths do not change**.

When feasible potentials keep **all positive residual reduced costs nonnegative**, we can use **Dijkstra**. After each iteration, update `\pi[v]` by the shortest reduced distance `d[v]` for reachable vertices; if global feasibility is desired, add `M=\max d` for unreachable vertices as proven.

Traversing a reverse residual arc means **reducing original flow and refunding its corresponding cost**, not adding a new physical edge. Augmenting along shortest paths and updating potentials properly preserves the absence of negative-cost cycles in the residual network, so **the flow always has minimum cost for its current amount**.

**Minimum-cost flow is not merely finding a shortest path. Potentials reweight costs for fast pathfinding, reverse edges allow revising earlier flow choices, and the nonnegative reduced-cost invariant ensures every augmentation continues toward an optimal-cost solution.**
