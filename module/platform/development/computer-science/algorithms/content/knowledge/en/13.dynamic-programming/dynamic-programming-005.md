# Bottom-Up Tabulation

**Bottom-up tabulation** is an implementation approach for **dynamic programming (DP)**: define the subproblems, initialize the base cases, and compute more complex states in an order that guarantees **every required value has already been computed accurately**. Instead of recursing and caching results, bottom-up typically uses loops to fill a table or several state layers.

Solution quality does not lie in naming an array `dp`, but in **state semantics**, **transition formulas**, **base cases**, **table-filling direction**, **answer extraction/traceback**, and **resource limits**. In particular, compressing a 2D table into 1D can silently change the problem if loops read overwritten cells.

This lesson covers general principles, inductive correctness proofs, common ordering patterns, comparison with *top-down memoization*, and examples of Fibonacci, grid paths, 0/1 knapsack, longest common subsequence (LCS), and minimum coin change. The complete Java 17+ program demonstrates exact formulas, edge cases, and expected outputs.

**Goal:** build tables independently from recurrences, determine valid orders from dependency graphs, compute `states × transition cost` complexity accurately, know when memory can be compressed, reconstruct solutions, and verify with brute-force oracles.

## 1. The Essence of DP and State Tables

A problem suitable for DP usually exhibits **overlapping subproblems** and a way to combine subproblem solutions into larger ones. Each subproblem is described by a **state**. Once a state's value is known, we store it so it is not recomputed.

Fibonacci example:

`F(0)=0, F(1)=1` and `F(i)=F(i−1)+F(i−2)` for `i≥2`.

Computing `F(6)` with naive recursion recomputes `F(3)` and `F(2)` many times. Bottom-up defines `dp[i]=F(i)` and fills sequentially:

| `i` | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---:|---:|---:|---:|---:|---:|---:|
| `dp[i]` | 0 | 1 | 1 | 2 | 3 | 5 | 8 |

Each cell is computed after the two cells with smaller indices, so there are no repeated calls. However, an array is only **a way of storing states**: if only `F(n)` is needed, we can keep just the two most recent values without storing the whole table.

### Six Components That Must Be Defined

1. **State definition:** which subproblem does each `dp[i]` or `dp[i][j]` answer? For example, "`dp[i][c]` is the maximum value using only the first `i` items with capacity at most `c`."
2. **State domain:** which indices are valid; are row 0, column 0, or empty states needed?
3. **Base cases:** values known immediately, such as `dp[0]=0` for Fibonacci or 1 way to reach the start cell if unblocked.
4. **Transition formula:** from which states is a new state computed? Why are all cases of the problem covered?
5. **Filling order:** dependencies must be solved before the current cell; this is the defining requirement of bottom-up.
6. **Result:** return `dp[n]`, `dp[m][n]`, a max across multiple cells, or a reconstructed path/sequence/item set?

Missing any component—especially **state meaning** or **filling order**—makes it impossible to prove the code correct merely by reading the loops.

## 2. Table-Filling Order Is Dependency Order

Visualize each state as a vertex in a graph. There is an edge `u→v` if computing state `v` reads state `u`. To compute every state **once** bottom-up, we need a **topological order** of the dependency graph: every vertex `u` must appear before `v`.

- Fibonacci: `i−1→i`, `i−2→i`, so increasing `i` is valid.
- Grid paths moving down/right only: `(r−1,c)→(r,c)` and `(r,c−1)→(r,c)`. Scanning rows top-to-bottom and left-to-right within each row is valid.
- LCS: `(i−1,j)`, `(i,j−1)`, and `(i−1,j−1)` all precede `(i,j)` when `i` and `j` increase.
- Interval problems: `dp[l][r]` can depend on shorter intervals, so fill by **increasing interval length** rather than arbitrarily increasing `l` or `r`.

~~~text
Fibonacci:
dp[i-2] ------\
               > dp[i]
dp[i-1] ------/

Grid moving right/down only:
    dp[r-1][c]
         |
         v
    dp[r][c]  <- dp[r][c-1]

0/1 Knapsack:
    dp[i-1][c] -------------\
                             > dp[i][c]
    dp[i-1][c-w] ----------/
~~~

If the graph has a **true dependency cycle**, you cannot simply fill a table in any order and call it solved. You may need to change the state, simplify the relation, solve a system differently, or iterate to convergence with a separate proof. Single-pass bottom-up relies on an **acyclic** dependency relation.

### General Pseudocode

~~~text
define state and index domain
initialize base states
for state in an order where all dependencies are ready:
    if state is not a base case:
        dp[state] = combine answers of dependencies
read result cell(s); trace back if a concrete plan is required
~~~

What "combine" means must be explained per problem: **summing ways**, **taking min operations**, **taking max value**, or **picking a feasible state**. Never default to 0 for every operator because "0" means different things across problems.

## 3. Step-by-Step Bottom-Up Design Process

**Step 1: State the subproblem in one exact sentence.** For knapsack: "Consider **the first `i` items**, each taken at most once, with **maximum capacity `c`**." Distinguish "total weight equals `c`" from "at most `c`": the two definitions lead to different base cases and sentinels.

**Step 2: Identify all choices in a sub-solution.** For item `i`: skip it, or take it if capacity allows. Prove there is no third option.

**Step 3: Write a recurrence using only smaller subproblems.** The formula must never reference an uncomputed result or fail to decrease under the required size/order measure.

**Step 4: Set base cases and unreachable states.** Counting ways usually starts at 0 ways or 1 way at the origin. Minimization may use sentinel `INF`; never accidentally add 1 to `INF` and overflow.

**Step 5: Fill the table following the dependency graph.** Use increasing indices, row-by-row order, interval length, or topological order on a DAG.

**Step 6: Determine the answer and cost.** The answer may live in one cell, several cells, or a traceback path. Count states, transitions per cell, retained memory, and overflow risks.

**Proof principle:** before computing a state, **all states it depends on are already correct**. A valid recurrence applied to accurate values produces an accurate value for the current cell. Induction along the filling order proves the entire table correct.

## 4. Example 1: Bottom-Up Fibonacci

Define `dp[i] = F(i)`, with base cases `dp[0]=0` and `dp[1]=1` when `n≥1`. Fill:

~~~java
// Illustrative method; must be placed inside a Java class.
static long fibonacciTable(int n) {
    if (n < 0 || n > 92) {
        throw new IllegalArgumentException("n out of range");
    }
    long[] dp = new long[n + 1];
    if (n == 0) return 0;
    dp[1] = 1;
    for (int i = 2; i <= n; i++) {
        dp[i] = dp[i - 1] + dp[i - 2];
    }
    return dp[n];
}
~~~

**Order:** iterate `i` upward because `i−1` and `i−2` are both smaller than `i`. **Proof:** both base cases are right; assuming cells before `i` are right, the Fibonacci formula yields the right value at `i`. **Cost:** `Θ(n)` time and `Θ(n)` table space; if only `F(n)` is needed, two variables reduce space to `O(1)`.

**`long` limit:** `F(92)=7540113804746346429` still fits in `long`, while `F(93)=12200160415121876738` exceeds `Long.MAX_VALUE`. Hence the code restricts `n≤92`. If using `BigInteger` for larger `n`, addition cost depends on the bit length of the result rather than remaining `O(1)` in the bit model.

**Edge cases:** `n=0` must return 0 **before** reading `dp[1]`; `n=1` returns 1; `n=2` returns 1.

## 5. Example 2: Counting Grid Paths with Obstacles

Given an `R×C` grid. Each step moves only **right** or **down**, avoiding blocked cells. Count ways from `(0,0)` to `(R−1,C−1)`.

Let `dp[r][c]` be the number of valid paths to `(r,c)`. Base cases and transitions:

- If `(r,c)` is blocked, `dp[r][c]=0`.
- If `(0,0)` is unblocked, `dp[0][0]=1`.
- For other open cells: `dp[r][c]=(r>0 ? dp[r−1][c] : 0)+(c>0 ? dp[r][c−1] : 0)`.

Because any path to `(r,c)` can arrive only from above or from the left, those two case groups do not overlap; summing them is valid.

A `3×3` grid blocked at the center:

~~~text
Grid:          dp table:
. . .           1 1 1
. # .           1 0 1
. . .           1 1 2
~~~

There are **2** paths. Without obstacles:

~~~text
1 1 1
1 2 3
1 3 6
~~~

there are **6** paths. Increasing `r` and `c` is valid because the cell above belongs to the already-completed row and the cell to the left belongs to the earlier column in the current row.

### Compressing to One Row

Use `long[] ways` of length `C`. For each `r`, scan `c` from left to right:

- If cell is blocked: `ways[c]=0`.
- If cell is the open start cell: `ways[0]=1`.
- For other cells with `c>0`: `ways[c]=ways[c]+ways[c−1]`.
- If `c=0` and unblocked: keep `ways[0]` from the previous row.

Before updating, `ways[c]` holds ways from the cell **above**; `ways[c−1]` already holds ways from the **left** in the current row. If `c` iterates **downward**, the left value has not yet been updated accurately, and the 1D formula breaks the invariant.

**Cost:** full table takes `Θ(RC)` time/space; compressed version takes `Θ(RC)` time and `Θ(C)` space. An empty grid, zero-column grid, blocked start, or blocked target returns 0. Path counts can exceed `long`; use `Math.addExact` to catch overflow or `BigInteger` when exact large counts are required.

## 6. Example 3: 0/1 Knapsack and Capacity Scan Direction

Given `n` items, item `i` has **positive** weight `w[i]` and **nonnegative** value `v[i]`. Each item can be chosen **at most once**. With capacity `W`, find the maximum total value achievable with total weight `≤W`.

Definition:

**`dp[i][c]` = optimal value considering only the first `i` items, with capacity at most `c`.**

Set `dp[0][c]=0`. For item `i` (1-based) with weight `w` and value `v`:

- If `w>c`: `dp[i][c]=dp[i−1][c]`.
- If `w≤c`: **`dp[i][c]=max(dp[i−1][c],dp[i−1][c−w]+v)`**.

The first branch skips the item; the second takes it. Both read **row `i−1`**, so no item is picked more than once.

Example `weights=[2,3,4]`, `values=[4,5,7]`, `W=6`:

| Items considered / `c` | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 1: `w=2,v=4` | 0 | 0 | 4 | 4 | 4 | 4 | 4 |
| 2: add `w=3,v=5` | 0 | 0 | 4 | 5 | 5 | 9 | 9 |
| 3: add `w=4,v=7` | 0 | 0 | 4 | 5 | 7 | 9 | 11 |

The answer **11** at `dp[3][6]` chooses item `w=2` and item `w=4`, total weight 6, total value `4+7`. Code can retain the 2D table to trace back chosen items, or compress to 1D if only the value is needed.

### Why Must 1D Compression Scan Downward?

Using `dp[c]`, for each item:

~~~java
// Snippet inside the loop processing one item (weight, value).
for (int c = capacity; c >= weight; c--) {
    dp[c] = Math.max(dp[c], dp[c - weight] + value);
}
~~~

When processing `c` in **descending** order, `dp[c−weight]` (a smaller index than `c`) **has not yet been updated by the current item**. It still holds row `i−1`'s value as required by the 2D formula.

If `c` iterates **upward**, it can read a value just produced by the same item, accidentally reusing an item multiple times. Counterexample: a single item of weight 2, value 4, capacity 6. Proper 0/1 gives **4**; ascending `c` produces 4 at `c=2`, 8 at `c=4`, and 12 at `c=6`, using the item three times—**wrong for 0/1**.

For **unbounded knapsack** (allowing multiple copies per item), reading the new value in the same pass is intentional and ascending `c` is right. Loop direction comes from **state dependencies**, not rote memorization.

**Complexity:** the 2D table has `Θ(nW)` states and `Θ(nW)` space. The 1D version still takes `Θ(nW)` time but uses `Θ(W)` space. This is **pseudo-polynomial** in the numeric value `W`: `W` can be huge while needing only `O(log W)` bits to encode. If the exact item set is needed, the 2D table enables traceback from the final state; 1D requires storing extra info.

## 7. Example 4: Longest Common Subsequence (LCS)

**Longest Common Subsequence** is the longest sequence of characters appearing in the same relative order in both strings, **not necessarily contiguous**. Do not confuse it with **Longest Common Substring**, which requires contiguous characters.

Given `a` of length `m` and `b` of length `n`. Define:

**`dp[i][j]` = LCS length of the first `i` characters of `a` and the first `j` characters of `b`.**

Base cases `dp[0][j]=dp[i][0]=0`. If `a[i−1]==b[j−1]`:

**`dp[i][j]=dp[i−1][j−1]+1`.**

If they differ:

**`dp[i][j]=max(dp[i−1][j],dp[i][j−1])`.**

Iterate `i` from `1..m`, and for each `i` iterate `j` from `1..n`. All dependencies lie **above**, **left**, or **top-left diagonally**, so they already have results. Optimal length is at `dp[m][n]`.

### Tracing Back an LCS

Start at `(m,n)`:

1. If the two last characters match, append that character to the result and move diagonally up-left.
2. If they differ, compare `dp[i−1][j]` and `dp[i][j−1]`: move toward whichever maintains the optimal length; on a tie, follow a consistent rule.
3. Characters are collected from back to front, so reverse at the end.

For `a="ABCBDAB"` and `b="BDCABA"`, the LCS length is **4**. Moving upward on ties produces **`"BCBA"`** in the program below. Other LCSs of the same length exist, so test for a specific string only when a tie-breaking policy is specified.

**Time `Θ(mn)`, space `Θ(mn)`** for the full table. If only the length is needed, two rows take `O(n)` space, or `O(min(m,n))` by placing the shorter string along columns. If an LCS must be reconstructed, dropping older rows loses information unless a dedicated reconstruction scheme is used.

**Java note:** `charAt` and `String.length()` operate on **UTF-16 code units**. If LCS by Unicode code point or user-visible grapheme is required, define and convert the representation accordingly. ASCII examples avoid this distinction.

## 8. Example 5: Minimum Coin Change

Given **positive integer** denominations, each usable **unlimited times**. Find the minimum number of coins needed to form **exact** `amount≥0`; return `-1` if impossible.

Define `dp[x]` as the fewest coins summing to exact `x`. Set `dp[0]=0`; for unknown `x>0`, use a sentinel **INF** meaning unreachable.

Formula:

**`dp[x]=min(dp[x−coin]+1)`**, over all `coin≤x` such that `dp[x−coin]` is reachable.

Because `coin>0`, every `x−coin` is strictly smaller than `x`; scanning `x` **upward** from 1 to `amount` guarantees dependencies are ready.

With `coins=[1,3,4]` and `amount=6`:

| `x` | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---:|---:|---:|---:|---:|---:|---:|
| `dp[x]` | 0 | 1 | 2 | 1 | 1 | 2 | 2 |

Answer is **2**, using two 3-coins. Greedy taking the largest coin picks `4+1+1` (3 coins), proving greedy is not always optimal.

With `coins=[2,4]`, `amount=7` cannot be formed, returning **-1**. Defaulting unreachable amounts to `dp[x]=0` breaks `min` because 0 looks like a free solution. Always check `INF` before adding 1 to avoid errors or overflow.

This problem allows reusing a denomination, **unlike** 0/1 knapsack. Loop setup and initialization must match single-use vs. multiple-use rules.

## 9. Complete Java 17+ Program

The program implements five standalone methods:

- `fibonacciTable`: 1D DP for `n=0..92`.
- `gridPaths`: rectangular grid counting right/down paths in `O(C)` space.
- `knapsack01`: each item at most once, positive weights, nonnegative values; 1D descending capacity scan.
- `lcs`: fills a 2D table and reconstructs a deterministic LCS moving up on ties.
- `minCoins`: minimum coins with unlimited reuse, returning `-1` when unreachable.

All methods validate essential preconditions and do not mutate inputs. Save as **`BottomUpDpDemo.java`**:

~~~java
public final class BottomUpDpDemo {
    static long fibonacciTable(int n) {
        if (n < 0 || n > 92) {
            throw new IllegalArgumentException("Fibonacci n must be 0..92");
        }
        long[] dp = new long[n + 1];
        if (n == 0) {
            return 0;
        }
        dp[1] = 1;
        for (int i = 2; i <= n; i++) {
            dp[i] = dp[i - 1] + dp[i - 2];
        }
        return dp[n];
    }

    // true means blocked cell; move right or down only.
    static long gridPaths(boolean[][] blocked) {
        if (blocked == null) {
            throw new IllegalArgumentException("Null grid");
        }
        int rows = blocked.length;
        if (rows == 0) {
            return 0;
        }
        if (blocked[0] == null) {
            throw new IllegalArgumentException("Null row");
        }
        int cols = blocked[0].length;
        for (boolean[] oneRow : blocked) {
            if (oneRow == null || oneRow.length != cols) {
                throw new IllegalArgumentException("Non-rectangular grid");
            }
        }
        if (cols == 0) {
            return 0;
        }

        long[] ways = new long[cols];
        for (int r = 0; r < rows; r++) {
            for (int c = 0; c < cols; c++) {
                if (blocked[r][c]) {
                    ways[c] = 0;
                } else if (r == 0 && c == 0) {
                    ways[c] = 1;
                } else if (c > 0) {
                    ways[c] = Math.addExact(ways[c], ways[c - 1]);
                }
                // c==0: ways[0] holds the number of ways from above.
            }
        }
        return ways[cols - 1];
    }

    // 0/1 knapsack: each item may be used at most once.
    static long knapsack01(
            int[] weights, int[] values, int capacity) {
        if (weights == null || values == null
                || weights.length != values.length
                || capacity < 0 || capacity == Integer.MAX_VALUE) {
            throw new IllegalArgumentException("Invalid knapsack input");
        }
        for (int i = 0; i < weights.length; i++) {
            if (weights[i] <= 0 || values[i] < 0) {
                throw new IllegalArgumentException(
                        "Positive weights and nonnegative values required");
            }
        }

        long[] dp = new long[capacity + 1];
        for (int i = 0; i < weights.length; i++) {
            int weight = weights[i];
            int value = values[i];
            for (int c = capacity; c >= weight; c--) {
                dp[c] = Math.max(
                        dp[c], dp[c - weight] + (long) value);
            }
        }
        return dp[capacity];
    }

    // Based on Java UTF-16 code units.
    static String lcs(String a, String b) {
        if (a == null || b == null) {
            throw new IllegalArgumentException("Null string");
        }
        int m = a.length();
        int n = b.length();
        int[][] dp = new int[m + 1][n + 1];

        for (int i = 1; i <= m; i++) {
            for (int j = 1; j <= n; j++) {
                if (a.charAt(i - 1) == b.charAt(j - 1)) {
                    dp[i][j] = dp[i - 1][j - 1] + 1;
                } else {
                    dp[i][j] = Math.max(dp[i - 1][j], dp[i][j - 1]);
                }
            }
        }

        StringBuilder reversed = new StringBuilder();
        int i = m;
        int j = n;
        while (i > 0 && j > 0) {
            if (a.charAt(i - 1) == b.charAt(j - 1)) {
                reversed.append(a.charAt(i - 1));
                i--;
                j--;
            } else if (dp[i - 1][j] >= dp[i][j - 1]) {
                i--;
            } else {
                j--;
            }
        }
        return reversed.reverse().toString();
    }

    // Fewest coins, allowing unlimited reuse of denominations.
    static int minCoins(int[] coins, int amount) {
        if (coins == null || amount < 0
                || amount == Integer.MAX_VALUE) {
            throw new IllegalArgumentException("Invalid amount or coins");
        }
        for (int coin : coins) {
            if (coin <= 0) {
                throw new IllegalArgumentException("Coin must be positive");
            }
        }

        int inf = amount + 1;
        int[] dp = new int[amount + 1];
        java.util.Arrays.fill(dp, inf);
        dp[0] = 0;

        for (int x = 1; x <= amount; x++) {
            for (int coin : coins) {
                if (coin <= x && dp[x - coin] != inf) {
                    dp[x] = Math.min(dp[x], dp[x - coin] + 1);
                }
            }
        }
        return dp[amount] == inf ? -1 : dp[amount];
    }

    public static void main(String[] args) {
        System.out.println("Fibonacci(10): " + fibonacciTable(10));
        System.out.println("Fibonacci(0): " + fibonacciTable(0));

        boolean[][] blockedCenter = {
            {false, false, false},
            {false, true,  false},
            {false, false, false}
        };
        boolean[][] noBlocks = {
            {false, false, false},
            {false, false, false},
            {false, false, false}
        };
        System.out.println("Grid center blocked: "
                + gridPaths(blockedCenter));
        System.out.println("Grid without blocks: "
                + gridPaths(noBlocks));

        int[] weights = {2, 3, 4};
        int[] values = {4, 5, 7};
        System.out.println("Knapsack 0/1: "
                + knapsack01(weights, values, 6));

        String subsequence = lcs("ABCBDAB", "BDCABA");
        System.out.println("LCS: " + subsequence
                + " (length=" + subsequence.length() + ")");

        System.out.println("Min coins for 6: "
                + minCoins(new int[] {1, 3, 4}, 6));
        System.out.println("Min coins for 7 with {2,4}: "
                + minCoins(new int[] {2, 4}, 7));
    }
}
~~~

Compile and run with JDK 17 or newer:

~~~bash
javac BottomUpDpDemo.java
java BottomUpDpDemo
~~~

**Exact standard output:**

~~~text
Fibonacci(10): 55
Fibonacci(0): 0
Grid center blocked: 2
Grid without blocks: 6
Knapsack 0/1: 11
LCS: BCBA (length=4)
Min coins for 6: 2
Min coins for 7 with {2,4}: -1
~~~

### Explaining Each Line of Output

`Fibonacci(10)=55` and `Fibonacci(0)=0` follow from base cases and recurrence. The `3×3` grid with blocked center has 2 paths, while the open grid has 6. Knapsack of capacity 6 picks items of weight 2 and 4 for value 11; no item can be reused. LCS of the sample strings has length 4, and the traceback policy picks **BCBA**. Making 6 from `{1,3,4}` takes two 3-coins; 7 cannot be made from `{2,4}` so it returns `-1`.

**Limits and contracts:** the methods skip allocations exceeding JVM heap limits; `knapsack01` rejects `capacity=Integer.MAX_VALUE` and `minCoins` rejects `amount=Integer.MAX_VALUE` to prevent overflow when allocating arrays of size `+1`, though smaller values can still exhaust memory. `gridPaths` uses `Math.addExact` to throw `ArithmeticException` if the sum exceeds `long`. `minCoins` uses `INF=amount+1` because every coin is `≥1`, so any valid solution for `amount>0` uses at most `amount` coins; always check `dp[x−coin]!=INF` before adding 1.

## 10. Proving Correctness with a Loop Invariant

**General invariant:** before filling state `v`, all states used by `v`'s formula have already been filled **accurately according to the definition**.

**Initialization:** base cases are accurate by problem definition—such as `F(0)=0`, `dp[0][c]=0` for 0/1 knapsack, or `dp[0][0]=1` for an open start cell.

**Maintenance:** consider an unfilled state. The chosen traversal order guarantees every dependent state has already been computed. The proven transition covers all valid cases (`min`/`max`, summing ways, or take/skip), so the new value is correct.

**Termination:** once all required states are filled, the target cell matches the defined goal state; if a concrete plan is needed, traceback follows choices preserving the optimal value.

For 1D tables compressed from 2D, the invariant must state **whether a cell holds the pre-update or post-update value**. In 0/1 knapsack, `dp[c−w]` must belong to the previous item pass, so `c` decreases. In grid path counting, `ways[c−1]` must belong to the current row, so `c` increases. The two opposite directions do not contradict each other: they satisfy **two different dependency graphs**.

## 11. Complexity: Number of States × Transition Cost

We can estimate:

**Time ≈ number of computed states × transition cost per state**, plus initialization, traceback, and output formatting.

| Problem | Number of States | Transitions / Cell | Time | Space |
|---|---:|---:|---:|---:|
| Fibonacci up to `n` | `Θ(n)` | `O(1)` | `Θ(n)` | `Θ(n)`, compressed `O(1)` |
| Grid paths `R×C` | `Θ(RC)` | `O(1)` | `Θ(RC)` | `Θ(RC)`, compressed `Θ(C)` |
| 0/1 knapsack `n` items, capacity `W` | `Θ(nW)` | `O(1)` | `Θ(nW)` | `Θ(nW)`, compressed `Θ(W)` |
| LCS strings of lengths `m,n` | `Θ(mn)` | `O(1)` | `Θ(mn)` | `Θ(mn)`, length-only can compress |
| Coin change amount `A`, `k` coins | `Θ(A)` | `O(k)` | `O(Ak)` | `Θ(A)` |

Complexities in this table assume typical input ranges, not that arbitrary-precision integer arithmetic is `O(1)`. With `BigInteger`, addition cost depends on bit length. Allocating `int[A+1]` is also impractical when `A` is huge.

**Conditional table compression:** drop state layers only when certain no remaining transition needs them and they are unnecessary for traceback. If only the **optimal value** is required, a 1D array may suffice. If the **item list, path, or subsequence** is required, store extra decision data or plan a reconstruction strategy.

## 12. Comparing Bottom-Up vs. Top-Down Memoization

Both can share **the exact same state definition, base cases, and transition formula**. The main difference is how states are traversed:

| Criterion | Top-Down with Memoization | Bottom-Up Tabulation |
|---|---|---|
| Where does it start? | Calls target state, recurses to dependencies | Starts from base cases, fills in dependency order |
| Which states are visited? | Only states generated by actual calls | Often fills the entire table, including unused states |
| Stack space | Uses recursion depth | Usually no recursion stack |
| Order | Implicit via recursive calls | Must be designed explicitly |
| Memory compression | Sometimes awkward | Easy to spot layer/row dependencies |
| Pitfalls | Stack overflow, wrong sentinel, cycles | Wrong loop direction, overwriting old values |

**Do not assume bottom-up is always faster.** Top-down may touch only a tiny fraction of the state space if many cells are irrelevant to the target. Bottom-up avoids stack overhead and improves cache locality, yet can lose out if it fills many unused cells. If both visit the same states and transitions, their asymptotic complexities usually match.

When converting recursion to bottom-up, write down the dependency relation first. **Replacing `f(i)` calls with `dp[i]` without adjusting evaluation order does not guarantee correctness.**

## 13. Common Orders Beyond the Core Examples

### 13.1. Increasing Index

Used when `dp[i]` depends on smaller indices, such as Fibonacci, `minCoins` with positive denominations, or stair climbing.

### 13.2. Increasing Row, Increasing Column

Used when a 2D state depends on the row above and column to the left: LCS, tabulated edit distance, or grid path counting.

### 13.3. Increasing Interval Length

In interval DP, `dp[l][r]` typically uses **shorter** sub-intervals. Iterate `length=1..n`, then enumerate all `(l,r)` with `r=l+length−1`. Merely increasing `l` or `r` may read uncomputed cells.

~~~text
for length from 1 to n:
    for left from 0 while left+length <= n:
        right = left + length - 1
        dp[left][right] = g(shorter intervals)
~~~

### 13.4. Topological Order of a DAG

When states do not form a simple grid but dependencies form a DAG, compute a topological order to fill incrementally. Whenever processing a state, ensure all contributing sources are already solved. Single-pass topological order cannot handle unresolved cycles.

### 13.5. Scan Direction When Compressing

- Grid path counting: `c` **increases**, needing the **updated** left cell.
- 0/1 knapsack: `capacity` **decreases**, needing the **un-updated** smaller capacity from the previous item pass.
- Unbounded knapsack: in 1D tabulation, `capacity` **increases** to allow reusing items.
- Fibonacci: no full array needed if only the last two values matter.
- LCS: two rows suffice for length only, whereas traceback needs appropriate retained data.

The unifying principle is **preserving the exact version of each dependent state**; loop direction is simply the consequence.

## 14. Common Mistakes and Testing Strategy

1. **Undefined states:** unclear whether `dp` means "exact" or "at most," "count" or "optimal value."
2. **Wrong initialization:** using 0 for unreachable min states, forgetting base cases, or forgetting empty inputs.
3. **Wrong filling order:** reading uncomputed or overwritten states.
4. **0/1 knapsack with increasing capacity:** an item gets picked multiple times.
5. **Confusing 0/1 with unbounded:** similar formulas, different item reuse rules.
6. **Wrong grid boundary handling:** forgetting obstacles, first row/column, or start cell.
7. **Confusing subsequence with substring:** LCS allows non-contiguous characters.
8. **Missing traceback data:** returning only optimal value when the item list/path/string is required.
9. **Adding to `INF`:** `dp[x−coin]+1` when the prior sum is unreachable can overflow or produce phantom solutions.
10. **Numeric overflow:** Fibonacci, grid paths, and combination counts can exceed `int`/`long`.
11. **Miscounting complexity:** `n` states each checking `k` choices takes `O(nk)`, not `O(n)`.
12. **Ignoring pseudo-polynomiality:** `W` or `amount` can be huge even with short binary inputs.
13. **Compressing before proving:** discarding a layer that transitions still need.
14. **Assuming top-down is always worse:** top-down can skip many irrelevant states.

### Essential Edge-Case Test Suite

| Problem | Test Input | Expected Output |
|---|---|---|
| Fibonacci | `n=0,1,2,6,10` | `0,1,1,8,55` |
| Fibonacci | `n=92` | `7540113804746346429` |
| Grid | single open cell; single blocked cell | `1`; `0` |
| Grid | `3×3` open; center blocked | `6`; `2` |
| 0/1 knapsack | one item `w=2,v=4,W=6` | `4`, not `12` |
| 0/1 knapsack | `weights=[2,3,4], values=[4,5,7], W=6` | `11` |
| LCS | one empty string | empty string |
| LCS | `ABCBDAB` and `BDCABA` | length `4` |
| Coin change | `[1,3,4], amount=6` | `2` |
| Coin change | `[2,4], amount=7` | `-1` |
| Coin change | `amount=0` | `0` |
| Coin change | empty coin list, `amount>0` | `-1` |

**Differential testing:** for knapsack with `n≤15`, enumerate all `2^n` subsets to compute the true answer; for short LCS strings, enumerate subsequences and compare lengths; for small coin-change `amount`, run BFS over sums `0..amount`; for small grids, count all paths via backtracking. Include cases with 0, duplicates, empty inputs, unreachable states, and a test catching wrong 1D scan direction.

### Pre-Completion Checklist

- Is every `dp` cell defined precisely with a clear index domain?
- Are base cases and unreachable states accurate?
- Does the formula cover all valid choices?
- Are all dependencies computed **before** filling the current cell?
- For 1D compression, do reads access the **old row** or **new row** as required?
- Are single-use and multi-use rules clearly separated?
- Where is the final answer, and is traceback required?
- Was runtime computed as `states × transitions per state`?
- Do data types and memory fit required value/input bounds?
- Were small cases cross-checked against an independent oracle?

**Conclusion:** bottom-up DP solves subproblems in **a valid order respecting dependencies**. The reliable workflow is *define state → prove transition → initialize base cases → order table filling → read and trace back answer → check boundaries and resources*. Understanding **why a cell is allowed to read other cells** matters far more than memorizing a single loop pattern.