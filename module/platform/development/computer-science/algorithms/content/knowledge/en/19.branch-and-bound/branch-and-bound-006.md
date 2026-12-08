# Branch and Bound for 0/1 Knapsack

> **Topic:** Computer Science Algorithms → *Branch and Bound (B&B)*.  
> **Goal:** Understand the **take/skip** decision tree of 0/1 knapsack, build a valid upper bound from **fractional knapsack**, maintain the best known solution (*incumbent*), prune branches safely, implement **DFS Branch and Bound** and **Best-First Branch and Bound**, reconstruct the selected item set, cross-check with dynamic programming and brute force, analyze complexity, and identify errors caused by floating-point arithmetic, sorting, or invalid bounds. Examples use **Java 17+**.

## 1. 0/1 Knapsack Problem and Optimization Model

Given `n` items. Item `i` has:

- Positive integer weight `w_i`.
- Non-negative integer value `v_i`.
- A single copy that can be taken or skipped.

The knapsack has capacity `W >= 0`. Choose `x_i ∈ {0,1}` to:

`maximize Σ_(i=1..n) v_i·x_i`

subject to:

`Σ_(i=1..n) w_i·x_i <= W`.

The **0/1** condition means each item can be chosen **at most once**. Taking a fraction of an item or using multiple copies of the same item is not allowed.

### 1.1. Running Example

Consider four items:

| Item | Weight | Value | Value / weight |
|---|---:|---:|---:|
| A | 2 | 40 | 20 |
| B | 3 | 50 | 16.666... |
| C | 4 | 65 | 16.25 |
| D | 5 | 70 | 14 |

Capacity `W=7`.

One solution picks B and C: weight `3+4=7`, value `50+65=115`. No valid item subset has a higher value, so **the optimal answer is 115**.

A greedy strategy picking items from highest to lowest value density (`v/w`) takes A then B, reaching weight 5 and value 90; there is no room left for C or D. The greedy result is **90**, lower than the optimum 115.

**Important lesson:** sorting by `v/w` is very useful for computing an **upper bound**, yet greedy selection by density does **not** solve 0/1 knapsack exactly in general.

### 1.2. Similar Problems That Are Not the Same

- **Fractional knapsack:** fractions of items are allowed; greedy by density solves it optimally when weights are positive and values are non-negative.
- **Unbounded knapsack:** multiple copies of a type may be taken; transitions and decision tree differ.
- **Bounded knapsack:** each type has `k_i` copies; requires separate representation/quantity limits.
- **Exact-weight `W` knapsack:** infeasible states and base cases differ. This lesson uses **at most `W`**, where the empty set with value 0 is valid.
- **Multi-dimensional (multi-resource) knapsack:** each item has multiple cost types; a single-weight bound may remain valid yet usually becomes weak.

## 2. Idea of Branch and Bound: Proven Search, Not Mere Guessing

**Branch** means splitting a state into child cases. In 0/1 knapsack, for the next item there are only two cases:

1. **Take item** if capacity still suffices.
2. **Skip item**.

**Bound** is a proven limit on the best value **possibly** achievable in child branches.

For **maximization**, use an **upper bound** `UB(node)`: every complete solution from that node has value at most `UB(node)`.

We maintain the **incumbent**: the best value among **known feasible solutions**, called `best`.

When:

`UB(node) <= best`

we can **prune the entire branch**, because even the ideal outcome of the branch **cannot improve** upon the current value.

Three conditions determine correctness:

- `best` is genuinely the value of a **feasible** solution. This is a **lower bound** on the maximization optimum.
- `UB` is genuinely an **upper bound** on all solutions extending the node. An estimate that "looks high" yet occasionally falls below a feasible value is **unsafe**.
- The take/skip branches **cover all subsets**. Prune only due to exceeding capacity or due to a valid upper bound.

### 2.1. Why Doesn't Pruning Lose the Optimum?

Let `OPT(node)` be the maximum value of any complete solution from that node. By bound validity:

`OPT(node) <= UB(node)`.

If `UB(node) <= best`, it follows that:

`OPT(node) <= best`.

Since `best` is already the value of **a valid solution**, no solution in the pruned branch beats the incumbent. Pruning does not change the returned optimal value.

If the task is to **list all optimal solutions** or every subset achieving the best value, pruning with `<=` can drop solutions **equal to** the incumbent; in that case, adjust the traversal/pruning policy accordingly. This lesson requires only **one optimal solution and its value**.

## 3. The 0/1 State Tree

We fix an ordering of items to examine and number them in that order. A state in the search tree holds:

- `index`: index of the next item to decide.
- `usedWeight`: total selected weight.
- `currentValue`: total selected value.
- `selected`: items taken at positions before `index`.
- `best`: incumbent, typically shared across the entire search.

Invariants:

`0 <= index <= n`,  
`0 <= usedWeight <= W`,

and `currentValue` equals the exact sum of values of items chosen from the **prefix `0..index-1`**.

At node `(index,usedWeight,currentValue)`, call the next item `i`:

```text
                         (i, used, value)
                         /                \
           TAKE item i if it fits         SKIP item i
             /                              \
 (i+1, used+w_i, value+v_i)      (i+1, used, value)
```

If `usedWeight + w_i > W`, the **take** branch is invalid; only the **skip** branch remains. In code, avoid computing `usedWeight+w_i` before overflow-safe checking: with two non-negative numbers and `usedWeight<=W`, check `w_i <= W-usedWeight` first.

When `index==n`, all items have been decided: this is a **leaf**, and `currentValue` is the value of a feasible solution.

### 3.1. The Solution Set Is Preserved Under Reordering

Changing item order does not alter the subsets of **original items** that can be chosen. Each item still appears exactly once in the tree with two take/skip choices.

Therefore we can sort items by `v/w` density before searching to strengthen bounds, while storing **original indices** to reconstruct the item list matching the input.

### 3.2. DFS, BFS, and Best-First

- **DFS B&B:** goes deep down one branch first, typically take then skip. Uses a recursion stack, small `O(n)` search-path memory.
- **BFS B&B:** explores by depth, potentially keeping very many nodes in a queue.
- **Best-First B&B:** prioritizes expanding the node with the highest upper bound, typically using a **priority queue**. Can find good solutions early, yet the frontier can grow very large.

All three are optimal only if the **bound is valid** and no branch capable of improving the incumbent is skipped.

## 4. Why Does Fractional Knapsack Yield a Valid Upper Bound?

At a node, items before `index` have been taken or skipped and are not revisited. Items from `index` to `n−1` are still undecided. Remaining capacity:

`R = W - usedWeight`.

The 0/1 subproblem must select remaining items, each either whole or skipped. We **relax the constraint**:

`x_j ∈ {0,1}` becomes `0 <= x_j <= 1`.

That means allowing a **fraction** of the last item. The relaxed problem's feasible set **contains all** feasible 0/1 plans. Hence:

`optimum_0/1_remainder <= optimum_fractional_remainder`.

When remaining items have positive weights and non-negative values, the fractional problem is optimized by taking items from the **highest `v/w` density** first.

Thus an upper bound at the node is:

`UB = currentValue + fractionalOptimum(remaining items, R)`.

**Crucial note:** the upper bound is the **optimal fractional value**, not the value of an integer **0/1 greedy** solution that skips items that do not fit. If we only pick items that fit whole, the remaining items might yield a better solution, so the integer greedy value is a feasible **lower bound**, not an upper bound.

### 4.1. Bound Formula After Density Sorting

Sort remaining items by descending `v_j/w_j`. Set `remaining=R`, `bound=currentValue`.

Iterate through each undecided item:

1. If item `j` **fits completely**, add `v_j` and decrease `remaining` by `w_j`.
2. If item `j` **does not fit** yet some capacity remains, add the fractional value:

   `v_j · remaining / w_j`,

   then stop. Never continue adding values of further items once remaining capacity is exhausted.
3. If capacity is already 0, add nothing more from remaining items.

Because items are sorted by descending density, this is the **optimal value of the 1D fractional relaxation**.

### 4.2. Proof That Greedy Is Optimal for the Fractional Version

Suppose in a fractional solution, part of a lower-density item B is taken while a higher-density item A is not yet fully taken. We can shift a tiny amount of weight from B to A:

- Total weight stays unchanged.
- Value increases or stays the same since A's density is no lower than B's.

Repeating this exchange until every higher-density item is fully taken before lower-density items produces the structure "a prefix of whole items, at most one final partial item." This is exactly the greedy calculation above.

This argument relies on **positive weights, non-negative values, and a single capacity limit**. Do not blindly apply the same greedy logic when two independent capacity limits exist without proving the corresponding relaxation/bound.

### 4.3. Sorting by Ratio Without Floating-Point

To compare two items `a` and `b` with positive weights:

`v_a / w_a > v_b / w_b` is equivalent to `v_a·w_b > v_b·w_a`.

Direct `int` or `long` multiplication can overflow. The Java examples use **`BigInteger`** for cross-multiplication, sorting by descending density and breaking ties by **original input index**.

**Why does this matter?** If items are sorted in the wrong ratio order, the "best items first" fill may no longer achieve the fractional optimum. Using that value as an **upper bound** risks pruning away the optimal solution. Wrong sorting does not merely slow the program down; it can **break correctness**.

## 5. Integer Upper Bound: Using Safe Rounding Up

Item values in this lesson are **non-negative integers**. When taking a fraction of an item, the fractional bound can be non-integer.

In the `W=7` example:

- Take A whole: weight 2, value 40.
- Take B whole: additional weight 3, value 50.
- Remaining room 2, take half of item C (weight 4): value `65×2/4=32.5`.

Total fractional bound:

`UB_fractional = 40+50+32.5 = 122.5`.

The 0/1 optimum is an integer, so certainly:

`OPT_0/1 <= 122.5` and therefore `OPT_0/1 <= floor(122.5) = 122`.

We can keep a **slightly looser safe integer upper bound** by taking the **ceiling**:

`UB_integer = ceil(UB_fractional) = 123`.

Ceiling is greater than or equal to the true fractional value, so it **never falls below the 0/1 optimum**. It may prune slightly less than an exact `floor`, yet is safe and convenient when comparing against an integer incumbent.

### 5.1. Why Shouldn't You Convert Bounds to `double` and Compare Carelessly?

`double` cannot represent all large integers exactly, and fractional division can introduce rounding. If bound computation gets **rounded down below the mathematical bound**, the pruning condition `bound<=best` risks **wrong pruning**.

To avoid rounding-error dependence, the practical examples use:

- `BigInteger` for total values and products `v×remaining`.
- Integer division `divideAndRemainder` to compute `ceil(v×remaining / w)` **exactly**.
- `BigInteger.compareTo` comparisons, avoiding arbitrary epsilons.

For integer-valued problems, a ceiling-rounded bound remains valid. Use **ceiling**, not round-to-nearest, because round-to-nearest can lower the bound.

### 5.2. Exact Ceiling Formula

With `numerator >= 0` and `denominator > 0`, write:

```text
(q, r) = divideAndRemainder(numerator, denominator)
ceil(numerator / denominator) = q + (r == 0 ? 0 : 1)
```

We avoid both floating-point error and integer addition overflow. Handle `remaining=0` cleanly: the fractional part is 0, with no division or addition needed.

### 5.3. A Loose Bound Is Still Correct

If we use `ceil(122.5)=123` even though the exact bound could drop to 122 due to integer optima, the algorithm still answers correctly; it may simply explore **more nodes**. A bound **lower than the true optimum** is a critical bug; a bound **higher than necessary** affects only performance.

## 6. Illustrating the Branch-and-Bound Tree with Four Items

Still using A(2,40), B(3,50), C(4,65), D(5,70), `W=7`. Items are already in descending density order.

### 6.1. Root Node

```text
index = 0
usedWeight = 0
currentValue = 0
remaining = 7

Fractional fill: A + B + 1/2 C
Fractional UB = 122.5
Integer ceiling bound = 123
```

We know only that `OPT<=123`, not the exact optimum yet.

### 6.2. Choosing the Take-A Branch First

Take A:

```text
index = 1
usedWeight = 2
currentValue = 40
remaining = 5
```

Undecided items are B,C,D. The upper bound on the remainder is whole B `50` plus half of C `32.5`, so the node's total bound remains `122.5` (ceiling 123).

Continue taking B:

```text
Taken: A, B
usedWeight = 5
currentValue = 90
remaining = 2
```

Cannot take whole C since `4>2`, nor whole D since `5>2`. A feasible leaf has value 90; `best=90`.

Other branches afterward can find A+C (weight 6, value 105) or A+D (weight 7, value 110), raising the incumbent.

### 6.3. Skipping A: Never Losing the Optimal Solution

In the **skip-A** branch, remaining items are B,C,D and capacity is still 7.

Take whole B and C:

`usedWeight=3+4=7`, `currentValue=50+65=115`.

The incumbent updates to **115**, beating every solution found through A.

This is why the algorithm must never be forced to always pick the highest-density item: the **skip-A** branch contains the optimum.

### 6.4. How Does the Bound Prune Branches?

If a branch has `UB=110` while `best=115`, every solution from that branch has value at most 110 and cannot beat 115. No need to go deeper inspecting individual subsets in that branch.

**Do not prune just because `currentValue<best`:** the current value can still grow with undecided items. You must compare the **upper bound of the maximum value achievable upon completion**, not the current partial value.

## 7. DFS Branch and Bound Pseudocode

The DFS version goes depth-first, trying **take item** first and **skip item** second:

```text
sort items by descending value/weight
best = 0
bestSelection = empty

dfs(index, usedWeight, currentValue, selected):
    if index == n:
        if currentValue > best:
            best = currentValue
            bestSelection = copy(selected)
        return

    ub = fractionalUpperBound(items[index..n-1],
                              W - usedWeight,
                              currentValue)
    if ub <= best:
        return  // Safe prune

    item = items[index]

    // Take branch (if feasible).
    if item.weight <= W - usedWeight:
        selected[index] = true
        dfs(index+1,
            usedWeight + item.weight,
            currentValue + item.value,
            selected)
        selected[index] = false

    // Skip branch.
    dfs(index+1, usedWeight, currentValue, selected)
```

This is **pseudocode** showing the tree structure; standalone Java 17 is in Section 8.

`best` could be updated right at an **incomplete** node: the subset already selected at that node is already **feasible**; we can complete it by **skipping all remaining items**. However, to illustrate the tree and leaf counts clearly, the DFS implementation below updates the incumbent only at **leaves**.

### 7.1. Invariants Before and After Each Branch

- Before calling the take branch, `selected[index]` is unset.
- When entering the take branch, mark true and add weight/value once.
- After the take branch returns, reset to false so the skip branch sees the **exact same prefix state** as before trying take.
- The skip branch does not change weight or value.
- After both branches finish, every combination from this prefix has been explored or safely discarded.

If you forget to undo `selected[index]`, the reconstructed list may contain an item **not actually taken**; adding weight twice corrupts feasibility checks.

## 8. Java 17 — Exact DFS Branch and Bound with Reconstruction

This standalone program uses `BigInteger` for values and bounds. Weights and capacity use **non-negative** `long`, with weight addition performed only after checking room via subtraction `capacity-usedWeight`.

Save as **`KnapsackBranchAndBoundDfsDemo.java`**:

```java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;

public class KnapsackBranchAndBoundDfsDemo {
    record Type(String id, long weight, long value) {}
    record Item(int originalIndex, String id, long weight, long value) {}
    record Result(
            BigInteger optimum,
            List<String> chosenIds,
            long chosenWeight,
            BigInteger rootUpperBound,
            long visited,
            long pruned,
            long leaves,
            long overweightSkips) {}

    static Item[] prepare(Type[] input) {
        Objects.requireNonNull(input, "input");
        Item[] items = new Item[input.length];

        for (int i = 0; i < input.length; i++) {
            Type t = Objects.requireNonNull(input[i], "item");
            Objects.requireNonNull(t.id(), "item ID");

            if (t.weight() <= 0 || t.value() < 0) {
                throw new IllegalArgumentException(
                        "Weights must be positive; values nonnegative");
            }
            items[i] = new Item(i, t.id(), t.weight(), t.value());
        }

        Arrays.sort(items, (a, b) -> {
            BigInteger left = BigInteger.valueOf(a.value())
                    .multiply(BigInteger.valueOf(b.weight()));
            BigInteger right = BigInteger.valueOf(b.value())
                    .multiply(BigInteger.valueOf(a.weight()));

            int byDensity = right.compareTo(left); // Descending.
            return byDensity != 0 ? byDensity
                    : Integer.compare(a.originalIndex(), b.originalIndex());
        });
        return items;
    }

    static final class Solver {
        final long capacity;
        final Item[] items;
        final boolean[] selected;

        boolean[] bestSelected;
        BigInteger best = BigInteger.ZERO;

        long visited;
        long pruned;
        long leaves;
        long overweightSkips;

        Solver(Type[] input, long capacity) {
            if (capacity < 0) {
                throw new IllegalArgumentException("Negative capacity");
            }

            this.capacity = capacity;
            this.items = prepare(input);
            this.selected = new boolean[items.length];
            this.bestSelected = new boolean[items.length];
        }

        // Safe integer upper bound via ceiling of fractional optimum.
        BigInteger upperBound(int from, long usedWeight,
                              BigInteger currentValue) {
            long remaining = capacity - usedWeight;
            BigInteger upper = currentValue;

            for (int j = from; j < items.length; j++) {
                Item item = items[j];

                if (item.weight() <= remaining) {
                    upper = upper.add(BigInteger.valueOf(item.value()));
                    remaining -= item.weight();
                } else {
                    if (remaining > 0) {
                        BigInteger numerator = BigInteger.valueOf(
                                item.value()).multiply(
                                BigInteger.valueOf(remaining));

                        BigInteger[] div = numerator.divideAndRemainder(
                                BigInteger.valueOf(item.weight()));

                        upper = upper.add(div[0]);
                        if (div[1].signum() != 0) {
                            upper = upper.add(BigInteger.ONE);
                        }
                    }
                    break;
                }
            }
            return upper;
        }

        void dfs(int index, long usedWeight, BigInteger currentValue) {
            visited++;

            if (index == items.length) {
                leaves++;

                if (currentValue.compareTo(best) > 0) {
                    best = currentValue;
                    bestSelected = selected.clone();
                }
                return;
            }

            if (upperBound(index, usedWeight, currentValue)
                    .compareTo(best) <= 0) {
                pruned++;
                return;
            }

            Item item = items[index];

            // Try TAKE first; take only if capacity allows.
            if (item.weight() <= capacity - usedWeight) {
                selected[index] = true;
                dfs(index + 1,
                        usedWeight + item.weight(),
                        currentValue.add(
                                BigInteger.valueOf(item.value())));
                selected[index] = false;
            } else {
                overweightSkips++;
            }

            // After rollback, try SKIP item.
            dfs(index + 1, usedWeight, currentValue);
        }

        Result solve() {
            BigInteger initialBound =
                    upperBound(0, 0L, BigInteger.ZERO);

            dfs(0, 0L, BigInteger.ZERO);

            // Reconstruct in original item order, not sorted density order.
            List<Item> chosen = new ArrayList<>();
            long totalWeight = 0L;

            for (int i = 0; i < items.length; i++) {
                if (bestSelected[i]) {
                    chosen.add(items[i]);
                    totalWeight += items[i].weight();
                }
            }

            chosen.sort(Comparator.comparingInt(Item::originalIndex));
            List<String> ids = new ArrayList<>();
            for (Item item : chosen) {
                ids.add(item.id());
            }

            return new Result(best, List.copyOf(ids), totalWeight,
                    initialBound, visited, pruned, leaves,
                    overweightSkips);
        }
    }

    static Result solve(Type[] input, long capacity) {
        return new Solver(input, capacity).solve();
    }

    public static void main(String[] args) {
        Type[] items = {
            new Type("A", 2, 40),
            new Type("B", 3, 50),
            new Type("C", 4, 65),
            new Type("D", 5, 70)
        };

        Result answer = solve(items, 7);
        System.out.println("Root upper bound (ceil): "
                + answer.rootUpperBound());
        System.out.println("Optimum: " + answer.optimum());
        System.out.println("Chosen IDs: " + answer.chosenIds());
        System.out.println("Chosen weight: " + answer.chosenWeight());
        System.out.println("Visited: " + answer.visited()
                + ", pruned: " + answer.pruned()
                + ", leaves: " + answer.leaves());

        Type[] greedyTrap = {
            new Type("A", 6, 12),
            new Type("B", 5, 9),
            new Type("C", 5, 9)
        };

        System.out.println("Greedy trap optimum: "
                + solve(greedyTrap, 10).optimum());
        System.out.println("Zero capacity: "
                + solve(items, 0).optimum());
        System.out.println("No items: "
                + solve(new Type[0], 7).optimum());
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 KnapsackBranchAndBoundDfsDemo.java
java KnapsackBranchAndBoundDfsDemo
```

Stdout:

```text
Root upper bound (ceil): 123
Optimum: 115
Chosen IDs: [B, C]
Chosen weight: 7
Visited: 17, pruned: 2, leaves: 5
Greedy trap optimum: 18
Zero capacity: 0
No items: 0
```

### 8.1. Key Parts of the Code

**Safe sorting:** cross-compares ratios using `BigInteger`, never using `(double)value/weight` to decide ordering when a tight bound proof is required.

**Two choices at a node:** if the item fits, visit the take branch, then the skip branch; each item appears once. `selected[index]=false` is the undo step.

**Bound pruning:** when `upperBound<=best`, no expansion is needed. Initial `best=0` corresponds to the **feasible empty set**, even with no items or capacity 0.

**Reconstruction:** `bestSelected` snapshots when a better leaf is found. Afterward, selected items are sorted by `originalIndex` to print in input order.

**Safe integer bound:** `divideAndRemainder` computes the exact ceiling when an item only has room for a fraction. No `double`, no overflow during cross-multiplication or multiplying value by remaining capacity.

**Weight:** `weight<=capacity-usedWeight` is checked before addition. Since `usedWeight<=capacity` and `capacity` is non-negative `long`, any allowed addition never exceeds `capacity` and never overflows positively.

### 8.2. Meaning of the Counters

- `visited`: number of `dfs` calls, including leaves and pruned nodes.
- `pruned`: number of nodes discarded because **upper bound cannot improve incumbent**.
- `leaves`: number of nodes where all `n` items were decided and visited.
- `overweightSkips`: number of **take** branches invalid due to insufficient capacity; these do not spawn `dfs` calls.

On the example, the include-first version visits 17 nodes, prunes 2 by bound, and reaches 5 leaves. Counts are **outcomes of a specific traversal order and pruning policy**, not constants across all B&B implementations.

### 8.3. Special Cases Handled

- No items: one empty solution with value 0.
- `capacity=0`: with all positive weights, empty solution is optimal.
- `value=0`: zero-value items do not improve the optimum when skipping is allowed; does not affect bound correctness.
- Equal-density items: ties broken by original position, making search deterministic.
- `BigInteger`: total values can exceed `long` across many items, though **weights and node counts** remain bounded by `long`/practical resources.

If input contains zero-weight items, the code **rejects** it rather than dividing by zero in density checks. Preprocessing zero-weight items is possible, provided constraints and reconstruction remain consistent.

## 9. Proving DFS Branch and Bound Returns the Optimal Value

We prove correctness via the decision tree.

### 9.1. Every Leaf Represents a 0/1 Subset

Each level decides a distinct item. The take branch includes the item once; the skip branch excludes it. Hence every root-to-leaf path corresponds to a selection vector `x_i∈{0,1}`.

Because take branches are entered only when capacity suffices, every visited leaf is a **feasible solution**.

### 9.2. Every Feasible Subset Has a Corresponding Path

Take any subset S whose total weight is at most W. Traverse items in sorted order:

- If the item is in S, follow the take branch.
- If not in S, follow the skip branch.

Prefix weights of S never exceed W because weights are positive, so every take branch along S is valid. Thus, **without pruning**, the algorithm can reach S's leaf.

### 9.3. Pruning Never Drops a Solution Better Than the Incumbent

By the proof in Section 4, the upper bound from fractional relaxation is no smaller than the 0/1 optimum of any remainder. Using `ceil` in Section 5 only makes the bound **greater than or equal to** the relaxed value, so it remains safe.

If pruned because `upperBound<=best`, every leaf in that branch has value at most `best`. Such pruning drops no solution improving the incumbent.

### 9.4. Conclusion

Every visited leaf updates the incumbent if better. Every unvisited branch must have been eliminated due to **overweight** or **inability to beat the incumbent**. If a solution existed with value greater than the final `best`, the path to it could not have been safely pruned, contradicting the fact that the algorithm exhausted all open branches.

Thus `best` is the optimal value and `bestSelected` records a feasible subset achieving `best`.

**Important distinction:** there is no theorem saying "sort by ratio and try high items first will always find the optimum first." Correctness comes from **a tree covering both choices** and **a valid bound**, not from greedy ordering.

## 10. Best-First Branch and Bound: Prioritizing Highest Upper Bound

DFS uses a stack and follows one branch deep first. An alternative keeps waiting nodes in a **priority queue**, always popping the node with the highest `upperBound` to expand.

A best-first node needs to store:

- `level`: index of the next item.
- `weight`: weight of chosen items.
- `profit`: value chosen so far.
- `upper`: upper bound of all completions from the node.
- `selected`: items selected so far (e.g., `BitSet`).
- `sequence`: node creation serial number for deterministic tie-breaking.

**Queue rule:** higher bounds have priority; ties can prefer deeper nodes; remaining ties prefer earlier-generated nodes.

### 10.1. Updating the Incumbent Right at Incomplete States

An important point: in **at-most-W** knapsack, the selected set at any feasible node can become a **complete solution** by **skipping all undecided items**. Therefore a feasible node's `profit` is a **valid lower bound** and can update the incumbent right when the node is generated.

This differs from **exact-W** knapsack, where a prefix might not yet be a valid complete solution.

Early updating often prunes more nodes. However, a "leaves expanded" counter then no longer reflects discovered solutions, because an incumbent may be locked in from a **node before depth n**.

### 10.2. Pruning Both on Enqueue and on Dequeue

When generating a node:

1. Update incumbent if node's `profit` is better.
2. Compute `upper`.
3. Enqueue the node only if `upper>incumbent`.

When popping a node from the queue, the incumbent may have increased from another branch after enqueueing. Therefore **re-check** `node.upper>incumbent` before expanding.

The bound need not change just because the incumbent changed; however, the **decision to expand the node** must use the latest incumbent.

## 11. Java 17 — Best-First with PriorityQueue and BitSet

Save as **`KnapsackBestFirstBnBDemo.java`**:

```java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.BitSet;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.PriorityQueue;

public class KnapsackBestFirstBnBDemo {
    record Type(String id, long weight, long value) {}
    record Item(int sourceIndex, String id, long weight, long value) {}

    record Node(
            int level,
            long weight,
            BigInteger profit,
            BigInteger upper,
            BitSet picked,
            long sequence) {}

    record Result(BigInteger optimum, List<String> ids,
                  long expanded, long generated, long pruned) {}

    static final class Solver {
        final long capacity;
        final Item[] items;
        final PriorityQueue<Node> queue;

        BigInteger best = BigInteger.ZERO;
        BitSet bestPicked = new BitSet();
        long generated;
        long expanded;
        long pruned;
        long sequence;

        Solver(Type[] input, long capacity) {
            Objects.requireNonNull(input, "input");
            if (capacity < 0) {
                throw new IllegalArgumentException("Negative capacity");
            }
            this.capacity = capacity;
            items = new Item[input.length];

            for (int i = 0; i < input.length; i++) {
                Type t = Objects.requireNonNull(input[i], "item");
                Objects.requireNonNull(t.id(), "item ID");
                if (t.weight() <= 0 || t.value() < 0) {
                    throw new IllegalArgumentException("Invalid item");
                }
                items[i] = new Item(i, t.id(), t.weight(), t.value());
            }

            Arrays.sort(items, (a, b) -> {
                BigInteger left = BigInteger.valueOf(a.value())
                        .multiply(BigInteger.valueOf(b.weight()));
                BigInteger right = BigInteger.valueOf(b.value())
                        .multiply(BigInteger.valueOf(a.weight()));

                int ratio = right.compareTo(left);
                return ratio != 0 ? ratio
                        : Integer.compare(a.sourceIndex(), b.sourceIndex());
            });

            Comparator<Node> priority = (a, b) -> {
                int byUpper = b.upper().compareTo(a.upper());
                if (byUpper != 0) {
                    return byUpper;
                }

                int byDepth = Integer.compare(b.level(), a.level());
                return byDepth != 0 ? byDepth
                        : Long.compare(a.sequence(), b.sequence());
            };
            queue = new PriorityQueue<>(priority);
        }

        BigInteger upperBound(int from, long usedWeight,
                              BigInteger current) {
            long remaining = capacity - usedWeight;
            BigInteger bound = current;

            for (int j = from; j < items.length; j++) {
                Item item = items[j];

                if (item.weight() <= remaining) {
                    bound = bound.add(BigInteger.valueOf(item.value()));
                    remaining -= item.weight();
                } else {
                    if (remaining > 0) {
                        BigInteger numerator = BigInteger.valueOf(
                                item.value()).multiply(
                                BigInteger.valueOf(remaining));
                        BigInteger[] parts = numerator.divideAndRemainder(
                                BigInteger.valueOf(item.weight()));

                        bound = bound.add(parts[0]);
                        if (parts[1].signum() != 0) {
                            bound = bound.add(BigInteger.ONE);
                        }
                    }
                    break;
                }
            }
            return bound;
        }

        void offer(int level, long weight, BigInteger profit,
                   BitSet picked) {
            generated++;

            // Selected set is a feasible solution: skip all remaining items.
            if (profit.compareTo(best) > 0) {
                best = profit;
                bestPicked = (BitSet) picked.clone();
            }

            BigInteger upper = upperBound(level, weight, profit);
            if (upper.compareTo(best) <= 0) {
                pruned++;
                return;
            }

            queue.add(new Node(level, weight, profit, upper,
                    (BitSet) picked.clone(), sequence++));
        }

        Result solve() {
            offer(0, 0L, BigInteger.ZERO, new BitSet());

            while (!queue.isEmpty()) {
                Node node = queue.poll();

                // A better incumbent may have been found after enqueue.
                if (node.upper().compareTo(best) <= 0) {
                    pruned++;
                    continue;
                }
                expanded++;

                if (node.level() == items.length) {
                    continue;
                }

                Item item = items[node.level()];

                if (item.weight() <= capacity - node.weight()) {
                    BitSet take = (BitSet) node.picked().clone();
                    take.set(node.level());
                    offer(node.level() + 1,
                            node.weight() + item.weight(),
                            node.profit().add(
                                    BigInteger.valueOf(item.value())),
                            take);
                }

                // Do not take the current item.
                offer(node.level() + 1, node.weight(),
                        node.profit(), node.picked());
            }

            // Return items in original input order, not density order.
            List<Item> chosen = new ArrayList<>();
            for (int i = 0; i < items.length; i++) {
                if (bestPicked.get(i)) {
                    chosen.add(items[i]);
                }
            }
            chosen.sort(Comparator.comparingInt(Item::sourceIndex));

            List<String> ids = new ArrayList<>();
            for (Item item : chosen) {
                ids.add(item.id());
            }

            return new Result(best, List.copyOf(ids),
                    expanded, generated, pruned);
        }
    }

    static Result solve(Type[] items, long capacity) {
        return new Solver(items, capacity).solve();
    }

    public static void main(String[] args) {
        Type[] standard = {
            new Type("A", 2, 40),
            new Type("B", 3, 50),
            new Type("C", 4, 65),
            new Type("D", 5, 70)
        };

        Result r = solve(standard, 7);
        System.out.println("Best-first optimum: " + r.optimum());
        System.out.println("Chosen: " + r.ids());
        System.out.println("Expanded: " + r.expanded()
                + ", generated: " + r.generated()
                + ", pruned: " + r.pruned());

        Type[] greedyTrap = {
            new Type("A", 6, 12),
            new Type("B", 5, 9),
            new Type("C", 5, 9)
        };

        System.out.println("Greedy trap optimum: "
                + solve(greedyTrap, 10).optimum());
        System.out.println("Zero capacity: "
                + solve(standard, 0).optimum());
    }
}
```

Run:

```bash
javac -encoding UTF-8 KnapsackBestFirstBnBDemo.java
java KnapsackBestFirstBnBDemo
```

Stdout:

```text
Best-first optimum: 115
Chosen: [B, C]
Expanded: 8, generated: 14, pruned: 6
Greedy trap optimum: 18
Zero capacity: 0
```

### 11.1. Interpreting the Measurements

- `generated`: states **proposed** via `offer`, including states pruned before entering the queue.
- `expanded`: states actually polled and **expanded**.
- `pruned`: states discarded because `upper<=best`, either at generation or when polled from the queue.

On the sample input, best-first generates 14 states, expands 8, and prunes 6 under this bound policy. These numbers cannot be directly compared to DFS `visited` without accounting for how each version defines counters and when incumbents update.

### 11.2. Why Must `BitSet` Be Cloned?

Each node in the priority queue can outlive the parent branch that created it. If nodes shared one `BitSet` reference and one branch mutated it, other nodes would have their **selection history corrupted**, breaking reconstruction.

Each time a node is created, the code clones `picked`. The take version clones and sets the corresponding bit; the skip version keeps a snapshot without that bit. `bestPicked` is also cloned on incumbent updates.

### 11.3. When Is Best-First Disadvantageous?

The priority queue can hold very many open nodes. In the worst case, element count can grow **exponentially**, with each node storing a `BitSet` and `BigInteger`.

DFS uses **less RAM** because it holds one search path and rollback info. Best-first trades memory for the ability to prioritize high-bound nodes; there is no guarantee it always takes less time than DFS on every input.

## 12. Counterexample: Greedy by Ratio Is Not an Exact Algorithm

Consider three items, capacity `W=10`:

| Item | w | v | v/w |
|---|---:|---:|---:|
| A | 6 | 12 | 2 |
| B | 5 | 9 | 1.8 |
| C | 5 | 9 | 1.8 |

Greedy by density:

- Take A (weight 6, value 12).
- Remaining room 4; B and C both weigh 5 and do not fit.
- Greedy result: **12**.

Yet picking B+C:

- Total weight `5+5=10`.
- Total value `9+9=18`.

So the 0/1 optimum is **18**. B&B must explore the **skip-A** branch to find B+C.

### 12.1. Root Bound of This Example

The fractional problem does:

- Take whole A: 6 kg, profit 12.
- Remaining 4 kg, take `4/5` of B: value `9×4/5=7.2`.

Fractional upper bound:

`12+7.2 = 19.2`,

and the safe ceiling-rounded integer bound is **20**.

Thus at the root node:

`greedy feasible = 12 <= optimum_0/1 = 18 <= UB_integer = 20`.

**Distinguish three numbers:** 12 is the value of **a feasible solution**, 18 is the **true optimum**, and 20 is the **relaxed upper bound** used to prune branches. Never return 20 as the answer, as it may require taking a fraction of an item.

## 13. Java 17 — Comparing Greedy, DP, and Brute Force

This program implements **three independent approaches** on small inputs:

- Density greedy to generate a feasible solution, **not guaranteed optimal**.
- 0/1 DP by capacity to get the optimum when W is moderate.
- Brute force over take/skip choices to verify the optimum for small n.

It does not perform branch and bound; its purpose is an **independent oracle** to cross-check the results of both B&B programs.

Save as **`KnapsackGreedyDpBruteCompareDemo.java`**:

```java
import java.math.BigInteger;
import java.util.Arrays;
import java.util.Objects;

public class KnapsackGreedyDpBruteCompareDemo {
    record Item(String id, int weight, long value) {}

    static void validate(Item[] items, int capacity) {
        Objects.requireNonNull(items, "items");
        if (capacity < 0 || capacity == Integer.MAX_VALUE) {
            throw new IllegalArgumentException("Invalid capacity");
        }
        for (Item item : items) {
            Objects.requireNonNull(item, "item");
            if (item.weight() <= 0 || item.value() < 0) {
                throw new IllegalArgumentException("Invalid item");
            }
        }
    }

    static Item[] densitySorted(Item[] input) {
        Item[] sorted = input.clone();
        Arrays.sort(sorted, (a, b) -> {
            BigInteger left = BigInteger.valueOf(a.value())
                    .multiply(BigInteger.valueOf(b.weight()));
            BigInteger right = BigInteger.valueOf(b.value())
                    .multiply(BigInteger.valueOf(a.weight()));
            return right.compareTo(left);
        });
        return sorted;
    }

    static long greedyFeasible(Item[] items, int capacity) {
        validate(items, capacity);
        long result = 0L;
        int remaining = capacity;

        for (Item item : densitySorted(items)) {
            if (item.weight() <= remaining) {
                result = Math.addExact(result, item.value());
                remaining -= item.weight();
            }
        }
        return result;
    }

    static long dpOptimum(Item[] items, int capacity) {
        validate(items, capacity);
        long[] dp = new long[capacity + 1];

        for (Item item : items) {
            // Iterate DOWNWARD: each item is taken at most once.
            for (int c = capacity; c >= item.weight(); c--) {
                long take = Math.addExact(
                        dp[c - item.weight()], item.value());
                dp[c] = Math.max(dp[c], take);
            }
        }
        return dp[capacity];
    }

    static long bruteRecursive(Item[] items, int index,
                               int remaining) {
        if (index == items.length) {
            return 0L;
        }

        long skip = bruteRecursive(items, index + 1, remaining);
        long take = Long.MIN_VALUE;

        if (items[index].weight() <= remaining) {
            take = Math.addExact(items[index].value(),
                    bruteRecursive(items, index + 1,
                            remaining - items[index].weight()));
        }
        return Math.max(skip, take);
    }

    static long bruteOptimum(Item[] items, int capacity) {
        validate(items, capacity);
        return bruteRecursive(items, 0, capacity);
    }

    public static void main(String[] args) {
        Item[] items = {
            new Item("A", 6, 12),
            new Item("B", 5, 9),
            new Item("C", 5, 9)
        };
        System.out.println("Ratio greedy: "
                + greedyFeasible(items, 10));
        System.out.println("0/1 DP optimum: "
                + dpOptimum(items, 10));
        System.out.println("Brute-force optimum: "
                + bruteOptimum(items, 10));

        Item[] classic = {
            new Item("A", 2, 40),
            new Item("B", 3, 50),
            new Item("C", 4, 65),
            new Item("D", 5, 70)
        };
        System.out.println("Classic DP optimum: "
                + dpOptimum(classic, 7));
        System.out.println("Empty items: "
                + dpOptimum(new Item[0], 7));
        System.out.println("Zero capacity: "
                + dpOptimum(classic, 0));
    }
}
```

Run:

```bash
javac -encoding UTF-8 KnapsackGreedyDpBruteCompareDemo.java
java KnapsackGreedyDpBruteCompareDemo
```

Stdout:

```text
Ratio greedy: 12
0/1 DP optimum: 18
Brute-force optimum: 18
Classic DP optimum: 115
Empty items: 0
Zero capacity: 0
```

**Why is this comparison valuable?** On small inputs, dynamic programming and brute force use implementations **independent** of the fractional bound. If both B&B solvers return 18 and 115 just like DP/brute force, that is a much stronger cross-check than comparing B&B against one of its own formulas. No finite test suite replaces the bound-validity proof in Section 9.

### 13.1. Complexities of the Reference Approaches

- **Greedy:** `O(n log n)` comparisons to sort and `O(n)` scan; yields a feasible solution without guaranteeing 0/1 optimality.
- **0/1 DP:** `O(n(W+1))` transitions, `O(W+1)` `long` memory; **pseudo-polynomial** in W.
- **Brute force:** at most `2^n` subsets, `O(2^n)` recursive branches, `O(n)` stack memory when computing only the value; infeasible for large n.
- **B&B:** worst case still scales as `2^n`, yet can prune heavily when bounds are tight and the incumbent is strong.

DP works well when W is small/moderate. B&B is worth considering when W is huge so a `dp[W+1]` table is infeasible while n is moderate and the problem structure enables strong pruning. Neither wins in all scenarios.

## 14. DFS and Best-First: Substantive Comparison

| Criterion | DFS Branch and Bound | Best-First Branch and Bound |
|---|---|---|
| Node management structure | Recursion / stack | Priority queue by upper bound |
| Expansion order | Typically take before skip | Node with higher bound first |
| What is stored | One choice path + incumbent | Frontier of many nodes, each with selection |
| Worst-case memory | `O(n)` for path/stack, excluding input | Can be `O(2^n)` nodes |
| Needs valid upper bound? | Yes | Yes |
| Can find good solutions early? | Yes, depending on branch order | Yes, depending on bound tightness |
| Stops with optimum when queue/tree pruned? | Yes | Yes |
| Practical performance | Depends on order and pruning | Depends on bound priority, queue cost, and memory |

The two Java implementations intentionally use **different incumbent update timing**: DFS updates at leaves, best-first updates right at feasible prefixes. Therefore never conclude best-first is "exactly 17/8 times faster" from counter values. Those are two metrics with **different definitions**, aside from priority queue and `BigInteger` overhead.

### 14.1. Hybrid Techniques

A system can:

1. Run a feasible greedy pass for an **initial incumbent**.
2. Run DFS B&B to save RAM.
3. Sort items by density for fractional bounds.
4. At each node, try the more promising branch first (e.g., compute both children's bounds to pick order).
5. If out of time, return the best solution found **together with a gap certificate** based on bounds of unprocessed branches, instead of claiming optimality.

If time expires before the tree is proven exhausted of improving branches, you must report **optimality not proven**, even with a good solution in hand.

## 15. Lower Bound, Upper Bound, and Optimality Gap

In maximization:

- **Lower bound on the optimum:** value `L` of a feasible solution (incumbent). We know `L<=OPT`.
- **Upper bound on the optimum:** a number `U` such that `OPT<=U`, obtainable as the max bound across unprocessed nodes and current best.

Once we have:

`L <= OPT <= U`,

we know the uncertainty interval of the optimal solution.

If `L=U` on an integer scale, the current solution is proven optimal.

### 15.1. Early-Stopping Certificate

Suppose `best=115`, yet the queue still holds a node with bound 123. We have **not** proven the optimum is 115 from those numbers alone, even though the sample's true optimum is 115. Unprocessed nodes **could** contain solutions from 116 to 123 given current information.

If every unprocessed node has `UB<=115`, then no node can improve the incumbent: **115 is proven optimal**.

**Never confuse `UB(root)` with the returned optimum.** The root bound only establishes a feasible interval, not a 0/1 solution.

### 15.2. What Does a Bound Smaller Than Current Value Indicate?

If you compute `UB(node)<currentValue` with non-negative values and a feasible prefix, almost certainly the bound was miscomputed, because we can always complete by skipping remaining items to earn at least `currentValue`.

The sample code starts bounds at `currentValue` and adds only non-negative values, avoiding this anomaly.

## 16. What Other Upper Bounds Could Be Used?

### 16.1. Sum of Remaining Values Bound

A very simple bound:

`UB_simple = currentValue + Σ_(j>=index) v_j`.

Because it drops capacity limits completely, it is definitely an upper bound (for non-negative values). Yet it is usually **very loose** because it adds items that definitely do not fit.

Advantage: suffix sums can be precomputed once to fetch bounds in `O(1)` per node. Disadvantage: little pruning.

### 16.2. Fractional Relaxation Bound

The bound already used:

`UB_fractional = currentValue + optimum_fractional(suffix, remainingCapacity)`.

Tighter than or equal to the value-sum bound because it still respects capacity while allowing fractions. Once density-sorted, it can be computed by scanning from `index`; the Java code takes `O(n-index)` per bound evaluation.

Prefix sums of weight/value can be precomputed to find the split point via binary search in some setups, yet correctness must be proven when earlier items are decided and the suffix changes per node.

### 16.3. Tighter Relaxation Bounds

Another relaxation or a small DP over remaining items could yield a tighter bound. Yet computing an expensive bound at **every node** can make B&B slower despite fewer nodes.

Balance:

`bound computation cost × node count` against `number of pruned branches`.

### 16.4. Lower Bound from a Greedy Solution

Taking whole items that fit in density order yields a **feasible solution**, so it can update the incumbent. Yet **never use** the greedy value as `UB`.

A good solution-building heuristic is a **lower-bound** tool, while a relaxation permitting more choices than the original problem is an **upper-bound** tool.

## 17. Tricky Bugs in Ratio Sorting and Fractional Bounds

### 17.1. Using Integer Division

Sorting by `value/weight` when both are `int` makes Java perform integer division, e.g., `50/3=16` and `65/4=16`. Items with different densities get treated as equal and misordered; fractional greedy bounds risk becoming suboptimal.

**Fix:** use cross-multiplication with an overflow-free type (like `BigInteger`) or a floating-point comparison rigorously analyzed for safety.

### 17.2. Sorting by Absolute Value Instead of Density

A high-value, very heavy item is not always better than a lower-value, lighter item when limited capacity remains. Fractional greedy **must** use `v/w`, not just `v`.

### 17.3. Using Integer Greedy as the Bound

In `A(6,12), B(5,9), C(5,9), W=10`, integer greedy gives 12 while the optimum is 18. Using `UB=12` when the incumbent reaches 12 wrongly prunes the branch holding B+C. **Fix:** the bound must allow fractional parts or use another valid relaxation.

### 17.4. Overflowing `long` Cross-Multiplication

With large values/weights, `v_a*w_b` can exceed `Long.MAX_VALUE` even though individual fields are valid. The comparator can return inverted signs, corrupting density order. **Fix:** `BigInteger` or overflow-safe exact fraction comparison.

### 17.5. Rounding Bounds Down Due to `double`

A bound using `double` cast to `long` can fall below the true bound due to precision error. **Fix:** compute bounds in exact integers (`BigInteger`) or a proven conservative rounding procedure. Do not rely on an arbitrary epsilon.

### 17.6. Adding All Remaining Items, Then Adding a Fraction Again

The fractional bound must **take items that fit**, then **at most a fraction of the first item that does not fit**. Once capacity runs out, stop. Continuing to add profit only makes the bound looser and no longer the relaxation optimum, causing confusion in analysis.

### 17.7. Computing Bounds Over the Entire Input at Every Node

Items **already skipped** have no right to reappear in child solutions. Re-adding them makes bounds **overly loose** (though possibly still safe). Accidentally subtracting taken items wrongly or miscomputing used weight can make bounds **too low** and cause bad pruning.

**Fix:** clearly define `index`, undecided suffix, `currentWeight`, and `currentValue`; relax only items **still eligible to be chosen**.

## 18. Bugs in State, Incumbent, and Reconstruction

### 18.1. Pruning When `currentValue` Is Low

Comparing `currentValue <= best` and pruning is wrong: remaining items can add substantial value. You must use the **upper bound after completion**.

### 18.2. Updating `best` from an Over-Capacity Plan

`best` must only update from **feasible solutions**. A plan with huge value whose total weight exceeds W is not a valid lower bound; it can cause the algorithm to prune away every real solution.

### 18.3. Pruning on `upper==best` When All Optimal Solutions Are Needed

If only one optimal solution is requested, `<=` is right. If **all optimal subsets** are wanted, another solution achieving `best` may exist in a branch with `UB==best`; avoid pruning those branches prematurely.

### 18.4. Forgetting to Undo `picked`

DFS shares one Boolean array across branches; forgetting `picked[index]=false` can leave items from an earlier branch in the reconstructed result.

### 18.5. Sharing a `BitSet` Across Queue Nodes

Best-first stores multiple states simultaneously; each node needs an **independent snapshot**. Sharing a mutable `picked` reference corrupts states across branches.

### 18.6. Unconditionally Eliminating "Dominated" Items

In 0/1 knapsack, **you cannot always delete item B just because an item A exists that is lighter and more valuable**. Reason: A can be taken as well, and the optimal solution might require **both A and B**.

Example:

```text
Capacity = 3
A: weight 1, value 5
B: weight 2, value 4

A is lighter and more valuable than B.
Yet the optimal solution takes BOTH A+B → weight 3, value 9.
Deleting B would leave only value 5.
```

In 0/1 problems, dominance arguments must account for copy counts and already-selected items; a simple one-to-one item elimination rule like above is **unsafe in general**.

### 18.7. Losing Input Positions During Sorting

If the problem expects original item names/IDs or indices, store `originalIndex` before density sorting. The first item after sorting is not necessarily item 0 in the input.

### 18.8. Forgetting Numeric Type Bounds

`usedWeight+w_i` can overflow if added before checking. `value` times `remaining` in bound computation can overflow. Use `capacity-usedWeight` to check fit, and `BigInteger` for large products/sums.

### 18.9. Allowing Zero Weights While Dividing by Weight

`v/0` is undefined. If a 0/1 item has weight 0 and positive value, we can **take it for free** once (and add to the result), though this Java demo **does not support** that case; it throws an input error to keep bound preconditions clear.

### 18.10. Confusing Traversal Order with Correctness

Trying **take first** or **skip first** can both return the optimum if all necessary branches are explored and pruning is safe. Order affects **node count** and **when good solutions are found**, without changing the mathematical problem.

## 19. Theoretical Complexity and Memory

### 19.1. Worst Case Remains Exponential

With n items, without pruning the binary tree has at most:

`1 + 2 + 4 + ... + 2^n = 2^(n+1)-1` nodes.

At each node, computing the fractional bound by scanning a suffix of length up to n takes `O(n)` basic operations, giving a time upper bound for this demo of:

`O(n·2^n + n log n)`

under a unit-cost arithmetic model, excluding `BigInteger` bit-length costs and state copying on updates.

Some inputs permit heavy pruning; others yield bounds that hardly prune anything. B&B does **not** turn general 0/1 knapsack into a polynomial-time algorithm in the worst case.

### 19.2. DFS Memory

- Item array, sort order, and `selected`: `O(n)`.
- Recursion stack: at most `O(n)` frames.
- Best-solution snapshot: `O(n)`.
- Temporary `BigInteger` objects for bound computation: depends on bit length and GC behavior.

Thus search-structure memory is **`O(n)`** without storing all nodes. In practice, very large n can still trigger `StackOverflowError` on the JVM due to recursion depth n.

### 19.3. Best-First Memory

The priority queue can hold **exponentially many** nodes, each storing a `BitSet`, `BigInteger`, and metadata. Total memory can reach `O(n·2^n)` bits or more depending on path representation and queue overhead; linear memory like DFS cannot be promised.

Priority queue push/pop takes `O(log Q)` for Q queued nodes, plus bound cost and `BitSet` cloning.

### 19.4. When Does DP Beat B&B?

0/1 dynamic programming:

`dp[c] = max(dp[c],dp[c-w_i]+v_i)` with decreasing c,

takes `O(nW)` time and `O(W)` memory for integer weights/capacity when W is small enough.

When n is large yet W is small, DP is typically more reliable and predictable than B&B. When W is huge relative to RAM, a `dp[W+1]` table becomes infeasible while B&B remains viable for moderate n — **if** bounds prune strongly enough.

Evaluate **n, W, density/value distributions, capacity relative to total weight, and time/RAM budgets** together, not just algorithm names.

## 20. Edge Cases and Input Contract

| Situation | Outcome / handling matching lesson |
|---|---|
| `n=0` | Empty set, optimum `0` |
| `W=0`, all `w_i>0` | Take nothing, optimum `0` |
| An item has `w_i>W` | Cannot take; take branch eliminated |
| An item has `w_i==W` | Can take item whole |
| All `v_i=0` | Empty set optimum `0`; bound 0 prunes immediately |
| Two items have equal density | Stable tie-break by original index |
| Multiple tied optimal subsets | Returns one subset; tie-break/pruning picks which |
| `w_i=0, v_i>0` | Needs separate handling; demo rejects |
| `v_i<0` | Demo rejects to preserve non-negative bound assumption; with skipping allowed, negative items never help maximize |
| Very large `W` | DFS avoids allocating a `W+1` array, yet can still take exponential time |
| Value sums exceed `long` | B&B code uses `BigInteger` for sums/bounds |
| Negative weight or capacity | Violates contract; rejected |
| Exact capacity `W` required | Do not reuse program unchanged; must change feasibility and incumbent rules |
| Need all optimal subsets | Must adjust pruning/collection logic |

### 20.1. Do Zero-Value Items Break the Bound?

No. When `v=0`, density is 0 and items sort to the end if others have positive value. The fractional optimum can skip them; bounds add nothing for them. When taking items is optional, the empty set is optimal if all values are 0.

### 20.2. What If Negative-Weight Items Exist?

Negative weights make no sense in the standard knapsack model and break capacity-limit arguments as well as density greedy. Do not try to "fix" them with absolute values; a different problem model is required.

### 20.3. What About Negative Values with Positive Weights?

In maximization with optional skipping, taking a negative-value item gives no benefit if it also consumes capacity. Such items can be filtered out beforehand in the standard variant. However, variants requiring **an exact item count**, **exact weight**, or item dependencies need separate handling; the code accepts only non-negative values.

## 21. Independent Testing, Not Just Checking Sample Output

### 21.1. Brute-Force Oracle for Small n

For small n (e.g., `n<=20` for local tests), enumerate every mask from 0 to `2^n-1`:

```text
bestBrute = 0

for each mask:
    sumWeight = 0
    sumValue = 0

    for each item i:
        if bit i of mask is 1:
            sumWeight += w[i]
            sumValue += v[i]

    if sumWeight <= W:
        bestBrute = max(bestBrute, sumValue)
```

This is an **oracle pseudocode**, not a B&B algorithm. It uses no fractional bounds, so it catches bound bugs whenever B&B returns a different value.

### 21.2. Comparing with 0/1 DP

For moderate W, use DP as in Section 13 to cross-check the optimum. Capacity-based DP enforces single item use via a **descending `c` loop**. It is completely independent of ratio sorting and fractional bounds.

When B&B, DP, and brute force agree on many small/random tests, it signals solid implementation, though it **does not replace proving the bound valid**.

### 21.3. Checking Reconstructed Item Sets

Besides the optimal value, verify:

1. Each original item appears **at most once**.
2. All item indices/names point to valid input items.
3. Total weight of chosen items `<= W`.
4. Total value of chosen items equals the returned optimum.
5. With multiple optima, chosen subsets may differ yet still be valid.

Especially for best-first, `BitSet` must be cloned so each node retains its own selection.

### 21.4. Key Test Cases

| Input | Optimum | What is tested |
|---|---:|---|
| A `(2,40)`, B `(3,50)`, C `(4,65)`, D `(5,70)`, W=7 | **115** | B+C optimal, ratio greedy fails |
| A `(6,12)`, B `(5,9)`, C `(5,9)`, W=10 | **18** | Skipping the first high-density item pays off |
| Single item `(w=2,v=5)`, W=1 | **0** | Cannot take item heavier than W |
| Single item `(w=2,v=5)`, W=2 | **5** | Fits capacity exactly |
| Two items `(w=1,v=5)`, `(w=2,v=4)`, W=3 | **9** | Do not unconditionally delete "dominated" items |
| Two equal-density items `(1,2)` and `(2,4)`, W=3 | **6** | Tie-break still gives right optimum |
| Three zero-value items, positive W | **0** | Empty set achieves optimum |
| No items | **0** | Base case |
| W=0, all positive weights | **0** | No out-of-bounds array access |
| Small W, large n | Cross-check DP | B&B may explore many branches |
| Very large values | Cross-check `BigInteger` | No overflow in bound products/sums |

### 21.5. A Stronger Bound Test

For any node with small n, brute-force **only undecided items** to find `trueBestCompletion`. Compute `UB(node)` and check:

`UB(node) >= trueBestCompletion`.

This directly tests bound **admissibility**, not just final optima. Construct states including both taken and skipped items to avoid comparing bounds against the wrong subset space.

If even one node has `UB<trueBestCompletion`, the bound is **unsafe** and risks returning wrong answers — regardless of whether earlier optimum tests passed.

## 22. Practice Exercises with Answers

### Exercise 1 — Identifying Branches

In 0/1 knapsack, at a node considering item `i`, at most how many branches can exist?

**Answer:** at most two, **take** or **skip**. The take branch exists only if adding the item does not exceed capacity.

### Exercise 2 — Distinguishing Bound and Solution

Three items with `W=10`: integer greedy returns 12, fractional relaxation returns 19.2. Which numbers can serve as lower and upper bounds on the optimum?

**Answer:** 12 is a **lower bound** because it comes from a feasible solution; 19.2 is an **upper bound** because the fractional problem contains all 0/1 solutions. For an integer ceiling bound, use 20.

### Exercise 3 — Checking Pruning Safety

A branch has `UB=95`, `incumbent=100`. Can it be pruned?

**Answer:** yes, provided UB is proven valid and incumbent is a feasible solution, since the branch cannot beat 100.

### Exercise 4 — Do Not Prune by Current Value

A node has reached `currentValue=20`, `incumbent=100`, yet three high-value items remain. Can we prune merely because 20 is less than 100?

**Answer:** no. We must bound the **achievable value upon completion**; the branch may add more than 80 in value.

### Exercise 5 — Computing Fractional Bound

With density-sorted A(2,40), B(3,50), C(4,65), D(5,70), `W=7`, compute the root fractional UB.

**Answer:** take A+B for value 90, remaining 2/4 of C gives value 32.5. Fractional UB is `122.5`, safe integer ceiling `123`.

### Exercise 6 — Branch Containing the Optimum

Why could B+C with value 115 never be found by an algorithm forced to always take A before considering B,C?

**Answer:** B+C **does not contain A**, so the skip-A branch must be preserved. Density greedy is not a proof of 0/1 optimality.

### Exercise 7 — Overflow When Sorting Ratios

Two items have large values/weights; `long` may overflow in `v_a*w_b`. How can they be compared accurately?

**Answer:** cross-multiply with `BigInteger` and compare `v_a*w_b` against `v_b*w_a`; with positive weights, ordering matches density.

### Exercise 8 — Using Ceiling Instead of Floor

Fractional UB is 122.5. Does using 123 as the bound produce a wrong answer?

**Answer:** no. 123 is **higher** than the true bound so it remains a valid upper bound, though it may prune less. Floor 122 is also a valid integer bound when 0/1 profits are integers **and 122.5 is computed exactly**, whereas unchecked floating-point floor rounding can break the bound.

### Exercise 9 — Restoring Original Items

After density sorting, item C moves to index 1 in the array. What goes wrong if sorted array indices are printed?

**Answer:** sorted positions no longer match input indices. You must store `originalIndex` or IDs and reconstruct from them.

### Exercise 10 — `capacity=0` Case

With all `w_i>0`, `W=0`, what is the optimum?

**Answer:** 0, empty set. Root upper bound is also 0; B&B can prune immediately while returning a valid solution.

### Exercise 11 — Comparing DFS and Best-First

Both versions use valid fractional UB; which is always faster?

**Answer:** neither is always faster. DFS usually saves memory; best-first can prioritize promising nodes yet holds a larger frontier and pays heap/cloning costs.

### Exercise 12 — Is B&B Polynomial?

Since many branches get pruned on the sample, can we claim B&B solves all 0/1 knapsacks in `O(n²)`?

**Answer:** no. Worst-case node count can still grow near `2^n`; with suffix-scanning bounds, the sample code has an `O(n·2^n)` upper bound under unit-cost arithmetic.

### Exercise 13 — "Dominated" Item

A `(w=1,v=5)`, B `(w=2,v=4)`, `W=3`. Can we delete B because A is lighter and more valuable?

**Answer:** no. Both A+B can be taken, reaching 9; deleting B loses the optimum. This is a common mistake when misapplying dominance to 0/1 knapsack.

### Exercise 14 — All Optimal Solutions

The problem requires listing **every optimal item set**. Can we prune branches with `UB<=best`?

**Answer:** not always. When `UB==best`, a branch may still contain another subset with the same optimal value. Pruning and collection rules must fit the listing goal.

### Exercise 15 — Bound After Skipping an Item

In a branch that decided to **skip A**, may the fractional fill take A again?

**Answer:** no. The branch bound must consider only **undecided items**, because skipping A is fixed. Including A only makes the bound looser, yet mixing up fixed weights/values causes bugs.

### Exercise 16 — When Can Optimality Be Concluded?

A B&B tree already has `incumbent=115`. What condition on all unprocessed branches proves 115 is definitely optimal?

**Answer:** every unprocessed branch has bound `<=115`, or was proven infeasible/invalid. Once no branch can improve, 115 is proven optimal.

## 23. Checklist Before Submitting a B&B Solution for 0/1 Knapsack

1. **Is the problem truly 0/1 rather than unbounded/bounded?** Does each item appear once in the tree?
2. **Is the objective maximizing total value within weight at most W?** If exact-fill or multi-resource, adjust conditions.
3. **Is state clearly specified?** `index`, `usedWeight`, `currentValue`, `selected`, incumbent.
4. **Do take and skip branches cover all possibilities?** Prune take only when capacity is insufficient.
5. **Is the bound a proven upper bound?** Is the fractional knapsack relaxation valid under the problem rules?
6. **Is density sorting exact?** Avoid integer division and product overflow in the comparator.
7. **If the bound has fractions, is rounding safe?** Exact ceiling with big integers if needed.
8. **Does the bound inspect only the undecided suffix?** Never accidentally re-pick skipped items.
9. **Does the incumbent come from a feasible solution?** Never let an over-W plan become `best`.
10. **Does the pruning condition match the output goal?** `UB<=best` for one optimal solution; adjust if listing all optima.
11. **When using DFS, is undo performed accurately?** Especially the `selected` array.
12. **When using best-first, is each node's state cloned?** Never share a mutable `BitSet`.
13. **Is the item set restored in original input indices?** Sorting is just a traversal technique.
14. **Have exponential worst cases been considered?** Do not judge solely by speed on one example.
15. **Is RAM sufficient for a Best-First frontier?** The priority queue can grow very large.
16. **Were empty input, `W=0`, overweight items, 0 values, and ties tested?**
17. **Were weight and value overflows checked?** Use `capacity-usedWeight` and sufficiently wide numeric types.
18. **Was it cross-checked against DP and brute force on small tests?** Check feasibility of reconstructed items too.
19. **Were greedy counterexamples tested?** Picking the highest-density item first is not always optimal.
20. **If stopping early due to time, are current solution and remaining bound reported instead of claiming optimality?**

**Key takeaway:** Branch and bound for 0/1 knapsack does **not** mean "take the item with highest `v/w`." At each node, the algorithm considers **take/skip**, maintains a best feasible solution `best`, and computes an **upper bound** by relaxing undecided items into **fractional knapsack**. If `UB<=best`, the branch cannot improve and is safely pruned. DFS generally saves memory; Best-First prioritizes large bounds at the cost of frontier size. **Correctness lies in proving the upper bound and exploring all unpruned branches**, while performance depends on bound tightness, branch ordering, and data structures.
