# Constraint-Based Grid Filling and the Sudoku Problem

**Constraint-based grid filling** is a class of problems where each cell, position, or variable must receive a value such that **all conditions** hold. For small grids with finite choice sets, **backtracking** is a natural solving approach: pick an unfilled cell, try a valid value, recurse into the new state, and if unable to finish then **undo** to try another possibility.

**Standard 9×9 Sudoku** is the quintessential example. Fill empty cells with digits 1–9 so that **each row, each column, and each 3×3 box** contains every digit exactly once; all pre-filled clues must remain unchanged. A correct program must also distinguish **initially invalid puzzles**, **unsolvable puzzles**, **uniquely solvable puzzles**, and **multi-solution puzzles**.

This lesson belongs to the **Backtracking** module. It covers CSP (*Constraint Satisfaction Problem*) modeling, constraint checking, basic backtracking, row/column/box bitmasks, the **MRV – Minimum Remaining Values** heuristic, uniqueness checking via bounded counting, a standalone Java 17+ program, and testing against a non-bitmask reference solver.

## 1. Standard Sudoku Board Model

The board has **81 cells**, indexed by row `r=0..8` and column `c=0..8`. There are 9 3×3 boxes, each a contiguous region of three rows and three columns.

Rules:

1. Every filled cell must hold a digit from `1` to `9`.
2. Within a **row**, no two cells may hold the same digit.
3. Within a **column**, no two cells may hold the same digit.
4. Within a **3×3 box**, no two cells may hold the same digit.
5. Given digits (*givens/clues*) are **fixed** and must not be altered to produce a solution.

On an **incomplete** board, the condition is that filled digits **do not conflict**. Once a board is **complete**, because there are 9 cells and 9 allowed values, no duplicates is equivalent to **every digit from 1 to 9 appearing exactly once**.

Example puzzle:

```text
5 3 . | . 7 . | . . .
6 . . | 1 9 5 | . . .
. 9 8 | . . . | . 6 .
------+-------+------
8 . . | . 6 . | . . 3
4 . . | 8 . 3 | . . 1
7 . . | . 2 . | . . 6
------+-------+------
. 6 . | . . . | 2 8 .
. . . | 4 1 9 | . . 5
. . . | . 8 . | . 7 9
```

A solution:

```text
534678912
672195348
198342567
859761423
426853791
713924856
961537284
287419635
345286179
```

In Java code, a puzzle is represented by `String[9]`, each string exactly **9 characters**, accepting `'.'` or `'0'` for empty cells. Digit **0 is not a Sudoku value**; it is merely a notation for an unfilled cell.

**Solution definition:** a valid complete grid matching every given digit at its original position.

## 2. Sudoku as a Constraint Satisfaction Problem (CSP)

The CSP model comprises:

| Component | In Sudoku |
| --- | --- |
| **Variables** | Each cell `X[r][c]` |
| **Value domains** | Digits `{1,2,...,9}`, narrowed as other cells are filled |
| **Constraints** | Cells sharing a row, column, or box must receive distinct digits |
| **Fixed data** | Pre-filled given cells |
| **Goal** | Find a complete grid or determine solution count as required |

For `r,c∈{0,...,8}`:

```text
X[r][c] ∈ {1,2,...,9}

allDifferent(X[r][0], ..., X[r][8])          // each row
allDifferent(X[0][c], ..., X[8][c])          // each column

allDifferent(X[3*br+dr][3*bc+dc])
with dr,dc∈{0,1,2}, br,bc∈{0,1,2}            // each 3×3 box
```

**Latin square**, **N-Queens**, graph coloring, scheduling/assignment, and crossword filling share similar structure: variables, value domains, and constraints. **However, each problem has its own validity checks**; one cannot copy Sudoku masks verbatim to a grid with different rules.

### Local Validity Does Not Imply Solvability

A board with no duplicate digits in any row/column/box **can still be unsolvable**. An empty cell may have zero legal digits left, or a combination of constraints may force a contradiction several steps later.

Distinguish:

- **Malformed input:** row/column count other than 9, illegal characters;
- **Contradictory clues:** two equal digits in the same row/column/box;
- **Locally valid yet unsolvable input:** no conflicting clues, yet no valid completion exists;
- **Solvable:** at least one valid completion exists;
- **Unique solution:** exactly one valid complete grid exists.

The example program **throws `IllegalArgumentException`** for the first two cases, yet **returns 0 solutions** for the third.

## 3. Basic Backtracking: Place, Try, Recurse, and Undo

A straightforward implementation:

```text
search(board):
    (r,c) = first empty cell in row/column order

    if no empty cells remain:
        record a solution
        return

    for digit = 1..9:
        if digit is absent from row r, column c, box of (r,c):
            place digit at (r,c)
            search(board)
            remove placed digit from (r,c)     // rollback/undo
```

Suppose a cell has domain `{2,7}`. If placing 2 leads to a cell with no valid digits, we **do not immediately conclude unsolvability**: we backtrack and try 7. Only when every trial branch at the cell fails can we conclude the **parent state** leads to no solution.

**Invariant:** before and after trying each digit at an empty cell, the board state and all auxiliary structures must be **identical** upon backtracking. Forgetting the undo step lets a digit from a failed branch "leak" into the next branch, corrupting results.

### Counting Solutions Differs from Finding the First Solution

If only one solution is needed, stop immediately upon seeing a complete board. However, when checking whether a **puzzle has a unique solution**, we must verify whether another solution exists.

An efficient approach is **counting up to two solutions**:

```text
maxSolutions = 2

0: no solution
1: exactly one solution, since DFS finished without finding a second
2: at least two solutions, can stop immediately
```

A value of 2 upon early stopping **does not mean exactly two solutions**. Report **2+** to the user.

Stopping at the first solution proves **existence**, not **uniqueness**.

## 4. Validity Checking: Row, Column, Box

To place digit `d` in empty cell `(r,c)`, check that `d` does not appear in:

- Row `r`;
- Column `c`;
- The 3×3 box containing that cell.

With 0-based indices, the box is:

```text
boxIndex(r,c) = (r/3)*3 + (c/3)
```

Since `r,c` lie in 0..8, integer division by 3 yields 0,1,2; box index lies in `0..8`.

Examples:

| Cell `(r,c)` | Box |
| --- | ---: |
| `(0,0)` | 0 |
| `(1,7)` | 2 |
| `(4,5)` | 4 |
| `(8,8)` | 8 |

A simple check scans 9 row cells, 9 column cells, and 9 box cells. That serves reliably as an **independent oracle** in testing.

### Never Skip Validating Initial Clues

Two `5`s in the same given row already make the puzzle invalid before trying anything. If a solver checks only digits it **places itself**, a full yet invalid board could be accepted as a solution.

When reading clues, check for conflicts **at the moment each digit is recorded**. Also verify 9 rows and 9 characters per row. Never alter clues to turn an invalid board into a solvable one.

## 5. Bitmasks for Used Digits

With 9 digits, any subset of digits fits in one `int`. Adopt the convention that **bit `d` represents digit `d`**, for `d∈{1,...,9}`. Bit 0 is unused.

```text
bit(d) = 1 << d

bit(1) = 2
bit(2) = 4
bit(9) = 512

FULL = 0b11_1111_1110 = 1022
     = (1 << 10) - 2
```

Maintain:

```java
int[] rowMask = new int[9];
int[] colMask = new int[9];
int[] boxMask = new int[9];
```

Whenever digit `d` is present in row `r`, bit `d` of `rowMask[r]` is 1. Similarly for column and box. Cell `(r,c)` has forbidden digits:

```java
int used = rowMask[r] | colMask[c] | boxMask[boxIndex(r, c)];
int allowed = FULL & ~used;
int count = Integer.bitCount(allowed);
```

Because `~` flips **all bits in `int`**, ANDing with `FULL` is mandatory to clear bits outside digits 1..9.

For example, if row has `{1,3,5}`, column has `{2,7}`, and box has `{4,8}`, the union of forbidden digits is `{1,2,3,4,5,7,8}`. The cell has only **`{6,9}`** left.

### Iterating Candidate Bits Instead of Always Testing 1..9

```java
for (int rest = allowed; rest != 0; rest &= rest - 1) {
    int bit = rest & -rest;
    int digit = Integer.numberOfTrailingZeros(bit);
    // Visits valid digits in ascending order from 1 to 9.
}
```

- `rest & -rest` isolates the lowest set bit;
- `rest & (rest-1)` clears the lowest set bit;
- `Integer.numberOfTrailingZeros(bit)` returns exact `d` thanks to the bit-`d` convention.

Never call `numberOfTrailingZeros(0)` and use the result as a Sudoku digit. The loop requires `rest!=0`.

### Synchronized Place and Rollback

```text
board[r][c] = digit
rowMask[r] |= bit
colMask[c] |= bit
boxMask[b] |= bit

recurse...

board[r][c] = 0
rowMask[r] &= ~bit
colMask[c] &= ~bit
boxMask[b] &= ~bit
```

Undoing with `& ~bit` is safe because we only place a digit **not yet present** in those units. Using XOR without certainty that the bit was set could accidentally **turn a 0 bit on**.

## 6. MRV: Prioritizing the Cell with Fewest Candidates

**Minimum Remaining Values (MRV)** is a CSP variable-selection heuristic: among all empty cells, select the cell with the **fewest valid values** in the current state.

Example:

```text
Cell A: {1,3,6,9}   -> 4 candidates
Cell B: {2}         -> 1 candidate
Cell C: {4,5}       -> 2 candidates

Choose B first: only one branch to try.
```

If an empty cell has **0 candidates**, the current state **cannot** extend to a solution, even if other cells still have many options. Backtrack immediately rather than filling the rest of the grid before noticing the contradiction.

If multiple empty cells tie on fewest candidates, pick the first in **ascending row, ascending column** order. This keeps search order deterministic and easy to test.

MRV **does not alter the solution set**, only typically reducing branches opened. It is not the entirety of Sudoku deduction: this simple solver lacks hidden singles, naked pairs, X-Wing, or full arc consistency.

**Cell-selection cost:** at each DFS call, the simple version scans up to 81 cells and computes `Integer.bitCount`. This adds overhead compared to picking the first empty cell, though hard grids benefit by catching dead ends sooner. Do not claim MRV is always faster on every input; measure both node counts and real runtime.

## 7. Undoing When Counting Multiple Solutions and Saving the First

When checking uniqueness, DFS continues after finding the first solution. Storing a **reference** to the working board lets undo commands overwrite the found solution.

Solution:

1. When no empty cells remain, increment `found`.
2. If `found==1`, create a **snapshot copy** of all 9 rows.
3. Return to the parent branch and **undo** the tried move.
4. If `found` has reached `maxSolutions`, stop trying further branches.

Safe logic pattern:

```text
place choice
DFS()
undo choice

if found >= maxSolutions:
    break
```

Notice **undo happens before break**. Reversing them and exiting immediately leaves the board or masks dirty. The program in Section 10 follows this exact order.

The API returns a result structure:

```text
Result(
    foundUpToLimit,   // 0,1,2 when limit=2
    first,            // snapshot of first solution; empty if unsolvable
    nodes             // DFS entry count
)
```

DFS entry count measures search effort, **not solution count** and not exact CPU operation count.

## 8. Classifying Four Important Scenarios

### Unique Puzzle

The puzzle in Section 1 has the unique solution shown in the 9-row grid. With counting cap `2`, the solver returns `1` **after checking the necessary branches to rule out any second solution**.

### Already-Filled Board

A valid complete board has exactly one completion: itself. The solver must immediately handle the base case **no empty cells remain**. Conversely, a full board with **conflicting clues** must be rejected at state construction, never accepted as a solution merely for lacking `.`.

### Invalid Clues from the Start

Replace the first two characters of the first row of a complete board with two `5`s:

```text
554678912
672195348
...
```

Two `5`s in the same row cause the constructor to throw `IllegalArgumentException`. Never "silently fix" a given clue before solving.

### Locally Valid Yet Unsolvable Puzzle

From the complete board in Section 1, change `(0,0)` from 5 to 1; clear `(0,7)` (previously 1) and `(2,0)` (previously 1):

```text
1346789.2
672195348
.98342567
859761423
426853791
713924856
961537284
287419635
345286179
```

Remaining clues have **no duplicates** in any row/column/box. Yet row 2 lacks only digit 1, and its sole empty cell is `(2,0)`; column 0 already has 1 at `(0,0)`. Hence cell `(2,0)` has **no candidates**, and the board has **0 solutions**.

### Multi-Solution Puzzle

Take a complete board, **erase all `1`s and `2`s**, keeping all digits 3..9. There are at least two completions: the original board and the board with all `1`s and `2`s swapped globally.

Global swapping preserves every row/column/box since every digit still appears once; clues 3 through 9 stay intact. That is an **independent proof of non-uniqueness**, not a guess from runtime. With `limit=2`, the solver reports **2+**.

## 9. Proving Correctness via Invariants

**State invariant:** initial clues are valid; within any DFS branch, `board` and the three mask arrays always describe **the exact same placed digits**, with no duplicates in any row/column/box.

**Base case:** constructor reads each clue and rejects if that digit is already in any relevant unit. Hence the invariant holds before the first DFS call.

**Inductive step:** tried digits come strictly from candidate mask `FULL & ~(row|col|box)`, so they cannot duplicate existing digits. Setting `digit` and turning on the exact three bits preserves the invariant. After child DFS finishes, clearing `digit` and turning off those exact three bits restores prior state.

**Soundness of a solution:** DFS records a solution only when no empty cells remain. By the invariant, the 81-cell board has no duplicates per row/column/box; each unit has 9 numbers in 1..9, so all 1..9 must appear. Clues are never overwritten because only cells equal to 0 are selected.

**Completeness without early limit stop:** for any target solution `T` extending the current state, digit `T[r][c]` at the chosen MRV cell must belong to the candidate set; the loop will try it. Repeating the argument with decreasing empty-cell count shows a branch leads to `T`. Each solution is found via a unique choice sequence of the cell-selection algorithm, so the same board is never counted twice by reordering assignments.

**Termination:** each recursive step fills one empty cell; at most `E≤81` further recursion levels exist. Each cell has at most 9 digits to try. Branches with zero candidates are pruned; the search tree is finite.

When capping at 2, completeness **applies only up to finding the second solution**. The conclusion "at least two solutions" remains valid, yet exact total solution count cannot be inferred after stopping early.

## 10. Java 17+ — Solver and Independent Verification

The complete program **SudokuBacktrackingDemo.java** includes:

- Parsing 9 strings, validating format and clue conflicts;
- DFS with **MRV and bitmasks**, keeping an immutable snapshot of the first solution;
- Counting up to `maxSolutions` solutions, undoing even on early stop;
- An **oracle** picking the first empty cell and scanning row/column/box directly, **without bitmasks/MRV**;
- Cross-checking **243 near-complete puzzles** against the oracle, verifying solutions preserve all clues;
- Demonstrating **unique, complete, ambiguous, locally legal but impossible, invalid givens**.

### Source Code: SudokuBacktrackingDemo.java

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class SudokuBacktrackingDemo {
    private static final int FULL = 0b11_1111_1110;

    record Result(int foundUpToLimit, List<String> first, long nodes) {}

    static int boxIndex(int row, int col) {
        return (row / 3) * 3 + col / 3;
    }

    static final class Search {
        private final int[][] board = new int[9][9];
        private final int[] rowMask = new int[9];
        private final int[] colMask = new int[9];
        private final int[] boxMask = new int[9];

        private List<String> first = List.of();
        private int found;
        private long nodes;
        private int limit;

        Search(String[] rows) {
            if (rows == null || rows.length != 9) {
                throw new IllegalArgumentException("need exactly 9 rows");
            }
            for (int r = 0; r < 9; r++) {
                if (rows[r] == null || rows[r].length() != 9) {
                    throw new IllegalArgumentException("row must have 9 chars");
                }
                for (int c = 0; c < 9; c++) {
                    char ch = rows[r].charAt(c);
                    if (ch == '.' || ch == '0') {
                        continue;
                    }
                    if (ch < '1' || ch > '9') {
                        throw new IllegalArgumentException("invalid symbol");
                    }
                    int digit = ch - '0';
                    int bit = 1 << digit;
                    int b = boxIndex(r, c);

                    if (((rowMask[r] | colMask[c] | boxMask[b]) & bit) != 0) {
                        throw new IllegalArgumentException(
                            "duplicate given at (" + r + "," + c + ")");
                    }

                    board[r][c] = digit;
                    rowMask[r] |= bit;
                    colMask[c] |= bit;
                    boxMask[b] |= bit;
                }
            }
        }

        Result run(int maxSolutions) {
            if (maxSolutions <= 0) {
                throw new IllegalArgumentException(
                    "maxSolutions must be positive");
            }
            limit = maxSolutions;
            dfs();
            return new Result(found, first, nodes);
        }

        private void saveFirst() {
            ArrayList<String> snapshot = new ArrayList<>(9);
            for (int r = 0; r < 9; r++) {
                StringBuilder line = new StringBuilder(9);
                for (int c = 0; c < 9; c++) {
                    line.append((char) ('0' + board[r][c]));
                }
                snapshot.add(line.toString());
            }
            first = List.copyOf(snapshot);
        }

        private void dfs() {
            if (found >= limit) {
                return;
            }
            nodes++;

            int bestR = -1, bestC = -1, bestMask = 0, bestCount = 10;
            for (int r = 0; r < 9; r++) {
                for (int c = 0; c < 9; c++) {
                    if (board[r][c] != 0) {
                        continue;
                    }
                    int b = boxIndex(r, c);
                    int allowed = FULL &
                        ~(rowMask[r] | colMask[c] | boxMask[b]);
                    int count = Integer.bitCount(allowed);

                    if (count == 0) {
                        return;           // Infeasible branch.
                    }
                    if (count < bestCount) {
                        bestCount = count;
                        bestR = r;
                        bestC = c;
                        bestMask = allowed;
                    }
                }
            }

            if (bestR == -1) {
                found++;
                if (found == 1) {
                    saveFirst();
                }
                return;
            }

            int b = boxIndex(bestR, bestC);
            for (int rest = bestMask; rest != 0; rest &= rest - 1) {
                int bit = rest & -rest;
                int digit = Integer.numberOfTrailingZeros(bit);

                board[bestR][bestC] = digit;
                rowMask[bestR] |= bit;
                colMask[bestC] |= bit;
                boxMask[b] |= bit;

                dfs();

                // Undo BEFORE checking early stop.
                board[bestR][bestC] = 0;
                rowMask[bestR] &= ~bit;
                colMask[bestC] &= ~bit;
                boxMask[b] &= ~bit;

                if (found >= limit) {
                    break;
                }
            }
        }
    }

    static Result solve(String[] rows, int maxSolutions) {
        return new Search(rows).run(maxSolutions);
    }

    // Oracle: manual row/col/box scan, no masks.
    static boolean referenceAllowed(
            char[][] grid, int row, int col, char digit) {
        for (int k = 0; k < 9; k++) {
            if (grid[row][k] == digit || grid[k][col] == digit) {
                return false;
            }
        }
        int startR = row / 3 * 3;
        int startC = col / 3 * 3;
        for (int dr = 0; dr < 3; dr++) {
            for (int dc = 0; dc < 3; dc++) {
                if (grid[startR + dr][startC + dc] == digit) {
                    return false;
                }
            }
        }
        return true;
    }

    static int referenceCount(char[][] grid, int limit) {
        int row = -1, col = -1;
        findEmpty:
        for (int r = 0; r < 9; r++) {
            for (int c = 0; c < 9; c++) {
                if (grid[r][c] == '.') {
                    row = r;
                    col = c;
                    break findEmpty;
                }
            }
        }
        if (row == -1) {
            return 1;
        }

        int ways = 0;
        for (char digit = '1'; digit <= '9'; digit++) {
            if (referenceAllowed(grid, row, col, digit)) {
                grid[row][col] = digit;
                ways += referenceCount(grid, limit - ways);
                grid[row][col] = '.';
                if (ways >= limit) {
                    break;
                }
            }
        }
        return ways;
    }

    static String[] erase(String[] complete, int... positions) {
        char[][] rows = new char[9][];
        for (int r = 0; r < 9; r++) {
            rows[r] = complete[r].toCharArray();
        }
        for (int position : positions) {
            rows[position / 9][position % 9] = '.';
        }

        String[] result = new String[9];
        for (int r = 0; r < 9; r++) {
            result[r] = new String(rows[r]);
        }
        return result;
    }

    static String[] hideDigits(String[] complete, String digits) {
        String[] result = complete.clone();
        for (int r = 0; r < 9; r++) {
            char[] chars = result[r].toCharArray();
            for (int c = 0; c < 9; c++) {
                if (digits.indexOf(chars[c]) >= 0) {
                    chars[c] = '.';
                }
            }
            result[r] = new String(chars);
        }
        return result;
    }

    static boolean validCompleted(
            List<String> completed, String[] givens) {
        if (completed.size() != 9 || givens.length != 9) {
            return false;
        }
        int[] rows = new int[9], cols = new int[9], boxes = new int[9];
        for (int r = 0; r < 9; r++) {
            if (completed.get(r).length() != 9) {
                return false;
            }
            for (int c = 0; c < 9; c++) {
                char ch = completed.get(r).charAt(c);
                char given = givens[r].charAt(c);
                if (ch < '1' || ch > '9') {
                    return false;
                }
                if (given != '.' && given != '0' && given != ch) {
                    return false;
                }
                int bit = 1 << (ch - '0');
                int b = boxIndex(r, c);
                if (((rows[r] | cols[c] | boxes[b]) & bit) != 0) {
                    return false;
                }
                rows[r] |= bit;
                cols[c] |= bit;
                boxes[b] |= bit;
            }
        }
        for (int i = 0; i < 9; i++) {
            if (rows[i] != FULL || cols[i] != FULL || boxes[i] != FULL) {
                return false;
            }
        }
        return true;
    }

    static int verifyNearSolved(String[] complete) {
        int cases = 0;
        for (int start = 0; start < 81; start++) {
            for (int holes = 1; holes <= 3; holes++) {
                String[] puzzle;
                if (holes == 1) {
                    puzzle = erase(complete, start);
                } else if (holes == 2) {
                    puzzle = erase(complete, start, (start + 29) % 81);
                } else {
                    puzzle = erase(
                        complete, start,
                        (start + 17) % 81, (start + 41) % 81);
                }

                Result fast = solve(puzzle, 2);
                char[][] reference = new char[9][];
                for (int r = 0; r < 9; r++) {
                    reference[r] = puzzle[r].toCharArray();
                }
                int slow = referenceCount(reference, 2);
                if (fast.foundUpToLimit() != slow
                        || slow != 1
                        || !validCompleted(fast.first(), puzzle)) {
                    throw new AssertionError(
                        "disagreement at case " + cases);
                }
                cases++;
            }
        }
        return cases;
    }

    public static void main(String[] args) {
        String[] puzzle = {
            "530070000", "600195000", "098000060",
            "800060003", "400803001", "700020006",
            "060000280", "000419005", "000080079"
        };
        String[] unchanged = puzzle.clone();
        String[] complete = {
            "534678912", "672195348", "198342567",
            "859761423", "426853791", "713924856",
            "961537284", "287419635", "345286179"
        };

        Result unique = solve(puzzle, 2);
        System.out.println("Unique puzzle (cap=2): "
                           + unique.foundUpToLimit());
        System.out.println("Solution:");
        for (String line : unique.first()) {
            System.out.println(line);
        }
        System.out.println("Valid solution: "
                           + validCompleted(unique.first(), puzzle));
        System.out.println("Complete board (cap=2): "
                           + solve(complete, 2).foundUpToLimit());

        String[] ambiguous = hideDigits(complete, "12");
        Result many = solve(ambiguous, 2);
        String status = many.foundUpToLimit() == 2
                ? "2+" : Integer.toString(many.foundUpToLimit());
        System.out.println("Blank digits 1,2 (cap=2): " + status);
        System.out.println("Ambiguous witness valid: "
                           + validCompleted(many.first(), ambiguous));

        String[] impossible = complete.clone();
        char[] firstRow = impossible[0].toCharArray();
        firstRow[0] = '1';
        firstRow[7] = '.';
        impossible[0] = new String(firstRow);
        char[] thirdRow = impossible[2].toCharArray();
        thirdRow[0] = '.';
        impossible[2] = new String(thirdRow);
        System.out.println("Locally legal but impossible (cap=2): "
                           + solve(impossible, 2).foundUpToLimit());

        String[] invalid = complete.clone();
        invalid[0] = "554678912";
        boolean rejected = false;
        try {
            solve(invalid, 2);
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        System.out.println("Duplicate givens rejected: " + rejected);

        System.out.println("Near-solved cross-checks: "
                           + verifyNearSolved(complete) + " cases OK");
        System.out.println("Input unchanged: "
                           + Arrays.equals(puzzle, unchanged));
    }
}
```

Compile with **JDK 17+**, saving under exact file/class name:

```bash
javac -encoding UTF-8 SudokuBacktrackingDemo.java
java SudokuBacktrackingDemo
```

**Expected stdout:**

```text
Unique puzzle (cap=2): 1
Solution:
534678912
672195348
198342567
859761423
426853791
713924856
961537284
287419635
345286179
Valid solution: true
Complete board (cap=2): 1
Blank digits 1,2 (cap=2): 2+
Ambiguous witness valid: true
Locally legal but impossible (cap=2): 0
Duplicate givens rejected: true
Near-solved cross-checks: 243 cases OK
Input unchanged: true
```

### What Do These Results Show?

- The standard puzzle solves to a **valid complete grid**, and continuing up to cap 2 finds only **1** solution.
- A valid complete board has 1 solution: itself.
- Erasing all 1s and 2s creates a puzzle with **at least two** solutions; the solver stops after two, displaying **2+**.
- A board with deeper deductive contradiction yet no duplicate initial clues returns **0 solutions**.
- A board with duplicate clues throws an exception before solving.
- Independent testing removes 1, 2, or 3 cells at each of the 81 starting positions, generating **243 cases**. The MRV solver is cross-checked against an oracle **picking the first cell and directly scanning row/column/box**; both agree and every snapshot is fully verified.
- Caller's `String[]` input remains untouched because the solver builds its own board.

**Test suite limits:** 243 near-complete cases plus a few hard/special examples do not represent the entire Sudoku space. The invariant, completeness, and termination proofs in Section 9 provide the general basis of the algorithm. Performance benchmarking requires datasets spanning varied difficulties and real node/time measurements.

## 11. Complexity and Resources

If `E` is the number of empty cells, each has at most 9 possibilities. A very crude upper bound on trial assignments is `9^E`. Constraint pruning and MRV drastically cut branches on many puzzles, yet worst-case time remains **exponential** in the number of variables, never `O(81)` merely because individual mask checks are fast.

In the Java implementation:

- Each DFS node scans up to 81 cells, computes candidate masks, and picks the MRV cell.
- After picking a cell, it tries up to 9 candidate digits by iterating set bits.
- Total time on 9×9 can be coarsely bounded by `O(81·9^E)`, ignoring constant factors.
- Memory includes a `9×9` board, three length-9 mask arrays, a `9×9` first-solution snapshot, and stack depth at most `E≤81`. Not all solutions are stored when counting only up to 2.
- Counting up to 2 stops fast on multi-solution puzzles, yet to **prove uniqueness**, all branches capable of holding a second solution must be ruled out.

Extending Latin/Sudoku puzzles to an `N×N` board with matching rules gives `N²` variables with up to `N` values each. The raw search tree reaches `N^(N²)`; memory, speed, and region structures must be evaluated separately.

**Bitmasks do not automatically make the search tree polynomial.** They speed up validity checking and domain representation; MRV improves exploration order. Both help practically without eliminating the combinatorial nature of the problem.

## 12. Algorithm Enhancements and Limitations

**Forward checking:** after placing a digit, check domains of peer cells in the same row/column/box; if any peer loses all candidates, backtrack immediately. When maintaining candidate domains as explicit state, undo all domain changes.

**Hidden singles:** within a unit (row/column/box), if a digit has only one cell where it can go, that cell is forced even if it individually has multiple candidates. This adds deduction beyond pure MRV.

**Least Constraining Value (LCV):** when a cell has multiple candidates, try the value that eliminates the fewest options from related cells first. This is a **value-selection** heuristic, distinct from MRV's **cell/variable selection**.

**Algorithm X / Dancing Links:** Sudoku can be encoded as **exact cover**: each choice `(row,col,digit)` covers cell-position, row–digit, column–digit, and box–digit constraints. For high-performance solvers or varied constraints, this is worth exploring; it is more complex than basic backtracking.

**SAT/SMT/CP:** for rich constraint mixes, specialized constraint solvers can be very effective. However, the problem must be encoded faithfully, especially given clues and extra region rules.

**Diagonal Sudoku variant:** if both main diagonals must also contain 1..9 without repeats, add two diagonal masks, check candidates on diagonal cells, and set/clear diagonal bits during placement/undo. Do not check diagonals only **after finishing** if wanting early pruning.

**N-Queens problem:** uses column and two diagonal constraints; one queen per row. This is also CSP backtracking, though bitmasks and row/column interaction formulas differ from Sudoku.

## 13. Common Mistakes in Backtracking Sudoku Solvers

**1. Failing to validate initial clues.** A full grid containing duplicates must never count as a solution.

**2. Confusing 0 with a Sudoku digit.** Zero is only an empty marker and must be replaced by 1..9.

**3. Wrong box index formula.** With 0-based indices, it must be `(r/3)*3+c/3`; do not omit multiplying by 3.

**4. Omitting `FULL & ~used`.** `~used` sets bits outside valid Sudoku digits.

**5. Updating `board` while forgetting masks.** Later branches can place duplicate digits in the same unit.

**6. Updating masks while forgetting `board`.** The cell still looks empty and gets retried.

**7. Forgetting to undo one mask.** Later branches either block absent digits or treat existing digits as legal.

**8. Using XOR to clear a bit that might not be set.** XOR can flip 0 to 1, corrupting state. Use AND with bitwise complement.

**9. Counting solutions without snapshotting the first solution.** After DFS finishes, the working board has been undone.

**10. Stopping after the first solution and claiming uniqueness.** One solution proves existence only.

**11. Stopping at 2 yet reporting "exact 2".** Only **at least two** is proven; true total remains unknown.

**12. Picking a cell with zero candidates and continuing anyway.** That signals branch failure; backtrack immediately.

**13. Confusing MRV with a full deductive solver.** MRV does not implement advanced Sudoku strategies.

**14. Conflating invalid input with unsolvable input.** A board with duplicate clues differs from a locally valid grid that cannot be completed.

**15. Modifying given clues when hitting a dead end.** That alters the puzzle rather than solving it.

**16. Assuming ascending digit order with MRV yields the lexicographically smallest board.** MRV may fill deeper cells first; guaranteeing global lexicographical order requires a dedicated policy.

**17. Reusing a solver object with un-reset state.** The sample creates a fresh `Search` per `solve` call to avoid leftover masks/counters.

**18. Not validating the full returned solution.** Having 81 digits is insufficient; check every row/column/box and every given clue.

## 14. Exercises and Checklist

**Exercise 1 — CSP Modeling:** for Sudoku, specify variables, value domains, constraints, and termination conditions. Compare with Latin squares and graph coloring.

**Exercise 2 — Bitmask:** row has 1,3,5; column has 2,7; box has 4,8. Compute the candidate mask. Answer is **6 and 9**.

**Exercise 3 — Box Index:** manually compute boxes for `(0,0)`, `(2,8)`, `(3,3)`, `(8,8)`; check region boundaries.

**Exercise 4 — Undo:** prove that placing a valid digit, running the branch, and undoing both board and all 3 masks restores initial state.

**Exercise 5 — MRV:** one cell has 0 candidates, another has 1 candidate. Can the current branch lead to a solution? Why must 0 be detected before continuing?

**Exercise 6 — Unsolvable Puzzle:** using the board in Section 8 with two dots, point out a cell with zero candidates despite non-duplicate clues.

**Exercise 7 — Multiple Solutions:** erase all 1s and 2s from a valid complete grid. Prove there are at least two solutions via global swapping.

**Exercise 8 — Bounded Counting:** implement `countUpToTwo`; explain when result 1 suffices to prove uniqueness and when 2 must be interpreted as 2+.

**Exercise 9 — Testing:** start from a valid solution and erase 1–3 cells. Compare the MRV solver against a first-empty-cell solver, verifying outputs and preservation of clues.

**Exercise 10 — Performance:** measure DFS node counts of first-empty-cell vs. MRV across varied puzzle difficulties. Why doesn't a single benchmark prove MRV is always faster?

**Exercise 11 — Diagonal Rules:** add two masks for Sudoku X, update candidate checks and rollback, and cross-check against an oracle verifying diagonals too.

**Exercise 12 — General Backtracking:** build a solver for N-Queens, pointing out similarities and differences in state, domains, and constraints.

**Pre-submission checklist:**

1. Are dimensions **9×9** with clear empty markers?
2. Are all initial clues valid with no row/column/box duplicates?
3. Are `board`, `rowMask`, `colMask`, and `boxMask` always consistent?
4. Does the candidate mask include only unforbidden digits?
5. When a cell has zero candidates, does it backtrack immediately?
6. Does MRV cell selection never omit any legal values?
7. Does every placement have a matching exact undo?
8. Is a snapshot captured before further backtracking?
9. Does counting up to two distinguish **0 / 1 / 2+** accurately?
10. If input must remain untouched, does the API preserve all caller data?
11. Is correctness proven via invariants and induction on empty cells?
12. Cross-checked against an independent oracle on unique, invalid, impossible, and ambiguous cases?

**Completion criterion:** you can model a grid-filling problem as a CSP, write **place–recurse–undo** backtracking, encode Sudoku constraints via bitmasks, select cells with MRV, distinguish existence from uniqueness, and test a Java 17+ solver against an independent verifier.
