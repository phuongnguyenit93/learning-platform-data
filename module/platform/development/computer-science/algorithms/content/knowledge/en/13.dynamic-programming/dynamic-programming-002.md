# Defining States with Sufficient Information for the Future

In **dynamic programming (DP)**, the difficulty is usually not writing the `dp` array or loops, but **choosing the state**. A good state must store **enough information about the past to determine every valid choice and optimal value from the current point onward**, without keeping past details that no longer affect the future.

Two different histories can be merged into one state **only when they are equivalent with respect to the remaining work**. Merging histories whose futures differ allows the state transition to ignore constraints and produce wrong results. Storing the entire history unnecessarily makes the state space too large, making DP slow or infeasible to run.

This lesson presents how to check **state sufficiency**, how to find state variables, transitions, base cases, history-merging rules, dimension reduction, correctness proofs, and state-count analysis. A complete Java 17+ example solves **selecting jobs under a budget without picking two adjacent jobs**: this case clearly shows why `(i, remaining_budget)` is insufficient and why the flag `previous_element_taken` must be added.

## 1. A DP State Is a Purposeful Summary of the Past

Suppose an algorithm is processing a sequence of decisions. At a given point, we have made some past decisions and face a **continuation problem**.

A DP state must answer:

- **Where are we?** Element index, grid position, amount of input processed, or current time step.
- **What resources remain or have been used?** Budget, weight, number of moves, energy, modification limit.
- **What historical information changes future choices?** Whether the previous element was taken, the last vertex visited, the last character of a constructed string, the set of keys acquired.
- **What must be optimized, counted, or checked from here?** Maximum total profit, minimum total cost, number of ways, or whether a feasible plan exists.

For example, if two histories have both considered up to element `i`, but one has 5 units of budget left and the other has only 2, the two histories **cannot always be treated as the same state** in a cost-constrained problem. Later choices might require 4 units.

Conversely, if two histories reach `i` with the same remaining budget and future constraints depend only on those quantities, **we do not need to store the full list of previously chosen elements** merely to compute the optimal value of the remainder.

### Expressing This via the Markov Property

A state `s` is sufficient when **the set of still-valid actions, the next state, and the future contribution** can all be determined from `s` and the next action, without re-inspecting the full history.

```text
history H1 ----\
                > state s ----action----> next state s'
history H2 ----/                       \-> reward/cost of action

H1 and H2 can only be merged if all continuations
have the same feasibility rules and future impact.
```

This is the intuition behind being **memoryless outside the state** (*Markov property*). It does not mean every problem needs only a variable `i`; relevant information from the past must be **encoded into the state**.

## 2. The Crucial Test: Two Histories, One Candidate State

To test a state design, ask:

> If two different histories lead to the same state that I plan to store, are the valid future decisions and the best remaining value always identical?

If the answer is **no**, the state is **missing a variable**.

A practical technique is to deliberately construct a **small counterexample** consisting of two histories that share all indices/budgets currently stored by the state, yet differ in the omitted information.

### Example of a Missing State Variable

There are three jobs ordered 0, 1, 2; choosing job `i` costs `cost[i]` and yields `value[i]`; **no two consecutive jobs may be chosen**. Total cost must not exceed budget `B=4`.

```text
index:           0   1    2
cost:            2   2    2
value:           1   1  100
initial budget:  4
```

Consider **i=2**, where remaining budget is **2** in both cases:

- **History A:** take job 0, **skip** job 1. Upon reaching `i=2`, the immediately preceding job was **not taken**; therefore job 2 can be taken for an additional 100.
- **History B:** skip job 0, **take** job 1. Upon reaching `i=2`, the immediately preceding job **was taken**; therefore job 2 **cannot** be taken despite sufficient budget.

If the state were only `dp[i][remaining]`, both histories would be merged into `dp[2][2]`, even though their next available choices differ. This is **direct proof that the state lacks information**, not merely a suspicion.

We need one more bit:

```text
dp(i, remaining, previousTaken)

i             : index of the next job to consider
remaining     : remaining budget
previousTaken : 1 if job i-1 was chosen, otherwise 0
```

Then the two histories fall into **two distinct states**: `dp(2,2,0)` and `dp(2,2,1)`.

**Subtle note:** Even though two histories may have accumulated **different past profits**, we do not necessarily store past accumulated profit in a *value-to-go* state. We optimize the **remaining profit**, and past profit is added outside. If the DP is formulated as *best value achieved reaching the state*, then the **best value** is maintained per state, though it is the DP value rather than necessarily a **state coordinate**.

## 3. Sufficiency Must Be Proven for the Future

Saying "this state looks sufficient" is not a proof. We should verify four conditions:

1. Can **still-feasible actions** from a state be determined completely from the state?
2. Can the **new state** after an action be computed without looking back at history?
3. Does the **objective contribution** of an action depend on unrecorded historical data?
4. Can **base/terminal cases** be identified using only the state?

For the budget + non-adjacent problem, at state `(i,b,p)`:

- **Skip `i`** is always feasible: transitions to `(i+1,b,0)`, profit increases by 0.
- **Take `i`** is feasible only if `p=0` and `cost[i] <= b`: transitions to `(i+1,b-cost[i],1)`, profit increases by `value[i]`.
- When `i=n`, no jobs remain: optimal future profit is 0.

Every condition above depends only on `i`, `b`, `p`, and fixed input data. There is no need to know which earlier indices were chosen beyond whether **the immediately preceding element was chosen**.

### What Does It Mean for Two Histories to Be Equivalent?

For a **value-to-go** optimization DP, two histories are equivalent if:

- They have the **same set of feasible future action sequences** (or at least the same relevant action structure and outcomes).
- For each corresponding future action sequence, the **objective contribution from this point onward** is the same.
- Upon termination, validity conditions and evaluation of the remainder are the same.

When these conditions hold, a single function `F(s)` can represent the optimal future of **every history** mapped to `s`. This is the foundation allowing **memoization** to reuse results without recomputing per path.

State sufficiency differs from state **minimality**. Adding a redundant variable can still yield a correct algorithm, though slower. Omitting an essential variable can make the algorithm wrong.

## 4. Building the Example Problem Completely

Problem:

- There are `n` jobs indexed `0..n-1` in a fixed order.
- Job `i` has **cost `cost[i] >= 0`** and **value `value[i]`** (which may be negative, zero, or positive).
- Total cost of chosen jobs must be **≤ B**, with `B >= 0`.
- **Two jobs with consecutive indices cannot both be chosen**.
- Choosing **no jobs at all** is permitted, yielding value 0.
- The goal is to **maximize total value**. If multiple solutions tie for maximum value, the Java code **prefers skipping the current job** during reconstruction so the output is deterministic.

Example:

```text
index:       0   1   2   3   4
cost:        2   3   2   3   2
value:       6  10   8   9   7
B = 6

An optimal solution: choose indices [0,2,4]
Total cost = 2+2+2 = 6
Total value = 6+8+7 = 21
No two chosen indices are adjacent.
```

If there were only a budget and **no adjacency constraint**, a state like `(i,b)` would normally suffice for 0/1 knapsack in index order. It is the constraint interacting with the **immediately preceding choice** that forces adding the `previousTaken` flag.

## 5. State Definition and Meaning of the DP Value

Choose the convention of **DP looking from the present into the future** (memoization on suffix subproblems):

```text
F(i, b, p) =
    maximum additional total value obtainable
    by deciding jobs i, i+1, ..., n-1,

    where:
      b is the REMAINING budget, 0 <= b <= B
      p=1 if job i-1 was chosen; p=0 otherwise.

Profits from jobs at indices < i are NOT included in F.
```

Terminal case:

```text
F(n, b, p) = 0
```

No jobs remain, so the **future** profit is 0 regardless of remaining budget and `p`.

This state formulation guarantees:

- Each time `i` is examined, we decide **to take or skip exactly one job**.
- `i` always increases by 1, so the state dependency graph is acyclic.
- `b` never becomes negative because taking requires sufficient budget.
- `p` takes exactly two values, 0 or 1.
- Equivalent histories map to the same `F(i,b,p)`.

**Do not confuse the two definitions:** An alternative design could define `dp[i][b][p]` as the **maximum profit achieved so far** after processing `i` jobs and spending `b` budget. That is a forward DP where `b` means **budget spent**, not remaining. Both can be correct, but **initial conditions, transition direction, and answer extraction must strictly follow the chosen meaning**. Mixing them is a common source of bugs.

## 6. State Transition Formula

At state `F(i,b,p)` with `i < n`, there are two branches:

**Branch 1 — Skip job `i`:**

```text
skip = F(i+1, b, 0)
```

Current profit increases by 0; since job `i` is skipped, at job `i+1` the "previous job just taken" flag is 0.

**Branch 2 — Take job `i`:**

Valid only if `p == 0` and `cost[i] <= b`:

```text
take = value[i] + F(i+1, b-cost[i], 1)
```

If the condition fails, the `take` branch does not exist.

**Optimum:**

```text
F(i,b,p) = max(skip, take)     if take is valid
F(i,b,p) = skip                if take is invalid
F(n,b,p) = 0                   for all b,p
```

Because skipping all remaining items is always allowed, the optimal value of the remainder is **never less than 0**, even when negative values exist. This avoids assigning a negative-infinity sentinel to states that still have a valid empty solution.

**If the problem required spending exactly budget `B` instead of at most `B`**, the base case would differ: we could not set `F(n,b,p)=0` for all `b`, because having `b>0` left means not all budget was spent. In that case, a sentinel representing *infeasible* is typically needed, and adding to the sentinel must be avoided to prevent overflow. That is a **different problem**; do not reuse the formula above unchanged.

### Interpreting a Decision at a State

Suppose we are at `i=2`, `b=2`, `p=0`, `cost[2]=2`, `value[2]=8`:

- Skipping `i=2` gives `F(3,2,0)`.
- Taking `i=2` gives `8 + F(3,0,1)`.
- Choose the branch with the larger total value.

If only `p` changes from 0 to 1 at the same `i=2, b=2`, then the **take branch disappears**, because job `i−1` was chosen. That is precisely why `p` must be stored.

### Why Keep Only `b` Instead of Total Cost Spent?

Because the initial budget `B` is fixed and costs are nonnegative, **`b` summarizes the entire effect of past costs on the future**. Two histories with the same `b` have the same remaining allowance, even if they reached `b` using different subsets of jobs.

If the problem also required knowing which exact earlier jobs were chosen to check arbitrary conflicts (not just adjacency), `b` and `p` might **no longer suffice**; we would need an appropriate representation of the historical parts affecting those conflicts.

## 7. Proving the Formula Correct and Sufficient

### Step 1 — Every Future Solution Begins with One of Two Decisions

Since each job can only be **taken or skipped**, every feasible plan on jobs `i..n−1` belongs to exactly one branch:

- Do not take `i`.
- Take `i`.

There is no third case. The take branch exists only if `i−1` was not taken and enough budget remains. Thus the formula covers **all possible options**.

### Step 2 — Every Transition Preserves Constraints

- The skip branch spends no budget and sets `p=0`, matching that job `i` was just skipped.
- The take branch is considered only when `p=0` (no consecutive chosen pair) and `cost[i] <= b` (budget remains nonnegative after taking); it sets `p=1`, matching the new choice.
- When `i=n`, the sequence of choices is complete and no more jobs can be selected.

Hence every path permitted by the DP is a feasible selection under the problem definition.

### Step 3 — Subproblem Value Depends Only on `(i,b,p)`

Whether job `i+1` and subsequent jobs can be taken or skipped depends only on:

- Which job is next (`i`).
- How much budget remains (`b`).
- Whether taking the current job `i` is blocked by the immediately preceding job (`p`).

Data for the remaining jobs is fixed, so other parts of history have no effect. This proves **state sufficiency**. All histories with the same `(i,b,p)` share the same set of valid continuations and the same best value **from that point onward**.

### Step 4 — Induction on the Number of Remaining Jobs

- **Base case:** When `i=n`, `F=0` is optimal because no jobs remain.
- **Inductive hypothesis:** `F(i+1,·,·)` returns the true optimum for every state of the suffix starting at `i+1`.
- **Inductive step:** Every feasible schedule from `i` must start by skipping or taking `i`. The optimum of the remainder in each branch is computed accurately by the inductive hypothesis. Taking `max` over valid branches produces the exact optimum for `F(i,b,p)`.

The answer to the global problem is:

```text
F(0, B, 0)
```

No job before index 0 was chosen, so `p` initially equals 0.

### Step 5 — Termination

Each call to `F` advances from `i` to `i+1`, so **`n−i` strictly decreases**. The number of jobs is finite and `i=n` stops recursion. Memoization caches each state's result so it is not recomputed when reached via multiple paths.

Mathematical correctness must be distinguished from JVM memory/stack limits: huge `n` can cause a `StackOverflowError` due to `O(n)` recursion depth, or out-of-memory due to an `O(nB)` table. These implementation limits do not make the DP recurrence mathematically wrong, though they affect practical applicability.

## 8. State Count and Cost Analysis

Number of possible values:

- `i` from `0..n`, `n+1` values.
- `b` from `0..B`, `B+1` values.
- `p` in `{0,1}`, 2 values.

Maximum total formal states:

```text
2 * (n+1) * (B+1)
```

Not all states are always reachable, though a *dense* table still allocates space for all of them.

Each state is computed once, with at most two `O(1)` transitions. Therefore:

- **Time:** `O(n(B+1))` in the unit-cost integer operations model.
- **Memo/visited space:** `O(n(B+1))`.
- **Recursion stack:** `O(n)`.
- **Chosen indices list during traceback:** `O(n)` in the worst case.

Because `B` is the **numeric value of the budget**, not the number of bits used to encode `B`, this is a **pseudo-polynomial** algorithm, not polynomial time in the bit length of all inputs. If `B` is very large, such as hundreds of millions or billions, allocating an `O(nB)` table is usually infeasible.

**Two different kinds of cost:** Memoization avoids recomputing the same state, but does not guarantee a small number of states. State compression can reduce memory if only the optimal value is needed; reconstructing the exact chosen jobs may require storing decisions or recomputing.

### Comparison Table of State Designs

| Design | Sufficient? | Reason |
| --- | --- | --- |
| `F(i)` | No | Knows neither remaining budget nor previous job |
| `F(i,b)` | No | Does not know whether job `i−1` was just taken or skipped |
| `F(i,p)` | No | Does not know `b`, may exceed budget |
| **`F(i,b,p)`** | **Yes** | Sufficient to determine all valid actions and future profit |
| `F(i,b,p,fullHistory)` | Yes, but redundant | Stores extensive history that no longer affects future decisions |

This table applies **to the exact problem defined here**. Other problems may need more or fewer variables because the constraints and objective function change.

## 9. Complete Java 17+ Program

The program below uses **memoization over three coordinates** `(index, remainingBudget, previousTaken)`. Each entry has:

- `memo[i][b][p]`: maximum additional profit obtainable.
- `seen[i][b][p]`: whether the state has been computed, avoiding confusion between a valid value of 0 and "uncomputed."

After computing the optimum, the program **traces forward from the initial state** and picks the branch with the larger value; on a tie, it **skips the current job** for deterministic output. It returns `Selection(maximumValue, totalCost, selectedIndices)`; chosen indices are always strictly increasing and non-adjacent.

To keep the exercise clear, the code uses `int[]` for costs/values, `long` for total profit, rejects negative costs, and rejects `B=Integer.MAX_VALUE` because allocating an array of size `B+1` would overflow. Smaller `B` that are still too large for the JVM heap can still trigger `OutOfMemoryError`; in such cases, change the state-storage strategy.

Save as **`SufficientDpState.java`**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class SufficientDpState {
    record Selection(long maximumValue,
                     int totalCost,
                     List<Integer> selectedIndices) {}

    private static final class Solver {
        private final int[] costs;
        private final int[] values;
        private final int budget;
        private final long[][][] memo;
        private final boolean[][][] seen;

        Solver(int[] costs, int[] values, int budget) {
            this.costs = costs;
            this.values = values;
            this.budget = budget;
            int n = costs.length;
            memo = new long[n][budget + 1][2];
            seen = new boolean[n][budget + 1][2];
        }

        // F(i, remaining, previousTaken):
        // Maximum value obtainable from index i to the end.
        long best(int i, int remaining, int previousTaken) {
            if (i == costs.length) {
                return 0;
            }
            if (seen[i][remaining][previousTaken]) {
                return memo[i][remaining][previousTaken];
            }

            long skip = best(i + 1, remaining, 0);
            long answer = skip;

            if (previousTaken == 0 && costs[i] <= remaining) {
                long take = (long) values[i]
                        + best(i + 1, remaining - costs[i], 1);
                if (take > answer) {
                    answer = take;
                }
            }

            seen[i][remaining][previousTaken] = true;
            memo[i][remaining][previousTaken] = answer;
            return answer;
        }

        Selection solve() {
            long optimum = best(0, budget, 0);
            int remaining = budget;
            int previousTaken = 0;
            List<Integer> chosen = new ArrayList<>();

            for (int i = 0; i < costs.length; i++) {
                long skip = best(i + 1, remaining, 0);
                long take = Long.MIN_VALUE;

                if (previousTaken == 0 && costs[i] <= remaining) {
                    take = (long) values[i]
                            + best(i + 1, remaining - costs[i], 1);
                }

                // Tie-breaker: skip the current job.
                if (take > skip) {
                    chosen.add(i);
                    remaining -= costs[i];
                    previousTaken = 1;
                } else {
                    previousTaken = 0;
                }
            }
            return new Selection(
                    optimum,
                    budget - remaining,
                    List.copyOf(chosen));
        }
    }

    static Selection maximize(
            int[] costs, int[] values, int budget) {
        Objects.requireNonNull(costs, "costs must not be null");
        Objects.requireNonNull(values, "values must not be null");

        if (costs.length != values.length) {
            throw new IllegalArgumentException(
                    "costs and values must have equal lengths");
        }
        if (budget < 0) {
            throw new IllegalArgumentException(
                    "budget must be nonnegative");
        }
        if (budget == Integer.MAX_VALUE) {
            throw new IllegalArgumentException(
                    "budget too large for dense table");
        }
        for (int cost : costs) {
            if (cost < 0) {
                throw new IllegalArgumentException(
                        "costs must be nonnegative");
            }
        }
        return new Solver(costs, values, budget).solve();
    }

    private static void show(
            String label, int[] costs, int[] values, int budget) {
        Selection answer = maximize(costs, values, budget);
        System.out.println(label
                + ": value=" + answer.maximumValue()
                + ", cost=" + answer.totalCost()
                + ", indices=" + answer.selectedIndices());
    }

    public static void main(String[] args) {
        int[] costs = {2, 3, 2, 3, 2};
        int[] values = {6, 10, 8, 9, 7};

        show("Budget 6", costs, values, 6);
        show("Budget 5", costs, values, 5);
        show("Budget 3", costs, values, 3);
        show("Budget 0", costs, values, 0);

        show("Zero-cost B1",
                new int[]{0, 0, 1},
                new int[]{5, 7, 8}, 1);
        show("Zero-cost B0",
                new int[]{0, 0, 1},
                new int[]{5, 7, 8}, 0);

        show("Negative rewards",
                new int[]{1, 1, 1},
                new int[]{-4, 0, -2}, 2);

        show("Empty", new int[0], new int[0], 0);

        try {
            maximize(new int[]{-1}, new int[]{1}, 1);
        } catch (IllegalArgumentException ex) {
            System.out.println("Invalid: " + ex.getMessage());
        }
    }
}
```

Compile and run (JDK 17 or newer):

```bash
javac SufficientDpState.java
java SufficientDpState
```

**Exact stdout:**

```text
Budget 6: value=21, cost=6, indices=[0, 2, 4]
Budget 5: value=17, cost=5, indices=[1, 4]
Budget 3: value=10, cost=3, indices=[1]
Budget 0: value=0, cost=0, indices=[]
Zero-cost B1: value=13, cost=1, indices=[0, 2]
Zero-cost B0: value=7, cost=0, indices=[1]
Negative rewards: value=0, cost=0, indices=[]
Empty: value=0, cost=0, indices=[]
Invalid: costs must be nonnegative
```

### Why Each Case Is Correct

- **Budget 6:** Indices 0, 2, 4 are non-adjacent, total cost 6, and value 21. No feasible selection has higher value.
- **Budget 5:** Jobs 1 and 4 have total cost `3+2=5` and value `10+7=17`, better than all remaining options.
- **Budget 3:** Choosing only job 1 gives value 10; budget is insufficient to combine more profitable options.
- **Budget 0 (main sample):** Every job has positive cost, so nothing can be chosen.
- **Zero-cost B1:** Job 0 (cost 0, value 5) and job 2 (cost 1, value 8) are non-adjacent, totaling 13.
- **Zero-cost B0:** Even with budget 0, zero-cost jobs can still be selected. Because the first two jobs are adjacent, choosing job 1 for 7 beats choosing only job 0 for 5.
- **Negative rewards:** All jobs can be skipped; negative or zero values do not improve the objective. On a tie at 0, the reconstruction rule prefers skipping, returning an empty list.
- **Empty:** No jobs remain, `F(0,0,0)=0`.
- **Invalid:** Negative costs violate the nonnegative-budget model and are rejected rather than letting negative costs increase the budget.

**Why does the program need `seen`?** The optimal DP value can be 0 (empty array or all negative values). Using `memo==0` to mean uncomputed would cause the program to recompute states whose answer is 0, potentially degrading runtime severely. `seen` separates "already computed" from "value equals 0."

**Why use `long` for total value?** Summing multiple `int` values can overflow `int`. Casting `(long) values[i]` before addition performs `long` arithmetic. This problem maximizes total value, not the count of jobs.

**Why does the code not mutate input arrays?** `Solver` only reads `costs` and `values` without swapping or reassigning elements. If a caller mutates the arrays **concurrently** while `Solver` computes, the input is no longer fixed; that scenario requires synchronization or defensive copying beforehand, outside the basic model.

## 10. Reconstructing the Solution from a Sufficient State

Not every DP problem asks only for the **optimal value**; many ask for the **actual selection**. If the state and transitions are accurately modeled, we can reconstruct by comparing the optimal values of the branches.

From `(i,b,p)`:

1. Compute `skip = F(i+1,b,0)`.
2. If the take branch is valid, compute `take = value[i]+F(i+1,b-cost[i],1)`.
3. If `take > skip`, append index `i` to the answer, decrease `b`, and set `p=1`.
4. Otherwise, skip `i` and set `p=0`.
5. Increment `i` and repeat until `n`.

The code uses a **"skip on tie" rule**, so the output may **not be** the unique optimal plan, yet it achieves the same optimal value. If a secondary objective requires picking the **fewest jobs** or the **lexicographically smallest index sequence**, the tie-breaking criterion must be redefined; `take > skip` alone does not necessarily satisfy that secondary goal.

A DP state sufficient for the **optimal value** does not always directly contain every chosen object; the plan can be **traced from the branches** as shown here, or by storing *parent pointers* if transitions cannot be easily re-evaluated.

## 11. Choosing States for Familiar Problem Classes

### 11.1. 0/1 Knapsack Without Adjacency Constraints

When each item can be picked at most once under a budget/weight limit, state `F(i,b)` (considering item `i`, remaining `b`) is sufficient:

```text
F(i,b) = max(
    F(i+1,b),
    value[i] + F(i+1,b-cost[i]) if cost[i] <= b
)
```

`p` is unnecessary because picking the previous item **does not forbid** picking the current item. Adding `p` here would be redundant and double the state count.

### 11.2. Binary Strings Without Two Consecutive 1s

When counting binary strings of length `n` without `"11"`, state `F(i,lastBit)` suffices: `i` is the position being filled, and `lastBit` indicates whether the previous position was 0 or 1. There is no budget, so `b` is not needed.

- Placing 0 is always valid, transitioning to `(i+1,0)`.
- Placing 1 is valid only if `lastBit=0`, transitioning to `(i+1,1)`.
- At `i=n`, return **1 completed way** rather than 0, because we are **counting ways**.

This shows that **base cases depend on the DP quantity**. A total-profit maximization formula uses 0 at the leaves, whereas a counting formula usually uses 1 at valid leaves.

### 11.3. LCS — Longest Common Subsequence

Given two strings `A` and `B`, state `L(i,j)` is the LCS length of suffixes `A[i..]` and `B[j..]`. Two indices `i,j` suffice because the remainder depends solely on the two unexamined suffixes.

```text
If i == |A| or j == |B|: L(i,j) = 0
If A[i] == B[j]:         L(i,j) = 1 + L(i+1,j+1)
Otherwise:               L(i,j) = max(L(i+1,j), L(i,j+1))
```

Here we do not need to store the chosen string inside the state to compute the **optimal length**; it can be traced afterward. If the task requires **counting distinct LCS strings**, the recurrence and merging logic can become more complex due to duplicate ways of forming the same string.

### 11.4. Grid Paths with Keys and Doors

When finding a path on a grid where certain doors open only after picking up a key, two histories reaching **the same coordinate `(r,c)`** may differ in the keys they carry. State `(r,c)` alone is insufficient.

One representation is `(r,c,keysMask)`, where each bit of `keysMask` indicates whether a specific key type has been collected. Only histories reaching the same coordinate with the same mask can be merged with respect to future movement, **assuming no other historical constraints exist**.

Depending on whether the graph has cycles and edge weights, this problem may require **BFS/Dijkstra on the state graph** rather than DP on a DAG; the idea that "the state contains sufficient information for the future" remains the same.

### 11.5. Digit DP

When counting numbers satisfying digit-based conditions, the state typically includes:

- `pos`: which digit position is being decided.
- `tight`: whether the current prefix still matches the upper-bound prefix or is already strictly smaller.
- `started`: whether a nonzero digit has started or we are still in leading zeros.
- Necessary statistics such as digit sum, remainder mod `m`, or previous digit, if constrained by the problem.

Omitting `tight` can allow generating numbers above the bound; omitting `started` in problems where leading zeros have special meaning can miscount. Not every digit DP needs all these flags; they are added **when future constraints depend on them**.

### 11.6. Problems with Resources and Cooldown

If a decision triggers a **cooldown** before being allowed again, the state may need the number of remaining wait steps or a flag indicating "just performed the restricted action." Storing only time index `i` can be insufficient. If remaining resources or a "currently holding an asset" status affects the next transaction, that information must be stored.

For instance, in a stock trading problem with fees, `(day,holding)` can suffice if there is no cooldown or transaction cap; once cooldown or a transaction cap is added, the state must be re-evaluated. **There is no fixed set of DP coordinates that fits all variants.**

## 12. State Compression: Only After Proving What Can Be Dropped

**State compression** aims to reduce dimensions or memory layers, but never drop a variable merely because it looks expensive.

There are at least three distinct kinds of optimizations:

1. **Drop redundant variables:** If a variable is completely determined by the remaining variables, do not store it separately. For example, with fixed total items and initial budget `B`, `spent=B-remaining`, so there is no need to store both `spent` and `remaining`.
2. **Merge equivalent histories:** Two states can only be merged if their sets of valid continuations and optimal future values are equivalent. In our example problem, `p=0` and `p=1` generally **cannot be merged**.
3. **Rolling array:** If `F(i,...)` depends only on layer `i+1`, we can keep two layers to save memory while still retaining **the logical coordinates** `(i,b,p)` in the formula. This is **memory compression**, not removing a problem dependency.

For the budget + non-adjacent problem:

- Recursive memoization uses `O(nB)` memory for the whole table (plus `O(n)` stack).
- If only the **optimal value** is needed, we can compute from `i=n−1` down to 0 using **two layers** `F(i+1,b,p)` and `F(i,b,p)`, each holding `O(B)` cells for the two values of `p`.
- When **reconstructing the chosen sequence**, keeping just two layers is usually insufficient for immediate backward traceback; we must store decisions, recompute portions, or use another reconstruction technique.
- In a forward DP updating a `b` array in-place, check **whether `b` iterates upward or downward** to avoid using an item multiple times in a 0/1 problem.

**Warning:** "Rolling layers" and "deleting `p`" are not equivalent. Rolling layers preserve the distinction between `p=0` and `p=1` at each `i`; deleting `p` loses whether the next selection is valid.

## 13. A General State-Design Process for Many Problems

### Step A — State the Exact Objective

First write a clear sentence: "Maximize total profit," "Minimize cost," "Count ways," or "Check existence." This determines the combiner in the transition: `max`, `min`, summing ways, or logical `OR`.

### Step B — Determine the Decision Order

Are decisions made per item, per position, per day, or over an interval? If each step processes item `i`, index `i` is usually a natural state coordinate. For *interval DP*, both left and right indices may be needed to specify the subrange; a single index `i` does not suffice.

### Step C — List Future Constraints

For each constraint, ask **what information from the past can change the next decision**:

| Constraint / Condition | Information Usually Needed |
| --- | --- |
| Budget limit | Total spent or remaining budget |
| No two adjacent elements | Flag indicating previous element was chosen |
| No reusing elements | Index processed or set used, depending on order |
| Transaction count limit | Transactions remaining or used |
| Path requiring keys | Bitmask of collected keys |
| Digit prefix bound | Position and `tight` flag |
| Counting strings avoiding a pattern | Automaton state representing matched pattern prefix |
| Maintaining order across two strings | Two position indices |

Do not include a variable just because it appears in the prompt: add it to the state only when it affects **continuation feasibility or remaining value**.

### Step D — Define the Exact Question `dp(state)` Answers

A good definition specifies **the set of future choices**, **remaining constraints**, **value units**, and **termination point**. For instance, "`F(i,b,p)` is the maximum extra profit from considering jobs `i` onward with budget `b` remaining and `p` indicating the previous job's status" is far clearer than "`dp[i][b][p]` is the answer."

### Step E — Write All Actions and Transitions

Enumerate **all** possible choices completely. For each action:

- Under what condition is it allowed?
- To which state does it transition?
- What value does it add?
- Does it preserve constraint invariants?
- Which index or quantity decreases/increases to guarantee termination?

If computing a transition requires asking "what happened three steps ago?", the state is insufficient. Add the exact relevant information, such as a finite-state machine state representing the remembered history.

### Step F — Seek a Counterexample to the State Design

Construct two histories `H1, H2` that have **the same state** by your definition yet differ in continuation capability. This is a powerful way to catch missing variables. After adding a variable, repeat the check.

### Step G — Prove Correctness and Estimate Scale

Prove that each state faithfully represents all merged histories; each transition is both valid and exhaustive; base cases are right; and an acyclic evaluation order exists (or an appropriate algorithm if cycles exist). Count states and transitions **before implementing** to decide between dense storage, sparse storage, or another approach.

## 14. Common Mistakes

1. **Storing only `i` because "we processed up to `i`."** If budget or short-term history affects the future, the state is incomplete.
2. **Storing `(i,b)` for a problem forbidding consecutive picks.** Two histories with the same `b` can differ on whether `i−1` was picked or skipped.
3. **Storing the entire choice sequence in the state when a single flag suffices.** Can cause an unnecessary exponential blowup in state count.
4. **Confusing remaining budget with spent budget.** Mixing their meanings causes wrong feasibility checks and wrong transitions.
5. **Not clarifying whether `dp` represents past or future.** Best-achieved-to-state and best-remaining-value have different base cases and transitions.
6. **Adding accumulated profit as a state dimension just because we maximize it.** In many problems with additive objectives, profit is the **DP value**, not a state coordinate.
7. **Using 0 to mean "uncomputed."** An optimal value of 0 is completely valid; use a `seen` table or an unambiguous sentinel.
8. **Using the take branch without checking `p=0`.** Violates the non-adjacency rule.
9. **Skipping the budget check before taking.** Can produce negative `b` or out-of-bounds array access.
10. **Wrong base case for counting problems.** Counting valid completions at the terminal state usually returns 1, unlike profit maximization which returns 0.
11. **Not storing key/resource state in pathfinding.** Two histories reaching the same cell can have different continuation capabilities.
12. **Using DAG-style DP on a problem with unhandled cycles.** Can create cyclic dependencies and non-terminating recursion; use a method suited to the state graph.
13. **Compressing memory and accidentally dropping a logical coordinate.** A rolling array reduces stored layers; it does not eliminate the `previousTaken` constraint.
14. **Wrong loop direction for 0/1 updates.** When each item can be taken at most once, updating in-place in the wrong direction can reuse the same item.
15. **Forgetting secondary objectives when ties exist.** If the problem asks for fewest items, lexicographic order, or stability, tie-breaking rules must be defined.
16. **Assuming `budget=0` always returns value 0.** There may be a job with `cost=0` and `value>0`; the Java example shows budget 0 still selects job 1.
17. **Allowing negative costs even though the recurrence assumes nonnegative costs.** Negative costs can increase `b` beyond `0..B`; a different model is required.
18. **Ignoring state cost in terms of `B`.** Pseudo-polynomial `O(nB)` can exhaust memory when `B` is huge even if `n` is small.
19. **Treating `StackOverflowError`/`OutOfMemoryError` as a flaw in the mathematical recurrence.** The formula may be correct while requiring a different implementation technique at scale.
20. **Using `p` without resetting it when skipping.** After a skip branch, the previous element for the next step was **not taken**, so `p=0` must be passed.
21. **Merging states without comparing future conditions.** Two histories sharing `i` but differing in resources or last action are not necessarily equivalent.
22. **Confusing boolean reachability, counting, and max/min.** The same state coordinates can require different transition operators and base cases depending on the objective.
23. **Allocating `[n][B+1][2]` when `B` is huge without checking resources.** May run out of memory; consider sparse tables/maps or another algorithm under suitable constraints.
24. **Calling a state "minimal" just because it has few dimensions.** Few dimensions with missing information is wrong; a correct higher-dimensional state can be optimized later with proof.

## 15. Practice Exercises with Answers

**Exercise 1.** There are `n` elements, each with a cost and a value; budget `B`; no constraint between adjacent elements. Is state `F(i,b)` sufficient?

**Answer:** Yes, provided every element from `i` onward is chosen at most once in order, costs are nonnegative, and the goal is maximizing total value within budget `b`. There is no need to remember the previous element because it does not affect current choice validity.

**Exercise 2.** Add the constraint "do not choose two adjacent elements." Why must `p` be added?

**Answer:** Two histories with the same `(i,b)` that differ on whether element `i−1` was chosen have different valid action sets: one cannot choose `i`, the other can. Hence the state needs `F(i,b,p)`.

**Exercise 3.** With `B=4`, costs `[2,2,2]`, values `[1,1,100]`, give two different histories having the same `(i=2,b=2)` yet differing in the ability to choose the third element.

**Answer:** History A takes index 0 and skips 1 so `p=0`, allowing index 2. History B skips 0 and takes 1 so `p=1`, forbidding index 2. This is a counterexample against state `(i,b)` alone.

**Exercise 4.** Given `costs=[2,3,2,3,2]`, `values=[6,10,8,9,7]`, `B=6`. What are the optimal selection and total value?

**Answer:** Choose indices `[0,2,4]`, cost `2+2+2=6`, total value `6+8+7=21`. Chosen elements are non-adjacent.

**Exercise 5.** Why is `totalValueSoFar` not stored as a state dimension in the Java example?

**Answer:** `F` is defined as the optimal value **from now onward**. Two histories with the same `(i,b,p)` share the same optimal future; past accumulated value is added outside. Adding `totalValueSoFar` would create duplicate states with identical continuations.

**Exercise 6.** If DP counts binary strings of length `n` not containing `"11"`, should position `i=n` return 0 or 1?

**Answer:** Return **1** for a valid state, because one complete string has been formed. In profit-maximization DP, running out of elements usually has remaining profit 0. Different objectives lead to different base cases.

**Exercise 7.** If two histories reach the same cell `(r,c)` but one has a key and the other does not, is state `(r,c)` sufficient?

**Answer:** Not yet, if a door along future paths requires that key. We must add the collected key set, typically encoded as a bitmask, or an equivalent quantity.

**Exercise 8.** Does compressing `F(i,b,p)` from `n` layers of `i` down to two layers eliminate variable `p`?

**Answer:** No. We can reduce **storage along `i`**, yet we still must store values corresponding to both `p=0` and `p=1` in each layer; merging them would lose feasibility information for the next choice.

**Exercise 9.** With `n=100`, `B=1000`, and `p` taking two values, roughly how many cells does a dense DP table have (ignoring minor differences at `i=n`)?

**Answer:** Roughly `2 × 100 × 1001 = 200,200` cells for each `memo` or `seen` table over `i=0..99`. That is `O(nB)` size, plus separate overhead for multidimensional arrays and stack.

**Exercise 10.** Why does `budget=0` not always return profit 0?

**Answer:** A job with `cost=0` can still be chosen. If `value>0` and adjacency is not violated, taking it improves profit without spending budget. For example, with `cost=[0,0,1]`, `value=[5,7,8]`, `B=0`, index 1 can be chosen to receive 7.

**Exercise 11.** A state is sufficient but also includes `fullHistory`. What is wrong with it?

**Answer:** Not necessarily wrong in **correctness**, but wasteful; many equivalent histories are treated as distinct states, defeating memoization and potentially causing an enormous state space.

**Exercise 12.** To do DP for the constraint "the index gap between any two chosen jobs must be at least 3," is a 0/1 `previousTaken` flag enough?

**Answer:** No. We need to know how many indices remain before another selection is allowed, or store sufficient information about the most recent selection. For example, a `cooldown` variable taking values `0, 1, 2` can track how many subsequent steps are blocked; transitions must match the exact gap-counting rule.

## Key Takeaways

**A DP state with sufficient information for the future** is a summary of the past such that all histories sharing that state have **the same valid future choices and the same optimal remaining value**. Start by asking "What does the past still affect?" and try building **two histories with the same state yet different futures** to expose missing variables. Clearly write the meaning of `dp(state)`, transitions, base cases, sufficiency/validity proofs, state counts, and costs. For the problem with **a budget and no adjacent selections**, `F(i,remaining,previousTaken)` is sufficient, whereas `F(i,remaining)` is not. Only compress dimensions or roll layers after preserving every piece of information that affects subsequent decisions.
