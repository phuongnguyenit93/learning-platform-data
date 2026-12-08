# Branch and Bound for the Traveling Salesperson Problem

The **Traveling Salesperson Problem (TSP)** asks for a tour of minimum total cost that starts at one city, visits **every other city exactly once**, and returns to the starting city. Viewing cities as vertices and routes as edges/arcs, this is the problem of finding a **minimum-weight Hamiltonian cycle**.

**Branch and bound (B&B)** solves this optimization problem by combining **systematic search** with **proofs that many branches cannot improve upon the best solution already found**. We build path segments one by one, keep an **upper bound** from a complete tour, and compute a **lower bound** over all ways to complete the current branch. Once the lower bound can no longer beat the upper bound, we discard the entire subtree **without enumerating all permutations**.

Three things to understand before coding:

1. **Solution constraints:** Start at a fixed vertex, visit every other vertex exactly once, and have an arc returning to the start vertex.
2. **Lower bound must be safe:** The estimated value must be **no larger than** the cost of any valid completion from the current state. A "quick estimate" bound that is too high can prune away the optimal solution.
3. **Restore state when backtracking:** After trying a next city, mark it visited, continue searching, and then **unmark** it before trying another branch.

This lesson distinguishes directed/asymmetric problems from undirected/symmetric ones; presents a lower bound based on **minimum outgoing arcs of each unvisited vertex**; uses a greedy tour as an **initial upper bound**; and verifies results with a runnable **Java 17+** program. Cases with **missing arcs, zero-cost arcs, greedy dead ends, no tour existing, one city, or zero cities** are all explicitly handled.

## 1. Problem Statement and Data Model

Given n cities numbered `0..n−1`. Define `cost[u][v]` as the direct cost from u to v; this can be distance, time, or monetary cost, as long as the model is consistent.

In this lesson, we use:

- A **directed matrix** `int[][] cost`; `cost[u][v] = cost[v][u]` is not required. Symmetric TSP is the special case where corresponding entries are equal.
- Actual arc costs are **non-negative integers**, including 0.
- The value **-1** represents **no arc** from u to v.
- Diagonal `cost[u][u] = -1` because self-loops are not used in a standard tour.
- The fixed starting city is city **0**; every solution begins and ends at 0.

For `n≥2`, a candidate tour must have the form:

```text
0 -> v1 -> v2 -> ... -> v(n-1) -> 0

{v1, v2, ..., v(n-1)} = {1, 2, ..., n-1}
each vi appears exactly once
every consecutive arc exists

Total cost =
    cost[0][v1]
  + cost[v1][v2]
  + ...
  + cost[v(n-1)][0]
```

Find the **minimum total cost**, and optionally return **an optimal tour**.

**Do not confuse with a Hamiltonian path:** A Hamiltonian path visits each vertex once and may end at any vertex. TSP here requires **returning to the start**, so a path through all n vertices lacking the return arc to 0 is **not a solution**.

### Conventions for Very Small Cases

For a consistent API, the program applies:

- **n=0:** Return cost 0, tour `[]`, treated as an empty solution by program convention with no arcs.
- **n=1:** Return cost 0, tour `[0,0]`, representing staying at the single city; no real self-loop required.
- **n≥2:** All cycle arcs must exist. If no Hamiltonian cycle exists, return cost **-1** and tour `[]`. Since all arc costs are non-negative, -1 never collides with a valid cost.

If an exam/application requires `n≥2` or a different convention for a single-vertex tour, adjust preconditions and base cases accordingly. Never assume one API's convention is the sole definition of TSP.

## 2. Complete Example of Symmetric TSP

Consider four cities with cost matrix:

| From / to | 0 | 1 | 2 | 3 |
| --- | ---: | ---: | ---: | ---: |
| **0** | – | 10 | 15 | 20 |
| **1** | 10 | – | 35 | 25 |
| **2** | 15 | 35 | – | 30 |
| **3** | 20 | 25 | 30 | – |

A valid tour:

```text
0 -> 1 -> 3 -> 2 -> 0

Cost = 10 + 25 + 30 + 15 = 80
```

The reverse tour `0->2->3->1->0` also costs 80 because the matrix is symmetric. Yet **not every visitation order is optimal**; for instance:

```text
0 -> 1 -> 2 -> 3 -> 0
Cost = 10 + 35 + 30 + 20 = 95
```

We want to prove no tour has cost below 80, without **enumerating all permutations** if branches can be pruned.

With n cities, fixing the start at 0 eliminates cycle notations differing only by starting rotation. Remaining orderings in a complete directed graph number `(n−1)!`. In symmetric TSP, opposite directions have equal cost, though the general B&B program below **does not automatically eliminate reverse-direction symmetry**.

## 3. How Does Branch and Bound Differ from Plain Backtracking?

**Backtracking** builds a solution step by step and immediately rejects choices that **violate hard constraints**. For example, never visit an already-visited city; never traverse a `-1` arc.

**Branch and bound** also discards a branch that **can still be completed validly** yet **cannot beat the cost** of an already-found solution. This is pruning by **objective value**, not merely validity.

For instance, we already have a complete tour costing 80. At the current state, if we prove every continuation costs **at least 85**, we discard that branch without listing all continuations. Conversely, if an unguaranteed heuristic merely guesses "probably costs 85," **never use that guess to discard branches** in a solver requiring exact optimality.

### Key Terminology

| Term | Meaning |
| --- | --- |
| **Incumbent** | Best complete tour found up to the current moment |
| **Upper bound (UB)** | Cost of the incumbent; since it is a valid tour, no smaller than the true optimum |
| **Lower bound (LB)** | Value proven **never to exceed** the cost of any completion from a state |
| **Branching** | Trying each unvisited city reachable by an arc from the last city |
| **Pruning** | Discarding a state/candidate when infeasible or when `LB≥UB` |
| **Undo** | Unmarking visited after trying a branch so it does not affect sibling branches |
| **Best-first / depth-first** | Two search-tree traversal orders; this lesson uses DFS trying cheap arcs first |

**Watch the inequality direction:** For **minimization**, prune when **`LB ≥ UB`**. If the problem were **maximization**, bound meanings and comparisons would flip accordingly. Never copy the condition above blindly to maximization.

## 4. TSP Search State

Each node of the search tree is described by:

- `last`: last city in the current path.
- `visited[v]`: whether city v has been visited yet.
- `depth`: number of cities placed in the path so far (including 0).
- `path[0..depth−1]`: corresponding visit order.
- `spent`: sum of costs of traversed arcs.
- `best`: cost of the best complete tour found.
- `bestPath`: complete tour achieving `best`, if one exists yet.

Initially:

```text
last = 0
visited[0] = true
visited[1..n-1] = false
depth = 1
path[0] = 0
spent = 0
best = +infinity if no complete tour exists yet
```

One step from `last` to vertex `v`:

```text
Conditions:
    not visited[v]
    cost[last][v] >= 0

Actions:
    visited[v] = true
    path[depth] = v
    spent' = spent + cost[last][v]

Recurse:
    SEARCH(v, depth+1, spent')

Undo:
    visited[v] = false
```

**Do not return to 0 before visiting all cities.** Because 0 is marked visited at the start, the loop selecting the next city checks only `1..n−1`. Only once `depth=n` do we check the **cycle-closing arc `last->0`**.

### When All n Cities Have Been Visited

If `depth=n`:

- Arc `last->0` exists: valid tour of cost `spent+cost[last][0]`; if **strictly less than `best`**, update incumbent and copy `path` with `0` appended at the end.
- No arc `last->0`: current path is only a **Hamiltonian path**, not a cycle; discard.
- No tour found by the end of search: TSP on a graph with missing arcs can be **infeasible (no solution)**.

Assign `bestPath` only when there truly is **a valid complete cycle**. A small lower bound never proves a cycle exists.

## 5. Initial Upper Bound: Nearest-Neighbor Greedy

If starting with `best=+infinity`, early pruning by value is minimal. A useful trick is finding **a valid tour first**, even if suboptimal, as an **upper bound**.

**Nearest-neighbor** heuristic:

1. Start at 0.
2. While unvisited cities remain, choose an unvisited city `v` such that the arc from `last` to `v` has **minimum cost**.
3. On cost ties, pick the **smallest index** for deterministic output.
4. If no arc exists to any unvisited city, the heuristic **fails**.
5. After visiting all cities, accept only if an arc exists from `last` back to 0.

If a tour is built, set `best=greedyCost` and `bestPath=greedyPath`.

### Nearest-Neighbor Does NOT Prove Optimality

The following directed TSP shows greedy can be suboptimal:

```text
Matrix (- means no self-loop / no arc):

     0  1  2  3
0:   -  1  5  9
1:   8  -  2  1
2:   3  8  -  1
3:   2  6  6  -
```

Greedy from 0 picks 1 (cost 1), then 3 (1), then 2 (6), finally returning to 0 (3):

```text
0 -> 1 -> 3 -> 2 -> 0
Greedy cost = 1 + 1 + 6 + 3 = 11
```

Yet the tour:

```text
0 -> 1 -> 2 -> 3 -> 0
Cost = 1 + 2 + 1 + 2 = 6
```

is optimal. Thus **greedy=11 is only an upper bound**, never a final conclusion.

### Greedy Can Fail Even When TSP Has a Solution

With a sparse matrix:

```text
     0  1  2  3
0:   -  1  2  -
1:   -  -  1  2
2:   -  1  -  -
3:   2  -  1  -
```

Greedy walks `0->1->2`, then **has no arc from 2 to 3**; it fails. Yet a Hamiltonian cycle exists:

```text
0 -> 2 -> 1 -> 3 -> 0
Cost = 2 + 1 + 2 + 2 = 7
```

Therefore if greedy fails, **never conclude TSP has no solution**. Simply keep `best=+infinity` and let branch-and-bound search; another branch can still succeed.

## 6. Designing a Safe Lower Bound for Directed TSP

We need to estimate the completion cost of a partial path so that it is **no larger than** the actual completion cost.

Suppose:

- `last` is the last visited city.
- `U` is the **unvisited city set**, excluding start city 0.
- `spent` is the cost traversed so far.
- All arc costs are **non-negative**; `-1` means no arc.

### 6.1. Case Not All Visited Yet: U Non-Empty

In any complete Hamiltonian cycle completing the current state:

1. `last` must exit to **some city in U**.
2. Each city `u∈U` must have **one outgoing arc**, leading to another unvisited city or back to 0; it cannot go to an already-visited city.
3. Those arcs, plus the already-traversed arcs, form the complete tour.

Define:

```text
A(last,U) =
    min cost[last][v]
    over v ∈ U where arc last -> v exists

B(u,U) =
    min(
        cost[u][0] if arc u -> 0 exists,
        cost[u][v] over v ∈ U, v != u, where arc u -> v exists
    )

LB(state) =
    spent + A(last,U) + SUM_{u∈U} B(u,U)
```

If no valid arc exists to compute `A` or any `B(u,U)`, set `LB=+infinity`: the state **cannot be completed** under those necessary conditions.

Why are outgoing candidate sets restricted this way?

- The arc leaving `last` must go to an **unvisited** vertex, since cities remain to visit and we cannot return to 0 early.
- Each unvisited `u`, when its turn comes to leave `u`, can only go to **another city unvisited at that time** or back to 0 at the very end. The candidate set `(U\{u})∪{0}` is a **superset of** the actual allowed future outgoing arcs.
- Dropping constraints like **each vertex receives only one incoming arc** weakens the bound, yet **never makes the bound too high**.

### 6.2. Proving LB Never Exceeds Any Completion's Cost

Consider **any valid complete tour** from the current state.

- That tour has an arc leaving `last` to some `v∈U`. By definition of min, `A(last,U)≤cost[last][v]`.
- For each `u∈U`, that tour uses one arc leaving `u` to another vertex in `U` or back to 0. By definition of min, `B(u,U)≤cost of the arc leaving u in that tour`.
- Summing these inequalities over **outgoing arcs from distinct vertices** plus `spent` yields:

```text
LB(state) <= total cost of the complete tour.
```

Since this holds for **every** valid complete tour, LB is an **admissible lower bound** for that search subtree.

**Warning:** The minimum-cost arcs chosen in computing LB can form disconnected small cycles (*subtours*) or place two incoming arcs on one vertex. **They do not need to form a valid tour.** That does not make LB wrong; it only makes LB **lower** than the true answer and prunes fewer branches. Branch-and-bound requires bounds **not to overestimate minimum cost**, not to construct a valid solution by themselves.

### 6.3. Case All Visited: U Empty

When no unvisited cities remain, only the return arc to 0 remains:

```text
LB = spent + cost[last][0], if arc last -> 0 exists
LB = +infinity, if no such arc exists
```

The Java program handles this state directly at the **recursion leaf**, without calling the bound function meant for non-empty `U`.

### 6.4. Why Are Non-Negative Costs Helpful?

Since every arc has cost `≥0`, if at a partial state we already have:

```text
spent >= best
```

then every completion will have total cost `≥spent≥best`. We can prune immediately without computing LB.

If negative edges were allowed, this would **no longer hold**: a later negative arc could lower total cost. Lower bounds based on outgoing arcs can still be crafted carefully for negative weights, yet this program **deliberately rejects negative weights**, reserving `-1` as the missing-arc sentinel.

## 7. Step-by-Step Lower Bound Calculation Example

Reusing the directed matrix from Section 5:

```text
     0  1  2  3
0:   -  1  5  9
1:   8  -  2  1
2:   3  8  -  1
3:   2  6  6  -
```

Initially `last=0`, `U={1,2,3}`, `spent=0`.

**Arc leaving `last=0` to `U`:**

```text
A(0,U) = min(1,5,9) = 1
```

**Each city in `U` needs at least one outgoing arc:**

```text
B(1,U) = min(
    cost[1][0]=8,
    cost[1][2]=2,
    cost[1][3]=1
) = 1

B(2,U) = min(
    cost[2][0]=3,
    cost[2][1]=8,
    cost[2][3]=1
) = 1

B(3,U) = min(
    cost[3][0]=2,
    cost[3][1]=6,
    cost[3][2]=6
) = 2
```

Therefore:

```text
LB(root) = spent + A + B1 + B2 + B3
         = 0 + 1 + 1 + 1 + 2
         = 5
```

We know **no tour is cheaper than 5**. This bound does not prove a tour of cost 5 exists; the actual optimum is 6.

### After Choosing 0->1

```text
path = [0,1], last=1, U={2,3}, spent=1

A(1,U) = min(cost[1][2]=2, cost[1][3]=1) = 1

B(2,U) = min(cost[2][0]=3, cost[2][3]=1) = 1
B(3,U) = min(cost[3][0]=2, cost[3][2]=6) = 2

LB = 1 + 1 + 1 + 2 = 5
```

This branch must still be explored when `best=11` from greedy, since `LB=5 < 11`. Another branch from this state finds:

```text
0 -> 1 -> 2 -> 3 -> 0
Total = 1+2+1+2 = 6
```

Then `best` drops from 11 to 6. From here on, any state with `LB≥6` can be pruned if only **one** optimal tour is needed.

### Why Can We Prune When LB Equals `best`?

Suppose a valid tour of cost 6 already exists and a new branch has `LB=6`. That branch might contain a tour of cost 6, yet **cannot contain a tour cheaper than 6**. If the goal is **the optimal value and one solution**, there is no need to visit that branch: the incumbent is already just as good. If you want to **list all optimal tours** or apply a secondary criterion such as lexicographically smallest tour, you cannot prune tied branches this way.

## 8. Stating Exact Pruning Rules

With `best` being the cost of a **verified valid** tour, safe pruning conditions include:

1. **Missing edge:** Never traverse `cost[last][next] = -1`.
2. **Already visited:** Never pick an already-visited city; never return to 0 before all n cities are visited.
3. **Cannot continue:** Lower bound returns `+∞` because a city that must be exited has no valid arc.
4. **Lower bound can no longer beat best:** `LB(state) >= best`.
5. **Current cost already too high:** `spent >= best`, safe because arc costs are non-negative.

**Important:** Never compare LB against a **greedy cost that failed to form a complete tour**. If greedy hits a dead end or cannot return to 0, it is **not a valid upper bound**. Use it only when a valid Hamiltonian cycle was completed.

### Branch-and-Bound Never Skips Tour Validity

The LB function can return a small number even when no complete tour exists. That merely causes extra search; ultimately DFS still verifies every chosen arc and the final return arc to 0. Conversely, a bound computed with overly strong assumptions can overestimate cost and drop the optimal solution. Therefore **LB safety matters more than heuristic "strength."**

## 9. Complete Pseudocode of DFS Branch-and-Bound

```text
BEST = +infinity
BEST_TOUR = none

greedyTour = NEAREST_NEIGHBOR_FROM_0()
if greedyTour is a complete Hamiltonian cycle:
    BEST = cost(greedyTour)
    BEST_TOUR = greedyTour

visited[0] = true
path[0] = 0

SEARCH(last, depth, spent):
    if depth == n:
        if edge(last,0) exists:
            total = spent + cost[last][0]
            if total < BEST:
                BEST = total
                BEST_TOUR = path followed by 0
        return

    LB = LOWER_BOUND(last, visited, spent)
    if LB == +infinity or LB >= BEST:
        return

    for each unvisited city v with edge(last,v):
        // Try cheaper arcs first to improve BEST sooner.
        newCost = spent + cost[last][v]
        if newCost >= BEST:
            continue              // valid only because cost >= 0

        visited[v] = true
        path[depth] = v
        SEARCH(v, depth + 1, newCost)
        visited[v] = false          // undo

SEARCH(0, 1, 0)
```

`LOWER_BOUND` here uses the exact min-outgoing-arc formula of Section 6, not simply the shortest edge in the entire graph as the full bound.

In the code, candidate trial order is sorted by ascending arc cost; on equal cost, cities with **smaller index** come first. This is a **branch-ordering** heuristic, not a branch-pruning rule; it can increase the chance of finding a strong incumbent early, without guaranteeing optimality on its own.

### Backtracking State Invariants

Before every `SEARCH` call:

- `path[0] = 0`.
- `path[0..depth−1]` consists of **`depth` distinct cities**.
- `visited[v]=true` holds for exactly the cities in the selected path prefix, and no others.
- Every consecutive arc in `path` exists.
- `spent` equals the exact sum of costs of arcs in `path`.
- `best=+infinity` if no valid tour exists yet, or equals the cost of a valid tour stored in `bestTour`.

Assignment/recursion/undo preserves the invariant. `best` updates only at leaves with a **valid return arc to 0** or from a verified greedy tour.

## 10. Proving Correctness of the Algorithm

### 10.1. Validity of Every Accepted Tour

A path extends only by an unvisited city with a real arc. After n levels, it contains 0 and every other city **exactly once**. If an arc back to 0 exists, it is a valid Hamiltonian cycle; the program computes total cost accurately by summing traversed arcs and the return arc.

Greedy is also accepted only if it visits all cities and returns to 0. Thus stored `bestTour` is always **an actually valid tour**.

### 10.2. Every Tour Can Be Represented as a Branch

Fix any valid tour:

```text
0 -> v1 -> v2 -> ... -> v(n-1) -> 0
```

Without bound pruning, at the first level DFS can pick `v1`, at the next level `v2`, and so on. Each `vi` is unvisited before its turn, and all arcs of the tour exist. Since the algorithm tries every valid continuing candidate, this tour is represented by a path in the search tree.

### 10.3. Only Branches Incapable of Improving the Incumbent Are Pruned

If pruned because a required arc is missing, the branch has no completion. If pruned because `LB≥best`, by the proof in Section 6 every completion has total cost `≥LB≥best`. Since `best` is the **cost of a valid tour**, any pruned tour is **no better than** the already-known tour.

If pruned because `spent≥best`, total remaining cost is non-negative, so every completion costs `≥spent≥best`. No opportunity to find a cheaper tour is lost.

Hence no branch containing a tour **improving `best`** is wrongly discarded.

### 10.4. Optimality and Termination

If an optimal tour `T*` exists, the algorithm either reaches it and updates `best`, or prunes the branch containing it when an incumbent costing **no more than `T*`** already exists. By definition of optimality, that incumbent must share the optimal cost. Thus the final result is optimal.

If no Hamiltonian cycle exists, greedy fails to build an incumbent, and DFS cannot update `best` at any leaf. It returns "no solution."

Each step down the recursion tree marks one more unvisited city; `depth` strictly increases up to n. Each level tries finitely many cities, so the algorithm terminates.

**The proof does not rely on B&B luckily finding a good branch.** Even if greedy is very poor or finds no tour, safe pruning conditions suffice to preserve correctness. Greedy and edge trial order affect only **the number of branches examined**, not the final optimum.

## 11. Time and Memory Complexity

### Brute Force

Fixing start 0 leaves up to `(n−1)!` visitation orders of the remaining cities in a complete directed graph. Checking each tour takes `O(n)` if summing all costs from scratch, so brute force takes around **O(n·(n−1)!)** time when inspecting each permutation once and computing final cost.

### Branch and Bound

In the worst case, B&B may still visit a huge number of partial paths. A lower bound **does not guarantee** pruning enough branches to achieve polynomial time.

In the code of Section 13:

- Precomputing cheapest-first candidate lists per vertex: `O(n² log n)` time, `O(n²)` memory.
- Greedy tour search: `O(n²)` time with matrix or sorted lists; does not guarantee a tour exists.
- Each simple LB computation scans unvisited cities and outgoing arc candidates, taking **O(n²)** time.
- Worst-case DFS states do not exceed factorial order over partial permutations of `n−1` cities.
- A safe general time upper bound is **O(n²·n!)** counting LB and selection work across all states. Actual runtime depends on pruning strength and incumbent quality.

**Memory:** Cost matrix `O(n²)`, candidate order table `O(n²)`, `visited`/`path`/`bestTour` `O(n)`, max recursion depth n. Total memory **O(n²)**, excluding JVM/Java object overhead.

### Why Shouldn't You Claim "B&B Is Always Fast"?

A very weak LB (e.g., using only current spent cost) may fail to eliminate many branches before exploring almost all tours. A tighter LB reduces branches, yet computing LB can consume more CPU. B&B is a strategy for **exploiting structure and cost bounds**, not a guarantee of solving large TSPs in polynomial time.

**General optimal TSP is NP-hard**, and its decision variant "is there a Hamiltonian tour of cost ≤B?" is NP-complete in the standard model. Problem hardness is why exact algorithms can grow very rapidly with n.

## 12. Comparison with Other TSP Methods

| Method | Typical complexity | Result guarantee |
| --- | --- | --- |
| Brute force all permutations | `O(n·(n−1)!)` | Optimal if all valid tours are checked |
| **Branch and bound** | Still potentially factorial; prunes via LB and UB | **Exact optimum** if LB admissible and search/pruning valid |
| Held–Karp subset DP | `O(n²·2ⁿ)` time, `O(n·2ⁿ)` memory | **Exact optimum** with complete states and transitions |
| Nearest-neighbor greedy | `O(n²)` on standard matrix | Feasible tour if found, **no optimality guarantee** |
| 2-opt / local search | Depends on passes and pair selection | Heuristic improvement, can get stuck in local optima |

**Held–Karp** is usually formulated as:

```text
dp[S][v] =
    minimum cost starting from 0,
    visiting exactly the cities in S,
    and ending at v.

dp[S∪{u}][u] =
    min(dp[S∪{u}][u],
        dp[S][v] + cost[v][u])

Result:
    min_v(dp[ALL][v] + cost[v][0])
```

Missing arcs must be excluded, 0 must only be start and end, and the closing arc back to 0 must be checked. Unlike B&B, Held–Karp **merges** paths sharing the same visited set and last vertex into one state; in return it uses subset-exponential memory, often very large.

### Symmetric TSP Can Use Stronger Bounds

For **undirected, symmetric, non-negative-weight** graphs, LB can be built from:

- **Minimum spanning tree (MST)** over unvisited cities, plus required connections from both ends of the current path;
- **1-tree** (*one-tree relaxation*) bounds and Lagrangian multiplier optimization;
- Vertex-degree relaxations and in/out arc constraints;
- A good tour from nearest-neighbor, 2-opt, or another heuristic as UB.

These bounds are often tighter or used in large-scale solvers, yet require corresponding proofs and careful handling of special cases. **Never blindly take an MST on an asymmetric directed matrix** and treat it as a safe bound for directed TSP: spanning tree objects and two-way costs no longer match.

### Directed TSP and the Assignment Problem

For directed TSP, a relaxation can select arcs so each city has **one incoming and one outgoing arc** without forbidding subtours; this is the **assignment relaxation**. The optimal cost of the subtour-relaxed problem is a potential lower bound, because every Hamiltonian tour is a special valid assignment.

The min-outgoing-arc bound in the Java code **does not even require distinct incoming arcs**, so it is typically weaker than the assignment relaxation, yet easier to explain and prove correct.

## 13. Complete Java 17+ Program

The program implements:

1. **Input validation:** Square matrix; diagonal entries `-1`; off-diagonal entries only `-1` or non-negative integer weights. Supports **directed and sparse graphs**.
2. **Initial greedy:** Nearest neighbor, trying lowest-cost arcs first, breaking ties by city index.
3. **Admissible LB:** Min outgoing arc from `last` to unvisited set plus min outgoing arc from each unvisited vertex to another unvisited vertex or city 0.
4. **DFS branch-and-bound:** Tries next cities in ascending arc-weight order; prunes when `LB≥best`, incomplete/impossible, or current cost already `≥best`.
5. **Save optimal tour:** When a better tour is found, copies `path` and appends 0.
6. **Statistics:** `expanded` counts entries into the DFS procedure; `pruned` counts branches/attempts discarded by bound, non-improving cost, or missing return arc to 0 at a leaf. Both depend on trial order and heuristics.

To prevent `int` overflow when summing many arcs, total costs and bounds use **`long`**, while arc weights are **non-negative `int`**. With `int` `n` and every arc at most `Integer.MAX_VALUE`, the max sum of `n` arcs still fits mathematically in `long` whenever an `n×n` matrix can be allocated. The code uses `Math.addExact` so overflow is never ignored if the input model changes later.

Save as **`TspBranchAndBoundDemo.java`**:

```java
import java.util.Arrays;
import java.util.Objects;

public class TspBranchAndBoundDemo {
    record Result(long greedyCost,
                  long optimum,
                  int[] tour,
                  long expanded,
                  long pruned) {}

    private record Tour(long cost, int[] path) {}

    private static final class Search {
        private static final long INF = Long.MAX_VALUE;

        private final int[][] distance;
        private final int[][] order;
        private final int n;
        private final boolean[] visited;
        private final int[] path;

        private long best = INF;
        private int[] bestPath = new int[0];
        private long expanded = 0;
        private long pruned = 0;

        Search(int[][] distance) {
            this.distance = distance;
            n = distance.length;
            visited = new boolean[n];
            path = new int[n + 1];
            order = buildOrder(distance);
        }

        // For each row, sort destination cities 1..n-1
        // by ascending arc cost, tie-breaking by index.
        private static int[][] buildOrder(int[][] d) {
            int n = d.length;
            int[][] sorted = new int[n][Math.max(0, n - 1)];

            for (int from = 0; from < n; from++) {
                final int row = from;
                Integer[] ids = new Integer[n - 1];

                for (int v = 1; v < n; v++) {
                    ids[v - 1] = v;
                }
                Arrays.sort(ids, (a, b) -> {
                    long wa = d[row][a] < 0
                            ? Long.MAX_VALUE : d[row][a];
                    long wb = d[row][b] < 0
                            ? Long.MAX_VALUE : d[row][b];
                    int byCost = Long.compare(wa, wb);
                    return byCost != 0
                            ? byCost : Integer.compare(a, b);
                });

                for (int t = 0; t < ids.length; t++) {
                    sorted[from][t] = ids[t];
                }
            }
            return sorted;
        }

        // Heuristic produces an UPPER BOUND only if it forms a full cycle.
        private Tour nearestNeighbor() {
            boolean[] seen = new boolean[n];
            int[] candidatePath = new int[n + 1];
            seen[0] = true;
            candidatePath[0] = 0;

            int last = 0;
            long spent = 0;

            for (int depth = 1; depth < n; depth++) {
                int next = -1;
                for (int city : order[last]) {
                    if (!seen[city]
                            && distance[last][city] >= 0) {
                        next = city;
                        break;
                    }
                }
                if (next == -1) {
                    return new Tour(-1, new int[0]);
                }

                spent = Math.addExact(
                        spent, distance[last][next]);
                seen[next] = true;
                candidatePath[depth] = next;
                last = next;
            }

            if (distance[last][0] < 0) {
                return new Tour(-1, new int[0]);
            }
            spent = Math.addExact(spent, distance[last][0]);
            candidatePath[n] = 0;
            return new Tour(spent, candidatePath);
        }

        // Non-empty U: spent + min(last->U)
        // + sum_{u in U} min(u->(U\{u} or 0)).
        private long lowerBound(int last, long spent) {
            long leaveLast = INF;
            for (int v = 1; v < n; v++) {
                if (!visited[v] && distance[last][v] >= 0) {
                    leaveLast = Math.min(
                            leaveLast, distance[last][v]);
                }
            }
            if (leaveLast == INF) {
                return INF;
            }

            long bound = Math.addExact(spent, leaveLast);

            for (int u = 1; u < n; u++) {
                if (visited[u]) {
                    continue;
                }
                long leaveU = distance[u][0] >= 0
                        ? distance[u][0] : INF;

                for (int v = 1; v < n; v++) {
                    if (v != u && !visited[v]
                            && distance[u][v] >= 0) {
                        leaveU = Math.min(
                                leaveU, distance[u][v]);
                    }
                }

                if (leaveU == INF) {
                    return INF;
                }
                bound = Math.addExact(bound, leaveU);
            }
            return bound;
        }

        private void dfs(int last, int depth, long spent) {
            expanded++;

            // All cities visited: check closing arc.
            if (depth == n) {
                if (distance[last][0] < 0) {
                    pruned++;
                    return;
                }

                long total = Math.addExact(
                        spent, distance[last][0]);

                if (total < best) {
                    best = total;
                    bestPath = Arrays.copyOf(path, n + 1);
                    bestPath[n] = 0;
                }
                return;
            }

            long bound = lowerBound(last, spent);
            if (bound == INF || bound >= best) {
                pruned++;
                return;
            }

            for (int next : order[last]) {
                if (visited[next]
                        || distance[last][next] < 0) {
                    continue;
                }

                long nextCost = Math.addExact(
                        spent, distance[last][next]);

                // Valid because all arc costs are non-negative.
                if (nextCost >= best) {
                    pruned++;
                    continue;
                }

                visited[next] = true;
                path[depth] = next;
                dfs(next, depth + 1, nextCost);
                visited[next] = false; // undo
            }
        }

        Result run() {
            if (n == 0) {
                return new Result(0, 0, new int[0], 0, 0);
            }
            if (n == 1) {
                return new Result(0, 0,
                        new int[]{0, 0}, 1, 0);
            }

            Tour greedy = nearestNeighbor();
            if (greedy.cost() >= 0) {
                best = greedy.cost();
                bestPath = greedy.path().clone();
            }

            visited[0] = true;
            path[0] = 0;
            dfs(0, 1, 0L);

            return new Result(
                    greedy.cost(),
                    best == INF ? -1 : best,
                    best == INF ? new int[0] : bestPath,
                    expanded, pruned);
        }
    }

    static Result solve(int[][] matrix) {
        Objects.requireNonNull(
                matrix, "matrix must not be null");
        int n = matrix.length;

        for (int i = 0; i < n; i++) {
            Objects.requireNonNull(
                    matrix[i], "matrix row must not be null");
            if (matrix[i].length != n) {
                throw new IllegalArgumentException(
                        "matrix must be square");
            }
            for (int j = 0; j < n; j++) {
                int weight = matrix[i][j];
                if (i == j && weight != -1) {
                    throw new IllegalArgumentException(
                            "diagonal must be -1");
                }
                if (i != j && weight < -1) {
                    throw new IllegalArgumentException(
                            "weights must be nonnegative or -1");
                }
            }
        }

        return new Search(matrix).run();
    }

    private static String costText(long cost) {
        return cost < 0 ? "none" : Long.toString(cost);
    }

    static void show(String label, int[][] matrix) {
        Result result = solve(matrix);
        System.out.println(label
                + ": greedy=" + costText(result.greedyCost())
                + ", optimum=" + costText(result.optimum())
                + ", tour=" + Arrays.toString(result.tour())
                + ", expanded=" + result.expanded()
                + ", pruned=" + result.pruned());
    }

    public static void main(String[] args) {
        show("Symmetric 4", new int[][]{
                {-1, 10, 15, 20},
                {10, -1, 35, 25},
                {15, 35, -1, 30},
                {20, 25, 30, -1}
        });

        show("Directed trap", new int[][]{
                {-1, 1, 5, 9},
                {8, -1, 2, 1},
                {3, 8, -1, 1},
                {2, 6, 6, -1}
        });

        show("Greedy dead end", new int[][]{
                {-1, 1, 2, -1},
                {-1, -1, 1, 2},
                {-1, 1, -1, -1},
                {2, -1, 1, -1}
        });

        show("Sparse impossible", new int[][]{
                {-1, 2, -1},
                {-1, -1, 2},
                {-1, 1, -1}
        });

        show("Zero costs", new int[][]{
                {-1, 0, 5},
                {4, -1, 0},
                {0, 3, -1}
        });

        show("All ones", new int[][]{
                {-1, 1, 1, 1},
                {1, -1, 1, 1},
                {1, 1, -1, 1},
                {1, 1, 1, -1}
        });

        show("Two cities", new int[][]{
                {-1, 3},
                {7, -1}
        });

        show("One city", new int[][]{{-1}});
        show("Empty", new int[0][0]);

        try {
            solve(new int[][]{
                    {-1, 3}, {1}
            });
        } catch (IllegalArgumentException ex) {
            System.out.println("Bad shape: " + ex.getMessage());
        }

        try {
            solve(new int[][]{
                    {0, 2}, {2, -1}
            });
        } catch (IllegalArgumentException ex) {
            System.out.println("Bad diagonal: " + ex.getMessage());
        }

        try {
            solve(new int[][]{
                    {-1, -2}, {2, -1}
            });
        } catch (IllegalArgumentException ex) {
            System.out.println("Bad weight: " + ex.getMessage());
        }
    }
}
```

Compile and run with **JDK 17+**:

```bash
javac TspBranchAndBoundDemo.java
java TspBranchAndBoundDemo
```

**Exact stdout:**

```text
Symmetric 4: greedy=80, optimum=80, tour=[0, 1, 3, 2, 0], expanded=10, pruned=6
Directed trap: greedy=11, optimum=6, tour=[0, 1, 2, 3, 0], expanded=6, pruned=3
Greedy dead end: greedy=none, optimum=7, tour=[0, 2, 1, 3, 0], expanded=5, pruned=1
Sparse impossible: greedy=none, optimum=none, tour=[], expanded=2, pruned=1
Zero costs: greedy=0, optimum=0, tour=[0, 1, 2, 0], expanded=1, pruned=1
All ones: greedy=4, optimum=4, tour=[0, 1, 2, 3, 0], expanded=1, pruned=1
Two cities: greedy=10, optimum=10, tour=[0, 1, 0], expanded=1, pruned=1
One city: greedy=0, optimum=0, tour=[0, 0], expanded=1, pruned=0
Empty: greedy=0, optimum=0, tour=[], expanded=0, pruned=0
Bad shape: matrix must be square
Bad diagonal: diagonal must be -1
Bad weight: weights must be nonnegative or -1
```

### Why Do Some Tests Expand Only One State?

In **Zero costs**, greedy immediately finds a cycle of cost 0. All arc costs are non-negative, so **no cycle can be cheaper than 0**. The root's lower bound is also 0, satisfying `LB≥best`, so DFS prunes right at the root while retaining greedy's valid tour.

In **All ones** and **Two cities**, greedy already found a tour matching the root lower bound. When the lower bound equals the incumbent, B&B can conclude no branch can improve the incumbent without expanding down to leaves; this is **not a bug**.

### Cases Where Greedy Fails

**Greedy dead end** yields `greedy=none`, yet B&B still finds a tour of cost 7. This confirms the code uses greedy **only if it closes a cycle**, and a greedy dead end never causes the main algorithm to falsely report "no solution."

**Sparse impossible** lacks the arcs required to complete any tour. The algorithm does not invent an arbitrary cost; it returns `optimum=none` and an empty tour array.

### Why Are Both Cases `n=0` and `n=1` Needed?

If `n=1` ran the return-to-0 check against the `-1` diagonal, the algorithm would think a self-loop was missing and return no solution. By convention, one city has a "stay in place" tour of cost 0; `n=0` also has an empty solution by API convention. For `n≥2`, the cycle-closing arc requirement applies strictly.

### Counters Are Not Theoretical Complexity

`expanded`/`pruned` only measure **one run under a specific trial order**. Changing tie-breaking, arc trial order, greedy upper bound, or LB formula can change node counts without changing optimal cost. Never conclude from a test with `expanded=1` that TSP is easy in general.

## 14. Code Correctness Checks and Implementation Risks

### 14.1. Preserving the Input Matrix

The code never mutates `matrix`; it builds a separate per-city table ordered by arc cost. In DFS, only internal `visited` and `path` arrays change.

After each branch:

```java
visited[next] = true;
path[depth] = next;
dfs(next, depth + 1, nextCost);
visited[next] = false;
```

`path[depth]` does not need resetting to 0 because `depth` defines the active prefix and it will be overwritten on another branch. **However, `visited[next]` must return to false**; forgetting it causes later branches to see the city as already visited and miss optimal tours.

### 14.2. Copying the Tour When a Better Solution Is Found

When a better tour is found, you must **copy** `path`. Simply setting `bestPath=path` lets later backtracking overwrite the same array, leaving `bestCost` right while returning an **inconsistent** path.

The code uses:

```java
bestPath = Arrays.copyOf(path, n + 1);
bestPath[n] = 0;
```

Greedy is also cloned when initializing the incumbent. Thus results remain intact as DFS continues exploring other branches.

### 14.3. Early Pruning by `spent` When Weights Are Non-Negative

On each new arc:

```java
if (nextCost >= best) {
    pruned++;
    continue;
}
```

This condition is valid for **minimization** when all remaining arcs have cost `≥0`. If negative costs were allowed, a complete tour could become cheaper than `nextCost` after adding negative arcs, making this pruning wrong. The program validates no off-diagonal entry is below `-1`.

### 14.4. Avoiding Confusion Between `-1` and Valid Negative Numbers

On sparse graphs, `-1` represents **no route**. If a real application allows negative costs, never try to use `-1` simultaneously as both a negative weight and a sentinel; switch edge existence to a separate boolean or a record with an `exists` field, then re-prove pruning conditions.

### 14.5. Never Corrupting Paths on Asymmetric Graphs

Never silently replace `cost[u][v]` with `cost[v][u]`. In directed TSP, `0->1` can be very cheap while `1->0` is very expensive or nonexistent. Tour cost must strictly follow **the direction of each arc**.

The program implements **a solver supporting directed graphs**; when a matrix happens to be symmetric, it solves undirected TSP with the same weights accurately.

### 14.6. Greedy Upper Bound Is Not a Lower Bound

If greedy finds a tour costing 11, it proves **optimum `≤11`**, not **optimum `≥11`**. Only an admissible lower bound justifies saying "every tour in the branch costs at least LB." Flipping the inequality breaks all pruning logic.

### 14.7. Missing Arc vs. Zero-Cost Arc

`cost[u][v]=-1`: unusable.  
`cost[u][v]=0`: real arc with cost 0.

Writing `cost[u][v] > 0` to check arc existence wrongly discards zero-cost routes and can return "no solution" or a suboptimal cost.

## 15. Common Mistakes

1. **Not returning to the starting city.** A Hamiltonian path visiting n cities may lack the cycle-closing arc.
2. **Unnecessarily starting search from every city.** Fixing city 0 eliminates rotational duplicates of ordered cycles.
3. **Forgetting `visited[0]=true`.** Can return to 0 prematurely and revisit cities.
4. **Allowing a city to be visited twice.** Violates Hamiltonian tour rules.
5. **Not restoring `visited` after failed DFS.** Contaminates sibling branches.
6. **Setting `bestPath` as a reference to the mutating `path`.** Final tour can be corrupted despite right cost.
7. **Updating incumbent from an unclosed path.** An invalid upper bound can prune away optimal solutions.
8. **Treating greedy as an optimality proof.** Greedy can give 11 while the optimum is 6.
9. **Greedy hitting a dead end and returning no solution.** A tour may exist in another visitation order.
10. **Pruning based on an estimate unproven to be an LB.** An overestimate can lose the optimal solution.
11. **Confusing `LB≥UB` with `LB≤UB`.** In minimization, prune only when LB can no longer beat UB.
12. **Using the global minimum edge and adding the wrong number of arcs.** Must count exact remaining arcs; if wanting a simple bound, pick a provable formula.
13. **Double-counting already-traversed cost.** LB here is `spent` plus minimum **untraversed** arcs, never re-adding prefix arcs.
14. **Including the return arc to 0 too early.** While unvisited cities remain, returning to 0 is forbidden.
15. **Forgetting the return arc to 0 at leaves.** Produces an artificially low answer that is not a closed cycle.
16. **Omitting `n=0` or `n=1`.** Special-case conventions should be documented explicitly.
17. **Treating `-1` as an arc of cost -1.** The sentinel means missing arc, not a cost discount.
18. **Treating cost 0 as a missing arc.** Zero-weight arcs are still valid.
19. **Assuming symmetry when the problem is directed.** Reversing a tour can change cost or hit missing arcs.
20. **Using `int` to sum many arc costs.** Can overflow and break pruning; use `long`.
21. **Treating `+∞` as a valid tour.** Without an incumbent, a finite LB does not imply a tour exists.
22. **Assuming min-outgoing-arc selection builds a tour.** Independent minimums can form subtours or in-degree conflicts; they provide only an LB.
23. **Conflating pruning for infeasibility with pruning for non-improvement.** Both are valid yet mean different things when debugging.
24. **Pruning tied branches when all optimal tours must be listed.** `LB≥best` suits one tour / optimal cost, not counting all optimal tours.
25. **Sorting cheapest first and thinking that itself is a proof.** That is a speedup heuristic, pruning zero candidates.
26. **Confusing symmetric with directed tours.** In directed graphs, reversed tours need not share costs.
27. **Claiming B&B always runs in polynomial time.** Worst cases still blow up factorially.
28. **Using MST of an asymmetric graph as an obvious bound.** Must choose a relaxation valid for directed models.
29. **Forgetting LB computation cost.** Each node in the code scans `O(n²)`, so fewer nodes may not reduce runtime on tiny inputs.
30. **Not testing graphs with no tour.** Infeasibility is a valid output for TSP with missing arcs.
31. **Thinking any loop through vertices can revisit 0.** When fewer than n vertices are visited, 0 must stay excluded from candidates.
32. **Setting `best` to greedy cost without a return arc to 0.** A path through all vertices lacking the closing edge is not an upper bound.
33. **Not validating square matrix and bounds.** A short row causes unexpected indexing errors.
34. **Counting `expanded` nodes as complete tours.** A DFS call may be a partial state pruned before reaching a leaf.
35. **Claiming a larger LB is always more accurate.** A larger LB that is **not admissible** is wrong; it must be tight while never exceeding feasible completion cost.

## 16. Practice Exercises with Answers

**Exercise 1.** Write the definition of a Hamiltonian tour and total cost formula in TSP starting at 0.

**Answer:** A tour has the form `0->v1->...->v(n−1)->0` where `vi` is a permutation of `1..n−1` and all arcs exist. Total cost is the sum of weights of the n consecutive arcs in the cycle.

**Exercise 2.** With the four-city symmetric matrix in Section 2, what is the cost of `0->1->3->2->0`?

**Answer:** `10+25+30+15=80`, which is optimal for the sample data.

**Exercise 3.** Why does fixing start 0 never eliminate optimal solutions?

**Answer:** Any Hamiltonian cycle visiting all vertices can be **cyclically rotated** to begin at 0 without altering cyclic order or total cost. This holds for directed graphs too, since it rotates without **reversing**.

**Exercise 4.** Given greedy 11 and state LB 8, can we prune?

**Answer:** Not yet. Completions in the branch might cost 8, 9, or 10, beating incumbent 11. Prune by LB only when `LB≥11`.

**Exercise 5.** Given a valid tour costing 6 and a branch LB of 6, can we prune?

**Answer:** Yes if only optimal cost and one tour are needed. The branch cannot improve upon 6. Do not prune ties if **all** tied optimal tours must be listed.

**Exercise 6.** For state `last=0,U={1,2,3},spent=0` of the directed trap matrix, compute LB.

**Answer:** Cheapest arc leaving 0 costs 1; min outgoing arcs from `1,2,3` are `1,1,2` respectively. Thus `LB=0+1+1+1+2=5`. This is a lower bound, not a tour of cost 5.

**Exercise 7.** Greedy `0->1->3->2->0` costs 11 yet `0->1->2->3->0` costs 6. What kind of bound does greedy provide?

**Answer:** **Upper bound `UB=11`**, since it is a valid tour. The cost-6 path shows the initial UB was not optimal.

**Exercise 8.** In the greedy dead-end matrix, why does greedy report failure yet B&B finds a tour?

**Answer:** Greedy goes `0->1->2` and has no arc to 3. B&B backtracks and tries `0->2->1->3->0` with cost 7, so greedy failing does not mean the graph has no tour.

**Exercise 9.** If an unvisited vertex `u` has no arc to any other unvisited vertex or back to 0, can that branch be completed?

**Answer:** No. In a complete tour, `u` must have an outgoing arc to a valid next vertex. Missing all such arcs is proof of infeasibility.

**Exercise 10.** Cost spent so far is 50 and incumbent is 49, all arcs non-negative. Do we still need to compute LB?

**Answer:** No. Total completion cost cannot be below `50≥49`, so we can prune immediately via `spent`.

**Exercise 11.** Why is `spent + min(last->U) + Σ min(outgoing(u))` still valid even if those min arcs form subtours?

**Answer:** Because each min arc costs **no more than** the corresponding outgoing arc of any valid completion. We relaxed connectivity/in-degree constraints, making the bound at or below real cost; bounds need not form valid tours themselves.

**Exercise 12.** With `n=5` and fixed start, how many permutations of the remaining four cities exist in a complete directed graph?

**Answer:** `(5−1)!=4!=24` tours starting at 0 before considering costs. In symmetric TSP, reverse-direction tours with equal cost could be paired, though the sample code does not perform that symmetry reduction.

**Exercise 13.** Why must `path` be copied when a new `best` is found?

**Answer:** Because `path` is a working array mutated in later recursive branches. If `bestPath` pointed to the same array, the final path might not match `best` cost; `Arrays.copyOf` creates an independent snapshot.

**Exercise 14.** With `n=3`, zero-cost arcs form tour `0->1->2->0`. What is notable about `best` and the B&B run?

**Answer:** `Best=0` is a valid upper bound from a tour. Since all other costs are non-negative, no tour can be cheaper than 0. B&B can prune right at the root if LB is also 0.

**Exercise 15.** Why does TSP with missing arcs need a "no arc" value distinct from 0?

**Answer:** Cost 0 is still a valid zero-cost route; sentinel `-1` represents an absent arc. Confusing them drops optimal tours or accepts nonexistent paths.

**Exercise 16.** Compare B&B and Held–Karp on memory.

**Answer:** DFS B&B with matrix and candidate order uses `O(n²)` memory yet remains factorial in worst-case time. Held–Karp subset DP uses `O(n·2ⁿ)` memory and `O(n²·2ⁿ)` time, trading heavy memory to merge paths into shared states.

**Exercise 17.** To print **all optimal tours**, what must change in pruning?

**Answer:** Never discard an entire branch solely because `LB==best`. Tied branches must be managed, collecting every tour with optimal cost and handling symmetry/"distinct tour" definitions per specification.

**Exercise 18.** Can `spent>=best` pruning be used when weights can be negative?

**Answer:** No. A future negative arc can reduce the sum, so `spent` is no longer a lower bound on complete cost. Supporting negative arcs requires revising the sentinel model, bound, and pruning proof; the sample code does not support them.

## Key Takeaways

**Branch-and-bound TSP** builds paths from 0, selects **unvisited** cities step by step, tracks spent cost, and returns to 0 after visiting all n vertices. Finding a greedy tour upfront supplies an **upper bound UB** if one is found, yet **never treats greedy as the optimal solution**. For unvisited set U, a safe lower bound for non-negative-weight directed graphs is:

```text
LB = spent
   + min(cost[last][v], v ∈ U)
   + SUM_{u ∈ U} min(
         cost[u][0],
         cost[u][v], v ∈ U, v != u
     )
```

Consider only **real arcs with cost `≥0`**; `-1` indicates no arc. If a required arc is missing, the branch is infeasible. When `LB≥best` against a verified tour, the branch **cannot improve** and is safely pruned. After every failed branch, **`visited` must be undone**. Correctness comes from **an admissible lower bound and exploring all unpruned candidates**, not from greedy "usually being good." B&B can be far faster than brute force in practice, yet **worst-case runtime still grows factorially**.
