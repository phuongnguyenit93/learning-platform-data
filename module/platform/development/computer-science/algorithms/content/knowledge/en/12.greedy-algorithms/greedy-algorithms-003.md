# Proving Greedy Algorithms with the Exchange Argument

## 1. Goal: Why Can a Local Choice Be Globally Optimal?

A **greedy algorithm** builds a solution step by step by choosing the option that appears best at that moment. Examples include choosing the activity that finishes earliest, taking the item with the highest value per unit weight, or picking the lightest edge satisfying constraints in a spanning tree algorithm.

However, "sounding reasonable" is not enough to establish **optimality**. The best option at the current step might forfeit better possibilities later. To prove a greedy strategy is correct, we must explain why that choice **does not reduce the quality of an optimal solution**.

The **exchange argument** is a key proof technique: start from an arbitrary optimal solution, then show that we can **modify** that solution so it contains the greedy choice while remaining **feasible** and **no worse than optimal**. Repeating this reasoning for subsequent steps proves that the greedy algorithm produces an optimal solution.

The idea is not merely saying "take a better element to replace a worse element." An exchange is valid only when it proves all three points simultaneously:

1. **Feasibility:** the modified solution still satisfies all constraints.
2. **Quality:** the objective value does not worsen — does not decrease when maximizing, does not increase when minimizing.
3. **Progress:** the new solution **agrees with at least one more greedy choice** without breaking previously matched choices.

If any one of the three is missing, it is not yet a complete proof.

## 2. General Exchange Proof Template

Suppose we are considering an optimization problem with feasible set F and objective function \(V(S)\). The greedy algorithm produces a sequence of choices \(g_1,g_2,\ldots\). For a **maximization** problem, a typical proof template looks like this:

**Step A — Fix the state before step i.** Assume choices \(g_1,\ldots,g_{i-1}\) are held fixed, and an optimal solution still exists extending that prefix.

**Step B — Compare against an optimal solution.** Pick an optimal solution O consistent with the fixed prefix. If O already chooses \(g_i\), no change is needed.

**Step C — Construct the exchange.** If O chooses \(o_i\) different from \(g_i\), build a new solution O' by replacing \(o_i\) with \(g_i\), or swapping an appropriate group of elements.

**Step D — Prove two invariants.** Prove that O' remains feasible, and \(V(O')\ge V(O)\). Since O was optimal, O' is also optimal; at the same time, O' shares one more choice with greedy.

**Step E — Repeat.** Apply the argument to the remainder after the new choice. Once all greedy choices have been matched, the greedy algorithm is optimal.

For a **minimization** problem, the objective condition flips to \(V(O')\le V(O)\). For weighted problems, the exchange may involve **shifting a continuous amount** rather than swapping an entire discrete element.

**Distinguish three terms:**
- **Greedy-choice property:** there always exists an optimal solution containing the current greedy choice.
- **Optimal substructure:** after fixing the first choice, the remainder is also a subproblem whose optimal solution helps form a globally optimal solution.
- **Exchange argument:** a way to prove the greedy-choice property by **transforming an optimal solution**.

They are related but not synonymous. A problem with optimal substructure does not necessarily have a correct greedy rule; dynamic programming also exploits optimal substructure, but usually compares multiple options instead of committing immediately to one choice.

## 3. Classic Example: Selecting the Maximum Number of Non-Overlapping Activities

### 3.1. Problem Statement

There are n activities, each activity i occupying a **half-open** time interval \([s_i,f_i)\), with \(s_i<f_i\). Two activities are compatible if they do not overlap; in particular, an activity finishing at t and the next starting at exactly t **are allowed** to be chosen together.

**Objective:** select the **largest number of activities**, ignoring individual lengths or weights.

Consider the following activities:

| ID | Start | End | Interval |
|---|---:|---:|---|
| A | 1 | 4 | [1,4) |
| B | 3 | 5 | [3,5) |
| C | 0 | 6 | [0,6) |
| D | 5 | 7 | [5,7) |
| E | 3 | 9 | [3,9) |
| F | 5 | 9 | [5,9) |
| G | 6 | 10 | [6,10) |
| H | 8 | 11 | [8,11) |
| I | 8 | 12 | [8,12) |
| J | 2 | 14 | [2,14) |
| K | 12 | 16 | [12,16) |

One valid solution is [A,D,H,K], which has **4 activities**. Let us prove it achieves the maximum count, rather than relying only on visual intuition.

### 3.2. Greedy Rule: Earliest Finish

**Choose the activity with the earliest finish time among those still compatible with the selected prefix.** Then discard conflicting activities and repeat.

Procedure:
1. Sort activities by finish time ascending.
2. Track the finish time of the most recently selected activity.
3. Scan activities in that order; if the current activity satisfies \(start\ge lastFinish\), select it and update lastFinish.
4. Return the selected list.

**Intuitive reason:** finishing early leaves the most time available for future activities. However, we must use the exchange argument to bridge this intuition to optimality.

Steps on the dataset:

~~~text
Initially: no activities selected.
Inspect A=[1,4): select A; lastFinish=4.
Inspect B=[3,5), C=[0,6): skip because start<4.
Inspect D=[5,7): select D; lastFinish=7.
Inspect E=[3,9), F=[5,9), G=[6,10): skip because start<7.
Inspect H=[8,11): select H; lastFinish=11.
Inspect I=[8,12), J=[2,14): skip because start<11.
Inspect K=[12,16): select K.
Result: [A, D, H, K] — 4 activities.
~~~

The processing order of activities tied on finish time can be fixed with a secondary key for testability; that is **not necessary** for the maximum-count proof.

## 4. Proving Optimality of the Earliest-Finish Rule

### 4.1. Exchange Lemma for the First Choice

Let g be the activity with the earliest finish time among all feasible activities. Consider any optimal solution:

\[
O=(o_1,o_2,\ldots,o_m),
\]

where the activities in O are ordered chronologically and do not overlap. Because g finishes earliest:

\[
f_g\le f_{o_1}.
\]

If \(g=o_1\), the optimal solution already contains the greedy choice. Otherwise, replace \(o_1\) with g to obtain:

\[
O'=(g,o_2,\ldots,o_m).
\]

**Feasibility proof:** for every activity following \(o_1\), we have \(s_{o_j}\ge f_{o_1}\). On the other hand \(f_g\le f_{o_1}\), so:

\[
s_{o_j}\ge f_{o_1}\ge f_g.
\]

Therefore g conflicts with no subsequent activity. There is no conflict with anything prior because this is the first choice. Set O' remains feasible.

**No-worse-than-optimal proof:** O' has exactly **m** activities, just like O. Since O already had the maximum count, O' is also optimal. And O' contains g in the first position.

Lemma conclusion: **there always exists an optimal solution starting with the earliest-finishing activity**.

g does not need to be uniquely earliest-finishing. If multiple activities share the same finish time, replacing the first activity with any g from that group still preserves feasibility.

### 4.2. Extending to Every Step by Induction

Suppose greedy has selected a compatible prefix \(G=(g_1,\ldots,g_{i-1})\), finishing at time t, and an optimal solution still exists containing that prefix. The remainder of the problem consists of activities with \(s\ge t\).

Greedy chooses g with the smallest finish time in the remainder. Consider the tail of an optimal solution matching G; if the tail has first activity o, we know \(f_g\le f_o\). Replace o with g:

- g starts after or at t, so it is compatible with the **prefix**.
- Every activity after o starts no earlier than \(f_o\), and \(f_g\le f_o\), so it is compatible with **g**.
- The activity count is unchanged, so the new solution remains optimal.

Repeat inductively until no compatible activities remain. If the tail of a supposedly optimal solution were empty while a feasible activity g still existed, we could add g and increase the count — contradicting optimality. Thus the induction misses no activity-extension cases.

Conclusion:

\[
\boxed{\text{Repeatedly picking the earliest-finishing activity yields the maximum count.}}
\]

**Crux of the exchange:** not that g is shortest or starts earliest, but that **replacing the first activity with g prevents no future activity from remaining feasible**.

### 4.3. Why Not Pick the Earliest-Starting Activity?

Consider three intervals:

~~~text
Long   [0,10)
Short1 [1,2)
Short2 [2,3)
~~~

The "earliest start" rule selects Long and gets only **1 activity**. The "earliest finish" rule selects Short1 then Short2, getting **2 activities**. If we try to exchange Long for Short1 in solution [Long], we improve the count after adding Short2; this shows an earliest-start choice lacks the optimality-preserving lemma that earliest-finish has.

The "shortest duration" rule is not always right either. Example [0,3), [3,6), [2,4): picking [2,4) because length is 2 loses both length-3 intervals; result is 1, whereas choosing [0,3) and [3,6) gives 2.

**Do not use counterexamples only to test code:** they pinpoint exactly where an exchange proof for a flawed rule fails to ensure the greedy choice does not harm the remainder.

## 5. Second Exchange Example: Fractional Knapsack

### 5.1. The Problem

Given items i with **weight** \(w_i>0\), **value** \(v_i\ge0\), and knapsack capacity W. We may take a **fraction** of each item: choose \(x_i\in[0,w_i]\) units of weight from item i. Objective:

\[
\max \sum_i x_i\frac{v_i}{w_i}
\quad\text{subject to}\quad \sum_i x_i\le W.
\]

Let \(\rho_i=v_i/w_i\) be the **value density**. The greedy algorithm sorts \(\rho_i\) descending, taking as much as possible from the current item before moving to lower-density items.

### 5.2. Weight-Shifting Exchange

Suppose a feasible solution takes \(\delta>0\) weight from item j with \(\rho_j<\rho_i\), while higher-density item i has not yet been fully taken. We can pick \(\delta\) small enough to decrease the amount from j and increase the amount from i, preserving total weight:

\[
x_i'=x_i+\delta,\qquad
x_j'=x_j-\delta.
\]

Change in objective:

\[
V'-V=\delta\rho_i-\delta\rho_j
=\delta(\rho_i-\rho_j)>0.
\]

If the initial solution were claimed optimal, this is a contradiction. When \(\rho_i=\rho_j\), the swap leaves the objective unchanged, so any order within an equal-density group works.

By repeating exchanges until no higher-density item remains incomplete while a lower-density item is taken, we obtain a solution taking items in **descending density order**, matching greedy.

This is an example of **exchanging a continuous quantity**, unlike swapping a whole activity in the scheduling problem.

### 5.3. Why Doesn't This Apply Immediately to 0/1 Knapsack?

In **0/1 knapsack**, each item must be taken whole or skipped; shifting \(\delta\) weight from item j to item i may not produce a valid choice.

Example with capacity W=50:
- A: weight 10, value 60, density 6.
- B: weight 20, value 100, density 5.
- C: weight 30, value 120, density 4.

Density greedy takes A then B, total value **160**, leaving capacity 20 insufficient for C. Yet taking B+C gives total weight 50 and value **220**. Precisely the condition that **fractions may be taken** enabled the exchange in fractional knapsack; when that condition disappears, the proof ceases to hold.

**General lesson:** whenever an exchange is proposed, re-check the **feasible solution domain of the exact problem**; a conclusion from one variant does not automatically transfer to another.

## 6. Critique Patterns: Recognizing Incomplete "Exchange Proofs"

Several commonly heard arguments sound plausible yet lack rigor:

| Statement | What is missing | What must be added |
|---|---|---|
| "Pick the best element first so the result is optimal" | Ignores impact on the remainder | Construct an optimal post-exchange solution that stays feasible |
| "We can replace o with g" | Doesn't prove constraints aren't broken | Specific inequality or structure ensuring feasibility |
| "g is better than o" | "Better" on one criterion needn't be better for the objective | Prove total objective value after exchange is no worse |
| "First swap works so all steps work" | Doesn't preserve the fixed prefix | Use induction or an invariant on the remaining state |
| "Exchange worked in a similar problem" | Constraints may differ | Re-verify specific conditions like splittable items |
| "Program passed several tests" | Finite testing does not prove all inputs | General proof, then use tests to verify implementation |

Besides the exchange argument, there are two related techniques:
- **Stays-ahead:** prove that after every step greedy never trails another solution under a future-predicting metric, such as the i-th finish time.
- **Cut-and-paste / optimal substructure:** prove that replacing the post-prefix tail with a better solution improves the global result, hence the tail must be optimal.

Some problems allow multiple techniques; not every greedy problem requires an exchange proof. Yet whenever an exchange proof is used, **feasibility and objective value** cannot be omitted.

## 7. Complete Java 17+: Greedy and Brute-Force Verification

The following Java example does two things:
1. Computes a schedule with the maximum number of activities via **earliest-finish greedy**.
2. On a small dataset, uses **subset enumeration** to confirm the optimal count. This is an independent testing tool, **not** a necessary part of the greedy algorithm and not a substitute for proof.

Each activity has a name, start time, and finish time. The program uses intervals \([start,end)\), requires **start < end**, and allows the next activity to start right when the previous one finishes.

Save file **ExchangeArgumentGreedyDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

public final class ExchangeArgumentGreedyDemo {
    private ExchangeArgumentGreedyDemo() {
    }

    record Interval(String name, int start, int end) {
        Interval {
            if (name == null || name.isBlank() || start >= end) {
                throw new IllegalArgumentException("Invalid interval");
            }
        }
    }

    private static final Comparator<Interval> BY_FINISH =
            Comparator.comparingInt(Interval::end)
                    .thenComparingInt(Interval::start)
                    .thenComparing(Interval::name);

    public static List<Interval> earliestFinish(List<Interval> input) {
        if (input == null || input.contains(null)) {
            throw new IllegalArgumentException("Invalid list");
        }

        List<Interval> sorted = new ArrayList<>(input);
        sorted.sort(BY_FINISH);

        List<Interval> answer = new ArrayList<>();
        long lastFinish = Long.MIN_VALUE;

        for (Interval current : sorted) {
            if (current.start() >= lastFinish) {
                answer.add(current);
                lastFinish = current.end();
            }
        }
        return answer;
    }

    // A wrong strategy, used only to illustrate a counterexample.
    private static List<Interval> earliestStart(List<Interval> input) {
        List<Interval> sorted = new ArrayList<>(input);
        sorted.sort(Comparator.comparingInt(Interval::start)
                .thenComparingInt(Interval::end)
                .thenComparing(Interval::name));

        List<Interval> answer = new ArrayList<>();
        long lastFinish = Long.MIN_VALUE;
        for (Interval current : sorted) {
            if (current.start() >= lastFinish) {
                answer.add(current);
                lastFinish = current.end();
            }
        }
        return answer;
    }

    private static List<String> names(List<Interval> selected) {
        List<String> result = new ArrayList<>();
        for (Interval item : selected) {
            result.add(item.name());
        }
        return result;
    }

    // Only for small n: tries all 2^n subsets.
    private static int bruteForceOptimum(List<Interval> input) {
        int n = input.size();
        if (n > 20) {
            throw new IllegalArgumentException("Too many intervals");
        }

        int best = 0;
        for (int mask = 0; mask < (1 << n); mask++) {
            int count = Integer.bitCount(mask);
            if (count <= best) {
                continue;
            }

            boolean feasible = true;
            for (int i = 0; i < n && feasible; i++) {
                if ((mask & (1 << i)) == 0) {
                    continue;
                }
                for (int j = i + 1; j < n; j++) {
                    if ((mask & (1 << j)) == 0) {
                        continue;
                    }

                    Interval a = input.get(i);
                    Interval b = input.get(j);
                    boolean overlaps =
                            a.start() < b.end() && b.start() < a.end();
                    if (overlaps) {
                        feasible = false;
                        break;
                    }
                }
            }

            if (feasible) {
                best = count;
            }
        }
        return best;
    }

    public static void main(String[] args) {
        List<Interval> activities = List.of(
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
        );

        List<Interval> greedy = earliestFinish(activities);
        System.out.println("Greedy: " + names(greedy));
        System.out.println("Selected: " + greedy.size());
        System.out.println("Brute-force optimum: "
                + bruteForceOptimum(activities));

        List<Interval> counterexample = List.of(
                new Interval("Long", 0, 10),
                new Interval("Short1", 1, 2),
                new Interval("Short2", 2, 3)
        );
        System.out.println("Earliest start: "
                + names(earliestStart(counterexample)));
        System.out.println("Earliest finish: "
                + names(earliestFinish(counterexample)));

        List<Interval> touching = List.of(
                new Interval("X", 0, 2),
                new Interval("Y", 2, 4)
        );
        System.out.println("Touching: " + names(earliestFinish(touching)));
        System.out.println("Empty: " + names(earliestFinish(List.of())));
    }
}
~~~

Compile and run with JDK 17 or newer:

~~~bash
javac ExchangeArgumentGreedyDemo.java
java ExchangeArgumentGreedyDemo
~~~

Exact expected stdout:

~~~text
Greedy: [A, D, H, K]
Selected: 4
Brute-force optimum: 4
Earliest start: [Long]
Earliest finish: [Short1, Short2]
Touching: [X, Y]
Empty: []
~~~

### Program Explanation

- **BY_FINISH** sorts by end ascending. Secondary keys start and name only make the order among activities with identical finish times deterministic; they do not affect the count optimality proof.
- **lastFinish** uses `long` initialized to `Long.MIN_VALUE` so every `int` start time is considered, including negative numbers. After each accepted activity, it updates to that activity's end.
- **earliestFinish** clones the list before sorting, leaving the source list order unmodified. Condition start ≥ lastFinish allows two intervals to touch end-to-start without overlapping.
- **bruteForceOptimum** tests all subset masks, accepting a set only if **every pair of intervals** in it is disjoint. The overlap condition for two half-open intervals A and B is \(A.start<B.end\) and \(B.start<A.end\). This test loop is only for n≤20 due to exponential work, not for production use.
- The counterexample sample distinguishes the flawed earliest-start rule from the correct earliest-finish rule; the touching sample confirms boundary compatibility.

**Complexity of the greedy algorithm:** sorting n activities by end takes O(n log n) time in the comparison model; scanning and picking takes O(n), so total is **O(n log n)**. Space for the list copy, result list, and internal sort overhead is O(n) asymptotically. If activities are already sorted by end, the selection step alone needs only **O(n) time** and O(1) state beyond output; results could be streamed directly if retaining a List is unnecessary.

**Brute force is for testing only:** the code enumerates up to \(2^n\) subsets and checks pairs within each subset, upper-bounded by O(\(2^n n^2\)) time, so never use it in place of greedy for large n. Having the test return the same value 4 does not itself prove greedy works for all inputs; the exchange proof in Section 4 does that job.

## 8. Cases Where the Exchange Argument Fails

### 8.1. Weighted Interval Selection

If activities carry different weights (values) and the objective is to **maximize total weight**, the earliest-finish rule no longer guarantees optimality.

Example:
- A: [0,2), weight 1.
- B: [0,3), weight 100.

Earliest-finish greedy chooses A and gets 1, while choosing B gets 100. The exchange "replace the first activity with A" preserves **activity count**, but **does not preserve total weight**. Specifically, the objective-comparison step fails. General weighted interval scheduling usually requires dynamic programming or another method.

### 8.2. Exchanges That Break Feasibility

In problems where items must be taken whole, shifting a fraction of weight does not exist in the feasible domain. In problems with dependency ordering, swapping two jobs may violate precedence relations. On graph paths, replacing an edge with a lighter edge may disconnect the required vertices.

Never assert "we can always swap" merely by comparing weights or timestamps. One must prove that the **constraint structure** holds after the swap.

### 8.3. Mismatched Objective and State

In maximum-count interval scheduling, swapping o for g preserves count and finishes no later, keeping the tail feasible. If the objective is **minimizing total waiting time**, **minimizing maximum lateness**, or **maximizing profit**, the exchange and inequalities must be constructed for that exact objective. An argument valid for metric A need not hold for metric B.

## 9. How to Write an Exchange Proof in Exams/Interviews

A strong solution should be written as verifiable statements:

1. **Define feasible solutions and objective.** For instance, non-overlapping [start,end) intervals maximizing count.
2. **Define the exact greedy choice.** "Earliest-finishing feasible activity" differs from "shortest activity."
3. **Pick an optimal solution O to compare.** Specify which element of O is replaced and where it sits.
4. **State the relation enabling the exchange.** In interval scheduling: \(f_g\le f_{o_1}\).
5. **Check post-exchange feasibility.** All activities after o1 still have start ≥ f_g; prior elements do not conflict.
6. **Check the objective value.** Replacing one activity with one activity does not reduce the count.
7. **Repeat with justification.** Use induction on the number of matched choices or show the rule also applies to the remaining subproblem.
8. **Analyze complexity separately.** A correctness proof is not a time/space analysis.

A stress-test for your proof: **change the objective or add a constraint** and ask which statement breaks first. For weighted interval scheduling, "objective no worse" breaks; for 0/1 knapsack, fractional swaps cease to be feasible.

### Wording Pitfalls to Avoid

- "Greedy is right because it always picks the best": lacks a global reason.
- "Without loss of generality, the optimal solution picks g": this is the very claim to be proved.
- "O' is optimal because g is better than o": must verify **O' is feasible** and **objective is no worse**.
- "Swapping the first element is enough": must prove for **all subsequent steps** or the subproblem.
- "Later elements are unaffected": needs a concrete inequality or structure to back it up, such as \(f_g\le f_o\).
- "Picking earliest finish is best in every schedule": false when activities have different profits or additional constraints.

## 10. Testing Implementation Correctness

Beyond mathematical proof, code must be tested to catch implementation bugs:

| Case | Condition to verify |
|---|---|
| No activities | Returns empty list |
| Single valid activity | Selects that activity |
| Two intervals with end=start at boundary | Both can be selected under half-open intervals |
| All intervals overlap | Selects at most one |
| Many non-overlapping intervals | Can select all |
| Multiple intervals sharing finish time | Picks by stable or deterministic tie-break, still count-optimal |
| Negative timestamps or int limits | Compares accurately without subtraction overflow |
| Unsorted input | Produces same count as input sorted by end |
| start ≥ end | Rejected per example contract |
| Many small random datasets | Greedy count equals brute-force optimum |

For small n, one can generate all interval sets with start<end over a bounded time range, run greedy and subset enumeration as in the program above to compare results. This is useful **property-based testing**, though it still does not replace a proof over the full input domain.

When ties occur among intervals sharing a finish time, different optimal solutions may select different sets. Tests should check **objective value and validity** first, rather than demanding the exact same list of names if the problem leaves tie-breaking unspecified.

## 11. Self-Check Exercises

**Question 1.** In maximum activity selection, why can the first activity of an optimal schedule be replaced by the earliest-finishing activity?

**Answer:** Because the greedy activity finishes no later than the optimal schedule's first activity. Every subsequent activity in the optimal schedule starts after the first activity's end, so it also starts after greedy's end. The substituted solution stays compatible and has the same number of activities.

**Question 2.** Why doesn't the fractional knapsack exchange prove greedy for 0/1 knapsack?

**Answer:** Because 0/1 knapsack forbids taking an arbitrary \(\delta\) of an item. Weight-shifting may produce an invalid solution; hence an objective-improvement inequality cannot be applied to an infeasible swap.

**Question 3.** Given A=[0,2) weight 1 and B=[0,3) weight 100. Why does earliest-finish fail if the goal is maximizing total weight?

**Answer:** It picks A for 1, whereas picking B gives 100. Swapping the two activities preserves **count** but reduces **total weight**, so the objective-preservation step of the original proof no longer holds.

**Question 4.** If two activities finish at the same time but start differently, does picking one over the other affect the optimal count?

**Answer:** No, for unweighted maximum activity count with valid intervals, because either activity finishing at the same time leaves the same start threshold for the remainder. Tie-breaking can be used for deterministic output.

**Question 5.** If you prove the post-exchange solution has the same value without proving it is feasible, is that enough?

**Answer:** No. The value of an invalid solution tells us nothing about the optimum over the **feasible solution set**. Always prove constraints still hold after the swap.

**Question 6.** What is the difference between "a greedy choice exists in an optimal solution" and "the greedy algorithm yields an optimal solution"?

**Answer:** The first statement only ensures **one step can be fixed** in an optimal solution. To prove the full algorithm, you must continue the argument on the subproblem after each choice, preserving the chosen prefix until termination.

**Takeaway:** An exchange argument is a transformation of **an optimal solution** so that it agrees with **a greedy choice**, while preserving **feasibility** and **optimal value**. Only when that procedure can be repeated for every step do you have a valid greedy proof.
