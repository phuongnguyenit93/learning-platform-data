# Eliminating Symmetric States in Backtracking

## 1. Why Does Backtracking Need Symmetry Recognition?

**Backtracking** traverses a tree of decisions, tries adding choices, checks constraints, and then undoes to explore other branches. It is useful for permutations, combinations, N-Queens, graph coloring, set partitioning, tiling, and many combinatorial search problems. Its drawback is that branch counts can grow exponentially or factorially.

One source of waste is that **multiple branches actually represent the same solution under the problem's notion of equivalence**. For example, with values `[1,1,2]`, if the two `1`s are treated as **value-indistinguishable**, swapping "the first 1" and "the second 1" does not produce a new value permutation.

Similarly, a queen placement on a square chessboard can be **reflected or rotated** into another placement. If the problem asks for **one representative per symmetry class**, exploring and storing all symmetric copies is unnecessary.

**Symmetry breaking** means imposing a rule to choose a **canonical representative**, so equivalent states/solutions are not counted or explored redundantly.

Most important principle:

> **Two states looking similar does not mean they may be merged. Elimination is allowed only when the transformation preserves validity, objective value, and the problem's own definition of "two solutions are the same".**

If the problem requires **enumerating all labeled solutions**, dropping symmetric solutions loses valid answers. If required to **count all solutions**, keeping only one representative also miscounts unless accounting for each symmetry class's exact size.

This lesson progresses from an easily verified example (permutations with repeated values) to a geometric example (N-Queens), accompanied by a runnable Java 17 program, proofs of elimination rules, and cross-verification tests.

## 2. Exact Definitions: Symmetries, Orbits, and Canonical Representatives

Let `S` be the set of **valid** solutions. A transformation `g:S\to S` is a symmetry of the problem if it maps every valid solution to another valid solution while preserving all information the problem requires keeping.

In many problems, symmetries form a **transformation group `G`**: containing identity, compositions, inverses, and satisfying associativity, acting on `S`.

Two solutions `x,y` are **symmetric equivalent** if there exists `g\in G` such that:

\[
y=g(x).
\]

The **orbit** of `x` is:

\[
\operatorname{Orb}(x)=\{g(x)\mid g\in G\}.
\]

The orbit contains all representations reachable from `x` via the recognized symmetries. A canonical representative can be the smallest element of the orbit under a fixed total order:

\[
\operatorname{canon}(x)
=\min_{\text{lex}}\{g(x)\mid g\in G\}.
\]

If two solutions belong to the same orbit, their transformation sets coincide, so their **canonical keys** match. If they belong to different orbits and the canonical key encodes the full state, their keys differ.

### Clarify What the Problem Wants Counted

| Required output | Keep one representative per orbit? | Notes |
|---|---|---|
| Only check whether a solution **exists** | Yes, if symmetry preserves feasibility and the rule keeps ≥1 representative | One representative suffices to prove existence |
| Find **one** optimal solution | Yes, if symmetry preserves **objective value** and keeps ≥1 optimal representative | Invalid when weights break symmetry |
| Enumerate solutions **up to symmetry** | Yes | This is literally deduplication by orbit |
| Count symmetry equivalence classes | Yes | Count distinct canonical keys |
| Count **all** labeled/positional solutions | Not by counting representatives alone; multiply by each **orbit size** | Not always uniformly 2, 4, or 8 |
| Enumerate **every** full solution | Never drop arbitrarily | Can generate representatives, expand symmetries, and deduplicate if needed |

Renaming labels can be a symmetry for **unlabeled** problems, yet invalid when output must include **individual item IDs**. Reflection can be valid on an empty board, yet invalid if the board has asymmetric obstacles or varying cell weights.

### Symmetry, Output Duplication, and Equal-Value States Are Different

- **Symmetry:** an invertible valid transformation exists preserving problem structure.
- **Output duplication:** two branches produce the same answer object under the equality rule; e.g., the same value sequence from picking equal-value indices in different orders.
- **Equal objective value:** two solutions both score `10` yet may be completely unrelated by any symmetry.
- **Equivalent memoization state:** two branches share identical future feasibility and value structure, allowing DP/memoization merging even without geometric symmetry.

Never prune a branch solely because its **current value equals** another branch's value. Merging requires proving **future behavior** is also equivalent under the problem's objective.

## 3. Basic Example: Permutations with Equal Values

Given value array:

```text
a = [1, 1, 2]
```

If the two `1`s at two positions are treated as **labeled objects**, there are `3! = 6` index permutations:

```text
Using 1a, 1b, 2 to distinguish the two indices:
1a 1b 2
1a 2 1b
1b 1a 2
1b 2 1a
2 1a 1b
2 1b 1a
```

If output distinguishes only **values** and treats `1a` and `1b` identically, those permutations yield only **three distinct value sequences**:

```text
[1, 1, 2]
[1, 2, 1]
[2, 1, 1]
```

For `a=[1,1,2,2]`:

- Distinguishing indices: `4!=24` index permutations.
- Value sequences only: `4!/(2!\cdot2!)=6` unique permutations.

General formula for value groups with frequencies `c_1,c_2,\ldots,c_r`, summing to `n`:

\[
\text{number of unique value permutations}
=\frac{n!}{c_1!\,c_2!\cdots c_r!}.
\]

This is the number of **representatives** when equal-value positions can be swapped freely. Each unique value permutation corresponds to `c_1!c_2!\cdots c_r!` index permutations when copies are labeled.

## 4. Symmetry-Breaking Rule for Generating Unique Permutations

We can **block redundant branches while building solutions**, instead of generating all `n!` leaves and filtering with a `HashSet`.

### Preparation

1. **Sort** a copy of the value array ascending.
2. Use `used[i]` to track whether element at index `i` in the sorted copy is used on the current path.
3. Use `path[depth]` to record the sequence being built.
4. At each depth, try each unused index; after placing a value, recurse to the next step and **undo**.

Key skip condition:

```java
if (i > 0 && values[i] == values[i - 1]
        && !used[i - 1]) {
    continue;
}
```

Meaning: if the current element has the **same value as its immediate predecessor** in the sorted array, yet the predecessor **has not been used** in the current branch, disallow choosing the later element first.

### Why Does This Rule Eliminate Exactly the Symmetry?

Suppose copies of value `v` occupy indices `p,p+1,\ldots,q` in the sorted array. A **value** sequence is unchanged by swapping copies of `v`. We pick a canonical rule:

> Copies of the same value may enter `path` only in increasing index order.

Any index permutation violating this rule can relabel copies of `v` into an index permutation **following the canonical order** without changing the **value sequence**. Hence every value sequence retains **at least one** representative path.

Conversely, for a fixed value sequence, the order of picking equal-value indices is uniquely fixed. No two distinct index permutations can yield the same value sequence by swapping those copies. Hence each value sequence has **at most one** representative path.

Combining both directions: the algorithm generates each distinct value permutation **exactly once**.

### Why Must `!used[i-1]` Be Checked?

The following condition is **wrong**:

```java
// WRONG: skips every copy after the first, regardless of used state.
if (i > 0 && values[i] == values[i - 1]) {
    continue;
}
```

It never allows using the second `1` in `[1,1,2]`, losing all length-3 permutations containing two `1`s.

The right condition blocks only **picking a later copy before an earlier copy**. When `used[i-1]==true`, the current copy is permitted so full multiplicity is used.

### Check and Undo Order

```text
sort(values)
used[*] = false

backtrack(depth):
    if depth == n:
        record a permutation
        return

    for i = 0..n-1:
        if used[i]: continue
        if i>0 and values[i]==values[i-1] and not used[i-1]:
            continue

        used[i] = true
        path[depth] = values[i]
        backtrack(depth+1)
        used[i] = false
```

With `[1,1,2]`, at depth `0`, the second `1` is blocked because the first is unused. Once the first is chosen, the second is permitted at subsequent depths. Thus all three sequences from Section 3 appear.

**Distinguish level-local duplicate skipping from rejecting a branch because "this value was seen somewhere before".** A global `HashSet` blocking every occurrence of value `1` prevents placing two `1`s in the same sequence. Positional `used[]` or per-level tracking is essential.

## 5. Two Deduplication Levels: Early Symmetry Breaking vs. Leaf Canonicalization

Two common approaches exist.

### 5.1. Symmetry Breaking During State Expansion

For example, permutations checking `used[i-1]` before recursing. Eliminated branches are **never explored**, saving both internal nodes and leaves.

Pros:

- Often much faster when duplicate groups are large.
- No need to store the entire output set just to detect duplicates.
- Once the canonical rule is proven, solution counts are easy to verify.

Risk: an overly aggressive prune can eliminate **all** ways to reach a valid solution. One must prove: **every equivalence class retains at least one representative branch**.

### 5.2. Generate Solutions Then Canonicalize/Deduplicate at Leaves

In many geometric problems, enforcing canonicality on partial states is difficult. A semantically safe method is:

1. Generate a **complete, valid solution**.
2. Compute all applicable symmetry transformations.
3. Take the **canonical key** of the orbit (e.g., smallest representation under a fixed order).
4. Insert the key into a `HashSet`.
5. Number of distinct keys equals **number of solution classes up to symmetry**.

Example:

```text
canonical(solution) =
    minLex(transform_0(solution),
           transform_1(solution),
           ...
           transform_7(solution))

uniqueCanonicalKeys.add(canonical(solution))
```

Pros: easy to describe and verify on problems like N-Queens; no need to prove pruning on incomplete prefixes.

Cons: still generates **every valid leaf** before deduplicating, and the key set can consume large memory. **Leaf deduplication reduces retained results, not necessarily visited search nodes.**

### 5.3. Why Canonicalizing Partial States Needs Care

A rotation/reflection maps one complete board configuration to another complete configuration. However, rotating a **partial prefix placed top-down by row** can move placed queens into **unprocessed rows**. The transform does not necessarily preserve prefix structure at the same depth.

Therefore, never arbitrarily enforce:

```text
If partialBoard > mirror(partialBoard) then prune immediately.
```

unless that comparison is proven **compatible with step-by-step construction** and every orbit of complete solutions retains a surviving prefix. Global lexicographic symmetry-breaking constraints can sometimes be built, yet require bespoke proof rather than arbitrary partial-array comparisons.

## 6. N-Queens: Vertical-Axis Reflection Symmetry

In **N-Queens**, place `n` queens on an `n\times n` board so no two share a row, column, or diagonal. A common backtracking approach places **one queen per row**, from row `0` to `n-1`.

Represent a solution as an array:

```text
queenCol[row] = column of the queen on row row
```

Two queens at `(r_1,c_1)` and `(r_2,c_2)` conflict if sharing a column or:

\[
|r_1-r_2|=|c_1-c_2|.
\]

When placing in ascending row order, check three marker arrays:

- `usedColumn[c]`: column already has a queen.
- `usedDiagDown[r-c+n-1]`: diagonal with fixed `r-c`.
- `usedDiagUp[r+c]`: diagonal with fixed `r+c`.

### Vertical Reflection

The reflection:

\[
(r,c)\longmapsto(r,n-1-c)
\]

maps a valid N-Queens configuration to another valid N-Queens configuration. It preserves queen count, rows, and non-attacking relations. Applying it twice returns the original configuration.

Specifically, the column of the **first-row queen** changes from `c` to `n-1-c`. Hence we can:

- Explore only **columns in the left half** of the first row.
- Count solutions under those branches: call this `leftCount`.
- Reflect each solution to obtain its right-half counterpart, since columns `c` and `n-1-c` pair symmetrically.
- If `n` is **odd**, a **center** column `c=n/2` reflects onto itself; explore this branch separately: call this `centerCount`.

Exact formula to **count all positional solutions**:

\[
\boxed{\text{allCount}=2\cdot\text{leftCount}+\text{centerCount}}.
\]

For even `n`, no center column exists, so `centerCount=0`.

### Example Counts Table

| n | Total full solutions | `leftCount` | `centerCount` | `2\cdot left+center` |
|---:|---:|---:|---:|---:|
| 1 | 1 | 0 | 1 | 1 |
| 4 | 2 | 1 | 0 | 2 |
| 5 | 10 | 4 | 2 | 10 |
| 8 | 92 | 46 | 0 | 92 |

This is the **count of coordinate-distinct placements**, not the number of equivalence classes under all rotations/reflections.

### Crucial Caveat When n Is Odd

Suppose `n=5`. Two solutions with the first queen in center column `2` can still be **two distinct mirror-image configurations**. Having the first queen centered does not make the **entire board** mirror-invariant.

Therefore:

- The center branch must be **counted once in full** in `2\cdot leftCount+centerCount`.
- `leftCount+centerCount` is merely the **number of solutions under the explored first-row branches**, **not necessarily** the number of reflection orbits.
- Do not assume "left half plus center branch" enumerates exact one-per-class representatives when `n` is odd, because symmetric pairs can still occur inside the center branch itself.

Distinguish **shrinking the search tree to deduce total solutions** from **counting symmetry-inequivalent solutions**. Those are two different goals.

### Why Doesn't Multiplying by 2 Double-Count the Left Half?

For every solution whose first queen is at `c<n/2`, its reflection has its first queen at `n-1-c>n/2`, so it **does not belong to the left-half branches** explored. Reflection is a bijection, since applying it twice restores the original. Thus counting the left half and multiplying by `2` is exact for off-center columns.

When `n` is odd, solutions with the first queen in the center column keep the same **first column** under reflection, so they must not be multiplied by `2`; they are already accounted for in `centerCount`. This illustrates carefully handling **symmetry-fixed states**.

## 7. Full Rotation and Reflection Symmetry: The 8-Element Group D4

A square board is also symmetric under:

- `0^\circ` rotation (identity).
- `90^\circ`, `180^\circ`, `270^\circ` rotations.
- Reflecting across an axis, then applying those four rotations.

Altogether there are **8 transformations** forming the square's symmetry group, commonly called **`D_4`** (some texts write `D_8` for the 8-element group). To avoid notation confusion, this lesson refers to **"the 8 symmetries of a square board"**.

Clockwise `90^\circ` rotation:

\[
(r,c)\mapsto(c,n-1-r).
\]

Vertical reflection:

\[
(r,c)\mapsto(r,n-1-c).
\]

Combining these generates all 8 transformations. For any complete `board`, we generate 8 views `board_t`, each encoded as a `queenCol` array. Take the smallest representation under a **consistent** total order as the canonical key.

### Fundamental Solutions Do Not Equal `allCount/8` in General

A **fundamental solution** in N-Queens is an equivalence class treating rotated/reflected configurations as identical.

An orbit can contain **fewer than 8 distinct configurations** if some symmetries leave that configuration unchanged. Thus one cannot simply divide full solutions by `8`.

Examples:

| n | Total full solutions | Fundamental solutions (up to 8 symmetries) |
|---:|---:|---:|
| 1 | 1 | 1 |
| 4 | 2 | 1 |
| 5 | 10 | 2 |
| 8 | 92 | 12 |

For `n=8`, `92/8=11.5` is not even an integer, while fundamental count is **12**. That immediately refutes "just divide by eight".

In group theory, orbit size equals:

\[
|\operatorname{Orb}(x)|=\frac{|G|}{|\operatorname{Stab}(x)|},
\]

where `Stab(x)` is the stabilizer subgroup of transformations fixing `x`. With an 8-element group, orbit sizes divide `8` depending on each solution's internal symmetry.

**Important:** `n=5` has `10` full solutions yet only `2` fundamental classes. Both numbers differ completely from `leftCount+centerCount=6` in first-column branch reduction. Never lump these three quantities together under "unique solutions".

## 8. Complete Java 17+: Multiset Permutations, N-Queens Mirror Reduction, Canonical D4

The program includes independent parts:

1. Generate **unique value permutations** after sorting and using `used[]` + duplicate skip condition.
2. Count **index permutations** via `n!` to show naive leaf count when every position is labeled.
3. Count all N-Queens solutions via row–column–diagonal backtracking.
4. Compute `leftCount`, `centerCount`, `expandedTotal` via vertical reflection symmetry.
5. Count **fundamental solutions** by canonicalizing each full solution across 8 symmetries and inserting keys into a `HashSet`.

The program uses `long` counts; for very large `n`, time, memory, and count range all have limits. Examples run small `n` values `1,4,5,8`. N-Queens enforces `1<=n<=14` as a practical demo limit; that limit is **not** a theorem of the problem.

**File name:** `SymmetryBreakingDemo.java`.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;
import java.util.function.Consumer;

public final class SymmetryBreakingDemo {
    private SymmetryBreakingDemo() {
    }

    // 1. Generate unique VALUE permutations, not distinguishing
    // equal elements at different indices.
    public static List<List<Integer>> uniquePermutations(int[] input) {
        Objects.requireNonNull(input, "input");

        int[] values = Arrays.copyOf(input, input.length);
        Arrays.sort(values);

        boolean[] used = new boolean[values.length];
        int[] path = new int[values.length];
        List<List<Integer>> answers = new ArrayList<>();

        permute(values, used, path, 0, answers);
        return answers;
    }

    private static void permute(
            int[] values, boolean[] used, int[] path,
            int depth, List<List<Integer>> answers) {
        if (depth == values.length) {
            List<Integer> result = new ArrayList<>();
            for (int value : path) {
                result.add(value);
            }
            answers.add(result);
            return;
        }

        for (int i = 0; i < values.length; i++) {
            if (used[i]) {
                continue;
            }
            if (i > 0 && values[i] == values[i - 1]
                    && !used[i - 1]) {
                continue;
            }

            used[i] = true;
            path[depth] = values[i];
            permute(values, used, path, depth + 1, answers);
            used[i] = false;
        }
    }

    // Leaf count if every position is labeled: n!, for n<=20.
    public static long labeledPermutationLeaves(int n) {
        if (n < 0 || n > 20) {
            throw new IllegalArgumentException(
                "factorial must fit in long"
            );
        }
        long answer = 1L;
        for (int i = 2; i <= n; i++) {
            answer = Math.multiplyExact(answer, i);
        }
        return answer;
    }

    public record MirrorReport(
            long leftCount,
            long centerCount,
            long exploredCandidates,
            long expandedTotal) {
    }

    private static void checkBoardSize(int n) {
        if (n < 1 || n > 14) {
            throw new IllegalArgumentException(
                "this demo supports 1..14 queens"
            );
        }
    }

    // One queen per row. Three boolean arrays check cols/diags.
    private static void searchQueens(
            int row, int n,
            boolean[] usedColumn,
            boolean[] usedDiagDown,
            boolean[] usedDiagUp,
            int[] queenCol,
            Consumer<int[]> onSolution) {
        if (row == n) {
            onSolution.accept(queenCol);
            return;
        }

        for (int col = 0; col < n; col++) {
            int down = row - col + n - 1;
            int up = row + col;
            if (usedColumn[col]
                    || usedDiagDown[down]
                    || usedDiagUp[up]) {
                continue;
            }

            usedColumn[col] = true;
            usedDiagDown[down] = true;
            usedDiagUp[up] = true;
            queenCol[row] = col;

            searchQueens(
                row + 1, n, usedColumn, usedDiagDown,
                usedDiagUp, queenCol, onSolution
            );

            usedColumn[col] = false;
            usedDiagDown[down] = false;
            usedDiagUp[up] = false;
        }
    }

    private static void visitAllQueens(
            int n, Consumer<int[]> onSolution) {
        boolean[] columns = new boolean[n];
        boolean[] down = new boolean[2 * n - 1];
        boolean[] up = new boolean[2 * n - 1];
        int[] board = new int[n];

        searchQueens(
            0, n, columns, down, up, board, onSolution
        );
    }

    // Count all solutions without symmetry breaking.
    public static long countAllQueens(int n) {
        checkBoardSize(n);
        long[] total = {0L};
        visitAllQueens(n, board -> total[0]++);
        return total[0];
    }

    // Consider only solutions with first queen at a fixed column.
    private static long countFirstColumn(int n, int firstCol) {
        boolean[] columns = new boolean[n];
        boolean[] down = new boolean[2 * n - 1];
        boolean[] up = new boolean[2 * n - 1];
        int[] board = new int[n];

        columns[firstCol] = true;
        down[n - 1 - firstCol] = true;
        up[firstCol] = true;
        board[0] = firstCol;

        long[] total = {0L};
        searchQueens(
            1, n, columns, down, up, board,
            candidate -> total[0]++
        );
        return total[0];
    }

    // Count using vertical-axis reflection symmetry.
    public static MirrorReport countUsingMirror(int n) {
        checkBoardSize(n);
        long leftCount = 0L;

        for (int col = 0; col < n / 2; col++) {
            leftCount += countFirstColumn(n, col);
        }

        long centerCount = (n % 2 == 1)
            ? countFirstColumn(n, n / 2)
            : 0L;

        long explored = leftCount + centerCount;
        long total = 2L * leftCount + centerCount;
        return new MirrorReport(
            leftCount, centerCount, explored, total
        );
    }

    // Encode a complete configuration into a canonical key under
    // 8 transforms: optional reflection, then 0/90/180/270 rotations.
    private static String canonicalD4(int[] board) {
        int n = board.length;
        String best = null;

        for (int reflection = 0; reflection < 2; reflection++) {
            for (int turns = 0; turns < 4; turns++) {
                int[] transformed = new int[n];

                for (int row = 0; row < n; row++) {
                    int r = row;
                    int c = board[row];

                    if (reflection == 1) {
                        c = n - 1 - c;
                    }
                    for (int t = 0; t < turns; t++) {
                        int newR = c;
                        int newC = n - 1 - r;
                        r = newR;
                        c = newC;
                    }
                    transformed[r] = c;
                }

                String key = Arrays.toString(transformed);
                if (best == null || key.compareTo(best) < 0) {
                    best = key;
                }
            }
        }
        return best;
    }

    // Count solution classes under all 8 D4 symmetries.
    // This is leaf deduplication, not early branch pruning.
    public static int countFundamentalQueens(int n) {
        checkBoardSize(n);
        Set<String> canonicalKeys = new HashSet<>();
        visitAllQueens(
            n, board -> canonicalKeys.add(canonicalD4(board))
        );
        return canonicalKeys.size();
    }

    public static void main(String[] args) {
        int[] first = {1, 1, 2};
        List<List<Integer>> permutations =
            uniquePermutations(first);

        System.out.println("Multiset [1,1,2]: " + permutations);
        System.out.println("Labeled leaves [1,1,2]: "
            + labeledPermutationLeaves(first.length));
        System.out.println("Unique value permutations: "
            + permutations.size());

        int[] second = {1, 1, 2, 2};
        System.out.println("Multiset [1,1,2,2] unique: "
            + uniquePermutations(second).size());
        System.out.println("Labeled leaves [1,1,2,2]: "
            + labeledPermutationLeaves(second.length));

        for (int n : new int[] {1, 4, 5, 8}) {
            long all = countAllQueens(n);
            MirrorReport mirror = countUsingMirror(n);
            int fundamental = countFundamentalQueens(n);

            if (all != mirror.expandedTotal()) {
                throw new AssertionError(
                    "Mirror formula mismatch for n=" + n
                );
            }

            System.out.println(
                "NQueens n=" + n
                + ": all=" + all
                + " mirrorCandidates="
                + mirror.exploredCandidates()
                + " expanded=" + mirror.expandedTotal()
                + " D4Fundamental=" + fundamental
            );
        }

        boolean rejected = false;
        try {
            countAllQueens(0);
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        System.out.println("Invalid n rejected: " + rejected);
    }
}
```

Compile and run with **JDK 17 or newer**:

```bash
javac -encoding UTF-8 SymmetryBreakingDemo.java
java SymmetryBreakingDemo
```

**Exact output:**

```text
Multiset [1,1,2]: [[1, 1, 2], [1, 2, 1], [2, 1, 1]]
Labeled leaves [1,1,2]: 6
Unique value permutations: 3
Multiset [1,1,2,2] unique: 6
Labeled leaves [1,1,2,2]: 24
NQueens n=1: all=1 mirrorCandidates=1 expanded=1 D4Fundamental=1
NQueens n=4: all=2 mirrorCandidates=1 expanded=2 D4Fundamental=1
NQueens n=5: all=10 mirrorCandidates=6 expanded=10 D4Fundamental=2
NQueens n=8: all=92 mirrorCandidates=46 expanded=92 D4Fundamental=12
Invalid n rejected: true
```

### Reading the Program Output

- `[1,1,2]` has six **index** permutations, yet only three **value** permutations; the three sequences print in lexicographical order because the array is sorted before backtracking.
- `[1,1,2,2]` has `24` index permutations and `6` unique value permutations.
- With `n=4`, there are two N-Queens solutions; exploring the left half of the first row gives **one** solution, and reflection gives the other.
- With `n=5`, there are `4` solutions in the left-half branches and `2` in the center column, totaling `2\cdot4+2=10`. However, `mirrorCandidates=6` is **not** the number of fundamental solutions.
- With `n=8`, there are `92` full solutions, `46` under left-half branches, and `12` solution classes under all eight rotations/reflections.
- `n=1` has one queen in the center of the board; checking the center branch and symmetries must keep `1`, never arbitrarily multiplying by `2` or `8`.
- `countFundamentalQueens` traverses full solutions and canonicalizes them; it reduces **output keys**, **not** the number of N-Queens leaves inspected.

### Explaining the Canonical N-Queens Code

Each solution uses array `board[row]=col`. Under each transformation, the program builds `transformed[newRow]=newCol`, preserving one queen per row. It then uses `Arrays.toString` to form an **unambiguous key** for the index array. `String.compareTo` defines a total order over these keys; it is **not required** to match numerical lexicographical order over arrays. What matters is a **consistent** comparison across all eight images of each orbit.

Once a solution is rotated/reflected, further symmetries still produce the **exact same set of eight images** (group property). Hence two solutions in the same symmetry class share the same smallest key and are merged by `HashSet`.

**Do not retain a reference to the mutating `queenCol` array** as an answer: it is reused and mutated in subsequent steps. In the code, the canonical key is converted at the leaf into an immutable `String`, unaffected by undo operations.

## 9. Correctness Proofs of Two Symmetry-Breaking Techniques

### 9.1. Duplicate-Value Permutations

Let `v` be a value with multiple copies at sorted positions `i_1<i_2<\cdots<i_t`. Swapping equal-value copies **does not change the final value sequence**. For any valid value sequence, there always exists an assignment of copy indices in occurrence order `i_1,i_2,\ldots,i_t`. Thus the rule "use a later copy only after the earlier copy has been used" **never loses** any value sequence.

Conversely, that rule forces the usage order of equal copies. For the same final value sequence, no two distinct copy-index assignments can both satisfy increasing order. Hence each value sequence has **exactly one** path. The condition `i>0 && values[i]==values[i-1] && !used[i-1]` is exact.

### 9.2. Vertical Reflection on N-Queens First Row

Vertical reflection is a bijection from solutions with first queen at column `c` to solutions with first queen at column `n-1-c`. When `c<n/2`, the reflected column lies in the right half. The two sets are disjoint. Thus right-half solution count **equals** left-half solution count.

When `n` is odd, the center column reflects onto itself; solutions with first queen in the center are already in `centerCount`. They must not be multiplied by two. Hence `allCount=2\cdot leftCount+centerCount`.

Note that this proof verifies only **recovering full solution counts via vertical reflection**. It **does not** prove `leftCount+centerCount` equals the number of equivalence classes under reflection or under all eight symmetries.

### 9.3. Canonical Keys Under Eight D4 Symmetries

Let `G` be the set of eight rotations/reflections. If `y=h(x)` for `h\in G`, then:

\[
\{g(y):g\in G\}
=\{g(h(x)):g\in G\}
=\{g(x):g\in G\}.
\]

Because the image sets are identical, their smallest keys are identical. Conversely, if `x` and `y` share the same smallest key, they share a common image in both orbits; applying the inverse transformation maps `x` to `y`, so they belong to the same orbit.

Hence the `HashSet` of canonical keys counts the exact **number of orbits**. Each orbit has at least one solution enumerated by full backtracking, so no orbit is missed.

## 10. When Is Symmetry Breaking Forbidden?

### 10.1. Problem Distinguishes Labels and Object Identities

If an array holds two objects both weighing `1` yet having **IDs A/B**, and the problem asks for orderings of **IDs**, then:

```text
[A, B, C] and [B, A, C]
```

are two distinct results even though their weights are `[1,1,2]`. The permutation rule **holds only when output does not distinguish equal-value copies**.

### 10.2. Asymmetric Weights

If the board has bonus squares, blocked squares, or queens with extra attributes not invariant under reflection, the reflected configuration may have a **different score** or be **invalid**. One must not double left-half counts then.

For instance, an N-Queens board with a blocked square on the left and no matching blocked square on the right: reflection no longer preserves the solution set. **Check symmetry of all constraints, not merely board geometry.**

### 10.3. Problem Asks to Count All Solutions

If asked for the `92` N-Queens placements at `n=8`, returning `12` fundamental solutions is wrong. Clarify whether the specification asks for **all solutions** or **solutions up to symmetry**.

One way to recover all solutions is expanding each canonical representative across symmetries and deduplicating images. Never multiply every orbit by `8` if some solutions are fixed by certain symmetries.

### 10.4. States Look Identical Yet Have Different Futures

In scheduling, two workers with the same current skills yet **different future time-off or quotas** are not interchangeable. Two vertices of the same color sitting at different positions in an asymmetric graph are not equivalent states.

**Proper check:** after swapping, future choice sets, validity conditions, and objective values must map one-to-one. Otherwise deleting a branch can delete the optimal solution.

### 10.5. Incomplete Branches Transformed Out of Search Invariants

With N-Queens placed top-down by row, a `90^\circ` rotation turns "queens placed on the first rows" into "queens placed on some columns", no longer a row prefix. Hence canonicality of **complete solutions** does not automatically give a safe **prefix** prune.

Stronger early pruning requires designing **symmetry-breaking constraints** over the full decision structure, or tracking enough information to prove a representative of every orbit retains a surviving branch.

## 11. Complexity and Trade-Offs

### 11.1. Multiset Permutations

With `n` elements, value frequencies `c_1,\ldots,c_r`, and unique output count `U=n!/\prod c_i!`:

- Sorting array: `O(n\log n)`.
- Every unique permutation of length `n` must be constructed and stored/printed, so output alone is **`\Omega(U n)`**.
- Backtracking at each node can scan up to `n` indices; a handy upper bound for the direct implementation is **`O(n^2 U+n\log n)`** in general, since valid prefixes do not exceed an `O(n)` multiple of leaf count and each node scans `n` choices. This bound is not necessarily tight.
- Working memory (excluding result list): `O(n)` for `used`, `path`, and recursion depth.
- Memory storing all results: **`O(nU)`**. If only counting or streaming, avoid keeping all permutations in RAM.

Compared to generating `n!` index permutations and filtering at leaves, early symmetry breaking shrinks the search tree dramatically when duplicate values abound. When all values are distinct, there is no duplicate-copy symmetry to break, so permutations remain `n!`.

### 11.2. N-Queens

N-Queens backtracking still grows huge as `n` increases. First-row reflection reduces only a fraction of search branches and **does not** make the problem polynomial.

With even `n`, we explore half of the first-row choices and multiply solution count by `2`. With odd `n`, the center branch remains. Actual savings depend on subtree counts and per-subtree cost; never assert runtime is always divided by exact `2`.

- Memory for column/diagonal/board arrays and recursion stack: **`O(n)`**.
- `countAllQueens` and `countUsingMirror` do not need to retain solutions.
- `countFundamentalQueens` uses a `HashSet` holding one key per orbit, needing extra memory proportional to orbit count times `O(n)` key size. Each leaf solution is canonicalized across eight transforms of `n` queens, so canonicalization alone costs **`O(8n)` per solution**; solution counts can still be huge.

If a problem truly demands **only one representative per orbit** and solution count is huge, more sophisticated symmetry-breaking rules are needed to prune the search tree itself. However, one must prove canonical conditions hold **during partial state construction**, never merely assuming it from leaf canonicality.

## 12. Testing and Independent Cross-Verification

Because pruning risks accidentally dropping solutions, tests should compare an **un-broken baseline** against the deduplicated or symmetry-counted version.

### 12.1. Checking Permutations

On short arrays:

1. Generate all `n!` **index** permutations.
2. Map them to **value** sequences and insert into a `HashSet`.
3. Generate with the `used[i-1]` algorithm.
4. Compare the **sets of value sequences**, not merely counts.
5. Verify no two results repeat and each uses the exact input value multiplicities.

Mandatory cases:

```text
[]            -> 1 empty permutation: []
[1]           -> 1
[1,1]         -> 1: [1,1]
[1,1,2]       -> 3
[1,1,2,2]     -> 6
[1,2,3]       -> 6
[2,1,1]       -> exact same three permutations as [1,1,2]
```

**Note:** for an empty array, the result is **one empty permutation** `[[]]` by mathematical convention: there is one way to arrange zero items. Do not confuse `[[]]` with a completely empty result list `[]`.

### 12.2. Checking N-Queens

- Generate all solutions via full backtracking.
- Cross-check total against the reflection formula `2\cdot leftCount+centerCount`.
- For each solution, reflect/rotate and verify it **remains a valid configuration**.
- Compute the canonical key, confirming **all images of the same solution** share the exact same key.
- Count distinct keys for `n=1,4,5,8`, verifying `1,1,2,12`.
- Inspect solutions with first queen in the center column when `n` is odd; ensure the center branch is not doubled.
- Test a variant with **asymmetric** blocked squares to verify reflection is no longer a symmetry of the whole problem.

### 12.3. Constructing Counterexamples for Wrong Pruning Rules

Do not rely solely on random inputs hoping to stumble on bugs. Deliberately design:

- Two equal-value copies that must appear **together in one permutation**.
- Two odd-`n` solutions with first queen in the center column yet remaining rows being mirror images of each other.
- A case where D4 fundamental count is **not divisible by `8`**.
- Objects sharing a value yet having **distinct labels**, making merging wrong.
- Extra constraints breaking left/right symmetry.

One **small counterexample** suffices to refute a faulty pruning rule, whereas many PASS cases only show no bug was hit yet.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating two equal-score states as symmetric | Drops distinct paths with different futures | Prove a transformation preserving the whole problem exists |
| Using value-duplicate rule when items have distinct IDs | Loses labeled results required by spec | Clarify whether output distinguishes indices or values |
| Permutations: skipping all `values[i]==values[i-1]` | Cannot pick all duplicate copies | Add `!used[i-1]` |
| Not sorting before checking adjacent equality | Misses or mis-skips duplicates | Sort a copy before backtracking |
| Using a global value `HashSet` at all depths | Cannot use a value multiple times in one permutation | Use positional `used[]` or per-level sets |
| Forgetting to undo `used[i]=false` | Search tree loses valid branches | Always undo cleanly after recursion |
| Counting `n!` as value permutations with duplicates | Overcounts | Use `n!/\prod c_i!` |
| Doubling the center branch in odd-`n` N-Queens | Overcounts solutions | Use `2\cdot leftCount+centerCount` |
| Treating `leftCount+centerCount` as reflection orbits for odd `n` | Center branch can still hold mirror pairs | Separate explored candidates from symmetry classes |
| Dividing `allCount/8` for fundamental count | Fails when solutions have internal symmetry | Canonicalize or compute individual orbit sizes |
| Comparing canonical keys only at leaves yet claiming fewer search nodes | Did not actually prune pre-leaf branches | Distinguish **output** reduction from **tree** reduction |
| Pruning prefixes with symmetry incompatible with construction order | Can delete every representative of an orbit | Prove symmetry-breaking rules for partial states |
| Reflecting a board with skewed blocked squares/weights | Breaks validity or score preservation | Verify symmetry across all input data |
| Storing a direct reference to a mutating `board` array | Saved results mutate during further search | Copy state or build immutable keys at leaves |
| Dropping distinguishing solution labels before inserting into `HashSet` | Wrongly merges distinct solutions | Define equivalence keys precisely |
| Using "unique" ambiguously for multiple distinct counts | Confuses total solutions, left-half candidates, reflection orbits, and D4 orbits | Name variables and report metrics explicitly |

## 14. Self-Practice Exercises

**Exercise 1 — Value permutations.** For `[1,1,2]`, list all distinct value permutations. Why aren't there six results?

*Answer:* `[1,1,2]`, `[1,2,1]`, `[2,1,1]`. The two `1`s are indistinguishable in output, so swapping copies creates no new value sequence.

**Exercise 2 — Meaning of `used[]`.** In sorted `[1,1,2]`, why is index `1` allowed when `used[0]=true` yet disallowed when `used[0]=false`?

*Answer:* the canonical order of the `1` copies is index `0` before `1`. It forbids only **using a later copy before an earlier one**, not using both.

**Exercise 3 — Multiset permutation count.** How many unique value permutations does `[1,1,1,2,2]` have?

*Answer:* `5!/(3!\cdot2!)=10`.

**Exercise 4 — Labeled objects.** Two distinct books A, B are both red, and book C is blue. If asked for orderings of **the three books by ID**, may `[A,B,C]` and `[B,A,C]` be merged?

*Answer:* no. The two books are distinct labeled objects; sharing a color does not make them the same result.

**Exercise 5 — N-Queens reflection.** For `n=8`, if branches placing the first queen in columns `0..3` yield `46` solutions, what is the full solution count?

*Answer:* `92`, since reflected solutions have the first queen in columns `7..4`, disjoint from the left half.

**Exercise 6 — Odd N.** With `n=5`, `leftCount=4` and `centerCount=2`, compute total solutions. Why isn't it `2(4+2)`?

*Answer:* `2\cdot4+2=10`. The two center-column solutions were already explored in full and must not be doubled.

**Exercise 7 — Full symmetry.** With `n=8` having `92` N-Queens solutions, why can't we say there are `92/8` fundamental solutions?

*Answer:* orbits can be smaller than `8` if configurations have internal symmetry; besides, `92/8` is not an integer. Actual fundamental count is `12`.

**Exercise 8 — Empty array.** How many permutations should `uniquePermutations(new int[0])` return by mathematical convention?

*Answer:* one empty permutation, i.e., result list `[[]]`, not an empty list of results.

**Exercise 9 — Obstacles.** If N-Queens adds a blocked square at `(0,0)` without blocking `(0,n-1)`, can we still search only the left half and double?

*Answer:* cannot assume so. Reflection is no longer a symmetry of **the whole problem with obstacles**, so constraints must be rechecked or reflection optimization omitted.

**Exercise 10 — Leaf deduplication vs. early pruning.** Why doesn't using a `HashSet` of canonical keys at **leaves** reduce the number of backtracking calls?

*Answer:* all branches and solutions are still generated prior to canonicalization; only retained result count drops. Reducing the tree requires blocking branches early with proven safety.

**Exercise 11 — Self-testing.** Write an index-permutation generator for `n<=8` and cross-verify the set of value sequences against the deduplicating algorithm. Also test N-Queens: for each solution, apply all 8 transforms, verify validity, and verify canonical key invariance.

*Hint:* verify **result sets**, not only counts, and save small counterexamples as regression tests.

## Key Takeaways

**Symmetry breaking helps backtracking avoid exploring or storing multiple representations of the same solution**, yet is valid only after defining **problem-preserving transformations** and clarifying whether the spec asks for **all solutions or solutions up to symmetry**.

For **permutations with duplicate values**, sort the array and pick a later copy only after its preceding copy is used; `values[i]==values[i-1] && !used[i-1]` keeps **one path per value sequence**. For **N-Queens**, first-row reflection reduces branches via `allCount=2\cdot leftCount+centerCount`, without doubling `centerCount` for odd `n`. To count **fundamental solutions under all 8 square symmetries**, canonicalize each orbit instead of mechanically dividing total solutions by `8`.

When unsure, write **full backtracking** as a baseline, state the symmetry explicitly, test counterexamples, and cross-verify solution sets before pruning branches. **A fast prune that drops valid solutions is not a valid optimization.**
