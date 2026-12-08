# Grid Paths with Blocked States

**Grid paths with blocked states** is a class of **dynamic programming (DP)** problems: cells or states are arranged in a table, certain positions are forbidden, and we need to compute the **number of paths**, **reachability**, **minimum cost**, or **a valid path**. The most common form is an `R × C` rectangular grid, starting at the top-left corner, ending at the bottom-right corner, moving only **right** or **down**.

Unlike an unobstructed grid, a blocked state must **sever every path entering it**. During DP computation, neither stale nor default values from that cell may propagate to subsequent cells. At the same time, distinguish carefully among:

- **Blocked cell:** the cell itself is invalid to stand on or pass through.
- **Unblocked but unreachable cell:** valid terrain, yet every path from the start is blocked.
- **Reachable cell:** at least one valid path reaches it from the start.
- **Reachable cell with high cost:** in optimization problems, it is valid even if it does not lie on an optimal path.

This lesson covers state modeling, transition formulas, correctness proofs, boundary handling, memory compression, path counting with `BigInteger`, minimum-cost path finding, and path reconstruction in Java 17+. The focus is on **reading only valid states and preventing blocked states from contributing to the answer**.

## 1. Specification and Movement Assumptions

Given grid `blocked[R][C]`:

- `blocked[r][c] = true`: cell at row `r`, column `c` is blocked and cannot be entered.
- `blocked[r][c] = false`: cell is usable.
- Start `S=(0,0)`, target `T=(R-1,C-1)`.
- A valid step from `(r,c)` goes only to **`(r,c+1)`** or **`(r+1,c)`**, provided the target cell is inside the grid and unblocked.
- No moving up, left, or diagonally; no staying in place to create extra paths.
- Each path is a valid **sequence of moves** from S to T. Two distinct move sequences count as two distinct paths, even if their total costs are equal.

Example:

```text
S  .  .
.  #  .
.  .  T

S = (0,0)
T = (2,2)
# = blocked cell
. = open cell
```

There are exactly two valid paths:

```text
RRDD: (0,0) -> (0,1) -> (0,2) -> (1,2) -> (2,2)
DDRR: (0,0) -> (1,0) -> (2,0) -> (2,1) -> (2,2)
```

Here `R` in the move sequence stands for **right**, and `D` for **down**. The symbol `R` in `R × C` denotes the **number of rows**; context distinguishes the two meanings.

On an unobstructed grid, every path from `(0,0)` to `(R-1,C-1)` consists of `R-1` down steps and `C-1` right steps, giving `binomial(R+C-2,R-1)` ways. With obstacles, **you cannot just apply this formula** and ignore blocked positions.

## 2. State Definition for Counting Paths

Let `ways[r][c]` be the **number of valid paths from S to cell `(r,c)`**, assuming only right/down moves.

Formula:

```text
If cell (r,c) is blocked:
    ways[r][c] = 0

If (r,c) = (0,0) and unblocked:
    ways[0][0] = 1

If (r,c) is unblocked and not S:
    ways[r][c] =
        (r > 0 ? ways[r-1][c] : 0)
      + (c > 0 ? ways[r][c-1] : 0)
```

**Why add the two sources?** Every path to `(r,c)` other than S takes its **last step** from exactly one of two cells:

1. From `(r-1,c)` moving down, if `r>0`.
2. From `(r,c-1)` moving right, if `c>0`.

These two path sets are **disjoint** because their last steps differ. Every valid path to a predecessor can extend by one step into the current cell when the current cell is unblocked. Thus the count at the current cell equals the **sum** of paths from both predecessors. If the current cell is blocked, **no path may end at or pass through it**, so its value must be 0 regardless of how many paths reached its predecessors.

**Why initialize S to 1?** There is one way to start at S without taking any step: the **empty path** to the starting cell itself. The value 1 acts as the counting identity so cells adjacent to S receive one initial path. If S is blocked, `ways[0][0]=0`, not 1.

## 3. Example Table and Filling Process

Consider a `3 × 3` grid with a center obstacle:

```text
blocked:            ways:
.  .  .             1  1  1
.  #  .             1  0  1
.  .  .             1  1  2
```

Reading top-to-bottom, left-to-right:

- `ways[0][0]=1`: start cell is unblocked.
- First row has no source above, so `ways[0][1]=1`, `ways[0][2]=1`.
- `ways[1][0]=1`: reached from `(0,0)`.
- `ways[1][1]=0`: blocked cell; do **not** add `ways[0][1]` and `ways[1][0]`.
- `ways[1][2]=ways[0][2]+ways[1][1]=1+0=1`.
- `ways[2][1]=ways[1][1]+ways[2][0]=0+1=1`.
- `ways[2][2]=ways[1][2]+ways[2][1]=1+1=2`.

The answer is **2** paths, matching `RRDD` and `DDRR` above. This also illustrates that **a blocked state contributes no paths to other states**.

### Unreachable does not mean blocked

Consider the grid:

```text
S  #  .
#  .  T
```

Cells `(0,2)`, `(1,1)`, and `(1,2)` are unblocked yet **have no path from S**. Their DP values are still **0**, while `blocked=false`. Do not conflate every cell with `ways=0` as an obstacle: a state can be valid yet unreachable.

Similarly, if the destination is unblocked yet all paths to it are cut off, **the path count is 0**; that is not a calculation error.

## 4. 2D DP Implementation and Invariant

Pseudocode:

```text
ALGORITHM COUNT_PATHS_2D(blocked)
    R <- number of rows
    C <- number of columns
    IF R = 0 OR C = 0 THEN RETURN 0 END IF

    CREATE ways[R][C] filled with 0

    FOR r FROM 0 TO R-1 DO
        FOR c FROM 0 TO C-1 DO
            IF blocked[r][c] THEN
                ways[r][c] <- 0
            ELSE IF r = 0 AND c = 0 THEN
                ways[r][c] <- 1
            ELSE
                up <- (r > 0) ? ways[r-1][c] : 0
                left <- (c > 0) ? ways[r][c-1] : 0
                ways[r][c] <- up + left
            END IF
        END FOR
    END FOR

    RETURN ways[R-1][C-1]
END ALGORITHM
```

**Table-filling invariant:** before computing `(r,c)` in row-major order, every state from the **previous row** and from **columns to the left in the current row** already holds its exact path count; blocked states in the processed region hold 0.

Each cell depends only on **above** and **left**, so this scan order is a **topological order** of the dependency graph. No path can return to an earlier cell because `r+c` increases by 1 on every move. Therefore DP solves the problem in a **single pass** without iterative search or general shortest-path algorithms.

**Proof of correctness by induction:** induct on `r+c`. Base case is S, having one empty path if unblocked. Assume all cells with smaller coordinate sum than `r+c` are correct. Every path to an unblocked cell `(r,c)` has a unique last step from above or left, both having smaller coordinate sum. The total count matches the recurrence. If blocked, no valid path can reach that cell, so 0 is exact. By induction, all cells—and specifically the target—are correct.

**Termination:** two loops iterate over finitely many `R*C` cells without recursion; the algorithm always terminates for valid grids.

## 5. Compressing Memory Down to a Single Row

To compute paths to `(r,c)`, we need only the **cell above from the previous row** and the **cell to the left just computed on the current row**. Storing all DP rows is unnecessary if only **the path count to the target** is required.

Use a 1D array `ways[c]` of length `C`:

```text
ALGORITHM COUNT_PATHS_1D(blocked)
    R <- number of rows
    C <- number of columns
    IF R = 0 OR C = 0 THEN RETURN 0 END IF

    CREATE ways[0..C-1] filled with 0
    ways[0] <- 1

    FOR r FROM 0 TO R-1 DO
        FOR c FROM 0 TO C-1 DO
            IF blocked[r][c] THEN
                ways[c] <- 0
            ELSE IF c > 0 THEN
                ways[c] <- ways[c] + ways[c-1]
            END IF
        END FOR
    END FOR

    RETURN ways[C-1]
END ALGORITHM
```

**Why is left-to-right mandatory here?** Right before processing `(r,c)`:

- `ways[c]` still holds **the path count from above `(r-1,c)`** (previous row).
- `ways[c-1]` has already been processed in the **current row**, holding the path count from the left.
- Hence `ways[c] += ways[c-1]` matches the 2D recurrence.

Upon hitting a blocked cell, you must set **`ways[c]=0` immediately**, even if that column previously had many paths from the row above. If you merely `continue` without clearing the cell, cells in the next row would read **stale counts from a forbidden state** and count paths straight through obstacles.

### 1D state example

With a center obstacle on the `3 × 3` grid:

```text
Init:             [1, 0, 0]
After row 0 (...): [1, 1, 1]
After row 1 (.#.): [1, 0, 1]
After row 2 (...): [1, 1, 2]
```

On row 1, column 1 is blocked; `ways[1]` was 1 yet **must be overwritten with 0**. At column 2, the sum uses `ways[2]` from above (1) and `ways[1]` from the current row (0), giving 1.

**Arithmetic complexity:** both 2D and 1D evaluate `O(RC)` DP cells, adding at most two numbers per cell; 2D stores `O(RC)` entries while 1D stores `O(C)`. When using arbitrary-precision integers like `BigInteger`, addition time and bit storage scale with path count magnitude; thus `O(RC)` counts **steps/arithmetic additions**, not automatically constant-time bit operations.

## 6. Path Counts Can Exceed Integer Limits

Without obstacles, the number of paths from top-left to bottom-right is:

```text
Choose(R + C - 2, R - 1)
```

For moderately large grids, this grows rapidly and exceeds `int` and `long`. Counting in `int` and overflowing yields negative or wrong numbers despite a right DP recurrence.

There are three choices depending on specification:

1. **Exact count:** use `java.math.BigInteger`. That is used in the Java example below.
2. **Count modulo M:** if the problem specifies `count mod M`, perform additions modulo M carefully. Never add modulo on your own when exact counts are required.
3. **Guaranteed input bounds:** use `long` only when proven/specified not to overflow, or use overflow checks and report errors appropriately.

**Never use `double` to store exact path counts**, since large integers cannot be represented exactly in floating point.

## 7. Reachability: Boolean DP

If the problem only asks **whether at least one path exists**, we do not need to count all paths exactly. Define:

`reachable[r][c] = true` when a valid path exists from S to `(r,c)`.

Formula:

```text
If blocked:
    reachable[r][c] = false

If cell is S and unblocked:
    reachable[0][0] = true

If cell is unblocked and not S:
    reachable[r][c] =
        (r > 0 AND reachable[r-1][c])
        OR
        (c > 0 AND reachable[r][c-1])
```

This has the **same dependency graph** as counting, replacing addition with **OR**. For reachability, unreachable cells and blocked cells both have `reachable=false`; however, keep the **separate `blocked` grid** if you need to tell the two reasons apart.

Boolean DP can be compressed to one row scanned left-to-right. Even though with two moves and monotone state, counting with `BigInteger` and checking `count.signum()>0` also answers reachability—it usually costs far more resources than needed when only a Boolean is wanted.

## 8. Minimum-Cost Path with Blocked States

An important variant: each unblocked cell `(r,c)` has an **entry cost `cost[r][c]`**, and we want a path from S to T with **minimum total cost**. Here costs are **non-negative** integers and **include both the start cell and the destination cell**.

Define `best[r][c]` as the **minimum cost of a valid path** from S to `(r,c)`. When unreachable or blocked, use a distinct **UNREACHABLE** marker; **never use 0**, since an optimal cost could genuinely be 0.

```text
If (r,c) is blocked:
    best[r][c] = UNREACHABLE

If (r,c) is S and unblocked:
    best[0][0] = cost[0][0]

If (r,c) is unblocked and not S:
    candidates <- all reachable predecessors
                  among best[r-1][c], best[r][c-1]

    IF candidates is empty THEN
        best[r][c] <- UNREACHABLE
    ELSE
        best[r][c] <- cost[r][c] + MIN(candidates)
    END IF
```

**Never add to a numeric infinity sentinel without checking.** For instance, using `Integer.MAX_VALUE` as UNREACHABLE and computing `INF + cost` overflows into a huge negative number, turning an unreachable cell into a seemingly very "cheap" path. The Java code uses `null` **internally inside the table** for unreachable, and `BigInteger` for costs so overflow never occurs.

### Example with center obstacle

```text
blocked:           cost:
.  .  .            1  2  3
.  #  .            4  #  1
.  .  .            5  2  1
```

Only two paths exist:

| Move sequence | Visited cells, including S and T | Total cost |
| --- | --- | ---: |
| `RRDD` | `1 + 2 + 3 + 1 + 1` | **8** |
| `DDRR` | `1 + 4 + 5 + 2 + 1` | 13 |

Thus the minimum cost is **8**, and an optimal path is `RRDD`. The number 8 **is not the number of paths**; the path count on the same example is **2**. Do not confuse counting DP with optimization DP.

### Reconstructing a minimum-cost path

To output the move sequence, store `parent[r][c]`:

- `'D'`: arrived at the current cell **from above** (last step went down).
- `'R'`: arrived at the current cell **from the left** (last step went right).
- No parent at S, blocked cells, or unreachable cells.

When both sources tie in cost, the program prefers the **source above** for deterministic output. This only breaks ties among **equally optimal** paths and does not affect minimum total cost.

From T, trace `parent` back to S and **reverse** the recorded move string. Since every backward step decreases `r+c` by 1, the loop is guaranteed to stop when parents are valid.

**Important note:** compressing the cost array to a single row can preserve **optimal cost**, yet if you also must reconstruct a path, do not assume the final row alone holds enough data. The program below keeps 2D `best` and `parent` tables when path reconstruction is required.

## 9. Proof of Correctness for Minimum-Cost Path

Any path to `(r,c)` other than S arrives from above or from the left on its final step. Thus a path to this cell has the form:

`(path to a predecessor cell) + (step into current cell)`.

Among all valid paths coming through the same predecessor, if the prefix path were **not optimal**, replacing it with a cheaper path to that predecessor keeps the last step valid while lowering total cost. Therefore we only need the **optimal cost of each predecessor**.

For each unblocked cell:

`best[r][c] = cost[r][c] + min(best[top],best[left])`

where `min` inspects only **reachable** sources. If neither source is reachable, the current cell is unreachable. This is **optimal substructure**.

**Induction on `r+c`** mirrors counting: S is accurate by definition; cells depend on cells with smaller coordinate sum already solved accurately; taking the minimum among valid predecessors yields an optimal path. Obstacles stay UNREACHABLE and cannot be traversed. At T, the result is either the optimal cost or no-path.

With right/down moves only, the state graph is a **DAG** because each step increases `r+c`. DP needs no Dijkstra here. If moving **up, down, left, right** were permitted, cycles could occur; the above/left recurrence would **no longer suffice**, requiring a graph model/algorithm matching the weights and problem rules.

## 10. Java 17+: 2D Counting, 1D Counting, and Cheapest Path

The complete program below uses:

- `boolean[][] blocked` for the obstacle map.
- `BigInteger` for exact path counts, even beyond `long`.
- `BigInteger[][] best` and `char[][] parent` for minimum cost and one optimal path.
- `Optional<Route>` for path-found / no-path instead of using a magic cost sentinel to pretend there is no solution.
- Checks for rectangular grids, `null` rows/arrays, non-negative costs, and matching dimensions.
- Top-to-bottom, left-to-right scan; handling blocked cells **before** adding/optimizing.

Create file **`BlockedGridPathsDemo.java`**:

```java
import java.math.BigInteger;
import java.util.Arrays;
import java.util.Objects;
import java.util.Optional;

public class BlockedGridPathsDemo {
    record Route(BigInteger cost, String moves) {}

    private static int columns(boolean[][] blocked) {
        Objects.requireNonNull(blocked, "blocked");
        if (blocked.length == 0) {
            return 0;
        }
        Objects.requireNonNull(blocked[0], "row");
        int cols = blocked[0].length;
        for (boolean[] row : blocked) {
            Objects.requireNonNull(row, "row");
            if (row.length != cols) {
                throw new IllegalArgumentException("Ragged grid");
            }
        }
        return cols;
    }

    private static void validateCosts(
            boolean[][] blocked, long[][] costs, int cols) {
        Objects.requireNonNull(costs, "costs");
        if (costs.length != blocked.length) {
            throw new IllegalArgumentException("Row count mismatch");
        }
        for (long[] row : costs) {
            Objects.requireNonNull(row, "cost row");
            if (row.length != cols) {
                throw new IllegalArgumentException("Column count mismatch");
            }
            for (long cost : row) {
                if (cost < 0) {
                    throw new IllegalArgumentException("Negative cell cost");
                }
            }
        }
    }

    public static BigInteger countPaths2D(boolean[][] blocked) {
        int cols = columns(blocked);
        int rows = blocked.length;
        if (rows == 0 || cols == 0) {
            return BigInteger.ZERO;
        }

        BigInteger[][] dp = new BigInteger[rows][cols];

        for (int r = 0; r < rows; r++) {
            for (int c = 0; c < cols; c++) {
                if (blocked[r][c]) {
                    dp[r][c] = BigInteger.ZERO;
                } else if (r == 0 && c == 0) {
                    dp[r][c] = BigInteger.ONE;
                } else {
                    BigInteger fromUp =
                            r > 0 ? dp[r - 1][c] : BigInteger.ZERO;
                    BigInteger fromLeft =
                            c > 0 ? dp[r][c - 1] : BigInteger.ZERO;
                    dp[r][c] = fromUp.add(fromLeft);
                }
            }
        }
        return dp[rows - 1][cols - 1];
    }

    public static BigInteger countPaths1D(boolean[][] blocked) {
        int cols = columns(blocked);
        int rows = blocked.length;
        if (rows == 0 || cols == 0) {
            return BigInteger.ZERO;
        }

        BigInteger[] dp = new BigInteger[cols];
        Arrays.fill(dp, BigInteger.ZERO);
        dp[0] = BigInteger.ONE;

        for (int r = 0; r < rows; r++) {
            for (int c = 0; c < cols; c++) {
                if (blocked[r][c]) {
                    dp[c] = BigInteger.ZERO;
                } else if (c > 0) {
                    dp[c] = dp[c].add(dp[c - 1]);
                }
            }
        }
        return dp[cols - 1];
    }

    public static Optional<Route> cheapestPath(
            boolean[][] blocked, long[][] costs) {
        int cols = columns(blocked);
        validateCosts(blocked, costs, cols);
        int rows = blocked.length;

        if (rows == 0 || cols == 0 ||
                blocked[0][0] || blocked[rows - 1][cols - 1]) {
            return Optional.empty();
        }

        BigInteger[][] best = new BigInteger[rows][cols];
        char[][] parent = new char[rows][cols];

        for (int r = 0; r < rows; r++) {
            for (int c = 0; c < cols; c++) {
                if (blocked[r][c]) {
                    continue;
                }

                BigInteger current = BigInteger.valueOf(costs[r][c]);

                if (r == 0 && c == 0) {
                    best[r][c] = current;
                    continue;
                }

                BigInteger up = r > 0 ? best[r - 1][c] : null;
                BigInteger left = c > 0 ? best[r][c - 1] : null;

                if (up == null && left == null) {
                    continue; // Open cell but unreachable.
                }

                if (up != null &&
                        (left == null || up.compareTo(left) <= 0)) {
                    best[r][c] = up.add(current);
                    parent[r][c] = 'D'; // Last step went down.
                } else {
                    best[r][c] = left.add(current);
                    parent[r][c] = 'R'; // Last step went right.
                }
            }
        }

        if (best[rows - 1][cols - 1] == null) {
            return Optional.empty();
        }

        StringBuilder backwards = new StringBuilder();
        int r = rows - 1;
        int c = cols - 1;

        while (r != 0 || c != 0) {
            char step = parent[r][c];
            backwards.append(step);
            if (step == 'D') {
                r--;
            } else if (step == 'R') {
                c--;
            } else {
                throw new AssertionError("Broken parent chain");
            }
        }

        return Optional.of(new Route(
                best[rows - 1][cols - 1],
                backwards.reverse().toString()));
    }

    private static String show(Optional<Route> route) {
        if (route.isEmpty()) {
            return "none";
        }
        Route r = route.get();
        String moves = r.moves().isEmpty() ? "(empty)" : r.moves();
        return r.cost() + " moves=" + moves;
    }

    public static void main(String[] args) {
        boolean[][] centerBlocked = {
            {false, false, false},
            {false, true,  false},
            {false, false, false}
        };
        long[][] costs = {
            {1, 2, 3},
            {4, 0, 1},
            {5, 2, 1}
        };

        System.out.println("center2D=" + countPaths2D(centerBlocked));
        System.out.println("center1D=" + countPaths1D(centerBlocked));
        System.out.println("centerMin=" +
                show(cheapestPath(centerBlocked, costs)));

        boolean[][] noPath = {
            {false, true},
            {true, false}
        };
        long[][] noPathCost = {{1, 1}, {1, 1}};
        System.out.println("noPathCount=" + countPaths1D(noPath));
        System.out.println("noPathMin=" +
                show(cheapestPath(noPath, noPathCost)));

        boolean[][] startBlocked = {
            {true, false},
            {false, false}
        };
        System.out.println("startBlocked=" + countPaths1D(startBlocked));

        boolean[][] oneCell = {{false}};
        System.out.println("oneCellCount=" + countPaths2D(oneCell));
        System.out.println("oneCellMin=" +
                show(cheapestPath(oneCell, new long[][]{{7}})));

        System.out.println("emptyGrid=" +
                countPaths1D(new boolean[0][]));
        System.out.println("zeroColumns=" +
                countPaths2D(new boolean[][]{{}, {}}));

        boolean[][] tie = {{false, false}, {false, false}};
        long[][] tieCosts = {{1, 1}, {1, 1}};
        System.out.println("tieCount=" + countPaths1D(tie));
        System.out.println("tieMin=" +
                show(cheapestPath(tie, tieCosts)));
    }
}
```

Compile and run with Java 17 or later:

```bash
javac BlockedGridPathsDemo.java
java BlockedGridPathsDemo
```

**Exact output:**

```text
center2D=2
center1D=2
centerMin=8 moves=RRDD
noPathCount=0
noPathMin=none
startBlocked=0
oneCellCount=1
oneCellMin=7 moves=(empty)
emptyGrid=0
zeroColumns=0
tieCount=2
tieMin=3 moves=RD
```

### Explaining the results

- `center2D` and `center1D` are both **2**: different storage layouts, identical counting formula.
- `centerMin=8 moves=RRDD`: upper route costs 8, lower route costs 13; thus the program chooses `RRDD`.
- `noPathCount=0`: both the cell right of S and below S are blocked. Target is unblocked yet **unreachable**; `cheapestPath` returns `none`.
- `startBlocked=0`: the start cell cannot be entered, so zero paths exist.
- `oneCellCount=1`: for a single unblocked cell, the empty path from S to T itself counts as one path. Optimal cost equals the single cell's cost 7, with `moves=(empty)`.
- `emptyGrid` and `zeroColumns` return 0 because no start and end cells exist. The code accepts grids with 0 rows or rows with 0 columns.
- `tieCount=2`: an open `2 × 2` grid has two sequences `RD`, `DR`. All cell costs are 1, so minimum cost is 3 for both. Because tie-breaking **prefers the source above**, the program reconstructs `RD`.

**Costs and limits:** 2D counting holds `O(RC)` `BigInteger` objects; 1D counting holds `O(C)` `BigInteger` references. Optimal path with reconstruction uses `O(RC)` for `best` and `parent`. Both counting and optimization visit `O(RC)` cells; big-integer addition cost scales with bit length of path counts/costs.

## 11. When One Dimension Is Not Enough to Reconstruct a Path

For **counting only** or **minimum cost only**, the above/left recurrence compresses to one row. However, if a **specific path** must be output, keeping only `best[c]` discards which **predecessor** produced optimal values on earlier rows.

Options to handle this:

1. **Keep a 2D `parent` table**, as in the Java above, alongside costs or enough info for reconstruction.
2. **Store the full DP table** when sizes allow; trace backwards from the target across states satisfying the optimal transition.
3. **Recompute portions of DP** during reconstruction, trading extra time for less memory; must be designed and proved separately.
4. If only **any valid path** is needed rather than an optimal one, record a predecessor the first time each cell becomes reachable, though enough info must still be kept to rebuild the path; do not assume the 1D count array stores a path already.

**Do not confuse "uses little memory" with "retains enough data for every output type".** DP compression must match both the **transition recurrence** and the **requested outputs**.

## 12. Edge Cases and Variants

| Case | Path count | Minimum cost |
| --- | --- | --- |
| Empty grid or 0 columns | 0 | No path. |
| S or T blocked | 0 | No path. |
| `1 × 1` grid, open cell | 1 empty path | Cost of that single cell. |
| Open cell yet all paths to it blocked | 0 at that cell | UNREACHABLE at that cell. |
| Single row or single column, all open | 1 | Sum of cell costs along the unique path. |
| All cells open | Binomial `C(R+C-2,R-1)` | Min DP from above/left. |
| Multiple cheapest paths | Count all valid paths, not just optimal ones | Break ties per rule if returning one path. |
| Diagonal moves allowed | Add `(r-1,c-1)` to recurrence | Also check diagonal and cell validity. |
| Four-directional movement allowed | Two-source above/left formula is insufficient | Graph may have cycles; pick suitable algorithm. |

### Dynamic obstacles

If an obstacle is added or removed **after DP was computed**, you cannot just patch `ways[r][c]` at that cell and assume later cells stay valid. Every state that can **depend** on the changed cell may be affected. With right/down movement only, the affected region consists of cells with row and column **no smaller than** the changed coordinates, though not every cell's value necessarily changes.

If there are many queries toggling obstacles, rerunning `O(RC)` per query can be slow. Then look for data structures or update algorithms suited to grid size, query count, and move rules. Never apply a static DP table verbatim to mutated data without updating dependencies.

### Multiple starts or targets

If a problem gives multiple starting points, you can initialize path counts at each valid source, yet must clarify **whether 0-step paths at each source count**, whether paths may pass through other sources, and whether sources can receive contributions from earlier sources. Likewise, multiple targets require defining how outputs aggregate. The basic formula here assumes a **unique `S=(0,0)`** and **unique `T=(R-1,C-1)`**.

## 13. Common Mistakes

1. **Not assigning 0 when encountering a blocked cell.** In 1D DP, stale values from the previous row let the algorithm count paths straight through obstacles.
2. **Initializing `S=1` even when S is blocked.** Must check `blocked[0][0]`; if S is blocked, zero paths exist.
3. **Returning 1 for every `1×1` grid.** True only when the sole cell is open; if blocked, count is 0.
4. **Conflating blocked cells with unreachable cells.** Both have `ways=0`, yet terrain validity differs.
5. **Adding from below or right wrongly** in an S-to-T recurrence when moves are only down/right.
6. **Iterating 1D row right-to-left.** `ways[c-1]` is not yet the current row's value, breaking the formula.
7. **Counting diagonal neighbors** when only right and down moves are allowed; overcounts paths.
8. **Forgetting row/column bounds checks**, causing negative indices or out-of-bounds access.
9. **Using 0 as UNREACHABLE in cost problems.** Valid costs can equal 0; use a distinct state.
10. **Adding to INF unchecked**, overflowing or creating "best negative cost" paths from unreachable states.
11. **Using `int` for path counts when results are large**, overflowing silently.
12. **Confusing path count with path cost**: the same grid can have 2 paths while the optimal path costs 8.
13. **Omitting the start cell's cost** when the spec includes all traversed cells.
14. **Claiming 1D DP can reconstruct a path without extra storage.** The final values lack information about chosen steps.
15. **Allowing 4-directional moves while keeping the two-source DAG formula.** With cycles, the recurrence and scan order must be reconsidered.
16. **Not validating ragged grids** (rows of different lengths) while assuming `C=blocked[0].length`.
17. **Treating blocked cells as merely very high cost**: a blocked cell is **invalid**, not permissible as a last resort.

## 14. Self-Practice Exercises with Solutions

**Question 1.** On a `3 × 3` grid with center cell `(1,1)` blocked, moving only right/down, how many paths go from `(0,0)` to `(2,2)`? **Answer:** 2 paths, `RRDD` and `DDRR`; neither passes through the center cell.

**Question 2.** In that same grid, why is `ways[1][1]=0` even though both the cell above and cell to the left have 1 path? **Answer:** because cell `(1,1)` itself is blocked; no valid path may enter it.

**Question 3.** With `blocked=[[false,true],[true,false]]`, the destination is open. What is the path count? **Answer:** 0. Both first moves lead to obstacles, so leaving S validly is impossible.

**Question 4.** Why is `ways[c]=0` mandatory right when encountering an obstacle in the 1D version? **Answer:** because `ways[c]` still holds the path count of the cell in the row above; keeping it would propagate forbidden paths down or to the right.

**Question 5.** A `1 × 1` grid has one open cell. How many paths go from S to T? **Answer:** 1 path with 0 steps. If that cell is blocked, path count is 0.

**Question 6.** An unobstructed `3 × 4` grid, moving down/right only. How many paths exist? **Answer:** `C(5,2)=10`, choosing positions for two down steps out of 5 total steps.

**Question 7.** With the cost table and center obstacle in Section 8, why is the cheapest path `RRDD`? **Answer:** sum `1+2+3+1+1=8`, whereas `DDRR` sums to `1+4+5+2+1=13`. No other paths exist.

**Question 8.** If every cell has cost 0, can `best=0` represent "no path"? **Answer:** no. A valid path also has cost 0, so a distinct UNREACHABLE marker is required.

**Question 9.** If exact path counts are needed on a huge grid, what numeric type should Java use? **Answer:** `BigInteger` if no small bound is guaranteed; if the problem specifies modulo, perform exact modular counting as requested.

**Question 10.** How do 2D table counting and 1D single-row counting compare in complexity? **Answer:** same `O(RC)` DP cells; 2D stores `O(RC)` values, 1D stores `O(C)` values, excluding big-integer bit lengths.

**Question 11.** A problem allows moving left, right, up, and down. Can you use `ways[r][c]=ways[r-1][c]+ways[r][c-1]`? **Answer:** no. The graph can have cycles and additional incoming neighbors; specify whether "path" allows revisiting cells and choose a suitable algorithmic model.

**Question 12.** If the problem asks for the **move string of the cheapest path**, is keeping only the final `best[c]` enough? **Answer:** not automatically. You need `parent`/traceback info or DP recomputation to reconstruct it.

## 15. Checklist for Solving Grid Paths with Blocked States

1. **Model:** identify rows/columns, blocked cells, start/end cells, and allowed move directions.
2. **Output definition:** path count, reachability check, minimum cost, or outputting a path?
3. **Initialization:** blocked S must give 0 paths / no path; valid S has one empty path to itself.
4. **Formula:** draw only from **valid predecessor states**. Counting sums; existence ORs; optimization takes min.
5. **Obstacles:** set 0 for counting / false for reachable / UNREACHABLE for min; never let stale values leak through a blocked cell.
6. **Traversal order:** with right/down moves only, top-to-bottom and left-to-right is topological order.
7. **1D compression:** read above from **old row** and left from **new row**; clear blocked cells on time.
8. **Numeric range:** path counts can exceed `long`; unreachable costs need a distinct marker to avoid overflow.
9. **Reconstruction:** if a path is needed, plan `parent` or traceback strategy from the start.
10. **Complexity:** account for `O(RC)` transition steps, memory from 2D/1D choice, and big-integer cost.
11. **Edge tests:** empty, `1×1`, blocked S/T, both initial steps blocked, no obstacles, single row/column, and tied optimal paths.

**Key Takeaway:** Grid DP with obstacles is correct when every state is computed from **genuinely valid predecessors**, and **blocked cells neither originate nor forward paths**. Single-row counting saves memory, provided blocked cells are cleared immediately. For optimization problems, distinguish **cost 0** from **no path**, and store reconstruction info whenever the problem asks to output a path.
