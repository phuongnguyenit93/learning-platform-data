# Unreachable States and Initialization in Dynamic Programming

**Dynamic Programming (DP)** stores solutions to **substates** and combines them using a transition formula. However, not every state in the table can actually arise from a valid starting state. A very common bug is **initializing every cell to `0` without examining what `0` means**, causing unreachable states to be mistaken for valid solutions.

Immediately separate three questions:

1. **What does the state represent?** For example, `dp[s]` might be the minimum coins to reach **exact** sum `s`, the number of ways to form sum `s`, or the maximum score along a path reaching exact `s`.
2. **Which states are genuine base cases?** For instance, sum `0` is reached by picking zero coins; this is a valid case that anchors subsequent transitions.
3. **Which states are unreachable?** For example, with only steps `+2` and `+4`, sum `3` cannot be formed. It must not be treated as a zero-cost solution merely because Java arrays default to `0`.

**General principle:** *initialization values must match the transition operator and must distinguish solvable states from unsolvable ones*. No single sentinel works for every DP problem.

## 1. What Is an Unreachable State?

Suppose a problem has state set `S`, start state `s_0`, and valid transitions. A state `s` is **reachable** if at least one sequence of valid transitions leads from `s_0` to `s`. If no such sequence exists, `s` is **unreachable**.

For example, starting from sum `0` and only adding `2` or `5`, with unlimited uses of each step:

```text
Start: 0
Valid steps: +2 or +5

Reachable:    0, 2, 4, 5, 6, 7, 8, 9, 10, ...
Unreachable:  1, 3

Path to 7: 0 -> 2 -> 5?  (invalid: 2 -> 5 is +3)
Valid:     0 -> 2 -> 4 -> 6  (+2 is valid)
           0 -> 5 -> 7       (+5, then +2)
```

An unreachable state does not mean the program **has not computed** it yet. These are distinct concepts:

- **Unreachable:** valid possibilities were checked and **no solution exists**.
- **Uncomputed:** the algorithm has not yet executed the calculation or recursive call for that state.
- **Reachable with value 0:** a solution exists and its optimal value or metric happens to equal `0`. This genuinely occurs in many problems.

All three must be separated because a sentinel like `-1`, `0`, or `null` can mean different things depending on the DP contract. In **top-down DP with memoization**, a `visited`/`computed` flag means **already evaluated**, distinct from a `reachable` flag meaning **a solution exists**.

### State Definitions Must Specify "Exact" vs. "At Most"

When `dp[s]` is the **minimum cost to reach exact sum `s`**, state `3` is unreachable using only steps `2` and `4`.

When `dp[b]` is the **maximum value using at most `b` budget**, doing **nothing** can be valid at **every** budget level, giving base value `0`. Never copy initialization directly from an **at-most** formulation to an **exact** formulation, or vice versa.

## 2. Three DP Modes and Three Different Initializations

Three problem types appear frequently:

| DP Type | Meaning of `dp[s]` | Base State `s=0` | Unreachable Representation |
|---|---|---|---|
| **Minimization (`min`)** | Fewest steps/cost to reach exact `s` | `0` | `+∞` or a valid `INF` sentinel |
| **Maximization (`max`)** | Highest score among paths reaching exact `s` | `0` | `-∞` or a `reachable=false` flag |
| **Counting (`count`)** | Number of valid operation sequences reaching exact `s` | `1` for empty sequence | `0` ways |
| **Feasibility (`boolean`)** | Does a path reaching exact `s` exist? | `true` | `false` |

This is not a "magic cheat sheet." Every entry is valid **only when the state has the exact meaning stated above**. If the problem mandates at least one operation, has an entry fee, blocks the start state, or allows multiple start points, **base cases must change accordingly**.

### Why Does `min` Typically Use `INF`?

When taking `min`, an absent option must **never beat** a finite-cost option. In extended arithmetic, `min(x,+∞)=x`. Thus, before any valid transition arrives, a state's cost is logically `+∞`.

### Why Does `max` Typically Use `-INF`?

When taking `max`, an absent option must never beat a real solution's score, even if that score is **negative**. In extended arithmetic, `max(x,-∞)=x`. Initializing a `max` DP to `0` everywhere lets a nonexistent state's `0` wrongly beat a valid negative score like `-7`.

### Why Does Counting Use `0`, Yet Base `1`?

In counting DP, an unreachable state has **0 ways**. Yet from sum `0` to itself there is **one empty sequence**. The empty sequence is the identity element of concatenation; therefore:

\[
ways[0]=1,\qquad ways[s]=0\quad (s>0)\text{ before transitions}.
\]

Setting `ways[0]=0` causes an additive counting recurrence to propagate all `0`s even when valid answers are nonzero.

**However:** when counting **modulo `M`**, `ways[s] % M = 0` can occur even when many ways exist; thus you **cannot** infer unreachability from a modular result of `0`. Keep a separate feasibility flag if the algorithm needs to know whether at least one way exists.

## 3. Min DP Example: Fewest Coins for an Exact Sum

Given positive integer denominations in `coins`, each usable **unlimited times**. Find the minimum number of coins summing to **exact** nonnegative integer `target`. If impossible, report "unreachable" rather than `0` coins.

Let `dp[s]` be the fewest coins summing to exact `s`. Formula:

\[
dp[0]=0,
\]

\[
dp[s]=\min_{\substack{c\in coins\\c\le s\\dp[s-c]\ne INF}}
          \{dp[s-c]+1\},\qquad s\ge 1.
\]

If no coin `c` transitions from a reachable state to `s`, `dp[s]` stays `INF`.

**Why is `dp[s-c]!=INF` needed?** `INF` is a program marker, not the cost of a real solution. Taking `INF+1` as a candidate can fabricate nonexistent paths; if the sentinel is near the integer type limit, it also risks **overflow**.

### Example Table for `coins={2,5}`

| Sum `s` | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `dp[s]` | 0 | INF | 1 | INF | 2 | 1 | 3 | 2 |

- `dp[0]=0` using zero coins.
- `dp[1]=INF` and `dp[3]=INF` because neither sum can be formed.
- `dp[4]=2` via `2+2`; `dp[5]=1` via one `5`.
- `dp[7]=2` via `2+5`.
- When computing `dp[6]`, we can use `dp[4]+1=3`, **not** `dp[1]+1`, because `dp[1]` is unreachable.

**Counterexample for wrong initialization:** if Java allocates `new int[target+1]` and leaves every cell at its default `0`, with coins `{4,6}` and target `7`, `dp[7]=0` looks like "0 coins needed" even though `7` is impossible. Initializing unreached states to `0` violates the definition of **minimum coins for an exact sum**.

### Implementation Strategy

- Fill `dp` with a sufficiently large sentinel `INF`.
- Explicitly set `dp[0]=0`.
- Iterate `s` upward from `1` to `target`. Since all `c>0`, `s-c<s`, so dependencies are already solved.
- Update from `dp[s-c]` only when it is **actually reachable**.
- Finally, if `dp[target]==INF` report "unreachable"; otherwise return the minimum coin count.

The condition `c>0` is a **precondition** of this model. Allowing `0` or negative coins alters evaluation order and path/count semantics; do not reuse this formula as if every transition comes from a strictly smaller sum.

## 4. Max DP Example: Reachable States with Negative Scores

Consider: start at total cost `0`. Each move selects an operation with **positive integer cost** `cost` and **integer reward/penalty** `reward`, reusable any number of times. Reach **exact** total cost `target` while maximizing total score. Scores may be **negative**.

Define:

- `reachable[s]`: does at least one operation sequence sum to exact cost `s`?
- `best[s]`: maximum score, **meaningful only when `reachable[s]==true`**.

Initialization:

```text
reachable[0] = true
best[0] = 0

reachable[s] = false, s > 0
best[s] can stay at default 0, but NEVER read it
as an answer when reachable[s] == false.
```

For operation `(cost,reward)`, if `cost<=s` and `reachable[s-cost]`:

\[
candidate=best[s-cost]+reward.
\]

If `s` was unreached, assign `best[s]=candidate` and enable the flag. If `s` was already reached, set `best[s]=\max(best[s],candidate)`.

### Example Where Every Score Is Negative

Two operations:

- `A=(cost=2,reward=-5)`.
- `B=(cost=3,reward=-2)`.

Result table:

| Total cost `s` | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| Reachable? | Yes | No | Yes | Yes | Yes | Yes | Yes |
| `best[s]` when reached | 0 | — | -5 | -2 | -10 | -7 | -4 |

For `target=5`, the only way is one A and one B (in either order), total score **`-7`**. For `target=6`, `B+B` achieves **`-4`**, beating `A+A+A` at `-15`.

Mistakenly initializing `best[s]=0` and calling `max(best[s],candidate)` **without a reachability flag** causes the `0` at unreached states to beat `-5`, `-2`, and `-7`. The result looks like "doing nothing," violating the **exact target cost** requirement.

### Can `-INF` Replace the Flag?

Yes, if you prove **every valid score exceeds the sentinel** and `dp[prev]+reward` stays within numeric bounds. Picking an arbitrary "very negative" number and adding to it, however, invites bugs:

- The "very negative" number might equal or exceed a **valid negative score**.
- Adding a negative number to `Long.MIN_VALUE` can **underflow** into a positive number.
- Testing `== sentinel` can collide with an arithmetically reachable value unless the range is guarded.

The Java example below uses **`boolean[] reachable` + `long[] best`**, keeping "unreachable" **completely separate** from every valid score without needing to tune a max-score sentinel.

## 5. Counting DP Example: Unreachable States Have 0 Ways

Suppose we have **distinct** positive integer steps `steps`. Starting at sum `0`, each step can be used multiple times and **step order matters**. Let `ways[s]` be the number of step sequences summing to exact `s`.

Initialization and transition:

\[
ways[0]=1,\qquad ways[s]=0 \ (s>0),
\]

\[
ways[s]=\sum_{\substack{c\in steps\\c\le s}}ways[s-c]
\quad\text{for }s\ge 1.
\]

For `steps={1,2}`:

| Sum `s` | 0 | 1 | 2 | 3 | 4 | 5 |
|---:|---:|---:|---:|---:|---:|---:|
| `ways[s]` | 1 | 1 | 2 | 3 | 5 | 8 |

There are **5** sequences summing to exact `4`:

```text
1+1+1+1
1+1+2
1+2+1
2+1+1
2+2
```

With only steps `{2,4}`, sum `3` has **0 ways**; that is a valid count, not `INF`.

**Distinguish "ordered sequences" from "unordered combinations."** For `{1,2}` and sum `4`:

- If **order matters**, there are `5` ways as above.
- If **order does not matter**, there are only `3` ways: four `1`s; two `1`s and one `2`; two `2`s.

In the **ordered sequence** version, the outer loop iterates over sum `s` and the inner loop over each step `c`. Swapping to coins outer and increasing sum inner computes **unordered combinations** in the standard unlimited-coin model. The same initialization `ways[0]=1` with different **state semantics** produces different formulas and loop orders.

### Why Does the Java Example Use `BigInteger`?

Sequence counts grow very fast, easily exceeding `int` and `long`. For `{1,2}`, `ways[s]` follows Fibonacci. If only the answer modulo `M` is needed, integer modular arithmetic works; when an **exact** count is needed, `BigInteger` prevents count overflow.

With Java `BigInteger[]`, every element must be initialized to `BigInteger.ZERO`: a reference array `new BigInteger[n]` defaults to **`null`**, not `0`. Then set `ways[0]=BigInteger.ONE`. This is a different initialization pitfall from sentinel bugs in `int[]`.

## 6. Runnable Java 17+: Three DP Contracts Side by Side

The program below presents three independent problems, each demonstrating the right "unreachable" representation:

1. `minCoins` — **min**: `INF` for unreachable states, `0` for base sum.
2. `countOrderedWays` — **count**: `0` ways for unreachable sums, `1` way for empty sequence.
3. `maxRewardExact` — **max**: separate `reachable` flag distinguishing valid negative scores from unreachability.

**Conventions and input validation:**

- Target `target` must be nonnegative and small enough to allocate `target+1`; the code rejects `Integer.MAX_VALUE` to prevent `target+1` overflow.
- Coin/step values in the first two problems must be **positive, distinct integers**. Duplicates are rejected because in **counting**, identical entries should not artificially inflate counts.
- In the max problem, every move has `cost>0`; multiple moves may share the same cost with different rewards.
- Moves here can be used **unlimited times**. Do not apply this formula unchanged to single-use models without changing loop direction.
- Unreachable targets in the min/max APIs return `OptionalLong.empty()`; `-1` is not used as "unreachable" because `-1` can be a **valid score** in the max problem.
- The code does not promise to handle huge `target` values exceeding practical machine memory.

Save as **`DpUnreachableDemo.java`**:

```java
import java.math.BigInteger;
import java.util.Arrays;
import java.util.Objects;
import java.util.OptionalLong;

public final class DpUnreachableDemo {
    private static final long INF = Long.MAX_VALUE / 4;

    private DpUnreachableDemo() {
    }

    private static void checkTarget(int target) {
        if (target < 0 || target == Integer.MAX_VALUE) {
            throw new IllegalArgumentException(
                "target must be nonnegative and fit target + 1"
            );
        }
    }

    // Each coin/step must be positive and distinct.
    private static int[] positiveDistinct(int[] values) {
        Objects.requireNonNull(values, "values");
        int[] copy = Arrays.copyOf(values, values.length);
        Arrays.sort(copy);

        for (int i = 0; i < copy.length; i++) {
            if (copy[i] <= 0) {
                throw new IllegalArgumentException(
                    "step size must be positive"
                );
            }
            if (i > 0 && copy[i] == copy[i - 1]) {
                throw new IllegalArgumentException(
                    "duplicate step size"
                );
            }
        }
        return copy;
    }

    // Minimum coins to form EXACT target.
    // Returns empty when unreachable.
    public static OptionalLong minCoins(int target, int[] coins) {
        checkTarget(target);
        int[] steps = positiveDistinct(coins);

        long[] dp = new long[target + 1];
        Arrays.fill(dp, INF);
        dp[0] = 0L;

        for (int sum = 1; sum <= target; sum++) {
            for (int coin : steps) {
                if (coin > sum) {
                    break;
                }
                if (dp[sum - coin] == INF) {
                    continue; // Do not transition from unreachable state.
                }
                long candidate = dp[sum - coin] + 1L;
                if (candidate < dp[sum]) {
                    dp[sum] = candidate;
                }
            }
        }
        return dp[target] == INF
            ? OptionalLong.empty()
            : OptionalLong.of(dp[target]);
    }

    // Count ORDERED step sequences with unlimited uses per step.
    // BigInteger holds exact counts without modulo.
    public static BigInteger countOrderedWays(
            int target, int[] stepsInput) {
        checkTarget(target);
        int[] steps = positiveDistinct(stepsInput);

        BigInteger[] ways = new BigInteger[target + 1];
        Arrays.fill(ways, BigInteger.ZERO);
        ways[0] = BigInteger.ONE; // One empty sequence.

        for (int sum = 1; sum <= target; sum++) {
            for (int step : steps) {
                if (step > sum) {
                    break;
                }
                ways[sum] = ways[sum].add(ways[sum - step]);
            }
        }
        return ways[target];
    }

    public record Move(int cost, int reward) {
        public Move {
            if (cost <= 0) {
                throw new IllegalArgumentException(
                    "move cost must be positive"
                );
            }
        }
    }

    // Maximize total score when reaching EXACT target.
    // Scores may be negative; uses separate reachable flag, not -INF.
    public static OptionalLong maxRewardExact(
            int target, Move[] moves) {
        checkTarget(target);
        Objects.requireNonNull(moves, "moves");
        for (Move move : moves) {
            Objects.requireNonNull(move, "move");
        }

        long[] best = new long[target + 1];
        boolean[] reachable = new boolean[target + 1];
        reachable[0] = true;
        best[0] = 0L;

        for (int sum = 1; sum <= target; sum++) {
            for (Move move : moves) {
                int cost = move.cost();
                if (cost > sum || !reachable[sum - cost]) {
                    continue;
                }

                long candidate =
                    best[sum - cost] + (long) move.reward();

                if (!reachable[sum] || candidate > best[sum]) {
                    reachable[sum] = true;
                    best[sum] = candidate;
                }
            }
        }

        return reachable[target]
            ? OptionalLong.of(best[target])
            : OptionalLong.empty();
    }

    private static String show(OptionalLong result) {
        return result.isPresent()
            ? Long.toString(result.getAsLong())
            : "unreachable";
    }

    public static void main(String[] args) {
        System.out.println("Min {1,5,7}, target 11: "
            + show(minCoins(11, new int[] {1, 5, 7})));
        System.out.println("Min {4,6}, target 7: "
            + show(minCoins(7, new int[] {4, 6})));
        System.out.println("Min {4,6}, target 8: "
            + show(minCoins(8, new int[] {4, 6})));
        System.out.println("Min {}, target 0: "
            + show(minCoins(0, new int[0])));

        System.out.println("Ways {1,2}, target 4: "
            + countOrderedWays(4, new int[] {1, 2}));
        System.out.println("Ways {2,4}, target 3: "
            + countOrderedWays(3, new int[] {2, 4}));
        System.out.println("Ways {}, target 0: "
            + countOrderedWays(0, new int[0]));

        Move[] moves = {
            new Move(2, -5),
            new Move(3, -2)
        };
        System.out.println("Max reward exact 5: "
            + show(maxRewardExact(5, moves)));
        System.out.println("Max reward exact 1: "
            + show(maxRewardExact(1, moves)));
        System.out.println("Max reward exact 6: "
            + show(maxRewardExact(6, moves)));
        System.out.println("Max reward exact 0: "
            + show(maxRewardExact(0, moves)));

        boolean rejected = false;
        try {
            minCoins(5, new int[] {0, 2});
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        System.out.println("Zero step rejected: " + rejected);
    }
}
```

Compile and run with **JDK 17 or newer**:

```bash
javac DpUnreachableDemo.java
java DpUnreachableDemo
```

**Standard output:**

```text
Min {1,5,7}, target 11: 3
Min {4,6}, target 7: unreachable
Min {4,6}, target 8: 2
Min {}, target 0: 0
Ways {1,2}, target 4: 5
Ways {2,4}, target 3: 0
Ways {}, target 0: 1
Max reward exact 5: -7
Max reward exact 1: unreachable
Max reward exact 6: -4
Max reward exact 0: 0
Zero step rejected: true
```

### Explaining Output and Safety

- `minCoins({1,5,7},11)=3`: `5+5+1` works, and no 1- or 2-coin plan reaches exact `11`.
- `minCoins({4,6},7)` is unreachable because no nonnegative integer combination of `4` and `6` equals `7`; it returns `OptionalLong.empty()`, printed as `unreachable`.
- `minCoins({4,6},8)=2` via `4+4`. When `target=0`, using zero coins is valid, so it returns `0` even with an empty coin array.
- `countOrderedWays({1,2},4)=5`; `countOrderedWays({2,4},3)=0`. An empty step set still has **one** empty sequence summing to `0`.
- The max problem returns **`-7`** for `target=5` despite being negative; this is a **valid answer**. `target=1` is the one that is unreachable. `target=6` returns `-4` by taking two cost-`3` moves; `target=0` returns `0`.
- Step `0` is rejected because positive steps guarantee every transition goes from a smaller sum to a larger sum. In unlimited counting with a `0` step, infinitely many sequences exist; the finite counting formula cannot be reused.
- The two optimization APIs return `OptionalLong` instead of a "magic number"; callers must explicitly handle **a valid `long` value** versus **no solution**.

**On overflow:** In `minCoins`, `INF=Long.MAX_VALUE/4` stays in nonnegative range, and code **checks `dp[sum-coin]!=INF` before adding**. With positive denominations and an allocatable `target`, the minimum coin count is at most `target`, far below `INF`. In `maxRewardExact`, per-move rewards are `int` and move counts cannot exceed `target` because every cost is at least `1`; total score stays within `long` for `int`-sized `target`. In `countOrderedWays`, `BigInteger` never overflows counts; memory and time still face practical limits.

## 7. Invariants and Correctness Proofs

Correct DP requires more than a plausible formula; we must ensure **accurate initialization, transitions only from valid states, and dependency-respecting evaluation order**.

### 7.1. Minimum Number of Coins

**Invariant:** after computing `dp[s]`, for all `t<=s`, `dp[t]` equals the minimum coins summing to exact `t` if achievable; otherwise `dp[t]=INF`.

Base `t=0` holds: `0` coins make sum `0`. Assume all sums below `s` are computed accurately. Any plan for `s` has a final coin `c`; the preceding prefix makes exact `s-c`. Since `c>0`, that smaller state is already computed. Taking the minimum of `dp[s-c]+1` over **reachable states `s-c`** finds the minimum coin count. If no feasible predecessor exists, `s` cannot be formed and stays `INF`. By induction, the min table is correct.

### 7.2. Counting Ordered Step Sequences

**Invariant:** after computing `ways[s]`, its value equals the exact count of operation sequences summing to `s`.

Sum `0` has one empty sequence. For `s>0`, every sequence ends with **a final step `c`** from the distinct step set, and its prefix sums to exact `s-c`. Groups partitioned by **final step** are disjoint; total sequences equal the sum of `ways[s-c]`. With no valid steps, the empty sum is `0`. Since `c>0`, prefixes are already computed. This proves the ordered-counting formula.

### 7.3. Max Score with Reachability Flag

**Invariant:** after processing `s`, `reachable[s]` is true iff at least one sequence reaches sum `s`. If true, `best[s]` is the maximum score among all such sequences.

Sum `0` is reached by the empty sequence with score `0`. Any sequence reaching `s>0` has a last move of cost `c>0`, whose prefix reaches `s-c`. Only `s-c` with `reachable=true` yield valid candidates, each scoring `best[s-c]+reward`. Taking max over all candidates gives the best score; with no candidates, `reachable` stays `false`. Since moves decrease sum backward, the inductive hypothesis suffices.

**Key conclusion:** `best[s]` may hold Java's default `0`, yet it is **meaningless** when `reachable[s]==false`. Using **two parallel arrays** cleanly decouples *solution existence* from *solution value*.

## 8. Memoization: "Uncomputed" Differs from "Unreachable"

In **bottom-up DP**, evaluation order is explicit and initial values can represent unreachability. In **top-down DP with memoization**, we must also answer: has this state already been called and finished computing?

Suppose an optimal score can be negative. Writing:

```java
// Brief illustration: WRONG when -1 can be a valid value.
if (memo[state] != -1) {
    return memo[state];
}
```

means when the true optimal score equals `-1`, the program thinks it is uncomputed and recomputes it. If `-1` also denotes "unreachable," **three** situations get conflated: uncomputed, unreachable, and reachable with value `-1`.

A clean design separates:

```text
computed[state]  = has this state been evaluated?
reachable[state] = does this state have a solution?
value[state]     = optimal result, ONLY valid if reachable=true
```

When visiting a state:

1. If `computed[state]` is true, return the cached outcome (including "unreachable").
2. Otherwise, check base cases and valid transitions.
3. Save `reachable` and `value`, then set `computed=true`.
4. Subsequent calls never recompute even if the prior outcome was unreachable.

In DP over **cyclic graphs**, adding a `computed` array after completion is not enough: you must also track **in-progress states** or use a cycle-aware algorithm. Our examples have positive-cost steps processed by increasing sum, so the dependency graph is **acyclic**.

### When Is `-1` a Safe Sentinel?

If you prove **every valid answer is nonnegative** (like minimum step counts), `-1` can indicate "unreachable" **at the external API boundary**. Still, using `-1` in the same top-down array for "uncomputed" conflates two meanings. Prefer two distinct markers or separate state flags.

With **negative-score paths**, `-1` can be a genuine answer. Never use `-1` as an unreachable marker without an auxiliary flag.

## 9. Boundaries, Grids, Paths, and Other Problems

Initialization rules apply across many DP patterns.

### 9.1. Maximum-Score Path on a Grid with Obstacles

Suppose you move **right or down only** from `(0,0)`. Cells may have negative scores; some are blocked. Let `dp[r][c]` be the max score to `(r,c)` over valid paths.

- If the start cell is blocked, **all states are unreachable**.
- If the start cell is valid, initialize `dp[0][0]=score[0][0]`, not automatically `0` if the start cell has a score.
- Every other open cell accepts candidates from above or left **only if that predecessor is actually reachable**.
- If both predecessors are unreachable, the current cell remains unreachable.
- Since scores can be negative, use `reachable[r][c]` or a safe `-INF`; **do not** take `max` with `0` as if a path could start mid-grid.

A grid whose only valid path scores `-10` still has a valid path. If the destination is blocked or isolated, the result must be **unreachable**, not automatically `0`.

### 9.2. 0/1 Knapsack "Exact Weight"

When `dp[w]` is the highest value with **exact total weight `w`**, initialize `dp[0]=0` and positive weights as **unreachable**. With single-use items, the weight update loop normally runs **downward** so an item is not reused in the same pass.

If the problem changes to **total weight at most `W`**, you can define a table where the empty selection is valid at every budget and `0` is meaningful. Thus **loop direction, initialization, and state must follow the contract**, not just the word "knapsack."

### 9.3. Shortest Paths on a DAG

On a directed acyclic graph (DAG), set `dist[source]=0`, all other vertices to `INF`, and iterate vertices in **topological order**. Relax outgoing edges only from vertices with finite distance. Unreachable vertices retain `INF`.

With negative edge weights, unsafe sentinel addition is even more dangerous; **verify the source vertex is reachable before adding**. This is topological DP. Do not infer that Dijkstra works with negative weights: that is a different algorithm with different requirements.

### 9.4. Counting DP with Modulo

When computing `ways[s]` modulo `M`:

```text
ways[s] = (total ways) mod M
```

`ways[s]=0` means only that the count is divisible by `M` or genuinely `0`. With `M` distinct ways, the modular count is `0` even though the state **is reachable**. If another transition needs to know "at least one way exists," maintain a **separate `reachable` flag** rather than inferring from the modular remainder.

## 10. Choosing Safe Sentinels and Avoiding Overflow

Numeric sentinels require **input-bound justification**.

### Sentinel for `min` Problems

In coin change, `INF=Long.MAX_VALUE/4` works because valid coin counts are nonnegative and, with positive denominations, an optimal plan uses at most `target` coins for a feasible nonnegative `target`. This leaves a wide gap between real values and the sentinel in example bounds.

In general min-cost problems where costs can be huge or negative, you must **prove** a real upper/lower bound. Without a proof against collisions, a `reachable` flag or `OptionalLong`/result object is clearer.

### Sentinel for `max` Problems

`Long.MIN_VALUE` often represents `-INF`, yet you must never add directly to it:

```java
// Wrong if prev == Long.MIN_VALUE and reward is negative:
long candidate = prev + reward;

// Safe regarding state existence: check first.
if (prevIsReachable) {
    long candidate = prev + reward;
    // Then compare/update.
}
```

Checking reachability **does not guarantee overflow safety** when valid sums exceed the numeric type. For larger scores/costs, use `Math.addExact` to detect overflow or a wider type; for unbounded integers, consider `BigInteger`.

### Do Not Mistake Error Sentinels for Real Values

Returning `-1` or `INF` can be convenient, provided there is a collision-free convention. The sample APIs return `OptionalLong`, forcing callers to handle two cases: **a valid `long` value** or **no solution**. In Java:

```java
// Example calling the class defined above.
OptionalLong answer = DpUnreachableDemo.minCoins(
    7, new int[] {4, 6}
);
if (answer.isPresent()) {
    System.out.println(answer.getAsLong());
} else {
    System.out.println("unreachable");
}
```

This snippet **uses the already-declared `DpUnreachableDemo` class**, not a standalone program. Calling `getAsLong()` on `OptionalLong.empty()` without checking throws `NoSuchElementException`.

## 11. Complexity and the Cost of Initialization

Let `T` be `target` and `m` be the number of valid steps/coins/moves:

| Problem | Time | Auxiliary Space | Unreachable Representation |
|---|---|---|---|
| Unlimited min coins | `O(m log m + Tm)` with validation/sorting | `O(T+m)` | `INF`, only add from finite predecessors |
| Ordered sequence count | `O(m log m + Tm)` additions | `O(T+m)` `BigInteger` refs, excluding bit length | `BigInteger.ZERO`, base `ONE` |
| Exact-cost max score | `O(Tm)` | `O(T+m)` across two arrays and inputs | `reachable=false` |
| General memoization | Depends on visited states/transitions | Depends on memo table and stack | Separate `computed` and `reachable` |

With `BigInteger`, additions are not constant-time once counts grow to many digits, so the table counts **additions**, not exact bit-level time. When `T=0`, loops over `1..T` do not run, yet base results must still be right.

**Table initialization** also has cost: `Arrays.fill(dp,INF)` takes `O(T)` time, and allocating a `T+1` array takes `O(T)` memory. Never ignore this when evaluating models with huge state domains.

If the state space is huge while few states are reachable, consider **sparse DP** with a `Map` or memoization to store only needed states. Even then, distinguish a missing map key (**not yet stored**) from a stored **unreachable** outcome.

## 12. Common Mistakes and Verification Table

| Mistake | Why It Is Wrong | Fix |
|---|---|---|
| Initializing all `dp[s]=0` in exact-sum `min` | Unreachable states appear to cost `0` | Use `INF`, set `dp[0]=0` separately |
| Using `0` as default in `max` DP with negative scores | "Fake `0` solution" beats valid negative scores | Use safe `-INF` or `reachable[]` |
| Setting `ways[0]=0` | No source to generate valid sequences | Set `ways[0]=1` for empty sequence |
| Leaving `ways[s]=null` and calling `add` | `NullPointerException` in Java | `Arrays.fill(ways,BigInteger.ZERO)` |
| Transitioning from `INF` without checking | Builds candidates from nonexistent states, risks overflow | Check predecessor feasibility before adding |
| Using one `-1` for both "uncomputed" and "unreachable" | Memoization cannot distinguish the two | Use separate `computed[]` and `reachable[]` |
| Treating modular count `0` as unreachable | Valid count may be a multiple of the modulus | Store reachability separately if needed |
| Using `int` for large counts or accumulated scores | Silent overflow despite right transition | `BigInteger` for exact counts; `long` within safe bounds |
| Allowing step `0` in unlimited ordered counting | Creates infinitely many sequences of the same sum | Validate positive steps or change model |
| Forgetting `target<0` or `target+1` overflow | Invalid array size or unexpected exception | Validate range before allocation |
| Wrong scan direction with single-use items | Reuses an item within the same pass | Match scan direction to 0/1 vs. unbounded |
| Using "at most" initialization for "exact" problems | Treats under-budget plan as meeting exact target | State exact semantics before initializing |
| Assuming every stored state has a path | Can return garbage/default values | Track `reachable` or proven sentinel |
| Letting `max` over an empty candidate set default to `0` | Claims a score-`0` plan exists | Result is unreachable, not `0` |
| Not testing `target=0` | Misses the most critical base case | Test empty move sets, `target=0`, and `target>0` |

### Checklist When Designing a New DP Table

Before writing loops, answer:

1. **What does `dp[state]` mean precisely?** Exact sum, max budget, step count, path count, or feasibility?
2. **Which starting states are valid?** Single or multiple origins? Is base value `0`, `1`, or the start cell/vertex score?
3. **Which states start unreachable?** Represented via `INF`, `-INF`, `false`, `0` ways, or result wrapper?
4. **What are transition preconditions?** Must predecessor be reachable, index in bounds, item unused, and cost positive?
5. **Does evaluation order ensure all predecessors are ready?** Forward/backward scan, topological order, memoized recursion, or cycle handling?
6. **Can "uncomputed" collide with valid answers?** Especially when answers can be `0` or negative?
7. **Are numeric types and sentinels safe?** Are input bounds proven to prevent overflow and collisions?
8. **Can the target state be unreachable?** What does the API return, and how must callers handle it?

## 13. Self-Practice Exercises

**Exercise 1 — Initial values.** For minimum coins to form exact sum `s` with `{3,5}`, write the right initial values for `dp[0]` and `dp[s]` (`s>0`). What are the results for sums `1` and `8`?

*Answer:* `dp[0]=0`, all `s>0` start at `INF`. Sum `1` is unreachable; sum `8` gives `2` via `3+5`.

**Exercise 2 — Max negative score.** Operations `(cost=2,reward=-5)` and `(cost=3,reward=-2)` have unlimited uses. What are the max scores when total cost must equal exact `5` and `6`? Why not `0`?

*Answer:* Exact `5` scores `-7`; exact `6` scores best `-4`. `0` is only the empty sequence's score at sum `0`, not a valid solution for sums `5` or `6`.

**Exercise 3 — Counting ways.** Starting at `0`, only `+1` or `+2` are allowed; count ordered step sequences reaching `3`. What is `ways[0]` and `ways[3]`?

*Answer:* `ways[0]=1`. Three sequences `1+1+1`, `1+2`, `2+1`, so `ways[3]=3`.

**Exercise 4 — Uncomputed states.** A memoized function can return `-1` as an optimal score. Why should `memo[state]==-1` not mean "uncomputed" if `-1` is also stored in that cell?

*Answer:* Every lookup mistakes the valid `-1` for uncomputed, causing recomputation and breaking memoization guarantees. Use a separate `computed` flag.

**Exercise 5 — Modular counts.** There are `10` ways to reach a state, but the DP stores counts modulo `5`. What is the table value? Can you conclude the state is unreachable?

*Answer:* The modular value is `0`; **no**, because `10` ways actually exist. Track reachability separately if needed.

**Exercise 6 — Non-positive steps.** Ordered sequence counting allows step `0` unlimited times. Why does `ways[s]=Σways[s-c]` stop being a simple finite bottom-up recurrence?

*Hint:* When `c=0`, the formula depends on `ways[s]` itself; arbitrarily many `0` steps can be inserted into any sequence without changing the sum, producing infinitely many sequences.

**Exercise 7 — Grid with obstacles.** On a right/down grid, both the cell immediately right and immediately below the start cell are blocked. The target is not the start cell. Should max score at the target be set to `0`?

*Answer:* No. The target is **unreachable** and must report no path. `0` is valid only if a real path with total score `0` exists.

**Exercise 8 — Self-testing.** Generate small positive coin sets and compare `minCoins` against BFS over `0..T`; compare `countOrderedWays` against recursive sequence enumeration for small `T`; for the max problem, enumerate all sequences summing to exact `T` and verify the max score. Test **no sequences**, **empty sequence**, and **negative scores**.

## Key Takeaways

**DP is more than transitions; initialization and representing unreachable states are part of the correctness proof.** For **min**, initialize unreached states to `INF` and add only from finite predecessors. For **max**, use a guarded `-INF` or separate `reachable[]` so negative answers are never beaten by default `0`. For **count**, unreachable states have `0` ways while the base state usually has **`1` empty sequence**.

Above all, **"uncomputed", "unreachable", and "reachable with result 0/negative" are three distinct conditions**. Only when you separate them, validate transitions, follow the right evaluation order, and prevent overflow does a DP table accurately solve the problem.
