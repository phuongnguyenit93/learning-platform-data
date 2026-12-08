# The N-Queens Problem

**N-Queens** is the problem of placing exactly **N queens** on an **N × N** chessboard such that no two queens attack each other. A queen attacks along rows, columns, and both diagonal directions. It is a classic **backtracking** problem: try placing a queen, prune branches that violate constraints, recurse deeper when valid, and **undo** the choice to try another placement.

This lesson covers state modeling, diagonal constraints, row-by-row recursion, soundness and completeness proofs, counting vs. storing solutions, complexity, bitmasks, symmetry, common variants, and a Java 17+ program with deterministic output.

## 1. Mathematical Formulation and Conventions

Rows and columns are indexed from 0 to N-1. Queens at `(r,c)` and `(x,y)` attack each other when:

~~~text
r == x                  // Same row.
OR c == y               // Same column.
OR r-c == x-y           // Same main diagonal.
OR r+c == x+y           // Same anti-diagonal.
~~~

The diagonal condition is also equivalent to `abs(r-x)==abs(c-y)`. Only squares inside the board are permitted.

The basic problem takes N as a **positive integer**. Some texts adopt the convention that an N=0 board has one empty configuration; the Java example in this lesson accepts `1<=N<=14` to focus on boards with queens and avoid accidentally running with huge N. The limit 14 is an implementation choice, not a theorem about N-Queens.

**Counting configurations:** two queen placements at different coordinates count as **two distinct solutions**, even if they are reflections or rotations of one another. Queens do not have distinct identities; swapping labels of two queens on the same configuration does not create an extra solution.

### Example N=4

~~~text
Solution 1:
.Q..
...Q
Q...
..Q.

Solution 2:
..Q.
Q...
...Q
.Q..
~~~

Each `Q` is a queen; `.` is an empty square. The two solutions have column sequences in row order:

~~~text
[1,3,0,2]
[2,0,3,1]
~~~

The first solution places queens at `(0,1),(1,3),(2,0),(3,2)`. The differences `r-c` are `-1,-2,2,1` and sums `r+c` are `1,4,2,5`, all distinct within each group. No two queens attack each other. N=4 has exactly **2 solutions** under this convention.

## 2. Search Reduction: One Queen per Row

There are N queens and N rows, and no two queens may share a row, so **every row must contain exactly one queen**. We place queens on row 0, then row 1, ..., row N-1. At row r we only need to pick column c.

An entire solution can be represented by an array:

`placement[r]=c`: the queen on row r is in column c.

Because queens cannot share columns, a complete solution has N distinct columns. The array `placement` is a **permutation** of columns 0..N-1. Thus complete candidates before checking diagonals total at most N!, rather than arbitrarily choosing N squares out of N².

The benefit of backtracking is **pruning immediately at an invalid prefix**: if 3 queens are placed and the fourth row has no safe column, there is no need to generate any full boards from that prefix. The algorithm returns to the previous decision to try another column.

There is no "skip row" option in the classical problem: skipping a row makes it impossible to place N queens across N rows with at most one per row. For variants placing K queens with K<N, this must change.

## 3. Encoding Columns and Both Diagonal Directions

A slow approach tries candidate `(r,c)` and compares against all r already-placed queens, taking O(r) per check. This can be replaced with three boolean arrays:

- `usedCol[c]`: column c already has a queen.
- `usedDiagDown[r-c+N-1]`: main diagonal already has a queen.
- `usedDiagUp[r+c]`: anti-diagonal already has a queen.

Indices:

~~~text
r-c lies in [-(N-1), +(N-1)]
r-c+N-1 lies in [0, 2N-2]

r+c lies in [0, 2N-2]
~~~

Therefore **both diagonal arrays must have length 2N-1**, while the column array has length N.

For example, with N=4, cell `(0,1)` has `down=0-1+3=2`, `up=0+1=1`. Cell `(1,2)` has `down=1-2+3=2`, so it lies on the same main diagonal as the earlier cell and cannot simultaneously hold a queen.

Checking a candidate:

~~~text
safe(row,col) =
    NOT usedCol[col]
    AND NOT usedDiagDown[row-col+N-1]
    AND NOT usedDiagUp[row+col]
~~~

Only three array lookups, **O(1)** time. `usedRow` is unnecessary because the algorithm's invariant already guarantees exactly one queen per processed row.

## 4. Backtracking Pseudocode

~~~text
ALGORITHM N_QUEENS(N)
    REQUIRE N >= 1

    usedCol[0..N-1] <- false
    usedDiagDown[0..2N-2] <- false
    usedDiagUp[0..2N-2] <- false
    placement[0..N-1] <- unassigned
    count <- 0

    PROCEDURE SEARCH(row)
        IF row = N THEN
            count <- count + 1
            RECORD_BOARD_IF_NEEDED(placement)
            RETURN
        END IF

        FOR col FROM 0 TO N-1 DO
            d1 <- row-col+N-1
            d2 <- row+col
            IF usedCol[col] OR
               usedDiagDown[d1] OR usedDiagUp[d2] THEN
                CONTINUE
            END IF

            // CHOOSE.
            placement[row] <- col
            usedCol[col] <- true
            usedDiagDown[d1] <- true
            usedDiagUp[d2] <- true

            // EXPLORE.
            SEARCH(row+1)

            // UNDO.
            usedCol[col] <- false
            usedDiagDown[d1] <- false
            usedDiagUp[d2] <- false
            placement[row] <- unassigned
        END FOR
    END PROCEDURE

    SEARCH(0)
    RETURN count
END ALGORITHM
~~~

**Choose:** check all three constraints, place the queen, and set flags.

**Explore:** recurse for the next row. If that row has no valid column, the branch terminates and returns.

**Undo:** remove the just-placed queen and restore the three arrays to their previous state. This step is mandatory so sibling branches remain independent.

**Completing a solution:** increment the counter only when `row==N`. A partial prefix of a few valid queens is not yet a complete board.

### Tracing a Branch

N=4, pick column 0 on row 0, then column 2 on row 1:

~~~text
Q...
..Q.
....
....
~~~

On row 2, column 0 is used, column 2 is used, and columns 1 and 3 are attacked diagonally by the row-1 queen. No candidates remain. The algorithm returns to row 1, removes queen `(1,2)`, and tries column 3. Once the entire row-0 column-0 branch fails, it moves to column 1, eventually finding `[1,3,0,2]` and then `[2,0,3,1]`.

Early pruning avoids testing lower rows of a prefix already incapable of completion.

## 5. Correctness Proof

### Invariant at `SEARCH(row)`

1. Rows `0..row-1` each have exactly one queen; later rows are empty.
2. No two placed queens attack each other.
3. The three marker arrays accurately reflect the used columns and diagonals.
4. `placement[0..row-1]` matches the positions of currently placed queens.

**Base case:** at row 0 there are no queens and all flags are false.

**Maintenance:** a candidate is chosen only if it shares no column/diagonal. Setting the corresponding flags preserves the invariant for the next row. After exploring finishes, clearing the exact flags added restores state for trying the next column.

**Soundness:** solutions are recorded only at row N. By the invariant, there are N queens on N distinct rows with no column/diagonal conflicts, so every recorded configuration is valid.

**Completeness:** take any valid solution S. Each row r of S has a column `c_r`. The loop tries **all columns** at row r. Whenever the algorithm is following S's valid prefix, `(r,c_r)` is not attacked by S's prefix and will be accepted. Induction on row shows the algorithm has a branch reaching S. Thus no solution is missed.

**No double-counting:** each configuration has a unique `placement` sequence by row. Two distinct branches must differ in at least one chosen column at some row, so they cannot produce the same configuration. Each configuration is recorded once.

**Termination:** recursion depth is at most N and each level tries finite N columns. The search tree is finite, so the algorithm always halts, even when unsolvable.

## 6. Standard Solution Counts

Under the convention of **counting all coordinate configurations**, including symmetric ones:

| N | Solution count |
| ---: | ---: |
| 1 | 1 |
| 2 | 0 |
| 3 | 0 |
| 4 | 2 |
| 5 | 10 |
| 6 | 4 |
| 7 | 40 |
| 8 | 92 |
| 9 | 352 |
| 10 | 724 |
| 11 | 2,680 |
| 12 | 14,200 |
| 13 | 73,712 |
| 14 | 365,596 |

N=2 and N=3 are genuinely **unsolvable**, not bugs returning 0. N=8 has **92 configurations**, yet only **12 fundamental solution classes** when rotated/reflected boards are treated as equivalent. The two counts answer different questions.

Checking small counts helps catch diagonal, undo, and double-counting bugs, though finite testing does not replace the proof in the previous section.

## 7. Java 17+: Complete Program

The program below provides:

- `solve(n,keep)`: counts all solutions using three boolean arrays, saving up to the first `keep` boards.
- `countWithBitmask(n)`: counts using bitmasks under the same rules yet a different implementation structure for cross-verification.
- `verifyBoard(board)`: checks whether a board has one queen per row and no column/diagonal conflicts.
- `main`: cross-checks both counters for N from 1 to 8, prints the two N=4 solutions, and confirms N=8 counting needs no board storage.

Create file **`NQueensDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class NQueensDemo {
    record SolutionResult(long count, List<List<String>> examples) {}

    private static void checkN(int n) {
        if (n < 1 || n > 14) {
            throw new IllegalArgumentException("Use 1 <= n <= 14");
        }
    }

    private static final class Backtracker {
        final int n;
        final int keep;
        final boolean[] usedCol;
        final boolean[] usedDiagDown;
        final boolean[] usedDiagUp;
        final int[] placement;
        final List<List<String>> examples = new ArrayList<>();
        long count = 0L;

        Backtracker(int n, int keep) {
            this.n = n;
            this.keep = keep;
            usedCol = new boolean[n];
            usedDiagDown = new boolean[2 * n - 1];
            usedDiagUp = new boolean[2 * n - 1];
            placement = new int[n];
            Arrays.fill(placement, -1);
        }

        void search(int row) {
            if (row == n) {
                count++;
                if (examples.size() < keep) {
                    examples.add(board());
                }
                return;
            }

            for (int col = 0; col < n; col++) {
                int down = row - col + n - 1;
                int up = row + col;

                if (usedCol[col] ||
                        usedDiagDown[down] || usedDiagUp[up]) {
                    continue;
                }

                placement[row] = col;
                usedCol[col] = true;
                usedDiagDown[down] = true;
                usedDiagUp[up] = true;

                search(row + 1);

                usedCol[col] = false;
                usedDiagDown[down] = false;
                usedDiagUp[up] = false;
                placement[row] = -1;
            }
        }

        List<String> board() {
            List<String> rows = new ArrayList<>();
            for (int r = 0; r < n; r++) {
                char[] line = new char[n];
                Arrays.fill(line, '.');
                line[placement[r]] = 'Q';
                rows.add(new String(line));
            }
            return List.copyOf(rows);
        }
    }

    public static SolutionResult solve(int n, int keep) {
        checkN(n);
        if (keep < 0) {
            throw new IllegalArgumentException("Negative keep");
        }
        Backtracker bt = new Backtracker(n, keep);
        bt.search(0);
        return new SolutionResult(bt.count, List.copyOf(bt.examples));
    }

    private static long countBits(
            long cols, long attackedLeft, long attackedRight,
            long all) {
        if (cols == all) {
            return 1L;
        }

        long available = all &
                ~(cols | attackedLeft | attackedRight);
        long total = 0L;

        while (available != 0L) {
            long bit = available & -available;
            available -= bit;

            total += countBits(
                    cols | bit,
                    ((attackedLeft | bit) << 1) & all,
                    ((attackedRight | bit) >>> 1) & all,
                    all);
        }
        return total;
    }

    public static long countWithBitmask(int n) {
        checkN(n);
        long all = (1L << n) - 1L;
        return countBits(0L, 0L, 0L, all);
    }

    public static boolean verifyBoard(List<String> board) {
        if (board == null || board.isEmpty()) {
            return false;
        }
        int n = board.size();
        boolean[] cols = new boolean[n];
        boolean[] down = new boolean[2 * n - 1];
        boolean[] up = new boolean[2 * n - 1];

        for (int r = 0; r < n; r++) {
            String line = board.get(r);
            if (line == null || line.length() != n) {
                return false;
            }
            int queens = 0;

            for (int c = 0; c < n; c++) {
                char symbol = line.charAt(c);
                if (symbol == '.') {
                    continue;
                }
                if (symbol != 'Q') {
                    return false;
                }

                queens++;
                int d1 = r - c + n - 1;
                int d2 = r + c;
                if (cols[c] || down[d1] || up[d2]) {
                    return false;
                }
                cols[c] = true;
                down[d1] = true;
                up[d2] = true;
            }

            if (queens != 1) {
                return false;
            }
        }
        return true;
    }

    public static void main(String[] args) {
        for (int n = 1; n <= 8; n++) {
            SolutionResult result = solve(n, 0);
            long byBits = countWithBitmask(n);
            if (result.count() != byBits) {
                throw new AssertionError("Mismatch at N=" + n);
            }
            System.out.println("n=" + n +
                    " count=" + result.count());
        }

        SolutionResult four = solve(4, 2);
        System.out.println("first4=" + four.examples().get(0));
        System.out.println("second4=" + four.examples().get(1));
        System.out.println("verifyFirst=" +
                verifyBoard(four.examples().get(0)));
        System.out.println("n8Bitmask=" + countWithBitmask(8));
        System.out.println("n8Stored=" + solve(8, 0).examples().size());
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac NQueensDemo.java
java NQueensDemo
~~~

**Deterministic output:**

~~~text
n=1 count=1
n=2 count=0
n=3 count=0
n=4 count=2
n=5 count=10
n=6 count=4
n=7 count=40
n=8 count=92
first4=[.Q.., ...Q, Q..., ..Q.]
second4=[..Q., Q..., ...Q, .Q..]
verifyFirst=true
n8Bitmask=92
n8Stored=0
~~~

`first4` and `second4` are the two valid N=4 boards when trying columns ascending. `verifyFirst=true` confirms the first sample board violates no rules. `n8Bitmask=92` matches the boolean-array counter. `n8Stored=0` **does not mean zero solutions**: `solve(8,0)` still counts all 92 solutions without allocating memory to store sample boards.

Each sample board is built as a new list of strings upon finding a solution; no direct reference to the mutable `placement` array is kept. This prevents saved solutions from mutating as the algorithm backtracks.

## 8. Understanding Bitmasks Instead of Boolean Arrays

Bitmasks use the lowest N bits of a `long` to represent columns:

- `cols`: columns already occupied.
- `attackedLeft`: columns attacked by diagonals shifted left.
- `attackedRight`: columns attacked by diagonals shifted right.
- `all=(1L<<n)-1`: mask with N valid 1-bits.

Safe columns at the current row:

~~~text
available = all & ~(cols | attackedLeft | attackedRight)
~~~

Extract the lowest set bit via `bit=available & -available`, then remove it from candidates via `available-=bit`. After choosing, update for the next row:

~~~text
nextCols  = cols | bit
nextLeft  = ((attackedLeft | bit) << 1) & all
nextRight = ((attackedRight | bit) >>> 1) & all
~~~

Why shift? A queen at column c on the current row attacks columns `c-1` and `c+1` on the next row. In binary representation, shifting left by one increases column index, while shifting right by one decreases column index. `&all` clears bits outside the board.

Example N=4, picking column 1 on row 0:

~~~text
all = 1111
bit = 0010

nextCols  = 0010
nextLeft  = 0100
nextRight = 0001

available at row 1 = 1111 & ~(0010 | 0100 | 0001)
                   = 1000
~~~

Only column 3 remains valid, matching the first two queens of `[1,3,0,2]`.

**Trade-offs:** boolean arrays are easier to explain/debug and do not depend on `long` bit width. Bitmasks generate safe columns directly, typically lowering constant factors, yet require understanding bitwise operations and numeric width limits. Both are still **backtracking**, differing only in state representation and candidate iteration.

## 9. Complexity

If only requiring non-duplicate columns, complete column sequences number **N!**. At depth k there are at most:

`P(N,k)=N!/(N-k)!`

column-valid prefixes. Total prefixes are bounded by O(N!). The boolean version examines up to N columns per node with O(1) checks per column. Thus a safe upper bound for search time is **O(N·N!)**, excluding building solution boards. Diagonal constraints prune many branches, yet do not turn the problem into a polynomial algorithm.

Auxiliary space for the three marker arrays, `placement`, and recursion stack of depth at most N is **O(N)**. In the bitmask version, each frame passes several `long` values, yet the stack still has N frames, so total search space remains **O(N)**.

If storing `K` boards as N strings of N characters each, output construction and memory add **O(K·N²)**. If only counting, set `keep=0` and store no boards. For very large N, solution counts can also overflow counter types if unbounded, requiring an appropriate numeric type.

**N! is not the actual solution count:** it is the permutation bound before excluding diagonal conflicts. N=8 has only 92 solutions even though far more than 92 intermediate branches are tried.

## 10. Symmetry and Optimizations When Only Counting

Left–right reflection turns a valid board into a valid board. On a classical board with no blocked squares, solutions with the first queen at column c correspond one-to-one with solutions with the first queen at column `N-1-c`.

- **Even** N: first-row columns pair up distinctly, so one can search only the left half and double the count.
- **Odd** N: the middle column reflects onto itself. Solutions starting in the middle column must be **counted separately**, not doubled along with the left half.
- When **enumerating all boards**, merely doubling the count is insufficient: omitted reflected boards must actually be constructed.
- With asymmetric **blocked squares or fixed queens**, this correspondence may no longer hold.
- If **fundamental solutions** are required, all rotations/reflections must be merged via canonical normalization, never by blindly dividing total counts by 8, because some configurations have internal symmetry.

The Java program keeps all branches, returning 2 for N=4 and 92 for N=8 without relying on symmetry optimizations.

## 11. Common Variants

**Blocked squares:** add condition `!blocked[row][col]` when trying to place a queen. Column and diagonal rules stay unchanged, while symmetry optimizations must check the blocked-square pattern.

**Fixed queens:** store `fixedCol[row]` if a row is pre-assigned and try only that column; validate before running that fixed queens do not conflict. Never place a second queen on a fixed row.

**Find only one solution:** change counting recursion to return boolean. Upon finding a successful branch, copy/save the solution and stop immediately instead of exploring further. Worst case can still visit many branches if no solution exists.

**Count only:** skip board building and maintain a counter. Bitmasks can reduce operations.

**K queens on an R×C board:** if K is smaller than the row count, some rows may remain empty; state must track placed queen count and include a "skip row" choice or a different representation.

**Weighted board:** if each cell has a score and the goal is maximizing total score of N queens, track current score and a **proven** upper bound if pruning for optimization. Never prune a branch merely for a low temporary score when remaining rows could contribute large scores.

## 12. Common Mistakes

1. **Forgetting one diagonal direction** or mis-comparing signs of `r-c`, `r+c`.
2. **Forgetting to add N-1 to `r-c`**, causing negative array indices.
3. **Allocating diagonal arrays of length N**, when length 2N-1 is required.
4. **Forgetting to mark** column or diagonal before recursing.
5. **Forgetting to undo** or clearing the wrong index, causing branches to interfere.
6. **Counting valid prefixes** before all N queens are placed.
7. **Placing multiple queens in one row**, breaking the one-queen-per-row model.
8. **Skipping column checks**, mistakenly thinking row and diagonal checks suffice.
9. **Storing the mutable placement array directly** in the solution list, causing later solutions to overwrite earlier ones.
10. **Stopping early** when the problem asks to count all solutions.
11. **Calling N! the true solution count** without checking diagonals.
12. **Confusing 92 configurations of N=8 with 12 fundamental classes**.
13. **Doubling the middle-column group for odd N** when using symmetry.
14. **Using symmetry optimization with asymmetric blocked cells**.
15. **Shifting bits in the wrong direction** or forgetting to mask bits beyond N columns.
16. **Forgetting the O(N) recursion stack cost** when analyzing bitmasks.
17. **Assuming O(1) candidate checks mean the whole algorithm is O(N)**.
18. **Omitting O(N²) per board constructed as strings**.
19. **Treating N=2,3 returning 0 as a bug**, when no solutions actually exist.
20. **Failing to define the N=0 convention and output contract** per specification.
21. **Overlooking new constraints in variants** such as rectangular boards, fixed queens, or blocked squares.

## 13. Worked Exercises

**Problem 1.** Do two queens at `(0,1)` and `(2,3)` conflict? **Solution:** yes, because `r-c` equals -1 for both.

**Problem 2.** With N=5, what are the two diagonal indices for `(1,4)`? **Solution:** `down=1-4+4=1` and `up=1+4=5`.

**Problem 3.** Why can `usedRow` be omitted? **Solution:** each recursion level handles a distinct new row, so placed queens automatically occupy different rows.

**Problem 4.** For N=4, is `[1,3,0,2]` valid? **Solution:** yes; it corresponds to `.Q.. / ...Q / Q... / ..Q.`.

**Problem 5.** For N=4, is `[0,2,1,3]` valid? **Solution:** no, queens at `(1,2)` and `(2,1)` share a diagonal.

**Problem 6.** How many solutions do N=2,3 have? **Solution:** both 0.

**Problem 7.** How many configurations does N=8 have when reflections are counted separately? **Solution:** 92.

**Problem 8.** How many fundamental classes under rotation/reflection does N=8 have? **Solution:** 12.

**Problem 9.** Why must `usedDiagDown` be cleared after a recursive branch? **Solution:** so the diagonal mark of the removed queen does not continue blocking subsequent branches.

**Problem 10.** Why count only when `row==N`? **Solution:** because shorter prefixes are not guaranteed to be completable across all N rows.

**Problem 11.** If only needing the N=8 solution count, must 92 boards be stored? **Solution:** no; `solve(8,0)` counts 92 while keeping the sample board list empty.

**Problem 12.** What do bitmask left/right shifts mean? **Solution:** the diagonals of a queen at column c attack columns c-1 and c+1 on the next row.

**Problem 13.** Why can even N double the count after searching only the left half for the first queen? **Solution:** left–right reflection maps solutions in column c one-to-one with column N-1-c in the right half.

**Problem 14.** Must odd N handle the middle column separately? **Solution:** yes, because reflecting the middle column yields itself, so there is no distinct partner column.

**Problem 15.** Can a board with asymmetric blocked squares be doubled via reflection? **Solution:** not by default, because the reflected board may violate blocked squares.

**Problem 16.** Is N! the number of N-Queens solutions? **Solution:** no, that is the number of column permutations before filtering diagonal conflicts.

**Problem 17.** Maximum stack memory of the recursive algorithm? **Solution:** O(N), since each level processes one row.

**Problem 18.** Storing K boards of N rows, N characters per row, requires how much? **Solution:** O(K·N²) memory and output construction work.

## 14. Implementation Checklist

1. Does the problem ask for **one solution, count all, or enumerate**? Should symmetric solutions be merged?
2. Are N domain, N=0 convention, and any blocked squares/fixed queens agreed upon?
3. Is exactly one queen placed per row using `placement[row]`?
4. Are **column and both diagonal directions** checked with indices `row-col+N-1` and `row+col`?
5. Are flags set completely before recursion and symmetrically undone on return?
6. Are solutions recorded only at `row==N`, and stopped early appropriately if only one is needed?
7. When storing solutions, are boards copied rather than retaining mutable arrays?
8. If using bitmasks, are masks masked with `all` and shifted properly in both directions?
9. If using symmetry, is the middle column handled for odd N while honoring output specs?
10. Cross-checked N=1..8, both N=4 solutions, and unsolvable cases?
11. Analyzed combinatorial branches, O(N) auxiliary space, and O(K·N²) output?
12. Are time limits and numeric counter types adequate for large N?

**Key Takeaway:** a correct N-Queens solution rests on **one queen per row**, checking **columns and both diagonals**, recording solutions only after completing N rows, and **accurately undoing state** between branches. Bitmasks or symmetry reduce operations, yet do not replace backtracking invariants and correctness proofs.
