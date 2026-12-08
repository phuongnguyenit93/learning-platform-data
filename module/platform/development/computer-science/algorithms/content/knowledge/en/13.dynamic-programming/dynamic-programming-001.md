# Overlapping Subproblems and Optimal Substructure

## 1. Two Foundational Properties of Dynamic Programming

**Dynamic programming (DP)** solves a large problem by identifying **subproblem states**, expressing the relationships among them, and **storing results** so that the same state is not solved repeatedly. Two concepts commonly associated with DP are:

1. **Overlapping subproblems:** multiple computation branches require the result of **an identical substate**. Without storing results, that state is recomputed repeatedly.
2. **Optimal substructure:** for an optimization problem, the optimal value or solution of a larger state can be constructed from the **optimal values or solutions** of smaller states according to a proven-correct transition.

The two properties serve **different roles**:
- Overlapping is the reason why **memoizing/reusing results** yields a time advantage.
- Optimal substructure explains why we can **formulate an optimal recurrence** from subproblems instead of enumerating all global solutions.
- Having "many subproblems" alone does not prove overlap. Having "optimal substructure" alone does not imply that any **greedy rule** is correct.

DP is also used for **counting** and **decision** problems, not just optimization. In those cases, the core requirement is having a **correct recurrence and reusable states**; it is not necessarily called "optimal" substructure. Fibonacci is a classic example of **overlap and memoization**, though not itself an optimization problem.

## 2. State: What Does "Same Subproblem" Mean?

A **DP state** must fully describe the information that determines the answer for the remaining part. Two calls represent the **same state** when all information that can affect valid choices and their outcomes is identical.

Examples:
- Fibonacci: the state is the number `n`; two calls to `F(5)` genuinely ask for the exact same value.
- 0/1 knapsack: the state can be **(i, c)**, meaning items from the prefix of the first `i` items are available and remaining capacity is `c`. Two situations with the same `c` but different `i` are **not** necessarily the same subproblem.
- Longest common subsequence (LCS): the state **(i, j)** gives the LCS length of two prefixes/suffixes bounded by `i` and `j`. Having the same `i` with a different `j` is not enough to determine the answer.

A state with too little information causes us to **conflate** distinct subproblems; the cache then returns an answer for the wrong context. A state with redundant information can still be correct, but it bloats the state space, complicates proofs, and wastes memory.

Ask two questions:
- Given only these state parameters, can every subsequent step be decided correctly?
- When encountering the same parameter tuple in another computation branch, is it guaranteed that the set of remaining choices and the optimal/counted result are **identical**?

If either answer is no, redesign the state before writing the DP formula.

## 3. Overlap Through the Fibonacci Recursion Tree

The Fibonacci sequence has:

\[
F(0)=0,\quad F(1)=1,\quad F(n)=F(n-1)+F(n-2)\quad(n\ge2).
\]

A direct recursive function calls `F(n−1)` and `F(n−2)`, and each call spawns two more branches. For `F(5)`, the call tree has the form:

~~~text
F(5)
├─ F(4)
│  ├─ F(3)
│  │  ├─ F(2)
│  │  └─ F(1)
│  └─ F(2)
└─ F(3)
   ├─ F(2)
   └─ F(1)
~~~

In this tree with leaves elided, `F(3)` appears twice and `F(2)` appears multiple times. They are **identical states**, not merely states of the same size.

The **call tree** can contain many repeated nodes, whereas the **state dependency graph** only has vertices `F(0), F(1), ..., F(n)`: a total of `n+1` states. For `n=10`:
- Naive recursion computes `F(10)=55` with **177 calls** when counting base-case calls as well.
- Memoization still returns `F(10)=55`, but there are only **11 distinct states**, each newly computed at most once; the number of function entries in the Java example below is **19** because some calls return immediately from the cache.

Complexity:
- Naive recursion: \(\Theta(\varphi^n)\) time, where \(\varphi=(1+\sqrt 5)/2\), and `O(n)` stack space. This is the growth rate of the number of calls in the standard formula.
- Memoization: **O(n)** time, `O(n)` cache, and `O(n)` stack space.
- Tabulation: **O(n)** time, `O(n)` array; keeping only the previous two numbers even yields `O(1)` auxiliary space if sequence reconstruction is not needed.

**Note:** `F(n)` is a value-defining recurrence, not a problem asking for the "best" solution. This example demonstrates the benefit of **eliminating repeated computation**, not optimal substructure for an optimization problem on its own.

## 4. Overlap Differs from Ordinary Divide-and-Conquer

Many divide-and-conquer algorithms also have recursion trees, but the nodes in the tree are not necessarily repeated states.

**Merge sort** on an array splits the range `[l, r)` into two disjoint ranges, sorts each range, and merges them. Each **specific index range** appears once in the standard recursion tree; two ranges with the same number of elements at different positions are **not the same state**. If you cache by segment length, the sorted result of one segment cannot be reused for another just because both have length 5.

**Recursive Fibonacci**, by contrast, calls the exact same `F(k)` from different branches, so caching by `k` is valid.

| Algorithm / Problem | Decomposes into subproblems? | Is the same state requested repeatedly? | Role of caching |
|---|---|---|---|
| Naive recursive Fibonacci | Yes | Yes, very frequently | Reduces exponential time to linear |
| Merge sort on distinct position ranges | Yes | Usually no in a standard tree | Memoizing segments usually does not help |
| 0/1 knapsack by `(i,c)` | Yes | Multiple paths can reach the same `(i,c)` | Cache avoids re-exploring states |
| LCS by `(i,j)` | Yes | Multiple branches can revisit `(i,j)` | DP reduces repeated search to `O(mn)` |
| Binary search | Yes, usually takes only one branch | No repeated subcalls in a standard run | Memoization usually offers no benefit |

**Do not reason from tree shape alone:** having two calls of the same size does not mean the data/context is the same. You must compare **state keys**.

## 5. Optimal Substructure: What Must Be Proven

For an **optimization** problem, we say it has optimal substructure when the optimal value of a state can be determined from the optimal values of smaller states, after exhaustively classifying all valid choices at the current step.

A typical formula:

\[
OPT(s)=\operatorname{best}_{a\in Actions(s)}
\bigl(cost(s,a)+OPT(next(s,a))\bigr),
\]

where `best` is `min` or `max` depending on the objective. This formula is valid only if:
1. **Choice coverage:** every feasible solution belongs to at least one considered case `a`.
2. **Complete description of the remainder:** `next(s,a)` contains all information affecting subsequent choices.
3. **Valid optimal replacement:** if a global solution chooses `a` but uses a suboptimal sub-solution, we can replace the remainder with an optimal sub-solution **without violating other constraints**.
4. **Correct base cases and termination:** each step relies on smaller states or an acyclic dependency order.

Part 3 is the core of the **cut-and-paste argument**: suppose an optimal global solution contains a suboptimal sub-solution; replacing the sub-solution with a better one improves the global solution, contradicting optimality—**but replacement is only permitted** if all interactions with the outside part are encoded in the state.

Therefore, "optimal substructure" should not be stated vaguely for arbitrary state choices. The same problem may **fail** to have a valid recurrence under an impoverished state, yet have a valid recurrence once sufficient conditions are placed into the state.

### Not Equivalent to Greedy

Optimal substructure lets us compare alternatives using a `min`/`max` formula. It does **not** guarantee that the most immediately profitable choice leads to the optimum. The 0/1 knapsack problem in the next section has optimal substructure and uses DP, yet picking items in decreasing order of value-to-weight ratio is **not always optimal**.

To use greedy, you must prove that a **specific choice can be locked in** as part of an optimal solution. DP typically retains **multiple choices at each state** and uses a recurrence to compare their values.

## 6. Optimization Example: 0/1 Knapsack

### 6.1. Problem Statement and State

There are `n` items; item `i` has weight \(w_i>0\) and value \(v_i\ge0\). Each item may be chosen **0 or 1 time**. The knapsack holds at most `W` units of weight. The objective is to maximize total value.

Choose the state:

\[
DP[i][c]=\text{maximum value when considering only the first i items, with capacity c}.
\]

Domain: \(0\le i\le n\), \(0\le c\le W\). The `i`-th decision only needs to know the items before it and the remaining capacity; we do not need to store the entire set of chosen items because each item is considered exactly once by index `i`.

### 6.2. Recurrence and Base Cases

With zero items or capacity 0 (since all \(w_i>0\)), the maximum value is 0:

\[
DP[0][c]=0,\qquad DP[i][0]=0.
\]

For item `i` (1-indexed in the formula), there are exactly two groups of solutions:
- **Skip** item `i`: the best value is \(DP[i-1][c]\).
- **Take** item `i` (only when \(w_i\le c\)): the best value is \(v_i+DP[i-1][c-w_i]\).

Hence:

\[
DP[i][c]=
\begin{cases}
DP[i-1][c], & w_i>c,\\
\max\bigl(DP[i-1][c],\, v_i+DP[i-1][c-w_i]\bigr),& w_i\le c.
\end{cases}
\]

### 6.3. Why Does Optimal Substructure Hold?

Consider an optimal solution for `DP[i][c]`.
- If item `i` is not taken, that solution uses only the first `i−1` items. If this part were not optimal for `DP[i−1][c]`, we could replace it with an optimal one and increase the global value—a contradiction.
- If item `i` is taken, removing it leaves a subset of the first `i−1` items with total weight at most `c−w_i`. If the remaining subset were not optimal for `DP[i−1][c−w_i]`, we could replace it with a better subset and add item `i` back, remaining valid because enough capacity remains. Contradiction.

The two cases cover every solution; taking `max` yields the optimal value. **Key point:** the remainder of the problem is completely determined by `(i−1, new capacity)`.

### 6.4. Why Can Subproblems Overlap?

A recurrence branch chooses "take" or "skip" for each item. Different sequences of choices can lead to the same pair **(i,c)**, especially when multiple items share weights or multiple combinations achieve the same total weight. Without caching results, recursion recomputes state `(i,c)` even though the optimization question for that state is unchanged.

There are at most \((n+1)(W+1)\) states, each using `O(1)` transitions. With a 2D DP table, time is **O(nW)** and space is **O(nW)**; if only the optimal value is needed, a 1D array gives `O(W)` space.

**Important complexity note:** `O(nW)` is **pseudo-polynomial** when `W` is represented in binary: the bit length of `W` is only `O(log W)`, so `O(nW)` is not polynomial time in the **number of input bits** when `W` can be very large.

### 6.5. Example Table

Given items indexed `0..3`:

| Index | Weight | Value |
|---|---:|---:|
| 0 | 2 | 3 |
| 1 | 3 | 4 |
| 2 | 4 | 5 |
| 3 | 5 | 8 |

Capacity `W=8`. The optimal result is **12**, achieved by choosing items **1 and 3** (weight `3+5=8`, value `4+8=12`).

Sorting by value-to-weight density and greedily taking whole items has no correctness proof for 0/1 knapsack. In the classic counterexample with capacity 50 and items `(10,60)`, `(20,100)`, `(30,120)`: density greedy takes the first two items for 160, whereas choosing the last two yields 220. DP is correct because it evaluates both take and skip cases at each state.

### 6.6. Space Optimization Must Preserve the Update Direction

With the 0/1 knapsack recurrence, the 2D table uses **row `i−1`** to compute row `i`. When compressing to a single array `DP[c]`, `c` must be iterated **downward** from `W` to `w_i` so that `DP[c−w_i]` still belongs to the state before item `i` was considered. Iterating upward can accidentally reuse item `i` multiple times, turning the problem into **unbounded knapsack**.

Do not optimize memory before clearly understanding state dependencies. If you need to reconstruct the chosen items, a full table or separate decision data is usually easier to implement correctly.

## 7. Second Optimization Example: Longest Common Subsequence

Given two strings `A` of length `m` and `B` of length `n`. The **longest common subsequence (LCS)** is the longest sequence of characters common to both strings, not required to be contiguous, while preserving relative order. LCS differs from **longest common substring**, which requires contiguous characters.

Choose:

\[
DP[i][j]=\text{length of the LCS of } A[0..i) \text{ and } B[0..j).
\]

Base case: if either prefix is empty, the LCS has length 0.

\[
DP[0][j]=DP[i][0]=0.
\]

For \(i,j>0\):
- If \(A[i-1]=B[j-1]\), there exists an optimal LCS ending with that common character; dropping the last character leaves the problem on the two shorter prefixes:

\[
DP[i][j]=1+DP[i-1][j-1].
\]

- If the two last characters differ, a common LCS cannot use **both** last characters in the same matching step. At least one of the two last characters is unused, so:

\[
DP[i][j]=\max(DP[i-1][j],DP[i][j-1]).
\]

**Overlap:** when the last characters differ, the two recurrence branches split again, and many paths can reach the same state `(i,j)`. Memoization or a 2D table computes each index pair only once.

**Optimal substructure:** the formula covers the cases corresponding to using or skipping the last characters, and the prefix of an optimal LCS must have optimal length in the remaining state; otherwise, it could be replaced with a longer subsequence while preserving valid order.

The number of states is \((m+1)(n+1)\), each computed in `O(1)`, so time is `O(mn)` and space is `O(mn)` if the full table is stored. If only the length is needed, memory can be reduced to `O(min(m,n))` using two rows or one row carefully. If the **actual LCS string must be reconstructed**, you must retain sufficient traceback information or use an appropriate divide-and-conquer strategy.

For example, `A="ABCDGH"` and `B="AEDFHR"` have an LCS `"ADH"` of length 3. The LCS solution may **not be unique**; the DP recurrence determines the optimal length, while traceback requires a tie-breaking rule when multiple choices achieve the same length.

## 8. Memoization and Tabulation: Same States, Two Evaluation Schedules

### 8.1. Top-Down Memoization

Write the recurrence directly from the mathematical definition and maintain a cache keyed by state:
1. If the state is already computed, return the cached value.
2. If it is a base state, return the base answer.
3. Compute from substates, store the result, and return it.

For Fibonacci, cache by `n`. For knapsack, cache by `(i,c)`. For LCS, cache by `(i,j)`. If a state has a **valid value of 0**, do not use `0` to indicate "uncomputed" unless you maintain a separate boolean array; otherwise, states whose answer is `0` will be recomputed.

Advantages: code mirrors the recurrence and only computes states actually requested. Limitations: deep recursion can cause a `StackOverflowError`; recursion and cache lookups also incur overhead.

### 8.2. Bottom-Up Tabulation

Build a table and compute in an order such that **all dependent states already have results** before being used:
- Fibonacci: `F(0), F(1), F(2), ..., F(n)`.
- Knapsack: `i` from `1` to `n`, and for each `i` compute all capacities `c`.
- LCS: `i` from `1` to `m` and `j` from `1` to `n`; each cell depends on the top, left, and top-left diagonal cells.

Advantages: no recursive call stack needed; easy to optimize memory by dependency layer and reuse computations. Limitations: may compute many states that are not actually needed; easy to get wrong if iterated in the wrong order.

**Dependency graph:** each state is a vertex, with edges from state `s` to the substates that `s` needs. If the graph is acyclic, bottom-up computation can follow a **topological order opposite the dependency direction** (required predecessors are computed first). Top-down memoization and bottom-up tabulation operate on the same state graph, differing only in **evaluation order and how results are stored**.

If a recurrence has cyclic dependencies without a cycle-handling rule, naive recursive memoization can run indefinitely. In that case, revisit the state model or use an appropriate algorithm for cyclic relations; do not assume every stateful formula automatically yields a viable DP.

## 9. Standalone Java 17+ Example

The program contains three examples to clearly distinguish:
1. Fibonacci: **overlapping subproblems** and memoization benefits; both approaches give the same value, but the call counts differ.
2. 0/1 knapsack: **optimal substructure** with take/skip item cases; bottom-up table and traceback of chosen item indices.
3. LCS: **optimal substructure and overlap** on prefix pairs `(i,j)`.

Save as **`DpPropertiesDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

public final class DpPropertiesDemo {
    private DpPropertiesDemo() {
    }

    private static long fibNaive(int n, long[] calls) {
        calls[0]++;
        if (n <= 1) {
            return n;
        }
        return fibNaive(n - 1, calls) + fibNaive(n - 2, calls);
    }

    private static long fibMemo(int n, long[] memo, long[] calls) {
        calls[0]++;
        if (memo[n] != -1L) {
            return memo[n];
        }
        if (n <= 1) {
            memo[n] = n;
            return n;
        }
        memo[n] = fibMemo(n - 1, memo, calls)
                + fibMemo(n - 2, memo, calls);
        return memo[n];
    }

    record KnapsackResult(long bestValue, List<Integer> chosenIndices) {
    }

    private static KnapsackResult knapsack(
            int[] weights, int[] values, int capacity) {
        if (weights == null || values == null
                || weights.length != values.length || capacity < 0) {
            throw new IllegalArgumentException("Invalid knapsack data");
        }

        int n = weights.length;
        for (int i = 0; i < n; i++) {
            if (weights[i] <= 0 || values[i] < 0) {
                throw new IllegalArgumentException("Invalid item");
            }
        }

        long[][] dp = new long[n + 1][capacity + 1];
        for (int i = 1; i <= n; i++) {
            for (int c = 0; c <= capacity; c++) {
                long skip = dp[i - 1][c];
                long best = skip;

                if (weights[i - 1] <= c) {
                    long take = Math.addExact(
                            dp[i - 1][c - weights[i - 1]],
                            (long) values[i - 1]);
                    best = Math.max(best, take);
                }
                dp[i][c] = best;
            }
        }

        List<Integer> chosen = new ArrayList<>();
        int c = capacity;
        for (int i = n; i >= 1; i--) {
            if (dp[i][c] != dp[i - 1][c]) {
                chosen.add(i - 1);
                c -= weights[i - 1];
            }
        }
        Collections.reverse(chosen);
        return new KnapsackResult(dp[n][capacity], chosen);
    }

    private static int lcsLength(String a, String b) {
        if (a == null || b == null) {
            throw new IllegalArgumentException("Null string");
        }

        int[][] dp = new int[a.length() + 1][b.length() + 1];
        for (int i = 1; i <= a.length(); i++) {
            for (int j = 1; j <= b.length(); j++) {
                if (a.charAt(i - 1) == b.charAt(j - 1)) {
                    dp[i][j] = 1 + dp[i - 1][j - 1];
                } else {
                    dp[i][j] = Math.max(dp[i - 1][j],
                            dp[i][j - 1]);
                }
            }
        }
        return dp[a.length()][b.length()];
    }

    public static void main(String[] args) {
        int n = 10; // F(n) fits in long for 0 <= n <= 92.
        long[] naiveCalls = {0L};
        long naive = fibNaive(n, naiveCalls);

        long[] memo = new long[n + 1];
        Arrays.fill(memo, -1L);
        long[] memoCalls = {0L};
        long cached = fibMemo(n, memo, memoCalls);

        System.out.println("Fibonacci naive n=10: "
                + naive + ", calls=" + naiveCalls[0]);
        System.out.println("Fibonacci memo n=10: "
                + cached + ", calls=" + memoCalls[0]);

        KnapsackResult best = knapsack(
                new int[] {2, 3, 4, 5},
                new int[] {3, 4, 5, 8},
                8);
        System.out.println("Knapsack maximum: " + best.bestValue());
        System.out.println("Knapsack picks (0-based): "
                + best.chosenIndices());

        System.out.println("LCS length: "
                + lcsLength("ABCDGH", "AEDFHR"));
        System.out.println("Knapsack empty: "
                + knapsack(new int[] {}, new int[] {}, 8).bestValue());
        System.out.println("LCS with empty: "
                + lcsLength("", "ABC"));
    }
}
~~~

Compile and run with **JDK 17** or newer:

~~~bash
javac DpPropertiesDemo.java
java DpPropertiesDemo
~~~

**Exact stdout:**

~~~text
Fibonacci naive n=10: 55, calls=177
Fibonacci memo n=10: 55, calls=19
Knapsack maximum: 12
Knapsack picks (0-based): [1, 3]
LCS length: 3
Knapsack empty: 0
LCS with empty: 0
~~~

**Interpretation and code limitations:**
- **Fibonacci:** each function entry increments the counter once. With memoization, a state may be called again, but the cache prevents recomputation. The `memo` array is initialized to `−1` because all `F(n)` values in the example range are nonnegative; if caching a problem where `−1` is a valid answer, use a separate computed flag mechanism.
- **Fibonacci overflow:** Java `long` represents `F(n)` accurately only up to `n=92`. For larger `n`, use `BigInteger` or an overflow check. The two recursive functions above only demonstrate `n=10`; when reusing them, validate that `n` is nonnegative and within numeric limits.
- **Knapsack:** `Math.addExact` surfaces `long` overflow explicitly rather than silently producing wrong answers. Table space is `O(nW)`; a value of `0` is valid and is not confused with "uncomputed" because this is **bottom-up**. During traceback, if `dp[i][c]==dp[i−1][c]`, this implementation chooses to **skip** item `i`, giving a deterministic tie-breaking rule.
- **LCS:** the example uses ASCII letters. `charAt` operates on **UTF-16 `char`** units and does not automatically handle surrogate pairs or complex Unicode grapheme clusters; if LCS by code point or grapheme is needed, convert how strings are segmented to match the problem definition.
- **Empty cases:** zero items gives a knapsack result of `0`; LCS with an empty string gives `0`. The sample is limited by the state count fitting in memory and is not optimized for huge `W` or huge strings.

## 10. When to Use DP, and Accurate Cost Analysis

A DP evaluation workflow:

**Step 1 — Define what a state outputs.** Write a domain-meaningful definition: `DP[i][c]` is the maximum from the first `i` items with capacity `c`, not just "`dp` has two dimensions."

**Step 2 — Choose sufficient decision information.** Future options and constraints must depend only on that state. If they depend on unrecorded history, the state is insufficient.

**Step 3 — Partition all valid choices.** Take/skip, match/mismatch, next step... Do not omit valid choices or include infeasible ones.

**Step 4 — Prove the transition.** For optimization, prove optimal substructure: a suboptimal sub-solution can be replaced by a better one without breaking the global solution. For counting problems, prove that cases do not double-count and cover all possibilities.

**Step 5 — Identify base cases and dependency order.** A table must compute smaller states first; memoization must have base cases and no cyclic dependencies.

**Step 6 — Count states and transitions.** If there are `S` states and each state checks at most `A` transitions, time is typically `O(S·A)` plus data setup/traceback cost; space corresponds to cache or table size. Do not say `O(n)` merely because there are `n` rows if each row iterates over `W` capacities.

**Step 7 — Choose top-down or bottom-up.** If few states are reachable and branching is sparse, memoization can save work. If nearly all states are needed, tabulation is usually clearer and avoids deep stacks.

**Step 8 — Optimize only after correctness.** Compress the table only after understanding dependencies; choose the right loop direction when using one row. If a **concrete solution** must be built, retain enough information for traceback rather than returning only the optimal value.

### Comparison Across Examples

| Problem | State | Overlap | Recurrence / Objective | Typical DP Time |
|---|---|---|---|---|
| Fibonacci | `n` | Yes, many calls to the same `F(k)` | Sum of two previous values, non-optimization | `O(n)` |
| 0/1 knapsack | `(i,c)` | Branches can revisit the same state | Max of taking and skipping an item | `O(nW)` |
| LCS | `(i,j)` | Branches can revisit the same index pair | Max of skipping either char or extending a match | `O(mn)` |
| Counting grid paths moving only down/right | `(r,c)` | Paths can reach the same cell | Sum of ways from top and left | `O(RC)` |
| Standard merge sort on position ranges | `(l,r)` | Typically does not revisit the same range | Split in half, sort halves, merge | `O(n log n)`, no memo needed |

Grid path counting is an example of **non-optimization** DP. Without obstacles, we can set `ways[r][c]` to the sum of paths to the cell above and the cell to the left (handling table edges and initialization conditions). Summing different path groups is valid only because the two groups have **distinct final steps**, avoiding double-counting. With obstacles, the transition must exclude blocked cells.

## 11. Common Pitfalls

1. **Calling any recursion DP:** recursion is only control flow; without a cache or table, repeated computation still occurs.
2. **Assuming two calls of the same size are the same state:** two array segments at different positions have different data; caching by size is wrong.
3. **Omitting constraints from the state:** for example, in a **simple path** problem (no repeated vertices), the answer from vertex `v` also depends on already-visited vertices. Storing only `v` conflates different choice sets. A valid design may need `(v, visitedSet)`, though the state count can grow exponentially.
4. **Claiming optimal substructure without proving replacement:** you must explain why a better sub-solution can be substituted into the larger solution while remaining feasible.
5. **Confusing optimal substructure with greedy eligibility:** 0/1 knapsack has a valid DP, yet greedy by density fails.
6. **Using 0 as an "uncomputed" sentinel when 0 is a valid answer:** causes recomputation and can even behave wrongly in variants with special logic. Use a separate `visited`/`seen` flag or an out-of-range sentinel.
7. **Omitting base cases:** memoized recursion can recurse infinitely or access negative array indices.
8. **Filling the table in the wrong order:** using an uncomputed state or using values from the current item's pass instead of the previous pass.
9. **Compressing 0/1 knapsack while iterating capacity upward:** can reuse one item multiple times, changing the problem.
10. **Not checking overflow:** large Fibonacci values exceed `long`; path counts can exceed `int`/`long`; additive value maximization can overflow.
11. **Counting only states and forgetting transitions:** having `O(n²)` states where each considers `O(n)` choices yields `O(n³)` time.
12. **Confusing pseudo-polynomial with polynomial in input size:** `O(nW)` for knapsack is not `O(poly(n, log W))` when `W` is huge.
13. **Forgetting traceback:** if the problem asks for the item list or LCS string, computing only the length or value leaves the output incomplete.
14. **Assuming overlap alone makes DP correct:** caching only speeds up **the formula in use**; a wrong formula cached correctly still produces wrong results.
15. **Failing to distinguish min/max/counting:** optimization uses `max` or `min`; counting uses addition, but cases must be proven disjoint.

## 12. Testing and Counterexamples

You should test:
- **Base states:** `F(0)=0`, `F(1)=1`; knapsack with 0 items or 0 capacity; LCS with an empty string.
- **Known small values:** `F(10)=55`, example knapsack optimal `12`, `LCS("ABCDGH","AEDFHR")=3`.
- **Single item too heavy to fit:** knapsack takes nothing, value `0`.
- **Two items with equal weights:** avoid using one item twice when compressing the table.
- **Multiple co-optimal solutions:** verify the value and feasibility of the reconstructed solution rather than insisting on one specific index set unless a tie-breaker is specified.
- **Strings with repeated characters:** LCS is not simply character set intersection; sequence order is a constraint.
- **Repeated recursive branches:** count newly computed states and cache hits to confirm memoization helps.
- **Cross-checking against brute force for small `n`:** enumerate all item subsets (`2^n`), check total weight `≤ W`, and take the highest value; compare against the DP table. For small LCS, enumerate subsequences of one string and check whether they are subsequences of the other.

Do not treat matching outputs on a few test cases as a **proof** of DP correctness. Testing catches implementation bugs; proving correctness must rely on **state definition, choice coverage, and optimal replacement**.

### Counterexample of an Insufficient State

Consider the **simple path** problem (no repeated vertices) on a graph. When at vertex `v`, if vertex `u` was already visited in the history, `u` cannot be chosen in the next step; if unvisited, it can. Thus two walks reaching the same `v` with different visited sets are **not the same state** of the problem. Caching solely by `v` can produce solutions that reuse forbidden vertices, even though very few vertices are cached.

This does not prove "the problem cannot use DP"; it proves **a state containing only `v` is insufficient**. Using `(v, visitedSet)`, the recurrence can be valid, though it may require up to `O(V·2^V)` states. This is the trade-off between **state correctness** and **state count**.

## 13. Self-Check Exercises

**Question 1.** Does `F(8)` have overlapping subproblems? If so, what is the overlap?

**Answer:** Yes. In a naive recursion tree, the same `F(k)` can be called from multiple branches. Caching by `k` allows each `F(k)` to be computed at most once. Because Fibonacci is not an optimization problem, this example alone does not illustrate the definition of **optimal** substructure.

**Question 2.** Why cannot two merge sort calls on two segments of the same length 4 automatically be treated as the same state?

**Answer:** They cover different positions and elements; the sorted outputs of the two segments can differ. Equal size does not mean identical data/context.

**Question 3.** In 0/1 knapsack, why cannot we use the value of state `DP[i][c-w_i]` when choosing item `i`?

**Answer:** Because `DP[i][...]` may have already used item `i`; adding item `i` would use that item **twice**. We must use `DP[i−1][c−w_i]`, which considers only prior items.

**Question 4.** Does optimal substructure prove that picking the highest-density item is correct in 0/1 knapsack?

**Answer:** No. It permits taking the `max` between taking and skipping an item; it does not prove that locking in a specific choice is safe. The capacity-50 counterexample shows density greedy can yield 160 instead of 220.

**Question 5.** When does memoization typically avoid computing more states than tabulation?

**Answer:** When the initial query reaches only a small portion of the state graph and many other states are never touched. Memoization computes only requested states, whereas tabulation typically fills the entire designed table.

**Question 6.** Why might the LCS result for two strings not be unique even though the DP value is deterministic?

**Answer:** Multiple distinct subsequences can share the maximum length. The DP formula determines the **length**; choosing one subsequence during traceback may require a tie-breaking rule.

**Question 7.** Why cannot the state be just the vertex `v` for a simple-path problem?

**Answer:** Which vertices remain legal to visit depends on the set of visited vertices. Two arrivals at `v` with different `visitedSet` values have different valid choices; merging them via `cache[v]` is wrong.

**Question 8.** If a recurrence has overlapping states but fails to cover a valid choice, can memoization fix it?

**Answer:** No. Caching only stores results of the recurrence; you must fix the state definition and recurrence to cover all valid options properly.

**Key takeaway:** **Overlap** answers "which state results are being recomputed repeatedly?", while **optimal substructure** answers "why can an optimal solution for a larger state be built from optimal solutions of smaller states?" Define **sufficient states**, prove the **recurrence is correct**, and only then choose **memoization/tabulation** and optimize time and space.
