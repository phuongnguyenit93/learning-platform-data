# Enumerating All Solutions vs. Stopping After the First Solution

## 1. Two Different Goals of Backtracking

**Backtracking** builds a solution step by step, checks constraints, explores deeper into a valid branch, and then **undoes the choice** to try the next branch. Typically, choices are organized as a **search tree** traversed via depth-first search (DFS).

Over the same search tree, these two output requirements have very different meanings:

1. **Enumerate all:** find **every distinct solution** satisfying the constraints; complete only after exploring every branch that could hold a solution or proving a branch unnecessary via valid pruning.
2. **Stop after first (find first):** find **any single solution** in the chosen traversal order, then halt the entire search immediately upon finding it.

A related need is **existence checking (exists)**: merely knowing whether at least one solution exists. If solution contents are not needed, a boolean return suffices; if one concrete solution is needed, use `Optional` or a result type clearly distinguishing **found vs. unsolvable**.

**Do not confuse:** "first solution" is only the first solution **in traversal order**. It is **not automatically the best**, shortest, lowest-cost, or lexicographically smallest solution; those properties require separate conditions or a proof about traversal order.

### Same Problem, Two Specifications

| Criterion | Stop at first solution | Enumerate all solutions |
|---|---|---|
| Question answered | Does a solution exist? What is one? | What are all valid solutions? |
| Upon reaching a solution | Record/return solution and signal **global stop** | Record solution and **continue backtracking** |
| When current branch runs out | Return to parent to try sibling branches, if none found yet | Return to parent to try sibling branches |
| Upon finding the first solution | Skip all remaining branches | Continue exploring remaining branches |
| When unsolvable | `Optional.empty` / `false` | Empty list or count 0 |
| Output memory | One solution, typically O(solution length) | Depends on **count and size of all solutions** |
| Worst-case time | Still may visit nearly the whole tree | Must cover every branch capable of holding solutions |
| Completeness | Guarantees one valid solution if one exists | Guarantees **no solution** is missed |

**The algorithm's goal must be clear right from the function signature**, since an early return valid in find-first mode is completely wrong in enumerate-all mode.

## 2. Search Trees, Solutions, States, and Stop Signals

A node in the DFS tree is a **search state**: decisions already made plus information needed to know which choices remain valid. A complete leaf satisfying all constraints is **a solution**.

DFS performs three actions:
1. **Choose:** apply a choice to the current state.
2. **Explore:** recurse into or process the child state.
3. **Unchoose:** restore the state as before choosing in order to try sibling branches.

Suppose a `dfs` call iterates over multiple choices:

~~~text
dfs(state):
    for choice in legalChoices(state):
        apply(choice)
        dfs(nextState)
        undo(choice)
~~~

When seeking only the first solution, we must know **whether a child call found a solution**, and **propagate the stop signal back up through all ancestor calls**. Without propagating that signal, a child returns after finding a solution yet the parent keeps trying other choices.

In enumerate-all, completing one solution in a branch **does not end the whole tree**. We save a copy of the solution, backtrack, and continue unexplored branches.

### Naming Return Values Properly

- In **`dfsFirst`**, boolean `true` usually means: **solution found, stop searching at ancestor levels**.
- In **`dfsAll`**, typically use `void` or a collector; the branch finishes after recording a solution, while sibling branches continue.
- In a shared DFS engine, a boolean might mean **`shouldStop`**. Then `true` means **request stop**, not necessarily "solution exists" in every mode. Read the contract carefully.

The stop signal should be separate from solution contents: a solution can be a **valid empty structure**, so never overload "empty list" to simultaneously mean "no solution".

## 3. Pseudocode: Finding One Solution

A simple pattern propagating a boolean back from a successful branch:

~~~text
dfsFirst(state):
    if state is a complete valid solution:
        saveCopy(state.solution)
        return true

    for choice in legalChoices(state):
        apply(choice)

        found = dfsFirst(nextState)

        undo(choice)
        if found:
            return true       // PROPAGATE stop to parent

    return false               // No branch succeeded
~~~

**Order of undo and return:** here we always undo before propagating `true`, leaving shared state clean as before. Solution content must be **copied** upon reaching the complete state, because subsequent undo commands modify `path`.

A variant returns `true` before undoing if all state is local and discarded immediately, yet that risks bugs if state continues to be reused or inspected. In a general engine, **symmetric undo on both successful and failing branches** makes invariants easier to preserve.

**Distinguishing one failing branch from no solution:** `dfsFirst` returning `false` from a child call only means *that child branch found no solution*. The parent must still try sibling branches. Only when the **root** call ends with `false` do we know the entire search tree (after sound pruning) has no solution.

## 4. Pseudocode: Enumerating All Solutions

The enumerate-all template records the solution at the leaf and continues:

~~~text
dfsAll(state, answer):
    if state is a complete valid solution:
        answer.add(copy(state.solution))
        return                  // Ends ONLY the LEAF call

    for choice in legalChoices(state):
        apply(choice)
        dfsAll(nextState, answer)
        undo(choice)
~~~

Here, `return` after recording a solution **is not a global stop**. It terminates only the **leaf call**. Ancestor calls continue their `for` loops for untried choices.

A common misconception is thinking "having a `return` inside recursion" means "the algorithm has finished". That is false while parents still have loops; only **propagating a signal** or controlled global cancellation stops the whole tree.

### Counterexample: `return` Without Propagation

~~~text
dfsWrong(state):
    if complete(state):
        print(state)
        return

    for choice in choices:
        apply(choice)
        dfsWrong(nextState)
        undo(choice)
        // Parent still continues all remaining choices here!
~~~

This function is an **enumeration** pattern (if branches are traversed correctly); it **does not** stop after the first solution. Adding `break` inside a **child loop** also exits only that loop, not ancestor loops.

## 5. Running Example: The N-Queens Problem

Given an n×n chessboard, place **n queens** so no two attack each other along rows, columns, or diagonals.

Place **one queen per row**, from row 0 to row n−1. State is an array:

\[
queenCol[r]=c,
\]

meaning the queen on row r sits in column c. A solution is an array of n integers, each in `[0,n−1]`, with no conflicting columns or diagonals.

For example, `n=4` has **two** solutions as 0-based column lists:

~~~text
Solution 1: [1, 3, 0, 2]
.Q..
...Q
Q...
..Q.

Solution 2: [2, 0, 3, 1]
..Q.
Q...
...Q
.Q..
~~~

`Q` denotes a queen, `.` an empty square. Both placements are valid and distinct in coordinates. In this problem, mirror symmetry **does not** merge them into "the same solution"; if a spec treats symmetries as equivalent, add normalization or deduplication rules.

### Results by Mode

Iterating rows ascending from 0 and columns ascending from 0 per row:
- **Find first (n=4):** hits `[1,3,0,2]` first, then stops. Never explores further to generate `[2,0,3,1]`.
- **Enumerate all (n=4):** produces both `[1,3,0,2]` and `[2,0,3,1]`.
- **Exists (n=4):** `true`, can stop as soon as the first solution is seen.
- **Count all (n=4):** 2. To count **accurately**, do not stop after the first solution.

For n=2 and n=3, no valid n-queen placement exists. Both find-first and enumerate-all **may still explore the full valid tree as far as unpruned** before concluding no solution exists.

For n=1 there is one solution `[0]`. For n=0, by standard combinatorial convention, there is **one valid empty placement**: zero rows needing queens. Thus `enumerate-all(0)` returns **[[]]**, not an empty list indicating no results. `find-first(0)` returns **an `Optional` containing an empty list**.

## 6. Fast Validity Checking via Columns and Diagonals

When placing on row r and trying column c:
- Two queens having different rows is guaranteed because each call processes a new row.
- `usedColumn[c]` tracks whether column c already has a queen.
- One diagonal family has constant `row − column`. For n>0, index via \(d_1=r-c+(n-1)\), lying in `[0,2n−2]`.
- The other diagonal family has constant `row + column`, indexed via \(d_2=r+c\), also in `[0,2n−2]`.

Valid placement condition:

\[
\neg usedColumn[c]\land \neg diagDiff[d_1]\land \neg diagSum[d_2].
\]

When choosing `(r,c)`, set the three boolean flags; when backtracking, reset those three entries to false. With marker arrays, checking one choice takes **O(1)** instead of rescanning all previously placed queens.

**Invariant:** before processing row r, queens on rows `0..r−1` do not attack each other; `used`/`diag` arrays accurately record their occupied columns and diagonals. Recursing only when valid preserves the invariant across all visited states.

Trying columns in ascending order makes DFS order **deterministic**. Changing traversal order can change the first solution found even while the full solution set remains unchanged.

## 7. Standalone Java 17+: One DFS, Two Stopping Modes

The demo program exposes two APIs:
- **`findFirst(n): Optional<List<Integer>>`** — returns a solution if one exists, or `Optional.empty` otherwise.
- **`enumerateAll(n): List<List<Integer>>`** — returns all solutions in DFS order.

Both share `search`, with parameter **`stopAfterFirst`** controlling whether `true` is propagated after recording a solution. The DFS engine returns a boolean meaning **`shouldStop`**, not "at least one solution exists" in every mode.

The code uses a `State` holding row-column placements and three column/diagonal marker arrays. Choices are **undone even when a child branch requests stopping**, keeping internal state clean after every call. Solutions are saved via **`List.copyOf`**, never referencing the mutating array.

To avoid accidentally allocating enormous outputs, the API bounds **`0≤n≤12`**. This is a **demo program limit**, not a mathematical definition of N-Queens.

Save as file **BacktrackingSearchModesDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Optional;

public final class BacktrackingSearchModesDemo {
    private BacktrackingSearchModesDemo() {
    }

    private static final int MAX_N = 12;

    private static final class State {
        final int[] queenCol;
        final boolean[] usedColumn;
        final boolean[] diagDiff;
        final boolean[] diagSum;

        State(int n) {
            queenCol = new int[n];
            Arrays.fill(queenCol, -1);
            usedColumn = new boolean[n];

            // Two extra slots so n=0 still allocates safely.
            diagDiff = new boolean[2 * n + 1];
            diagSum = new boolean[2 * n + 1];
        }
    }

    private static void checkN(int n) {
        if (n < 0 || n > MAX_N) {
            throw new IllegalArgumentException("n must be 0..12");
        }
    }

    private static List<Integer> snapshot(int[] positions) {
        List<Integer> result = new ArrayList<>(positions.length);
        for (int col : positions) {
            result.add(col);
        }
        return List.copyOf(result);
    }

    // true: must stop the entire DFS. false: continue exploring.
    private static boolean search(
            int row, State state, List<List<Integer>> solutions,
            boolean stopAfterFirst) {
        int n = state.queenCol.length;

        if (row == n) {
            solutions.add(snapshot(state.queenCol));
            return stopAfterFirst;
        }

        for (int col = 0; col < n; col++) {
            int d1 = row - col + n - 1;
            int d2 = row + col;

            if (state.usedColumn[col]
                    || state.diagDiff[d1]
                    || state.diagSum[d2]) {
                continue;
            }

            // CHOOSE.
            state.queenCol[row] = col;
            state.usedColumn[col] = true;
            state.diagDiff[d1] = true;
            state.diagSum[d2] = true;

            // EXPLORE.
            boolean shouldStop = search(
                    row + 1, state, solutions, stopAfterFirst);

            // UNDO even when shouldStop=true.
            state.queenCol[row] = -1;
            state.usedColumn[col] = false;
            state.diagDiff[d1] = false;
            state.diagSum[d2] = false;

            // Only find-first propagates true from leaf to root.
            if (shouldStop) {
                return true;
            }
        }

        return false;
    }

    public static Optional<List<Integer>> findFirst(int n) {
        checkN(n);
        List<List<Integer>> found = new ArrayList<>(1);
        search(0, new State(n), found, true);
        return found.isEmpty()
                ? Optional.empty()
                : Optional.of(found.get(0));
    }

    public static List<List<Integer>> enumerateAll(int n) {
        checkN(n);
        List<List<Integer>> results = new ArrayList<>();
        search(0, new State(n), results, false);
        return List.copyOf(results);
    }

    public static void main(String[] args) {
        Optional<List<Integer>> first4 = findFirst(4);
        List<List<Integer>> all4 = enumerateAll(4);

        System.out.println("First n=4: " + first4);
        System.out.println("All n=4: " + all4);
        System.out.println("Count n=4: " + all4.size());
        System.out.println("Exists n=4: " + first4.isPresent());

        System.out.println("First n=2: " + findFirst(2));
        System.out.println("All n=2: " + enumerateAll(2));
        System.out.println("First n=0: " + findFirst(0));
        System.out.println("All n=0: " + enumerateAll(0));
        System.out.println("First n=1: " + findFirst(1));
    }
}
~~~

Compile and run with **JDK 17 or newer**:

~~~bash
javac -encoding UTF-8 BacktrackingSearchModesDemo.java
java BacktrackingSearchModesDemo
~~~

**Exact stdout:**

~~~text
First n=4: Optional[[1, 3, 0, 2]]
All n=4: [[1, 3, 0, 2], [2, 0, 3, 1]]
Count n=4: 2
Exists n=4: true
First n=2: Optional.empty
All n=2: []
First n=0: Optional[[]]
All n=0: [[]]
First n=1: Optional[[0]]
~~~

### Why Can One `search` Function Serve Both Goals?

When `row==n`, all n queens have been placed while maintaining all constraints along the path. The function **records a copy** of `queenCol`:

~~~java
solutions.add(snapshot(state.queenCol));
return stopAfterFirst;
~~~

- With **`stopAfterFirst=true`**, a valid leaf returns `true`. Each ancestor after **undo** sees `shouldStop=true` and returns `true` up to the root. Thus the entire tree halts after the first solution.
- With **`stopAfterFirst=false`**, a valid leaf returns `false`. The parent undoes the choice and continues the `for` loop, so all other valid branches are explored.
- A call with **no successful branches** also returns `false`, meaning "no stop request from below". In enumerate-all mode, a subtree may **have added multiple solutions** while still returning `false` to allow continued search.

**Important note:** the boolean returned by `search` means **stop request**, not nonzero solution count. Hence `findFirst` inspects `found.isEmpty()` to construct `Optional`, while `enumerateAll` uses the accumulated list.

### Why Snapshot Before Undo?

Storing a reference to `queenCol` (or a mutating `List` path) would cause saved solutions to mutate or become identical as backtracking runs reassignments. `snapshot` builds a new list and `List.copyOf` ensures the saved result stays immutable.

In this template, every returning call has undone the choices it made. Thus if `State` usage changes later, the **symmetric choose/undo** convention remains easy to verify.

### Meaning of `Optional` When `n=0`

- **`Optional.empty`:** no solution exists. E.g., `n=2`.
- **`Optional.of(List.of())`:** a solution exists, and that solution is a **valid empty list**. E.g., `n=0` by mathematical convention.

These two states must be distinguishable. If a function returned only `List` and used an empty list for "not found", one could not tell a valid empty solution apart from failure.

## 8. Correctness Proofs for Both Modes

### 8.1. Validity of Every Recorded Solution

A path starts at row 0 and places one queen per row r. Before picking `(r,c)`, `search` checks no column conflict and no conflicts on either diagonal. Since rows differ by recursion level, no queens along a path attack one another.

When `row==n`, there are n queens, one per row, with no conflicts. Therefore **every list recorded at a leaf is a valid solution**.

### 8.2. No Duplicate Solutions in Enumerate-All

A solution is represented by a length-n array `queenCol`. For any fixed column sequence from row 0 to row n−1, there is **one choice sequence** producing it. Each `for` loop tries each column once at the current row. Thus the same `queenCol` array can never be recorded twice.

Two solutions for `n=4` may be mirror images, yet have **different position sequences**. Under this problem's definition, they remain two distinct solutions.

### 8.3. No Missed Solutions in Enumerate-All

Consider any valid solution X. At row 0, the `for` loop examines all columns, eventually trying `X[0]`. Because X is valid, that branch is not pruned by conflict checks. At row 1, the branch choosing `X[1]` still exists, and so on. Induction on placed rows shows a DFS path follows **all columns of X** down to `row==n`.

When `stopAfterFirst=false`, `search` **does not propagate a stop signal after one solution**, so X's path is never skipped simply because another solution appeared earlier. Hence every valid solution is recorded.

### 8.4. Find-First Is Sound When Stopping Early

In `stopAfterFirst=true` mode, if a complete leaf is found, validity is already proven. The function propagates `true` through all levels without inspecting any more branches, since the contract **requires only one solution**.

If the entire tree is traversed without finding a valid leaf, `found` stays empty and `Optional.empty` is returned. No solution was skipped before concluding failure, since every valid branch was explored unless a solution had already been found.

**Conclusion:** find-first guarantees a valid solution whenever one exists; enumerate-all guarantees the complete solution set. Early stopping is **part of the specification**, not an unconditional optimization trick.

## 9. Complexity: Output Drives Cost

For N-Queens, each row tries up to n columns, with O(1) checks per position using marker arrays. Because no two queens share a column, a simple upper bound on tried nodes follows unused column permutations; total traversal cost is bounded by **O(n·n!)** time. Diagonal constraints prune many branches yet do not eliminate rapid growth.

Let S be the number of valid n-queen solutions.

| Mode | Time | Working memory | Result storage memory |
|---|---|---|---|
| Find first | Better when finding a solution early; **worst case still O(n·n!)** | O(n) for path, flags, and stack | O(n) for one solution |
| Enumerate all | Traverses full valid tree; upper bound **O(n·n!)** | O(n) | **O(nS)** when storing all solutions |
| Exists | Can stop like find-first, no solution storage needed if returning boolean | O(n) | O(1) for boolean answer |
| Count all | No list stored, yet must visit all potentially solvable branches | O(n) | O(1) for counter, aside from overflow guards |

The Java demo calls `enumerateAll(4).size()` to count, so it **still stores all solutions**; it is not a memory-optimal count-only version. To count without storing, increment a counter at each valid leaf and **continue searching**, instead of appending snapshots to a list.

**Output cost:** merely storing or printing S length-n solutions requires at least \(\Omega(nS)\) data operations. Hence a correct enumeration algorithm **cannot promise runtime independent of output solution count**.

**No guarantee find-first is always fast:** for n=2 or n=3, no solution exists so find-first must explore the entire unpruned tree, much like enumerate-all. If the first solution lies very late in DFS order, early-stop savings are also small.

**Depth:** both modes descend at most n rows, so recursion stack is O(n), and column/diagonal arrays are O(n). The code caps `n≤12` mainly because enumerating/storing all solutions can take huge time and RAM as n grows.

## 10. "First" Depends on Traversal Order; Not Synonymous with Optimal

Trying columns ascending makes `findFirst(4)` return `[1,3,0,2]`. Trying columns descending would make the first solution `[2,0,3,1]`. Both satisfy N-Queens.

Which comes first is determined by:
- The order variables/states are processed.
- The order values are tried at each step.
- Checking and pruning rules.
- How equal choices are handled when duplicates exist.

In N-Queens, fixing ascending rows and ascending columns happens to make the first solution the **lexicographically smallest column array** among valid solutions, because DFS visits prefixes in lexicographical order. Yet that is a property of this **specific deterministic traversal order**, not a general guarantee of every backtracking strategy.

If an optimization problem asks for **minimum cost** or **maximum value**, stopping at the first valid solution is usually wrong:
- Find-first proves only **existence** of one solution.
- Finding an optimal solution must examine every candidate able to beat it, or use **proven lower/upper bounds** showing remaining branches cannot improve the current solution.
- In **branch and bound**, branches can be pruned by safe bounds, yet stopping must still guarantee optimality, not merely "already have a solution".

One valid exception: if exploring in **proven non-decreasing cost order**, or special constraints guarantee the first solution is optimal, stopping is valid; prove this rather than inferring it from plain DFS.

## 11. Safe Pruning in Both Modes

Pruning means eliminating a branch before reaching leaves because we know it **cannot produce a required solution**.

In N-Queens, trying an occupied column or diagonal means every completion starting from that choice conflicts, so the branch can be skipped. This pruning is **valid for both find-first and enumerate-all**.

However, "already found one solution" justifies skipping **all remaining branches** only in find-first or exists modes. In enumerate-all, those remaining branches may hold other solutions; skipping them breaks completeness.

### Pruning for Optimization Problems

When minimizing cost with current best `best`, prune a branch only with a lower bound `lowerBound` over **all solutions producible from that branch**, using `lowerBound≥best` when needing only one optimal solution. If needing **all co-optimal solutions**, pruning at `lowerBound==best` can drop tied optimal solutions, so the pruning rule must adjust.

This shows that over the same search tree, **output requirements determine valid pruning conditions**. Finding one solution, finding all solutions, finding one optimal solution, and finding all optimal solutions are four distinct contracts.

### Stopping After K Solutions Is Another Mode

"Take at most K solutions" (find K) can stop after recording K solutions, yet it **is not enumerate-all** if unexplored solutions remain. To report accurately, the API should return both:
- Solutions collected.
- Termination status (exhausted vs. stopped by K/cancel).

Returning only a length-K list leaves the caller unable to tell whether the full solution set has only K items or the algorithm **stopped early**.

## 12. Storing Results: Memory, Streaming, and Counting

**Enumerate-all into a List** is convenient for learning and testing, yet costs `O(nS)` memory for S length-n solutions. For large datasets, consider:
- **Callback/Consumer:** at each valid leaf, pass a snapshot to the consumer; avoid holding all solutions in RAM.
- **Stateful iterator/generator:** pull solutions one at a time, requiring suspension and resumption of DFS state.
- **Count solutions:** increment a counter at each leaf without storing `path`; still must explore solvable branches.
- **Limit K solutions:** intentionally stop after K, explicitly reporting a **partial** list.
- **Cancellation:** check a cancel flag at safe points and return cancelled status; **never claim exhaustive enumeration**.

Both callbacks and streaming must still define a **stop policy**. For example, a callback may return `boolean shouldStop`, propagating `true` through all DFS levels as in the Java example. Never let a callback retain a reference to a mutating `path` unless copying rules are explicitly specified.

If only needing "does a solution exist?", building the entire list just to check `isEmpty()` is wasteful. Use find-first/exists to stop as soon as the answer is known.

## 13. Common Mistakes

1. **Confusing `return` at a leaf with stopping the entire DFS.** `return` ends only the current call; ancestors continue other branches.
2. **Forgetting to propagate `true` up through every parent** in find-first, causing the algorithm to still enumerate the whole tree.
3. **Using `break` to stop globally:** `break` normally exits only the **innermost loop**, not all recursion levels.
4. **Returning `false` immediately when one child branch fails:** concluding "no solution" too soon and skipping sibling branches.
5. **Stopping after the first solution when enumerate-all is required:** missing remaining solutions.
6. **Continuing search when only one solution is needed**, wasting unnecessary time and memory.
7. **Treating the first solution as optimal** without proving traversal order or optimality bounds.
8. **Storing a reference to a mutating `path`** instead of a snapshot, causing saved solutions to change after undo.
9. **Failing to fully undo flags/`path`** when branches return `true` or `false`, polluting state across branches or calls.
10. **Using an empty list for both no-solution and empty-solution.** Use `Optional` or a separate status flag.
11. **Storing results in an un-reset global list** across runs, mixing previous query solutions into later ones.
12. **Counting solutions by stopping at the first solution:** only tells at least one exists, not the total count.
13. **Enumerating with cap K while reporting it as complete:** must explicitly state truncation by limit.
14. **Pruning on unproven assumptions:** can drop valid solutions, breaking enumerate-all completeness.
15. **Leaving traversal order unspecified** while hardcoding tests for one specific first solution, making results brittle if choice order changes.
16. **Failing to define what counts as distinct solutions:** symmetric N-Queens placements may be distinct or equivalent depending on the spec.
17. **Assuming enumerate-all is polynomial:** solution count can be huge; output cost cannot be ignored.
18. **Claiming unsolvability after exploring only part of the tree** due to timeout, cancel, or step limits; distinguish "not found yet" from "proven absent".
19. **Reusing `State` after an early stop without undoing:** causes bugs on subsequent runs.
20. **Assuming every empty base case fails:** many combinatorial problems have **one valid empty solution** when input or target is empty.

## 14. Testing Both Search Semantics

Do not test only a single output value; verify **validity, completeness, and stopping behavior**.

| Input n | Find-first | Enumerate-all | Interpretation |
|---|---|---|---|
| 0 | `Optional` containing `[]` | `[[]]` | One empty solution by convention |
| 1 | `[0]` | `[[0]]` | One solution |
| 2 | None | `[]` | Unsolvable |
| 3 | None | `[]` | Unsolvable |
| 4 | `[1,3,0,2]` in ascending column order | Two solutions | Distinguishes early stop from full enumeration |

### Validating an N-Queens Solution

For length-n `queenCol`:
1. Every column `c` lies in `0..n−1`.
2. No two distinct rows pick the same column.
3. No two rows `r1,r2` satisfy \(|r_1-r_2|=|queenCol[r_1]-queenCol[r_2]|\).
4. Every row is assigned exactly one column.

For enumerate-all, also check no two `queenCol` arrays are identical. For small n, brute-force all column permutations, filter diagonals, and compare the solution set against backtracking.

### Testing Early Termination

Add a visited-node counter in test builds (not required in main code):
- At `n=4`, find-first must stop after seeing `[1,3,0,2]`, without generating the second solution.
- Enumerate-all must contain both solutions.
- At `n=2`, since unsolvable, find-first must not return `true` merely from visiting an incomplete state.
- Repeated calls must yield independent results unaffected by prior state.
- `shouldStop` halts search only if **every level** checks and propagates it.

**Unsolvable vs. incomplete search:** if cancelled by user or hitting a limit, never return `Optional.empty` as if unsolvability were proven. In real systems, return an explicit status like `FOUND`, `EXHAUSTED`, `CANCELLED`, or `LIMIT_REACHED`.

## 15. Which API to Choose in Real Projects?

**Find-first / exists** fits when:
- Checking whether a valid schedule or configuration exists.
- Needing a witness to prove constraint feasibility.
- Any valid solution suffices to continue processing.
- Prioritizing lower average runtime by stopping early on success.

**Enumerate-all** fits when:
- Displaying all valid layouts/configurations.
- Analyzing all possibilities to inform downstream decisions.
- Counting, gathering statistics, or inspecting the full solution space.
- Confirming **zero omissions** in exhaustive small-scale verification.

**Find-optimal** is a separate goal: requires an objective function and an optimality proof strategy. Finding an early solution only gives an **initial feasible incumbent**, not yet the best solution.

Before writing DFS, clarify the contract: **one solution, all solutions, solution count, one optimal solution, all optimal solutions, or at most K solutions?** That decision shapes return types, stopping conditions, pruning, and memory management.

## 16. Self-Check Exercises

**Question 1.** In `dfsAll`, does encountering one solution and executing `return` halt the entire search tree?

**Answer:** No. `return` ends only the leaf call; ancestor levels still have loops and continue exploring sibling branches.

**Question 2.** In `dfsFirst`, after a child call returns `true`, what must the parent call do?

**Answer:** Undo the parent's own choice to keep state consistent if needed, then **propagate `true` upward** without trying other choices.

**Question 3.** Why doesn't a child returning `false` mean the whole problem has no solution?

**Answer:** It only proves the **current child branch** produces no solution. Sibling branches may still succeed; only when the root exhausts all branches without finding a solution can unsolvability be concluded.

**Question 4.** How many positional solutions does 4-Queens have?

**Answer:** Two: `[1,3,0,2]` and `[2,0,3,1]`. Trying columns ascending finds `[1,3,0,2]` first.

**Question 5.** Why does `n=0` in the example return `Optional[[]]` instead of `Optional.empty`?

**Answer:** By convention, placing **zero queens on an empty board** is a valid solution. `Optional[[]]` means **an empty solution exists**; `Optional.empty` means **no solution exists**.

**Question 6.** After finding a good solution, can we stop immediately when asked for the minimum-cost solution?

**Answer:** No, unless proven optimal—for example via bounds on unexplored branches or a special traversal order.

**Question 7.** Does enumerating all yet returning only the first 10 solutions match the enumerate-all specification?

**Answer:** Not if more solutions exist. That is a K-limited mode; report that results were truncated at K.

**Question 8.** Why does the Java code always snapshot `queenCol` before undoing?

**Answer:** Because `queenCol` is shared state reset during backtracking. Snapshotting freezes the found solution so other branches cannot mutate it.

**Question 9.** Can count-all save memory compared to enumerate-all?

**Answer:** Yes: increment a counter at each leaf instead of storing a solution list. However, obtaining an **exact count** still requires visiting all potentially solvable branches or using equivalent mathematical/DP counting.

**Question 10.** When does `false` returned by a shared search engine **not** mean "no solution"?

**Answer:** When the boolean means **`shouldStop`**. In enumerate-all mode, the function may have recorded many solutions while still returning `false` to allow continued search.

**Key Takeaway:** Backtracking's explore/undo mechanics may look identical in both modes, yet **stopping conditions differ**. Find-first propagates a success stop signal through all levels and halts upon seeing one solution; enumerate-all records each solution and continues traversing. Always keep **one valid solution**, **all solutions**, **no solution**, **empty solution**, and **incomplete search** cleanly separated as distinct semantic states.
