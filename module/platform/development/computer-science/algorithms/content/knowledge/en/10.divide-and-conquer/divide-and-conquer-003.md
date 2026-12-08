# Independent vs. Overlapping Subproblems

## 1. Why Distinguish Between These Two Types of Subproblems?

When solving a problem recursively, we repeatedly call the same function on smaller inputs. Each call corresponds to a **subproblem**. The crucial question is whether calls on different branches process **genuinely distinct states**, or repeatedly ask to compute **the exact same result**.

- **Independent subproblems by decomposition:** branches operate on different regions or states; within a single execution, no subproblem is solved twice. A classic example is the two disjoint index halves of Merge sort.
- **Overlapping subproblems:** multiple branches in the call tree lead to the same mathematical state. If each branch solves it from scratch, work is duplicated. A classic example is naive recursive Fibonacci.

This distinction guides how you structure the solution:

1. **Divide and conquer:** split into parts, solve the parts, and combine. When parts do not share states, caching results usually does not help.
2. **Memoization:** solve top-down, storing each state's result to avoid recomputing it when encountered again.
3. **Tabulation:** solve states in dependency order from smallest to largest.
4. **Rolling state:** keep only a few recent results instead of the full table when the recurrence allows it.

These labels are not rigid boundaries. A recurrence can have a **divide** step while also causing **overlap** across the full search tree; in that case dynamic programming can yield major speedups. Conversely, having two recursive branches does not automatically mean you should use memoization.

## 2. What Does "Same Subproblem" Mean in Terms of State?

To spot duplication, first identify the **set of parameters sufficient to determine the result**. Two calls are the same subproblem only when they genuinely require the same answer under the same data conditions.

| Problem | Appropriate State | When Do Two Calls Overlap? |
| --- | --- | --- |
| Merge sort | Index range `[left, right)` on a fixed array | Same range to sort in the same context |
| Fibonacci | Integer `n` | Same `F(n)` |
| Grid path counting | Coordinates `(row, column)`, same grid and target | Same cell and same grid data |
| 0/1 Knapsack | `(index, remainingCapacity)`, same item list | Same next item index and remaining capacity |
| Interval problems | Boundary pair `(l, r)` and extra constraints | Same interval, constraints, and data |
| Coin change counting | `(coinIndex, remainingAmount)` with fixed coin set | Same allowed coin types and remaining amount |

**Identical values do not imply identical states.** Two slices `[0, 3)` and `[5, 8)` might both contain `[2, 1, 3]`, yet they occupy different regions. When sorting an array in place, those two ranges are distinct tasks. By contrast, `F(4)` always has the same value under the same Fibonacci definition, whether called from `F(5)` or `F(6)`.

**Two computations reading overlapping data are also not automatically the same subproblem.** The sum of `[0, 4)` and the sum of `[2, 6)` read some shared elements, yet they answer two different questions. You can exploit shared work via prefix sums, but you cannot store both under one cache key merely because they overlap.

When caching, the key must include everything that affects the outcome: indices, capacity, target, bounds, data version, choice state, and so on. Using an incomplete key can return wrong answers even though the program runs fast.

## 3. Merge Sort: Splitting into Disjoint Parts

Merge sort sorts a range `[left, right)` in three steps:

1. Split at `mid = left + (right − left) / 2` into `[left, mid)` and `[mid, right)`.
2. Recursively sort each half.
3. Merge the two sorted halves into a non-decreasing range.

For `a = [8, 3, 5, 3, 9, 1]`:

~~~text
                         [8, 3, 5, 3, 9, 1]
                         /               \
                    [8, 3, 5]           [3, 9, 1]
                    /      \            /      \
                  [8]     [3, 5]       [3]    [9, 1]
                          /   \                /   \
                        [3]   [5]            [9]   [1]

Merge: [3, 5] and [1, 9]
       [3, 5, 8] and [1, 3, 9]
       [1, 3, 3, 5, 8, 9]
~~~

Viewing it by index ranges:

~~~text
[0, 6)
├─ [0, 3)
│  ├─ [0, 1)
│  └─ [1, 3)
│     ├─ [1, 2)
│     └─ [2, 3)
└─ [3, 6)
   ├─ [3, 4)
   └─ [4, 6)
      ├─ [4, 5)
      └─ [5, 6)
~~~

Every node's child halves are disjoint in indices and cover the entire parent range. During a standard Merge sort run, no subrange is solved twice via two different recursion paths. **There are no duplicate states to memoize** just because the tree has many calls.

For `n ≥ 1`, splitting down to single-element ranges produces `n` leaves and every internal node has two children, giving `2n − 1` nodes/calls. For `n = 6`, there are 11 calls, all corresponding to distinct ranges. However, having `Θ(n)` calls **is not** the total runtime of the algorithm: every node also has to merge its elements.

### Independence Does Not Mean No Coordination Is Needed

The two halves can be solved independently for their **sub-results**, yet they must be combined via the merge step. In a parallel implementation, you must also ensure branches do not write to the same memory locations; mathematical state independence alone does not prove a multithreaded program is thread-safe.

A correct implementation can share one temporary array if run sequentially or if write regions are strictly partitioned. Keep the question "does the same state repeat?" separate from "can two branches run concurrently?".

## 4. Merge Sort Time Analysis: The Combine Cost

With nearly equal splits and merging `n` elements at each parent node:

~~~text
T(n) = T(floor(n/2)) + T(ceil(n/2)) + Θ(n)
T(0) = T(1) = Θ(1)
~~~

When `n` is a power of 2:

~~~text
T(n) = 2T(n/2) + Θ(n)
     = Θ(n log n)
~~~

The recursion tree has height `Θ(log n)`; at each level, the total size of the ranges being merged is `O(n)`. Across all levels, total work is `Θ(n log n)`.

The Java version below creates a copy of the input and a temporary array of length `n`, so auxiliary memory is **`Θ(n)`**, not counting the `O(log n)` recursion stack. Never count only the stack and claim the algorithm uses `O(log n)` space.

This is a classic illustration that **non-overlapping subproblems can still have total cost larger than `O(n)`** due to the combine step at each level. The right analysis sums the branch costs **plus** the combine cost, rather than just counting branches.

## 5. Fibonacci: The Same State Appears Across Multiple Branches

Definition of the Fibonacci sequence:

~~~text
F(0) = 0
F(1) = 1
F(n) = F(n - 1) + F(n - 2), n >= 2
~~~

Direct recursion looks like:

~~~java
static long naive(int n) {
    if (n < 2) {
        return n;
    }
    return naive(n - 1) + naive(n - 2);
}
~~~

This is only a core snippet and **does not handle negative `n` or `long` overflow**. The complete program below includes those checks.

For `F(5)`, the calls form this tree:

~~~text
                          F(5)
                        /      \
                     F(4)      F(3)
                    /   \      /   \
                 F(3)  F(2)  F(2)  F(1)
                /   \  / \   / \
              F(2) F(1) F(1) F(0) F(1) F(0)
              / \
            F(1) F(0)
~~~

`F(3)` is computed twice; `F(2)` is computed three times. Calling `F(2)` on any branch still needs the exact same result `F(2) = 1`. As `n` grows, copies of state `F(k)` appear in many places across the call tree.

Let `C(n)` be the number of entries into the direct recursive function, **including the initial call**:

~~~text
C(0) = C(1) = 1
C(n) = 1 + C(n-1) + C(n-2) for n >= 2
~~~

This gives `C(2) = 3`, `C(3) = 5`, `C(4) = 9`, `C(5) = 15`, `C(10) = 177`. Runtime grows as **`Θ(φ^n)`**, where `φ = (1 + √5) / 2`, while the number of distinct states is only `n + 1`: `F(0)...F(n)`. Maximum stack depth is `O(n)`.

For `F(10)`, **177 calls** evaluate states drawn from a set of just **11 distinct values**. That is the benefit gained by caching results: reducing how often the same `F(k)` is recomputed, without changing the mathematical definition of Fibonacci.

## 6. From Call Tree to State DAG

A recursion tree normally has **one node per call**, even when the same arguments appear multiple times. By contrast, a **state dependency graph (DAG)** can keep **one vertex per unique state**, with edges representing dependencies.

For instance, `F(5)` needs `F(4)` and `F(3)`; `F(4)` needs `F(3)` and `F(2)`; `F(3)` needs `F(2)` and `F(1)`. Both requests for "`F(3)`" can point to the **same vertex `F(3)`**. Once its value is known, reuse it instead of expanding a fresh subtree from `F(3)`.

For Fibonacci, every edge goes from `n` to `n − 1` or `n − 2`, meaning the index decreases, so the dependency graph is **acyclic** and terminates at base states `0` or `1`. This enables memoization or tabulation to compute each state once.

Not every recursive problem yields a finite DAG automatically. If a state can depend back on itself without cycle handling, merely attaching a `Map` to a recursive function is not enough to guarantee termination or correctness.

In Merge sort, each `[l, r)` range in a decomposition appears once; "merging duplicate state nodes" does not shrink the tree. In Fibonacci, many tree nodes collapse into the same vertex, drastically cutting down the work.

## 7. Memoization: Top-Down Dynamic Programming

**Memoization** solves on demand:

1. Receive a request to compute state `S`.
2. If `S`'s result is already in the cache, return it immediately.
3. Otherwise, solve the states `S` depends on, compute the result, store it, and return it.

For Fibonacci, the cache can be an array `memo[n]` since the state is just the integer `n`:

~~~text
solve(n):
    if n == 0: return 0
    if n == 1: return 1
    if memo[n] is present: return memo[n]

    memo[n] = solve(n - 1) + solve(n - 2)
    return memo[n]
~~~

Critical invariant: once `memo[k]` is marked "computed", it must hold the **true** `F(k)`; every reuse returns that exact value. The result must be **deterministic** given key `k`. If the underlying input changes between runs or the function has side effects, you must redesign the key and cache invalidation policy.

For `n ≥ 2`, each `F(k)` is freshly computed at most once. There are `n + 1` possible states, and each new computation merely adds two values, yielding **`Θ(n)`** time. A memo table of length `n + 1` takes `Θ(n)` space; the recursion stack reaches `O(n)` depth; total auxiliary space is `Θ(n)`.

**Distinguish function entries from fresh computations:** the Java program below also counts cache hits. When computing `F(10)`, the helper is still invoked **19 times**, yet only **9 non-base states**, `F(2)...F(10)`, are newly computed. The two base cases `F(0)` and `F(1)` return directly.

If `-1` can be a valid answer, do not use `-1` as a sentinel for "uncomputed" without a separate marker flag. In the Fibonacci example, valid results are always non-negative, so a `long` array filled with `-1` is safe over the supported `n` range.

### When Caching Brings No Benefit

If every state in an execution is unique—such as the distinct ranges in a single Merge sort run—caching does not reduce operations. It adds lookup/write overhead and memory usage. Likewise, do not assume **every problem with overlapping states becomes `O(n)`**: you must count the number of distinct states and the work per state.

## 8. Tabulation: Bottom-Up Dynamic Programming

**Tabulation** establishes a computation order such that when computing `S`, every state `S` depends on already has its answer.

For Fibonacci:

~~~text
dp[0] = 0
dp[1] = 1
for i = 2 .. n:
    dp[i] = dp[i-1] + dp[i-2]
return dp[n]
~~~

There are `n + 1` table entries, each taking `O(1)` to compute, giving `Θ(n)` time and `Θ(n)` space.

If you only need `F(n)`, you do not need to store the entire table: by the recurrence, each `F(i)` depends only on `F(i − 1)` and `F(i − 2)`. You can use two variables:

~~~text
previous = 0
current  = 1

for i = 2 .. n:
    next = previous + current
    previous = current
    current = next

return current
~~~

This **rolling state** approach keeps `Θ(n)` time and reduces auxiliary space to **`Θ(1)`**. This is a storage optimization—it **does not mean the Fibonacci recurrence stopped overlapping**.

| Criterion | Memoization (Top-Down) | Tabulation (Bottom-Up) |
| --- | --- | --- |
| Traversal direction | From final target down to dependencies | From base cases up to target state |
| Computed states | Usually only states actually visited | Usually fills a domain of states in order |
| Call stack | Can be deep, e.g., `O(n)` for Fibonacci | Usually no recursion needed |
| Memory layout | Cache keyed by state | Table/rolling array ordered by dependencies |
| Common pitfalls | Missing parameters in key, misusing "uncomputed" sentinel | Wrong iteration order, overwriting needed states |
| Best suited for | Natural recursive structure, sparse reachable states | Clear dependencies, easily enumerated domain |

Neither approach is universally better for all problems. When many states are never visited from the goal, top-down can save work; when you want to bound stack depth or iterate layer by layer, bottom-up can be advantageous.

## 9. Complete Java 17+ Example

The standalone program below includes:

- Merge sort returning a **new array**, making two calls on **disjoint** ranges, merging each range using one shared temporary array in sequential execution.
- Direct recursive Fibonacci, counting total calls.
- Memoized Fibonacci, counting helper calls and freshly computed states.
- Bottom-up Fibonacci using **two variables**.
- Bounds on `n` to prevent `long` overflow; negative inputs throw `IllegalArgumentException`.

Save cleanly as **`IndependentVsOverlapping.java`**:

~~~java
import java.util.Arrays;
import java.util.Objects;

public final class IndependentVsOverlapping {
    private IndependentVsOverlapping() {}

    static final class Counter {
        long calls;
        long computed;
    }

    public static int[] mergeSort(int[] input) {
        Objects.requireNonNull(input, "input");
        int[] result = Arrays.copyOf(input, input.length);
        int[] scratch = new int[result.length];
        mergeSortRange(result, scratch, 0, result.length);
        return result;
    }

    // Sort the half-open range [left, right).
    private static void mergeSortRange(
            int[] data, int[] scratch, int left, int right) {
        if (right - left <= 1) {
            return;
        }

        int mid = left + (right - left) / 2;
        mergeSortRange(data, scratch, left, mid);
        mergeSortRange(data, scratch, mid, right);

        int i = left;
        int j = mid;
        int out = left;

        while (i < mid && j < right) {
            if (data[i] <= data[j]) {
                scratch[out++] = data[i++];
            } else {
                scratch[out++] = data[j++];
            }
        }
        while (i < mid) {
            scratch[out++] = data[i++];
        }
        while (j < right) {
            scratch[out++] = data[j++];
        }

        System.arraycopy(scratch, left, data, left, right - left);
    }

    // Intentionally naive. Do not use for large n.
    public static long fibNaive(int n, Counter stats) {
        Objects.requireNonNull(stats, "stats");
        if (n < 0 || n > 40) {
            throw new IllegalArgumentException("n outside [0, 40]");
        }

        stats.calls++;
        if (n < 2) {
            return n;
        }
        return fibNaive(n - 1, stats) + fibNaive(n - 2, stats);
    }

    // Top-down DP with a cache of non-base values.
    public static long fibMemo(int n, Counter stats) {
        Objects.requireNonNull(stats, "stats");
        if (n < 0 || n > 92) {
            throw new IllegalArgumentException("n outside [0, 92]");
        }

        long[] memo = new long[n + 1];
        Arrays.fill(memo, -1L);
        return fibMemoRecursive(n, memo, stats);
    }

    private static long fibMemoRecursive(
            int n, long[] memo, Counter stats) {
        stats.calls++;
        if (n < 2) {
            return n;
        }
        if (memo[n] != -1L) {
            return memo[n];
        }

        stats.computed++;
        memo[n] = fibMemoRecursive(n - 1, memo, stats)
                + fibMemoRecursive(n - 2, memo, stats);
        return memo[n];
    }

    // Bottom-up DP; no recursion and no DP array.
    public static long fibRolling(int n) {
        if (n < 0 || n > 92) {
            throw new IllegalArgumentException("n outside [0, 92]");
        }
        if (n < 2) {
            return n;
        }

        long previous = 0L;
        long current = 1L;
        for (int i = 2; i <= n; i++) {
            long next = previous + current;
            previous = current;
            current = next;
        }
        return current;
    }

    public static void main(String[] args) {
        int[] input = {8, 3, 5, 3, 9, 1};
        System.out.println("Input: " + Arrays.toString(input));
        System.out.println("Merge sort: " + Arrays.toString(mergeSort(input)));
        System.out.println("Input unchanged: " + Arrays.toString(input));

        Counter naive = new Counter();
        long n10 = fibNaive(10, naive);
        System.out.println("Naive F(10)=" + n10
                + ", calls=" + naive.calls);

        Counter memo = new Counter();
        long m10 = fibMemo(10, memo);
        System.out.println("Memo F(10)=" + m10
                + ", calls=" + memo.calls
                + ", computed=" + memo.computed);

        System.out.println("Rolling F(50)=" + fibRolling(50));
        System.out.println("Empty merge: "
                + Arrays.toString(mergeSort(new int[0])));
    }
}
~~~

Compile and run:

~~~bash
javac IndependentVsOverlapping.java
java IndependentVsOverlapping
~~~

Exact expected stdout:

~~~text
Input: [8, 3, 5, 3, 9, 1]
Merge sort: [1, 3, 3, 5, 8, 9]
Input unchanged: [8, 3, 5, 3, 9, 1]
Naive F(10)=55, calls=177
Memo F(10)=55, calls=19, computed=9
Rolling F(50)=12586269025
Empty merge: []
~~~

These counts reflect **this exact implementation**: the memoized version handles `F(0)`/`F(1)` directly without populating the cache for those two base states; `computed` counts states `F(2)` through `F(10)`. Do not misread "19 calls" as "19 distinct states": there are only 11 distinct states `F(0)..F(10)`.

`F(92) = 7,540,113,804,746,346,429` still fits in a signed `long`, while `F(93)` overflows. The memo/rolling versions cap `n ≤ 92`. The naive recursive version caps `n ≤ 40` to avoid accidentally running exponential work for too long. Computing larger Fibonacci numbers can use `BigInteger`, though you must also account for the cost of adding increasingly long integers.

## 10. Proving Algorithm Correctness

### 10.1. Merge Sort

**Base case:** a range of 0 or 1 element is already sorted.

**Inductive step:** assume all calls on shorter ranges sort correctly. When a range of length at least 2 is split at `mid`, the two halves are strictly shorter and disjoint. By the inductive hypothesis, after both recursive calls, each half is non-decreasing. During merging, picking the smaller value at the heads of the remaining halves ensures every element written to the output region is the minimum among unmerged elements. When one half finishes, the remainder of the other is copied. The result is non-decreasing and preserves all original elements. On equal head values, this example prefers the left side (`<=`), matching stable merging when records carry keys; for plain `int`s, stability is not observable by value.

Each split reduces length and merging advances pointers rightward, so the algorithm terminates.

### 10.2. Memoized Fibonacci

**Base case:** `F(0) = 0`, `F(1) = 1`.

**Inductive step:** assume calls for numbers smaller than `n` are correct. If `F(n)` has not been cached yet, the program computes `F(n − 1)` and `F(n − 2)` correctly, adds them to get `F(n)`, and stores it in `memo[n]`. If `F(n)` was already cached, that value was previously computed correctly, so reusing it remains correct. Every uncached call decreases `n` and eventually hits a base case.

This proof relies on `F(n)` being deterministic given **only `n`**. If a function depends on extra parameters, mutable data, or external side effects, caching solely by `n` is no longer guaranteed correct.

### 10.3. Rolling Fibonacci

Before the loop, `previous = F(0)`, `current = F(1)`. After step `i ≥ 2`, `next = F(i − 2) + F(i − 1) = F(i)`; assigning `previous = current` and `current = next` restores the invariant `previous = F(i − 1)`, `current = F(i)`. When `i = n` finishes, `current` equals `F(n)`. The loop is finite, so it terminates.

## 11. Cost Comparison Table

| Approach | States or Calls | Time | Auxiliary Space | Explanation |
| --- | --- | --- | --- | --- |
| Merge sort `n ≥ 2` | `2n − 1` calls for `n ≥ 1`; disjoint ranges | `Θ(n log n)` | `Θ(n)` for copy and scratch | Merge step at every level |
| Naive recursive Fibonacci | `Θ(φ^n)` calls | `Θ(φ^n)` | `O(n)` stack | Recomputes many `F(k)` |
| Memoized Fibonacci | `O(n)` distinct states | `Θ(n)` | `Θ(n)` table and stack | Computes each `F(k)` once |
| Array-tabulated Fibonacci | `n + 1` state cells | `Θ(n)` | `Θ(n)` | Evaluates states in dependency order |
| Rolling Fibonacci | Does not store full table | `Θ(n)` | `Θ(1)` | Only needs previous two values |

This table assumes **`O(1)` integer addition** within non-overflowing bounds. If using arbitrary-precision integers for very large `n`, addition cost depends on bit length and must be re-analyzed.

Number of states ≠ number of calls ≠ total time. Merge sort makes a linear number of calls yet must merge at every level; naive Fibonacci makes an exponential number of calls yet each call only performs a few additions. Memoization reduces recomputations; it does not automatically make every problem `O(n)`.

## 12. More Examples of Overlapping Subproblems

### 12.1. Counting Paths on a Grid

Given an `R × C` grid where you can only move right or down, let `ways(r, c)` be the number of paths from cell `(r, c)` to the destination with the grid and target fixed:

~~~text
ways(r,c) = ways(r+1,c) + ways(r,c+1)
~~~

A cell can be reached from multiple branches of the recursion tree. The number of paths onward from the **same cell** is the same state, so it can be cached by `(r, c)`. Computing each cell once with `O(1)` transitions gives `O(RC)` time and `O(RC)` table space. Base cases, out-of-bounds edges, obstacles, and path constraints must be defined properly; if the target cell or obstacles change, the old cache may become invalid.

### 12.2. 0/1 Knapsack

Let `best(i, capacity)` be the optimal value when considering items from index `i` onward with remaining capacity `capacity`. One branch taking an item and another skipping an item can **reach the exact same `(i, capacity)` pair** along different paths. With `n` items, integer capacity `W`, and constant transitions per state, standard DP has `O(nW)` states and pseudo-polynomial time, and `O(nW)` space if storing the full table.

Caching solely by `i` is **wrong** because the same `i` with different remaining capacities yields different results. Not every dataset causes heavy overlap across branches; it depends on which states are actually visited.

### 12.3. Matrix-Chain Multiplication

Finding how to parenthesize multiplying `n` matrices with the fewest scalar multiplications commonly uses the state `m(i, j)`: the optimal cost to multiply matrices `i` through `j`. When trying split points `k`, many choices depend on the **same sub-intervals `(i, j)`**. Pure divide and conquer would recompute many intervals; DP solves each interval state once.

With `n` matrices, there are `O(n²)` intervals and each interval tries up to `O(n)` split points, yielding standard `O(n³)` time and `O(n²)` space. This is an example where the recurrence *splits the problem* yet states *overlap across choices*, distinct from Merge sort which has one fixed split per range.

## 13. Choosing a Solution and Common Mistakes

Practical workflow:

1. **Write the exact state definition.** Which parameters determine the outcome? What external data must stay fixed?
2. **Draw the call tree for small `n`.** Label nodes with states, not just element values.
3. **Spot repeated states.** Do two branches invoke the exact same subproblem `S` or merely process different regions?
4. **Write the recurrence and base cases.** Does every dependency edge move to a smaller state or follow a valid evaluation order?
5. **Count states and transitions.** Total DP time is usually the sum of work across processed states, not just "recursion depth".
6. **Choose memoization or tabulation.** Weigh visited state count, table enumeration, stack depth, and memory.
7. **Optimize if possible.** Collapsing an `n`-cell table into two variables is valid only when older states are no longer needed by the recurrence.
8. **Test correctness before benchmarking.** Alternative algorithms must agree on the same input domain.

Common pitfalls:

- **Two recursive calls → assume overlap.** False for Merge sort: the two halves are distinct ranges.
- **Two ranges hold equal values → share the same cache key.** False if the true state includes position or other context.
- **Memoization always yields `O(n)`.** False: state count can be `O(n²)`, `O(nW)`, or too large to store.
- **Caching with missing key parameters.** For example, knapsack cannot omit `remainingCapacity`.
- **Assuming independent subproblems need no combine step.** Merge sort still pays `Θ(n)` at each parent merge.
- **Ignoring cache validity.** Mutating data mid-run or having side effects can make cached values stale.
- **Forgetting stack and auxiliary arrays.** Memoized Fibonacci needs both table and stack; Merge sort needs `scratch`.
- **Assuming divide and conquer always has `O(log n)` depth.** Unbalanced splits can reach `O(n)` depth.
- **Benchmarking naive Fibonacci on too large `n`.** Call counts explode; bound `n` and switch to DP where appropriate.
- **Confusing helper call count with newly computed states.** A cache hit is still a function call, just without expanding the subtree.
- **Confusing optimization problems with counting problems.** "Optimal substructure" matters for optimization DP; counting problems need a sound counting recurrence without forcing optimization terminology.
- **Leaving cyclic recursion unhandled.** Plain memoization does not fix a recurrence lacking termination conditions.

## 14. Test Plan and Exercises

### Required Tests

| Scenario | Expected Result |
| --- | --- |
| Merge sort `[8,3,5,3,9,1]` | `[1,3,3,5,8,9]` |
| Merge sort `[]` | `[]` |
| Merge sort `[5]` | `[5]` |
| Merge sort `[-3,2,0,-3]` | `[-3,-3,0,2]` |
| Merge sort `null` input | `NullPointerException` |
| Merge sort | Leaves input unchanged |
| Fibonacci `F(0)`, `F(1)` | `0` and `1` |
| Fibonacci `F(10)` | `55` across all three methods |
| Fibonacci `F(50)` | `12586269025` with memo/rolling |
| Fibonacci `F(92)` | `7540113804746346429` with `long` |
| Fibonacci negative `n` | `IllegalArgumentException` |
| Fibonacci `n > 40` in naive version | `IllegalArgumentException` |
| Fibonacci `n > 92` in memo/rolling versions | `IllegalArgumentException` |
| `F(10)` stats in example | naive `177` calls; memo `19` calls and `9` computed |

For Merge sort, generate small arrays with negatives, positives, and duplicates and compare against `Arrays.sort` on a copy; verify the original array is untouched. For Fibonacci, test memo and rolling for `n = 0..92`; only test naive on small `n` to avoid exponential work.

### Practice Questions

1. For `n = 8`, how many nodes/calls does Merge sort generate when every range of length ≥ 2 splits in two? Do the halves at any node overlap?
2. Draw the `F(6)` call tree; mark states `F(k)` that appear multiple times. How many **distinct state values** exist compared to the total number of calls?
3. If memoized Fibonacci only caches even `n` while always recomputing odd `n`, what happens to total work?
4. When you only need `F(n)`, why can the DP table be reduced to two variables? When needing to reconstruct the entire sequence `F(0)..F(n)`, why can you not return just two variables?
5. For knapsack, why is caching `best(i)` insufficient? Give two calls with the same `i` but different capacities.
6. For Matrix-chain multiplication, why does the recurrence look like divide and conquer yet still require storing `m(i, j)` states to avoid duplicate work?

## 15. Summary Checklist

- [ ] Defined the **subproblem state** with all sufficient parameters?
- [ ] Distinguished **disjoint ranges** from **truly overlapping states**?
- [ ] Do multiple branches recompute the exact same result?
- [ ] Written the recurrence, base cases, and termination proof?
- [ ] For divide and conquer, included the **combine** cost at parent levels?
- [ ] If memoizing, does the cache key carry all necessary info and stay deterministic per key?
- [ ] If tabulating, does evaluation order respect all dependencies?
- [ ] Counted both the number of states and the work per state?
- [ ] Accounted for all auxiliary memory including cache, scratch arrays, and stack?
- [ ] Guarded against invalid inputs and numeric overflow?
- [ ] Tested correctness on small inputs before measuring performance?

**Conclusion:** independent subproblems are usually best solved directly and combined, like the disjoint ranges of Merge sort. Overlapping subproblems must be recognized by **identical mathematical state**, like `F(k)` across Fibonacci branches; in those cases memoization or tabulation prevents recomputation. What drives the choice is not the branching factor at each node, but **the number of distinct states, dependency structure, work per state, and memory budget**.
