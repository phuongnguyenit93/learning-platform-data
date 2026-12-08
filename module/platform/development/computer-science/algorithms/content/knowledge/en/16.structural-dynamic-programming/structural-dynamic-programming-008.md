# Traveling Salesperson Problem on Small Vertex Sets

## Learning Objectives

The **Traveling Salesperson Problem** (*TSP*) asks for a minimum-total-cost tour that starts at a city, **visits every city exactly once**, and **returns to the starting city**. In general, this is a notoriously hard combinatorial optimization problem when the number of vertices is large. However, when the vertex set under consideration is **small**, we can solve it exactly with **subset dynamic programming — bitmask DP**, commonly known as the **Held–Karp algorithm**.

After this lesson, you will be able to:

1. Formulate TSP precisely on directed or undirected graphs with weights and potentially missing edges.
2. Understand why testing all visit orders takes factorial time and when bitmask DP is appropriate.
3. Represent the set of visited vertices as an integer `mask`; test, add, and remove vertices with bit operations.
4. Formulate `dp[mask][v]` — the minimum cost starting from 0, visiting the exact set `mask`, and ending at `v`.
5. Understand initialization, transitions, closing the tour, and handling unreachable states.
6. Prove correctness using **Bellman's principle of optimality** and induction on visited-set size.
7. Analyze `O(n²2^n)` time, `O(n2^n)` space, and practical limits.
8. Reconstruct **an actual optimal tour**, not just the cost value.
9. Implement a complete **Java 17+** program; test asymmetric weights, no-tour cases, and 1- or 2-vertex inputs.
10. Distinguish TSP from shortest paths, open Hamiltonian paths, TSP over key waypoints, and constrained variants.

---

## 1. Exact Problem Definition

Given a graph with `n` vertices numbered `0` to `n-1`. Let:

\[
w[u][v]=\text{direct travel cost from vertex }u\text{ to vertex }v.
\]

In the Java example, `w[u][v]` is a **nonnegative integer**; `-1` indicates **no direct edge**. A weight of `0` is still a valid edge.

We seek an ordering of vertices:

\[
(0,v_1,v_2,\ldots,v_{n-1},0)
\]

such that:

- `v_1,\ldots,v_{n-1}` is a permutation of all vertices other than 0.
- Every consecutive pair in the tour has a **valid edge**.
- The tour ends at 0.
- Total cost is minimized:

\[
\operatorname{cost}=
w[0][v_1]+
\sum_{i=1}^{n-2}w[v_i][v_{i+1}]+w[v_{n-1}][0].
\]

A cycle meeting these conditions is a **Hamiltonian tour** (under the TSP cycle convention), and the optimization problem picks a tour of minimum cost.

### 1.1. Why Fix the Starting Vertex at 0?

Any cycle visiting all vertices can be written starting at any vertex by **rotating the starting position**. Therefore, for finding a **closed cycle** with no time-dependent or start-specific constraints, fixing vertex 0 as the start **never excludes an optimal solution**.

This simplifies the DP state: bit 0 is always set. If a problem specifies starting at another vertex `s`, replace 0 with `s` throughout or relabel vertices.

**Caution:** for an **open Hamiltonian path that does not return**, the starting vertex can affect the answer. Never fix 0 arbitrarily if the problem allows choosing start and end freely for a non-closed path.

### 1.2. Directed vs. Undirected

- **Directed graph (asymmetric TSP):** `w[u][v]` may differ from `w[v][u]`. Reversing a tour can cost differently or be invalid.
- **Undirected graph (symmetric TSP):** each edge has identical cost in both directions, typically represented by a symmetric matrix `w[u][v]=w[v][u]`.
- **Incomplete graph:** edges may be missing. A vertex ordering may be **invalid**, and the graph may have no Hamiltonian tour at all.
- **Complete graph:** every pair of distinct vertices has an edge. For `n≥2`, any visit order forms a valid tour.

In a real routing system, cost might represent distance, time, energy, or another metric. The contract must specify **which vertices must be visited, whether intermediate revisits are permitted, and whether edge costs satisfy any assumed properties**.

### 1.3. TSP Differs from Shortest Path

Shortest path from `u` to `v` merely asks to **reach the destination at minimum cost**, without visiting every vertex. On graphs with nonnegative weights, Dijkstra's algorithm is standard for single-source shortest paths.

TSP requires **visiting every vertex once and returning**. Hence a state consisting solely of "currently at vertex `v`" is **insufficient**: two paths ending at `v` that have visited different sets of vertices have different remaining choices.

Solving TSP exactly requires remembering the **visited set**. That is the basis of `dp[mask][v]`.

---

## 2. Visual Four-City Example

Suppose four cities `0,1,2,3` have the symmetric cost matrix:

| From / to | 0 | 1 | 2 | 3 |
| --- | ---: | ---: | ---: | ---: |
| **0** | 0 | 10 | 15 | 20 |
| **1** | 10 | 0 | 35 | 25 |
| **2** | 15 | 35 | 0 | 30 |
| **3** | 20 | 25 | 30 | 0 |

One tour:

```text
0 -> 1 -> 2 -> 3 -> 0
10 + 35 + 30 + 20 = 95
```

A better tour:

```text
0 -> 2 -> 3 -> 1 -> 0
15 + 30 + 25 + 10 = 80
```

Another tour with the same cost:

```text
0 -> 1 -> 3 -> 2 -> 0
10 + 25 + 30 + 15 = 80
```

Optimal cost is **80**. There are **multiple optimal tours**; an algorithm need not pick a specific one unless the spec defines tie-breaking.

### 2.1. Why Does the Search Space Grow So Fast?

With start fixed at 0, there are `(n-1)!` permutations of the remaining `n-1` vertices. On a directed graph, direct brute force essentially examines up to `(n-1)!` orderings.

| n | Visit orders with fixed start, `(n-1)!` |
| ---: | ---: |
| 4 | 6 |
| 8 | 5,040 |
| 10 | 362,880 |
| 12 | 39,916,800 |
| 15 | 87,178,291,200 |
| 20 | 121,645,100,408,832,000 |

On **undirected** graphs with `n≥3`, forward and reverse traversals of the same cycle have equal cost when direction does not matter, halving distinct cycle counts. Even divided by 2, growth remains **factorial**.

Brute force works for tiny `n` and is great for verification. As `n` grows, we must exploit **overlapping subproblems**: many distinct visit orderings reach **the exact same visited set and ending vertex**.

---

## 3. Identifying Overlapping States: Visited Set and Last Vertex

Consider two paths from 0:

```text
0 -> 1 -> 2 -> 3
0 -> 2 -> 1 -> 3
```

Both have:

- Visited the set `{0,1,2,3}`.
- Ended at vertex `3`.
- The exact same unvisited vertices remaining.

Suppose the first path costs more than the second. Once two paths have visited the **exact same set** and both end at `3`, **all valid continuations** from here onward offer identical vertex choices and edge costs. Thus we only need to keep the cheaper prefix.

This is **state dominance** in dynamic programming:

> For the same **(visited set, last vertex)** pair, a higher-cost prefix can never yield a better overall tour via any valid continuation, because future costs depend only on the current state, not on the earlier visit order.

Merging many permutations into one state lets bitmask DP avoid scanning all `(n-1)!` permutations.

### 3.1. Why Isn't Storing Only the Visited Set Enough?

Suppose we have visited `{0,1,2}`. If we are at `1`, the cost to go to `3` is `w[1][3]`; if at `2`, it is `w[2][3]`. Those costs can differ.

Hence the state must remember the **last vertex**. Storing only `dp[mask]` for a set `mask` without recording the endpoint **lacks enough information** for subsequent transitions.

### 3.2. Why Don't We Need to Store the Entire Prefix Order?

To compute future costs, we only need to know:

- Which vertices are **unvisited**, to avoid repeats.
- Which vertex we are **currently at**, to look up the next edge weight.

The best cumulative cost so far is stored directly in the DP entry. The full prefix sequence is only needed if the problem asks to **reconstruct the tour**, in which case we store a parent pointer rather than embedding whole path strings inside each DP state.

---

## 4. Representing Visited Sets with Bitmasks

For `n` vertices, an integer `mask` uses its lowest `n` bits to represent a set:

- Bit `i` equal to `1`: vertex `i` **has been visited**.
- Bit `i` equal to `0`: vertex `i` **has not been visited**.

Example with four vertices:

```text
Bits:        3 2 1 0
mask = 0001  => visited {0}
mask = 0101  => visited {0,2}
mask = 1101  => visited {0,2,3}
mask = 1111  => visited {0,1,2,3}
```

In Java using `int`:

| Operation | Expression | Meaning |
| --- | --- | --- |
| Mask with only vertex 0 | `1 << 0` | `000...001` |
| Check if `i` is visited | `(mask & (1 << i)) != 0` | Bit `i` is set |
| Check if `i` is unvisited | `(mask & (1 << i)) == 0` | Bit `i` is clear |
| Add vertex `i` | `mask \| (1 << i)` | Set bit `i` |
| Remove `i`, when `i` is known visited | `mask ^ (1 << i)` | Flip bit `i` from 1 to 0 |
| Mask with all vertices | `(1 << n) - 1` | Lowest `n` bits set to 1 |

**Note:** using XOR (`^`) to **remove** a vertex works only when that bit is **currently 1**; if the bit is 0, XOR **adds** the vertex instead. When prior state is uncertain, `mask & ~(1 << i)` clears the bit safely.

If `mask` is `0101` and we add vertex 3:

```text
0101 | 1000 = 1101
```

### 4.1. Number of Subsets

Each vertex is visited or unvisited, giving `2^n` masks. Since we start at 0 and do not return early, every valid state along a tour from 0 has **bit 0 set**. There are `2^{n-1}` masks containing 0.

For each mask, there are up to `n` choices of last vertex, bounding states at `O(n2^n)`. Not all states are reachable or meaningful, yet allocating a 2D array `dp[1<<n][n]` is typically straightforward for small `n`.

### 4.2. Limits of `1 << n` in Java

`int` has 32 bits, and Java shift expressions on `int` use only the lowest 5 bits of the shift count. Thus `1 << 32` **does not** produce `2^{32}`; it behaves like shifting by 0 bits. At `n=31`, `1 << n` turns negative.

Therefore:

- Never compute `1 << n` carelessly for large `n`.
- Even if representing masks for over 30 vertices with `long`, you still face `long` shift limits and **especially** `2^n` DP memory, which becomes infeasible much earlier.
- The Java demo caps `1≤n≤16` as a safe demonstration bound on typical hardware. That is a **sample implementation guard**, not a fixed mathematical boundary of the algorithm.

Never think "n is only 40, so using `long` solves it": `2^{40}` subsets are far beyond full-table DP in practice.

---

## 5. Held–Karp State and Dynamic Programming Recurrence

Definition:

\[
dp[mask][v]
=\text{minimum cost of a path starting at 0,}
\]

\[
\text{visiting the exact vertices in }mask\text{, ending at }v.
\]

Under this definition:

- Bit 0 must be set in `mask`.
- Bit `v` must be set in `mask`.
- Each vertex in `mask` is visited **exactly once**.
- The path **has not yet closed the cycle back to 0**, except in the trivial initial state.
- If no valid path exists, the value is `INF`.

### 5.1. Initialization

We start at vertex 0 with zero edges traversed:

\[
\boxed{dp[1<<0][0]=0}.
\]

All other states start at `INF`.

Example `n=4`:

```text
dp[0001][0] = 0
dp[0011][1] = INF initially
dp[0101][2] = INF initially
...
```

We never extend a tour that has already returned to 0 mid-DP. Vertex 0 appears as the **ending vertex only in the initial state**, and subsequent transitions add only nonzero vertices. Returning to 0 is handled **exclusively at the closing step**.

### 5.2. Pull Recurrence (By Predecessor Vertex)

For `v≠0` and `v∈mask`:

\[
\boxed{
dp[mask][v]
=
\min_{\substack{u\in mask\setminus\{v\}\\
(u,v)\text{ edge exists}}}
\left(
dp[mask\setminus\{v\}][u]+w[u][v]
\right).
}
\]

Interpretation:

1. Pick vertex `u` immediately before the ending vertex `v`.
2. The prefix before edge `u→v` visited `mask\setminus\{v\}` and ended at `u`.
3. If that prefix has optimal cost `dp[mask\setminus\{v\}][u]`, appending edge `u→v` yields a candidate for `dp[mask][v]`.
4. Take the minimum over all valid `u`.

If all candidates are `INF` or no valid edge exists, the target state is unreachable.

### 5.3. Push Transitions in Implementation

In code, we commonly iterate `mask` upward and **extend forward**:

\[
\boxed{
dp[mask\cup\{v\}][v]
=
\min\left(
dp[mask\cup\{v\}][v],
dp[mask][u]+w[u][v]
\right)
}
\]

subject to:

- `dp[mask][u]` is finite.
- `u∈mask`.
- `v∉mask`.
- `v≠0`.
- Edge `u→v` exists.

This is equivalent to the predecessor recurrence, simply evaluating transitions in **source-state → target-state** order.

When adding an unvisited vertex `v`, turning a 0-bit into a 1-bit strictly increases the integer mask value. Thus iterating `mask` upward processes every source state before its targets; alternatively, iterating by **popcount** makes the subset layering explicit.

### 5.4. Closing Step: Completing the Cycle

Let:

\[
FULL=(1<<n)-1.
\]

After visiting all vertices, the path ends at some vertex `v≠0`. We must **add the cost of the return edge to 0**:

\[
\boxed{
OPT=\min_{\substack{1\le v<n\\
dp[FULL][v]<INF\\
(v,0)\text{ edge exists}}}
\left(dp[FULL][v]+w[v][0]\right).
}
\]

If no `v` qualifies, there is no Hamiltonian tour using valid edges.

**Very common mistake:** returning `min_v dp[FULL][v]` directly while **forgetting the return edge to 0**. That solves the **Hamiltonian path** problem from 0, not the TSP cycle problem.

For `n=1`, the demo adopts the convention that the trivial tour `[0,0]` costs **0**, requiring no self-loop `0→0`. For `n≥2`, the closing step above is mandatory.

---

## 6. Tracing States on the Four-Vertex Matrix

Reusing the matrix:

```text
        0   1   2   3
0:      0  10  15  20
1:     10   0  35  25
2:     15  35   0  30
3:     20  25  30   0
```

Initialization:

```text
dp[0001][0] = 0
```

From vertex 0, move to each other vertex:

```text
dp[0011][1] = 10     Partial path: 0 -> 1
dp[0101][2] = 15     Partial path: 0 -> 2
dp[1001][3] = 20     Partial path: 0 -> 3
```

From `dp[0101][2]=15` (visited 0, 2; at 2), add 3:

```text
newMask = 0101 | 1000 = 1101
candidate = dp[0101][2] + w[2][3]
          = 15 + 30
          = 45

dp[1101][3] = 45   // 0 -> 2 -> 3
```

Then add vertex 1:

```text
newMask = 1101 | 0010 = 1111
candidate = dp[1101][3] + w[3][1]
          = 45 + 25
          = 70

dp[1111][1] = 70   // 0 -> 2 -> 3 -> 1
```

Closing the tour:

```text
dp[1111][1] + w[1][0] = 70 + 10 = 80
```

All ending vertices:

| Last vertex `v` | `dp[1111][v]` | Cost `w[v][0]` | Tour total |
| ---: | ---: | ---: | ---: |
| 1 | 70 | 10 | **80** |
| 2 | 65 | 15 | **80** |
| 3 | 75 | 20 | 95 |

Hence `OPT=80`. Scanning ending vertices in ascending order and updating only on **strictly smaller** cost selects `v=1`, yielding tour:

```text
0 -> 2 -> 3 -> 1 -> 0
Total cost = 15 + 30 + 25 + 10 = 80
```

Observation: many paths reach the same `dp[mask][v]`, yet keeping only the **best cost** suffices for minimization; costlier prefixes gain no advantage later because they share the same endpoint and remaining vertices.

---

## 7. Held–Karp Pseudocode

```text
TSP_HELD_KARP(w, n):
    require: 1 <= n; w is an n x n matrix
    if n == 1:
        return (cost=0, tour=[0,0])

    FULL = (1 << n) - 1

    create dp[0..FULL][0..n-1], fill with INF
    dp[1][0] = 0

    for mask from 1 to FULL:
        if bit 0 of mask is not set:
            continue

        for u from 0 to n-1:
            if u not in mask or dp[mask][u] == INF:
                continue

            for v from 1 to n-1:
                if v in mask:
                    continue
                if edge (u,v) does not exist:
                    continue

                next = mask | (1 << v)
                dp[next][v] = min(
                    dp[next][v],
                    dp[mask][u] + w[u][v]
                )

    answer = INF
    for v from 1 to n-1:
        if dp[FULL][v] is finite and edge (v,0) exists:
            answer = min(answer, dp[FULL][v] + w[v][0])

    if answer == INF: return no tour exists
    return answer
```

This version computes only the cost. To **reconstruct the tour**, store `parent[next][v]=u` whenever a candidate **strictly improves** `dp[next][v]`. On ties, keeping the older parent yields deterministic results given the traversal order.

### 7.1. Invariant During State Extension

Every finite state `dp[mask][u]` must represent a valid path:

- Starts at 0.
- Visits **exactly** the vertices whose bits are set.
- Never repeats a vertex.
- Ends at `u`.
- Has total cost equal to the stored value.

Picking `v∉mask` with edge `u→v` extends this into a valid path for `nextMask`. Because prior states are valid, transitions can never introduce repeated vertices or missing edges.

However, **validity** alone does not imply **optimality**; that requires the induction proof over all predecessor choices in Section 9.

### 7.2. Checks Required Before Addition

Never compute:

```text
candidate = INF + w[u][v]
```

hoping the result remains infinity. With fixed-width integers, addition can **overflow** into a small negative number, causing DP to accept a bogus solution.

Always verify:

1. Is the source state finite?
2. Does edge `u→v` exist?
3. Does the summed weight stay within numeric type bounds?

The Java program picks a large sentinel `INF` and **bounds valid edge weights** so every candidate tour cost stays strictly below `INF`. That keeps `long` additions overflow-free and distinguishable from unreachable states.

---

## 8. Reconstructing an Optimal Tour via `parent`

If only the **cost** is needed, `dp` suffices. Yet many problems require printing the route—a valid vertex permutation returning to 0.

Add array:

\[
parent[mask][v]=u
\]

meaning: in the optimal path currently recorded for `dp[mask][v]`, the vertex immediately preceding `v` is `u`.

On every strict improvement:

```text
if candidate < dp[nextMask][v]:
    dp[nextMask][v] = candidate
    parent[nextMask][v] = u
```

Once the optimal closing vertex `last` is chosen, start from:

```text
mask = FULL
current = last
```

Trace backward:

1. Place `current` at the end of the remaining unbuilt route.
2. Read `previous=parent[mask][current]`.
3. Clear `current` from `mask`: `mask ^= (1<<current)`.
4. Set `current=previous`.
5. Repeat until backtracking reaches vertex 0.

Finally, place 0 at **both ends** of the cycle representation.

### 8.1. Reconstruction Example

On the four-city matrix, suppose the chosen solution ends at `last=1`:

```text
mask 1111, current 1
parent[1111][1] = 3
=> clear bit 1, mask becomes 1101

mask 1101, current 3
parent[1101][3] = 2
=> clear bit 3, mask becomes 0101

mask 0101, current 2
parent[0101][2] = 0
=> clear bit 2, mask becomes 0001

current = 0; stop
```

Vertices traced backward are `1,3,2`; reversing and attaching start/end 0 yields:

```text
[0, 2, 3, 1, 0]
```

### 8.2. Why Can't We Remember Only the Final Vertex?

Storing only `last` without `parent` tells us where the tour ends before returning to 0, but **not the preceding vertex order** that achieved that cost. You could recompute states backward from `dp`, yet direct reconstruction requires storing `parent` (or equivalent metadata).

The `parent` array adds `O(n2^n)` memory in the full-table implementation. Near the memory ceiling, storing both `dp` and `parent` can push RAM past limits; in that case, consider returning cost only, compressing memory, or recomputing path steps backward from `dp`.

---

## 9. Proof of Held–Karp Optimality

We prove correctness by **induction on the number of visited vertices**.

### 9.1. Claim

For every valid state containing vertex 0 and ending vertex `v`, `dp[mask][v]` equals the minimum cost of any path:

- Starting at 0.
- Visiting **each vertex in `mask` exactly once**.
- Visiting no vertices outside `mask`.
- Ending at `v`.

If no valid path exists, the state holds `INF`.

### 9.2. Base Case

When `mask={0}` and `v=0`, the path consists solely of vertex 0 using zero edges, costing 0. Hence:

\[
dp[\{0\}][0]=0
\]

is exact. Any other state for set `{0}` with endpoint `v≠0` is invalid and stays `INF`.

### 9.3. Inductive Step

Assume the claim holds for all visited sets of size strictly less than `k`. Consider `dp[S][v]` with `|S|=k` and `v≠0`.

Any valid path for this state has a **penultimate vertex `u`** in `S\setminus\{v\}` and a final edge `u→v`. The prefix before that final edge:

- Starts at 0.
- Visits exactly `S\setminus\{v\}`.
- Ends at `u`.

By the inductive hypothesis, that prefix cannot cost less than `dp[S\setminus\{v\}][u]`.

Hence every path to `(S,v)` is lower-bounded by some candidate:

\[
dp[S\setminus\{v\}][u]+w[u][v].
\]

Conversely, whenever the predecessor state is finite and edge `u→v` exists, appending `v` to an optimal path for the predecessor state forms a **valid** path costing **exactly that candidate**.

Thus taking the minimum over **all** valid `u` yields the exact optimal cost of `dp[S][v]`, proving the claim for sets of size `k`.

### 9.4. Closing the Cycle

Any Hamiltonian tour for `n≥2` has some vertex `v≠0` right before returning to 0.

- Removing the **final edge `v→0`** leaves a path visiting all vertices and ending at `v`.
- That path cannot cost less than `dp[FULL][v]`.
- Conversely, any optimal path for `dp[FULL][v]` with a valid return edge `v→0` forms a tour.

Taking the minimum of `dp[FULL][v]+w[v][0]` over all `v` with a return edge to 0 yields the **exact optimal TSP cost**. If no finite candidate exists, no tour exists.

### 9.5. Termination

There are finitely many `2^n` masks, each considering at most `n` endpoints and `n` next vertices. Every transition **sets one additional bit**, preventing cycles in state dependencies. The DP loop terminates.

Parent backtracking takes at most `n-1` steps; each step clears the current vertex bit and moves to a predecessor index within the smaller mask, so it terminates as well.

---

## 10. Complexity Analysis

### 10.1. Comparison with Brute Force

Brute-forcing visit orders:

\[
\text{Number of permutations}=(n-1)!.
\]

Summing tour cost from scratch per permutation adds a factor of `n`; updating running cost during backtracking still exhibits **factorial** growth in `n`.

Bitmask DP uses at most `n2^n` states. For each `(mask,u)`, it tries up to `n` unvisited vertices `v`:

\[
\boxed{\text{Time }O(n^2 2^n)}.
\]

Storing `dp[mask][v]` per state:

\[
\boxed{\text{Space }O(n2^n)}.
\]

Storing `parent[mask][v]` alongside `dp` keeps asymptotic space `O(n2^n)` while **increasing the constant factor noticeably**.

### 10.2. Why Is This Called Subset Dynamic Programming?

The `mask` index ranges over **subsets** of vertices. Each state pairs a subset with an ending vertex, transitioning to subsets one element larger. This is dynamic programming over combinatorial structure rather than a linear index or monetary amount.

`dp[S][v]` merges all paths visiting **the exact set `S`** into a single best value. Exploiting these overlapping subproblems cuts subproblem counts from `(n-1)!` **permutations** down to **(subset, endpoint)** pairs.

### 10.3. Memory Estimate Table

Allocating one `long` and one `int` per `(mask,v)` cell, counting raw element payload only (excluding Java array object overhead):

| n | Masks `2^n` | Cells `n2^n` | `dp` `long[]` (8 bytes/cell) | `parent` `int[]` (4 bytes/cell) |
| ---: | ---: | ---: | ---: | ---: |
| 10 | 1,024 | 10,240 | ~80 KiB | ~40 KiB |
| 15 | 32,768 | 491,520 | ~3.75 MiB | ~1.88 MiB |
| 16 | 65,536 | 1,048,576 | ~8 MiB | ~4 MiB |
| 20 | 1,048,576 | 20,971,520 | ~160 MiB | ~80 MiB |

**In real Java execution**, 2D arrays are arrays of references to row arrays; object headers, alignment, pointers, GC, and other data push actual RAM usage higher than raw payload estimates. Runtime also climbs sharply as `n` rises.

This explains why the algorithm fits **small vertex sets**, typically around **15–20** depending on hardware and constraints, rather than serving as a default solver for hundreds of cities.

### 10.4. Memory and Implementation Optimizations

- **Cost only:** omit `parent`.
- **Layer by set-bit count:** keeping only two consecutive popcount layers can shrink `dp` memory in some layouts, though reconstruction becomes harder and middle layers still have many subsets.
- **Map for sparse reachable states:** on sparse graphs, tracking only reachable states can save memory; hash-map overhead and actual lookup costs must be weighed.
- **Skip missing edges and `INF` states:** preserves correctness and reduces inner-loop work.
- **Relabel to fix the start vertex:** keeps asymptotic order unchanged while halving masks by ignoring those without the start bit.
- **Return to start only once:** never allow states revisiting vertex 0 before all vertices are visited.

No simple trick turns `O(n^2 2^n)` into a polynomial-time algorithm for general TSP. For large `n`, consider other approaches: branch-and-bound with lower bounds, heuristics, local search, approximation algorithms under metric assumptions, or dedicated optimization solvers.

---

## 11. Java 17+: Held–Karp with Tour Reconstruction

The program below uses:

- Start vertex **0**.
- A `long[][]` matrix with **nonnegative** integer costs.
- Value `-1` for **missing edges**.
- **No self-loops** `w[i][i]` in state transitions.
- **Directed graph support**: symmetry is not assumed.
- Vertex count bounded to **1..16** to prevent excessive demo allocations.
- Sentinel `INF = Long.MAX_VALUE / 4`; inputs are validated so any sum of up to `n` edges stays **strictly below `INF`**, keeping valid costs separate from unreachable states.
- A `parent` table to return an optimal tour `[0,...,0]`.

The complete file is **`TspBitmaskDemo.java`**.

```java
import java.util.Arrays;
import java.util.Objects;

public class TspBitmaskDemo {

    private static final long INF = Long.MAX_VALUE / 4;
    private static final int MAX_N = 16;

    public record TourResult(
            boolean possible,
            long cost,
            int[] route) {
    }

    private static void validate(long[][] w) {
        Objects.requireNonNull(w, "weight matrix");

        int n = w.length;
        if (n < 1 || n > MAX_N) {
            throw new IllegalArgumentException(
                    "n must be between 1 and " + MAX_N);
        }

        // A tour uses at most n edges. This strict bound
        // ensures valid total costs stay below INF.
        long maxSingleEdgeExclusive = INF / n;

        for (int u = 0; u < n; u++) {
            if (w[u] == null || w[u].length != n) {
                throw new IllegalArgumentException(
                        "matrix must be square");
            }

            for (int v = 0; v < n; v++) {
                long c = w[u][v];

                if (c < -1 || c >= maxSingleEdgeExclusive) {
                    throw new IllegalArgumentException(
                            "edge cost out of supported range");
                }
            }
        }
    }

    public static TourResult solve(long[][] w) {
        validate(w);
        int n = w.length;

        // Convention: the single-city tour costs zero.
        if (n == 1) {
            return new TourResult(
                    true, 0L, new int[]{0, 0});
        }

        int states = 1 << n;
        int full = states - 1;

        long[][] dp = new long[states][n];
        int[][] parent = new int[states][n];

        for (int mask = 0; mask < states; mask++) {
            Arrays.fill(dp[mask], INF);
            Arrays.fill(parent[mask], -1);
        }

        // Only the start city has been visited.
        dp[1][0] = 0;

        // Enumerate only masks whose bit 0 is set.
        for (int mask = 1; mask < states; mask += 2) {
            for (int last = 0; last < n; last++) {
                if ((mask & (1 << last)) == 0
                        || dp[mask][last] == INF) {
                    continue;
                }

                for (int next = 1; next < n; next++) {
                    if ((mask & (1 << next)) != 0) {
                        continue; // Already visited.
                    }

                    long edge = w[last][next];
                    if (edge == -1) {
                        continue; // No direct edge.
                    }

                    int nextMask = mask | (1 << next);
                    long candidate = dp[mask][last] + edge;

                    if (candidate < dp[nextMask][next]) {
                        dp[nextMask][next] = candidate;
                        parent[nextMask][next] = last;
                    }
                }
            }
        }

        // Complete the tour by returning to city 0.
        long best = INF;
        int finalCity = -1;

        for (int last = 1; last < n; last++) {
            if (dp[full][last] == INF || w[last][0] == -1) {
                continue;
            }

            long total = dp[full][last] + w[last][0];
            if (total < best) {
                best = total;
                finalCity = last;
            }
        }

        if (finalCity == -1) {
            return new TourResult(
                    false, -1L, new int[0]);
        }

        // Backtrack the optimal path in reverse order.
        int[] route = new int[n + 1];
        route[0] = 0;
        route[n] = 0;

        int mask = full;
        int current = finalCity;

        for (int pos = n - 1; pos >= 1; pos--) {
            route[pos] = current;

            int previous = parent[mask][current];
            mask ^= (1 << current);

            current = previous;
        }

        if (current != 0 || mask != 1) {
            throw new AssertionError("broken parent chain");
        }

        return new TourResult(true, best, route);
    }

    public static void main(String[] args) {
        long[][] symmetric = {
                {0, 10, 15, 20},
                {10, 0, 35, 25},
                {15, 35, 0, 30},
                {20, 25, 30, 0}
        };

        TourResult first = solve(symmetric);
        System.out.println(
                "Symmetric optimal cost: " + first.cost());
        System.out.println(
                "Symmetric tour: "
                        + Arrays.toString(first.route()));

        long[][] directed = {
                {0, 3, 8, 5},
                {5, 0, 2, 7},
                {1, 4, 0, 2},
                {6, 5, 3, 0}
        };

        TourResult second = solve(directed);
        System.out.println(
                "Directed optimal cost: " + second.cost());
        System.out.println(
                "Directed tour: "
                        + Arrays.toString(second.route()));

        long[][] impossible = {
                {0, 2, -1},
                {-1, 0, 3},
                {-1, -1, 0}
        };

        TourResult third = solve(impossible);
        System.out.println(
                "No cycle possible: " + third.possible());
        System.out.println(
                "No cycle route: "
                        + Arrays.toString(third.route()));

        long[][] twoCities = {
                {0, 7},
                {5, 0}
        };

        TourResult fourth = solve(twoCities);
        System.out.println(
                "Two cities cost: " + fourth.cost());
        System.out.println(
                "Two cities tour: "
                        + Arrays.toString(fourth.route()));

        TourResult single = solve(new long[][]{{0}});
        System.out.println(
                "One city cost: " + single.cost());
        System.out.println(
                "One city tour: "
                        + Arrays.toString(single.route()));
    }
}
```

Compile and run on **JDK 17+**:

```bash
javac TspBitmaskDemo.java
java TspBitmaskDemo
```

**Exact stdout:**

```text
Symmetric optimal cost: 80
Symmetric tour: [0, 2, 3, 1, 0]
Directed optimal cost: 13
Directed tour: [0, 3, 1, 2, 0]
No cycle possible: false
No cycle route: []
Two cities cost: 12
Two cities tour: [0, 1, 0]
One city cost: 0
One city tour: [0, 0]
```

### 11.1. Explaining the Results

**Symmetric example:** `[0,2,3,1,0]` has cost:

\[
15+30+25+10=80.
\]

The reversed cycle `[0,1,3,2,0]` also costs 80. Because the closing loop scans ending cities in ascending order and updates only when a candidate is **strictly smaller**, the program returns `[0,2,3,1,0]` as one optimal tour.

**Directed example:** `[0,3,1,2,0]` has cost:

\[
5+5+2+1=13.
\]

Returning via `2→0` costs only 1, while other directions cost more; never replace `w[u][v]` with `w[v][u]` on asymmetric matrices.

**No tour:** the only directed path over valid edges is `0→1→2`, with no `2→0` edge. Because returning to 0 is mandatory, the instance has **no solution**, so `possible=false` and `route` is empty. Never return the cost 5 of path `0→1→2` as a valid tour.

**Two cities:** tour `0→1→0` costs `7+5=12`. On directed graphs, the two directions can differ. On a two-vertex undirected graph with one edge, the closed "TSP tour" convention traverses that edge both ways; if a problem defines a **simple cycle in the undirected graph sense**, `n=2` may follow a different convention.

**One city:** the trivial tour `[0,0]` represents staying in place with cost 0. This is a common convention avoiding the need for a self-loop edge.

### 11.2. Why Is Output Deterministic?

In the program:

- Masks are scanned in ascending order, restricted to masks containing vertex 0.
- `last` and `next` vertices are scanned in ascending index order.
- A state updates `parent` only if `candidate < oldValue`, **never overwriting on ties**.
- The closing vertex also updates only on **strict inequality**.

Hence on identical inputs and loop order, the solver picks the same optimal tour deterministically. Note that **this does not guarantee the chosen tour is lexicographically smallest** among all optimal tours. A more specific tie-breaking rule requires separate logic and proof.

### 11.3. Numeric Types, Sentinels, and Practical Bounds

`w[u][v]=-1` means **no edge**. Cost `0` is a valid zero-cost edge. Other negative weights are rejected.

With `INF=Long.MAX_VALUE/4` and constraint:

\[
0\le w[u][v]<\frac{INF}{n}
\]

for existing edges, any valid tour of at most `n` edges stays strictly below `INF`. Thus `long` additions inside DP never overflow within the accepted input range.

This is an **arithmetic bound of the demo program**, not a constraint of integer TSP in general. If huge weights are required, combine `Math.addExact` with separate reachability tracking or `BigInteger`, avoiding any valid cost as a sentinel.

The maximum of 16 vertices is a demo cap keeping memory reasonable. Never remove this cap without recalculating `n2^n`, as adding just a few vertices multiplies memory many times over.

---

## 12. Comprehensive Test Design

A TSP implementation should be tested for **cost accuracy**, **tour validity**, and **infeasible instances**.

### 12.1. Boundary Tests

| Input | Expected result | Notes |
| --- | --- | --- |
| Single city `[[0]]` | Cost 0, tour `[0,0]` | Special case by convention |
| Two cities `[[0,7],[5,0]]` | Cost 12, `[0,1,0]` | Needs both directions |
| 4 symmetric cities from Section 2 | Cost **80** | Multiple optimal tours |
| 4 directed cities from Section 11 | Cost **13** | Do not assume symmetry |
| 3 cities with only `0→1→2` | No tour | Missing return edge to 0 |
| Some edges with weight 0 | Still valid | 0 is not a sentinel |
| Graph with no edges between distinct vertices | No tour if `n≥2` | Must not return cost 0 |
| Non-square matrix | Input error | `w[u][v]` not fully defined |
| Weight `-2` | Input error | Only `-1` denotes missing edge |
| `n=0` in sample program | Input error | Never index `dp[1][0]` blindly |
| `n>16` in sample program | Input error | Prevents demo memory exhaustion |

### 12.2. Properties of a Valid Tour

For `n≥2` and `result.possible()==true`:

1. `result.route().length==n+1`.
2. `route[0]==0` and `route[n]==0`.
3. Every vertex in `0..n-1` appears **exactly once** in `route[0..n)`.
4. Every edge `route[i]→route[i+1]` exists in the **forward direction**.
5. Summing edge weights along `route` equals `result.cost()`.
6. That cost is no larger than any other valid tour (optimality, checked via brute-force oracle for small `n` or algorithmic proof).

When `possible=false`, `route` must be empty under the demo contract; never print an incomplete path as a tour.

### 12.3. Brute-Force Oracle for Small `n`

An independent oracle for `n≤8`:

1. Fix start vertex 0.
2. Enumerate all permutations of `1..n-1`.
3. Discard permutations using any missing edge.
4. Sum path edge weights plus the **return edge to 0**.
5. Take the minimum; if no valid tour exists, report infeasible.
6. Compare against Held–Karp and validate the reconstructed cycle.

Brute force has factorial runtime, so use it strictly as a **testing oracle** for small `n`, never as a substitute for Held–Karp at larger sizes.

### 12.4. Random Graph Tests

For graphs of 4–8 vertices, generate matrices that are:

- Directed with independent asymmetric weights.
- Undirected with symmetric matrices.
- Complete.
- Sparse with randomly omitted edges.
- Heavy on equal weights (to exercise tie-breaking).
- Containing zero-cost edges.
- Containing an unreachable vertex or one with no return path.

For each matrix, run both **brute force** and **Held–Karp**, comparing optimal cost/infeasibility and validating the returned tour. One passing textbook example cannot replace diverse structural testing.

---

## 13. Common Mistakes in Bitmask DP for TSP

1. **Omitting the start vertex from the mask:** initializing `dp[0][0]=0` when the state definition requires 0 to be visited corrupts vertex counts and backtracking.
2. **Allowing transitions back to 0 inside the loop:** returns early, revisiting the start and forming non-Hamiltonian walks.
3. **Not checking if `next` is already visited:** creates repeated vertices, violating "visit once".
4. **Storing only `dp[mask]` without the ending vertex:** loses which edge weights apply next.
5. **Returning `min_v dp[FULL][v]` without edge `v→0`:** solves open Hamiltonian path instead of TSP cycle.
6. **Ignoring missing edges:** adding `-1` directly as a negative cost makes nonexistent edges artificially cheap.
7. **Using 0 as the missing-edge sentinel:** drops real zero-cost edges.
8. **Adding weights to `INF`:** causes overflow or accepts bogus solutions.
9. **Assuming a symmetric matrix:** fails on directed graphs or one-way roads.
10. **Off-by-one bit positions:** bit `i` must match 0-based vertex `i`, not 1-based problem numbering.
11. **Using `1 << n` without validating `n`:** causes shift wrap-around or invalid memory allocations.
12. **Wrong mask loop order:** with forward updates, sources must precede targets; ascending mask order or popcount order satisfies this.
13. **Updating `parent` on non-improving costs without a consistent rule:** breaks reproducibility or corrupts backtracking.
14. **Backtracking without clearing the current vertex bit:** reads `parent` from the wrong mask and can loop infinitely.
15. **Forgetting to reverse the backtracked path:** outputs the route backward.
16. **Mishandling `n=1`:** an empty loop over `1..n-1` reports no tour instead of the zero-cost trivial tour `[0,0]`.
17. **Confusing TSP with shortest paths:** running Dijkstra from 0 back to 0 returns 0 without visiting the other cities.
18. **Confusing TSP cycle with Hamiltonian path:** dropping the return edge or allowing arbitrary endpoints changes the problem.
19. **Assuming `n≈30` is small enough:** `2^{30}` masks exceed standard RAM for full-table DP.
20. **Failing to test tied optima:** asserting one hardcoded route array instead of checking tour validity and optimal cost.

---

## 14. Variant: No Need to Return to the Start Vertex

Sometimes a problem asks:

> Start at 0, visit every vertex once, **with no requirement to return to 0**.

This is the **minimum-cost Hamiltonian path** problem with a fixed start, not a TSP cycle.

Keep the same state:

\[
dp[mask][v]=\text{cost of path starting at 0, visiting }mask,\text{ ending at }v.
\]

Change the **final answer** to:

\[
\boxed{OPT_{path}=\min_{0\le v<n}dp[FULL][v]}.
\]

Do not add `w[v][0]`.

For a graph with `0→1→2` and no `2→0`:

- Hamiltonian path from 0 **has a solution**.
- TSP cycle **has no solution**.

If both **start and end vertices are free**, initialize `dp[1<<s][s]=0` for every `s`, or introduce a clean virtual source, and take the minimum over full masks. Never blindly reuse the fixed-start-0 formula for a free-start problem without proving validity.

---

## 15. Variant: Small Set of Required Waypoints in a Large Graph

Many practical problems say "visit `k` mandatory waypoints" on a road network with thousands or millions of intersections. The number of **key waypoints** `k` may be small even when the network has huge vertex count `V`.

A conditional reduction:

1. Identify the `k` mandatory waypoints, including the start.
2. Compute **all-pairs shortest paths between the key waypoints**:
   - Dijkstra from each waypoint if edge weights are nonnegative, or
   - Another shortest-path algorithm appropriate to graph type and weights.
3. Build the reduced `k × k` distance matrix `dist[i][j]` between waypoints.
4. Run Held–Karp on the **`k` waypoints** instead of all `V` vertices.
5. Reconstruct the waypoint order, expanding each `i→j` hop into the underlying shortest path saved in step 2.

### 15.1. Why Semantics Must Be Checked

A shortest path between two waypoints **may pass through a third waypoint** or revisit intersections. Thus this reduction solves a **mandatory-waypoint tour**, which may **not be equivalent** to "visit every vertex of the original graph exactly once".

If the problem requires a **simple Hamiltonian cycle on the whole original network** or forbids passing through waypoints out of sequence, substituting shortest-path distances changes the feasible solution space.

**Conclusion:** running TSP on a waypoint distance matrix is valid when hops may traverse intermediate vertices, unrestricted vertices may be revisited, and visiting semantics allow it. Verify those conditions before applying the reduction.

### 15.2. Cost of the Reduction

Running Dijkstra `k` times on a sparse nonnegative graph costs `O(k(E+V)\log V)` with a standard binary heap. Held–Karp then takes `O(k²2^k)`.

The speedup comes from **`k` being small**, not from the original graph being small. If `k` itself is large, the TSP step remains exponential in `k`.

---

## 16. Constrained TSP: When `(mask,v)` Is Insufficient

The basic problem satisfies the **Markov property**: the future depends only on the **visited set** and **current vertex**. Adding extra constraints can require expanding the state.

### 16.1. Opening Hours / Time Windows

If each city may only be visited during a time window, two paths reaching `(mask,v)` at **different arrival times** can face different valid continuations.

A single "minimum cost" per `(mask,v)` is no longer enough. You may need to track arrival time, maintain non-dominated `(cost, time)` pairs, or design a resource-indexed DP.

### 16.2. Capacity and Pickups/Deliveries

If the traveler carries cargo whose weight changes across stops, the state may need current load, refill counts, or related resource dimensions. Never reuse the unaugmented recurrence when edge feasibility depends on information discarded from `(mask,v)`.

### 16.3. Precedence Constraints

Suppose vertex `a` must be visited **before** `b`. When transitioning to `b`, check whether bit `a` is already set. When the constraint is purely a **visited-precedence requirement** adding no extra numeric resource, `dp[mask][v]` can stay 2D by **filtering out invalid transitions**.

### 16.4. Visiting an Optional Subset

If some vertices are optional with rewards/penalties, or if exactly `r` out of `n` vertices must be chosen, both objective and termination change. Bitmask DP may still apply, but states, initialization, and termination must be reformulated; never assume `FULL` is always the stopping condition.

### 16.5. `k` Mandatory Vertices, Others Optional

This often fits the shortest-path reduction of Section 15, provided you carefully distinguish **passing through** from **scheduled visiting**. An optimal tour on the compressed graph does not automatically satisfy arbitrary path constraints on the original graph.

---

## 17. When `n` Is Large: Alternatives to Held–Karp

General TSP is **NP-hard**. No polynomial-time algorithm in `n` is known for arbitrary instances, so Held–Karp is exponential and viable only for small `n`.

Alternatives and complements:

### 17.1. Brute Force and Branch-and-Bound

For tiny `n`, brute-forcing `(n-1)!` tours makes an ideal testing oracle. For slightly larger `n`, **branch-and-bound** prunes partial tours whose lower bound already cannot beat the best tour found so far.

Pruning effectiveness depends heavily on the data and lower bound; worst-case runtime can still grow exponentially or factorially.

### 17.2. Heuristics and Local Search

**Nearest neighbor**, **2-opt**, **3-opt**, and other heuristics quickly produce good tours on many inputs. They **carry no global optimality guarantee** for general TSP.

If the problem requires the **exact minimum cost**, never substitute nearest neighbor without explicitly stating the result is heuristic.

### 17.3. Approximation for Metric TSP

In **metric TSP**, costs are nonnegative, symmetric, and satisfy the **triangle inequality**:

\[
w[u][v]\le w[u][x]+w[x][v].
\]

Guaranteed approximation algorithms exist, such as MST-based or Christofides-style strategies under appropriate assumptions.

However, for **asymmetric directed TSP**, **missing edges**, or costs violating the triangle inequality, never blindly apply metric TSP approximation guarantees.

### 17.4. Choosing an Algorithm by Requirement

| Requirement | Approach to consider |
| --- | --- |
| Tiny `n`, verification needed | Brute force / backtracking |
| Small `n`, **exact optimum** needed | Held–Karp bitmask DP |
| Small set of `k` waypoints in a large network | Shortest-path preprocessing + Held–Karp, if semantics permit |
| Large `n`, decent tour suffices | Heuristics / local search |
| Large `n`, exact optimum needed with solver budget | Specialized exact solver, branch-and-bound, tight modeling |
| Time windows / capacity / special ordering | Augmented DP or constraint-specific optimization |

Evaluate difficulty by the **number of vertices entering the subset state**, alongside constraints and cost-matrix properties.

---

## 18. Checklist for Solving a TSP Problem with Bitmask DP

When encountering a "traveling salesperson" or "visit all vertices" problem:

1. **Must the route return to the start?** If yes, tour; if no, path variant.
2. **Must every vertex be visited once, or only mandatory stops?** Allowing intermediate revisits changes the problem.
3. **Directed or undirected?** Never assume `w[u][v]=w[v][u]` unless stated.
4. **Can edges be missing?** Reserve a sentinel or structure for nonexistent edges.
5. **How large is `n`?** Estimate `n2^n` table cells **before allocating**.
6. **Choose start vertex:** fix 0 for cyclic tours if rotation-invariant, or use the specified start.
7. **Define state:** `dp[mask][last]` and mask semantics.
8. **Initialize:** `dp[1][0]=0`; all others `INF`.
9. **Transition:** move only to **unvisited** vertices, never back to 0 early; check edge existence and cost bounds.
10. **Finish:** take minimum over ending vertices plus **return edge to 0**.
11. **If route is needed:** store `parent` on strict improvement and backtrack from `(FULL,last)`.
12. **Test:** small symmetric, asymmetric, missing edges, 0-weight edges, `n=1/n=2`, tied optima.
13. **Cross-check:** on tiny `n`, compare with brute force and verify all Hamiltonian tour conditions.
14. **Respect limits:** never allocate `2^n` states beyond RAM capacity.

---

## 19. Self-Check Exercises

### Exercise 1 — Problem Classification

A problem gives `n` cities, requires starting at 0, visiting all cities, and ending at any city. Is this a TSP cycle? How does DP termination differ?

### Exercise 2 — Bitmask Encoding

For `n=5`, what binary and decimal value represent `{0,2,4}`? After adding vertex 3, what is the new mask? What expression checks if vertex 1 is unvisited?

### Exercise 3 — Transitions

State the meaning of `dp[mask][v]` and the transition when adding an unvisited vertex `next`. Why cannot vertex 0 be added again before all vertices are visited?

### Exercise 4 — Four-City Trace

Using the matrix in Section 2, compute `dp[0001][0]`, `dp[0101][2]`, `dp[1101][3]`, `dp[1111][1]`, and the tour total returning from 1 to 0.

### Exercise 5 — Parent Backtracking

Suppose `parent[1111][1]=3`, `parent[1101][3]=2`, `parent[0101][2]=0`. Write out the complete tour and its total cost.

### Exercise 6 — Missing Edges

A graph has edges `0→1` (cost 2) and `1→2` (cost 3), no edge `2→0`, and no other edges among the three vertices. Does a Hamiltonian path from 0 exist? Does a TSP tour exist?

### Exercise 7 — Directed Graph

Given matrix:

```text
[ [0,3,8,5],
  [5,0,2,7],
  [1,4,0,2],
  [6,5,3,0] ]
```

Compute the cost of tour `0→3→1→2→0`. May we assume the reversed tour has the same cost?

### Exercise 8 — Complexity

For `n=20`, how many masks and how many `dp[mask][v]` cells exist in a full table? Estimate raw bytes for the `long` DP array and `int` parent array, excluding Java overhead.

### Exercise 9 — Counting Tours vs. Optimizing

With four cities and fixed start, how many permutations are checked by directed brute-force TSP? If two tours tie for minimum cost, must both be stored when only one optimal tour is requested?

### Exercise 10 — Spot the Bug

Code returns `min_v dp[FULL][v]` and claims it is the TSP cycle cost. What is wrong? Fix the closing formula.

### Exercise 11 — State Limits

A developer uses `int mask` with `n=32` and allocates `long[1 << n][n]`. Point out at least two independent bugs in this design.

### Exercise 12 — Large Graph, Few Waypoints

A road network has 10,000 intersections but only 12 mandatory stops. When can you precompute shortest paths among the 12 stops and run Held–Karp? When could that reduction violate a "visit every vertex once" constraint?

### Exercise 13 — Solution Validation

List the checks required to validate `route` when `possible=true`: array length, endpoints, vertex uniqueness, edge validity, and total cost.

### Exercise 14 — Constrained Variant

If each city has a closing time and arrival time depends on visit order, why might `dp[mask][v]` storing only **minimum cost** be insufficient? What extra information is needed?

### Suggested Answers

1. Not a TSP cycle, because returning to 0 is not required. The answer is `min_v dp[FULL][v]`, without adding `w[v][0]`.
2. Mask `10101₂=21`. Adding vertex 3 gives `11101₂=29`. Check vertex 1 unvisited via `(mask & (1 << 1)) == 0`.
3. `dp[mask][v]` is the minimum cost of a path from 0 visiting `mask` and ending at `v`. Transition to `nextMask=mask|(1<<next)` updating min with `dp[mask][v]+w[v][next]` when `next` is unvisited, `next≠0`, and the edge exists. Returning to 0 happens only after visiting all vertices.
4. `dp[0001][0]=0`; `dp[0101][2]=15`; `dp[1101][3]=45`; `dp[1111][1]=70`. Adding `w[1][0]=10` gives total `80`.
5. Backtrack `1←3←2←0`; tour `[0,2,3,1,0]` costs `15+30+25+10=80`.
6. Hamiltonian path `0→1→2` exists with cost 5, but no TSP tour exists because there is no return edge from 2 to 0.
7. Cost `5+5+2+1=13`. No; directed matrices need not be symmetric.
8. `2^{20}=1,048,576` masks, `20,971,520` cells. `long` DP uses ~**160 MiB** and `int` parent adds ~**80 MiB**, excluding JVM overhead.
9. `(4-1)!=6` orderings. No need to store both when only **one** optimal tour is needed; minimum cost is unaffected.
10. Missing the return edge to 0. Fix to `min_{v=1..n-1}(dp[FULL][v]+w[v][0])` over valid edges, handling `n=1` separately.
11. `1<<32` does not yield `2^{32}` due to Java's shift rules; furthermore, a `2^{32}×32` table exceeds practical RAM and Java array length limits.
12. Valid when segments between mandatory stops may traverse intermediate intersections without a "visit every graph vertex once" restriction. If shortest paths traverse mandatory stops out of order or forbid vertex reuse, the reduction may not be equivalent.
13. Length `n+1`; starts and ends at 0; each vertex appears once in the first `n` positions; every consecutive edge exists; summed weights equal `cost`. Optimality can be cross-checked with brute force on small `n`.
14. Two paths with the same visited set and endpoint arriving at different times may have different valid continuations. Store arrival time or non-dominated `(cost, time)` states alongside opening-hour checks.

---

## Key Takeaways

**TSP on small vertex sets** is the quintessential example of **subset dynamic programming**. Brute force checks up to `(n-1)!` visit orders, whereas Held–Karp merges prefixes sharing the same **visited set** and **last vertex** into one optimal `dp[mask][v]` state. Initialize `dp[1][0]=0`, extend only to unvisited vertices, and close with the **return edge to 0**. The algorithm takes `O(n²2^n)` time and `O(n2^n)` space, reconstructing an optimal tour via `parent`. Always verify **cycle vs. path**, **directed vs. undirected**, **missing edges**, **weights and sentinels**, **`n=1/n=2` conventions**, and **memory limits**. When the vertex count is huge, bitmask DP is infeasible; when only a **small set of key waypoints** matters, shortest-path preprocessing followed by Held–Karp can work if route semantics allow it.
