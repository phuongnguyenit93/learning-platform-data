# Existence, Counting, Minimization, and Maximization in Dynamic Programming

The same dataset and constraint system can give rise to **four distinct questions**: does a solution exist, how many solutions exist, what is the best solution minimizing a quantity, and what is the best solution maximizing a quantity. In **dynamic programming (DP)**, all four can share **the same state definition and transition choices**, while differing in **initialization**, **how branches are combined**, and **how unreachable states are represented**.

For example, given coins of denominations **1, 3, 4** with **unlimited supply**, aiming for sum **6**:

- **Existence:** can 6 be formed? **Yes**.
- **Counting:** how many *coin combinations* exist, ignoring order? **4** ways.
- **Minimization:** what is the fewest coins needed? **2 coins**, specifically `3+3`.
- **Maximization:** what is the most coins usable? **6 coins**, specifically `1+1+1+1+1+1`.

These four questions do not differ merely in the final `return` statement: they dictate **how DP merges paths reaching the same state**. This lesson covers the shared mental model, two classic settings (0/1 selection and unlimited selection), the distinction between combinations and ordered sequences, a runnable Java 17+ program, correctness proofs, and common pitfalls.

## 1. Distinguishing the Four Objectives

Let **S** be the set of all valid solutions, and **score(x)** be the objective value when optimizing.

| Question | Meaning | Result When No Solution Exists | Typical Combiner |
| --- | --- | --- | --- |
| **Existence / feasibility** | Is there at least one `x` in `S`? | `false` | `OR` |
| **Counting** | How many elements are in `S`? | `0` | Sum of ways |
| **Minimization** | `min score(x)` for `x` in `S` | Undefined / `+∞` sentinel | `min` |
| **Maximization** | `max score(x)` for `x` in `S` | Undefined / `−∞` sentinel | `max` |

When a **target state is reachable via multiple choices**, the combiner decides what to retain:

- For **existence**, **one** valid way suffices, so use `OR`.
- For **counting**, sum ways across branches **without double-counting**.
- For **minimization**, keep the smallest value among valid options.
- For **maximization**, keep the largest value among valid options.

**Subproblem states and transitions must be settled independently before picking a combiner.** Multiple objectives can share a state, though not every objective keeps the exact same state dimensions. Optimizing distinct item types used or enforcing ordering constraints, for instance, may require extra state dimensions.

### Accurate Values When No Solution Exists

Do not force one numeric value across all objectives:

- **Counting:** `0` accurately expresses "zero ways."
- **Min:** `0` is often a **valid** result (picking zero items), so `0` cannot arbitrarily mean "unreachable."
- **Max:** likewise, `0` can be valid. You can use `−1` if score is a nonnegative item count, or `−∞` in general models.
- **Existence:** `false` naturally marks unreachable states.

For `min`, use **`INF`** and ensure **costs are never added to `INF` before checking reachability**; adding `1` to `Integer.MAX_VALUE` overflows to negative numbers.

## 2. Starting from the State and Transition Model

A DP formula typically has the structure:

**`dp[state] = combine(dp[predecessor]` across valid choices`)`.**

From predecessor state **u**, taking a choice of cost **c** leads to successor state **v**. Updates for each objective:

~~~text
Existence:    reach[v] = reach[v] OR reach[u]

Counting:     ways[v]  = ways[v] + ways[u]

Minimization: min[v]   = min(min[v], min[u] + c)

Maximization: max[v]   = max(max[v], max[u] + c)
~~~

In the two optimization lines, adding **c** may be replaced by multiplication, adding reward, or another state update depending on `score`. The critical rule is **only use `u` if `u` is reachable**; counting adds only valid ways, while `min`/`max` must exclude unsolvable states.

Never assume "how many solutions exist" equals path count in **every** state graph without checking whether one solution corresponds to multiple paths. A transition model can **double-count** if different decision orders produce the same combination.

### Choosing Base Cases

Suppose we build a sum by selecting positive-weight elements, starting with nothing selected:

- Sum `0` **is reachable**: `reach[0] = true`.
- There is **one empty selection**: `ways[0] = 1`.
- Minimum and maximum elements to form sum `0` are **0**: `min[0] = max[0] = 0`.
- All positive sums start **unreachable**: `reach=false`, `ways=0`, `min=INF`, `max=−∞`.

The base case **`ways[0]=1`** is often mistakenly set to `0`. It does not claim a coin was picked: it represents **one empty choice** serving as the origin for building positive sums. Setting `ways[0]=0` can zero out every subsequent sum.

## 3. 0/1 Model: Each Element Selected at Most Once

Given `n` elements with positive integer weights **a[0],...,a[n−1]** and target sum **T ≥ 0**. Each element is **a distinct position**: either **skipped**, or **picked exactly once**.

Example **`a=[2,3,3,5]`**, `T=5`. The two `3`s occupy **two distinct indices**. Index sets summing to 5:

1. Pick element `5`.
2. Pick element `2` and the first `3`.
3. Pick element `2` and the second `3`.

Thus:

- **Existence:** `true`.
- **Count by index sets:** 3 ways.
- **Fewest elements:** 1 (pick `5`).
- **Most elements:** 2 (pick `2` and either `3`).

This example matters because **two equal values are two distinct input elements**. If a problem counts **multisets of values** instead of index sets, the answer differs; define "one way" explicitly.

### Two-Dimensional State

Let **dp[i][s]** be the result using **the first `i` elements** to form sum `s`, for `0 ≤ i ≤ n` and `0 ≤ s ≤ T`.

The new element has weight **w=a[i−1]**. Solutions for `dp[i][s]` partition into **two disjoint groups**:

- **Skip `w`:** use results from `dp[i−1][s]`.
- **Pick `w`:** valid only if `s≥w`, using `dp[i−1][s−w]` plus one element.

This yields four formulas:

**Existence:**

**`E[i][s] = E[i−1][s] OR (s≥w AND E[i−1][s−w])`.**

**Counting index sets:**

**`C[i][s] = C[i−1][s] + (s≥w ? C[i−1][s−w] : 0)`.**

**Minimum element count:**

**`Min[i][s] = min(Min[i−1][s], 1+Min[i−1][s−w])`** when `s≥w` and predecessor is reachable; otherwise take only the skip branch.

**Maximum element count:**

**`Max[i][s] = max(Max[i−1][s], 1+Max[i−1][s−w])`** under the same validity condition.

**Min/max here optimize the count of chosen elements**, not total weight: total weight is fixed at `T`.

### Why Are These Formulas Correct?

Every subset of `i` elements falls into **exactly one of two cases**: it contains the `i`-th element or it does not. These two sets are disjoint; removing the `i`-th element from any subset containing it leaves a valid subset of the first `i−1` elements summing to `s−w`. Hence:

- `OR` is right because at least one group having a solution suffices.
- Addition is right because the two groups are **disjoint** and exhaustive.
- `Min`/`max` are right because the overall optimal candidate must come from one of the two groups.

This is a **solution-space partition** proof. Partitioning guarantees counting does not duplicate solutions.

## 4. 0/1 Space Optimization: Scanning Sum Downward

The 2D table has `(n+1)(T+1)` states, using **O(nT)** space. When only final results are needed (no item reconstruction or prefix queries), **one array indexed by sum** uses `O(T)` cells per metric.

For each element `w`, update:

~~~text
for each value w in a:
    for s = T downto w:
        if state[s-w] is reachable:
            incorporate "pick w" into state[s]
~~~

**`s` must scan downward** so element `w` is not used more than once in the same pass.

Because `s−w < s` for `w>0`, while scanning `s` downward, `state[s−w]` still holds the result **before adding the current element**. That is the exact value needed for the "pick `w`" branch in 0/1.

Scanning upward lets `state[s−w]` already include `w` from earlier in the same pass, reusing it to update `state[s]`. That turns a 0/1 element into a **reusable** one, corrupting the problem into unbounded selection.

Example with **one element `a=[2]`**, `T=4`:

- Correct 0/1: cannot form `4` with a single `2`.
- Upward scan: reaches sum `2`, then from sum `2` reaches sum `4` using the same `2` again—wrong.

### Edge Cases

- No elements, `T=0`: exists=`true`, count=`1`, min=max=`0` since the empty set is a valid subset.
- No elements, `T>0`: exists=`false`, count=`0`, min/max undefined.
- `T=0` when all weights are positive: only the empty set exists, count=`1`.
- Equal values at **different positions** remain distinct choices when counting index sets.
- Zero or negative weights require separate modeling and handling. This lesson and demo **accept positive integers only** to keep sum indices and optimality arguments clean.

## 5. Unbounded Model: Unlimited Uses per Denomination

Change the spec: given **distinct positive integer denominations** `c₁,...,cₖ`, each usable arbitrarily many times. Given target `T`, **count coin combinations**, meaning **order of selection does not create a new way**.

With `c=[1,3,4]`, `T=6`:

| Combination (unordered) | Coin Count |
| --- | ---: |
| `1+1+1+1+1+1` | 6 |
| `3+1+1+1` | 4 |
| `3+3` | 2 |
| `4+1+1` | 3 |

Thus **4 combinations**, min coins **2**, max coins **6**.

Difference from 0/1: a coin type can be used repeatedly, so sum `s−c` is allowed to have already used the current coin type.

### Two-Dimensional Formulation: Skip Coin Type or Add One More Coin

Let **D[i][s]** be the result using only **the first `i` denominations** with unlimited uses each.

For denomination `cᵢ`:

- **Do not use `cᵢ`:** take from `D[i−1][s]`.
- **Use at least one `cᵢ`:** remove one `cᵢ` coin; the remainder is a combination summing to `s−cᵢ` **still allowed to use `cᵢ`**, so read **`D[i][s−cᵢ]`**, not `D[i−1][s−cᵢ]`.

For counting ways:

**`C[i][s] = C[i−1][s] + (s≥cᵢ ? C[i][s−cᵢ] : 0)`.**

For min/max coins, use the same two branches and add **1** when taking `cᵢ`. Existence uses `OR`.

Processing denominations in a fixed order encodes every combination by **the count used of each coin type**. Each combination appears exactly once, avoiding duplicate counts from different coin orderings.

### One-Dimensional Formulation: Scanning Sum Upward

~~~text
for each coin c in coins:             // iterate coin types
    for s = c .. T:                   // s increasing
        if state[s-c] is reachable:
            update state[s] from state[s-c] adding one coin c
~~~

Since `s−c < s`, scanning upward reuses results just updated with the same denomination, matching **unlimited reuse**. Nesting **coin type outer, sum inner** is part of the definition of **counting unordered combinations**.

For `min`/`max` and existence, the same loop order computes the right target. Yet when **counting**, swapping the loops changes **what is being counted**.

## 6. Counting Combinations vs. Counting Ordered Sequences

One of the easiest counting-DP mistakes is leaving **when two solutions are considered distinct** unstated.

With step sizes `1,3,4` summing to `6`:

- If order **does not matter**, combination `3+1+1+1` is **one way**, regardless of where `3` sits.
- If order **matters**, sequences `3+1+1+1`, `1+3+1+1`, `1+1+3+1`, `1+1+1+3` are **four distinct ways**.

Counting ordered sequences uses a different recurrence:

**`ordered[0]=1`**,

**`ordered[s] = sum of ordered[s−c]` over all types `c≤s`**, for `s` from `1` to `T`.

Pseudocode:

~~~text
ordered[0] = 1
for s = 1 .. T:                      // sum outer
    for each coin c:
        if c <= s:
            ordered[s] += ordered[s-c]
~~~

With `c={1,3,4}`, `T=6`:

- **Combinations:** `4`.
- **Ordered sequences:** **`9`**.

Specifically, the 9 sequences are one sequence of six `1`s, four placements of `3` in `{3,1,1,1}`, three placements of `4` in `{4,1,1}`, and one sequence `3,3`.

**Why does sum-outer count sequences?** Every sequence has a **last coin** of value `c`. Dropping the last coin leaves an ordered sequence summing to `s−c`. Grouping by last coin `c` partitions all sequences disjointly, allowing addition. This counts **ordered paths**, not coin multisets.

When a problem says "ways" without specifying order, re-read the description and samples before picking a formula. You cannot take one `ways` variable and swap the two `for` loops arbitrarily.

## 7. Java 17+: Four Objectives on the Same Transition Model

The program below implements:

- 0/1 selection: each input **position** used at most once; equal values at distinct positions remain distinct choices.
- Unlimited selection: each **denomination** reusable; distinct denominations are enforced to avoid double-counting the same coin type.
- Returns **`exists`**, **`ways`**, **`minItems`**, and **`maxItems`** simultaneously for sum `T`.
- Exact counting using **`BigInteger`**, avoiding `int`/`long` overflow.
- When `T` is unreachable, `minItems` and `maxItems` return **`−1`** (API boundary sentinel), while internal arrays track reachability explicitly.
- Includes **`countOrdered`** to contrast ordered sequences against combinations.

To keep the code concise and unambiguous, weights/denominations must be **positive integers**, and `T` nonnegative.

~~~java
import java.math.BigInteger;
import java.util.Arrays;
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;

public class FourDpObjectivesDemo {

    enum Mode { ZERO_ONE, UNBOUNDED }

    record Result(boolean exists, BigInteger ways,
                  int minItems, int maxItems) {}

    private static void checkInput(int[] values, int target,
                                   boolean requireDistinct) {
        Objects.requireNonNull(values, "values");
        if (target < 0 || target == Integer.MAX_VALUE) {
            throw new IllegalArgumentException("Invalid target");
        }

        Set<Integer> seen = new HashSet<>();
        for (int value : values) {
            if (value <= 0) {
                throw new IllegalArgumentException(
                        "All values must be positive");
            }
            if (requireDistinct && !seen.add(value)) {
                throw new IllegalArgumentException(
                        "Unbounded coin denominations must be distinct");
            }
        }
    }

    // State: whether sum s is reachable; how many ways;
    // minimum / maximum elements needed to form exact sum s.
    static Result solve(int[] values, int target, Mode mode) {
        Objects.requireNonNull(mode, "mode");
        checkInput(values, target, mode == Mode.UNBOUNDED);

        boolean[] exists = new boolean[target + 1];
        BigInteger[] ways = new BigInteger[target + 1];
        int[] min = new int[target + 1];
        int[] max = new int[target + 1];

        Arrays.fill(ways, BigInteger.ZERO);
        Arrays.fill(min, Integer.MAX_VALUE);
        Arrays.fill(max, -1);

        exists[0] = true;
        ways[0] = BigInteger.ONE;
        min[0] = 0;
        max[0] = 0;

        for (int value : values) {
            if (mode == Mode.ZERO_ONE) {
                // Descending scan: do not reuse current element.
                for (int s = target; s >= value; s--) {
                    relax(s, value, exists, ways, min, max);
                }
            } else {
                // Ascending scan: allow reusing same denomination.
                for (int s = value; s <= target; s++) {
                    relax(s, value, exists, ways, min, max);
                }
            }
        }

        return new Result(
                exists[target],
                ways[target],
                exists[target] ? min[target] : -1,
                exists[target] ? max[target] : -1);
    }

    private static void relax(int s, int value,
                              boolean[] exists, BigInteger[] ways,
                              int[] min, int[] max) {
        int previous = s - value;

        // Skip branches without a solution.
        if (!exists[previous]) {
            return;
        }

        exists[s] = true;
        ways[s] = ways[s].add(ways[previous]);
        min[s] = Math.min(min[s], min[previous] + 1);
        max[s] = Math.max(max[s], max[previous] + 1);
    }

    // Count ORDERED coin sequences; differs from combination count.
    static BigInteger countOrdered(int[] coins, int target) {
        checkInput(coins, target, true);

        BigInteger[] ways = new BigInteger[target + 1];
        Arrays.fill(ways, BigInteger.ZERO);
        ways[0] = BigInteger.ONE;

        for (int s = 1; s <= target; s++) {
            for (int coin : coins) {
                if (coin <= s) {
                    ways[s] = ways[s].add(ways[s - coin]);
                }
            }
        }

        return ways[target];
    }

    public static void main(String[] args) {
        int[] items = {2, 3, 3, 5};
        int[] coins = {1, 3, 4};

        System.out.println("0/1 [2,3,3,5], target 5: "
                + solve(items, 5, Mode.ZERO_ONE));
        System.out.println("0/1 [2,3,3,5], target 6: "
                + solve(items, 6, Mode.ZERO_ONE));

        System.out.println("Unlimited [1,3,4], target 6: "
                + solve(coins, 6, Mode.UNBOUNDED));
        System.out.println("Ordered [1,3,4], target 6: "
                + countOrdered(coins, 6));

        System.out.println("Unlimited [3,4], target 2: "
                + solve(new int[] {3, 4}, 2, Mode.UNBOUNDED));
        System.out.println("Unlimited [], target 0: "
                + solve(new int[] {}, 0, Mode.UNBOUNDED));
    }
}
~~~

Save to **`FourDpObjectivesDemo.java`**, compile, and run with **JDK 17 or newer**:

~~~bash
javac FourDpObjectivesDemo.java
java FourDpObjectivesDemo
~~~

Exact output per Java record formatting:

~~~text
0/1 [2,3,3,5], target 5: Result[exists=true, ways=3, minItems=1, maxItems=2]
0/1 [2,3,3,5], target 6: Result[exists=true, ways=1, minItems=2, maxItems=2]
Unlimited [1,3,4], target 6: Result[exists=true, ways=4, minItems=2, maxItems=6]
Ordered [1,3,4], target 6: 9
Unlimited [3,4], target 2: Result[exists=false, ways=0, minItems=-1, maxItems=-1]
Unlimited [], target 0: Result[exists=true, ways=1, minItems=0, maxItems=0]
~~~

### Analyzing Key Aspects of the Program

**`checkInput`:** rejects non-positive weights. In unbounded mode, two equal denominations represent **the same coin type**; to avoid double-counting combinations, distinct values are required. 0/1 mode **permits duplicate values** because two positions are distinct options.

**`solve`:** creates four state arrays over sums **0..T**. Initializes sum `0` as the valid base state; all others start unreachable.

**`relax`:** one shared update function highlights how the four objectives differ: **implicit `OR` via `exists`**, **summing ways**, **`min`**, and **`max`**. It extends only reachable predecessors, never adding to infinity or misusing `−1`.

**Downward sum scan in `ZERO_ONE`:** ensures `s−value` has not yet used the current element. The count reflects **index subsets**, not ordered sequences.

**Upward sum scan in `UNBOUNDED`:** allows using the current denomination multiple times. Because the outer loop goes coin-type by coin-type, every unordered combination is counted once.

**`countOrdered`:** switches loops to **sum outer, coins inner**. Each step appends a coin at the **end of a sequence**, so reorderings count separately.

**`Result`:** when no solution exists, `ways=0` and `exists=false`, while `minItems`/`maxItems`=`−1`. At `target=0`, the empty choice is a solution: `exists=true`, `ways=1`, `min=max=0`.

This program **does not reconstruct the chosen item list**, returning only the four aggregate metrics. Printing an optimal selection requires saving decision data or tracing back on a sufficiently informative table; having `min`/`max` alone does not yield the explicit items.

## 8. Complexity and Way-Count Growth

With `n` values/coin types and target `T`:

- There are `n` passes.
- Each pass scans at most `T+1` sums.
- State checks/transitions take **O(nT)**.
- All four state arrays have length `T+1`, giving **O(T)** **DP cells**.

However, **`BigInteger` holds arbitrary-precision integers**. Adding two `BigInteger`s is not necessarily `O(1)` at bit level. When counts grow huge, actual time and memory also depend on the **binary representation length** of `ways`. Thus **O(nT)** counts **transitions and additions** in a unit-cost arithmetic model, not a tight bit-complexity bound for all inputs.

If only **existence** is needed, use `boolean[]` or a bitset; no `BigInteger` is required. If only **`min`** is needed, drop count/max arrays. Keeping all four suits multi-objective queries or side-by-side demonstration.

### When to Use Modular Integers

Many counting problems have huge answers and ask for **`ways modulo M`**, such as a large prime. Then:

**`ways[s] = (ways[s] + ways[predecessor]) mod M`.**

Be careful: **`ways[s] mod M = 0` does not imply unreachability**. The true count could be `M` or a multiple of `M`. If you need both **existence** and modular count, keep a **separate `exists` array** rather than testing `waysModulo[s] > 0`.

When counts are gigantic yet only existence is required, boolean DP is substantially cheaper than exact counting.

## 9. Optimizing Cost or Reward: Beyond Counting Elements

In the coin example, each pick costs **1** because we count coins. Yet DP `min`/`max` can optimize other quantities:

- **Minimum cost** to reach a state: add edge/choice cost and take `min`.
- **Maximum profit** under a budget: add profit and take `max`.
- **Minimum steps** from start to target.
- **Maximum score** from non-conflicting selections.
- **Minimum completion time** respecting valid transitions.

For **0/1 knapsack**: item `i` has weight `wᵢ` and profit `vᵢ`; capacity `B`. If `dp[i][b]` is **maximum profit with weight at most `b`**, the recurrence is:

**`dp[i][b] = max(dp[i−1][b], vᵢ + dp[i−1][b−wᵢ])`** when `b≥wᵢ`.

Base cases are `dp[0][b]=0` for all `b≥0` because empty selection is valid under **at most `b`**. Changing the definition to "weight **equal to `b`**" forces base `dp[0][0]=0` with `b>0` unreachable. **Changing "`≤ B`" to "`= B`" alters the base cases.**

For **minimization**, similarly separate "exact target" from "at least target." Ambiguous state definitions are the leading cause of syntactically clean `min`/`max` code solving the wrong problem.

## 10. Unbounded Maxima and Infinite Counts

With **positive integer** denominations, reaching sum `T` uses at most **`T / minCoin`** coins. Hence the maximum coin count is **finite**. Positivity also forces transitions to increase sum, creating an acyclic scan direction.

If **weight `0`** items were permitted, you could add a `0`-coin indefinitely while keeping sum `T`. Then:

- Counting unlimited **choice sequences** could give **infinite** solutions.
- Maximizing **item count** could be **unbounded**.
- Scanning `s` upward would no longer guarantee reading smaller sums, since `s−0=s`; the formula could self-depend.

With both positive and negative weights, zero-sum cycles can cause similar issues depending on constraints. Therefore you cannot generalize coin DP to zero/negative weights just by tweaking loop bounds.

In general state graphs—especially cyclic ones—counting paths or optimizing requires asking:

1. Is there a bound on steps or edge uses?
2. Can a cycle repeat forever returning to an equivalent state?
3. When optimizing weights, can a cycle continually improve the objective?
4. When counting, do two distinct walks count as two solutions?

Not every problem with states and a recurrence supports a single pass over increasing indices; you need a **valid dependency order** or a cycle-capable algorithm.

## 11. DP on Grids and Acyclic Graphs: One Model, Four Results

Consider a **directed acyclic graph (DAG)** with start vertex `s` and target vertex `t`, where each edge `u→v` has cost `c(u,v)`. Process vertices in **topological order**.

The same edges support different combiners:

- **Does a path `s→t` exist?** `exists[s]=true`; for each edge `u→v`, `exists[v] |= exists[u]`.
- **How many paths `s→t`?** `ways[s]=1`; for each edge `u→v`, `ways[v] += ways[u]`. Paths are distinguished by edge/vertex sequence per spec, and multi-edges need consistent representation.
- **Minimum-cost path?** `distMin[s]=0`; update `distMin[v]=min(distMin[v], distMin[u]+c)`.
- **Maximum-cost path?** `distMax[s]=0`; update `distMax[v]=max(distMax[v],distMax[u]+c)`.

Updates fire only when `u` is **reachable**. In a DAG, every path has finitely many edges, so both `min` and `max` over paths are well-defined (when a path exists), even with negative edge weights. This **does not carry over directly to cyclic graphs**.

### Grid Paths

In an `R×C` grid moving **down** or **right** only from `(r,c)`:

- Path existence: **`E[r][c] = E[r−1][c] OR E[r][c−1]`**, skipping out-of-bounds and blocked cells.
- Counting paths: **`C[r][c] = C[r−1][c] + C[r][c−1]`**, with one empty path at the origin.
- Minimum total cost: take **`min`** of top/left cells plus current cell cost.
- Maximum total reward: take **`max`** of top/left cells plus current cell reward.

In an open `2×3` grid, moving top-left to bottom-right takes 1 down and 2 right steps. There are **3** ordered paths: `DRR`, `RDR`, `RRD`. Adding cell weights alters `min`/`max` values without **changing the dependency graph**.

**Notable insight:** combining via `OR`, `+`, `min`, or `max` chooses which aggregate property to retain. These resemble algebraic semiring structures (boolean, arithmetic, min-plus, max-plus), yet correctness still hinges on right base cases, transitions, and no double-counting.

## 12. Reconstructing Solutions and Handling Multiple Optima

Optimization DP normally outputs only a **value**. If a problem asks for **one concrete selection**, retain traceback info.

For 0/1 with a 2D table:

1. Start at state `(n,T)`.
2. Compare current value with the branch **skipping item `i`**.
3. If taking is valid and matches the optimal value, record `i`, subtract `a[i−1]` from the sum, and move to `i−1`.
4. Repeat to the base state.

When **multiple solutions tie for the optimum**, tie-breaking must be clear: prefer skip or take, smaller indices, lexicographic order, or another criterion. Storing only `min`/`max` is insufficient if all optimal plans or a specific canonical plan are needed.

### Counting Solutions Achieving the Optimum

"Optimal value is 7" and "there are 7 optimal solutions" are completely different questions. When asked for **both the optimal value and the count achieving it**, each state can store a pair **(bestValue, countBest)**:

- Candidate beats current `bestValue`: replace `bestValue` and set `countBest` to candidate's count.
- Candidate equals `bestValue`: **add** candidate's count, provided counted branches are disjoint.
- Candidate is worse: ignore.

For example, with 0/1 items `[2,3,3,5]` and `T=5`, minimum item count is `1` (from `5`), and ways achieving that min is **`1`**. Total ways summing to `T` is **`3`**. "Count ways" asks for `3`; "count min-item ways" asks for `1`.

Secondary goals like "number of optimal solutions" change the DP value type: instead of a single scalar, store a **multi-field record** to combine all needed information.

## 13. Comparison with Backtracking, Memoization, and Greedy

**Backtracking / brute force** explores every yes/no choice or path to the target. Suitable for small `n`, printing all solutions, or strong pruning; choices usually grow exponentially.

**Memoization (top-down DP)** uses the same state recurrence, computing each state on first demand and caching it. Good when not all sums `0..T` are relevant; watch out for dependency cycles and recursion depth.

**Tabulation (bottom-up DP)** follows a valid dependency order and usually controls memory well. 0/1 scans sums downward; unlimited scans upward per coin type.

**Greedy** commits to one choice per step via a local rule; never assume greedy replaces DP for `min`/`max`. With coins `{1,3,4}` and sum `6` minimizing coins: greedy picks `4+1+1 = 3` coins, whereas DP finds `3+3 = 2` coins—a concrete counterexample to "always pick the largest fitting coin."

Valid DP rests on **states with sufficient information for the future** and a recurrence combining all valid choices, not on the local appeal of a single move.

## 14. Common Pitfalls to Avoid

1. **Not defining what "one way" means.** Index sets, value multisets, and ordered sequences can give three different counts.
2. **Setting `ways[0]=0`.** Loses the empty selection and can collapse all counts to 0.
3. **Using `0` as the sentinel for `min` or `max` when `0` is valid.** Separate infeasibility from real answers.
4. **Adding `1` to `INF` without checking.** Overflows `int` into absurd negative "minimums."
5. **Scanning sum upward in 0/1.** Reuses an element multiple times.
6. **Scanning sum downward for unlimited coins expecting reuse.** Blocks reusing the coin within the pass.
7. **Swapping loop order in counting without checking semantics.** Combinations and sequences differ.
8. **Having duplicate denominations treated as independent types when counting by value.** Double-counts the same combinations.
9. **Confusing modular count `0` with unreachability.** True count may be nonzero.
10. **Optimizing only by sum `s` while ignoring another constraint.** Item-use caps, budgets, adjacency bans, or conflicts can require extra state dimensions.
11. **Using an "at most B" knapsack formula for "exact B."** Base cases and infeasible states differ.
12. **Overlooking `T=0`.** Empty selection is valid in the model: `exists=true` and `ways=1`.
13. **Using `int`/`long` for huge way counts without overflow checks.** May need `BigInteger` or specified modulo.
14. **Applying acyclic DP with zero/negative weights and state cycles.** Can produce infinite ways or unbounded maxima.
15. **Not checking predecessor reachability before `min`/`max` updates.** Infeasible states leak into reachable ones.
16. **Assuming a `min`/`max` value gives the chosen items.** Reconstruction requires storing/tracing decisions.
17. **Confusing counting all solutions with counting optimal solutions.** Use `(best,countBest)` when asked for optimal solution counts.
18. **Skipping tests with duplicates and unsolvable targets.** Those two cases quickly expose counting-DP bugs.
19. **Stating `O(nT)` while ignoring `BigInteger` cost.** In exact counting, addition cost scales with bit length.
20. **Handling multiple queries `T` after building a table only up to a smaller bound.** Determine the max supported target upfront.

## 15. Essential Test Suite

| Input & Model | Target | Exists | Ways | Min Items | Max Items |
| --- | ---: | --- | ---: | ---: | ---: |
| 0/1 `[2,3,3,5]` | 5 | `true` | 3 | 1 | 2 |
| 0/1 `[2,3,3,5]` | 6 | `true` | 1 | 2 | 2 |
| 0/1 `[2,3,3,5]` | 1 | `false` | 0 | — | — |
| 0/1 `[]` | 0 | `true` | 1 | 0 | 0 |
| 0/1 `[]` | 2 | `false` | 0 | — | — |
| Unlimited `[1,3,4]` | 6 | `true` | 4 | 2 | 6 |
| Unlimited `[3,4]` | 2 | `false` | 0 | — | — |
| Unlimited `[3,4]` | 6 | `true` | 1 | 2 | 2 |
| Unlimited `[]` | 0 | `true` | 1 | 0 | 0 |
| Unlimited `[]` | 2 | `false` | 0 | — | — |

The "—" in `min`/`max` columns indicates **no solution**, distinct from `0`. In the sample API, unreachable states use **`−1`** for those two fields.

### Cross-Checking with Brute Force

For small `n` in 0/1 mode, iterate all **`2ⁿ` subsets via bitmasks**, summing weights and item counts to verify all four DP results. For unlimited positive coins, recursively try counts `0..remaining/coin` per denomination. These brute-force methods are **testing references**, not performance recommendations for large inputs.

Beyond fixed samples, randomize many small tests covering:

- `T` equal to `0`, smaller than every weight, or reachable in multiple ways.
- Two elements with equal values in 0/1.
- Two distinct denominations both dividing `T`.
- Multiple solutions with differing item counts.
- Unreachable targets with `T > 0`.
- Large `T` to check performance and `BigInteger`/modulo behavior.

## 16. Self-Check Questions

**Question 1.** Given 0/1 elements `[2,3,3,5]`, `T=5`, how many **index** sets sum to `5`?  
**Answer:** 3: `{5}`, and two sets pairing `2` with one of the `3`s. `Min=1`, `max=2`.

**Question 2.** Why does counting ways usually initialize `ways[0]=1`?  
**Answer:** Because there is exactly **one empty choice** summing to `0`; it anchors building nonempty ways. It does not mean a coin was picked.

**Question 3.** With one 0/1 element of weight `2` and `T=4`, why is scanning sum upward forbidden?  
**Answer:** After forming sum `2`, the algorithm would reuse the same element to form sum `4`, violating the at-most-once rule.

**Question 4.** With unlimited coins `{1,3,4}` and `T=6`, what are the combination count and ordered sequence count?  
**Answer:** **4 combinations** and **9 ordered sequences**.

**Question 5.** Why should `min` and `max` of unreachable states not be initialized to `0`?  
**Answer:** `0` can be a valid real answer. A sentinel or reachability flag is needed to distinguish infeasibility from valid answers.

**Question 6.** If counting modulo `5` and the true count is `10`, what is `waysModulo` and can you conclude non-existence?  
**Answer:** `waysModulo=0`, yet **10 ways** exist; you cannot conclude infeasibility.

**Question 7.** When asked to count **solutions achieving the minimum**, can you reuse the count of all solutions?  
**Answer:** No. You must count only branches achieving the same optimal minimum value, discarding strictly worse branches.

**Question 8.** In an obstacle-free `2×3` grid moving down or right only, how many paths go from top-left to bottom-right?  
**Answer:** **3** paths: `DRR`, `RDR`, `RRD`.

**Question 9.** Why is greedy suboptimal for making `6` with fewest coins from `{1,3,4}`?  
**Answer:** Greedy chooses `4+1+1` (3 coins), whereas `3+3` needs only **2** coins.

**Question 10.** If maximizing coin count with a `0`-denomination coin usable infinitely, is the maximum always finite?  
**Answer:** No. Infinitely many `0` coins can be added without changing the sum; the problem can be **unbounded**.

## 17. Summary

To solve **existence, counting, minimization, and maximization** accurately with DP, follow this sequence:

1. **Define a solution and state precisely:** count by index, by value, or by order; exact sum `T` or at most `T`?
2. **Enumerate all transition choices:** skip/pick each element for 0/1; skip coin type or add one more coin for unlimited.
3. **Choose the combiner:** **`OR`** for existence, **addition** for counting, **`min`** for minimization, **`max`** for maximization.
4. **Set semantically accurate base and unreachable values:** `exists[0]=true`, `ways[0]=1`, `min`/`max` at `0` equal `0`; unreached sums marked separately.
5. **Scan according to the reuse model:** sum **downward** for 0/1, sum **upward** per type for unlimited; sum in the outer loop for ordered sequences.
6. **Prove completeness and no double-counting:** every solution is generated by the defined transitions under a clean partition.
7. **Analyze cost and test:** `O(nT)` transitions, `O(T)` cells in 1D; watch `BigInteger`, invalid inputs, cycles, and solution reconstruction needs.

**Core message:** the same state system can answer multiple questions, yet **combiner semantics and base cases** determine which objective the DP actually solves. For **counting**, defining "when two solutions are distinct" is every bit as critical as the recurrence itself.
