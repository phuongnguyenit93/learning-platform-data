# Frontier Dynamic Programming on Narrow Boards

**Frontier dynamic programming (frontier DP, profile DP, broken-profile DP)** is a technique for processing a grid or board where one dimension is relatively small. We scan row by row, column by column, or cell by cell; rather than remembering every choice made across the old part of the board, the algorithm keeps only the **state along the boundary** between the processed portion and the unprocessed portion. A state is typically a **bitmask** representing boundary cells already occupied or constraints the remaining portion must continue to satisfy.

Key idea: the portion of the board far behind the frontier is already finalized. If all interactions between past and future pass through a narrow boundary, different configurations of the processed region that share the **same boundary state** can be merged into one DP entry. State count therefore depends **exponentially on the narrow width `w`**, rather than exponentially on total board area `H×w`.

This lesson belongs to **Structural Dynamic Programming**. The main example is **counting tilings of unblocked cells on a narrow board using `1×2` dominoes**, placed horizontally or vertically so every empty cell is covered exactly once. This example highlights mask semantics, boundary transitions, evaluation order, proofs of no undercounting or double-counting, `O(2^w)` memory, width-dependent complexity, and a Java 17+ implementation.

**After this lesson, you will be able to:** recognize when frontier DP fits; choose the scan direction minimizing the frontier; define the "cells already occupied from the previous row" state; write transitions filling empty cells of the current row; handle blocked cells and final boundaries; count ways modulo a prime; prove invariants; distinguish simple occupancy masks from frontier DP requiring **endpoint connectivity**; and test with brute force on small boards.

## 1. Why Does a Narrow Board Make DP Feasible?

Given a board with `R` rows and `C` columns. Searching all domino placements by brute force branches exponentially in the area `R×C`. Yet a domino has size **`1×2`**, so once a row is finished, every domino that can affect the next row must **cross the exact boundary between those two rows**.

Thus, the past only needs to tell the future: **which columns of the next row already hold the lower half of a vertical domino extending down from the row just finished**. Different tilings of earlier rows sharing that exact occupancy pattern can have their **counts summed together**.

Scanning along one dimension with:
- `H` = number of layers/rows processed.
- `w` = number of cells per layer — the **frontier width**.
- `w = min(R,C)` when a rectangular board can be rotated without changing the answer.

We need at most **`2^w` masks** just to record whether each of the `w` boundary positions is occupied. For `w=3` there are 8 masks, for `w=10` there are 1,024 masks, and for `w=20` there are 1,048,576 masks. That gap explains why this method excels when one dimension is small.

**Do not conclude every narrow-board problem needs only `2^w` states.** In problems maintaining path connectivity, connected components, or cycle constraints, a single "occupied" bit is insufficient; boundary states may need to store endpoint pairings, component labels, and extra metadata. Domino tiling is a foundational example with simple boundary states.

## 2. Domino Tiling Problem Statement

Given an `R×C` rectangular board. Some cells may be **blocked** and must not be covered. All remaining cells must be covered **exactly once** by `1×2` dominoes, each covering two **horizontally or vertically adjacent** cells. Dominoes may not cover blocked cells or extend outside the board.

How many **tilings exist**? Two tilings differ if the sets of domino placements differ; the order in which dominoes are placed during search does not matter. To keep results manageable across board sizes, we compute counts **modulo `1,000,000,007`** (abbreviated `MOD`).

### Input Checks

1. **Odd number of empty cells ⇒ 0 tilings**, since every domino covers two cells. This is a necessary condition, **not sufficient**: even with an even number of empty cells, geometry and blocked cells can make tiling impossible.
2. **Zero empty cells ⇒ one empty tiling.** By convention the count is **1**: place zero dominoes and every empty cell is covered. This also holds for boards with 0 rows or 0 columns.
3. **Rectangular board:** all rows must have equal length. With `boolean[][]` in Java, rows can have ragged lengths or be null, so validate upfront.
4. This specific problem uses only `1×2` dominoes, no other tiles; L-trominoes or pieces spanning more than two rows require redesigning boundary states and transitions.
5. If exact counts rather than modulo counts are required, use `BigInteger` or prove the integer type cannot overflow. `MOD` is specifically the contract of the Java example.

### Sample Counts Without Blocked Cells

| Board | Tilings | Reason or check |
|---|---:|---|
| 1×1 | 0 | One empty cell cannot form a domino |
| 1×2 | 1 | One horizontal domino |
| 1×6 | 1 | One tiling using three dominoes |
| 2×2 | 2 | Two horizontal or two vertical |
| 2×3 | 3 | Three classic patterns |
| 2×4 | 5 | Fibonacci sequence by column count |
| 3×3 | 0 | Nine empty cells, odd |
| 3×4 | 11 | 11 valid configurations |
| 4×4 | 36 | 36 valid configurations |

These counts tally distinct **geometric tilings**, not domino placement sequences.

## 3. Choosing the Scan Direction for the Narrowest Frontier

We can scan either row-by-row or column-by-column. For an `R×C` board, if `R≤C`, **scanning columns** (each frontier has `R` cells) is usually far better than scanning rows (frontier of `C` cells). Conversely, if `C≤R`, scan rows.

For dominoes, transposing `R` and `C` preserves the tiling count via a one-to-one bijection between tilings of the original board and its transpose. Blocked cells transpose accordingly.

Set:

**`H=max(R,C)`**, **`w=min(R,C)`**.

We process an oriented board of `H` rows and `w` columns. In Java, transposition can be done **via index mapping** without allocating a second `R×C` boolean array. When transposed:
- Oriented row `r` corresponds to column `r` of the original board.
- Oriented column `c` corresponds to row `c` of the original board.
- Oriented blocked cell `(r,c)` reads `blocked[c][r]`.

When not transposed, oriented cell `(r,c)` reads `blocked[r][c]`.

**Why does this matter?** On a `2×100` board, scanning original rows creates a width-100 frontier, impossible for a small integer mask. Scanning original columns creates a width-2 frontier with just 4 states. For frontier DP, **scan orientation can decide whether the problem is solvable at all**.

## 4. Defining Frontier States

Suppose we are about to process oriented row `r`, with `0≤r<H`. Define:

**`dp[mask]` = number of valid tilings of rows `0..r−1` in which vertical dominoes crossing the boundary occupy exactly the cells of row `r` whose bit is 1 in `mask`.**

`mask` has `w` bits. Bit `c` (0-indexed) equal to 1 means cell `(r,c)` **is already covered by a vertical domino placed from row `r−1`**, so it must not be covered again in the current row.

Bit 0 **does not guarantee the cell is empty**: it only means the cell **has not yet been occupied by a domino from the previous row**. That cell might still be blocked, which is why a separate blocked mask is needed.

Define:

- `blockedMask[r]`: mask with bit 1 at blocked cells of row `r`.
- `incomingMask`: mask carried from row `r−1` into row `r`.
- `occupied = incomingMask | blockedMask[r]`: all positions in row `r` that need not / must not be covered in row `r`.
- `outgoingMask`: mask marking cells of **row `r+1`** that will be occupied by vertical dominoes starting in row `r`.

### Key Invariant

A valid state `dp[mask]` satisfies:

1. **Every unblocked cell in rows strictly before `r` is covered exactly once.**
2. No domino extends past row `r`.
3. Cells of row `r` already holding the bottom half of a vertical domino are marked **precisely by `mask`**.
4. No two dominoes overlap; no domino covers a blocked cell.

At `r=0`, there is no previous row, so the sole valid state is `dp[0]=1`: one way having placed nothing and with no domino hanging across the top border. All other masks are 0.

### Rejecting Masks Entering Blocked Cells

If `(incomingMask & blockedMask[r]) != 0`, a vertical domino from the previous row poked into a blocked cell in row `r`. That state is **invalid** and must be skipped.

The Java code also checks upfront before placing a vertical domino down into a **blocked cell of the next row**; thus invalid masks are usually pruned at generation time, while the check at the start of each row acts as a **safety guard for the invariant** and clarifies the correctness condition.

## 5. State Transition: Completely Filling the Current Row

For every `mask` with `dp[mask] > 0`, we enumerate **all ways to finish the remaining unoccupied cells of row `r`** using horizontal dominoes within row `r` or vertical dominoes reaching from row `r` into row `r+1`.

We use a small recursive helper `fillRow` solely to **generate transitions within a single row**. This is not whole-board brute force: all prior rows are already aggregated into `dp[mask]`.

At each step, find the **first unoccupied cell** at column `c`:

1. **Horizontal placement:** if `c+1<w` and both `(r,c)` and `(r,c+1)` are free, place a horizontal domino covering both, mark them occupied, and recurse.
2. **Vertical placement:** if `r+1<H` and `(r+1,c)` is **unblocked**, place a vertical domino covering `(r,c)` and `(r+1,c)`, mark `(r,c)` occupied, set bit `c` in `outgoingMask`, and recurse.
3. If neither choice is valid, this branch fails; add nothing.
4. When **no unoccupied cells remain in row `r`**, we have found a valid transition from `incomingMask` to `outgoingMask`. Add `dp[incomingMask]` to `next[outgoingMask]` modulo `MOD`.

Picking the **first free cell** is crucial: it guarantees every geometric tiling of the row is generated **exactly once**. Allowing arbitrary cell selection order would overcount the same set of dominoes across different placement sequences.

### Abstract Transition Formula

Let `T_r(in,out)` denote the **number of ways to tile row `r` itself** compatible with incoming mask `in` and outgoing mask `out`, respecting obstacles and board edges. Then:

**`dpNext[out] = Σ_in dp[in] × T_r(in,out) (mod MOD)`.**

`fillRow` enumerates row tilings and accumulates directly into `dpNext`, avoiding explicitly materializing matrix `T`. When multiple row tilings produce the same `out`, they are added once per distinct geometric pattern.

After finishing row `r`, assign `dp=dpNext` and advance to row `r+1`.

**Final answer:** after all `H` rows, return **`dp[0]`**. No domino may protrude below the bottom border, so `outgoingMask` after the last row must be 0. In code, vertical placement is forbidden on the final row.

## 6. Pseudocode Sufficient for Implementation

Input is the oriented `H×w` board with `blockedMask[r]` precomputed.

~~~text
MOD = 1_000_000_007
dp[0] = 1
dp[mask != 0] = 0

for r from 0 to H-1:
    next[all masks] = 0
    for incoming from 0 to (1<<w)-1:
        ways = dp[incoming]
        if ways == 0:
            continue
        if (incoming & blockedMask[r]) != 0:
            continue

        occupied = incoming | blockedMask[r]
        fillRow(
            row = r,
            nextFreeColumn = 0,
            occupied = occupied,
            outgoing = 0,
            ways = ways,
            next = next
        )

    dp = next

return dp[0]

fillRow(row, col, occupied, outgoing, ways, next):
    skip columns already occupied to find first free c

    if no free c exists:
        next[outgoing] += ways modulo MOD
        return

    if c+1 exists and is free:
        place a horizontal domino at (row,c),(row,c+1)
        recurse with those two cells marked occupied

    if row+1 exists and cell (row+1,c) is not blocked:
        place a vertical domino at (row,c),(row+1,c)
        recurse with c occupied and outgoing bit c set
~~~

The boundary check for horizontal placement **must not** look at other rows; a horizontal domino occupies **two consecutive columns in the same row**. The boundary check for vertical placement **must not** extend past the last row or into a blocked cell in the next row.

### Why Not Track the Whole Next Row's Occupancy?

A newly placed **vertical** domino covers one cell in the current row and one cell in the next row. Thus the only past state passed to the next row is **the bit in that column**. **Horizontal** dominoes lie completely inside the current row and leave no footprint in the next row.

`outgoingMask` must not mark blocked cells of the next row. Blocked cells are tracked separately by `blockedMask[r+1]`; the frontier mask tracks strictly **cells already covered by dominoes from earlier rows**, not all unavailable cells.

## 7. Hand Trace on a 2×3 Board

An unblocked `2×3` board has **3** tilings. Because we orient for the narrowest frontier, the algorithm transposes and scans it as an oriented **`3×2`** board (`H=3, w=2`). Masks 0 through 3 mean:

| Mask | Binary (col 1 bit, col 0 bit) | Meaning |
|---:|---|---|
| 0 | 00 | Neither cell of current row pre-covered |
| 1 | 01 | Column 0 pre-covered |
| 2 | 10 | Column 1 pre-covered |
| 3 | 11 | Both columns pre-covered |

Initially before row 0: `dp[0]=1`, others 0.

**Processing row 0 (no blocked cells):**

- From `incoming=00`, place **one horizontal domino** in row 0 covering both columns ⇒ `outgoing=00`, adds 1 way.
- Or place **two vertical dominoes** from row 0 down into row 1 in both columns ⇒ `outgoing=11`, adds 1 way.
- No way produces `outgoing=01` or `10`, as that leaves one cell in row 0 uncovered.

After row 0: `dp[00]=1`, `dp[11]=1`.

**Processing row 1:**

- From `incoming=00` with 1 way, again two choices: horizontal domino ⇒ `outgoing=00` (+1), or two vertical dominoes into row 2 ⇒ `outgoing=11` (+1).
- From `incoming=11` with 1 way, both cells of row 1 are already covered by vertical dominoes from row 0; place nothing in row 1 ⇒ `outgoing=00` (+1).

After row 1: `dp[00]=2`, `dp[11]=1`.

**Processing row 2 (final row):**

- From `incoming=00`, only one horizontal domino is allowed, because **vertical dominoes cannot protrude off the board** ⇒ `outgoing=00`, adds 2 ways.
- From `incoming=11`, no free cells remain ⇒ `outgoing=00`, adds 1 way.

Finally `dp[00]=2+1=3`. That matches the exact count for the original `2×3` board.

### How to Read States

An entry `dp[mask]=2` **does not mean two cells are covered**. It means **there are two ways to complete all prior rows** that leave the exact pre-coverage pattern `mask` on the next row. Those ways merge because every constraint affecting remaining rows is encoded in `mask`.

## 8. Blocked Cells: Transitions Must Respect Both Rows

Start with the unblocked `2×3` board (3 tilings). If both cells of the **first column** are blocked:

~~~text
# . .
# . .
~~~

The remaining four cells form a `2×2` board, yielding **2 tilings**.

If only one cell is blocked:

~~~text
# . .
. . .
~~~

Five empty cells remain—an odd count ⇒ **0 tilings**. This parity check rejects odd inputs instantly, though even-empty-cell boards still require running DP unless proven otherwise.

### Combining `occupied` and `blocked`

Suppose a row has `blockedMask=0101` (blocked at columns 0 and 2). If `incomingMask=0010`, then `occupied=0111`: three columns need no / allow no dominoes, leaving only column 3 empty. Unless a vertical domino can drop into row `r+1` at column 3, this branch cannot finish the row. A horizontal domino covering columns 2–3 is illegal because column 2 is blocked.

If `incomingMask` overlaps `blockedMask`, e.g., `incoming=0001` and `blocked=0101`, a previous vertical domino stepped onto a blocked cell; discard the state. Bitwise OR cannot "legalize" an overlap: **test intersection with AND before OR**.

### Checking the Next Row

When trying a vertical domino at column `c`, ensure column `c` in the **next row** is unblocked. Even without an early check, a correct implementation could generate the invalid `outgoingMask` and discard it at the start of the next row. The Java code checks immediately to **prune impossible branches early**, while keeping the `incoming & blockedNow` check to guard the invariant.

## 9. Proof of Correctness

We induct on the number of processed rows, combined with completeness and uniqueness of the row-filling helper.

### Base Case

Before row 0, there is exactly **one** tiling of the empty prefix of the board: zero dominoes placed. No domino protrudes downward into row 0, so `dp[0]=1` and all other masks are invalid. The state invariant holds.

### Inductive Hypothesis

Assume before row `r`, `dp[in]` equals the number of valid tilings of rows `0..r−1` whose downward vertical dominoes cover exactly mask `in` on row `r`, with every empty cell in earlier rows covered once and no domino extending past row `r`.

### Row Transition Step

Only `in` disjoint from `blockedMask[r]` are considered. Combining `in` with `blockedMask[r]` identifies precisely the uncovered empty cells of row `r`.

In any complete tiling of row `r` compatible with `in`, the **smallest-index uncovered empty cell** must be covered by either:

- A horizontal domino paired with its right neighbor in the same row; or
- A vertical domino paired with the same column in the next row.

There is no third option for a `1×2` domino staying inside the board. These two possibilities are mutually exclusive because they occupy different partner cells for the first free cell. `fillRow` tries exactly those valid options and applies the same argument recursively to the next remaining free cell.

Because each step commits to the first remaining free cell, **every compatible geometric row tiling corresponds to a unique decision path** in `fillRow`; no tiling is double-counted across placement orders. No branch overlaps dominoes, covers a blocked cell, or exits the board. At every successful base leaf, all cells of row `r` are handled.

Hence from each configuration counted in `dp[in]`, `fillRow` generates every valid completion of row `r` and its corresponding `out` mask. Adding contributions to `dpNext[out]` computes the exact tiling count through row `r` modulo `MOD`, preserving the invariant for `r+1`.

### Termination

After processing row `H−1`, every empty cell of the entire board is covered. No domino may extend past the bottom edge, so only `mask=0` is accepted. Thus `dp[0]` equals the total number of board tilings modulo `MOD`.

For a board with zero empty cells, walking every row placing no dominoes keeps `mask=0` and contributes 1, matching the **one empty tiling** convention.

**Note:** because counts are taken modulo `MOD`, `dp[mask]=0` mid-computation could also represent a positive count divisible by `MOD`. Skipping `ways==0` states **remains exact for the modulo answer**, though you must not infer zero actual tilings solely from a zero modulo remainder.

## 10. State Count, Time, and RAM Analysis

There are `H` oriented rows and `2^w` possible `incomingMask` values per row. Storage for two DP layers is **`2·2^w` `long` values**; we only keep `current` and `next` arrays and swap. Recursive row generation reaches depth at most `w`, since each call covers at least one cell in the row.

### Cost of Processing One Row

Iterating over masks takes `O(2^w)`, yet **each mask can branch into multiple row tilings**. Never write "`O(H·2^w)`" when each state transition fans out across multiple branches.

With the DFS row generator in Section 11, each call places a horizontal or vertical domino at the first empty cell. As a coarse upper bound:

- Up to `2^w` incoming masks.
- Each recursion tree has at most `O(2^w)` nodes since depth `≤w` and branching factor `≤2`.
- Scanning to the next free column takes at most `O(w)` checks.

Thus a **conservative upper bound** is:

**`O(H·w·4^w + H·w)`**,

covering transitions and building blocked masks. This bound is loose and typically far higher than actual work because many masks are unreachable, branches prune early, and horizontal dominoes cover two cells. Still, it captures the critical takeaway: **exponential dependence on frontier width**.

A different **cell-by-cell** sliding-window bitmask formulation can achieve `O(H·w·2^w)` on standard domino tiling, since each cell makes a constant number of local transitions. Never claim that tighter bound for a whole-row branching generator without analyzing its transition count.

### Memory of the Java Implementation

- Two DP arrays: `O(2^w)` `long` entries.
- `blockedMasks` for `H` rows: `O(H)` `int` entries.
- Recursion depth while filling one row: `O(w)`.
- Auxiliary space beyond the input board: **`O(H+2^w+w)`**.
- If you transposed into a newly allocated `boolean[][]` instead of mapping indices on the fly, that copy would add `O(Hw)`; the demo avoids allocating a transposed copy.

For **unblocked** boards, you would not even need `blockedMasks` (all blocked masks 0), leaving DP space essentially `O(2^w+w)`. With obstacles, storing `O(H)` masks gives fast lookup of next-row obstacles.

### Demo Guards in Java

The code rejects `w>12` explicitly as a **practical demo threshold**, not a theoretical wall. For `w≤12`, `1<<w` is shift-safe in `int` and state count is at most 4,096; runtime still depends on `H` and obstacle layout. Raising `w` requires recalculating time bounds, state counts, shift limits, and JVM heap memory. Merely raising the constant guard does not make a wide board fast.

## 11. Complete Java 17+: Counting Domino Tilings with Blocked Cells

The program below takes a **2D `boolean` array**:

- `true` means **blocked**.
- `false` means empty cell to be tiled.
- Board must be rectangular with non-null rows.
- Empty board (0 rows or 0 columns) returns **1** (one empty tiling).
- Odd empty-cell count returns **0**.
- Result modulo `1_000_000_007L`.
- Scan orientation sets `w=min(R,C)` without allocating a transposed array copy, reading cells via index mapping.
- Rejects `w>12` with an input exception in this demo.

Save as **`NarrowBoardFrontierDemo.java`**:

~~~java
public final class NarrowBoardFrontierDemo {
    private static final long MOD = 1_000_000_007L;
    private static final int MAX_WIDTH = 12;

    static long countDominoTilings(boolean[][] blocked) {
        if (blocked == null) {
            throw new IllegalArgumentException("Null board");
        }

        int originalRows = blocked.length;
        if (originalRows == 0) {
            return 1L; // No cells: one empty tiling.
        }
        if (blocked[0] == null) {
            throw new IllegalArgumentException("Null row");
        }

        int originalCols = blocked[0].length;
        for (boolean[] oneRow : blocked) {
            if (oneRow == null || oneRow.length != originalCols) {
                throw new IllegalArgumentException("Non-rectangular board");
            }
        }
        if (originalCols == 0) {
            return 1L;
        }

        int height = Math.max(originalRows, originalCols);
        int width = Math.min(originalRows, originalCols);
        if (width > MAX_WIDTH) {
            throw new IllegalArgumentException("Frontier too wide");
        }

        boolean transposed = originalCols > originalRows;
        int[] blockedMasks = new int[height];
        long freeCells = 0;

        // Read blocked cells oriented along the narrowest frontier.
        for (int r = 0; r < height; r++) {
            int mask = 0;
            for (int c = 0; c < width; c++) {
                boolean isBlocked = transposed
                        ? blocked[c][r]
                        : blocked[r][c];
                if (isBlocked) {
                    mask |= 1 << c;
                } else {
                    freeCells++;
                }
            }
            blockedMasks[r] = mask;
        }

        // Each domino covers two cells, so odd free cells have 0 tilings.
        if ((freeCells & 1L) != 0) {
            return 0L;
        }

        int stateCount = 1 << width;
        long[] dp = new long[stateCount];
        dp[0] = 1L;

        for (int r = 0; r < height; r++) {
            long[] next = new long[stateCount];
            int blockedNow = blockedMasks[r];
            int blockedNext = r + 1 < height
                    ? blockedMasks[r + 1]
                    : 0;

            for (int incoming = 0;
                    incoming < stateCount; incoming++) {
                long ways = dp[incoming];
                if (ways == 0L) {
                    continue;
                }
                if ((incoming & blockedNow) != 0) {
                    continue; // Dominoes cannot enter blocked cells.
                }

                int occupied = incoming | blockedNow;
                fillRow(
                        0, occupied, 0, width,
                        r + 1 < height, blockedNext,
                        ways, next);
            }
            dp = next;
        }
        return dp[0];
    }

    // Fill unoccupied cells of one row, left to right.
    private static void fillRow(
            int column,
            int occupied,
            int outgoing,
            int width,
            boolean hasNextRow,
            int blockedNext,
            long ways,
            long[] next) {

        // Skip blocked cells or cells covered by earlier dominoes.
        while (column < width
                && (occupied & (1 << column)) != 0) {
            column++;
        }

        if (column == width) {
            next[outgoing] = (next[outgoing] + ways) % MOD;
            return;
        }

        int bit = 1 << column;

        // Place horizontal: cover cells c and c+1 in this row.
        if (column + 1 < width
                && (occupied & (1 << (column + 1))) == 0) {
            fillRow(
                    column + 2,
                    occupied | bit | (1 << (column + 1)),
                    outgoing,
                    width, hasNextRow, blockedNext,
                    ways, next);
        }

        // Place vertical: cover cell c in this row and the next row.
        if (hasNextRow && (blockedNext & bit) == 0) {
            fillRow(
                    column + 1,
                    occupied | bit,
                    outgoing | bit,
                    width, hasNextRow, blockedNext,
                    ways, next);
        }
    }

    private static boolean[][] clearBoard(int rows, int cols) {
        return new boolean[rows][cols];
    }

    public static void main(String[] args) {
        System.out.println("2x3: "
                + countDominoTilings(clearBoard(2, 3)));
        System.out.println("2x4: "
                + countDominoTilings(clearBoard(2, 4)));
        System.out.println("3x4: "
                + countDominoTilings(clearBoard(3, 4)));
        System.out.println("4x4: "
                + countDominoTilings(clearBoard(4, 4)));
        System.out.println("1x6: "
                + countDominoTilings(clearBoard(1, 6)));
        System.out.println("3x3: "
                + countDominoTilings(clearBoard(3, 3)));

        boolean[][] blockedColumn = clearBoard(2, 3);
        blockedColumn[0][0] = true;
        blockedColumn[1][0] = true;
        System.out.println("2x3 blocked first column: "
                + countDominoTilings(blockedColumn));

        boolean[][] blockedSingle = clearBoard(2, 3);
        blockedSingle[0][0] = true;
        System.out.println("2x3 blocked one cell: "
                + countDominoTilings(blockedSingle));

        System.out.println("0x0: "
                + countDominoTilings(clearBoard(0, 0)));
    }
}
~~~

Compile and run with **JDK 17 or later**:

~~~bash
javac NarrowBoardFrontierDemo.java
java NarrowBoardFrontierDemo
~~~

**Output:**

~~~text
2x3: 3
2x4: 5
3x4: 11
4x4: 36
1x6: 1
3x3: 0
2x3 blocked first column: 2
2x3 blocked one cell: 0
0x0: 1
~~~

### Layer-by-Layer Code Walkthrough

**Input and scan orientation:** checks `blocked` non-null and rectangular. If either dimension is 0, there are no cells to cover, returning 1. Otherwise sets `height` to the larger dimension and `width` to the smaller. `transposed` changes only index reads without changing tiling geometry or duplicating the array.

**Blocked masks:** each oriented row becomes an integer `blockedMasks[r]` where bit `c` is 1 iff `(r,c)` is blocked. Counts `freeCells` to fail fast on odd parity.

**DP table:** `dp[0]=1` before row 0; all other masks 0. For each row, allocates fresh `next`, iterates nonzero incoming masks, skips any overlapping `blockedNow`, and combines `incoming | blockedNow` to mark cells not needing placement.

**Per-row DFS:** `fillRow` always picks the first free cell. It tries horizontal placement if `c+1` is free, and vertical placement if a next row exists and its cell is unblocked. At leaves, all cells of the current row are covered, adding `ways` to `next[outgoing]`.

**Final answer:** only `dp[0]` at the end is valid. Tilings leaving vertical dominoes hanging off the final row were disallowed by `hasNextRow=false`.

### Java Arithmetic Notes

- `1 << width` is shift-safe only for small widths in `int`; capping `width≤12` avoids large shifts.
- `long ways` and `long[] dp` store **modulo-reduced** counts. Adding two values `< MOD` and taking `% MOD` stays safely within `long`. Never use `int` carelessly if changing `MOD` or multiplying counts.
- `freeCells` uses `long` to avoid overflow if total cell counts are large, though `boolean[][]` itself is bounded by Java array limits.
- The code constructs no physical dominoes; it counts tilings via masks and transitions. If a problem asks to **print a tiling**, store choices or perform validated backtracking instead of storing only modulo counts.

## 12. Independent Brute-Force Verification

To test the DP on small boards, write a **whole-board cell-by-cell brute-force counter**:

1. Find the **first uncovered empty cell** in row-major order.
2. If no uncovered empty cell remains, there is **1** valid completion of this branch.
3. Try placing a horizontal domino to the right if that cell is in bounds, unblocked, and uncovered.
4. Try placing a vertical domino downward if the cell below is valid and uncovered.
5. Mark both cells covered, recurse, and unmark on backtrack.
6. Sum counts across branches. On small boards, compute exact integers and compare with DP (or compare modulo `MOD` if exact counts exceed `MOD`).

This brute-force oracle **uses no frontier masks**, making it effective at catching orientation bugs or obstacle-handling errors. Restrict it to small boards since branching grows exponentially with area.

### Required Test Cases

| Case | Expected result |
|---|---|
| `0×0` board under empty-tiling convention | 1 |
| Board with `H>0, w=0` | 1 |
| Empty `1×1` | 0 |
| Empty `1×2` | 1 |
| Empty `2×2` | 2 |
| Empty `2×3` | 3 |
| Empty `2×4` | 5 |
| Empty `3×4` | 11 |
| Empty `4×4` | 36 |
| Empty `3×3` | 0 |
| `2×3` with first column blocked | 2 |
| `2×3` with one cell blocked | 0 |
| All cells blocked | 1 |
| Even empty cells, but isolated single cell | 0 |
| Ragged rows or null row in Java | Throws `IllegalArgumentException` |

### Randomized Testing

For `R,C` in `0..4`, mark each cell blocked with a fixed probability and compare **`countDominoTilings`** against brute force. Cover both `H>w` and `H<w` to exercise transposition, and include obstacles adjacent to borders to catch next-row boundary bugs.

Additional properties to verify:

- **Board transposition:** a board and its transpose must have identical tiling counts.
- **Domino labels do not matter:** only placement geometry counts.
- **Fully blocked board:** has exactly one empty tiling.
- **Adding a blocked cell does not guarantee monotonic increase or decrease across all configurations**, so do not assume unproven monotonicity in tests.

When comparing modulo `MOD`, remember two distinct exact integers can share the same remainder; on small boards where counts are below `MOD`, exact comparison is unambiguous.

## 13. Common Profile DP Pitfalls

1. **Ambiguous mask definition:** clarify whether bit 1 means "this cell in the current row is **already covered from above**" or "**still empty**". Both work, but transitions differ completely.
2. **Ignoring blocked cells:** incoming masks overlapping blocked cells are invalid; a blocked cell is not half of a domino.
3. **Checking only the current row:** a vertical domino occupies a cell in the next row too, so verify it exists and is unblocked.
4. **Allowing vertical dominoes on the last row:** creates protruding dominoes, not valid tilings.
5. **Summing all `dp[mask]` at the end:** wrong because only `mask=0` leaves nothing hanging off the bottom.
6. **Generating dominoes in arbitrary placement order:** double-counts identical geometric tilings; always branch on the first uncovered cell.
7. **Marking only one cell for horizontal dominoes:** allows overlapping dominoes.
8. **Setting the wrong column bit in `outgoing` for vertical dominoes:** pre-covered cells in the next row must match the exact columns of vertical dominoes from the current row.
9. **Mutating the current `dp` array in-place across a row transition:** mixes states from two different frontiers, corrupting counts; use a separate `next` array.
10. **Transposing board dimensions without transposing blocked-cell lookups:** applies obstacles at wrong coordinates.
11. **Forgetting modulo on additions:** tiling counts grow huge; `long` without modulo does not prevent overflow on large boards.
12. **Leaving width unbounded:** `2^w` memory explodes and `int` shifts wrap; validate `w` before allocating.
13. **Assuming every frontier DP uses `2^w` states:** connectivity problems can require component labels or paired endpoints.
14. **Seeing an even empty-cell count and assuming a tiling exists:** even count is only necessary; layout can still be untileable.
15. **Confusing exact counts with modulo counts:** a modulo result of 0 does not prove zero tilings exist when the true count is a multiple of `MOD`.

## 14. Extensions: Other Forms of Frontier DP

### 14.1. Counting Non-Adjacent Cell Subsets

Suppose we want to count or optimize subsets of cells such that no two chosen cells are **horizontally or vertically adjacent**. Let `mask` represent the chosen cells in a row; a single-row mask is valid iff no two 1-bits are adjacent:

`(mask & (mask << 1)) == 0`.

Adjacent rows cannot choose the same column, so consecutive masks must satisfy:

`(previousMask & currentMask) == 0`.

With blocked/forbidden cells, also require `(currentMask & blockedMask[row]) == 0`.

Define `dp[row][mask]` as the count or optimal value through `row` ending with row mask `mask`. Transition across valid masks; storage and combination change depending on counting vs. optimizing. **Here `mask` represents chosen cells of the row itself**, not cells covered from the previous row—same bitmask tool, different state semantics.

### 14.2. Connected Paths and "Plug DP"

For Hamiltonian paths/cycles, connected cell paths, or counting connected configurations on a narrow grid, a simple "occupied" bit is insufficient. Two partial layouts on the scanned region can cover the exact same boundary cells while differing in **which boundary endpoints belong to the same connected component**. Those differences determine whether future connections complete one cycle or prematurely close a loop.

**Plug DP / connectivity-state DP** typically requires:
- Endpoint presence/absence at each boundary slot.
- Component labels or bracket-matching pairings among boundary endpoints.
- Canonical label normalization so equivalent states merge cleanly.
- Checks when closing a component or cycle.

You cannot reuse the domino occupancy mask directly for connectivity problems: **the minimal frontier state depends on the problem specification**.

### 14.3. Optimization Instead of Counting

If each tile placement has a cost and we want the **minimum cost**, replace:
- `dp[mask]` = number of ways
- with `dp[mask]` = minimum cost to reach `mask`.

Use **`INF`** for unreachable states and **`min`** instead of summing ways. To reconstruct a tiling, store decision metadata or backtrack from saved states. Never swap `+` for `min` while ignoring infeasibility handling and branching rules.

### 14.4. Precomputing Transitions

If there are **no blocked cells** and every row shares the same structure, the transition table `T(in,out)` can be precomputed once and reused across all rows. This trades memory (and one-time preprocessing) for avoiding repeated row DFS.

If blocked cells vary per row, transitions depend on both **`blockedNow`** and **`blockedNext`**. Never reuse a transition list on rows with different obstacle patterns without re-filtering validity. You can cache transitions keyed by blocked-mask pairs if few distinct obstacle patterns occur.

Some variants scan **cell by cell** rather than row by row, giving fewer choices per cell over a sliding-window bitmask; that alternative design can tighten theoretical complexity bounds, while requiring the mask invariant to be restated relative to the moving cell frontier.

## 15. Pre-Design Checklist for Frontier DP

- Does the board/graph have a **small boundary width**? Can rotating the board shrink `w`?
- **What exact information** crosses from the processed part to the unprocessed part? Just occupied slots, or endpoint connectivity too?
- Are bit `0/1` meanings and exact frontier positions explicitly defined?
- Is the base state correct (usually `dp[0]=1` for counting)?
- Are compatibility checks enforced among `incoming`, blocked cells, and `outgoing`?
- Is every row completion generated **exactly once**? Are any tile orientations missed?
- Are tiles extending past bottom/side boundaries prohibited?
- After the last row, are only valid terminal masks (usually **mask 0**) accepted?
- Have you estimated both `2^w` states **and** transition generation cost per state?
- With DFS row generation, did you account for exponential work in `w` instead of claiming `O(H2^w)` without basis?
- Is RAM budgeted for two DP arrays, blocked masks, stack, and input board?
- When returning modulo, is modulo applied consistently and `"0 mod MOD"` distinguished from "impossible"?
- Have you tested empty boards, all-blocked boards, odd empty cells, narrow boards, rotated boards, border obstacles, and small known boards?
- Have you cross-checked against an independent brute-force oracle and **transposition** invariance?

**Takeaway:** frontier DP works because a narrow boundary summarizes all influence of the processed region on the unprocessed region. In domino tiling, the state needs only a mask of next-row cells **already occupied by vertical dominoes**. Filling one row completely at a time, summing ways by `outgoingMask`, and accepting only mask `0` at the end gives the exact solution. When moving to problems with connectivity constraints or different tile shapes, design **new frontier states and transitions** instead of blindly copying the domino mask table.
