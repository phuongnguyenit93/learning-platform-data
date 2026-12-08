# Proving That Optimal Solutions Are Never Pruned in Branch and Bound

## 1. Fast Pruning Is Good, but Optimality Must Be Preserved

**Branch and Bound (B&B)** is a technique for searching optimal solutions in large combinatorial spaces. We divide the problem into **branches** corresponding to undecided choices, while using **bounds** to conclude that certain branches cannot improve upon an already known solution. As a result, we do not need to expand the entire search tree.

The most important question is not "how many branches were pruned," but:

> **How do we prove that every discarded branch contains no solution better than the best feasible solution already found?**

If the bound is wrong, a program may run very fast and return a valid solution, yet **not an optimal one**. A single small counterexample suffices to show the algorithm mistakenly pruned the branch containing the best answer.

Two goals must be distinguished:

1. **Find the optimal value and at least one solution achieving it.** When a branch can only produce solutions **equal to or worse than** the current solution, we can discard it.
2. **List or count all optimal solutions.** When a branch can produce solutions **equal to** the current solution, it must not be discarded merely for not improving the value, if tied solutions still need to be recorded.

This lesson establishes general proofs for both **min/max** forms, then implements a complete Java 17 example for **profit-maximizing 0/1 knapsack**. The upper bound uses the **fractional knapsack relaxation**, computed with exact integer arithmetic to avoid floating-point rounding errors. We also use brute force as an **independent oracle** to verify many test cases.

## 2. Three Concepts to Keep Separate: State, Feasible Solution, Bound

### 2.1. State and Its Completions

A state `s` describes the fixed decisions (e.g., some items selected or excluded) together with remaining resources. Denote:

\[
\mathcal{F}(s)
\]

as the set of all **complete, feasible solutions** obtainable by continuing from state `s`.

The root state corresponds to no decisions made yet. Two branches, "take" and "skip" an item, create child states. If every feasible solution corresponds to at least one path in the search tree, we say **branching is complete**.

A branch can be safely eliminated due to:

- **Infeasibility:** it can no longer be completed into a valid solution (e.g., weight limit already exceeded when only positive weights can be added later).
- **Non-improving bound:** even the branch's ideal outcome is no better than the feasible solution currently held.
- **Proven dominance:** another state/branch is no worse in all relevant factors and can replace every completion of the discarded branch.

These reasons are **distinct**. Never write a vague rule "branch looks bad" without showing the inequality or mapping guaranteeing safety.

### 2.2. Best Solution Found So Far: Incumbent

The **incumbent** is the best **complete feasible** solution found up to the current moment. Let `I` be the **value** of that solution.

- For **maximization**, `I` is a **global lower bound** on the optimal value `OPT`, since `I\le OPT`.
- For **minimization**, `I` is a **global upper bound** on `OPT`, since `OPT\le I`.

Never update `I` with the score of an **incomplete state** unless that score corresponds to an actually feasible solution. Nor is a score computed from a relaxed problem an **incumbent**, because it might not be achievable in the original problem.

For instance, in profit-maximizing knapsack, if **taking nothing** is allowed and all values are non-negative, the valid empty solution has value `0`. We can initialize `I=0`. If the problem requires picking at least one item, initializing `0` no longer automatically represents a valid solution; the design must change.

### 2.3. Bound at a State

For **maximization**, an upper bound `UB(s)` must satisfy:

\[
\forall x\in\mathcal{F}(s),\quad
f(x)\le UB(s).
\]

For **minimization**, a lower bound `LB(s)` must satisfy:

\[
\forall x\in\mathcal{F}(s),\quad
LB(s)\le f(x).
\]

These are conditions quantified **"for all valid completions."** A formula true only on a few tested cases or coming from a heuristic is not enough to be called a safe bound.

**A tight bound** prunes more branches, yet **a loose bound is still right** as long as the inequality above holds. Conversely, a "very tight bound" that underestimates a branch's potential can prune away the optimal solution.

## 3. Two Pruning Inequalities to Remember

| Problem type | Incumbent `I` | Bound at state `s` | Can prune `s` when only one optimal solution is needed |
|---|---|---|---|
| **Maximization** | Value of current best feasible solution | Upper bound `UB(s)` | **`UB(s)\le I`** |
| **Minimization** | Value of current best feasible solution | Lower bound `LB(s)` | **`LB(s)\ge I`** |

Maximization example:

```text
Incumbent is a feasible solution with score 40.
A branch has upper bound UB = 38.
=> Every solution in the branch has score <= 38 < 40.
=> Discarding the branch cannot lose a solution better than 40.

If UB = 45:
=> The branch might contain scores 41..45; cannot discard yet.
=> UB=45 does NOT guarantee a solution of score 45 exists.
```

Minimization example:

```text
Incumbent is a feasible solution of cost 17.
A branch has lower bound LB = 20.
=> Every solution in the branch costs >= 20 > 17.
=> Safe to discard the branch.

If LB = 9:
=> The branch might contain a solution cheaper than 17; must continue,
   unless an independent elimination proof applies.
```

### Equality and Listing All Optimal Solutions

If only the **optimal value** or **one solution** achieving it is needed, `UB\le I` and `LB\ge I` are safe. A branch yielding `I` does not improve the best value further.

If you want to **list all solutions achieving the optimal value**, you must preserve the ability to discover solutions **equal to** the incumbent. Using value bounds alone:

- Maximization: prune by bound only when **`UB<I`**.
- Minimization: prune by bound only when **`LB>I`**.

Even with strict inequalities, verify that state merging, symmetry breaking, branch selection, and solution recording do not drop solutions required by the specification.

If a **secondary objective** exists—such as "largest profit, then among ties choose smallest weight"—pruning on `UB=I` can lose a solution with **equal profit yet better secondary value**. Define a full objective order, build bounds for the criteria pair, or avoid pruning ties without a proof.

## 4. Formal Proof: Why Doesn't Pruning Lose the Optimal Value?

Consider **maximization**. Suppose:

1. **Complete branching:** every complete feasible solution lies in at least one branch of the tree before pruning.
2. **Feasible incumbent:** `I` is always the value of a valid solution already found.
3. **Valid upper bound:** for every state `s`, every feasible completion `x\in\mathcal{F}(s)` satisfies `f(x)\le UB(s)`.
4. A branch is discarded by bound only if `UB(s)\le I`, or by an independently proven infeasibility/dominance reason.

Suppose a global optimal solution `x^*` exists with value `OPT`. If a branch containing `x^*` is pruned at state `s`, then:

\[
OPT=f(x^*)\le UB(s)\le I.
\]

Yet `I` is the value of a feasible solution, so:

\[
I\le OPT.
\]

Hence:

\[
OPT\le I\le OPT \quad\Longrightarrow\quad I=OPT.
\]

That means **if a branch containing an optimal solution is pruned**, then at that very moment we **already hold** a feasible solution achieving the exact optimal value. Thus the answer's value is unaffected.

If no optimal solution has been found yet, a branch containing any optimal solution **cannot** satisfy `UB(s)\le I` under a valid bound. Combining completeness of branching with termination after finitely many decisions, the algorithm ultimately returns the exact optimal value.

For **minimization**, the symmetric argument gives:

\[
OPT=f(x^*)\ge LB(s)\ge I,
\]

while a feasible incumbent satisfies `OPT\le I`, so `OPT=I`.

**What is proved is:** retaining **the optimal value and at least one optimal solution**. Not necessarily **every** optimal solution, because pruning on equality can discard other optimal solutions.

### Invariants to Maintain Throughout Search

- Incumbent is always **feasible** and monotonic: non-decreasing in max, non-increasing in min.
- Every unexplored branch remains represented in the search tree or was discarded by a safe condition.
- A node's bound covers **all valid completions** of that node, not merely one path currently tried.
- Every branching decision covers all necessary possibilities. When skipping an over-capacity choice, prove no later operation can restore feasibility.
- All values used in bound comparisons are computed **without overflow and without under-rounding** relative to the required inequality.

## 5. Finding Safe Bounds from a Relaxed Problem

A common technique is **relaxation**: permitting more plans than the original problem, so the original solution set is a subset of the relaxed solution set.

Let `F` be the original solution set and `R` be the relaxed solution set:

\[
F\subseteq R.
\]

Then:

- **Max:** `\max_{x\in F}f(x)\le\max_{x\in R}f(x)`. The relaxed optimum is an **upper bound**.
- **Min:** `\min_{x\in R}f(x)\le\min_{x\in F}f(x)`. The relaxed optimum is a **lower bound**.

The decisive condition is that **relaxation adds choices**, never accidentally restricting them. If the "relaxed" set is smaller than the original set, you can obtain an estimate **optimistic in the wrong direction** and prune erroneously.

### An Easy-to-Prove Yet Loose Bound

In profit-maximizing 0/1 knapsack with non-negative values, at a node with profit `p` and unconsidered items having values `v_j\ge0`, we always have:

\[
UB_{\mathrm{sum}}=p+\sum_{j\text{ unconsidered}}v_j.
\]

This is an upper bound because even if every remaining item could be taken (ignoring capacity), profit could not exceed this sum. It is **safe**, yet usually too large and prunes very few branches.

A better bound comes from **fractional knapsack**: keeping capacity limits while allowing fractions of items. The relaxed problem has more choices, so its optimum is no lower than the 0/1 optimum. This is the example implemented in Java.

## 6. Detailed Example: Profit-Maximizing 0/1 Knapsack

Given `n` items. Item `i` has:

- Weight `w_i>0`.
- Profit `v_i\ge0`.
- Knapsack capacity `C\ge0`.

Choose index set `X` such that:

\[
\sum_{i\in X}w_i\le C,
\]

maximizing:

\[
\sum_{i\in X}v_i.
\]

Each item can be chosen at most once. **The empty set is valid**, with weight `0` and profit `0`. If `C=0`, since weights are positive, the empty set is the unique solution.

### 6.1. State of the Branch-and-Bound Tree

Sort items by **descending `v_i/w_i` ratio** to compute fractional bounds faster. Sorting changes only **decision order**, not item identity. Each item retains `originalIndex` to return results in input indices.

Recursive state:

```text
dfs(pos, usedWeight, currentProfit)
```

Meaning:

- Decisions (**take/skip**) have been fixed for all items at positions `0..pos-1` in sorted order.
- `usedWeight` is total weight of selected items.
- `currentProfit` is total profit of selected items.
- Items at `pos..n-1` are undecided.
- Global incumbent is the best profit of any valid subset found so far.

At each node, two branches exist:

1. **Take** item `pos` if `usedWeight+w_{pos}\le C`.
2. **Skip** item `pos`.

Both branches cover all valid subsets for this item's choice. Once capacity is exceeded, the take branch is **infeasible** because weights are positive and no future operation removes selected items.

### 6.2. Why Must Fractional Profit Be Used as the Upper Bound?

In the relaxed problem, each item may be taken in proportion `x_i`:

\[
0\le x_i\le1
\]

rather than only `x_i\in\{0,1\}`. We maximize:

\[
\sum v_ix_i
\quad\text{subject to}\quad
\sum w_ix_i\le \text{remaining capacity}.
\]

Every valid 0/1 selection is a valid fractional selection. Therefore:

\[
OPT_{\mathrm{0/1}}(s)
\le OPT_{\mathrm{fractional}}(s).
\]

To solve the fractional problem with positive weights and non-negative values, greedily take items by `v_i/w_i` from highest to lowest, taking whole items while space permits, and taking a **fraction** of the first item that does not fit.

**Proof by exchange:** if a fractional solution allocates weight to a lower-ratio item while a higher-ratio item is not yet exhausted, shifting a small amount of weight from the lower item to the higher item never lowers profit. Repeating this produces a fractional solution in descending ratio order no worse than the original. Thus greedy yields the **fractional optimum**, not the 0/1 optimum.

### 6.3. A Hand-Calculable Example

```text
Original index: 0    1    2    3
Weight:         2    3    4    5
Profit:         3    4    5    8
Capacity C = 8
```

Profit/weight ratios:

```text
Item 3: 8/5 = 1.6
Item 0: 3/2 = 1.5
Item 1: 4/3 ≈ 1.333
Item 2: 5/4 = 1.25
```

At the root, fractional knapsack takes all of item `3` (weight `5`, profit `8`), all of item `0` (weight `2`, profit `3`), leaving `1` unit of capacity to take `1/3` of item `1`, adding `4/3` profit.

Relaxed value:

\[
8+3+\frac43=12+\frac13.
\]

Because every 0/1 solution has **integer** profit, we can safely use a ceiling-rounded integer bound:

\[
UB_{\mathrm{root}}=\left\lceil12+\frac13\right\rceil=13.
\]

This is an upper bound; it **does not claim** a 0/1 subset achieves value `13`. In fact, the optimal solution selects original indices `[1,3]`, with weight `3+5=8` and profit `4+8=12`.

Comparison table:

| Plan | Value | Role |
|---|---:|---|
| Empty set | 0 | Initial feasible incumbent |
| Select indices `[1,3]` | 12 | A feasible 0/1 solution, actually optimal |
| Fractional fill at root | `12+1/3` | Optimum of the relaxed problem |
| Integer bound used in code | 13 | Safe upper bound (looser than exact real) |
| Sum of all profits | 20 | Easy-to-compute yet loose upper bound |

Once a solution of value `12` is known, every branch with `UB\le12` can be pruned if only **one optimal solution** is needed. A branch with `UB=13` cannot be pruned by bound alone, even if it contains no better solution.

## 7. Counterexample: "0/1 Greedy" Bound Is Not an Upper Bound

A very common mistake is solving 0/1 greedily by **taking whole items by ratio** and calling the result an "upper bound."

Consider two items:

```text
C = 3

Item A: weight=2, value=6, ratio=3
Item B: weight=3, value=7, ratio=7/3

0/1 greedy by ratio:
  take A -> remaining capacity 1, cannot take B
  profit = 6

0/1 optimal solution:
  take only B -> profit = 7
```

Value `6` is the profit of **a feasible solution**, i.e., a **lower bound** for **max**, **not an upper bound**. If you used `UB_{\mathrm{wrong}}=6` on a branch capable of reaching `7`, while an external incumbent had value `6`, the wrong rule `UB_{\mathrm{wrong}}\le I` would **prune away optimal solution `7`**.

Conversely, fractional knapsack can take all of item A plus `1/3` weight of B:

\[
6+\frac13\cdot7=8+\frac13.
\]

This bound is at least `7`, preventing wrong pruning above.

**Lesson:** a heuristic often gives a **good feasible solution** to update the incumbent; it does not automatically give a **bound on the opposite side**. For maximization, pruning requires a true **upper bound**. For minimization, pruning requires a true **lower bound**.

## 8. Exact Bound Computation in Java: Avoiding Floating-Point Error and Overflow

### 8.1. Why Use `BigInteger`?

Profits and weights can be large. Comparing two ratios with `double` can lose precision near `long` limits:

```text
vA / wA  vs.  vB / wB
```

We can compare accurately via cross-multiplication:

\[
\frac{v_A}{w_A} \gtreqless \frac{v_B}{w_B}
\iff v_Aw_B \gtreqless v_Bw_A,
\]

since `w_A,w_B>0`. However, multiplying two `long`s directly can overflow. In code, we use `BigInteger` for both products.

When only `r` capacity units remain and a fraction of an item with profit `v` and weight `w` must be taken, fractional profit is:

\[
\frac{vr}{w}.
\]

We add an integer **rounded up exactly**:

\[
\operatorname{ceilDiv}(vr,w)=
\left\lceil\frac{vr}{w}\right\rceil
=\frac{vr+w-1}{w}
\quad\text{(integer division, with }vr\ge0,w>0\text{)}.
\]

Computing the numerator in `BigInteger` avoids overflow and floating-point rounding. **Rounding up never makes the bound smaller than the true fractional value**, so the bound remains safe. It can be slightly looser without causing false pruning.

**Note:** here we construct the bound by summing values of whole items, then adding the **ceiling-rounded** fractional part of the last item. Since at most **one item is taken fractionally** in this greedy algorithm, the formula is clean.

### 8.2. Difference Between Computing a Bound and Updating an Incumbent

- Bound `UB` may rely on a **fractional solution invalid** for 0/1.
- Incumbent `I` updates **only** from an **actually feasible 0/1 subset**.
- Never assign `UB` to `I`.
- Never mechanically call `Math.min`/`Math.max` without checking whether the problem is min or max.
- Never convert `BigInteger` down to `int`/`long` by truncating bits before comparing bounds.

The demo uses `long` for weights and capacity, and `BigInteger` for accumulated profit/bounds, preventing overflow even if total profit exceeds `Long.MAX_VALUE`.

### 8.3. Zero Weights and Negative Values

This example requires `weight>0`, `value>=0`. That is an **implementation precondition**, not the sole definition of 0/1 knapsack:

- Weight `0` leaves ratio `v/w` undefined; zero-weight items must be handled separately or with a different bound design.
- Negative values can invalidate greedy "just fill capacity" arguments. When skipping is allowed, there is normally no reason to take negative-profit items when maximizing profit, yet specification handling must still be proved/coded cleanly.
- Negative capacity is invalid input.
- When whole items are taken and the empty set is valid, maximization with non-negative profits **always has at least one feasible solution**.

Never blindly apply a proof assuming `w_i>0, v_i>=0` to inputs with negative numbers, forced `k`-item counts, or extra constraints unmodeled by the relaxation.

## 9. Complete Java 17+: Correct Branch and Bound with Witness and Brute-Force Tests

The program below includes:

1. `branchAndBound`: profit-maximizing 0/1 knapsack B&B maintaining feasible incumbent and fractional knapsack upper bound.
2. `fractionalUpperBound`: computes bound with exact `BigInteger`; scans undecided items in descending ratio order.
3. `bruteForce`: enumerates all subsets for `n\le20` to find best profit, acting as an **independent oracle** free of bounds.
4. `verifyAnswer`: confirms returned indices are non-duplicate, total weight is valid, and actual profit equals the reported value.
5. `main`: tests sample cases, boundary cases, huge profits, and **300 fixed-seed random tests** comparing B&B against brute force.

**Tie-breaking rule:** the example updates the solution only on **strictly greater profit**. With multiple optima, the function returns **one solution**, without promising smallest weight or lexicographic order. For clarity, the original index list is **sorted ascending** before returning.

**Input preconditions:** both arrays have equal length and are non-`null`, `capacity>=0`, all `weight>0`, all `value>=0`. Empty arrays are valid. The program can become slow in the worst case; pruning does not replace worst-case complexity analysis.

Save as **`SafeBranchAndBoundDemo.java`**:

```java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;
import java.util.Random;

public final class SafeBranchAndBoundDemo {
    private SafeBranchAndBoundDemo() {
    }

    private record Item(int originalIndex, long weight, long value) {
    }

    public record Answer(
            BigInteger bestValue,
            long totalWeight,
            List<Integer> indices,
            long visitedNodes,
            long prunedNodes) {
        public Answer {
            indices = List.copyOf(indices);
        }
    }

    private static void validate(
            long[] weights, long[] values, long capacity) {
        Objects.requireNonNull(weights, "weights");
        Objects.requireNonNull(values, "values");
        if (weights.length != values.length || capacity < 0) {
            throw new IllegalArgumentException(
                "length mismatch or negative capacity"
            );
        }
        for (int i = 0; i < weights.length; i++) {
            if (weights[i] <= 0 || values[i] < 0) {
                throw new IllegalArgumentException(
                    "weights must be positive and values nonnegative"
                );
            }
        }
    }

    public static Answer branchAndBound(
            long[] weights, long[] values, long capacity) {
        validate(weights, values, capacity);

        Item[] items = new Item[weights.length];
        for (int i = 0; i < items.length; i++) {
            items[i] = new Item(i, weights[i], values[i]);
        }

        // Sort by descending value/weight, exact comparison via cross-product.
        Arrays.sort(items, (a, b) -> {
            BigInteger left = BigInteger.valueOf(a.value())
                .multiply(BigInteger.valueOf(b.weight()));
            BigInteger right = BigInteger.valueOf(b.value())
                .multiply(BigInteger.valueOf(a.weight()));
            int cmp = right.compareTo(left);
            return cmp != 0
                ? cmp
                : Integer.compare(a.originalIndex(), b.originalIndex());
        });

        Search search = new Search(items, capacity);
        search.dfs(0, 0L, BigInteger.ZERO);
        return new Answer(
            search.bestValue,
            search.bestWeight,
            search.bestIndices,
            search.visitedNodes,
            search.prunedNodes
        );
    }

    private static final class Search {
        final Item[] items;
        final long capacity;
        final boolean[] chosen;

        BigInteger bestValue = BigInteger.ZERO;
        long bestWeight = 0L;
        List<Integer> bestIndices = List.of();
        long visitedNodes = 0L;
        long prunedNodes = 0L;

        Search(Item[] items, long capacity) {
            this.items = items;
            this.capacity = capacity;
            this.chosen = new boolean[items.length];
        }

        // Upper bound: FRACTIONAL knapsack optimum from undecided items.
        // Uses BigInteger ceil => never UNDERESTIMATES potential.
        BigInteger fractionalUpperBound(
                int position, long remaining,
                BigInteger currentProfit) {
            BigInteger upper = currentProfit;

            for (int j = position;
                    j < items.length && remaining > 0; j++) {
                Item x = items[j];

                if (x.weight() <= remaining) {
                    remaining -= x.weight();
                    upper = upper.add(BigInteger.valueOf(x.value()));
                } else {
                    BigInteger numerator =
                        BigInteger.valueOf(x.value())
                            .multiply(BigInteger.valueOf(remaining));
                    BigInteger denominator =
                        BigInteger.valueOf(x.weight());
                    // ceil(numerator / denominator), positive denominator.
                    BigInteger roundedUp =
                        numerator.add(denominator)
                            .subtract(BigInteger.ONE)
                            .divide(denominator);
                    upper = upper.add(roundedUp);
                    break;
                }
            }
            return upper;
        }

        void dfs(
                int position, long usedWeight,
                BigInteger currentProfit) {
            visitedNodes++;

            BigInteger upper = fractionalUpperBound(
                position,
                capacity - usedWeight,
                currentProfit
            );
            if (upper.compareTo(bestValue) <= 0) {
                prunedNodes++;
                return; // Cannot improve feasible incumbent.
            }

            if (position == items.length) {
                // Since upper>bestValue and no items remain, profit>best.
                bestValue = currentProfit;
                bestWeight = usedWeight;

                List<Integer> selected = new ArrayList<>();
                for (int j = 0; j < items.length; j++) {
                    if (chosen[j]) {
                        selected.add(items[j].originalIndex());
                    }
                }
                Collections.sort(selected);
                bestIndices = List.copyOf(selected);
                return;
            }

            Item x = items[position];

            // Include branch: open only if remaining weight allows.
            // Use subtraction to prevent overflow on comparison.
            if (x.weight() <= capacity - usedWeight) {
                chosen[position] = true;
                dfs(
                    position + 1,
                    usedWeight + x.weight(),
                    currentProfit.add(BigInteger.valueOf(x.value()))
                );
                chosen[position] = false;
            }

            // Exclude branch: always valid if parent state is valid.
            dfs(position + 1, usedWeight, currentProfit);
        }
    }

    // Brute-force oracle for n<=20: inspects all subsets by index.
    public static BigInteger bruteForce(
            long[] weights, long[] values, long capacity) {
        validate(weights, values, capacity);
        int n = weights.length;
        if (n > 20) {
            throw new IllegalArgumentException(
                "bruteForce supports at most 20 items"
            );
        }

        BigInteger best = BigInteger.ZERO;
        long subsets = 1L << n;

        for (long mask = 0; mask < subsets; mask++) {
            long remaining = capacity;
            BigInteger profit = BigInteger.ZERO;
            boolean feasible = true;

            for (int i = 0; i < n; i++) {
                if ((mask & (1L << i)) == 0L) {
                    continue;
                }
                if (weights[i] > remaining) {
                    feasible = false;
                    break;
                }
                remaining -= weights[i];
                profit = profit.add(BigInteger.valueOf(values[i]));
            }

            if (feasible && profit.compareTo(best) > 0) {
                best = profit;
            }
        }
        return best;
    }

    // Verify indices, weight, and profit of returned solution.
    public static boolean verifyAnswer(
            Answer answer,
            long[] weights, long[] values, long capacity) {
        validate(weights, values, capacity);
        boolean[] seen = new boolean[weights.length];
        long remaining = capacity;
        BigInteger profit = BigInteger.ZERO;

        for (int index : answer.indices()) {
            if (index < 0 || index >= weights.length || seen[index]) {
                return false;
            }
            seen[index] = true;
            if (weights[index] > remaining) {
                return false;
            }
            remaining -= weights[index];
            profit = profit.add(BigInteger.valueOf(values[index]));
        }

        return profit.equals(answer.bestValue())
            && capacity - remaining == answer.totalWeight();
    }

    public static void main(String[] args) {
        long[] weight = {2, 3, 4, 5};
        long[] value = {3, 4, 5, 8};
        Answer example = branchAndBound(weight, value, 8);

        System.out.println("Example best value: "
            + example.bestValue());
        System.out.println("Example total weight: "
            + example.totalWeight());
        System.out.println("Example indices: "
            + example.indices());
        System.out.println("Example brute value: "
            + bruteForce(weight, value, 8));
        System.out.println("Example witness valid: "
            + verifyAnswer(example, weight, value, 8));
        System.out.println("Example pruned some nodes: "
            + (example.prunedNodes() > 0));

        System.out.println("All overweight: "
            + branchAndBound(
                new long[] {5, 7}, new long[] {6, 8}, 4
            ).bestValue());
        System.out.println("Empty items: "
            + branchAndBound(
                new long[0], new long[0], 10
            ).bestValue());
        System.out.println("Capacity zero: "
            + branchAndBound(
                new long[] {1, 2}, new long[] {7, 8}, 0
            ).bestValue());
        System.out.println("Tie profit: "
            + branchAndBound(
                new long[] {2, 2}, new long[] {5, 5}, 2
            ).bestValue());
        System.out.println("Zero profits: "
            + branchAndBound(
                new long[] {1, 2}, new long[] {0, 0}, 2
            ).bestValue());
        System.out.println("Large exact profit: "
            + branchAndBound(
                new long[] {1, 1},
                new long[] {Long.MAX_VALUE, Long.MAX_VALUE},
                2
            ).bestValue());

        Random random = new Random(256L);
        int checked = 0;

        for (int trial = 0; trial < 300; trial++) {
            int n = random.nextInt(11); // 0..10
            long[] w = new long[n];
            long[] v = new long[n];

            for (int i = 0; i < n; i++) {
                w[i] = 1 + random.nextInt(9);
                v[i] = random.nextInt(19);
            }

            long cap = random.nextInt(30);
            Answer fast = branchAndBound(w, v, cap);
            BigInteger slow = bruteForce(w, v, cap);

            if (!fast.bestValue().equals(slow)
                    || !verifyAnswer(fast, w, v, cap)) {
                throw new AssertionError(
                    "Mismatch at trial " + trial
                );
            }
            checked++;
        }

        System.out.println("Random oracle checks: " + checked);

        boolean rejected = false;
        try {
            branchAndBound(
                new long[] {0}, new long[] {5}, 1
            );
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        System.out.println("Zero weight rejected: " + rejected);
    }
}
```

Compile and run with **JDK 17 or later**, saving the source file as UTF-8:

```bash
javac -encoding UTF-8 SafeBranchAndBoundDemo.java
java SafeBranchAndBoundDemo
```

**Exact output:**

```text
Example best value: 12
Example total weight: 8
Example indices: [1, 3]
Example brute value: 12
Example witness valid: true
Example pruned some nodes: true
All overweight: 0
Empty items: 0
Capacity zero: 0
Tie profit: 5
Zero profits: 0
Large exact profit: 18446744073709551614
Random oracle checks: 300
Zero weight rejected: true
```

### Why Does the Program Return a Valid Index Set?

Each item is decided once at one position in the sorted `items` array. The `chosen[]` array tracks "include" decisions on the current recursive path. When taking the include branch, the program checks `weight<=capacity-usedWeight` before adding to `usedWeight`.

At a **leaf** (all items decided), `chosen[]` specifies an exact subset with no duplicate indices. The code saves it only when profit beats the incumbent, so `bestIndices` always accompanies a feasible solution of value `bestValue`.

Upon backtracking, `chosen[position]=false` undoes the tried decision before taking the exclude branch. Forgetting to undo lets items from the earlier branch "leak" into the later branch, making the solution wrong even if the bound formula is right.

### Why Doesn't Sorting by Ratio Alter the Problem?

0/1 knapsack only asks to select an **item set by index**, not an item selection order. Sorting changes only the order of making decisions in the tree. Each item carries `originalIndex`, so every original index set remains represented by a take/skip path over sorted items.

If the problem has extra ordering constraints—such as preserving input order or transition costs between items—sorting can break the model. Never apply the same branching without proving it still covers all valid solutions.

### Why Doesn't This Version Use `double` for Bounds?

A bound is a **correctness** condition, not merely a speedup trick. If floating-point under-rounding makes a bound that is truly greater than the incumbent evaluate to less than or equal to the incumbent, the program can prune wrongly. `BigInteger` products and division in the example build an **integer bound never lower than the fractional optimum**, avoiding reliance on binary precision of `double` when pruning.

Consequently, bound computation has higher arithmetic cost and a ceiling-rounded bound can be looser than the exact real bound. That is a sensible **safety–performance** tradeoff in a lesson on proving optimal solutions are never lost.

## 10. Complete Correctness Proof of the Knapsack Program

### 10.1. The Search Tree Covers Every Subset

After sorting items, each item has a unique position `pos`. At each position we branch "take" or "skip":

- Every subset of `n` items corresponds to exactly one sequence of `n` binary decisions.
- If the take branch is skipped due to insufficient capacity, every completion keeping that item still exceeds capacity: remaining items have positive weight, with no operation reducing selected weight.
- Hence pruning over-capacity branches **eliminates only infeasible subsets**.

Thus before applying profit bounds, every feasible subset is covered by at least one path in the tree.

### 10.2. Fractional Bound Never Falls Below Any 0/1 Completion

At state `s=(pos,usedWeight,currentProfit)`:

- All items chosen before `pos` are **fixed**.
- Only items at `pos,\ldots,n-1` remain to be decided.
- Remaining capacity is `R=C-usedWeight\ge0`.
- Every 0/1 completion of `s` is a choice `x_j\in\{0,1\}` for remaining items with `\sum w_jx_j\le R`.

The relaxed problem replaces `\{0,1\}` with `[0,1]`, containing **all** 0/1 completions. Greedy by `v/w` solves the fractional optimum by the exchange argument; adding current profit gives a value `F(s)` satisfying:

\[
\forall x\in\mathcal F(s),\quad f(x)\le F(s).
\]

`fractionalUpperBound` uses exact arithmetic and rounds the fractional part up, giving `UB(s)\ge F(s)`. Therefore:

\[
\forall x\in\mathcal F(s),\quad f(x)\le UB(s).
\]

This is the required bound invariant. **Correctness does not require the bound to equal the 0/1 optimum**, only never to underestimate it.

### 10.3. The Incumbent Is Always a Feasible Solution

Initially the empty set has profit `0` and weight `0\le C`, so `bestValue=0` is feasible.

Every improving update happens at a **leaf** after a sequence of capacity-checked decisions. `currentProfit` is the true sum of selected items; `bestIndices` is copied from current choices. Thus `bestValue` always corresponds to a feasible solution.

### 10.4. Pruning `UB\le incumbent` Never Loses the Optimal Value

If a branch containing an optimal subset `x^*` is pruned:

\[
OPT=f(x^*)\le UB(s)\le bestValue.
\]

Meanwhile `bestValue\le OPT` since it is always a feasible solution. Thus `bestValue=OPT` before pruning. We never discard a branch containing an optimal solution without another optimal solution (or that solution itself) already achieved.

Because the tree has finitely many (`2^n`) decision sequences and infeasible branches are properly skipped, search terminates with the **globally optimal** value. One original index list is saved alongside that value.

**Scope of proof:** maximizing total profit assuming `weight>0, value>=0, capacity>=0`, with no extra constraints beyond capacity, and requiring only **one** optimal solution. The proof does not allow changing the condition to `UB<I+\varepsilon`, using underestimated bounds, or requiring all optimal solutions while still pruning on equality.

## 11. Properly Understanding Three Levels of Pruning

### 11.1. Pruning Due to Infeasibility

For example in knapsack: `7` weight units already used, capacity `8`, next item weighs `3`. The **take** branch would have weight `10>8`, impossible to be part of a valid solution. Not opening that branch is right.

Yet in another problem there might be operations that later remove/transfer resources, or negative weights if the model allows them. Then the conclusion "once over, forever over" **must be proved anew**.

### 11.2. Pruning Due to Bounds

Suppose incumbent profit is `12` and a node has `UB=11`. This bound proves every completion of the node profits at most `11`, so it cannot beat `12`. Pruning is right.

At a node with `UB=13`, even after trying one child branch and finding nothing better than `12`, **do not automatically prune all sibling branches** based on that child's result. Each branch's bound must cover **all completions within that branch itself**.

### 11.3. Pruning Due to Dominance

A typical dominance argument:

> If two states have the **exact same remaining decisions** and one state uses **no more resources** while already having **no less profit**, the other state can be dominated.

Required conditions:

- Every decision extendable from the weaker state is also extendable from the stronger state.
- With the same continuation, the final value from the stronger state is no worse.
- Secondary factors such as mandatory item counts, time, labels, transition costs, and secondary objectives do not break this relation.

Comparing `currentProfit` or `usedWeight` alone is **insufficient** if the two states have different remaining items to choose from.

In `dfs(pos,usedWeight,profit)`, two states at the **same `pos`** share the same remaining item list. If state A has `usedWeight_A\le usedWeight_B` and `profit_A\ge profit_B`, every remaining subset fitting B also fits A and A's total profit is no worse than B's. Thus B is dominated when seeking only **maximum value**. This could be an extra optimization, though the Java program above does **not** perform memoization/dominance to avoid mixing techniques while proving bounds.

## 12. Valid vs. Invalid Bounds in Several Other Problems

### 12.1. Cost-Minimizing Job Assignment

Suppose some jobs remain unassigned and some workers remain free. Each job must be assigned to **one** distinct worker, at cost `c[task][worker]`.

A simple **lower bound** for the unassigned remainder is:

\[
LB(s)=costSoFar+
\sum_{\text{remaining }task}
\min_{\text{free }worker}c[task][worker].
\]

Why safe? In any valid completion, every job must pick **one worker from the free set**, so that job's true cost is at least the corresponding minimum. Summing inequalities per job yields the lower bound.

This relaxation **ignores conflicts** when multiple jobs choose the same worker as their minimum. It may underestimate, yet stays a safe lower bound.

If the incumbent is a valid assignment costing `20` and `LB(s)=23`, no completion is cheaper than `20`, so we can prune. If `LB(s)=15`, the branch may still hold a better solution; never discard merely because "a few tries looked expensive."

### 12.2. Traveling Salesperson Problem (TSP)

In tour-cost-minimizing TSP, many lower bounds rely on **relaxing constraints** (e.g., suitable spanning-tree / 1-tree structures) and proving relaxed cost never exceeds any valid Hamiltonian cycle's cost. You cannot arbitrarily take **the cost of one already-found tour** as a lower bound; that is a **feasible upper bound** for minimization.

If the graph has negative weights, asymmetry, or missing edges, the bound formula and proof must match that **exact TSP variant**. Never mechanically apply a formula designed for complete symmetric TSP.

### 12.3. Max Clique and Graph Coloring

In finding the largest clique, an upper bound can be derived from a valid coloring of the candidate subgraph: clique size cannot exceed the **number of colors** in a valid coloring. Still, you must prove the coloring uses the right subgraph and every clique edge forces two endpoints to have different colors.

A greedy algorithm that **finds a clique** only yields a **lower bound** for max clique; never use greedy clique size as an **upper bound** to prune branches.

This repeats the same principle: **solve a relaxation covering all remaining choices** or prove an inequality holding for **all completions**.

## 13. Bugs That Cause Algorithms to Prune Away Optimal Solutions

| Bug | Why dangerous | Fix |
|---|---|---|
| Using a heuristic solution as `UB` for max | A 0/1 heuristic is usually a **lower bound**, potentially below optimum | Compute UB from a relaxation or valid inequality |
| Using a feasible solution as `LB` for min | That solution is usually an **upper bound**, not a lower bound | Prove `LB\le` every completion |
| Updating incumbent with a relaxed solution | Incumbent can be infeasible, causing false pruning | Update only from complete, valid original solutions |
| Using a bound tied to one child to judge the whole parent | Sibling branches can be better | Parent bound must cover **all** child branches |
| Using `double` inaccurately near pruning boundaries | Bound can be underestimated | Use exact arithmetic or proven conservative rounding |
| Direct `long` cross-multiplication for ratios | Can overflow, corrupting ratio order | Use `BigInteger` for products |
| Forgetting `max/min` sign rules | Prunes in the wrong direction | Max prunes when `UB<=I`; min prunes when `LB>=I` |
| Needing one solution yet thinking equality pruning is wrong | Equality **is** allowed when only value/one solution matters | Clarify output requirements |
| Needing **all optimal solutions** yet pruning on equality | Drops other solutions achieving the same value | Use strict inequality or proven counting/expansion |
| Secondary criterion present yet bounding only profit | Can drop tied solution better on secondary criterion | Build bounds over full objective order |
| Forgetting to undo `chosen[]` when backtracking | Old branch's choices leak into new branch | Reset state after recursion |
| Sorting items then returning indices in new order | Returns wrong element identities | Store `originalIndex` |
| Skipping take branch as overweight when later steps reduce weight | Infeasibility argument no longer holds | Account for all operations possible in the future |
| Computing bound from only a few "promising" choices | Can **underestimate** the branch's true max | Use a bound proven for all completions |
| `long` overflow when summing profits | Incumbent or bound becomes falsely negative | Use `BigInteger` or overflow-checked addition |
| Checking only final answers on a few inputs | Might miss falsely pruned branches | Generate random cases, node-level checks, counterexamples |
| Treating "passed tests" as a proof | Finite testing never covers all inputs | Prove bound and branching correctness |
| Counting fewer nodes and declaring exact optimality | Running fast does not imply correctness | Cross-check brute force/baseline and prove bound |
| Extra constraints present yet using another problem's bound | Original set may no longer sit inside relaxed set | Define relaxation explicitly and check inclusion |

## 14. Systematic Differential Testing and Counterexample Search

### 14.1. Independent Reference Oracle

For small `n` (e.g., `n\le20`), iterate over all `2^n` subsets via bitmask. A mask has bit `i` set when item `i` is selected. Compute:

\[
W(mask)=\sum_{i:\,bit_i(mask)=1}w_i,\qquad
V(mask)=\sum_{i:\,bit_i(mask)=1}v_i.
\]

Consider a mask valid only when `W(mask)\le C`. Take max `V(mask)` over valid masks. This is an **oracle** using no bounds, no ratio sorting, and no shared pruning logic with B&B.

Cross-check:

- `B\&B.bestValue == bruteForce.bestValue`.
- B&B's index set has no duplicates and lies in `0..n-1`.
- Total weight of the index set does not exceed capacity.
- Total profit of the indices equals the reported `bestValue`.
- Whenever `UB\le I` prunes a node, for tiny data you can enumerate all completions from that node to confirm **no completion exceeds `UB`**.

Note: the two algorithms do not have to pick the exact same subset when multiple solutions tie for optimal profit. When one solution is requested, **optimal value** and **solution validity** are the two core requirements.

### 14.2. Edge Cases to Include

1. **No items:** empty solution, profit `0`.
2. **Capacity `0`:** with positive weights, only the empty solution is valid.
3. **All items heavier than capacity:** answer `0`, never open an infeasible take branch.
4. **An item matching capacity exactly:** must be allowed since `weight<=remaining`.
5. **Two items with equal optimal profit:** confirm no claim is made to return all solutions.
6. **Many zero-value items:** initial incumbent `0` is already optimal if all profits are `0`.
7. **Many items with identical `v/w` ratio:** verify exact tie comparison and sorting does not drop items.
8. **Profits near `Long.MAX_VALUE`:** sums can exceed `long`; bounds and results must not overflow.
9. **Weight `0` or negative:** rejected per example contract.
10. **Increasing item counts:** evaluate speed and pruned nodes, without mistaking benchmarks for proofs.

### 14.3. Reproducible Random Tests

Use a fixed seed to generate hundreds of cases:

```text
random n in [0,10]
weight[i] in [1,9]
value[i] in [0,18]
capacity in [0,29]
```

For each case, run B&B and brute force, verifying equality and witness validity. When a mismatch occurs:

1. Print weight array, profit array, capacity, and seed/trial.
2. Find the first pruned node whose completion achieves a value higher than its bound.
3. Re-check sort order, cross-multiplication, fractional bound, and `UB\le I`.
4. Shrink item count and value magnitudes while preserving the bug.
5. Turn the counterexample into a fixed regression test run after every fix.

**The 0/1 greedy counterexample in Section 7** is an especially good regression test: it catches confusing a **feasible solution** with an **upper bound**.

## 15. Complexity and Practical Limits

For `n` items:

- Ratio sorting uses `O(n\log n)` comparisons, where `BigInteger` multiplication cost depends on bit length; never assume arbitrary-precision arithmetic is free.
- Each node computes its bound by scanning up to `O(n)` remaining items and performing arithmetic.
- Binary tree node count in the worst case grows as **`O(2^n)`**; hence a simple upper bound on runtime is **`O(n2^n)`** word/arithmetic steps (excluding big-integer cost). Branch and Bound **does not guarantee polynomial time in general**.
- Recursion stack of depth up to `n`, `chosen[]`, `items[]`, and best-solution list require **`O(n)`** structural space, plus temporary `BigInteger` objects and value storage.
- The brute-force oracle needs `2^n` masks and `O(n2^n)` direct work; use only for small `n`.
- Early strong incumbents and tight bounds **empirically** prune many branches, yet **traversal order never alters correctness** while invariants and bounds stay intact.

### How Can It Be Improved Further?

- **Find a good feasible solution early** with a greedy heuristic or local search and set it as the incumbent. Any solution initializing the incumbent must be **genuinely feasible**.
- **Compute tighter bounds** using a better relaxation, provided it is still proved to point in the right direction.
- **Order branches** to prioritize promising branches, raising the chance of an early strong incumbent.
- **Memoization/dominance** if equivalent/better states can be characterized and proved safe.
- **Best-first search** prioritizing the node with the most promising bound instead of DFS; requires managing a priority queue and memory.
- **Time limits** can return the current incumbent together with the global bound of unexplored nodes, never claiming absolute optimality unless the optimality gap is proven `0`.

In practice, reporting "found solution of profit `100`, remaining global upper bound `115`" gives a **feasible solution with an unproven gap**, not an optimality certificate.

## 16. Practice Exercises

**Exercise 1 — Distinguishing bound direction.** In maximization, incumbent profit is `20`, and a node has upper bound `18`. Can we prune? What if the upper bound is `23`?

*Answer:* prune when `UB=18` since all completions are `\le18<20`. When `UB=23`, we cannot conclude yet that the branch fails to improve the incumbent.

**Exercise 2 — Minimization.** Incumbent cost is `15`. One node has `LB=18`, another has `LB=9`. Which node can be pruned by bound?

*Answer:* node `LB=18` can be pruned; node `LB=9` might still hold a solution cheaper than `15`.

**Exercise 3 — Equality.** For max, incumbent is `10` and `UB(s)=10`. Can we prune when only one optimal solution is needed? Can we prune if the problem asks to **count all optimal solutions**?

*Answer:* can prune in the first goal; cannot prune solely on equality when counting all optimal solutions, unless a separate compensation/symmetry count is proven.

**Exercise 4 — Relaxation.** Why does fractional knapsack provide an upper bound for profit-maximizing 0/1 knapsack?

*Answer:* every integer `0/1` choice is a valid fractional choice; the fractional problem has a larger solution set, so the fractional optimum cannot be smaller than the 0/1 optimum.

**Exercise 5 — Root bound calculation.** With `weight=[2,3,4,5]`, `value=[3,4,5,8]`, `C=8`, compute the fractional upper bound at the root and the optimal integer solution.

*Answer:* fractional achieves `12+1/3`, ceiling-rounded integer bound `13`. The best integer solution selects indices `[1,3]`, profit `12`, weight `8`.

**Exercise 6 — Heuristic counterexample.** With item A `(weight=2,value=6)`, B `(weight=3,value=7)`, `C=3`, what profit does integer greedy by ratio achieve? Is that an upper bound or a lower bound?

*Answer:* integer greedy achieves `6`, whereas the optimum achieves `7`. `6` is a feasible solution's value, i.e., a **lower bound** for max, not an upper bound.

**Exercise 7 — Feasibility.** Why can we skip opening the "take" branch when an item is heavier than remaining capacity in the program's problem?

*Answer:* all weights are positive and chosen items are never removed later, so total weight cannot decrease; every completion of the take branch exceeds capacity.

**Exercise 8 — Secondary objective.** If the problem asks for maximum profit then minimum weight, why can pruning at `UB=incumbentProfit` be wrong?

*Answer:* the node could contain a solution tied in profit yet lighter than the held solution. Ties must be preserved or bounds/comparisons built for the secondary criterion.

**Exercise 9 — Zero weight.** Why does the sample code reject `weight=0`? How can it be extended for items with `weight=0` and positive profit?

*Hint:* ratio `value/weight` is undefined. You can separate `weight=0,value>0` items, always take them since they add profit at zero capacity cost when no extra constraints exist, then solve the rest; track indices and check profit calculations.

**Exercise 10 — Self-testing bounds.** For `n\le8`, at any node enumerate all subsets of undecided items keeping only completions that fit capacity. Check whether the max value among completions ever exceeds `fractionalUpperBound`.

*Expected answer:* no; if it ever does, the bound underestimates and pruning is unsafe. Never check only final outputs of the full algorithm.

**Exercise 11 — Writing a minimization version.** Build job assignment for `n\le8`, with lower bound equal to the sum of per-job minimum costs across free workers. Prove the bound safe, then cross-check against brute force over all worker permutations.

*Hint:* every actual cost of a job is at least its own minimum; letting multiple jobs pick the same worker in the relaxed problem can only lower the bound, never push it above the true optimum.

## 17. Checklist Before Trusting a Branch-Pruning Condition

Before putting a pruning condition into code, answer clearly in one statement:

1. **What are the remaining solutions?** Exactly which completions are in `\mathcal F(s)`?
2. **Is the incumbent feasible?** Does the current score correspond to a complete solution satisfying all constraints?
3. **Does the bound point the right way?** Max needs `UB\ge` every completion; min needs `LB\le` every completion.
4. **Does the bound cover all undecided choices?** Was any type of plan overlooked during estimation?
5. **Is the relaxation proven?** Does every original solution lie in the relaxed space?
6. **Is arithmetic safe?** Could overflow, integer division, or rounding underestimate the bound?
7. **Does comparison direction match the goal?** Optimal value vs. all optimal solutions? Any tie-breaking rules?
8. **Is branching complete?** Does every valid solution have a path? Is infeasibility pruning truly infeasible?
9. **Does the state have side constraints?** Could time, exact item count, labels, ordering, or negative costs break the inequality?
10. **Is there an independent oracle?** Brute force/baseline on small cases, edge cases, counterexamples, and reproducible seeds.

Only when **invariants, bounds, and branching** are proved can we say pruning "never discards optimal solutions" in the sense of **preserving the optimal value**.

## Key Takeaways

In **branch and bound**, proving a node can be discarded without affecting the result requires three links:

\[
\boxed{\text{Feasible incumbent}\quad+\quad
\text{Valid bound for all completions}\quad+\quad
\text{Complete branching}.}
\]

For **max**, prune when `UB(s)\le incumbent`; for **min**, prune when `LB(s)\ge incumbent`, provided only **one optimal solution** is needed. When counting/listing all optimal solutions or optimizing a secondary criterion, handle ties carefully.

**An upper bound** for max knapsack can come from **fractional knapsack**, because it relaxes integrality. Conversely, a 0/1 knapsack solution found greedily is only a **feasible lower bound**, never an upper bound. The Java code uses `BigInteger` and exact ceiling rounding so bounds are never underestimated due to overflow or floating-point arithmetic.

**Pruning a branch containing an optimal solution is safe only if another optimal solution achieving at least the same value already exists.** Bound inequalities prove exactly that; differential testing against an independent oracle confirms the code implements the proof faithfully.
