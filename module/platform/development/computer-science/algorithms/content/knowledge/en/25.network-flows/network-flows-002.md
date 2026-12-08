# Residual Networks, Reverse Edges, and Augmenting Paths

## 1. Goal: Understanding How Flow Can Be Adjusted, Not Just Increased

In the **maximum flow** problem, we are given a directed network. Each edge has a **capacity**, and we want to send as many units of flow as possible from a **source `s`** to a **sink `t`**. If we only inspect original edges with remaining free capacity, an early path-selection strategy might send flow down a “wrong branch” and then wrongly assume no more flow can be pushed.

The structure that fixes earlier choices is the **residual network**. The residual network contains:

- **Forward residual edges:** indicate how much more flow can be added along an original edge.
- **Reverse residual edges:** indicate how much flow previously sent along an original edge can be **reduced/undone**.
- **Augmenting path:** a directed path from `s` to `t` in the **residual network** along which every edge has **positive** residual capacity.

The most important point: **traversing a reverse edge in the residual network does not mean the original network suddenly gained a real edge in the opposite direction**. It merely represents the operation of **reducing flow** on an already-used original edge. This enables the algorithm to redistribute flow across the network while still preserving all feasibility constraints.

This lesson explains the capacity and flow-conservation invariants; gives an example where a reverse edge actually appears during an augmentation; describes Ford–Fulkerson and Edmonds–Karp; proves **no augmenting path remains ⇔ flow is maximum**; and provides a **Java 17** implementation verified against brute-force min-cut.

## 2. Network Model and Conditions for a Feasible Flow

Given a directed graph `G=(V,E)`, a source `s`, and a sink `t` with `s\ne t`. Each **physical edge** `e=(u,v)` has capacity:

\[
c(e)\ge0.
\]

If there are two parallel edges both going from `u` to `v`, they remain **two distinct edges** with separate IDs. If there is an original edge `u\to v` and an original edge `v\to u`, they are also **two independent real edges**, not to be confused with a reverse residual edge.

Let `f(e)` denote the **actual flow currently sent along original edge `e`**, satisfying:

### 2.1. Capacity Constraint

For every edge:

\[
\boxed{0\le f(e)\le c(e).}
\]

You may not send negative flow along an original edge and may not exceed its capacity. The initial state is usually `f(e)=0` for all edges, which is always valid.

### 2.2. Flow Conservation

For every intermediate vertex `v\notin\{s,t\}`:

\[
\boxed{
\sum_{e:\,\operatorname{to}(e)=v}f(e)
=
\sum_{e:\,\operatorname{from}(e)=v}f(e).
}
\]

In other words: incoming amount equals outgoing amount. An intermediate vertex neither creates nor consumes flow. A self-loop `v\to v` appears in both the incoming sum and the outgoing sum, so its two contributions cancel out in the conservation equation.

### 2.3. Value of a Flow

The flow value `|f|` is the net amount leaving the source:

\[
\boxed{
|f|=
\sum_{e:\operatorname{from}(e)=s}f(e)
-
\sum_{e:\operatorname{to}(e)=s}f(e).
}
\]

By flow conservation, this value also equals:

\[
|f|=
\sum_{e:\operatorname{to}(e)=t}f(e)
-
\sum_{e:\operatorname{from}(e)=t}f(e).
\]

**Do not automatically sum only edges leaving the source while ignoring edges entering the source** in an arbitrary network. A flow may have cycles or edges entering the source; the true value is **net flow**.

The **max flow** problem finds a flow satisfying capacity and conservation that maximizes `|f|`.

### 2.4. Total Flow Value Differs from Sum of Edge Flows

If `1` unit of flow travels `s\to a\to b\to t`, four vertices have three edges each carrying `1`. **The flow value is `1`**, not the sum of flow across all edges `3`.

Each augmentation from `s` to `t` adds `\Delta` to the **net value**, even if the augmenting path has many edges and includes reverse edges.

## 3. Residual Network: The Ability to Change Current Flow

The residual network at flow `f`, denoted `G_f`, describes **the adjustments that still preserve the capacity constraint**.

For each **distinct original edge** `e=(u,v)` with capacity `c_e` and flow `f_e`, create **one pair of residual arcs**:

1. Forward residual arc `u\to v`, capacity:

\[
\boxed{r_{\mathrm{forward}}(e)=c_e-f_e.}
\]

2. Reverse residual arc `v\to u`, capacity:

\[
\boxed{r_{\mathrm{reverse}}(e)=f_e.}
\]

Only residual arcs with `r>0` can be used in an augmenting path.

The two residual capacities of the same original edge have an invariant sum:

\[
\boxed{r_{\mathrm{forward}}(e)+r_{\mathrm{reverse}}(e)=c_e.}
\]

### 3.1. Single-Edge Example

Consider an original edge `A\to B` of capacity `10`.

| State | Flow `f` | Forward residual `10-f` | Reverse residual `f` |
|---|---:|---:|---:|
| Nothing sent yet | 0 | 10 | 0 |
| Sent 4 | 4 | 6 | 4 |
| Sent 10 | 10 | 0 | 10 |
| Undone 3 from state sending 10 | 7 | 3 | 7 |

If `4` has already been sent and an augmenting path uses residual arc `B\to A` with `\Delta=3`, flow on original edge `A\to B` decreases from `4` to `1`.

**No goods are “flowing backward” on a physical edge if the original network has no `B\to A` edge.** This is an accounting operation that adjusts flow distribution.

### 3.2. Why Do Reverse Edges Exist Even When Not in the Input?

When `f_e=0`, the reverse arc has residual `0` and cannot be used. After sending `\Delta` across the forward arc, update:

\[
r_{\mathrm{forward}}\gets
r_{\mathrm{forward}}-\Delta,
\]

\[
r_{\mathrm{reverse}}\gets
r_{\mathrm{reverse}}+\Delta.
\]

We simultaneously consume `\Delta` of forward increase capacity and create `\Delta` of **retraction** capacity. This is why all Ford–Fulkerson / Edmonds–Karp flow implementations must manage **forward–reverse edge pairs**.

### 3.3. Reverse Residual Arcs vs. Opposing Original Edges

Suppose the input has **two real edges**:

```text
ID 0: A -> B, capacity 5
ID 1: B -> A, capacity 7
```

The initial residual network has **four separate arc objects**:

```text
ID 0: A -> B, forward, r=5
      B -> A, reverse of ID 0, r=0

ID 1: B -> A, forward, r=7
      A -> B, reverse of ID 1, r=0
```

If we augment by `2` on **original edge ID 0**:

```text
ID 0: A -> B, forward, r=3
      B -> A, reverse, r=2

ID 1: B -> A, forward, r=7      (unchanged)
      A -> B, reverse, r=0      (unchanged)
```

Now there are **two different residual arcs `B\to A`**: the reverse arc meaning “undo `2` on ID 0”, and the forward arc meaning “newly send up to `7` on ID 1”. **Do not merge these two objects into a single “edge B→A exists” flag.**

Some theoretical definitions merge same-direction residual capacities by summing distinct capabilities. However, when implementing adjacency lists and tracking **flow per physical edge**, keeping **a separate arc pair per ID** is clearer and less error-prone.

## 4. Augmenting Paths and Bottlenecks

An **augmenting path** `P` is a directed path from `s` to `t` in the residual network `G_f` on which **every arc** has positive residual.

Example:

```text
s --r=6--> a --r=4--> b --r=9--> t
```

The maximum amount that can be sent along this path is the **bottleneck**:

\[
\boxed{
\Delta=\min_{a\in P}r(a).
}
\]

In the example, `\Delta=\min(6,4,9)=4`.

Because `\Delta\le r(a)` for every arc on the path, augmenting along the path never makes any residual capacity negative.

### 4.1. How to Augment Along a Residual Path

For each arc `a` on path `P`:

```text
a.residual -= delta
a.reverse.residual += delta
```

If `a` is the **forward residual arc of an original edge**, we have **increased** the original flow by `\Delta`. If `a` is a **reverse residual arc**, we have **decreased** the original flow by `\Delta`.

Both arcs in the pair must be updated. Subtracting from the forward residual without adding to the reverse residual causes the algorithm to lose the ability to undo and may terminate before optimality.

### 4.2. Why Does the New Flow Remain Feasible?

**Capacity:** the forward residual arc of an original edge allows increasing by at most `c-f`; the reverse residual arc allows decreasing by at most `f`. Choosing `\Delta` no greater than each arc's residual capacity keeps the original flow in `[0,c]`.

**Conservation:** at each intermediate vertex on the augmenting path, there is exactly one incoming residual step and one outgoing residual step; viewed in terms of net flow on original edges, the incoming and outgoing changes cancel out. At the source, net outflow increases by `\Delta`; at the sink, net inflow increases by `\Delta`.

Thus, after each augmenting path, we obtain a new feasible flow with:

\[
\boxed{|f_{\mathrm{new}}|=|f_{\mathrm{old}}|+\Delta.}
\]

Note: a residual path may traverse **reverse arcs**, yet the net flow value still increases by `\Delta`. Undoing an earlier segment of flow in the middle of the path is precisely how flow is **rerouted** to open up additional capacity from source to sink.

### 4.3. What If There Is No Augmenting Path?

If no path `s\rightsquigarrow t` remains through positive residual arcs, we **cannot apply another augmenting-path step**. The max-flow/min-cut theorem proved later establishes something even stronger: **the current flow is already globally maximum**, not merely a local maximum.

## 5. Minimal Example: A Reverse Edge Fixes an Earlier Path Choice

Consider a four-vertex network `s=0, a=1, b=2, t=3`, all edges of capacity `1`:

```text
ID 0: s -> a  (1)
ID 1: s -> b  (1)
ID 2: a -> b  (1)
ID 3: a -> t  (1)
ID 4: b -> t  (1)
```

A flow of `2` can be achieved using two edge-disjoint original paths:

```text
s -> a -> t : 1 unit
s -> b -> t : 1 unit
Total = 2
```

However, an arbitrary initial path-selection strategy might pick:

\[
P_1=s\to a\to b\to t.
\]

Augmenting `\Delta=1` along `P_1` exhausts the capacities of `s\to a`, `a\to b`, and `b\to t`.

### 5.1. If Searching Only Original Edges with Remaining Capacity

From `s`, edge `s\to b` still has `1`. But `b\to t` is saturated; edge `b\to a` **does not exist in the input**. If the program only checks forward original edges with residual capacity, it may falsely conclude no further augmentation is possible.

### 5.2. The Residual Network Opens a Second Path

After the first augmentation, the reverse residual arc `b\to a` of **ID 2: a→b** has residual capacity `1`. Hence a new augmenting path exists:

\[
P_2=s\to b\to a\to t,
\]

where **`b\to a` is a reverse residual arc**, not a new original edge.

Augmenting `1` more along `P_2`:

- Increases flow on `s\to b` from `0` to `1`.
- **Decreases flow on `a\to b` from `1` to `0`** (by traversing the reverse residual arc).
- Increases flow on `a\to t` from `0` to `1`.

Result:

```text
s -> a : 1
s -> b : 1
a -> b : 0     (undone)
a -> t : 1
b -> t : 1

Final flow value = 2.
```

The final flow is equivalent to two original paths:

```text
s -> a -> t
s -> b -> t
```

**Lesson:** an augmenting path in the residual network **does not have to** consist solely of original edges in their original direction. It is **a sequence of flow-adjustment operations**, including new additions and retractions, to produce a better overall flow.

### 5.3. Reverse Edges Can Disappear After Complete Cancellation

For ID 2 `a\to b` with capacity `1`:

| Stage | Flow on ID 2 | Forward residual `a→b` | Reverse residual `b→a` |
|---|---:|---:|---:|
| Initial | 0 | 1 | 0 |
| After `P_1` | 1 | 0 | 1 |
| After `P_2` | 0 | 1 | 0 |

Without updating both **forward and reverse** on each augmentation, this table would be wrong and the ability to redistribute flow would be lost.

## 6. An Edmonds–Karp Example That Actually Uses a Reverse Edge

The example in Section 5 intentionally picked a non-shortest first augmenting path. That illustrates the Ford–Fulkerson mechanism in general, but does not yet show that **Edmonds–Karp** (BFS picking a shortest residual path by **arc count**) can also use a reverse edge.

Consider a **six-vertex** network `0..5`, source `s=0`, sink `t=5`, with edges in exact ID order:

| ID | Original edge | Capacity |
|---:|---|---:|
| 0 | `0\to3` | 3 |
| 1 | `3\to2` | 3 |
| 2 | `2\to5` | 3 |
| 3 | `0\to1` | 1 |
| 4 | `1\to2` | 1 |
| 5 | `3\to4` | 1 |
| 6 | `4\to5` | 1 |

We use adjacency lists in edge-insertion order and BFS that marks vertices as visited upon enqueueing.

### 6.1. Augmentation 1: Short BFS Path

BFS discovers the path:

\[
P_1=0\to3\to2\to5,
\]

with:

\[
\Delta_1=\min(3,3,3)=3.
\]

After this step:

- Edge ID 0 `0\to3` is saturated.
- Edge ID 1 `3\to2` is saturated; **reverse residual arc `2\to3` now has capacity 3**.
- Edge ID 2 `2\to5` is saturated.

Current total flow is `3`.

### 6.2. Augmentation 2: Using the Reverse Residual Arc of ID 1

From `0`, only original edge `0\to1` still has outgoing capacity. BFS in the residual network finds the path:

\[
P_2=0\to1\to2\to3\to4\to5.
\]

At step **`2\to3`**, BFS traverses the **reverse residual arc of original edge ID 1 `3\to2`**. Bottleneck:

\[
\Delta_2=\min(1,1,3,1,1)=1.
\]

After Augmentation 2:

- Flow on ID 1 decreases from `3` down to `2`.
- Flows on IDs 3, 4, 5, 6 increase from `0` to `1`.
- Flow value increases from `3` to `4`.

Final flows on original edges in ID order:

```text
ID 0 (0->3): 3
ID 1 (3->2): 2    <- reduced via reverse
ID 2 (2->5): 3
ID 3 (0->1): 1
ID 4 (1->2): 1
ID 5 (3->4): 1
ID 6 (4->5): 1

Flow value = 4.
```

Conservation check at `2`: inflow to `2` is `2` from `3` and `1` from `1`, totaling `3`; outflow `2\to5` is `3`. At `3`: into `3` is `3` from source; out via `3\to2` is `2` and `3\to4` is `1`, totaling `3`.

We can **decompose the final flow** into three paths using only original edges:

```text
0->3->2->5 : 2 units
0->3->4->5 : 1 unit
0->1->2->5 : 1 unit
Total = 4.
```

This concretely demonstrates that the initial flow was **rerouted**: one unit previously passing through `3\to2` was shifted to `3\to4`, making room for a new unit traveling `0\to1\to2\to5`.

### 6.3. Why Is Flow 4 Maximum?

Source `0` has only two outgoing edges:

```text
0->3 capacity 3
0->1 capacity 1
```

Any flow satisfies:

\[
|f|\le3+1=4.
\]

The algorithm reached exactly `4`, so no further increase is possible. The cut `S=\{0\}` and `T=V\setminus S` has capacity `4`. It is a **min-cut**.

## 7. Ford–Fulkerson and Edmonds–Karp

**Ford–Fulkerson** is an algorithmic framework:

```text
Initialize flow to 0
Build residual network with each original edge having a forward arc
and an initially 0-residual reverse arc

while there exists an augmenting path from s to t in the residual network:
    delta = min residual on the path
    for each arc a on the path:
        a.residual -= delta
        a.reverse.residual += delta
    flowValue += delta

Return flowValue and flows on original edges.
```

The unspecified part is **how the augmenting path is chosen**.

### 7.1. Finding Paths with DFS

DFS can be used in the residual network to pick **any augmenting path**. With **nonnegative integer** capacities, each augmentation has a bottleneck of at least `1`, so it terminates after finitely many steps. However, the complexity in terms of the maximum flow value can be very poor; it is not strongly polynomial in the input bit-length.

A commonly stated simple bound for Ford–Fulkerson using DFS and integer capacities is:

\[
O(E\,|f^*|),
\]

where `|f^*|` is the maximum flow value, assuming each augmentation is at least one unit and path finding takes `O(E)`. This bound **depends on the numerical magnitude** of the maximum flow, not just the number of vertices and edges.

With irrational real capacities and an unsuitable path-selection rule, general Ford–Fulkerson may **fail to terminate** or fail to reach max flow in finitely many steps. The “each step increases by at least 1” argument cannot be used in the real-weighted case.

### 7.2. Edmonds–Karp: Finding Augmenting Paths with BFS

**Edmonds–Karp** selects an augmenting path with the **fewest residual arcs** from `s` to `t` using **BFS**. It does not consider cost weights or numerical lengths of edges; BFS simply checks whether an arc has residual `>0`.

One iteration:

1. Run BFS from `s` over residual arcs with positive capacity.
2. Store `parentArc[v]`: **the exact residual arc object** that brought BFS to `v`.
3. If `t` is not reached, stop.
4. Trace arcs backward from `t` to `s` to compute the bottleneck.
5. Update both directions of each residual arc pair.
6. Repeat.

Thanks to BFS, Edmonds–Karp guarantees:

\[
\boxed{O(VE^2)}
\]

time under the constant-time arithmetic model, regardless of how large the maximum capacity is. The graph stores `2E` residual arcs (one pair per original edge), so memory for the residual network is **`O(V+E)`**.

### 7.3. Edmonds–Karp Augmentation Count Theorem

Let `dist_f(v)` be the arc-count distance from the source to `v` in the current residual network.

In Edmonds–Karp, BFS distances to reachable vertices are **non-decreasing** across augmentations (in the sense of shortest distance whenever still reachable). Each augmentation **saturates at least one arc** on the chosen BFS path.

An arc can be saturated multiple times after its residual capacity is restored by using its reverse arc. However, for it to become saturated again on a BFS path, the relevant distance level must **increase by at least 2** in the meantime. Because finite BFS distances do not exceed `V-1`, each arc is saturated only `O(V)` times.

With `O(E)` residual arcs, the total number of augmentations is `O(VE)`. Each BFS scans `O(E)` arcs (plus `O(V)` work), yielding `O(VE^2)` for standard graph representations. This is the advantage of BFS over arbitrary DFS path selection.

### 7.4. Edmonds–Karp Is Not Min-Cost Max-Flow

Edmonds–Karp finds the **maximum flow value**, not the optimal **transport cost** on edges. BFS minimizes the **number of arcs on an augmenting path**, not total cost. To find a **max flow with minimum total cost**, a different **min-cost flow** model/algorithm is needed, typically using residual costs and lowest-cost augmenting paths with appropriate techniques.

## 8. The Max-Flow/Min-Cut Theorem: Certifying No Augmenting Path Remains

A **cut `(S,T)`** partitions `V` into two disjoint sets, with:

\[
s\in S,\qquad t\in T.
\]

**Cut capacity** is the sum of capacities of **original edges going from `S` to `T`**, without subtracting edges going the opposite way:

\[
\boxed{
c(S,T)=\sum_{\substack{e=(u,v)\in E\\u\in S,\ v\in T}}c(e).
}
\]

### 8.1. Every Flow Is Bounded by Every Cut's Capacity

By flow conservation at all intermediate vertices, the total net flow leaving `S` must equal the value `|f|`:

\[
|f|=
\sum_{u\in S,v\in T}f(u,v)
-
\sum_{u\in T,v\in S}f(u,v),
\]

where each sum is over **physical edges in their respective direction**.

Since `0\le f(e)\le c(e)`:

\[
\boxed{|f|\le c(S,T).}
\]

Thus any cut gives an **upper bound** on the maximum flow.

### 8.2. No Residual s→t Path Implies a Cut Equal to the Flow Value

Suppose BFS in the residual network fails to reach `t`. Let:

\[
S=\{\text{vertices still reachable from }s
\text{ via positive residual arcs}\},
\quad T=V\setminus S.
\]

Then `s\in S` and `t\in T`.

- For an original edge `e=(u,v)` with `u\in S,v\in T`, the forward residual arc `u\to v` must have residual `0`; if it were positive, `v` would also be reachable. Hence **`f(e)=c(e)`**: every original edge crossing from `S` to `T` is saturated.
- For an original edge `e=(v,u)` going **from `T` back to `S`**, the reverse residual arc `u\to v` has capacity `f(e)`. If `f(e)>0`, BFS from `S` would reach `v\in T`, a contradiction. Hence **`f(e)=0`** on all original edges from `T` to `S`.

From the net flow across the cut:

\[
|f|=
\sum_{S\to T}c(e)-\sum_{T\to S}0
=c(S,T).
\]

On the other hand, every flow has value at most `c(S,T)`. The current flow **achieves this upper bound**, so it is a **maximum flow**; that cut is a **min-cut**.

### 8.3. Three Equivalent Statements

For a **feasible** flow `f`:

\[
\boxed{
f\text{ is a maximum flow}
\iff
G_f\text{ has no augmenting path }s\to t
\iff
\exists(S,T):|f|=c(S,T).
}
\]

This is the **max-flow/min-cut theorem**.

Do not conclude “no path exists in the **original graph using only unsaturated edges**” means maximum. You must search the **full residual network**, including reverse arcs with positive residual.

### 8.4. The Final Cut Is Not Necessarily Unique

From the final residual network, the BFS-reachable set `S` produces **one min-cut**. A graph may have several other min-cuts with the same capacity, just as there may be several different maximum flow assignments. Max-flow problems usually ask only for the value or one solution; you must not assume the edge flows and min-cut set are unique.

## 9. Residual Network Implementation: Pairing Arcs by Direct Reference

There are two common approaches:

1. **Reverse index (`revIndex`):** each arc object stores the index of its opposite arc inside the target vertex's adjacency list.
2. **Direct pair reference (`reverse` pointer):** each `Arc` object points directly to its opposite residual arc object.

Both are correct if pairing is maintained consistently. The Java code in Section 11 uses **direct pair references**, because it is easy to inspect and handles **self-loops, parallel edges, and bidirectional original edges** without special index adjustments for `u=v`.

### 9.1. One Physical Edge Always Spawns Exactly Two Arc Objects

For an original edge `e=(u,v,c)`:

```text
Arc forward:
    from = u, to = v, residual = c
    original = true, edgeId = id

Arc backward:
    from = v, to = u, residual = 0
    original = false, edgeId = id

forward.reverse = backward
backward.reverse = forward
adj[u].add(forward)
adj[v].add(backward)
```

If `u=v` (a self-loop), both Arcs sit in **the same adjacency list**, yet remain **two distinct objects** referencing each other. BFS will not choose a self-loop as part of a simple path because the vertex is already marked visited; nor does a self-loop change the maximum flow value from source to sink.

### 9.2. Do Not Equate Reverse with an “Already Existing Edge”

A common bug:

```text
If adj[v] already has an edge v->u, use that edge as the reverse of u->v.
```

This is **wrong** if that `v\to u` edge is a separate original edge with its own capacity. Two original edges must have **two independent residual pairs**; otherwise updating one edge will accidentally alter the real transport capability of the other.

### 9.3. Why Does BFS Store the Arc, Not Just the Parent Vertex?

If the network has parallel edges or multiple same-direction residual arcs, storing only `parentVertex[v]` is insufficient to know **which arc** BFS chose. You must also store the **specific Arc** or **edgeId + arc index**.

In the code:

```java
parentVertex[v] = u;
parentArc[v] = arc;
```

When tracing backward from `t` to `s`, `parentArc[v]` identifies the exact residual capacity and `reverse` object to update. With `BigInteger`, this also avoids using a large sentinel number for the bottleneck: start at `null` and take the minimum over the actual arcs along the path.

## 10. Input Cases Requiring a Clear Policy

### 10.1. Negative Capacity

Capacities must be **nonnegative**. An edge with capacity `-1` makes no sense in the standard flow model and must be rejected rather than silently treated as unusable.

### 10.2. Zero Capacity

An edge of capacity `0` is a valid original edge, though it has no positive forward residual initially. It cannot be used in an augmenting path until a valid adjustment involves it; its original flow always remains `0`.

When computing min-cut capacity, a capacity-`0` edge crossing the cut may still be listed, contributing `0`.

### 10.3. Source Equals Sink

The standard max-flow problem in this lesson requires **`s\ne t`**. If `s=t`, a “path” of length `0` introduces ambiguity in the augmentation loop, so the Java API **rejects** this case. If another specification defines flow from a vertex to itself as `0`, handle it separately before invoking the algorithm.

### 10.4. Graph Without a Source–Sink Path

If there is no positive residual path `s\rightsquigarrow t` from the start, flow `0` is optimal. Edmonds–Karp does not throw an error and does not return a fake path; it returns `0` and a min-cut of capacity `0`.

### 10.5. Parallel Edges and Opposing Original Edges

- Each parallel edge has its own ID and Arc pair.
- Original edges `u\to v` and `v\to u` do not share an Arc pair.
- When there are multiple residual arcs between two vertices, BFS preserves insertion order and picks a specific **Arc object**, not a generic “vertex pair”.
- The order of augmenting paths may change if the input order changes, but the **max flow value** does not.

### 10.6. Very Large Capacities and Total Flow

Each original edge has a `long` capacity, yet total flow across multiple edges can exceed `Long.MAX_VALUE`. Using `long maxFlow` risks overflow on large additions.

For example, with two parallel edges `s\to t`, each of capacity `Long.MAX_VALUE`, the maximum flow value is:

\[
2\cdot Long.MAX\_VALUE
=18446744073709551614.
\]

The Java program uses **`BigInteger`** for residual capacities, bottlenecks, per-edge flows, max flow value, and min-cut capacity. Inputs still take `long capacity`; thus each valid edge has capacity up to `Long.MAX_VALUE`, while totals cannot overflow.

### 10.7. Non-Integer Capacities

Edmonds–Karp is also theoretically valid for finite nonnegative real capacities when arithmetic is sufficiently exact; the number of augmentations is bounded by BFS structure. In practice, using `double` can leave tiny residuals due to rounding error, causing the algorithm to loop on edges with near-`0` residual.

If a problem uses real-valued capacities, you must establish a `>epsilon` comparison convention, rounding rules, and acceptable error tolerance. The program in this lesson uses **integer capacities** to avoid all floating-point ambiguity.

## 11. Complete Java 17+: Edmonds–Karp, Reverse Edges, and Min-Cut

The following standalone program:

1. Accepts a list of **directed edges** `InputEdge(from,to,capacity)` in the provided order.
2. Validates `n\ge2`, valid and distinct `s,t`; valid endpoints; nonnegative capacities.
3. Creates **a separate forward–reverse Arc pair for each original edge**, including opposing original edges, parallel edges, and self-loops.
4. Uses **BFS** to find a shortest augmenting path by residual arc count, storing the exact `Arc` object in `parentArc[]`.
5. Computes bottleneck with `BigInteger`; updates both arcs of each pair.
6. Records the history of each augmenting path, distinguishing **forward F** and **reverse R** steps.
7. When no residual path remains, determines the reachable set `S`, the list of original edges crossing from `S` to the complement, and the cut capacity.
8. Verifies **`maxFlow==cutCapacity`**, all `0\le f_e\le c_e`, and flow conservation at intermediate vertices.
9. Tests **300 small networks** by brute-forcing **every cut set `S`** containing `s` and excluding `t` (an independent oracle), comparing minimum cut capacity against max flow.

`solve` returns **a max flow value**, a flow assignment on each original edge, augmentation history, and a min-cut certificate. When multiple optimal solutions exist, the sequence of augmenting paths and individual edge flows may vary with input order.

**Filename:** `ResidualAugmentingPathDemo.java`.

```java
import java.math.BigInteger;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Deque;
import java.util.List;
import java.util.Objects;
import java.util.Random;

public final class ResidualAugmentingPathDemo {
    private ResidualAugmentingPathDemo() {
    }

    public record InputEdge(
            int from, int to, long capacity) {
    }

    public record Step(
            int from, int to,
            int originalEdgeId, boolean reverse) {
    }

    public record Augment(
            BigInteger delta, List<Step> path) {
        public Augment {
            path = List.copyOf(path);
        }
    }

    public record Result(
            BigInteger maxFlow,
            List<BigInteger> edgeFlows,
            List<Augment> augmentations,
            List<Integer> sourceSide,
            List<Integer> cutEdgeIds,
            BigInteger cutCapacity) {
        public Result {
            edgeFlows = List.copyOf(edgeFlows);
            augmentations = List.copyOf(augmentations);
            sourceSide = List.copyOf(sourceSide);
            cutEdgeIds = List.copyOf(cutEdgeIds);
        }
    }

    private static final class Arc {
        final int to;
        final int originalEdgeId;
        final boolean original;
        BigInteger residual;
        Arc reverse;

        Arc(int to, BigInteger residual,
                int originalEdgeId, boolean original) {
            this.to = to;
            this.residual = residual;
            this.originalEdgeId = originalEdgeId;
            this.original = original;
        }
    }

    private static void validate(
            int n, List<InputEdge> edges,
            int source, int sink) {
        Objects.requireNonNull(edges, "edges");
        if (n < 2 || source < 0 || source >= n
                || sink < 0 || sink >= n
                || source == sink) {
            throw new IllegalArgumentException(
                "require n>=2 and distinct valid source/sink"
            );
        }
        for (InputEdge edge : edges) {
            Objects.requireNonNull(edge, "edge");
            if (edge.from() < 0 || edge.from() >= n
                    || edge.to() < 0 || edge.to() >= n
                    || edge.capacity() < 0) {
                throw new IllegalArgumentException(
                    "invalid edge endpoint or capacity"
                );
            }
        }
    }

    private static List<List<Arc>> emptyAdj(int n) {
        List<List<Arc>> graph = new ArrayList<>();
        for (int i = 0; i < n; i++) {
            graph.add(new ArrayList<>());
        }
        return graph;
    }

    // Only traverse residual arcs with capacity > 0.
    private static boolean bfs(
            List<List<Arc>> graph, int source, int sink,
            int[] parentVertex, Arc[] parentArc) {
        Arrays.fill(parentVertex, -1);
        Arrays.fill(parentArc, null);

        Deque<Integer> queue = new ArrayDeque<>();
        parentVertex[source] = source;
        queue.addLast(source);

        while (!queue.isEmpty()
                && parentVertex[sink] == -1) {
            int u = queue.removeFirst();

            for (Arc arc : graph.get(u)) {
                if (arc.residual.signum() <= 0
                        || parentVertex[arc.to] != -1) {
                    continue;
                }
                parentVertex[arc.to] = u;
                parentArc[arc.to] = arc;
                queue.addLast(arc.to);
                if (arc.to == sink) {
                    break;
                }
            }
        }
        return parentVertex[sink] != -1;
    }

    private static boolean[] reachableInResidual(
            List<List<Arc>> graph, int source) {
        boolean[] seen = new boolean[graph.size()];
        Deque<Integer> queue = new ArrayDeque<>();
        seen[source] = true;
        queue.addLast(source);

        while (!queue.isEmpty()) {
            int u = queue.removeFirst();
            for (Arc arc : graph.get(u)) {
                if (arc.residual.signum() > 0
                        && !seen[arc.to]) {
                    seen[arc.to] = true;
                    queue.addLast(arc.to);
                }
            }
        }
        return seen;
    }

    public static Result solve(
            int n, List<InputEdge> input,
            int source, int sink) {
        validate(n, input, source, sink);

        List<List<Arc>> graph = emptyAdj(n);
        List<Arc> originals = new ArrayList<>();

        // A separate residual arc pair for each physical edge.
        for (int id = 0; id < input.size(); id++) {
            InputEdge e = input.get(id);

            Arc forward = new Arc(
                e.to(), BigInteger.valueOf(e.capacity()),
                id, true
            );
            Arc backward = new Arc(
                e.from(), BigInteger.ZERO, id, false
            );

            forward.reverse = backward;
            backward.reverse = forward;

            graph.get(e.from()).add(forward);
            graph.get(e.to()).add(backward);
            originals.add(forward);
        }

        BigInteger maxFlow = BigInteger.ZERO;
        List<Augment> history = new ArrayList<>();
        int[] parentVertex = new int[n];
        Arc[] parentArc = new Arc[n];

        // Edmonds-Karp: shortest BFS by residual arc count.
        while (bfs(
                graph, source, sink,
                parentVertex, parentArc)) {
            BigInteger delta = null;
            List<Step> backwardSteps = new ArrayList<>();

            for (int v = sink; v != source;
                    v = parentVertex[v]) {
                int u = parentVertex[v];
                Arc arc = parentArc[v];

                if (delta == null
                        || arc.residual.compareTo(delta) < 0) {
                    delta = arc.residual;
                }
                backwardSteps.add(new Step(
                    u, v, arc.originalEdgeId, !arc.original
                ));
            }

            if (delta == null || delta.signum() <= 0) {
                throw new IllegalStateException(
                    "BFS produced an invalid augmenting path"
                );
            }

            Collections.reverse(backwardSteps);

            for (int v = sink; v != source;
                    v = parentVertex[v]) {
                Arc arc = parentArc[v];
                arc.residual = arc.residual.subtract(delta);
                arc.reverse.residual =
                    arc.reverse.residual.add(delta);
            }

            maxFlow = maxFlow.add(delta);
            history.add(new Augment(delta, backwardSteps));
        }

        // Min-cut certificate: S = vertices still reachable.
        boolean[] reachable =
            reachableInResidual(graph, source);

        List<Integer> sourceSide = new ArrayList<>();
        for (int u = 0; u < n; u++) {
            if (reachable[u]) {
                sourceSide.add(u);
            }
        }
        if (reachable[sink]) {
            throw new IllegalStateException(
                "sink must be unreachable after termination"
            );
        }

        List<Integer> cutEdgeIds = new ArrayList<>();
        BigInteger cutCapacity = BigInteger.ZERO;
        for (int id = 0; id < input.size(); id++) {
            InputEdge e = input.get(id);
            if (reachable[e.from()] && !reachable[e.to()]) {
                cutEdgeIds.add(id);
                cutCapacity = cutCapacity.add(
                    BigInteger.valueOf(e.capacity())
                );
            }
        }

        // Original flow = residual of the reverse arc in the same pair.
        List<BigInteger> edgeFlows = new ArrayList<>();
        BigInteger[] net = new BigInteger[n];
        Arrays.fill(net, BigInteger.ZERO);

        for (int id = 0; id < input.size(); id++) {
            InputEdge e = input.get(id);
            BigInteger flow =
                originals.get(id).reverse.residual;
            BigInteger capacity =
                BigInteger.valueOf(e.capacity());

            if (flow.signum() < 0
                    || flow.compareTo(capacity) > 0) {
                throw new IllegalStateException(
                    "capacity invariant violated"
                );
            }

            edgeFlows.add(flow);
            net[e.from()] = net[e.from()].add(flow);
            net[e.to()] = net[e.to()].subtract(flow);
        }

        for (int u = 0; u < n; u++) {
            BigInteger expected = u == source
                ? maxFlow
                : u == sink
                    ? maxFlow.negate()
                    : BigInteger.ZERO;

            if (!net[u].equals(expected)) {
                throw new IllegalStateException(
                    "flow conservation invariant violated"
                );
            }
        }
        if (!maxFlow.equals(cutCapacity)) {
            throw new IllegalStateException(
                "max-flow/min-cut certificate failed"
            );
        }

        return new Result(
            maxFlow, edgeFlows, history,
            sourceSide, cutEdgeIds, cutCapacity
        );
    }

    private static String pathText(List<Step> path) {
        List<String> parts = new ArrayList<>();

        for (Step step : path) {
            parts.add(
                step.from() + "->" + step.to()
                + "[" + (step.reverse() ? "R" : "F")
                + step.originalEdgeId() + "]"
            );
        }
        return String.join(" ", parts);
    }

    // Independent oracle: brute-force every cut S containing s, excluding t.
    // Only used for small n in tests.
    private static BigInteger bruteMinCut(
            int n, List<InputEdge> edges,
            int source, int sink) {
        if (n > 12) {
            throw new IllegalArgumentException(
                "min-cut brute force requires n<=12"
            );
        }

        BigInteger best = null;
        int subsets = 1 << n;

        for (int mask = 0; mask < subsets; mask++) {
            if ((mask & (1 << source)) == 0
                    || (mask & (1 << sink)) != 0) {
                continue;
            }

            BigInteger capacity = BigInteger.ZERO;
            for (InputEdge e : edges) {
                boolean fromInS =
                    (mask & (1 << e.from())) != 0;
                boolean toInS =
                    (mask & (1 << e.to())) != 0;

                if (fromInS && !toInS) {
                    capacity = capacity.add(
                        BigInteger.valueOf(e.capacity())
                    );
                }
            }

            if (best == null
                    || capacity.compareTo(best) < 0) {
                best = capacity;
            }
        }
        return best;
    }

    public static void main(String[] args) {
        // Edge order determines the BFS paths in the sample.
        List<InputEdge> main = List.of(
            new InputEdge(0, 3, 3), // ID 0
            new InputEdge(3, 2, 3), // ID 1
            new InputEdge(2, 5, 3), // ID 2
            new InputEdge(0, 1, 1), // ID 3
            new InputEdge(1, 2, 1), // ID 4
            new InputEdge(3, 4, 1), // ID 5
            new InputEdge(4, 5, 1)  // ID 6
        );

        Result a = solve(6, main, 0, 5);
        System.out.println("Main max flow: " + a.maxFlow());

        for (int i = 0; i < a.augmentations().size(); i++) {
            Augment augment = a.augmentations().get(i);
            System.out.println(
                "Augment " + (i + 1)
                + ": delta=" + augment.delta()
                + " path=" + pathText(augment.path())
            );
        }

        System.out.println(
            "Main edge flows: " + a.edgeFlows()
        );
        System.out.println(
            "Main source side: " + a.sourceSide()
        );
        System.out.println(
            "Main cut IDs: " + a.cutEdgeIds()
        );
        System.out.println(
            "Main cut capacity: " + a.cutCapacity()
        );

        // Two parallel edges, opposing original edge, and self-loop.
        List<InputEdge> mixed = List.of(
            new InputEdge(0, 1, 2),
            new InputEdge(0, 1, 3),
            new InputEdge(1, 2, 5),
            new InputEdge(2, 1, 7),
            new InputEdge(1, 1, 4)
        );

        Result b = solve(3, mixed, 0, 2);
        System.out.println(
            "Mixed max flow: " + b.maxFlow()
        );
        System.out.println(
            "Mixed edge flows: " + b.edgeFlows()
        );
        System.out.println(
            "Mixed cut capacity: " + b.cutCapacity()
        );

        // Total flow exceeds Long.MAX_VALUE even though each edge is valid.
        List<InputEdge> huge = List.of(
            new InputEdge(0, 1, Long.MAX_VALUE),
            new InputEdge(0, 1, Long.MAX_VALUE)
        );
        Result big = solve(2, huge, 0, 1);
        System.out.println(
            "Huge max flow: " + big.maxFlow()
        );

        Result empty = solve(3, List.of(), 0, 2);
        System.out.println(
            "Empty max flow: " + empty.maxFlow()
        );
        System.out.println(
            "Empty min-cut capacity: " + empty.cutCapacity()
        );

        boolean negativeRejected = false;
        try {
            solve(
                2, List.of(new InputEdge(0, 1, -1)),
                0, 1
            );
        } catch (IllegalArgumentException expected) {
            negativeRejected = true;
        }
        System.out.println(
            "Negative capacity rejected: "
            + negativeRejected
        );

        boolean sameVertexRejected = false;
        try {
            solve(2, List.of(), 0, 0);
        } catch (IllegalArgumentException expected) {
            sameVertexRejected = true;
        }
        System.out.println(
            "Source equals sink rejected: "
            + sameVertexRejected
        );

        Random random = new Random(328L);
        int checked = 0;

        for (int trial = 0; trial < 300; trial++) {
            int n = 2 + random.nextInt(6);
            int m = random.nextInt(15);
            List<InputEdge> edges = new ArrayList<>();

            for (int id = 0; id < m; id++) {
                int u = random.nextInt(n);
                int v = random.nextInt(n);
                long capacity = random.nextInt(8);
                edges.add(new InputEdge(u, v, capacity));
            }

            int source = 0;
            int sink = n - 1;
            Result result = solve(n, edges, source, sink);
            BigInteger oracle =
                bruteMinCut(n, edges, source, sink);

            if (!result.maxFlow().equals(oracle)
                    || !result.cutCapacity().equals(oracle)) {
                throw new AssertionError(
                    "min-cut mismatch at trial " + trial
                );
            }
            checked++;
        }
        System.out.println(
            "Random min-cut comparisons: " + checked
        );
    }
}
```

Save as UTF-8, compile, and run on **JDK 17 or newer**:

```bash
javac -encoding UTF-8 ResidualAugmentingPathDemo.java
java ResidualAugmentingPathDemo
```

**Expected output (deterministic with the given edge order):**

```text
Main max flow: 4
Augment 1: delta=3 path=0->3[F0] 3->2[F1] 2->5[F2]
Augment 2: delta=1 path=0->1[F3] 1->2[F4] 2->3[R1] 3->4[F5] 4->5[F6]
Main edge flows: [3, 2, 3, 1, 1, 1, 1]
Main source side: [0]
Main cut IDs: [0, 3]
Main cut capacity: 4
Mixed max flow: 5
Mixed edge flows: [2, 3, 5, 0, 0]
Mixed cut capacity: 5
Huge max flow: 18446744073709551614
Empty max flow: 0
Empty min-cut capacity: 0
Negative capacity rejected: true
Source equals sink rejected: true
Random min-cut comparisons: 300
```

### 11.1. Reading F/R Notation in the Augmentation History

In the output:

```text
3->2[F1]
```

means traversing the **forward residual arc of original edge ID 1**, thereby increasing flow on `3\to2`.

Meanwhile:

```text
2->3[R1]
```

means traversing the **reverse residual arc of that same original edge ID 1**, thereby **decreasing** flow on `3\to2`. This is **not** a real edge `2\to3` with a new ID.

Edge ID 1 goes from `f=0` to `f=3` on the first augmentation, then to `f=2` on the second. `Main edge flows` confirms this retraction.

### 11.2. Why Is the Main Cut S=[0]?

After two augmentations, both edges leaving the source (`0\to3` and `0\to1`) are saturated, so no positive arc remains from `0` to any other vertex in the residual network. The final residual BFS reaches only `S=\{0\}`.

The original edges crossing the cut `S\to T` are ID 0 of capacity `3` and ID 3 of capacity `1`, totaling `4`. The flow is also `4`, so by the max-flow/min-cut theorem, the result is optimal.

### 11.3. Why Check Flow Conservation with `net`?

In the code:

```java
net[e.from()] = net[e.from()].add(flow);
net[e.to()] = net[e.to()].subtract(flow);
```

`net[u]` is the **net outgoing flow** from `u`. After summing over all original edges:

- `net[source]=maxFlow`.
- `net[sink]=-maxFlow`.
- Every `net[u]=0` at intermediate vertices.

This check is independent of the number of augmentations and the directions of individual residual arcs. For a self-loop `u\to u`, the same edge adds to and immediately subtracts from `net[u]`, which is right because it creates no net flow.

### 11.4. Why Use BigInteger?

Two parallel edges from `0` to `1`, each with capacity `Long.MAX_VALUE`, can both be fully utilized; the result is:

\[
2\cdot 9223372036854775807
=18446744073709551614.
\]

A signed `long` cannot represent this sum. The code uses `BigInteger` for **residuals, bottlenecks, total flow, cut total, and conservation certificate**, preventing overflow.

### 11.5. Why Is `mixed` Unaffected by the Opposing Original Edge?

In `mixed`, original edge ID 3 is `2\to1` of capacity `7`; edge ID 2 is `1\to2` of capacity `5`. Each original edge produces a **separate residual pair**, sharing no Arc objects.

The result gives flow `5` on ID 2 and `0` on ID 3, even though both share the same endpoints in opposite directions. Self-loop ID 4 `1\to1` also has flow `0`. The two parallel edges IDs 0 and 1 send `2+3=5`.

### 11.6. Verifying Result Dimensions

`Result.edgeFlows()` has exactly one value per **original edge ID**. `Result.augmentations()` has one entry per successful BFS. `sourceSide()` contains the vertices on the `S` side of the final min-cut; `cutEdgeIds()` lists **original edges from `S` to `T`**, excluding auto-generated reverse residual arcs.

`solve` re-checks feasibility and max-flow/min-cut before returning, so if a code edit breaks conservation or residual pair updates, the program is likely to catch it with an exception.

## 12. Proof of Correctness for Augmenting-Path Max Flow

### 12.1. Invariant Before Each BFS

Before each BFS:

1. For every original edge `e`, `0\le f_e\le c_e`.
2. Every intermediate vertex conserves flow.
3. Forward residual is `c_e-f_e` and reverse residual is `f_e`, both nonnegative.
4. `maxFlow` equals the net flow leaving the source.
5. Forward/reverse Arc pairs reference each other properly, and the sum of residuals in a pair equals the original capacity.

**Base case:** initially `f_e=0`, forward residual equals `c_e`, and reverse residual equals `0`, so all invariants hold; flow value is `0`.

### 12.2. Augmentation Preserves Invariants

If BFS finds a residual path `P`, all of its arcs have positive residual. Choosing `\Delta` as the minimum residual along the path guarantees `\Delta>0`.

For each arc on the path, subtract from the traversed arc's residual and add to its opposite arc's residual. This corresponds to:

- Increasing `f_e` on original edges traversed forward.
- Decreasing `f_e` on original edges traversed in reverse.

Because `\Delta` does not exceed the residual in the adjustment direction, the new flow stays in `[0,c_e]`. At intermediate vertices, the net effects of one incoming step and one outgoing step balance out. The flow value increases by exactly `\Delta`.

Hence all invariants hold after each augmentation.

### 12.3. Termination Implies Optimality

When BFS fails, let `S` be the set of vertices still reachable via positive residual arcs. Section 8.2 proved that every original edge from `S` to `T` is saturated and every original edge from `T` to `S` has flow `0`. Thus:

\[
|f|=c(S,T).
\]

No feasible flow can exceed the capacity of that cut, so the current flow is **globally maximum**. This completes the termination–optimality proof.

### 12.4. Why Does the Algorithm Actually Terminate?

With nonnegative integer capacities, each augmentation sends a positive integer amount and the flow value strictly increases. The flow value is upper-bounded by the total capacity of edges leaving the source, so even arbitrary-path Ford–Fulkerson terminates in finitely many steps (though possibly very many).

Edmonds–Karp specifically guarantees `O(VE)` augmentations via BFS distance and arc-saturation analysis, giving a polynomial complexity of `O(VE^2)`.

### 12.5. What If You Only Need the Max-Flow Value?

If printing the augmenting-path history is unnecessary, you can **omit `history`** to reduce memory to `O(V+E)` for the residual network and BFS structures. `maxFlow` is still updated by each `\Delta`, and the final min-cut can still be extracted.

Storing all augmenting paths in full can take an extra `O(V)` Steps per augmentation across up to `O(VE)` augmentations; in the worst case, the **history** alone can occupy up to `O(V^2E)` Step objects. The demo program intentionally keeps history to clearly illustrate reverse edges.

## 13. Complexity and Practical Algorithm Selection

Let `V=|V|` and `E=|E|`, counting **physical edges** in the input; the residual network has **`2E` arcs**, including those with residual capacity `0`.

| Operation | Time | Memory |
|---|---|---|
| Validate and build residual network | `O(V+E)` | `O(V+E)` |
| One BFS for augmenting path | `O(V+E)` | `O(V)` for parent/queue |
| One path update | `O(V)` worst case | `O(V)` if storing path Steps |
| Edmonds–Karp augmentations | `O(VE)` | Depends on history logging |
| Full Edmonds–Karp | `O(VE^2)` | `O(V+E)` without history logging |
| Construct final min-cut from reachable | `O(V+E)` | `O(V+E)` result/structures |
| Brute-force min-cut oracle | `O(2^V(V+E))` or `O(2^VE)` depending on implementation | `O(V+E)` |

With `BigInteger`, each addition/subtraction/comparison has bit complexity depending on the bit length of capacities and totals; the `O(VE^2)` formula here counts network operations, not exact bit cost for arbitrarily large integers.

### Potentially Faster Algorithms

- **Dinic:** uses BFS to build a level graph and finds blocking flows; typically more efficient than Edmonds–Karp on many networks. Common general bound `O(V^2E)`, with improvements on special network classes.
- **Push–relabel:** does not necessarily send flow along full augmenting paths at each step, instead maintaining a preflow and vertex heights; has polynomial guarantees and is often strong on certain network shapes.
- **Edmonds–Karp:** easy to read, easy to prove, and well-suited for learning residual networks/reverse edges or medium-sized problems.

Regardless of the algorithm used, the concepts of **residual capacity and the ability to undo flow** remain fundamental.

## 14. Independent Verification via Brute-Force Cut Enumeration

A good test suite should not just run Edmonds–Karp twice and compare the two outputs. Both runs could suffer from the same bug.

**Independent oracle:** for small networks, iterate over **every subset `S\subset V`** satisfying `s\in S` and `t\notin S`, compute:

\[
capacity(S,V\setminus S)
=\sum_{u\in S,v\notin S}c(u,v).
\]

Take the minimum over all sets `S`. This is **min-cut by definition**, without running augmenting BFS or residual-network updates.

By the max-flow/min-cut theorem, the brute-force min-cut result must equal the max-flow value from the algorithm.

### 14.1. Three-Layer Cross-Checking

For each test network:

1. **Value:** `maxFlow==minCutOracle`.
2. **Per-original-edge flow:** each `f_e` in `[0,c_e]`.
3. **Conservation:** for every intermediate vertex, total inflow equals total outflow; source and sink carry net flow `\pm maxFlow`.
4. **Final cut certificate:** `cutCapacity==maxFlow` and `sourceSide` contains source but not sink.
5. **Augmenting paths:** every step uses an arc with positive residual at the time of selection; `\Delta` does not exceed bottleneck.
6. **Reverse edges:** if a step is of type `R`, the corresponding ID must be an original edge whose flow can be **reduced** at that moment.

End-to-end checks alone cannot catch every internal bug, but combining **brute-force oracle + flow invariants + augmentation history** provides strong coverage on small networks.

### 14.2. Seeded Random Tests

The Java program uses `Random(328L)` to generate **300 directed networks** with:

- `n` from `2` to `7`.
- Edge count `m` from `0` to `14`.
- Integer capacities from `0` to `7`.
- Endpoints chosen independently, which can produce **parallel edges, opposing real edges, self-loops, and capacity-0 edges**.
- Source `0` and sink `n-1`.

Each network is solved by Edmonds–Karp and checked against **every valid cut** via brute force. The code also self-verifies capacity/conservation/cut certificate inside `solve`.

**Randomized testing does not replace proof.** However, bugs like “merging reverse edge with real edge”, “forgetting to update reverse”, “checking only original edges”, or “wrong cut sum” will typically surface when compared against an independent oracle.

### 14.3. Fixed Cases Worth Including

```text
1. Network with no edges: maxFlow = 0.
2. Edges exist, but no path from s to t: 0.
3. Single edge s->t capacity 5: maxFlow = 5.
4. Two parallel edges s->t capacities 2 and 3: maxFlow = 5.
5. Both u->v and v->u as distinct original edges.
6. Self-loop u->u, must not be confused with s-t flow.
7. Capacity-0 edge.
8. Long path with small bottleneck.
9. Multiple paths competing for one edge.
10. Section 5 example: second augmenting path needs reverse to fix first choice.
11. Section 6 example: Edmonds-Karp BFS actually uses reverse.
12. Total max flow > Long.MAX_VALUE from valid edges.
13. Negative capacity: must be rejected.
14. Out-of-range vertex index: must be rejected.
15. source == sink: handle according to API contract.
16. Multiple min-cuts of the same capacity: accept any valid certificate.
```

## 15. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Not creating reverse residual edges | Cannot undo old flow, may stop below optimum | Create a **forward–reverse Arc pair** per original edge |
| Treating a reverse edge as a real opposing edge | Misinterprets solution, may output paths nonexistent in original graph | Distinguish **residual update steps** from **physical edges** |
| Using original edge `v→u` as reverse of `u→v` | Two independent capacities get coupled improperly | Dedicated reverse pair for **each original edge ID** |
| Collapsing parallel edges into a boolean flag | Loses capacity and corrupts per-edge flow | Keep each edge with its own ID |
| Storing only parent vertex in BFS | Unknown which arc was selected when multiple share endpoints | Store **parentArc[v]** or specific edge ID/index |
| Updating only `forward.residual-=delta` | Loses ability to undo later | Simultaneously do `reverse.residual+=delta` |
| Augmenting by more than min residual on path | Negative residual capacity, capacity violation | Use bottleneck `min` |
| Increasing flow on a reverse arc as if adding original flow in the same direction | Original flow may violate bounds or break conservation | Going reverse ⇒ **decrease** flow of original edge |
| BFS traversing `0`-residual arcs | Creates bogus paths, possible infinite loop | Traverse only `residual>0` arcs |
| Stopping because original graph ran out of unsaturated paths | Misses residual paths containing reverse edges | Search in the **full residual network** |
| Not marking visited in BFS | Can cycle, overwrite parents, non-simple paths | Mark visited upon enqueueing |
| Setting `parentVertex[source]=-1` and letting BFS revisit source | Can create cycles in parent pointers | Set `parent[source]=source` |
| Not checking `source!=sink` | Empty path and undefined bottleneck | Reject in API or define explicit policy |
| Accepting negative capacity | Residual/flow lacks standard meaning | Validate `capacity>=0` |
| Computing maxFlow as sum of flows on all edges | Counts one unit multiple times across segments | Use net source flow or sum of `\Delta` |
| Forgetting incoming edges to source when computing net flow | Flow value may be wrong | `outflow(s)-inflow(s)` |
| Computing cut using reverse residual arcs | Not the cut capacity of the original graph | Sum only **original edge capacities S→T** |
| Including T→S edges in cut capacity | Reports wrong upper bound | Take only original edges from `S` to `T` |
| Forgetting to verify conservation | May return numbers that are not a feasible flow | Check inflow/outflow sums at every vertex |
| Using `long` for total when many large edges exist | Overflow and wrong maximum value | `BigInteger` or proven types/bounds |
| Using `double` with exact `residual>0` check | Floating-point noise creates phantom residuals | Specify epsilon / numeric policy |
| Confusing Edmonds–Karp BFS with min-cost flow | Optimizes wrong objective | BFS optimizes **arc count on augmenting path**, not cost |
| Claiming no residual path remains without checking reverse edges | Termination–optimality proof invalid | Base reachability on the **full residual network** |
| Storing entire augmenting-path history on huge graphs | Large memory footprint | Store history only for debugging/illustration |
| Using randomness without a fixed seed | Hard to reproduce failures | Print/fix seed, edge list, and input order |

## 16. Practice Questions with Answers

**Question 1 — Residual capacity.** Original edge `u\to v` has capacity `12` and current flow `5`. What are the forward and reverse residuals?

*Answer:* forward residual `12-5=7`, reverse residual `5`.

**Question 2 — Undo.** From the state above, a residual path traverses `v\to u` with bottleneck `3`. What are the new original flow and two residuals?

*Answer:* original flow decreases from `5` to `2`; forward residual increases from `7` to `10`; reverse residual decreases from `5` to `2`.

**Question 3 — Bottleneck.** A residual path has capacities `[8,2,6,9]`. What is the maximum augmentation in one step?

*Answer:* `2`; augmenting by `3` would exceed the capacity of the second arc.

**Question 4 — Flow value.** Sending `4` units along a path of `5` edges increases max flow by how much?

*Answer:* increases by `4`, not `20`. Value is the net quantity across source/sink.

**Question 5 — Why reverse edges?** On network `s\to a,s\to b,a\to b,a\to t,b\to t` each of capacity `1`, after augmenting `s\to a\to b\to t`, state the second augmenting path.

*Answer:* `s\to b\to a\to t`, where `b\to a` is the reverse residual arc of original edge `a\to b`.

**Question 6 — Total flow after undo.** After the two augmentations in Question 5, what is the flow on `a\to b` and what is max flow?

*Answer:* flow `a\to b=0`; max flow `=2`. The final flow decomposes into `s\to a\to t` and `s\to b\to t`, one unit each.

**Question 7 — Real opposing edges.** Input has `u\to v` capacity `4` and `v\to u` capacity `6`. How many residual Arc objects must be created under the separate-pair model?

*Answer:* **4 Arcs**: 2 original forward + 2 reverse. Do not share a reverse arc with the opposing physical edge.

**Question 8 — BFS reverse.** In the six-vertex example, why is step `2\to3` in the second augmenting path labeled `R1`?

*Answer:* because it is the reverse residual arc of original edge ID 1 `3\to2`. It reduces flow on ID 1 from `3` to `2`.

**Question 9 — Conservation check.** In Section 6's example, vertex `2` receives `2` from `3` and `1` from `1`, then sends `3` to `5`. Is conservation violated?

*Answer:* no; total inflow `3` equals total outflow `3`. Value `net[2]=0`.

**Question 10 — Upper bound.** If the source has only two outgoing edges of capacities `3` and `1`, and no other edges leave the source, can max flow exceed `4`?

*Answer:* no, cut `S=\{s\}` has capacity `4`, so every flow is `\le4`.

**Question 11 — Min-cut.** After Edmonds–Karp stops, what properties does the set `S` of residual-reachable vertices have?

*Answer:* contains the source, excludes the sink. All original edges `S\to T` are saturated, and all original edges `T\to S` have flow `0`; therefore `maxFlow=c(S,T)`.

**Question 12 — Zero capacity.** Can an original edge of capacity `0` be traversed in an augmenting path?

*Answer:* no, because its initial forward residual is `0` and it cannot carry positive flow. It remains a valid input edge and may appear in the cut-edge list with contribution `0`.

**Question 13 — BigInteger.** Two parallel edges `s\to t`, each with capacity `Long.MAX_VALUE`: what is the max flow?

*Answer:* `18446744073709551614`. It cannot be stored in a signed `long`.

**Question 14 — Ford–Fulkerson vs. Edmonds–Karp.** What is the core difference in augmenting-path selection?

*Answer:* Ford–Fulkerson allows picking **any residual path** (e.g., DFS), whereas Edmonds–Karp uses **BFS to pick a path with the fewest arcs**. Both must use the full residual network and update reverse arcs.

**Question 15 — Disconnected s-t.** If there is no augmenting path from initial flow `0`, what is the answer?

*Answer:* max flow `0`; a cut of capacity `0` is certified by the reachable set `S` in the residual network.

**Question 16 — Proof.** Explain why “no augmenting path remains” proves global maximum flow, not merely a local optimum.

*Answer:* let `S` be the set reachable from source via positive residual arcs. All original edges `S\to T` are saturated and all `T\to S` edges carry flow `0`, so `|f|=c(S,T)`. Every feasible flow is `\le c(S,T)`, so `f` is globally optimal.

**Question 17 — Independent oracle.** For networks of up to `8` vertices, brute-force every set `S` containing source and excluding sink; sum capacities of original edges from `S` to the complement and take the minimum. Compare with Edmonds–Karp.

*Answer expected:* both results match on every valid network, including parallel edges, opposing real edges, self-loops, capacity `0`, and unreachable sinks.

## 17. Checklist When Implementing Max Flow

1. Is the input a **directed network**? Does every edge have capacity `\ge0`?
2. Are source and sink **valid and distinct**?
3. Is there **one forward/reverse pair** per **original edge**, including parallel and opposing real edges?
4. Do Arc objects reference **their true reverse partner**, even for self-loops?
5. Does BFS/DFS search for paths in the **residual network**, traversing only `residual>0` arcs?
6. Is the **specific parent arc** stored (not just parent vertex) so the right edge is updated?
7. Is the bottleneck the **min residual** along the found residual path?
8. Does each augmentation update **`arc.residual-=delta`** and **`arc.reverse.residual+=delta`**?
9. Do you remember that traversing a reverse arc **reduces flow on the original edge** rather than creating a new original edge?
10. Is `\Delta` added to the flow value once per augmenting path?
11. Are original flows `0\le f_e\le c_e` and conservation at intermediate vertices verified?
12. When no augmenting path remains, is `S` found via reachability from source in the **final residual network**?
13. Is min-cut capacity computed solely from **original edges `S\to T`**, excluding residual arcs and `T\to S` edges?
14. Is **`maxFlow=cutCapacity`** verified?
15. Can the numeric type hold the sum of capacities across many edges? Should `BigInteger` be used?
16. If only the value is needed, can **history be omitted** to save memory?
17. Have you tested a case where **reverse actually occurs** and cross-checked with **brute-force min-cut**?
18. Have you distinguished max flow from **min-cost flow** or weighted shortest paths?

## Key Takeaways

For each original edge `e=(u,v)` with capacity `c_e` and flow `f_e`:

\[
\boxed{r(u\to v;\,e)=c_e-f_e,\qquad
r(v\to u;\,e)=f_e.}
\]

An **augmenting path** is a path `s\rightsquigarrow t` in the **residual network** consisting of arcs with positive residual. Augmentation amount:

\[
\boxed{\Delta=\min_{a\text{ on path}}r(a).}
\]

For each arc on the path: **subtract `\Delta` from the traversed arc, add `\Delta` to its corresponding reverse arc**. Traversing a reverse arc means **undoing part of the original flow**, enabling rerouting so earlier path choices never trap the algorithm.

Edmonds–Karp uses **BFS** to select shortest augmenting paths by arc count, with a standard time bound of **`O(VE^2)`**. When no augmenting path remains, the vertices reachable from the source in the residual network define a cut `(S,T)` with:

\[
\boxed{|f|=c(S,T).}
\]

By the **max-flow/min-cut** theorem, this certifies that the flow is **globally maximum**. Four core ideas to retain: **forward residual = room to increase; reverse residual = room to retract; bottleneck = safe augmentation amount; no residual path = optimal.**
