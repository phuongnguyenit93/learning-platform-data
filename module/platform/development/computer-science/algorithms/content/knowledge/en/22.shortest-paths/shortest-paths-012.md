# Path Reconstruction and Tie-Breaking

In the **shortest-path** problem, merely finding a number `dist[t]` may not satisfy the requirements. A problem may also ask **which vertices are visited**, how many optimal ways exist, which path to print when **multiple paths share the same total weight**, or how to handle weight-0 edges that blur “parent” relationships.

This topic belongs to **Shortest Paths**. We progress from simple `parent[]` storage in BFS/Dijkstra to a rock-solid approach for directed graphs with nonnegative weights, including **weight-0 edges, 0-cycles, parallel edges, and multiple tied solutions**:

1. Compute **shortest distances** from source `s`.
2. Build the **tight-edge graph** containing edges `u→v` satisfying `dist[u]+w(u,v)=dist[v]`.
3. On the tight-edge graph, run BFS to find the **fewest edges** among minimum-weight paths.
4. Among paths optimal in **both distance and edge count**, pick the **lexicographically smallest** vertex sequence using backward distances from the target and a proven greedy choice.
5. If required, **count optimal vertex sequences** (by the three criteria: minimum distance, fewest edges, then a lexicographic representative) modulo `1_000_000_007`.

Includes a standalone **Java 17+** program, stdout sample, brute-force simple-path oracle comparing results across **4,114 small directed graphs / 36,929 source–target queries**, and an analysis of the limits of `parent[]` reconstruction, path counting, and negative weights.

Key point: **“multiple tied solutions” must specify exact tie-breaking criteria**. Two paths with the same total weight yet different edge counts may tie under one problem statement, yet not under one prioritizing **fewest edges**. Never arbitrarily apply a rule picking one parent and claim it yields the lexicographically smallest solution.

## 1. Shortest-Path Definitions and Solution Forms

Given a graph `G=(V,E)`, a source vertex `s`, and a target vertex `t`. Each edge has weight `w(u,v)`. In the main algorithm and Java code, **all weights are nonnegative**; graphs are directed, while undirected graphs can be represented by adding symmetric edge pairs.

A **walk** from `s` to `t` is a sequence:

```text
s = v0 -> v1 -> ... -> vk = t
```

Each consecutive pair must be a directed edge in the graph. Total weight:

```text
weight(v0,...,vk)
    = w(v0,v1) + w(v1,v2) + ... + w(v[k-1],vk)
```

A **simple path** does not repeat vertices. A walk may repeat vertices and edges, while “path” is sometimes used more broadly in literature. When counting or allowing weight-0 edges, clarify **walk vs simple path** because counts can differ dramatically.

Shortest distance:

```text
dist[t] = min total weight over all valid walks from s to t
```

If no walk exists from `s` to `t`, set `dist[t]=INF` by algorithmic convention.

With **nonnegative** weights, a **simple path** achieving the shortest distance always exists whenever `t` is reachable: if an optimal walk repeats a vertex, deleting a nonnegative cycle never increases total weight; if the cycle has weight 0, deleting it also reduces edge count.

### One Answer, Many Representations

| Problem Requirement | What to Return? | Extra Information |
| --- | --- | --- |
| Only distance needed | `dist[t]` | BFS/Dijkstra/Bellman–Ford depending on weights |
| Any one shortest path | Sequence `s,...,t` | `parent[]` or reconstruction from optimal-edge structure |
| Fewest edges on tied total weight | `dist[t]` then `hops[t]` | BFS on tight-edge graph |
| Lexicographically smallest path with same `dist` and `hops` | Lexicographically optimal vertex sequence | Reverse distances + greedy |
| Number of optimal paths by `dist` and `hops` | Count of vertex sequences, possibly mod `M` | DP/BFS over `hops` layers |
| Count **all shortest walks** | May be infinite with 0-cycles | Must validate problem constraints |
| Paths with negative weights | Cannot use standard Dijkstra | Bellman–Ford or appropriate algorithm |

**Constraints of this lesson:** We define the answer by a three-tier priority:

```text
1. Minimum total weight.
2. Among ways achieving minimum total weight, fewest edges.
3. Among ways achieving both conditions above, lexicographically
   smallest sequence of vertex IDs.
```

If a problem specifies a different priority order—for example, **only** lexicographically smallest among all shortest simple paths **without prioritizing fewest edges**—a different method is required with its own proof. Never equate these two problems.

## 2. Basic Method: Saving `parent` on Discovery

A common reconstruction method stores `parent[v]`, the vertex from which we first or last improved `dist[v]`.

### BFS on Unweighted Graphs

For unweighted graphs or edges of equal cost, BFS yields shortest distances by **edge count**:

```text
dist[s] = 0
parent[s] = -1
queue = [s]

while queue is not empty:
    u = popFront()

    for v in adj[u]:
        if v not visited yet:
            dist[v] = dist[u] + 1
            parent[v] = u
            mark visited IMMEDIATELY on enqueue
            pushBack(v)
```

When `t` is visited, reconstruct:

```text
path = []
cur = t

while cur != -1:
    path.append(cur)
    cur = parent[cur]

reverse(path)
```

Remember to check whether `t` is reachable first. If `t` is unreachable and `parent[t]` is still `−1`, constructing `[t]` and calling it a path `s→t` is **wrong**; return “unreachable.”

### Dijkstra on Nonnegative-Weight Graphs

In Dijkstra, whenever a **strictly better distance** is found:

```text
candidate = dist[u] + w(u,v)

if candidate < dist[v]:
    dist[v] = candidate
    parent[v] = u
    push(v, dist[v]) into priority queue
```

After Dijkstra terminates, `parent[]` reconstructs **one** path achieving minimum weight, provided updates and arithmetic limits were handled properly. However:

- The result can change when **adjacency list / priority queue order** changes;
- By default it is unknown whether it has the **fewest edges** among shortest paths;
- It does not guarantee the **lexicographically smallest** vertex sequence;
- It does not tell you how many tied solutions exist;
- Updating `parent[v]` arbitrarily when `candidate==dist[v]` can create **parent cycles** when weight-0 edges exist.

Therefore `parent[]` is good for “**print any shortest path**,” yet insufficient for every kind of tie-breaking.

## 3. Bug When Modifying `parent` on Ties: Zero-Weight Cycles

Consider the directed graph:

```text
3 -> 1 (0)
3 -> 2 (0)
1 -> 2 (0)
2 -> 1 (0)
1 -> 0 (1)
2 -> 0 (1)
```

From source `3`, two paths to target `0` share total weight 1 and edge count 2:

```text
3 -> 1 -> 0
3 -> 2 -> 0
```

The lexicographically smallest path is `[3,1,0]`. Yet edges `1→2` and `2→1` are also **tight** because both `1,2` have `dist=0`.

A Dijkstra variant updating `parent` when:

```text
if candidate <= dist[v]:
    parent[v] = u
```

can end up setting `parent[1]=2` and `parent[2]=1`. Tracing parents backward from 1 or 2 loops **1→2→1→...**, even though distances are right. Even the rule “pick smaller parent ID” does not automatically fix this if the source has a large ID and tight edges form a cycle.

**Lesson:** Equal `dist[v]` values do not mean `parent[u]→parent[v]` remains a tree. One must consider the optimal-path structure, especially with weight-0 edges.

### Why Doesn't Simply Sorting Adjacency Lists Solve It?

Sorting neighbors makes **output more deterministic**, yet a neighbor having a smaller ID does not guarantee the full sequence from the source is lexicographically smallest. Two paths with different final parents can have very different prefixes:

```text
s -> 1 -> 9 -> t
s -> 2 -> 3 -> t
```

If both share total weight and edge count, the path via 1 is lexicographically smaller, even though `t`'s immediate parent `9` is **greater** than `3`. Comparing `parent[t]` by ID cannot compare **entire sequences**.

A lexicographic-selection algorithm must account for the **earliest differing position in the full vertex sequence** or use a proven structure/rule.

## 4. Full Example: Tied Paths, Duplicate Edges, and 0-Cycles

Consider a 9-vertex directed graph `0..8`, source `s=0`, with edges:

```text
0 -> 1 (2)
0 -> 1 (2)     // two identical parallel edges
0 -> 2 (2)
0 -> 3 (1)
1 -> 4 (2)
2 -> 4 (2)
3 -> 5 (1)
5 -> 4 (2)
4 -> 6 (1)
1 -> 6 (5)
2 -> 6 (5)
0 -> 7 (0)
7 -> 0 (0)     // zero-total-weight cycle
7 -> 1 (2)
7 -> 2 (2)
7 -> 7 (0)     // zero-weight self-loop
vertex 8 has no edges
```

Paths to 6:

| Vertex Sequence | Total Weight | Edge Count |
| --- | ---: | ---: |
| `[0,1,4,6]` | `2+2+1 = 5` | **3** |
| `[0,2,4,6]` | `2+2+1 = 5` | **3** |
| `[0,3,5,4,6]` | `1+1+2+1 = 5` | 4 |
| `[0,7,1,4,6]` | `0+2+2+1 = 5` | 4 |
| `[0,7,2,4,6]` | `0+2+2+1 = 5` | 4 |
| `[0,1,6]` | `2+5 = 7` | 2 |

Notably, there are infinitely many shortest **walks** of weight 5 if repeating cycle `0→7→0` arbitrarily before going to 6 is allowed. However, those walks have **more edges**, so they do not compete under the second condition “fewest edges.”

Under the lesson's three-tier rule:

```text
Minimum total weight = 5.
Among ways achieving weight 5, minimum edge count = 3.
Two vertex sequences achieve both: [0,1,4,6] and [0,2,4,6].
Lexicographically smallest representative = [0,1,4,6].
Number of vertex sequences optimal in distance + hops = 2.
```

We intentionally count **distinct vertex sequences**, not **individual edge IDs**. Because two copies of `0→1` have equal weight, counting **edge** sequences would double-count the route via 1; in this lesson, `[0,1,4,6]` is counted **once**.

### Dijkstra Distances from 0

```text
vertex:    0  1  2  3  4  5  6  7  8
dist:      0  2  2  1  4  2  5  0  INF
minHops:   0  1  1  1  2  2  3  1  -1
ways:      1  1  1  1  2  1  2  1   0
```

`ways` is the number of vertex sequences with **minimum weight and minimum edge count** from 0 to each vertex, modulo `1_000_000_007`. At vertex 4 there are two sequences `[0,1,4]` and `[0,2,4]`. At vertex 6 there are two corresponding sequences ending with 6.

Vertex 8 is unreachable: `dist[8]=INF`, `minHops[8]=-1`, `ways[8]=0`. For `s=t=0`, the zero-edge path `[0]` has weight 0, edge count 0, and only one vertex sequence is optimal under the first two criteria despite the zero-weight cycle.

## 5. Step 1: Compute Distances Without Updating Parent on Ties

For a nonnegative directed graph, run Dijkstra from source `s`:

```text
dist[s] = 0, others INF
priority queue initially holds (s,0)

while heap is not empty:
    (u,d) = pop min
    if d != dist[u]: skip stale record

    for edge u -> v of weight w >= 0:
        cand = d + w      // must control overflow
        if cand < dist[v]:
            dist[v] = cand
            push (v,cand)
```

**No need to store `parent[]` in this step**. Dijkstra only guarantees exact `dist[]`; tie-breaking is handled explicitly in the subsequent steps.

### Why Does Dijkstra Remain Correct with 0-Edges?

Dijkstra requires `w≥0`, **not** `w>0`. When popping a vertex with minimum distance from the heap, no path through remaining vertices can lower its distance because subsequent edges are nonnegative.

Zero-weight edges can cause multiple vertices to share equal `dist` or form 0-cycles. Dijkstra still computes distances accurately. The subtlety lies in **path reconstruction/counting**, not distances.

### Overflow Warning in Java

Wrong if written directly:

```java
long candidate = distance + weight;
```

With huge values, `long` can overflow and flip positive sums negative. Then relaxation can accept a fake “shorter path.”

The program uses:

```java
long sum = Math.addExact(distance, weight);
```

and reserves `Long.MAX_VALUE` as sentinel `INF`; if a result hits the sentinel or addition overflows `long`, the program throws an explicit `ArithmeticException`. This is a **documented data limit**, not a promise to support arbitrarily huge sums. To support larger numbers, switch all distances/sums/comparators to `BigInteger` or another exact representation.

The demo deliberately checks **every evaluated candidate addition** stays strictly below the sentinel, rather than silently dropping a huge edge even if it would not yield an optimal path.

## 6. Step 2: Retain Tight Edges

Once `dist[]` is computed, an edge `u→v` of weight `w` is called **tight** if:

```text
dist[u] is finite
dist[v] is finite
dist[u] + w(u,v) == dist[v]
```

Let `T` be the graph with the same vertices keeping only tight edges. Starting from source `s` and following edges of `T`:

```text
s=v0 -> v1 -> ... -> vk=v
```

we have:

```text
dist[v1] = dist[v0] + w(v0,v1)
dist[v2] = dist[v1] + w(v1,v2)
...
dist[v]  = dist[s] + total weight = total weight
```

since `dist[s]=0`. In other words, **every walk in `T` from `s` to `v` has total weight equal to `dist[v]`**. Conversely, if a path from `s` to `v` attains the exact minimum total weight, every prefix of that path must also have optimal distance and every edge on it must be tight; if a prefix were suboptimal, replacing it with a shorter prefix would shorten the whole path.

Therefore:

> **The tight-edge graph captures precisely those transitions that can appear on shortest paths from the source** (under the walk and prefix reasoning above).

### Why Can the Tight-Edge Graph Have Cycles?

For a tight edge `u→v`:

```text
dist[v] = dist[u] + w
```

If `w>0`, distance **strictly increases**. If `w=0`, distances can be **equal**.

Hence if all weights are **strictly positive**, `T` is a DAG ordered by increasing `dist`; yet if 0-edges are allowed, `T` **can contain 0-cycles**.

Example:

```text
dist[0] = dist[7] = 0
0 -> 7 (0) is a tight edge
7 -> 0 (0) is also a tight edge
```

Graph `T` contains cycle `0→7→0`. **You cannot** blindly topological-sort by `dist` when distances tie, nor run DFS counting all walks without handling cycles.

### Deduplicating Parallel Edges to Count Vertex Sequences

If two tight edges `u→v` share the same endpoints, they represent the **same step in a vertex sequence**. Because this lesson counts **vertex sequences**, we **deduplicate by `(u,v)` in `T`**.

The code uses `TreeSet<Integer>` for tight neighbors, both **sorting by increasing ID** for lexicographic selection and removing duplicate endpoints.

If a problem counts **paths by edge ID**, multiplicity must be kept and the counting formula adjusted; do not reuse this demo's count mechanically for that convention.

## 7. Step 3: BFS on `T` to Minimize Edge Count and Count Ways

Edges in `T` each have **unit step cost 1**. Run BFS from `s` to find `hops[v]`: minimum number of edges from `s` to `v` in `T`.

```text
hops[v] = -1 for every v
ways[v] = 0 for every v

hops[s] = 0
ways[s] = 1
queue = [s]

while queue is not empty:
    u = popFront()

    for v in tight[u]:       // deduplicated u->v
        if hops[v] == -1:
            hops[v] = hops[u] + 1
            ways[v] = ways[u]
            enqueue(v)

        else if hops[v] == hops[u] + 1:
            ways[v] = (ways[v] + ways[u]) mod M

        otherwise:
            do not use this edge for fewest-edge paths to v
```

**Why is updating `ways[v]` on an already discovered vertex still exact?** BFS processes layer by layer: `hops=0,1,2,...`. Every vertex in layer `k−1` is popped **before** any vertex in layer `k`, so all edges from layer `k−1` contributing to `ways[v]` have been processed before `v` propagates its count to the next layer.

Every fewest-edge path from `s` to `v` in `T` has `hops[v]` steps. Because all edges belong to `T`, its total weight equals `dist[v]`. Thus BFS on `T` solves the **secondary objective of fewest edges among shortest-distance walks**.

### No Cycles Among Counting Edges

Even if `T` has 0-cycles, edges used to accumulate `ways` all satisfy:

```text
hops[v] = hops[u] + 1
```

Along those edges, `hops` strictly increases. No cycle can return to an earlier hop level. That is why **counting shortest vertex sequences optimal in both distance and edge count** remains finite and solvable with BFS, even when `T` contains 0-cycles.

### Why Not Add Along Every Tight Edge?

If we did `ways[v] += ways[u]` along **every** tight edge `u→v`, same-layer edges or 0-loops would double-count paths or even face infinitely many shortest-weight walks.

Add only when `hops[v]==hops[u]+1`. A tight edge `u→v` reaching `v` in more hops **cannot belong to any solution optimal in both criteria**.

### Modulo Counting and the Meaning of 0

With `M=1_000_000_007`, `ways[v]` returns the **count of optimal vertex sequences modulo `M`**, not the exact integer when counts are huge.

A reachable vertex can have `ways[v]==0` if the count is divisible by `M`. Never use `ways[v]==0` to test “unreachable”; check `dist[v]==INF` or `hops[v]==−1` instead.

If exact counts are needed and input sizes permit, replace modulo arithmetic with `BigInteger`; if a different modulus is used, adjust the addition step accordingly.

## 8. Step 4: Reconstructing the Lexicographically Smallest Representative

BFS from the source on `T` yields minimum hops and counts, yet **does not automatically make `parent[]` produce the lexicographically smallest vertex sequence**. To pick a representative under our three criteria, run **reverse BFS from target `t`** on the tight-edge graph.

### Computing Remaining Shortest Hops to Target

From `T`, build `reverseTight` by reversing each tight edge `u→v` into `v→u`. Then run BFS from `t` on `reverseTight`:

```text
toTarget[v] = minimum edges in T from v to t
toTarget[t] = 0
toTarget[v] = -1 if v cannot reach t in T
```

If `t` is reachable from `s`, then:

```text
toTarget[s] = hops[t]
```

because both measure the minimum edge count among tight paths connecting `s` to `t`.

### Greedy Step Selection

Start at `u=s`, where `toTarget[u]≥0`. Among all neighbors `v` of `u` in `tight[u]`, pick the **smallest ID** satisfying:

```text
toTarget[v] == toTarget[u] - 1
```

Append `v` to the path and set `u=v`. Repeat until reaching `t`.

Since `toTarget` decreases by exactly 1 each step, the algorithm surely reaches `t` in **exactly `hops[t]` edges** and **cannot repeat vertices**. Every step is a tight edge, so total weight equals `dist[t]`.

### Why Does Greedy Yield the Lexicographically Smallest Path?

Suppose a common prefix ending at `u` is fixed. Neighbors `v` satisfying `toTarget[v]=toTarget[u]−1` are **precisely those choices capable of completing an optimal path in the fewest remaining hops**.

Two paths sharing a prefix and total hops are compared lexicographically at their **first differing vertex**. Picking the smallest-ID neighbor among valid optimal continuations makes the prefix one step longer as small as possible. By induction on each position, the constructed sequence is **lexicographically smallest** among all paths achieving `dist[t]` and `hops[t]`.

**Do not simply pick the smallest neighbor in `tight[u]`.** A smaller neighbor might still have a tight path to the target yet require **more edges**. The `toTarget` condition preserves hop optimality.

### Difference from “Lexicographically Smallest Shortest Simple Path”

In graph:

```text
0 -> 1 (0)
1 -> 2 (0)
2 -> 3 (1)
0 -> 3 (1)
```

Both sequences `[0,1,2,3]` and `[0,3]` share total weight 1. If **fewest edges** is prioritized, pick `[0,3]`. If only **lexicographic order** among all simple shortest paths is prioritized regardless of edge count, `[0,1,2,3]` is smaller because after prefix `0`, `1<3`.

Different specifications produce different results. This algorithm **deliberately** prioritizes **fewest edges first, lexicographic order second**.

## 9. Complete Proof for the Distance – Hops – Lexicographic Rule

To be sure no solution is lost, separate the propositions:

### Proposition A — Every Shortest Path Uses Only Tight Edges

Suppose path `P=s=v0,...,vk=t` totals `dist[t]`. If at some prefix to `vi`, `P`'s prefix weight exceeded `dist[vi]`, swapping in a shorter path to `vi` would yield a **walk** to `t` of smaller weight, contradicting `P` being shortest. With nonnegative weights, if the replacement creates a cycle, that nonnegative cycle can be removed without increasing weight.

Thus every prefix sums to `dist[vi]`, so every edge satisfies:

```text
dist[vi] + w(vi,vi+1) = dist[vi+1]
```

which means it is a tight edge.

### Proposition B — Every Walk in `T` from the Source Has Optimal Total Weight

For any tight-edge sequence `s=v0→...→vk=t`, summing the equations:

```text
w(vi,vi+1) = dist[vi+1] - dist[vi]
```

telescopes to:

```text
sum weights = dist[t] - dist[s] = dist[t].
```

Hence tight walks always achieve the shortest distance.

### Proposition C — BFS on `T` Finds Exact Minimum Hops and Counts

BFS processes layer by layer in `hops`, so first discovering `v` gives the fewest edges to `v` in `T`. Paths optimal in both weight and edge count are precisely shortest-hop paths in `T` (by A and B).

Accumulating counts over every edge increasing `hops` by 1 yields the exact number of optimal vertex sequences: each sequence to `v` ends through a predecessor `u` in layer `hops[v]−1`; prefixes to `u` are counted once by induction. Deduplicating parallel edges by endpoint avoids double-counting one vertex sequence due to duplicate edges.

### Proposition D — Greedy Chooses the Lexicographically Smallest Sequence

Any fewest-edge path from `u` to `t` in `T` must pick `v` with `toTarget[v]=toTarget[u]−1`. Any choice failing this cannot start a path with minimum remaining hops.

Greedy picks the **smallest ID** among valid choices. If another optimal path were lexicographically smaller, at the first differing index it would pick a smaller ID than greedy, contradicting greedy inspecting all valid choices. Hence the built path is lexicographically smallest.

### Proposition E — No Infinite Loops from 0-Edges

Along the reconstructed path, `toTarget` decreases by exactly one per edge. Returning to a visited vertex is impossible because `toTarget` cannot hold two distinct values. Therefore reconstruction **terminates in exactly `hops[t]` steps**, even when `T` contains 0-cycles.

## 10. Counting “Multiple Tied Solutions”: Define What Is Counted

At least four concepts are often confused:

1. **Multiple paths with equal distance:** may differ in edge count and vertex sequence.
2. **Multiple paths with equal distance and equal minimum edge count:** this is what `ways[]` counts.
3. **Multiple shortest walks:** allows repeating vertices/edges; with 0-cycles there can be **infinitely many** optimal walks.
4. **Multiple shortest simple paths:** counts only paths without repeated vertices; finite on finite graphs, yet counting them in general can be hard when 0-cycles exist.

### A 0-Cycle Creates Infinitely Many Shortest Walks on an Optimal Route

If from source `s` one reaches `u` costing `d`, at `u` one can traverse a cycle of total weight 0, and from `u` reach target `t` optimally, then repeating the 0-cycle arbitrarily creates **infinitely many walks** totaling `dist[t]`.

Do not use naive DP on a cyclic tight graph to count all shortest walks: recursion can loop infinitely, or arbitrary-order summation produces wrong counts.

**If counting all shortest walks is required**, first check whether a 0-cycle exists on any optimal `s→t` route. Check SCCs/cycles in the portion of the tight graph both reachable from `s` and able to reach `t`; if such a 0-cycle exists, the number of optimal walks is infinite.

### How Does the Fewest-Edges Criterion Resolve This?

Repeating any cycle **increases edge count**. Because our secondary criterion is fewest edges, no min-distance/min-hop path repeats a vertex. Counting edges only go from layer `hops=k` to layer `k+1`, forming a layered DAG even when the original tight graph is not a DAG.

This makes counting **min-distance/min-hop vertex sequences** both well-defined and simple to implement with BFS.

### Parallel Edges: Vertex Sequences vs Edge Sequences

There are two copies of edge `0→1` with weight 2. For `[0,1,4,6]`:

- **Counting vertex sequences:** only one `[0,1,4,6]`.
- **Counting edge sequences by edge ID:** two distinct choices for `0→1`.

The demo code **deduplicates `u→v` in `T`** to count vertex sequences. If a problem defines parallel edges as **distinct routes**, preserve multiplicity and adjust `ways` updates; do not use the demo's answer directly.

## 11. Connections to BFS, Dijkstra, and Bellman–Ford

### BFS When All Edges Have Equal Weight

In **unweighted** graphs, `dist[v]` already equals minimum edge count. Shortest paths automatically share optimal hops; no separate secondary optimization is needed. A lexicographically smallest path can be built by:

1. BFS from `s` for `distFromS`;
2. BFS on the reversed graph from `t` for `distToT`;
3. From `u`, pick the smallest neighbor `v` satisfying:

```text
distFromS[v] = distFromS[u] + 1
distFromS[v] + distToT[v] = distFromS[t]
```

This follows the exact same spirit: **traverse only edges on optimal paths, then greedily pick by lexicographic order**.

### Dijkstra with Nonnegative Weights

Dijkstra computes `dist[]`, where 0-edges are valid. The tight graph may have 0-cycles, so if counting or min-hop/lex selection is needed, building the tight graph followed by BFS is a safe choice.

**Alternative approach:** run Dijkstra optimizing directly over pairs `(totalWeight, hopCount)`, ordered lexicographically: weight first, hops second. When updating `parent`, care is still needed if **whole-sequence lexicographic order** is wanted; comparing parent IDs does not suffice. The two-stage approach in this lesson is easier to prove.

### Bellman–Ford with Negative Edges

When negative edges exist, **do not run standard Dijkstra**. Bellman–Ford can compute finite distances if no negative cycle affects the target. Once finite `dist[]` values are found with proper **negative-cycle** handling, one can still define tight edges `dist[u]+w=dist[v]` and reconstruct min-hop/lex paths along them among vertices with finite distances.

However, if a **negative cycle is reachable from the source and can reach the target**, walk weights to the target can decrease infinitely by looping the cycle. Then **no finite minimum distance exists** for that query; never print a bogus “shortest” path.

If a negative cycle is reachable from `s` yet **cannot reach `t`**, it does not necessarily invalidate shortest distances from `s` to `t`. A rigorous Bellman–Ford implementation must separate vertices affected by negative cycles from unaffected target queries.

**The Java program below intentionally supports only nonnegative weights** to focus on reconstruction and tie-breaking; it rejects negative edges rather than falling back to Bellman–Ford.

### Undirected Graphs with Negative Edges

If a negative-weight undirected edge is represented as two arcs `u→v` and `v→u`, traversing back and forth forms a **negative cycle** in walk semantics, so standard shortest-walk problems may lack finite minima. This is another reason to check carefully whether **walks or simple paths** are allowed, and never port undirected handling blindly to negative weights.

## 12. Java 17+ — Complete Program with Independent Oracle

Program **ShortestPathTiesDemo.java** implements:

- Directed graph with `n` vertices `0..n−1`; edges `(from,to,weight≥0)`; allows self-loops and parallel edges.
- **Dijkstra** via `PriorityQueue`, checking overflow on all weight additions.
- Tight graph via `dist[u]+w=dist[v]`, using `TreeSet` to **sort and deduplicate edges by vertex pair**.
- Forward BFS from source on the tight graph for **`hops[]`** and **`ways[] mod 1_000_000_007`**.
- For any target, reverse BFS from target on the tight graph, then greedily pick the smallest neighbor reducing `toTarget[]` by 1 to find the lexicographically smallest representative.
- Cross-checks across **4,114 directed graphs `n=0..3`**: tests every state **absent / weight 0 / weight 1 / weight 2** for each distinct vertex pair, comparing every source–target query against **brute-force enumeration of all simple paths**.
- The brute-force oracle evaluates total weight, edge count, lexicographic order, and optimal vertex-sequence counts directly; **it does not use Dijkstra or tight graphs** to decide answers.

### API Design

```text
ShortestPaths(graph, source)
    .answer(target)

Answer:
    reachable = is there a path from source to target?
    distance  = minimum total weight (if reachable)
    hops      = fewest edges among paths with optimal distance
    ways      = count of vertex sequences optimal in distance/hops mod 1e9+7
    path      = lexicographically smallest vertex-ID sequence among those paths
```

For an **unreachable** target, the code returns:

```text
reachable=false
distance=-1
hops=-1
ways=0
path=[]
```

`distance=-1` is merely a sentinel in **Answer** since graphs have no negative weights; inside Dijkstra's array, `INF=Long.MAX_VALUE`. Never test `ways==0` for unreachability because modulo counts can be 0 even when paths exist.

To keep test semantics clean, the program **counts only vertex sequences**. When a graph has parallel arcs sharing endpoints, the brute-force oracle also reduces to **minimum-weight arc per endpoint**, since only the lightest arc can appear on an optimal path for a given vertex sequence.

### Complete Source Code — ShortestPathTiesDemo.java

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.PriorityQueue;
import java.util.TreeMap;
import java.util.TreeSet;

public class ShortestPathTiesDemo {
    static final long MOD = 1_000_000_007L;
    static final long INF = Long.MAX_VALUE;

    record Edge(int to, long weight) {}
    record State(int vertex, long distance) {}

    record Answer(boolean reachable, long distance,
                  int hops, long ways, List<Integer> path) {}

    record Counts(int graphs, long queries) {}

    static final class Graph {
        final int n;
        final List<List<Edge>> adj;

        Graph(int n) {
            if (n < 0) {
                throw new IllegalArgumentException("n must be nonnegative");
            }
            this.n = n;
            adj = new ArrayList<>(n);
            for (int i = 0; i < n; i++) {
                adj.add(new ArrayList<>());
            }
        }

        void addEdge(int from, int to, long weight) {
            if (from < 0 || to < 0 || from >= n || to >= n
                    || weight < 0) {
                throw new IllegalArgumentException(
                    "bad endpoint or negative weight");
            }
            adj.get(from).add(new Edge(to, weight));
        }
    }

    // Evaluated additions must be representable and < INF.
    // Never silently ignore edges when costs exceed the limit.
    static long addCost(long a, long b) {
        if (a < 0 || b < 0 || a == INF) {
            throw new IllegalArgumentException(
                "cost must be finite nonnegative");
        }
        long sum = Math.addExact(a, b);
        if (sum == INF) {
            throw new ArithmeticException(
                "Long.MAX_VALUE is reserved for INF");
        }
        return sum;
    }

    static final class ShortestPaths {
        final Graph graph;
        final int source;
        final long[] dist;
        final int[] hops;
        final long[] ways;
        final List<List<Integer>> tight;
        final List<List<Integer>> reverseTight;

        ShortestPaths(Graph graph, int source) {
            if (graph == null
                    || source < 0 || source >= graph.n) {
                throw new IllegalArgumentException("invalid source");
            }
            this.graph = graph;
            this.source = source;
            this.dist = dijkstra();
            this.tight = new ArrayList<>(graph.n);
            this.reverseTight = new ArrayList<>(graph.n);
            buildTightGraphs();

            this.hops = new int[graph.n];
            this.ways = new long[graph.n];
            Arrays.fill(hops, -1);
            countMinimumHopPaths();
        }

        private long[] dijkstra() {
            long[] result = new long[graph.n];
            Arrays.fill(result, INF);
            result[source] = 0;

            PriorityQueue<State> queue = new PriorityQueue<>(
                Comparator.comparingLong(State::distance)
                    .thenComparingInt(State::vertex)
            );
            queue.add(new State(source, 0));

            while (!queue.isEmpty()) {
                State cur = queue.remove();
                int u = cur.vertex();
                if (cur.distance() != result[u]) {
                    continue; // Skip stale PQ record.
                }

                for (Edge edge : graph.adj.get(u)) {
                    long cand = addCost(
                        cur.distance(), edge.weight());

                    if (cand < result[edge.to()]) {
                        result[edge.to()] = cand;
                        queue.add(new State(edge.to(), cand));
                    }
                }
            }
            return result;
        }

        private void buildTightGraphs() {
            List<TreeSet<Integer>> unique = new ArrayList<>();
            for (int u = 0; u < graph.n; u++) {
                unique.add(new TreeSet<>());
                reverseTight.add(new ArrayList<>());
            }

            for (int u = 0; u < graph.n; u++) {
                if (dist[u] == INF) {
                    continue;
                }
                for (Edge edge : graph.adj.get(u)) {
                    long cand = addCost(dist[u], edge.weight());
                    if (cand == dist[edge.to()]) {
                        // TreeSet deduplicates u->v arcs.
                        unique.get(u).add(edge.to());
                    }
                }
            }

            for (int u = 0; u < graph.n; u++) {
                tight.add(List.copyOf(unique.get(u)));
            }
            for (int u = 0; u < graph.n; u++) {
                for (int v : tight.get(u)) {
                    reverseTight.get(v).add(u);
                }
            }
        }

        // BFS on tight graph: minimize hops and count vertex sequences.
        private void countMinimumHopPaths() {
            ArrayDeque<Integer> queue = new ArrayDeque<>();
            hops[source] = 0;
            ways[source] = 1;
            queue.addLast(source);

            while (!queue.isEmpty()) {
                int u = queue.removeFirst();

                for (int v : tight.get(u)) {
                    if (hops[v] == -1) {
                        hops[v] = hops[u] + 1;
                        ways[v] = ways[u];
                        queue.addLast(v);
                    } else if (hops[v] == hops[u] + 1) {
                        ways[v] = (ways[v] + ways[u]) % MOD;
                    }
                }
            }
        }

        Answer answer(int target) {
            if (target < 0 || target >= graph.n) {
                throw new IllegalArgumentException("invalid target");
            }
            if (dist[target] == INF) {
                return new Answer(
                    false, -1, -1, 0, List.of());
            }

            // Reverse BFS for remaining minimum hops to t.
            int[] toTarget = new int[graph.n];
            Arrays.fill(toTarget, -1);
            ArrayDeque<Integer> queue = new ArrayDeque<>();
            toTarget[target] = 0;
            queue.addLast(target);

            while (!queue.isEmpty()) {
                int v = queue.removeFirst();
                for (int u : reverseTight.get(v)) {
                    if (toTarget[u] == -1) {
                        toTarget[u] = toTarget[v] + 1;
                        queue.addLast(u);
                    }
                }
            }

            if (toTarget[source] != hops[target]) {
                throw new AssertionError(
                    "forward and reverse hops disagree");
            }

            // Greedy: pick smallest neighbor still achieving min hops.
            ArrayList<Integer> path = new ArrayList<>();
            int u = source;
            path.add(u);

            while (u != target) {
                int next = -1;
                for (int v : tight.get(u)) {
                    if (toTarget[v] == toTarget[u] - 1) {
                        next = v;
                        break; // tight[u] is already sorted ascending.
                    }
                }
                if (next == -1) {
                    throw new AssertionError(
                        "no tight next vertex to target");
                }
                path.add(next);
                u = next;
            }

            return new Answer(
                true, dist[target], hops[target],
                ways[target], List.copyOf(path));
        }
    }

    static String show(Answer a) {
        if (!a.reachable()) {
            return "unreachable";
        }
        return "distance=" + a.distance()
            + ", hops=" + a.hops()
            + ", ways=" + a.ways()
            + ", path=" + a.path();
    }

    static String showDistances(long[] dist) {
        ArrayList<String> text = new ArrayList<>();
        for (long value : dist) {
            text.add(value == INF ? "INF" : Long.toString(value));
        }
        return text.toString();
    }

    // Brute-force oracle for small n.
    // For each (u,v), keep lightest edge to count VERTEX SEQUENCES
    // rather than parallel edge IDs.
    static final class BruteOracle {
        final List<List<Edge>> uniqueEdges = new ArrayList<>();
        final boolean[] seen;
        final ArrayList<Integer> path = new ArrayList<>();
        final int target;

        long bestCost = INF;
        int bestHops = Integer.MAX_VALUE;
        long ways = 0;
        List<Integer> bestPath = List.of();

        BruteOracle(Graph graph, int source, int target) {
            this.target = target;
            this.seen = new boolean[graph.n];

            for (int u = 0; u < graph.n; u++) {
                TreeMap<Integer, Long> minimum =
                    new TreeMap<>();

                for (Edge edge : graph.adj.get(u)) {
                    minimum.merge(
                        edge.to(), edge.weight(),
                        (x, y) -> Math.min(x, y));
                }

                ArrayList<Edge> candidates = new ArrayList<>();
                for (Map.Entry<Integer, Long> item
                        : minimum.entrySet()) {
                    candidates.add(
                        new Edge(item.getKey(), item.getValue()));
                }
                uniqueEdges.add(List.copyOf(candidates));
            }

            seen[source] = true;
            path.add(source);
        }

        private static boolean lexSmaller(
                List<Integer> a, List<Integer> b) {
            int common = Math.min(a.size(), b.size());
            for (int i = 0; i < common; i++) {
                int x = a.get(i), y = b.get(i);
                if (x != y) {
                    return x < y;
                }
            }
            return a.size() < b.size();
        }

        private void dfs(int u, long cost) {
            if (u == target) {
                int hops = path.size() - 1;

                if (cost < bestCost
                        || (cost == bestCost
                            && hops < bestHops)) {
                    bestCost = cost;
                    bestHops = hops;
                    ways = 1;
                    bestPath = List.copyOf(path);
                } else if (cost == bestCost
                        && hops == bestHops) {
                    ways = (ways + 1) % MOD;
                    if (lexSmaller(path, bestPath)) {
                        bestPath = List.copyOf(path);
                    }
                }
                return;
            }

            for (Edge edge : uniqueEdges.get(u)) {
                int v = edge.to();
                if (seen[v]) {
                    continue; // Enumerate simple paths only.
                }

                long nextCost = addCost(cost, edge.weight());
                if (nextCost > bestCost) {
                    continue;
                }

                seen[v] = true;
                path.add(v);
                dfs(v, nextCost);
                path.remove(path.size() - 1);
                seen[v] = false;
            }
        }

        Answer run() {
            dfs(path.get(0), 0);
            if (bestCost == INF) {
                return new Answer(false, -1, -1, 0, List.of());
            }
            return new Answer(
                true, bestCost, bestHops, ways, bestPath);
        }
    }

    // Compare two independent approaches: Dijkstra + tight/BFS/greedy
    // and brute-force simple paths under the 3-tier criteria.
    static Counts verifyAllSmallGraphs() {
        int graphCount = 0;
        long queryCount = 0;

        for (int n = 0; n <= 3; n++) {
            ArrayList<int[]> possible = new ArrayList<>();
            for (int u = 0; u < n; u++) {
                for (int v = 0; v < n; v++) {
                    if (u != v) {
                        possible.add(new int[]{u, v});
                    }
                }
            }

            int variants = 1;
            for (int i = 0; i < possible.size(); i++) {
                variants *= 4; // absent, weight 0, 1, 2.
            }

            for (int code = 0; code < variants; code++) {
                int remaining = code;
                Graph graph = new Graph(n);

                for (int[] pair : possible) {
                    int kind = remaining % 4;
                    remaining /= 4;
                    if (kind != 0) {
                        graph.addEdge(
                            pair[0], pair[1], kind - 1L);
                    }
                }

                graphCount++;
                for (int source = 0; source < n; source++) {
                    ShortestPaths fast =
                        new ShortestPaths(graph, source);

                    for (int target = 0; target < n; target++) {
                        Answer got = fast.answer(target);
                        Answer expected =
                            new BruteOracle(
                                graph, source, target).run();

                        if (!got.equals(expected)) {
                            throw new AssertionError(
                                "shortest-path mismatch: n=" + n
                                + ", code=" + code
                                + ", s=" + source
                                + ", t=" + target
                                + ", got=" + got
                                + ", expected=" + expected);
                        }
                        queryCount++;
                    }
                }
            }
        }
        return new Counts(graphCount, queryCount);
    }

    public static void main(String[] args) {
        Graph sample = new Graph(9);
        int[][] edges = {
            {0,1,2}, {0,1,2}, {0,2,2}, {0,3,1},
            {1,4,2}, {2,4,2}, {3,5,1}, {5,4,2},
            {4,6,1}, {1,6,5}, {2,6,5},
            {0,7,0}, {7,0,0}, {7,1,2}, {7,2,2},
            {7,7,0}
        };
        for (int[] e : edges) {
            sample.addEdge(e[0], e[1], e[2]);
        }

        ShortestPaths plan = new ShortestPaths(sample, 0);
        System.out.println("Distances from 0: "
                           + showDistances(plan.dist));
        System.out.println("Minimum hops: "
                           + Arrays.toString(plan.hops));
        System.out.println("Counts mod 1000000007: "
                           + Arrays.toString(plan.ways));
        System.out.println("0 -> 6: " + show(plan.answer(6)));
        System.out.println("0 -> 4: " + show(plan.answer(4)));
        System.out.println("0 -> 8: " + show(plan.answer(8)));
        System.out.println("0 -> 0: " + show(plan.answer(0)));

        // Vertices 1 and 2 form a zero-cost cycle.
        // Avoid updating parent on equal distances.
        Graph ties = new Graph(4);
        ties.addEdge(3, 1, 0);
        ties.addEdge(3, 2, 0);
        ties.addEdge(1, 2, 0);
        ties.addEdge(2, 1, 0);
        ties.addEdge(1, 0, 1);
        ties.addEdge(2, 0, 1);

        System.out.println(
            "Tie demo 3 -> 0: "
            + show(new ShortestPaths(ties, 3).answer(0)));

        Counts counts = verifyAllSmallGraphs();
        System.out.println(
            "Exhaustive: " + counts.graphs()
            + " graphs, " + counts.queries()
            + " source-target checks OK");
    }
}
```

### Compile and Run

Save with exact name **ShortestPathTiesDemo.java**. Use **JDK 17 or newer** (since the code uses `record`):

```bash
javac -encoding UTF-8 ShortestPathTiesDemo.java
java ShortestPathTiesDemo
```

**Expected stdout:**

```text
Distances from 0: [0, 2, 2, 1, 4, 2, 5, 0, INF]
Minimum hops: [0, 1, 1, 1, 2, 2, 3, 1, -1]
Counts mod 1000000007: [1, 1, 1, 1, 2, 1, 2, 1, 0]
0 -> 6: distance=5, hops=3, ways=2, path=[0, 1, 4, 6]
0 -> 4: distance=4, hops=2, ways=2, path=[0, 1, 4]
0 -> 8: unreachable
0 -> 0: distance=0, hops=0, ways=1, path=[0]
Tie demo 3 -> 0: distance=1, hops=2, ways=2, path=[3, 1, 0]
Exhaustive: 4114 graphs, 36929 source-target checks OK
```

### Explaining the Code's Output

**Distances:** `dist[6]=5` is the minimum total; `dist[8]=INF` because there is no path from 0. Cycle `0↔7` increases shortest walks yet leaves `dist[]` unchanged.

**Minimum hops:** path `0→3→5→4→6` totals weight 5 yet takes 4 edges; BFS on `T` excludes it from the secondary goal since a 3-edge path to 6 exists.

**Counts:** `ways[6]=2` and `ways[4]=2` because there are two optimal **vertex sequences**. The two parallel edges `0→1` contribute only **one** vertex sequence.

**Lexicographic representative:** comparing `[0,1,4,6]` and `[0,2,4,6]`, the first differing position is 1 versus 2. Since 1 is smaller than 2, the path via 1 is chosen.

**Source equals target:** `0→0` along the 0-edge path is `[0]`, with total weight 0 and hop count 0. Cycle `0→7→0` has total weight 0 yet more hops, so it is not counted in `ways[0]`.

**Tie demo:** subgraph with source 3 has a 0-cycle between 1 and 2; both `[3,1,0]` and `[3,2,0]` cost 1 in 2 hops. Result `[3,1,0]` is lexicographically smallest, with no parent cycle.

### Exhaustive Verification Figures

With `n` vertices, the number of **distinct ordered pairs** `u≠v` is `n(n−1)`. Each pair takes one of four states:

```text
no edge
edge of weight 0
edge of weight 1
edge of weight 2
```

Hence there are `4^(n(n−1))` graphs for fixed `n` (excluding self-loops/parallel edges). Test table:

| `n` | Graphs | `s,t` Queries per Graph | Total Queries |
| ---: | ---: | ---: | ---: |
| 0 | 1 | 0 | 0 |
| 1 | 1 | 1 | 1 |
| 2 | 16 | 4 | 64 |
| 3 | 4,096 | 9 | 36,864 |
| **Total** | **4,114** | — | **36,929** |

The independent oracle **enumerates all simple paths** for every pair `s,t`; on each path it checks total weight, edge count, lexicographic sequence, and tied solution count. This directly validates the specification, independent of the Dijkstra–tight graph–BFS core. Cases with **self-loops and parallel edges** are tested separately on the sample graphs because the exhaustive suite has at most one edge per distinct pair and no self-loops.

**Why does brute-forcing only simple paths suffice?** With nonnegative weights, any walk optimal in distance and hops that repeats a vertex contains a cycle; dropping the cycle never increases weight and strictly decreases edge count. If the cycle were positive, dropping it would also reduce weight. Thus a solution optimal in **both criteria** cannot repeat vertices. Brute-forcing simple paths is therefore a complete oracle for our chosen contract.

## 13. Complexity and Reuse Across Multiple Targets

Given `n` vertices and `m` stored directed arcs, including parallel arcs.

**Preprocessing from one source:**

1. Dijkstra with priority queue may insert up to `O(m)` records. Safe bound without decrease-key: **`O((n+m)log(n+m))`** time and `O(n+m)` memory including PQ.
2. Scanning all edges for tight edges: `O(n+m)` checks.
3. Using `TreeSet` to sort and deduplicate tight neighbors: inserting at most `m` items costs at most `O(m log(n+1))` across vertex sets; this can be replaced with sort–unique or hashing if needed.
4. BFS on `T` for `hops[]` and `ways[]`: `O(n+m_T)`, where `m_T≤m` is the count of deduplicated tight vertex pairs.
5. Total preprocessing is neatly bounded by **`O((n+m)log(n+m))`**, excluding bit widths of arithmetic additions; memory **`O(n+m)`**.

**Each target query `t` after preprocessing:**

- Reverse BFS on `reverseTight` to compute `toTarget[]`: `O(n+m_T)`.
- Greedy path construction: traverses exact `hops[t]` edges; checks neighbors at vertices along the path, totaling at most `O(n+m_T)`.
- Thus returning the lexicographic representative path costs **`O(n+m_T)` per target** in this straightforward version. If only distance/hops/ways are needed, direct array lookup is **`O(1)` per target**.

When querying very many targets for **the same source**, `toTarget[]` can be cached per repeated target, or a dedicated structure designed for multi-target lexicographic selection. Never claim every representative path query is `O(1)` merely because Dijkstra ran once.

**Memory:** Graph `O(n+m)`, tight/reverse graph `O(n+m_T)`, `dist/hops/ways` arrays `O(n)`, queue/stack/PQ accordingly; total `O(n+m)`.

### When Only Any One Path Is Needed

If a problem only asks for **any shortest path**, with no tie-breaking or counting, storing `parent[]` on **strict improvements** in BFS/Dijkstra is shorter and faster. Building the tight graph plus two BFS passes is meant for constrained tie-breaking requiring deterministic properties.

## 14. Boundary Cases to Handle

### Empty Graph `n=0`

With no vertices, **no valid source `s` or target `t` exists**. Constructing `Graph(0)` succeeds, yet calling `ShortestPaths(graph,0)` throws `IllegalArgumentException` for out-of-range source. The exhaustive suite includes the empty graph with **zero `s,t` queries** there.

### Source Equals Target

The zero-edge path `[s]` has weight 0 and 0 hops, optimal under both criteria with nonnegative weights, even with 0-cycles. The number of min-distance/min-hop vertex sequences is 1.

### Unreachable Target

If `dist[t]=INF`, do not construct a path from `parent[t]`. Return explicit `reachable=false` and `path=[]`. In the code, `distance/hops=-1` are result sentinels; `ways=0`, yet never use `ways` to infer reachability.

### Multiple Edges with Matching Endpoints

If edges `u→v` have weights 3 and 5, only weight 3 can appear on an optimal path using that pair. If there are two copies both weighing 3, under our **vertex-sequence** counting contract they represent one step `u,v`. `TreeSet` deduplicates endpoints **after checking tightness**.

### 0-Edges and 0-Cycles

Dijkstra remains valid. Yet the tight graph can contain cycles; use hop-based BFS for min-hops and greedy decreasing `toTarget` to avoid loops. Never count all walks on the tight graph without checking for cycles.

### Negative Edges

The code rejects `weight<0`. If the actual problem has negative edges, change the distance algorithm and check for negative cycles. Never run Dijkstra on such inputs hoping results work out by luck.

### Very Large Distance Values

`Long.MAX_VALUE` is reserved for `INF`. If an evaluated addition cannot be represented or hits `INF`, the code throws an exception. The data contract requires **all evaluated candidate sums to lie within `0..Long.MAX_VALUE−1`**; never silently truncate or wrap.

### Huge Path Counts

`ways[]` returns modulo `1_000_000_007`, not the exact path count when counts exceed the modulus. If a modulo value equals 0, the vertex can still be reachable; rely on `dist/hops` for reachability.

### Lexicographic Order by Labels Other Than IDs

If vertices are strings like `"A"`, `"B"`, or place names, “lexicographically smallest” must compare by the **specified labels**, not automatically by assigned integer IDs. The code sorts by 0-based integer ID; if labels are strings, supply appropriate mapping and comparators.

## 15. Common Mistakes in Reconstruction and Tie-Breaking

**1. Printing only `dist[t]` when a path is required.** A distance contains no vertex sequence; `parent` or proven reconstruction is needed.

**2. Fabricating `[t]` when `t` is unreachable.** Check reachability before reconstructing.

**3. Updating `parent[v]` when `candidate==dist[v]` without managing 0-cycles.** Parents can form loops, causing reconstruction never to finish.

**4. Picking the smallest-ID `parent` and assuming the whole path is lexicographically smallest.** Comparing only the last parent does not compare the full sequence from source.

**5. Leaving tie-breaking rules unspecified.** Weight only, weight+hops, or all three criteria? Each rule yields a different solution set.

**6. Counting every tight edge as part of a min-hop path.** Tight edges can increase hops beyond optimal; add `ways` only along edges from layer `k` to `k+1`.

**7. Neglecting weight-0 edges.** Dijkstra allows 0, yet the tight graph can have cycles; never assume the tight graph is always a DAG.

**8. Assuming shortest walks are always finite.** A weight-0 cycle on an optimal route can be repeated infinitely many times.

**9. Double-counting parallel edges when counting vertex sequences.** Deduplicate tight `u→v` arcs if matching endpoints correspond to one vertex sequence.

**10. Deduplicating edges wrongly by weight before checking tightness.** For a pair `u,v`, distinct weights matter; only genuinely tight edges belong in `T`.

**11. Greedily picking the smallest neighbor merely because it is tight.** That neighbor might need more hops to reach target; require `toTarget[v]=toTarget[u]−1`.

**12. Running reverse BFS on the original graph instead of `reverseTight`.** Computing hops on non-tight edges can pick fewer-edge routes whose weight is **not** shortest.

**13. Confusing `hops[v]` from source with `toTarget[v]` to target.** The two arrays have opposite directions and meanings; greedy needs **remaining** hops to the target.

**14. Not checking overflow when adding `dist` and `weight`.** Overflow can make positive-cost routes look negative.

**15. Using `ways[v]==0` to conclude unreachable.** Modulo counts can equal 0 even when paths exist.

**16. Assuming BFS distances work for edges with differing weights.** BFS gives edge count, not arbitrary weight sums; nonnegative weights need Dijkstra.

**17. Using Dijkstra with negative edges.** Choose Bellman–Ford / appropriate algorithms and handle negative cycles.

**18. Not specifying walk vs simple path when counting.** On graphs with 0-cycles, the two interpretations give completely different totals.

**19. Comparing paths printed by two implementations directly and declaring one wrong.** If any shortest path is allowed, distinct co-optimal paths are both valid; with tie-breaking, compare by the **exact criteria tuple**.

**20. Not testing duplicate edges, self-loops, unreachable targets, and `s=t`.** These cases readily expose `parent`, counting, or reconstruction bugs.

## 16. Self-Practice Exercises

**Exercise 1 — Reconstruction via `parent`.** Given `parent=[-1,0,0,1]` with source 0. Reconstruct the path to vertex 3 and state how to handle a target `t` with `dist[t]=INF`.

**Exercise 2 — Two equal-weight paths.** Given `0→1(1),1→3(2),0→2(2),2→3(1)`. Find `dist[3]` and the two shortest paths. If lexicographically smallest sequence is preferred, which is chosen?

**Exercise 3 — Weight vs hops.** Using `0→1(0),1→2(0),2→3(1),0→3(1)`. If optimizing weight then lexicographic order, which path wins? If optimizing weight then hops then lexicographic order, which path wins?

**Exercise 4 — Tight edges.** Given `dist[0]=0,dist[1]=2,dist[2]=3`, edges `0→1(2),1→2(1),0→2(5)`, identify tight edges and explain why `0→2` does not belong to any shortest path.

**Exercise 5 — 0-cycle.** Given `0→1(0),1→0(0),1→2(1)`. Explain why there are infinitely many shortest walks to 2 while min-distance/min-hop paths remain finite.

**Exercise 6 — Counting vertex sequences.** Two parallel edges `0→1(2)` sharing endpoints and one edge `1→2(3)`. Under vertex-sequence counting, how many ways reach 2? Under edge-ID sequence counting, how does the answer change?

**Exercise 7 — BFS on tight graph.** On the 9-vertex graph from Section 4, compute `hops[4]`, `hops[6]`, and `ways[6]` by hand. Explain why `0→3→5→4→6` is not added into `ways[6]`.

**Exercise 8 — Reverse greedy.** Build `toTarget[]` for target 6 on the tight graph. At source 0, which neighbors reduce `toTarget` by exactly 1? Why pick 1 instead of 2?

**Exercise 9 — `parent` cycle.** Use the graph with source 3 and weight-0 edges `1↔2`. Trace the policy “overwrite `parent` on tied distances” to form a `parent` cycle, and explain how the two-BFS method avoids this bug.

**Exercise 10 — Correctness.** Prove that paths using only tight edges from `s` sum to `dist` and every shortest path uses only tight edges. Use both propositions to justify the min-hop secondary objective.

**Exercise 11 — Independent testing.** For `n≤3` and weights in `{0,1,2}`, generate all directed graphs without self-loops and compare the optimal solver against brute-force simple paths for every source–target pair.

**Exercise 12 — Many target queries.** Dijkstra and tight-graph BFS have been preprocessed from source. With 100,000 queries asking only `dist/hops/ways`, what is the complexity per query? If also printing the lexicographically smallest path, what cost is added?

**Exercise 13 — Undirected graphs.** Convert each nonnegative undirected edge into two directed arcs. When do 0-cycles arise? How does that affect counting shortest walks versus min-hop shortest routes?

**Exercise 14 — Bellman–Ford.** Build a graph with negative edges yet no negative cycles, find `dist` via Bellman–Ford. Then construct the tight graph and verify min-hop reconstruction; if a negative cycle is reachable and reaches the target, explain why no finite optimum exists.

**Exercise 15 — Changing priority order.** If a problem asks for “fewest edges first, minimum total weight second,” do the algorithm and result change? Why can't we keep weight-first Dijkstra and consider hops afterward?

## 17. Pre-Submission Checklist

1. **What does the problem ask for?** Distance only, any path, min-hop path, lexicographic sequence, vertex-sequence count, or edge-sequence count?
2. **Directed or undirected?** Are there parallel edges, self-loops, or multiple arcs between the same pair?
3. **What are the weights?** Unweighted, nonnegative, negative, negative cycles?
4. **Are distances computed accurately?** BFS for unweighted, Dijkstra for nonnegative, Bellman–Ford when negative edges exist with negative-cycle checks?
5. **Is there overflow?** Are all `dist+weight` additions safe for large numbers, with `INF` separated from valid values?
6. **Is reachability explicit?** Never build a fake `[t]` when `t` is unreachable; never treat modulo 0 as a sentinel.
7. **If using `parent`, when is it updated?** Have you verified tie-breaking cannot form cycles, especially with 0-edges?
8. **Are tight edges accurate?** Keep only `u→v` with `dist[u]+w=dist[v]` for finite `dist`?
9. **Are you counting the right thing?** Vertex sequences or edge sequences, deduplicating parallel arcs when appropriate?
10. **Are there 0-cycles?** Never blindly topo-sort or count all walks on the tight graph.
11. **Are hops exact?** BFS on the tight graph, counting 1 step per edge?
12. **Are ways exact?** Propagate only across edges from hop layer `k` to `k+1`, with clear modulo rules?
13. **Is lexicographic order exact?** Pick the smallest neighbor reducing `toTarget` by 1 in reverse tight BFS?
14. **Source equals target?** Path `[s]` with 0 hops, one optimal sequence?
15. **Multiple queries?** Reuse `dist/hops/ways`; account for path-reconstruction cost per target?
16. **Is testing thorough?** Includes disconnected data, tied paths, low-weight yet high-hop paths, 0-cycles, duplicate edges, and comparison against an independent brute-force oracle?

**Completion criteria:** You can **reconstruct a shortest path** from distances, understand the limits of `parent[]` on ties, and build a solver following **minimum distance → fewest edges → lexicographically smallest vertex sequence**. Your solver remains accurate with weight-0 edges, 0-cycles, parallel edges, unreachable targets, and `s=t`; when counting solutions, you explicitly specify counting **min-distance/min-hop vertex sequences modulo `M`**, never confusing it with potentially infinite shortest walks.
