# Early Constraint Checking for Branch Pruning

In **backtracking**, we build a solution step by step, try feasible choices, explore a branch deeper, and then undo to try the next choice. This approach is natural for placing queens, finding subsets, graph coloring, constrained scheduling, or puzzle solving. However, if **waiting until a complete solution is constructed before checking validity**, a program wastes immense effort exploring branches already guaranteed unable to yield a valid answer.

One of the most effective techniques is **early constraint checking / pruning**: as soon as a partial solution can no longer be extended into a valid solution, stop that branch and return to try another choice. The most important point is **proving the discarded branch is genuinely hopeless**. Pruning based on guesswork may make a program fast yet return missing solutions, wrong optima, or incorrect counts.

This lesson belongs to the **Backtracking** module of Computer Science Algorithms. We will distinguish immediate validity checks from completion-feasibility checks; clarify search-tree invariants; compare late-checking vs. early-checking versions of **N-Queens**; construct **two-sided feasibility bounds for counting subsets with sum T** even with negative numbers; prove correctness, analyze performance limits, implement in Java 17+, and exhaustively cross-verify independently.

## 1. Structure of a Backtracking Solution

Let `state` be a partial solution with some decisions already fixed. At each recursion level, the algorithm does four things:

1. **Identify the next choices:** which column to place a queen in on the current row, or take/skip an array element.
2. **Check relevant constraints:** does the new choice violate an invariant; if not yet violated, can the remaining part still reach the goal?
3. **Explore deeper:** update state and recurse on the remaining unprocessed part.
4. **Undo:** restore state to its exact value before trying the choice in order to examine another branch.

A pseudocode skeleton:

~~~text
search(state):
    if state is provably unable to complete:
        return                       // safe pruning

    if state is a complete solution:
        if valid: record solution
        return

    for each choice c:
        if c violates a mandatory local condition:
            continue                 // do not explore this branch

        apply c
        search(state after c)
        undo c
~~~

Where checks are placed depends on the problem: either **before applying a choice**, or right at the **start of the recursive function** after the choice has been applied. Either pattern works provided every branch needing elimination is caught and undo never corrupts other branches.

**Common confusion:** just because the current state is not yet wrong does not mean it can definitely be completed; conversely, once a **mandatory** condition has been violated in a way future steps cannot repair, we have the right to stop immediately.

## 2. Distinguishing Three Types of Checks

| Check type | Question | Action | Example |
| --- | --- | --- | --- |
| Local validity | Does the just-tried decision already conflict with prior decisions? | Reject the choice immediately | Two queens on the same diagonal |
| Future feasibility | Even without conflict yet, is there any way to satisfy the final goal? | Discard entire branch if bounds prove infeasibility | Impossible to reach sum T even using all remaining positive or negative numbers |
| Optimization | Can the branch still outperform the current best solution? | Prune when branch's best bound still fails to improve incumbent | Minimization problem with lower bound no smaller than current best cost |

The third type is typically called **branch and bound**, sharing the idea of pruning yet differing in goal and proof from pure validity checking. This lesson focuses primarily on **validity and feasibility**, then explains extending to optimization.

A valid early check must satisfy:

> If the algorithm discards `state`, there **exists no** valid sequence of choices from `state` to a complete solution to be counted.

This is the critical direction for **never losing answers**. A pruning condition does not need to catch every hopeless state; missing some bad branches only affects speed, never correctness.

## 3. What Makes a Constraint Persistent Under Extension?

A **monotone/persistent violation** is an error that adding subsequent decisions cannot erase. For example, once two queens are placed on the same diagonal, placing a third queen does not make the first two stop attacking each other. Thus every branch containing that conflicting pair is invalid.

By contrast, not every quantity that looks "currently off" is a persistent violation. For instance, chosen elements sum to 7, target is 4, yet remaining elements include −3: we can still hit 4. The condition `currentSum > target` is **unsafe** when data contains negative numbers.

For problems counting **all** solutions, early checking must preserve all valid solutions. For problems needing only **one solution**, the algorithm can stop immediately after finding one, yet that is **goal-reached early termination**, not proving other branches hopeless. For optimization, discard a branch only with proof it cannot yield a better solution under the chosen objective.

## 4. Example 1 — N-Queens Specification

Given an n×n chessboard. Place n queens such that:

- Each row has exactly one queen.
- Each column has exactly one queen.
- No two queens lie on the same diagonal.

We will **count the placements**, not merely find one placement. Queens have no distinct identities; a placement is uniquely determined by each row's queen column.

Let:

~~~text
columnAtRow[r] = column where the queen of row r is placed.
~~~

We place queens in row order **r=0,1,...,n−1**. Thus one-queen-per-row is guaranteed by the search structure. Using `usedColumn[c]` avoids reusing a column, so one-queen-per-column is guaranteed right during **candidate generation**.

What remains is the diagonal constraint. There are two strategies:

- **Late checking:** generate all duplicate-free column permutations, and only when r=n check all diagonals.
- **Early checking:** before placing a queen at (r,c), ask whether either diagonal passing through that cell already has a queen. If yes, **skip the candidate immediately**; if no, place and recurse.

Both must count the exact same number. Early checking only changes which part of the search tree is explored, not the definition of a solution.

## 5. Representing Diagonals for O(1) Checks

With row r, column c coordinates, the two families of diagonals are defined by:

~~~text
r - c = constant      (one diagonal direction)
r + c = constant      (the other diagonal direction)
~~~

Values of r−c can be negative, so shift to non-negative array indices:

~~~text
downIndex = r - c + n - 1
upIndex   = r + c
~~~

For 0≤r,c<n and n≥1, both indices lie in [0,2n−2]. Two boolean arrays of size 2n−1 suffice:

- `down[d]` indicates whether a queen already sits on diagonal r−c+n−1=d.
- `up[u]` indicates whether a queen already sits on diagonal r+c=u.

A cell (r,c) is selectable when simultaneously:

~~~text
usedColumn[c] == false
down[r-c+n-1] == false
up[r+c] == false
~~~

When placing a queen, set all three flags to true; when undoing, set them back to false. Using boolean arrays instead of comparing the new cell against every prior queen reduces per-candidate conflict checking from O(r) to **O(1)**.

**Notice two separate effects:** early checking reduces the **number of branches actually explored**, while marker arrays reduce the **cost of checking each candidate**. These are two distinct optimizations, both accounted for in time analysis.

## 6. Comparing the Two Search Trees on N-Queens

In the late-checking version, each row still cannot reuse a column. Hence the leaves of the tree are all **n! permutations** of the columns. At each leaf, the diagonal checker scans rows to decide whether to record a solution.

In the early-checking version, we do not recurse when a column is already used or either diagonal already has a queen. Every node entered holds a **conflict-free** partial placement. This eliminates many branches before reaching leaves.

For example, with n=4, the two solutions can be represented by column sequences:

~~~text
[1, 3, 0, 2]
[2, 0, 3, 1]
~~~

Sequence [1,3,0,2] gives board:

~~~text
. Q . .
. . . Q
Q . . .
. . Q .
~~~

Columns or diagonals marked from earlier rows suffice to evaluate every cell in the next row. Trying a cell on a marked diagonal cannot be fixed by placing later queens, so it can be pruned immediately.

**Case n=0:** the Java example adopts the convention of **one empty placement**, since there is one length-0 decision sequence satisfying all conditions. For n=2 or n=3 there are no solutions. State an API's n=0 convention explicitly rather than assuming an unstated meaning.

## 7. Invariant of the Early-Checking N-Queens Version

At the entry of `search(row)`, having placed queens for rows 0..row−1:

1. Each processed row has exactly one queen.
2. No two processed rows share a column.
3. No two placed queens share a diagonal r−c or r+c.
4. `usedColumn`, `down`, and `up` accurately reflect **the occupied columns and diagonals**; unoccupied positions are false.
5. All rows from `row` to n−1 have no queen yet.

The invariant holds at the root because no queen is placed. Trying a safe column c and setting three flags to true preserves all five conditions. After recursion returns, undoing the three flags restores the caller's state **exactly as before the trial**.

When `row=n`, all n rows have queens and the invariant ensures every constraint holds; no rescan of diagonals at the leaf is needed. Thus every leaf call in the early-checking version corresponds to a valid solution.

A subtle bug is **forgetting to undo one flag**: later branches are evaluated as if a phantom queen from the prior branch still exists, leading to undercounting solutions. Checking symmetry between **mark** and **unmark** is crucial in backtracking QA.

## 8. Proving Early Pruning in N-Queens Loses No Solutions

We prove both directions.

**Soundness (no invalid solutions accepted):** early checking only places queens on unused columns and unoccupied diagonals. By the invariant, after n rows we have a valid configuration. Each configuration is generated uniquely by the sequence of column choices per row, so there is no double-counting from permuting row placement order.

**Completeness (no valid solutions missed):** take any valid N-Queens configuration with columns c_0,c_1,...,c_{n−1} per row. At row 0, c_0 is a conflict-free choice, so its branch is explored. Assuming the branch follows the configuration correctly up to row r−1, cell (r,c_r) shares no column or diagonal with prior queens because the complete configuration is valid. Therefore the algorithm does not prune c_r and advances to row r+1. By induction, that configuration's branch reaches the leaf.

Result: early checking **counts the exact same solution set** as generating column permutations and checking at leaves; it only discards prefixes that **cannot be prefixes of any valid solution**.

The sufficient condition of the proof is that **conflict between two placed queens cannot disappear when adding new queens**. This holds independently of how remaining rows are arranged.

## 9. Measuring Efficiency by Node Count, Not Only Wall-Clock Time

The Java program counts one `visitedNode` each time a recursive call is entered. For n=8:

| Version | Visited recursive nodes | Solutions |
| --- | ---: | ---: |
| Diagonal check only at leaves, column permutations | 109,601 | 92 |
| Diagonal check before recursing | 2,057 | 92 |

The early-checking version also counts **3,452 free-column candidates rejected due to diagonal conflicts**. Such a rejected candidate does not spawn a recursive call, so it is not included in the optimized version's `visitedNode` count.

For column-permutation generation, total recursive nodes down to depth n can be written:

~~~text
visitedNodes(n) = sum_{r=0..n} P(n,r),
P(n,r) = n! / (n-r)!.

For n=8:
1+8+56+336+1680+6720+20160+40320+40320 = 109601.
~~~

**Do not call 109,601 the number of leaves:** the number of **leaves** for permutation generation is 8! = 40,320. 109,601 is the total of internal nodes plus leaves, including the root.

Fewer nodes usually signal a strong improvement, yet do not always translate to an identical wall-clock speedup ratio: each bound check has its own cost, cache/JIT behavior, and flagging overhead differ. Measure **node counts, check counts, valid leaves, and real runtime** when evaluating systems.

## 10. Complexity of N-Queens with Column Permutations

Placements of n queens, one per row with distinct columns, total n! complete options. Length-r prefixes number P(n,r). The late-checking version visits all of these prefixes.

In the demo code:

- Every non-terminal node loops c from 0 to n−1, performing O(n) `usedColumn` checks at that node.
- The late-checking version scans O(n) queens at each leaf to check diagonals.
- Total time for permutation generation and column scanning has an **upper bound of O(n·n!)** under O(1) boolean/comparison operations; the pruned version is no worse than this bound and often visits far fewer nodes.
- `columnAtRow`, `usedColumn`, and the two diagonal arrays are all O(n) in size. Maximum stack depth is O(n), hence **O(n) auxiliary space** for either version.

Changing candidate generation, using bitmasks, or using a different search strategy can alter bounds and constants. Most importantly: **pruning optimizes performance on this search tree; it is not a proof that N-Queens can always be solved in polynomial time**.

The program restricts n to [0,10] so the permutation reference run completes quickly; that bound belongs to the **demo API**, not the mathematical definition of N-Queens.

## 11. Example 2 — Counting Subsets Summing to Target

Given `int values[0..n−1]` and `long target`. **Count the number of index subsets** summing to exact target. For each element at position i, there are two decisions: **skip** or **take**.

We treat two elements with equal values at different indices as **two distinct choices**. For example, `values=[0,0]`, `target=0` has 4 index subsets: {}, {0}, {1}, {0,1}. Counting by value multiset ignoring positions is a different problem.

Recursive state:

~~~text
search(i, currentSum)

i is the first undecided index.
currentSum is the sum of chosen values at positions < i.

Branch 1: skip values[i] -> search(i+1, currentSum).
Branch 2: take values[i] -> search(i+1, currentSum+values[i]).
When i=n: record a solution if currentSum=target.
~~~

The leaf-only version visits **2^n subsets**, with 2^(n+1)−1 nodes in the full binary tree. It is simple and serves as an **oracle** for small n.

The optimized version does not change the take/skip choices; it adds a check for **reachability of target from the remaining elements** to discard hopeless branches earlier.

## 12. Counterexample: Cannot Prune Just Because Current Sum Exceeds Target

If all `values[i]` are non-negative and counting subsets summing to exact `target≥0`, then when `currentSum>target`, choosing more elements cannot reduce the sum: that is a safe prune.

With **negative numbers**, however, that reasoning fails:

~~~text
values = [7, -3]
target = 4

After choosing 7:
currentSum = 7 > 4.
If pruning immediately, we lose the valid branch that takes -3 next.

Subset {7,-3} sums to 4.
~~~

Similarly, do not prune just because `currentSum<target` when positive numbers remain available. A "natural-looking" pruning condition is safe only after verifying the **data assumptions** giving monotonicity.

To avoid depending on element signs, we build **lower and upper bounds on all possible future contributions**.

## 13. Building Two Remaining-Bounds Arrays

At state `search(i, currentSum)`, elements from i to n−1 are undecided. Each element can contribute **0 if skipped** or **values[k] if taken**.

Hence the minimum possible contribution from undecided elements (skipping all positives and taking all negatives) is:

~~~text
minRest[i] = sum_{k=i..n-1} min(0, values[k]).
~~~

The maximum possible contribution (taking all positives and skipping all negatives) is:

~~~text
maxRest[i] = sum_{k=i..n-1} max(0, values[k]).
~~~

Both arrays are computed in **O(n)** from right to left:

~~~text
minRest[n] = 0
maxRest[n] = 0

for i = n-1 ... 0:
    minRest[i] = minRest[i+1] + min(0, values[i])
    maxRest[i] = maxRest[i+1] + max(0, values[i])
~~~

From a state already at `currentSum`, every achievable final sum lies in the interval:

~~~text
[currentSum + minRest[i], currentSum + maxRest[i]].
~~~

Thus prune immediately when:

~~~text
target < currentSum + minRest[i]
OR
target > currentSum + maxRest[i].
~~~

This pruning is **safe for negative, zero, and positive numbers alike**. Both endpoints are individually achievable by specific take/skip choices; however, not every integer between the bounds is necessarily achievable. "Target lies in the interval" only says **cannot yet eliminate**, not that a subset definitely exists.

## 14. Proving Bound-Based Pruning Never Drops Solutions

Suppose from state `(i,currentSum)` there is a selection of undecided elements reaching target. Each undecided element contributes either 0 or `values[k]`.

For all k:

~~~text
min(0, values[k]) <= contribution of k <= max(0, values[k]).
~~~

Summing these inequalities across all k from i to n−1:

~~~text
minRest[i] <= future contribution sum <= maxRest[i].
~~~

Adding `currentSum` to all three parts:

~~~text
currentSum+minRest[i]
   <= final sum
   <= currentSum+maxRest[i].
~~~

If the final sum must equal target, **target must lie in that interval**. By contradiction: if target lies outside the interval, no take/skip choice can bring the sum to target, so pruning the branch loses no solutions.

Early checking still explores **both branches** at states not yet proven hopeless. When `i=n`, both remaining bounds are 0, so only states with `currentSum=target` record a solution. Thus neither invalid solutions are accepted nor valid ones missed.

**Necessary vs. sufficient:** lying in the interval is a **necessary** condition to reach target, not a **sufficient** condition. A sound pruning rule may be weak (letting some hopeless branches through) while remaining exact.

## 15. Hand-Calculating Bounds with Mixed Negative and Positive Data

Consider:

~~~text
values = [7, -3, 2, 5, -2]
target = 4
~~~

If choosing the first element 7, we reach `i=1, currentSum=7`. Remaining elements `[-3,2,5,-2]` have:

~~~text
minRest[1] = -3 + (-2) = -5
maxRest[1] = 2 + 5 = 7

Final sum lies in [7-5, 7+7] = [2,14].
target=4 lies inside, so NOT pruned yet.
~~~

If next **skipping −3**, we reach `i=2, currentSum=7`, remaining `[2,5,-2]`:

~~~text
minRest[2] = -2
maxRest[2] = 2+5 = 7

Final sum must lie in [7-2, 7+7] = [5,14].
target=4 is less than 5, so pruning here is SAFE.
~~~

If taking −3, temporary sum becomes 4 with `[2,5,-2]` remaining. Do not stop with one solution merely upon temporarily hitting target: when **counting all subsets**, subsequent take/skip choices—including canceling pairs like 2 and −2—can create additional subsets summing to 4.

On this data, both algorithms in the Java code count **3 index subsets** summing to 4. Exhaustive search visits 63 nodes in the full 5-decision binary tree; the bounded version visits only 31 nodes.

## 16. State Lifecycle Pattern When Pruning by Bounds

Pseudocode for the bounded version:

~~~text
dfs(i, currentSum):
    if target < currentSum + minRest[i]:
        return
    if target > currentSum + maxRest[i]:
        return

    if i == n:
        record 1 solution
        return

    dfs(i+1, currentSum)
    dfs(i+1, currentSum + values[i])
~~~

Placing the bound check **before the base case** lets `minRest[n]=maxRest[n]=0` determine whether a leaf hits target. This is an intentional implementation choice; checking the base case first and comparing `currentSum==target` at the leaf is equally valid.

No boolean array for the subset is needed when **only counting solutions** and `currentSum` suffices to decide the outcome. If required to **print each subset**, maintain a list of chosen indices or a `take[i]` array; after every take branch, undo the choice before trying another branch.

Counts can reach 2^n. The demo program caps `n≤20` and uses `long` for counting, staying safely within `long` range. For larger n, if exact counts of all solutions can exceed `long`, consider `BigInteger` or modulo per specification.

## 17. Complexity of Subset Counting with Early Pruning

The leaf-only version executes 2^n leaves and **2^(n+1)−1 nodes**, hence Θ(2^n) time and O(n) stack space.

The bounded version:

- Preprocessing `minRest`/`maxRest`: O(n) time, O(n) space.
- Each visited state performs O(1) additions, comparisons, and pruning checks.
- If no branch is pruned, the tree still has Θ(2^n) nodes.
- When bounds prune many branches, actual runtime can drop sharply yet **there is no guarantee of reducing worst-case complexity order**.
- Auxiliary space is O(n) for the two bound arrays and O(n) for the stack, not O(2^n), because DFS does not store the entire tree.

For example, `values` all zeros, `target=0`: every branch ends at sum 0; no branch can be pruned while still counting all **2^n index solutions**. With n=4 there are 16 solutions. This illustrates how **inherently large output/counts** prevent pruning from turning a general exponential problem into polynomial time.

Evaluate pruning effectiveness across varied inputs: alternating negatives/positives, many zeros, target outside root bounds, target near boundaries, and unreachable targets still inside the bound interval.

## 18. Local Constraints, Feasibility Bounds, and Trial Ordering

There are three independent optimization dimensions:

**Strong local checks:** N-Queens uses `usedColumn` and two diagonal flags, rejecting conflicts immediately on trial placement. With suitable structures, checks take O(1) instead of scanning all prior decisions.

**Valid future bounds:** subset counting uses two suffix sums for remaining elements. Tighter bounds prune more easily, yet expensive bound computations can slow overall speed. Always balance checking work against branches saved.

**Traversal ordering heuristics:** trying likely valid choices first, or picking variables with Minimum Remaining Values (MRV) in CSPs. Smart ordering often helps **find one solution** faster; when **counting all**, reordering does not automatically change solution count, though it can affect early conflict detection and the effectiveness of auxiliary bounds.

Heuristics only decide **where to go first**, never serving as proof to **permanently skip remaining branches**. Stopping or discarding branches still requires logical conditions matching one-solution, count-all, or optimization requirements.

## 19. Strengthening Early Checks While Staying Sound

In N-Queens, after placing some queens one can look ahead at unvisited rows: if a future row **has zero squares left** compatible in column/diagonals with placed queens, completion is impossible. Because placing more queens only **eliminates** more valid squares, that branch can be safely pruned.

However, every row having at least one empty square **does not suffice** to guarantee a joint placement: rows might compete for the same column. Stronger constraint programming algorithms use **forward checking** and **constraint propagation** to detect dead ends sooner, sometimes reasoning over all-different constraints.

In subset-sum, `minRest`/`maxRest` bounds ignore whether **discrete values can combine to hit exact targets**; thus they can be loose. When value ranges are small, suffix reachability DP can check more tightly, yet building DP tables can cost significant RAM/time and fails when sum ranges are huge.

**Principle:** strengthen pruning via **sound deductions over all continuations**, never via intuition that "this branch looks unlikely to win".

## 20. When Finding Only One Solution or Optimizing

If needing **any single solution**, backtracking can return true immediately upon finding one. Unexamined search paths need not be proven hopeless because the goal is already met. However, if reporting "no solution", one must prove all remaining branches were examined or safely pruned.

If needing to **count all solutions**, do not stop at the first solution. Traverse every branch not logically eliminated.

If needing to **optimize** an objective f:

- For minimization, track the best found value as `incumbent`.
- For each incomplete branch, compute a **lower bound** LB such that every complete solution in that branch has f≥LB.
- If only needing the optimal value and not all optimal solutions, prune when **LB≥incumbent**.
- For maximization, use an **upper bound** UB and prune when UB≤incumbent.

If required to **enumerate all optimal solutions**, equality pruning must be reconsidered: pruning at LB=incumbent can drop tied optimal solutions. Stricter inequality or tie-counting is then required.

Do not confuse **feasibility bounds** of subset-sum with **optimality bounds** of branch and bound. One proves target is unreachable; the other proves the branch cannot improve the objective.

## 21. Complete Java 17+ Code with Two Independent Oracles

Program **EarlyBacktrackingPruning.java** implements four public functions:

- `queensLeafOnly(n)`: generates **all column permutations** and checks diagonals only at leaves.
- `queensEarly(n)`: same row/column structure, **checking diagonals before placing**, maintaining column and two diagonal flags.
- `subsetsLeafOnly(values,target)`: explores all take/skip branches, comparing sums only at leaves.
- `subsetsEarly(values,target)`: builds `minRest`/`maxRest` suffix bounds and discards every state unable to reach target.

All four return `record Stats(solutions,visitedNodes,rejected)`, separating **correctness (matching solution counts)** from **search efficiency (visited nodes)**. In `queensEarly`, `rejected` counts unused-column candidates rejected for diagonal conflicts prior to recursion. In `subsetsEarly`, `rejected` counts recursive states entered and eliminated by future bounds. These two `rejected` counters measure different things; do not compare them directly against each other.

N-Queens tests n=0 to 10 to fit permutation reference runs. Subsets accepts non-null arrays up to 20 elements so the brute-force oracle stays practical in a learning environment. These are **demo API limits**, not mathematical limits of the methods.

The subset problem uses `int[]` for data and `long` for sums/target. With n≤20 and `int` entries, absolute subset sums fall far inside `long` range; additions and bounds in the program are exact. Inputs are not modified. N-Queens returns counts and statistics without storing boards; printing boards requires saving row columns along the backtracking path.

~~~java
import java.util.Arrays;

public final class EarlyBacktrackingPruning {
    public record Stats(long solutions, long visitedNodes, long rejected) { }

    private static final class Counter {
        long solutions;
        long nodes;
        long rejected;

        Stats snapshot() {
            return new Stats(solutions, nodes, rejected);
        }
    }

    private EarlyBacktrackingPruning() {
    }

    private static void checkQueensSize(int n) {
        if (n < 0 || n > 10) {
            throw new IllegalArgumentException("demo supports 0 <= n <= 10");
        }
    }

    public static Stats queensLeafOnly(int n) {
        checkQueensSize(n);
        Counter count = new Counter();
        int[] columnAtRow = new int[n];
        boolean[] usedColumn = new boolean[n];
        queensLeafDfs(0, columnAtRow, usedColumn, count);
        return count.snapshot();
    }

    private static void queensLeafDfs(int row, int[] columnAtRow,
                                      boolean[] usedColumn, Counter count) {
        count.nodes++;
        int n = columnAtRow.length;
        if (row == n) {
            if (diagonalsAreValid(columnAtRow)) {
                count.solutions++;
            }
            return;
        }
        for (int col = 0; col < n; col++) {
            if (!usedColumn[col]) {
                usedColumn[col] = true;
                columnAtRow[row] = col;
                queensLeafDfs(row + 1, columnAtRow, usedColumn, count);
                usedColumn[col] = false;
            }
        }
    }

    private static boolean diagonalsAreValid(int[] columnAtRow) {
        int n = columnAtRow.length;
        if (n == 0) {
            return true;
        }
        boolean[] down = new boolean[2 * n - 1];
        boolean[] up = new boolean[2 * n - 1];
        for (int row = 0; row < n; row++) {
            int col = columnAtRow[row];
            int d = row - col + n - 1;
            int u = row + col;
            if (down[d] || up[u]) {
                return false;
            }
            down[d] = true;
            up[u] = true;
        }
        return true;
    }

    public static Stats queensEarly(int n) {
        checkQueensSize(n);
        Counter count = new Counter();
        boolean[] usedColumn = new boolean[n];
        boolean[] down = new boolean[Math.max(0, 2 * n - 1)];
        boolean[] up = new boolean[Math.max(0, 2 * n - 1)];
        queensEarlyDfs(0, n, usedColumn, down, up, count);
        return count.snapshot();
    }

    private static void queensEarlyDfs(int row, int n, boolean[] usedColumn,
                                       boolean[] down, boolean[] up,
                                       Counter count) {
        count.nodes++;
        if (row == n) {
            count.solutions++;
            return;
        }
        for (int col = 0; col < n; col++) {
            if (usedColumn[col]) {
                continue;
            }
            int d = row - col + n - 1;
            int u = row + col;
            if (down[d] || up[u]) {
                count.rejected++;
                continue;
            }
            usedColumn[col] = true;
            down[d] = true;
            up[u] = true;
            queensEarlyDfs(row + 1, n, usedColumn, down, up, count);
            usedColumn[col] = false;
            down[d] = false;
            up[u] = false;
        }
    }

    private static void checkSubset(int[] values) {
        if (values == null || values.length > 20) {
            throw new IllegalArgumentException("demo needs nonnull n <= 20");
        }
    }

    public static Stats subsetsLeafOnly(int[] values, long target) {
        checkSubset(values);
        Counter count = new Counter();
        subsetsLeafDfs(values, 0, 0L, target, count);
        return count.snapshot();
    }

    private static void subsetsLeafDfs(int[] values, int i, long sum,
                                       long target, Counter count) {
        count.nodes++;
        if (i == values.length) {
            if (sum == target) {
                count.solutions++;
            }
            return;
        }
        subsetsLeafDfs(values, i + 1, sum, target, count);
        subsetsLeafDfs(values, i + 1, sum + values[i], target, count);
    }

    public static Stats subsetsEarly(int[] values, long target) {
        checkSubset(values);
        int n = values.length;
        long[] minRest = new long[n + 1];
        long[] maxRest = new long[n + 1];
        for (int i = n - 1; i >= 0; i--) {
            minRest[i] = minRest[i + 1] + Math.min(0, values[i]);
            maxRest[i] = maxRest[i + 1] + Math.max(0, values[i]);
        }
        Counter count = new Counter();
        subsetsEarlyDfs(values, 0, 0L, target, minRest, maxRest, count);
        return count.snapshot();
    }

    private static void subsetsEarlyDfs(int[] values, int i, long sum,
                                        long target, long[] minRest,
                                        long[] maxRest, Counter count) {
        count.nodes++;
        long lowest = sum + minRest[i];
        long highest = sum + maxRest[i];
        if (target < lowest || target > highest) {
            count.rejected++;
            return;
        }
        if (i == values.length) {
            count.solutions++;
            return;
        }
        subsetsEarlyDfs(values, i + 1, sum, target,
                minRest, maxRest, count);
        subsetsEarlyDfs(values, i + 1, sum + values[i], target,
                minRest, maxRest, count);
    }

    private static void verify() {
        long[] knownQueens = {1, 1, 0, 0, 2, 10, 4, 40, 92, 352};
        int queenCases = 0;
        for (int n = 0; n < knownQueens.length; n++) {
            Stats leaf = queensLeafOnly(n);
            Stats early = queensEarly(n);
            if (leaf.solutions() != knownQueens[n]
                    || early.solutions() != knownQueens[n]
                    || early.visitedNodes() > leaf.visitedNodes()) {
                throw new AssertionError("queens mismatch n=" + n);
            }
            queenCases++;
        }

        int[] alphabet = {-2, 0, 3};
        int subsetCases = 0;
        for (int n = 0; n <= 7; n++) {
            int combinations = 1;
            for (int i = 0; i < n; i++) {
                combinations *= alphabet.length;
            }
            for (int code = 0; code < combinations; code++) {
                int[] values = new int[n];
                int rest = code;
                for (int i = 0; i < n; i++) {
                    values[i] = alphabet[rest % alphabet.length];
                    rest /= alphabet.length;
                }
                int[] original = values.clone();
                for (int target = -5; target <= 5; target++) {
                    Stats leaf = subsetsLeafOnly(values, target);
                    Stats early = subsetsEarly(values, target);
                    if (leaf.solutions() != early.solutions()
                            || early.visitedNodes() > leaf.visitedNodes()) {
                        throw new AssertionError("subset mismatch: "
                                + Arrays.toString(values) + " t=" + target);
                    }
                    subsetCases++;
                }
                if (!Arrays.equals(values, original)) {
                    throw new AssertionError("input was modified");
                }
            }
        }

        if (subsetsEarly(new int[] {0, 0, 0, 0}, 0).solutions() != 16
                || subsetsEarly(new int[0], 0).solutions() != 1
                || subsetsEarly(new int[0], 1).solutions() != 0) {
            throw new AssertionError("zero and empty subset checks failed");
        }
        if (subsetsEarly(new int[] {
                Integer.MAX_VALUE, Integer.MIN_VALUE, 2}, 1).solutions()
                != subsetsLeafOnly(new int[] {
                Integer.MAX_VALUE, Integer.MIN_VALUE, 2}, 1).solutions()) {
            throw new AssertionError("integer extremes failed");
        }
        try {
            queensEarly(-1);
            throw new AssertionError("negative n was accepted");
        } catch (IllegalArgumentException expected) {
        }
        try {
            subsetsEarly(null, 0);
            throw new AssertionError("null input was accepted");
        } catch (IllegalArgumentException expected) {
        }

        System.out.println("Verified " + queenCases
                + " N-Queens sizes: PASS");
        System.out.println("Verified " + subsetCases
                + " subset cases: PASS");
        System.out.println("Edge cases and input validation: PASS");
    }

    public static void main(String[] args) {
        System.out.println("N-Queens(4) = "
                + queensEarly(4).solutions());
        Stats leafEight = queensLeafOnly(8);
        Stats earlyEight = queensEarly(8);
        System.out.println("N-Queens(8) leaf nodes = "
                + leafEight.visitedNodes());
        System.out.println("N-Queens(8) early nodes = "
                + earlyEight.visitedNodes());
        System.out.println("N-Queens(8) rejected candidates = "
                + earlyEight.rejected());
        System.out.println("N-Queens(8) solutions = "
                + earlyEight.solutions());

        int[] values = {7, -3, 2, 5, -2};
        Stats subsetLeaf = subsetsLeafOnly(values, 4);
        Stats subsetEarly = subsetsEarly(values, 4);
        System.out.println("Subset target 4 solutions = "
                + subsetEarly.solutions());
        System.out.println("Subset target 4 leaf nodes = "
                + subsetLeaf.visitedNodes());
        System.out.println("Subset target 4 early nodes = "
                + subsetEarly.visitedNodes());
        System.out.println("Subsets from empty array for target 0 = "
                + subsetsEarly(new int[0], 0).solutions());

        verify();
    }
}
~~~

Save the file under the public class name:

~~~bash
javac EarlyBacktrackingPruning.java
java EarlyBacktrackingPruning
~~~

Exact stdout of the program:

~~~text
N-Queens(4) = 2
N-Queens(8) leaf nodes = 109601
N-Queens(8) early nodes = 2057
N-Queens(8) rejected candidates = 3452
N-Queens(8) solutions = 92
Subset target 4 solutions = 3
Subset target 4 leaf nodes = 63
Subset target 4 early nodes = 31
Subsets from empty array for target 0 = 1
Verified 10 N-Queens sizes: PASS
Verified 36080 subset cases: PASS
Edge cases and input validation: PASS
~~~

The program has been run on Java supporting Java 17+ syntax (records, classes, arrays, and recursion). The PASS lines are the result of actual executed comparisons, not default messages printed without checking.

## 22. Testing Completeness of Solution Counts

**N-Queens:** the program compares both search approaches for n=0..9 against the table of known solution counts:

~~~text
n                 0  1  2  3  4   5  6   7   8    9
solutions         1  1  0  0  2  10  4  40  92  352
~~~

Each n must simultaneously satisfy:

1. `queensLeafOnly(n).solutions` matches the known count.
2. `queensEarly(n).solutions` matches that count.
3. Node count of the early-pruned version is **no greater than** the permutation-then-leaf-check version.

There are **10 sizes** verified. The two versions need not have identical `visitedNodes`; that difference reflects branch elimination effectiveness.

**Subset-sum:** the program generates all arrays of length n=0..7 over value alphabet `{-2,0,3}`. Array count is:

~~~text
3^0 + 3^1 + ... + 3^7
= 1 + 3 + 9 + 27 + 81 + 243 + 729 + 2187
= 3280 arrays.
~~~

For each array, test all integer targets from −5 to 5 (11 values), totaling comparisons:

~~~text
3280 × 11 = 36080 cases.
~~~

Each case compares the solution count of `subsetsLeafOnly` with `subsetsEarly` and checks that early-pruned node count does not exceed unpruned node count. The oracle generates all binary branches and checks sums only at leaves, independently of the suffix bound formulas of the optimized version.

Additional edge cases include: empty array/target=0 having one empty subset; empty array/nonzero target having zero solutions; four zeros yielding 16 index subsets; `Integer.MAX_VALUE`/`Integer.MIN_VALUE` extremes; rejecting negative n for N-Queens or null input for subsets.

**Testing limits:** 10 N-Queens sizes and 36,080 subset cases are still a finite set. They help uncover implementation bugs; the proofs in Sections 8 and 14 remain necessary to guarantee sound pruning across all contract-compliant inputs.

## 23. Common Mistakes in Early Constraint Checking

1. **Pruning merely because the partial solution has not yet reached the goal.** In many problems, remaining decisions can still add or subtract the deficit/excess.
2. **Assuming all values are non-negative.** Pruning `currentSum>target` when negatives exist is wrong; `[7,−3]` with target=4 is a counterexample.
3. **Using bounds in the wrong direction.** Reject when target is below minimum achievable or above maximum achievable, not outside an arbitrary bound.
4. **Confusing a necessary bound with a sufficient condition.** Target lying between min and max does not guarantee an exact subset exists; search must continue.
5. **Mis-indexing remaining elements.** `minRest[i]` and `maxRest[i]` sum only from index i to n−1, excluding already decided elements.
6. **Pruning before recording a complete solution without handling the base case consistently.** Ensure leaves hitting target are recorded and non-matching leaves are not.
7. **Stopping upon hitting sum==target when counting all subsets.** Remaining zeros or canceling positive/negative pairs can form more solutions.
8. **Counting duplicates by value rather than by position.** If counting index subsets, each take/skip decision at different positions is a distinct possibility.
9. **Tracking only one diagonal family in N-Queens.** Both r−c and r+c are needed, in addition to used columns.
10. **Forgetting to shift r−c to non-negative indices.** Negative indices crash array access; add n−1.
11. **Forgetting to undo on backtrack.** Leftover column/diagonal flags create false conflicts in other branches.
12. **Confusing node count with leaf count.** N-Queens n=8 has 40,320 permutation leaves yet 109,601 nodes when counting prefixes too.
13. **Treating a heuristic as a proof.** Trying good-looking choices first does not justify dropping other choices.
14. **Optimizing one objective while bounding with another.** A minimization bound must be a true lower bound, not an unproven optimistic estimate.
15. **Forgetting to measure check overhead.** A heavy check can worsen total runtime even while cutting node counts.
16. **Ignoring numeric range/overflow.** Overflowed bounds can prune away valid solutions despite sound math.
17. **Failing to enforce the input contract.** Negative n, null arrays, or out-of-range demo sizes must be handled explicitly.
18. **Testing only solvable cases.** Also test unsolvable, multi-solution, single empty solution, and boundary values.
19. **Concluding pruning always yields polynomial time.** In the worst case, backtracking can still traverse exponential or factorial trees.

## 24. Process for Applying Safe Pruning to a New Problem

Use this checklist for any backtracking problem:

1. **Identify requirements:** one solution, count all, enumerate all, or find optimal?
2. **Define state:** which choices are fixed, which variables remain undecided?
3. **Write invariants:** what constraints does the chosen portion always satisfy, and what do auxiliary flags/structures represent?
4. **List valid choices:** which candidates immediately violate unrecoverable conditions when placed?
5. **Find future bounds:** across all completions, must the target metric stay within a forced range?
6. **Prove the elimination direction:** when a check says "impossible", why can no extension produce a solution?
7. **Place checks sensibly:** before recursing or at function entry; handle base cases consistently.
8. **Undo completely:** every flag, sum, choice list, and temporary state must return to prior values after the branch.
9. **Retain reconstruction info:** if printing solutions, track chosen decisions; if counting only, a counter suffices.
10. **Compare with a small oracle:** an unpruned try-everything version is a handy reference for catching lost solutions.
11. **Measure nodes and check cost:** verify the optimization actually helps on typical and edge inputs.
12. **Analyze worst-case:** state honestly that pruning can cut practical work greatly without turning exponential into polynomial.

**An effective sanity check:** "Can I construct a tiny 2–4 decision counterexample where this check eliminates a valid solution?". If yes, the condition is unsafe; tighten assumptions or find a sounder bound.

## 25. Self-Practice Exercises

**Exercise 1 — Drawing a small N-Queens tree:** for n=4, place queens by row. Draw the column candidates rejected at early levels and locate `[1,3,0,2]` and `[2,0,3,1]`. Explain each prune by column or diagonal conflict.

**Exercise 2 — Catching an undo bug:** remove one unmark statement for a diagonal array in `queensEarly`. Using the n=0..9 solution count table, find the smallest size that fails; explain how state leaks across branches.

**Exercise 3 — Sums with negative numbers:** with `values=[7,−3,2,5,−2]`, `target=4`, record `minRest`/`maxRest` at every i, and draw part of the tree. Identify branches pruned by the lower bound and by the upper bound.

**Exercise 4 — Subsets with many zeros:** with `values=[0,0,0,0]`, `target=0`, verify there are 16 index solutions. Explain why `currentSum==target` before index n is insufficient to stop and count one solution.

**Exercise 5 — Adding solution reconstruction:** extend `subsetsEarly` to return each index list summing to target; ensure results distinguish duplicate values at different positions and the choice list is properly undone.

**Exercise 6 — Non-negative condition:** write `currentSum>target` pruning for a version accepting only non-negative integers. Compare with `minRest`/`maxRest` on that domain; test negative target, target=0, and arrays with many zeros.

**Exercise 7 — Forward constraints:** in N-Queens, after placing a queen, check ahead whether any future row has zero valid squares left. Prove this is a **necessary condition** to complete, yet one valid square per row is not sufficient.

**Exercise 8 — Branch and bound:** for minimizing total schedule cost, propose a lower bound for unscheduled items. Prove when pruning is safe if the lower bound equals the best known solution and when it is unsafe because the problem asks to **enumerate all optimal solutions**.

**Summary:** early constraint checking is one of the most effective ways to speed up backtracking, yet **its value depends on a safety proof**. N-Queens has column/diagonal conflicts that cannot be repaired after placement; subset-sum has lowest/highest bounds for all future sums, even with negative data. Discard a branch only when knowing **no extension of that branch can contribute a required solution**. Combining invariants, exact undo, exhaustive oracles, and node-count measurements turns a pruning trick into a reliable engineering technique.
