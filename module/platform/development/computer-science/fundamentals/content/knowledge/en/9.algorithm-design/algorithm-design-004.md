# Greedy Algorithms and Conditions for Local Choices to Yield Correct Results

## 1. Does Choosing What Looks Best Right Now Always Yield the Best Overall Result?

Imagine a learning platform trying to schedule as many hands-on sessions as possible in one classroom, subject to no two sessions overlapping. Each time, simply picking **the compatible session that finishes earliest** and repeating gives the maximum number of sessions.

However, if the platform changes the objective to **maximizing the total priority score of selected sessions**, that rule can fail. Likewise, the strategy “always pick the largest coin denomination” does not always use the fewest coins.

Both observations lead to the central question of algorithm design:

> **When can a decision that looks best right now be committed permanently without losing the ability to reach a global optimum?**

A **greedy algorithm** builds a solution step by step, making a local choice at each step according to a criterion, and typically **never backtracks** to revise earlier decisions. The criterion might be earliest finish time, lowest cost, highest value-to-weight ratio, or a minimum-weight edge satisfying a condition.

Greedy is a **design strategy**, not a single specific algorithm. A greedy algorithm is only correct when the **structure of the problem guarantees that local choices never ruin global optimality**.

After this lesson, learners can:

1. Formulate optimization problems in terms of feasible solutions, an objective function, and constraints.
2. Recognize the **greedy-choice property** and **optimal substructure**, understanding why intuition alone is insufficient.
3. Apply **exchange arguments**, **stays-ahead proofs**, invariants, and the **cut property**.
4. Implement and justify examples: interval scheduling, fractional knapsack, minimum spanning tree, shortest paths, and Huffman coding.
5. Spot cases where greedy fails, such as arbitrary coin change, 0/1 knapsack, and weighted interval scheduling.
6. Know when to switch to dynamic programming, pruned search, approximation algorithms, or another approach.

## 2. Formulate the Optimization Problem Before Picking a Strategy

An optimization problem has three components:

- **Input data:** the selectable items and their attributes.
- **Feasible set** `F`: all candidates satisfying **every constraint**.
- **Objective function** `f(S)`: the value to minimize or maximize.

Example—non-overlapping interval scheduling:

- Input is a set of intervals `[s_i,f_i)`, with `s_i<f_i`.
- A feasible solution is a subset of sessions whose intervals are pairwise disjoint.
- The objective is to **maximize the number of sessions**: `f(S)=|S|`.

The half-open notation `[s_i,f_i)` allows one session to begin **at the exact moment** the previous session ends. Two intervals chosen in order are compatible when `s_{next}≥f_{prev}`.

Changing the objective to **total weight** `f(S)=∑_{i∈S}w_i` creates a different problem, even though the feasible set `F` stays identical.

### 2.1. Four Questions Before Writing Greedy Code

1. **What is the choice at one step?** Selecting a job, an edge, a symbol, a fraction of an item, or a traversal step?
2. **What is the feasibility condition after the choice?** Do the committed choices still satisfy all constraints?
3. **What is the local criterion?** “Smallest,” “largest,” “earliest finish,” or “highest value per unit resource”?
4. **Why is that choice safe?** Can you prove an optimal solution **exists** containing that choice, or transform any optimal solution into one containing it without worsening the objective?

The fourth question separates a **provably correct greedy algorithm** from a **hunch-based heuristic**.

### 2.2. General Structure

~~~text
solution = initial_state
candidates = input_data

while candidates remain and solution is incomplete:
    pick best candidate under local criterion
    if adding it keeps solution feasible:
        accept candidate
        update state
    remove/mark candidate as examined

return solution
~~~

Not every greedy algorithm fits that exact loop template. For example, Dijkstra's algorithm may update **tentative distance labels** many times, yet once it selects a minimum-distance vertex to *finalize*, it never revokes that finalization.

## 3. Two Properties Commonly Used to Prove Greedy Correctness

### 3.1. Greedy-Choice Property

A problem exhibits the greedy-choice property for a rule if we can make the choice dictated by that rule and **there still exists a complete optimal solution compatible with the choice made**.

For maximizing non-overlapping intervals, we can pick an interval that **finishes earliest** and still have an optimal schedule starting with that interval. We will prove this via an exchange argument.

State this carefully:

- Not every optimal solution has to contain the greedy choice.
- It only suffices that **at least one** optimal solution can be modified to include that choice.
- Once accepted, the remaining subproblem must be solved accurately on the appropriate compatible candidates.

When ties occur among candidates, check whether the tie-breaking rule preserves safety.

### 3.2. Optimal Substructure

A problem has **optimal substructure** if an optimal solution can be constructed from optimal solutions to subproblems once a suitable partial decision is fixed.

For example, after choosing interval `g`, we may only choose remaining intervals starting no earlier than `g`'s finish time. If choosing `g` is safe, the rest of the schedule must also maximize interval count over the compatible subset.

**Optimal substructure alone is not enough for greedy.** The 0/1 knapsack problem also has optimal substructure—allowing dynamic programming in suitable models—yet greedily picking the item with the highest value-to-weight ratio can fail.

In short:

\[
\text{Optimal substructure}
\ \not\Rightarrow\
\text{every greedy choice is correct}.
\]

You must identify **which specific local choice is safe** and prove optimal completion.

### 3.3. Maintaining Feasibility and Optimality Are Separate Obligations

An algorithm may keep every step **feasible** while ending with a **suboptimal** answer.

For instance, scheduling non-overlapping sessions by “always pick the earliest start time” yields a valid schedule, yet it may include fewer sessions than the optimum.

Hence algorithm proofs usually cover three obligations:

1. **Feasibility:** every step preserves constraints.
2. **Optimality:** choices never forfeit the best achievable objective value.
3. **Termination:** finite step count, or a strictly decreasing progress measure.

## 4. Three Argument Patterns to Prove a Local Choice Safe

### 4.1. Exchange Argument

Suppose `G` is the first greedy choice and `O` is any optimal solution.

We find a way to **replace** part of `O` with `G` such that:

- The modified solution remains **feasible**.
- The objective value is **no worse**.
- The modified solution includes the greedy choice `G`.

Thus an optimal solution compatible with `G` exists. Repeating the argument handles the remaining subproblem.

**Mistake to avoid:** claiming “swapping in a better choice obviously improves things” without showing **why the other choices remain compatible**. Verifying feasibility after the swap is usually the heart of the proof.

### 4.2. Stays-Ahead Argument

Compare the greedy algorithm's progress against **any optimal solution** step by step. Find a quantity where greedy never falls behind: finishes no later, covers at least as much, or costs no more under the model's assumptions.

For interval scheduling by earliest finish, after choosing `k` sessions, greedy's `k`-th finish time is **no later than** the `k`-th session's finish time in any compatible schedule ordered by finish time.

If an optimal schedule has `m` sessions, greedy must also pick at least `m`: if greedy stopped after `k<m` sessions, there would still remain at least one session in the optimal schedule starting after greedy finished its `k`-th session, contradicting that greedy ran out of compatible candidates.

State the “ahead” metric tightly; saying “it looks like it moves faster” is not a proof.

### 4.3. Invariant of a Compatible Optimal Solution

A useful invariant is:

> After every committed decision, **there exists at least one optimal solution to the original problem containing all greedy decisions committed so far**.

If this holds initially, each choice preserves it, and the completed construction is a full valid solution, optimality follows.

In Kruskal's algorithm, the invariant states that the chosen edge set remains a **subset of some minimum spanning tree**. The cut property proves that an appropriate minimum-weight edge can be added while keeping the invariant intact.

## 5. Interval Scheduling: A Sound Greedy Example

### 5.1. Problem Statement

Given `n` activities, where activity `i` runs during `[s_i,f_i)` with `s_i<f_i`. Choose **as many activities as possible** such that no two activities share the single resource during overlapping times.

Individual importance is ignored; **every activity counts as one unit**.

Example:

| Activity | Start | Finish |
| --- | ---: | ---: |
| A | 1 | 4 |
| B | 3 | 5 |
| C | 0 | 6 |
| D | 5 | 7 |
| E | 3 | 9 |
| F | 5 | 9 |
| G | 6 | 10 |
| H | 8 | 11 |
| I | 8 | 12 |
| J | 2 | 14 |
| K | 12 | 16 |

### 5.2. Why Pick Earliest Finish Time?

**Correct greedy rule:**

1. Sort activities by **non-decreasing finish time**.
2. Pick the activity that finishes earliest.
3. Repeatedly pick the next activity whose start time is **no earlier than** the finish time of the last picked activity.

In the table above, one selected schedule is:

~~~text
A [1,4) --> D [5,7) --> H [8,11) --> K [12,16)
~~~

Total **4 activities**.

Picking **earliest start time** does not always work. Example:

~~~text
A [0,10)
B [1,2)
C [2,3)
D [3,4)
~~~

Picking A first yields only **1** activity. Picking B, C, D yields **3** activities. **Starting early** does not guarantee leaving room for compatible activities; **finishing early** is the provable criterion for maximizing interval count.

### 5.3. Python Implementation

~~~python
def chon_nhieu_hoat_dong_nhat(activities):
    """
    activities: iterable of (start, finish, name) tuples
    Returns a list of selected activities in chronological order.
    """
    ds = list(activities)
    for start, finish, _ in ds:
        if start >= finish:
            raise ValueError("Every activity requires start < finish")

    ds.sort(key=lambda x: (x[1], x[0]))
    chosen = []
    last_finish = float("-inf")

    for start, finish, name in ds:
        if start >= last_finish:
            chosen.append((start, finish, name))
            last_finish = finish

    return chosen


activities = [
    (1, 4, "A"), (3, 5, "B"), (0, 6, "C"),
    (5, 7, "D"), (3, 9, "E"), (5, 9, "F"),
    (6, 10, "G"), (8, 11, "H"), (8, 12, "I"),
    (2, 14, "J"), (12, 16, "K"),
]
print([x[2] for x in chon_nhieu_hoat_dong_nhat(activities)])
# ['A', 'D', 'H', 'K']
~~~

When finish times tie, breaking ties by start time **does not change the optimal count**, because two intervals with identical finish times are interchangeable under the proof.

### 5.4. Exchange Proof

Let `g` be an activity with the **smallest** finish time among all remaining activities. Let `O` be an optimal schedule with at least one activity, and let `o` be the **first** activity in chronological order of `O`.

Because `g` finishes earliest:

\[
f_g\le f_o.
\]

**Replace `o` with `g`** inside `O`. Every activity in `O` after `o` starts at or after `f_o`; since `f_g≤f_o`, those activities also start at or after `f_g`. Thus the new schedule:

- Has the **same activity count**.
- Remains **non-overlapping**.
- Starts with the greedy choice `g`.

Hence **an optimal schedule exists beginning with `g`**.

After picking `g`, any further candidate must satisfy `s_i≥f_g`. What remains is **an instance of the exact same problem**. Applying the exchange argument inductively shows the full greedy schedule achieves the maximum count.

For an empty input set, the empty schedule is optimal; no `g` needs picking.

### 5.5. Invariant, Termination, and Complexity

At the start of each scan iteration after sorting:

- `chosen` holds **non-overlapping** intervals.
- `last_finish` is the finish time of the last chosen interval (or negative infinity if none).
- There exists an optimal schedule extending the intervals already committed, by the exchange argument.

The loop visits exactly `n` activities, so it terminates. Sorting takes `O(n log n)` and scanning takes `O(n)`, totaling **`O(n log n)`** time excluding special input-loading costs. The copied list and output take `O(n)` auxiliary memory; if inputs are already sorted, selection takes `O(n)` time.

### 5.6. Changes That Break This Rule

- If activities carry **weights**, picking earliest finish can miss a high-value activity.
- If scheduling across **multiple rooms**, the objective and constraints change.
- If a mandatory break is required between sessions, compatibility changes to `s_{next}≥f_{prev}+gap`.
- If intervals **touching at endpoints** are allowed or forbidden, unify the interval definition; code and proof must match.

Weighted example:

| Activity | Interval | Weight |
| --- | --- | ---: |
| A | [1,3) | 4 |
| B | [3,5) | 4 |
| C | [1,5) | 9 |

Earliest finish picks A and B for total weight 8. Yet C alone gives total weight 9. **Weighted interval scheduling** requires another technique, typically dynamic programming.

## 6. Greedy Works for Fractional Knapsack, Fails for 0/1 Knapsack

### 6.1. Two Variants with a Decisive Difference

Given items where item `i` has **weight `w_i>0`** and **value `v_i≥0`**, and a knapsack of capacity `W≥0`.

- **Fractional knapsack:** you can take any **real fraction** of an item, from 0 to 100%; value gained is **proportional** to the fraction taken.
- **0/1 knapsack:** each item is either taken **whole or left behind**.

Both maximize total value subject to total weight not exceeding `W`. Yet they have **different feasible sets**.

### 6.2. Greedy Rule for Fractional Knapsack

Compute **value density**:

\[
r_i=\frac{v_i}{w_i}.
\]

Sort items by decreasing `r_i`. Repeatedly take all of the highest-density item while capacity permits; if the remaining capacity cannot fit a whole item, take **exactly the remaining fraction**.

With `W=50`:

| Item | Weight | Value | Value/Unit |
| --- | ---: | ---: | ---: |
| A | 10 | 60 | 6 |
| B | 20 | 100 | 5 |
| C | 30 | 120 | 4 |

Greedy takes all of A and B (weight 30, value 160), then takes `20/30` of C (value 80). Total:

\[
60+100+\frac{20}{30}\cdot120=240.
\]

### 6.3. Proof by Continuous Exchange

Suppose a feasible plan takes a **positive amount** of lower-density item `j` while higher-density item `i` is **not yet fully taken**.

We can shift a small weight `\delta>0` from `j` to `i` (bounded by the amount used of `j` and the untaken capacity of `i`). Total weight stays **unchanged**, while total value strictly increases:

\[
\Delta V=\delta\left(\frac{v_i}{w_i}-\frac{v_j}{w_j}\right)>0.
\]

Thus an optimal solution never needs to prioritize lower-density items before exhausting higher-density ones, aside from equal-density items that trade evenly. Repeating this shows sorting by decreasing density and filling greedily is optimal under **continuous divisibility**.

**Indispensable assumptions:** value scales linearly with fraction taken, items are divisible, and no cross-item dependencies exist. With setup fees, minimum quantities, max item counts, or indivisible goods, the proof fails.

### 6.4. 0/1 Knapsack: Exact Counterexample

Keep the same three items and capacity `W=50`. Decreasing density picks A then B, totaling:

\[
w=10+20=30,\qquad v=60+100=160.
\]

Item C of weight 30 no longer fits. Yet picking **B and C** achieves:

\[
w=20+30=50,\qquad v=100+120=220.
\]

Because we cannot swap a **small fraction** `\delta` of B or C, the exchange in the previous proof is **illegal**. The greedy plan loses to the optimum.

**Lesson:** the same local criterion can succeed in one variant and fail in another because the **set of feasible decisions** changed.

## 7. Coin Change: Picking the Largest Coin Is Not Always Optimal

Problem: given positive integer coin denominations and an amount `T`, use the **fewest coins** summing to `T`, assuming unlimited coins of each denomination and that `T` is reachable.

A popular greedy rule picks the **largest denomination not exceeding the remaining amount**, repeating until reaching zero.

With denominations:

\[
\{1,3,4\}
\]

and `T=6`:

- Greedy: `4+1+1` → **3 coins**.
- Optimal: `3+3` → **2 coins**.

This **disproves general correctness** of the largest-denomination strategy.

### 7.1. Why Does “Pick the Largest” Fall Short?

Coin 4 seems more efficient than 3 at the first step; yet using 4 leaves remainder 2, forcing two 1-coins. Picking 3 first leaves exact remainder 3 for a single coin. The first decision alters the structure of the remaining subproblem.

Certain coin systems have **special properties** making the greedy rule always optimal (sometimes called *canonical* coin systems). Never extrapolate from greedy working on a few small amounts to concluding it works for **all** amounts.

### 7.2. Dynamic Programming for Arbitrary Denominations

An exact alternative defines `dp[t]` as the **minimum number of coins** to form sum `t`, with `dp[0]=0`. For `t>0`:

\[
dp[t]=1+\min_{c\in C,\ c\le t}dp[t-c].
\]

If `t` cannot be formed, set `dp[t]=+\infty`.

~~~python
def doi_tien_it_dong_nhat(coins: list[int], target: int) -> int | None:
    if target < 0 or any(c <= 0 for c in coins):
        raise ValueError("Target must be non-negative and denominations positive")

    inf = target + 1
    dp = [inf] * (target + 1)
    dp[0] = 0

    for amount in range(1, target + 1):
        for coin in coins:
            if coin <= amount and dp[amount - coin] != inf:
                dp[amount] = min(dp[amount], dp[amount - coin] + 1)

    return None if dp[target] == inf else dp[target]


print(doi_tien_it_dong_nhat([1, 3, 4], 6))  # 2
~~~

Assuming **unlimited supply of each coin**, the algorithm uses `O(|C|T)` updates and `O(T)` memory—which is **pseudo-polynomial** when `T` is binary-encoded.

Dynamic programming weighs multiple choices for the remainder instead of committing immediately to one single criterion.

## 8. Weighted Interval Scheduling: When Local Optimum Differs from Global Optimum

Given activities `i` with `[s_i,f_i)` and value `w_i≥0`. Choose non-overlapping intervals maximizing **total weight**.

Though similar to unweighted interval maximization, the “earliest finish” rule is no longer provably optimal for weighted sums.

### 8.1. Switching to Dynamic Programming

Sort activities by finish time:

\[
f_1\le f_2\le\cdots\le f_n.
\]

Let `p(i)` be the largest index `j<i` with `f_j≤s_i`; if none exists, set `p(i)=0`. Define `OPT(i)` as the maximum total weight using **only the first `i` activities**; `OPT(0)=0`.

Every optimal solution for the first `i` activities falls into one of two cases:

- **Exclude activity `i`:** optimum equals `OPT(i−1)`.
- **Include activity `i`:** optimum equals `w_i+OPT(p(i))`.

Hence:

\[
OPT(i)=\max\{OPT(i-1),\ w_i+OPT(p(i))\}.
\]

The algorithm does not blindly select the earliest finishing activity. It **compares both branches** at every state, caching results to avoid recomputation.

### 8.2. Python Code Example

~~~python
from bisect import bisect_right

def lich_trong_so(activities):
    """
    activities: tuples of (start, finish, weight)
    Returns maximum total weight of non-overlapping activities.
    """
    jobs = sorted(activities, key=lambda x: x[1])
    for start, finish, weight in jobs:
        if not start < finish or weight < 0:
            raise ValueError("Require start < finish and weight >= 0")

    n = len(jobs)
    finishes = [job[1] for job in jobs]
    dp = [0] * (n + 1)

    for i, (start, finish, weight) in enumerate(jobs, start=1):
        # Search only among jobs preceding i.
        j = bisect_right(finishes, start, 0, i - 1)
        dp[i] = max(dp[i - 1], weight + dp[j])

    return dp[n]


print(lich_trong_so([(1, 3, 4), (3, 5, 4), (1, 5, 9)]))
# 9
~~~

Here `bisect_right` returns the **count of activities before `i` whose finish time does not exceed `start`** (since `finishes` is sorted), which matches the 1-based index `p(i)` in the recurrence. Sorting takes `O(n log n)`, `n` binary searches take `O(n log n)`, and memory is `O(n)`.

**Conclusion:** greedy is not “a simpler trick that always works.” It requires proof for the **exact objective**; when local choices are unsafe, dynamic programming provides a sound alternative.

## 9. Minimum Spanning Tree: Greedy Based on the Cut Property

### 9.1. The Minimum Spanning Tree Problem

Given an **undirected, connected, finite graph** `G=(V,E)` where each edge `e` has a finite real weight `w(e)`. A **spanning tree** is an edge subset that:

- Connects all vertices.
- Contains no cycles.
- Has exactly `|V|−1` edges when `|V|≥1`.

A **Minimum Spanning Tree (MST)** minimizes total edge weight:

\[
w(T)=\sum_{e\in T}w(e).
\]

Example: connecting machines in a local network at minimum total cable cost in a simplified model where each potential link has a setup cost.

MST is **not** the single-source shortest path problem. A tree minimizing total edge weight may not minimize path distance from one root server to each machine.

### 9.2. The Cut Property

A **cut** partitions the vertex set into two non-empty sets `S` and `V\S`. An edge **crosses the cut** if its two endpoints lie on opposite sides.

Suppose an edge set `A` is a subset of **some MST**, and no edge in `A` crosses a specific cut. An edge `e` of **minimum weight among all edges crossing that cut** is a **safe** choice: some MST contains `A∪{e}`.

This forms the proof foundation for greedy MST algorithms.

### 9.3. Why Is a Lightest Edge Across a Cut Safe?

Take an MST `T` containing `A`. If `T` already contains `e`, we are done.

If `T` does not contain `e`:

1. Adding `e` to `T` creates **a unique cycle**.
2. Since the cycle crosses from one side of the cut to the other via `e`, it must contain **at least one other edge `f` crossing the cut** to return.
3. Because no edge in `A` crosses the cut, `f` is not in `A`.
4. Since `e` has minimum weight across the cut, `w(e)≤w(f)`.
5. Swap `f` for `e`: `T' = T − {f} + {e}` remains a spanning tree, still contains `A`, and has total weight **no greater than** `T`.

Since `T` is optimal, `T'` is also optimal. Thus we **exchanged** edges to include greedy edge `e` inside an MST without losing optimality.

This is a complete exchange proof: preserving **connectivity**, **acyclicity**, and **optimal weight**.

### 9.4. Kruskal's Algorithm

**Kruskal's algorithm** scans edges in non-decreasing weight order. An edge is added if its two endpoints currently lie in **different connected components** of the chosen forest; if already connected, adding it creates a cycle, so skip it.

~~~text
Sort edges by non-decreasing weight.
A := empty edge set.

For each edge (u, v, w) in order:
    if u and v belong to different components:
        add edge to A
        merge the two components

When A has V-1 edges, return A.
~~~

For any edge connecting components `C_1` and `C_2` chosen by Kruskal, consider the cut `(C_1, V\C_1)`. No already-chosen edge crosses this cut. Because all lighter edges have been examined—and any bridging the current components would already have been added—the chosen edge is a lightest edge crossing a valid cut (ties remain safe). Thus the cut property guarantees correctness.

### 9.5. Implementing Kruskal with Disjoint Set Union

~~~python
def kruskal(n: int, edges: list[tuple[int, int, int]]):
    """Vertices numbered 0..n-1; edges are (u, v, weight)."""
    if n < 0:
        raise ValueError("n must be non-negative")

    parent = list(range(n))
    size = [1] * n

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: int, b: int) -> bool:
        ra, rb = find(a), find(b)
        if ra == rb:
            return False
        if size[ra] < size[rb]:
            ra, rb = rb, ra
        parent[rb] = ra
        size[ra] += size[rb]
        return True

    for u, v, _ in edges:
        if not (0 <= u < n and 0 <= v < n):
            raise ValueError("Vertex out of range 0..n-1")

    chosen = []
    total = 0

    for u, v, weight in sorted(edges, key=lambda e: e[2]):
        if union(u, v):
            chosen.append((u, v, weight))
            total += weight
            if len(chosen) == max(0, n - 1):
                break

    if n > 0 and len(chosen) != n - 1:
        raise ValueError("Graph is disconnected: no MST exists")

    return total, chosen


edges = [
    (0, 1, 1), (1, 2, 2), (0, 2, 3),
    (2, 3, 4), (1, 3, 5),
]
print(kruskal(4, edges)[0])  # 7
~~~

**Invariant:** the edges in `chosen` contain no cycles and can always be extended to an MST. Once `n−1` edges are chosen in a connected graph, we have an optimal spanning tree.

On a **disconnected** graph, Kruskal can still produce a **minimum spanning forest** across components, though no single tree spans all vertices. The code above explicitly raises an error in that case. The algorithm handles **negative edge weights**, because the cut proof never requires non-negative weights. For deterministic sorting, weights must be comparable; `NaN` values break standard ordering assumptions.

Sorting edges takes `O(E log E)`, plus nearly constant amortized DSU operations `O(E α(V))` using path compression and union by size; auxiliary space is `O(V+E)` when storing a sorted copy of edges.

### 9.6. Prim's Algorithm vs. “Pick Any Smallest Edge”

**Prim's algorithm** starts from one vertex and repeatedly picks the lightest edge crossing the cut between **vertices already in the tree** and the remaining vertices. It also relies on the cut property.

Do not confuse either algorithm with the naive rule “always take the lightest edge regardless of structure.” Taking lightest edges **without cycle checks** can form a triangle instead of a spanning tree.

Kruskal uses DSU to forbid **cycles**; Prim maintains a growing tree and selects edges connecting inside to outside, adding exactly one new vertex per step.

## 10. Dijkstra: Finalizing the Nearest Vertex Is Only Safe with Non-Negative Weights

### 10.1. Shortest Path Problem

Given a directed or undirected graph with **non-negative** edge weights and a source vertex `s`. Find the shortest path length from `s` to every vertex.

Let `δ(s,v)` denote the true shortest distance from `s` to `v` (or `+∞` if unreachable). Dijkstra maintains `dist[v]`, the **best known** distance to `v`, and picks the unfinalized vertex with the **smallest** `dist` to finalize.

A **relax** operation on edge `u→v` of weight `w`:

\[
dist[v]\leftarrow\min(dist[v],\ dist[u]+w).
\]

The algorithm may update `dist[v]` multiple times before finalizing `v`, yet once finalized it never changes in standard Dijkstra.

### 10.2. Why Finalizing the Nearest Vertex Is Safe

Suppose `u` is the **unfinalized** vertex with smallest tentative distance. To prove `dist[u]=δ(s,u)`, consider a true shortest path `P` from `s` to `u` and suppose for contradiction `length(P) < dist[u]`.

Along `P`, let `y` be the **first unfinalized vertex**, and `x` be its finalized predecessor on `P` (unless `s` itself is first, whose distance 0 is already known). By the invariant that finalized vertices hold exact distances, when `x` was processed, edge `x→y` was relaxed. Thus `dist[y]` is no greater than the length of `P`'s prefix up to `y`.

Because all edges are **non-negative**, the prefix length is no greater than the total length of `P`. Hence:

\[
dist[y]\le\operatorname{length}(P)\;<\;dist[u].
\]

Yet `u` was chosen to have minimum `dist` among unfinalized vertices, so no unfinalized `y` can satisfy `dist[y]<dist[u]`. Contradiction.

Thus finalizing `u` is safe. Afterward, outgoing edges from `u` are relaxed to update candidate paths to other vertices.

**Where non-negativity is used** is in “prefix length is no greater than full path length.” With negative edges, that step can fail.

### 10.3. Negative-Edge Counterexample Making Finalization Unsafe

Consider the directed graph:

~~~text
s --(2)--> a
 \
  --(5)--> b --(-4)--> a
~~~

Direct edges give `dist[a]=2` and `dist[b]=5`. Standard **settle-once** Dijkstra finalizes `a` before `b` at distance 2. Yet the path `s→b→a` has total cost:

\[
5+(-4)=1.
\]

So the true shortest distance to `a` is 1. Early finalization is no longer safe when negative edges are allowed.

This does **not** mean graphs with negative edges lack shortest-path algorithms. On directed graphs with negative edges and **no negative cycle reachable from the source making a destination's distance unbounded below**, algorithms such as **Bellman–Ford** compute distances and detect reachable negative cycles.

### 10.4. Implementing Dijkstra with a Priority Queue

~~~python
import heapq

def dijkstra(n: int, edges: list[tuple[int, int, int]], source: int):
    """Directed graph, edges (u, v, w), w >= 0."""
    if n <= 0 or not (0 <= source < n):
        raise ValueError("Invalid vertex count or source vertex")

    adj = [[] for _ in range(n)]
    for u, v, w in edges:
        if not (0 <= u < n and 0 <= v < n) or w < 0:
            raise ValueError("Vertex out of range or negative weight")
        adj[u].append((v, w))

    dist = [float("inf")] * n
    dist[source] = 0
    queue = [(0, source)]

    while queue:
        du, u = heapq.heappop(queue)
        if du != dist[u]:  # stale entry, better path already found
            continue
        for v, w in adj[u]:
            candidate = du + w
            if candidate < dist[v]:
                dist[v] = candidate
                heapq.heappush(queue, (candidate, v))

    return dist


print(dijkstra(4, [(0, 1, 2), (0, 2, 7),
                   (1, 2, 1), (2, 3, 4)], 0))
# [0, 2, 3, 7]
~~~

With `V` vertices and `E` edges using adjacency lists and a binary heap, runtime is commonly stated as `O((V+E)\log V)` on appropriate simple graphs; when the heap retains stale entries, a safer general bound is `O((V+E)\log(V+E))` with `O(V+E)` worst-case memory, since multiple entries can be pushed. Do not ignore input validation or large-weight arithmetic costs in detailed cost models.

The implementation relies on standard Python comparisons for ordinary finite numeric weights; `NaN` values break ordering assumptions.

### 10.5. Distinguishing Dijkstra from Prim

Both use a priority queue and pick a “minimum,” yet the **optimized quantity differs**:

- **Dijkstra:** picks the vertex with smallest tentative **total path distance from the source**.
- **Prim:** picks the **lightest edge connecting the growing tree to remaining vertices**.
- **Kruskal:** picks the **globally lightest edge that does not create a cycle**.

The rules look similar, yet cannot be swapped because their **invariants and safety proofs differ**.

## 11. Huffman Coding: Merging the Two Lowest Frequencies for Optimal Encoding

### 11.1. The Prefix-Code Problem

Given a finite alphabet of symbols with frequencies `f_i≥0`. Assign each symbol a bitstring such that:

- No symbol's code is a **prefix** of another symbol's code (*prefix-free code*).
- A bitstream can be decoded at code boundaries without delimiters between symbols.
- Weighted total length is minimized:

\[
L=\sum_i f_i\ell_i,
\]

where `\ell_i` is the bit length of symbol `i`'s code.

Binary codes can be modeled as a **binary tree**, with each symbol at a leaf; leaf depth equals code length.

### 11.2. Huffman's Greedy Choice

**Huffman** repeats:

1. Extract the **two nodes with smallest weights**.
2. Merge them into a parent node whose weight equals their sum.
3. Push the parent node back into the priority queue.
4. Repeat until one root remains.

Frequency example:

| Symbol | Frequency |
| --- | ---: |
| A | 5 |
| B | 9 |
| C | 12 |
| D | 13 |
| E | 16 |
| F | 45 |

Merge steps:

~~~text
5 + 9   -> 14
12 + 13 -> 25
14 + 16 -> 30
25 + 30 -> 55
45 + 55 -> 100
~~~

Total bits for symbols occurring with these exact frequencies:

\[
L=14+25+30+55+100=224\ \text{bits}.
\]

This equals the sum of merge weights, which equals total frequency times leaf depth in the resulting tree. It **excludes** the cost of storing the code table/tree, headers, byte padding, or metadata in real file formats.

### 11.3. Why Can the Two Lowest Frequencies Be Merged First?

In an optimal binary prefix-code tree with at least two positive-frequency symbols:

1. We can choose an optimal tree where **two deepest leaves** are siblings.
2. The lowest frequencies can be placed at those deepest leaves **without increasing** `∑f_i\ell_i`: if a lower-frequency symbol sits shallower than a higher-frequency symbol, swapping them does not increase cost.
3. Thus there exists an optimal tree in which the **two lowest-frequency symbols are deepest siblings**.
4. Merging those two leaves into a virtual symbol of frequency `f_a+f_b` leaves a tree that must be optimal for the reduced problem; otherwise replacing it with a better subtree would improve the original solution.
5. Repeat inductively on the smaller problem.

This combines the **greedy-choice property** with **optimal substructure**. Correctness does not come from “merging the two smallest looks tidy,” but from proving **an optimal tree exists that places them in the same sibling branch**.

### 11.4. Huffman Is Not Every Compression Method

Huffman minimizes total code length within **symbol-by-symbol binary prefix codes** under given frequencies and standard assumptions. It does not necessarily yield the smallest file under all compression models:

- Digram, dictionary, or context-based compression can exploit richer structure.
- Binary encoding must transmit enough metadata to decode, including the code table if unknown to the receiver.
- Optimal codes are not necessarily unique when frequencies tie.
- With **only one symbol**, code length 0 can be accepted mathematically if message length is known; practical formats often assign at least one bit per symbol or apply custom rules.

### 11.5. Computing Merge Cost with a Heap

~~~python
from heapq import heapify, heappop, heappush

def huffman_weighted_bits(freq: list[int]) -> int:
    if any(x <= 0 for x in freq):
        raise ValueError("Require positive integer frequencies")
    if not freq:
        return 0
    if len(freq) == 1:
        return freq[0]  # practical convention: 1-bit code for single symbol

    heap = list(freq)
    heapify(heap)
    total = 0

    while len(heap) > 1:
        a = heappop(heap)
        b = heappop(heap)
        merged = a + b
        total += merged
        heappush(heap, merged)

    return total


print(huffman_weighted_bits([5, 9, 12, 13, 16, 45]))  # 224
~~~

With `m` positive-frequency symbols, a heap gives `O(m log m)` time and `O(m)` memory under ordinary additions and comparisons. The function computes **total weighted code length** under that convention without building explicit bitstrings per symbol.

## 12. When Does One Greedy Rule Work for All Weights? Matroids

Despite looking different, many examples share a common structure in their **feasible sets**. One theory generalizing greedy optimality is **matroid theory**.

A matroid is a pair `(E,\mathcal I)`, where `E` is a finite ground set and `\mathcal I` is a family of subsets called **independent sets**, satisfying:

1. **Non-empty:** `∅∈\mathcal I`.
2. **Hereditary:** if `A∈\mathcal I` and `B⊆A`, then `B∈\mathcal I`.
3. **Exchange axiom:** if `A,B∈\mathcal I` and `|A|<|B|`, there exists `e∈B\A` such that `A∪{e}∈\mathcal I`.

The exchange axiom is key: any smaller independent set can be **extended by one element** from a larger independent set while staying independent.

### 12.1. Example: Graphic Matroid

For an undirected graph `G=(V,E)`, let `\mathcal I` be the family of **acyclic edge sets**. This forms the *graphic matroid*. When the graph is connected, maximal independent sets (bases) are **spanning trees**.

Because of the exchange structure, processing edges by **increasing weight** while rejecting cycles (Kruskal) finds a minimum-weight basis. Edge selection is backed by tree and cut exchange arguments.

On any finite matroid, scanning elements in **decreasing weight** order and adding elements that preserve independence finds a **maximum-weight basis**. If the objective instead seeks a maximum-weight independent set allowing exclusions, negative weights must be handled carefully; with non-negative weights, extending to a basis never lowers the objective.

### 12.2. Why Is Disjoint Interval Selection Not a General Matroid?

Take three intervals:

~~~text
I = [0, 3)
J = [0, 1)
K = [1, 3)
~~~

Consider the family of **pairwise non-overlapping** interval sets.

- `A={I}` is independent.
- `B={J,K}` is independent.
- `|A|=1<2=|B|`.
- Yet neither `J` nor `K` can be added to `A` because both overlap `I`.

Thus the **exchange axiom fails**, so non-overlapping intervals do not form a matroid in general.

This explains a subtle point: **earliest-finish greedy still maximizes interval count**, yet there is **no guarantee** that sorting by arbitrary weights yields an optimum. The structure enabling greedy for unweighted intervals **differs** from the matroid structure handling arbitrary weights.

### 12.3. Do Not Turn Matroids into a “Necessary Condition” for All Greedy Algorithms

Matroids give a **strong sufficient condition** for weighted greedy optimality over corresponding domains. Yet greedy still works in many **non-matroid** settings, including:

- Maximum non-overlapping intervals by earliest finish.
- Fractional knapsack by value density.
- Dijkstra with non-negative edge weights.
- Huffman coding for prefix codes with fixed frequencies.

Hence you cannot say “not a matroid, therefore greedy cannot work.” Look for the **structural theorem matching each specific problem**.

## 13. Greedy Sometimes Yields Only an Approximation: Set Cover

### 13.1. Problem Statement

Given a universe of elements `U` and a collection of subsets `S_1,\ldots,S_m`. Pick the **fewest subsets** whose union equals all of `U`.

For instance, a testing platform has required test criteria and each test suite covers some requirements; we want the fewest suites covering all requirements.

A natural greedy algorithm:

1. Start with all of `U` uncovered.
2. At each step, pick the subset covering the **most currently uncovered elements**.
3. Mark the newly covered elements.
4. Repeat until all elements are covered or no subset covers any remaining element.

### 13.2. Greedy Can Be Suboptimal

Let:

\[
U=\{1,2,3,4,5,6\}.
\]

Subsets:

\[
A=\{1,2,3,4\},\quad
B=\{1,2,5\},\quad
C=\{3,4,6\}.
\]

First, A covers 4 elements while B and C cover 3, so greedy picks A. Next it needs both B (for 5) and C (for 6), totaling **3 sets**.

Yet picking **B and C** already covers all of `U` using **2 sets**. Locally picking “most newly covered right now” fails to reach the optimum here.

### 13.3. Yet an Approximation Guarantee Still Holds

For **unweighted Set Cover**, assuming the collection covers `U`, this greedy algorithm achieves an **approximation ratio bounded by the harmonic number**:

\[
H_{|U|}=\sum_{i=1}^{|U|}\frac1i
\le 1+\ln|U|.
\]

That means greedy picks at most `H_|U|` times the optimal number of sets. It may **miss the exact optimum**, yet its quality carries a **theoretical bound**.

In weighted Set Cover with **subset costs**, a variant picks the subset minimizing **cost per newly covered element**, similarly achieving a harmonic approximation guarantee under standard assumptions.

**Lesson:** “greedy works” has levels:

- **Exact optimum** under proved problem conditions and assumptions.
- **Bounded approximation**, though not guaranteed optimal.
- **Heuristic** without a proved quality bound in the model.

Never label all three “greedy is always right” in the same sense.

## 14. Online Greedy Differs from Offline Greedy

The proofs above implicitly assume the algorithm **sees the entire input before making choices** (*offline*).

For example, to pick the **earliest-finishing** interval, the algorithm must see all intervals to compare them.

In an **online** problem, items arrive over time and the algorithm must accept or reject **as each arrives**, without knowing future inputs.

Example:

- First `[0,10)` arrives; an online algorithm might accept it.
- Afterward `[1,2)`, `[2,3)`, `[3,4)`, `[4,5)` arrive.

An offline algorithm seeing everything upfront picks the four short sessions; an online algorithm locked into the long session gets only one. This does **not** contradict the **offline earliest-finish proof**, because the **information model and irrevocability** changed.

In online algorithms, quality is measured by **competitive ratio** against an all-knowing offline algorithm. That ratio depends on adversarial input generation, arrival order, deferral rules, and randomization.

### 14.1. When Decisions Cannot Wait

An ad system must allocate impressions the moment a request arrives; a router must decide forwarding as packets arrive. Greedy rules are valuable for **speed**, yet offline optimality does not automatically yield online performance.

When analyzing an algorithm, ask: **does it see all candidates upfront or only piece by piece?** That is part of the **problem definition**, not a minor implementation detail.

## 15. Tie-Breaking Rules, Edge Cases, and Arithmetic

### 15.1. Equal Choices Can Create Multiple Optima

In Kruskal, when edges share equal weights, **multiple distinct MSTs** may exist. Picking any lightest crossing edge stays safe, though the final edge set can vary across runs.

In Huffman, symbols with equal frequencies can produce **multiple optimal code trees** and bitstring assignments of identical total weighted length.

In non-overlapping scheduling, two intervals with the **same finish time** can replace each other when both are currently compatible, leaving the exact same start boundary for remaining intervals.

However, **not every greedy algorithm allows arbitrary tie-breaking**. If a proof depends on a secondary rule to preserve constraints, the code must enforce that rule too.

### 15.2. Boundaries and Empty Inputs

- Empty schedule: optimal schedule is empty, value 0.
- Single-vertex graph: MST has 0 edges and weight 0.
- Disconnected graph: no MST spans all vertices; raise an error or return a spanning forest.
- Vertex unreachable from Dijkstra source: distance stays `+∞`.
- Fractional knapsack with capacity 0: take nothing.
- Coin change with target 0: minimum coins is 0.
- Intervals touching at a boundary point: compatibility depends on the interval definition.

Edge cases rarely alter theorems, yet frequently expose code bugs.

### 15.3. Floating-Point Numbers and Negative Weights

Algorithms do not share the same weight assumptions:

| Algorithm | Weight Conditions to Watch |
| --- | --- |
| Kruskal / Prim for MST | Allows **negative weights**; needs consistent comparability |
| Dijkstra | Requires **all edge weights non-negative** for standard guarantees |
| Fractional knapsack | Density proof needs positive weights and linear values; avoid blindly taking negative-value items |
| Huffman | Non-negative frequencies; 0-frequency items may be handled separately depending on format |
| Max-count interval scheduling | No weights needed; requires valid start/end bounds |
| Weighted scheduling via DP | Weights can be generalized if skipping items is permitted, matching the spec |

With floating-point weights, nearly equal comparisons can suffer from **representation rounding error**. If `NaN` appears, `<` and `>` violate total ordering. For financial, distance, or time applications, pick numeric types and rounding policies carefully.

## 16. Testing a Greedy Algorithm with Counterexamples and Differential Checks

A **mathematical proof** establishes a rule across **all valid inputs** in the model. Testing catches implementation bugs and disproves flawed rules via counterexamples, yet cannot replace a general proof over huge or infinite domains.

Practical workflow:

1. Write the **greedy rule** unambiguously—never vague “pick best.”
2. List **every assumption** on inputs and constraints.
3. Construct **tiny cases** to hunt for counterexamples.
4. Write an **exact brute-force solver** for small inputs.
5. Cross-check greedy against brute force across many small inputs, including boundary cases.
6. Whenever a counterexample appears, document **why the local choice lost optimality**.
7. If no counterexample appears, still complete the **exchange or invariant proof** before claiming general correctness.

### 16.1. Brute Force to Cross-Check Interval Scheduling

~~~python
from itertools import combinations

def brute_force_interval_count(intervals):
    """
    intervals: list of (start, finish) tuples.
    Use only for small inputs since subsets grow as 2^n.
    """
    n = len(intervals)
    best = 0

    for k in range(n + 1):
        for chosen in combinations(intervals, k):
            by_start = sorted(chosen, key=lambda x: x[0])
            valid = all(
                by_start[j][1] <= by_start[j + 1][0]
                for j in range(len(by_start) - 1)
            )
            if valid:
                best = max(best, k)

    return best


def greedy_interval_count(intervals):
    by_finish = sorted(intervals, key=lambda x: x[1])
    last = float("-inf")
    count = 0

    for start, finish in by_finish:
        if start >= last:
            count += 1
            last = finish

    return count


sample = [(1, 4), (3, 5), (0, 6), (5, 7),
          (3, 9), (5, 9), (6, 10), (8, 11),
          (8, 12), (2, 14), (12, 16)]
assert greedy_interval_count(sample) == brute_force_interval_count(sample)
print(greedy_interval_count(sample))  # 4
~~~

For `n` activities, brute force inspects `2^n` subsets; sorting each subset brings worst-case cost up to `O(n\log n\cdot2^n)`. This code is strictly for small-input verification.

**Note:** the checker above assumes every interval satisfies `start<finish`. If inputs can have empty intervals, undefined timestamps, or `NaN`, validate inputs separately.

### 16.2. A Single Counterexample Disproves a Rule

Just one example:

~~~text
Denominations:  1, 3, 4
Amount:         6
Greedy:         4 + 1 + 1 = 3 coins
Optimal:        3 + 3     = 2 coins
~~~

suffices to refute “for **all** coin systems, picking the largest coin always minimizes coin count.” Conversely, testing millions of amounts for one system cannot prove optimality for **all** amounts without further proof.

### 16.3. Check Invariants at Every Step

Useful runtime invariant assertions for tests:

- After each scheduling choice, selected intervals remain non-overlapping.
- After each Kruskal edge addition, the edge set remains acyclic.
- In Dijkstra, finalized distances match true shortest distances under non-negative weights.
- In Huffman, the priority queue holds current node weights and total forest frequency sum stays constant across merges.
- In fractional knapsack, total taken weight never exceeds capacity and no item fraction exceeds 1.

Runtime invariant checks do not prove **optimality** alone, yet catch implementation bugs immediately rather than debugging only final outputs.

## 17. Choosing Greedy, Dynamic Programming, or Another Method?

| Situation | Structural Question | Typical Direction |
| --- | --- | --- |
| Safe local choice proved | Can an optimal solution be exchanged to include it? | **Greedy** |
| Optimum depends on competing branches | Are subproblems overlapping with a manageable finite state space? | **Dynamic programming** |
| Complex combinatorial constraints | Can provably suboptimal branches be pruned? | **Backtracking / branch-and-bound** |
| Large inputs, hard optimization | Is a near-optimal answer acceptable? | **Approximation / heuristic** |
| Special graph structure | Are there cuts, trees, paths, or topological order? | Specialized graph algorithm |
| Decisions made as inputs arrive | Is the future hidden or are choices irrevocable? | **Online algorithm** |

### 17.1. Dynamic Programming Is Not Strictly “Better” Than Greedy

When both are correct, greedy is typically simpler, uses less state, and optimizes more easily. Yet dynamic programming shines when a present decision requires comparing multiple future continuations.

For instance, **unweighted** interval scheduling has an `O(n log n)` greedy algorithm; **weighted** interval scheduling has an `O(n log n)` DP algorithm using sorting and binary search. Here both share the same asymptotic time order, yet their proof structures and computed optima differ.

### 17.2. Applicability Matters More Than Algorithm Names

Sorting and picking the first element does not automatically make code a “correct greedy algorithm.” If a proof holds only for non-negative weights, never run it unchecked on negative edges. If the goal is **maximum total score**, never cite a proof written for **maximum count**.

When specifications change, re-verify the local choice rather than reusing an old recipe by name.

## 18. Applied Exercises with Hints and Solutions

### Exercise 1. Interval Scheduling

**Prompt:** Given intervals `A=[0,4)`, `B=[1,2)`, `C=[2,3)`, `D=[3,5)`, `E=[5,6)`. Choose the maximum number of non-overlapping activities.

**Solution:** Sort by finish time: B, C, A, D, E. Greedy picks **B [1,2)**, **C [2,3)**, **D [3,5)**, **E [5,6)**, yielding **4 activities**. A is skipped because it overlaps earlier picks. Even though A starts earliest, picking A only leaves room for E, giving 2 activities.

### Exercise 2. Proving the First Choice

**Prompt:** In maximizing interval count, let `g` finish earliest and let `o` be the first interval of an optimal schedule. Why does replacing `o` with `g` preserve feasibility?

**Solution:** Because `f_g≤f_o`, every subsequent interval in the optimal schedule starts at or after `f_o`, and therefore also starts at or after `f_g`. Thus the schedule remains disjoint with the exact same count. This is the core exchange step.

### Exercise 3. Fractional Knapsack

**Prompt:** Two items `(w,v)=(4,20)` and `(6,24)`, knapsack capacity 7. Fractions allowed. How much does greedy take and what value does it get?

**Solution:** First item has density 5, second has 4. Take all of the first item: weight 4, value 20. Remaining capacity is 3, so take half of the second item: value 12. Total value **32**, weight 7.

### Exercise 4. 0/1 Knapsack

**Prompt:** Using the same two items from Exercise 3, if items cannot be split, is value-density greedy still always right?

**Solution:** In this specific case, taking the first item yields value 20 and the second doesn't fit; taking only the second yields value 24, **better**. Thus decreasing-density greedy **fails right here** at capacity 7.

### Exercise 5. Coin Change

**Prompt:** Denominations `{1,3,4}`, amount `6`. Explain why you cannot prove “pick the largest coin” via “the largest coin shrinks the remaining amount fastest.”

**Solution:** Shrinking the remaining amount **does not equate to** minimizing **final coin count**. Picking 4 leaves 2, needing two 1s; picking 3 leaves 3, needing one 3. Minimizing coin count depends on how the remainder decomposes.

### Exercise 6. Negative Edges and MST

**Prompt:** A connected undirected graph has several negative-weight edges. Can Kruskal still be used? Should negative edges be discarded?

**Solution:** Kruskal remains correct with negative weights because the cut property and exchange proof use only **weight comparisons**, not non-negativity. Never drop negative edges—they may belong to the optimal MST.

### Exercise 7. Negative Edges and Dijkstra

**Prompt:** In a directed graph with `s→a` weight 2, `s→b` weight 5, and `b→a` weight −4, why does settle-once Dijkstra fail?

**Solution:** `a` gets distance 2 and is finalized before `b` at distance 5, even though `s→b→a` totals 1. Premature finalization prevents revising `a`'s label when processing `b`. Non-negativity is essential to the safety proof.

### Exercise 8. Huffman Coding

**Prompt:** For frequencies `{2,3,7}`, compute the total weighted code length using Huffman.

**Solution:** Merge 2 and 3 into 5, then merge 5 and 7 into 12. Total merge cost is `5+12=17` bits. The code tree assigns length 1 bit to symbol 7 and length 2 bits to the other two: `7×1+2×2+3×2=17`.

### Exercise 9. Set Cover

**Prompt:** With `U={1,2,3,4,5,6}`, `A={1,2,3,4}`, `B={1,2,5}`, `C={3,4,6}`, how many sets does maximum-uncovered greedy pick compared to the optimum?

**Solution:** Picking A first (covers 4) forces picking both B and C to cover 5 and 6: **3 sets**. Picking B and C alone covers all of `U`: **2 sets**. Greedy is suboptimal here, despite its general approximation guarantee.

### Exercise 10. Is Feasibility Invariance Enough for Optimality?

**Prompt:** An algorithm chooses intervals while maintaining the invariant “selected intervals never overlap.” Is that enough to conclude the final schedule maximizes count?

**Solution:** No. That invariant only proves **feasibility**. You also need to prove the selection criterion is safe, e.g., via an exchange argument for **earliest finish time**.

### Exercise 11. Disproving via Small Counterexample

**Prompt:** Someone proposes picking the shortest-duration interval first, then discarding overlapping ones. Does that always maximize interval count?

**Hint:** Place one very short interval straddling the boundary between two **disjoint** intervals so it overlaps both.

**Solution:** Take `A=[0,2)`, `B=[2,4)`, and `C=[1.5,2.5)`. C has duration 1, shorter than A and B (each duration 2). Greedy picks C first, eliminating both A and B for count 1; picking A and B gives 2. Thus “shortest duration” is not a safe local criterion.

### Exercise 12. Changing the Objective

**Prompt:** In scheduling, if every activity has its own weight, can we reuse the “earliest finish” proof?

**Solution:** No, because exchanging intervals can **lower total weight** while keeping activity count equal. For example, A [1,3) weight 4 plus B [3,5) weight 4 totals 8, whereas C [1,5) weight 9 totals 9. Use dynamic programming with `OPT(i)=max(OPT(i−1),w_i+OPT(p(i)))`.

## 19. Greedy Proof Checklist Before Implementation

1. **Is the optimization problem clear?** Is the goal item count, total value, total cost, or distance?
2. **Is the feasible set precisely defined?** Are duplicates, fractions, overlaps, cycles, negative edges, or other constraints allowed?
3. **What criterion uniquely defines the greedy choice?** How are ties broken?
4. **Does feasibility hold after the choice?** Could any constraint be violated?
5. **Can you prove safety via an exchange argument?** How does an optimal solution transform, and is the objective preserved?
6. **Is there a “stays-ahead” quantity?** Does it compare corresponding objects at equal step counts?
7. **Is there optimal substructure after the choice?** Does the reduction preserve the objective and constraints?
8. **What invariant describes committed choices?** Does it hold initially, stay preserved, and imply optimality at completion?
9. **Why does the algorithm terminate?** Do candidates shrink or does a finite progress measure decrease?
10. **Have you tested small counterexamples for rival rules?** Earliest start, shortest duration, largest value, and highest ratio are not equivalent.
11. **Have boundary inputs been checked?** Empty, single element, ties, negatives, disconnected, unreachable, target 0?
12. **Is the guarantee optimality, approximation, or heuristic?** Are any required assumptions violated on real data?
13. **Where does the real complexity come from?** Usually sorting, heaps, DSU, or predicate checks—not just loop lines.
14. **Is the full input known upfront?** Online variants may demand completely different reasoning.
15. **Have you cross-checked against an exact solver on small cases?** Useful to catch bugs, not a substitute for general proof.

## 20. Connecting to Computational Thinking and System Design

Greedy algorithms illustrate broader themes across computer science:

- **Decomposition thinking:** separating the current decision from the remaining subproblem.
- **Logic and proof:** quantifying “for all valid inputs” instead of testing a few examples; using exchange, contradiction, and invariants.
- **Data structures:** sorting enables earliest-finish selection; heaps extract minimum-weight items; DSU detects cycles in Kruskal.
- **Complexity:** many greedy algorithms achieve `O(n log n)` or `O((V+E)\log V)` instead of enumerating all combinations.
- **Information representation:** symbol frequencies in Huffman determine prefix-code lengths and compressed size.
- **Operating systems and networks:** scheduling and routing often need fast decisions, yet offline optimality must be separated from online timing and partial-information constraints.
- **Databases:** local heuristics for query scheduling, resource allocation, or index choice can help, yet require measurement and constraint checks rather than blindly assuming global optimality.

**Most important takeaway:** greedy does not mean “pick whatever looks good right now and hope.” A trustworthy greedy design must identify **conditions making the local choice safe**, provide a **proof that a compatible optimal solution exists**, preserve **feasibility**, and handle the **remaining subproblem** properly. Whenever you cannot prove it, hunt for counterexamples and consider dynamic programming, approximation, or another approach suited to your system's goals.
