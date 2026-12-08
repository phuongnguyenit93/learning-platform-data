# Constructing Bounds via Constraint Relaxation

**Branch and bound (B&B)** is a method for finding optimal solutions by partitioning the solution space into subproblems (**branch**) and discarding subproblems guaranteed not to improve upon the best known solution (**bound**). The key step is constructing a **valid bound**: a number proven to be no lower than any feasible solution in the branch (for **maximization** problems), or no higher than any feasible solution (for **minimization** problems).

**Constraint relaxation** is a common way to build bounds: replace a hard subproblem with an **easier** problem that permits additional solutions rejected by the original problem. Expanding the solution space puts the relaxed extremum on the **optimistic** side of the original extremum. For example, in 0/1 knapsack, allowing a **fraction of an item** turns the hard problem into **fractional knapsack**, solvable greedily by value/weight ratio and providing an **upper bound** on the optimal value of any integer selection.

This lesson belongs to **Branch and Bound**. It covers definitions of upper/lower bounds, safe pruning conditions, how to derive bounds from relaxation, the fractional formula for 0/1 knapsack, pros and cons of tight vs. weak bounds, handling exact rounding, branching strategies, minimization variants, and constraints that must be preserved. It includes a **standalone Java 17+ program**, expected output, and brute-force cross-checking suggestions.

**Learning objectives:** state why relaxation gives valid bounds; distinguish **incumbent** (an actually feasible solution) from **relaxation bound** (a value that may not be achievable); build node-level bounds rather than only at the root; apply pruning conditions in the right direction; prove correctness and understand why worst-case time can still be exponential.

## 1. Original Problem, Subproblems, and Best Known Solution

Suppose a maximization problem has feasible set F and objective function `v(s)`. The optimal value is:

**`OPT = max_{s∈F} v(s)`.**

In branch and bound, a node N represents the subset `F(N) ⊆ F` after fixing some decisions. For instance, in 0/1 knapsack we may fix several items as taken or skipped; remaining items are undecided.

We typically maintain:

- **Current best solution (incumbent):** an **actually feasible** solution with value B. Since we are maximizing, **`B≤OPT`**.
- **Node upper bound `U(N)`:** a number satisfying **`OPT(N)≤U(N)`**, where `OPT(N)` is the optimal value of solutions in branch N.
- **Pruning rule:** if **`U(N)≤B`** then no solution in N can **improve** the best value B. The entire N can be discarded if the goal is only **the optimal value** or **one optimal solution**.

In **minimization** problems, the signs flip: incumbent B is a feasible solution so `B≥OPT`; a **lower bound `L(N)≤OPT(N)`** allows pruning when **`L(N)≥B`**.

| Objective type | Feasible incumbent B | Bound from relaxation | Pruning condition when only one optimal solution is needed |
|---|---|---|---|
| **Maximization** | B is a **lower bound** on OPT | **Upper bound** U(N) | `U(N)≤B` |
| **Minimization** | B is an **upper bound** on OPT | **Lower bound** L(N) | `L(N)≥B` |

Never confuse a **greedy yet feasible value** with an upper bound for maximization: a greedy solution can be below the optimum and therefore provides only a **lower bound**. Conversely, the optimal value of a relaxed problem can be higher than any integer solution and is not necessarily a valid plan to output.

### How Should a Branch Be Interpreted?

With n items in a knapsack, at a node considering the first k items in a chosen order:

- "Take" items contribute a known weight and value.
- "Skip" items cannot reappear in the branch.
- Items from k onward remain open decisions.
- A branch violating capacity is immediately infeasible and needs no expansion.
- A bound must be computed **over the exact remaining item set**, never accidentally re-allowing skipped items or reusing taken items.

The last point is crucial: the bound must bound the **current subproblem**, not an optimistic formula unrelated to fixed decisions. A bound that is "too high" may still be safe though weak at pruning; a bound that is "too low" can **prune away the optimal solution**.

## 2. The Constraint Relaxation Principle

At node N of a maximization problem, let the original subproblem have feasible set `F(N)`. We build a relaxed problem with feasible set `R(N)` such that:

**`F(N) ⊆ R(N)`.**

Using the **same objective function** on both sets:

**`max_{s∈F(N)} v(s) ≤ max_{s∈R(N)} v(s) = U_relax(N)`.**

Thus `U_relax(N)` is a **valid upper bound** for maximization. We are allowed to solve an **easier** problem because its extremum cannot be lower than the original problem's extremum.

For **minimization**, the relation reverses:

**`min_{s∈R(N)} v(s) ≤ min_{s∈F(N)} v(s)`.**

Here the relaxed value is a **lower bound**, not an upper bound.

### "Relaxation" Means Expanding the Solution Set

Common examples:

- Replace decision variable condition `x_i∈{0,1}` with `0≤x_i≤1` (**integrality** relaxation).
- Drop certain conflict, connectivity, or ordering constraints, allowing previously forbidden configurations.
- Replace a combinatorial problem with a **linear programming relaxation (LP relaxation)** containing all valid integer solutions as special points.
- Relax a hard constraint via **Lagrangian penalties**, deriving a bound with the appropriate sign.

The relaxed problem does not need its solution to correspond to a valid solution of the original problem. It only needs to be easy to solve and satisfy the proven inclusion/bound relation.

**Note:** arbitrarily **adding new constraints** shrinks the feasible set and is no longer a relaxation of the kind above; for maximization, the new extremum can be **lower** than the node's optimum, making the upper bound wrong. Other bounding methods not directly based on feasible-set inclusion require their own proof.

## 3. Bound Strength and Computation Cost

A good bound has two properties:

1. **Admissible:** never prunes any branch capable of improving the incumbent.
2. **Sufficiently tight:** close to the subproblem's optimum, allowing `U(N)≤B` or `L(N)≥B` to trigger early.

Example maximization with `OPT(N)=11` and incumbent `B=11`:

- Upper bound 50 is valid, yet **cannot prune** the branch.
- Upper bound 12 is valid, still **cannot prune**.
- Upper bound 11 is valid and **can prune**.
- Upper bound 10 is **invalid** when `OPT(N)=11`; pruning with it can lose the optimal solution.

A tighter bound may take more time or RAM to compute. Total B&B runtime depends on **expanded nodes × bound computation cost**, not only on nodes pruned. Solving a huge LP at every node is not always faster than using a simpler bound.

If you have two **valid upper bounds** `U₁` and `U₂` for the same maximization node, then:

**`min(U₁,U₂)` is still a valid upper bound**, and no weaker than either bound. Similarly for minimization, **`max(L₁,L₂)`** of valid lower bounds remains a valid lower bound. However, you must pay the cost of computing those bounds.

## 4. Main Example: 0/1 Knapsack Problem

Given n items. Item i has:

- **Positive** integer weight `w_i>0`.
- **Non-negative** integer value `v_i≥0`.

The knapsack has integer capacity `W≥0`. Each item is chosen **at most once**, with decision variable `x_i∈{0,1}`.

The problem is:

**Maximize `Σ v_i x_i`**, subject to:

- `Σ w_i x_i ≤ W`;
- `x_i∈{0,1}`.

When item count is moderate, all subsets can be checked in `O(2ⁿ)` branches. Branch and bound may still inspect exponentially many nodes in the worst case, yet tries to **prune early** using node upper bounds.

### Relaxing into Fractional Knapsack

Keep the capacity constraint, but replace:

**`x_i∈{0,1}` with `0≤x_i≤1`.**

In other words, the relaxed problem allows **taking a fraction of an item**. Every 0/1 selection remains valid when fractions are permitted, so:

**`OPT_0/1 ≤ OPT_fractional`.**

Fractional knapsack has non-negative values and positive weights, and its optimal solution is achieved by **prioritizing higher `ρ_i=v_i/w_i` ratios first**, taking whole items while capacity permits, and finally possibly taking a **fraction of the next item**. Items with `v=0` do not increase the bound and cause no correctness difficulty.

This is a key relaxation step: the 0/1 problem is harder because partial items are forbidden, whereas the fractional problem has a greedy optimal rule by an **exchange argument** (if a fractional solution uses part of a low-ratio item while a higher-ratio item is not yet exhausted, shifting a small amount of weight to the higher-ratio item cannot decrease value).

## 5. Building the Fractional Bound at a Node

Suppose items are sorted by **descending value/weight ratio**. At a node:

- `pos` is the index of the next **undecided** item.
- `usedWeight` is the total weight of items already selected in the branch.
- `currentValue` is the total value already selected.
- `remaining = W−usedWeight≥0` is the remaining capacity.

We **preserve fixed decisions**, allowing fractional selection only on items in `pos..n−1`.

To compute the upper bound:

1. Start with `U=currentValue`, `space=remaining`.
2. Iterate through undecided items in descending `v_i/w_i` order.
3. If `w_i≤space`, allow taking the whole item, add `v_i` to U, and subtract `w_i` from `space`.
4. If `w_i>space>0`, allow taking fraction `space/w_i` of the item, add **`space·v_i/w_i`** to U, and stop.
5. If capacity runs out or items run out, stop.

The resulting value is the **optimum of the suffix fractional problem** plus the prefix value already selected. Since every 0/1 solution in the branch is a solution to this fractional problem, U is an upper bound for the branch.

### Tracing a Bound Calculation

Three items in descending ratio order:

| Index | Weight | Value | Ratio `v/w` |
|---:|---:|---:|---:|
| 0 | 2 | 5 | 2.5 |
| 1 | 3 | 6 | 2.0 |
| 2 | 4 | 7 | 1.75 |

Capacity **W=5**.

At the **root**, nothing taken or skipped yet: take all of item 0 (w=2,v=5), then item 1 (w=3,v=6); total fractional value **11**. Since this is also a valid 0/1 solution, the true integer optimum is **11**.

Suppose item 0 is taken, yet **item 1 is skipped**. Remaining `room=3` and only item 2 (w=4,v=7) remains. The relaxation allows taking `3/4` of item 2, adding `7·3/4=5.25`. Total real bound is **`5+5.25=10.25`**, lower than incumbent 11, so this branch definitely cannot improve.

If **item 0 is skipped**, remaining items are 1 and 2: take all of item 1 for 6, leaving `room=2`, take half of item 2 for 3.5; bound is **`9.5`**. This branch cannot reach value 11 either.

Using **node-level bounds**, after finding the solution of value 11, we can eliminate the remaining branches without enumerating every subset.

## 6. Rounding the Bound: Only the Right Direction Is Safe

The fractional value can be non-integer, whereas the 0/1 knapsack objective here is a **sum of integer values**. If the exact fractional bound is F, we know:

`OPT_integer ≤ F`.

Since `OPT_integer` is an integer, we obtain a **tighter yet still safe** integer bound:

**`OPT_integer ≤ floor(F)`.**

For example `F=10.25` ⇒ an integer solution cannot exceed **10**. Hence we can use **floor(F)** as an integer upper bound. Using `ceil(F)=11` is still a valid upper bound, though **weaker**, potentially missing pruning opportunities.

**Critical condition:** F must be computed **exactly** or guaranteed **never underestimated**. Taking `floor` of a `double` result with negative rounding error can turn a valid bound into one that is **too low**, especially near integers or with very large values.

### Computing the Exact Integer Bound in Java

With integer `currentValue`, whole items sum to an integer, and at most one item is fractional. If `space` remains and the next item has value v, weight w, we add:

**`floor(space·v/w)`.**

Use `BigInteger` for exact integer multiplication and division:

~~~java
// Illustrative snippet, placed in an appropriate Java method.
BigInteger part = BigInteger.valueOf(space)
        .multiply(BigInteger.valueOf(value))
        .divide(BigInteger.valueOf(weight));
upper = upper.add(part);
~~~

Since `space,v≥0` and `weight>0`, `BigInteger` integer division equals the exact floor of the fraction. There is no rounding down from floating-point error. The sum of integer parts and the fractional part **is floored accurately** because all whole items contribute integers.

For **non-integer** values or objectives, you must not blindly apply this floor operation. Use a bound in an appropriate numeric type/precision and round toward the **safe side**.

### Ratio Sorting Also Needs Precision

Comparing two items a and b via:

`v_a/w_a > v_b/w_b`

when `w_a,w_b>0` is equivalent to:

**`v_a·w_b > v_b·w_a`.**

However, products can overflow `long` if numbers are large, so the Java code uses `BigInteger` for **exact cross-multiplication** in the comparator. Do not sort with `double(v)/w` when precision is part of the bound proof; wrong ordering can cause fractional greedy to **miss the relaxation optimum**, so the computed value is no longer a safe upper bound.

## 7. Maintaining the Incumbent and Pruning Conditions

Suppose we have a feasible subset of value B. Initially the empty set is valid because `w_i>0`, `v_i≥0`, and `W≥0`, so we can set **`B=0`**. Whenever a better solution is found, update B and save the corresponding subset.

At node N:

- If `usedWeight>W`, the branch is **infeasible**; do not expand.
- Compute `U(N)` from the fractional relaxation of remaining items.
- If **`U(N)≤B`**, discard N because it cannot improve `best`.
- Otherwise, pick a remaining item and create two branches: **take** (if it fits) or **skip**.
- Once all items are decided, if value beats B, update incumbent.

A DFS structure:

~~~text
search(pos, usedWeight, currentValue):
    if pos == n:
        if currentValue > best:
            best = currentValue
            save chosen set
        return

    upper = fractionalUpperBound(pos, usedWeight, currentValue)
    if upper <= best:
        return  // Cannot improve current incumbent.

    item = sortedItems[pos]

    if usedWeight + item.weight <= capacity:
        mark item as taken
        search(pos+1, usedWeight+item.weight,
               currentValue+item.value)
        unmark item

    search(pos+1, usedWeight, currentValue) // Skip item.
~~~

**Why explore the take branch first?** After sorting items by value density, trying take first often finds a good solution early, raising incumbent B and strengthening pruning. This is only a **traversal-order heuristic**, not required for correctness; sometimes another order is more effective.

### Is Pruning on Equality Safe?

If only the **optimal value** or **one optimal solution** is needed, pruning on `U≤B` is valid: a branch that can at best **equal B** cannot improve. However, if the problem asks to **list all optimal solutions** or count optimal solutions, pruning on equality can drop solutions equal to B. In that case, adjust rules and tracking to match the output goal.

**Never use the upper bound as the incumbent.** The incumbent must have a corresponding feasible choice set. A fractional solution taking `0.75` of an item must never be used to claim a 0/1 solution of that fractional value exists.

## 8. Counterexample: Integer Greedy Is Not an Upper Bound

Consider two items and capacity W=3:

| Item | Weight | Value | Ratio |
|---|---:|---:|---:|
| 0 | 2 | 4 | 2 |
| 1 | 3 | 5 | 5/3 |

**Integer** greedy by ratio picks item 0 first, leaving capacity 1 insufficient for item 1, obtaining value **4**. This is a **feasible solution**, yet suboptimal: skipping item 0 and taking item 1 gives **5**.

Thus:

- **Integer greedy = 4** is a **lower bound** for maximization.
- **Fractional relaxation** takes all of item 0 (value 4), then `1/3` of item 1 (value `5/3`), achieving **`F=17/3≈5.666…`**.
- The safe integer bound is **`floor(F)=5`**.
- The true 0/1 optimum is **5**.

If you used "greedy value 4" as the **upper bound** while incumbent already equaled 4, the algorithm could prune the root itself, **missing the solution 5**. This is a conceptual error confusing "a solution we have" with "a limit that cannot be exceeded."

## 9. Proving Relaxation Pruning Never Loses the Optimum

Suppose at each node N, the bound function returns a valid upper bound:

**`OPT(N)≤U(N)`.**

And incumbent B is always the value of an **actually feasible** solution found so far. If `U(N)≤B` then:

**`OPT(N)≤U(N)≤B`.**

Therefore no solution in N has value **greater than** B. Discarding N cannot lose an optimal value better than B.

If not pruned, branching on take/skip of the next item creates two **disjoint** solution sets covering all solutions of the node. The take branch checks the weight constraint; the skip branch does not increase weight. Ultimately every feasible solution is either visited at a leaf or lies in a branch proven unable to improve the incumbent.

When traversal completes, B equals the optimal value. Together with saving the feasible subset whenever B updates, we obtain **an optimal solution**.

### Proving the Fractional Bound Is Valid

At a node, items selected in the prefix contribute `currentValue` and use `usedWeight`. Every remaining solution in the branch has a 0/1 vector for suffix items with total weight at most `W−usedWeight`. That vector also satisfies the suffix fractional problem with `0≤x_i≤1`. Since the fractional optimum maximizes over a larger set, it is no smaller than the value of any 0/1 solution in the suffix. Adding `currentValue` and taking an exact floor for the integer objective preserves the relation:

**`OPT_integer(N)≤floor(OPT_fractional(N))=U(N)`.**

This still holds with 0-value items, 0 remaining capacity, and when no items remain. If capacity remains yet no item fits, the fractional problem can take part of a heavy item; the bound remains valid, even though that part cannot become a 0/1 solution.

## 10. Making Bounds Tighter or Cheaper

### 10.1. Dropping the Remaining Capacity Constraint Entirely

A very simple bound for max with non-negative values:

**`U_simple=currentValue+Σ_{i≥pos}v_i`.**

It pretends we can "take all remaining items" regardless of capacity. This is a valid relaxation, always ≥ the value of any feasible 0/1 selection, though usually overly optimistic and weak at pruning. Computation can be `O(1)` per node if suffix sums are precomputed.

### 10.2. Fractional Knapsack

Keeps the capacity limit while relaxing integrality, so it is tighter than `U_simple` or at least no weaker. After sorting by ratio, computing the bound by scanning the suffix can take **O(n)** per node. With many nodes, bound computation cost can be significant; prefix sums of weight/value and search can speed it up in some structures, provided fixed decisions are handled accurately.

### 10.3. Bound from an Easier Subproblem Closer to the Original

Depending on the problem, you may relax only certain conflict constraints while keeping other important restrictions. The closer the relaxation's feasible set is to the original problem, the tighter the bound typically is; in return, the relaxation may be harder to solve.

There is no rule that "relaxing the most is best." Dropping more restrictions makes the feasible set larger and **a maximization upper bound higher, i.e., weaker**. A good choice balances time to solve the relaxation against how many branches it prunes.

### 10.4. Lagrangian Bound (Idea)

For max knapsack and multiplier `λ≥0`, from `Σw_i x_i≤C` we can derive:

`Σv_i x_i ≤ λC + Σ(v_i−λw_i)x_i`.

Temporarily dropping capacity and keeping only `0≤x_i≤1` yields bound:

**`U(λ)=λC+Σ max(0,v_i−λw_i)`.**

When prefix items are fixed, you must add **prefix value** and use **remaining capacity**/suffix items in the expression. Choosing a good `λ` can yield a useful bound; optimizing `λ` can produce a tighter bound than an arbitrary `λ`. This is an example of *relaxing/moving constraints into the objective with penalty multipliers*, not a formula for updating the incumbent.

If `λ` is stored in floating-point, rounding errors must be managed in the safe direction. The Java code below **does not use `λ`** and uses the exact fractional bound for clarity.

## 11. Process for Designing Bounds for Other Problems

The following framework applies:

1. **Define the subproblem:** which decisions are fixed? Which variables remain open? Which constraints are already consumed?
2. **Choose optimization direction:** max needs an upper bound to discard branches; min needs a lower bound.
3. **Choose a relaxation whose feasible set covers the subproblem:** relax a hard constraint while **preserving all valid solutions of the branch**.
4. **Solve the relaxation or find a proven bound on the relaxation value:** solving the relaxation to optimality is cleanest. If using an estimate instead of solving exactly, prove the estimate lies on the **optimistic side**.
5. **Test on small instances:** compare each node's bound against the true optimum via brute force; any violated bound is a critical bug.
6. **Evaluate cost:** node count, bound calls, cost per bound, and RAM usage.
7. **Combine with a feasible incumbent:** use heuristics to find a good solution early, enabling more pruning.
8. **Prove completeness:** relaxed constraints never drop original solutions, and take/skip branches cover the whole space.

### Example with a Minimization Problem

In minimization **Traveling Salesperson Problem (TSP)**, we can relax the condition "every vertex belongs to a single Hamiltonian cycle" into an **assignment** problem allowing multiple disjoint subtours (with suitable in/out degree conditions). The set of valid tours is a subset of assignment solutions, so:

**`OPT_assignment ≤ OPT_TSP`.**

The assignment value is a **lower bound** for TSP, not an upper bound. If a valid tour of cost B already exists, a branch with **lower bound ≥ B** can be pruned when only one optimal tour is needed. Here "relaxing subtour-elimination constraints" makes the problem easier and its minimum **less than or equal to** real tour cost.

In other problems, a **minimum spanning tree**, flow problem, matching problem, or LP can provide bounds, yet you must verify set inclusions and cost models in detail: a familiar algorithm name **does not automatically prove** a bound is valid for every variant.

## 12. Complete Java 17+: 0/1 Knapsack Branch and Bound

The program below uses:

- `int[] weights`: **positive** weights.
- `long[] values`: **non-negative** values.
- Non-negative `capacity`.
- Sorts items by **descending** value/weight density, comparing with exact `BigInteger` cross-multiplication to prevent ordering errors from rounding/overflow.
- `fractionalUpperBound` computes the integer bound **floor of fractional suffix optimum** entirely in `BigInteger`, without `double`.
- `search` tries the **take** branch first (if it fits), then the **skip** branch, pruning when the bound cannot beat the incumbent.
- `chosen` and `bestChosen` are indexed by **original item index**, even though the search iterates in ratio-sorted order.
- `Result` returns value, total weight, and **one** ascending list of item indices.

To prevent value sums from overflowing `long` in any solution, the program checks the **total value of all items** using `Math.addExact` upfront; if it exceeds `long`, it rejects the input. Since all `v≥0`, every subset's value sum fits in `long` when the sum of all items fits in `long`. Fraction comparisons and cross-multiplications still use `BigInteger` because an intermediate product can exceed `long`.

**Contract:** the program solves correctly when inputs are valid and traversal finishes; **no polynomial-time guarantee**. For large n, branch count can be excessive and recursion can pressure the call stack. This is educational code demonstrating safe bounds, not an industrial solver for arbitrary scales.

Save as **`RelaxationBoundDemo.java`**:

~~~java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public final class RelaxationBoundDemo {
    private record Item(int originalIndex, int weight, long value) {}

    public record Result(
            long bestValue, int totalWeight, List<Integer> items) {}

    private final int capacity;
    private final Item[] sortedItems;
    private final boolean[] chosen;
    private final boolean[] bestChosen;
    private long bestValue;

    private RelaxationBoundDemo(
            int[] weights, long[] values, int capacity) {
        if (weights == null || values == null
                || weights.length != values.length
                || capacity < 0) {
            throw new IllegalArgumentException("Invalid knapsack input");
        }

        this.capacity = capacity;
        this.sortedItems = new Item[weights.length];
        this.chosen = new boolean[weights.length];
        this.bestChosen = new boolean[weights.length];
        this.bestValue = 0L; // Empty set is always a feasible solution.

        long totalValue = 0L;
        for (int i = 0; i < weights.length; i++) {
            if (weights[i] <= 0 || values[i] < 0) {
                throw new IllegalArgumentException(
                        "Weights positive, values nonnegative");
            }
            try {
                totalValue = Math.addExact(totalValue, values[i]);
            } catch (ArithmeticException ex) {
                throw new IllegalArgumentException(
                        "Total item value overflows long", ex);
            }
            sortedItems[i] = new Item(i, weights[i], values[i]);
        }

        // Compare v_a/w_a and v_b/w_b via exact cross-multiplication.
        Arrays.sort(sortedItems, (a, b) -> {
            BigInteger avBw = BigInteger.valueOf(a.value())
                    .multiply(BigInteger.valueOf(b.weight()));
            BigInteger bvAw = BigInteger.valueOf(b.value())
                    .multiply(BigInteger.valueOf(a.weight()));
            int cmp = bvAw.compareTo(avBw); // Descending ratio.
            return cmp != 0
                    ? cmp
                    : Integer.compare(a.originalIndex(), b.originalIndex());
        });
    }

    // INTEGER upper bound: floor(fractional suffix optimum).
    private BigInteger fractionalUpperBound(
            int pos, int usedWeight, long currentValue) {
        long space = (long) capacity - usedWeight;
        BigInteger bound = BigInteger.valueOf(currentValue);

        for (int i = pos; i < sortedItems.length && space > 0; i++) {
            Item item = sortedItems[i];
            if (item.weight() <= space) {
                space -= item.weight();
                bound = bound.add(BigInteger.valueOf(item.value()));
            } else {
                // Take only a fraction of the first item that does not fit.
                BigInteger part = BigInteger.valueOf(space)
                        .multiply(BigInteger.valueOf(item.value()))
                        .divide(BigInteger.valueOf(item.weight()));
                bound = bound.add(part);
                break;
            }
        }
        return bound;
    }

    private void search(int pos, int usedWeight, long currentValue) {
        if (pos == sortedItems.length) {
            if (currentValue > bestValue) {
                bestValue = currentValue;
                System.arraycopy(
                        chosen, 0, bestChosen, 0, chosen.length);
            }
            return;
        }

        if (fractionalUpperBound(pos, usedWeight, currentValue)
                .compareTo(BigInteger.valueOf(bestValue)) <= 0) {
            return; // Cannot improve current best solution.
        }

        Item item = sortedItems[pos];

        // Take branch, explored only if enough capacity remains.
        if (item.weight() <= capacity - usedWeight) {
            chosen[item.originalIndex()] = true;
            search(
                    pos + 1,
                    usedWeight + item.weight(),
                    currentValue + item.value());
            chosen[item.originalIndex()] = false;
        }

        // Skip branch.
        search(pos + 1, usedWeight, currentValue);
    }

    public static Result solve(
            int[] weights, long[] values, int capacity) {
        RelaxationBoundDemo solver =
                new RelaxationBoundDemo(weights, values, capacity);
        solver.search(0, 0, 0L);

        List<Integer> indices = new ArrayList<>();
        int weight = 0;
        for (int i = 0; i < solver.bestChosen.length; i++) {
            if (solver.bestChosen[i]) {
                indices.add(i);
                weight += weights[i];
            }
        }
        return new Result(
                solver.bestValue, weight, List.copyOf(indices));
    }

    private static void show(
            String name, int[] weights, long[] values, int capacity) {
        Result result = solve(weights, values, capacity);
        System.out.printf(
                "%s: best=%d, weight=%d, items=%s%n",
                name, result.bestValue(),
                result.totalWeight(), result.items());
    }

    public static void main(String[] args) {
        show("Small optimum",
                new int[] {2, 3, 4},
                new long[] {5, 6, 7}, 5);

        show("Four items",
                new int[] {2, 3, 4, 5},
                new long[] {3, 4, 5, 8}, 8);

        show("Greedy trap",
                new int[] {2, 3},
                new long[] {4, 5}, 3);

        show("Tie",
                new int[] {1, 1},
                new long[] {5, 5}, 1);

        show("No items",
                new int[0], new long[0], 10);

        show("Zero capacity",
                new int[] {1, 2},
                new long[] {6, 7}, 0);

        show("Too heavy",
                new int[] {6, 7},
                new long[] {10, 11}, 5);
    }
}
~~~

Compile and run with **JDK 17 or later**:

~~~bash
javac RelaxationBoundDemo.java
java RelaxationBoundDemo
~~~

**Exact output:**

~~~text
Small optimum: best=11, weight=5, items=[0, 1]
Four items: best=12, weight=8, items=[1, 3]
Greedy trap: best=5, weight=3, items=[1]
Tie: best=5, weight=1, items=[0]
No items: best=0, weight=0, items=[]
Zero capacity: best=0, weight=0, items=[]
Too heavy: best=0, weight=0, items=[]
~~~

### Explanation of Each Case

**Small optimum:** with three items (2,5),(3,6),(4,7), W=5, picking items 0 and 1 reaches value 11; remaining branches have upper bound less than or equal to 11 and are pruned.

**Four items:** items have weights [2,3,4,5], values [3,4,5,8], W=8. Picking items 1 and 3 has weight 3+5=8, value 4+8=12. Other subsets such as items 0 and 3 reach only 11.

**Greedy trap:** integer greedy by density would only pick item 0 (value 4), yet the optimum is item 1 (value 5). The fractional bound keeps the branch with potential for improvement.

**Tie:** two items with identical weight and value, W=1. The comparator breaks ties by ascending original index, DFS tries take first, and updates the incumbent only when `currentValue>bestValue`. The first solution of value 5 picks item 0, tied branches are pruned, so the result is [0].

**No items:** empty set is the only solution, value 0, empty list.

**Zero capacity:** all items have positive weight, none can be chosen, value 0.

**Too heavy:** every item outweighs capacity; although the fractional problem can take a fraction to produce a positive bound, no integer solution takes any item, so the result is 0. This clearly demonstrates that **the fractional bound is not a feasible solution**.

## 13. Why Doesn't the Code Use double for Bounds?

In a B&B solver, a small bound error can have bigger consequences than an error in an intermediate result: it can cause a branch containing the optimal solution to be **permanently pruned**.

The code uses `BigInteger` in two places:

1. **Ratio sorting:** cross-products `v_a·w_b` and `v_b·w_a` are computed exactly, avoiding fractional greedy misordering.
2. **Fractional item value:** computing `space·value/weight` uses `BigInteger` so multiplication cannot overflow; division yields the **exact** floor of the non-negative fraction.

Meanwhile `currentValue` and `bestValue` use `long` because the sum of all input values is already verified to fit in `long`. Every subset's value sum is at most the sum of all items (since values are non-negative), so additions over selected items are safe.

**Tradeoff:** `BigInteger` makes the comparator and bound costlier than primitive operations. For datasets with well-defined limits, you can use `long` and prove products do not overflow for speed; never skip checks merely because small test cases pass.

## 14. Branching Order and Improving the Incumbent

Even a good bound cannot prune when the incumbent is too weak. In maximization, early pruning requires finding **a good feasible solution** as soon as possible.

Common options:

- **Try promising branches first:** in knapsack, after sorting by value/weight ratio, try taking an item if it fits before trying to skip it.
- **Initialize incumbent with a feasible heuristic:** e.g., an integer greedy subset; though possibly suboptimal, it is still a valid lower bound. If a heuristic is added to the code, also store the item list producing that value.
- **Prioritize nodes with highest optimistic bound:** in maximization, a priority queue ordered by upper bound (*best-bound search*) can replace DFS; often hoped to find good solutions early, though the queue can consume lots of RAM.
- **Experiment with variable ordering:** choosing which item to decide first can drastically change search node counts without altering the solution set. If changing order after building a bound on a sorted suffix, redefine suffix data appropriately.

**Do not confuse "try good branch first" with a correctness proof.** Correctness comes from every unpruned branch being completely split and every pruned branch having a valid bound. Heuristics only change performance.

### DFS, BFS, and Best-Bound

| Strategy | How next node is chosen | Characteristics |
|---|---|---|
| DFS | Go deep down a branch first, backtrack | `O(n)` stack, often gets a solution quickly |
| BFS | Process by number of fixed decisions | Can keep huge numbers of nodes in the queue |
| Best-bound | Pick node with largest U for max | Can find good solutions early, needs heap/priority queue |
| Hybrid | Heuristic/DFS first then best-bound | Balances finding solutions and controlling memory |

The Java version uses DFS to keep invariants clear and auxiliary memory relatively small.

## 15. Complexity and Practical Limits

For n items:

- Sorting by ratio uses **O(n log n)** comparisons, each performing `BigInteger` multiplications (bit cost depends on coefficient magnitude).
- At each node, computing the fractional bound scans up to the remaining undecided items, **O(n)** steps in the worst case.
- Each variable branches take/skip, so the search tree can have up to **`2^(n+1)−1`** nodes (before pruning).
- Hence worst-case time can still be **`O(n·2^n)`** arithmetic operations, excluding `BigInteger` bit costs and recursion overhead.
- Memory for item list, `chosen`/`bestChosen` arrays, result, and DFS stack is **O(n)**, besides temporary `BigInteger` objects and internal sorting space.

**Relaxation does not turn an NP-hard problem into polynomial time.** It **prunes branches on many concrete inputs**. On adversarial data or with weak bounds, node count still grows exponentially.

For large n, recursion can cause `StackOverflowError`, and even moderate n can take too long. This code has no timeout or early-stop bound reporting, so it only reports optimality upon finishing traversal. If time limits are needed, a practical solver can return the **feasible incumbent** along with the **still-open global bound**, indicating the *optimality gap* rather than claiming optimality.

### Global Bound When Traversal Is Incomplete

In best-bound search, if unprocessed nodes remain with upper bounds `U₁,U₂,...` and incumbent B, a global upper bound can be obtained from:

**`U_global=max(B,U₁,U₂,...)`.**

Value B remains a lower bound on the optimum. When `U_global≤B`, optimality is proven (up to bound precision). If stopping early with `B<U_global`, you can only assert the current solution has value B and the optimum lies in **[B,U_global]** for maximization.

Never use the bound of **one node** in place of the global bound while other nodes remain unsolved.

## 16. Testing: Checking Both Bounds and Solutions

To test B&B, comparing output values on a few examples is not enough. You must verify that **every bound used for pruning is safe** and **the selected list is a feasible solution**.

### Brute-Force Oracle

For `n≤18` or `n≤20` in small tests, enumerate all `2^n` subsets:

- Compute total weight and total value.
- Skip subsets exceeding capacity.
- Keep the maximum value among valid subsets.

Compare B&B's `bestValue` against the brute-force value. Also verify that returned indices have no duplicates, lie in `0..n−1`, have total weight `≤W`, and have total value equal to `bestValue`.

### Verifying Each Node's Bound

Generate a prefix of take/skip decisions in sorted order; from that prefix determine `currentWeight`/`currentValue` and the suffix items. For small n, enumerate all still-feasible suffix subsets to find **OPT(node)**. Then check:

**`OPT(node) ≤ fractionalUpperBound(node)`.**

This is an especially important test. A wrong value from multiplication overflow, bad rounding, or wrong ratio sorting can yield the right output on many simple examples yet still **prune wrongly** in rare cases.

### Boundary Test Suite

| Data | What to verify |
|---|---|
| `n=0` | `best=0, items=[]` |
| `W=0`, all `w>0` | `best=0, items=[]` |
| Every item heavier than W | `best=0`, fractional part not returned as solution |
| One item fits | Take item if `v>0` |
| Two items with equal ratios | Exact ratio comparison, tie returns one valid solution |
| Many items with `v=0` | Empty set can be optimal |
| Integer greedy suboptimal | B&B still finds exact optimal value |
| All items fit | Take all items with `v>0`, optimal total value |
| Close fractional ratios | Comparator does not misorder due to rounding |
| Large valid weights and values | Cross-multiplication/frac uses `BigInteger` |
| Total value overflows `long` | Rejected per code contract |
| Weight `0`/negative, value negative | Rejected per code contract |
| `weights`/`values` length mismatch or null | Rejected |
| Multiple optimal solutions | Returns one solution; does not claim to list all |

### Randomized Testing

Generate n from `0..12`, positive weights `1..10`, non-negative values `0..30`, W from `0..30`. For each dataset, verify:

1. B&B value matches brute force.
2. Item list has ascending, non-duplicate indices.
3. Recomputed weight and value match the result.
4. Weight does not exceed W.
5. Includes ties and zero values.
6. Fractional bound at randomly chosen nodes **is never below the 0/1 suffix optimum**.
7. Input item order can be permuted: optimal value does not change, even though the index list under the new input differs.

**Do not use `fractionalUpperBound` itself as its own oracle.** You must compare against the integer optimum verified by an independent method such as subset enumeration.

## 17. Common Mistakes

1. **Wrong bound direction:** maximization needs an **upper bound** to prune, minimization needs a **lower bound**.
2. **Using an integer greedy solution as an upper bound:** a feasible solution only proves we reached **at least** that value in max.
3. **Relaxation losing original solutions:** if the new problem excludes a valid solution, its value may no longer be a safe bound.
4. **Not recomputing the bound per branch:** using the wrong item set after take/skip decisions are fixed.
5. **Re-allowing skipped items in the bound as if part of the suffix:** may yield an overly optimistic bound (safe though weak); subtracting prefix values wrongly can be dangerous.
6. **Taking integer greedy instead of fractional optimum:** an integer greedy solution can fall below the suffix optimum.
7. **Taking floor of a rounded-down `double`:** can yield a bound below the integer optimum and prune wrongly.
8. **Sorting ratios with integer division `v/w`:** discards the decimal part, making ordering wrong.
9. **Cross-multiplying with an insufficient type:** overflow breaks comparator ordering.
10. **Confusing adding a fractional item with taking whole items:** the fractional upper bound is a mathematical value, never used to update the incumbent or item list.
11. **Failing to check capacity before the take branch:** creates infeasible nodes or overflows weight sums.
12. **Bounding by `currentValue` while forgetting remaining items:** artificially low bound that can prune away the optimum.
13. **Using a very weak bound and assuming it will run fast:** bound validity does not guarantee speed.
14. **Pruning at `U=B` and claiming all optimal solutions were counted:** safe only if tied solutions need not be listed/counted.
15. **Not saving the solution when updating `best`:** can return the right value with a wrong or empty item list.
16. **Confusing sorted order with original indices:** must store `originalIndex` to output the right items.
17. **Failing to undo `chosen` after the take branch:** selection state "leaks" into the skip branch.
18. **Assuming B&B is polynomial:** worst case can still require exponentially many nodes.
19. **Automatically stopping on timeout and saying "optimal":** must distinguish incumbent from the remaining open global bound.
20. **Minimizing while using an upper bound as if maximizing:** prunes in the wrong direction.

## 18. Checklist When Designing Bounds via Relaxation

- Is the problem **min or max**? Which side are the feasible incumbent and one-sided bound on?
- Which decisions does a node fix, and what does the subproblem domain contain?
- Does the relaxed problem **contain every solution of the subproblem**?
- Is the relaxation's optimal value computed **exactly** or further bounded on the **safe side**?
- Is the bound computed over the exact undecided variables/indices?
- For fractional knapsack, are remaining items sorted by **exact ratio**?
- Are weights, values, and products/divisions bounded safely against overflow?
- For integer objectives, is floor of the **exact fractional value** used for a tighter upper bound?
- Is the pruning threshold `U≤B` for max or `L≥B` for min when one solution is needed?
- When **all optimal solutions** are needed, have tied-branch pruning conditions been adjusted?
- Is there an early good feasible solution as incumbent? Is a bound ever misused as an incumbent?
- Do take/skip branches cover all solutions and check feasibility?
- Was **bound computation cost** included in performance analysis?
- Were greedy-trap cases, ties, `W=0`, `n=0`, zero values, and large inputs tested?
- Was **branch-level optimality** verified with small brute-force checks to confirm bound admissibility?

**Conclusion:** constraint relaxation is a mathematically grounded way to build **optimistic bounds**, helping branch and bound safely skip branches incapable of improving the current best solution. For 0/1 knapsack, allowing partial items gives a fractional optimum as an **upper bound**; taking `floor` of the **exact** fractional bound remains an upper bound because total values are integers. The pruning condition `upper≤incumbent` is proven by inequality, not guesswork. Practical efficiency depends on bound tightness, incumbent quality, and bound cost; correctness depends on **never underestimating an upper bound** or overestimating a lower bound.
