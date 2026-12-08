# Counting Optimal Solutions and Handling Ties

## 1. Beyond Finding the Optimal Value: Counting Optimal Solutions

In dynamic programming (DP), many problems ask not only for the **maximum/minimum value** but also **how many distinct ways achieve that exact value**. Both questions must be tracked together; knowing the best score alone cannot tell you how many solutions reach it.

For example, on a `2×3` grid where every cell has weight `1`, starting top-left and moving right (`R`) or down (`D`) to bottom-right, every path visits 4 cells with total score `4`. There are three distinct paths:

~~~text
1   1   1
1   1   1

RRD
RDR
DRR

Optimal value: 4
Optimal solution count: 3
~~~

To return both answers, each DP state must hold **a pair of values**: the optimal value and the number of ways achieving that exact value. At each choice, a candidate can be better, worse, or **tied** with the current best. Handling ties accurately is the heart of the problem.

Always clarify whether optimization is **min** or **max**, validity rules, base states, when two solutions count as distinct, and whether the count should be exact or modulo some number. Without these, way counting can be wrong even when the optimal value is right.

## 2. What Makes Two Solutions Distinct?

**Solution identity** must be specified in the contract:

| Problem | One Solution | Two Solutions Differ When |
| --- | --- | --- |
| Grid paths | Sequence of right/down steps from start to end | Differ in at least one step |
| 0/1 knapsack | Set of chosen item **indices** | Differ in at least one index |
| Coin change | Coin sequence *or* coin multiset, per spec | By order or by denomination counts |
| LCS | Longest common character string | Differ in string content, not just alignment |
| Graph paths | Vertex sequence or edge sequence | Depends on how parallel multi-edges are handled |
| Partitioning | A partition into groups | Group names/orders may be equivalent |

For example, making sum `3` from coins `1` and `2` with **minimum coins**:

- If a solution is an operation sequence, `[1,2]` and `[2,1]` are **two solutions** using two coins.
- If a solution is a multiset of coins, both represent **one solution**: one `1`-coin and one `2`-coin.

Therefore, adding way counts across two branches is valid only when those branches generate **disjoint** solution sets under the chosen definition. If two branches can produce the same solution, direct addition **double-counts**.

The Java example below defines a solution as an **`R`/`D` step sequence**. With right/down moves only, every path ending at a non-start cell has a unique final step, making it easy to prove tied branches do not double-count.

## 3. State Pair `(best, ways)` and Base Cases

For state `s`:

~~~text
best[s] = optimal value achievable at s
ways[s] = number of distinct solutions achieving exact best[s]
~~~

If `s` has no valid solution, `best[s]` is **meaningless**; represent this via `reachable[s]=false`, `Optional`, or a conflict-free sentinel. For reachable states, `ways[s]` counts solutions achieving **the best value**, not all feasible solutions.

The start state has one base way, usually the empty choice sequence before any step:

~~~text
reachable[start] = true
best[start] = origin score, per problem definition
ways[start] = 1
~~~

A path consisting solely of the origin cell is **one** path, not zero paths. If the origin is blocked, `reachable=false` and `ways=0`.

Unreachable states:

~~~text
reachable[s] = false
ways[s] = 0
best[s] = never compared / never used
~~~

Reachable states can **genuinely have value `0` or negative**. Never use `best==0` to mean "uncomputed," and never infer "no path" from `ways mod M == 0`, since the true count may be a multiple of `M`.

## 4. Three Update Branches: Better, Worse, Tied

Suppose two **disjoint** solution groups have outcomes:

~~~text
A: (scoreA, countA)
B: (scoreB, countB)
~~~

For **maximization**, the right merge rule is:

| Comparison | New `best` | New `ways` | Why? |
| --- | --- | --- | --- |
| `scoreA > scoreB` | `scoreA` | `countA` | `B` is worse, excluded |
| `scoreA < scoreB` | `scoreB` | `countB` | `A` is worse, excluded |
| `scoreA = scoreB` | `scoreA` | `countA + countB` | Both groups are optimal |

Pseudocode:

~~~text
mergeMax((a, ca), (b, cb)):
    if a > b: return (a, ca)
    if a < b: return (b, cb)
    return (a, ca + cb)    // only if the two solution groups are disjoint
~~~

For **minimization**, reverse the better/worse comparison, while still summing counts on ties. Never confuse `ways` with the number of branches inspected.

For example, suppose choices for a state yield `(12,2)`, `(15,3)`, and `(15,4)`:

1. After first choice: `best=12, ways=2`.
2. Second choice is better: **replace** `best=15, ways=3`.
3. Third choice ties at `15`: **add** `ways=3+4=7`.

The result is `(15,7)`, not `(15,9)` (the 2 solutions scoring 12 are suboptimal) and not `(15,4)` (two groups tied at 15).

This merges optimal state pairs rather than summing all paths. **Better replaces, worse is ignored, tie adds**—once disjointness is guaranteed.

## 5. DP Recurrence on a Grid with Blocked Cells

Given a grid with `R` rows and `C` columns. Each cell `(r,c)` holds an integer weight `w[r][c]` (negative, zero, or positive) or is blocked. Start at `(0,0)`, go to `(R−1,C−1)`, moving **right** or **down** only; total score is the sum of visited cell weights, **including start and end**.

Goal: return `(max score, optimal path count)`. If no valid path exists, report **no path**, never `(0,0)` as if a score-0 path existed.

State:

~~~text
best[r][c] = maximum total score from origin to (r,c)
ways[r][c] = number of paths to (r,c) achieving best[r][c]
~~~

If origin is valid:

~~~text
best[0][0] = w[0][0]
ways[0][0] = 1
~~~

For non-origin cells, there are at most two predecessors:

~~~text
up   = (r-1,c) if r > 0 and up is reachable
left = (r,c-1) if c > 0 and left is reachable
~~~

If the current cell is blocked or has no reachable predecessor: **unreachable**, `ways=0`. Otherwise:

~~~text
parentBest = max(best[p]) over reachable predecessors p
best[r][c] = w[r][c] + parentBest

ways[r][c] =
    sum of ways[p] over all reachable predecessors p
    with best[p] == parentBest
~~~

Because every path to `(r,c)` adds **the exact same weight for the current cell**, comparing `best` across the two predecessors suffices. If both predecessors tie for the best score, sum optimal ways from both.

### Why Does Addition Here Not Double-Count?

Every path to any non-origin cell `(r,c)` has a **unique final step**: down from `up` or right from `left`. A move sequence cannot end with both `D` and `R` simultaneously, so the two path groups are **disjoint**.

If one predecessor has a strictly lower score, paths through it cannot catch up when both add the same `w[r][c]`. Only predecessors achieving **the current cell's optimal predecessor score** contribute ways.

## 6. Tracing Ties Step by Step

For an all-ones `2×3` grid:

~~~text
1   1   1
1   1   1
~~~

Each state records `best/ways`:

| Cell | Predecessors | `best` | `ways` | Explanation |
| --- | --- | ---: | ---: | --- |
| `(0,0)` | Origin | 1 | 1 | One base path |
| `(0,1)` | Left `(0,0)` | 2 | 1 | Single way |
| `(0,2)` | Left `(0,1)` | 3 | 1 | Single way |
| `(1,0)` | Up `(0,0)` | 2 | 1 | Single way |
| `(1,1)` | Up `2/1` and left `2/1` | 3 | 2 | Tie: add `1+1` |
| `(1,2)` | Up `3/1` and left `3/2` | 4 | 3 | Tie: add `1+2` |

Table:

~~~text
1/1   2/1   3/1
2/1   3/2   4/3
~~~

Maximum sum at destination is **4** with **3** optimal paths (`RRD`, `RDR`, `DRR`). Here 3 is the count of distinct paths, not cells.

### One Strictly Better Branch: Do Not Add Inferior Paths

~~~text
1   100
1     1
~~~

Reaching bottom-right: the path through `100` sums to `102`, while the other sums to `3`. Result is **`best=102, ways=1`**. Adding both counts simply because two paths exist would wrongly count non-optimal paths.

### Negative Weights

~~~text
-2   -3
-1   -4
~~~

Right–down sums to `−9`; down–right sums to `−7`. Hence **`best=−7, ways=1`**. Initializing all scores to `0` and taking `max` would fabricate `0` from a **nonexistent** path, violating the contract.

## 7. Blocked Cells, Unreachable States, and Zero Scores

Let `null` denote a blocked cell:

~~~text
1   X   1
1   1   1
~~~

Even though `(0,2)` is unblocked, it is **unreachable** from the origin because `(0,1)` is blocked. The sole path to destination is:

~~~text
(0,0) -> (1,0) -> (1,1) -> (1,2)
best = 4
ways = 1
~~~

Another grid:

~~~text
1   X
X   2
~~~

has no valid path. This must be distinguished from an all-zeros grid, where valid paths exist scoring `0`. Conventions should be:

- **Blocked cell:** `reachable=false`, `ways=0`.
- **Cell with no reachable predecessor:** `reachable=false`, `ways=0`.
- **Reachable cell with `best=0`:** `reachable=true` and `ways>0` under exact counting.
- **Modular counting:** `ways` may equal `0` mod `M` even when `reachable=true`.

Never assign a tiny sentinel like `Long.MIN_VALUE` and add weights without checking: addition can underflow, and if a valid optimal score equals the sentinel, the two become indistinguishable. A `reachable` flag is clean and explicit.

## 8. Compressing State to a Single Row

To compute `(r,c)`, we need only:

- The cell **above** `(r−1,c)`.
- The cell **to the left** `(r,c−1)`.

Hence an `R×C` table is unnecessary. Three arrays of length `C` suffice:

~~~text
long[] best
BigInteger[] ways
boolean[] reachable
~~~

Scan **rows top-to-bottom** and **columns left-to-right**. When processing column `c`:

- `best[c]`, `ways[c]`, `reachable[c]` before overwriting hold the **cell above**.
- `best[c-1]`, `ways[c-1]`, `reachable[c-1]` were already updated in the current row and hold the **cell to the left**.
- After selecting the best predecessor(s), add the current cell's weight and overwrite column `c`.

If a cell is blocked, explicitly set `reachable[c]=false` and `ways[c]=0` so cells below do not mistake it for a valid predecessor. Handle cells with no reachable predecessor the same way.

**Do not scan right-to-left** with this formula: `c-1` would still belong to the previous row instead of the left neighbor. Nor should `ways=1` be initialized for every column, since only the origin cell starts an independent base path.

## 9. Standalone Java 17+: Counting Maximum-Sum Paths

The program accepts `Integer[][]`, where `null` marks a blocked cell. It returns `Optional<Answer>`:

- `Optional.empty()`: no valid path exists.
- `Answer(bestSum, ways)`: maximum `long` sum and **exact optimal path count** via `BigInteger`.

Java contract:

1. `grid` is non-null; rows are non-null and **equal in length**. Ragged arrays throw `IllegalArgumentException`.
2. Zero-row or zero-column grids return `Optional.empty()`.
3. `null` cells are blocked; if start or end is blocked, no path exists.
4. Cell scores can be negative, zero, or positive; both endpoints are included.
5. Input array is never mutated; auxiliary memory scales with width only.
6. `Math.addExact` throws `ArithmeticException` if a sum overflows `long`, never silently wrapping.

Save as **`CountOptimalSolutions.java`**:

~~~java
import java.math.BigInteger;
import java.util.Arrays;
import java.util.Objects;
import java.util.Optional;

public final class CountOptimalSolutions {
    private CountOptimalSolutions() {}

    public record Answer(long bestSum, BigInteger ways) {}

    /**
     * Counts distinct right/down paths with maximum cell sum.
     * Null cells are blocked. Includes start and end scores.
     * Returns empty if the target cannot be reached.
     */
    public static Optional<Answer> countMaxPaths(Integer[][] grid) {
        Objects.requireNonNull(grid, "grid");

        if (grid.length == 0) {
            return Optional.empty();
        }

        Objects.requireNonNull(grid[0], "grid[0]");
        int cols = grid[0].length;
        for (int r = 0; r < grid.length; r++) {
            Objects.requireNonNull(grid[r], "grid[" + r + "]");
            if (grid[r].length != cols) {
                throw new IllegalArgumentException("ragged grid");
            }
        }

        if (cols == 0) {
            return Optional.empty();
        }

        long[] best = new long[cols];
        BigInteger[] ways = new BigInteger[cols];
        boolean[] reachable = new boolean[cols];
        Arrays.fill(ways, BigInteger.ZERO);

        for (int r = 0; r < grid.length; r++) {
            for (int c = 0; c < cols; c++) {
                Integer cell = grid[r][c];

                if (cell == null) {
                    reachable[c] = false;
                    ways[c] = BigInteger.ZERO;
                    continue;
                }

                if (r == 0 && c == 0) {
                    best[c] = cell.longValue();
                    ways[c] = BigInteger.ONE;
                    reachable[c] = true;
                    continue;
                }

                // Column c still represents the previous row (up).
                boolean up = reachable[c];

                // Column c-1 is already updated in this row (left).
                boolean left = c > 0 && reachable[c - 1];

                if (!up && !left) {
                    reachable[c] = false;
                    ways[c] = BigInteger.ZERO;
                    continue;
                }

                long parentBest = up ? best[c] : best[c - 1];
                BigInteger parentWays =
                        up ? ways[c] : ways[c - 1];

                if (left) {
                    if (!up || best[c - 1] > parentBest) {
                        parentBest = best[c - 1];
                        parentWays = ways[c - 1];
                    } else if (best[c - 1] == parentBest) {
                        parentWays = parentWays.add(ways[c - 1]);
                    }
                }

                best[c] = Math.addExact(
                        parentBest, cell.longValue());
                ways[c] = parentWays;
                reachable[c] = true;
            }
        }

        int target = cols - 1;
        if (!reachable[target]) {
            return Optional.empty();
        }
        return Optional.of(new Answer(best[target], ways[target]));
    }

    private static void show(String label, Integer[][] grid) {
        Optional<Answer> result = countMaxPaths(grid);
        String description = result.isPresent()
                ? "best=" + result.get().bestSum()
                    + ", ways=" + result.get().ways()
                : "unreachable";
        System.out.println(label + ": " + description);
    }

    public static void main(String[] args) {
        show("All ones", new Integer[][] {
            {1, 1, 1},
            {1, 1, 1}
        });
        show("Unique winner", new Integer[][] {
            {1, 100},
            {1, 1}
        });
        show("Blocked", new Integer[][] {
            {1, null, 1},
            {1, 1, 1}
        });
        show("No path", new Integer[][] {
            {1, null},
            {null, 2}
        });
        show("Negative", new Integer[][] {
            {-2, -3},
            {-1, -4}
        });
        show("All zero 3x3", new Integer[][] {
            {0, 0, 0},
            {0, 0, 0},
            {0, 0, 0}
        });
        show("Single", new Integer[][] {{-7}});
        show("Empty", new Integer[0][]);
        show("Empty width", new Integer[][] {{}, {}});

        try {
            countMaxPaths(new Integer[][] {{1, 2}, {3}});
        } catch (IllegalArgumentException ex) {
            System.out.println("Ragged: IllegalArgumentException");
        }
    }
}
~~~

Compile and run with JDK 17 or newer:

~~~bash
javac -encoding UTF-8 CountOptimalSolutions.java
java CountOptimalSolutions
~~~

Exact stdout:

~~~text
All ones: best=4, ways=3
Unique winner: best=102, ways=1
Blocked: best=4, ways=1
No path: unreachable
Negative: best=-7, ways=1
All zero 3x3: best=0, ways=6
Single: best=-7, ways=1
Empty: unreachable
Empty width: unreachable
Ragged: IllegalArgumentException
~~~

For the all-zero `3×3` grid, there are 6 distinct move sequences of two `R`s and two `D`s; all achieve sum `0`, so the optimal path count is `6`. This is a clear counterexample to the buggy rule "score equals 0 means no path."

The program stores only one DP row across three arrays. `BigInteger` prevents overflow on **path counts**, while `Math.addExact` catches overflow on **optimal sums**. These two concerns are independent.

## 10. Inductive Proof of Correctness

We prove two invariants for every visited cell:

1. If `reachable` is false, no path leads from origin to this cell; if true, `best` is the maximum score across all valid paths to this cell.
2. When true, `ways` equals the exact count of distinct paths achieving score `best`.

### Base Case

If `(0,0)` is open, there is one path consisting of just that cell, scoring its weight; hence `best=w[0][0]` and `ways=1` hold. If blocked, no path exists, so unreachable. Empty/zero-column grids have no destination per contract and return empty.

### Inductive Step

Assume the states above and to the left (if present) satisfy the invariants. Any path to a non-origin cell makes its final move from **one of those two predecessors**. If neither is reachable, the cell is unreachable. Otherwise, because every path to the cell adds the same cell weight, optimal paths must come from the predecessor(s) with largest `best`.

When one predecessor is strictly worse, paths through it cannot be optimal. When both tie, paths arriving from above and from the left are **disjoint by their final step**, so optimal way count equals the sum of their `ways`. This preserves both invariants at the new cell.

Top-to-bottom, left-to-right scanning guarantees both predecessors are already computed. The 1D array overwrites `c` only after reading the top state, while the left state is already updated for the current row, preserving the recurrence logic.

At the destination cell, both invariants yield **the exact optimal value and optimal solution count**. The finite `R×C` loop always terminates.

## 11. Complexity and `BigInteger` Size

Treating integer additions and comparisons as `O(1)`:

- There are `R×C` states.
- Each cell checks at most two predecessors.
- Time is **`O(RC)`**.
- Three length-`C` arrays give **`O(C)` state slots** of auxiliary space.

However, path counts grow quickly. On an obstacle-free `R×C` grid, paths from start to end equal:

~~~text
choose(R + C - 2, R - 1)
~~~

since each path takes `R−1` down moves and `C−1` right moves. On an all-zero grid, **every** path is optimal. This exceeds 64-bit integers, making `BigInteger` appropriate when exact counts are required.

Storing a `b`-bit `BigInteger` requires `O(b)` bits; path counts up to a cell take at most `O(R+C)` bits in the right/down grid model. Thus `O(C)` array slots **do not mean `O(C)` bits**; a rough bit-memory bound is `O(C(R+C))` bits for way counts, besides score/flag arrays. `BigInteger` addition is also not `O(1)` in the bit-complexity model; a rough bound on addition bit-work is `O(RC(R+C))` bit operations.

In general DP with `S` states and `E` transitions, if each state/transition takes `O(1)` arithmetic operations, runtime is `O(S+E)`. When counts use big integers, account for representation size and arithmetic bit cost.

## 12. Beware of Double-Counting When Merging Ties

The rule **add `ways` on ties** works only when the two solution groups are disjoint. For grid paths, this holds due to unique final steps. For other problems, it must be re-proven.

### Coin Change: Does Order Matter?

Coins `{1,2}`, target `3`, fewest coins `2`:

- Counting **operation sequences**: `[1,2]` and `[2,1]` → 2 solutions.
- Counting **coin multisets**: one `1` and one `2` → 1 solution.

A recurrence indexed only by sum that tries any next coin counts permutations, which is wrong if asked for **combinations**. Add a coin-type index to enforce a canonical ordering.

### LCS: Different Alignments May Yield the Same String

With `X="aa"` and `Y="a"`, LCS length is `1`. There are two ways to align an `"a"` in `X` with `Y`, yet **only one distinct LCS string `"a"`**. Summing `ways` across tied DP branches without deduplicating counts **two alignments**, not one string.

To count distinct LCS strings, use a deduplicating recurrence/policy; naive way-summing proves correct only for the alignment-based definition.

### Graphs with Parallel Edges

If `u` and `v` are connected by two edges `e1` and `e2`, there are two paths **by edge sequence** yet potentially one path **by vertex sequence**. A DP summing over edges counts `e1` and `e2` separately; the contract must specify which path definition applies.

**Conclusion:** handling ties is not just adding two variables—it is proving every optimal solution is counted **exactly once**.

## 13. Applying This Pattern to Other DP Problems

### 0/1 Knapsack: Max Value and Optimal Selection Count

Consider `dp[i][cap]` for best value using items `i` onward with remaining capacity `cap`. Two branches:

- Skip item `i`.
- Take item `i` (if capacity permits), adding item `i`'s value to the sub-solution.

When counting **chosen index sets**, the two branches are disjoint: one contains `i` and the other does not. Hence we can replace on a better value or add counts on ties. If empty selection is allowed, the base state "no items left" has score `0` and **one** empty-set solution.

An item of weight `0` and value `0` creates two distinct index selections (take/skip `i`) with identical score, so both count when indexed by position. If counting distinct **value multisets** after dropping labels, those two choices may not yield distinct solutions—requiring a different contract or algorithm.

### LIS: Counting Longest Increasing Subsequences by Position

Given array `a`, let `len[i]` be the best length of an increasing subsequence **ending at `i`**, and `cnt[i]` be the number of **index-based** subsequences reaching that length. Initialize each `i` with `len[i]=1, cnt[i]=1`. For every `j<i` with `a[j]<a[i]`:

~~~text
candidate = len[j] + 1

If candidate > len[i]:
    len[i] = candidate
    cnt[i] = cnt[j]

If candidate == len[i]:
    cnt[i] += cnt[j]
~~~

After the scan, find `L = max len[i]` and sum `cnt[i]` across all `i` with `len[i]=L`. Subsequences ending at distinct indices `i` are disjoint, so addition is right when counting **index subsequences**. When counting **distinct value sequences**, equal values at different indices can collide and require deduplication.

### Shortest Paths on a DAG

On a weighted directed acyclic graph, count **minimum-cost paths**. Replace `max` with `min`, store `(dist, ways)`, and scan vertices in topological order. If an edge yields a strictly smaller distance, replace both `dist` and `ways`; if equal, add `ways`. The final edge partitions paths disjointly when paths are defined by edge sequences.

Never apply topological order to cyclic graphs. With zero-weight cycles, optimal **walks** can be infinite; require simple paths or bound step counts before counting optimal solutions.

## 14. `BigInteger`, Modulo, and Overflow

### Exact Counting

Optimal solution counts can grow combinatorially. When asked for the **full count**, use `BigInteger` or arbitrary-precision integers so digits are never lost. `int` and `long` have finite ranges; never let count addition silently wrap negative or small.

### Counting Modulo `M`

If asked for counts `mod M`, update ties via:

~~~text
ways = (ways + candidateWays) mod M
~~~

Apply modulo **only to counts**, never to `best` if scores are still compared: modulo breaks ordering. A state with `ways mod M == 0` can still be reachable via **`M` or `2M` paths**; never use the remainder to determine `reachable`.

When adding two remainders in Java `long`, verify **the pre-modulo sum does not overflow** for the chosen modulus. For `M=1_000_000_007`, the sum of two remainders is below `2_000_000_014`, safe in `long`.

### Optimal Value Overflow

`BigInteger ways` **does not protect** `long best`. If total score can exceed `long`, use `BigInteger` for scores or detect overflow. The sample uses `Math.addExact` so sums never silently flip sign on overflow.

### Memory Cost

`O(C)` state slots do not mean `O(C)` bits when using `BigInteger`. Report the exact cost model and number sizes when counts grow huge.

## 15. Testing Correctness via Exhaustive Enumeration Oracle

A reliable test compares `(best, ways)` against an independent algorithm on small grids. For right/down grids, DFS can enumerate **every valid path** from start to destination:

~~~text
scores = []

DFS(r, c, currentSum):
    if out of bounds or blocked: return
    currentSum += weight[r][c]

    if (r,c) is destination:
        append currentSum to scores
        return

    DFS(r+1, c, currentSum)
    DFS(r, c+1, currentSum)

If scores is empty: unreachable
Else:
    best = max(scores)
    ways = count of elements in scores equal to best
~~~

This is a **test oracle** for small inputs, not an efficient algorithm for large grids: path counts grow combinatorially.

Fixed test cases to include:

| Input | Expected Output |
| --- | --- |
| `2×3` all 1s | `best=4, ways=3` |
| `[[1,100],[1,1]]` | `best=102, ways=1` |
| `[[1,null,1],[1,1,1]]` | `best=4, ways=1` |
| `[[1,null],[null,2]]` | Unreachable |
| `[[−2,−3],[−1,−4]]` | `best=−7, ways=1` |
| `3×3` all 0s | `best=0, ways=6` |
| `[[−7]]` | `best=−7, ways=1` |
| `[[null]]` | Unreachable |
| 0-row or 0-column grid | Unreachable |
| Ragged grid | `IllegalArgumentException` |
| Null grid or null row | `NullPointerException` |

Generate many small random grids with negative/zero/positive weights and random blocks, comparing **both score and count** against the oracle. Especially test cells where two predecessors tie in score yet have **different `ways`**, since overwriting instead of adding is a frequent bug.

Properties to assert: whenever a result is returned, `ways>0`; whenever unreachable, DFS finds no paths; input remains unmodified; for an open all-zero grid, count equals `choose(R+C−2,R−1)`.

## 16. Common Mistakes and Checklist

Common mistakes:

1. **Storing only `best` without `ways`.** Optimal count cannot be deduced from score alone.
2. **Adding old counts when finding a strictly better option.** Inferior options are no longer optimal; replace both `best` and `ways`.
3. **Overwriting `ways` on a tie.** Must add when solution groups are disjoint.
4. **Adding inferior predecessors too.** That counts all solutions, not optimal solutions.
5. **Initializing `ways=0` at a valid origin.** Base state has one valid path, so `ways=1`.
6. **Using `best=0` as unreached.** Valid paths can score `0` or negative; use `reachable`.
7. **Using `ways%M==0` to conclude no solution.** True count may be a multiple of `M`.
8. **Adding branches that create duplicate solutions.** Common in distinct LCS counting, unordered coin change, and multi-edge graphs.
9. **Failing to reset state at blocked cells.** Cells below can inherit phantom paths from blocked cells.
10. **Compressing a table and scanning in the wrong direction.** With top/left dependencies, scan left-to-right when reusing a row.
11. **Using `int`/`long` for counts without overflow protection.** Use `BigInteger` or contract-specified modulo.
12. **Applying modulo to optimal scores.** Breaks better/worse comparisons.
13. **Ignoring `BigInteger` memory in bit analysis.** `O(C)` slots is not `O(C)` bits.
14. **Omitting stopping conditions or dependency order.** Cyclic graphs need specialized algorithms.
15. **Testing only `best`.** Tie-handling bugs can leave `best` right while `ways` is wrong.

Pre-submission checklist:

- [ ] Defined **distinct solutions** precisely per problem spec?
- [ ] Explicitly set max vs. min, state meaning, and base cases?
- [ ] Separated unreachable states from score-`0` states?
- [ ] Better branch **replaces**, worse is **ignored**, tie **adds**?
- [ ] Proven tied branches represent **disjoint solution groups**?
- [ ] DP scan order ensures all predecessors are already computed?
- [ ] When compressing memory, verified reads hit the exact prior/current row?
- [ ] Chosen `BigInteger` or modulo as required and guarded score overflow?
- [ ] Verified against exhaustive enumeration on small inputs, including ties and unreachable cases?
- [ ] Reported time, state count, and space under the accurate computation model?

**Conclusion:** to count optimal solutions, a DP state stores **(optimal value, number of ways achieving it)**. A strictly better choice replaces both; a worse choice is discarded; a tie adds counts—**only when solution groups are disjoint**. Separating unreachable states, handling large counts, and defining solution distinctness are the three pillars ensuring the recurrence holds across all edge cases.
