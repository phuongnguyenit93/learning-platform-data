# Distinguishing Proved Optimality from Good Heuristics

When designing **greedy algorithms**, we repeatedly pick an option that looks best **right at the current moment**: picking the earliest-finishing job, taking the largest coin denomination, picking the item with the highest value per unit weight, or choosing the lightest edge.

Such rules can be simple, fast, and perform well across many experiments. Yet a strategy that "sounds plausible," "passed several test datasets," or "always makes the locally best choice" **does not automatically produce a globally optimal solution**. Three conclusion levels must be distinguished:

1. **Proved optimal:** for all inputs satisfying the exact assumptions, the strategy returns a valid solution achieving the exact optimal objective value.
2. **Near-optimal with guarantee:** there is a proved ratio or bound relative to the optimum, though exact optimality is not always achieved.
3. **Good heuristic:** chosen for intuition or observed empirical performance; can be useful, yet lacks a proof of optimality or an approximation guarantee across the entire input class under consideration.

This lesson belongs to **Greedy Algorithms** in Computer Science Algorithms. The focus is not memorizing "greedy tricks," but learning how to **identify applicability conditions, prove or refute a selection rule**, construct small counterexamples, and accurately state the guarantee level of a result.

## 1. What Is an Optimal Solution?

An optimization problem consists of:

- **Inputs** and validity constraints.
- **Feasible solution set:** every solution satisfying all conditions.
- **Objective function:** the quantity to maximize or minimize.
- **Optimal answer:** a feasible solution no worse than any other feasible solution under the objective function.

For example: given time intervals for jobs, each with start and finish times, select **the maximum number of non-overlapping jobs**. A non-overlapping set of jobs is **feasible**. A set with the greatest number of jobs among all feasible sets is **optimal**.

If an algorithm returns 4 valid jobs, we know it satisfied **feasibility**. Yet to claim optimality, we must prove **no valid set of 5 jobs exists**. "I tried a few other combinations and didn't see 5" is not a general proof.

### Three Concepts That Must Not Be Conflated

**Optimality of the result** asks: does the solution achieve the best objective value?

**Algorithm complexity** asks: how much time and memory are needed? An O(n log n) algorithm can give wrong answers; an O(n²) dynamic programming algorithm can still be optimal. Speed does not replace correctness.

**Worst-case guarantee** asks: what is promised across every input in the stated class? Running fast and accurately on many arrays only provides empirical evidence on those arrays, not a guarantee for all arrays.

For a **maximization** problem with positive optimum, an approximation algorithm might carry a proof `ALG >= OPT / c` for constant `c >= 1`. That is an **approximation guarantee**, not exact optimality unless c=1 under appropriate assumptions. For minimization, inequality direction typically flips, e.g. `ALG <= c * OPT`. Specify signs and the `OPT=0` edge case before applying ratios.

A heuristic may **happen to return an optimal solution** on a given input. That does not turn the heuristic into an optimal algorithm for **all** inputs.

## 2. What Is Greedy Thinking and Why Is It Appealing?

A greedy algorithm typically repeats these steps:

1. Observe remaining feasible choices.
2. Pick one choice that is **best under a local rule**.
3. Commit to that choice or part of the state.
4. Shrink the problem and continue, usually without backtracking.

Example: pick the job with the earliest finish time, then pick the next compatible job that also finishes earliest.

Advantages of greedy design:
- Simple rules, convenient for sort-then-scan patterns.
- Can save time and memory compared to enumerating all options.
- Handles large datasets when local selection is cheap.
- With suitable mathematical structure, **invariants** and **exchange theorems** allow concise optimality proofs.

However, a **local rule** carries no built-in proof of its impact on the future. A tempting decision now can destroy many good options later. For example, a long job starting early can block many short jobs, or the largest coin denomination can force using extra small coins.

### Two Commonly Examined Properties

**Greedy-choice property:** there exists an optimal solution that can start with the choice produced by the greedy rule. We must prove that choice is **safe**, i.e., can be locked in without losing the ability to reach an optimum.

**Optimal substructure:** after locking in the safe choice, the remainder of an optimal solution can be solved as an optimal corresponding subproblem.

Optimal substructure **alone** is insufficient to prove a greedy rule. Many dynamic programming problems have optimal substructure yet arbitrary local choices fail. You must prove the **specific local rule** is safe.

## 3. Example of Proved Optimality: Selecting Maximum Non-Overlapping Jobs

### 3.1. Exact Problem Statement

Given n jobs; each job is a **half-open** interval `[start,end)` with `start < end`. Two jobs can be chosen together if they have **no overlapping time**. Because intervals are half-open, a job ending at t and another starting at t are compatible.

Assume:
- Every job has **equal value 1**.
- No extra constraints such as staffing, groups, costs, or complex deadlines.
- The objective is **maximizing the count of selected jobs**, not total duration or total bonus.
- Reordering jobs by finish time is permitted.

This is unweighted **interval scheduling**. Under these exact assumptions, the greedy rule **pick the earliest-finishing compatible job** is optimal.

### 3.2. Algorithm

1. Sort jobs by **finish time ascending**.
2. Initialize the latest finish time of a selected job `lastEnd` sufficiently small.
3. Scan left to right. If `job.start >= lastEnd`, select the job and update `lastEnd=job.end`. Otherwise, skip.
4. Return the selected list.

Example:

| Job | Half-open interval |
| --- | --- |
| A | [1,3) |
| B | [2,5) |
| C | [3,4) |
| D | [0,7) |
| E | [4,6) |
| F | [5,9) |
| G | [6,8) |
| H | [8,10) |

Finish order is **A (3), C (4), B (5), E (6), D (7), G (8), F (9), H (10)**.

Scan sequentially:
- Select **A [1,3)**; `lastEnd=3`.
- Select **C [3,4)**; `lastEnd=4`.
- B starts at 2, less than 4 → skip.
- Select **E [4,6)**; `lastEnd=6`.
- D starts at 0 → skip.
- Select **G [6,8)**; `lastEnd=8`.
- F starts at 5 → skip.
- Select **H [8,10)**; `lastEnd=10`.

We get **[A,C,E,G,H]**, totaling **5 jobs**. Importantly, the algorithm does not merely "work on the example"; it has a **general optimality proof** below.

### 3.3. Proof via Exchange Argument

Consider the remaining feasible jobs at a step, after the finish time fixed by prior steps. Let **g** be the earliest-finishing compatible job chosen by greedy.

Pick an optimal solution **O** for the remaining problem. If O already has g in the first position, no edit is needed. Otherwise, let **o** be the chronologically first job in O.

Because g finishes earliest among all compatible jobs:
\[
finish(g) \le finish(o).
\]

Replace **o with g** in O. All other jobs in O start **no earlier than finish(o)** since O is feasible, so they also start no earlier than finish(g). Thus they **remain compatible** with g.

The replacement:
- Does not change the selected count: still **one** job replacing one job.
- Does not break feasibility.
- Does not reduce the objective value: every job has weight 1, so the count is unchanged.

Hence there exists **at least one optimal solution** starting with **g**. That is the **greedy-choice property** proved, not assumed.

After selecting g, the remainder is an identical problem on jobs with `start >= finish(g)`. Applying the same argument inductively, subsequent choices are also safe. Therefore the overall algorithm returns the **maximum job count**.

**Note:** this proof does not say g appears in *every* optimal solution; proving there is **one** optimal solution compatible with g suffices to lock in the greedy choice.

### 3.4. Complexity

For n jobs:
- Sorting by finish time: **O(n log n)**.
- Compatibility scan: **O(n)**.
- Total: **O(n log n)**; if input is guaranteed already sorted by end, the scan is just O(n).

Memory depends on implementation: building a selected-jobs list takes up to O(n) output space; copying the list before sorting also takes O(n). Do not call the whole example O(1) space just because the scan check uses a couple of variables.

## 4. Counterexample: "Shortest Job First" Is Not Optimal

Another intuition: **shorter jobs consume less time**, so pick the compatible job with the **smallest duration**. Sounds plausible, yet fails for **maximizing non-overlapping job count**.

Only three jobs are needed:

~~~text
L = [0,3)   (length 3)
M = [3,6)   (length 3)
S = [2,4)   (length 2)
~~~

**Shortest duration first** rule:
1. Pick S because length 2 is smallest.
2. S overlaps L on [2,3) and M on [3,4).
3. Neither L nor M can be added. Result **1** job.

Yet picking **L then M** is completely feasible, since L ends at 3 and M starts at 3. Result **2** jobs, greater than 1.

Thus this example **refutes the claim** "shortest job first is always optimal." Just **one valid counterexample** suffices to disprove a claim for **all** inputs.

### Another Counterexample: Earliest Start First

~~~text
X = [0,10)
Y = [1,2)
Z = [2,3)
W = [3,4)
~~~

Picking **earliest start** takes X and gets only 1 job. Picking Y, Z, W gets **3 jobs**, which is better. Thus "starting early" does not equal "leaving more opportunities" — you must prove a **property directly tied to future selection ability**. **Earliest finish** has that property, whereas earliest start does not.

### Why Can Two Heuristics Still Perform Well on Many Datasets?

If a dataset happens to have short jobs that also finish early, both rules may match. A heuristic may often approach optimal on familiar data distributions. That is **empirical observation**, not a restoration of a general proof refuted by a counterexample.

If the objective changes—say **minimizing total duration of exactly k jobs**, or adding a job-count cap—the analysis must change. You cannot transfer a proof for **maximum unweighted count** to a different problem.

## 5. Classic Counterexample: Coin Change by Largest Coin First

Problem: given coin denominations in a positive integer set, with **unlimited supply** of each denomination. For target `amount`, use the **fewest coins** to sum exactly to `amount`.

An intuitive heuristic:
1. Take the largest denomination not exceeding the remaining amount.
2. Subtract that denomination.
3. Repeat until the amount is met or no progress is possible.

**This is the largest-denomination-first greedy rule.** It can be optimal on specific coin systems, yet **is not optimal for all coin systems**.

### Minimal, Easy-to-Check Counterexample

~~~text
Coins:  [1,3,4]
Amount: 6

Largest-first greedy: 4 + 1 + 1 = 6 -> 3 coins
Better plan:          3 + 3     = 6 -> 2 coins
~~~

With just one dataset, we proved "always pick the largest coin first" **lacks a general optimality guarantee**.

We can confirm 2 coins is optimal: no coin has value 6, so 1 coin is impossible; two coins 3+3 equal 6. Thus the optimal value is 2.

### Counterexample Failing to Find a Solution Even When One Exists

If denominations are **[3,4]** and amount=6:
- Picking 4 first leaves 2; no coin has denomination ≤2, so the heuristic reports failure.
- Yet **3+3=6** is a feasible solution.

Thus greedy can not only use **more coins** but also **fail to find an existing solution** when the coin system lacks a 1-coin or suitable structure.

### Why Not Extrapolate from a Familiar Coin System?

Many currency systems are designed so largest-first works well, yet correctness depends on the **specific denomination set and constraints**. Succeeding on a few amounts does not prove correctness for all amounts. Given an arbitrary coin system, you must prove the system has properties enabling greedy or use a general method.

An approach with guaranteed optimality for moderate non-negative integer amounts is **dynamic programming**:

\[
dp[s] = 1 + \min_{c\in coins,\,c\le s} dp[s-c],
\]

with `dp[0]=0` and unreachable states set to infinity. The recurrence inspects **every first-coin choice**, avoiding locking into the intuitive largest coin. Once `dp[amount]` is found, storing the chosen coin lets us reconstruct the plan.

Iterating over sums from 1 to `amount` takes **O(amount × m)** time with m denominations and O(amount) space. This is **pseudo-polynomial** in the numeric value of `amount`; never claim it is polynomial in the bit-length of `amount` in general.

## 6. The Same Greedy Principle Can Work in One Problem and Fail in Another

### 6.1. Fractional Knapsack: Highest Density Is Optimal

Items have positive weights and non-negative values, with capacity limit W. **Fractions of each item may be taken** in any ratio from 0 to 1, and gained value scales linearly with the fraction of weight taken. Objective is maximizing total value.

Sorting by **value density `value/weight` descending** and taking as much as possible in that order yields an optimal solution.

**Exchange argument:** suppose a feasible solution takes a positive amount from a lower-density item `d_low`, while a higher-density item `d_high` still has room to be taken. Shifting `epsilon` weight from the lower item to the higher item increases value by `epsilon × (d_high - d_low) > 0`. Thus an optimal solution cannot pass up available higher-density mass to take lower-density mass. That leads directly to taking highest density first.

The condition that **items may be split** is critical to shifting `epsilon`. If items cannot be split, that swap may be invalid.

### 6.2. 0/1 Knapsack: Highest-Density Rule Can Fail

Suppose capacity W=50 and three items:

| Item | Weight | Value | Value / weight |
| --- | ---: | ---: | ---: |
| A | 10 | 60 | 6 |
| B | 20 | 100 | 5 |
| C | 30 | 120 | 4 |

Using "highest density first" in **0/1 knapsack**:
- Pick A (10,60) and B (20,100), total weight 30, value 160.
- C weighs 30, unable to fit in the remaining 20 capacity.
- Total is only **160**.

Yet picking **B+C** uses weight 50 and achieves total value **220**, greater than 160. The density greedy rule is **not optimal** for this 0/1 instance.

In **fractional knapsack**, we can take A, B, and **2/3 of C**, using all 50 weight for value `60+100+80=240`; that is the case where highest density works thanks to splittable items.

With the exact same "highest value per weight" criterion, **different feasible solution sets** flip correctness completely. Therefore one must never overlook whether items are splittable in the specification.

### 6.3. Problems with Similar Preconditions

Several famous algorithms rely on local choices with proved optimality **when preconditions hold**:

- **Kruskal** picks the lightest acyclic edge to build a minimum spanning tree in an undirected weighted graph; proved via the cut property and edge exchange.
- **Dijkstra** settles the unsettled vertex with smallest tentative distance; guaranteed optimal shortest paths when edge weights are **non-negative** under standard assumptions.
- **Huffman** repeatedly merges the two smallest weights/frequencies to build a prefix code with optimal weighted length in the right model.

Never think every "smallest first" rule is right, or that one algorithm's preconditions carry over automatically to another. In every problem, check the **objective function, feasible set, and specific exchange/invariant argument**.

## 7. How to Prove a Greedy Algorithm Is Truly Optimal

A helpful reasoning framework:

### Step 1 — Define Inputs, Feasibility, and Objective Precisely

State indexing, whether duplicates are allowed, whether splitting is allowed, closed vs. half-open intervals, weighted vs. equal choices, and whether the goal is min or max.

A tiny contract change can shatter a proof. For job schedules, "most jobs" and "most total profit" are distinct objectives.

### Step 2 — State the Selection Rule Mathematically

For example: "pick the compatible job with the **smallest finish**," not a vague "pick the best job." If ties on finish occur, specify whether any tied job works or a specific tie-breaker is needed.

A rule must be crisp enough to apply at every valid state and implement deterministically.

### Step 3 — State the **Invariant** and Remaining Subproblem

After picking part of the solution, what stays true? Does the remaining unselected part form a problem of the same kind? Given fixed prior choices, are future choices constrained by a simple condition?

For interval scheduling, after a job ending at t, only jobs starting at time ≥t remain eligible.

### Step 4 — Prove the Greedy-Choice Property

Multiple methods apply:

**Exchange argument:** take any optimal solution, prove one of its choices can be replaced with the greedy choice **without lowering objective value or breaking feasibility**. After replacement, an optimal solution exists sharing greedy's first step.

**"Stays ahead" method:** prove that after every k steps, greedy's state is no worse than any competing plan under a suitable measure. For unweighted scheduling, greedy's k-th finish time is no later than the k-th finish time of any feasible schedule with at least k jobs. Hence no schedule can select more jobs than greedy.

**Cut / structural invariant:** in some graph problems, use the cut or cycle property to show a choice can belong to an optimal solution.

A proof must explain **why optimality is never lost** when committing to the local choice. "Picking smallest is best" is not a proof.

### Step 5 — Solve the Subproblem and Prove Termination

Once the greedy step is proved safe, show the remaining problem has the same form, the algorithm shrinks state, and it eventually terminates. Combining safe steps by induction yields global optimality.

### Step 6 — Look for Counterexamples Before Trusting Too Soon

When no proof emerges, search for inputs where the local choice **conflicts with the future**. Watch out especially for:
- One long choice blocking multiple short choices.
- Largest-first leaving an awkward remainder.
- Good ratio items whose sizes cannot be split.
- Equal values where tie-breaking impacts the result.
- Added constraints such as weights, deadlines, or count limits.

Counterexamples do more than reveal bugs; they also pinpoint **missing assumptions** or a better algorithm.

## 8. How Does Testing Help If It Does Not Replace Proof?

**Testing** helps catch implementation bugs, edge cases, wrong comparison operators, and counterexamples to a conjecture.

**Exhaustive testing on small inputs** can surface counterexamples quickly:
1. Generate all small schedule sets or valid random samples.
2. Run the candidate greedy algorithm.
3. Use brute force over all subsets to compute the exact optimal answer.
4. Compare both **feasibility** and **objective value**.
5. When they differ, shrink the input down to a clear minimal counterexample.

For coin change, dynamic programming serves as an oracle on moderate amounts; for interval scheduling, enumerating subsets at small n is a reasonable oracle.

Yet passing even a million test cases only speaks for **those one million tested cases**. It proves nothing about infinitely many inputs or the entire large input class. In reports, clearly distinguish "tested with no failures" from "proved optimal."

On the other hand, one small counterexample **suffices** to refute "optimal on all inputs" as long as the counterexample satisfies every precondition of the claim.

## 9. Java 17: Contrasting Proved Algorithms with Heuristics

This complete program illustrates:
- **Earliest-finish scheduling** on half-open intervals: proved optimal for maximizing job count.
- **Shortest-duration-first**: a heuristic with a counterexample of just three jobs.
- **Largest-denomination-first coin change**: a heuristic using 3 coins on `[1,3,4]`, amount=6.
- **Dynamic programming** for minimum coins: finds the true 2-coin answer `[3,3]` on the same input.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;

public class GreedyProofVsHeuristicDemo {
    record Interval(String id, int start, int end) {
        Interval {
            if (id == null || start >= end) {
                throw new IllegalArgumentException("Invalid interval");
            }
        }
    }

    // Optimal when maximizing the count of non-overlapping half-open intervals.
    static List<Interval> earliestFinish(List<Interval> input) {
        List<Interval> sorted = new ArrayList<>(input);
        sorted.sort(Comparator.comparingInt(Interval::end)
                .thenComparingInt(Interval::start)
                .thenComparing(Interval::id));

        List<Interval> chosen = new ArrayList<>();
        int lastEnd = Integer.MIN_VALUE;

        for (Interval current : sorted) {
            if (current.start() >= lastEnd) {
                chosen.add(current);
                lastEnd = current.end();
            }
        }
        return chosen;
    }

    // Heuristic: pick the shortest compatible duration.
    static List<Interval> shortestFirst(List<Interval> input) {
        List<Interval> sorted = new ArrayList<>(input);
        sorted.sort(Comparator
                .comparingLong((Interval i) ->
                        (long) i.end() - i.start())
                .thenComparingInt(Interval::start)
                .thenComparing(Interval::id));

        List<Interval> chosen = new ArrayList<>();
        for (Interval current : sorted) {
            boolean compatible = true;
            for (Interval picked : chosen) {
                boolean overlap = current.start() < picked.end()
                        && picked.start() < current.end();
                if (overlap) {
                    compatible = false;
                    break;
                }
            }
            if (compatible) {
                chosen.add(current);
            }
        }
        return chosen;
    }

    static String ids(List<Interval> items) {
        return items.stream().map(Interval::id).toList().toString();
    }

    static void validateCoins(int[] coins, int amount) {
        if (coins == null || amount < 0) {
            throw new IllegalArgumentException("Invalid coins/amount");
        }
        for (int coin : coins) {
            if (coin <= 0) {
                throw new IllegalArgumentException("Nonpositive coin");
            }
        }
    }

    // Heuristic: always pick largest coin not exceeding remaining amount.
    static List<Integer> greedyCoins(int[] coins, int amount) {
        validateCoins(coins, amount);
        int[] sorted = coins.clone();
        Arrays.sort(sorted);
        List<Integer> result = new ArrayList<>();
        int remaining = amount;

        for (int i = sorted.length - 1; i >= 0; i--) {
            int coin = sorted[i];
            while (remaining >= coin) {
                result.add(coin);
                remaining -= coin;
            }
        }
        return remaining == 0 ? result : null;
    }

    // Optimal DP answer; amount nonnegative and small enough for array allocation.
    static List<Integer> optimalCoinsDP(int[] coins, int amount) {
        validateCoins(coins, amount);
        if (amount == Integer.MAX_VALUE) {
            throw new IllegalArgumentException("Amount too large");
        }

        int unreachable = amount + 1;
        int[] dp = new int[amount + 1];
        int[] lastCoin = new int[amount + 1];
        Arrays.fill(dp, unreachable);
        dp[0] = 0;

        for (int sum = 1; sum <= amount; sum++) {
            for (int coin : coins) {
                if (coin <= sum && dp[sum - coin] != unreachable
                        && dp[sum - coin] + 1 < dp[sum]) {
                    dp[sum] = dp[sum - coin] + 1;
                    lastCoin[sum] = coin;
                }
            }
        }

        if (dp[amount] == unreachable) {
            return null;
        }

        List<Integer> result = new ArrayList<>();
        for (int sum = amount; sum > 0; sum -= lastCoin[sum]) {
            result.add(lastCoin[sum]);
        }
        return result;
    }

    public static void main(String[] args) {
        List<Interval> schedule = List.of(
            new Interval("D", 0, 7),
            new Interval("B", 2, 5),
            new Interval("H", 8, 10),
            new Interval("A", 1, 3),
            new Interval("F", 5, 9),
            new Interval("C", 3, 4),
            new Interval("G", 6, 8),
            new Interval("E", 4, 6)
        );
        List<Interval> chosen = earliestFinish(schedule);
        System.out.println("schedule=" + ids(chosen)
                + " count=" + chosen.size());

        List<Interval> counterexample = List.of(
            new Interval("L", 0, 3),
            new Interval("M", 3, 6),
            new Interval("S", 2, 4)
        );
        List<Interval> heuristic = shortestFirst(counterexample);
        List<Interval> optimal = earliestFinish(counterexample);
        System.out.println("shortestFirst=" + ids(heuristic)
                + " count=" + heuristic.size());
        System.out.println("earliestFinish=" + ids(optimal)
                + " count=" + optimal.size());

        int[] coins = {1, 3, 4};
        List<Integer> greedy = greedyCoins(coins, 6);
        List<Integer> best = optimalCoinsDP(coins, 6);
        System.out.println("greedyCoins6=" + greedy
                + " count=" + greedy.size());
        System.out.println("optimalCoins6=" + best
                + " count=" + best.size());
    }
}
~~~

Save as **`GreedyProofVsHeuristicDemo.java`**, run with **JDK 17 or newer**:

~~~bash
javac GreedyProofVsHeuristicDemo.java
java GreedyProofVsHeuristicDemo
~~~

**Exact expected output:**

~~~text
schedule=[A, C, E, G, H] count=5
shortestFirst=[S] count=1
earliestFinish=[L, M] count=2
greedyCoins6=[4, 1, 1] count=3
optimalCoins6=[3, 3] count=2
~~~

### Reading the Results Correctly

- **earliestFinish** sorts by end and selects **A,C,E,G,H**. This solution carries an **optimality guarantee** via the exchange proof for the unweighted, half-open, compatibility-based problem statement.
- Heuristic **shortestFirst** picks S first because length 2 is less than 3, leaving no non-overlapping intervals; it gets only 1. Earliest finish takes L, M for 2.
- Largest-coin-first greedy returns **4+1+1** (3 coins), whereas DP tests all valid choices and returns **3+3** (2 coins).
- `optimalCoinsDP` stores `dp[sum]` (fewest coins for sum) and `lastCoin[sum]` to backtrack. It does not rely on a "canonical" coin system assumption.
- `greedyCoins` can return `null` when its strategy gets stuck; that **does not prove** the problem has no solution (e.g., coins=[3,4], amount=6).
- `optimalCoinsDP` can also return `null`, in which case DP has checked all states per the recurrence and **no valid coin change exists** in unbounded coin change.
- `shortestFirst` checks overlap against **every** chosen interval because duration order does not ensure chronological order. With `earliestFinish`, ascending `end` order lets `lastEnd` suffice.
- The code uses `(long)end-start` when comparing durations to avoid `int` overflow at extreme timestamps; using `Integer.MIN_VALUE` for `lastEnd` is safe for intervals with `start<end`.

**Example scope:** `Interval` disallows empty intervals `start==end`, while coin DP uses positive integer denominations and non-negative integer amounts small enough to allocate arrays. This is not a weighted scheduling library, does not handle multiple resources, and is not memory-optimized for huge amounts.

## 10. Comparing Complexity and Guarantees

| Approach | Objective | Common complexity | Quality guarantee |
| --- | --- | --- | --- |
| Earliest-finish job selection | Most non-overlapping intervals, equal weight | O(n log n) including sort | **Optimal**, proved via exchange |
| Shortest-duration-first job selection | Same as above | O(n log n + n²) checking all chosen intervals as in demo | **Not optimal** in general |
| Largest-coin-first greedy | Fewest coins, arbitrary system | O(m log m + coins chosen) when listing coins as in demo | **Not optimal** in general; sometimes misses solutions |
| DP coin change | Fewest coins, positive integer denominations | O(amount×m), O(amount) space | **Optimal** under stated model |
| Fractional knapsack by density | Max total value, splittable items | O(n log n) including sort | **Optimal** with linear value scaling |
| 0/1 knapsack by density | Max total value, unsplittable items | O(n log n) for standard greedy | **Not optimal** in general |

**Good complexity and result optimality are independent claims.** Earliest-finish greedy scheduling has both strong runtime and an optimality guarantee. The shortest-duration heuristic can perform more checks while still producing worse answers. DP coin change does more work than greedy yet delivers optimal answers within the appropriate amount range.

## 11. Edge Cases and Preconditions

### 11.1. Interval Scheduling

- **No jobs:** empty optimal solution, value 0.
- **One valid job:** pick that job, value 1.
- **Two boundary-touching jobs:** [1,3) and [3,5) are compatible under half-open intervals.
- **Jobs with equal `end`:** ties can be broken by start or id; the proof still rests on minimum `end`, without requiring uniqueness.
- **Identical intervals:** at most one copy can be chosen if non-empty.
- **Negative timestamps:** still valid if `start<end`; sort with `Integer.compare` to avoid overflow.
- **Jobs with different weights:** do not apply the **job-count** optimality result. Use weighted interval scheduling and its appropriate techniques.
- **Closed intervals:** if `[start,end]` is used in real time, touching endpoints **overlap**; compatibility checks must change.

### 11.2. Coin Change

- **amount=0:** use 0 coins, optimal is 0 coins.
- **Non-positive denominations:** invalid in this model; 0-coins cause meaningless loops in greedy, negative denominations corrupt DP states.
- **No 1-coin:** some amounts may be unreachable; DP needs an unreachable sentinel.
- **Duplicate denominations:** do not change achievable values but cause redundant processing; deduplicating helps.
- **Large amounts:** O(amount×m) DP and O(amount) memory may be impractical; pick a method matching actual input limits.
- **Bounded coin counts:** the unbounded DP recurrence must change; never reuse it directly for bounded coin change.
- **Non-count objectives:** if transaction fees or priorities differ, modify the objective function.

### 11.3. Correctness of Comparisons

Never write a Java comparator `a.end-b.end` with `int` because subtraction can **overflow**, reversing order. Use `Comparator.comparingInt(Interval::end)`, `Integer.compare`, or type-safe comparisons.

When implementing greedy algorithms, **`<` vs. `<=`** bugs, confusing closed/half-open intervals, forgetting tied keys, or using unsorted input order can break a strategy that is **theoretically sound**.

Therefore separate **abstract algorithm proof** from **verifying the implementation obeys the exact rule and preconditions**.

## 12. Proved Optimal, Proved Approximation, and Empirical Heuristic

Result claims can be grouped into three tiers:

| Claim tier | Valid example statement | Requirement |
| --- | --- | --- |
| **Optimal** | "For unweighted half-open scheduling, picking earliest finish achieves maximum job count." | General proof under stated conditions |
| **Approximation guarantee** | "For the specified input class, the algorithm's value is within a proved ratio of optimal." | Inequality or approximation bound for all valid inputs |
| **Heuristic** | "On this test suite, the shortest-duration rule often selects many jobs." | Experimental data and scope limits; do not extrapolate as proof |

A heuristic may be preferred in production when real inputs behave favorably, latency budgets are tight, or exact solvers are too expensive. However, **trade-offs** must be stated explicitly, especially when outcomes affect cost, fairness, or system reliability.

Conversely, do not discard every heuristic over one counterexample: a counterexample only refutes a **universal optimality guarantee**, not usefulness across every distribution. A solid engineering choice may combine a fast heuristic, feasibility validation, and—where needed—an exact algorithm to verify or refine the answer.

## 13. Process for Evaluating a New Greedy Strategy

When facing an unfamiliar problem, follow this sequence:

1. **Write the problem in prose and formulas:** inputs, constraints, objective, target optimum.
2. **Propose 2–3 local rules** relevant to the objective: e.g., earliest finish, earliest start, shortest duration.
3. **Find inputs distinguishing the rules**, especially cases where they pick different first elements.
4. **Use brute force for small n** to find the optimum and check each rule. On any discrepancy, shrink to the smallest counterexample.
5. **For promising rules, state an invariant** and attempt to prove the first choice never loses an optimal solution.
6. **Check subproblem and termination:** after locking in the first choice, does the remainder keep the same structure and shrink in size?
7. **Analyze time, space, and implementation:** which key to sort by, tie-breaking, boundary handling, arithmetic overflow?
8. **State the exact conclusion tier:** "proved optimal" only with a full proof; otherwise label it accurately as a heuristic or empirical result on tested data.

This is a workflow for investigating a candidate approach, not a proof by itself. In particular, "found no small counterexample" is **not equivalent to** "no counterexample exists."

## 14. Self-Practice Exercises with Answers

**Exercise 1 — Identifying the right rule.** Given jobs [0,3), [3,6), [2,4). To pick the most non-overlapping jobs, how many does shortest-duration-first select? Is there a better plan?

*Answer:* Picking [2,4) gets 1; picking [0,3) and [3,6) gets 2. Thus shortest duration first does not guarantee optimality.

**Exercise 2 — Stating the exchange argument.** When picking the earliest-finishing job g, why can the first job o of an optimal schedule be replaced by g?

*Answer:* Because `finish(g)<=finish(o)`. Remaining jobs in the optimal schedule start after finish(o), so they also start after finish(g), preserving feasibility. Selected job count stays unchanged.

**Exercise 3 — Coin change.** With denominations [1,3,4] and amount 6, write the greedy solution and the optimal solution.

*Answer:* Greedy is 4+1+1, taking 3 coins. Optimal is 3+3, taking 2 coins. This counterexample refutes greedy for arbitrary coin systems.

**Exercise 4 — Model conditions.** Why can the value-density rule be proved optimal in fractional knapsack yet not in 0/1 knapsack?

*Answer:* Fractional allows shifting a small weight between two items to improve value via an exchange argument. 0/1 requires taking whole items, making partial shifts invalid; e.g., W=50 with items (10,60), (20,100), (30,120) leaves greedy at 160 instead of 220.

**Exercise 5 — Testing vs. proof.** You test 10,000 arrays and a heuristic matches the optimum every time. Can you publish "optimal algorithm for all inputs"?

*Answer:* No. The valid claim is "matched the optimum on 10,000 tested cases." A general claim requires a mathematical proof for all inputs meeting the preconditions. One valid counterexample suffices to refute a general claim if one exists.

**Exercise 6 — Changing weights.** If each job carries a different bonus value and the goal is maximizing total bonus, can the earliest-finish proof in Section 3 still be used?

*Answer:* No. Swapping one job for another preserves **count** yet can lower total bonus. Weighted problems need appropriate methods, such as weighted interval scheduling via dynamic programming.

**Exercise 7 — Identifying guarantee tier.** An algorithm is proved always to reach at least 90% of OPT on a maximization problem with positive OPT. Is it optimal?

*Answer:* Not necessarily. It has an **approximation guarantee** rather than guaranteed equality to OPT. Even if it hits OPT on a specific input, that proves optimality only on that input when verified against the true optimum.

## Key Takeaways

- **Greedy** is a local selection method; **optimal** is a statement about the global objective value. The two are not synonymous.
- **Proving optimality** requires showing a **safe greedy choice** and subproblem structure allowing repeated choices, typically via **exchange argument**, **stays-ahead**, or a domain-specific invariant.
- **Earliest finish** is optimal for **maximizing non-overlapping unweighted intervals**; **shortest duration** or **earliest start** is not optimal in general.
- **Largest-coin-first change** can fail on `[1,3,4]` and amount=6; **DP** finds minimum coins in moderate ranges.
- **Fractional knapsack** admits a density greedy proof; **0/1 knapsack** does not allow transferring that proof directly.
- **One valid counterexample** refutes a universal optimality guarantee; **many passing tests** do not replace a proof.
- State the exact tier: **proved optimal**, **proved approximation**, or **empirical heuristic**, together with the **preconditions** of the conclusion.
