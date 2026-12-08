# Auditing Feasibility, Flow Value, and Solution Cost

In **network flow**, an algorithm can print a very convincing number and still be wrong if the returned flow **exceeds an edge capacity, fails conservation at an intermediate vertex, miscomputes the flow value due to edges entering the source**, or **omits the cost of flow-carrying edges**. Even when all constraints hold, we have only proven a **feasible flow**, not necessarily a **maximum flow** or a **minimum-cost flow**.

The lesson **“Auditing Feasibility, Flow Value, and Solution Cost”** builds a verification procedure **independent of the flow-finding algorithm**, applicable to directed networks with capacities, **optional lower bounds**, and per-unit flow costs. Three questions must be distinguished:

1. **Is the flow feasible?** Every edge satisfies its lower–upper bounds; all intermediate vertices conserve flow; source and sink have consistent net balances.
2. **What are the flow value and total cost?** The value equals the **net flow across the source/sink**, and total cost is summed over **all original edges**, not residual edges.
3. **Is there an optimality certificate?** No `s→t` augmenting path in the **residual network** certifies maximum flow value; no **negative cycle anywhere in the global residual network** certifies minimum cost **among flows of the same value**.

The content covers definitions, formulas, valid–invalid examples, auditing networks with lower bounds, max-flow/min-cut conditions, min-cost certificates via negative cycles, differences between **max flow** and **min-cost max-flow**, overflow-safe arithmetic rules, a **standalone Java 17+ program**, cross-checks against exhaustive enumeration on small instances, common pitfalls, and exercises with answers.

**Clear scope limitation:** The sample Java program is a **flow auditor**, not a solver for finding optimal flows on large networks. It takes a **candidate flow** produced by any algorithm, checks feasibility, and verifies optimality using the residual network. The brute-force enumerator serves only as an oracle for tiny networks.

## 1. Network Model, Notation, and Assumptions

Given a directed network `G=(V,E)` with:

- `n=|V|` vertices numbered 0..n−1;
- source `s` and sink `t`, `s≠t`;
- each **individually indexed original edge** `e=(u,v)`, lower capacity `l_e` and upper capacity `u_e`, `0≤l_e≤u_e`;
- unit cost `c_e`, which may be **negative, 0, or positive**;
- integer flow `f_e` on the edge.

Within the scope of this lesson, the net flow value from source to sink must be **nonnegative**: `F≥0`. Total cost may be negative.

**Common point of confusion:** Notation `u_e` denotes an edge's **upper capacity**, whereas u in (u,v) denotes the **tail vertex**; they are completely different quantities.

An edge may be:

- A regular edge from u to v, u≠v.
- **Parallel edges**: multiple original edges sharing endpoints u,v; **each must be stored separately** if they differ in capacity or cost.
- **Self-loop u→u**: flow on a self-loop both enters and leaves the same vertex, so it does not alter net vertex balance; however, it can still **contribute cost** and form a negative residual cycle.

This is a **lower-bounded** model; traditional max flow is the special case where `l_e=0` for every edge.

### 1.1. Flow as a Vector Indexed by Original Edges

Suppose the edge list is:

```text
e0: 0 -> 1, cap [0,3], cost 2
e1: 0 -> 2, cap [0,2], cost 4
e2: 1 -> 2, cap [0,2], cost -1
```

The vector `f=[2,1,1]` means:

- Edge **e0** carries flow 2;
- Edge **e1** carries flow 1;
- Edge **e2** carries flow 1.

If two edges share endpoints u,v, you must not use a map `(u,v)→flow` where one overwrites the other. Each original edge is a separate array entry; the ordering of `f` must match `edges`.

### 1.2. Three Layers of Verification

| Layer | What must be proven | Result if passed |
| --- | --- | --- |
| **Feasibility** | Edge bounds, conservation, and source–sink | `f` is a valid flow |
| **Value & cost** | Net flow and sum `f_e c_e` | Accurate `F,C` values |
| **Optimality** | No remaining improvement under stated objective | Certificate for max-flow, min-cost at F, or both |

**Minimum cost at value F** and **maximum flow** are two separate questions. A flow may achieve both, one of the two, or neither.

## 2. Checking Capacities: Every Edge Must Satisfy Its Bounds

For each edge e:

```text
lower[e] <= flow[e] <= upper[e]
```

If the problem specifies no lower bounds, set `lower[e]=0`, i.e., `0≤flow[e]≤capacity[e]`.

Example:

```text
Edge e0: lower=1, upper=3

flow[e0]=1  -> valid
flow[e0]=2  -> valid
flow[e0]=3  -> valid
flow[e0]=0  -> INVALID, below lower
flow[e0]=4  -> INVALID, above upper
```

### 2.1. Checking in the Proper Order

When auditing, validate the input structure first:

- `n≥2`, `s,t` in [0,n−1], `s≠t`;
- each edge has valid endpoints;
- `lower≥0` and `upper≥lower`;
- the flow array has **length strictly equal to the number of original edges**.

Next, iterate through every edge and check `lower≤flow≤upper`. If any edge fails, **stop auditing**: computing F/C beyond that point cannot establish a feasible flow.

**Never merge bounds of parallel edges and check only their sum.** For instance, if e0 has cap 1 and e1 has cap 5 both connecting 0→1, candidate `f0=2,f1=0` has sum 2≤6 yet **violates e0's individual capacity**.

### 2.2. Why Is Checking Capacities Alone Not Enough?

Suppose an algorithm outputs:

```text
0 -> 1: flow=3, upper=3
1 -> 2: flow=1, upper=3
```

Every edge respects its upper bound. Yet intermediate vertex 1 receives **3** units and forwards only **1** unit: **flow conservation fails**, so the result is still invalid. We must check conservation next.

## 3. Checking Flow Conservation at Vertices

Define the net balance at vertex v:

```text
balance[v] =
    SUM_{e leaving v} flow[e]
  - SUM_{e entering v} flow[e]
```

Under this **out−in** convention:

- For every **intermediate vertex** v≠s,t:

  ```text
  balance[v] = 0
  ```

- For source s:

  ```text
  balance[s] = F
  ```

- For sink t:

  ```text
  balance[t] = -F
  ```

With F≥0 under this lesson's convention.

### 3.1. Computing Balances in a Single Pass Over Edges

Initialize `balance[v]=0` for all v. For each edge e=(u,v) carrying `f_e`:

```text
balance[u] += f_e
balance[v] -= f_e
```

If u=v (a self-loop), the two updates hit the **same vertex** and cancel out: correct, since a self-loop neither produces nor consumes net flow.

For an n-vertex, m-edge graph, computing balances takes **O(n+m)** time.

**Overflow warning:** Even if each `f_e` fits in `long`, summing many incident edges at one vertex can exceed `long`. The Java code uses **BigInteger** for balances so correctness is preserved on networks with many large edges.

### 3.2. Total Sum of Balances Always Equals 0

Each edge adds `+f_e` to its tail and `−f_e` to its head, so:

```text
SUM_{v in V} balance[v] = 0
```

This is a useful sanity invariant. If all intermediate vertices have balance=0, then:

```text
balance[s] + balance[t] = 0
```

Nevertheless, a practical auditor should still check both source and sink **explicitly** to emit clear diagnostics and catch sign mistakes.

### 3.3. Incoming Edges at the Source and Outgoing Edges at the Sink Are Allowed

Many textbook illustrations show only outgoing edges at the source and incoming edges at the sink, but the general flow model **does not require** this.

Example:

```text
0 = source, 2 = sink

e0: 0 -> 2, flow=5
e1: 2 -> 0, flow=2
```

The net flow value is:

```text
F = out(0) - in(0) = 5 - 2 = 3

Check from sink:
in(2) - out(2) = 5 - 2 = 3
```

Summing only edges **leaving the source** reports F=5, which is **wrong**. Likewise, summing only edges entering the sink without subtracting outgoing edges from the sink is wrong.

## 4. Flow Value F and Cost C

Once validity is confirmed:

### 4.1. Flow Value

```text
F = SUM_{e leaving s} f_e
  - SUM_{e entering s} f_e

  = SUM_{e entering t} f_e
  - SUM_{e leaving t} f_e
```

This is the **net flow value**. In this lesson's model, if F is negative, the candidate falls outside the nonnegative `s→t` flow class specified; one may need to swap s and t or use a different model if negative values are permitted.

### 4.2. Total Cost

Each original edge e has unit cost `c_e`. Carrying `f_e` units contributes `f_e c_e`. Total cost:

```text
C(f) = SUM_{e in E_original} f_e * c_e
```

Keep in mind:

- Cost can be **negative** when an edge has negative cost and positive flow.
- Edges with **flow=0** contribute nothing to cost.
- Edges **with lower bounds** may be forced to carry flow; that mandatory minimum flow **still contributes cost**.
- A **self-loop** carrying flow must still be included in `f_e c_e`.
- **Residual reverse edges** are **not new original edges**, so they must not be added a second time to the final cost.
- To prevent overflow in `flow×cost` and when summing large products, use `BigInteger` when **exact arithmetic** is required.

### 4.3. Multi-Criteria Objectives

Three common objectives:

1. **Max flow:** Maximize `F`; cost is not part of the optimization criterion.
2. **Min-cost flow of required value K:** Constrain `F=K`, then minimize `C(f)`.
3. **Min-cost max-flow:** First maximize `F`, then among flows of maximum F, minimize `C(f)`.

**Do not conflate** these three goals. For instance, a flow F=4,C=14 may be minimum-cost among value-4 flows yet fail to be a max-flow if the network allows F=6. Conversely, F=6,C=32 may be maximum, yet still requires a min-cost certificate at F=6 before being declared min-cost max-flow.

## 5. Basic Network Example: Valid Flows with Different Costs

Given a 4-vertex network s=0,t=3 with six edges having **lower bounds equal to 0**:

| id | Edge | lower | upper | cost |
| --- | --- | ---: | ---: | ---: |
| e0 | 0→1 | 0 | 3 | 2 |
| e1 | 0→2 | 0 | 2 | 4 |
| e2 | 1→2 | 0 | 2 | −1 |
| e3 | 1→3 | 0 | 2 | 3 |
| e4 | 2→3 | 0 | 3 | 1 |
| e5 | 0→3 | 0 | 1 | 10 |

Directions and costs diagram:

```text
       (2, cap 3)       (3, cap 2)
  0 ----------------> 1 ----------------> 3
  |                    |                  ^
  |                    | (-1, cap 2)      |
  | (4, cap 2)         v                  | (1, cap 3)
  +------------------> 2 -----------------+
  |
  +-------------------------------------> 3
              (10, cap 1)

Each label = (cost/unit, upper capacity)
```

### 5.1. Flow A: Valid, F=4, C=20

```text
f_A = [2, 2, 0, 2, 2, 0]
```

Check conservation:

```text
0: out 2+2 = 4               => balance[0]=+4
1: in 2, out 0+2=2           => balance[1]=0
2: in 2+0=2, out 2           => balance[2]=0
3: in 2+2+0=4                => balance[3]=-4
```

Cost:

```text
C_A = 2*2 + 2*4 + 0*(-1)
    + 2*3 + 2*1 + 0*10
    = 4+8+0+6+2+0
    = 20
```

No edge exceeds its capacity. Thus **A is a feasible flow** with F=4,C=20. However, we cannot yet assert A is optimal.

### 5.2. Flow B: Same F=4 with Lower Cost, C=14

```text
f_B = [3, 1, 2, 1, 3, 0]
```

Check:

```text
0: out 3+1=4                 => +4
1: in 3, out 2+1=3           =>  0
2: in 1+2=3, out 3           =>  0
3: in 1+3+0=4                => -4
```

Cost:

```text
C_B = 3*2 + 1*4 + 2*(-1)
    + 1*3 + 3*1 + 0*10
    = 6+4-2+3+3
    = 14
```

Because A and B share value F=4 yet `14<20`, A is **definitely not a min-cost flow of value 4**. Is B truly min-cost? We need a certificate confirming no negative residual cycle remains, or a full-enumeration check; we test this next.

### 5.3. Flow C: F=6, C=32

```text
f_C = [3, 2, 1, 2, 3, 1]
```

Check:

```text
0: out 3+2+1=6               => +6
1: in 3, out 1+2=3           =>  0
2: in 2+1=3, out 3           =>  0
3: in 2+3+1=6                => -6
```

Cost:

```text
C_C = 3*2 + 2*4 + 1*(-1)
    + 2*3 + 3*1 + 1*10
    = 6+8-1+6+3+10
    = 32
```

Every edge leaving source 0 has hit its upper bound: e0=3,e1=2,e5=1. Hence flow value cannot exceed 6; C achieves F=6 and **is a max flow**.

However, seeing the source run out of capacity still does not prove **min-cost at F=6**. In this tiny example, the capacities uniquely determine the F=6 flow, yet in larger networks with alternative routes we must check for **negative residual cycles**.

### 5.4. Cross-Checking Exhaustive Enumeration on the Small Network

Enumerating all integer flow vectors within edge bounds, then filtering by vertex conservation:

| Value F | Minimum cost at F |
| ---: | ---: |
| 0 | 0 |
| 1 | 2 |
| 2 | 4 |
| 3 | 9 |
| 4 | 14 |
| 5 | 22 |
| 6 | 32 |

Therefore:

- `F_max=6`.
- Min-cost flow requiring F=4 has `C_min=14`.
- Min-cost max-flow has pair `(F,C)=(6,32)`.

**Enumeration is only reasonable for tiny samples.** Never use brute force as a substitute for flow algorithms on large data; the number of vectors can be `∏(upper−lower+1)`, growing exponentially with the number of edges.

## 6. Auditing Maximum Flow via the Residual Network

Given an **already feasible** flow f, each original edge e=(u,v) with bounds [l,u] yields up to two residual arcs:

- **Forward residual u→v** if `f_e<u_e`, with residual capacity `u_e−f_e`.
- **Reverse residual v→u** if `f_e>l_e`, with residual capacity `f_e−l_e`.

This is the exact adjustment for **lower bounds**. Without lower bounds, reverse residual capacity is `f_e`; when lower>0, flow cannot be pushed back below lower.

```text
Original edge u -> v, lower=1, upper=5, flow=3:

Forward residual u -> v: cap=5-3=2
Reverse residual v -> u: cap=3-1=2
```

### 6.1. Why Do Reverse Residual Arcs Exist?

A reverse residual arc **does not have to correspond to a physical edge** in the original graph. It represents the right to **reduce previously assigned flow on the original edge**, e.g., dialing flow back from 3 to 2 without violating lower=1.

Reverse residual arcs are essential because an early routing choice may take a suboptimal path; an algorithm can **undo part of an old assignment** to redirect flow onto better paths.

If two opposing original edges exist, the reverse residual arc of the first edge and the forward residual arc of the second edge are **two distinct operations**, even though they point in the same direction in the residual network. You must track the original edge identity when updating flow.

### 6.2. Augmenting Path s→t and the Max-Flow Theorem

An **augmenting path** is an s→t path in the residual network using only arcs with positive residual capacity. If such a path exists, flow can be increased along it by:

```text
delta = MIN(residualCapacity along path)
```

In the integer model, `delta≥1`. The result still satisfies bounds and conservation, increasing value F by delta.

If **no s→t augmenting path remains** starting from an already feasible flow, then that flow has **maximum value**. This verification is completely independent of whichever algorithm produced f.

**Feasibility must be checked first.** A vector that violates conservation yet happens to leave no s→t path in its residual graph **is not a max-flow certificate**.

### 6.3. Min-Cut Certificate Using Set S

Run BFS/DFS from s in the residual network to collect the reachable set S. If t∉S, the pair (S,T=V∖S) forms a cut certifying maximum flow.

For networks **without lower bounds**, cut capacity is the sum of upper bounds of edges **from S to T**.

For networks **with lower bounds**, the exact upper bound on flow value is:

```text
F <= CUT_BOUND(S,T)

CUT_BOUND(S,T) =
    SUM_{e: from in S, to in T} upper[e]
  - SUM_{e: from in T, to in S} lower[e]
```

Reason: net flow across the cut equals F; edges from S→T carry at most upper, and edges from T→S carry at least lower, bounding their difference by this expression.

When `t∉S` and no residual arcs cross from S to T with positive capacity, original S→T edges are all at upper and original T→S edges are all at lower. Thus:

```text
F = CUT_BOUND(S,T)
```

This is a direct optimality certificate. **Do not forget to subtract lower bounds of T→S edges** when the problem has lower bounds.

### 6.4. When t Is Still Reachable in the Residual Network

If BFS from s reaches t, f is **not yet a max-flow**. In that case the BFS reachable set S contains t, so it is **not an s–t cut**. Do not print S's cut bound as a max-flow certificate; the code returns `cut=NA` here.

### 6.5. Limitation of the “No Augmenting Path” Check

The absence of augmenting paths certifies **maximum flow value** only, ignoring cost criteria. A maximum flow can still harbor unnecessary expensive cycles whose cost can be reduced without changing F.

## 7. Auditing Cost Optimality for Fixed Flow Value F

Given a feasible flow f with fixed F, besides residual capacity, each residual arc has an **adjustment cost**:

- Forward residual u→v has cost `+c_e`: increasing original edge flow by 1 unit changes total cost by +c_e.
- Reverse residual v→u has cost `−c_e`: decreasing original edge flow by 1 unit changes total cost by −c_e.

Example original edge u→v with cost=7:

```text
Increase f_e by 1: cost changes by +7
Decrease f_e by 1: cost changes by -7
```

If original cost is −3, decreasing flow on that edge makes total cost **increase by +3**. This sign reversal is mandatory; a reverse residual arc does not simply carry the same cost as its forward edge.

### 7.1. Negative Cycles in the Residual Network

If the residual network contains a **cycle of negative total cost**, we can push a positive amount delta (up to the minimum residual capacity on the cycle) around it.

Since every vertex on the cycle receives and sends out the same delta, vertex balances **remain unchanged**. Therefore:

```text
F_new = F_old

C_new = C_old + delta * cost(cycle)
      < C_old  (since cost(cycle) < 0)
```

The flow remains feasible, F stays identical, yet cost strictly decreases. Hence the original flow was **not cost-optimal** for that value F.

Conversely, if there are **no negative cycles** anywhere in the residual network, feasible flow f has **minimum cost among all flows of value F**. Because the difference between any two feasible flows of the same value F is a circulation decomposable into cycles in the residual network; if a cheaper flow existed, at least one cycle in that decomposition would have to be negative, contradicting our check.

This is a **necessary and sufficient condition** for min-cost flow at fixed value F in the finite-capacity, linear-cost, integer model.

### 7.2. Negative Cycles Must Be Checked Across All Residual Components

A very common mistake is running Bellman–Ford only from **source s**. Yet a negative cycle can sit inside a residual component **unreachable from s**, where a cheaper circulation could still be added without changing F.

To detect negative cycles **anywhere**, you can:

- Create an **implicit super-source** connected to every vertex with `0`-cost arcs; or
- Initialize `distance[v]=0` for **all v**, equivalent to that super-source, then run Bellman–Ford over **all residual arcs**.

If any distance updates occur on the n-th pass, a negative cycle exists. If a full pass makes zero updates, terminate early with no negative cycles present.

In the Java code, we use **BigInteger** for Bellman–Ford distances in the certificate check to avoid overflow when adding huge costs or negating `Long.MIN_VALUE`.

### 7.3. Example: Max-Flow That Is Not Min-Cost

Consider s=0,t=2:

| id | Edge | lower | upper | cost |
| --- | --- | ---: | ---: | ---: |
| e0 | 0→2 | 0 | 1 | 5 |
| e1 | 0→1 | 0 | 1 | 0 |
| e2 | 1→0 | 0 | 1 | −3 |

Flow:

```text
f = [1,0,0]
F = 1
C = 1*5 = 5
```

The only edge entering t is e0 with cap 1, so **F=1 is already maximum**.

Yet in the residual network two forward arcs remain:

```text
0 -> 1, cost 0
1 -> 0, cost -3
```

They form a cycle of cost `0+(−3)=−3`. Pushing one unit around this cycle yields:

```text
f' = [1,1,1]
F' = 1  (unchanged)
C' = 5+0-3 = 2
```

Thus f is **max-flow but not min-cost max-flow**. Once the negative cycle is saturated, f' has no remaining negative residual cycles and achieves min-cost at F=1.

**Takeaway:** “Max flow” does **not** imply “min cost”; two independent certificates are required.

## 8. Interpreting the Min-Cost Certificate via Potentials

The no-negative-cycle theorem can also be expressed via **vertex potentials**.

If the residual network contains no negative cycles, there exist potentials `π[v]` such that for every residual arc u→v with cost c:

```text
reducedCost(u,v) =
    c(u,v) + π[u] - π[v]
    >= 0
```

We can obtain π from Bellman–Ford distances run from an implicit `0`-cost super-source to all vertices. The shortest-path property states:

```text
π[v] <= π[u] + c(u,v)

=> c(u,v) + π[u] - π[v] >= 0
```

Since potential differences sum to 0 around any cycle, no negative cycle can exist if every reduced cost is nonnegative.

This connects the **residual-cycle certificate** to **min-cost flow algorithms using potentials / reduced costs**, explaining how solutions can be verified via dual feasibility conditions rather than re-running the entire flow-generation algorithm.

**Do not naively apply Dijkstra potentials directly to unadjusted negative residual edges:** Residual cost reductions can be negative. A min-cost max-flow implementation using Dijkstra with potentials needs proper initialization and potential updates; this lesson uses Bellman–Ford for auditing, so it does not require assuming residual costs are nonnegative.

## 9. Auditing Flows with Lower Bounds

Many problems specify an interval for each edge:

```text
lower[e] <= flow[e] <= upper[e]
```

A vector satisfying each edge bound **does not necessarily satisfy conservation**, and sometimes **no flow exists** that satisfies all lower bounds simultaneously.

### 9.1. Example: Lower Bounds Affect Min-Cut

Given n=3, s=0,t=2:

| id | Edge | lower | upper | cost |
| --- | --- | ---: | ---: | ---: |
| e0 | 0→1 | 1 | 3 | 1 |
| e1 | 1→2 | 0 | 3 | 2 |
| e2 | 2→1 | 1 | 1 | 0 |
| e3 | 0→2 | 0 | 2 | 4 |

Candidate:

```text
f = [2,3,1,2]
```

Balances:

```text
balance[0] = +2 +2 = +4
balance[1] = +3 -2 -1 = 0
balance[2] = -3 +1 -2 = -4

F = 4
C = 2*1 + 3*2 + 1*0 + 2*4
  = 2+6+0+8 = 16
```

In the residual network:

- 0→1 has remaining capacity 1, so vertex 1 is reachable from s.
- 1→2 is saturated on e1, so we cannot cross to 2.
- Original edge e2 (2→1) sits at **lower=1**, so e2's reverse residual arc 1→2 has capacity `f−lower=0`.
- 0→2 is saturated on e3.

Hence the set reachable from s is:

```text
S={0,1}, T={2}
```

Cut upper bound:

```text
SUM upper(S->T) = upper(e1)+upper(e3)
                = 3+2 = 5

SUM lower(T->S) = lower(e2)
                = 1

CUT_BOUND = 5-1 = 4
```

The candidate achieves F=4 matching the cut bound, so it is **max-flow**. Omitting the subtraction of e2's lower bound would give cut=5 and falsely suggest another unit could be pushed.

### 9.2. Invalid Flow Below Lower Bound

On the same network, `f=[0,0,0,0]` violates the lower bounds of e0 and e2; even though all vertex balances equal 0, it is **not** a feasible flow because it breaks lower bounds.

### 9.3. Instance Feasibility Differs from Candidate Feasibility

There are two separate questions:

- **Audit(candidate):** Does a specific vector f satisfy the constraints?
- **Feasible(instance):** Does **any** vector f exist that satisfies the constraints?

Failing to validate one candidate **does not prove** the instance has no feasible flow. To decide existence under lower bounds, reduce the problem to **circulation with demands**.

### 9.4. Technique for Reducing Lower Bounds to Circulation

Set:

```text
f_e = lower[e] + x_e

0 <= x_e <= upper[e] - lower[e]
```

For each vertex v, compute:

```text
b[v] =
    SUM_{e entering v} lower[e]
  - SUM_{e leaving v} lower[e]
```

To restore conservation after locking in lower bounds, the residual flow portion x must satisfy:

```text
SUM_{x leaving v} x
- SUM_{x entering v} x
= b[v]
```

Construct the auxiliary network:

1. Replace each original edge e with an edge of capacity `upper[e]−lower[e]`.
2. Add super-source SS and super-sink TT.
3. If `b[v]>0`, add edge `SS→v` of capacity b[v].
4. If `b[v]<0`, add edge `v→TT` of capacity −b[v].
5. Run max flow SS→TT. If **all edges leaving SS are saturated**, a circulation satisfying all lower bounds exists.

If an **`s→t` flow of exact value K** is needed, add an auxiliary edge `t→s` with **lower = upper = K** before performing the transformation. For unspecified F constrained only by F≥0, add `t→s` with lower 0 and upper large enough to be a **proven** upper bound on F, then test circulation.

**Careful:** Adding edge t→s simply turns the source–sink problem into a closed circulation **to test existence**. That auxiliary edge is **not an original edge** when computing solution cost; if min cost is required, you must also handle the base cost of lower bounds and use an appropriate optimization algorithm.

### 9.5. Recovering Cost When Eliminating Lower Bounds

With `f_e=l_e+x_e`, original cost is:

```text
C(f) = SUM_e (l_e + x_e) * c_e
     = SUM_e l_e*c_e + SUM_e x_e*c_e
```

The first term is the **mandatory base cost** imposed by lower bounds. If an algorithm running on residual capacities returns only `Σx_e c_e` and forgets `Σl_e c_e`, the reported total cost will be wrong.

## 10. Parallel Edges, Self-Loops, Reverse Arcs, and Cycles

### 10.1. Parallel Edges

Two edges 0→1:

```text
e0: upper=2, cost=8
e1: upper=3, cost=1
```

To send 3 units, routing via cheaper e1 gives C=3; splitting e0=2,e1=1 gives C=17. Storing only a single capacity/cost entry for pair (0,1) discards options and breaks min-cost flow.

Each original parallel edge retains **its own residual arc pair**. When searching for residual cycles, parallel arcs in the same direction with different costs must stay distinct to accurately capture cost-saving adjustments.

### 10.2. Two Opposing Original Edges

If both e0: u→v and e1: v→u exist simultaneously, e0's reverse residual arc v→u **differs** from e1's forward arc v→u:

- Decreasing e0 by one unit changes cost by **−cost(e0)**.
- Increasing e1 by one unit changes cost by **+cost(e1)**.

These two actions can combine into a cost-reducing cycle. You must never “merge” them by vertex pair and assign an arbitrary cost.

### 10.3. Negative-Cost Self-Loops

Consider s=0,t=1, an original edge 0→1 carrying F=1, and a self-loop 0→0 with upper 1, cost −5. Flow on the self-loop leaves F unchanged, yet pushing 1 unit around the self-loop **reduces cost by 5**. A valid max-flow with `f_selfloop=0` is **not min-cost** if a negative self-loop residual arc remains available.

A **global** negative-cycle check detects single-vertex cycles (self-loops) as well, not just cycles of length 2 or greater.

### 10.4. Zero-Cost Cycles

A residual cycle with total cost 0 does not mean f fails min-cost; pushing flow around it leaves cost unchanged. **Multiple optimal flows sharing the same value and cost** can exist. Uniqueness of the optimal solution is not required.

## 11. Safe Arithmetic During Auditing

Capacities and flow amounts are typically integers. Using only `int`/`long` creates pitfalls in several places:

1. Summing many incident edges at one vertex to compute balance.
2. Multiplying `flow[e]×cost[e]` to compute edge cost.
3. Summing many products for total cost, or summing many upper/lower bounds for cut bounds.
4. Negating costs on reverse residual arcs, notably `−Long.MIN_VALUE` which cannot be represented as `long`.
5. Accumulating many residual costs when detecting negative cycles.

In Java, primitive integer addition/multiplication wraps around silently without throwing exceptions.

**Sample code policy:**

- `lower,upper,flow,cost` on **each edge** use `long`; bounds and flows are nonnegative.
- `balance[v]` uses **BigInteger** since it can sum many `long`s.
- `F` and `C` use **BigInteger**; each product `flow×cost` is multiplied in `BigInteger` before adding.
- Reverse residual arc cost is computed via `BigInteger.valueOf(cost).negate()`, safe even when `cost=Long.MIN_VALUE`.
- Bellman–Ford on the residual network uses `BigInteger` for distances to prevent overflow.
- Residual capacities `upper−flow` and `flow−lower` still fit in `long` when bounds hold and are nonnegative.

**Never use a finite sentinel INF for cost addition.** In Bellman–Ford for global negative-cycle detection, initialize all `dist=BigInteger.ZERO`, corresponding to a `0`-cost super-source connected to all vertices; no infinity sentinel is needed.

### 11.1. Example: Cost Exceeds long Yet Remains Exact

An edge 0→1 has:

```text
lower=0
upper=2
cost=Long.MIN_VALUE
flow=2
```

Exact mathematical total cost:

```text
C = 2 * (-9223372036854775808)
  = -18446744073709551616
```

This value overflows `long`, yet **BigInteger represents it accurately**. The auditor must not wrap to a positive number or mistake it for an error code.

## 12. Post-Algorithm Result Auditing Procedure

Regardless of whether a flow was produced by Ford–Fulkerson, Edmonds–Karp, Dinic, push–relabel, min-cost max-flow with potentials, or a linear programming solver, perform post-hoc verification:

**Step 1. Validate raw input data.** Check vertex count, edges, lower–upper bounds, costs, s/t, and vector f length.

**Step 2. Check per-edge capacities.** `lower[e]≤f[e]≤upper[e]`. Do not collapse parallel edges.

**Step 3. Check conservation.** Compute `balance[v]` as out−in. Every vertex except s,t must be 0; `balance[s]=−balance[t]≥0`.

**Step 4. Compute F,C from original edges.** `F=balance[s]`; `C=Σ f_e c_e`, including mandatory lower-bound flow and self-loops.

**Step 5. If MAX FLOW is required:** Build residual graph with `upper−flow` and `flow−lower`; BFS from s. If t is unreachable, report set S and cut certificate `F=CUT_BOUND(S,V∖S)`.

**Step 6. If MIN COST AT SPECIFIC F is required:** Build residual graph with ±cost; verify **no negative cycle anywhere** via global Bellman–Ford / potentials. Do not rely solely on BFS from s to certify min-cost.

**Step 7. If MIN-COST MAX-FLOW is required:** Both Step 5 **and** Step 6 must pass; a single certificate is insufficient.

**Step 8. Small-test cross-check.** For small m and small capacities, enumerate all integer flow vectors within bounds; compute F,C; match max F and min C per F against the auditor's certificates.

**Step 9. Preserve failure diagnostics.** Explicitly report which edge broke bounds, which vertex broke conservation, or whether an augmenting path / negative cycle was found; never emit a generic “Wrong Answer” when specific diagnostics are available.

### Conclusion Matrix

| Audit outcome | Valid conclusion |
| --- | --- |
| Bounds violated | Not a feasible flow |
| Bounds valid, conservation violated | Not a feasible flow |
| Feasible, t reachable in residual | Flow value is not yet maximum |
| Feasible, t unreachable in residual | **Maximum flow value F** |
| Feasible, negative residual cycle exists | Cost is not minimum **at current F** |
| Feasible, no negative residual cycle | **Minimum cost at current F** |
| Max-flow and min-cost at same F | **Min-cost max-flow** |
| Feasible, F=K and min-cost at same F | **Min-cost flow for exact requirement K** |

## 13. Java 17+ Program: Flow Auditing and Certificates

The program **FlowResultAuditDemo.java** includes:

- `audit(n,s,t,edges,flow)`: verifies edge bounds and conservation; computes exact F,C using `BigInteger`.
- `maxCertificate(...)`: on a **feasible flow**, builds residual edges, finds reachable set S from s and the cut bound subtracting T→S lower bounds; certifies maximality when t is unreachable.
- `minCostCertificate(...)`: on a **feasible flow**, uses Bellman–Ford from an implicit super-source to find negative cycles across the **entire residual network**, including self-loops and disconnected components.
- `bruteSmall(...)`: enumerates all integer flow vectors for **small networks** to verify minimum cost at a given F and maximum F.
- `randomizedCrossCheck()`: 150 small graphs with parallel edges, self-loops, lower/upper bounds, and negative/positive costs, matching certificate verdicts against full enumeration.

**This is an auditor, not a solver for large graphs.** You pass in a candidate flow vector, such as one returned by Dinic or a min-cost algorithm. On infeasible flows, the program reports bounds/conservation failures and **does not issue optimality certificates**.

### 13.1. Data Contract

- Vertices indexed from 0, n≥2, s/t valid and distinct.
- Self-loops and parallel edges permitted; each edge is identified by its index in the List.
- `0≤lower≤upper≤Long.MAX_VALUE`. Candidate flow uses `long` and must lie in `[lower,upper]`.
- Per-unit cost uses `long` and may be negative. F,C and residual costs are computed with `BigInteger`.
- Linear per-unit costs; no fixed charges, nonlinear constraints, or multi-commodity flows.
- Flow `s→t` is not forced onto a single path: branching paths and circulations are permitted.
- Time complexity: `audit` O(n+m), `maxCertificate` O(n+m); `minCostCertificate` uses Bellman–Ford **O(nm)** over at most 2m residual arcs; space O(n+m), apart from BigInteger bit-width overhead.
- `BruteSmall` complexity scales roughly as `∏_e(upper[e]−lower[e]+1)`; intended for small domains, capped by a limit in code.
- If no feasible flow exists at all, `bruteSmall` returns `feasible=false` with no max F.

### 13.2. Full Program

Save file as **`FlowResultAuditDemo.java`**:

```java
import java.math.BigInteger;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Random;
import java.util.TreeMap;

public class FlowResultAuditDemo {
    record Edge(
            int from, int to,
            long lower, long upper, long cost) {}

    record Audit(
            boolean feasible, String reason,
            BigInteger value, BigInteger totalCost) {}

    record Residual(
            int from, int to, BigInteger cost) {}

    record MaxProof(
            boolean maximum,
            List<Integer> sourceSide,
            BigInteger cutBound) {}

    record MinProof(
            boolean minimumCostAtFixedValue) {}

    record BruteResult(
            boolean feasible,
            BigInteger maxFlow,
            BigInteger minCostAtTarget,
            BigInteger minCostAtMax) {}

    // Input structure: never mutate flow or edge lists.
    static void validate(
            int n, int source, int sink,
            List<Edge> edges) {
        if (n < 2) {
            throw new IllegalArgumentException(
                    "n must be at least 2");
        }
        if (source < 0 || source >= n
                || sink < 0 || sink >= n) {
            throw new IllegalArgumentException(
                    "source or sink out of range");
        }
        if (source == sink) {
            throw new IllegalArgumentException(
                    "source and sink must differ");
        }

        Objects.requireNonNull(
                edges, "edges must not be null");

        for (Edge e : edges) {
            Objects.requireNonNull(
                    e, "edge must not be null");
            if (e.from() < 0 || e.from() >= n
                    || e.to() < 0 || e.to() >= n) {
                throw new IllegalArgumentException(
                        "vertex index out of range");
            }
            if (e.lower() < 0
                    || e.upper() < e.lower()) {
                throw new IllegalArgumentException(
                        "lower must be between 0 and upper");
            }
        }
    }

    // Feasibility first, F/C second.
    static Audit audit(
            int n, int source, int sink,
            List<Edge> edges, long[] flow) {
        validate(n, source, sink, edges);
        Objects.requireNonNull(
                flow, "flow must not be null");

        if (flow.length != edges.size()) {
            return new Audit(
                    false,
                    "flow array length must equal edge count",
                    null, null);
        }

        BigInteger[] balance = new BigInteger[n];
        Arrays.fill(balance, BigInteger.ZERO);
        BigInteger cost = BigInteger.ZERO;

        for (int i = 0; i < edges.size(); i++) {
            Edge e = edges.get(i);
            long f = flow[i];

            if (f < e.lower() || f > e.upper()) {
                return new Audit(
                        false,
                        "edge " + i + " violates bounds",
                        null, null);
            }

            BigInteger amount = BigInteger.valueOf(f);
            balance[e.from()] =
                    balance[e.from()].add(amount);
            balance[e.to()] =
                    balance[e.to()].subtract(amount);

            BigInteger contribution =
                    amount.multiply(
                            BigInteger.valueOf(e.cost()));
            cost = cost.add(contribution);
        }

        for (int v = 0; v < n; v++) {
            if (v != source && v != sink
                    && balance[v].signum() != 0) {
                return new Audit(
                        false,
                        "conservation failed at vertex " + v,
                        null, null);
            }
        }

        BigInteger value = balance[source];
        if (value.signum() < 0) {
            return new Audit(
                    false,
                    "source flow value must be nonnegative",
                    null, null);
        }

        if (!balance[sink].equals(value.negate())) {
            return new Audit(
                    false,
                    "source/sink imbalance",
                    null, null);
        }

        return new Audit(true, "", value, cost);
    }

    // FORWARD residual arc: u->v if flow < upper,
    // cost = +cost of original edge.
    // REVERSE residual arc: v->u if flow > lower,
    // cost = -cost of original edge.
    static List<Residual> residualArcs(
            List<Edge> edges, long[] flow) {
        List<Residual> arcs = new ArrayList<>();

        for (int i = 0; i < edges.size(); i++) {
            Edge e = edges.get(i);
            long f = flow[i];
            BigInteger c = BigInteger.valueOf(e.cost());

            if (f < e.upper()) {
                arcs.add(new Residual(
                        e.from(), e.to(), c));
            }
            if (f > e.lower()) {
                arcs.add(new Residual(
                        e.to(), e.from(), c.negate()));
            }
        }
        return arcs;
    }

    static MaxProof maxCertificate(
            int n, int source, int sink,
            List<Edge> edges, long[] flow) {
        Audit a = audit(
                n, source, sink, edges, flow);
        if (!a.feasible()) {
            throw new IllegalArgumentException(
                    "not feasible: " + a.reason());
        }

        List<List<Integer>> adj = new ArrayList<>();
        for (int v = 0; v < n; v++) {
            adj.add(new ArrayList<>());
        }
        for (Residual r : residualArcs(edges, flow)) {
            adj.get(r.from()).add(r.to());
        }

        boolean[] seen = new boolean[n];
        ArrayDeque<Integer> q = new ArrayDeque<>();
        seen[source] = true;
        q.addLast(source);

        while (!q.isEmpty()) {
            int u = q.removeFirst();
            for (int v : adj.get(u)) {
                if (!seen[v]) {
                    seen[v] = true;
                    q.addLast(v);
                }
            }
        }

        List<Integer> side = new ArrayList<>();
        for (int v = 0; v < n; v++) {
            if (seen[v]) {
                side.add(v);
            }
        }

        if (seen[sink]) {
            // Not an s-t cut because sink is in S.
            return new MaxProof(false, side, null);
        }

        BigInteger cut = BigInteger.ZERO;
        for (Edge e : edges) {
            if (seen[e.from()] && !seen[e.to()]) {
                cut = cut.add(
                        BigInteger.valueOf(e.upper()));
            } else if (!seen[e.from()] && seen[e.to()]) {
                cut = cut.subtract(
                        BigInteger.valueOf(e.lower()));
            }
        }

        if (!cut.equals(a.value())) {
            throw new AssertionError(
                    "residual cut does not equal flow value");
        }

        return new MaxProof(true, side, cut);
    }

    // Bellman-Ford with implicit super-source:
    // dist[v]=0 for ALL v to catch negative cycles
    // in any residual component.
    static MinProof minCostCertificate(
            int n, int source, int sink,
            List<Edge> edges, long[] flow) {
        Audit a = audit(
                n, source, sink, edges, flow);
        if (!a.feasible()) {
            throw new IllegalArgumentException(
                    "not feasible: " + a.reason());
        }

        List<Residual> arcs =
                residualArcs(edges, flow);

        BigInteger[] dist = new BigInteger[n];
        Arrays.fill(dist, BigInteger.ZERO);

        for (int pass = 0; pass < n; pass++) {
            boolean changed = false;

            for (Residual r : arcs) {
                BigInteger candidate =
                        dist[r.from()].add(r.cost());
                if (candidate.compareTo(
                        dist[r.to()]) < 0) {
                    dist[r.to()] = candidate;
                    changed = true;
                }
            }

            if (!changed) {
                return new MinProof(true);
            }
            if (pass == n - 1) {
                return new MinProof(false);
            }
        }

        return new MinProof(true);
    }

    static void show(
            String title, int n,
            int source, int sink,
            List<Edge> edges, long[] flow) {
        Audit a = audit(n, source, sink, edges, flow);

        if (!a.feasible()) {
            System.out.println(
                    title + ": INVALID (" + a.reason() + ")");
            return;
        }

        MaxProof max = maxCertificate(
                n, source, sink, edges, flow);
        MinProof min = minCostCertificate(
                n, source, sink, edges, flow);

        System.out.println(title
                + ": VALID F=" + a.value()
                + " C=" + a.totalCost()
                + ", maximum=" + max.maximum()
                + ", minAtF=" + min.minimumCostAtFixedValue()
                + ", sourceSide=" + max.sourceSide()
                + ", cut=" + (max.cutBound() == null
                        ? "NA" : max.cutBound()));
    }

    // Slow oracle: enumerates all flow vectors
    // within [lower,upper], ONLY for small tests.
    static List<long[]> enumerateAll(
            List<Edge> edges, long limit) {
        BigInteger product = BigInteger.ONE;
        for (Edge e : edges) {
            BigInteger choices =
                    BigInteger.valueOf(e.upper())
                            .subtract(
                                    BigInteger.valueOf(e.lower()))
                            .add(BigInteger.ONE);
            product = product.multiply(choices);
            if (product.compareTo(
                    BigInteger.valueOf(limit)) > 0) {
                throw new IllegalArgumentException(
                        "too many flow assignments to brute force");
            }
        }

        List<long[]> assignments = new ArrayList<>();
        enumerateAt(
                edges, 0, new long[edges.size()],
                assignments);
        return assignments;
    }

    static void enumerateAt(
            List<Edge> edges, int index,
            long[] candidate, List<long[]> assignments) {
        if (index == edges.size()) {
            assignments.add(candidate.clone());
            return;
        }

        Edge e = edges.get(index);
        // Break BEFORE x++ when x==upper, avoiding
        // long overflow if upper=Long.MAX_VALUE.
        for (long x = e.lower(); ; x++) {
            candidate[index] = x;
            enumerateAt(
                    edges, index + 1, candidate, assignments);
            if (x == e.upper()) {
                break;
            }
        }
    }

    static BruteResult bruteSmall(
            int n, int source, int sink,
            List<Edge> edges, BigInteger targetF) {
        validate(n, source, sink, edges);
        Objects.requireNonNull(
                targetF, "targetF must not be null");

        List<long[]> assignments = enumerateAll(
                edges, 200_000);

        TreeMap<BigInteger, BigInteger> best =
                new TreeMap<>();

        for (long[] f : assignments) {
            Audit a = audit(
                    n, source, sink, edges, f);
            if (a.feasible()) {
                best.merge(
                        a.value(), a.totalCost(),
                        BigInteger::min);
            }
        }

        if (best.isEmpty()) {
            return new BruteResult(
                    false, null, null, null);
        }

        BigInteger max = best.lastKey();
        return new BruteResult(
                true,
                max,
                best.get(targetF),
                best.get(max));
    }

    static void showBrute(
            String title,
            int n, int source, int sink,
            List<Edge> edges, long targetF) {
        BruteResult b = bruteSmall(
                n, source, sink, edges,
                BigInteger.valueOf(targetF));

        System.out.println(title
                + ": minCost(F=" + targetF + ")="
                + b.minCostAtTarget()
                + ", maxF=" + b.maxFlow()
                + ", minCostAtMax=" + b.minCostAtMax());
    }

    // For every enumerated FEASIBLE flow:
    // - no augmenting path iff F equals brute maxF
    // - no negative cycle iff C equals brute minC(F)
    static void randomizedCrossCheck() {
        Random rng = new Random(20261110L);

        for (int trial = 0; trial < 150; trial++) {
            int n = 2 + rng.nextInt(4);
            int m = rng.nextInt(7);

            List<Edge> edges = new ArrayList<>();
            for (int i = 0; i < m; i++) {
                int from = rng.nextInt(n);
                int to = rng.nextInt(n);
                long upper = rng.nextInt(3);
                long lower = rng.nextInt((int) upper + 1);
                long cost = rng.nextInt(7) - 3;

                edges.add(new Edge(
                        from, to, lower, upper, cost));
            }

            int source = 0;
            int sink = n - 1;
            List<long[]> all = enumerateAll(
                    edges, 200_000);

            TreeMap<BigInteger, BigInteger> best =
                    new TreeMap<>();

            for (long[] flow : all) {
                Audit a = audit(
                        n, source, sink, edges, flow);
                if (a.feasible()) {
                    best.merge(
                            a.value(), a.totalCost(),
                            BigInteger::min);
                }
            }

            if (best.isEmpty()) {
                continue; // Instance has no feasible flow.
            }

            BigInteger maximumValue = best.lastKey();

            for (long[] flow : all) {
                Audit a = audit(
                        n, source, sink, edges, flow);
                if (!a.feasible()) {
                    continue;
                }

                boolean actualMax = maxCertificate(
                        n, source, sink, edges, flow)
                        .maximum();
                boolean expectedMax =
                        a.value().equals(maximumValue);

                boolean actualMin = minCostCertificate(
                        n, source, sink, edges, flow)
                        .minimumCostAtFixedValue();
                boolean expectedMin =
                        a.totalCost().equals(
                                best.get(a.value()));

                if (actualMax != expectedMax
                        || actualMin != expectedMin) {
                    throw new AssertionError(
                            "oracle mismatch in trial " + trial
                            + ": F=" + a.value()
                            + ", C=" + a.totalCost());
                }
            }
        }

        System.out.println(
                "Random exhaustive: PASS (150 graphs)");
    }

    public static void main(String[] args) {
        List<Edge> base = List.of(
                new Edge(0, 1, 0, 3, 2),
                new Edge(0, 2, 0, 2, 4),
                new Edge(1, 2, 0, 2, -1),
                new Edge(1, 3, 0, 2, 3),
                new Edge(2, 3, 0, 3, 1),
                new Edge(0, 3, 0, 1, 10));

        show("Expensive F4", 4, 0, 3,
                base, new long[]{2, 2, 0, 2, 2, 0});
        show("Cheap F4", 4, 0, 3,
                base, new long[]{3, 1, 2, 1, 3, 0});
        show("Max F6", 4, 0, 3,
                base, new long[]{3, 2, 1, 2, 3, 1});
        show("Invalid capacity", 4, 0, 3,
                base, new long[]{4, 0, 0, 0, 0, 0});
        show("Invalid balance", 4, 0, 3,
                base, new long[]{2, 1, 0, 1, 1, 0});

        List<Edge> lowerNetwork = List.of(
                new Edge(0, 1, 1, 3, 1),
                new Edge(1, 2, 0, 3, 2),
                new Edge(2, 1, 1, 1, 0),
                new Edge(0, 2, 0, 2, 4));

        show("Lower-bound max", 3, 0, 2,
                lowerNetwork, new long[]{2, 3, 1, 2});
        show("Below lower", 3, 0, 2,
                lowerNetwork, new long[]{0, 0, 0, 0});

        List<Edge> cycleNetwork = List.of(
                new Edge(0, 2, 0, 1, 5),
                new Edge(0, 1, 0, 1, 0),
                new Edge(1, 0, 0, 1, -3));

        show("Cycle not cancelled", 3, 0, 2,
                cycleNetwork, new long[]{1, 0, 0});
        show("Cycle cancelled", 3, 0, 2,
                cycleNetwork, new long[]{1, 1, 1});

        List<Edge> extreme = List.of(
                new Edge(
                        0, 1, 0, 2, Long.MIN_VALUE));
        show("Extreme cost", 2, 0, 1,
                extreme, new long[]{2});

        showBrute("Brute base", 4, 0, 3,
                base, 4);
        showBrute("Brute lower", 3, 0, 2,
                lowerNetwork, 4);
        showBrute("Brute cycle", 3, 0, 2,
                cycleNetwork, 1);

        try {
            audit(2, 0, 1,
                    List.of(new Edge(0, 1, 2, 1, 0)),
                    new long[]{1});
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "Bad spec: " + ex.getMessage());
        }

        try {
            audit(2, 0, 1,
                    List.of(new Edge(0, 2, 0, 1, 0)),
                    new long[]{1});
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "Bad endpoint: " + ex.getMessage());
        }

        try {
            audit(2, 0, 0, List.of(), new long[0]);
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "Bad source: " + ex.getMessage());
        }

        randomizedCrossCheck();
    }
}
```

Compile and run with **JDK 17 or newer**:

```bash
javac FlowResultAuditDemo.java
java FlowResultAuditDemo
```

**Exact stdout:**

```text
Expensive F4: VALID F=4 C=20, maximum=false, minAtF=false, sourceSide=[0, 1, 2, 3], cut=NA
Cheap F4: VALID F=4 C=14, maximum=false, minAtF=true, sourceSide=[0, 1, 2, 3], cut=NA
Max F6: VALID F=6 C=32, maximum=true, minAtF=true, sourceSide=[0], cut=6
Invalid capacity: INVALID (edge 0 violates bounds)
Invalid balance: INVALID (conservation failed at vertex 1)
Lower-bound max: VALID F=4 C=16, maximum=true, minAtF=true, sourceSide=[0, 1], cut=4
Below lower: INVALID (edge 0 violates bounds)
Cycle not cancelled: VALID F=1 C=5, maximum=true, minAtF=false, sourceSide=[0, 1], cut=1
Cycle cancelled: VALID F=1 C=2, maximum=true, minAtF=true, sourceSide=[0, 1], cut=1
Extreme cost: VALID F=2 C=-18446744073709551616, maximum=true, minAtF=true, sourceSide=[0], cut=2
Brute base: minCost(F=4)=14, maxF=6, minCostAtMax=32
Brute lower: minCost(F=4)=16, maxF=4, minCostAtMax=16
Brute cycle: minCost(F=1)=2, maxF=1, minCostAtMax=2
Bad spec: lower must be between 0 and upper
Bad endpoint: vertex index out of range
Bad source: source and sink must differ
Random exhaustive: PASS (150 graphs)
```

### 13.3. Explaining the Output Lines

**Expensive F4:** All constraints satisfied; value 4 and cost 20 are computed properly. Yet an augmenting path to t still exists, so it is not maximum. A negative cycle in the residual network also lowers cost at the same F, so it is not min-cost.

**Cheap F4:** Same F=4 with cost 14; no negative residual cycle remains, so it is **min-cost at F=4**. Not yet maximum since F can increase from 4 to 6.

**Max F6:** All paths leaving the source are saturated, and residual BFS cannot reach the sink. Cut from S={0} has bound 6, matching F=6. The residual network has no negative cycles, so the flow is **min-cost among F=6 flows**.

**Invalid capacity:** Edge e0 has upper=3 yet carries 4, failing immediately at bounds. No optimality certificates are issued even though other calculations might still yield numbers.

**Invalid balance:** Every edge lies within its bounds, yet vertex 1 receives 2 and sends out only 1, violating conservation. This is a completely distinct error from capacity violation.

**Lower-bound max:** F=4, C=16 is a valid flow. S={0,1}, cut bound equals 3+2−1=4; subtracting edge 2→1's lower bound is essential.

**Below lower:** Edge e0 has lower=1 yet flow=0, so the candidate fails; this does not imply **the entire network** has no feasible flow.

**Cycle not cancelled:** F=1 is maximum because the only edge entering t has cap 1, yet C=5 is suboptimal: residual cycle 0→1→0 has cost −3. After pushing around the cycle, **Cycle cancelled** keeps F=1 while reducing C to 2 and achieving min-cost.

**Extreme cost:** Edge has `cost=Long.MIN_VALUE`, carrying two units. `BigInteger` accurately returns `−18446744073709551616`, exceeding `long` range without overflow.

**Brute base/lower/cycle:** Full enumeration with small capacities independently confirms maxF and minCost at corresponding F without relying on residual-network certificates.

**Random exhaustive:** 150 small random graphs potentially containing self-loops, parallel edges, lower bounds, and negative costs. For each enumerated feasible flow, the program compares:

```text
maxCertificate.maximum == (F == bruteMaxF)

minCostCertificate.minimum ==
    (C == bruteMinimumCostAtThisF)
```

On any discrepancy, the program throws `AssertionError` instead of printing PASS. This rigorously tests the **certificate logic itself**, rather than just a few hand-crafted outputs.

### 13.4. Why Does the Code Not Compute Direct Max-Flow with Dinic?

The goal of this lesson is **auditing results**, not implementing yet another solver. The auditor needs only:

- A candidate flow produced externally by any algorithm.
- Feasibility checks directly on original edges.
- Residual graph structure to check if an augmenting path exists.
- Residual costs to check if a negative cycle exists.

**Not generating new solutions** allows the auditor to serve as an independent verification layer for Dinic, Edmonds–Karp, Push–Relabel, min-cost flow, or linear optimization solvers, as long as outputs follow the same representation.

To find an optimal flow on large networks, run an appropriate solver **then feed the resulting vector f into the audit functions**; never run `bruteSmall` on large inputs.

## 14. Complexity and Implementation Limits

Let n be the number of vertices and m be the number of original edges. The residual network has at most 2m arcs.

| Operation | Time | Auxiliary space |
| --- | --- | --- |
| Validate structure, bounds, conservation, and compute F,C | O(n+m) BigInteger ops | O(n) balances |
| Build residual arcs | O(m) | O(m) |
| BFS for augmenting path and set S | O(n+m) | O(n+m) |
| Compute cut bound | O(m) | O(1) beyond output |
| Global Bellman–Ford for negative cycles | O(nm) | O(n+m) |
| Enumerate all flows within bounds | Roughly `∏(upper−lower+1)` vectors, O(n+m) audit each | Can be huge, small tests only |

**BigInteger complexity:** The O(...) counts represent **arithmetic operation counts**; each BigInteger addition, comparison, or multiplication scales with bit width. On networks with massive costs or edge counts, arbitrary-precision cost must be factored in; the code intentionally prioritizes **exact correctness and auditability** over constant-factor micro-optimizations.

**BruteSmall does not apply to large capacities.** The program enforces a cap on the product of edge choice counts to prevent practically endless loops; this is strictly a test oracle, not a polynomial-time solver.

### 14.1. Does the Certificate Cut Have to Cut Every Edge?

To prove max-flow, any single s–t cut whose capacity bound equals F suffices. It does not need to be unique, nor must S={s}. The residual reachable set from s is natural and convenient because residual edges from S to T have zero capacity left.

### 14.2. Must an Optimal-Cost Solution Be Unique?

No. If the residual network contains a `0`-cost cycle, flow can be shifted around that cycle while keeping both F and C fixed. Hence two distinct flow vectors sharing the same F,C can both be optimal.

### 14.3. What If Capacities or Costs Are Real Numbers?

Mathematical certificates have continuous counterparts under suitable assumptions, but this code uses **`long`/`BigInteger`** for **exact** results on integer flows. Using `double` can cause rounding errors in checking `balance==0`, comparing capacities, or classifying negative cycles, yielding wrong verdicts. When input values are decimal currency amounts, consider scaling to integers, using `BigDecimal` or rationals, and defining well-justified tolerances. **Never** place arbitrary EPS tolerances inside data structure comparators.

## 15. Common Mistakes

1. **Checking only total flow without checking every individual edge.** The total might look plausible while one edge violates capacity.
2. **Checking only upper bounds and ignoring lower bounds.** Flows below lower bounds are invalid.
3. **Collapsing parallel edges into one and checking only combined capacity.** One individual edge can still be over capacity.
4. **Skipping conservation checks at intermediate vertices.** Flow can “vanish” or “materialize” mid-graph.
5. **Computing value as sum of outgoing edges from source without subtracting incoming edges.** Fails when circulations or arcs returning to s exist.
6. **Computing value as sum of incoming edges to sink without subtracting outgoing edges.** Fails when t has outgoing edges.
7. **Swapping balance sign to in−out while using out−in formulas.** Reverses signs at source and sink.
8. **Assuming every edge out of s must carry positive flow.** Valid flows may leave some edges unused.
9. **Assuming all flow must follow a single simple path.** Flow can branch across paths and include circulations.
10. **Treating one invalid candidate as proof that the instance has no solution.** Another valid candidate may exist.
11. **Counting edges carrying flow instead of summing flow amounts.** Flow 5 on one edge contributes five units, not one.
12. **Forgetting to multiply cost by flow.** An edge's cost is `f_e*c_e`.
13. **Adding costs of reverse residual arcs to final output.** Reverse residuals merely represent adjusting original edge flows.
14. **Forgetting the base cost of lower bounds.** When substituting `f=l+x`, you must include `Σl*c`.
15. **Multiplying `flow*cost` using `long` when the product can overflow.** Promote to BigInteger before multiplying.
16. **Computing vertex balances with `int` across many large edges.** Sums can overflow both `int` and `long`.
17. **Treating negative costs as invalid input.** Min-cost flow permits negative unit costs, provided negative cycles are properly handled.
18. **Inferring min-cost max-flow from max-flow alone.** Maximality certifies F, not C.
19. **Inferring F is maximum from min-cost at F.** F might still be increasable.
20. **Using `flow` instead of `flow−lower` for reverse residual capacity.** Can push flow below lower bounds.
21. **Using `upper` instead of `upper−flow` for forward residual capacity.** Can exceed capacity.
22. **Omitting reverse residual arcs.** Prevents revising earlier flow choices.
23. **Confusing a reverse residual arc with an opposing original edge.** They represent distinct flow adjustments.
24. **Forgetting to negate cost on reverse residual arcs.** Miscomputes cost deltas when undoing flow.
25. **Mistaking an existing s→t augmenting path for a max-flow certificate.** Quite the opposite: an augmenting path means **not** maximum.
26. **Computing min-cut as one-way upper sum when T→S edges have lower bounds.** Must subtract `Σ lower(T→S)`.
27. **Reporting cut bound when t lies inside reachable set S.** That S is not an s–t cut.
28. **Applying min-cut before proving f is feasible.** A cut never validates broken conservation.
29. **Searching for negative cycles only reachable from s.** Negative cycles elsewhere can still lower fixed-F cost.
30. **Assuming no augmenting paths implies no negative cycles.** These are independent conditions.
31. **Confusing a `0`-cost cycle with a negative cycle.** A `0`-cost cycle produces an equally optimal flow, not suboptimality.
32. **Excluding self-loops from cost calculations.** Flow on self-loops still changes total cost.
33. **Ignoring negative self-loops when checking min-cost.** A negative self-loop is a single-vertex negative residual cycle.
34. **Writing `-Long.MIN_VALUE` in `long`.** Unrepresentable mathematically; use `BigInteger.negate`.
35. **Using `Long.MAX_VALUE` as INF for general cost auditing.** Real costs can equal or exceed it; BigInteger and null/boolean state are better.
36. **Rounding floating-point costs then claiming exact certificates.** Precision drift can flip the sign of near-zero cycles.
37. **Assuming every min-cost problem maximizes F.** Some require exact K units rather than maximum flow.
38. **Confusing min-cost at fixed F with unconstrained min-cost.** If sending flow is optional, f=0 is allowed, though negative costs can make circulations cheaper still.
39. **Forgetting adjusted capacities after lower-bound elimination.** New upper capacity is `upper−lower`.
40. **Adding t→s in circulation reduction and treating it as an original edge.** The auxiliary edge exists only to check feasibility.
41. **Getting the sign of `b[v]` wrong in lower-bound reduction.** With `b=inLower−outLower`, add `SS→v` when `b>0`.
42. **Reporting feasible when not all edges out of SS are saturated.** The circulation reduction condition failed.
43. **Confusing remaining residual capacity with sent flow.** Residual capacity is not the original edge's f.
44. **Dropping edge IDs when parallel edges exist.** Prevents per-edge auditing.
45. **Omitting the `F≥0` bound in this s→t model.** Circulations could produce negative net flow if allowed without changing the objective.
46. **Concluding “no negative cycle” from BFS or Dijkstra without handling negative edges.** Proper global negative-cycle detection is required.
47. **Testing only graphs without negative costs or lower bounds.** Many crucial bugs stay hidden on trivial tests.
48. **Running brute force on large graphs.** Assignments grow exponentially.
49. **Skipping `0`-flow, `0`-capacity, self-loop, and parallel-edge cases.** These trigger array indexing and residual update bugs.
50. **Failing to decouple auditing from the flow solver.** Reusing the solver's own buggy logic hides errors; independent certificates are far more trustworthy.

## 16. Exercises with Answers

**Exercise 1.** State the two fundamental constraints for a vector f to be a feasible flow without lower bounds.

**Answer:** Each edge satisfies `0≤f_e≤capacity_e`; every intermediate vertex has incoming flow equal to outgoing flow. Source/sink must have opposite net flows with F≥0 under this model.

**Exercise 2.** An edge has lower=2, upper=5, f=1. Is it valid?

**Answer:** No, because 1<2. Passing conservation cannot repair a bound violation.

**Exercise 3.** A network has edge 0→1 flow 5 and 1→0 flow 2, with s=0,t=1. What is flow value F?

**Answer:** `F=5−2=3`, not 5.

**Exercise 4.** At intermediate vertex v, incoming sum is 7 and outgoing sum is 5. Is the flow feasible?

**Answer:** No, because `balance[v]=5−7=−2`, violating conservation.

**Exercise 5.** What is the cost of an edge with cost=−3 and f=4?

**Answer:** `4×(−3)=−12`. Negative costs are permitted in the min-cost model.

**Exercise 6.** For vector `f_A=[2,2,0,2,2,0]` on the six-edge network, what are F and C?

**Answer:** `F=4,C=20`. All edges obey bounds and intermediate vertices balance, though it is not yet optimal.

**Exercise 7.** Why is `f_B=[3,1,2,1,3,0]` cheaper than `f_A`?

**Answer:** At the same F=4, `f_B` costs 14 instead of 20; it utilizes edge 1→2 of cost −1 and distributes flow better across edge capacities.

**Exercise 8.** What is the maximum F on the six-edge network?

**Answer:** `F_max=6`, since total capacity leaving source 0 is 3+2+1=6 and a valid flow achieves 6.

**Exercise 9.** If a feasible flow still admits an s→t path in the residual network, is it a max-flow?

**Answer:** No. A positive amount can be augmented along that residual path, so F is not yet maximum.

**Exercise 10.** What are the forward and reverse residual capacity formulas for an edge with lower l, upper u, flow f?

**Answer:** Forward residual `u−f`; reverse residual `f−l`. Add the arc only if its corresponding capacity is >0.

**Exercise 11.** Given edge u→v with cost 7, if flow is reduced by 1 using reverse residual arc v→u, how does total cost change?

**Answer:** Total cost decreases by 7; the reverse arc's residual cost is −7.

**Exercise 12.** A residual cycle has cost −4 and minimum residual capacity 3. Pushing δ=2 around the cycle changes F and C how?

**Answer:** F stays unchanged; C decreases by `2×4=8`.

**Exercise 13.** Why does having no negative residual cycles certify min-cost for fixed F?

**Answer:** The difference between any two feasible flows of the same value F is a circulation in the residual network; if a cheaper solution existed, the improving circulation would contain a negative-cost cycle. Without negative cycles, no cost improvement exists.

**Exercise 14.** Can we search for negative cycles only from source s?

**Answer:** No. A negative cycle in another component can still add a cost-reducing circulation without changing F; global detection is required.

**Exercise 15.** When using Bellman–Ford to find negative cycles everywhere, how is `dist[v]` initialized?

**Answer:** Set `dist[v]=0` for all v, equivalent to adding a `0`-cost super-source to all vertices. Any relaxation on the n-th pass indicates a negative cycle.

**Exercise 16.** A flow already achieves max F yet still has a negative residual cycle. Is it a min-cost max-flow?

**Answer:** No. It achieves maximum F, yet C can still be lowered while keeping F unchanged.

**Exercise 17.** Given small network 0→2 cap 1,cost 5; 0→1 cap 1,cost 0; 1→0 cap 1,cost −3, and `f=[1,0,0]`, prove it is not min-cost.

**Answer:** Cycle 0→1→0 has cost −3 and residual capacity 1. Adding one unit on those two edges gives `f'=[1,1,1]`, keeping F=1 while dropping C from 5 to 2.

**Exercise 18.** Write the min-cut formula when lower bounds exist.

**Answer:** `cutBound(S,T)=Σupper(S→T)−Σlower(T→S)`. Net flow F cannot exceed this bound.

**Exercise 19.** In the lower-bounds example, S={0,1}, T={2}, upper(S→T)=5 and lower(T→S)=1. What is the cut bound?

**Answer:** `5−1=4`; the candidate reaches F=4 and is therefore maximum.

**Exercise 20.** Is `f=[0,0,0,0]` feasible on a network where lower bounds are e0=1 and e2=1?

**Answer:** No. Although all vertex balances equal 0, the flow violates both edges' lower bounds.

**Exercise 21.** Setting `f=l+x`, what are the capacity of x and the total cost after substitution?

**Answer:** `0≤x≤upper−lower`; total cost is `Σlower*c + Σx*c`.

**Exercise 22.** Given `b[v]=sumInLower−sumOutLower`, when do we add edge SS→v?

**Answer:** When `b[v]>0`, add SS→v of capacity b[v]; when `b[v]<0`, add v→TT of capacity −b[v].

**Exercise 23.** To test whether an s→t flow of exact value K exists via circulation reduction, which auxiliary edge must be added?

**Answer:** Add edge t→s with lower=upper=K, then convert lower bounds to demands and check saturation of edges out of SS. Do not count the auxiliary edge in original flow cost.

**Exercise 24.** If two parallel edges go from u to v with distinct capacities and costs, can we store only one aggregate number `f(u,v)`?

**Answer:** No, if per-edge bounds and exact costs must be verified. Flow must be stored per **original edge id**.

**Exercise 25.** Can an unsaturated self-loop with negative cost invalidate a min-cost verdict?

**Answer:** Yes. It is a length-1 negative residual cycle; pushing circulation through the self-loop reduces C without altering F.

**Exercise 26.** If a residual cycle has cost 0, does that imply the current flow is suboptimal?

**Answer:** No. Pushing around a `0`-cost cycle does not lower C; multiple equally optimal solutions may exist.

**Exercise 27.** How do maximum flow and minimum cost at fixed value K differ?

**Answer:** Max-flow maximizes F; min-cost fixed-K enforces `F=K` and minimizes C. A min-cost flow for `K<F_max` is not a max-flow.

**Exercise 28.** When is a flow called a min-cost max-flow?

**Answer:** It is feasible, attains the **largest possible value F**, and among flows of that value has the **minimum total cost C**; both a no-augmenting-path certificate and a no-negative-residual-cycle certificate are required.

**Exercise 29.** Why can `Long.MIN_VALUE` cause bugs when constructing reverse residual costs?

**Answer:** The value `−Long.MIN_VALUE` does not fit in `long`, so primitive negation overflows; `BigInteger.negate` handles it cleanly.

**Exercise 30.** Does `bruteSmall` scale to real-world large networks?

**Answer:** No. It enumerates roughly `∏(upper−lower+1)` flow vectors and serves strictly as a small-graph oracle when `upper−lower` and edge counts are small.

## 17. End-of-Lesson Checklist

Before accepting the output of a network-flow solver, verify:

- [ ] Correct vertex count n, `s≠t`, valid endpoints, and flow length matching original edges.
- [ ] Every edge satisfies `lower≤flow≤upper`, preserving all parallel edges separately.
- [ ] Every intermediate vertex has `Σout−Σin=0`.
- [ ] Source has `balance=F≥0` and sink has `balance=−F`.
- [ ] Total cost equals `Σ(flow[e]×cost[e])`, including mandatory lower-bound flow and self-loops.
- [ ] Overflow-safe numeric types chosen for balances, F, total cost, and residual costs.
- [ ] If objective is max-flow: prove t is unreachable from s in the residual network.
- [ ] If lower bounds exist: cut bound computes `Σupper(S→T)−Σlower(T→S)`.
- [ ] If objective is min-cost at F: no negative cycle exists in **any component** of the residual network.
- [ ] If objective is min-cost max-flow: both certificates pass.
- [ ] For small tests: cross-check results against exhaustive enumeration or an independent oracle.
- [ ] Never treat a single infeasible candidate as proof that no solution exists for the instance.

## Conclusion

**Auditing feasibility, flow value, and solution cost** consists of three distinct checks executed **in strict order** and decoupled from solution generation:

1. **Feasibility:** `lower≤f≤upper` on every edge, conservation at all intermediate vertices, and source–sink consistency.
2. **Quantities:** `F=out(s)−in(s)=in(t)−out(t)`, `C=Σ_e f_e c_e` over **original edges**, computed with overflow-safe arithmetic.
3. **Optimality:** No augmenting path in the residual network proves **maximum F**; no negative cycle anywhere in the residual network proves **minimum C for fixed F**. A min-cost max-flow solution requires **both**.

Lower bounds modify reverse residual capacity to `f−lower` and the cut bound formula to `Σupper(S→T)−Σlower(T→S)`. Parallel edges, self-loops, circulations, and negative costs are all legitimate parts of the model and must be audited accurately rather than arbitrarily disallowed.

In Java, an independent **auditor** using **`BigInteger`** for aggregate flows/costs together with small-graph brute-force cross-checks provides a reliable way to catch calculation bugs that a single final number would easily mask.
