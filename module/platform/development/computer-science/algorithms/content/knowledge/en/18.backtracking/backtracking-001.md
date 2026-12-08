# Search Trees and Representing a Partial Solution

## 1. What is a Search Tree in Backtracking?

**Backtracking** is a technique for constructing a solution **one decision at a time**, trying valid choices, recursing deeper into a new state, and **undoing** to try another branch. This process is modeled as a **search tree**: each node represents a **partial solution** state under construction, and each edge represents a choice.

A complete solution does not necessarily appear at every node. Many nodes only describe a **partial solution**: for example, "already selected the first three elements in a combination problem", "already placed queens on the first two rows", or "already visited four vertices of a path".

Four most important components:

1. **State:** represents the committed decisions and the information needed to evaluate the next decision.
2. **Candidates:** the choices that can be tried from the current state.
3. **Constraints:** rules that immediately eliminate invalid choices or choices that cannot lead to an answer.
4. **Undo:** restoring the exact previous state before trying another candidate.

This tree is usually a **conceptual tree**. A program does not need to allocate an object for each node: a recursive call together with state variables and choose/undo operations is sufficient to traverse the tree depth-first.

For example, choosing a subset from a=[2,3] to reach sum 5. At each position there are two decisions: **take** or **skip**:

~~~text
                            index=0, sum=0, chosen=[]
                             /                   \
                           take 2               skip 2
                           /                       \
                  index=1, sum=2              index=1, sum=0
                    /       \                    /       \
                 take 3     skip 3            take 3     skip 3
                  /           \                  /           \
              sum=5         sum=2            sum=3         sum=0
              [0,1]          [0]               [1]           []
              VALID         invalid          invalid       invalid
~~~

The node with sum 5 contains **a complete solution**: taking the elements at indices 0 and 1. The other nodes do not satisfy the target. On large trees, instead of drawing all nodes, the program traverses using DFS and prunes unnecessary branches.

**Note:** backtracking is a strategy for **exploring a choice space with undo**, not every recursion is backtracking. A factorial function calling itself is not trying multiple candidates and does not need to restore state to examine sibling branches.

## 2. Reading a Search Tree: Root, Node, Edge, Level, and Leaf

The tree structure should be understood in the algorithmic sense:

| Component | Meaning | Subset take/skip example |
| --- | --- | --- |
| Root | No decisions made yet | index=0, chosen=[], sum=0 |
| Node | A partial solution configuration | Processed 2 elements, chose index [0] |
| Edge | A decision from the parent state | "Take element at index 2" |
| Depth | Number of decisions made | Depth i corresponds to having processed i elements |
| Branch | A direction of choice that can be tried | Take or skip |
| Leaf | No more decisions to try or early stop | i=n, or target already reached |
| Solution node | State accepted by the goal rule | sum=target |
| Pruned branch | No need to examine further | sum>target when all a[i]>0 |

A search tree is **not necessarily a binary tree**. For generating permutations, the first level has n elements to choose from, the next has n-1, then n-2; the tree has a varying branching factor. For the **N-Queens** problem, each row can try multiple columns, but conflicting columns do not spawn recursive branches.

**Maximum depth** is usually tied to the number of decisions. For taking/skipping n elements, the maximum depth is n. For placing one queen per row, the maximum depth is n. However, the **number of nodes** can grow very rapidly with depth even though the call stack is only O(n) deep.

### Counting Theoretical Nodes Before Pruning

If there are n independent binary decisions and every branch is expanded down to depth n:

~~~text
Nodes at depth i = 2^i
Leaves           = 2^n
Total nodes      = 1 + 2 + ... + 2^n = 2^(n+1)-1
~~~

If at level i there are at most n-i unused choices, the number of leaves for permuting n elements is n!, and the total number of nodes is bounded by the sum of permutations P(n,i). This is the **search space size**, not always the actual number of visited nodes: pruning can make the node count much smaller.

**A conceptual tree and a state graph are different:** two different decision paths can lead to the same set of summary values (for example, the same index and sum). In **counting or enumerating solutions**, they can still be **two distinct index selections**. Merging such states requires clearly understanding whether we want to find one solution, count solutions, or enumerate all of them.

## 3. What Does Representing a Partial Solution Require?

Good state design has two parts:

- **Path part:** the chosen decisions, usually an array/list path, visited[], or an array assigning each position.
- **Summary information:** values that support fast branch checking, such as the current sum, number of chosen elements, bitmask of used items, or conflict flags.

A good state must answer three questions:

1. **What has been decided?** For example, processed a[0..i), or placed queens on rows 0..r-1.
2. **Which next decisions are valid?** For example, unprocessed index i or columns without a queen.
3. **When is a solution accepted?** For example, sum=target, or all n queens have been placed.

### Subset Selection Pattern

Given an array a and a target, we can maintain:

~~~text
nextIndex   : next element to decide on
chosen      : list of chosen indices, in increasing order
currentSum  : sum of values at the indices in chosen
target      : target sum, immutable input of the problem
~~~

If a=[2,3,5,7], state (nextIndex=2, chosen=[0,1], currentSum=5) means the first two elements have been considered, both were chosen, and elements at indices 2,3 remain undecided. If target=10, we can still take a[2]=5. If target=5 and all remaining elements are **positive**, this state already forms a solution; no additional element can be added while keeping sum 5.

It is not necessary to recompute currentSum by summing all of chosen at every node. We can **incrementally maintain** currentSum when choosing, subtract when backtracking, or pass the new sum by value into the child call.

### Permutation Pattern

To build a permutation of n distinct elements:

~~~text
path       : indices chosen in order
used[i]    : true if index i has appeared in path
depth      : length of path
~~~

At each step choose an unused i, mark used[i]=true, append i to path; upon returning, remove i from path and set used[i]=false. Invariant: **each index appears at most once**. If using only path without checking used, the same element could be selected repeatedly, producing a sequence that is not a permutation.

### N-Queens Pattern

If placing one queen on each row of an n×n board:

~~~text
row           : next row to place a queen on
placement[r]  : column of the queen on row r, if placed
usedCol[c]    : whether column c already has a queen
usedDiagA[d]  : whether diagonal row-col+n-1 already has a queen
usedDiagB[d]  : whether diagonal row+col already has a queen
~~~

To decide whether to place at (row,col), simply check the three conflict arrays. There is no need to scan the entire board at each step. The invariant guarantees that all queens on already decided rows do not attack one another.

**Do not store unnecessary redundant state:** if sum can be computed from path but is accessed frequently, storing sum enables O(1) checks; if a variable is completely derived from another variable and does not reduce cost, omit it to avoid inconsistent state.

## 4. The Choose – Explore – Undo Cycle

A backtracking skeleton typically has this structure:

~~~text
search(state):
    if isCompleteAndValid(state):
        recordSolution(copyOfPath)
        return

    if cannotLeadToSolution(state):
        return

    for choice in candidates(state):
        if violatesLocalConstraints(choice, state):
            continue

        apply(choice, state)
        search(nextState)
        undo(choice, state)
~~~

**Choose (apply):** update the state such as pushing an element onto path, marking used, or increasing the sum.

**Explore (search):** handle subsequent decisions on the newly created state.

**Undo (undo):** reverse every modification made in apply so that when the for loop examines the next candidate, the state is restored exactly as it was before trying the previous branch.

**Recording solutions:** usually requires creating a **copy** of path at the moment the solution is valid. If only a reference to the same ArrayList is stored while add/remove continues, all saved solutions can mutate along with the shared state and end up empty or identical.

### Why is Undo Mandatory When Sharing State?

Suppose path starts as [0]. We try adding 1, call search for path=[0,1], and then return. If we **forget remove(1)**, the next branch adding 2 will see path=[0,1,2] instead of [0,2]. The search tree traversed no longer corresponds to the original problem: sibling branches contaminate each other with their decisions.

Similarly, if using used[] for permutations and forgetting to reset used[i]=false, a choice tried in an earlier branch will be treated as already used in all subsequent branches, losing valid solutions.

### Two Ways to Manage State

- **In-place mutation + undo:** memory-efficient, common in backtracking; e.g., ArrayList, boolean[] with flag resets.
- **Copy/immutable passing:** each child call receives a new state; low risk of leaking mutations across branches, but increases allocation and copying overhead.

They can be combined: pass **primitive values** such as index and sum as new parameters; only undo mutable structures such as path or used[]. That is the approach used in the Java example below.

**Core principle:** after a recursive call returns and undo completes, the parent must have the **same observable state** as immediately before apply, except for output collections intentionally recording solutions.

## 5. Stopping Conditions, Complete Solutions, and Dead-End States

There is no single universal base-case rule for all problems. We must distinguish:

1. **Complete solution:** constraints and goal conditions are satisfied; record the answer if enumerating.
2. **Exhausted choices without success:** all elements/rows/positions have been considered without reaching the goal; return without recording a solution.
3. **Provably infeasible branch:** prune before reaching the deepest leaf if there is a proof that no solution can exist under the branch.
4. **Search goal satisfied:** if only **one** solution is needed, the entire search can stop immediately upon finding it; if **all** solutions must be enumerated, do not stop at the first solution.

Example of subset selection with **positive values** and target≥0:

~~~text
if currentSum == target:
    record copy of chosen
    return

if nextIndex == n:
    return
~~~

Because all remaining elements are positive, after reaching target, adding any further element will cause the sum to exceed target. Thus we can record the solution and stop this branch here, even before processing all n positions.

However, if a contains **zeros**, that assumption no longer holds: upon reaching target one can still select an additional zero element without changing the sum, producing **a different index set**. If the goal is to count or enumerate **all index subsets**, stopping early at sum==target will miss solutions containing extra zeros. In that case, we must continue traversing, or combine the ways of the remaining zeros using a proven formula.

If a has **negative numbers**, a current sum already exceeding target can still decrease back to target later; we must not prune using the "sum>target" rule from the positive-only problem.

**Stopping conditions are part of the correctness proof**, not merely statements to prevent stack overflow.

## 6. Pruning: Sound Pruning vs. Unsound Pruning

**Pruning** is skipping a subtree when there is proof that **no valid solution** lies beneath it. Pruning reduces actual work, but is only **sound** if the pruning condition preserves all required solutions.

### Local Constraints

In N-Queens, if placing a queen in an occupied column or an already occupied diagonal, the resulting state cannot be a prefix of any valid solution. It can be rejected **immediately before the recursive call**, because already placed queens are not moved later in that branch.

In permutations, if used[i]=true, i cannot be chosen again. This is pruning by the "each element used at most once" constraint, completely safe.

### Lower/Upper Bounds on Sums

In the subset problem with **all positive values** and current sum:

- If sum>target, every added element only increases sum; prune.
- Let suffix[i] be the sum of the remaining elements a[i]...a[n-1]. If sum+suffix[i]<target, even taking **all** remaining elements is insufficient; prune.
- If sum==target, we can record the solution and stop as proven in the previous section.

~~~text
suffix[n] = 0
suffix[i] = suffix[i+1] + a[i]

if sum > target:                     prune
if sum + suffix[nextIndex] < target: prune
~~~

**Assumptions to state:** all a[i]>0; if negative numbers exist, both checks can be wrong. With zeros, the suffix bound can still be valid for reachability of target, but **stopping immediately upon reaching target** is wrong if counting all index subsets.

For an **optimization** problem, branch and bound can prune when the best upper bound of a subtree **does not exceed** the best known solution. However, the upper bound must hold for **all possible continuations**, never an intuitive guess.

### Fewer Branches Does Not Automatically Mean Correct

For example, n=4, a=[2,3,5,7], target=10. If a heuristic always tries "take smaller elements first" and **skips the branch that omits them**, we might find [2,3,5] but miss the solution [3,7]. A good heuristic may **prioritize branch ordering** to find a solution earlier; it **has no right to delete branches** without proving they are useless for the search goal.

If the problem asks for **one** solution, stopping after [2,3,5] may be valid. If the problem asks for **all** solutions, we must continue until every branch not safely eliminated has been examined.

## 7. DFS, Traversal Order, and Stack Structure

Backtracking typically uses **depth-first search (DFS)** on the decision tree. Upon entering a node, the program tries one candidate, explores that entire branch to completion, and returns to try the next candidate.

Example of taking/skipping n elements in **take-first, skip-second** order:

~~~text
dfs(i, sum, path):
    if solution:
        record path
        return
    if impossible:
        return

    path.add(i)           // Take element i.
    dfs(i+1, sum+a[i], path)
    path.removeLast()     // Undo.

    dfs(i+1, sum, path)   // Skip element i.
~~~

This is pseudocode. A Java ArrayList can use remove(path.size()-1) to remove the last element; the Java 17 program below uses that call.

**Traversal order determines the order in which solutions are found**, not necessarily which solutions are valid or optimal. With target=10, a=[2,3,5,7] and take-first, results are recorded in the order:

~~~text
[0,1,2]   -> values [2,3,5], sum 10
[1,3]     -> values [3,7], sum 10
~~~

If skipping first, solution order may reverse. If sorting elements differently, **printed indices and order** may also change; one must clearly specify whether original array indices or sorted array indices are returned.

### Stack and Memory

Each recursive call holds index, sum, return address, and local variables for that level. If maximum depth is n, the recursion stack is typically O(n); path has at most n elements. There is no need to allocate the entire 2^n-node tree.

If n is extremely large, deep recursion can cause **StackOverflowError** in Java; DFS can be simulated with an explicit stack of frames holding choice/backtracking state. However, the simulation must retain sufficient information about "which candidates have been tried", not merely a single index.

### Finding One Solution, Counting, or Enumerating

- **Find one solution:** can return boolean or a path and stop immediately upon seeing the first solution. One branch containing a solution satisfies the requirement.
- **Count solutions:** increment a counter when encountering a solution; memoization/DP over states can be used if the problem has overlapping states and does not require listing specific paths.
- **Enumerate all solutions:** copy path at each solution node; output cost depends on the number of solutions and can be huge.
- **Optimization:** maintain best and bounds, or use another technique if the search space is too large.

Choosing the right objective from the start determines stopping conditions and whether states may be merged.

## 8. Java 17 Example #1: Take/Skip Tree for Subsets by Target Sum

Problem: given an array of **positive** integers a and a target sum target≥0, list **all index subsets** summing to exactly target, using each element at most once.

For example, a=[2,3,5,7], target=10 has two solutions [0,1,2] and [1,3]. We choose **take-first, skip-second**, so the output order is deterministic according to the DFS tree.

The state is represented by:

- index: the first undecided element.
- sum: the sum of values at the chosen indices.
- chosen: list of chosen indices in increasing order.
- suffix[index]: sum of all remaining values to serve as an upper bound on reaching target.
- answers: collector for solution copies; it is **never undone**.

### Why Check a[i]>0?

This code uses both pruning conditions sum>target and sum+suffix[index]<target, and stops immediately when sum==target. For all three to be safe when **enumerating all index sets**, we constrain element values to be **strictly positive**. If the input contains 0 or negative numbers, the program **rejects** it; supporting them requires redesigning stopping/pruning conditions.

With a=[], target=0, there is exactly **one** index subset summing to 0: the empty set []. Therefore the list of all solutions is **[[]]**, not an empty list. With a=[], target>0, there is no solution, so the result is [].

In the standalone code in the next section, `subsetsByTarget` enforces this exact contract.

## 9. Java 17 Example #2: N-Queens Placement Tree

The N-Queens problem: place n queens on an n×n chessboard such that **no two queens share the same row, column, or diagonal**. Each solution is represented by a list of length n:

~~~text
placement[row] = column

n = 4
[1,3,0,2]  means:
    queen at (0,1)
    queen at (1,3)
    queen at (2,0)
    queen at (3,2)
~~~

Here both row and column indices start at 0. Instead of trying every square on the board, we choose **exactly one column per row**, so every partial solution automatically has no two queens in the same row.

Boolean arrays maintain conflict information:

~~~text
column[c]                   : queen in column c
diagDiff[row-col+n-1]       : queen on diagonal /
diagSum[row+col]            : queen on diagonal \
~~~

Diagonal direction names may vary across texts; what matters is that **two queens share a diagonal when they have the same row-col or the same row+col**. The index row-col+n-1 lies in [0,2n-2]; row+col does as well. Both diagonal arrays require length 2n-1.

At row `row`, try c from 0 to n-1. If all three flags are false:

1. Set placement[row]=c.
2. Mark column[c], diagDiff[d1], diagSum[d2] as true.
3. Recurse for row+1.
4. Upon returning, **clear the flags and reset placement[row]** to try another column.

If row==n, we have placed all n queens, and constraints have been maintained from the start, so it is a valid solution; copy placement and store it.

For n=4, there are exactly two solutions:

~~~text
[1,3,0,2]
[2,0,3,1]
~~~

For n=2 or n=3, there are no solutions. In the Java example, n is restricted to 1 through 12 to avoid accidentally allocating a huge list of solutions; this is an **illustrative limit**, not a mathematical limit of N-Queens.

## 10. Complete Java 17 Program: Two Types of Search Trees

The example below combines both the **binary take/skip** tree and the **multi-branch row-by-row queen placement** tree into a single Java file. The methods return lists of solutions rather than merely printing as they are found, making it easy to test and reuse results.

Save as **BacktrackingSearchTreeDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

public class BacktrackingSearchTreeDemo {

    // Enumerate INDEX SETS, with all a[i] > 0 and target >= 0.
    static List<List<Integer>> subsetsByTarget(int[] a, long target) {
        Objects.requireNonNull(a, "a");
        if (target < 0) {
            throw new IllegalArgumentException("target must be nonnegative");
        }
        for (int x : a) {
            if (x <= 0) {
                throw new IllegalArgumentException(
                        "all values must be positive");
            }
        }

        long[] suffix = new long[a.length + 1];
        for (int i = a.length - 1; i >= 0; i--) {
            suffix[i] = suffix[i + 1] + a[i];
        }

        List<List<Integer>> answers = new ArrayList<>();
        dfsSubset(0, 0L, target, a, suffix,
                new ArrayList<>(), answers);
        return List.copyOf(answers);
    }

    private static void dfsSubset(
            int index, long sum, long target,
            int[] a, long[] suffix,
            List<Integer> chosen, List<List<Integer>> answers) {

        // Safe because values can ONLY be positive.
        if (sum == target) {
            answers.add(List.copyOf(chosen));
            return;
        }
        if (index == a.length || sum > target
                || sum + suffix[index] < target) {
            return;
        }

        // Branch 1: take element at index.
        chosen.add(index);
        dfsSubset(index + 1, sum + a[index], target,
                a, suffix, chosen, answers);
        chosen.remove(chosen.size() - 1); // Undo.

        // Branch 2: skip element at index.
        dfsSubset(index + 1, sum, target,
                a, suffix, chosen, answers);
    }

    // Each result: column of the queen on each row.
    static List<List<Integer>> solveQueens(int n) {
        if (n < 1 || n > 12) {
            throw new IllegalArgumentException("n must be in [1,12]");
        }
        boolean[] usedColumn = new boolean[n];
        boolean[] usedDiagDiff = new boolean[2 * n - 1];
        boolean[] usedDiagSum = new boolean[2 * n - 1];
        int[] placement = new int[n];
        Arrays.fill(placement, -1);

        List<List<Integer>> answers = new ArrayList<>();
        dfsQueens(0, n, usedColumn, usedDiagDiff,
                usedDiagSum, placement, answers);
        return List.copyOf(answers);
    }

    private static void dfsQueens(
            int row, int n,
            boolean[] usedColumn, boolean[] usedDiagDiff,
            boolean[] usedDiagSum, int[] placement,
            List<List<Integer>> answers) {

        if (row == n) {
            List<Integer> solution = new ArrayList<>(n);
            for (int col : placement) {
                solution.add(col);
            }
            answers.add(List.copyOf(solution));
            return;
        }

        for (int col = 0; col < n; col++) {
            int d1 = row - col + n - 1;
            int d2 = row + col;
            if (usedColumn[col] || usedDiagDiff[d1]
                    || usedDiagSum[d2]) {
                continue;
            }

            // Choose.
            placement[row] = col;
            usedColumn[col] = true;
            usedDiagDiff[d1] = true;
            usedDiagSum[d2] = true;

            // Explore.
            dfsQueens(row + 1, n, usedColumn, usedDiagDiff,
                    usedDiagSum, placement, answers);

            // Fully undo to try the next column.
            usedColumn[col] = false;
            usedDiagDiff[d1] = false;
            usedDiagSum[d2] = false;
            placement[row] = -1;
        }
    }

    public static void main(String[] args) {
        int[] values = {2, 3, 5, 7};

        System.out.println("subsets target 10 = " +
                subsetsByTarget(values, 10));
        System.out.println("subsets target 1 = " +
                subsetsByTarget(values, 1));
        System.out.println("empty target zero = " +
                subsetsByTarget(new int[0], 0));

        System.out.println("queens n=4 = " + solveQueens(4));
        System.out.println("queens n=2 = " + solveQueens(2));

        try {
            subsetsByTarget(new int[]{2, 0}, 2);
        } catch (IllegalArgumentException ex) {
            System.out.println("invalid subset input: " + ex.getMessage());
        }
    }
}
~~~

Compile and run with **JDK 17 or later**:

~~~bash
javac BacktrackingSearchTreeDemo.java
java BacktrackingSearchTreeDemo
~~~

**Exact stdout:**

~~~text
subsets target 10 = [[0, 1, 2], [1, 3]]
subsets target 1 = []
empty target zero = [[]]
queens n=4 = [[1, 3, 0, 2], [2, 0, 3, 1]]
queens n=2 = []
invalid subset input: all values must be positive
~~~

### Explaining the Subset Code

**subsetsByTarget:** verifies the array is non-null, target≥0, and all values are positive. It builds suffix from right to left using long so summing multiple ints does not overflow int. For any valid int[] array, the sum of positive ints does not exceed long limits. The function neither sorts nor mutates the input, so indices in the result are the original indices.

**dfsSubset:** first checks whether target has been reached. Because remaining values are all positive, if target is reached it records an **immutable copy of chosen** and returns; there is no need to add further elements. If elements are exhausted, sum exceeds target, or sum+suffix[index]<target, the branch cannot produce a solution.

When considering an index, the take branch appends index to chosen, recurses with sum+a[index], and then removes the last element to restore chosen. The skip branch does not modify chosen and simply increments index. Hence **each index set is generated by a unique sequence of decisions**, without reusing any element.

**List.copyOf(chosen)** is critical: it creates a new list with the current elements. If using answers.add(chosen) instead of copying, all solutions would point to the mutating chosen list, yielding wrong results after backtracking.

### Explaining the N-Queens Code

**solveQueens:** each solution is a list of n columns. The column and diagonal arrays are initialized to false; placement is initialized to -1 for unplaced rows. The code enforces an upper bound on n because enumerating all solutions can consume large amounts of memory.

**dfsQueens:** tries columns in order 0..n-1. Conflicting columns/diagonals are skipped before placing a queen. For a valid column, it sets the three flags, assigns placement[row], recurses to the next row; on return, clears exactly those three flags and restores placement[row]=-1.

These arrays are **shared state with undo** across levels. Solution state is copied into a new List before storing, so undo operations do not affect recorded solutions.

### Complexity

| Problem | Branches/level | Worst-case time | Working memory excluding output |
| --- | --- | --- | --- |
| Take/skip n elements, ignoring pruning | 2 choices per level | O(n×2^n) if copying each solution of length up to n; tree traversal itself is O(2^n) | O(n) stack/path/suffix |
| Permutations of n elements | n,n-1,... | O(n×n!) when generating and copying n elements per solution | O(n) stack/path/used |
| N-Queens with O(1) checks | Up to n columns per row, reduced by conflicts | Roughly bounded by O(n×n!) candidate checks; solution storage adds on top | O(n) stack/placement/flags |

**Output storage cost:** if there are S solutions, each containing at most n indices, the result list may need O(S×n) memory. This bound is **not included** in the stated O(n) working memory. If only counting rather than storing, output memory can be reduced by incrementing a counter upon reaching a solution, though the number of visited nodes can still be large.

These upper bounds are worst-case analyses, not exact predictions of node counts after pruning. With positive elements and a small target, the two bounds sum>target and sum+suffix<target can prune many branches, but do not make the algorithm polynomial for all inputs.

## 11. Proving Correctness of the Tree and DFS

Three things must be proven: **every printed solution is valid (soundness)**, **no solution is missed (completeness)**, and **no decision path is listed twice (uniqueness)**, unless duplicates are permitted by the specification.

### Subset Selection Case

**Invariant:** during a call `dfsSubset(index,sum,...)`, chosen contains only strictly increasing indices in [0,index), and sum equals the sum of a[j] for j in chosen. Elements at positions index..n-1 are undecided.

- **Base case:** at the root call index=0, chosen is empty and sum=0, so the invariant holds.
- **Take-branch step:** appending index keeps chosen increasing because all prior indices are smaller than index; increasing sum by a[index] and calling with index+1 preserves the invariant.
- **Skip-branch step:** not adding index and incrementing index preserves the invariant.
- **Undo:** removing the just-added element restores chosen to its exact value before the take branch; the skip branch begins on the intact parent state.

**Soundness:** chosen is recorded only when sum=target; the invariant guarantees indices are distinct, valid, and sum to target.

**Completeness:** for any valid index subset, at each index it either contains index (take branch) or does not (skip branch). That unique decision sequence is explored by the DFS tree unless pruned. Because all elements are positive, sum>target cannot be corrected by remaining elements; sum+suffix[index]<target also cannot reach target; and reaching sum==target leaves no way to add another positive element and still equal target. Thus no pruning loses any solution.

**Uniqueness:** an index subset uniquely determines a take/skip decision at each index, so no two distinct paths produce the same **index subset**. If two indices hold the same value, the two distinct index subsets are still counted separately in accordance with the contract.

### N-Queens Case

**Invariant:** when `dfsQueens(row,...)` is called, each row 0..row-1 has exactly one queen, no two queens share a column or diagonal, and the used arrays accurately reflect those queens.

- Initially row=0 has no queens, so the invariant holds trivially.
- When trying column col, checking the column and both diagonals ensures the new queen does not conflict with prior queens; the new row has no queen yet because only one queen is placed per call.
- Undo clears the exact marks of the new queen, returning the arrays to their state before trying col.
- When row=n, n queens have been placed on n distinct rows with no conflicts, so a valid solution is saved.
- Every valid n-queen placement has exactly one column per row; DFS tries that column, and since it does not conflict, it is not skipped. Thus none are missed.

**Independent of example "luck":** the proof relies on tree structure, invariants, and pruning conditions, so it applies to every n within the domain over which the program executes fully.

## 12. When Duplicate Values Exist: Deduplicate or Preserve by Index?

For a=[2,2,3], index choices [0,2] and [1,2] both produce sum 5, yet have the same **value multiset** {2,3}. We must determine what the problem asks for:

- **Count/enumerate index sets:** these are **two distinct solutions**; do not arbitrarily deduplicate.
- **Count/enumerate value combinations disregarding indices:** these two solutions should be merged into **one** combination. A canonical generation rule or a result set with clear equality semantics is needed.

For value combinations, the common approach is to **sort the data** and, at the same depth, skip duplicate values already tried:

~~~text
for i from start to n-1:
    if i > start and values[i] == values[i-1]:
        continue    // Skip duplicates AT THE SAME LEVEL ONLY.
    choose values[i]
    search(i+1)
    undo
~~~

The condition i>start is crucial. If skipping every element equal to the previous element at **all depths**, we would lose combinations containing two equal numbers such as [2,2]. The same-depth deduplication rule allows multiple copies across different levels while preventing the same value combination from being formed via equivalent branches at the same level.

**Note:** this pseudocode is for the model of **generating index-agnostic value combinations**. It must not be applied directly to `subsetsByTarget` in the Java example because that function has a contract to **return index sets**, and sorting would alter the index correspondence with the original array unless a mapping is preserved.

### Combinations vs. Permutations

- Order-independent combinations: use increasing start to avoid generating both [2,3] and [3,2].
- Order-dependent permutations: require used[] and allow subsequent positions to pick from any unused indices.
- If permutations contain duplicate values, sorting and a rule skipping an element when an earlier identical copy is unused may be needed; the rule must be proven for the exact output type.

This exemplifies the broader principle: **the search tree must generate precisely the objects the problem considers distinct**, rather than assuming "one path" means a distinct result under every criterion.

## 13. Finding One Solution, Enumerating All, and Optimization: Choosing Return Types

For the same tree, how the function is written changes with the output requirement.

### Finding Only One Solution

DFS can be written to return boolean:

~~~text
boolean search(...):
    if completeAndValid:
        save current path
        return true

    for each choice:
        apply(choice)
        if search(nextState):
            undo(choice)  // If state will continue to be used.
            return true
        undo(choice)

    return false
~~~

If needing to keep the final solution's path, **do not simultaneously keep path to return and undo it before copying**. A safe design is to copy the solution upon reaching the base case or return an immutable solution object. If exceptions or early returns can occur, the undo mechanism should be designed so every exit path preserves consistent state, such as using `finally` where appropriate.

### Counting Solutions

Instead of answers.add(copy), we can increment count at each solution node. However, if counts can exceed long, BigInteger or modulo arithmetic must be used as required.

If subproblem states repeat, a cache storing **the number of ways to complete from the state** can reduce computation. However, the cache key must capture all constraints affecting the future. For example, in permutations, caching only depth is insufficient because different sets of already-used elements determine the remaining candidates.

### Optimization

Keep the best known solution. If the upper bound of any subtree **cannot exceed best**, it can be pruned when only the **optimal value** or **one optimal solution** is needed. If **all co-optimal solutions** are needed, pruning on equality can lose tied optimal solutions; the bound comparison rule must change according to the output requirement.

Do not confuse **DP optimization** with **branch-and-bound backtracking**: both can solve some similar problems, but DP exploits overlapping subproblem states, whereas backtracking typically traverses decisions directly and prunes branches that cannot succeed.

## 14. Complexity Analysis and Representation Choices

When analyzing a backtracking solution, separate at least four components:

1. **Maximum depth:** how many decisions must be made before stopping?
2. **Candidates per node:** at most 2, n, or a state-dependent number?
3. **Check/transition cost:** O(1) with flags/arrays, or O(n) if rescanning data?
4. **Solution recording cost:** copying path can cost O(n) per solution.

For instance, if using `boolean[] used` in permutations, checking one candidate is O(1), yet the for loop still scans n elements to find unused candidates. If using a multi-branch search tree and copying the entire path at every step, memory and allocations can grow significantly; in-place add/remove is usually cheaper when written correctly.

**Partial solution representation determines constraint-checking speed as well.**

| Problem | Simple representation | Representation supporting fast checks |
| --- | --- | --- |
| Subsets | List of chosen indices | index, sum, remaining suffix |
| Permutations | List of chosen elements | used[] or bitmask |
| N-Queens | char[][] board | placement[] and column/diagonal flags |
| Graph paths | List of visited vertices | path plus visited[] |
| Constraint grid filling | Current state matrix | Candidate sets/bitsets by row, column, region |
| Valid strings | Prefix string | Counters, previous char, automaton state |

A bitmask can represent the set of used elements very compactly when n is small: bit i is 1 if index i has been used. On transition, use `mask | (1<<i)`; on check, use `(mask & (1<<i)) != 0`. In Java, `int` has 32 bits, and shifting on `int` masks the shift distance to the lower 5 bits, so **never** use `(1<<i)` with i≥32 expecting a new bit. For sufficiently large n, use `long` within appropriate limits or `BitSet`/`boolean[]`.

**Candidate ordering heuristics:** trying promising choices first can find one solution faster, yet if all solutions must be enumerated, it generally does not reduce checking unpruned branches. Trial ordering is no substitute for a proven pruning condition.

### Why is Backtracking Still Useful When Worst Case is Exponential?

Many combinatorial problems have inherently huge solution spaces. However, with strong constraints, the actual tree can be sparse, and the ability to **check feasibility step by step** eliminates a large fraction of branches before they become leaves. Backtracking also yields concrete solutions, convenient when the problem asks for a **list of configurations** rather than just a count.

Input limits and output requirements still govern feasibility. If 1 million solutions of length n must be listed, simply constructing and printing them consumes substantial resources, no matter how fast constraint checks are.

## 15. Common Pitfalls

| Pitfall | Symptom | Fix |
| --- | --- | --- |
| Not clearly defining what a node represents | Missing state info, wrong branches | Write the state contract before coding |
| Not undoing path/used | Sibling branches receive each other's changes | Apply and reverse every mutation accurately |
| Storing mutable reference instead of a copy | All solutions end up empty or identical | Copy path when recording a solution |
| Base case placed at wrong level | Missing solutions or recording incomplete states | Define the completion condition accurately |
| Stopping early at sum==target when zeros remain | Missing valid index sets | Only stop early when all remaining elements are positive |
| Pruning sum>target despite negative numbers | Missing solutions compensated by later negatives | Prove pruning against the value domain |
| Using an element multiple times | Result is not a subset/permutation | Advance index or use used[] |
| Desynchronizing used with path | Wrong candidate checks | Maintain invariant and matching undo |
| Treating equal values as the same index | Wrong solution count with duplicates | Distinguish index and value |
| Deduplicating at the wrong depth | Losing combinations with equal elements | Use the skip rule only at the same level |
| Not clarifying one vs. all solutions | Incorrect early stopping | Lock down the output requirement upfront |
| Counting/recording at every promising-looking node | Recording incomplete solutions | Separate complete from promising |
| Not updating diagonal flags | N-Queens accepts attacked configurations | Use row-col+n-1 and row+col |
| Setting flags then forgetting undo on return | Later branches get locked out | Use a consistent apply–dfs–undo pattern |
| Believing pruning always makes the algorithm polynomial | Wrong resource estimates | Analyze worst case separately |
| Ignoring output memory | OOM with many solutions | Stream each solution via callback/stream when appropriate |
| Using bitmask beyond n limits | Bit shifts wrap or overflow | Check shift bounds, use long/BitSet appropriately |

**A practical check:** add an assertion verifying that `path.size()` before and after trying each candidate is equal, and that used/diag flags are restored. If it fails, the bug is usually in an early return branch or a missing undo.

## 16. Property-Based Testing and Cross-Verification

### For the Target-Sum Subset Problem

- Every index list must be **strictly increasing**, with no duplicate indices and within [0,n).
- The sum of a[i] for each solution must equal target.
- Caller's array `a` must not be modified.
- For all a[i]>0, target=0 must have exactly one solution: the empty set.
- If the sum of all a[i]<target, result is empty; if target<0, the API rejects it.
- If zero/negative values are present, the demo API must reject them to avoid unsound pruning.
- Solutions must have no duplicates **by index set**.
- For small n, iterate over all 2^n bitmasks and compare the **set of index tuples** with DFS output to verify completeness; output order may depend on branch order.

### For N-Queens

- Every solution must have exactly n elements, each a column in [0,n).
- No two rows share the same column.
- For all row pairs r1≠r2, `|r1-r2|≠|col[r1]-col[r2]|` so no two share a diagonal.
- For n=1 there is one solution [0].
- For n=2 and n=3 there are no solutions.
- For n=4 there are two solutions [1,3,0,2] and [2,0,3,1].
- For further checks, n=5 has 10 solutions, n=8 has 92 solutions; for large n be mindful of storage and printing costs.
- A saved solution must remain unchanged after DFS backtracks to try other branches.

### Sample Test Suite

| Input | Expected result |
| --- | --- |
| a=[2,3,5,7], target=10 | Two index sets [0,1,2], [1,3] |
| a=[2,3,5,7], target=1 | [] |
| a=[], target=0 | [[]] |
| a=[], target=2 | [] |
| a=[5], target=5 | [[0]] |
| a=[2,2,3], target=5 | [[0,2],[1,2]] in take-first DFS order |
| a=[2,0], target=2 | Rejected due to non-positive element |
| a=[-2,3], target=1 | Rejected due to negative element |
| N-Queens n=1 | [[0]] |
| N-Queens n=2,3 | [] |
| N-Queens n=4 | The two solutions above |
| N-Queens n=0 or n>12 in demo | Rejected per contract |

**Independent cross-check:** generate all index sets via bitmask for n≤16 (to stay within test time bounds), sum values, and compare against the result set. For small N-Queens, re-validate each solution by pairwise checking rows/columns/diagonals independently of the flag arrays used in DFS.

If multiple solutions share the same structure or contain duplicate values, test by **index** or **canonical value** strictly according to the contract, rather than arbitrarily comparing printed string representations.

## 17. Self-Practice Exercises

1. Draw the full take/skip tree for a=[1,2,3], labeling (index,sum,chosen) at each node. For target=3, list the paths yielding solutions [0,1] and [2].
2. On a=[2,3,5,7], target=10, trace take-first DFS, recording every add/remove and proving path is always restored before opening the skip branch.
3. Change the requirement to **find only one solution**. Write a function returning Optional<List<Integer>> or boolean along with a copy of path; ensure every exit leaves state clean.
4. Change the data to a=[0,2,3], target=5. Prove why stopping immediately at sum==target loses an index subset. Fix the base case to enumerate completely when 0 is allowed.
5. Change the data to a=[-4,6,3], target=2. Point out a branch with sum>target that can still be rescued by a negative element; redesign the pruning.
6. For permutations of numbers 1..n, write the state path+used[] and count the n! leaves. Compare node counts before and after adding a constraint forbidding equal adjacent elements.
7. Given a=[2,2,3], target=5, distinguish two solutions by index and one solution by value multiset. Write the rule to skip duplicate values **at the same level**.
8. For N=4, draw the column-trial tree row by row. Identify the first state pruned by a diagonal conflict and explain d1=row-col+n-1, d2=row+col.
9. Replace scanning the whole board to check queens with usedColumn and two diagonal arrays. Compare the per-candidate check cost before and after.
10. Write a property-based test: after each dfs call returns, verify that flags and path match a pre-branch snapshot. Intentionally drop one undo statement to observe the bug.
11. Add visitedNodes and prunedNodes counters to the program. On the same a,target, measure node changes with suffix bounds enabled vs. disabled; explain why actual nodes differ from the theoretical upper bound.
12. If only needing to **count** ways to reach target, compare DFS traversal with DP over (index,sum). When can the count of ways be memoized without losing the distinction between index sets?
13. Simulate DFS using an explicit stack: each frame holds depth and next candidate, along with matching undo actions. Prove the output matches the recursive version.
14. Give an example of a problem where a variable used for pruning lacks enough information for future decisions. Add the missing state or prove what history must be carried.

**Conclusion:** a search tree is a map of **decisions**, while a partial solution is the **state along a path from the root to the current node**. Correct backtracking must maintain state invariants, explore candidates per contract, prune branches only with proof, record copies of solutions when complete, and **fully undo** before the next branch. Good state design determines correctness, pruning power, and algorithm efficiency.
