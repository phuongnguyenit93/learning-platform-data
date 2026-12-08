# Current Feasible Solution and Bound for Unexplored Branches

## Learning Objectives

In **branch and bound**, we do not attempt to enumerate every possible solution to the very end. Instead, the algorithm maintains a **complete solution already known to be valid**, called the **incumbent** (the best solution found so far), and computes a **mathematical bound** for each branch that has not yet been fully explored. If the bound proves that **no solution in that branch can be better than the incumbent**, we prune the entire branch while preserving optimality.

This technique is especially useful for combinatorial optimization problems such as **0/1 knapsack, the Traveling Salesperson Problem (TSP), job assignment, scheduling, and constrained subset selection**.

After this lesson, you will be able to:

1. Distinguish between a **feasible solution**, an **incumbent**, an **unexplored state/branch**, a **lower bound**, an **upper bound**, and a **global optimal bound**.
2. Choose the correct comparison direction when **minimizing** or **maximizing** and prove the safe pruning condition.
3. Initialize a valid incumbent, update the incumbent when a better solution is found, and understand why a greedy solution that **does not need to be optimal** is still useful.
4. Design a bound that is **optimistic yet in the right direction** by removing constraints (relaxation), especially the **fractional knapsack** bound for 0/1 knapsack.
5. Implement branch-and-bound using DFS with **decided** state, **resources used**, **accumulated value**, the bound of the undecided part, and undo operations.
6. Understand correctness, the case with no feasible solution, multiple tied optima, floating-point error, and termination conditions.
7. Analyze why the worst case remains **exponential**, even though pruning can significantly reduce the search space.
8. Run a complete **Java 17+** program, reconstruct the optimal subset of items, verify its cost, and inspect statistics on visited/pruned nodes.
9. Design your own test suites and avoid "plausible-looking" pruning rules that lose the optimal solution.

---

## 1. What Problem Does Branch and Bound Solve?

A combinatorial optimization problem typically has a huge number of discrete choices. For example, with n items where each item can only be **taken or skipped**, there are `2^n` subsets. If the goal is to find the subset with the largest total value within a weight limit, trying all subsets takes exponential time.

A simple approach is **backtracking**:

```text
choose  -> pick a decision
explore -> try subsequent choices
undo    -> backtrack to try another branch
```

Branch and bound adds two decisive pieces of information:

- **Best feasible solution currently known:** gives the quality threshold that must be surpassed.
- **Bound of each partially explored branch:** gives the **best limit that the branch can still possibly achieve**.

As a result, we avoid going deep into branches that are **strictly proven** incapable of improving the current solution.

### 1.1. Three Different Types of Information

Suppose we need to **maximize** total profit.

1. A selected subset with value 50 that satisfies all constraints is a **feasible solution**. Because it actually achieves value 50, the global optimum must be **at least 50**.
2. A new branch with **upper bound 46** means every way of completing that branch has value **at most 46**. This branch cannot beat the solution of 50; it can be pruned.
3. Another branch with **upper bound 70** might contain a solution better than 50, but there is no guarantee it will find a solution of 70; that branch still needs to be explored or proven useless in another way.

**An incumbent is an actual solution; a bound is a statement about possibility.** You must never treat an optimistic bound value as if an actual solution achieving that exact value already exists.

### 1.2. A Fundamental Mistake

If a branch is estimated to yield **at most around 46**, but that number is only a **statistical prediction** rather than a **proven upper bound**, then pruning when incumbent=50 could discard a solution achieving 80.

This technique only **guarantees optimality** when the bound truly holds for **every valid completion possible from the branch**.

---

## 2. What Are a Feasible Solution and an Incumbent?

A **feasible solution** is a **complete solution** that satisfies all conditions of the problem.

Example knapsack with capacity 8:

```text
Item A: weight 2, value 3
Item B: weight 3, value 4
Item C: weight 4, value 5
Item D: weight 5, value 8
```

The subset `{A,D}` has weight `2+5=7≤8` and value `3+8=11`, so it is a **feasible solution**. The subset `{B,D}` has weight `3+5=8` and value `4+8=12`, which is also feasible and better if the goal is to maximize value.

The **incumbent** is the **best feasible solution the algorithm has found so far**. It consists of at least two parts:

- The current best **objective value**, for instance 11 and later updated to 12.
- The **actual solution data** achieving that value: which items were selected, which path was taken, which job schedule was assigned, etc.

In an implementation that only asks for the optimal value, you might store only the value; however, if a concrete solution must be returned, you must store the corresponding state/indices.

### 2.1. Monotonicity of the Incumbent

- For **minimization**, the incumbent value can only **decrease** when a better feasible solution is found.
- For **maximization**, the incumbent value can only **increase**.

This is an important invariant: the algorithm must never **replace the incumbent with a worse solution**.

### 2.2. How to Initialize the Incumbent?

There are three common ways:

1. **Use an always-valid trivial solution.** In 0/1 knapsack with positive weights, non-negative capacity, and taking nothing allowed, the empty set is a feasible solution with value 0.
2. **Use a heuristic/greedy method to find a valid complete solution.** This solution does not need to be optimal; it only needs to **satisfy the constraints**. The better the solution, the more branches can be pruned early.
3. **No feasible solution yet.** In that case, for minimization you can use the sentinel `+∞`, and for maximization `−∞`, but this must be accompanied by a **no-solution-yet flag** and you must never assume the sentinel is the value of an actual solution.

For example, in TSP with missing edges, there may not exist any Hamiltonian cycle. You cannot arbitrarily claim "the current tour has cost 0" as the incumbent when in fact no valid tour exists.

### 2.3. Why Is a Suboptimal Greedy Solution Still Useful?

For the knapsack above, a heuristic that sorts items by `value/weight` ratio and picks items that fit can find `{D,A}` with value **11**.

That solution is **feasible**, even though the optimum is **12**. Because we know for sure we have already achieved 11, we are allowed to discard any branch with upper bound `≤11`. When the solution of 12 is found later, the pruning threshold becomes stronger: any branch with upper bound `≤12` can be skipped if only **one** optimal solution is needed.

**Role of a heuristic:** provides a **good incumbent**, not an optimality proof. **Role of a bound:** proves a branch cannot beat the incumbent, not to construct a solution on its own.

---

## 3. Lower Bound and Upper Bound: Choosing the Right Direction

Let `F(N)` be the set of all **feasible** complete solutions that can be completed from state/node N.

For objective function `f(x)`:

### 3.1. Minimization Problems

A **valid lower bound** `LB(N)` must satisfy:

\[
LB(N)\le f(x)\quad\text{for all }x\in F(N).
\]

If the current incumbent has value `U` — which is a **global upper bound** on the optimal value since a feasible solution already exists — then:

\[
\boxed{LB(N)\ge U\ \Longrightarrow\ \text{can prune N}.}
\]

Because every solution in N has cost `≥LB(N)≥U`, no solution has **cost strictly less than U**.

Example solving a minimization TSP:

- Already found a valid tour of cost **80** → incumbent=80.
- An unexplored branch has a proven lower bound of **84** → cannot produce a tour cheaper than 84 → prune.
- Another branch has a lower bound of **65** → **not enough information to prune**, even though in reality that branch might only contain very expensive tours.

### 3.2. Maximization Problems

A **valid upper bound** `UB(N)` must satisfy:

\[
f(x)\le UB(N)\quad\text{for all }x\in F(N).
\]

If the incumbent has value `L` — a **global lower bound** on the optimal value — then:

\[
\boxed{UB(N)\le L\ \Longrightarrow\ \text{can prune N}.}
\]

Because every solution in N has value `≤UB(N)≤L`, no solution beats the best value already known.

Knapsack example:

- Incumbent=11.
- Branch with upper bound 10 → prune.
- Branch with upper bound 13 → cannot prune yet; at most it **could** reach 13, though in reality it might only reach 11 or 12.

### 3.3. Reference Table

| Criterion | Minimization | Maximization |
| --- | --- | --- |
| Incumbent value | Value of the **smallest** known feasible solution | Value of the **largest** known feasible solution |
| Bound needed for a branch | **Lower bound** `LB(N)` | **Upper bound** `UB(N)` |
| Branch still has a chance to improve when | `LB(N)<incumbent` | `UB(N)>incumbent` |
| Sufficient condition to prune (only one optimal solution needed) | `LB(N)≥incumbent` | `UB(N)≤incumbent` |
| When incumbent improves | Decreases | Increases |
| Global optimum bounded by incumbent | `OPT≤incumbent` | `OPT≥incumbent` |

**Note on equality:** if only **the optimal value and one optimal solution** are needed, we can prune on equality because the branch can only **tie**, not improve. If the problem requires **listing all optimal solutions** or optimizing an additional secondary criterion, pruning all tied branches may **lose required solutions**. In that case, you must adjust the pruning condition and comparison logic.

---

## 4. Branch and Bound Model: Search Tree and State

A node N in the search tree represents **a set of fixed decisions**, for example:

```text
Root node: no item decided yet.

Left branch: take item A.
Right branch: skip item A.

In each branch, decide item B, then C, then D.
```

Each node may store:

- **Chosen or excluded decisions.**
- **Depth/index:** number of items or jobs already decided.
- **Accumulated cost/profit.**
- **Resources used:** knapsack weight, time, number of job slots, etc.
- **Is the state still feasible?**
- **Optimistic bound:** maximum or minimum achievable across all completions.
- **Backtracking/reconstruction info:** to recover an actual solution.

### 4.1. Three Different Reasons to Prune

**A. Infeasibility:** the branch has already violated a condition that **cannot be repaired by remaining decisions**. For example, in 0/1 knapsack with only positive weights, if total selected weight exceeds capacity, no matter how subsequent items are chosen or skipped, total weight cannot decrease.

**B. Beaten by incumbent via bound:** the branch may still be valid, but **even in the best possible case** it cannot beat the already-known solution.

**C. Dominated by another state:** if two states have the same future completion possibilities and one state already has a worse cost/profit, the dominated state can be discarded; this requires **proving equivalence of future information**.

This lesson focuses on **B**, while distinguishing it from **A** and **C** so different pruning reasons are not conflated.

### 4.2. Pruning Directly at a Node Without Waiting for Leaves

If node N has a bound that cannot beat the incumbent, the **entire subtree** under N is skipped. The algorithm does not need to generate children and grandchildren only to reject them one by one.

This is the major advantage of branch-and-bound over checking validity only after generating complete solutions.

---

## 5. General Pseudocode Skeleton

A skeleton for a **minimization** problem:

```text
bestFound = false
incumbent = +INF

if a feasible solution S0 is found:
    bestFound = true
    incumbent = objective(S0)
    bestSolution = S0

SEARCH(node):
    if node definitely cannot be completed into a valid solution:
        return

    lower = VALID_LOWER_BOUND(node)

    if bestFound and lower >= incumbent:
        return    // Prune by bound; cannot improve

    if node is a complete solution:
        if !bestFound or objective(node) < incumbent:
            bestFound = true
            incumbent = objective(node)
            bestSolution = snapshot(node)
        return

    for each valid next decision:
        APPLY(decision)
        SEARCH(child)
        UNDO(decision)
```

For **maximization**, change:

- `incumbent=-INF` when no solution exists yet.
- Use `upper=VALID_UPPER_BOUND(node)`.
- Prune when `upper<=incumbent`.
- Update when the solution value is **greater than** incumbent.

### 5.1. Order of Operations

A generally sensible order:

1. Check whether the state is **definitely infeasible**.
2. Compute the **bound** of the branch.
3. If an incumbent exists and the bound cannot improve it, **prune**.
4. If at a leaf/complete solution, check and **update incumbent**.
5. If not yet at a leaf, **branch** and continue.

Some problems can update the incumbent right at an **internal node** if the current state is already a valid complete solution. For example, in 0/1 knapsack: the subset selected at any node can be completed by **skipping all remaining items**, so it represents a feasible solution. However, early updates are only safe when this partial solution can genuinely be treated as a **valid complete solution**, and must not be applied mechanically to a TSP still missing cities.

### 5.2. Do Not Assign the Bound as a Solution

The line:

```text
incumbent = VALID_UPPER_BOUND(node)
```

**is wrong for maximization** if there is not yet a feasible solution achieving that bound value. The bound value is only a **theoretical ceiling**; it may be based on a relaxed problem that permits choices invalid in the original problem.

In 0/1 knapsack, the bound may be computed by taking **a fraction of an item**; yet a real solution cannot take a fractional item. You must not store that fractional value as the incumbent.

---

## 6. What Makes a Bound Valid and Tight?

A **valid bound** is one that points in the right direction for **every** way of completing the branch. A **tight bound** is one that is close to the actual best value achievable in the branch.

### 6.1. Optimistic Bounds from Relaxation

An important design technique is **relaxation**: removing some constraints to obtain an **easier** problem whose feasible region is **at least as large as** the branch's original feasible region.

- For **minimization**, allowing extra solutions that may make the best cost **smaller** → the optimum of the relaxed problem is a **lower bound**.
- For **maximization**, allowing extra solutions that may make the best profit **larger** → the optimum of the relaxed problem is an **upper bound**.

Example maximizing 0/1 knapsack: the original problem only allows taking **all or none** of each item; the relaxed problem allows taking **a fraction of an item**. Because more choices are allowed, the fractional optimal value is **no lower than** the 0/1 optimal value.

That is why the **fractional knapsack** solution is used as a valid upper bound.

### 6.2. An Overly Loose Bound Is Still Correct but Less Effective

Suppose the maximization incumbent is 100:

- The branch actually achieves at best 80.
- Upper bound A = 1,000 → correct, but **cannot prune**.
- Upper bound B = 105 → correct, still does not prune.
- Upper bound C = 98 → correct and **can prune**.

It is not true that a harder-to-compute bound is always better. A tight bound that is too slow to compute at each node can increase total runtime. You must balance **bound computation cost** against **number of nodes saved**.

### 6.3. A Wrong-Direction Bound Is a Serious Bug

For minimization, using a **greedily constructed tour cost** as a "lower bound for a branch" is wrong: a valid greedy tour usually gives an **upper bound**, because it only proves that we have a way to achieve that cost.

For maximization, a valid greedy knapsack subset likewise gives a **lower bound on OPT**, not automatically an upper bound. If you prune branches using these values as if they were the opposite bound, you can lose better solutions.

---

## 7. Maximization Example: 0/1 Knapsack

We solve the problem:

\[
\max \sum_{i=0}^{n-1}v_i x_i
\]

subject to:

\[
\sum_{i=0}^{n-1}w_i x_i\le C,\qquad x_i\in\{0,1\}.
\]

Assumptions in the example:

- `w_i` are **positive** integers.
- `v_i` are **non-negative** integers.
- `C≥0`.
- Each item can be taken **at most once**.
- The empty set is valid, achieving value 0.
- If multiple subsets have the same optimal profit, only **one** subset is needed.

### 7.1. Sample Data

| Item | Original index | Weight | Value | Value / weight |
| --- | ---: | ---: | ---: | ---: |
| A | 0 | 2 | 3 | 1.5 |
| B | 1 | 3 | 4 | 1.333… |
| C | 2 | 4 | 5 | 1.25 |
| D | 3 | 5 | 8 | 1.6 |

Capacity:

\[
C=8.
\]

One feasible solution is picking D and A:

\[
w(D)+w(A)=5+2=7\le8,\qquad
v(D)+v(A)=8+3=11.
\]

Thus the incumbent can be initialized to **11** and subset `{D,A}`.

However, subset `{D,B}`:

\[
w(D)+w(B)=5+3=8,\qquad
v(D)+v(B)=8+4=12,
\]

is even better. The true optimum is **12**; the example will use branch and bound to find and prove this.

---

## 8. Upper Bound via Fractional Knapsack

Suppose at a node we have decided some items: some items are **taken**, some items are **excluded**. Only **undecided** items can be added.

Let:

- `currentWeight`: total weight already taken.
- `currentValue`: total value already taken.
- `remainingCapacity=C-currentWeight`.
- `R`: set of undecided items.

If we allow taking a **fraction** of items in R, the fractional solution can be as good as or better than any 0/1 solution. The optimal value of the fractional problem plus `currentValue` is a **valid upper bound**.

### 8.1. Why Sort by Value/Weight Ratio?

To solve **fractional knapsack**, sort the undecided items by ratio:

\[
\frac{v_i}{w_i}
\]

from **highest to lowest**, take whole items while they fit, and then if some capacity remains, take a **fraction** of the next item. With non-negative values and positive weights, this is the optimal algorithm for the fractional relaxation.

**Important:** if you take remaining items **in an arbitrary order**, the resulting fractional value can be **lower** than the optimum of the relaxation. Then it is **not guaranteed** to be an upper bound for the 0/1 problem and pruning can be wrong.

### 8.2. Upper Bound at the Root Node

Sort items by descending ratio:

```text
D: weight 5, value 8, ratio 1.6
A: weight 2, value 3, ratio 1.5
B: weight 3, value 4, ratio 1.333...
C: weight 4, value 5, ratio 1.25
```

With capacity 8:

1. Take all of D: weight 5, value 8, remaining capacity 3.
2. Take all of A: weight 7, value 11, remaining capacity 1.
3. Only 1 unit of capacity remains, take **1/3 of B**: added value `4/3`.

Fractional bound:

\[
UB_{\mathrm{fractional}}=8+3+\frac43
=\frac{37}{3}\approx12.333\ldots
\]

Every 0/1 solution with integer values does not exceed this value. Therefore:

\[
OPT_{\mathrm{0/1}}\le12.333\ldots
\quad\Rightarrow\quad OPT_{\mathrm{0/1}}\le12.
\]

In the Java program, we use the **ceiling-rounded integer bound of the relaxation**:

\[
UB_{\mathrm{int}}=\lceil12.333\ldots\rceil=13.
\]

It is **looser** than the exact bound above, yet still a **safe upper bound** because it rounds **up**, not down. With incumbent=11, 13 is still greater than 11, so the root node cannot be pruned yet.

### 8.3. Why Intentionally Round Up Instead of Using double?

In programming, floating-point comparisons near the optimal boundary can be affected by rounding error. If an upper bound is rounded **too low**, the algorithm may wrongly prune a branch containing a good solution.

With small/medium integer weights and values, we can compute the **ceiling of the fractional contribution** using integers:

\[
\left\lceil\frac{r\cdot v}{w}\right\rceil
=
\left\lfloor\frac{r\cdot v+w-1}{w}\right\rfloor,
\]

where r is the remaining capacity. The Java code uses `long` for the product `r·v` and validates input bounds so the calculation does not overflow. This is an **upper estimate**, so comparing against the incumbent remains safe.

**Do not round down** the fractional contribution and call it an upper bound: rounding down can yield a number **smaller** than the 0/1 optimal value in some situations or when combining multiple roundings improperly. If you want a tighter bound, you can use exact rationals or additionally apply the integrality of the optimal value with an explicit proof.

### 8.4. The Bound Must Respect Fixed Decisions

At a node, **excluded** items must not reappear in the relaxation; **taken** items must remain in `currentWeight` and `currentValue`. Only the **undecided** portion may be taken fractionally.

If a bound is computed while ignoring excluded decisions or forcing wrong items, the bound can become too loose or **fail to cover all solutions of the branch**. In the program, items are sorted **once by descending ratio**, and items are decided one by one in that order; the suffix of the array is the undecided items.

---

## 9. Illustrating Incumbent Updates and Pruning

Recall:

- Capacity 8.
- Greedy finds `{D,A}` with value **11**, weight **7**.
- Root bound from relaxation is `13` (rounded up).

DFS tries the **take item** branch first, then the **skip item** branch.

### 9.1. Starting from Item D

The branch taking D has:

```text
Taken: D
Weight: 5
Value: 8
Remaining items: A, B, C
Remaining capacity: 3
```

The relaxation can take all of A (value 3), then a fraction of B (value 4/3):

\[
UB\le8+3+\left\lceil\frac{1\cdot4}{3}\right\rceil=13.
\]

Since `13>11`, it cannot prune yet; the algorithm continues searching.

### 9.2. Branch Taking D Then Taking A

At this point:

```text
Taken: D,A
Weight: 7
Value: 11
Remaining capacity: 1
```

Neither B nor C can be taken whole; those branches cannot produce a solution better than 11. The ceiling-rounded bound at nodes before all decisions are made may still be loose, so the code visits a few states before pruning.

This is **not a bug**: a safe bound may simply not be tight enough to prune at the earliest possible moment.

### 9.3. Branch Taking D, Skipping A, Taking B

Skipping A but taking B gives:

\[
w(D)+w(B)=5+3=8,\qquad v(D)+v(B)=8+4=12.
\]

DFS reaches a complete solution with the remaining items skipped. **The incumbent updates from 11 to 12** and saves subset `{B,D}` with original indices `[1,3]`.

From this point on, any branch with **upper bound ≤12** can be discarded if only one optimal solution is needed.

### 9.4. Result of the Demonstration Algorithm

With the rule of sorting by ratio, trying take first, updating only on **strict improvement**, and integer ceiling-rounded bound:

```text
Greedy initial solution: value 11
Optimal value found:     12
Optimal solution weight: 8
Selected original indices: [1, 3]
```

The code example below also counts **10 visited DFS nodes** and **3 nodes pruned by bound**. These counts belong to this **specific implementation and traversal order**, not an invariant property of every branch-and-bound program solving the same dataset.

---

## 10. Java 17+: Complete Branch-and-Bound for 0/1 Knapsack

The complete program is named **`KnapsackBranchBoundDemo.java`**. It:

- Accepts two arrays `weights` and `values`, plus `capacity`.
- Validates non-null arrays, equal length, positive weights, non-negative values, non-negative capacity.
- Caps `n≤30` for **demonstration**, while still warning about exponential worst-case time.
- Sorts items by **descending** profit/weight ratio, breaking ties by **initial input index**.
- Initializes the incumbent with **a feasible greedy solution**, without assuming it is optimal.
- Uses the **fractional knapsack upper bound**, computed in **long integer arithmetic rounded up**.
- Traverses the **take branch first, skip branch second**, tracking current selections and snapshotting the best solution.
- Returns the optimal value, solution weight, **original input indices**, and statistics.

```java
import java.util.Arrays;
import java.util.Comparator;
import java.util.Objects;

public final class KnapsackBranchBoundDemo {

    private static final int MAX_ITEMS = 30;

    private record Item(int id, int weight, int value) {
    }

    public record Result(
            long bestValue,
            int totalWeight,
            int[] originalIndices,
            long greedyInitialValue,
            long visitedNodes,
            long prunedNodes) {
    }

    private final Item[] items;
    private final int capacity;
    private final boolean[] chosen;
    private final boolean[] bestChosen;

    private long bestValue = 0;
    private int bestWeight = 0;
    private long greedyInitialValue = 0;
    private long visitedNodes = 0;
    private long prunedNodes = 0;

    private KnapsackBranchBoundDemo(
            int[] weights, int[] values, int capacity) {

        Objects.requireNonNull(weights, "weights");
        Objects.requireNonNull(values, "values");

        if (weights.length != values.length) {
            throw new IllegalArgumentException(
                    "weights and values must have equal length");
        }
        if (capacity < 0) {
            throw new IllegalArgumentException(
                    "negative capacity");
        }
        if (weights.length > MAX_ITEMS) {
            throw new IllegalArgumentException(
                    "too many items for this demo");
        }

        int n = weights.length;
        items = new Item[n];

        for (int i = 0; i < n; i++) {
            if (weights[i] <= 0 || values[i] < 0) {
                throw new IllegalArgumentException(
                        "weights must be positive and values non-negative");
            }
            items[i] = new Item(i, weights[i], values[i]);
        }

        // Descending value / weight without floating-point error.
        // int * int fits in a signed long.
        Arrays.sort(items,
                Comparator.<Item>comparingLong(x -> 0)
                        .thenComparingInt(Item::id));

        Arrays.sort(items, (a, b) -> {
            long left = (long) a.value() * b.weight();
            long right = (long) b.value() * a.weight();

            // Higher ratio first.
            int cmp = Long.compare(right, left);
            return cmp != 0
                    ? cmp
                    : Integer.compare(a.id(), b.id());
        });

        chosen = new boolean[n];
        bestChosen = new boolean[n];

        initializeGreedyIncumbent();
    }

    // This is a feasible starting solution, NOT an optimality proof.
    private void initializeGreedyIncumbent() {
        int usedWeight = 0;
        long value = 0;

        for (int i = 0; i < items.length; i++) {
            Item item = items[i];

            if (item.weight() <= capacity - usedWeight) {
                bestChosen[i] = true;
                usedWeight += item.weight();
                value += item.value();
            }
        }

        bestWeight = usedWeight;
        bestValue = value;
        greedyInitialValue = value;
    }

    // Upper bound for all 0/1 completions of this node.
    // Exact integer arithmetic; fractional contribution rounds UP.
    private long upperBound(
            int index, int usedWeight, long earnedValue) {

        int free = capacity - usedWeight;
        long upper = earnedValue;

        for (int i = index; i < items.length; i++) {
            Item item = items[i];

            if (item.weight() <= free) {
                free -= item.weight();
                upper += item.value();
            } else {
                // Ceiling of free * value / weight.
                long numerator =
                        (long) free * item.value();
                long ceilPart =
                        (numerator + item.weight() - 1)
                                / item.weight();

                upper += ceilPart;
                break;
            }
        }

        return upper;
    }

    private void dfs(
            int index, int usedWeight, long earnedValue) {

        visitedNodes++;

        long optimistic =
                upperBound(index, usedWeight, earnedValue);

        // If equality is possible, an optimal tie need not be
        // explored because this API returns just ONE optimum.
        if (optimistic <= bestValue) {
            prunedNodes++;
            return;
        }

        if (index == items.length) {
            // A complete selection of include/exclude decisions.
            if (earnedValue > bestValue) {
                bestValue = earnedValue;
                bestWeight = usedWeight;
                System.arraycopy(
                        chosen, 0, bestChosen, 0, chosen.length);
            }
            return;
        }

        Item item = items[index];

        // Branch 1: include this item, if feasible.
        if (item.weight() <= capacity - usedWeight) {
            chosen[index] = true;
            dfs(index + 1,
                    usedWeight + item.weight(),
                    earnedValue + item.value());
            chosen[index] = false; // Undo.
        }

        // Branch 2: exclude this item.
        dfs(index + 1, usedWeight, earnedValue);
    }

    public static Result solve(
            int[] weights, int[] values, int capacity) {

        KnapsackBranchBoundDemo solver =
                new KnapsackBranchBoundDemo(
                        weights, values, capacity);

        solver.dfs(0, 0, 0);

        int selectedCount = 0;
        for (boolean selected : solver.bestChosen) {
            if (selected) {
                selectedCount++;
            }
        }

        int[] originalIndices = new int[selectedCount];
        int write = 0;

        for (int i = 0; i < solver.items.length; i++) {
            if (solver.bestChosen[i]) {
                originalIndices[write++] =
                        solver.items[i].id();
            }
        }

        Arrays.sort(originalIndices);

        return new Result(
                solver.bestValue,
                solver.bestWeight,
                originalIndices,
                solver.greedyInitialValue,
                solver.visitedNodes,
                solver.prunedNodes);
    }

    public static void main(String[] args) {
        int[] weights = {2, 3, 4, 5};
        int[] values = {3, 4, 5, 8};
        int capacity = 8;

        Result result = solve(weights, values, capacity);

        System.out.println(
                "Weights: " + Arrays.toString(weights));
        System.out.println(
                "Values: " + Arrays.toString(values));
        System.out.println(
                "Capacity: " + capacity);
        System.out.println(
                "Greedy incumbent: " + result.greedyInitialValue());
        System.out.println(
                "Optimal value: " + result.bestValue());
        System.out.println(
                "Optimal weight: " + result.totalWeight());
        System.out.println(
                "Chosen original indices: "
                        + Arrays.toString(result.originalIndices()));
        System.out.println(
                "Visited DFS nodes: " + result.visitedNodes());
        System.out.println(
                "Pruned by bound: " + result.prunedNodes());

        Result zero = solve(
                new int[]{2, 3}, new int[]{5, 7}, 0);
        System.out.println(
                "Zero capacity optimum: " + zero.bestValue());

        Result noFit = solve(
                new int[]{2, 3}, new int[]{5, 7}, 1);
        System.out.println(
                "No item fits optimum: " + noFit.bestValue());
    }
}
```

Compile and run with **JDK 17 or later**:

```bash
javac KnapsackBranchBoundDemo.java
java KnapsackBranchBoundDemo
```

**Exact standard output:**

```text
Weights: [2, 3, 4, 5]
Values: [3, 4, 5, 8]
Capacity: 8
Greedy incumbent: 11
Optimal value: 12
Optimal weight: 8
Chosen original indices: [1, 3]
Visited DFS nodes: 10
Pruned by bound: 3
Zero capacity optimum: 0
No item fits optimum: 0
```

### 10.1. Why Are There Two Sorts in the Example?

Here **only the second sort by ratio** is needed to construct the fractional knapsack bound. If you want shorter code, you can **completely remove the first `Arrays.sort(items, Comparator...)` call** because it does not change the final result: the second sort orders items by the defined ratio and original index.

The first sort call is only there to illustrate that an unrelated ordering gets **overwritten** by the main comparator; the program runs correctly but does redundant work. In production code, use **only the sort by ratio** like the `Long.compare(right,left)` comparison below it.

### 10.2. Why Doesn't the Comparator Use double Division?

To compare two ratios `v_a/w_a` and `v_b/w_b`, with `w_a,w_b>0`, we can compare:

\[
v_a\cdot w_b\quad\text{and}\quad v_b\cdot w_a.
\]

The code uses `long` for the `int×int` products to avoid `int` overflow and prevent two very close ratios from being misordered due to `double` precision error.

In a system that allows huge `long` values in both numerator and denominator, cross products may overflow `long`; in that case, use `BigInteger` or another exact fraction comparison. This example only accepts `int` weights and values.

### 10.3. Integer Bound and Tie Cases

The bound is computed by **rounding up** the fractional profit contribution, so it may be slightly higher than the true best value. It remains an **upper bound**, which can only cause the algorithm to explore extra branches without losing the optimal solution.

The condition:

```java
if (optimistic <= bestValue) {
    prunedNodes++;
    return;
}
```

is valid because the problem requires **one** optimal subset. If you want **all** optimal subsets or a secondary tie-break such as smallest weight on equal value, you need to redesign the pruning condition and result update logic.

### 10.4. How Is the Greedy Solution Saved?

`initializeGreedyIncumbent` builds a concrete selection in `bestChosen[]` and computes:

- `bestWeight`: total weight of the selection.
- `bestValue`: total value.
- `greedyInitialValue`: snapshot of the initial incumbent value for reporting.

When DFS finds a better subset, it replaces `bestValue`, `bestWeight`, and copies `chosen[]` into `bestChosen[]`. The returned `originalIndices` array is re-sorted by **initial input index** so callers do not confuse it with the ratio-sorted order.

### 10.5. Arithmetic Guarantees of the Code

Because the number of items is capped at ≤30, each value is `int≥0`, and each weight is `int>0`:

- The maximum total value of 30 items is under about `30(2^{31}-1)`, much smaller than `Long.MAX_VALUE`.
- The product `free × item.value` and cross products between two `int≥0` values also fit within signed `long`.
- The expression `numerator + weight - 1` still fits within `long` under the given bounds.
- `usedWeight` never exceeds `capacity≤Integer.MAX_VALUE` because the take branch is only called after checking capacity.

If you lift the item count limit or widen weights/values to `long`, you must **re-audit for overflow**, rather than assuming the arithmetic safety proof of this version still holds.

### 10.6. Memory Limits of the Solution

The program only stores:

- The sorted item array.
- The `chosen[]` array currently being explored.
- The `bestChosen[]` array for the incumbent.
- Counter variables and the recursion stack.

It **does not store the entire search tree**. Therefore working memory is about `O(n)`, yet **worst-case time still grows exponentially**. The `n≤30` limit is a demo guardrail, **not a promise** that every input with `n=30` will run fast.

---

## 11. Proving the Fractional Knapsack Bound Is Safe

To guarantee branch-and-bound is correct, the most important step is proving `upperBound` is **no lower than** the profit of any valid 0/1 completion.

Suppose at a node N we have:

- Chosen some items with total weight W and profit V.
- Excluded some items.
- Remaining undecided items R.
- Remaining capacity `C-W≥0`.

Every valid solution completed from N adds a subset `T⊆R` with:

\[
\sum_{i\in T}w_i\le C-W.
\]

Solution `T` is also a valid choice for the **fractional knapsack** problem over R, because the fractional problem allows each element to have a coefficient in `[0,1]`, which includes both 0 and 1. Hence:

\[
\max_{\text{0/1 completions}}(V+\sum_{i\in T}v_i)
\le
V+\max_{\text{fractional}} \sum_{i\in R} v_i y_i.
\]

With `v_i≥0,w_i>0`, taking items in descending ratio order gives the optimum of the fractional relaxation. Taking whole items until no room remains, and then a fraction of the next item, yields a **true upper bound** for all 0/1 solutions.

The code replaces the final fractional profit part with its **ceiling-rounded integer value**, so the result is no smaller than the true bound:

\[
UB_{\mathrm{code}}(N)
\ge UB_{\mathrm{fractional}}(N)
\ge\max_{x\in F(N)}f(x).
\]

Therefore, when `UB_code(N)≤bestValue`, all valid solutions in N have value `≤bestValue`. Pruning N is **safe**.

### 11.1. Why Must Items Be Sorted by Ratio First?

The method of "taking a fraction of the first item that does not fit" only computes the **fractional optimal value** if items in the suffix are sorted by descending `v/w`. If unsorted, picking a low-ratio item first can consume capacity, making the computed fractional value lower than a 0/1 solution hidden in the remaining suffix.

Thus, changing the comparator or removing the sort because "it shouldn't affect DFS output" can **break the bound proof**. Branching order can be arbitrary **if you replace the bound formula with another still-valid bound**; specifically, the fractional-greedy formula requires proper ratio ordering.

### 11.2. Bound Can Equal Incumbent Even When Another Optimal Solution Exists

Suppose incumbent=12 and a branch has `UB=12`. The branch might contain **a** new solution also achieving 12, but no solution achieving **more than 12**.

If the goal is **one optimal solution**, pruning is allowed. If you need to **count all** solutions of value 12 or select a solution with a secondary criterion, you must check whether tied branches still need to be explored.

### 11.3. Never Compute the Bound Based on a 0/1 Greedy Solution

A 0/1 greedy subset is **a feasible solution**, so its value is **no larger than** the 0/1 optimum; it is a **lower bound** for maximization. You must not directly use it as an upper bound to prune branches.

We use **two distinct roles**:

- Greedy 0/1 → provides a **feasible incumbent**.
- Fractional knapsack → provides an **upper bound for the unexplored part**.

---

## 12. Proving Correctness of the Whole Branch-and-Bound Algorithm

Let the optimal solution set of the problem be `X^*`. We need to prove that after the algorithm finishes traversing, it holds a feasible solution achieving the optimal value.

### 12.1. Incumbent Invariant

At all times, the incumbent must be **a feasible complete solution**. In the knapsack example:

- The greedy seed picks items that fit, so weight does not exceed C.
- Each update at a leaf uses `chosen[]`, which describes include/exclude decisions for **all items**, taking no item more than once.
- The include branch is taken only when the new weight does not exceed C.
- Hence every snapshot into `bestChosen[]` is a feasible solution.

The incumbent value never decreases because it only updates when `earnedValue>bestValue`.

### 12.2. Bound Invariant

At every node N:

\[
UB(N)\ge\max_{x\in F(N)}f(x).
\]

This invariant is guaranteed by the relaxation proof in Section 11. Even though the bound is slightly looser due to rounding up, it still holds.

### 12.3. Safety of Pruning

If a node is pruned when:

\[
UB(N)\le incumbent,
\]

then every solution in N has value `≤incumbent`. Because `incumbent` is already achieved by an actual solution, discarding N **cannot lose a better solution**.

If a node is skipped due to infeasibility, clearly there are no valid solutions underneath it. Remaining nodes are expanded by DFS decision by decision, so no solution is lost except branches proven unnecessary.

### 12.4. Termination and Optimality

The tree has finitely many (`n`) binary decisions. Every recursive call increments `index`, so DFS terminates after finitely many steps.

Suppose there still exists a feasible solution with value **greater than** the final incumbent. By the branching tree, that solution lies on a path from root to leaf. It cannot lie in a branch pruned for infeasibility, because it is itself a valid solution. Nor can it lie in a branch pruned by bound, because the bound at the time of pruning proved every solution in the branch was no better than the incumbent at that time, and the incumbent only increases afterward. Thus that path must have been explored to a leaf and updated the incumbent — a contradiction.

Therefore the final incumbent achieves the **global optimal value**.

---

## 13. Choosing Traversal Order: DFS, Breadth-First, and Best-First

Different traversal strategies **do not change the correct pruning condition**, but they can dramatically change the actual amount of work done.

### 13.1. DFS: Going Deep First

Pros:

- Easy to implement recursively.
- Only needs to store the current path, typically `O(depth)` memory beyond problem data.
- Tends to find a complete solution early, especially if **promising** branches are prioritized.

Cons:

- Can get stuck for a long time in a poor-quality branch.
- If the initial incumbent is weak, bounds may not be strong enough to prune early.

The Java program uses **DFS, take item first, skip item second**, and a greedy seed for the initial incumbent.

### 13.2. Best-First Branch-and-Bound

Unexplored nodes can be placed in a **priority queue**:

- **Minimization:** prioritize the node with the **smallest lower bound**.
- **Maximization:** prioritize the node with the **largest upper bound**.

The idea is to explore the branches with the best **potential for improvement** first, hoping to find a strong incumbent early or tighten the optimality gap quickly.

Pros: can quickly discover or refute promising branches; easy to track a **global frontier bound**.

Cons: must store many waiting nodes, potentially using **very large memory**. Each node must also store enough state/parent data to resume expansion.

**Do not conflate:** best-first uses bounds to **schedule exploration**, while the **correct pruning** condition still relies on comparing a node's bound against the incumbent.

### 13.3. BFS: Level by Level

BFS expands nodes at the same depth first. It is easy to organize by number of fixed decisions, but can end up storing a huge number of nodes at the same level. For combinatorial optimization, BFS rarely has a general advantage over DFS or best-first unless the problem structure or output requirements call for it.

### 13.4. Trying Promising Branches First

For knapsack, trying **high value/weight ratio items first** can lead to a strong solution early. For TSP, trying short edges first can help find a low-cost tour, improving the incumbent.

This is a **traversal-ordering heuristic**, not a proof that early choices are optimal. Even though "worse" branches are visited later, they must still be kept if the bound is not strong enough to prune them.

---

## 14. Global Bound, Optimality Certificate, and Gap

In branch-and-bound, besides the incumbent, we can track the bound of the **set of unprocessed nodes** (*frontier / open nodes*).

### 14.1. Minimization

Suppose a feasible incumbent has cost U, and unprocessed nodes have lower bounds `LB(N)`. Set:

\[
L_{\mathrm{frontier}}=\min_{N\in frontier}LB(N).
\]

Any solution better than the current incumbent, if one exists, must lie in an open branch. Hence:

\[
OPT\ge \min(U,L_{\mathrm{frontier}}),\qquad OPT\le U.
\]

If `L_frontier≥U` (or the frontier is empty), no branch can beat the incumbent; **U is optimal**.

Example:

```text
Current tour: cost U=80 (valid)
Frontier has lower bounds: 75, 88, 96
=> Cannot conclude optimality yet, because branch LB=75 still has hope.

After processing branch LB=75:
Frontier remaining LBs: 88, 96
=> All LB >= 80, can conclude U=80 is optimal.
```

### 14.2. Maximization

Suppose a feasible incumbent achieves L, and open nodes have upper bounds `UB(N)`. Set:

\[
U_{\mathrm{frontier}}=\max_{N\in frontier}UB(N).
\]

We have:

\[
L\le OPT\le\max(L,U_{\mathrm{frontier}}).
\]

If `U_frontier≤L` (or the frontier is empty), the incumbent has reached optimality.

### 14.3. Absolute Gap on Early Stopping

In some applications that must stop under a time limit rather than proving optimality:

- **Minimization:** given a solution of cost U and a valid global lower bound L, the maximum absolute gap is `U-L≥0` (after ensuring L≤U).
- **Maximization:** given a solution of value L and a valid global upper bound U, the maximum gap is `U-L≥0`.

These numbers allow reporting the level of uncertainty. However, **never call the incumbent an exact optimum** while a gap remains between the upper and lower bounds.

If no feasible solution exists yet, you cannot report a finite incumbent or a relative gap against a current solution; if the frontier is still open, it may not even be known yet whether the problem is feasible or infeasible.

### 14.4. Convention When the Frontier Is Empty

When no unexplored nodes remain:

- If **a valid incumbent exists**, that solution is optimal (all other branches were explored or properly pruned).
- If **no solution exists**, the problem is **infeasible** under the covered constraints.

Never apply `min/max` formulas over an empty set without defining this termination case.

---

## 15. Conditions That Make a Bound Wrong

### 15.1. Pruning by Accumulated Cost When Negative Costs Exist

In minimization with **non-negative** additive costs, if the cost of the chosen path is already ≥ incumbent and no extension can reduce the total, pruning is valid.

However, if future decisions can have **negative costs or negative penalties (rewards)**, the complete cost can be **smaller** than the current cost. Example:

```text
Minimization incumbent = 10
Accumulated cost = 12
A future decision has cost = -5
Complete total = 7 < 10
```

Pruning just because `12≥10` would be **wrong**. You need a valid lower bound that accounts for all possibilities of cost reduction.

### 15.2. Pruning by Accumulated Profit in Maximization

In maximization, if you have achieved 11 and a branch currently has profit 8, do not discard it just because `8<11`. Remaining decisions might add 20 profit, reaching 28.

You need an **upper bound for the entire continuation**, not a direct comparison against the current value.

### 15.3. Bound Dropping a Constraint in the Wrong Direction

Relaxing a problem produces a valid bound if dropping constraints **expands the feasible region**. But if a "bound" calculation accidentally **restricts** choices further, the optimum of the simplified problem can be lower than the original optimum in maximization or higher in minimization, causing wrong pruning.

For example, using a 0/1 heuristic that picks 11 and setting "UB=11" for a knapsack whose optimum is 12 is an **invalid bound**.

### 15.4. Floating-Point Error

A maximization upper bound **rounded down** or a minimization lower bound **rounded up** excessively can cause wrong pruning. For floating-point calculations:

- Choose conservative rounding in the safe direction.
- If needed, use exact rationals or integers.
- Check for overflow and NaN.
- For integer problems, exploit integrality of the objective with a proven transformation.

### 15.5. Breaking Ties Against Requirements

If **all optimal solutions** are required, pruning when the bound equals the incumbent can miss tied solutions. If you need the solution with the **lowest secondary cost** after optimizing the primary criterion, comparing only by a single primary scalar can also wrongly discard solutions better on the secondary criterion.

Define the objective and tie-breaking rules **before designing the bound**.

---

## 16. Application: Minimization Traveling Salesperson Problem

For TSP on a directed or undirected graph, a feasible solution is **an actual Hamiltonian cycle**: starting at a vertex, visiting all required vertices subject to constraints, and returning to the starting point via valid edges.

A greedy tour like **nearest neighbor** can provide a quick incumbent if it actually visits every vertex and manages to return. It is not guaranteed to be optimal, and on a graph with missing edges it may get stuck; never accept an incomplete path as an incumbent.

### 16.1. Lower Bound Requiring Proof

For **symmetric, non-negative, complete-graph** TSP with a partial path from the root to vertex u and unvisited vertex set R, an intuitive lower bound (when `R` is non-empty) is:

\[
LB=
costSoFar
+MST(R)
+\min_{r\in R}w[u][r]
+\min_{r\in R}w[r][start].
\]

Where:

- `MST(R)` is the cost of the minimum spanning tree connecting the unvisited vertices R with undirected weights.
- `min w[u][r]` is the minimum possible cost to go from the current endpoint to an unvisited vertex.
- `min w[r][start]` is the minimum possible cost to go from an unvisited vertex back to the start.

**Why is it a lower bound?** In every valid tour completing the current path, the segment passing through all of R must connect the vertices of R; the internal edges of that tour form a tree spanning R, so their cost is at least `MST(R)`. In addition, there must be an edge from u into R and an edge from R back to start. Therefore every complete tour must cost at least the sum of these three components plus the cost spent so far.

When `R` has only one vertex, `MST(R)=0` by convention, and the two connecting edges are still required. When `R` is empty, the bound is `costSoFar+w[u][start]` if the closing edge exists; do not continue taking minimums over an empty set.

**Limitation:** this formula applies to symmetric TSP under the stated assumptions; do not use an undirected `MST` as-is for a lower bound on **directed** TSP or problems with time windows/capacity constraints without proving it anew.

### 16.2. Example Using Incumbent and Bound

```text
Valid tour already found: cost 95.
Branch A: lower bound 100 -> prune.
Branch B: lower bound 93  -> cannot prune yet.
Branch C: lower bound 70  -> cannot prune yet.
```

If a valid tour of cost **82** is found later, the incumbent drops to 82. Then branch B with lower bound 93 is also pruned; branch C still cannot be pruned yet.

**This is why incumbent and bound interact:** a better incumbent strengthens the pruning threshold; a tighter bound discards more branches; a good traversal order helps find a strong incumbent early.

---

## 17. Application: Job Assignment to Workers

Suppose there are n workers and n jobs. Each worker must receive **exactly one job**, each job is assigned to **exactly one worker**, and `cost[i][j]` is the cost of worker i doing job j. The goal is to **minimize total cost**.

A decision node has assigned the first k workers, leaving a set of unused jobs. The accumulated cost so far is `currentCost`.

A simple lower bound:

\[
LB(N)=currentCost+
\sum_{\text{unassigned worker }i}
\min_{\text{unused job }j}cost[i][j].
\]

Why is this valid?

- Each remaining worker must eventually receive **one** unused job.
- Their cost cannot be smaller than the **minimum among the unused jobs**.
- Summing these minimums yields a **lower bound** for all complete assignments.

This bound may pick the **same job** as the cheapest for multiple workers, even though a real solution cannot assign one job to two workers. That makes the bound **optimistic**, yet still valid: the bound problem **relaxes** the constraint that workers must receive distinct jobs.

If a feasible assignment of cost 25 already exists and a node has lower bound 28, we prune that node. If the lower bound is 20, we cannot prune because a complete assignment better than 25 might still exist.

**Note:** if the matrix has forbidden worker–job pairs, compute the min over **still-valid choices**. If a worker has no valid jobs remaining, the branch can be identified as infeasible. If you simply use an infinite sentinel value and add carelessly, the code can overflow or produce bogus bounds.

---

## 18. Branch and Bound vs. Backtracking, Greedy, and Dynamic Programming

| Method | Core idea | Guarantees optimality in general? |
| --- | --- | --- |
| Brute force | Inspect every candidate, pick best | Yes, if all are listed properly and objective is computed correctly |
| Backtracking | Build solution step by step, undo, prune constraint violations | Yes, if all necessary feasible solutions are still explored |
| Greedy | Pick the "locally best" decision by a rule | Only when a greedy correctness proof exists |
| Dynamic programming | Merge subproblems with overlapping structure | Yes, when states/transitions are correct and sufficient |
| Branch and bound | Combine best feasible solution with bounds for unexplored branches | Yes, when bounds are valid, branching covers solutions, and search completes |

**Relationship:** branch-and-bound can be built on top of a backtracking skeleton by adding pruning conditions based on incumbent/bound. It can also be combined with DP, dominance, memoization, or strong relaxations.

### 18.1. Why Can't All States Be Merged Like DP?

If two states share the same "current vertex" but have different visited sets, they can have different valid continuations. Merging states incorrectly loses solutions.

To use dominance or memoization, you must prove two states have the **same future information** and differ only in a comparable accumulated value. This is a deeper condition than merely seeing two nodes with the same vertex name or depth.

### 18.2. When to Use Branch-and-Bound?

Suitable when:

- The solution space is a huge discrete set, yet a **decision tree** can be constructed.
- A **good feasible solution** can be found quickly enough.
- A **cheaply computable optimistic bound** exists that is tight enough to prune many branches.
- **Guaranteed optimality** is needed rather than just a heuristic.

Do not expect branch-and-bound to always be fast: on hard problems, bounds may be too loose and the algorithm still has to inspect nearly the entire tree.

---

## 19. Time and Memory Analysis

### 19.1. Worst-Case Bounds

For 0/1 knapsack, with take/skip decisions for n items, the full binary tree has at most:

\[
1+2+\cdots+2^n=2^{n+1}-1
\]

nodes. The bound may fail to prune many branches on worst-case data.

In the Java program:

- Sorting n items by ratio: `O(n\log(n+1))`.
- Each DFS call computes the bound by scanning up to n remaining items: `O(n)`.
- Worst-case DFS nodes: `O(2^n)`.

Therefore a safe upper bound on time is:

\[
\boxed{O(n2^n)}.
\]

Memory:

- Item array, `chosen[]`, and `bestChosen[]`: `O(n)`.
- Recursion stack of depth at most n: `O(n)`.
- Total working memory beyond input: `O(n)`, without storing all tree nodes.

Best-first branch-and-bound can use much more memory because it must keep a frontier of many nodes simultaneously.

### 19.2. No Polynomial-Time Guarantee for All Inputs

Running quickly on some examples does not prove the algorithm has polynomial worst-case complexity. TSP, knapsack, and many combinatorial optimization problems belong to hard problem classes in general. Practical efficiency depends on:

- Strength of the initial incumbent.
- Tightness of the bound.
- Variable and branch ordering.
- Tightness of the constraints.
- Cost of computing the bound at each node.
- Ability to detect dominance and infeasible branches.

The Java sample caps `n≤30` for learning, yet even 30 decisions can generate up to **over a billion leaves** if bounds are too loose. Do not treat that cap as a guarantee of finishing quickly.

---

## 20. Correctness Testing

Do not merely compare results against a single sample value; verify that the **reconstructed solution is genuinely valid** and the **bound values are sufficiently conservative**.

### 20.1. Basic Tests for Java

| Input | Expected result |
| --- | --- |
| `weights=[2,3,4,5],values=[3,4,5,8],C=8` | Optimal value **12**, selected indices `[1,3]` in sample code |
| `weights=[],values=[],C=0` | Empty solution, value 0 |
| `weights=[2,3],values=[5,7],C=0` | Take nothing, value 0 |
| `weights=[2,3],values=[5,7],C=1` | No item fits, value 0 |
| `weights=[1],values=[5],C=1` | Pick item 0, value 5 |
| `weights=[1,1],values=[5,5],C=1` | Value 5; multiple optimal subsets exist |
| `weights=[3,4],values=[0,0],C=10` | Optimal value 0 |
| `weights=[2,2],values=[4,5],C=2` | Pick item of value 5, total 5 |
| `weights=[2],values=[5],C=-1` | Throws error due to negative capacity |
| `weights`/`values` arrays of different lengths | Throws input error |
| Weight 0 or negative | Sample code throws input error |
| Negative value | Sample code throws input error per contract |
| `n>30` | Sample code rejects per demo limit |

**Remember:** in knapsack, the empty set is a valid solution. However, in cyclic TSP with `n>1`, when no tour exists you **cannot** return 0 as a valid solution.

### 20.2. Properties of an Optimal Knapsack Result

Suppose the result returns `bestValue`, `totalWeight`, and `originalIndices`:

1. Every index lies in `[0,n)`.
2. No index appears twice.
3. Sum of `weights[id]` for the indices equals `totalWeight`.
4. `totalWeight≤capacity`.
5. Sum of `values[id]` for the indices equals `bestValue`.
6. `bestValue≥greedyInitialValue` because the incumbent only improves.
7. `prunedNodes≤visitedNodes`.
8. `bestValue` matches the brute-force answer when n is small enough to verify.

### 20.3. Brute-Force Oracle for Small n

For `n≤20` or smaller depending on speed:

```text
BRUTE_FORCE_01_KNAPSACK(items, C):
    best = 0
    for mask from 0 to (1<<n)-1:
        weight = sum(weights[i] if bit i is set)
        value  = sum(values[i] if bit i is set)

        if weight <= C:
            best = max(best, value)

    return best
```

Randomized tests should generate diverse cases with:

- Small weights where many subsets fit.
- Equal or zero values.
- Capacity 0 or smaller than all weights.
- Very large capacity where all items fit.
- Many items with close ratios.
- Multiple solutions with the same value.

Compare `bestValue` of branch-and-bound with brute force. If they differ, the cause is usually **wrong bound direction, wrong pruning, or buggy incumbent update/tracking**.

### 20.4. Verifying Bound Safety with an Oracle

At each simulated node on small data:

1. Fix all decisions in the prefix.
2. Enumerate every way to take/skip the **remaining** items without exceeding capacity.
3. Compute the true optimal value `trueBestCompletion` of the branch.
4. Assert `upperBound(node)≥trueBestCompletion`.

This is a very strong test for **bound admissibility**. If even a single node is found where `upperBound<trueBestCompletion`, the pruning condition can be unsafe; fix the bound formula before using it for optimization.

---

## 21. Common Mistakes

1. **Confusing an optimistic bound with a feasible solution.** A bound may use fractional items or drop constraints and therefore fail to yield a real solution.
2. **Using an upper bound to prune minimization** or a lower bound to prune maximization without proving it is the required bound.
3. **Pruning minimization when `LB≤incumbent`** — wrong inequality direction; the right rule is `LB≥incumbent`.
4. **Pruning maximization when `UB≥incumbent`** — wrong inequality direction; the right rule is `UB≤incumbent`.
5. **Initializing the incumbent with a value lacking an actual solution**, such as setting incumbent=0 in a TSP with missing edges.
6. **Assuming a heuristic must be optimal to initialize the incumbent.** It does not; it only needs to be feasible and store the actual solution.
7. **Failing to update the incumbent when a better solution is found** or updating it with a solution that violates constraints.
8. **Computing a bound too weak**, causing nearly all nodes to be explored and concluding branch-and-bound is "wrong".
9. **Computing a bound too expensive**, making total runtime worse than a simpler bound.
10. **Using a 0/1 greedy value as the knapsack upper bound**, even though it is only a feasible solution and can be lower than the optimum.
11. **Not sorting by ratio before using the fractional-greedy bound**, causing the computed value not to be an upper bound.
12. **Rounding an upper bound down out of convenience**, risking the loss of branches containing good solutions.
13. **Ignoring fixed decisions when computing the bound**, making the bound no longer reflect the true continuation set.
14. **Pruning based on accumulated cost when future steps can reduce the total**, e.g., negative costs remain.
15. **Not undoing state**, causing one branch to inherit decisions from a previous branch.
16. **Storing a reference to a mutable array instead of snapshotting the incumbent**, so the final solution does not match the recorded value.
17. **Returning the bound value as the optimal value** while the frontier still has branches capable of improving.
18. **Forgetting to handle infeasible branches and the no-incumbent-yet case**.
19. **Pruning on equality with the incumbent even when all optimal solutions** or secondary criteria are required.
20. **Using unchecked floating-point arithmetic and overflowing additions**, making bound inequalities unreliable.
21. **Treating high pruned-node counts as a proof of correctness**; only bound validity and branching completeness guarantee correctness.
22. **Equating "no solution found yet" with "no solution exists"** while the frontier is still unexplored.
23. **Failing to validate the returned solution**, resulting in the right value paired with an invalid selection/path.
24. **Misjudging complexity** by counting only nodes and forgetting the cost of computing the bound at each node.

---

## 22. Self-Check Exercises

**Exercise 1 — Pruning direction.** A minimization problem has incumbent=50. Two branches have lower bounds 52 and 43. Which branch is pruned? Explain.

**Exercise 2 — Maximization.** A maximization problem has incumbent=80, and nodes have UB 79, 80, 95 respectively. If only one optimal solution is needed, which nodes can be pruned?

**Exercise 3 — Greedy and bound.** For knapsack weights `[2,3,4,5]`, values `[3,4,5,8]`, capacity 8, choose a feasible solution with value 11. Why is 11 not an upper bound for the problem?

**Exercise 4 — Fractional relaxation.** Sort the items in Exercise 3 by descending value/weight ratio. Compute the fractional knapsack value at the root and the ceiling-rounded integer bound. Which bound is tighter?

**Exercise 5 — Optimal subset.** Find an optimal subset in Exercise 3, noting original indices, weight, and value.

**Exercise 6 — Bound safety.** Suppose `UB(node)=12` and maximization incumbent=12. Can we prune when only one optimal solution is needed? What if all subsets with value 12 must be listed?

**Exercise 7 — Invalid bound.** A knapsack branch has a true best solution of 15, but a heuristic only finds 10. Why can't we set `UB(node)=10` and prune if incumbent=12?

**Exercise 8 — Negative costs.** In minimization, incumbent=10, costSoFar=12, yet −5 can still be added. Can we prune merely because `12≥10`? What is needed to prune correctly?

**Exercise 9 — Assignment.** For n-worker–n-job assignment, state a simple lower bound after assigning k workers. Why does taking the minimum cost separately for each remaining worker not violate the "lower bound" condition even if the calculation picks the same job twice?

**Exercise 10 — Proof.** State the two invariants: the incumbent is always feasible and the bound points in the right direction. Use them to prove a pruned branch cannot contain a solution better than the current incumbent.

**Exercise 11 — Gap.** A minimization problem has feasible incumbent U=120; the smallest lower bound among all open branches is 108. State the interval containing OPT. When can we conclude 120 is optimal?

**Exercise 12 — Traversal strategy.** Compare DFS and best-first regarding memory and branch inspection order. Does changing traversal order invalidate the pruning proof?

**Exercise 13 — Complexity.** A knapsack has n take/skip decisions. Why is the worst case `O(n2^n)` for code using suffix-scanning bounds, even though many practical examples visit far fewer nodes?

**Exercise 14 — Bound testing.** Design a brute-force oracle for small n to verify there is no state where the code's upper bound is lower than the branch's true best 0/1 solution.

**Exercise 15 — Two tied solutions.** Two different item subsets both achieve optimal profit 20, but one is lighter. If the specification asks for "maximum value, then **lightest** on ties," does the pruning condition `UB≤bestValue` need to be reconsidered?

### Suggested Answers

1. Prune the LB=52 branch because it cannot drop below incumbent=50. Do not prune LB=43; it might still contain a solution costing under 50.
2. Prune UB=79 and UB=80. Do not prune UB=95 because exceeding 80 is still possible.
3. `{A,D}` is valid and achieves 11, yet `{B,D}` achieves 12. The greedy solution only proves `OPT≥11`, not `OPT≤11`.
4. Order D (1.6), A (1.5), B (4/3), C (1.25). Take D+A completely (value 11), then 1/3 of B (adding 4/3) for `37/3≈12.333`. Bound 13 after rounding up is looser, yet still safe.
5. Select original indices `[1,3]`: weight `3+5=8`, value `4+8=12`.
6. Yes, if only one optimal solution is needed. If all solutions with value 12 are needed, pruning on equality can lose solutions.
7. A heuristic producing a solution of value 10 is only a **lower** bound on the branch's optimum; the true optimum 15 beats even incumbent=12, so "UB=10" would wrongly prune.
8. No. Complete total could be `12-5=7<10`. You need a lower bound valid for all completions, including negative costs.
9. `currentCost + sum_i min_j cost[i][j]` over unassigned workers and unused jobs. Temporarily letting multiple workers pick the same job only **relaxes** constraints, which can give a cost too low, never higher than a valid solution.
10. Incumbent is always the value of a real solution. For maximization, `UB(N)≥f(x)` for all completions x. If `UB(N)≤incumbent`, no x is better; symmetric reasoning holds for minimization.
11. `108≤OPT≤120` (assuming 108 is the smallest valid lower bound across open branches and pruned branches were handled properly). 120 is proven optimal when all open branches have `LB≥120` or have been processed/safely pruned.
12. DFS typically uses little memory and goes deep; best-first prioritizes the node with the most promising bound and may store very many nodes. Traversal order does not invalidate pruning conditions if bounds and incumbent are valid.
13. There are up to `O(2^n)` nodes and computing one bound can scan `O(n)` items, totaling `O(n2^n)`. DFS memory is `O(n)` beyond input data.
14. For each decision prefix, brute-force every take/skip combination of the remainder, keep only completions that fit capacity, and find the true optimal profit. Assert `upperBound(node)≥trueBestCompletion`.
15. **Yes.** If comparing only profit and pruning when UB equals bestValue, you can discard a lighter solution with the same profit. You need a tie condition that keeps branches able to improve the secondary criterion, or build bounds/comparisons for the two-criteria lexicographic objective.

---

## Key Takeaways

**Branch and bound** only prunes a branch when there is a **proof** that no solution in that branch can beat the **best currently known feasible solution (incumbent)**.

- **Minimization:** the incumbent is a **global upper bound**, while each branch needs a **lower bound**; prune when `LB(N)≥incumbent`.
- **Maximization:** the incumbent is a **global lower bound**, while each branch needs an **upper bound**; prune when `UB(N)≤incumbent`.
- **The incumbent must be a real, feasible solution**; heuristics/greedy methods can help initialize it without proving optimality.
- **The bound must point in the right direction for all completions.** A relaxed bound like fractional knapsack can be overly optimistic yet remain safe; an invalid bound can discard the optimal solution.
- **Updating the incumbent earlier and computing tighter bounds** usually reduces search effort, but worst-case runtime can still be exponential.
- If **all tied solutions** or secondary optimization criteria are needed, do not blindly prune when the bound **equals** the incumbent.
- Once all branches have been explored or properly pruned, the remaining best feasible solution is the **global optimal solution**. When stopping early, report both the incumbent and the remaining open bound instead of claiming optimality without proof.
