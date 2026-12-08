# Top-Down Memoization

**Top-down dynamic programming with memoization** starts with a **recursive function that directly models the problem**, then caches the result of each **subproblem state** so subsequent calls retrieve it immediately instead of recomputing the entire recursion tree. This is a way to turn **recursion with overlapping subproblems** into an efficient solution while keeping the intuitive reasoning "to solve a big problem, ask smaller ones."

The hardest part is not the syntax for creating a `memo[]` array, but determining **which state suffices to describe a subproblem**, **when a state is genuinely computed**, **the base cases**, **dependency order**, and **total cost**. Storing the wrong key or confusing a valid answer `0` with an "uncomputed" cell can make the answer wrong even if the program runs fast.

This lesson belongs to the **Dynamic Programming** topic and walks from the conceptual model to correctness proofs, complexity analysis, Fibonacci, minimum coins, 0/1 knapsack, and a self-verifying Java 17+ program.

## 1. When Does Naive Recursion Repeat the Same Work?

Consider the Fibonacci sequence:

```text
F(0) = 0
F(1) = 1
F(n) = F(n-1) + F(n-2) when n >= 2
```

A naive recursive function:

```java
// Illustrative snippet, not a standalone program.
static long fibSlow(int n) {
    if (n <= 1) return n;
    return fibSlow(n - 1) + fibSlow(n - 2);
}
```

When calling `F(5)`, the call tree branches as:

```text
F(5)
├── F(4)
│   ├── F(3)
│   │   ├── F(2)
│   │   │   ├── F(1)
│   │   │   └── F(0)
│   │   └── F(1)
│   └── F(2)
│       ├── F(1)
│       └── F(0)
└── F(3)
    ├── F(2)
    │   ├── F(1)
    │   └── F(0)
    └── F(1)
```

State `F(3)` appears multiple times, and so does `F(2)`. Whenever naive recursion encounters the same `n` again, it expands the entire computation subtree anew. Total calls grow **exponentially**, commonly written `Θ(φ^n)` with `φ=(1+√5)/2`, even though there are only `n+1` distinct states `F(0),...,F(n)`.

**Memoization** changes execution:

- First time encountering `F(k)`: compute via the recursive formula and **store** the answer.
- Subsequent times encountering `F(k)`: **return the stored value** in `O(1)` array lookup time.
- Since each `k` is actually computed only once using at most two substates, total time becomes **`Θ(n)`** assuming constant-time arithmetic and `n` within numeric type bounds.

For `F(5)`, only six states `0..5` actually need solving. Recursion still exists, but duplicate branches **are not expanded again**. Memoization does not "eliminate recursion"; it **eliminates duplicate work**.

## 2. Top-Down Memoization Pattern: STATE → BASE → CACHE → TRANSITION → STORE

A memoized function follows this structure:

```text
solve(state):
    if state is a base case:
        return baseAnswer

    if state already has a result in cache:
        return cache[state]

    answer = combine(solve(childState1), solve(childState2), ...)
    cache[state] = answer
    mark state as completed
    return answer
```

Key components to understand:

1. **`state`:** the minimal set of parameters completely determining the subproblem's answer. For Fibonacci, it is `n`. For item-selection problems, both **item index** and **remaining capacity** are typically needed.
2. **`base case`:** cases with direct answers that spawn no subproblems, such as `F(0)=0`, `F(1)=1`.
3. **`cache`:** storage mapping states to answers. Can be a 1D array, 2D array, or `HashMap` with a composite key.
4. **`visited / computed / done`:** marker indicating a state **has finished computing**, distinct from the answer value itself.
5. **`transition`:** formula combining subproblem answers, e.g., `F(n−1)+F(n−2)`.
6. **`return`:** every call on the same state must return the same answer as long as input data and rules remain fixed.

### Why Must "Uncomputed" Be Distinguished from Valid Answers?

The snippet below is **wrong** if `0` can be a valid result:

```java
// WRONG when 0 is a meaningful result.
if (memo[state] != 0) {
    return memo[state];
}
```

For example, Fibonacci has `F(0)=0`; path-counting can return `0`; optimization can return `0` or a negative number. Treating `0` as uncomputed forces recomputation of those states, potentially losing memoization's speedup. Similarly, using `−1` for "uncomputed" fails if `−1` is a **valid answer** or an "impossible" code.

A clear approach with Java primitive arrays:

```java
long[] memo = new long[n + 1];
boolean[] computed = new boolean[n + 1];

if (computed[state]) {
    return memo[state];
}
// ... compute answer ...
memo[state] = answer;
computed[state] = true;
return answer;
```

These are illustrative lines; `state` and `answer` depend on the specific problem. One can also use `Long[]` with `null` for uncomputed, or a sentinel proven **outside the answer domain**, though `boolean[]` is usually clearest when valid data can include `0`, `−1`, or other values.

**Mark `computed=true` only after obtaining the complete answer.** If cyclic dependencies exist between states and you mark a state done too early, a re-entrant call could read an uncomputed default value. Cyclic state systems require detecting "currently visiting" states or switching to an algorithm suited for cyclic graphs; the simple recursive DP pattern assumes decreasing, acyclic dependencies.

## 3. Designing the Right State: Store Enough Variables, No Redundant Data

The decisive step for a memoization solution is asking:

> "Once which variables are fixed does the subproblem result no longer depend on the prior path history?"

Examples:

| Problem | Sufficient State | Why Exactly These Variables? |
| --- | --- | --- |
| Fibonacci | `n` | `F(n)` depends solely on index `n` |
| Total ways up stairs, 1 or 2 steps per move | `remainingSteps` | Ways to finish depend only on steps remaining (fixed rules) |
| Minimum coins to make a sum, unlimited per coin | `remainingAmount` | Remaining target determines the answer; coin set is fixed |
| 0/1 knapsack, iterating over items | `(index, capacityLeft)` | Must know **which items remain eligible** and remaining capacity |
| Grid paths moving only right/down | `(row,column)` | Future state depends on current position for a fixed grid |
| Matching two strings via LCS | `(i,j)` | Must know current position in **both strings** |
| DP with a one-time coupon used/unused condition | `(position, usedCoupon)` | Two paths reaching the same position may retain different options |

Dropping a variable that actually affects the solution **merges two distinct states into one cache slot**, yielding wrong answers. In 0/1 knapsack, having remaining capacity `5` after considering up to the first item versus the third item are **different** subproblems.

Conversely, putting into the key a variable that does not affect future outcomes—such as the entire list of chosen items when only `(i,capacityLeft)` is needed—prevents essentially identical states from being reused, causing cache bloat.

### Cache Keys and Fixed Data

In the "minimum coins" solver, `solve(6)` with denominations `[1,3,4]` is `2`, whereas with `[4,5]` it is **unsolvable**. Hence caching by `remaining` suffices **only while the denomination set stays fixed over that cache's lifetime**. If denominations or rules change, create a new cache or include the relevant configuration in the key.

Likewise, if a DP table is built from a mutable array, the cache becomes **stale** if that array changes. A simple API safeguard is defensively copying configuration inputs or never sharing a cache across different data versions.

## 4. Example One: Fibonacci with a Computed Array

Formula:

```text
F(n) = 0                  if n = 0
F(n) = 1                  if n = 1
F(n) = F(n-1) + F(n-2)    if n >= 2
```

For `F(5)`, a top-down trace proceeds:

```text
F(5) -> F(4) -> F(3) -> F(2) -> F(1) = 1
                               -> F(0) = 0
                         F(2) = 1, cached
                 -> F(1) = 1
             F(3) = 2, cached
       -> F(2) = 1, read from memo
       F(4) = 3, cached
-> F(3) = 2, read from memo
F(5) = 5, cached
```

**Cache invariant:** Whenever `computed[k]==true`, `memo[k]` equals the exact mathematical value of `F(k)`. Initially no state is marked; base values are directly right; non-base states are marked only after both children are computed accurately. Induction on `k` shows every cached value is correct.

**Complexity:**

- `n+1` states `0..n` and at most two transitions per state: **`O(n)` time** assuming `O(1)` fixed-width addition.
- Two arrays `memo` and `computed` take **`O(n)` space**.
- Maximum call stack depth reaches **`O(n)`** along the chain `F(n),F(n−1),...,F(0)`.
- Java's `long` accurately represents nonnegative Fibonacci numbers up to **`F(92)=7540113804746346429`**; `F(93)` exceeds `Long.MAX_VALUE`. Exact values for `n>92` require `BigInteger` and multi-bit arithmetic cost analysis rather than continuing to add `long` with overflow.

The full Java program in Section 9 restricts `0≤n≤92` and counts actual state computations. It does **not** use `0` as a sentinel.

## 5. Example Two: Minimum Coins — Unsolvable States and Valid Zero

Given **positive integer** denominations `coins=[c_1,...,c_m]`, each usable **unlimited times**, find the fewest coins summing to `A≥0`. Define `dp(t)` as the minimum number of coins for sum `t`, or `INF` if impossible.

Formula:

```text
dp(0) = 0

dp(t) = min_{c in coins, c <= t} (1 + dp(t-c)),  t > 0

If no valid c exists or all dp(t-c) are INF:
dp(t) = INF.
```

Every state `t>0` calls only `t−c<t` because `c>0`, so the dependency graph is **acyclic**. Choosing a first coin `c` reduces the remaining sum from `t` to `t−c`. In any optimal plan with at least one coin, removing the first coin leaves an optimal solution for `t−c`; otherwise, substituting a better sub-solution would yield a contradiction. Thus `min` is correct.

Example `coins=[1,3,4]`, `A=6`:

- Greedily picking the largest coin picks `4+1+1`, **3** coins.
- DP considers `3+3`, only **2** coins, which is optimal.
- `dp(0)=0` is a **valid answer**, not "uncomputed."
- With `coins=[4,6]` and `A=7`, sum 7 cannot be formed. The API can return **`−1`** so callers distinguish it from sum 0 returning 0; internally, the algorithm uses an `INF` sentinel and converts on return.

### Why Must Impossible Cases Also Be Cached?

An unsolvable state `t` can be reached by many branches. Caching only when a solution is found causes branches to **re-explore all failing paths repeatedly**. Memoization should store the **unsolvable** result (sentinel `INF`) alongside `computed[t]` indicating the state has been fully checked.

Avoid computing `1 + INF` if `INF` is `Integer.MAX_VALUE`, as integer overflow can occur. The Java code below uses `long INF=Long.MAX_VALUE/4` and adds 1 only when the child value is finite.

**Complexity:** With target `A` and `m` coin types, there are at most `A` non-base states (`1..A`). Each tries at most `m` coins, giving **`O(A·m)` time**, **`O(A+m)` space for memo, done flags, and coin copy**, plus call stack depth up to `O(A/c_min)`, bounded by `O(A)`. Because this cost depends on the **numeric value `A`** rather than `A`'s binary bit length, for huge `A` this DP is **pseudo-polynomial**.

If `A=0`, return `0` immediately. If a denomination is zero or negative, `dp(t−c)` might not decrease: code **must reject** non-positive coins before recursing.

## 6. Example Three: 0/1 Knapsack — A Two-Dimensional State

Given `n` items where item `i` has weight `w[i]≥0` and value `v[i]≥0`; each item may be chosen **at most once**. Remaining capacity is `c≥0`. Define:

```text
K(i,c) = maximum value using only items
         with indices i..n-1 and capacity c.
```

Formula:

```text
K(n,c) = 0, for all c >= 0

K(i,c) = max(
    K(i+1,c),                         // skip item i
    v[i] + K(i+1,c-w[i])              // take item i, only if w[i] <= c
)
```

**Why not cache only by `c`?** With remaining capacity `c=5`, if `i=0` all items remain available; if `i=n−1` only one item remains. Two states with the same `c` have different optimal values. The cache key must include **`(i,c)`** in this formulation.

**Why call `K(i+1,...)` in both branches?** Once item `i` is decided, it **cannot be revisited**; this is 0/1 knapsack. If the take branch called `K(i,c−w[i])`, an item could be used multiple times, turning into unbounded knapsack or looping forever when `w[i]=0`.

Example:

```text
weights = [2, 3, 4]
values  = [4, 5, 7]
capacity = 5
```

Take items of weight `2` and `3`, total weight `5`, total value `9`. That is best; the weight-`4` item has value `7`, which is worse. With `capacity=6`, taking `2+4` achieves value `11`.

### Edge Case: Zero-Weight Items

If `w[i]=0` and `v[i]>0` are allowed, **do not mechanically add a base case `c==0`**: a zero-weight item can still be taken when zero capacity remains.

For example, items `(weight,value)=(0,3)` and `(2,4)` with `capacity=0`: the right answer is `3` by picking the first item at zero weight. The sample code uses only **`i==n`** as the base case; in both branches index `i` increases, so recursion terminates even with zero-weight items.

**Complexity:** There are at most `n·(W+1)` non-base states `(i,c)` with `0≤c≤W`; each state performs at most two transitions, yielding **`O(nW)` time**, **`O(nW)` memory for memo/visited arrays**, plus **`O(n)` call stack** and input storage. Even when top-down only **computes** reachable states, dense 2D arrays still **allocate the full `n(W+1)` space**. If reachable states are very sparse or `W` is huge, consider `HashMap<State,Result>` or a different approach instead of dense arrays.

## 7. Proving Top-Down Memoization Correct

A top-down memoized algorithm is typically proven in two layers:

**Layer 1 — Correctness of the state recurrence.**

- **Base:** base-case answers are accurately defined.
- **Transition:** assuming subproblem answers are accurate, the combination formula returns the exact answer of the parent state.
- **Progress:** every subproblem is strictly "smaller" under a decreasing measure—for example `n` decreasing in Fibonacci, remaining sum `t` decreasing in coin change, `i` increasing toward `n` in 0/1 knapsack.

**Layer 2 — Caching preserves the mathematical result.**

- Invariant: whenever `computed[state]` is true, `memo[state]` equals that state's true mathematical answer.
- Call when already computed: returning the cache reuses the exact answer.
- Call when uncomputed: recursively solves children; by the inductive hypothesis they are right; the transition computes the right answer; only then is it stored and marked.
- Because there are finitely many states and every transition moves along an acyclic dependency relation, the algorithm terminates.

Memoization **does not fix a wrong formula**—it merely replaces recomputation with reading a known answer. If the recursive formula itself is wrong, memoization just returns the wrong answer faster.

### Note on Cyclic State Graphs

Not every recursive function is a DAG DP. If `A` depends on `B` and `B` depends back on `A`, setting `computed` only after finishing still recurses infinitely. When a problem creates a cyclic state graph, you may need:

- Three colors **UNVISITED / VISITING / DONE** to detect cycles;
- Shortest-path algorithms, strongly connected components, fixed-point iteration, or another appropriate technique;
- An explicit proof of a strictly decreasing direction (topological order, steps remaining, items remaining...) before using plain recursive memoization.

Never mark **VISITING** as **DONE** and return a "provisional answer" without a mathematical proof of correctness.

## 8. When Top-Down Shines vs. When Bottom-Up Is Better

**Top-down:** Starts at the target state and expands only substates actually needed for it. Suits problems where recursion is natural to write, reachable states are sparse, or many branches are skipped.

**Bottom-up (tabulation):** Determines an order of states where substates are computed beforehand, usually using loops. Advantages include avoiding the call stack and easily optimizing memory by row/column or prior layers.

| Criterion | Top-Down + Memo | Bottom-Up |
| --- | --- | --- |
| Mindset | State the target question, split recursively | Order table filling from base cases upward |
| States **computed** | Only states reachable from the root query | Typically fills the entire scheduled domain |
| Cache storage | Dense array or sparse `HashMap` | Table or a few state rows |
| Call stack | Yes, depth equals dependency chain | Typically none |
| Avoiding recomputation | Caches computed results | Each table cell filled once per schedule |
| Risks | `StackOverflowError`, wrong cache key, cycles | Wrong loop order, overwriting needed values |
| When `n`, `A`, or `W` is huge | Must watch stack depth and RAM | Must watch RAM and number of cells filled |

**Do not claim "top-down only uses `O(reachable)` memory" if your implementation allocates `memo[n][W+1]`.** A dense-array implementation still uses `Θ(nW)` space even if few cells are marked. A sparse `HashMap` avoids unused cells, at the cost of hashing/boxing overhead and larger objects.

For Fibonacci when only the final result is needed: bottom-up with two variables `prev` and `curr` achieves **`O(1)` auxiliary space**, whereas top-down uses `O(n)` memo and call stack. If many `F(k)` queries arrive later, retaining the memo table has clear reuse value.

### When Memoization Gives No Benefit

If the recursion tree **never has two calls visiting the same state**, caching only adds overhead. When every state is solved once anyway, runtime is already proportional to visited states; memoization does not improve the asymptotic time bound. Use memoization when **overlapping subproblems** exist, when serving multiple queries over the same input, or when eliminating recomputation outweighs lookup/storage cost.

## 9. Java 17+ — Standalone Program with Three Memoized Problems

The program below implements:

- `FibMemo` with `long[] values` and `boolean[] done`; tracks **function entries** and **actually computed states**.
- `CoinMemo` with 1D state `remaining` and a non-colliding `INF` sentinel; returns `−1` when impossible.
- `KnapsackMemo` with 2D state `(i,capacityLeft)`; permits zero-weight items and uses `long` for total value.
- `verifySmallCases()` cross-checking against iterative Fibonacci, bottom-up coin change, and brute-force knapsack on small cases.
- Constructors defensively **clone configuration arrays** so external mutations to coins or items cannot corrupt an active object's cache.

### Complete Source Code

Save as **`TopDownMemoDemo.java`**:

```java
import java.util.Arrays;
import java.util.Objects;

public class TopDownMemoDemo {
    static final class FibMemo {
        private final long[] value;
        private final boolean[] done;
        int calls;
        int states;

        FibMemo(int maxN) {
            if (maxN < 0 || maxN > 92) {
                throw new IllegalArgumentException("Fibonacci n must be 0..92");
            }
            value = new long[maxN + 1];
            done = new boolean[maxN + 1];
        }

        long get(int n) {
            if (n < 0 || n >= value.length) {
                throw new IllegalArgumentException("n outside memo domain");
            }
            calls++;
            if (done[n]) {
                return value[n];
            }

            long answer = (n <= 1) ? n : get(n - 1) + get(n - 2);
            value[n] = answer;
            done[n] = true;
            states++;
            return answer;
        }
    }

    static final class CoinMemo {
        // Cannot collide with minimum coin count for int amount.
        private static final long INF = Long.MAX_VALUE / 4;
        private final int[] coins;
        private final long[] memo;
        private final boolean[] done;
        private final int amount;
        int states;

        CoinMemo(int[] denominations, int amount) {
            Objects.requireNonNull(denominations, "denominations");
            if (amount < 0 || amount == Integer.MAX_VALUE) {
                throw new IllegalArgumentException("invalid amount");
            }
            for (int c : denominations) {
                if (c <= 0) {
                    throw new IllegalArgumentException(
                        "coin must be positive");
                }
            }
            this.coins = denominations.clone();
            this.amount = amount;
            this.memo = new long[amount + 1];
            this.done = new boolean[amount + 1];
        }

        private long solve(int remaining) {
            if (remaining == 0) {
                return 0L;
            }
            if (done[remaining]) {
                return memo[remaining];
            }

            long best = INF;
            for (int coin : coins) {
                if (coin <= remaining) {
                    long sub = solve(remaining - coin);
                    if (sub != INF) {
                        best = Math.min(best, 1L + sub);
                    }
                }
            }

            memo[remaining] = best;  // Including impossible states.
            done[remaining] = true;
            states++;
            return best;
        }

        int minCoins() {
            long answer = solve(amount);
            return answer == INF ? -1 : (int) answer;
        }
    }

    static final class KnapsackMemo {
        private final int[] weights;
        private final int[] values;
        private final long[][] memo;
        private final boolean[][] done;
        private final int capacity;
        int states;

        KnapsackMemo(int[] weights, int[] values, int capacity) {
            Objects.requireNonNull(weights, "weights");
            Objects.requireNonNull(values, "values");
            if (weights.length != values.length) {
                throw new IllegalArgumentException("lengths differ");
            }
            if (capacity < 0 || capacity == Integer.MAX_VALUE) {
                throw new IllegalArgumentException("invalid capacity");
            }
            for (int w : weights) {
                if (w < 0) {
                    throw new IllegalArgumentException("negative weight");
                }
            }
            for (int v : values) {
                if (v < 0) {
                    throw new IllegalArgumentException("negative value");
                }
            }

            this.weights = weights.clone();
            this.values = values.clone();
            this.capacity = capacity;
            this.memo = new long[weights.length][capacity + 1];
            this.done = new boolean[weights.length][capacity + 1];
        }

        private long solve(int i, int remain) {
            if (i == weights.length) {
                return 0L;
            }
            if (done[i][remain]) {
                return memo[i][remain];
            }

            long best = solve(i + 1, remain); // Skip item i.
            if (weights[i] <= remain) {
                long take = (long) values[i]
                        + solve(i + 1, remain - weights[i]);
                best = Math.max(best, take);
            }

            memo[i][remain] = best;
            done[i][remain] = true;
            states++;
            return best;
        }

        long maxValue() {
            return solve(0, capacity);
        }
    }

    record Verification(int fib, int coin, int knapsack) {}

    // Bottom-up Fibonacci oracle, independent of recursive memo.
    static long fibIterative(int n) {
        if (n <= 1) {
            return n;
        }
        long previous = 0, current = 1;
        for (int i = 2; i <= n; i++) {
            long next = previous + current;
            previous = current;
            current = next;
        }
        return current;
    }

    // Bottom-up coin change oracle; positive coins only.
    static int coinBottomUp(int[] coins, int amount) {
        final int INF = Integer.MAX_VALUE;
        int[] dp = new int[amount + 1];
        Arrays.fill(dp, INF);
        dp[0] = 0;

        for (int t = 1; t <= amount; t++) {
            for (int coin : coins) {
                if (coin <= t && dp[t - coin] != INF) {
                    dp[t] = Math.min(dp[t], dp[t - coin] + 1);
                }
            }
        }
        return dp[amount] == INF ? -1 : dp[amount];
    }

    // Brute-force oracle enumerating all subsets for small n.
    static long knapsackBrute(int[] weights, int[] values, int cap) {
        long best = 0L;
        int n = weights.length;
        for (int mask = 0; mask < (1 << n); mask++) {
            long totalWeight = 0L;
            long totalValue = 0L;
            for (int i = 0; i < n; i++) {
                if ((mask & (1 << i)) != 0) {
                    totalWeight += weights[i];
                    totalValue += values[i];
                }
            }
            if (totalWeight <= cap) {
                best = Math.max(best, totalValue);
            }
        }
        return best;
    }

    static Verification verifySmallCases() {
        int fibCases = 0;
        for (int n = 0; n <= 35; n++) {
            if (new FibMemo(n).get(n) != fibIterative(n)) {
                throw new AssertionError("Fibonacci mismatch");
            }
            fibCases++;
        }

        int coinCases = 0;
        int[][] sets = {
            {1, 3, 4}, {2, 5}, {4, 6}, {1}, {3}
        };
        for (int[] coins : sets) {
            for (int target = 0; target <= 25; target++) {
                int actual = new CoinMemo(coins, target).minCoins();
                if (actual != coinBottomUp(coins, target)) {
                    throw new AssertionError("Coin mismatch");
                }
                coinCases++;
            }
        }

        int knapsackCases = 0;
        int variants = 1;
        for (int n = 0; n <= 4; n++) {
            for (int encoded = 0; encoded < variants; encoded++) {
                int[] weights = new int[n];
                int[] values = new int[n];
                int code = encoded;
                for (int i = 0; i < n; i++) {
                    weights[i] = code % 3 + 1;
                    code /= 3;
                    values[i] = i % 3 + 1;
                }

                for (int capacity = 0; capacity <= 10; capacity++) {
                    long actual =
                        new KnapsackMemo(weights, values, capacity)
                            .maxValue();
                    long expected =
                        knapsackBrute(weights, values, capacity);
                    if (actual != expected) {
                        throw new AssertionError("Knapsack mismatch");
                    }
                    knapsackCases++;
                }
            }
            variants *= 3;
        }
        return new Verification(fibCases, coinCases, knapsackCases);
    }

    public static void main(String[] args) {
        FibMemo f = new FibMemo(10);
        System.out.println(
            "Fib(10): " + f.get(10)
            + " | calls=" + f.calls
            + " | states=" + f.states);
        System.out.println("Fib(0): " + new FibMemo(0).get(0));
        System.out.println("Fib(92): " + new FibMemo(92).get(92));

        CoinMemo coins = new CoinMemo(new int[]{1, 3, 4}, 6);
        System.out.println(
            "Coins [1,3,4] -> 6: " + coins.minCoins()
            + " | computed=" + coins.states);
        System.out.println(
            "Coins [4,6] -> 7: "
            + new CoinMemo(new int[]{4, 6}, 7).minCoins());
        System.out.println(
            "Coins [4,6] -> 0: "
            + new CoinMemo(new int[]{4, 6}, 0).minCoins());

        KnapsackMemo bag =
            new KnapsackMemo(
                new int[]{2, 3, 4},
                new int[]{4, 5, 7}, 5);
        System.out.println("Knapsack cap=5: " + bag.maxValue());
        System.out.println(
            "Knapsack cap=0, zero-weight item: "
            + new KnapsackMemo(
                new int[]{0, 2}, new int[]{3, 4}, 0)
                .maxValue());

        int[] inputCoins = {1, 3, 4};
        int[] copy = inputCoins.clone();
        new CoinMemo(inputCoins, 6).minCoins();
        System.out.println(
            "Input unchanged: " + Arrays.equals(inputCoins, copy));

        Verification verified = verifySmallCases();
        System.out.println(
            "Verified: " + verified.fib() + " fib, "
            + verified.coin() + " coin, "
            + verified.knapsack() + " knapsack");
    }
}
```

Compile and run with **JDK 17 or newer**:

```bash
javac -encoding UTF-8 TopDownMemoDemo.java
java TopDownMemoDemo
```

Expected stdout:

```text
Fib(10): 55 | calls=19 | states=11
Fib(0): 0
Fib(92): 7540113804746346429
Coins [1,3,4] -> 6: 2 | computed=6
Coins [4,6] -> 7: -1
Coins [4,6] -> 0: 0
Knapsack cap=5: 9
Knapsack cap=0, zero-weight item: 3
Input unchanged: true
Verified: 36 fib, 130 coin, 1331 knapsack
```

### Explaining Results and Verification

- `Fib(10)=55`. In this program's depth-first call order, there are **11 distinct states** `0..10` and **19 function entries**, including cache hits. Each state is computed exactly once.
- `CoinMemo([1,3,4],6)` finds `3+3` using **2 coins**. States `remaining=1..6` are each computed once; sum 0 is a base case. With `[4,6]` and target 7, the cache stores `INF` for the unreachable state and the API returns `−1`. Sum 0 always returns 0.
- Knapsack of capacity 5 chooses items of weight 2 and 3 to reach value **9**. With capacity 0 and a zero-weight item, the result is **3**, proving one cannot assume "`capacity==0` always returns 0."
- No sorting or swapping mutates the denominations. Constructors copy inputs so callers modifying external arrays cannot corrupt an active cache.
- The test suite checks iterative Fibonacci on **36 values `n=0..35`**, tests **5 coin sets × 26 targets `0..25` = 130** coin-change cases, and tests knapsack across `1+3+9+27+81=121` weight combinations of length `0..4` and **11 capacities `0..10`**, totaling **1,331 cases**. The knapsack oracle enumerates all subsets, making it independent of the top-down DP recurrence.
- These cases **do not cover arbitrarily large inputs** or all invalid inputs. General correctness rests on the state definitions, transitions, termination conditions, and memo invariants established earlier.

## 10. True Cost: "Number of States × Transitions per State"

A common rule of thumb:

```text
Memoization time ≈ number of actually computed states
                   × work per state

Space = cache data + recursion stack + auxiliary data
```

This is an **analytical framework**, not always a literal product of two constants: branching factors can vary per state and transition cost can depend on input size. More generally, sum the **processing work per reachable state** and the dependency edges examined.

| Problem | Non-Base States | Transitions per State | Top-Down Time | Typical Space |
| --- | --- | --- | --- | --- |
| Fibonacci `F(n)` | `O(n)` | At most 2 | `O(n)` | `O(n)` memo + `O(n)` stack |
| Min coins, sum `A`, `m` coins | `O(A)` | At most `m` | `O(A·m)` | `O(A+m)` memo/input + `O(A)` stack |
| 0/1 knapsack, `n` items, capacity `W` | `O(nW)` | At most 2 | `O(nW)` | `O(nW)` memo + `O(n)` stack |
| LCS of two strings of length `m,n` | `O(mn)` | At most 2 in common recurrence | `O(mn)` | `O(mn)` cache and `O(m+n)` stack |
| Paths in `R×C` grid right/down only | `O(RC)` | At most 2 | `O(RC)` | `O(RC)` cache and `O(R+C)` stack |

**Distinguish cache lookups from computations.** Each state is **computed to completion at most once**, though multiple calls may enter that state and return from cache. Total lookups depend on transition counts across solved states. For a DAG with `V` reachable states and `E` examined dependency edges, analysis typically gives `O(V+E)`, assuming constant-time cache lookups and combinations.

**Time before the first query:** Allocating a dense `O(nW)` memo array also incurs nontrivial allocation/initialization time, even if few states are visited. Never claim "uses only `O(reachable)` RAM" unless the storage structure truly allocates on demand.

**Call depth:** Avoid overusing top-down when states form very long recursive chains—for example coin `[1]` with a target in the millions. Even with memoization, the path `A,A−1,...,0` is `Θ(A)` deep and can trigger `StackOverflowError` before exhausting cache memory. An iterative bottom-up solution may be better suited.

**Large values:** In counting problems, results can exceed `long` even when the state space is small. `BigInteger`, modular arithmetic per specification, or another representation may be needed; memoization does not prevent numeric overflow.

## 11. Avoiding Typical Mistakes

**1. Caching with missing parameters.** 0/1 knapsack cannot cache only by `capacity` when the answer also depends on `index`. LCS needs both `i` and `j`; a problem with a "one-time perk used" rule needs that flag.

**2. Confusing `0`, `−1`, or `INF` with "uncomputed."** `0` can be meaningful, unreachable sums use a sentinel, and negative values can be valid elsewhere. Use `done[]` or a sentinel proven outside the result range.

**3. Not caching failed cases.** Unsolvable states can also be visited repeatedly; failing to cache them causes continuous redundant work.

**4. Marking done only after `return`.** If you return before writing to the memo, every future call still treats the state as uncomputed. Correct flow: compute → store → mark → return.

**5. Marking `DONE` before having a result.** With cyclic dependencies, child calls can read default values from an unfinished parent. Prove a DAG or use `VISITING`/`DONE` cycle handling properly.

**6. Incomplete base cases.** Fibonacci needs `F(0),F(1)`; coin change needs sum 0; knapsack needs all items processed. Missing base cases cause infinite recursion or out-of-bounds access.

**7. Transitions that do not reduce size.** A 0-denomination coin calls the same sum again. Taking a knapsack item without advancing the index turns it into unbounded knapsack and loops forever on weight 0.

**8. Wrong greedy optimization.** With `coins=[1,3,4]` and target 6, taking the largest coin first gives 3 coins, which is suboptimal. Memoization must use a formula evaluating all valid choices.

**9. Reusing a cache after configuration changes.** A cache by `remaining` for an old coin set is wrong for a new coin set; likewise for `(i,c)` and item arrays. Clone inputs or create a fresh cache on change.

**10. Assuming memoization is always faster than bottom-up.** Top-down pays recursion, lookup/`HashMap`, and stack overhead; if all states are needed, simple bottom-up can be faster and use less RAM.

**11. Concluding `O(1)` space because each call has few local variables.** Stack frames exist simultaneously along recursion depth; memo and auxiliary arrays also consume RAM. Sum both cache and call stack.

**12. Using `int` for easily overflowing values.** Fibonacci `F(92)` needs `long`; beyond 92 needs a larger type. Knapsack value sums can exceed `int`, so the example uses `long`.

**13. Confusing reachable states with allocated array size.** Arrays `boolean[n][W+1]` and `long[n][W+1]` always reserve space for the full domain, even when many cells stay uncomputed.

**14. Sharing a cache across queries with different rules.** If a problem adds filters, budgets, start indices, or transition rules, those must be in the state or cache configuration. Never assume two "similar" queries can safely share a memo.

**15. Not checking how much states actually repeat.** A recursion tree with no overlapping subproblems gains no asymptotic speedup from caching; analyze actual states and dependency edges.

## 12. Practice Exercises

**Exercise 1 — Draw the Fibonacci tree.** Draw naive recursion for `F(6)` and mark all repeated states. Compare the count of distinct states and total function entries against a memoized implementation caching `F(0)` and `F(1)`.

*Hint:* There are only 7 states `0..6`; function entries under the sample code's depth-first order total 11.

**Exercise 2 — Wrong sentinel.** A `countWays(i)` solution can return 0. What bug can `if(memo[i]!=0)return memo[i]` cause? Rewrite it using `boolean[] done` and give an example state with zero ways.

**Exercise 3 — Minimum coins.** Given `coins=[1,3,4]` and `A=6`, write out `dp(0)..dp(6)` and show why picking the largest coin first does not guarantee optimality.

*Hint:* `dp(0..6)=[0,1,2,1,1,2,2]`.

**Exercise 4 — Infeasible states.** With `coins=[4,6]`, determine `dp(t)` for `t=0..9`. Which states are unsolvable? Why must `INF` still be cached for them?

**Exercise 5 — 0/1 knapsack and cache keys.** Given two items `(w,v)=(2,4),(3,5)` and capacity 5. Write out `K(0,5)` and `K(1,5)`; why is sharing `memo[5]` wrong despite equal capacity?

**Exercise 6 — Zero weight.** Given items `(0,3)` and `(2,4)` and capacity 0. Why does `if(capacity==0)return 0` give the wrong result? Design the right base case.

**Exercise 7 — Top-down vs. bottom-up.** For two-string LCS, propose `state=(i,j)`, base cases when either string ends, and transitions when characters match or differ. State time/space and when top-down can compute fewer states than the full table.

**Exercise 8 — Stack overflow.** With coin `[1]` and `A=1,000,000`, analyze why 1D memoization can still overflow the call stack. Propose converting to bottom-up or another approach without altering the problem definition.

**Exercise 9 — Independent testing.** Write test cases for Fibonacci (`n=0,1,2,10,92`), coin change (unreachable sum, sum 0, duplicate coins, non-positive coins), and knapsack (empty array, capacity 0, zero-weight item, items with equal weights). Compare top-down results against an independent oracle.

**Exercise 10 — Data-versioned caching.** A `solve(remaining)` function reads an externally mutable `coins` array. Give two API designs preventing stale cache usage when `coins` changes, and analyze the trade-offs between copying configuration and version tracking.

## 13. Checklist for Choosing and Implementing Memoization

1. **Do subproblems overlap?** If not, memoization may only add overhead.
2. **Is the state complete?** Every piece of information affecting future answers is in the key or immutable over the cache lifetime.
3. **Are base cases accurate?** Minimal states give direct answers, including 0 or infeasible outcomes.
4. **Are transitions right and decreasing?** Subcalls form an acyclic dependency relation with a progress measure.
5. **Does the cache separate uncomputed from computed?** Avoid using valid output values as sentinels without proof.
6. **Are failed results cached?** Infeasible states are also reusable information.
7. **Are numeric types and contracts sound?** Check overflow, modulo/`BigInteger` requirements, input immutability, or config updates.
8. **Are resources sufficient?** Count reachable states, transitions, array/`HashMap` size, and call stack depth.
9. **Top-down or bottom-up?** If depth is excessive or a dense table is already allocated, an iterative solution may be better.
10. **Is it verified?** Compare with brute force or bottom-up on small inputs; test empty arrays, zeros, unsolvable states, duplicates, and exceptions.

**Completion criteria:** You can write a recursive function accurately describing the DP state and formula, add a cache with a "computed" flag independent of the answer, prove each state is processed at most once, analyze state/transition counts and stack depth, and choose between top-down and bottom-up based on practical constraints.
