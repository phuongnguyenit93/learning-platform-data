# Lower Bounds, Upper Bounds, and Optimization Direction

**Branch and bound** is a technique for finding optimal solutions to combinatorial problems by partitioning the solution space into **branches** while using **mathematical bounds** to prove that certain branches cannot improve upon the best known solution. Branches proven useless do not need to be explored down to the leaves.

The easiest thing to get wrong is that **lower bound** and **upper bound** do not by themselves dictate how to prune. We also need to know whether the problem is **minimizing** or **maximizing**, which set of solutions the bound applies to, and the value of the **best known feasible solution** (*incumbent*) used for comparison.

Core rules:

- **Minimization:** requires an **optimistic lower bound** for every completion of the branch. If the lower bound is **no smaller than** the best feasible solution's value, the branch cannot improve.
- **Maximization:** requires an **optimistic upper bound** for every completion of the branch. If the upper bound is **no larger than** the best feasible solution's value, the branch cannot improve.

Correctness rests on **proving inequalities**, not on whether a value "looks good/bad." This lesson explains the meaning of bounds, how to construct bounds from a relaxed problem, pruning invariants, traversal directions, counterexamples, and two Java 17+ programs in the same file: **profit-maximizing 0/1 knapsack** and **cost-minimizing assignment**.

## 1. Branch Space and Completions

Suppose a solution consists of a sequence of decisions. At a search node \(s\), some decisions have been fixed and the remaining decisions are still unknown. Let:

\[
\mathcal{F}(s)=\{\text{all complete, feasible solutions having prefix }s\}.
\]

This is the branch's **feasible completion set**. This set may be empty: there is no way to continue to form a valid solution.

We must distinguish:

1. **Current value:** total cost/profit of the decisions fixed at node s. It is not necessarily the value of a **complete solution**.
2. **Feasible solution value (incumbent):** a complete solution whose constraints have been verified, eligible to serve as a comparison benchmark.
3. **Branch bound:** a number guaranteed to limit the value of **every solution in \(\mathcal{F}(s)\)**, without enumerating each solution individually.

For example, in assigning n people to n jobs, after assigning the first 2 people, the cost already paid is 5. The number 5 is **not yet a complete solution** for n people. If there are still people who must be assigned, we cannot use 5 as an incumbent to discard other branches, especially when costs may be negative or remaining jobs have nonzero costs.

For selecting items within a capacity limit, a currently selected set of items **is already a feasible solution**, because the remaining items can be skipped. Hence the current value **can** be used to update the incumbent for the "not required to fill full capacity" problem.

**First question when writing branch and bound:** from this partial state, is a complete solution forced to make additional decisions? Only from that can you tell whether the current value may be used as a feasible solution benchmark.

## 2. Proper Definitions of Lower Bound and Upper Bound

Given an objective function \(f(x)\) and feasible completion set \(\mathcal{F}(s)\).

A **lower bound** \(LB(s)\) satisfies:

\[
\forall x\in\mathcal{F}(s):\qquad LB(s)\le f(x).
\]

That means every completion in the branch has value **at least** the lower bound.

An **upper bound** \(UB(s)\) satisfies:

\[
\forall x\in\mathcal{F}(s):\qquad f(x)\le UB(s).
\]

That means every completion in the branch has value **at most** the upper bound.

If \(\mathcal{F}(s)\) is empty, the branch can be eliminated by an **infeasibility** check rather than forcing a numerical bound. In code, handle infeasible branches explicitly; do not pretend they have cost 0.

### Which Bound Is Needed for Which Optimization Direction?

| Objective | What is Incumbent B? | Optimistic bound needed | Pruning condition when only one optimal solution is needed |
|---|---|---|---|
| **MIN** \(f(x)\) | **Global upper bound**: cost of a complete feasible solution already found | **LB(s)** ≤ cost of every completion of the branch | **LB(s) ≥ B** |
| **MAX** \(f(x)\) | **Global lower bound**: profit of a complete feasible solution already found | **UB(s)** ≥ profit of every completion of the branch | **UB(s) ≤ B** |

These are dual cases yet **asymmetric in comparison**: MAX compares **upper bound against global lower bound**, while MIN compares **lower bound against global upper bound**.

If you want to **list every solution achieving the optimal value**, pruning immediately on equality can drop solutions whose value **equals** the incumbent. In that case, use stricter conditions:

- MIN: prune by bound only when \(LB(s)>B\).
- MAX: prune by bound only when \(UB(s)<B\).

In addition, tied solutions must be recorded, not just strictly improving ones. If only the **optimal value** or **one optimal solution** is needed, the rules with equality in the table above are valid.

## 3. Why Is Pruning by Bound Correct?

Suppose a **minimization** problem already has a complete solution of cost B. If we can prove:

\[
\forall x\in\mathcal{F}(s):\quad f(x)\ge LB(s)\ge B,
\]

then **no solution in branch s has cost strictly less than B**. Eliminating s cannot lose an opportunity to improve B. Even if there is a solution of exact cost B, we have already kept at least one optimal solution with that value when search stops.

For **maximization**, the proof is similar:

\[
\forall x\in\mathcal{F}(s):\quad f(x)\le UB(s)\le B.
\]

No solution in the branch has profit greater than B, so the branch cannot improve.

**Key point to remember:** a bound **can be loose** (far from the branch's best solution) but **must never point in the wrong direction**. A loose bound makes the algorithm explore more; a bound "optimistic in the wrong direction" can **prune away the optimal solution**.

For example, MAX actually has a solution achieving 150 in the branch. If you arbitrarily guess \(UB=130\), discarding the branch because `130≤B=140` loses the solution 150. The value 130 is **not a valid upper bound** because it is not ≥ every feasible solution of the branch.

## 4. Constructing Bounds by Relaxing Constraints

A reliable way to construct a valid bound is solving a **relaxed problem** (*relaxation*): relaxing certain constraints so the allowed solution set is **greater than or equal to** the true completion set.

Suppose \(\mathcal{F}(s)\subseteq\mathcal{R}(s)\), where \(\mathcal{R}(s)\) is the feasible set of the relaxed problem. Then:

**MAX problem:**

\[
\max_{x\in\mathcal{F}(s)}f(x)
\le
\max_{y\in\mathcal{R}(s)}f(y)=UB(s).
\]

The optimal solution of the **easier problem created by dropping constraints** is an optimistic upper bound for the original problem.

**MIN problem:**

\[
\min_{y\in\mathcal{R}(s)}f(y)=LB(s)
\le
\min_{x\in\mathcal{F}(s)}f(x).
\]

The optimal solution of the relaxed problem is an optimistic lower bound for the original problem.

Examples:

- **0/1 knapsack MAX:** allow taking **a fraction** of an item (fractional knapsack) ⇒ relaxed optimal profit is **at least** 0/1 optimal profit ⇒ gives **UB**.
- **Assignment MIN:** temporarily let each person choose their cheapest job **without needing distinct jobs** ⇒ relaxed cost is **no greater than** real assignment cost ⇒ gives **LB**.
- **TSP MIN:** can use a relaxed structure cheaper than a valid tour to produce **LB**, but must prove the relation between the relaxed solution and every tour.
- **Subset selection MAX:** dropping some conflict constraints, or summing all positive profits of remaining elements, can give a valid though loose UB.

Do not automatically use the result of an auxiliary problem that is **not truly a relaxation**. If an "estimation" algorithm accidentally excludes some valid solutions, it may return a value biased in the wrong direction and break pruning correctness.

## 5. MAX Example: 0/1 Knapsack and Upper Bound

**0/1 knapsack** problem: given n items, each item i has weight \(w_i>0\), value \(v_i\ge0\); capacity C. Pick each item **at most once**, total weight ≤C, maximizing total value.

Data:

| Index i | Weight \(w_i\) | Value \(v_i\) | Density \(v_i/w_i\) |
|---:|---:|---:|---:|
| 0 | 2 | 40 | 20 |
| 1 | 3 | 50 | 16⅔ |
| 2 | 5 | 100 | 20 |
| 3 | 4 | 60 | 15 |

With **C=8**, choosing **items 1 and 2** has total weight \(3+5=8\), total value \(50+100=\boxed{150}\). Indices here are **original data indices**, not post-sort positions.

### Search State

Process items in increasing index order. State comprises:

- `index`: next item to decide whether to take or skip;
- `usedWeight`: total weight selected so far;
- `currentValue`: total value selected so far;
- `take[i]`: choices fixed at indices before `index`.

At each item, try the **take** branch (if capacity remains) and the **skip** branch. Any selected subset not exceeding C is a feasible solution: we can skip all remaining items. Therefore `currentValue` is a **feasible lower bound for the global MAX problem**, and `bestValue` can be updated even at a node not yet at the end of the list.

### A Simple, Guaranteed-Correct Upper Bound

At a node, we can **ignore the capacity constraint for remaining items** and pretend we can take **all** of them. Since all \(v_i\ge0\), every continuation satisfies:

\[
\boxed{UB(index,currentValue)=currentValue+\sum_{j=index}^{n-1}v_j.}
\]

This bound is valid because no complete solution can profit more than the sum of **all remaining non-negative values**. It can be very loose because it ignores capacity, yet it cannot accidentally **underestimate** the value of a real solution.

At the root, \(UB=40+50+100+60=\boxed{250}\). This is **not the answer**; it is only an optimistic promise that the optimum cannot exceed 250.

If we have already found `bestValue=150` and at some branch compute `UB=140`, there is no need to go deeper into that branch because it cannot beat 150.

**Important:** the bound `currentValue + sum of all remaining values` above requires **non-negative item values**. If negative values exist and skipping items is allowed, adding **all** negative values can make UB lower than a feasible solution. When negative values are allowed, one can sum \(\sum\max(0,v_j)\) or use another proven bound; the Java code below **rejects negative values** so the formula cannot be misused.

### Tighter Upper Bound via Fractional Knapsack

Allowing a **fraction** of a remaining item and filling capacity in descending order of \(v/w\) yields the optimal solution of fractional knapsack, which is also a **valid upper bound** for 0/1.

At the root of the example, take all items with density 20: item 0 (2,40) and item 2 (5,100). Weight used is 7, leaving 1. We can take **1/3 of item 1** for profit \(50/3\). Relaxed bound:

\[
UB_{\text{fractional}}=40+100+\frac{50}{3}
=\frac{470}{3}\approx156.67.
\]

This bound is **tighter than 250**, still ≥ the 0/1 optimum of 150. When the objective value is an integer, we can use \(\lfloor470/3\rfloor=156\) as an integer upper bound, provided the fractional calculation and rounding are performed **exactly**.

The Java example below **intentionally uses the 250-style sum-of-remaining-values bound**, because it is easy to prove and implement with overflow-checked integers. To replace it with a fractional UB in real production code, you must sort by density, compute the fractional part, preserve fixed choices properly, and beware of `double` precision errors: rounding down erroneously can produce an UB too small and **prune wrongly**. You can use exact integers/rationals or safe rounding up after proving it.

## 6. MIN Example: Job Assignment and Lower Bound

Given matrix `cost[row][col]`: the cost of assigning **person row** to **job col**. Each person must receive **exactly one job**, and each job is assigned to **exactly one person**. The goal is to minimize total cost.

4×4 matrix:

| Person \ Job | 0 | 1 | 2 | 3 |
|---:|---:|---:|---:|---:|
| 0 | 9 | **2** | 7 | 8 |
| 1 | **6** | 4 | 3 | 7 |
| 2 | 5 | 8 | **1** | 8 |
| 3 | 7 | 6 | 9 | **4** |

An optimal assignment:

~~~text
Person 0 -> job 1: cost 2
Person 1 -> job 0: cost 6
Person 2 -> job 2: cost 1
Person 3 -> job 3: cost 4
Total: 2 + 6 + 1 + 4 = 13
~~~

Since each job is distinct, this is a **complete and feasible solution** of cost **13**, usable as incumbent **B=13**.

### State

Process people in order 0,1,...,n-1. At a node we have:

- `row`: next person to assign;
- `usedColumns[c]`: whether job c has been assigned yet;
- `currentCost`: cost of people before `row`;
- `assignment[row]`: chosen job for each already-processed person.

At each `row`, choose an **unused** job. Once all n people are assigned, we have a complete assignment. **Only then** do we update the incumbent. Never treat `currentCost` of a prefix with fewer than n people as the final total cost.

### Lower Bound by Dropping Job-Conflict Constraints

At a node, suppose the set of unused jobs is U. For each remaining person r, take the **minimum cost in U**:

\[
m_r=\min_{c\in U}cost[r][c].
\]

Compute:

\[
\boxed{LB(row,currentCost)
=currentCost+\sum_{r=row}^{n-1}m_r.}
\]

This is a **lower bound**, because every remaining person in any real assignment must take one job in U, so that person's cost is ≥ \(m_r\). The relaxed problem lets multiple people **share the same cheapest job**, whereas a real assignment requires distinct jobs; dropping the constraint can only make the relaxed cost less than or equal to the true optimum.

At the **root** (no job used yet), the row minimums are \(2,3,1,4\) respectively, so:

\[
LB_{\text{root}}=2+3+1+4=\boxed{10}.
\]

The value 10 is **not a valid assignment**: person 1 prefers job 2 with cost 3, while person 2 also prefers job 2 with cost 1. Hence we cannot claim the answer is 10. The real problem has optimal solution 13 and satisfies \(10\le13\).

Suppose an assignment of all n people with cost **13** has been found. If another branch has `LB=15`, all completions of that branch cost at least 15; the branch can be eliminated without losing any solution improving on 13.

### Do Negative Costs Break This Lower Bound?

No. In an **assignment problem requiring every person to receive a job**, each remaining person must always take a column in U; even with negative costs, their actual value is still ≥ min in U. The sum-of-row-mins bound **still holds** if overflow-free arithmetic is used. Thus the demo Java code can accept negative costs.

Conversely, the rule **"if `currentCost >= bestCost` then prune"** is unsafe if negative costs can appear in unassigned rows. For instance, a prefix already spent 10, yet the next row has cost -8; the total could drop to 2. You must use a **valid lower bound for all completions**, not just the current cost sum.

## 7. Incumbent Invariants and Verifying Optimization Direction

The **incumbent** must be the value of at least one **complete, feasible** solution; except when a valid default solution can be constructed, like the empty set in knapsack MAX.

In MIN problems, the incumbent is a **global upper bound**:

\[
OPT_{\min}\le B,
\]

because the optimum cannot be worse than a feasible solution already found. When a new solution with smaller cost is found, B **decreases**.

In MAX problems, the incumbent is a **global lower bound**:

\[
OPT_{\max}\ge B,
\]

because the optimum is at least the profit of a feasible solution. When a solution with greater profit is found, B **increases**.

Do not confuse the global bound with the upper/lower bound **of an individual branch**. Both are numeric quantities, yet they play opposite roles in pruning.

| Condition | MIN | MAX |
|---|---|---|
| Better feasible solution found | `value < best` | `value > best` |
| Bound for a partially explored branch | Optimistic **LB** | Optimistic **UB** |
| Branch cannot improve incumbent | `LB >= best` | `UB <= best` |
| Incumbent evolves over time | **Decreasing** | **Increasing** |
| Prioritize promising branches | **Smaller** LB | **Larger** UB |

A mnemonic: **MAX asks "at most how much can we get?"; MIN asks "at least how much must we spend?"**. Answer both questions with a proven bound and compare against the best solution held.

## 8. Branch Generation, Bound Evaluation, and Visit Order

A branch-and-bound loop has the form:

~~~text
search(state):
    if state describes a complete solution:
        updateIncumbentIfBetter(state)
        return

    bound = optimisticBound(state)

    if incumbent exists AND bound cannot beat incumbent:
        return

    for choice in availableChoices(state):
        apply(choice)
        search(nextState)
        undo(choice)
~~~

In some MAX problems like knapsack, the current state is already a feasible solution, so `updateIncumbentIfBetter` can run **before reaching a leaf**. Still, you must be certain the remaining part can be skipped while still satisfying the specification.

### Which Branch First?

Visit order does not affect **correctness** if the bound is valid and all unpruned branches are explored. Yet it greatly affects node count:

- MAX: try branches **likely to yield high values early**, pushing the incumbent up so more UBs of other branches satisfy ≤B.
- MIN: try branches **likely to yield low costs early**, pushing the incumbent down so more LBs of other branches satisfy ≥B.
- For large problems, one can maintain a priority queue (*best-first search*) ordered by descending UB for MAX or ascending LB for MIN, instead of DFS.

The Java code below uses **DFS and a simple order** for ease of proof. It can be improved by trying promising choices first, though **heuristics may only change order**, never discard branches without a valid bound.

### Good Bounds vs. Bound Computation Cost

The **tighter** the bound, generally the more branches get pruned. However, a stronger bound can take more time to compute. Overall performance is a tradeoff between:

1. Cost of computing the bound at each node.
2. Number of nodes pruned.
3. Speed of finding a strong feasible solution.
4. Cost of storing states and prioritizing branches.

A weak but very cheap bound sometimes outperforms a strong bound that is too expensive per evaluation. **Correctness** requires only a bound in the right direction; **performance** also requires benchmarking on representative inputs.

## 9. Java 17+: Both MAX and MIN with Right-Direction Bounds

The program includes two independent solvers:

- **Knapsack MAX:** uses UB = current value + **sum of values of all undecided items**, relaxing the capacity constraint; updates incumbent from every valid selected subset. Selections use original indices.
- **Assignment MIN:** uses LB = current cost + **sum of minimum costs of each remaining person over unassigned jobs**, temporarily relaxing the one-person-per-job constraint on the remainder; updates incumbent only when all n people are assigned.

To avoid confusing no-solution-yet with very large/small solution values, the MIN solver uses a `found` flag. `long` additions use **`Math.addExact`** to throw on overflow; the program never silently returns wrong results. The demo accepts **non-negative item values**, **positive item weights**, and **possibly negative assignment costs**.

Save as **`BranchBoundBoundsDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

public class BranchBoundBoundsDemo {
    record KnapsackResult(long maxValue, List<Integer> selectedIndices) {}
    record AssignmentResult(long minCost, List<Integer> columnByRow) {}

    static KnapsackResult maxKnapsack(
        int[] weights, long[] values, int capacity
    ) {
        Objects.requireNonNull(weights, "weights");
        Objects.requireNonNull(values, "values");
        if (weights.length != values.length || capacity < 0) {
            throw new IllegalArgumentException("invalid knapsack inputs");
        }
        for (int i = 0; i < weights.length; i++) {
            if (weights[i] <= 0 || values[i] < 0) {
                throw new IllegalArgumentException(
                    "weights must be positive, values nonnegative"
                );
            }
        }
        return new KnapsackSearch(weights, values, capacity).run();
    }

    static final class KnapsackSearch {
        private final int[] weight;
        private final long[] value;
        private final int capacity;
        private final boolean[] chosen;
        private boolean[] bestChosen;
        private long bestValue = 0L;  // Empty set is feasible.

        KnapsackSearch(int[] weight, long[] value, int capacity) {
            this.weight = weight;
            this.value = value;
            this.capacity = capacity;
            chosen = new boolean[weight.length];
            bestChosen = new boolean[weight.length];
        }

        KnapsackResult run() {
            search(0, 0, 0L);
            List<Integer> indices = new ArrayList<>();
            for (int i = 0; i < bestChosen.length; i++) {
                if (bestChosen[i]) {
                    indices.add(i);
                }
            }
            return new KnapsackResult(bestValue, List.copyOf(indices));
        }

        void search(int index, int usedWeight, long currentValue) {
            // This prefix is a complete feasible subset if we skip
            // every remaining item: it may improve the incumbent.
            if (currentValue > bestValue) {
                bestValue = currentValue;
                bestChosen = chosen.clone();
            }

            // An optimistic UPPER BOUND for MAX: pretend all
            // remaining items are free to take regardless of weight.
            long upperBound = currentValue;
            for (int j = index; j < value.length; j++) {
                upperBound = Math.addExact(upperBound, value[j]);
            }
            if (upperBound <= bestValue || index == weight.length) {
                return;
            }

            // Branch 1: take this item, if it fits.
            if (weight[index] <= capacity - usedWeight) {
                chosen[index] = true;
                search(index + 1,
                    usedWeight + weight[index],
                    Math.addExact(currentValue, value[index]));
                chosen[index] = false;  // Undo the choice.
            }

            // Branch 2: skip this item.
            search(index + 1, usedWeight, currentValue);
        }
    }

    static AssignmentResult minAssignment(int[][] costs) {
        Objects.requireNonNull(costs, "costs");
        int n = costs.length;
        if (n == 0) {
            throw new IllegalArgumentException("nonempty matrix required");
        }
        for (int[] row : costs) {
            if (row == null || row.length != n) {
                throw new IllegalArgumentException(
                    "cost matrix must be square"
                );
            }
        }
        return new AssignmentSearch(costs).run();
    }

    static final class AssignmentSearch {
        private final int[][] cost;
        private final int n;
        private final boolean[] usedColumn;
        private final int[] current;
        private int[] bestAssignment;
        private boolean found = false;
        private long bestCost = 0L;

        AssignmentSearch(int[][] cost) {
            this.cost = cost;
            n = cost.length;
            usedColumn = new boolean[n];
            current = new int[n];
            Arrays.fill(current, -1);
        }

        AssignmentResult run() {
            search(0, 0L);
            if (!found) {
                throw new IllegalStateException("no assignment found");
            }
            List<Integer> result = new ArrayList<>();
            for (int col : bestAssignment) {
                result.add(col);
            }
            return new AssignmentResult(bestCost, List.copyOf(result));
        }

        // Optimistic LOWER BOUND for MIN. Each remaining person may
        // choose the cheapest still-unused column independently.
        long lowerBound(int row, long currentCost) {
            long lb = currentCost;
            for (int person = row; person < n; person++) {
                long min = Long.MAX_VALUE;
                for (int col = 0; col < n; col++) {
                    if (!usedColumn[col]) {
                        min = Math.min(min, cost[person][col]);
                    }
                }
                if (min == Long.MAX_VALUE) {
                    throw new IllegalStateException("no available column");
                }
                lb = Math.addExact(lb, min);
            }
            return lb;
        }

        void search(int row, long currentCost) {
            if (row == n) {
                // Only a FULL assignment is feasible for the MIN
                // problem, so update the incumbent at a leaf.
                if (!found || currentCost < bestCost) {
                    found = true;
                    bestCost = currentCost;
                    bestAssignment = current.clone();
                }
                return;
            }

            if (found && lowerBound(row, currentCost) >= bestCost) {
                return;
            }

            for (int col = 0; col < n; col++) {
                if (usedColumn[col]) {
                    continue;
                }

                usedColumn[col] = true;
                current[row] = col;

                search(row + 1,
                    Math.addExact(currentCost, cost[row][col]));

                current[row] = -1;
                usedColumn[col] = false;
            }
        }
    }

    public static void main(String[] args) {
        KnapsackResult bag = maxKnapsack(
            new int[] {2, 3, 5, 4},
            new long[] {40, 50, 100, 60}, 8
        );
        System.out.println("Knapsack max value: " + bag.maxValue());
        System.out.println("Knapsack indices: " + bag.selectedIndices());
        System.out.println("Empty knapsack: "
            + maxKnapsack(new int[0], new long[0], 0).maxValue());

        int[][] costs = {
            {9, 2, 7, 8},
            {6, 4, 3, 7},
            {5, 8, 1, 8},
            {7, 6, 9, 4}
        };
        AssignmentResult plan = minAssignment(costs);
        System.out.println("Assignment min cost: " + plan.minCost());
        System.out.println("Assignment columns: " + plan.columnByRow());

        System.out.println("Negative assignment cost: "
            + minAssignment(new int[][] {{-7}}).minCost());
    }
}
~~~

Compile and run with **JDK 17 or later**:

~~~bash
javac BranchBoundBoundsDemo.java
java BranchBoundBoundsDemo
~~~

**Exact stdout:**

~~~text
Knapsack max value: 150
Knapsack indices: [1, 2]
Empty knapsack: 0
Assignment min cost: 13
Assignment columns: [1, 0, 2, 3]
Negative assignment cost: -7
~~~

### Why Doesn't the Java Code Confuse Bound Directions?

**Knapsack:** `upperBound` is an **upper** bound on all completions of the state, because it allows taking all remaining items even without enough capacity. When `upperBound <= bestValue`, no solution beats the incumbent. `bestValue` starts at **0**, since the empty set is a valid solution in selecting within capacity C with non-negative values.

**Assignment:** `lowerBound` is a **lower** bound because it lets remaining people all choose the cheapest job if desired, relaxing the no-duplicate-jobs constraint. When `lowerBound >= bestCost`, the branch cannot yield a solution cheaper than the incumbent. `found=false` until the first leaf, because a partial assignment is not a complete solution. The bound is checked even with negative costs, rather than using the unsafe `currentCost >= bestCost` rule.

**Undoing:** when leaving a chosen item, `chosen[index]` returns to false. When leaving an assignment, `current[row]=-1` and `usedColumn[col]=false`. Each sibling branch starts with the parent state intact.

**Arithmetic:** the code uses `Math.addExact` to detect `long` overflow; if a sum exceeds representable range, the program throws an error instead of returning a wrong bound or answer. For inputs large enough that table allocation fails or recursion stack gets too deep, additional resource checks and possibly `BigInteger` for large values should be designed.

## 10. Correctness Analysis of Both Solvers

### 10.1. Knapsack MAX

Invariants at `search(index, usedWeight, currentValue)`:

- `chosen[0..index-1]` accurately represents the fixed take/skip decisions.
- `usedWeight <= capacity`.
- `currentValue` is the sum of values of chosen items and itself is a feasible solution if all remaining items are skipped.
- `bestValue` is the largest value among feasible solutions recorded so far.

Each next item has two possibilities: **take if within capacity** or **skip**. All valid item subsets lie on at least one root-to-leaf path. Because values are non-negative and all remaining profits are summed in UB, no completion in the branch has value `>UB`. If `UB≤bestValue`, no optimal improvement is lost; if `UB>bestValue`, we try the two corresponding branches.

Every update to `bestValue` is paired with `chosen.clone()`, keeping a solution with that exact value. Once the search tree or safely pruned branches are processed, the returned value is the MAX optimum.

### 10.2. Assignment MIN

Invariants at `search(row,currentCost)`:

- People `0..row-1` have each been assigned a distinct job.
- `usedColumn` accurately marks those jobs.
- `currentCost` is the sum of costs of fixed assignments.
- If `found=true`, `bestCost` belongs to **a complete assignment** stored in `bestAssignment`.

Any valid assignment must pick an unused column for the current person; the loop tries **all** unused columns. For unassigned people, each actual cost is ≥ the cheapest cost in U. Thus `lowerBound` ≤ total cost of every completion. Pruning when `LB>=bestCost` cannot skip an assignment better than the incumbent.

The code updates the incumbent only at `row==n`, so it never uses an incomplete prefix as a solution. After exhausting all unpruned choices, `bestCost` is the MIN optimum and `bestAssignment` is a corresponding assignment.

### 10.3. Why Do Both Problems Need Proper Undo?

Branches at the same depth share selection/marking arrays. Without restoring `chosen[index]` or `usedColumn[col]`, the next branch would see a decision it never made, corrupting `generateChoices` and feasibility checks. Pruning could be completely right yet the whole algorithm still fails due to **leaked state**. Backtracking invariants go hand in hand with bound proofs.

## 11. Optimality Termination Condition: When Is the Proof Complete?

Some branch-and-bound implementations only return a **good** solution, not necessarily optimal, if stopped by a time or node limit. To prove **optimality**, you must:

- Have visited all necessary branches; or
- Prove every unvisited branch **cannot improve the incumbent** via a valid bound.

When the set of branches to examine is empty and all discarded branches had valid bounds, the incumbent is optimal. If time runs out before completion, you can only report the **best known solution** along with the **still-valid global bound** and the *optimality gap*, if properly maintained.

For example, MAX has incumbent 150 and unvisited branches have largest UB 170: we know the optimum lies in **[150,170]**, and cannot claim 150 is optimal yet. For MIN with incumbent 13 and unvisited branches having smallest LB 10: the optimum lies in **[10,13]**, and we cannot claim 13 is optimal without processing the remaining promising branches.

To use this global bound on early termination, ensure the unprocessed-branch data structure genuinely represents the entire unexplored space; never take the bound of a single branch and call it the global bound of the whole problem.

## 12. Complexity: Pruning Does Not Guarantee Polynomial Time

If no significant branches get pruned:

- **0/1 knapsack** has up to \(2^n\) take/skip combinations; the binary tree has \(O(2^n)\) nodes. The code computes UB by summing up to n elements at each node ⇒ time bound **O(n·2^n)**. A suffix-sum array `suffixValue[index]` can compute UB in **O(1)** per node, removing a factor of n in bound work; overall time can still be exponential.
- **n×n assignment** has `n!` column permutations. At each node, the algorithm computes LB by scanning remaining people and columns, up to **O(n²)** work, while generating choices scans O(n) columns. An easy upper bound is **O(n²·n!)** for the unoptimized version; tighter bounds may exist when analyzing specific node counts.
- **Working memory** of both examples consists of selection/marking arrays and a recursion stack of depth at most n ⇒ **O(n)** beyond input data and one copy of the best solution. If using a **best-first priority queue** holding many nodes, memory can be much larger.
- In MAX knapsack, copying `chosen` on each incumbent improvement takes O(n). The number of improvements is bounded by visited nodes; this does not change the overall O(n·2^n) bound.
- In Assignment, copying `current` at a new optimal leaf takes O(n), still within O(n²·n!).

**Pruning reduces the number of nodes typically visited**, sometimes dramatically, yet **does not prove polynomial time** for all inputs. For hard combinatorial problems, branch and bound is an exact optimization tool based on structure and bounds, not magic that removes hardness.

## 13. Dangerous Mistakes When Constructing Bounds

### 13.1. Flipping the Bound for the Optimization Direction

- Using `LB >= best` to prune MAX: LB is a value that may **already be achieved**, not a statement that the branch **cannot achieve higher**. Incorrect.
- Using `UB <= best` to prune MIN: UB only gives an upper limit on cost, not proof that other solutions cannot be lower. Incorrect.

**Prune only when the optimistic bound has no chance to improve**: MAX uses **UB≤best**, MIN uses **LB≥best**.

### 13.2. Using an Unproven "Estimate"

A good estimation heuristic is not necessarily a **bound**. For instance, knapsack MAX might guess "this branch will probably only reach 140" while the branch actually reaches 150. Using 140 as UB discards the optimal solution.

Heuristics are allowed to **choose which branch to visit first**; they may only be used to **prune branches** when proven never to exceed or fall below any real solution in the required direction.

### 13.3. Wrongly Using Current Sum as a Bound

- MIN with **negative costs**: the current sum can decrease later, so `currentCost >= incumbent` does not prove no improvement is possible.
- MAX with **negative profits** and mandatory further choices: current value is not necessarily a complete solution, so it cannot blindly serve as an incumbent.
- In MIN with **non-negative** remaining costs, the current sum is a valid LB, though usually **looser** than an LB adding minimum remaining costs.

### 13.4. Dropping Constraints but Using the Relaxed Result Backwards

The relaxed solution set is larger than the true solution set:

- MAX: relaxed optimum is **greater than or equal**, giving **UB**, not LB.
- MIN: relaxed optimum is **less than or equal**, giving **LB**, not UB.

Keeping the set inclusion \(\mathcal{F}\subseteq\mathcal{R}\) clear prevents sign flips.

### 13.5. Rounding Floating-Point Numbers in the Wrong Direction

If a MAX UB is computed in inexact floating-point and **rounded down too far**, the result can fall below a real solution, causing false pruning. If a MIN LB is **rounded up too far**, it can exceed a real solution, also causing false pruning.

With integer objectives, exact arithmetic rounding can follow bound properties (e.g., floor of an **exact real UB** is still an integer UB). Do not apply this rule to floating-point results already carrying error without evaluating safety.

### 13.6. Pruning on Equality When All Optimal Solutions Are Required

If MAX knows `best=150` and a branch has `UB=150`, it may still contain **another solution achieving 150**. Pruning is valid when only **one** optimal solution is needed; invalid if the problem requires **listing all** tied solutions.

Same for MIN with `LB=best`. The output contract must be settled before choosing `<=` or `>=`.

### 13.7. Not Distinguishing Infeasible States

If a branch can no longer be completed, it can be eliminated directly. Never use 0 as a catch-all placeholder for "no solution exists," especially with objectives that can take negative/0 values or problems requiring all decisions to be assigned.

## 14. Advanced Optimizations and Tradeoffs

**Finding a good incumbent early.** A heuristic can build a complete feasible solution upfront (e.g., a constraint-checked greedy choice) and initialize B with that value. Feasibility must be verified; an assignment with duplicate jobs **cannot** provide an incumbent for Assignment.

**Precomputing bounds.** Knapsack MAX can compute `suffixSum[i]` as the sum of values from i to n-1, so `UB=currentValue+suffixSum[index]` takes O(1). Sum overflow must be handled; the method remains a capacity-ignoring loose bound.

**Fractional bound.** Staying closer to capacity gives better pruning opportunities. With integer ratios, cross-product comparisons can use a sufficiently wide numeric type or `BigInteger` to prevent density misordering on product overflow.

**Tighter assignment bound.** The "each row independently picks its min" relaxation lets multiple people share a column. Solving the exact remaining assignment over unused columns actually yields the optimal cost of the **remainder**, an extremely tight bound, though solving the subproblem can be expensive; this is a time tradeoff. Other relaxations (e.g., linear constraints) can give good bounds at suitable cost.

**Best-first vs. DFS.** DFS uses little memory and is easy to undo; best-first picks the node with the most promising bound but usually must store many node states in a priority queue. Ensure every state stored in the queue is an independent copy or immutable representation, never sharing mutable arrays modified by DFS undo.

**Symmetry reduction.** If multiple branches are equivalent in solution meaning and picking one representative is fully proven, symmetric branches can be skipped. However, symmetry-breaking constraints must not discard a solution important under the output criteria.

## 15. Process for Applying to a New Problem

1. **Lock in MIN or MAX** and define the full objective function and constraints.
2. **Define the branch state**: fixed decisions, resources used, remaining candidates.
3. **Explicitly state the feasible completion set** \(\mathcal{F}(s)\) in that state.
4. **Find a complete feasible solution**, or determine when a prefix is itself already valid, to set the incumbent properly.
5. **Construct a proven optimistic bound**: MAX needs UB, MIN needs LB.
6. **Check inequality direction** on a small example with a known optimum.
7. **Choose branch order** to get a good incumbent early, without using unproven heuristics to prune.
8. **Mutate state, recurse, fully undo.** Before every sibling branch, data must match the original parent state.
9. **Prune with the right condition**: MAX `UB<=best`; MIN `LB>=best` when only one optimal solution is needed.
10. **Save the complete solution** when needed; do not save only the objective value if the output requires the solution itself.
11. **Watch out for negatives, overflow, rounding, and ties**, as they affect bound validity or pruning conditions.
12. **Evaluate performance** via visited nodes, pruned nodes, and bound computation time on representative inputs.
13. **Verify with brute force on small inputs**, checking both optimal value and solution feasibility.

A very effective self-check question: **"From this branch, how good could any complete solution possibly get?"** If you cannot prove the bound answers accurately in the optimization direction, do not use it to discard branches yet.

## 16. Self-Check Exercises

**Exercise 1 — Bound direction.** For a MIN problem that found a solution of cost 40, a branch has LB=45. Can it be pruned? What if a MAX problem found profit 40 and a branch has UB=45?

*Answer:* **MIN can prune**, because every branch solution costs `≥45>40`. **MAX cannot prune yet**, because `UB=45` still permits a branch solution with profit `>40`.

**Exercise 2 — Equality.** A MAX problem only needs the optimal value; `best=100` and a branch's UB is exactly 100. Prune or not? What if all optimal solutions must be listed?

*Answer:* **Can prune** when only one solution or optimal value is needed, because the branch cannot improve. **Cannot prune solely on equality** if all tied solutions must still be found.

**Exercise 3 — Relaxation.** Dropping the capacity constraint of knapsack MAX and summing remaining values produces LB or UB? Why?

*Answer:* **UB**, because the relaxed problem can pick more items, so its maximum profit is no less than that of any feasible 0/1 selection.

**Exercise 4 — Assignment.** At the root of the 4×4 matrix in the lesson, does `LB=10` represent a complete assignment achieving 10?

*Answer:* **No.** Row minimums may share a column, violating the one-job-per-person constraint. 10 is only a **valid lower bound**; the true optimal solution costs 13.

**Exercise 5 — Negative numbers.** For Assignment MIN, a prefix costs 10 and `best=8` is known, yet a remaining person can take a job costing -5. Can we prune merely because `currentCost=10≥8`?

*Answer:* **No.** Completions could cost `5<8`. You must use an LB that accounts for negative costs of remaining decisions.

**Exercise 6 — Negative values in knapsack.** If an undecided item has value -20 yet we are allowed to skip it, is `UB = currentValue + sum of ALL remaining values` always valid?

*Answer:* **No**, because a real solution can skip the -20 item, achieving a value higher than the sum including -20. You can sum \(\max(0,v_i)\) or restrict the problem to `value>=0` as in the demo program.

**Exercise 7 — Incumbent.** Why can knapsack "select at most C" update `best` from a prefix, whereas assignment requiring all n people cannot update from a prefix?

*Answer:* The currently selected item set is already a **complete feasible** solution if we choose to skip the rest. However, an assignment with fewer than n people is still missing mandatory decisions and is not yet a valid solution.

**Exercise 8 — Complexity.** If knapsack has n items and bounds are too loose to prune branches, why can the Java version take `O(n·2^n)` instead of `O(2^n)`?

*Answer:* The tree has `O(2^n)` nodes, yet each node sums remaining values to compute UB, taking up to `O(n)`. Precomputing suffix sums makes each bound `O(1)`, though branch count can still be exponential.

**Exercise 9 — Equality in MIN.** With `best=13` and `LB=13` for another branch, does `LB>=best` discard the branch when only one optimal assignment is needed? What happens if all optimal assignments are required?

*Answer:* **Yes**, when only one optimal assignment is needed. If all assignments achieving 13 are needed, branches that might **tie** at 13 must continue to be explored, adjusting the pruning condition and adding a mechanism to store tied solutions.

**Exercise 10 — Bound correctness.** Which is more dangerous: a loose but valid bound, or a very tight bound that occasionally points in the wrong direction?

*Answer:* **A wrong-direction bound is more dangerous**, because it can discard the optimal solution and make the algorithm wrong. A valid loose bound only makes search slower.

**Summary:** In **branch and bound**, a bound must apply to **every completion of the branch**. For **MIN**, when an optimistic lower bound cannot beat the **best complete solution's cost**, discard the branch when \(LB\ge B\). For **MAX**, when an optimistic upper bound cannot exceed the **best feasible solution's profit**, discard the branch when \(UB\le B\). Finding a good feasible solution early makes pruning stronger; validity checks, state undo, and inequality proofs make the algorithm **correct**, not merely fast-looking.
