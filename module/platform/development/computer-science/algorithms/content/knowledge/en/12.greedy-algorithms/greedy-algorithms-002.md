# Greedy-Choice Property and Optimal Substructure

In **greedy algorithms**, we construct a solution by repeatedly making the **choice that appears best at the current moment**, then handling the remaining subproblem. The appeal is that backtracking or enumerating all options is usually unnecessary. However, **an immediately good choice does not automatically produce a globally optimal solution**.

The two central properties to identify and prove are:

1. **Greedy-choice property:** There exists an optimal solution containing the greedy choice at the current step. Therefore, we can make that choice without losing the ability to reach an optimum.
2. **Optimal substructure:** After an appropriate choice, the remaining solution must solve the corresponding subproblem optimally; otherwise, we could replace that part with a better solution and improve the overall solution.

Combined with **step-by-step feasibility**, a problem-specific invariant/theorem, and a termination argument, these two properties allow us to prove a greedy algorithm is correct. **Merely naming the two properties without proving them is not enough** to trust a greedy rule.

This lesson presents their mathematical meaning, how to prove correctness via **exchange argument** and **stays-ahead**, the classic **maximum non-overlapping activity selection** example, counterexamples, the relationship to dynamic programming, and a complete Java 17+ program.

## 1. Three Distinct Concepts: Feasibility, Optimality, Greedy Choice

Consider an optimization problem. We have:

- **Feasible solution set:** options satisfying all constraints.
- **Objective function:** job count, total cost, total value, distance, etc. to maximize or minimize.
- **Greedy choice:** a rule selecting an element/action **at the current step**, based on currently available information, expecting to lead to the best objective.

For example, in non-overlapping activity selection, several rules can be proposed:

- Pick the activity that **starts earliest**.
- Pick the activity that **finishes earliest**.
- Pick the **shortest** activity.
- Pick the activity that **finishes latest**.

Only one of the common rules above — **earliest finish** — has a simple proof for the problem of **maximizing the number of activities, each with equal weight 1**, on a single machine/resource with fixed time intervals.

A rule cannot be chosen just because it sounds "greedy." One must prove that after each choice, a compatible optimal solution always remains.

### Quick Example: Local Choice Is Not Enough

Given activities `[0,10)`, `[1,2)`, `[2,3)`, `[3,4)`. Picking the **earliest-starting** activity takes `[0,10)` and can take no other activities: total **1**. Meanwhile, picking the three activities `[1,2)`, `[2,3)`, and `[3,4)` gives a total of **3**.

With the same objective and the same problem, simply changing the selection criterion changes the answer. What we need is a **proof of the selection rule**, not merely a proof that the program runs fast.

## 2. Greedy-Choice Property

**Intuitive definition:** When facing a remaining subproblem, we can pick **a greedy choice g** such that **at least one optimal solution** to that subproblem can also begin with g.

This does **not** say that every optimal solution must choose g. Multiple different optimal solutions may exist, especially when values tie or options are equivalent.

For an optimization problem with state space S, we can state:

```text
g = choice proposed by the greedy rule from S.

Greedy-choice property:
  there exists an optimal solution OPT(S)
  compatible with choosing g first.

After fixing g:
  the remainder is solved on state S_g.
```

In a multi-element selection problem, we often write:

```text
OPT(S) = contribution(g) + OPT(S_g)
```

**However**, this formula may be used only after proving that an optimal solution contains g, that state S_g accurately captures the remaining feasible choices, and that the objective function combines accordingly. One must not assume this equation holds for any problem simply because some g was picked.

### Three Questions to Test a Greedy Choice

1. **Does choosing g preserve feasibility?** An invalid step cannot be the first step of a valid solution.
2. **Can any optimal solution be transformed into an optimal solution containing g without worsening the objective?** This is the **exchange/swapping** proof style.
3. **After choosing g, can the remaining decisions be solved as a problem of the same structure?** If so, we have grounds to continue choosing greedily in the new state.

**Specifically:** A greedy choice is not necessarily the choice with the largest immediate benefit under every metric. In activity selection, the earliest-finishing choice may not be the longest, most important, or earliest-starting activity; it is good because it **leaves the most time room for subsequent activities**.

## 3. Optimal Substructure

**Definition:** An optimal solution to a large problem is built from optimal solutions to appropriate subproblems; if part of a solution is not optimal for the corresponding subproblem, we can substitute a better solution, contradicting the original optimality.

Suppose an optimal solution contains a first choice g, followed by the remainder R. If R is not optimal for the remaining state S_g, there exists a better R'. Then `g + R'` is also feasible and achieves a better objective than `g + R`, contradicting the assumption that the original solution was optimal.

The key point is that **S_g must capture the exact constraints after g has been chosen**. One cannot take an optimal solution to an independent subproblem and combine it if doing so violates constraints of the overall solution.

### Optimal Substructure Does Not Imply Greedy Works

Many **dynamic programming** problems have optimal substructure yet lack a simple greedy choice:

- **0/1 knapsack:** Can be decomposed by taking/skipping each item, but picking the highest value/weight ratio first is not always optimal.
- **Coin change with arbitrary denominations:** Can optimize coin count over smaller amounts, yet taking the largest usable coin first does not always yield the fewest coins.
- **Weighted interval scheduling:** Has subproblem structure and a DP recurrence, yet picking the earliest-finishing job may fail to maximize total value.

Therefore, **optimal substructure is insufficient to conclude greedy applies**. One must also prove the **greedy-choice property for the specific selection rule and objective**.

Conversely, one should not state a vague "exchange" and skip the subproblem: the algorithm must also show that after picking g, the remainder can actually be solved onward and combined into a valid solution.

## 4. Standard Example: Selecting the Maximum Number of Non-Overlapping Activities

Given n activities. Activity i has start time `s_i` and finish time `f_i`, with `s_i < f_i`. Every activity uses the same single resource; no two activities may overlap.

This lesson uses **half-open intervals [s_i, f_i)**: an activity finishing at t and another starting at exactly t **do not overlap**. Thus the condition to accept the next activity is:

```text
next.start >= lastSelected.end
```

**Objective:** Select the **most activities**, not the greatest total duration or greatest total value. Each activity counts as **1 unit** toward the total count.

Sample activities:

| ID | Start | End |
| --- | ---: | ---: |
| A | 1 | 4 |
| B | 3 | 5 |
| C | 0 | 6 |
| D | 5 | 7 |
| E | 3 | 9 |
| F | 5 | 9 |
| G | 6 | 10 |
| H | 8 | 11 |
| I | 8 | 12 |
| J | 2 | 14 |
| K | 12 | 16 |

If activities are chosen in **ascending order of finish time**, the greedy trace is:

```text
Pick A = [1,4)
B [3,5): skip because 3 < 4
C [0,6): skip because 0 < 4
Pick D = [5,7) because 5 >= 4
E [3,9), F [5,9), G [6,10): skip because start < 7
Pick H = [8,11) because 8 >= 7
I [8,12), J [2,14): skip because start < 11
Pick K = [12,16) because 12 >= 11

Result: [A, D, H, K], total 4 activities
```

Note the distinction between **optimality of count** and **priority order when multiple options give the same count**. For instance, another optimal set of activities may exist, yet the algorithm only needs to return **one** set of maximum cardinality.

## 5. Why Is Earliest Finish a Safe Greedy Choice?

Let g be the activity that finishes earliest among all still-feasible activities (after the current time marker). We must prove there exists **an** optimal schedule starting with g.

### Proof by Exchange Argument

1. Consider an optimal schedule O of non-overlapping activities, ordered chronologically. Let o be the **first** activity in schedule O.
2. Since g finishes earliest in the set under consideration, we have `finish(g) <= finish(o)`.
3. Replace o with g. Activity g starts validly at the current time marker, so it violates no constraints from previously chosen activities.
4. Every activity after o in schedule O starts **no earlier than finish(o)**. Because `finish(g) <= finish(o)`, they also start **no earlier than finish(g)**. Therefore replacing o with g **causes no overlap** with subsequent activities.
5. The modified schedule has the **same number of activities** as O, so it remains optimal and **contains g**.

Conclusion: **Choosing the earliest-finishing activity is a safe choice**. We can fix g first without reducing the maximum number of activities selectable.

**Logical note:** It is unnecessary to prove g lies in **every** optimal schedule. We only need to transform **any optimal schedule** into **an optimal schedule containing g**. If multiple activities tie for earliest finish, picking one by a deterministic tie-breaker (e.g., earliest start then ID) remains safe because they share the same minimum finish time.

### Visualizing the Exchange

```text
Before:
    o: [----)
                  activities after o
                   [---)  [---) ...

After replacement:
    g: [--)
                  activities after o unchanged
                   [---)  [---) ...

Because g finishes no later than o, the time window
for subsequent activities is not narrowed.
```

This argument relies directly on the **activity-count objective**. If activities carry different value weights, replacing o with g could **decrease total value**; in that case, the objective-preserving step no longer holds.

## 6. Optimal Substructure of the Scheduling Problem

Once activity g with finish time f is chosen, **no activity with start < f can be added**. The remainder is the set:

```text
S_g = { activity i | start_i >= finish(g) }
```

An optimal schedule containing g must have the form:

```text
[g] + optimal schedule on S_g
```

**Proof:** If the schedule portion after g were **not optimal** on S_g, there would exist another sub-schedule with more activities that is still compatible with g. Replacing the old portion with the new one would yield a feasible schedule with **more activities than the original optimal schedule**, a contradiction.

From the proved greedy-choice property and optimal substructure, we can write:

```text
OPT(S) = 0                          if S is empty
OPT(S) = 1 + OPT(S_g)               if g finishes earliest in S
```

Here OPT(S) is the **maximum activity count**, and S_g is the subset compatible with g. This is a recurrence valid by proof, **not a formula assumed beforehand**.

Applying this repeatedly: within S_g pick the activity with the earliest finish time, continuing until no feasible activities remain.

## 7. Proof by "Stays Ahead"

Aside from exchange, we can prove greedy using a progress comparison metric: **the finish time of the j-th chosen activity**.

Let:

- `g_1, g_2, ...` be the sequence of activities chosen by greedy, in finish-time order.
- `o_1, o_2, ...` be the activities of any optimal schedule, in chronological order.

**Claim:** For every j existing in both sequences, we have:

```text
finish(g_j) <= finish(o_j)
```

**Base case j=1:** g_1 is the earliest-finishing activity overall, so `finish(g_1) <= finish(o_1)`.

**Inductive step:** Assume `finish(g_(j-1)) <= finish(o_(j-1))`. Since schedule O is feasible, activity o_j starts no earlier than o_(j-1) finishes:

```text
start(o_j) >= finish(o_(j-1)) >= finish(g_(j-1))
```

Thus o_j **is a feasible candidate** after g_(j-1). Greedy chooses the earliest-finishing candidate among all feasible candidates, so:

```text
finish(g_j) <= finish(o_j)
```

**Optimality conclusion:** Suppose greedy chose r activities, yet an optimal schedule chose more than r. After r choices, greedy's finish time is no later than the r-th activity of the optimal schedule. Hence the (r+1)-th activity of the optimal schedule is still **feasible after g_r**; greedy would have been able to select one more activity, contradicting that the algorithm stopped. Thus the count chosen by greedy is maximum.

The *stays-ahead* proof shows that **earliest finish** is the right measure. One should not try to prove "stays ahead" using occupied minutes if occupied minutes do not relate to maximizing activity count.

## 8. Designing a Greedy Algorithm from the Properties

For unweighted interval scheduling:

1. **Model accurately:** An activity has start, end; all activities share one resource; maximize the number of non-overlapping activities.
2. **Boundary convention:** Intervals [start,end) with start<end. A subsequent activity is accepted if `start >= lastEnd`.
3. **Propose rule:** Choose the **earliest-finishing** activity among those still feasible.
4. **Prove safe choice:** Use exchange with the first activity of an optimal schedule.
5. **Prove optimal subproblem:** After choosing g, the remainder must be an optimal schedule on the subset starting after g's finish time.
6. **Implement efficiently:** Sort activities by end ascending, scan once, and accept compatible activities.
7. **Prove invariant/termination:** Each activity is examined at most once, selected activities are always compatible; the result has maximum cardinality by the preceding proofs.
8. **Check counterexamples and edge cases:** Empty array, identical time slots, end-to-start adjacent activities, negative times, tie-breaking rules, start=end invalid under model.

### Pseudocode

```text
GREEDY-ACTIVITY-SELECTION(activities):
    sort activities by end increasing
    result = []
    lastEnd = -infinity

    for activity in activities:
        if activity.start >= lastEnd:
            append activity to result
            lastEnd = activity.end

    return result
```

**Scan invariant:** After inspecting a prefix of the list sorted by end, `result` consists of pairwise non-overlapping activities in finish-time order, and lastEnd is the finish time of the last selected activity (or -∞ if none selected yet). When encountering an activity with start≥lastEnd, accepting it preserves the invariant; if start<lastEnd, skipping it avoids conflict with current selections.

The invariant guarantees **feasibility**; the exchange/stays-ahead proofs above guarantee **optimality**. These two conclusions must not be conflated: a feasible set of activities is not necessarily the largest set.

## 9. Runnable Java 17+ Code

The program uses `record Interval(String id, int start, int end)`, with convention start < end and half-open intervals. Input data is **cloned before sorting**, so the original list order is unchanged. In case of tied finish times, the comparator also compares start times and then IDs so results are **reproducible**; this tie-breaker does not alter count optimality.

Save file **`GreedyChoiceSubstructure.java`**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.StringJoiner;

public class GreedyChoiceSubstructure {
    record Interval(String id, int start, int end) {
        Interval {
            Objects.requireNonNull(id, "id");
            if (start >= end) {
                throw new IllegalArgumentException(
                        "start must be less than end");
            }
        }
    }

    static List<Interval> selectMaxActivities(Interval[] input) {
        Objects.requireNonNull(input, "input must not be null");

        Interval[] byFinish = input.clone();
        for (Interval activity : byFinish) {
            Objects.requireNonNull(activity, "activity must not be null");
        }

        Arrays.sort(byFinish,
                Comparator.comparingInt(Interval::end)
                        .thenComparingInt(Interval::start)
                        .thenComparing(Interval::id));

        List<Interval> chosen = new ArrayList<>();
        long lastEnd = Long.MIN_VALUE;

        for (Interval activity : byFinish) {
            if (activity.start() >= lastEnd) {
                chosen.add(activity);
                lastEnd = activity.end();
            }
        }
        return List.copyOf(chosen);
    }

    static String ids(List<Interval> activities) {
        StringJoiner joiner = new StringJoiner(", ", "[", "]");
        for (Interval activity : activities) {
            joiner.add(activity.id());
        }
        return joiner.toString();
    }

    public static void main(String[] args) {
        Interval[] activities = {
            new Interval("A", 1, 4),
            new Interval("B", 3, 5),
            new Interval("C", 0, 6),
            new Interval("D", 5, 7),
            new Interval("E", 3, 9),
            new Interval("F", 5, 9),
            new Interval("G", 6, 10),
            new Interval("H", 8, 11),
            new Interval("I", 8, 12),
            new Interval("J", 2, 14),
            new Interval("K", 12, 16)
        };

        List<Interval> best = selectMaxActivities(activities);
        System.out.println("Sample: " + ids(best)
                + " (count=" + best.size() + ")");

        Interval[] ties = {
            new Interval("P", 0, 2),
            new Interval("R", 1, 4),
            new Interval("Q", 2, 4),
            new Interval("S", 4, 6)
        };
        System.out.println("Ties: "
                + ids(selectMaxActivities(ties)));

        Interval[] negative = {
            new Interval("N1", -7, -2),
            new Interval("N3", -5, 0),
            new Interval("N2", -2, 1),
            new Interval("N4", 1, 3)
        };
        System.out.println("Negative times: "
                + ids(selectMaxActivities(negative)));

        Interval[] overlapping = {
            new Interval("X", 0, 5),
            new Interval("Y", 1, 4),
            new Interval("Z", 2, 3)
        };
        System.out.println("Overlapping: "
                + ids(selectMaxActivities(overlapping)));

        Interval[] adjacent = {
            new Interval("L", 0, 2),
            new Interval("M", 2, 4),
            new Interval("N", 4, 6)
        };
        System.out.println("Adjacent: "
                + ids(selectMaxActivities(adjacent)));

        System.out.println("Empty: "
                + ids(selectMaxActivities(new Interval[0])));
        System.out.println("Extreme range: "
                + ids(selectMaxActivities(new Interval[]{
                    new Interval("Edge",
                            Integer.MIN_VALUE, Integer.MAX_VALUE)
                })));
        System.out.println("Input first unchanged: "
                + activities[0].id());

        try {
            new Interval("Bad", 4, 4);
        } catch (IllegalArgumentException ex) {
            System.out.println("Invalid interval: " + ex.getMessage());
        }
    }
}
```

Compile and run with JDK 17 or newer:

```bash
javac GreedyChoiceSubstructure.java
java GreedyChoiceSubstructure
```

Expected stdout:

```text
Sample: [A, D, H, K] (count=4)
Ties: [P, Q, S]
Negative times: [N1, N2, N4]
Overlapping: [Z]
Adjacent: [L, M, N]
Empty: []
Extreme range: [Edge]
Input first unchanged: A
Invalid interval: start must be less than end
```

**Interpretation:**

- **Sample:** Selects four activities by finish time; no activities in the result overlap.
- **Ties:** Both Q and R finish at 4, while P finishes at 2, so Q has start=2 and is accepted, whereas R has start=1 and is skipped. The secondary key in the comparator ensures deterministic test ordering.
- **Negative times:** Negative timestamps still work. `lastEnd` is a `long` initialized to `Long.MIN_VALUE` so even an activity starting at `Integer.MIN_VALUE` is handled properly.
- **Overlapping:** Among three mutually overlapping activities, Z finishes earliest and is selected; at most one of the three can be taken.
- **Adjacent:** Because of half-open intervals, activities with `end=next.start` can coexist in the schedule.
- **Empty:** With no activities, the result is empty.
- **Input first unchanged:** The method sorts a **copy**, so it does not alter the order of the input array.
- **Invalid interval:** When start=end, the constructor explicitly rejects it to avoid ambiguity about duration and non-overlap conventions.

### Code Complexity Analysis

For n activities:

- Array reference cloning: **O(n)**.
- Null checking: **O(n)**.
- Sorting by finish time: **O(n log n)** under comparison-based analysis.
- Selection scan: **O(n)**.
- **Total:** **O(n log n)** time, dominated by sorting. If the input is already ordered by finish time and no sorting is needed, the greedy core is only **O(n)**.
- **Memory:** Array copy `O(n)`, result list of at most n items `O(n)`, and temporary sort memory depending on implementation. In asymptotic growth, total auxiliary/output space is at most **O(n)**. One cannot claim "O(1) memory for the entire algorithm" just because the next-activity check uses one `lastEnd` variable.

If the code were changed to return the selected list in original input order, an extra mapping step would be needed; finish-time order is helpful because it shows why each activity was selected.

## 10. When Can This Greedy Rule Not Be Used?

### 10.1. Coin Change Without a Special Denomination System

Given denominations `[1,3,4]` and target amount 6, the goal is **fewest coins**.

**Greedy "always pick the largest coin not exceeding the remaining amount":**

```text
6 -> take 4, 2 left
2 -> take 1, 1 left
1 -> take 1, 0 left

Greedy answer: 4 + 1 + 1 = 3 coins
```

**Optimal solution:** `3 + 3 = 6`, only **2 coins**.

This problem can be formulated as subproblems by remaining amount, yet it **lacks the greedy-choice property for the "largest coin" rule on this denomination system**. For arbitrary denominations, dynamic programming is a more general way to minimize coin count (if a solution exists). There are specially designed coin systems where greedy coin change is correct, but one must not generalize to all systems.

### 10.2. 0/1 Knapsack Is Not Fractional Knapsack

In **0/1 knapsack**: each item must be taken **whole or not taken**, with total weight not exceeding capacity. Suppose capacity=50:

| Item | Weight | Value | Value/weight |
| --- | ---: | ---: | ---: |
| A | 10 | 60 | 6 |
| B | 20 | 100 | 5 |
| C | 30 | 120 | 4 |

Ratio greedy picks A then B, total weight 30, total value **160**; it cannot fit C. A better solution is B+C, weight 50, value **220**. Picking the highest ratio first is **unsafe** for 0/1 knapsack.

If **taking fractions of items is allowed** (*fractional knapsack*) and value scales linearly with the fraction taken, prioritizing the highest value/weight ratio **can be proved optimal by exchange**: replacing an amount of weight from a lower-ratio item with the same amount from a higher-ratio item while staying feasible never decreases total value. That is **a different problem** with different structural conditions.

### 10.3. Weighted Interval Scheduling

Keep the non-overlap constraint, but each activity has a **value**, and the goal is to maximize **total value**, not activity count.

Example:

```text
A = [0,2), value=2
B = [2,4), value=2
C = [0,4), value=10

Earliest-finish greedy: A then B, total value=4
Better solution: C alone, total value=10
```

Here, replacing C with A keeps the **count** unchanged at the replacement step, but yields a **lower total value**. Therefore the unweighted exchange proof does not apply.

A common solution for **weighted interval scheduling** uses dynamic programming: sort by finish time, find the latest compatible preceding activity, and decide whether to take or skip each activity. Optimal substructure still exists, yet **earliest finish no longer guarantees optimality by value**.

### 10.4. When a Rule Might Work but Lacks a Proof

Sometimes running thousands of tests shows greedy giving good answers. That is **not a proof**. To use greedy in a system requiring absolute correctness:

- Clearly define inputs, constraints, objective function, and tie handling.
- Write down the **exact greedy choice**.
- Prove every greedy decision **can be embedded into an optimal solution**, typically by exchange or a structural property like the cut property.
- Prove the remaining problem has optimal substructure and combining steps violates no constraints.
- Prove termination, edge cases, and the n=0 case.
- When no proof is found or a counterexample exists, use another method (DP, search, branch-and-bound, etc.).

## 11. Connection to Familiar Greedy Algorithms

| Problem | Greedy choice | Idea ensuring correctness | Limitation to remember |
| --- | --- | --- | --- |
| Max non-overlapping unweighted activities | Remaining feasible **earliest-finishing** activity | First-activity exchange and optimal substructure | Does not apply directly to total weight |
| Minimum spanning tree – Kruskal | Lightest edge not causing a cycle, in weight order | **Cut property** and exchange argument | Undirected graphs; handle connectivity/spanning forest properly |
| Shortest paths – Dijkstra | Settle unprocessed vertex with smallest tentative distance | Distance invariant and **non-negative** edge weights | Negative edges can make settling vertices unsafe |
| Huffman coding | Merge two remaining smallest nodes/weights | Exchange/optimal prefix tree structure | Average code length objective, appropriate weights |
| Fractional knapsack | Pick items by highest value/weight ratio | Fractional weight exchange | Does not apply to 0/1 knapsack |
| Coin change with arbitrary denominations | Pick largest usable coin | **No general guarantee** | Counterexample [1,3,4], amount 6 |

This table only outlines proof directions and **does not replace** the individual assumptions of each problem. Dijkstra, Kruskal, and Huffman rely on different invariants and object structures; one cannot copy the activity-selection proof verbatim for every greedy algorithm.

## 12. Comparing Greedy with Dynamic Programming and Brute Force

### Greedy

At each step, **commit to one choice** proved safe, then solve the remaining subproblem. With efficient preprocessing and state management, greedy often yields short code and low complexity.

However, success depends on **proving the greedy-choice property**. For an unproved rule, short code and high speed only give a fast result, not guaranteed optimality.

### Dynamic Programming

DP evaluates **multiple possible choices** through state transitions, storing subproblem results to avoid recomputation. DP typically needs **optimal substructure** and **overlapping subproblems** for memoization/tabulation to pay off; it does not require knowing in advance that one local choice is always right.

In unweighted scheduling, one could build DP considering taking/skipping jobs; once earliest-finish is proved safe, greedy is simpler. In weighted scheduling, DP is usually the right approach.

### Brute Force / Backtracking

Explores multiple options or choice branches, pruning invalid ones and finding the best solution. It can give exact answers on small inputs to **empirically cross-check** a greedy implementation, though its cost grows rapidly with n.

**Testing against brute force does not prove greedy:** It is very useful for finding code bugs or small counterexamples. Yet even if no counterexample appears in tests, a mathematical argument for all valid inputs is still needed.

## 13. Greedy Proof Methods: Three Common Approaches

### 13.1. Exchange Argument – Exchanging Without Worsening the Solution

Take any optimal solution. If it does not contain greedy choice g, try to **replace** a choice in the solution with g while keeping feasibility and not decreasing the objective value. If possible, there exists an optimal solution containing g.

Activity selection example: replace the first activity of an optimal schedule with the earliest-finishing activity. Because the new activity finishes no later, all subsequent activities remain feasible.

**Signs to check:** When substituting g, could a secondary constraint break? With weights, could the objective decrease? Either issue invalidates the exchange.

### 13.2. Stays-Ahead – Never Worse Under the Right Metric

Choose a metric comparing two solutions after j steps, then prove greedy is **never worse** than an optimal solution at every step. For scheduling, the metric is the **finish time of the j-th activity**; finishing earlier leaves at least as much opportunity to pick more activities.

**Signs to check:** Does the metric truly predict ability to complete the objective? "Immediate gain" is not always the right metric.

### 13.3. Cut Property / Safe Choice at a Boundary

Some graph problems use the property that an element crossing a boundary/cut is **safe** to add to an optimal solution. For example, Kruskal selects the minimum-weight edge crossing an appropriate cut; an edge exchange on a cycle proves an MST exists containing that edge.

**Limitation:** This proof style relies on assumptions about graph and edge structure, not a blanket claim that "picking any smallest element always works."

## 14. Common Mistakes

1. **Confusing local optimum with global optimum.** Being optimal at the current step does not guarantee optimality after all steps; the greedy-choice property is required.
2. **Checking only optimal substructure and concluding greedy is right.** Many DP problems have optimal substructure while a proposed greedy rule fails.
3. **Proving a solution contains g without stating where the remainder is solved.** You must specify the exact state after g and the remaining constraints.
4. **Confusing "there exists an optimal solution containing g" with "every optimal solution contains g."** Existence is needed, not uniqueness.
5. **Mixing different objectives.** Maximizing activity count differs from maximizing total value or total duration; each objective needs its own rule/proof.
6. **Picking earliest start in interval scheduling.** One long activity can block many short ones after it.
7. **Picking shortest duration without proof.** A short activity sitting between two others can prevent taking both.
8. **Mishandling adjacent boundaries.** With [start,end), `next.start == previous.end` is valid. If the problem uses closed intervals with endpoint conflicts, the condition must change.
9. **Failing to validate start<end.** Empty or reversed intervals require explicit rules rather than silently following sample code defaults.
10. **Confusing finish-time order with input order.** Without sorting first, an arbitrary scan can select wrongly.
11. **Sorting by end but skipping feasibility checks.** An early-finishing activity can still overlap with an already-selected activity; you must check start>=lastEnd.
12. **Assuming a unique optimal solution.** Multiple schedules can share the maximum count; tie-breakers may return different optimal schedules.
13. **Not distinguishing preprocessing from the greedy core.** Scanning is O(n) after sorting, but from arbitrary input the total is typically O(n log n).
14. **Ignoring memory cost of cloning/sorting.** The code uses a copy and result list; the overall algorithm is not O(1) space.
15. **Generalizing greedy coin change to all coin systems.** System [1,3,4], amount 6 is a clear counterexample.
16. **Applying ratio greedy to 0/1 knapsack.** Generally valid only for the fractional version with linear values and positive weights.
17. **Copying exchange arguments across non-equivalent problems.** You must verify whether feasibility and the objective function are preserved or improved in the new exchange.
18. **Running many tests and treating it as proof.** Tests help catch bugs; they do not replace mathematical proof.
19. **Assuming any valid greedy choice leads to optimality.** Only a **proved safe** choice carries that conclusion, not just any feasible choice.
20. **Comparing timestamps via int subtraction.** `end1-end2` can overflow. Use `Comparator.comparingInt(Interval::end)` for safe comparison.

## 15. Exercises with Answers and Explanations

**Exercise 1.** For activities [1,4), [3,5), [0,6), [5,7), [8,11), [12,16), what is an optimal selection by count?

**Answer:** Pick [1,4), [5,7), [8,11), [12,16) for **4** activities. Sorting by finish time and picking the next compatible activity produces this exact schedule.

**Exercise 2.** Why can the earliest-finishing activity replace the first activity in an optimal schedule?

**Answer:** Because it finishes no later than the optimal schedule's first activity, all subsequent activities that started after that first activity also start after the greedy activity. The schedule stays feasible, has the same count, and is therefore still optimal.

**Exercise 3.** After picking activity g, what is the exact subproblem?

**Answer:** Only activities with `start >= finish(g)` remain. We must pick the **maximum number of non-overlapping activities** in that subset. Activities starting earlier than finish(g) are no longer feasible.

**Exercise 4.** Give a problem that has optimal substructure yet greedy easily fails.

**Answer:** Coin change with denominations [1,3,4], amount 6. Greedy picks 4+1+1 using 3 coins, while optimal 3+3 uses 2 coins. DP over remaining amount can be used instead.

**Exercise 5.** If activities have weights, is the earliest-finish rule still guaranteed optimal?

**Answer:** No. Two activities A=[0,2), value 2 and B=[2,4), value 2 give total 4; activity C=[0,4), value 10 alone gives total 10. The unweighted rule does not solve the weighted problem.

**Exercise 6.** What is the time complexity of earliest-finish greedy if the input is unsorted? If already sorted?

**Answer:** Unsorted: O(n log n) for sort and O(n) for scan, total O(n log n). If already in ascending order by end: just O(n) to scan and select.

**Exercise 7.** Can intervals [2,5) and [5,7) both be selected?

**Answer:** Yes, because a half-open interval ending at 5 does not include timestamp 5, and the next interval starts at 5. Condition `start2 >= end1` is satisfied.

**Exercise 8.** If the objective changes from "most activities" to "greatest total duration," can the same greedy proof be kept?

**Answer:** No. Replacing the first activity of an optimal schedule with the earliest-finishing activity can reduce total duration even though the schedule keeps the same count. A different solution/proof must be built for the new objective.

**Exercise 9.** What is missing if a report only states "the problem has optimal substructure, so pick the best option at each step"?

**Answer:** It lacks a **proof of the greedy-choice property** for the specific choice, lacks a description of the remaining state and recombination, and may lack a feasibility check. Optimal substructure alone does not determine which branch to choose.

**Exercise 10.** In the stays-ahead argument, why is `finish(g_j) <= finish(o_j)` useful?

**Answer:** Because greedy finishes its j-th activity no later than the optimal schedule, it retains at least the same opportunity to select subsequent activities. If the optimal schedule can select a (j+1)-th activity, that activity is also compatible with greedy's j-th finish time; greedy cannot stop earlier while such a candidate exists.

## Key Takeaways

The **greedy-choice property** answers: *Is it safe to commit to the greedy choice right now?* **Optimal substructure** answers: *After fixing that choice, can the remainder be solved optimally as a subproblem and combined?*

In **maximizing non-overlapping unweighted activities**, the **earliest-finish rule** can be proved via exchange or stays-ahead. After each choice, consider only activities starting no earlier than the chosen finish time. One sort by end and one scan yield an O(n log n) algorithm with an O(n) selection core. However, **changing the objective or constraints** can make the same greedy choice fail; the proof must be rebuilt before applying it.
