# Designing State Transitions and Base Cases

> **Topic:** Computer Science Algorithms → Dynamic Programming.  
> **Goal:** Independently define **states** in dynamic programming (DP), derive **state transitions** from final or initial decisions, set **base cases** matching the state's meaning, represent infeasible states, choose an acyclic evaluation order, and prove solution correctness. Examples use Java 17+ with compile commands, stdout, and complexity analysis.

## 1. Why State Design and Base Cases Matter

Dynamic programming solves a problem using results from **subproblems**. Instead of recomputing the same state multiple times, we store each state's value via **memoization** (top-down) or **tabulation** (bottom-up).

The hardest part is usually **not** writing `for` loops, but answering three questions:

1. **What does `dp[...]` mean precisely?** Is it the number of ways, minimum cost, maximum value, sequence length, or reachability?
2. **From which states is the current state computed?** This is the **transition / recurrence relation**.
3. **Which states already have known answers without transitions?** These are the **base cases**.

If these three pieces are inconsistent, code can run without error yet return wrong numbers.

For instance, in coin change with unlimited denominations, if `dp[x]` means **minimum coins to make exact sum `x`**, then `dp[0]=0`: zero coins are needed to make sum 0. Yet when counting **the number of ways** to form a sum, `ways[0]=1`: there is exactly **one way—choosing nothing**—to make sum 0. At the same index 0, the base case differs because **the state semantics differ**.

Distinguish clearly:

- **Subproblem:** a smaller or simpler version of the original problem.
- **State:** the parameter tuple describing the exact information needed to solve the subproblem.
- **Transition:** the formula connecting a state's value to its predecessor states.
- **Base:** directly known values.
- **Evaluation order:** ensures every predecessor state has its value before being used.
- **Answer extraction:** knowing exactly which cell or combination of cells yields the final solution.

### 1.1. DP Differs from Arbitrary Recursion

A program that calls itself does not necessarily use DP. For example, naive recursive Fibonacci computes `fib(n-1)` and `fib(n-2)` while repeatedly recomputing values. DP adds **caching of solved states**, or computes them once in a valid order.

Conversely, if every subproblem is generated only once (such as traversing a tree with no shared nodes), memoization may bring little benefit. Not every problem admits a DP model with a sufficiently small state space.

## 2. Design Process from Problem Statement to Formula

A reliable workflow:

1. **Lock down the objective and feasible solution set.** Minimize, maximize, count, or check existence? Can each item be taken at most once or multiple times, can we move only down/right, or are backward moves allowed?
2. **Choose a decomposition order.** Consider the "last step," "last item," "last character," "last cell," "split point," or "first decision."
3. **Define the state in one complete sentence.** Example: `dp[i][c]` is the maximum value when **considering only the first `i` items** and total weight **at most `c`**.
4. **Enumerate all valid choices.** Take/skip, come from top/left, replace a character, delete a character. Choices must be **exhaustive** and must not generate invalid solutions.
5. **Write the transition formula** along with the conditions under which each branch is valid.
6. **Set base and infeasible states.** Values `0`, `1`, `+∞`, `−∞`, `false`, or non-existence must match the meaning of `dp`.
7. **Check dependency direction and evaluation order.** Use DFS + memo when states depend on smaller ones; tabulation must compute predecessors before successors.
8. **Determine answer extraction, traceback, and complexity.** Some problems need an extra "decision" array to reconstruct the solution, not just the optimal value.

**Template to write down before coding:**

```text
State:
    dp[i][...] = exact meaning and scope of choices.

Transition:
    dp[state] = combination of valid predecessors.

Base:
    directly known states; unreachable states.

Order:
    traversal order ensuring predecessors are computed first.

Answer:
    cell or set of cells giving the answer after processing all input.
```

A transition missing an **applicability condition** can access negative indices, exceed capacity, walk through obstacles, or reuse items forbidden by the problem.

## 3. Five Commonly Confused Base-Case Patterns

| DP Problem Type | State Meaning | Common Base Case | Why |
|---|---|---|---|
| Counting ways | `ways[x]` = ways to reach `x` | `ways[0]=1` | There is one empty way |
| Minimum cost | `cost[x]` = minimum cost to reach `x` | `cost[0]=0`, unreached states `INF` | Doing nothing costs 0; nonexistent paths must not be selected |
| Maximum value allowing **empty selection** | `best[0][c]` | `0` | No items ⇒ empty selection, value 0 |
| Maximization requiring **exact target / mandatory pick** | `best[x]` | May require `−INF` for unreached `x` | Must not turn an invalid plan into value 0 |
| Grid paths with obstacles | `ways[r][c]` | Valid start cell has 1 way; blocked cells have 0 | Start cell does not arrive from a prior cell |

There is no "universally correct DP initialization value." For example, `0` suits **maximization when empty selection is allowed**, yet fails for **cost minimization** if unreached states are mistaken for cost 0.

### 3.1. Infeasible Value Differs from Uncomputed State

These are two completely different situations:

- **Computed and known unreachable:** e.g., sum 7 cannot be formed from coins `{4,6}`.
- **Uncomputed value:** e.g., `memo[7]` has not yet been visited by recursion.

In top-down DP, if `-1` serves as the "uncomputed" sentinel, you must be certain a valid answer **cannot** be `-1`. If negative values are allowed, use a `boolean[] computed` array, boxed `Integer[]` with `null`, or a dedicated state representation.

In min-DP, set `INF` and always **check before adding**, because `INF + cost` can overflow. Some problems permit valid negative costs, requiring careful separation between "unreachable" and meaningful negative numbers.

### 3.2. Base Cases Are Not Always at Index 0

In an interval problem over `[l,r]`, `l==r` can be a base case. In tree DP, `null` nodes can be base cases. In a turn-based game, having no remaining moves can carry a definite win/loss outcome. In prefix DP, row or column `0` often represents the empty prefix; it is **not necessarily** the row where code begins iterating over the first element.

State base cases according to **problem semantics** first, then pick array indices.

## 4. Example 1 — Counting Ways to Climb Stairs: Base Case `ways[0]=1`

**Problem:** there is a staircase of `n` steps; each move climbs **1 or 2 steps**. Count the number of **move sequences** leading exactly to step `n`.

**State:**

`ways[i]` = number of sequences of 1- or 2-step moves summing to exactly `i`, for `i>=0`.

**Last-step analysis:**

- If the last move has length 1, we previously reached step `i-1`: `ways[i-1]` ways.
- If the last move has length 2, we previously reached step `i-2`: `ways[i-2]` ways.

The two cases are **disjoint**, because the last move is either 1 or 2. All valid paths must fall into one of the two. Therefore:

`ways[i] = ways[i-1] + ways[i-2]`, for `i>=2`.

**Base cases:**

- `ways[0]=1`: exactly one empty sequence, zero moves.
- `ways[1]=1`: only sequence `[1]`.
- Negative input: undefined in this problem; throw an error instead of attempting to access `dp[-1]`.

### 4.1. Java 17: Iterative Calculation with `BigInteger`

Save as **StairWaysDpDemo.java**:

```java
import java.math.BigInteger;

public class StairWaysDpDemo {
    static BigInteger countWays(int n) {
        if (n < 0) {
            throw new IllegalArgumentException("Negative number of stairs");
        }
        if (n == 0 || n == 1) {
            return BigInteger.ONE;
        }

        BigInteger prev2 = BigInteger.ONE; // ways[0]
        BigInteger prev1 = BigInteger.ONE; // ways[1]

        for (int i = 2; i <= n; i++) {
            BigInteger current = prev1.add(prev2);
            prev2 = prev1;
            prev1 = current;
        }
        return prev1;
    }

    public static void main(String[] args) {
        System.out.println("n=0: " + countWays(0));
        System.out.println("n=1: " + countWays(1));
        System.out.println("n=5: " + countWays(5));
        System.out.println("n=10: " + countWays(10));
    }
}
```

Run:

```bash
javac -encoding UTF-8 StairWaysDpDemo.java
java StairWaysDpDemo
```

Stdout:

```text
n=0: 1
n=1: 1
n=5: 8
n=10: 89
```

For `n=5`, there are eight valid move sequences. Using `BigInteger` avoids **result overflow** that would occur for large `n` with `int`/`long`. Under a model treating small-integer addition as constant time, there are `O(n)` iterations and **two DP values** in memory. As `BigInteger` grows longer with `n`, each addition cost and stored bit count **are no longer `O(1)`**; distinguish transition count from bit complexity.

**Invariant:** before iteration `i`, `prev2=ways[i-2]` and `prev1=ways[i-1]`. Compute `current` via the transition and shift both variables to the next state. After iteration `n`, `prev1=ways[n]`.

### 4.2. Why Does `ways[0]=0` Break the Whole Sequence?

If you wrongly set `ways[0]=0` while keeping `ways[1]=1`, you get `ways[2]=1` (counting only `[1,1]`, missing `[2]`), whereas the right answer is 2. The base case "empty sequence counts as one way" is required so that every way ending with a step of 2 is counted.

**Check question:** if the problem only asked whether a path exists, the state should be boolean; if it asked for the total number of **distinct steps landed on** rather than sequences, the formula would need revision. State semantics dictate the formula.

## 5. Example 2 — Counting Grid Paths with Obstacles

**Problem:** a `rows × cols` grid where `0` is passable and `1` is blocked. Starting at `(0,0)`, each move goes only **down** or **right**; count paths to the bottom-right cell.

**State:**

`ways[r][c]` = number of paths from `(0,0)` to `(r,c)` obeying the rules, 0-indexed.

**Transition:**

- If `(r,c)` is blocked, `ways[r][c]=0`.
- If it is the start cell and unblocked, `ways[0][0]=1`.
- For other passable cells:

`ways[r][c] = ways[r-1][c] + ways[r][c-1]`.

Out-of-grid indices contribute **0 ways**; do not access negative array indices. Every path to `(r,c)` must have its final step coming from **above** or from the **left**—two distinct cases covering all valid paths.

**Evaluation order:** iterate rows top-to-bottom and columns left-to-right; when visiting `(r,c)`, the cell above and the cell to the left (if they exist) have already been computed.

### 5.1. Java 17: Grid with Obstacles

Save as **GridPathsDpDemo.java**:

```java
import java.math.BigInteger;
import java.util.Objects;

public class GridPathsDpDemo {
    // 0 = passable cell, 1 = blocked cell.
    static BigInteger countPaths(int[][] grid) {
        Objects.requireNonNull(grid, "grid");
        int rows = grid.length;
        if (rows == 0) {
            return BigInteger.ZERO;
        }
        Objects.requireNonNull(grid[0], "row 0");
        int cols = grid[0].length;
        if (cols == 0) {
            return BigInteger.ZERO;
        }

        BigInteger[][] ways = new BigInteger[rows][cols];
        for (int r = 0; r < rows; r++) {
            if (grid[r] == null || grid[r].length != cols) {
                throw new IllegalArgumentException("Not a rectangular grid");
            }
            for (int c = 0; c < cols; c++) {
                int cell = grid[r][c];
                if (cell != 0 && cell != 1) {
                    throw new IllegalArgumentException("Cell must be 0 or 1");
                }
                if (cell == 1) {
                    ways[r][c] = BigInteger.ZERO;
                } else if (r == 0 && c == 0) {
                    ways[r][c] = BigInteger.ONE;
                } else {
                    BigInteger fromTop = r > 0
                            ? ways[r - 1][c] : BigInteger.ZERO;
                    BigInteger fromLeft = c > 0
                            ? ways[r][c - 1] : BigInteger.ZERO;
                    ways[r][c] = fromTop.add(fromLeft);
                }
            }
        }
        return ways[rows - 1][cols - 1];
    }

    public static void main(String[] args) {
        int[][] grid = {
            {0, 0, 0},
            {0, 1, 0},
            {0, 0, 0}
        };
        System.out.println("Center blocked: " + countPaths(grid));
        System.out.println("Start blocked: " + countPaths(new int[][]{{1}}));
        System.out.println("One clear cell: " + countPaths(new int[][]{{0}}));
        System.out.println("Empty grid: " + countPaths(new int[0][0]));
    }
}
```

Run:

```bash
javac -encoding UTF-8 GridPathsDpDemo.java
java GridPathsDpDemo
```

Stdout:

```text
Center blocked: 2
Start blocked: 0
One clear cell: 1
Empty grid: 0
```

A `3×3` grid with its center blocked has two paths: along the top edge then down, or along the left edge then right. This example counts **paths**, not shortest paths; if moving up/left freely were allowed, the state graph could have cycles and a single-pass grid scan would no longer work.

**Cost:** there are `rows·cols` cells, each performing finitely many lookups/transitions; transition count is `O(rows·cols)`, and the table holds `O(rows·cols)` values. Because `BigInteger` is used, bit-level addition cost depends on the magnitude of the path count. If only the result modulo `M>0` is needed, `int`/`long` with overflow-safe modular addition can be used.

### 5.2. Unambiguous Base Cases and Boundaries

- **Passable** start cell: `1`, not `0`.
- **Blocked** start cell: `0`.
- **Blocked** target cell: `0` via the blocked-cell transition.
- Out-of-bounds cells: contribute `0`.
- Empty grid: by convention here returns `0`, not one path.

A common bug initializes `ways[0][0]=1` **before checking for obstacles**, giving a fake path even when the start cell is blocked.

## 6. Example 3 — Minimum Coins for Change: `INF` and Unreachable States

**Problem:** given positive integer denominations `coins[]`, each usable **unlimited times**, form the exact sum `amount` using the fewest coins.

**State:**

`dp[x]` = **minimum** number of coins needed to form exact sum `x` using allowed denominations. If impossible, `dp[x]=INF`.

**Last decision:** if the last coin has value `c`, we must previously have formed `x-c` with the minimum coins. Therefore:

`dp[x] = min(dp[x-c] + 1)` over all `c>0`, `c<=x`, where `dp[x-c]` is feasible.

**Base cases:**

- `dp[0]=0`: zero coins needed for sum 0.
- `dp[x>0]=INF` before transitions.
- `dp[x]` is meaningless for `x<0`; consider only `c<=x`.

**Example:** `{1,3,4}`, `amount=6`.

```text
dp[0] = 0
dp[1] = 1  (1)
dp[2] = 2  (1 + 1)
dp[3] = 1  (3)
dp[4] = 1  (4)
dp[5] = 2  (4 + 1)
dp[6] = 2  (3 + 3)
```

The greedy rule "take the largest coin first" yields `4+1+1` (3 coins), whereas DP examines every choice for the last coin and finds `3+3` (2 coins).

### 6.1. Java 17: Optimal Value and Solution Reconstruction

Save as **MinCoinsDpDemo.java**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

public class MinCoinsDpDemo {
    record Result(int count, List<Integer> chosen) {}

    static Result solve(int[] coins, int amount) {
        Objects.requireNonNull(coins, "coins");
        if (amount < 0 || amount == Integer.MAX_VALUE) {
            throw new IllegalArgumentException("Invalid amount");
        }
        for (int c : coins) {
            if (c <= 0) {
                throw new IllegalArgumentException("Coin must be positive");
            }
        }

        // If a solution exists, at most amount coins are needed
        // when all denominations are positive integers.
        int inf = amount + 1;
        int[] dp = new int[amount + 1];
        int[] lastCoin = new int[amount + 1];
        Arrays.fill(dp, inf);
        dp[0] = 0;

        for (int x = 1; x <= amount; x++) {
            for (int coin : coins) {
                if (coin <= x && dp[x - coin] != inf) {
                    int candidate = dp[x - coin] + 1;
                    if (candidate < dp[x]) {
                        dp[x] = candidate;
                        lastCoin[x] = coin;
                    }
                }
            }
        }

        if (dp[amount] == inf) {
            return new Result(-1, List.of());
        }

        List<Integer> chosen = new ArrayList<>();
        int remaining = amount;
        while (remaining > 0) {
            int coin = lastCoin[remaining];
            chosen.add(coin);
            remaining -= coin;
        }
        return new Result(dp[amount], chosen);
    }

    public static void main(String[] args) {
        Result result = solve(new int[]{1, 3, 4}, 6);
        System.out.println("Min coins for 6: " + result.count());
        System.out.println("Coins: " + result.chosen());
        System.out.println("Impossible 7: "
                + solve(new int[]{4, 6}, 7).count());
        System.out.println("Zero amount: "
                + solve(new int[]{4, 6}, 0).count());
    }
}
```

Run:

```bash
javac -encoding UTF-8 MinCoinsDpDemo.java
java MinCoinsDpDemo
```

Stdout:

```text
Min coins for 6: 2
Coins: [3, 3]
Impossible 7: -1
Zero amount: 0
```

`lastCoin[x]` records **the final coin of an optimal plan** so the solution can be reconstructed by repeatedly subtracting the stored denomination. Unreachable sums return `-1` and an empty list. Sum 0 returns `0` with an empty list, meaning **feasible**, distinct from unreachable.

**Why is `INF=amount+1` valid here?** With **positive integer** denominations and a **nonnegative** target sum, if `x` is reachable, the number of coins cannot exceed `x`, since each coin contributes at least 1. Thus for `x<=amount`, `amount+1` exceeds the coin count of any valid solution. For very large `amount`, array-length/memory limits can still fail; the example rejects `Integer.MAX_VALUE` to prevent overflow on `+1`, but **does not guarantee** that every smaller `amount` can be allocated on the JVM.

**Do not add unconditionally to `INF`:** `dp[x-coin] != inf` filters out infeasible states before adding `+1`. If `Integer.MAX_VALUE` were used as `INF`, `INF+1` could overflow to a large negative number and trick `min`.

**Complexity:** with `m=coins.length` and `A=amount`, there are `A` states and at most `m` transitions per state: `O(A·m)` time plus at most `O(A)` reconstruction cost, and `O(A)` memory. This is **pseudo-polynomial** in the numeric value `A`, not in the number of bits needed to write `A`.

### 6.2. Distinguishing Two Coin-Change Variants

If asked for **minimum coins**, the transition is `min` and base case is `dp[0]=0`. If asked **how many ways** to make change, the transition is `+`, base case is `ways[0]=1`, and you must clarify whether **coin order matters**.

- Counting **combinations** regardless of order: typically iterate **coins outer**, **sum increasing inner**.
- Counting **ordered sequences**: typically iterate **sum outer**, trying each **coin inner**.

For example, with denominations `{1,2}` and sum 3:

- Combinations: `{1,1,1}`, `{1,2}` ⇒ **2** ways.
- Sequences: `[1,1,1]`, `[1,2]`, `[2,1]` ⇒ **3** ways.

Two recurrences may look similar, yet **update order and the meaning of "way"** yield different answers.

## 7. Example 4 — 0/1 Knapsack vs. Unbounded Knapsack

**0/1 Problem:** there are `n` items; item `i` has `weight[i]>0`, `value[i]>=0`, capacity `W`. Each item may be picked **at most once**; pick a subset with total weight `<= W` maximizing total value.

An easily proven state:

`dp[i][c]` = maximum value considering only **the first `i` items** and capacity **at most `c`**.

**Base cases:**

`dp[0][c]=0` for all `0<=c<=W`; no items to pick. Since all weights are positive, `dp[i][0]=0`.

**Transition from the decision on item `i`:**

- **Skip item `i`:** `dp[i-1][c]`.
- **Take item `i`**, only if `weight[i]<=c`: `dp[i-1][c-weight[i]] + value[i]`.

Thus:

`dp[i][c] = max(dp[i-1][c], dp[i-1][c-weight[i]]+value[i])` if the item fits; otherwise `dp[i][c]=dp[i-1][c]`.

Both cases read from row `i-1` because item `i` **cannot be reused**.

### 7.1. Compressing 2D to 1D: Loop Direction Determines Semantics

Let `dp[c]` hold the optimal value after processing **items from previous passes** (in the 0/1 sense). When processing one item:

```text
for c = W down to weight[i]:
    dp[c] = max(dp[c], dp[c-weight[i]] + value[i])
```

**Iterating capacity DOWNWARD** preserves the invariant: when computing `dp[c]`, `dp[c-weight[i]]` at the smaller index **has not yet been updated by the current item `i`**, so item `i` appears at most once.

If reversed to iterate **UPWARD**:

```text
for c = weight[i] up to W:
    dp[c] = max(dp[c], dp[c-weight[i]] + value[i])
```

then `dp[c-weight[i]]` may already include the current item `i` added earlier in the same pass. We have switched to **unbounded knapsack**: each item type can be taken **multiple times**. This is a classic example where **formulas look identical while update dependencies differ**.

### 7.2. Java 17: Same Input, Different Loop Direction

Save as **KnapsackTransitionsDemo.java**:

```java
import java.util.Objects;

public class KnapsackTransitionsDemo {
    static void validate(int[] weight, int[] value, int capacity) {
        Objects.requireNonNull(weight, "weight");
        Objects.requireNonNull(value, "value");
        if (weight.length != value.length || capacity < 0) {
            throw new IllegalArgumentException("Invalid dimensions");
        }
        for (int i = 0; i < weight.length; i++) {
            if (weight[i] <= 0 || value[i] < 0) {
                throw new IllegalArgumentException("Invalid item");
            }
        }
    }

    static int best01(int[] weight, int[] value, int capacity) {
        validate(weight, value, capacity);
        int[] dp = new int[capacity + 1]; // Empty selection has value 0.

        for (int i = 0; i < weight.length; i++) {
            for (int c = capacity; c >= weight[i]; c--) {
                dp[c] = Math.max(
                    dp[c], dp[c - weight[i]] + value[i]);
            }
        }
        return dp[capacity];
    }

    static int bestUnbounded(int[] weight, int[] value,
                             int capacity) {
        validate(weight, value, capacity);
        int[] dp = new int[capacity + 1];

        for (int i = 0; i < weight.length; i++) {
            for (int c = weight[i]; c <= capacity; c++) {
                dp[c] = Math.max(
                    dp[c], dp[c - weight[i]] + value[i]);
            }
        }
        return dp[capacity];
    }

    public static void main(String[] args) {
        int[] weight = {2, 3};
        int[] value = {3, 4};

        System.out.println("0/1 capacity 4: "
                + best01(weight, value, 4));
        System.out.println("Unbounded capacity 4: "
                + bestUnbounded(weight, value, 4));
        System.out.println("0/1 capacity 0: "
                + best01(weight, value, 0));
    }
}
```

Run:

```bash
javac -encoding UTF-8 KnapsackTransitionsDemo.java
java KnapsackTransitionsDemo
```

Stdout:

```text
0/1 capacity 4: 4
Unbounded capacity 4: 6
0/1 capacity 0: 0
```

At capacity 4:

- **0/1:** we can take only weight-2 value-3 **or** weight-3 value-4; result is **4**.
- **Unbounded:** we can take **two copies** of weight-2, total weight 4 and value **6**.

**Analysis:** `n` items, `W+1` capacity levels, each pair having `O(1)` transitions in the machine-word model. Time `O(nW)`, space `O(W)`. If values can sum past `int` range, use `long` or a wider numeric type with bounds checking. For `capacity=Integer.MAX_VALUE`, allocating `capacity+1` also risks `int` overflow; production APIs should bound capacity by resources and index type.

**Correctness of 1D compression:** after processing `i` items, `dp[c]` equals the optimum using only the first `i` items under the stated constraint. When processing the next item with `c` decreasing, the take branch always reads the predecessor state **without the new item**; `max` covers both take and skip. The ascending loop for unbounded is valid because the add-item branch may continue adding copies of the same type.

### 7.3. "At Most W" Differs from "Exactly W"

In the example, `dp[c]` means **total weight `<= c`**, so initializing `dp[c]=0` is valid via empty selection. If the problem requires **total weight equal to `W`**, some capacities are unreachable and must use an infeasible state (`−INF` for maximization, checked before adding). Leaving the whole array at 0 for **exact `W`** creates fake solutions.

## 8. Example 5 — Longest Common Subsequence (LCS): Empty Prefix Base Case

**Problem:** given two strings `a`, `b`; find the **length of the longest common subsequence** (LCS). A subsequence may skip characters while **preserving relative order**, without needing contiguity.

**State:**

`dp[i][j]` = LCS length between the **first `i` characters** of `a` and the **first `j` characters** of `b`.

Note that `i` and `j` are **prefix lengths**, not character indices; the last characters of the prefixes are `a.charAt(i-1)` and `b.charAt(j-1)`.

**Base cases:** an empty prefix has no nonempty common subsequence:

`dp[0][j]=0` and `dp[i][0]=0`.

**Transition:**

- If the two last characters are **equal**, they can end an LCS:  
  `dp[i][j]=dp[i-1][j-1]+1`.
- If the two last characters **differ**, an LCS cannot simultaneously use both final characters; drop at least one side:  
  `dp[i][j]=max(dp[i-1][j], dp[i][j-1])`.

**Order:** `i` increases from 1, `j` increases from 1; all predecessor states in the row above, column to the left, or top-left diagonal have already been computed.

### 8.1. Java 17: Computing Length and Tracing One LCS

Save as **LcsDpDemo.java**:

```java
import java.util.Objects;

public class LcsDpDemo {
    static String oneLcs(String a, String b) {
        Objects.requireNonNull(a, "a");
        Objects.requireNonNull(b, "b");

        int n = a.length();
        int m = b.length();
        int[][] dp = new int[n + 1][m + 1];

        for (int i = 1; i <= n; i++) {
            for (int j = 1; j <= m; j++) {
                if (a.charAt(i - 1) == b.charAt(j - 1)) {
                    dp[i][j] = dp[i - 1][j - 1] + 1;
                } else {
                    dp[i][j] = Math.max(
                            dp[i - 1][j], dp[i][j - 1]);
                }
            }
        }

        // Traceback from (n,m) back to base states.
        StringBuilder reversed = new StringBuilder();
        int i = n, j = m;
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

    public static void main(String[] args) {
        String first = oneLcs("ABCBDAB", "BDCABA");
        System.out.println("LCS length: " + first.length());
        System.out.println("One LCS: " + first);
        System.out.println("Empty LCS: [" + oneLcs("", "XYZ") + "]");
    }
}
```

Run:

```bash
javac -encoding UTF-8 LcsDpDemo.java
java LcsDpDemo
```

Stdout:

```text
LCS length: 4
One LCS: BCBA
Empty LCS: []
```

In this example, there can be **multiple LCSs** of length 4. The tie-breaking rule `dp[i-1][j] >= dp[i][j-1]` moves up, producing one specific LCS (`BCBA`). Changing the tie-breaking policy can produce another sequence of the same optimal length.

**Why is traceback correct?** When the final characters match, moving diagonally adds 1 for a character belonging to the solution; when they differ, we move to a predecessor state holding the same optimal length. The collected character count equals `dp[n][m]` and appears in order once the backward string is reversed.

**Cost:** `O(nm)` comparisons/transitions and `O(nm)` memory cells; traceback takes at most `O(n+m)` steps. If only the **length** is needed without traceback, the table can be compressed to two rows of `O(min(n,m))` cells by putting the shorter dimension along columns. However, if an LCS must be reconstructed, predecessor information cannot simply be discarded while keeping the same traceback method.

**Text limitation:** `String.length()` and `charAt()` in Java operate on **UTF-16 code units**, which do not always correspond one-to-one to user-perceived Unicode characters. If LCS by **code point** or accented character cluster is required, convert and normalize representations appropriately.

### 8.2. Proving the LCS Transition

Argue by length pair `(i,j)`:

- When one prefix is empty, answer 0 is immediate.
- If `a[i-1]==b[j-1]`, there exists an LCS of the two prefixes using both matching final characters; appending that character to an optimal LCS of the two shorter prefixes gives optimal length, hence `dp[i-1][j-1]+1`.
- If they differ, a common subsequence cannot simultaneously end with two unequal final characters; at least one of the two final characters is omitted. Hence any solution belongs to one of the two subproblems `(i-1,j)` or `(i,j-1)`; taking `max` is both sufficient and never misses an optimal solution.

A proof **must not just say** "the code checks both branches so it's right"; it must link the branches to **all possible common subsequences**.

## 9. Example 6 — Edit Distance: Unequal Base Cases

**Problem:** transform string `source` into `target` using three operations, each costing 1:

- Insert a character.
- Delete a character.
- Replace one character with another.

Find the **minimum number of operations** (*Levenshtein edit distance*).

**State:**

`dp[i][j]` = minimum operations to transform the **first `i` characters** of `source` into the **first `j` characters** of `target`.

**Base cases:**

- `dp[0][j]=j`: from the empty string, **insert `j` characters**.
- `dp[i][0]=i`: to reach the empty string, **delete `i` characters**.
- `dp[0][0]=0`.

**Transition:**

If the final characters are equal, no edit is needed on the final character:

`dp[i][j]=dp[i-1][j-1]`.

If they differ:

`dp[i][j]=1+min(dp[i-1][j], dp[i][j-1], dp[i-1][j-1])`.

Corresponding to **deleting** the last character of `source`, **inserting** the last character of `target`, or **replacing** the last character.

### 9.1. Java 17: Edit Distance

Save as **EditDistanceDpDemo.java**:

```java
import java.util.Objects;

public class EditDistanceDpDemo {
    static int distance(String source, String target) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(target, "target");

        int n = source.length();
        int m = target.length();
        int[][] dp = new int[n + 1][m + 1];

        for (int i = 0; i <= n; i++) {
            dp[i][0] = i;
        }
        for (int j = 0; j <= m; j++) {
            dp[0][j] = j;
        }

        for (int i = 1; i <= n; i++) {
            for (int j = 1; j <= m; j++) {
                if (source.charAt(i - 1) == target.charAt(j - 1)) {
                    dp[i][j] = dp[i - 1][j - 1];
                } else {
                    dp[i][j] = 1 + Math.min(
                            dp[i - 1][j],
                            Math.min(dp[i][j - 1], dp[i - 1][j - 1]));
                }
            }
        }
        return dp[n][m];
    }

    public static void main(String[] args) {
        System.out.println("kitten -> sitting: "
                + distance("kitten", "sitting"));
        System.out.println("empty -> abc: " + distance("", "abc"));
        System.out.println("same -> same: "
                + distance("same", "same"));
    }
}
```

Run:

```bash
javac -encoding UTF-8 EditDistanceDpDemo.java
java EditDistanceDpDemo
```

Stdout:

```text
kitten -> sitting: 3
empty -> abc: 3
same -> same: 0
```

One edit sequence from `"kitten"` to `"sitting"` **replaces** `k→s`, **replaces** `e→i`, and **inserts** `g`: three operations. The DP table finds the minimum count without automatically storing the **operation sequence**; to reconstruct it, walk backward through the table checking which transition produced each value.

**Cost:** `O(nm)` time and `O(nm)` memory, where `n`/`m` are string lengths in `char` units. If only the edit count is needed, the table can be compressed to two rows `O(min(n,m))` by making the shorter string the column axis and saving the old diagonal value in a variable. Do not claim semantic distance for Vietnamese/Unicode graphemes without first defining the character unit.

### 9.2. Why Not Initialize the First Row to 0 Like LCS?

Both LCS and edit distance have `dp[i][j]` over **two string prefixes**, but their meanings differ:

- LCS with an empty prefix: common subsequence length is **0**.
- Edit distance from an empty prefix to a prefix of length `j`: must **insert `j` characters**.

Copying LCS base cases blindly into edit distance corrupts the first row and column, cascading errors throughout most of the table. **Table names and dimensions do not determine base cases; state semantics determine base cases.**

## 10. Top-Down vs. Bottom-Up: Same Formula, Different Evaluation

Once we have `dp[state]` and its transition, we have two styles.

### 10.1. Top-Down with Memoization

A function `solve(state)`:

1. If `state` is a base case, return the base value.
2. If `state` is already computed, return the cached value.
3. Compute predecessor states via recursive calls.
4. Combine according to the transition formula, store in cache, and return.

Pseudocode template:

```text
solve(s):
    if s is a base state:
        return base(s)
    if computed[s]:
        return memo[s]

    result = initial value matching the problem
    for p in valid predecessors of s:
        result = combine(result, solve(p), transition cost)

    computed[s] = true
    memo[s] = result
    return result
```

`computed` separates **uncomputed** from **computed with value 0 or negative**. If the dependency graph has a cycle, recursion can loop forever; standard DP requires dependencies to move toward smaller states or have a proven cycle-handling method.

**Pros:** computes **only states actually needed** for the answer. **Cons:** can consume deep stack space and throw `StackOverflowError` if dependency chains are too long; call/hash overhead must also be considered.

### 10.2. Bottom-Up with Tabulation

Instead of recursing, iterate over states in a **topological order of dependencies**:

```text
initialize all base cases
for s in an order where every p of s is already computed:
    dp[s] = combine(dp[p] of valid predecessors p)
return dp[target]
```

In coin change, `dp[x]` depends on `dp[x-c]` with `c>0`, so **increasing `x`** is valid. In a down/right grid, `(r,c)` depends on top/left, so top-to-bottom rows and left-to-right columns are valid. In LCS, `(i,j)` depends on smaller `i`/`j`, so two increasing loops are valid.

**Increasing `i` then `j` is not always right:** if a state depends on **larger values**, change the order or redefine the state. For example, interval DP `dp[l][r]` may require all **shorter intervals** first; the natural traversal is by **increasing interval length**, then start position.

### 10.3. State Count Alone Is Not the Final Complexity

If `S` states are computed and each examines at most `D` transitions, time is usually `O(S·D)` **before counting the cost of a single transition**. Space is `O(S)` when storing one value per state, plus traceback info and stack space if memoizing.

Examples:

- Coin change: `S≈A`, `D≈m` denominations ⇒ `O(A·m)`.
- LCS: `S≈nm`, `D≤3` ⇒ `O(nm)`.
- Subset DP: `S≈2^n`, each state tries `n` choices ⇒ `O(n·2^n)` even though bitmask code looks compact.
- Interval DP with `dp[l][r]` has `O(n²)` states; trying every split point gives `O(n)` transitions ⇒ typically `O(n³)`.

Separate **state count**, **transition count**, and **per-transition work**. Do not equate "a 2D table" with `O(n²)` if each cell runs an `O(n)` search loop.

## 11. Interval DP: Base Cases Are Empty or Single-Element Intervals

Consider **matrix-chain multiplication**: given `n` matrices `A1,...,An` where `Ai` has dimensions `p[i-1] × p[i]`. Choose parenthesization minimizing scalar multiplications **without** reordering matrices.

**State:**

`cost[l][r]` = minimum multiplications to compute `A_l × ... × A_r`, with `1<=l<=r<=n`.

**Base case:**

`cost[i][i]=0`: a single matrix requires no multiplication.

**Transition via last split point `k`:**

`cost[l][r] = min_{l<=k<r} (cost[l][k] + cost[k+1][r] + p[l-1]*p[k]*p[r])`.

Multiplying the left and right products takes scalar multiplications equal to the product of the three dimensions in the formula; both sub-intervals must already be computed optimally.

**Order:** iterate `length=2..n`, and for each length test all `l`, `r=l+length-1`, trying `k=l..r-1`. Base cases of length 1 are already set; all sub-intervals in the transition have **strictly shorter length** than the current interval.

**Example:** three matrices of dimensions `10×30`, `30×5`, `5×60`:

- `(A1×A2)×A3`: `10×30×5 + 10×5×60 = 1500+3000 = 4500`.
- `A1×(A2×A3)`: `30×5×60 + 10×30×60 = 9000+18000 = 27000`.

Thus `cost[1][3]=4500`. Always multiplying two matrices sharing a small dimension without evaluating sub-interval splits can miss the global optimum.

This section illustrates transitions and base cases, **not** a standalone Java program. For large dimensions, guard against overflow when multiplying three dimensions (use `long`/big numbers and appropriate checks).

**Cost:** `O(n²)` states and at most `O(n)` split points per state ⇒ `O(n³)` time, `O(n²)` space.

## 12. DP on a Directed Acyclic Graph (DAG)

In a **DAG**, path counts or optimal costs can be computed in **topological order** of vertices.

For example, with source vertex `s`, let:

`dist[v]` = shortest path length from `s` to `v`.

- **Base:** `dist[s]=0`; other vertices start at `INF`.
- **Transition/relaxation:** for edge `u→v` of weight `w`, if `dist[u]` is feasible, update `dist[v]=min(dist[v], dist[u]+w)`.
- **Order:** process `u` in topological order; every edge into `v` comes from a vertex appearing before `v`.

A graph with **negative edge weights** can still have shortest paths computed via topological DP if it is truly a **DAG**; with no cycles, infinite negative loops cannot occur. This differs from Dijkstra, where **nonnegative** edge weights are essential.

**Do not apply the single-pass formula as-is to cyclic graphs:** if the graph has no topological order, dependencies can cycle, requiring a different algorithm or extra state dimensions. DP works well when we can establish an **evaluation order for directed dependencies**.

To count paths in a DAG instead, replace `min` with addition, set `ways[s]=1`, and update along edges via `ways[v] += ways[u]`. Here again, base case **1** means "one empty path at the source," contrasting with base **0** for shortest-path cost.

## 13. Optimizing Memory Without Breaking Transitions

Three common patterns:

### 13.1. Only a Few Prior Values Are Needed

Stair climbing needs only `ways[i-1]` and `ways[i-2]`, so two variables suffice. No `ways[0..n]` array is needed if only the count at `n` is desired without traceback.

### 13.2. 2D Tables Depending on the Previous Row

LCS or edit distance can use **two rows** if only the final value is needed. When optimizing, however, you must save the **old diagonal value** (`dp[i-1][j-1]`) before it is overwritten. Replacing `int[][]` with `int[]` without adjusting order and temporary variables can break the formula.

### 13.3. 1D Arrays Requiring Forward or Backward Scans

0/1 knapsack: iterate **`c` downward** so each item is used at most once. Unbounded knapsack: iterate **`c` upward** to allow multiple copies. A "memory optimization" tweak can accidentally **change the problem being solved**, not just speed.

### 13.4. When Solution Reconstruction Is Needed

If only the optimal value is stored, direct reconstruction is sometimes impossible:

- Min coins: store `lastCoin[x]` or re-check denominations satisfying `dp[x]=dp[x-coin]+1`.
- LCS: keep the full table or use a specialized reconstruction algorithm; the example above walks backward through `dp`.
- Knapsack: store per-item decisions or retain enough table/state to determine which items were picked.
- Matrix chain: store `split[l][r]` to reconstruct parentheses.

**Output memory** also counts: if a solution contains `k` elements, building the output list itself requires `Ω(k)` storage even when the DP table is compressed.

## 14. Proving Correctness of a Transition Relation

Proofs typically use **induction over the state dependency order**.

General template:

1. **Base cases:** every initial state is directly initialized correctly from the definition.
2. **Inductive hypothesis:** all predecessor states have already been computed accurately.
3. **Exhaustiveness of cases:** every valid solution of the current state falls into **at least one** transition case.
4. **Validity of each transition:** combining a valid predecessor with the new decision produces **a valid solution** for the current state.
5. **Correct combiner:** `min` picks minimum cost, `max` picks maximum value, `sum` counts **disjoint** solution classes, and `OR` checks existence of at least one plan.
6. **Evaluation order:** predecessors never reference states that cannot yet be determined; all target states are computed after base cases.
7. **Conclusion:** the answer state is computed accurately per the definition.

### 14.1. Counting Ways Must Avoid Double-Counting

When summing counts across multiple branches, the cases must be **disjoint**, or duplicates must be removed. For stair climbing, "last step is 1" and "last step is 2" are disjoint. For grid paths, "last step from top" and "last step from left" are disjoint. If you split solutions by two properties that can hold **simultaneously**, `waysA+waysB` double-counts solutions.

### 14.2. Minimization Must Avoid Phantom Solutions

If `INF` represents "unreachable," a transition must check for a **feasible predecessor** before adding cost. Setting `dp[x]=0` for all `x` in min coins makes a candidate from an unreachable state have cost 1, falsely marking many sums as feasible.

### 14.3. Maximization Must Know Whether Skipping Everything Is Allowed

If knapsack allows choosing **nothing**, a base row of 0 represents valid solutions. If the problem requires **picking at least one item** or **exact weight `W`**, setting all states to 0 can give wrong answers. You must extend the state or use `−INF` for unreachable states.

### 14.4. Termination of Top-Down DP

Every recursive transition must move to **a state strictly smaller under a well-founded measure** (e.g., smaller sum `x`, shorter prefix length, smaller interval size). If `coin=0` in min coins, transition `dp[x]→dp[x]` forms a dependency cycle; hence the example enforces **positive** denominations. Checking this condition is part of the **termination proof**, not merely input validation.

## 15. Common Pitfalls in DP Design

### 15.1. Ambiguous "Exact" vs. "At Most" State Definitions

Is `dp[c]` optimal for **exactly `c`** weight or **at most `c`**? The two definitions have different base cases and infeasible states. Leaving this unstated easily leads to initializing every cell to 0 and producing invalid solutions.

### 15.2. Insufficient State Information

Consider a game where the current turn determines legal moves. Storing only `dp[position]` without `turn` merges two distinct situations. You must prove that merged states share **the same future and the same objective**.

### 15.3. Writing Transitions for Only One Choice

Min coins can use any last coin; trying only the largest is greedy, not DP over all choices. 0/1 knapsack must examine both **take and skip**. Omitting a case can miss the optimal solution.

### 15.4. Writing Transitions That Produce Invalid Solutions

Failing to check `coin<=x` accesses negative indices; failing to check `weight<=capacity` overfills the knapsack; omitting obstacle checks walks through walls. Always write transition preconditions **before** computing.

### 15.5. Wrong Base Values

- Setting `ways[0]=0` when counting ways can zero out all counts.
- Setting `dp[x>0]=0` in min coins creates phantom costs.
- Setting the first row/column of edit distance to 0 instead of `i`/`j` misprices empty strings.
- Setting all capacities to 0 in 0/1 exact capacity treats unreachable weights as valid solutions.

### 15.6. Reversing Loop Direction When Compressing DP

In 0/1 knapsack, iterating capacity upward lets an item be reused in the same pass. Loop direction **is part of the correctness proof**, not an arbitrary choice.

### 15.7. Reading Uncomputed States or Stale/Overwritten Data

When filling a 2D cell, ensure predecessor cells are ready. In 1D compression, distinguish values from the **previous row** from values in the **current row**. Syntactically valid loops can still violate dependencies.

### 15.8. Sentinel Colliding with Valid Answers

If `-1` denotes "uncomputed" when a valid optimum can equal `-1`, memoization recomputes or misreads values. Use a `computed` flag or a sentinel proven outside the value range.

### 15.9. Overflow and Adding to Infinity

Adding `1` to `Integer.MAX_VALUE` overflows to negative values. Counting ways in `int` can overflow negative. With `BigInteger`, values do not overflow, but computation and allocation costs grow. Choose numeric types matching problem bounds.

### 15.10. Neglecting Empty Cases

Empty strings, 0-row/0-column grids, `amount=0`, `capacity=0`, and empty item lists can all be valid inputs. Good base cases handle them explicitly; never let an `ArrayIndexOutOfBoundsException` decide the outcome.

### 15.11. Mixing Up Counting Ways with Optimization

A counting state uses `+`, while a minimization state uses `min`; when a problem asks for both (e.g., shortest path length and number of shortest paths), you may need **two values per state** and tie-handling logic.

### 15.12. Confusing Cyclic DP with Dependency Cycles

Top-down where `solve(x)` calls `solve(x)` before a valid value exists can recurse endlessly. Tabulation is valid only if an order exists where all predecessors are computed first. On cyclic graphs, you cannot arbitrarily assign a topological order or run a single pass.

### 15.13. Forgetting Solution Reconstruction Cost

Finding the optimal value `dp[target]` does not finish the task if the problem demands the chosen coins/items, subsequence, or path. You need a decision array or traceback strategy, plus output storage.

### 15.14. Comparing with Brute Force Without Proving

A set of random tests does not prove correctness on all inputs. Use brute force on small cases to **find counterexamples**, while general correctness requires proving choice coverage, base cases, and induction.

## 16. Testing by Semantics, Not Just Sample Numbers

| Problem | Input | Result | What to Verify |
|---|---|---|---|
| Stairs 1/2 | `n=0` | `1` | Empty move sequence |
| Stairs 1/2 | `n=5` | `8` | Sum of the two last-step cases |
| Grid | `[[0]]` | `1` | Start cell is also target |
| Grid | `[[1]]` | `0` | Start cell blocked |
| Grid | `3×3` grid, center blocked | `2` | Does not step through obstacle |
| Min coins | `{1,3,4}`, `6` | `2` | Does not fall back to greedy |
| Min coins | `{4,6}`, `7` | Unreachable, `-1` | Sentinel |
| Min coins | `{4,6}`, `0` | `0` | Empty sum |
| 0/1 knapsack | `W=4`, items `(2,3)`, `(3,4)` | `4` | Each item at most once |
| Unbounded knapsack | Same input | `6` | Can take two copies of weight-2 item |
| LCS | `"ABCBDAB"`, `"BDCABA"` | Length `4` | Multiple co-optimal solutions |
| LCS | `""`, `"XYZ"` | `0` | Empty prefix |
| Edit distance | `"kitten"`, `"sitting"` | `3` | All three operation types |
| Edit distance | `""`, `"abc"` | `3` | Base row/col `i`/`j` |

### 16.1. Using an Oracle on Small Data

- Coin change: for small `amount`, enumerate combinations or run BFS over sums to verify minimum coins.
- 0/1 knapsack: for small `n` (`n<=20` for illustration), enumerate all `2^n` subsets, filter by capacity, and compare maximum value.
- Stairs: enumerate sequences of 1s and 2s summing to `n` for small `n`.
- LCS: enumerate subsequences of one short string and test if each is a subsequence of the other, taking max length.
- Grid paths: DFS path count on small grids moving down/right only.

Oracles are valuable because they are **independent** of the DP implementation; if the oracle shares the same buggy formula, matching results prove nothing. Edge cases and infeasible inputs must still be checked explicitly.

### 16.2. Tracing the Table Step by Step

When output is wrong, print or trace the table on **a very small input** (e.g., `amount=6`, `2×3` grid, two length-3 strings). Ask sequentially:

1. Are the base values right?
2. Which state-definition sentence corresponds to each cell?
3. Do predecessors have valid indices and were they already computed?
4. Is the combiner right for min/max/counting/existence?
5. Is "unreachable" confused with `0` or "uncomputed"?
6. Is an item/coin accidentally reused because of loop direction?

Inspecting a small table usually catches bugs faster than timing benchmarks.

## 17. Practice Exercises with Answers

### Exercise 1 — Base Case for Counting Ways

In climbing `n` stairs with steps 1 or 2, someone writes `ways[0]=0`, `ways[1]=1`. Identify the error and compute the correct `ways[2]`.

**Answer:** `ways[0]` must be `1`, representing the empty move sequence. Then `ways[2]=ways[1]+ways[0]=1+1=2`: `[1,1]` and `[2]`.

### Exercise 2 — Min Coins and Unreachable States

Given coins `{4,6}` and target `7`. If `dp[x]=0` is set for all `x` before running, why is that wrong?

**Answer:** A 0 at `x>0` is interpreted as making sum `x` with 0 coins; `dp[x-coin]+1` then builds "solutions" from unreachable sums. We must initialize `dp[x>0]=INF`, `dp[0]=0`, and never add from an `INF` predecessor.

### Exercise 3 — At Most `W` vs. Exactly `W`

Given one item of weight 3, value 10, capacity `W=2`. If maximizing with total weight **at most 2**, what is the answer? If requiring **exact total weight 2**, what is the answer?

**Answer:** At most 2 ⇒ empty selection, value `0`. Exact 2 ⇒ **no solution**, requiring an infeasible sentinel/state rather than returning 0.

### Exercise 4 — Knapsack Compression Direction

Given one item of weight 2, value 3, capacity 4. What optimum does iterating `c` **upward** in a single `dp[c]` array yield?

**Answer:** It yields `6` because two copies are taken (unbounded). For 0/1, `c` must iterate **downward**, yielding `3`.

### Exercise 5 — Changing the Combiner in a Grid

An obstacle-free grid allows moving only right/down. If each cell has a cost and we want the **minimum total-cost path**, how should the counting transition be changed?

**Answer:** Change **summing ways** to **minimum cost**:

`cost[r][c] = cellCost[r][c] + min(cost[r-1][c], cost[r][c-1])`

over valid predecessors. Base case `cost[0][0]=cellCost[0][0]`, out-of-grid and unreachable cells treated as `INF`; check `INF` before adding. The formula must be adjusted if obstacles exist.

### Exercise 6 — Different Base Cases for the Same 2D Table Dimensions

Given two strings `a,b`, why is `LCS[0][j]=0` whereas `EditDistance[0][j]=j`?

**Answer:** The LCS of an empty prefix with any string is the empty sequence of length 0; edit distance must insert `j` characters to turn empty into a length-`j` target prefix. Different meanings → different base cases.

### Exercise 7 — Potentially Negative Answers

A profit-maximization DP can produce `-1` at a valid state. Should `memo[state]=-1` be used to indicate uncomputed?

**Answer:** Unsafe, because `-1` can be a computed valid answer. Use a separate `computed[state]` flag, `null` in a boxed array, or a sentinel proven outside the valid range.

### Exercise 8 — Computing Cost of a Table

A DP has `O(n²)` interval states `(l,r)` and each state tries up to `O(n)` split points. What are total time and space if each split check takes `O(1)`?

**Answer:** Time `O(n³)`, space `O(n²)` to store states, plus traceback storage if split points are saved.

### Exercise 9 — Avoiding Dependency Cycles

In coin change, if coin `0` were allowed, what is suspicious about `dp[x]=min(dp[x],dp[x-0]+1)` in top-down DP?

**Answer:** `dp[x]` references **itself**, breaking evaluation order if recursion has not yet marked it computed. Standard coin change requires **positive** denominations; a 0 coin also never helps minimize coin count, so validation should reject it.

### Exercise 10 — Reconstructing a Solution

A min-coins table only stores `dp[amount]=2`. Is the value 2 enough to determine which two coins were chosen?

**Answer:** No. You need a decision array `lastCoin[]` or to trace backward along transitions satisfying `dp[x]=dp[x-c]+1`. Multiple optimal combinations may exist; a tie-breaker is needed for a deterministic solution.

## 18. Checklist Before Submitting a DP Solution

1. **Are objective and constraints fully stated?** Count/reachability/min/max; empty pick allowed, exact sum, single-use or unlimited items?
2. **Is the sentence defining `dp[...]` clear?** Do you know exactly which input prefix, capacity, sum, index, or turn a state represents?
3. **Is the state sufficient?** Do two situations merged into one state genuinely share the same future choices?
4. **Are all transitions valid?** No negative indexing, exceeding capacity, passing obstacles, reusing items illegally, or skipping unreachable-predecessor checks.
5. **Are all solutions covered?** Do take/skip, last coin, last step, last character, or split branches cover every possibility?
6. **Does the combiner match?** `min`, `max`, `+`, `OR`, and handling of potential double-counting?
7. **What do base cases mean?** Empty path is one way; empty cost is 0; empty prefix LCS is 0; edit distance first row/col is length.
8. **Are unreachable and uncomputed states distinguished?** `INF`/`−INF`, `computed` flag, `null`, avoiding overflow on addition.
9. **Is dependency order valid?** Top-down moves toward base cases; bottom-up computes predecessors first; interval DP usually goes by length.
10. **Does memory compression preserve transition meaning?** Especially backward loops for 0/1 and forward loops for unbounded.
11. **Where is the final answer?** `dp[n]`, `dp[n][m]`, `dp[n][W]`, or a max/min across a row?
12. **Is traceback required?** Store choices and account for output reconstruction cost when needed.
13. **Is complexity fully analyzed?** State count × transitions per state × transition cost, space, stack, big integers, and resource limits.
14. **Were edge cases and counterexamples tested?** Empty input, single element, unreachable, duplicates, negative values if allowed, multiple optima, and 0/1 vs. unbounded mistakes.
15. **Is there an inductive proof over dependencies?** Base cases right, transitions valid, no missing solutions, right combiner, and right evaluation order.

**Key takeaway:** To write accurate DP, start from **state semantics**, analyze the **last/first decision** to derive transitions, and set **base cases matching the problem**. Base values `0`, `1`, or `INF` are not syntactic tricks; each represents a distinct mathematical statement. Finally, evaluate in a valid dependency order and preserve problem meaning when optimizing memory.
