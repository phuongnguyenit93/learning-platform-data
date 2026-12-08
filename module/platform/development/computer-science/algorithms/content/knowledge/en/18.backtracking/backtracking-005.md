# Variable Ordering and Value Ordering in Backtracking

> **Topic:** Computer Science Algorithms → Backtracking.  
> **Goal:** Understand two distinct decisions of a backtracking solver: **which unassigned variable to pick next** (*variable ordering*) and **which value to try first for that variable** (*value ordering*). Know how to apply fixed ordering, MRV, constraint degree (*degree heuristic*), LCV, and objective-guided ordering; combine constraint checking and propagation; prove soundness and completeness; evaluate benefits via node counts and actual runtime. Examples use Java 17+.

## 1. Context: The Backtracking Search Tree

**Backtracking** is a way of building a solution **one decision at a time**, checking conditions, and **undoing** decisions when the current branch cannot lead to a desired solution.

A search node typically includes:

- **State:** already assigned variables, remaining unassigned variables, and relevant constraint information.
- **Branch list:** each value that can be tried for a chosen variable.
- **Validity check:** no violation of known constraints.
- **Termination:** when all variables are assigned and the solution satisfies all conditions; or when a branch can no longer succeed.

For example, graph coloring: each vertex is a **variable**, each color is a **value**, and two vertices connected by an edge may not share a color. At each step, we must answer:

1. **Which vertex should be colored next?** This is **variable ordering**.
2. **Which color should be tried first for that vertex?** This is **value ordering**.

These two questions are conceptually independent, even though one heuristic may use information from the other.

A general backtracking framework:

```text
search(assignment):
    if all variables are assigned:
        record valid solution
        return

    X = selectUnassignedVariable(assignment)

    for value in orderLegalValues(X, assignment):
        assign X = value

        if consistent(assignment) and propagationAllowsContinuation():
            search(assignment)

        undo X = unassigned
```

**Key formula:** if the algorithm still examines **all required variables** and **all legal values** when exploring the full tree, changing ordering only changes the **traversal path through the search tree**, not the **solution set**. However, if stopping after the first solution, under a time limit, or pruning by bounds, ordering can strongly affect the **first result** and the **amount of work performed**.

## 2. The CSP Model: Variables, Domains, Constraints

A constraint satisfaction problem (CSP) is usually described by:

- `X = {X_1,...,X_n}`: set of variables.
- `D(X_i)`: **domain** of values variable i is allowed to take.
- `C`: constraints such as `A != B`, `sum <= K`, no shared column/diagonal.
- **Solution:** a complete assignment to all variables, each value belonging to its variable's original domain, satisfying all constraints simultaneously.

The **current domain** differs from the **initial domain**. For instance, `D(B)={1,2,3}`, but if `A=2` has been assigned and `A!=B` holds, then `B` only has `{1,3}` left. In simple examples, we can **recompute** the current domain by filtering values compatible with existing assignments.

### 2.1. Remaining Domain Is a Dynamic Concept

Let `D_t(X)` = the values of unassigned variable X that **do not immediately violate** constraints with variables already assigned at time t.

If performing **forward checking** or **arc consistency**, the remaining domain may shrink further due to propagation among unassigned variables. When comparing domain sizes with MRV, one must clarify **after which propagation level** the domain is measured.

For example, with constraint `A!=B`, after assigning `A=1`:

```text
Original domain of B:  {1,2,3}
Remaining domain:      {2,3}
```

If `D_t(B)=∅`, the current branch cannot have a complete solution: B has no valid values left. We can **backtrack immediately** without continuing to assign other variables.

### 2.2. Satisfaction CSP vs. Optimization

A **satisfaction** problem asks whether a valid solution exists, or to enumerate all solutions. An **optimization** problem also has an objective such as maximizing profit or minimizing cost. With the same variables and constraints:

- For **the first solution**, the value tried first can determine the returned result.
- For **all solutions**, the algorithm must explore all branches not safely eliminated.
- For **the best solution**, branch-and-bound can leverage trying promising options first to find a strong *incumbent* early and prune branches using upper/lower bounds.

Variable/value ordering **is not itself a proof of optimality**. Optimality comes from examining sufficient options or pruning via a valid bound.

## 3. Variable Ordering: Static vs. Dynamic

### 3.1. Static Variable Ordering

The simplest rule: always pick the **first unassigned variable** in a fixed list.

Example: `A → B → C → D`, or in Sudoku picking the first empty cell in row–column order.

**Pros:**

- Short code, easy to verify and construct solutions in order.
- Output can be deterministic, especially if value ordering is also fixed.
- No overhead recomputing variable priority scores at each node.

**Cons:** may try many "easy" variables before hitting a "hard" variable, causing a large search tree before detecting contradictions.

### 3.2. Dynamic Variable Ordering

At **each node**, score unassigned variables using current information, then pick one variable.

Example after some assignments:

```text
Variable A: 3 values left
Variable B: 1 value left
Variable C: 2 values left
Variable D: 3 values left
```

The **MRV** rule picks B first. After assigning B, domains of A,C,D may change again, so the next choice must be **recomputed**, not necessarily following the old order.

**Trade-off:** dynamic ordering can reduce branches yet costs time recomputing domains, constraint degrees, and priority scores at every node. One cannot conclude "using heuristics is always faster" from a single example.

## 4. MRV — Minimum Remaining Values (*fail-first*)

**MRV** selects the unassigned variable with the **fewest remaining legal values**.

Written as a formula:

`X* = argmin_(unassigned X) |D_t(X)|`.

If two variables tie on fewest values, a tie-breaking rule is needed for deterministic output.

**Fail-first intuition:** if the current branch is headed for failure, detect failure **as early as possible**. A variable with fewer choices usually triggers contradictions sooner, so selecting it first cuts work on unsolvable branches.

### 4.1. What to Do on an Empty Domain?

If an unassigned variable has `|D_t(X)|=0`, the current branch is **unsolvable**. Do not merely print a message and move on to pick another variable; we must **backtrack**, unless the problem uses another domain-repair/assignment mechanism proven sound.

If all variables are assigned, perform a **completion check** and record the solution. Do not treat "no variables left to pick" as failure.

### 4.2. MRV Is Not a Standalone Algorithm Replacing Backtracking

MRV only decides **which variable appears at the next level**. We still need to:

- Enumerate/try values in the chosen variable's domain.
- Check all new constraints.
- Backtrack and undo accurately.
- Continue until satisfying "one solution", "all solutions", or "optimal".

MRV is an **ordering heuristic**, not a rule that guarantees finding a solution on the very first branch.

## 5. Degree Heuristic — Breaking Ties by Influence

If multiple variables share the same number of remaining values, pick the variable **constrained with the most unassigned variables**:

`degree_t(X) = number of unassigned variables Y ≠ X directly constrained with X`.

Common combined rule:

1. **MRV first:** fewest remaining values.
2. **Degree tie-break:** if MRV ties, pick the variable with the most unassigned neighbors.
3. **Stable tie-break:** if still tied, pick the smallest variable name/index.

**Intuition:** a variable sharing many constraints with unassigned variables is likely to **shrink many other domains** once assigned, exposing conflicts or forced choices early.

### 5.1. "Degree" Must Match the Constraint Model

For graph coloring, degree is usually the number of uncolored adjacent vertices. For a CSP with multi-variable constraints (*hyperconstraints*), one cannot always count simple binary edges. Influence must be derived from the actual constraint structure.

For example, in Sudoku, a cell shares row, column, and box peers; if using degree, count each unassigned peer cell **once**, avoiding double-counting cells sharing both row and box.

### 5.2. Singleton-Domain Variables

If `|D_t(X)|=1`, MRV typically selects X immediately. This is close to performing a **forced assignment**, unless global constraints offer stronger inference. Propagation can assign singleton variables upfront; afterward, affected domains must continue to be checked.

## 6. Value Ordering: From Fixed to LCV

After choosing variable X, we must still decide **which value to try first**.

### 6.1. Fixed Value Ordering

Iterate ascending, descending, or in input order:

```text
D(X) = {1,2,3}
Ascending:  1 → 2 → 3
Descending: 3 → 2 → 1
```

If a problem asks for the first solution in **lexicographical order of a fixed variable sequence**, traversing variables in fixed order and values ascending can have special significance. Using arbitrary MRV can **alter solution generation order**; one cannot claim the first result remains lexicographically smallest.

### 6.2. LCV — Least Constraining Value

**LCV** prioritizes the value that **eliminates the fewest choices** from the remaining unassigned variables.

For simple binary problems, define estimated impact score:

`impact(X=a) = Σ_(Y is an unassigned neighbor) ( |D_t(Y)| − |D_(t after X=a)(Y)| )`.

The value with the smallest `impact` is tried first.

For example, a vertex X's color options:

- Red causes three adjacent vertices to lose a total of 5 choices.
- Blue causes them to lose a total of 2 choices.

LCV tries **blue first**, because it leaves more options for subsequent vertices.

**LCV is not a theorem saying "pick the best value for the goal".** It only predicts which branch retains the most flexibility. A branch with many remaining choices can still be unsolvable due to complex constraints; a tight branch might contain the unique solution.

### 6.3. MRV and LCV Seem Opposite Yet Do Not Conflict

- **MRV picks the hardest variable first** (*fail-first*): exposes infeasible branches early.
- **LCV tries the least-restrictive value first** (*succeed-first*): increases the chance of finding a solution early.

The two strategies serve **different** decisions and can be combined at the same node.

When trying to prove **no solution exists** or enumerate **all solutions**, LCV can add scoring overhead without reducing the number of solutions to inspect. The best ordering depends on the goal and problem structure.

## 7. Step-by-Step Example: Four Variables with Different Constraints

Consider the CSP:

```text
Variables: A, B, C, D
Original domains:
    A ∈ {1,2,3}
    B ∈ {1,2}
    C ∈ {2,3}
    D ∈ {1,2,3}

Constraints:
    A != B
    A != C
    B != C
    C != D
```

Visualize the constraint graph with edges `A−B`, `A−C`, `B−C`, `C−D`. Each edge requires its endpoints to have **different values**.

### 7.1. Choosing a Variable with MRV + Degree

Initially, no variable is assigned:

| Variable | Remaining domain | MRV: value count | Unassigned neighbors |
|---|---|---:|---:|
| A | `{1,2,3}` | 3 | 2 (B,C) |
| B | `{1,2}` | **2** | 2 (A,C) |
| C | `{2,3}` | **2** | **3** (A,B,D) |
| D | `{1,2,3}` | 3 | 1 (C) |

MRV ties between **B and C** (both have two values). Degree picks **C** because C affects **3** unassigned variables, while B affects 2.

Under **fixed variable ordering**, we would pick **A** first. This is the first difference between the two orderings.

### 7.2. Ordering C's Values with LCV

C's domain is `{2,3}`.

Hypothetically try `C=2`:

- A loses value 2 ⇒ `{1,3}` left: loses 1 choice.
- B loses value 2 ⇒ `{1}` left: loses 1 choice.
- D loses value 2 ⇒ `{1,3}` left: loses 1 choice.
- Total estimated impact **3**.

Hypothetically try `C=3`:

- A loses value 3 ⇒ `{1,2}` left: loses 1.
- B only had `{1,2}` ⇒ loses nothing: 0 lost.
- D loses value 3 ⇒ `{1,2}` left: loses 1.
- Total impact **2**.

**LCV tries `C=3` before `C=2`**, because impact 2 is smaller than 3.

### 7.3. After Assigning C=3

Remaining domains:

```text
A ∈ {1,2}
B ∈ {1,2}
D ∈ {1,2}
```

MRV ties all three. Unassigned degree:

- A still connects to B ⇒ degree 1.
- B still connects to A ⇒ degree 1.
- D connects only to already-assigned C ⇒ degree 0.

Between A and B, index tie-breaking picks **A**. Trying A=1 forbids B=1 so B=2; D can be 1 or 2. One solution:

`[A=1, B=2, C=3, D=1]`.

### 7.4. All Solutions for Verification

Under these constraints, there are exactly **6 complete assignments**:

```text
[A,B,C,D] = [1,2,3,1]
[A,B,C,D] = [1,2,3,2]
[A,B,C,D] = [2,1,3,1]
[A,B,C,D] = [2,1,3,2]
[A,B,C,D] = [3,1,2,1]
[A,B,C,D] = [3,1,2,3]
```

MRV/LCV ordering and fixed ordering traverse different branches, yet if implemented properly and **not stopping early**, the set of six solutions must be identical.

## 8. Java 17: Testing Two Variable/Value Orderings on a CSP

Save as **CspVariableValueOrderingDemo.java**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class CspVariableValueOrderingDemo {
    static final String[] NAMES = {"A", "B", "C", "D"};

    static final int[][] ORIGINAL_DOMAINS = {
        {1, 2, 3},  // A
        {1, 2},     // B
        {2, 3},     // C
        {1, 2, 3}   // D
    };

    static final boolean[][] EDGE = {
        {false, true,  true,  false},
        {true,  false, true,  false},
        {true,  true,  false, true },
        {false, false, true,  false}
    };

    static final class Stats {
        int calls;
        int tries;
        int solutions;
        int[] first;
    }

    static List<Integer> legalValues(int variable, int[] assignment) {
        List<Integer> legal = new ArrayList<>();

        for (int color : ORIGINAL_DOMAINS[variable]) {
            boolean ok = true;
            for (int other = 0; other < assignment.length; other++) {
                if (EDGE[variable][other]
                        && assignment[other] == color) {
                    ok = false;
                    break;
                }
            }
            if (ok) {
                legal.add(color);
            }
        }
        return legal;
    }

    static int unassignedDegree(int variable, int[] assignment) {
        int result = 0;
        for (int other = 0; other < assignment.length; other++) {
            if (other != variable
                    && EDGE[variable][other]
                    && assignment[other] == 0) {
                result++;
            }
        }
        return result;
    }

    static int chooseVariable(int[] assignment, boolean heuristic) {
        int best = -1;
        int smallestDomain = Integer.MAX_VALUE;
        int largestDegree = -1;

        for (int v = 0; v < assignment.length; v++) {
            if (assignment[v] != 0) {
                continue;
            }
            if (!heuristic) {
                return v; // Fixed order: A, B, C, D.
            }

            int domainSize = legalValues(v, assignment).size();
            int degree = unassignedDegree(v, assignment);

            if (domainSize < smallestDomain
                    || (domainSize == smallestDomain
                        && degree > largestDegree)) {
                best = v;
                smallestDomain = domainSize;
                largestDegree = degree;
            }
        }
        return best;
    }

    // LCV impact: total values eliminated from adjacent vertices.
    static int impact(int variable, int color, int[] assignment) {
        int before = 0;

        for (int other = 0; other < assignment.length; other++) {
            if (other != variable && EDGE[variable][other]
                    && assignment[other] == 0) {
                before += legalValues(other, assignment).size();
            }
        }

        assignment[variable] = color;
        int after = 0;

        for (int other = 0; other < assignment.length; other++) {
            if (other != variable && EDGE[variable][other]
                    && assignment[other] == 0) {
                after += legalValues(other, assignment).size();
            }
        }

        assignment[variable] = 0;
        return before - after;
    }

    static List<Integer> orderedValues(int variable, int[] assignment,
                                       boolean heuristic) {
        List<Integer> values = legalValues(variable, assignment);

        if (heuristic) {
            values.sort((x, y) -> {
                int byImpact = Integer.compare(
                        impact(variable, x, assignment),
                        impact(variable, y, assignment));
                return byImpact != 0
                        ? byImpact : Integer.compare(x, y);
            });
        }
        return values;
    }

    static boolean forwardCheck(int[] assignment) {
        for (int variable = 0; variable < assignment.length; variable++) {
            if (assignment[variable] == 0
                    && legalValues(variable, assignment).isEmpty()) {
                return false;
            }
        }
        return true;
    }

    static void enumerate(int[] assignment, boolean heuristic, Stats stats) {
        stats.calls++;
        int variable = chooseVariable(assignment, heuristic);

        if (variable == -1) {
            stats.solutions++;
            if (stats.first == null) {
                stats.first = assignment.clone();
            }
            return;
        }

        for (int value : orderedValues(variable, assignment, heuristic)) {
            stats.tries++;
            assignment[variable] = value;

            if (forwardCheck(assignment)) {
                enumerate(assignment, heuristic, stats);
            }
            assignment[variable] = 0; // Undo this branch cleanly.
        }
    }

    static Stats run(boolean heuristic) {
        Stats stats = new Stats();
        enumerate(new int[NAMES.length], heuristic, stats);
        return stats;
    }

    public static void main(String[] args) {
        int[] empty = new int[NAMES.length];

        System.out.println("Fixed chooses: "
                + NAMES[chooseVariable(empty, false)]);
        System.out.println("MRV+degree chooses: "
                + NAMES[chooseVariable(empty, true)]);
        System.out.println("LCV order for C: "
                + orderedValues(2, empty, true));

        Stats fixed = run(false);
        Stats heuristic = run(true);

        System.out.println("Fixed: solutions=" + fixed.solutions
                + ", calls=" + fixed.calls + ", tries=" + fixed.tries);
        System.out.println("MRV+LCV: solutions=" + heuristic.solutions
                + ", calls=" + heuristic.calls
                + ", tries=" + heuristic.tries);
        System.out.println("First MRV+LCV solution: "
                + Arrays.toString(heuristic.first));
    }
}
```

Run with Java 17 or later:

```bash
javac -encoding UTF-8 CspVariableValueOrderingDemo.java
java CspVariableValueOrderingDemo
```

Stdout:

```text
Fixed chooses: A
MRV+degree chooses: C
LCV order for C: [3, 2]
Fixed: solutions=6, calls=16, tries=16
MRV+LCV: solutions=6, calls=15, tries=14
First MRV+LCV solution: [1, 2, 3, 1]
```

**Reading the output:**

- Both traversals find **6 solutions**, since all still-valid branches were explored.
- On **this small test case**, MRV+LCV takes **15 recursive calls** and tries **14 assignments**, fewer than the fixed version's 16 and 16.
- That **does not prove** MRV+LCV is always better on every problem or in wall-clock runtime: the heuristic version also incurs domain calculation, impact scoring, and value sorting overhead.
- `0` in `assignment[]` means **unassigned**. Because real domains contain only 1,2,3, sentinel 0 does not conflict with valid values.
- `impact()` temporarily assigns the variable and resets it to 0. If forgetting to undo here, even comparing value order **corrupts the search state**.
- `forwardCheck()` in the example only checks that no unassigned variable has an **empty domain under the current assignment**. It is not yet full AC-3 arc consistency.

### 8.1. Why Not Compute Domains Once and Reuse Forever?

After assigning C=3, the domains of A/B/D changed. Sorting MRV once by initial domains without recomputing yields **static variable ordering based on initial MRV**, no longer dynamic MRV reflecting the current state.

In the code, `legalValues()` derives the domain from the current `assignment[]`. This is easy to prove, though slower than storing and propagating domains on large CSPs.

## 9. Invariant and Proof of Completeness Preservation

Variable and value ordering choices are safe only when **no solution is missed** because of the heuristic.

Suppose at a partial-assignment state S:

1. Each unassigned variable has a valid domain under consideration.
2. The algorithm selects **any unassigned variable X**.
3. It iterates through **all legal values** of X, in whatever order.
4. When assigning X=v, it discards the branch **only if there is proof it cannot be completed** into a solution.
5. After finishing the branch, it undoes all changes so the next branch starts from the same state S.

Take any complete solution T extendable from S. In X's traversed value list, `T[X]` must be present because T satisfies the constraints. The branch for this value **cannot be pruned by a sound check**; continuing the argument by the number of unassigned variables gives a path reaching T.

Therefore, if the algorithm **explores exhaustively**, every solution T is found regardless of whether X was selected by MRV, degree, fixed order, or another criterion.

### 9.1. Conditions for Safe Branch Pruning

A branch can be discarded when:

- A constraint has **already been violated** and cannot be "fixed" by future values.
- An unassigned variable has an **empty domain** after a **sound** domain-filtering step.
- In optimization, a **valid upper/lower bound** proves the branch cannot improve the current incumbent, consistent with finding one optimum.

Never discard a branch merely because:

- A value has a "bad" LCV score.
- A variable has a large domain and looks "unpromising".
- A heuristic predicts the branch is unlikely to succeed without **proving infeasibility**.

**Ordering heuristics** and **sound pruning rules** are two distinct concepts.

### 9.2. One Solution, All Solutions, Lexicographically Smallest Solution

- **One solution:** stop immediately upon finding the first solution; ordering can change which solution is returned.
- **All solutions:** do not stop on finding one solution; prune only when a branch cannot contain new solutions.
- **Lexicographically smallest solution under fixed variable order:** ensure traversal order matches lexicographical order or add extra comparison/checking; using dynamic MRV and taking the first solution does not guarantee smallest.
- **Optimal solution:** examine every branch able to beat the incumbent or prune using a proven safe bound.

If the system returns order-dependent solutions, tie-break rules must be documented for deterministic tests.

## 10. N-Queens: Different Value Orders Change the First Solution

The problem of placing `n` queens on an `n×n` board so no two share a row, column, or diagonal.

A natural representation:

`col[row]` = column of the queen on row `row`.

In this approach, we **fix the variable ordering**: choose row `0`, then `1`, ..., `n−1`. The domain for each row is columns `0..n−1`, trying only columns not conflicting with previously placed queens.

This clearly illustrates **value ordering**:

- Try columns **ascending**.
- Try columns **descending**.

Both explore all legal columns, so when counting **all solutions** they must yield the same total. However, if stopping at the **first solution**, the result can differ.

### 10.1. Java 17: N-Queens with Two Column Trial Orders

Save as **NQueensValueOrderDemo.java**:

```java
import java.util.Arrays;

public class NQueensValueOrderDemo {
    static boolean safe(int[] colAtRow, int row, int col) {
        for (int r = 0; r < row; r++) {
            int oldCol = colAtRow[r];
            if (oldCol == col || Math.abs(oldCol - col) == row - r) {
                return false;
            }
        }
        return true;
    }

    static int[] firstRecursive(int[] colAtRow, int row,
                                boolean descending) {
        int n = colAtRow.length;
        if (row == n) {
            return colAtRow.clone();
        }

        for (int step = 0; step < n; step++) {
            int col = descending ? n - 1 - step : step;
            if (!safe(colAtRow, row, col)) {
                continue;
            }
            colAtRow[row] = col;
            int[] answer = firstRecursive(
                    colAtRow, row + 1, descending);
            if (answer != null) {
                return answer;
            }
            colAtRow[row] = -1;
        }
        return null;
    }

    static int[] firstSolution(int n, boolean descending) {
        if (n < 0) {
            throw new IllegalArgumentException("Negative n");
        }
        int[] board = new int[n];
        Arrays.fill(board, -1);
        return firstRecursive(board, 0, descending);
    }

    static long countRecursive(int[] colAtRow, int row) {
        int n = colAtRow.length;
        if (row == n) {
            return 1L;
        }

        long count = 0L;
        for (int col = 0; col < n; col++) {
            if (!safe(colAtRow, row, col)) {
                continue;
            }
            colAtRow[row] = col;
            count += countRecursive(colAtRow, row + 1);
            colAtRow[row] = -1;
        }
        return count;
    }

    static long countAll(int n) {
        if (n < 0) {
            throw new IllegalArgumentException("Negative n");
        }
        int[] board = new int[n];
        Arrays.fill(board, -1);
        return countRecursive(board, 0);
    }

    public static void main(String[] args) {
        System.out.println("n=4 ascending first: "
                + Arrays.toString(firstSolution(4, false)));
        System.out.println("n=4 descending first: "
                + Arrays.toString(firstSolution(4, true)));
        System.out.println("n=4 all solutions: " + countAll(4));
        System.out.println("n=8 all solutions: " + countAll(8));
    }
}
```

Run:

```bash
javac -encoding UTF-8 NQueensValueOrderDemo.java
java NQueensValueOrderDemo
```

Stdout:

```text
n=4 ascending first: [1, 3, 0, 2]
n=4 descending first: [2, 0, 3, 1]
n=4 all solutions: 2
n=8 all solutions: 92
```

Example array `[1,3,0,2]` means queen at row 0 column 1, row 1 column 3, row 2 column 0, row 3 column 2. With `n=4`, descending column search finds the symmetric solution `[2,0,3,1]` first.

**Important distinction:** the snippet demonstrates **value ordering** when variable ordering is increasing rows; it **does not implement MRV**. To dynamically choose "which row to place next" using MRV, one must track unassigned rows, check valid columns against all placed queens (including higher-indexed rows), and undo assignments on **arbitrary rows**. One cannot just swap `row++` for an arbitrary row selection while keeping `safe()` which only checks rows `< row`.

### 10.2. Evaluating Value Ordering Benefit in N-Queens

Trying middle columns first, least-conflicting expected columns first, or randomized priority sometimes finds the first solution faster. Yet if required to **count all** without pruning that cuts nodes, permuting column trial order merely reorders traversal and can visit the exact same total nodes.

The demo `countAll(8)` uses plain backtracking without bitmask optimizations. Total solutions for `n=8` is **92** when counting symmetric placements separately by position. If using symmetry reduction to avoid duplicate counting, distinguish "total solutions" from "fundamental symmetry-equivalence classes".

## 11. 4×4 Sudoku: Dynamic MRV Hits Forced Cells Earlier

A `4×4` Sudoku uses digits `1..4`. Each row, column, and `2×2` box must contain four distinct values.

**Variables:** empty cells.  
**Domain:** digits `1..4` not yet in the corresponding row, column, or box.  
**Constraints:** no two cells in any row/column/box share a digit.

Example puzzle (`0` is an empty cell):

```text
1 0 0 4
0 4 0 2
2 0 4 0
4 0 0 1
```

Initially, the cell at **row 1 column 3** in 1-based indexing (i.e., `(0,2)` 0-based) can only take **3**. MRV selects that forced cell, instead of necessarily picking the first empty cell in row–column order.

### 11.1. Java 17: Comparing Fixed Cell Order vs. MRV

Save as **SudokuMrvDemo.java**:

```java
import java.util.ArrayList;
import java.util.List;

public class SudokuMrvDemo {
    static final class Stats {
        int calls;
        int tries;
        int solutions;
        int[][] first;
    }

    static int[][] copy(int[][] source) {
        int[][] result = new int[source.length][];
        for (int i = 0; i < source.length; i++) {
            result[i] = source[i].clone();
        }
        return result;
    }

    static int[] candidates(int[][] board, int row, int col) {
        boolean[] used = new boolean[5];

        for (int x = 0; x < 4; x++) {
            used[board[row][x]] = true;
            used[board[x][col]] = true;
        }

        int boxRow = (row / 2) * 2;
        int boxCol = (col / 2) * 2;

        for (int r = boxRow; r < boxRow + 2; r++) {
            for (int c = boxCol; c < boxCol + 2; c++) {
                used[board[r][c]] = true;
            }
        }

        List<Integer> values = new ArrayList<>();
        for (int number = 1; number <= 4; number++) {
            if (!used[number]) {
                values.add(number);
            }
        }

        int[] result = new int[values.size()];
        for (int i = 0; i < values.size(); i++) {
            result[i] = values.get(i);
        }
        return result;
    }

    static void search(int[][] board, boolean mrv, Stats stats) {
        stats.calls++;
        int bestRow = -1;
        int bestCol = -1;
        int[] options = null;

        outer:
        for (int r = 0; r < 4; r++) {
            for (int c = 0; c < 4; c++) {
                if (board[r][c] != 0) {
                    continue;
                }

                int[] current = candidates(board, r, c);
                if (options == null
                        || (mrv && current.length < options.length)) {
                    bestRow = r;
                    bestCol = c;
                    options = current;
                }

                if (!mrv) {
                    break outer; // First empty cell by row/col.
                }
            }
        }

        if (bestRow == -1) {
            stats.solutions++;
            if (stats.first == null) {
                stats.first = copy(board);
            }
            return;
        }

        for (int value : options) {
            stats.tries++;
            board[bestRow][bestCol] = value;
            search(board, mrv, stats);
            board[bestRow][bestCol] = 0;
        }
    }

    static Stats analyze(int[][] puzzle, boolean mrv) {
        int[][] board = copy(puzzle);
        Stats stats = new Stats();
        search(board, mrv, stats);
        return stats;
    }

    public static void main(String[] args) {
        int[][] puzzle = {
            {1, 0, 0, 4},
            {0, 4, 0, 2},
            {2, 0, 4, 0},
            {4, 0, 0, 1}
        };

        Stats fixed = analyze(puzzle, false);
        Stats mrv = analyze(puzzle, true);

        System.out.println("Fixed: solutions=" + fixed.solutions
                + ", calls=" + fixed.calls + ", tries=" + fixed.tries);
        System.out.println("MRV: solutions=" + mrv.solutions
                + ", calls=" + mrv.calls + ", tries=" + mrv.tries);
        System.out.println("Solution:");

        for (int[] row : mrv.first) {
            for (int value : row) {
                System.out.print(value);
            }
            System.out.println();
        }
    }
}
```

Run:

```bash
javac -encoding UTF-8 SudokuMrvDemo.java
java SudokuMrvDemo
```

Stdout:

```text
Fixed: solutions=1, calls=11, tries=10
MRV: solutions=1, calls=9, tries=8
Solution:
1234
3412
2143
4321
```

**Demo scope:** this puzzle is already valid, `4×4` in size, with digits in `0..4`. `candidates()` relies on that premise to index `used[board[r][c]]`. When building a general solver, **validate the initial board** (dimensions, values, whether given clues conflict) before searching.

`calls` counts entries into `search()`, including completed states; `tries` counts trial digit assignments, excluding domain computation. These are **node/choice** metrics, not runtime units.

### 11.2. Trade-Off in This Example

MRV reduces 11 calls to 9 and 10 tries to 8, yet must compute domains of **all empty cells** at every node to pick the cell with the smallest domain. On tiny puzzles, overhead may prevent MRV from being faster in milliseconds.

On larger Sudokus, MRV is usually more beneficial when cells have varied domain sizes, though actual results still depend on propagation, candidate calculation, caching, tie-breaking, and puzzle structure.

## 12. Forward Checking, Propagation, and Interaction with Ordering

**Forward checking** filters/checks values of unassigned variables ruled out by direct constraints after each assignment. If any variable has no values left, backtrack early.

For example, A,B,C form a triangle `A!=B`, `A!=C`, `B!=C`, with only two colors `{1,2}`:

- Assign A=1 ⇒ B,C keep `{2}`.
- Assign B=2 ⇒ C has no values left.
- Forward checking detects C is empty and backtracks without trying to assign C.

### 12.1. Stronger Propagation: Arc Consistency

For binary constraints, *arc consistency* requires that **each value** in X's domain has at least one value in Y's domain **supporting** the constraint between X and Y. The AC-3 algorithm repeatedly removes unsupported values until no more changes occur or an empty domain appears.

Differences:

- Direct checking as in the CSP code above filters only against **already-assigned variables**.
- Forward checking typically checks the direct impact of the newly assigned variable on unassigned variables.
- Arc consistency continues propagating effects **among unassigned variables**, stronger yet costlier.

### 12.2. Modified Domains Must Also Be Undone

If a solver maintains domains in arrays or bitsets and removes values during propagation, backtracking must **restore the exact values removed in the current branch**.

Common techniques:

- **Copy-on-recursion:** copy domain data per branch; easy to get right yet costly in memory/time.
- **Trail/undo log:** record modifications to a list, mark a checkpoint before the branch, and restore changes back to that checkpoint on backtrack.
- **Recompute domain from assignment:** store no separate side effects; easy in small demos yet incurs repeated computation.

Undoing only `assignment[X]` while **forgetting to undo Y's domain** leaves values removed in an earlier branch missing in later branches, causing the solver to **miss solutions**. This is a severe completeness bug.

### 12.3. Does LCV Measure Before or After Propagation?

Standard LCV estimates choices removed from neighbors upon trying `X=v`. A stronger variant temporarily runs propagation, measures total domain shrinkage, and rolls back.

The two approaches differ in heuristic quality and cost. Either way, **simulated trials** must be completely undone before moving to the next value.

## 13. Value Ordering in Optimization and Branch-and-Bound

In **optimization**, trying a good value early helps find a high-quality complete solution and establish an **incumbent** (best known solution).

If **maximizing** with a safe upper bound `upperBound(state)`, we can prune a branch when:

`upperBound(state) <= incumbent`.

Pruning with `<=` is safe if only **one optimal value and one achieving solution** are needed. If wanting to **enumerate all co-optimal solutions**, pruning branches whose bound **equals** incumbent can drop other tied optimal solutions; policy must adapt to requirements.

**Profit-prioritized value ordering** can help find a high incumbent early, yet "take largest profit first" must never be treated as a proof of optimality. A **valid upper bound** is what proves a pruned branch cannot beat the known solution.

### 13.1. Example: Assigning 3 Workers to 3 Jobs

Each worker gets **exactly one** job, each job used **exactly once**. Profit scores:

| Worker | Job 0 | Job 1 | Job 2 |
|---|---:|---:|---:|
| W0 | 1 | **9** | 2 |
| W1 | 5 | 3 | **8** |
| W2 | **7** | 4 | 6 |

An optimal solution is:

`W0→1` (9), `W1→2` (8), `W2→0` (7), total **24**.

If trying jobs in increasing index order `0,1,2`, the first complete branch picks `[0,1,2]`, value `1+3+6=10`. If trying highest-profit jobs first per worker, the first branch is `[1,2,0]`, value 24 — matching the optimum.

### 13.2. Safe Upper Bound

At a state where some workers are assigned, define:

`bound = currentScore + Σ_(remaining workers) max_(unused jobs) profit[worker][job]`.

This bound is **optimistic**: each remaining worker is allowed to pick their personal best unused job, even if multiple workers prefer the same job. By relaxing the "no shared job" constraint, the bound cannot be lower than the best value actually achievable from the branch.

Hence if `bound <= bestScore`, the branch cannot improve the known result.

### 13.3. Java 17: Value Ordering Changes Branch-and-Bound Effectiveness

Save as **AssignmentValueOrderBnBDemo.java**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class AssignmentValueOrderBnBDemo {
    static final int[][] PROFIT = {
        {1, 9, 2},
        {5, 3, 8},
        {7, 4, 6}
    };

    static final class Stats {
        int nodes;
        int leaves;
        int pruned;
        int firstValue = Integer.MIN_VALUE;
        int bestValue = Integer.MIN_VALUE;
        int[] bestJobs;
        int[] firstJobs;
    }

    static int optimisticBound(int worker, boolean[] used,
                               int currentValue) {
        int upper = currentValue;

        for (int r = worker; r < PROFIT.length; r++) {
            int bestRemaining = Integer.MIN_VALUE;
            for (int job = 0; job < PROFIT.length; job++) {
                if (!used[job]) {
                    bestRemaining = Math.max(
                            bestRemaining, PROFIT[r][job]);
                }
            }
            upper += bestRemaining;
        }
        return upper;
    }

    static void dfs(int worker, boolean[] used, int[] jobs,
                    int score, boolean preferHighProfit, Stats stats) {
        stats.nodes++;

        if (worker == PROFIT.length) {
            stats.leaves++;

            if (stats.firstJobs == null) {
                stats.firstValue = score;
                stats.firstJobs = jobs.clone();
            }

            if (score > stats.bestValue) {
                stats.bestValue = score;
                stats.bestJobs = jobs.clone();
            }
            return;
        }

        if (optimisticBound(worker, used, score) <= stats.bestValue) {
            stats.pruned++;
            return;
        }

        List<Integer> options = new ArrayList<>();
        for (int job = 0; job < PROFIT.length; job++) {
            if (!used[job]) {
                options.add(job);
            }
        }

        if (preferHighProfit) {
            options.sort((a, b) -> {
                int byProfit = Integer.compare(
                        PROFIT[worker][b], PROFIT[worker][a]);
                return byProfit != 0
                        ? byProfit : Integer.compare(a, b);
            });
        }

        for (int job : options) {
            used[job] = true;
            jobs[worker] = job;
            dfs(worker + 1, used, jobs,
                    score + PROFIT[worker][job],
                    preferHighProfit, stats);
            jobs[worker] = -1;
            used[job] = false;
        }
    }

    static Stats run(boolean preferHighProfit) {
        Stats stats = new Stats();
        int n = PROFIT.length;
        int[] jobs = new int[n];
        Arrays.fill(jobs, -1);

        dfs(0, new boolean[n], jobs, 0, preferHighProfit, stats);
        return stats;
    }

    public static void main(String[] args) {
        Stats ascending = run(false);
        Stats highFirst = run(true);

        System.out.println("Ascending: first=" + ascending.firstValue
                + ", optimum=" + ascending.bestValue
                + ", nodes=" + ascending.nodes
                + ", leaves=" + ascending.leaves
                + ", pruned=" + ascending.pruned);

        System.out.println("High-profit-first: first="
                + highFirst.firstValue
                + ", optimum=" + highFirst.bestValue
                + ", nodes=" + highFirst.nodes
                + ", leaves=" + highFirst.leaves
                + ", pruned=" + highFirst.pruned);

        System.out.println("Best job indices: "
                + Arrays.toString(highFirst.bestJobs));
    }
}
```

Run:

```bash
javac -encoding UTF-8 AssignmentValueOrderBnBDemo.java
java AssignmentValueOrderBnBDemo
```

Stdout:

```text
Ascending: first=10, optimum=24, nodes=12, leaves=4, pruned=1
High-profit-first: first=24, optimum=24, nodes=7, leaves=1, pruned=3
Best job indices: [1, 2, 0]
```

In **this specific example**, trying high profit first finds an optimal solution at the very first leaf and prunes more branches, cutting node count from 12 down to 7.

**Do not overgeneralize:** the heuristic picking the highest profit for the current worker can lead to a poor solution on other matrices when that worker's best job is even more crucial for someone else. The algorithm remains optimal via **exhaustive search or bound-based pruning**, not via greedy local value choice.

**Cost:** with n workers and n jobs, unconstrained complete assignments total n!, so backtracking can grow rapidly. Every node in the demo computes the upper bound by scanning remaining workers/jobs and sorts candidates by score; those costs must also be included when evaluating total time. `int` only suits small demo scores; check overflow or use `long` for large data.

## 14. Complexity and Why Heuristics Do Not Eliminate Exponentiality

If there are n variables, each with at most d values, a full search tree can have up to:

`1 + d + d² + ... + d^n = O(d^n)` nodes

when d>1 and pruning is insufficient. For permuting n items, leaves can be `n!`; total nodes grow at a similarly rapid rate.

**Ordering does not change the solution set**, yet it can change:

- How many failing nodes are detected early.
- Number of constraint/domain evaluations.
- Number of state copies or undos.
- Time until the first solution is found.
- Time until a strong incumbent is found, enabling branch-and-bound pruning.
- Emission order when enumerating solutions.

### 14.1. Overhead of MRV

If each node selects a variable by **recomputing domains** of all n unassigned variables, testing up to d values per domain and checking multiple constraints, selection cost can be substantial. Depending on data layout, one selection can cost more than `O(n d)` when each value checks multiple neighbors.

Optimizations include:

- Storing current domains as bitmasks/bitsets.
- Maintaining remaining counts and updating them on each propagation step.
- Keeping a queue of singleton-domain variables.
- Maintaining a list of unassigned variables.
- Recomputing info only for genuinely affected variables.
- Using a trail for undo instead of copying whole state.

However, every cache or data optimization must remain **consistent after rollback**; stale caches can produce wrong results.

### 14.2. Overhead of LCV

LCV may **temporarily test each candidate value**, compute neighbor impact, and sort. If each value has many neighbors or triggers heavy propagation, scoring can be expensive.

On problems with very few branches, LCV computation cost can exceed the nodes saved. Measure **wall-clock time, node count, constraint check count, and propagation steps**, not just tree depth.

### 14.3. No Universal Guarantee

MRV, degree, and LCV are **effective heuristics in many CSPs**, yet do not guarantee polynomial time or outperforming fixed order on every instance. On problems with few variables/small domains that are easy to solve, fixed ordering can be faster due to lower overhead.

## 15. Ordering Variants and Domain-Specific Problems

### 15.1. Graph Coloring

- **Variables:** uncolored vertices.
- **Domain:** colors not matching already-colored adjacent vertices.
- **MRV:** prioritize vertex with fewest remaining colors (related to DSATUR).
- **Degree tie-break:** prioritize vertex affecting the most uncolored vertices.
- **LCV:** prioritize colors leaving neighbors with more available colors.

If needing the **minimum number of colors**, beyond ordering one must design color-bound trials / branch-and-bound; deciding fixed k-colorability differs from optimizing chromatic number.

### 15.2. Sudoku

- **Variables:** unfilled cells.
- **Domain:** digits still valid by row, column, and box.
- **MRV:** pick cell with fewest feasible digits, especially singletons.
- **Degree:** on ties, pick cell constrained with the most unfilled cells.
- **LCV:** try digits restricting peer cells least first.

In advanced Sudoku, techniques like hidden singles, naked pairs, or specialized strategies perform **constraint propagation**, not merely ordering changes.

### 15.3. N-Queens

- **Variables can be rows**, domains are columns.
- Always picking the next row is **fixed variable ordering**.
- Picking whichever row has fewest legal columns is **dynamic variable ordering**; conflict checks must inspect **all** already-placed rows.
- Trying center/left/right columns first is **value ordering**.
- When merely counting solutions, column order does not alter the solution set if all branches are explored completely.

### 15.4. Scheduling and Resource Allocation

- **Variables:** tasks, shifts, or employees.
- **Domain:** time slots, rooms, assignees.
- **MRV:** task with fewest valid time slots remaining.
- **Degree:** task conflicting with the most unscheduled tasks.
- **LCV:** pick time slots blocking other tasks the least.
- **Global constraints:** room counts, max shifts, no overlaps, skills, and mandatory breaks may require stronger propagation than counting neighbor pairs.

### 15.5. Ordered Combination and Permutation Generation

If a problem requires **printing all permutations in lexicographical order**, fixing positions left-to-right and iterating values ascending is part of the **output contract**. Switching to MRV might output valid solutions in the **wrong order**.

For order-independent combination enumeration, enforce increasing indices to avoid generating the same combination as multiple permutations. That is **representation/solution-space design**, not merely a variable-ordering heuristic.

### 15.6. SAT and Advanced Strategies

In SAT (Boolean variables and clausal constraints), choosing decision variables and polarity (`true`/`false` first) are forms of variable/value ordering. Modern solvers use activity scores, conflict-driven clause learning, restarts, and unit propagation; these techniques go far beyond basic MRV/LCV.

Do not force graph-neighbor LCV onto every SAT model without considering clause structure and dedicated propagation mechanisms.

## 16. Randomized Ordering, Tie-Breaking, and Reproducibility

Sometimes we vary ordering to escape hard branching patterns:

- Shuffle tied variables.
- Shuffle values tied on LCV score.
- Use a seed for reproducible pseudo-random ordering.

Randomized ordering still **preserves completeness** if it only permutes considered candidates without silently dropping any. However, it makes first-solution order and performance less predictable.

For learning, testing, and systems requiring deterministic output, define explicit tie-breakers:

- Smallest MRV.
- Largest degree.
- Smallest variable index.
- Smallest LCV impact.
- Smallest numeric value.

In the CSP program above, this policy is explicitly encoded in the variable selection loop and value comparator. **Do not rely on `HashMap` iteration order** for fixed tie-breaking.

## 17. Common Mistakes and How to Fix Them

### 17.1. Confusing Variable Selection with Value Selection

MRV decides **which variable X**; LCV decides **which value v for X**. Saying "MRV tries blue first" without stating which variable is being colored conflates the two decisions.

### 17.2. Using Initial Domain Instead of Remaining Domain

After assignments, domains shrink. If MRV compares initial domain sizes, it ignores current state; compute or maintain remaining domains consistently.

### 17.3. Pruning Values with Poor LCV Scores

LCV only orders choices; it is not an elimination criterion. Dropping "bad" values without a safety proof can lose the unique solution.

### 17.4. Not Handling Empty Domains

If an unassigned variable has no values left, the branch has no solution. Backtrack and undo rather than continuing to assign other variables.

### 17.5. Forgetting to Undo Assignments

After recursing on a branch, the chosen variable must return to **unassigned state** before trying another value. Otherwise subsequent trials are polluted by the prior branch.

### 17.6. Forgetting to Undo Propagation

If forward checking/AC-3 removes candidates from multiple domains, restore all changes, not just clearing the assignment of the tested variable.

### 17.7. Computing LCV via Temporary Trials Without Rollback

When scoring impact of X=a, restore X to unassigned and restore all modified domains before scoring X=b. A comparator with un-reverted side effects makes results depend on comparison call order.

### 17.8. Counting Already-Assigned Variables in Degree

To break MRV ties by future impact, count **unassigned neighbors**. Counting static degree is a different heuristic that can be used, yet does not match the *dynamic degree* concept described.

### 17.9. Using MRV with Semantically Wrong Checks

In N-Queens, if assigning rows in arbitrary order, the safety check must compare against **all assigned rows**; a check inspecting only lower-indexed rows is no longer valid.

### 17.10. Stopping at the First Solution and Calling It Optimal

The first valid solution need not have the best objective value. Finding the optimum requires exploring or pruning with an appropriate bound.

### 17.11. Pruning by an Unsafe Estimate

Branch-and-bound requires a **true upper bound** for maximization or **true lower bound** for minimization. A profit estimate that "looks high" yet can occasionally fall below the actual optimum must never be used to prune.

### 17.12. Forgetting Lexicographically Smallest Requirements

MRV may find a solution fast yet does not guarantee the first solution is lexicographically smallest in input variable order. If the problem mandates output order, enforce it or design separate sorting/comparison.

### 17.13. Reporting Speed Using Only Node Counts

If a heuristic cuts nodes by 10% while multiplying domain checks per node several-fold, total runtime can worsen. Measure `calls`, `tries`, `constraintChecks`, and wall-clock time for realistic comparisons.

### 17.14. Not Validating Initial CSP Data

A Sudoku already containing duplicate digits in a given row is not a valid puzzle. A graph coloring with an empty initial domain is immediately unsolvable. Good variable ordering cannot fix **inconsistent input**.

### 17.15. Relying on Non-Deterministic Iteration Order

Using `HashSet`/`HashMap` for candidates can vary traversal order. For reproducible output, sort or use an explicit specified ordering structure.

### 17.16. Treating MRV as Having Polynomial Guarantees

On hard problems, any ordering can still yield an exponential search tree. MRV/LCV are helpful heuristics, not guarantees that general CSPs become easy.

## 18. Fairly Testing Variable/Value Orderings

### 18.1. Three Test Categories

**Correctness:**

- Every printed solution satisfies initial domains and all constraints.
- Every required variable is assigned exactly once.
- Never return a solution while unassigned variables remain.
- Heuristic and fixed versions yield the **exact same solution set** when full enumeration is required.

**Undo:**

- Re-running from initial state gives identical results.
- After a failing branch, every assignment/domain/trail returns to its exact pre-branch state.
- MRV/LCV scoring functions leave no side effects.

**Performance:**

- `calls`: number of search nodes/calls visited.
- `tries`: number of trial value assignments.
- `pruned`: number of branches cut by sound rules.
- `constraintChecks`, `domainRecomputations`, `propagationSteps`: actual heuristic overhead.
- Wall-clock runtime on the **same input, same machine, same measurement method**, with warmup and multiple runs for Java microbenchmarks.

### 18.2. Edge Cases

| Scenario | Expectation |
|---|---|
| Zero variables | **One empty assignment** if all constraints hold |
| One variable, one value | One solution if value is valid |
| One variable with empty domain | No solution |
| Two variables `A!=B`, both having only value 1 | No solution |
| Two independent variables, 2 values each | `2×2=4` solutions |
| CSP with multiple solutions | Orderings can change first solution, never the solution set |
| CSP with unique solution | Every complete strategy returns that exact solution |
| Variable with singleton domain | MRV typically prioritizes it |
| Two variables tied on MRV, differing in degree | Degree picks the one with more unassigned neighbors |
| Two values tied on LCV | Tie-break order must be deterministic if reproducibility is required |
| All solutions eliminated by validity checks | Must not report a solution |
| Optimization with two tied optimal solutions | Pruning `bound<=best` is wrong if **both** must be listed |

### 18.3. Independent Oracle for Small CSPs

For the four variables in Section 7, list all combinations of initial domains:

- A has 3 values, B has 2, C has 2, D has 3 ⇒ **36 raw assignments**.
- Filter by the four `!=` constraints.
- Exactly **6 solutions**.

Compare solution sets from fixed and MRV/LCV solvers against the 36-assignment oracle. If solutions are missing or extra, the bug is not ordering performance but **backtracking correctness/validity**.

For N-Queens `n=4`, there are **2 solutions**; for 4×4 Sudoku in Section 11, **1 solution**. These results help test implementations yet do not prove general correctness; proof rests on traversal invariants and sound pruning rules.

## 19. Self-Practice Exercises and Answers

### Exercise 1 — MRV Variable Selection

Unassigned variables X,Y,Z have 4,1,3 remaining values respectively. Which variable does MRV choose?

**Answer:** Y, because its current domain has one value, the fewest among the three.

### Exercise 2 — Breaking Ties with Degree

A and B both have 2 remaining values. A has 5 unassigned neighbors, B has 2. Which variable does MRV + degree choose?

**Answer:** A, because MRV ties and A constrains more unassigned variables.

### Exercise 3 — LCV Impact

Variable X has two values p,q. Trying p causes neighbors to lose 7 choices; trying q loses only 3. Which value is tried first?

**Answer:** q by LCV, since impact=3 is smaller than 7. This does not prove branch q definitely has a solution.

### Exercise 4 — Four-Variable CSP

With `A∈{1,2,3}`, `B∈{1,2}`, `C∈{2,3}`, `D∈{1,2,3}` and constraint edges A−B, A−C, B−C, C−D, which variable is picked initially by MRV + degree?

**Answer:** C. B and C tie with domain size 2, yet C has 3 unassigned neighbors while B has 2.

### Exercise 5 — LCV After Choosing C

For the CSP in Exercise 4, between `C=2` and `C=3`, which value does LCV try first?

**Answer:** `C=3`. Total impact on A/B/D is 3 for C=2, whereas 2 for C=3.

### Exercise 6 — Different First Solutions

For N-Queens n=4 with increasing row order, trying columns ascending vs. descending yields different first solutions. Why do full solution counts remain equal?

**Answer:** Ordering merely permutes value branches; both explore all valid placements, yielding the same two solutions regardless of whether `[1,3,0,2]` or `[2,0,3,1]` comes first.

### Exercise 7 — Forgetting Undo

In graph coloring, after trying `A=red`, the solver removes red from B's domain; the branch fails and unassigns A, yet forgets to restore red to B's domain. Consequence?

**Answer:** Later branches may miss a valid value of B, causing the solver to omit solutions. Copy domains or use an undo log with full rollback.

### Exercise 8 — Proving Completeness

At a node, the algorithm chooses any variable X and tries all legal values of X sequentially. Why is a complete solution T never missed merely by changing variable order?

**Answer:** T assigns a value `T[X]` in X's domain. That branch is tried, and sound pruning only eliminates unsolvable branches, so a branch containing T exists. Induction on unassigned variable count completes the proof.

### Exercise 9 — Lexicographically Smallest Solution

A problem asks for the smallest satisfying assignment in `[A,B,C]` order. Should one use arbitrary MRV and stop at the first solution?

**Answer:** No guarantee. MRV's first solution may differ from lexicographical order; design appropriate output ordering or search/compare to obtain the smallest.

### Exercise 10 — Branch-and-Bound

In maximization, incumbent is 20, and a branch has a proven upper bound of 18. Can the branch be pruned?

**Answer:** Yes, because even the best completion cannot exceed 18, below 20. However, a **guess** rather than a proven bound is insufficient reason to prune.

### Exercise 11 — Pruning When Tied with Incumbent

In maximization, a branch's bound equals incumbent. If required to **list all optimal solutions**, should we prune with `bound<=incumbent`?

**Answer:** No, because the branch could contain another solution **strictly equaling** incumbent. Enumerating all optimal solutions requires searching and recording all branches able to reach the optimum.

### Exercise 12 — Counting Raw Combinations

Four variables have initial domain sizes 3,2,2,3. Ignoring constraints, how many complete assignments exist?

**Answer:** `3×2×2×3=36`. MRV/LCV do not make mathematical assignments disappear; they only help prune impossible assignments earlier.

### Exercise 13 — Sudoku MRV

In 4×4 Sudoku, one cell has only one legal digit left, while others have 2–4 digits. Which cell should MRV pick?

**Answer:** The cell with only one digit. If propagation produces a cell with an empty domain, backtrack immediately.

### Exercise 14 — Heuristic Overhead

On the same puzzle, MRV cuts nodes from 1000 to 900 yet domain checks cost 5× more per node. Can we conclude MRV is faster?

**Answer:** No. Node count is only one metric; account for per-node cost and measure actual time. Benefit depends on constraint check counts and data structures.

### Exercise 15 — Priority Selection for Optimization

In the W0/W1/W2 assignment problem, trying each worker's highest-profit job first produces solution 24 early. What guarantees the algorithm always returns the optimum?

**Answer:** Branch-and-bound continues exploring unpruned branches and prunes only via a **valid upper bound** unable to beat incumbent. Profit order only helps obtain a strong incumbent sooner.

## 20. Checklist for Applying to a New Backtracking Problem

1. **Define the goal:** one solution, all solutions, lexicographically smallest, or optimal?
2. **Identify variables:** which decisions must be assigned?
3. **Define each variable's domain:** fixed or changing with assigned variables?
4. **Write constraints clearly:** partially checkable or only upon completion?
5. **Decide variable ordering:** static, dynamic MRV, degree tie-break, or domain-specific strategy?
6. **If using MRV, are remaining domains computed accurately from current state?**
7. **If a domain is empty, does pruning backtrack safely immediately?**
8. **Decide value ordering:** ascending, descending, LCV, high profit, or problem-specific priority?
9. **Does the heuristic only order candidates without dropping any without proof?**
10. **After assigning, are all relevant constraints checked?**
11. **Is appropriate forward checking/propagation used?** If yes, is rollback complete?
12. **When backtracking, do all variables/domains/caches/trails return to exact prior state?**
13. **If lexicographically smallest is needed, does search order match the requirement?**
14. **If optimizing, is the pruning bound genuinely safe?**
15. **Are tie-break rules defined for reproducible runs?** When randomizing, is the seed saved?
16. **Can complexity still be exponential?** Never mistake heuristics for polynomial-time proofs.
17. **Tested edge inputs?** Empty domain, singleton domain, zero variables, no solution, multiple solutions, contradictory input.
18. **Compared solution set with an oracle on small cases?** Not just checking the first solution.
19. **Measured both node count and MRV/LCV overhead?** Benchmark across varied datasets.
20. **When changing variable order, are validity functions still correct?** Especially N-Queens or helpers assuming "earlier variables only".

**Key Takeaway:** variable ordering decides **which variable to solve first**; value ordering decides **which option to try first**. MRV and degree aim to uncover tight constraints early, while LCV aims to preserve choices for later steps. Heuristics can dramatically shift when solutions are found and how many nodes are visited, yet **must never discard values/branches solely for low heuristic scores**. Soundness and completeness come from exploring all feasible branches, sound checking/pruning, and **accurate state undo**.
