# Analyzing State Count and Per-Transition Cost

In **dynamic programming (DP)**, we often hear a rule of thumb: "complexity equals number of states times number of transitions." That rule is very useful, yet accurate only when we identify precisely **what a state is**, **how many times each state is computed**, **how many transition candidates are examined**, and **how much work each candidate requires**.

A DP table with `n` states does not automatically imply `O(n)` time. If computing one cell scans `n` previous cells, total time can be `O(n²)`. Conversely, using prefix sums or a sliding window can turn a transition that sums `K` values into an `O(1)` update while **keeping the state set unchanged**.

This lesson belongs to the **Dynamic Programming** topic in Computer Science Algorithms. We will build an analysis framework applicable to 1D DP, multidimensional DP, interval DP, bitmask DP, and memoization, then verify it with two Java 17+ examples: **counting ways with max step `K`** and **0/1 knapsack**.

## 1. Three Questions Before Writing Big-O

When reading a DP solution, ask in order:

1. **What does a state represent?** For example, `dp[i]` is ways to reach position `i`; `dp[i][c]` is optimal value using `i` items with capacity `c`.
2. **How many states are computed?** Do not just count variables in `dp`'s name; multiply index-domain sizes or count **reachable** state tuples.
3. **How much work does computing one state take?** A constant-time addition, a loop over `K` candidates, or an `O(log n)` lookup?

At the same time, identify dependency order: which states already hold results before being used to compute the current state? A valid transition formula executed in the wrong order still produces a wrong algorithm.

A helpful analytical model is:

~~~text
T = initialization cost + total state-computation work + answer-extraction cost

T = O(P) + O(sum_{s in states} [transitions examined at s ×
                                work per transition])
            + O(R)

With S states, at most D candidates per state,
and at most C work per candidate:
T = O(P + S × D × C + R).
~~~

Here `P` denotes **preprocessing/initialization cost** and `R` denotes **solution reconstruction/extraction cost**. These matter when sorting, building adjacency lists, coordinate compression, or tracing choices back is required.

This gives an **upper bound**, not necessarily a tight bound. If few states have `D` candidates or the inner loop bound varies with `s`, sum the actual work rather than multiplying two worst-case maxima and assuming tightness.

## 2. State Count: Product of Dimensions or Reachable Count?

Common patterns:

| DP Notation | Parameter Meaning | Maximum State Count |
| --- | --- | --- |
| `dp[i]`, `i = 0..n` | Prefix or position | `n + 1` |
| `dp[i][j]` | Two independent indices in `0..n`, `0..m` | `(n + 1)(m + 1)` |
| `dp[i][capacity]` | First `i` items, capacity `c = 0..W` | `(n + 1)(W + 1)` |
| `dp[l][r]`, `0 ≤ l < r ≤ n` | Nonempty half-open interval | `n(n + 1)/2` |
| `dp[mask][last]` | Chosen subset and last vertex | Up to `n × 2^n` |
| `dp[position][tight][sum]` | Constrained digit DP | Product of positions, 2 `tight` values, and possible sums |

Not every tuple in the Cartesian product is necessarily **valid or reachable**. For example, interval DP uses only `l < r`, not the full `n × n` matrix. With top-down memoization, the number of **actually visited** states can be smaller than the theoretical domain size.

Conversely, a bottom-up implementation may still initialize or loop over the entire table including useless cells. When estimating cost, base it on **the actual loops and data structures executed**, never assuming unuseful states are skipped automatically.

When a state carries parameters like position, mask, and remainder, verify that the tuple carries **sufficient information** for the subproblem. Missing information that merges two distinct situations under one memo key breaks correctness regardless of runtime speed.

## 3. Cost per State: Distinguishing Transition Count from Per-Transition Cost

Suppose there are `S` states and each examines `D` candidates:

- If each candidate reads one DP cell and does constant additions/comparisons, time is `O(SD)`.
- If processing one candidate scans `M` additional elements, time can be `O(SDM)`.
- If each candidate requires binary search `O(log n)`, time can be `O(SD log n)`.
- If different states have varying candidate counts `D(s)`, a tighter bound is `O(P + Σ_s D(s) × C(s) + R)`.

**Double-counting trap:** if your definition of "one transition" already includes the candidate-search loop, do not multiply by that loop again. Be clear whether the unit being counted is **one transition edge** or **the entire state-evaluation procedure**.

**Data-structure trap:** `HashMap` lookups are `O(1)` average, which does not guarantee `O(1)` worst-case per transition. If each transition touches a heap or tree of size `n`, work can be `O(log n)`. If "assigning an answer" copies a long list per state, it is no longer `O(1)`.

**Never assume transition count equals state count.** A state might test `n` split points, or simply combine two prior states; that difference separates `O(n³)` from `O(n²)` in many interval DPs.

## 4. Example 1: Counting Ways to Reach Step `n` with Max Jump `K`

Given positions `0` through `n`; each move advances **`1, 2, ..., K`** positions with `K ≥ 1`. How many ordered jump sequences go from `0` to exact `n`? Two sequences with different jump orders count as distinct ways. Report the result modulo **`1,000,000,007`**, since counts grow huge.

Let `dp[i]` = number of jump sequences reaching exact position `i`, modulo `MOD`. Base cases and recurrence:

~~~text
dp[0] = 1   (exactly one empty sequence to stand at 0)

dp[i] = dp[i-1] + dp[i-2] + ... + dp[i-K]
        taking only nonnegative indices, for i = 1..n.
~~~

**Why is this formula right?** The last jump reaching `i` has length `j` in `[1,K]` with `j ≤ i`; before that jump lies a valid sequence to `i−j`. Groups partitioned by final jump `j` are disjoint and exhaustive. Thus total ways equal the sum of `dp[i−j]`.

If `n = 0`, return `1` per the empty-sequence definition. If `K = 1`, only one sequence of all `1`s exists. If `K ≥ n` and `n ≥ 1`, every composition of `n` into positive integers is valid, giving `2^(n−1)` ways before modulo.

## 5. Counting States and Transitions in the Direct Approach

We have **`n + 1` states**, `dp[0]` through `dp[n]`. Computing `dp[i]` sums **`min(i,K)`** values from `dp[max(0,i−K)]` through `dp[i−1]`.

Exact total additions:

~~~text
Additions = sum_{i=1..n} min(i, K).

If K <= n:
  = (1 + 2 + ... + K) + (n-K) × K
  = K(K+1)/2 + (n-K)K.

If K > n:
  = 1 + 2 + ... + n
  = n(n+1)/2.
~~~

Thus runtime of the direct implementation is **`O(n × min(n,K))`**, commonly shortened to the upper bound **`O(nK)`**. When `K` is much larger than `n`, `O(nK)` is loose: the inner loop never inspects more than `i` positions.

Auxiliary space of the direct version is **`O(n)`** for `dp`, with no recursion stack. Modulo is applied after every addition so accumulators never grow to raw counts.

For `n = 7, K = 3`:

~~~text
dp[0..7] = [1, 1, 2, 4, 7, 13, 24, 44].

dp[3] = dp[2] + dp[1] + dp[0] = 2 + 1 + 1 = 4.
dp[4] = dp[3] + dp[2] + dp[1] = 4 + 2 + 1 = 7.
dp[7] = dp[6] + dp[5] + dp[4] = 24 + 13 + 7 = 44.
~~~

Small cases could be solved with naive recursion, yet without memoization the same subproblems get called repeatedly; the "`n` states" analysis **does not apply** to un-memoized naive recursion.

## 6. Reducing Transition Cost with a Sliding Window Sum: `O(n)` Time

Instead of re-summing the previous `K` cells for every `dp[i]`, maintain a **`window`** variable holding the sum of DP values in the required window. Before computing `dp[i]`, maintain the invariant:

~~~text
window = sum(dp[j]), for max(0, i-K) <= j < i,
         all computed modulo MOD.
~~~

Initialize for `i=1`: `window = dp[0] = 1`.

At each `i`:

1. Set **`dp[i] = window`**, which is already the sum demanded by the transition.
2. Add `dp[i]` to `window` in preparation for `dp[i+1]`.
3. If `i−K ≥ 0`, subtract `dp[i−K]` from `window`: that element exits the window when advancing to `i+1`.
4. Normalize modular addition/subtraction into `[0, MOD−1]`.

Specifically:

~~~text
dp[0] = 1
window = 1
for i from 1 to n:
    dp[i] = window
    window = (window + dp[i]) mod MOD
    if i-K >= 0:
        window = (window - dp[i-K] + MOD) mod MOD
~~~

**Invariant proof:** before step `i`, `window` equals the sum of `dp[j]` for `j` from `max(0,i−K)` to `i−1`. Adding `dp[i]` extends the range through `i`. If `i−K ≥ 0`, subtracting `dp[i−K]` removes the lowest element leaving the window for `i+1`. Hence the new `window` sums `max(0,i+1−K)` through `i`, accurate for the next step. Base `i=1` holds, so by induction every `dp[i]` is right.

**Complexity:** there are still `n+1` states, yet processing each `i` takes `O(1)` operations, yielding **`O(n)` time** overall. The Java `dp` array still has length `n+1`, so **`O(n)`** auxiliary space. If only the final value is needed, a circular buffer of recent values can cut memory to `O(min(n,K))` with proper indexing; that is a **separate** optimization needing its own proof.

Key insight: **we did not reduce state count to reduce time**. We changed how a transition is computed from "re-scanning candidates" to "reading a maintained aggregate."

## 7. Comparison Before and After Transition Optimization

| Criterion | Direct-Sum DP | Sliding-Window DP |
| --- | --- | --- |
| States | `dp[0..n]` | `dp[0..n]` |
| State count | `n+1` | `n+1` |
| Candidates for `dp[i]` | `min(i,K)` | Already aggregated in `window` |
| Work per `i` | `O(min(i,K))` | `O(1)` |
| Total time | `O(n min(n,K))` | `O(n)` |
| Space in sample implementation | `O(n)` | `O(n)` |
| Correctness conditions | `K≥1`, positive steps, modular addition | Same conditions; plus window invariant |

This illustrates a general pattern for DP optimizations: using **prefix sums, sliding windows, monotonic deques, segment/Fenwick trees, or convex hull trick** to reduce repeated candidate scans. Every technique carries its own preconditions: sums need invertible addition/subtraction, monotonic deques need suitable monotonicity, and CHT needs linear cost structure. Never bolt a technique onto a recurrence just because it contains `min` or `max`.

## 8. Example 2: 0/1 Knapsack and an `O(1)` Transition per State

Given `n` items, where item `i` has weight `w_i > 0` and value `v_i ≥ 0`. Knapsack has integer capacity `W ≥ 0`; each item may be selected **at most once**. Maximize total value with total weight at most `W`.

Let `F(i,c)` = optimal value using only **the first `i` items** with capacity `c`.

Base `F(0,c)=0`. For item `i` (1-indexed `1..n`):

~~~text
F(i,c) = F(i-1,c)                              if w_i > c.

F(i,c) = max(F(i-1,c), F(i-1,c-w_i) + v_i)       if w_i <= c.
~~~

There are **`(n+1)(W+1)` states** in the full 2D table. Each state evaluates at most **two options**, each doing an `O(1)` cell read, addition, and comparison. Hence:

- Full-table time: **`O(nW)`** for sufficiently large `n,W`; more precisely `O(n(W+1))`.
- 2D table space: `O(nW)`.
- If only the optimal value is needed without tracing chosen items, we can compress to **one array `dp[0..W]`**, i.e., **`O(W)` space**, while logical states processed remain `n(W+1)`.

**Critical memory trap:** implementing with only a `(W+1)`-cell array does **not** mean the algorithm computes only `W+1` states overall. Each item pass assigns a new layer `i` to those cells; across `n` passes, time stays `O(nW)`.

## 9. Why Must 0/1 Knapsack Scan Capacity Downward?

The 1D compressed version uses:

~~~text
dp[c] = optimal value with capacity c after prior items.

For each item (w,v):
    for c from W down to w:
        dp[c] = max(dp[c], dp[c-w] + v).
~~~

**Descending scan** guarantees that when computing `dp[c]` for the current item, `dp[c−w]` still belongs to **layer `i−1`**, unused by that item. Thus each item is selected at most once.

Scanning `c` **upward** lets `dp[c−w]` reflect updates from the current item, allowing multiple picks. The recurrence effectively turns into **unbounded knapsack**, wrong for 0/1.

Short counterexample:

~~~text
Single item: w=2, v=4; W=4.

Scan c upward from 2 to 4:
  dp[2] = 4.
  dp[4] = dp[2] + 4 = 8  (picks same item twice: WRONG for 0/1).

Scan c downward from 4 to 2:
  dp[4] is still 0 when processing c=4.
  dp[2] = 4.
Correct 0/1 answer for W=4 is 4.
~~~

For `(w,v) = (2,4), (3,5), (4,10)` and `W=6`, picking weights `2` and `4` yields total value **`14`**, beating every other choice. The Java program below returns `14`.

The condition `w_i > 0` keeps analysis clean; the program rejects `w_i = 0` or negative weights. Zero-weight items can be modeled separately, provided single-use enforcement and loop impact are handled explicitly.

## 10. Reducing Space Differs from Reducing Time

Compare the two optimizations just seen:

- **Step counting with sliding window:** keeps state count intact, cuts work **per state** from `O(K)` to `O(1)`, reducing **time** from `O(nK)` to `O(n)` when `K≤n`; with the full array, memory remains `O(n)`.
- **1D compressed knapsack:** keeps logical state layers and `O(1)` transitions intact, keeping only one layer at a time, reducing **space** from `O(nW)` to `O(W)`; **time is unchanged**.

An optimization helps only when you know which resource it targets. Dropping a table to save RAM can sacrifice **solution traceback**, or force recomputation that costs extra time.

Table compression relies on **dependencies reaching only a few prior layers**. If a formula reads much older layers, you cannot overwrite them without retaining sufficient info.

## 11. Counting Transitions Accurately Across Common DP Patterns

| Problem / State Definition | States `S` | Candidate Transitions per State | Typical Time |
| --- | --- | --- | --- |
| Memoized Fibonacci | `O(n)` | `O(1)` | `O(n)` |
| LCS length of strings `n,m` | `O(nm)` | `O(1)`, inspects 2–3 cells | `O(nm)` |
| Step counting with max jump `K` | `O(n)` | `O(min(n,K))` direct | `O(n min(n,K))` |
| Step counting with sliding window | `O(n)` | `O(1)` via maintained sum | `O(n)` |
| 0/1 knapsack | `O(nW)` | At most 2 `O(1)` choices | `O(nW)` |
| Coin change count / min coins, `m` types | `O(A)` sum states | `O(m)` options per `A` trying all coins | `O(Am)` |
| Paths on `R×C` grid | `O(RC)` | Usually 2–4 neighbors | `O(RC)` |
| Matrix-chain multiplication | `O(n²)` intervals | `O(n)` split points | `O(n³)` |
| Bitmask TSP with `n` vertices | `O(n2^n)` `(mask,last)` states | `O(n)` next vertices | `O(n²2^n)` |

**Table assumptions:** per-transition cost is assumed `O(1)` unless stated otherwise. For LCS, cells check characters and computed neighbors. For matrix-chain, each `[l,r]` checks splits `k` between `l` and `r`, so candidate count scales with interval length; bounding by `O(n)` yields `O(n³)`.

For bitmask TSP, not every `(mask,last)` is valid, yet the `O(n2^n)` upper bound accurately captures exponential scaling. If allocating an `n2^n` table, table initialization time must also be counted.

**Practical tip:** whenever writing `S×D`, point to **which exact line in code executes the `D` iterations**. If no such loop exists yet you wrote `O(SD)`, you are likely overcounting or misunderstanding the transition.

## 12. When State Count Does Not Equal DP Array Size

In **top-down memoization**, only actually reached calls get stored. For `(position, currentSum)`, a loose theoretical upper bound might look huge, yet unreachable sums never enter the map.

In **bottom-up**, implementations typically allocate a rectangular table and loop over the full domain. Then most cells are visited even if some states have no valid path. Runtime scales with table size even when "useful" states are fewer.

Graph DP with memoized path counting must also watch **cycles**. Having a map does not guarantee each state runs once: if dependencies cycle without a topological order or stopping rule, recursion loops infinitely. Standard DP requires an acyclic dependency graph or explicit cycle handling.

Every state must be **initialized, keyed, and cached once** per parameter tuple. If key construction or copying takes `O(n)`, include that overhead rather than assuming `O(1)` memo access.

## 13. Auxiliary Space, Initialization Cost, and Solution Reconstruction

Time and space tell different stories:

- **2D table:** `O(nW)` cells means `O(nW)` space if all rows are retained.
- **Rolling array:** keeping one or a few layers shrinks space to `O(W)`.
- **Top-down:** map holds visited states while **call stack** reaches the longest dependency chain; ignoring stack depth risks `StackOverflowError` or out-of-memory.
- **Recording decisions:** printing chosen items, paths, or edit scripts may require a `parent`/`choice` table or partial recomputation.
- **Table initialization:** allocating a large array and filling sentinels takes time proportional to initialized cells.
- **Objects and boxing:** map entries, key objects, boxed integers, temporary lists, and iterators carry real memory overhead beyond raw integers.

For instance, `zeroOneKnapsack` allocates `long[W+1]`, `O(W)` slots. Each `long` takes 8 data bytes before JVM array headers and alignment. For huge `W`, memory can run out even if `n` is tiny.

**Note:** *auxiliary* space normally excludes pre-existing inputs; budgeting actual JVM heap must account for **both inputs and DP tables**.

## 14. Pseudo-Polynomial Complexity and Numeric Magnitude

For 0/1 knapsack, `O(nW)` **is not polynomial in the bit length of `W`** in formal complexity theory. `W` is a **numeric value**, while encoding `W` takes only about `log₂(W+1)` bits.

For instance, two inputs with `n=100` where `W=100` vs. `W=1,000,000,000` differ by only a few dozen bits in input size, yet the capacity DP table differs by ten million times in cell count. Hence this algorithm is **pseudo-polynomial**.

Similarly, when a DP axis indexes by total value, amount, or huge coordinates, ask whether that range is a huge numeric value or a true input size. Never write "`O(nW)` is fast because it's two nested loops" while ignoring that `W` can exceed allocation limits.

Remedies depend on the problem: switch algorithms, index DP by total value if values are small, use sparse maps, apply approximation guarantees when permitted, or bound `W` appropriately. No single optimization fits every variant.

## 15. Java 17+: Two Examples of State Count and Transition Cost

The program below provides three main methods:

1. **`waysSlow(n,K)`:** 1D DP counting jump sequences by directly looping over steps `1..K` per state; `O(n min(n,K))` time, `O(n)` space.
2. **`waysFast(n,K)`:** same formula and state set, using a modular sliding window; `O(n)` time, `O(n)` space in this implementation.
3. **`zeroOneKnapsack(weight,value,W)`:** 0/1 knapsack with positive weights, nonnegative values; scans capacity downward per item using `long[]` to hold sums past `int`; `O(n(W+1))` time, `O(W+1)` space.

Methods reject negative `n`, non-positive `K`, negative `capacity`, null arrays, mismatched lengths, or invalid weights/values. Huge `W` or `n` can still fail array allocation due to heap limits; this demo does not impose an arbitrary production RAM threshold.

Save the complete code as **`DpStateTransitionCosts.java`**:

~~~java
import java.util.Arrays;

public final class DpStateTransitionCosts {
    private static final int MOD = 1_000_000_007;

    private DpStateTransitionCosts() {
    }

    private static void checkJumps(int n, int maxJump) {
        if (n < 0 || maxJump <= 0) {
            throw new IllegalArgumentException("n >= 0 and maxJump > 0 required");
        }
    }

    public static int waysSlow(int n, int maxJump) {
        checkJumps(n, maxJump);
        int[] dp = new int[n + 1];
        dp[0] = 1;
        for (int i = 1; i <= n; i++) {
            long sum = 0L;
            int earliest = Math.max(0, i - maxJump);
            for (int j = earliest; j < i; j++) {
                sum += dp[j];
                if (sum >= MOD) {
                    sum -= MOD;
                }
            }
            dp[i] = (int) sum;
        }
        return dp[n];
    }

    public static int waysFast(int n, int maxJump) {
        checkJumps(n, maxJump);
        int[] dp = new int[n + 1];
        dp[0] = 1;
        long window = 1L;

        for (int i = 1; i <= n; i++) {
            dp[i] = (int) window;
            window = (window + dp[i]) % MOD;
            if (i - maxJump >= 0) {
                window = (window - dp[i - maxJump] + MOD) % MOD;
            }
        }
        return dp[n];
    }

    public static long zeroOneKnapsack(
            int[] weight, int[] value, int capacity) {
        if (weight == null || value == null
                || weight.length != value.length || capacity < 0) {
            throw new IllegalArgumentException("invalid knapsack input");
        }
        for (int i = 0; i < weight.length; i++) {
            if (weight[i] <= 0 || value[i] < 0) {
                throw new IllegalArgumentException("weight > 0 and value >= 0");
            }
        }

        long[] dp = new long[capacity + 1];
        for (int item = 0; item < weight.length; item++) {
            int w = weight[item];
            int v = value[item];
            for (int c = capacity; c >= w; c--) {
                dp[c] = Math.max(dp[c], dp[c - w] + v);
            }
        }
        return dp[capacity];
    }

    private static long bruteKnapsack(
            int[] weight, int[] value, int capacity) {
        long best = 0L;
        int subsets = 1 << weight.length;
        for (int mask = 0; mask < subsets; mask++) {
            int used = 0;
            long earned = 0L;
            for (int i = 0; i < weight.length; i++) {
                if ((mask & (1 << i)) != 0) {
                    used += weight[i];
                    earned += value[i];
                }
            }
            if (used <= capacity) {
                best = Math.max(best, earned);
            }
        }
        return best;
    }

    private static long bruteWays(int remaining, int maxJump) {
        if (remaining == 0) {
            return 1L;
        }
        long result = 0L;
        for (int jump = 1; jump <= maxJump && jump <= remaining; jump++) {
            result += bruteWays(remaining - jump, maxJump);
        }
        return result;
    }

    private static void verify() {
        int checkedJumps = 0;
        for (int n = 0; n <= 40; n++) {
            for (int k = 1; k <= 15; k++) {
                int slow = waysSlow(n, k);
                int fast = waysFast(n, k);
                if (slow != fast) {
                    throw new AssertionError("ways mismatch: n=" + n + " k=" + k);
                }
                if (n <= 12 && k <= 4
                        && slow != bruteWays(n, k) % MOD) {
                    throw new AssertionError("ways brute mismatch");
                }
                checkedJumps++;
            }
        }

        int[] weights = {1, 2, 3};
        int[] values = {0, 1, 2};
        int checkedKnapsack = 0;
        for (int n = 0; n <= 4; n++) {
            int combinations = 1;
            for (int i = 0; i < n; i++) {
                combinations *= 9;
            }
            for (int code = 0; code < combinations; code++) {
                int rest = code;
                int[] w = new int[n];
                int[] v = new int[n];
                for (int i = 0; i < n; i++) {
                    int choice = rest % 9;
                    rest /= 9;
                    w[i] = weights[choice / 3];
                    v[i] = values[choice % 3];
                }
                for (int capacity = 0; capacity <= 6; capacity++) {
                    if (zeroOneKnapsack(w, v, capacity)
                            != bruteKnapsack(w, v, capacity)) {
                        throw new AssertionError(
                                "knapsack mismatch: " + Arrays.toString(w)
                                + ", " + Arrays.toString(v)
                                + ", capacity=" + capacity);
                    }
                    checkedKnapsack++;
                }
            }
        }

        long largeValue = zeroOneKnapsack(
                new int[] {1, 1, 1},
                new int[] {Integer.MAX_VALUE, Integer.MAX_VALUE,
                        Integer.MAX_VALUE}, 3);
        if (largeValue != 3L * Integer.MAX_VALUE) {
            throw new AssertionError("long-value knapsack failed");
        }

        System.out.println("Verified " + checkedJumps + " jump pairs: PASS");
        System.out.println("Verified " + checkedKnapsack + " knapsack cases: PASS");
        System.out.println("Large-value knapsack: PASS");
    }

    public static void main(String[] args) {
        System.out.println("waysSlow(7,3) = " + waysSlow(7, 3));
        System.out.println("waysFast(7,3) = " + waysFast(7, 3));
        System.out.println("waysFast(0,3) = " + waysFast(0, 3));
        System.out.println("waysFast(7,1) = " + waysFast(7, 1));
        System.out.println("waysFast(7,20) = " + waysFast(7, 20));
        System.out.println("knapsack(C=6) = " + zeroOneKnapsack(
                new int[] {2, 3, 4}, new int[] {4, 5, 10}, 6));
        System.out.println("knapsack(C=0) = " + zeroOneKnapsack(
                new int[] {2, 3, 4}, new int[] {4, 5, 10}, 0));
        verify();
    }
}
~~~

Compile and run in the directory containing the file:

~~~bash
javac DpStateTransitionCosts.java
java DpStateTransitionCosts
~~~

Exact stdout result:

~~~text
waysSlow(7,3) = 44
waysFast(7,3) = 44
waysFast(0,3) = 1
waysFast(7,1) = 1
waysFast(7,20) = 64
knapsack(C=6) = 14
knapsack(C=0) = 0
Verified 615 jump pairs: PASS
Verified 51667 knapsack cases: PASS
Large-value knapsack: PASS
~~~

The program uses a fixed modulus `1,000,000,007` for jump counting and non-modular `long` integers for knapsack. Do not compare outputs across different types without accounting for the modulus.

## 16. Explaining the Program's Independent Test Suite

**Step counting:** for `n = 0..40` and `K = 1..15`, there are `41 × 15 = 615` pairs. The program compares `waysSlow` and `waysFast` on every pair. For `n ≤ 12` and `K ≤ 4`, it also checks against **un-memoized brute-force recursion**. That brute-force oracle runs only on small inputs and does not affect the complexity of the two production solvers.

**Knapsack:** each item draws from 9 configurations (`w` in `{1,2,3}`, `v` in `{0,1,2}`). For `n` from `0` to `4`:

~~~text
Item sequences = 9^0 + 9^1 + 9^2 + 9^3 + 9^4
               = 1 + 9 + 81 + 729 + 6561
               = 7381.

Each sequence tests 7 capacities W=0..6.
Comparison cases = 7381 × 7 = 51667.
~~~

Each case is checked against an oracle enumerating all **`2^n` subsets**, verifying total weight and value under the at-most-once rule—completely independent of the DP recurrence. In addition, three `Integer.MAX_VALUE` items of weight `1` test that `long` correctly accumulates sums exceeding `int`.

The `PASS` lines cover only tested cases. Confidence in general correctness still depends on **proving states, base cases, dependencies, and transitions**; tests do not replace proofs.

## 17. Common Mistakes When Computing DP Complexity

1. **Counting only array size and ignoring the inner loop:** `n` DP cells scanning `K` candidates each is not `O(n)`.
2. **Counting all index combinations without validity bounds:** interval DP with `l<r` does not use all `(l,r)` pairs.
3. **Treating `S×D` as always tight:** when transition count varies by state, sum `Σ_s D(s)` for a tighter bound.
4. **Ignoring per-transition work:** calling an `O(n)` summation inside a `K`-candidate loop makes each state `O(nK)`.
5. **Ignoring initialization:** allocating/clearing an `O(nW)` table still costs `O(nW)` time/space even if few states are evaluated.
6. **Merging states missing parameters:** a flawed memo key makes the algorithm wrong regardless of fewer states.
7. **Assuming memoization guarantees finiteness:** cyclic transitions require separate handling.
8. **Confusing retained slots with total computed states:** an `O(W)` rolling array does not reduce the `n(W+1)` logical states evaluated.
9. **Scanning 0/1 knapsack upward:** accidentally reuses items multiple times.
10. **Re-summing the whole window after adding sliding-window state:** destroys the `O(1)` per-state gain.
11. **Modular subtraction going negative:** normalize `window` into `[0,MOD−1]`.
12. **Forgetting stack depth:** top-down can consume `O(n)` stack or hit `StackOverflowError` on long chains.
13. **Ignoring pseudo-polynomiality:** huge `W` does not become small merely because it fits in an `int` variable.
14. **Omitting construction/reconstruction costs:** preprocessing, array copies, sorting, and parent pointers are all work.
15. **Confusing Big-O proof with correctness proof:** an `O(1)` transition can still be wrong if it reads uncomputed states or overwrites needed values.

## 18. Process for Analyzing a New DP Solution

Use a repeatable checklist:

1. **Specify input/output:** identify largest variables, numeric bounds, and whether solution reconstruction is required.
2. **State the DP meaning in plain prose:** what does `dp[i][j]` represent exactly; what are empty-boundary and unreachable values?
3. **Enumerate valid domain:** how many choices per dimension; do constraints shrink the valid domain?
4. **Lock down base cases:** describe initialized states and initialization cost.
5. **Write the parameterized transition:** which dependency states, how many candidates, and what cost per candidate?
6. **Specify evaluation order:** bottom-up needs ready source states; top-down needs memoization and valid termination.
7. **Sum total work:** data setup + work across states + reconstruction.
8. **Count memory:** simultaneously stored cells, buffers, map overhead, stack, and choice metadata.
9. **Target the right optimization:** reducing states, reducing candidates, cutting per-candidate work, or compressing memory are distinct goals.
10. **Cross-check with a small oracle:** brute-force small `n`, including empty inputs, boundaries, duplicates, edge optima, and large arithmetic.

When concluding, write **`O(S × D × C)`** explaining `S`, `D`, and `C` rather than an ungrounded Big-O expression detached from any loop in the code.

## 19. Self-Practice Exercises

**Exercise 1 — Step counting:** for `n=8, K=2`, build the `dp` table for `0..8`. Count total candidates summed in the direct version vs. `window` updates in the optimized version. Write the `window` invariant proof.

**Exercise 2 — Varying `K`:** with `n=20`, compare `K=2` and `K=100`. Compute `Σ min(i,K)` to see why `O(nK)` is loose when `K>n`.

**Exercise 3 — 0/1 knapsack:** with three items `(w,v) = (1,3), (2,5), (3,6)` and `W=4`, build the `F(i,c)` table. Then compress to 1D, stating the `c` scan order and simultaneous memory slots used.

**Exercise 4 — Solution traceback:** the 1D knapsack version returns only the value. Propose how to store decisions or recompute layers to recover chosen items, and analyze extra time and space.

**Exercise 5 — Interval DP:** matrix-chain multiplication with `n` matrices. Define `dp[l][r]` and explain why `O(n²)` intervals each test up to `O(n)` splits. Analyze total `O(n³)` time and `O(n²)` space.

**Exercise 6 — Top-down:** for state `dp[position][sum]`, construct an example with many unreachable states; compare caching visited states in a `HashMap` against scanning a full 2D array. Include map and stack overhead.

**Conclusion:** in DP analysis, **state count is only half the story**. You must know whether each state is computed once or multiple times, how many candidates it evaluates, and how much work each candidate takes. A sliding-window sum cuts **per-state time**, whereas a rolling array cuts **retained layer space**. Separating these dimensions lets you explain complexity accurately and pick optimizations that truly pay off.
