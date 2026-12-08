# Generating Choices, Validating Constraints, and Undoing State

**Backtracking** is a search technique that builds a solution step by step, **generates choices**, **validates the legality** of each choice, and tries going deeper; when a branch finishes or is rejected, the algorithm **undoes all state changes** before examining the next branch. By checking partial solutions, backtracking can discard entire subtrees guaranteed to contain no valid solution, instead of waiting until a complete configuration is built before checking.

The central idea is **Choose → Check → Explore → Undo**, or often more efficiently **Check → Choose → Explore → Undo** when validity can be checked before mutating data.

Typical problems: generating combinations/permutations, N-Queens, Sudoku, subset selection under constraints, simple paths, resource allocation, and combinatorial optimization. Although scenarios differ, every correct implementation answers: **what prefix are we at; what are the next choices; what condition permits pruning a branch; which variables are mutated; and how to restore the exact parent state**.

This lesson uses two complete Java 17+ examples: **N-Queens** (column and diagonal constraints) and **permutations with duplicate values** (generating choices with `used[]`, eliminating duplicate results, undoing lists). The correctness proofs and complexity analysis apply to backtracking problems in general.

## 1. Search Trees and Decision Prefixes

A solution consists of d consecutive choices \((x_0,x_1,\ldots,x_{d-1})\). Each **node** of the search tree represents a decided prefix, and each **edge** represents picking one more option. Leaf nodes may be complete solutions, dead-end states, or pruned states.

Example of generating binary strings of length 3:

~~~text
                 []
               /    \
             [0]    [1]
            /  \    /  \
          00   01  10   11
         / \   / \ / \  / \
        000 001 010 011 100 101 110 111
~~~

Without constraints, there are \(2^3=8\) strings. If requiring **no two consecutive 1s**, the `11` branch already violates the rule and both `110` and `111` can be discarded immediately. This is **prefix pruning** (*pruning*).

Backtracking may still visit a huge number of nodes: some problems have few constraints and the number of solutions grows as \(2^n\), \(n!\), or other combinatorial functions. **Recursion does not create optimality by itself**; the benefit comes from systematic traversal, stopping invalid branches early, and reusing auxiliary data when mutating and undoing.

## 2. State Components and Invariant Contract

State must store enough information to continue and validate:

| State part | Role | Example |
|---|---|---|
| Chosen prefix | Know the partial solution | `current=[B,A]` |
| Depth / position | Know the next decision | Row `row` in N-Queens |
| Validity info | Fast candidate check | `used[]`, columns/diagonals |
| Aggregate data | Optimization or bounds | Total score, remaining budget |
| Results | Store/count qualifying solutions | List of result copies |

A useful **invariant** is:

> Before calling `backtrack(depth)`, mutable state reflects **exactly the depth current decisions**. When the call returns normally, the state received back by the caller must be **identical to before the call**, carrying no decisions from any child branch.

For example, when generating permutations of `[A,B,C]`, when `current=[B,A]`, `used` must mark exactly the positions of B and A; if an extra flag remains true after undo, subsequent branches will be wrongly rejected.

**Depth is the number of decisions**, not necessarily equal to the number of true variables in a general application. The exact relationship must be stated per model: for permutations, `current.size()==depth` and the number of `used` flags equals depth; for N-Queens, the number of queens on the board equals the next row index.

## 3. General Solution Template

~~~text
backtrack(state):
    if state is complete:
        if final condition is satisfied:
            record result
        return

    for choice in generateChoices(state):
        if not isValid(state, choice):
            continue

        apply(state, choice)
        backtrack(state)
        undo(state, choice)
~~~

**GenerateChoices:** must cover all possibilities that can appear in a valid solution. For example, at row r of N-Queens, try every column from 0 to n-1. For permutations, try all unused source indices.

**isValid:** reject a choice only when there is a reason proving that branch cannot contain a required solution. Placing another queen in the same column is definitely invalid; conversely, a temporary score that is not yet large enough **is not necessarily** a reason to reject a branch while opportunities to score remain in later steps.

**apply:** modify all structures associated with the choice — e.g., append to `current`, set visited flags, update sums. If modifying multiple variables, retain enough prior values to undo.

**undo:** is the inverse of apply **on the parent state**, typically executed in reverse order of addition. It must accurately restore flags, counters, arrays, stacks, and auxiliary structures; partial undo is unacceptable.

### Checking Before vs. After Applying

If validity is determined from the old state and the new choice, one should **check before applying**. Branches skipped via `continue` do not need undo.

If validity can only be checked after modifying state:

~~~text
apply(choice)
if partialStateValid():
    backtrack()
undo(choice)              // always runs, even when valid = false
~~~

Strictly avoid `continue` after a failed check while bypassing `undo`. If child functions/callbacks can throw exceptions and the contract requires restoring state, protect the operation with:

~~~java
applyChoice();
try {
    explore();
} finally {
    undoChoice();
}
~~~

`finally` cannot fix a broken undo definition, but ensures the call still restores state when an exception exits `explore`.

## 4. N-Queens Example: Generating Choices and Fast Checking

**N-Queens** problem: place n queens on an n×n board such that no two queens share the same row, column, or diagonal.

Choose **exactly one queen per row**, in row order `row=0,1,...,n-1`. When processing row r, try each column c. Because each step chooses an unprocessed row, the **no-duplicate-row** condition is guaranteed by the model, requiring no rescan.

Two cells \((r_1,c_1)\) and \((r_2,c_2)\) share a diagonal when:

\[
r_1-c_1=r_2-c_2
\quad\text{or}\quad
r_1+c_1=r_2+c_2.
\]

Use three boolean arrays:

~~~text
columnUsed[c]
downUsed[row-col+n-1]
upUsed[row+col]
~~~

For n≥1, diagonal indices range from 0 to 2n-2; both diagonal arrays have length `2*n-1`.

A choice `(row,col)` is **valid** when all three corresponding flags are false. Checking takes **O(1)**.

### Choose–Check–Undo Sequence

~~~text
for col = 0 .. n-1:
    down = row - col + n - 1
    up = row + col

    if columnUsed[col] or downUsed[down] or upUsed[up]:
        continue

    queenAtRow[row] = col
    columnUsed[col] = true
    downUsed[down] = true
    upUsed[up] = true

    placeQueen(row+1)

    columnUsed[col] = false
    downUsed[down] = false
    upUsed[up] = false
    queenAtRow[row] = -1
~~~

**Key point:** clearing the three flags at the end is not "clearing all flags". It restores **the exact flags just turned on** for the queen on the current row. When the choice was valid, each of those flags was previously false, so setting them back to false is correct. Queens on earlier rows retain their flag entries.

### Tracing n=4

When trying column 1 first, we can follow the branch:

~~~text
Row 0: choose column 1
Row 1: choose column 3
Row 2: choose column 0
Row 3: choose column 2
=> Solution [1,3,0,2]
~~~

Corresponding board:

~~~text
. Q . .
. . . Q
Q . . .
. . Q .
~~~

After saving the solution, the algorithm **undoes the queen on row 3**, tries other columns; once choices are exhausted, it undoes row 2, returns to row 1 and then row 0. No branch alters the starting state of its sibling branches.

For n=4, there are exactly **two solutions** (without merging symmetric reflections):

~~~text
[1, 3, 0, 2]
[2, 0, 3, 1]
~~~

In the form `queenAtRow[r]=c`, the r-th element is the **column of the queen in row r**, both 0-indexed. N=2 and N=3 have no solutions; N=1 has exactly one solution. N=8 has **92** solutions when distinguishing every board placement.

## 5. Invariant and Correctness Proof for N-Queens

Before the call processing row r:

1. There are **exactly r queens** in rows \([0,r)\).
2. The placed queens **do not conflict**.
3. `columnUsed` and the two diagonal arrays represent **exactly** the columns/diagonals of the r queens.
4. Entries `queenAtRow[r..n-1]` remain unassigned (using -1 for easy verification).

**Base case:** r=0, no queens yet, all flags false, position array all -1; invariant holds.

**Inductive step:** if `(r,c)` has an already occupied column or diagonal, placing that queen violates the requirement so pruning the branch is safe. Otherwise, apply adds one non-conflicting queen and updates flags, producing a valid state at r+1.

When the child call returns, undo restores the three flags and the position of the just-placed queen, so the state is once again valid for the original r queens.

**Soundness of results:** solutions are recorded only when r=n, and every step preserves non-conflict ⇒ every output result is valid.

**Completeness:** any solution has exactly one column per row. The algorithm tries every column; the columns of a valid solution can never be rejected for conflicting with its own prefix. Thus every solution has a path in the search tree.

**No duplicates:** each sequence of columns by row uniquely determines one path, and is recorded once at the leaf. The algorithm does not treat symmetric images as the same solution unless the problem adds a normalization step.

## 6. Permutation Example: Position-Based Candidates and Deduplication

Given a list of values `[A,A,B]`, if each **position** is treated as a distinct element, there are 3! = 6 permutations of positions. However, if only distinct **value** sequences are needed, the answer consists of:

~~~text
[A, A, B]
[A, B, A]
[B, A, A]
~~~

Procedure:

1. Sort values so equal copies sit adjacent to each other.
2. Use `used[i]` to mark whether **source position i** has been chosen into the prefix.
3. Generate unused candidate i.
4. Skip a candidate having the same value as the previous copy **if the previous copy has not been used in the prefix**:

~~~text
if i > 0 and values[i] == values[i-1] and not used[i-1]:
    skip
~~~

5. Mark `used[i]=true`, append `values[i]` to `current`, recurse, then `current.remove(last)` and `used[i]=false`.

**Why is `!used[i-1]` required?** If two equal copies are both unused, choosing the later copy at this depth creates a branch equivalent to choosing the earlier copy; one branch can be skipped to avoid duplicate results. However, if the earlier copy is already in the prefix, the later copy **must be allowed**, otherwise `[A,A,B]` could never be generated.

One cannot simply skip every element equal to the preceding adjacent element, as that would **lose solutions requiring multiple copies**. The deduplication rule depends on having **sorted values** and tying `used` to **index**, not just value.

### Result Snapshots

When `current=[A,B,A]` reaches length 3, a **copy** must be saved:

~~~java
solutions.add(List.copyOf(current));
~~~

If using `solutions.add(current)` where `current` is a mutable `ArrayList` reused across all branches, entries in `solutions` would point to the same object. After many undos, earlier results get mutated or become empty lists. Copying is part of correctness when an algorithm **enumerates** solutions.

## 7. Java 17+: A Runnable Program

The example below implements both **N-Queens** and **unique-value permutations**. Candidates are traversed in increasing order and permutation input is sorted, so stdout is deterministic.

In the example, `nQueens` restricts `1<=n<=12` to avoid intentionally enumerating an enormous number of results; this is a **practical demo limit**, not a theorem about N-Queens.

Save file **BacktrackingChoicesDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public class BacktrackingChoicesDemo {
    static List<int[]> nQueens(int n) {
        if (n < 1 || n > 12) {
            throw new IllegalArgumentException("n must be in [1,12]");
        }

        int[] queenAtRow = new int[n];
        Arrays.fill(queenAtRow, -1);
        boolean[] columns = new boolean[n];
        boolean[] down = new boolean[2 * n - 1];
        boolean[] up = new boolean[2 * n - 1];

        List<int[]> solutions = new ArrayList<>();
        placeQueen(0, queenAtRow, columns, down, up, solutions);
        return solutions;
    }

    private static void placeQueen(
        int row, int[] queenAtRow, boolean[] columns,
        boolean[] down, boolean[] up, List<int[]> solutions
    ) {
        int n = queenAtRow.length;
        if (row == n) {
            // Snapshot instead of storing a mutable array reference.
            solutions.add(queenAtRow.clone());
            return;
        }

        for (int col = 0; col < n; col++) {
            int d = row - col + n - 1;
            int u = row + col;

            // Check before mutating anything.
            if (columns[col] || down[d] || up[u]) {
                continue;
            }

            // Choose
            queenAtRow[row] = col;
            columns[col] = true;
            down[d] = true;
            up[u] = true;

            // Explore
            placeQueen(row + 1, queenAtRow, columns, down, up, solutions);

            // Undo every change made by this choice.
            columns[col] = false;
            down[d] = false;
            up[u] = false;
            queenAtRow[row] = -1;
        }
    }

    static List<List<String>> uniquePermutations(List<String> input) {
        Objects.requireNonNull(input, "input");
        List<String> values = new ArrayList<>(input);
        for (String value : values) {
            Objects.requireNonNull(value, "element");
        }
        Collections.sort(values);

        List<List<String>> solutions = new ArrayList<>();
        permute(values, new boolean[values.size()],
            new ArrayList<>(), solutions);
        return solutions;
    }

    private static void permute(
        List<String> values, boolean[] used,
        List<String> current, List<List<String>> solutions
    ) {
        if (current.size() == values.size()) {
            solutions.add(List.copyOf(current));
            return;
        }

        for (int i = 0; i < values.size(); i++) {
            if (used[i]) {
                continue;
            }
            if (i > 0 && values.get(i).equals(values.get(i - 1))
                    && !used[i - 1]) {
                continue;
            }

            // Choose
            used[i] = true;
            current.add(values.get(i));

            // Explore
            permute(values, used, current, solutions);

            // Undo
            current.remove(current.size() - 1);
            used[i] = false;
        }
    }

    public static void main(String[] args) {
        List<int[]> boards = nQueens(4);
        System.out.println("NQueens(4): " + boards.size());
        for (int i = 0; i < boards.size(); i++) {
            System.out.println("Board " + (i + 1) + ": "
                + Arrays.toString(boards.get(i)));
        }
        System.out.println("NQueens(2): " + nQueens(2).size());
        System.out.println("NQueens(8): " + nQueens(8).size());
        System.out.println("Unique permutations: "
            + uniquePermutations(List.of("A", "A", "B")));
        System.out.println("Empty permutation count: "
            + uniquePermutations(List.of()).size());
    }
}
~~~

Compile and run with **JDK 17 or later**:

~~~bash
javac BacktrackingChoicesDemo.java
java BacktrackingChoicesDemo
~~~

**Exact stdout:**

~~~text
NQueens(4): 2
Board 1: [1, 3, 0, 2]
Board 2: [2, 0, 3, 1]
NQueens(2): 0
NQueens(8): 92
Unique permutations: [[A, A, B], [A, B, A], [B, A, A]]
Empty permutation count: 1
~~~

**Code explanation:**

- `queenAtRow[row]=col` stores the queen position per row; arrays `columns/down/up` provide **O(1) checks** before placing a queen.
- Flags are turned on before recursion and turned off immediately after recursion. In a valid state, no previous queen occupies the same flag, so resetting to false on undo does not corrupt other queens' state.
- `queenAtRow.clone()` ensures saved solutions are independent of future array mutations.
- Each top-level call creates fresh flag and result arrays, so sequential calls for n=4, n=2, n=8 **have no state leakage**.
- In `uniquePermutations`, `Collections.sort` combined with `!used[i-1]` skips symmetric branches caused by duplicate value copies, while still allowing all copies to be used to form a complete permutation.
- For an empty list input, `current.size()==values.size()==0` holds immediately at the root. By mathematical convention there is **one empty permutation**, so the result list has size 1. N-Queens n=0 is rejected under the example's policy.
- The permutation function rejects `null` for the list and elements so comparison/snapshot operations have a clear contract; `nQueens` rejects n outside the illustrative bounds.
- Temporary arrays and lists are local to each top-level call, using no global mutable state; this makes testing multiple separate cases easy to verify.

## 8. Pruning Must Never Lose Solutions

**Valid pruning** must discard a prefix for which **no extension exists** that satisfies the problem. Common categories include:

### 8.1. Irrecoverable Constraint Violations

N-Queens: two queens in the same column or diagonal will remain in conflict, since later steps do not move earlier queens. Permutations: choosing a source position twice is invalid and cannot be "fixed by choosing more".

These are constraints that **cannot be recovered merely by extending the prefix** (*monotone invalidity*), well-suited to backtracking.

### 8.2. Insufficient Resources to Complete

For example, needing to pick exactly k elements while fewer than the needed number of candidates remain unexamined: completion is impossible. The branch can be discarded without losing solutions.

For step-bounded path problems, if all steps are exhausted without reaching the goal, the branch can also end; however, carefully distinguish **exactly K steps** from **at most K steps**.

### 8.3. Bounds for Optimization Objectives

If **maximizing** and already having a best score `best`, compute a **valid upper bound** `upperBound(state)` for all solutions extendable from the current state. When:

\[
upperBound(state)\le best,
\]

the branch cannot improve the best value and can be discarded **if only one optimal solution or one optimal value is needed**. If the problem requires **enumerating all solutions tied for the optimal value**, pruning on equality may lose solutions that must be listed.

In **minimization**, use a lower bound `lowerBound(state)` and discard the branch when it cannot beat the current solution.

### Counterexample: Sums with Negative Numbers

Suppose finding an exact sum `target=5`, having chosen 8 with -3 remaining. If pruning when `sum>target`, we lose the solution `8+(-3)=5`.

Therefore, the condition "sum exceeds target then prune" is safe only if all elements that may still be added are **non-negative** and no other decrease/cancellation is possible. **Never turn a heuristic into a sound pruning rule** without a proof.

## 9. In-Place Undo, State Copying, and Change Logs

There are three common ways to organize state.

**In-place mutation then undo:** use a single `current` and a single `used[]` and modify directly. Working memory overhead is small, but requires complete update/undo pairs. This is the approach in the Java program.

**Copy per branch:** create `childState=copy(parentState)`, apply the choice to the copy, and recurse. Parent state is unmodified so no undo is needed, but copying can be expensive when the search tree is large.

**Change log (trail):** if a choice modifies many variables that cannot be undone simply by assigning a default value, record `(location, oldValue)` for each change and restore in **reverse order**. This is safe for structures with complex constraint propagation.

If a quantity is a **value parameter** such as `depth`, `remaining`, or `sum`, one can pass `recurse(depth+1,remaining-cost,sum+gain)` and need no separate undo for those primitive parameters. However, **mutable arrays or objects** passed by reference in Java are still shared across calls; Java does not automatically copy arrays when passing them to functions.

### Undo and Reset Are Different

- **Undo:** restores exactly one choice when returning to the **parent in the search tree**.
- **Reset:** initializes the entire state for a **new solver run**.

A good algorithm uses undo at each level, while the top-level call creates a fresh initial state. Calling `Arrays.fill(used,false)` when returning from a deep level is usually **wrong**, because it erases valid choices made at ancestor levels.

## 10. Stopping Conditions and Saving Solutions

Once enough decisions have been built:

~~~text
if complete(state):
    if satisfiesFinalConstraints(state):
        saveSnapshot(state)
    return
~~~

Depending on the requirement:

- **Existence check:** stop at the first solution; must undo before returning if the contract preserves state.
- **Counting:** increment a counter at each valid leaf; watch for solution counts exceeding `long`.
- **Enumeration:** save a copy of the array/list; remember output cost can be huge.
- **Optimization:** update `best` and keep only the best solution or multiple tied solutions as required.

**Early-stop bug:**

~~~text
apply(choice)
if backtrack() finds solution:
    return true        // undo is skipped
undo(choice)
~~~

If the caller subsequently uses `state`, the function returns true while `used` flags may remain un-restored. Replace with:

~~~text
apply(choice)
found = backtrack()
undo(choice)
if found:
    return true
~~~

or use `finally` when restoration must also be guaranteed under exceptions.

## 11. Correctness Proof for the General Backtracking Template

**Soundness.** The base state is valid. Each step applies `choice` only when `isValid` holds, preserving the invariant. When recording at a leaf, the program has made all decisions and checked all final conditions ⇒ every emitted result is a valid solution.

**Completeness.** Take any valid solution. At each depth, that solution's corresponding decision must appear in `generateChoices`. Because the solution is valid, its prefixes cannot be eliminated by **sound** pruning. Hence the algorithm has a path producing that solution.

**No duplicates (when required).** If each solution has a unique choice sequence, results do not duplicate. When multiple positions carry the same value as in `[A,A,B]`, a canonical representative rule (sort + skip adjacent duplicate when the earlier copy is unused) is needed so every **value** sequence has only one generation path.

**Branch independence.** After recursion and undo, state returns exactly to the parent; sibling choices do not interfere with each other. Without this, soundness/completeness arguments can fail because check conditions operate on contaminated state.

These are four distinct criteria. A program can **emit only valid solutions yet miss some**, or **emit all yet record duplicates**, or **succeed initially yet fail on a second call** due to leftover state.

## 12. Complexity Analysis

Backtracking has no single fixed complexity. Consider:

\[
\text{Total time}
\approx
\sum_{\text{visited nodes}}
(\text{choices tried}\times\text{check cost})
+
\text{output recording cost}.
\]

**N-Queens:** row 0 has at most n columns, and subsequent rows cannot reuse used columns. Ignoring diagonal constraints, the number of prefixes at depth d is at most \(P(n,d)=n!/(n-d)!\). Total nodes are bounded by \(O(n!)\); the loop at each node tries up to n columns with O(1) checks. A simple upper bound is **O(n·n!)** time (including copying each length-n solution since solution count does not exceed n!). Working memory for flag arrays, columns, and stack is **O(n)**; storing S solutions requires an additional **O(nS)**.

**Permutations of n distinct elements:** there are n! results, each copy of length n, so merely outputting all of them requires \(\Omega(n\cdot n!)\). The algorithm scans n indices at each level giving an **O(n·n!)** bound, ignoring string comparison cost when comparisons are not O(1). Working memory is **O(n)** for `used`, `current`, and stack, excluding input copy/sort and output.

**Permutations with duplicate values:** if distinct values have counts \(c_1,c_2,\ldots,c_m\), the number of value permutations is \(n!/(c_1!c_2!\cdots c_m!)\). Symmetric pruning reduces output count, yet loop cost at each node must still be accounted for; do not cite a single time bound independent of tree structure and duplicate distribution.

**Output handling:** if all solutions are not needed, one can just count, find one solution, stream via callback, or keep the best option. This reduces result-storage memory, though not necessarily search difficulty.

## 13. Practical Testing Methodology

Small inputs should be checked against a simple **oracle**:

| Test case | Expected result |
|---|---|
| N-Queens n=1 | 1 solution `[0]` |
| N-Queens n=2,3 | 0 solutions |
| N-Queens n=4 | Exactly two arrays `[1,3,0,2]`, `[2,0,3,1]` |
| N-Queens n=8 | 92 solutions |
| Each N-Queens solution | No duplicate columns, no duplicate row–col difference/sum |
| Permutations `[A,B,C]` | 6 distinct sequences, each of length 3 |
| Permutations `[A,A,B]` | Exactly 3 distinct sequences |
| Permutations `[A,A,A]` | 1 sequence `[A,A,A]` |
| Empty permutation | 1 empty permutation by convention |
| Repeated calls | Results independent of previous calls |
| Pruned recursive path | Parent state unchanged |
| Saved output | Not mutated by undo in later branches |

Debug versions can add **assertions verifying state before and after each choice**: `current` size restored, true flag count matching depth, running sums restored to exact prior values. Try different candidate generation orders: the solution set must remain unchanged (if sorting/deduplication remains valid), changing only **output order**.

## 14. Common Mistakes

1. Generating too few choices, missing valid solutions.
2. Overly aggressive checks pruning branches that still have valid completions.
3. Checking after apply then executing `continue` before undo.
4. Turning on multiple flags and forgetting to turn one off during undo.
5. Resetting an entire flag array instead of undoing only the new choice, wiping parent decisions.
6. Storing a reference to `current` rather than a snapshot in the result list.
7. Confusing depth with chosen element count, leading to wrong stopping conditions.
8. Recording solutions at every prefix even though full n-element configurations are required.
9. Forbidding all duplicate elements, even copies that must appear in a permutation.
10. Not deduplicating when the problem requires distinct value sequences.
11. Applying adjacent-duplicate skipping without sorting the data.
12. Keying `used` by value rather than by position when values repeat.
13. Stopping early while skipping undo, leaking state to the caller.
14. Failing to reinitialize shared variables between solver runs.
15. Moving a check decidable only at completion into an invalid prefix rejection condition.
16. Analyzing only the O(1) check cost while ignoring exponential/factorial node counts.
17. Forgetting snapshot cost and memory needed to store all results.
18. Passing a Java array into a function assuming arrays are copied automatically.
19. Sharing mutable state across multiple threads without isolation.
20. Optimizing with heuristics without proving the pruning condition safe.

## 15. Design Process for a New Backtracking Solution

1. Define what decisions comprise **a complete solution**.
2. Choose **depth** and state the meaning of the prefix at that depth.
3. List **all candidate choices** for a node.
4. Distinguish **immediately detectable constraints** from constraints verifiable only upon completion.
5. Identify auxiliary data needed for **fast checks**.
6. Write **apply** and **undo** side by side, ensuring every mutation is restored.
7. Write the **stopping** condition, deciding whether snapshots are needed or just boolean/count.
8. Prove the **state invariant** at call entry and exit.
9. Prove **pruned branches truly cannot contain solutions**, or are skipped by symmetry under a unique representative.
10. Verify **completeness**: does every valid solution have a generation path?
11. Estimate node counts, check costs, stack, memory, and output size.
12. Test small inputs, duplicate values, unsolvable states, repeated calls, and early stops.

An invariant template should be written directly in design docs:

> "At `backtrack(d)`, `current` represents exactly d valid decisions and flags/sums accurately reflect that prefix. When the call returns, caller-owned mutable data is preserved."

## 16. Self-Check Exercises

**Exercise 1.** Generating permutations from `[1,2,3]`, currently `current=[2,1]`. What is the next choice, and what must undo do?

*Answer:* Choose **3**, then remove 3 from the end of the list and set `used` for position 3 back to false when backtracking.

**Exercise 2.** In N-Queens n=4, what are the two diagonal indices for cell (r=2,c=1)?

*Answer:* `down=2-1+4-1=4` and `up=2+1=3`. Besides the column-1 flag, both diagonal flags must be checked.

**Exercise 3.** If only removing the queen from `queenAtRow` without clearing `downUsed`, what bug can occur?

*Answer:* Later branches think the old diagonal is still occupied, **wrongly rejecting valid choices** and potentially missing solutions.

**Exercise 4.** Why must the permutation deduplication condition for `[A,A,B]` include `!used[i-1]`?

*Answer:* When the earlier copy is already used in the prefix, the later copy **must be selectable** to produce solutions containing both A's; skip the later copy only when the earlier copy is unused at the same decision level.

**Exercise 5.** Is it safe to use `solutions.add(current)` with a reused mutable list?

*Answer:* **No.** Must use a copy such as `List.copyOf(current)` or `new ArrayList<>(current)` to avoid undo mutating saved results.

**Exercise 6.** For finding an exact sum of 5, having chosen 8 with -3 remaining, can we prune solely because current sum exceeds 5?

*Answer:* **No**, because `8+(-3)=5`. A safe bound must be proven before pruning.

**Exercise 7.** How many solutions does N-Queens n=4 have without merging symmetries?

*Answer:* **2**: `[1,3,0,2]` and `[2,0,3,1]`.

**Exercise 8.** If only one solution is needed and we want early termination, what can go wrong with `apply; if recurse() return true; undo`?

*Answer:* A branch returning true **skips undo**, leaving modified state behind. Capture the recursive result, undo, and then return, or use `finally` depending on the contract.

**Exercise 9.** Why does N-Queens have O(1) column checks yet the overall algorithm can still be very expensive?

*Answer:* O(1) is only **a single check**; the number of candidate prefixes can grow factorially. Pruning reduces practical work but does not guarantee polynomial time.

**Exercise 10.** For an empty permutation input, how many permutations does the program return and why?

*Answer:* **One empty permutation**, by combinatorial convention; because the completion condition holds immediately at the root.

**Summary:** Backtracking solves problems using a **choice tree**: generate candidates completely, check constraints soundly, apply a choice, recurse, and **undo accurately to restore parent state**. Three foundational requirements are **never drop valid solutions**, **never record invalid solutions**, and **never let one branch dirty its sibling branches**. Snapshot when saving solutions; prove safety when optimizing with pruning.
