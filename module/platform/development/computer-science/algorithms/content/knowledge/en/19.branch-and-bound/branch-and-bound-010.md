# Distinguishing Branch and Bound from Backtracking with Feasibility Pruning

**Backtracking with feasibility pruning** and **branch and bound (B&B)** both build a **decision tree** and skip unnecessary branches. The core difference lies in **the reason a branch may be discarded**:

- **Backtracking with feasibility pruning:** discards a branch when the **partial plan being built can no longer be extended into a valid solution**; for instance, two queens sharing a diagonal, or an item set exceeding capacity when taken items cannot be removed.
- **Branch and bound:** in addition to discarding **invalid** branches, also discards a branch that **can still be completed validly** if a **proven optimistic bound** shows every solution in that branch **cannot beat the best complete solution currently known**.

The two are not mutually exclusive: **backtracking is a choose–explore–undo framework**, while **branch-and-bound is a bound-based pruning strategy for optimization**. A B&B algorithm can use **DFS with choose–try–undo** just like backtracking; the difference lies in the added pruning condition and optimization goal.

This lesson belongs to the **Branch and Bound** section of Computer Science Algorithms. We will use **N-Queens** to illustrate feasibility pruning and **0/1 Knapsack** to compare both approaches on the **exact same search tree**. A **Java 17+** program provides both solvers, visited/pruned node statistics, verifiable example outputs, and automated cross-checking.

## 1. Three Questions That Determine the Algorithm

When standing at a node of the search tree, ask in order:

1. **Do current decisions already violate a constraint?** If they violate a constraint unrepairable by future decisions, discard the branch immediately. This is **feasibility pruning**.
2. **Can this branch still be completed into a valid solution?** If definitely **not**, discard it too; for example, too few slots remain to finish a mandatory combination.
3. **If still completable, can the best solution in the branch beat the current best?** With a tight enough **upper bound** for maximization or **lower bound** for minimization, we can discard the branch even though it violates no constraint.

A **valid** current plan does not mean it **can improve the best result**. Conversely, a plan with a low current score **does not mean** the branch is not worth exploring: remaining choices might bring very high value.

### Brief Comparison

| Criterion | Backtracking with feasibility pruning | Branch and bound |
| --- | --- | --- |
| Common goal | Find one solution, list/count solutions, check existence | Find an **optimal** solution (min or max) |
| Search node | Partial plan | Partial plan plus current value and bound info |
| Main pruning condition | Prefix **cannot be completed validly** | Prefix invalid **or** cannot beat best solution |
| Needs best known solution (incumbent)? | Not needed for feasibility pruning | **Yes** in optimization B&B |
| Needs a bound function? | Not required | **Needs right-direction, safe bound** |
| Can prune still-valid branches? | No, if based solely on feasibility | **Yes**, when bound proves no improvement possible |
| DFS/recursion? | Commonly used | Can use DFS, BFS, best-first, priority queue |
| Guarantees optimality? | Can find optimum if visiting all solutions and comparing | Yes, if pruning with safe bounds and searching properly |
| Main risk | Missing constraint checks, forgetting undo | **Non-optimistic bound**, wrong incumbent update, flipped inequality |

**Key point:** merely naming a function `backtrack` or `branchBound` does not define its nature. You must look at **why branches are discarded in the code**.

## 2. Decision Tree and Solution Prefixes

Consider 0/1 knapsack with n items. Each item i has positive integer weight `w[i]` and non-negative integer value `v[i]`. Non-negative integer capacity C. Each item can be **chosen at most once**. Maximize total value with total weight **at most C**; the empty set is permitted.

A branch corresponds to a sequence of decisions:

~~~text
item 0: take or skip
item 1: take or skip
...
item n-1: take or skip
~~~

The explored state can be written:

`(index, remainingCapacity, currentValue, selectedItems)`

- `index`: next item to decide.
- `remainingCapacity`: remaining capacity.
- `currentValue`: total value taken so far.
- `selectedItems`: items selected in the prefix.

From this node there are at most **two branches**:

1. **Take:** choose item `index` if `w[index] <= remainingCapacity`, updating capacity and value.
2. **Skip:** exclude item `index`, keeping capacity and value unchanged.

A leaf at `index==n` represents a complete item set. If every take step checks capacity, every reached leaf is valid.

**Same decision tree, two different pruning rules:**

- **Plain backtracking** discards only take branches that **exceed capacity**; it still visits all valid extensions.
- **Branch and bound** also skips over-capacity takes, **and** can discard an entire parent node when an upper bound `UB(state)` proves no completion can score better than the incumbent.

This is a fair comparison: same problem, same item order, same branch trial order, differing only in bound pruning.

## 3. Backtracking with Feasibility Pruning: N-Queens Example

In **N-Queens**, place exactly N queens on an N×N board with no two queens attacking along rows, columns, or either diagonal. Standard backtracking places **one queen per row**.

Suppose placing a queen on row `r`, trying column `c`. Check:

~~~text
NOT usedCol[c]
AND NOT usedDiagMain[r-c+N-1]
AND NOT usedDiagAnti[r+c]
~~~

If any of the three resources is occupied, placing a queen at `(r,c)` creates a conflict **right in the prefix**. Queens placed on lower rows can never erase this conflict. Therefore pruning the branch is **safe by infeasibility**, needing no optimal solution or numerical bound.

Pseudocode:

~~~text
PROCEDURE QUEENS(row)
    IF row == N THEN
        solutions <- solutions + 1
        RETURN
    END IF

    FOR col FROM 0 TO N-1 DO
        IF column/diagonal conflict THEN
            CONTINUE  // Prune: prefix is invalid.
        END IF

        MARK(row,col)
        QUEENS(row+1)
        UNMARK(row,col)
    END FOR
END PROCEDURE
~~~

For N=4 there are **2 solutions**, for N=2 there are **0**, and for N=8 there are **92** configurations when counting distinct board coordinates. This problem typically asks to **count or list all solutions**, so stopping or pruning other branches merely because "a solution was already found" would make the count **wrong**.

**Choose–descend–undo is backtracking.** A DFS-based B&B program can share these exact steps, adding an **optimality bound check** before branching.

## 4. Incumbent and Bound: Components Forming Branch and Bound

### Incumbent: Best Solution Found So Far

The **incumbent** is the **value of the best complete, valid solution** known so far:

- For **maximization**, denoted `best`; it is a **lower bound on the global optimum** because at least one solution already achieves `best`.
- For **minimization**, `best` is an **upper bound on the global optimum** because a feasible plan of cost `best` already exists.

In 0/1 knapsack, **the empty set is valid with value 0**, so `best=0` is a safe incumbent when all values are non-negative. When a leaf with a larger value is found, update `best`.

**Never** treat an incomplete or constraint-violating plan as an incumbent. If `best` is updated with an **unachievable** value, the algorithm can prune away all truly optimal solutions.

### Upper Bound: Upper Limit for Maximization

For a node `u`, `UB(u)` satisfies:

`OPT(u) <= UB(u)`

where `OPT(u)` is the highest value **achievable by a valid complete solution inside branch `u`**. The upper bound is allowed to be **optimistic**, i.e., higher than actually achievable, yet **never lower than** the branch's optimum.

If `UB(u) <= best`, **no solution in the branch can improve the incumbent**. We discard the entire branch while preserving the **final optimal value**.

~~~text
IF UB(node) <= best THEN
    PRUNE ENTIRE SUBTREE
END IF
~~~

If **all tied optimal solutions** must be listed, `<=` is no longer suitable for deleting branches scoring equal to `best`: a branch might contain **another solution also achieving `best`**. When all tied optima are needed, use `UB < best` or additional counting/reconstruction mechanisms.

### Lower Bound: Lower Limit for Minimization

For minimization, use lower bound `LB(u)` satisfying:

`LB(u) <= OPT_COST(u)`

where `OPT_COST` is the lowest cost achievable from branch `u`. If `LB(u) >= bestCost`, the branch cannot improve the current minimum-cost solution, so it can be pruned.

| Objective | Branch bound | Pruning condition when one optimum suffices |
| --- | --- | --- |
| **Maximize value** | **Upper** bound `UB>=optimum of subtree` | `UB<=bestValue` |
| **Minimize cost** | **Lower** bound `LB<=optimum cost of subtree` | `LB>=bestCost` |

**Do not flip signs.** Using a bound **too low** for maximization can kill the branch holding the optimum; using a bound **too high** for minimization is likewise wrong.

## 5. Valid Prunes That Differ from Bound Pruning

Several examples:

**Prune for constraint violation:** already selected items totaling weight 8 when `C=7`. Because taken items cannot be dropped in the same branch and future steps can only add or skip, total weight cannot shrink. The branch fails immediately; this is feasibility pruning.

**Prune for impossibility to finish:** two unfilled rows remain yet only one usable column remains, so two queens cannot be placed in distinct columns. Even if already-placed queens do not conflict, proving completion is impossible is still **feasibility pruning**.

**Prune for inability to improve value:** incumbent is 13. A knapsack branch has current total value 8 and is completely valid, yet a safe upper bound gives `UB=12`. Since `12<13`, the branch can still finish validly yet **cannot beat 13**. This is **branch-and-bound**.

**Do not prune merely for low current score:** incumbent is 13, current branch value is 5, yet an item of value 100 remains with enough capacity; pruning on `currentValue<13` is wrong.

## 6. Safe Upper Bound for 0/1 Knapsack via Fractional Relaxation

We need a way to compute `UB` guaranteed **never below** the best value achievable by any remaining 0/1 choices.

A tight, well-known method is the **fractional knapsack relaxation**:

> Allow taking a **fraction** of an item, even though the original problem permits only whole items.

The 0/1 feasible set is a **subset** of plans allowing fractional items. Hence the fractional optimum is **no smaller than** the 0/1 optimum. This is a safe upper bound.

### Ordering by Value per Unit Weight

Sort items by **descending `value/weight`**. At a node after processing items before `index`, take remaining capacity `R` and current value `V`. To build the bound:

1. Consider each unprocessed item in descending `value/weight` order.
2. If the item fits remaining capacity, add its **full** value to the bound and reduce capacity.
3. If the item is too heavy, add the **proportional value** for the remaining capacity and stop.
4. If no capacity remains, stop.

Pseudocode:

~~~text
FUNCTION FRACTIONAL_UPPER_BOUND(index, remaining, value)
    bound <- value
    room <- remaining

    FOR j FROM index TO n-1 DO
        IF room == 0 THEN BREAK END IF

        IF weight[j] <= room THEN
            bound <- bound + value[j]
            room <- room - weight[j]
        ELSE
            bound <- bound
                   + value[j] * room / weight[j]
            BREAK
        END IF
    END FOR

    RETURN bound
END FUNCTION
~~~

This is optimal for the fractional problem when ratios are sorted accurately, because choosing units of weight with **higher value first** never decreases total value compared to replacing them with lower-ratio units.

### Integer Bound Computation to Avoid Rounding Bugs

In the Java example, both weights and values are valid non-negative `int`s (weights positive). Total value is stored in `long`. Instead of `double` and direct comparison, the algorithm rounds **up** the fractional value part:

`ceil(remaining * item.value / item.weight)`

and adds via `Math.addExact`. Because an integer solution's total value is an integer, rounding up remains an **upper bound**. Rounding **down** or using floats rounded below the mathematical value can make the bound **too low** and wrongly prune an optimal branch.

Example with remaining items already sorted by ratio:

~~~text
Remaining capacity = 5
Item A: weight=4, value=7
Item B: weight=5, value=8

Take A entirely: bound += 7, room = 1.
Take 1/5 of B:   bound += 8/5 = 1.6.
Exact fractional bound = currentValue + 8.6.
Integer optimistic bound = currentValue + ceil(8.6).
~~~

If the fractional bound is `8.6` plus integer current value, the ceiling integer bound is `currentValue+9`. This can be looser than the exact bound, yet never corrupts the answer.

**Note:** fractional division here is used **solely to decide whether to prune**. The algorithm still may only take **the whole item or skip it completely**. Never update the incumbent with a fractional solution because it can be invalid for 0/1 knapsack.

### A Simpler Yet Usually Weak Bound

`UB = currentValue + sum(value of all remaining items)`

is a safe upper bound when all values are non-negative: it **completely ignores capacity**, pretending every item can be taken. Yet because it is overly optimistic, it is usually large and prunes few branches. B&B does not require the fractional bound; it requires only a **valid bound**, and efficiency depends on bound **tightness** versus computation cost.

## 7. Comparing on the Same Knapsack Example

Consider items:

| Item (original ID) | Weight | Value | Value/weight |
| ---: | ---: | ---: | ---: |
| 0 | 2 | 5 | 2.50 |
| 1 | 3 | 4 | 1.33 |
| 2 | 4 | 7 | 1.75 |
| 3 | 5 | 8 | 1.60 |

Capacity `C=7`. Both algorithms in the program sort items by descending ratio, i.e., decision order:

`[0,2,3,1]`

Both traverse the **take branch first, then the skip branch**, aiming to find high-value solutions early.

**Optimal result:** take items 0 and 3, weight `2+5=7`, value `5+8=13`. Each item is taken at most once.

### Pure Backtracking Model

For each item, check whether the **take** branch fits `remainingCapacity`:

- If it exceeds, skip that take branch as **invalid**.
- If it fits, descend.
- Even after finding the value-13 solution, still explore remaining parts **without bound-based pruning**.

A full unpruned tree has at most `2^(n+1)-1` nodes, including internal nodes and leaves. On this problem, skipping over-capacity choices immediately, the demo backtracking **visits 22 nodes** and skips **5 invalid take attempts**.

### Branch-and-Bound Model

Once `best` exists, before branching at a node, compute `UB` from unprocessed items (allowing fractions). If `UB<=best`, **skip both child branches**, even if some choices inside them remain valid.

With the same item order and take-before-skip order, the demo B&B:

- Visits **10 nodes**.
- Skips **3 over-capacity take attempts**.
- Prunes **2 subtrees** early because the upper bound cannot beat `best`.
- Still returns **13**, picking items **[0,3]**.

These counts hold for **this program's specific sort order, traversal order, node definition, and pruning rule**. Changing branch order or initial incumbent changes visited node counts, **yet must never change the optimal value**.

### Why Can Pruning a Valid Node Be Right?

A prefix like "took item 0, skipped item 2" can by itself be completely valid. Even so, if adding even the **best score under the fractional model** fails to beat the already-known `best`, there is no reason to go deeper looking for a higher value.

The difference is not in being able to **check whether a choice is valid**. B&B adds the ability to **prove the entire remainder of a branch has no chance to improve the objective**.

## 8. Pseudocode of Both Versions on the Same Binary Tree

### Feasibility-Pruning Backtracking Only

~~~text
best <- 0

PROCEDURE BACKTRACK(i, remaining, value)
    IF i == n THEN
        best <- MAX(best, value)
        RETURN
    END IF

    IF weight[i] <= remaining THEN
        BACKTRACK(i+1, remaining-weight[i],
                     value+valueOfItem[i])
    ELSE
        // Take branch invalid: skip this specific choice.
    END IF

    BACKTRACK(i+1, remaining, value) // Skip item i.
END PROCEDURE
~~~

This algorithm solves optimally because it **explores all valid subsets** and keeps the largest value. Yet lacking an objective bound, it cannot skip valid subsets **guaranteed worse than `best`** before reaching leaves.

### Adding the Branch-and-Bound Condition

~~~text
best <- 0

PROCEDURE BRANCH_AND_BOUND(i, remaining, value)
    IF i == n THEN
        best <- MAX(best, value) // Valid complete solution.
        RETURN
    END IF

    optimistic <- SAFE_UPPER_BOUND(i, remaining, value)
    IF optimistic <= best THEN
        RETURN // Prune branch even though valid solutions may exist.
    END IF

    IF weight[i] <= remaining THEN
        BRANCH_AND_BOUND(i+1, remaining-weight[i],
                           value+valueOfItem[i])
    END IF

    BRANCH_AND_BOUND(i+1, remaining, value)
END PROCEDURE
~~~

**Proof of optimality preservation on pruning:** `best` is a value **already achieved by a complete solution**. Since UB is a **safe upper bound** over all extensions of node `u`, if `UB(u)<=best`, every complete solution of `u` has value `<=best`. Hence discarding branch `u` cannot lose a solution with value **greater than `best`**. Unpruned branches continue exploring both take/skip choices; whenever a better solution is found, `best` updates. The final result is optimal.

**Termination:** index `i` increases by 1 per call, so depth never exceeds `n`. Each node has at most two children, so the tree is finite; both algorithms terminate.

## 9. Java 17+ — Execution Comparison Program

The file below contains **two solvers** sharing the same data model and branch order. The sole difference during search expansion is the `useBound` flag: B&B computes and applies the fractional bound, while the plain version **prunes only over-capacity choices**.

The program also includes `countNQueens` to illustrate a problem needing only **feasibility checks**, `verifyResult` to validate chosen items, and `crossCheck` comparing both solvers across 200 fixed-seed small inputs.

Data limits: `capacity>=0`, `weights[i]>0`, `values[i]>=0`, weights and values are `int`. Ratios are sorted using `long` cross-products to avoid `double` errors; products of two max positive `int`s still fit in `long`. Sums and bounds use `Math.addExact` to **fail on overflow** instead of silently using corrupted numbers.

Create **`BacktrackingVsBranchBoundDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;
import java.util.Random;

public class BacktrackingVsBranchBoundDemo {
    record Item(int id, int weight, int value) {}

    record Result(long bestValue, List<Integer> items,
                  long visited, long invalidTake,
                  long boundPruned) {}

    private static final class Solver {
        final Item[] items;
        final boolean useBound;
        final boolean[] chosen;
        final boolean[] bestChosen;

        long best = 0L;
        long visited = 0L;
        long invalidTake = 0L;
        long boundPruned = 0L;

        Solver(Item[] items, boolean useBound) {
            this.items = items;
            this.useBound = useBound;
            chosen = new boolean[items.length];
            bestChosen = new boolean[items.length];
        }

        // Upper bound for 0/1 via fractional knapsack relaxation.
        // items array is already sorted descending by value / weight.
        long upperBound(int index, int room, long value) {
            long upper = value;

            for (int j = index; j < items.length && room > 0; j++) {
                Item item = items[j];
                if (item.weight() <= room) {
                    upper = Math.addExact(upper, item.value());
                    room -= item.weight();
                } else {
                    // Round UP so the upper bound is never underestimated.
                    long numerator = (long) room * item.value();
                    long fractionalCeiling =
                            (numerator + item.weight() - 1L)
                            / item.weight();
                    upper = Math.addExact(upper, fractionalCeiling);
                    break;
                }
            }
            return upper;
        }

        void search(int index, int room, long value) {
            visited++;

            if (index == items.length) {
                if (value > best) {
                    best = value;
                    System.arraycopy(chosen, 0, bestChosen, 0,
                                     chosen.length);
                }
                return;
            }

            if (useBound && upperBound(index, room, value) <= best) {
                boundPruned++;
                return;
            }

            Item item = items[index];

            // TAKE branch first: check feasibility.
            if (item.weight() <= room) {
                chosen[index] = true;
                search(index + 1, room - item.weight(),
                       Math.addExact(value, item.value()));
                chosen[index] = false;
            } else {
                invalidTake++;
            }

            // SKIP branch is always feasible.
            search(index + 1, room, value);
        }

        Result result() {
            List<Integer> selected = new ArrayList<>();
            for (int i = 0; i < items.length; i++) {
                if (bestChosen[i]) {
                    selected.add(items[i].id());
                }
            }
            Collections.sort(selected);
            return new Result(best, List.copyOf(selected),
                              visited, invalidTake, boundPruned);
        }
    }

    public static Result solve(int[] weights, int[] values,
                               int capacity, boolean useBound) {
        Objects.requireNonNull(weights, "weights");
        Objects.requireNonNull(values, "values");
        if (capacity < 0 || weights.length != values.length) {
            throw new IllegalArgumentException("Invalid dimensions");
        }

        Item[] items = new Item[weights.length];
        for (int i = 0; i < weights.length; i++) {
            if (weights[i] <= 0 || values[i] < 0) {
                throw new IllegalArgumentException(
                        "Weight positive, value nonnegative");
            }
            items[i] = new Item(i, weights[i], values[i]);
        }

        // Descending ratio, exact cross-product comparison.
        Arrays.sort(items, (a, b) -> {
            long lhs = (long) a.value() * b.weight();
            long rhs = (long) b.value() * a.weight();
            int cmp = Long.compare(rhs, lhs);
            return cmp != 0 ? cmp : Integer.compare(a.id(), b.id());
        });

        Solver solver = new Solver(items, useBound);
        solver.search(0, capacity, 0L);
        return solver.result();
    }

    private static void verifyResult(Result result,
                                     int[] weights, int[] values,
                                     int capacity) {
        boolean[] seen = new boolean[weights.length];
        long usedWeight = 0L;
        long totalValue = 0L;

        for (int id : result.items()) {
            if (id < 0 || id >= weights.length || seen[id]) {
                throw new AssertionError("Duplicate/invalid item");
            }
            seen[id] = true;
            usedWeight += weights[id];
            totalValue = Math.addExact(totalValue, values[id]);
        }

        if (usedWeight > capacity ||
                totalValue != result.bestValue()) {
            throw new AssertionError("Invalid solution");
        }
    }

    private static void show(String label, Result result) {
        System.out.println(label + "=" + result.bestValue()
                + " items=" + result.items()
                + " visited=" + result.visited()
                + " invalidTake=" + result.invalidTake()
                + " boundPruned=" + result.boundPruned());
    }

    private static long queensDfs(int row, int n,
                                  boolean[] cols,
                                  boolean[] down, boolean[] up) {
        if (row == n) {
            return 1L;
        }

        long ways = 0L;
        for (int c = 0; c < n; c++) {
            int d1 = row - c + n - 1;
            int d2 = row + c;

            if (cols[c] || down[d1] || up[d2]) {
                continue; // Prune only because position is INVALID.
            }

            cols[c] = down[d1] = up[d2] = true;
            ways += queensDfs(row + 1, n, cols, down, up);
            cols[c] = down[d1] = up[d2] = false;
        }
        return ways;
    }

    public static long countNQueens(int n) {
        if (n < 1 || n > 12) {
            throw new IllegalArgumentException("Use 1 <= n <= 12");
        }
        return queensDfs(0, n, new boolean[n],
                new boolean[2 * n - 1],
                new boolean[2 * n - 1]);
    }

    private static void crossCheck() {
        Random random = new Random(2026L);

        for (int test = 0; test < 200; test++) {
            int n = random.nextInt(9);
            int capacity = random.nextInt(16);
            int[] weights = new int[n];
            int[] values = new int[n];

            for (int i = 0; i < n; i++) {
                weights[i] = 1 + random.nextInt(8);
                values[i] = random.nextInt(16);
            }

            Result plain = solve(weights, values, capacity, false);
            Result bounded = solve(weights, values, capacity, true);

            verifyResult(plain, weights, values, capacity);
            verifyResult(bounded, weights, values, capacity);

            if (plain.bestValue() != bounded.bestValue()) {
                throw new AssertionError("Wrong bound at test " + test);
            }
            if (bounded.visited() > plain.visited()) {
                throw new AssertionError("Unexpected node count");
            }
        }

        System.out.println("crossCheck=PASS (200 cases)");
    }

    public static void main(String[] args) {
        int[] weights = {2, 3, 4, 5};
        int[] values = {5, 4, 7, 8};

        Result plain = solve(weights, values, 7, false);
        Result bounded = solve(weights, values, 7, true);
        verifyResult(plain, weights, values, 7);
        verifyResult(bounded, weights, values, 7);

        show("plain", plain);
        show("bounded", bounded);
        System.out.println("sameBest=" +
                (plain.bestValue() == bounded.bestValue()));

        show("tie", solve(new int[]{2, 2},
                new int[]{5, 5}, 2, true));
        show("zeroCapacity", solve(new int[]{2, 3},
                new int[]{5, 4}, 0, true));
        show("empty", solve(new int[0], new int[0], 4, true));

        System.out.println("queens2=" + countNQueens(2));
        System.out.println("queens4=" + countNQueens(4));
        System.out.println("queens8=" + countNQueens(8));

        crossCheck();
    }
}
~~~

Compile/run with **JDK 17 or later**:

~~~bash
javac BacktrackingVsBranchBoundDemo.java
java BacktrackingVsBranchBoundDemo
~~~

**Deterministic output:**

~~~text
plain=13 items=[0, 3] visited=22 invalidTake=5 boundPruned=0
bounded=13 items=[0, 3] visited=10 invalidTake=3 boundPruned=2
sameBest=true
tie=5 items=[0] visited=4 invalidTake=1 boundPruned=1
zeroCapacity=0 items=[] visited=1 invalidTake=0 boundPruned=1
empty=0 items=[] visited=1 invalidTake=0 boundPruned=0
queens2=0
queens4=2
queens8=92
crossCheck=PASS (200 cases)
~~~

### Interpreting the Counters

- `visited`: number of `search` calls, **including** leaves and nodes pruned immediately upon entry by bound. Unspawned over-capacity take branches are **not counted as `visited`**.
- `invalidTake`: number of take attempts skipped because the item did not fit `room`. This is **feasibility pruning**, not bound pruning.
- `boundPruned`: number of times **an entire subtree** stopped at a visited node because `UB<=best`; occurs only when `useBound=true`.
- `plain` and `bounded` both reach value 13 with item set `[0,3]`; the difference lies in **explored node count**.
- `tie`: two identical items `(2,5)`, capacity 2. The program returns any one optimal solution and tries take first, so it selects original item 0.
- `zeroCapacity`: empty set has value 0, so `best=0` is already a valid incumbent. The root bound is also 0, so B&B can prune right away without going to leaves.
- `empty`: no items; root is simultaneously a leaf, returning 0.
- `queens2/4/8`: **feasibility-pruning backtracking** counting 0, 2, 92 solutions respectively, with no incumbent or optimization bound.
- `crossCheck`: across 200 fixed-seed small datasets, confirms both approaches give identical optimal values and returned solutions have no duplicate items or capacity violations; failures throw `AssertionError` rather than printing PASS.

**Node counts depend on traversal order.** The program fixes descending-ratio item order and take-first. Changing order can find better incumbents earlier or later, changing `visited` and `boundPruned`. Optimal value **must never change** as long as the algorithm and bound remain valid.

## 10. Why Is the Fractional Bound Safe in This Program?

**Step 1:** at a node, unconsidered items are those from `index` to `n-1` in descending `value/weight` order.

**Step 2:** 0/1 restricts selection to `0` or `1` of each item. Fractional relaxes this to `0<=x_i<=1`, so every valid 0/1 choice is also a valid fractional choice.

**Step 3:** for a fractional problem with one weight limit and non-negative values, taking items in descending ratio until capacity is exhausted (possibly taking a fraction of the last item) reaches the fractional optimum. Hence this result is **greater than or equal to** every 0/1 value achievable from the node.

**Step 4:** the program rounds the last fractional value part **up** to an integer. This only **raises or preserves** the bound, preventing accidental pruning from rounding down.

**Step 5:** pruning occurs only when this upper bound `<=best`, while `best` starts from the valid empty set and grows only at **complete leaves**. Thus no solution in a pruned branch can **improve** the current `best`.

You could use a very wide bound (such as summing all remaining values) and stay right, though with less pruning. Conversely, an overly low "bound" often prunes more yet **is no longer an exact optimization algorithm**.

### Invalid Bound Counterexample

`best=10` from a valid solution. A node has capacity 4 left and **two items** each `(weight=2,value=6)`. Both items can be taken together for 12. If someone defines an "upper bound" by adding only the **value of the single largest remaining item**:

~~~text
wrongBound = currentValue + maxRemainingSingleItemValue
           = 0 + 6
           = 6
~~~

and prunes because `6<=10`, the algorithm discards a branch holding solution **12**. Value 6 is **not an upper bound**, because it forgot the possibility of choosing **multiple items** in the remainder.

Lesson: a function named `upperBound` that is **not proven always >= the branch's optimum** must never be used to eliminate branches.

## 11. Complexity and Memory

### Plain 0/1 Knapsack Backtracking

There are n binary decisions. In the worst case (large enough capacity), the full tree has `2^(n+1)-1` nodes. Each node does `O(1)` work, giving **`O(2^n)`** time, excluding item sorting and solution output. In the program both solvers sort items in `O(n log n)` for a fair comparison; sorting is unnecessary for plain backtracking's correctness.

### 0/1 Knapsack Branch and Bound

B&B can prune many subtrees, yet **does not guarantee always pruning many**. At each unpruned node, it computes the fractional bound by scanning up to `O(n)` remaining items; hence a simple upper bound is:

- **`O(n log n)`** to sort items.
- **`O(n·2^n)`** for worst-case search, since an `O(n)` bound can run at `O(2^n)` nodes.

In practice, with tight bounds and an early strong incumbent, visited nodes can drop sharply. Yet computing bounds has **its own cost**, so B&B does not always beat simple backtracking on small inputs or inputs where little pruning occurs.

### Memory

Both DFS solvers in the program need:

- Sorted item array: `O(n)`.
- Two Boolean arrays `chosen`, `bestChosen`: `O(n)`.
- Recursion stack of max depth n: `O(n)`.

Total auxiliary memory is **`O(n)`** (excluding other input/output data). A B&B implementation using a **priority queue** for best-first search can store many unexpanded nodes, even exponentially many; never assume every B&B organization uses only `O(n)` space.

### When Objectives and Bounds Don't Help

If `best` stays very low or bounds are too optimistic, `UB<=best` rarely triggers. B&B still explores nearly the entire tree while paying bound computation overhead. Therefore examine **pruned ratio, bound cost, wall-clock time, and memory** on your actual dataset rather than assuming B&B is always better.

## 12. Improving B&B While Preserving Correctness

### 12.1. Finding a Good Incumbent Early

An initial valid solution can be built **greedily**: iterate items by ratio and take whole items that fit. Though greedy is not always optimal, its selected set is a **valid solution**, so total value is a safe incumbent. If the initial incumbent is high, low-bound branches get pruned sooner.

Mandatory requirement: **the greedy solution must actually be feasible**. Never put a **fractional** value in as the incumbent, because no 0/1 item set may exist achieving that value.

### 12.2. Choosing Good Branch Order

In value maximization, trying **take before skip** on high-ratio items can reach good solutions earlier, though never treat that as a global guarantee. Branch order can change node counts and speed; it **must never omit valid choices** that the algorithm must examine unless eliminated by a safe bound.

### 12.3. Tight Bounds That Compute Quickly

A bound closer to the subtree's true optimum usually prunes better, yet may take longer. Balance the tradeoff:

- Very cheap yet loose bound: sum all remaining item values.
- Tighter bound: fractional knapsack.
- More complex bound: incorporate extra constraints or stronger relaxations when multiple conditions apply.

Never use a strong bound that is **unproven**. An invalid bound makes the algorithm return wrong answers seemingly very fast.

### 12.4. DFS, BFS, and Best-First

Branch and bound does not require recursive DFS. You can use:

- **DFS:** lower frontier memory, easy state storage and undo, can find a complete solution early.
- **BFS:** expands by depth, needs a queue of unprocessed nodes.
- **Best-first:** prioritizes the node with the most attractive bound, usually via priority queue; can speed up finding the optimum on some problems at higher memory cost.

The core requirement remains **safe bounds**, **feasible incumbent**, and never missing extensions capable of beating the incumbent.

## 13. Relation to Other Techniques

### Backtracking Can Solve Optimization Problems

A program **without bounds** that explores all valid solutions and takes the largest value still solves optimization problems correctly. Thus the statement "backtracking cannot solve optimization" is **false**. More accurately: backtracking checking only feasibility **lacks pruning based on objective improvement potential**, so it may do more work.

### Branch-and-Bound Is Not Dynamic Programming

**Dynamic programming** typically merges equivalent states into one subproblem and reuses results. **Branch and bound** typically prunes branches using optimization bounds and an incumbent. The two mechanisms differ and can be **combined** if states and dominance conditions are strong enough.

For instance, 0/1 knapsack DP using a capacity array has `O(nC)` time and `O(C)` memory for non-negative integer weights under standard specs. For small C, DP is usually simpler and steadier than DFS B&B. For huge C when a strong bound prunes heavily, B&B can be more suitable.

### Branch-and-Bound Differs from Beam Search

**Beam search** keeps only K "promising" nodes by heuristic. Dropping nodes solely for exceeding K carries **no optimality guarantee** unless supplemented with a proof. B&B eliminates nodes when a **valid inequality** proves they cannot beat `best`; kept node count is not arbitrarily capped.

### Branch-and-Bound Combined with Constraint Pruning

In many scheduling, TSP, or assignment problems, a node may be discarded because:

- It is already **invalid** under constraints.
- It is still valid, yet a **cost lower bound** cannot beat the best solution's cost.
- Another state **dominates** it under a proven dominance relation.

These are distinct pruning reasons. They can be combined, yet each requires its **own correctness condition**.

## 14. Typical Mistakes

1. **Calling every recursive try-and-erase algorithm B&B.** Without an objective bound and incumbent, it is just backtracking/DFS under those conditions.
2. **Assuming B&B always needs a priority queue.** DFS B&B is also valid.
3. **Thinking backtracking cannot find optima.** It can visit all solutions and take `best`, just typically with less pruning.
4. **Pruning because current value is below `best`**, even when high-value items remain ahead.
5. **Using a quantity that is not a safe upper/lower bound**, discarding the branch with the optimum.
6. **Flipping bound direction:** maximization uses upper bounds, minimization uses lower bounds.
7. **Setting incumbent to an incomplete solution's value** or a constraint-violating plan.
8. **Setting incumbent to a fractional solution in 0/1.** Fractional values should only serve as upper bounds.
9. **Using floats with downward rounding error** without guaranteeing UB never falls below the true optimum.
10. **Pruning `UB<=best` when all tied optimal solutions must be listed.** Can erase other solutions sharing the same value.
11. **Counting an incomplete prefix as a solution** in N-Queens or combinatorial problems.
12. **Forgetting to undo after recursion**, polluting sibling branches.
13. **Allowing over-capacity item takes**, then updating `best` with an invalid solution.
14. **Trying the same item multiple times in 0/1**, by failing to increment `index` properly.
15. **Assuming a UB value is necessarily achievable.** It may come from allowing fractions, hence infeasible in the original problem.
16. **Confusing visited nodes with pruned branches.** An unspawned take branch is not a `visited` node; define counters explicitly.
17. **Confusing fewer nodes with faster actual runtime.** Bound computation has a cost.
18. **Concluding polynomial time because one example pruned heavily.** Worst cases can still be exponential.
19. **Ignoring branch-order effects**, then comparing node counts of two differently ordered versions as a fair benchmark.
20. **Assuming every backtracking task needs bounds** even when the problem only counts all solutions with no optimization criterion.
21. **Confusing feasibility pruning with quality pruning:** a still-feasible branch can still be pruned by B&B.
22. **Failing to test 0 items or 0 capacity**, leaving the incumbent improperly initialized.

## 15. Practice Exercises with Solutions

**Question 1.** In N-Queens, two queens share a diagonal. Why is the branch pruned? **Answer:** unrepairable feasibility violation regardless of placing more queens; that is backtracking pruning.

**Question 2.** Maximization has `best=20`; a still-feasible branch has `UB=17`. Can it be pruned? **Answer:** yes, if 17 is a **valid upper bound** on all completions in the branch, since it cannot beat 20.

**Question 3.** Cost minimization has `incumbent=50` and lower bound `LB=55`. Can it be pruned? **Answer:** yes, if LB is valid; every solution in the branch costs at least 55 and cannot beat 50.

**Question 4.** In maximization, current value is 5, `best=13`. Can we prune immediately? **Answer:** no. A remaining item could bring value 100; we need an upper bound over extensions.

**Question 5.** Why does allowing fractional items give an upper bound for 0/1 knapsack? **Answer:** relaxation expands the feasible set; the optimum over a wider set is no smaller than the optimum over the 0/1 set.

**Question 6.** `C=7` and items `(2,5),(3,4),(4,7),(5,8)`. What is the 0/1 optimum? **Answer:** 13, selecting items 0 and 3, using weight 7.

**Question 7.** On the same example, how many nodes do the sample plain and B&B solvers visit? **Answer:** plain 22, B&B 10 under this program's item order and take-before-skip order. This is not a universal count for all implementations.

**Question 8.** How many N-Queens configurations exist for `N=4` when reflections are counted separately? **Answer:** 2.

**Question 9.** When counting all N-Queens solutions, can remaining branches be pruned after finding the first solution? **Answer:** no. That suits **finding one solution**, not counting all solutions.

**Question 10.** Two remaining items each weigh 2 with value 6; `room=4` and `current=0`. Is a bound of "largest single item value" equal to 6 valid? **Answer:** no; both can be taken for value 12. Such a bound underestimates and can prune wrongly.

**Question 11.** Why is `ceil` rounding on the fractional part in the upper bound safe for integer values? **Answer:** rounding up cannot decrease the bound; hence it stays `≥` the 0/1 optimum.

**Question 12.** A branch has `UB==best` and the problem asks only for the **optimal value**. Can it be pruned? **Answer:** yes, because the branch cannot produce a value **strictly greater than** `best`.

**Question 13.** If the problem asks to **list all optimal solutions**, can we prune immediately at `UB==best`? **Answer:** no, because the branch may contain another solution tying the incumbent.

**Question 14.** All item values are 0. Can B&B prune right at the root? **Answer:** yes, because the empty set is a valid solution of value 0 and the root upper bound is also 0.

**Question 15.** If a heuristic keeps only the top 10 branches without proving bounds, is optimality still guaranteed? **Answer:** no. That is approximate pruning, not exact B&B.

**Question 16.** Why can B&B node counts change when flipping take/skip order? **Answer:** order affects when a strong incumbent is found; the earlier a strong incumbent appears, the more bounds fail to exceed it.

**Question 17.** If knapsack can reach the exact optimum even without B&B, why use B&B? **Answer:** to cut down explored branches via safe bounds when the search tree is huge and bounds are tight enough.

**Question 18.** Can backtracking and branch-and-bound use the same DFS function? **Answer:** yes. A B&B DFS function simply adds a bound check to backtracking DFS while keeping choose/descend/undo.

## 16. Checklist for Choosing Branch Pruning

1. **Does the problem ask for one solution, counting all solutions, or an optimal solution?** Never apply best-based pruning when all solutions must be kept without checking counting rules.
2. **Does state fully describe remaining work?** Index, position, resources, chosen decisions.
3. **Which conditions are unrepairably invalid?** Place feasibility pruning there.
4. **For optimization, is the incumbent complete and feasible?** Never use scores of fake plans.
5. **Maximization or minimization?** Max uses upper bounds, min uses lower bounds.
6. **Is the bound proven valid for all completions of the branch?** Never merely guess optimistically by intuition.
7. **Are arithmetic errors, overflow, and rounding handled?** Avoid bounds below the true optimum.
8. **Does the pruning inequality match the output contract?** `<=` when one optimum suffices, while tied optima require saving/counting.
9. **Does branch order favor finding good solutions early?** This optimizes performance without altering correctness.
10. **When using DFS, is undo performed accurately?** Never let one branch alter another branch's choices.
11. **Was it compared against reference backtracking/DP on small data?** Check both solution and value.
12. **Was the worst case analyzed?** B&B can still take exponential time.
13. **Were `visited`, `invalidTake`, and `boundPruned` measured accurately?** These numbers measure distinct events.

**Key takeaway:** pruning **for infeasibility** proves a partial solution **can never become a valid solution**; pruning **for branch and bound** proves a partial solution **can never become a solution better than one already held**. Both require sound reasoning, yet only the second demands **an incumbent and a safe optimization bound**.
