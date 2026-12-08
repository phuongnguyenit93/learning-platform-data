# Updating the Best Solution and Pruning Conditions

In **branch and bound**, we organize candidate plans into a search tree. Each node corresponds to a **partial solution**; each edge corresponds to a decision. We do not need to traverse every branch if we can prove that a branch **cannot yield a solution better than** the best answer known so far. To do this, two concepts must be kept crystal clear:

- **Incumbent (current best solution):** a solution that is **complete and valid**, together with its objective value.
- **Bound (branch bound):** an estimate **with proof** that every complete solution reachable from that branch does not go beyond a certain limit.

For **minimization** problems, we need a **lower bound** on the cost of any completion of a node. If the lower bound is already greater than or equal to the incumbent's cost, the branch cannot improve the answer. For **maximization** problems, the dual reasoning uses an **upper bound**.

This lesson belongs to the **Branch and Bound** section of Computer Science Algorithms. It focuses on **"Updating the best solution and pruning conditions"**: when to update, when pruning is allowed, why pruning is safe, how to handle tied solutions, negative values, no-incumbent state, and how to verify a branch-and-bound algorithm against brute force. The running example is **assigning n workers to n jobs with minimum total cost**, with standalone Java 17+ code and tests.

## 1. Assignment Problem Definition

There are n workers, n jobs, and an n×n cost matrix `costs`. Entry `costs[i][j]` is the cost of assigning **job j** to **worker i**.

We seek a permutation of jobs `p[0],p[1],...,p[n−1]` such that:

~~~text
Each worker i receives exactly one job p[i].
Each job is assigned to exactly one worker.
Total cost = sum_{i=0..n-1} costs[i][p[i]].
Goal: MINIMIZE total cost.
~~~

The same job must not be assigned to two workers. This lesson allows **negative, zero, or positive** costs; hence any pruning based on assuming "accumulated cost only increases" must be re-examined.

A direct approach enumerates all `n!` job permutations, computes total cost, and picks the minimum. This is a reliable oracle for small n, though permutation count grows very fast.

Example scope: square matrix, no forbidden jobs, every worker can take any unused job. This is a convenient model for proving bounds; if forbidden assignments, possible infeasibility, or extra constraints are added, both incumbent construction and bound computation must be adapted.

**Convention n=0:** there is exactly one empty assignment, total cost 0 and an empty job list. The program follows this convention for consistent boundary behavior.

## 2. What Does Each Search Tree Node Store?

We assign jobs in worker order `i=0,1,...,n−1`. A node holds:

~~~text
worker       = next worker to be assigned a job
used[j]      = has job j already been assigned to an earlier worker?
chosen[i]    = job selected for already-processed worker i
soFar        = sum of costs[i][chosen[i]] for 0 <= i < worker

incumbent    = total cost of the best complete plan known so far
bestJobs     = job permutation of the incumbent
~~~

**Invariant:** at the start of a call at level `worker`, exactly `worker` jobs have been selected, they are distinct, `chosen[0..worker−1]` holds valid choices, and `soFar` equals the exact sum of costs of that prefix.

A branch at level `worker` tries an unused job j, marks `used[j]`, sets `chosen[worker]=j`, and recurses with `worker+1` and `soFar+costs[worker][j]`. Upon returning, it unmarks `used[j]` so sibling branches are tried on the same initial state.

When `worker=n`, every worker has been assigned, jobs are non-overlapping, and we have a **valid complete solution**. This is the natural moment to compare against the incumbent and update if better.

## 3. The Incumbent Is Not an Arbitrary Guess

The incumbent must be the **objective value of a feasible complete solution**. Storing only an estimated number does not provide a safe pruning threshold.

For example, a minimization problem has true best cost 13, yet you arbitrarily set `incumbent=5` without any plan costing 5: the pruning rule `LB≥5` could discard every branch containing the optimal solution 13. The algorithm would falsely declare nothing beats 5 even though 5 was never achieved.

There are two valid initialization options:

1. **No solution yet:** `incumbent=+infinity` (or a Boolean "not found yet" state), requiring at least one valid leaf before pruning against a finite incumbent.
2. **Initial feasible solution:** quickly build a valid permutation via a heuristic or simple baseline; take that exact permutation's cost as the incumbent.

The Java program uses **feasible greedy**: process workers in order, giving each the lowest-cost still-available job. Because there are exactly n jobs and no forbidden pairs, greedy always builds a complete permutation. **Greedy is not claimed to be optimal**; it only supplies an initial upper bound on the minimization problem's optimal value.

Key distinction: **incumbent** is an upper bound on the minimization optimum because it is the cost of a real solution; **a node's lower bound** is a lower limit below which no completion of that node can go.

## 4. Rule for Updating the Best Solution

At a valid leaf, suppose the cost is `total`:

~~~text
if total < incumbent:
    incumbent = total
    bestJobs = copy of chosen[0..n-1]
~~~

The **strictly less than** condition means:

- If `total` is smaller: we found a better complete solution, so update both cost and plan.
- If `total` is equal: when the goal requires **only one optimal solution**, we can keep the old plan.
- If `total` is larger: keep the incumbent unchanged.

**Never update only the cost while forgetting to copy the plan.** `chosen` is mutated during backtracking; if `bestJobs` merely aliases the same array, the final output can hold a permutation mismatching the saved cost.

**Do not update the incumbent from an incomplete branch's cost.** While unassigned workers remain, `soFar` is not the objective value of a valid solution. Especially with negative costs, a complete solution can be lower than `soFar`; even when all costs are non-negative, a partial solution is still not an assignment of all n workers.

In the code, `incumbentUpdates` counts **how many times a better complete solution is found after greedy initialization**. Setting the initial greedy solution is not counted as an improvement in that statistic.

## 5. Simple Lower Bound via Sum of Cheapest Remaining Costs

Suppose jobs have been assigned to workers `0..worker−1` with total cost `soFar`. Let U be the set of **unused** jobs.

For each worker i from `worker` to `n−1`, define:

~~~text
rowMinimum(i,U) = min_{j in U} costs[i][j].
~~~

Then compute the lower bound:

~~~text
LB(state) = soFar + sum_{i=worker..n-1} rowMinimum(i,U).
~~~

Why is this a **valid lower bound**? In any valid completion, every unassigned worker i must receive **some job in U**, so that worker's true cost cannot be less than `rowMinimum(i,U)`. Summing these inequalities over all remaining workers and adding `soFar` gives:

~~~text
LB(state) <= cost of EVERY completion of state.
~~~

This formula **temporarily allows multiple workers to pick the same cheapest job** when summing row minimums. That can make LB lower than the cost of every valid permutation. Yet a lower LB is **optimistic**, still safe for pruning in minimization; it only causes the algorithm to prune less.

A lower bound **does not need to be a feasible plan**. Conversely, the incumbent must come from a feasible plan. Never confuse these two concepts.

## 6. Pruning Condition for Minimization

When `incumbent` is the cost of a feasible solution and LB is a valid lower bound of the branch:

~~~text
If only the optimal value or any single optimal plan is needed:

    if LB(state) >= incumbent:
        return   // branch cannot improve incumbent
~~~

Proven by a chain of inequalities. For any complete solution X extending `state`:

~~~text
cost(X) >= LB(state) >= incumbent.
~~~

Thus X cannot cost **strictly less than** `incumbent`. Skipping the entire branch cannot lose a solution improving the best known answer.

The condition **`LB >= incumbent`** holds even when costs include negative numbers, **provided LB is proven valid**. No assumption that cost increases with depth is needed. All sign information is already accounted for in `rowMinimum`.

If `LB < incumbent`, we **cannot conclude a better solution exists**: the bound only says the branch still has potential. The algorithm must still descend or compute a tighter bound. This distinguishes "insufficient evidence to prune" from "guaranteed improvement."

## 7. Why Does Equality Depend on the Output Goal?

The pruning rule `LB≥incumbent` is valid for two requirements:

- Only the **minimum objective value** is needed.
- **Any one optimal solution** is needed.

If the requirement is **counting all optimal solutions**, **listing every optimal solution**, or picking an optimal solution by a secondary rule like **lexicographically smallest**, pruning on equality can drop tied plans that must be preserved.

Example: 3×3 all-zero matrix:

~~~text
[0, 0, 0]
[0, 0, 0]
[0, 0, 0]
~~~

Every one of the `3! = 6` permutations has total cost 0. Greedy immediately builds a solution with `incumbent=0`; LB at the root is also 0. Using `LB≥incumbent`, the algorithm can **prune right at the root**, returning one valid optimal solution yet **failing to count all 6 optimal solutions**.

To keep tied solutions, one option is pruning only when **`LB > incumbent`** and properly recording/counting leaves with `cost=incumbent`. Other tie-breaking rules also require designing solution ordering logic and deciding when branches may be discarded.

**In short:** the pruning condition does not depend only on **min/max**; it also depends on whether the problem asks for **one solution, all solutions, the count of solutions, or a solution under a secondary order**.

## 8. 4×4 Example: Greedy, Lower Bound, and Optimal Solution

Consider the cost matrix:

| Worker / Job | 0 | 1 | 2 | 3 |
| --- | ---: | ---: | ---: | ---: |
| 0 | 9 | 2 | 7 | 8 |
| 1 | 6 | 4 | 3 | 7 |
| 2 | 5 | 8 | 1 | 8 |
| 3 | 7 | 6 | 9 | 4 |

Greedy picks the cheapest remaining job row by row:

~~~text
Worker 0 -> job 1, cost 2.
Worker 1 -> job 2, cost 3.
Worker 2 -> job 0, cost 5.
Worker 3 -> job 3, cost 4.

Greedy cost = 2+3+5+4 = 14.
This is the initial incumbent, NOT guaranteed to be optimal.
~~~

At the root, no jobs are used yet. Row minimums for each row are `2,3,1,4`:

~~~text
LB(root) = 2+3+1+4 = 10.
~~~

`LB=10 < incumbent=14`, so **do not prune the root**. Nor can we claim a solution of cost 10 exists: the row minimums of rows 0 and 1 may not form a valid permutation when combined.

Exploring jobs in ascending index order, the algorithm finds:

~~~text
jobOfWorker = [1, 0, 2, 3]

Costs:
  worker 0 -> job 1: 2
  worker 1 -> job 0: 6
  worker 2 -> job 2: 1
  worker 3 -> job 3: 4
Total = 13.
~~~

Since `13<14`, the incumbent updates to **13**, along with a copy of permutation `[1,0,2,3]`. Brute force confirms 13 is the minimum over all `4! = 24` complete plans.

## 9. Tracing Pruning and Updates in the Example

At the root, `incumbent=14`.

**Try assigning job 0 to worker 0:** `soFar=9`, remaining jobs `{1,2,3}`. Row minimums for workers `1,2,3` are `3,1,4` respectively; hence `LB=9+3+1+4=17≥14`. Prune this branch immediately, without trying the next three rows.

**Try assigning job 1 to worker 0:** `soFar=2`, remaining `{0,2,3}`; row minimums for rows `1,2,3` are `3,1,4`. `LB=10<14`, so continue searching.

**Next assign job 0 to worker 1:** `soFar=2+6=8`, remaining `{2,3}`. Row 2 is cheapest at job 2 with cost 1, row 3 is cheapest at job 3 with cost 4. `LB=8+1+4=13<14`, so keep descending.

**Assign job 2 to worker 2 and job 3 to worker 3:** reaches a leaf of sum 13, updating incumbent from 14 down to 13. From then on, every remaining branch with `LB≥13` is pruned. This increases pruning compared to when `best` was still 14.

In the program, each recursive call counts as one `visitedNode`. On the 4×4 example:

| Metric | All permutations | Bound + incumbent |
| --- | ---: | ---: |
| Recursive nodes visited | 65 | 11 |
| Nodes pruned by LB | 0 | 6 |
| Minimum cost | 13 | 13 |
| Incumbent improvements after greedy | Greedy not used | 1 |

The program does not separately count untried candidates skipped because their parent was pruned as "prunedNodes". Each pruned node is counted once when the algorithm enters it and detects `LB≥best`.

## 10. Important Counterexample When Negative Costs Exist

A common mistake is writing:

~~~text
if soFar >= incumbent:
    return
~~~

This is **unsafe if unselected costs can be negative**. Consider the matrix:

~~~text
costs = [
    [  8, 10 ],
    [ -15,  1 ]
]
~~~

Greedy gives worker 0 job 0 for cost 8, then worker 1 job 1 for cost 1, giving initial incumbent **9**.

The better branch selects **job 1 for worker 0**, having `soFar=10`. Here **`10≥9`**, so an algorithm pruning by `soFar` would discard the branch. Yet the remaining job for worker 1 is job 0 with cost `−15`:

~~~text
Final total cost = 10 + (-15) = -5.
-5 < 9, so this is the better solution.
~~~

The row-based bound of that branch computes accurately:

~~~text
LB = soFar + min remaining cost
   = 10 + (-15)
   = -5 < incumbent 9.
~~~

Thus it **does not prune**, reaches the leaf, and updates `incumbent=−5`.

If all unexplored costs are guaranteed **non-negative**, then `soFar` is indeed a lower bound on the final sum and can serve as a bound (though weak). Never silently apply this condition to data with negative costs, discounts, rebates, or bonuses.

## 11. Proving the Row-Based Bound Is Safe

At a node, let R be the set of unassigned workers and U be the set of unused jobs. For each `i in R`, define `m_i` as worker i's minimum cost over U.

Consider any valid completion p:

- Each worker i in R is assigned a job `p[i]` in U.
- Since `m_i` is the minimum over U, we have `m_i≤costs[i][p[i]]`.
- Summing these inequalities over all `i in R`, and adding `soFar`, gives `LB≤cost(p)`.

Thus LB is no larger than **any** valid completion cost. Any solution better than `incumbent` must sum to `<incumbent`, implying `LB<incumbent`. Therefore if `LB≥incumbent`, the branch cannot contain an improving solution.

**The proof does not depend on cost signs.** It uses only the property "a minimum is no greater than any element of the set." Nor are row minimums required to pick distinct jobs, because a bound only needs to be **optimistic**, not a realizable permutation.

When no unassigned workers remain, the remaining bound sum is 0. The code checks for a leaf **before computing the bound**, because at a leaf we already have a complete solution to compare directly against the incumbent.

## 12. Proving the Algorithm Returns an Optimal Solution

Two layers of correctness are required.

**Layer 1 — Recorded leaves are valid:** the search assigns each worker an unused job. `used[j]` is marked on selection and unmarked after the branch. At `worker=n`, n distinct jobs have been selected from the set of n jobs, forming a valid permutation. `soFar` matches exact total cost by the incremental sum invariant.

**Layer 2 — No improving solution is dropped:** any pruned node satisfied `LB≥incumbent` at pruning time. By the previous proof, all completions of that node have total `≥incumbent` at that time. Since `incumbent` only **decreases** when better complete solutions are found, a solution in a pruned branch cannot beat the best cost retained at the end.

If a feasible plan already exists initially (greedy), the algorithm always has a valid solution to return even if **the root is pruned**. If a global plan existed strictly better than the final incumbent, the branch leading to it could not have been pruned by a valid bound; hence the search must have reached its leaf or already found a solution no worse. Contradiction. Therefore the final result is optimal.

**Important note:** when multiple optimal solutions exist, the algorithm guarantees **one** of them under the current contract; it does not promise lexicographically smallest order or counting all tied plans.

## 13. Backtracking Invariants and Undoing

At a node with parameter `worker`:

~~~text
used[j] = true if and only if job j appears in
          chosen[0..worker-1].

All chosen[0..worker-1] are distinct.
soFar = sum of costs of the exact worker chosen pairs.
bestJobs holds a complete permutation.
incumbent is the exact cost of bestJobs.
~~~

When choosing `job`:

~~~text
used[job] = true
chosen[worker] = job
dfs(worker+1, soFar+costs[worker][job])
used[job] = false
~~~

The code does not need to clear `chosen[worker]` after the branch, because only the prefix `chosen[0..worker−1]` matters in the parent state. However, **`used[job]` must be undone**, otherwise sibling branches encounter falsely locked jobs and can miss solutions.

When a new incumbent is found, `bestJobs=current.clone()`. Without cloning, later writes to `chosen` can make the returned plan mismatch the saved cost. Record `Solution` in the code also copies the output array at construction and accessor read so callers cannot mutate the stored solution inside the record.

Note that **updating the incumbent** is **global search state**, and must never be undone when returning to a parent branch. Only choice markers of the **current branch** need undoing. Undoing the incumbent would make the algorithm forget the best solution found and weaken pruning.

## 14. Greedy Initialization and Impact on Search Efficiency

Having a good incumbent early often prunes many branches. For minimization:

- The **smaller** the incumbent (while still the cost of a valid solution), the more easily `LB≥incumbent` triggers.
- An overly large incumbent is still correct, yet prunes poorly.
- An incumbent smaller than the optimal value **without a corresponding valid solution** is fatally wrong.

Row-by-row greedy offers a fast way to get a solution, in `O(n²)` time and `O(n)` memory for `used` and the job list, though it **does not guarantee near-optimal results on every matrix**.

Another heuristic may yield a better initial plan; however, the cost of running the heuristic is part of algorithm cost. In practice, start with a simple, guaranteed-valid initialization, then benchmark the benefit of stronger heuristics across diverse inputs.

Do not confuse **incumbent validity** with **lower bound safety**. Both must be proved independently. Having a very good incumbent cannot fix an invalid bound; having a very tight bound cannot fix an incumbent lacking a verifying solution.

## 15. Bound Characteristics: Weak, Tight, and Computation Cost

A good bound must be **safe** first, then consider tightness and computation speed.

| How remainder is evaluated | Safe? | Tightness | Cost |
| --- | --- | --- | --- |
| Only `soFar` | Safe only if remaining cost sum is non-negative | Often weak | `O(1)` |
| `soFar` + sum of row minimums over unused jobs | Yes, even with negative costs | Medium; may reuse the same job | `O(n²)` per node with straight scan |
| Solve remaining assignment exactly | Yes | Tightest; equals remainder optimum | Can be much costlier, depending on solver |
| An unproven "estimate" value | Not guaranteed | Meaningless for proof | Should not be used to prune |

The row-minimum bound can be weak when every worker prefers the same cheap job. Summing all cheapest costs **ignores job conflicts**, so it can sit far below actual completion cost.

Stronger bounds can be built using a **relaxed assignment problem** or additional proven constraints, at higher bound computation cost. A tight `O(n³)` bound per node can sometimes run slower than a simple `O(n²)` bound if it eliminates very few extra nodes.

Never replace a valid bound with a heuristic that "looks close to the solution" for pruning; heuristics help **prioritize traversal** or **build incumbents**, whereas bounds used to discard branches must have a mathematical argument.

## 16. How Does Branch Visit Order Affect the Incumbent?

In the assignment problem, trying low-cost jobs early lets the algorithm encounter a better solution sooner, lowering the incumbent earlier and pruning more later branches.

However, **trial order is not a correctness requirement** of branch-and-bound if bounds and update logic are already right. The example program iterates jobs in ascending index order for reproducible output. Greedy uses the cheapest unused job to seed the incumbent, while DFS does not enforce that order.

One enhancement is sorting candidates at each node by a **full cost estimate**, such as child node bound, and trying the most optimistic branch first. Doing so adds candidate generation/sorting cost to complexity.

For a search **needing only one optimal solution**, finding a good incumbent early can make a big difference in node counts. Yet for **listing all optimal solutions**, tied branches cannot be pruned and many plans may still be visited even if the optimal value is found very early.

## 17. Minimization vs. Maximization: Two Dual Inequalities

Keep a clear comparison table to avoid flipping pruning direction:

| Objective | What is the Incumbent? | Branch bound needed | Update on better solution | Prune if only one optimal solution is needed |
| --- | --- | --- | --- | --- |
| **Minimize** | Cost of a feasible solution, upper bound on optimum | `LB ≤` all completion costs | `candidate < incumbent` | `LB ≥ incumbent` |
| **Maximize** | Profit of a feasible solution, lower bound on optimum | `UB ≥` all completion profits | `candidate > incumbent` | `UB ≤ incumbent` |

For maximization, if every completion from the branch has `value≤UB` and `UB≤incumbent`, that branch cannot improve. Comparison signs flip **consistently with the objective**, rather than always writing `≥` whenever seeing the word "bound."

Example profit-maximizing knapsack: a valid item selection produces the incumbent profit; an optimistic upper bound for the remainder can be built by allowing **fractional items** after fixing binary choices. Since the relaxed problem allows more options, the relaxed optimum is at least the profit of any complete 0/1 solution, so it serves as UB. Still, capacity and profit constraints must be computed properly; a random profit sum is insufficient.

If ties exist and **all optimal solutions** are needed, pruning at `UB=incumbent` also needs revisiting, just like equality in minimization.

## 18. No-Solution-Yet State, Infeasibility, and Infinity Values

If no feasible solution exists yet, you cannot use a **finite incumbent** to prune as if it were already a solution. "No solution yet" can be represented by a separate flag or careful sentinel like `Long.MAX_VALUE` in minimization, reporting results only after a valid leaf is found.

In the code's assignment problem, **every matrix entry allows assignment**, so greedy always builds a feasible permutation. Thus there is no "infeasible" root state except out-of-contract inputs.

If the problem has **forbidden jobs** or worker–job constraints:

- Row-by-row greedy can get stuck even when a valid assignment exists.
- A remaining row with no available jobs proves the branch infeasible.
- Even if every row has an available job, if multiple rows are forced onto the same job, it can still be infeasible; matching checks or a stronger bound may be needed.
- Never use `Integer.MAX_VALUE` as a "forbidden" cost and add it as an ordinary number without defining infinity handling and overflow protection.
- If no complete solution is found at all, the API must report **infeasible** instead of returning a bogus cost.

This is why the lesson explicitly specifies the **input contract**: the code only handles all-assignments-allowed inputs, and does not claim to solve variants with forbidden assignments.

## 19. Negative Costs and Equality Cases

Negative costs make a great test case because they expose pruning rules wrongly deduced from monotonicity of accumulated sums. The row-minimum bound remains valid because minimums can be negative. Total bound can be much more negative than `soFar` and lower than the branch's optimal sum, without missing any solution.

**Bound equality** is a separate issue: a branch with `LB=incumbent` can contain **a tied optimal solution**. When only one solution is needed, pruning is allowed; when counting/recovering all tied plans or breaking ties by a secondary rule, you must keep them or add a stronger proof.

Matrices with many equal entries do not break assignment validity, because jobs are distinguished by **index**. Two distinct permutations can share the same cost and both be optimal.

**`n=0` case:** total cost 0, empty permutation. Greedy is already a feasible solution and DFS goes straight to a leaf; no bound over an empty row set is needed.

## 20. Testing Not Only Cost, but Also the Permutation

A branch-and-bound program can report the right optimal cost yet return a **wrong job list** if it forgets to clone `bestJobs`, forgets to undo `used`, or restores choices wrongly.

Therefore the Java test suite checks all of the following together:

1. Verify `jobOfWorker` length equals n.
2. Verify every index lies in `[0,n−1]` and no two workers share a job.
3. Recompute total cost from the matrix and returned permutation, checking exact equality with the reported cost.
4. Compare branch-and-bound optimal cost against **brute force over all permutations**, never using the bound itself as an oracle.
5. Verify the bounded version does not visit more nodes than brute force in the same sequential search tree.
6. Verify the input matrix is never mutated.

Thus testing confirms both the **correct objective value** and **validity of the witness proving that value**. When multiple tied optima exist, the two algorithms are not forced to return the same permutation since only **any one** optimal solution is required.

## 21. Complete Java 17+: Updating Incumbent and Pruning by LB

The program below implements:

- **exhaustive:** DFS over all `n!` permutations, evaluating only at leaves; serves as reference oracle.
- **branchAndBound:** creates incumbent via feasible greedy; at each node computes LB as cost so far plus row minimums over remaining jobs; prunes when `LB≥incumbent`.
- **Search:** manages `current`, `used`, `bestJobs`, `incumbent`, and stats, ensuring `bestJobs` updates only from better complete solutions.
- **checkSolution:** confirms returned solution is a permutation with matching cost.
- **verify:** generates many small matrices, compares with brute force, and tests boundaries.

Inputs are square `int[][]` matrices, possibly containing negative/positive/zero entries, with `n≤9` to bound demo size. The max sum of 9 `int` costs along a permutation still fits in **`long`**; the program uses `long` for `soFar`, `incumbent`, and lower bound. Not every branch-and-bound algorithm can use `long` without overflow risk; when scaling job count, cost types, or bound formulas, re-evaluate numeric ranges.

Record `Solution` makes defensive copies of `jobOfWorker` at construction and accessor calls, preventing callers from mutating the stored solution inside the record. The code does not modify the input matrix.

Save the complete code in **`IncumbentPruningAssignment.java`**:

~~~java
import java.util.Arrays;
import java.util.Random;

public final class IncumbentPruningAssignment {
    public record Solution(long cost, int[] jobOfWorker, long visitedNodes,
                           long prunedNodes, long completeLeaves,
                           long incumbentUpdates) {
        public Solution {
            jobOfWorker = jobOfWorker.clone();
        }

        @Override
        public int[] jobOfWorker() {
            return jobOfWorker.clone();
        }
    }

    private record Baseline(long cost, int[] jobs) { }

    private IncumbentPruningAssignment() { }

    private static void validate(int[][] costs) {
        if (costs == null || costs.length > 9) {
            throw new IllegalArgumentException("square matrix, n <= 9 required");
        }
        int n = costs.length;
        for (int[] row : costs) {
            if (row == null || row.length != n) {
                throw new IllegalArgumentException("square matrix required");
            }
        }
    }

    private static Baseline greedy(int[][] costs) {
        int n = costs.length;
        int[] jobs = new int[n];
        boolean[] used = new boolean[n];
        long total = 0L;
        for (int worker = 0; worker < n; worker++) {
            int bestJob = -1;
            for (int job = 0; job < n; job++) {
                if (!used[job] && (bestJob < 0
                        || costs[worker][job] < costs[worker][bestJob])) {
                    bestJob = job;
                }
            }
            jobs[worker] = bestJob;
            used[bestJob] = true;
            total += costs[worker][bestJob];
        }
        return new Baseline(total, jobs);
    }

    private static final class Search {
        private final int[][] costs;
        private final boolean[] used;
        private final int[] current;
        private int[] bestJobs;
        private long incumbent;
        private long visited;
        private long pruned;
        private long completeLeaves;
        private long updates;

        Search(int[][] costs, Baseline initial) {
            this.costs = costs;
            used = new boolean[costs.length];
            current = new int[costs.length];
            bestJobs = initial == null ? new int[costs.length]
                    : initial.jobs().clone();
            incumbent = initial == null ? Long.MAX_VALUE : initial.cost();
        }

        void brute(int worker, long soFar) {
            visited++;
            if (worker == costs.length) {
                completeLeaves++;
                improveIfNecessary(soFar);
                return;
            }
            for (int job = 0; job < costs.length; job++) {
                if (!used[job]) {
                    used[job] = true;
                    current[worker] = job;
                    brute(worker + 1, soFar + costs[worker][job]);
                    used[job] = false;
                }
            }
        }

        void bounded(int worker, long soFar) {
            visited++;
            if (worker == costs.length) {
                completeLeaves++;
                improveIfNecessary(soFar);
                return;
            }

            long optimistic = lowerBound(worker, soFar);
            if (optimistic >= incumbent) {
                pruned++;
                return;
            }

            for (int job = 0; job < costs.length; job++) {
                if (!used[job]) {
                    used[job] = true;
                    current[worker] = job;
                    bounded(worker + 1, soFar + costs[worker][job]);
                    used[job] = false;
                }
            }
        }

        private long lowerBound(int firstUnassignedWorker, long soFar) {
            long bound = soFar;
            for (int worker = firstUnassignedWorker;
                    worker < costs.length; worker++) {
                int cheapest = Integer.MAX_VALUE;
                for (int job = 0; job < costs.length; job++) {
                    if (!used[job]) {
                        cheapest = Math.min(cheapest, costs[worker][job]);
                    }
                }
                bound += cheapest;
            }
            return bound;
        }

        private void improveIfNecessary(long totalCost) {
            if (totalCost < incumbent) {
                incumbent = totalCost;
                bestJobs = current.clone();
                updates++;
            }
        }

        Solution result() {
            return new Solution(incumbent, bestJobs, visited, pruned,
                    completeLeaves, updates);
        }
    }

    public static Solution exhaustive(int[][] costs) {
        validate(costs);
        Search search = new Search(costs, null);
        search.brute(0, 0L);
        return search.result();
    }

    public static Solution branchAndBound(int[][] costs) {
        validate(costs);
        Search search = new Search(costs, greedy(costs));
        search.bounded(0, 0L);
        return search.result();
    }

    private static void checkSolution(int[][] matrix, Solution sol) {
        int n = matrix.length;
        int[] choices = sol.jobOfWorker();
        if (choices.length != n) {
            throw new AssertionError("incorrect assignment length");
        }
        boolean[] used = new boolean[n];
        long actual = 0;
        for (int worker = 0; worker < n; worker++) {
            int job = choices[worker];
            if (job < 0 || job >= n || used[job]) {
                throw new AssertionError("non-bijective assignment");
            }
            used[job] = true;
            actual += matrix[worker][job];
        }
        if (actual != sol.cost()) {
            throw new AssertionError("reported cost disagrees with assignment");
        }
    }

    private static void compare(int[][] matrix) {
        int[][] original = new int[matrix.length][];
        for (int i = 0; i < matrix.length; i++) {
            original[i] = matrix[i].clone();
        }

        Solution brute = exhaustive(matrix);
        Solution bounded = branchAndBound(matrix);
        checkSolution(matrix, brute);
        checkSolution(matrix, bounded);
        if (brute.cost() != bounded.cost()
                || bounded.visitedNodes() > brute.visitedNodes()
                || !Arrays.deepEquals(matrix, original)) {
            throw new AssertionError(
                    "branch-and-bound mismatch: " + Arrays.deepToString(matrix));
        }
    }

    private static void verify() {
        int[] alphabet = {-2, 0, 3};
        int smallCases = 0;
        for (int n = 0; n <= 3; n++) {
            int combinations = 1;
            for (int cell = 0; cell < n * n; cell++) {
                combinations *= alphabet.length;
            }
            for (int code = 0; code < combinations; code++) {
                int remaining = code;
                int[][] matrix = new int[n][n];
                for (int row = 0; row < n; row++) {
                    for (int job = 0; job < n; job++) {
                        matrix[row][job] =
                                alphabet[remaining % alphabet.length];
                        remaining /= alphabet.length;
                    }
                }
                compare(matrix);
                smallCases++;
            }
        }

        Random random = new Random(1_234_567L);
        int largerCases = 0;
        for (int n = 4; n <= 6; n++) {
            for (int trial = 0; trial < 120; trial++) {
                int[][] matrix = new int[n][n];
                for (int i = 0; i < n; i++) {
                    for (int j = 0; j < n; j++) {
                        matrix[i][j] = random.nextInt(18) - 8;
                    }
                }
                compare(matrix);
                largerCases++;
            }
        }

        if (branchAndBound(new int[0][0]).cost() != 0
                || branchAndBound(new int[][] {{0,0,0},
                    {0,0,0}, {0,0,0}}).cost() != 0) {
            throw new AssertionError("empty or tie-only case failed");
        }
        if (branchAndBound(new int[][] {{8,10}, {-15,1}}).cost() != -5) {
            throw new AssertionError("negative-cost pruning failed");
        }
        if (branchAndBound(new int[][] {
                {Integer.MAX_VALUE, Integer.MAX_VALUE},
                {Integer.MAX_VALUE, Integer.MAX_VALUE}
            }).cost() != 2L * Integer.MAX_VALUE) {
            throw new AssertionError("long cost failed");
        }
        try {
            branchAndBound(new int[][] {{1,2}});
            throw new AssertionError("nonsquare input accepted");
        } catch (IllegalArgumentException expected) {
        }

        System.out.println("Verified " + smallCases
                + " exhaustive small matrices: PASS");
        System.out.println("Verified " + largerCases
                + " seeded larger matrices: PASS");
        System.out.println("Boundary, negative-cost and long checks: PASS");
    }

    public static void main(String[] args) {
        int[][] costs = {
            {9, 2, 7, 8},
            {6, 4, 3, 7},
            {5, 8, 1, 8},
            {7, 6, 9, 4}
        };
        Solution brute = exhaustive(costs);
        Solution bounded = branchAndBound(costs);
        System.out.println("Assignment optimal cost = " + bounded.cost());
        System.out.println("Assignment jobs = "
                + Arrays.toString(bounded.jobOfWorker()));
        System.out.println("Exhaustive nodes = " + brute.visitedNodes());
        System.out.println("Bounded nodes = " + bounded.visitedNodes());
        System.out.println("Bounded pruned nodes = " + bounded.prunedNodes());
        System.out.println("Bounded incumbent updates = "
                + bounded.incumbentUpdates());

        int[][] negative = {{8, 10}, {-15, 1}};
        System.out.println("Negative greedy cost = " + greedy(negative).cost());
        System.out.println("Negative optimal cost = "
                + branchAndBound(negative).cost());
        System.out.println("All-zero 3x3 cost = "
                + branchAndBound(new int[][] {
                    {0, 0, 0}, {0, 0, 0}, {0, 0, 0}
                }).cost());

        verify();
    }
}
~~~

Compile and run:

~~~bash
javac IncumbentPruningAssignment.java
java IncumbentPruningAssignment
~~~

Exact executed stdout:

~~~text
Assignment optimal cost = 13
Assignment jobs = [1, 0, 2, 3]
Exhaustive nodes = 65
Bounded nodes = 11
Bounded pruned nodes = 6
Bounded incumbent updates = 1
Negative greedy cost = 9
Negative optimal cost = -5
All-zero 3x3 cost = 0
Verified 19768 exhaustive small matrices: PASS
Verified 360 seeded larger matrices: PASS
Boundary, negative-cost and long checks: PASS
~~~

From the output: on the 4×4 matrix, both methods give cost 13; bound pruning drops node count from 65 to 11. With negative costs, initial greedy is 9, yet the algorithm finds the better solution `−5`. The 3×3 all-zero matrix yields 0 and keeps one optimal plan; the program **does not** claim to count all six tied plans.

## 22. Complete Test Suite of the Program

First, the program generates **every square matrix** of size `n=0,1,2,3` with each entry in `{-2,0,3}`. Case count:

~~~text
n=0: 3^(0*0) = 1 empty matrix.
n=1: 3^(1*1) = 3 matrices.
n=2: 3^(2*2) = 81 matrices.
n=3: 3^(3*3) = 19683 matrices.

Total = 1+3+81+19683 = 19768.
~~~

Each matrix is solved by **full permutation enumeration** and **branch-and-bound**, comparing costs, verifying permutations, checking sums, and ensuring the input is never mutated. This suite covers negative costs, tied rows/columns, and the empty matrix.

Next, the program uses `Random` with fixed seed **1,234,567**, generating 120 matrices for each `n=4,5,6`; integer entries range from `−8` to `9`. There are **360** additional cases, all checked against the brute-force oracle.

Specific boundary cases:

- 3×3 all zeros: multiple tied plans yet only one solution with `cost=0` is needed.
- Matrix `[[8,10],[-15,1]]`: verifies the case where partial cost exceeds incumbent yet final cost is better thanks to negative cost.
- 2×2 all `Integer.MAX_VALUE`: optimal cost is `2×Integer.MAX_VALUE`, exceeding `int` yet fitting in `long`.
- Non-square matrix is rejected with `IllegalArgumentException`.
- 0×0 matrix has `cost=0` and empty job list.

**Testing scope:** 19,768 small exhaustive matrices and 360 seeded matrices do not replace a general proof; the pruning condition is guaranteed by the inequality `LB≤cost` of every completion, not by "passing many tests."

## 23. Complexity of Both Search Approaches

With n workers and n jobs:

**Exhaustive version:** has `n!` permutation leaves. The number of prefixes at level r is `P(n,r)=n!/(n−r)!`, so total nodes:

~~~text
N(n) = sum_{r=0..n} P(n,r).
~~~

This sum is `Θ(n!)` for `n≥1`. At each incomplete node, the code scans up to n jobs for unused candidates. Thus a simple total time bound is **O(n·n!)**, and auxiliary memory is `O(n)` for `used`, `current`, `bestJobs`, and recursion stack.

**Branch-and-bound version:** theoretically the same candidate tree, yet can skip many branches. The row-based bound uses two loops: each unassigned row scans unused jobs, costing up to **O(n²)** per node. Hence a safe worst-case time bound is **O(n²·n!)** for this simple implementation, plus `O(n²)` greedy initialization. Auxiliary memory remains `O(n)` for search state and `O(n²)` for the existing input matrix.

The `O(n²·n!)` bound does not mean the bounded version is always slower: actual node count can drop dramatically, such as 65 down to 11 in the example. Still, there is no general guarantee that pruning turns factorial time into polynomial time.

Bound evaluation cost can be improved by maintaining smarter structures, updating bounds incrementally, or using other bounds; however, correctness must be proved and speedups measured. Fewer nodes alone do not determine speed if each node spends too much effort computing the bound.

## 24. Distinguishing Nodes, Leaves, Pruned Branches, and Updates

In the code, statistical counters have explicit definitions:

| Statistic | Incremented when? | Meaning |
| --- | --- | --- |
| `visitedNodes` | Each entry to DFS, including leaves and pruned nodes | Number of states explored |
| `completeLeaves` | When `worker=n` and a full assignment exists | Number of complete solutions actually reached |
| `prunedNodes` | An incomplete node has `LB≥incumbent` | Number of nodes entered yet not expanded |
| `incumbentUpdates` | A leaf has lower cost than current incumbent | Number of improvements after initialization |
| `incumbent` cost | Not a counter; replaced when a better solution is found | Best cost backed by a real solution |

A **pruned branch** does not necessarily correspond to just one skipped leaf. Pruning a node at level r skips whole subtrees of permutations beneath it. Therefore you cannot subtract `prunedNodes` from `n!` to deduce explored leaves.

Similarly, `incumbentUpdates` is **not** the number of valid solutions found; search may visit many leaves with only a few improving `best`. When greedy is already optimal, updates can be 0 even though the algorithm returns the right answer.

When reporting performance, always state whether you measure **recursive nodes**, **candidates checked**, **leaves**, **wall-clock time**, or **bound evaluations**. These quantities are related yet not directly interchangeable.

## 25. Common Mistakes When Implementing Branch and Bound

1. **Setting `best` to a number without a valid solution.** A "nice estimate" is not an incumbent and can lose solutions.
2. **Updating `best` with partial cost.** An incomplete state is not an assignment of all n people.
3. **Flipping signs in minimization.** Requires a lower bound and pruning when `LB≥best`; never treat an upper bound as a lower bound.
4. **Flipping signs in maximization.** Requires an upper bound and pruning when `UB≤best`.
5. **Treating `soFar` as a lower bound when negative costs remain.** Counterexample `[[8,10],[-15,1]]` wrongly discards optimal `−5`.
6. **Pruning on equality when all optimal solutions must be counted.** Tied branches can be lost.
7. **Computing row minimums over already-used jobs too.** The bound may stay optimistic and safe, yet needlessly weak; if miscalculated to exceed the optimum, it breaks correctness.
8. **Skipping a row or double-counting a row in the bound.** Must include each unassigned worker once plus exact `soFar` of the processed prefix.
9. **Using an unproven heuristic as a bound.** A predicted value higher than the remainder's optimum can prune away better solutions.
10. **Treating same-job row minimums as a feasible permutation.** Sum of minimums can reuse a job multiple times, so it is not an incumbent.
11. **Forgetting to undo `used[job]`.** Subsequent branches face falsely locked jobs and can return wrong results.
12. **Not cloning the best plan.** `current` keeps mutating during DFS.
13. **Also undoing the incumbent after each branch.** Loses the best solution found and weakens or breaks pruning.
14. **Checking the bound at leaves before updating without proper logic.** Can miss recording a complete solution in a no-incumbent-yet implementation.
15. **Ignoring infeasible inputs.** With forbidden assignments, greedy may fail to find a permutation even though another plan exists.
16. **Summing costs in `int`.** Sum of n `int` values can overflow `int`; use `long` or an appropriate numeric type.
17. **Assuming pruning is polynomial.** Worst cases may still examine a huge tree.
18. **Ignoring bound computation cost.** An expensive tight bound may not beat alternatives.
19. **Exact-matching permutations when multiple optima exist.** Two algorithms may return different permutations with the same optimal cost.
20. **Not verifying cost sums from the returned plan.** A right `bestCost` with an invalid `bestJobs` is still a bug.

## 26. Process for Designing a New Branch-and-Bound Algorithm

Before implementing an optimization problem with branch and bound:

1. **Fully specify** min/max objective, constraints, data domain, and output requirements (one vs. all optimal solutions).
2. **Define state** and fixed decisions; know what choices remain.
3. **Write backtracking invariants** ensuring every partial solution stays consistent.
4. **Provide a way to recognize complete solutions**, check feasibility, and compute exact objective value.
5. **Initialize the incumbent from a real solution**, or explicitly represent no-solution-yet.
6. **Build the bound in the right direction:** min needs LB; max needs UB.
7. **Prove the bound is optimistic:** no completion is better than the bound in the respective direction.
8. **Lock down the pruning comparison**, especially for ties and counting/tie-break requirements.
9. **Place updates carefully**, saving a copy of the plan so later branches never overwrite it.
10. **Undo local variables**, never undoing the global `best`.
11. **Control arithmetic**, especially negative numbers and extreme values.
12. **Create a brute-force oracle on small cases**, checking both cost and plan validity.
13. **Measure efficiency** via node counts, runtime, and bound computation effort on characteristic inputs.
14. **Improve heuristics/bounds if needed**, while preserving the safety proof.

A quick sanity check for a pruning condition: temporarily assume a **better solution** lies inside the branch you plan to discard. If the bound definition does not contradict `LB≥best` (or `UB≤best`), that condition lacks sufficient basis to discard the branch.

## 27. Practice Exercises

**Exercise 1 — Hand-trace 4×4 matrix:** using the matrix in Section 8, compute initial greedy and root LB, then compute LB after trying jobs `0,1,2,3` for the first worker. Mark branches pruned immediately. Explain why `[1,0,2,3]` has `cost=13`.

**Exercise 2 — Negative costs:** with matrix `[[8,10],[-15,1]]`, compute both permutations and show why checking `soFar≥best` wrongly skips `−5`. Compute the bound after assigning job 1 to worker 0.

**Exercise 3 — Tied solutions:** with a 3×3 all-zero matrix, explain why there are 6 optimal solutions. Modify the pruning condition and update logic to **count optimal solutions**, then verify against 6.

**Exercise 4 — Reconstruction and cloning:** intentionally replace `bestJobs=current.clone()` with reference assignment, run search across more branches, and check the cost sum of the returned permutation. Fix with `clone` and explain the lifecycle of `current`.

**Exercise 5 — Maximize:** change the cost matrix into a profit matrix. Construct a simple UB by summing the **largest** profit per row over unused jobs; prove UB is no less than any completion, then write the matching pruning condition.

**Exercise 6 — Forbidden assignments:** add an `allowed[i][j]` matrix. Propose how to find an initial feasible solution without assuming greedy always succeeds, how to detect an infeasible branch, and how to keep bounds safe when available jobs run out.

**Exercise 7 — Bound quality:** on a matrix where every row favors one very cheap column, explain why the sum-of-row-minimums bound is overly optimistic. Find a way to add valid constraints to tighten the bound.

**Exercise 8 — Performance:** measure runtime and node counts of `exhaustive` vs. `branchAndBound` on fixed-seed random matrices and matrices with many equal numbers. Distinguish cases where node count drops sharply from cases where bound evaluation takes heavy work.

**Self-check:** must a branch lower bound be the cost of a feasible plan? Can we prune at `LB=best` when needing to count all optimal solutions? Why is `best` updated only from complete solutions? What must be undone when backtracking from a branch and what must be kept?

**Conclusion:** the key to branch and bound is not "prune as much as possible," but knowing **a real best solution** and a **proven bound**. For minimization, a branch may only be discarded when `LB≥incumbent` if the goal is optimal value or one optimal solution; for maximization, use `UB≤incumbent`. Updating `best` at complete solutions, saving a copy of decisions, handling equality per output requirements, and verifying against brute force make optimization highly reliable even with negative costs or tied plans.
