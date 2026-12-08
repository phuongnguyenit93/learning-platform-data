# Proving Greedy Algorithms by Staying Ahead

A **greedy** algorithm picks the option that looks best right at the current step without backtracking to revise earlier decisions. This simple selection style can yield fast algorithms, yet **"best right now" does not prove "optimal at the end."**

A key proof technique is **maintaining an advantage at every step**, commonly called **greedy stays ahead** or a **staying-ahead proof**. Instead of trying to prove the first choice belongs to an optimal solution, we compare the **state after k choices** of the greedy algorithm against the **state after k choices** of any feasible solution (in particular, an optimal solution). We find a meaningful measure and prove by induction that greedy **never falls behind** under that measure.

Two foundational examples:

1. **Selecting the most non-overlapping intervals:** after k choices, greedy finishes **no later than** any feasible schedule of k activities.
2. **Using the fewest segments to cover a continuous line segment:** after k chosen segments, greedy has covered at least **as far as** any valid plan of k segments.

The two problems have opposite inequality directions. The shared essence is not picking "smallest" or "largest," but choosing an **intermediate advantage that can be preserved and carried into the next step**.

## 1. Argument Pattern: From Local Choice to Global Optimum

Suppose the greedy algorithm generates states G₀,G₁,... and another feasible solution generates O₀,O₁,...; index k is the **number of decisions made**, not necessarily the index of an input item.

We define a progress measure **p(state)** such that "better" meaningfully helps future steps. For example:

- When selecting **many non-overlapping activities**, finishing earlier leaves more time: **finish(Gₖ) ≤ finish(Oₖ)** is an advantage.
- When covering the farthest distance with the **same number of segments**, reaching farther helps: **reach(Gₖ) ≥ reach(Oₖ)** is an advantage.
- In some scheduling problems, one compares resources consumed, items completed, or progress level; however, you must prove that the chosen measure actually aids the remainder.

A complete staying-ahead proof requires three parts:

**Base case:** prove G₁ is no worse than O₁ (or start from k=0 if convenient).

**Inductive step:** assume Gₖ₋₁ is no worse than Oₖ₋₁. Using this inequality, you must show that the k-th step of plan O **is also a valid candidate or no stronger than greedy's candidate**, so greedy's choice preserves the inequality at k.

**Conclusion:** use the prefix inequalities to deduce the **global objective value**. For example, if a plan picks k+1 activities while greedy picks only k, the inequality shows greedy could still pick a (k+1)-th activity — a contradiction.

Writing "greedy always picks the best, so it is optimal" is insufficient. You must prove the bridge from the **intermediate measure** to the **final answer**.

## 2. Distinguishing Three Frequently Confused Properties

### Feasibility

Every greedy choice must satisfy the problem constraints: no time overlap, no uncovered gaps, no budget overrun, or broken validity conditions.

### Local Choice

At a given state, greedy picks the best candidate under the rule being tested: earliest finish, farthest reach, lowest cost, etc.

### Prefix Dominance (Staying Ahead)

We need a **quantitative statement** true against **every** competing plan after the **same number of steps**. This is what produces the optimality proof. A locally good choice fails to imply this condition if it sacrifices future options.

When stating the measure, pay attention to the direction of the inequality:

| Objective | Useful prefix measure | Greedy is ahead when |
| --- | --- | --- |
| Select most non-overlapping intervals | Finish time of k-th activity | finish(Gₖ) ≤ finish(Oₖ) |
| Cover target segment with fewest segments | Farthest right coordinate covered after k segments | reach(Gₖ) ≥ reach(Oₖ) |
| Complete tasks under constraints | An appropriate progress quantity | Must be determined per problem |
| Minimize total choices | Number of choices used to reach a progress level | Deduced only once progress–feasibility link is proved |

Focusing on **prefixes** is what distinguishes this from simply comparing two final answers.

## 3. Example A — Selecting the Maximum Number of Non-Overlapping Activities

Given n activities. Activity i occupies half-open interval **[sᵢ,fᵢ)** with **sᵢ < fᵢ**; two activities a then b are compatible if **s_b ≥ f_a**. They may touch at the same timestamp because the end point is excluded from the occupied interval.

**Objective:** select the **largest number of activities** such that chosen intervals are pairwise disjoint.

Example:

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

The correct greedy rule:

1. **Sort ascending by finish time f**.
2. Select the earliest-finishing activity among those still compatible with the chosen schedule.
3. After each selection, set **lastFinish** to the finish time of the newly chosen activity.
4. Continue until no compatible activities remain.

The result on the example is **[A,D,H,K]**, totaling **4 activities**:

~~~text
A: [ 1, 4)
D:       [ 5, 7)
H:                [ 8,11)
K:                         [12,16)

Greedy finish markers: 4, 7, 11, 16
~~~

An optimal schedule is not always unique. Swapping H for I can still select four activities; the objective only asks for the **maximum count**.

### Why Choose the Earliest-Finishing Activity?

After picking an activity, the time from its finish onward is the window where subsequent activities can begin. An activity finishing **no later** leaves **at least as many opportunities** for the remainder.

The exact statement to prove is:

**After k choices, the finish time of the k-th activity chosen by greedy is no greater than the finish time of the k-th activity in any valid schedule having at least k activities.**

This is the "greedy stays ahead" statement, not merely an intuitive remark about time.

## 4. Full Staying-Ahead Proof for Activity Selection

Write the greedy schedule in chronological order as:

**G = (g₁,g₂,...,gᵣ)**.

Consider any valid schedule with m activities, ordered by start/execution time:

**O = (o₁,o₂,...,oₘ)**.

Write **f(x)** and **s(x)** for finish and start times respectively. Since a valid schedule has no overlaps, for j ≥ 2:

**s(oⱼ) ≥ f(oⱼ₋₁)**.

### Invariant Statement

For every k from 1 to m where greedy already has (or will be proved to have) a k-th activity:

**f(gₖ) ≤ f(oₖ).**

We must simultaneously prove that if O has k activities, greedy **can also pick at least k activities**.

### Base Case k = 1

Greedy picks the activity with the smallest finish time in the entire activity set. Since o₁ is also an activity in the set:

**f(g₁) ≤ f(o₁)**.

If O has at least one activity, greedy cannot stop before choosing a first activity.

### Inductive Step

Assume for k−1 we have:

**f(gₖ₋₁) ≤ f(oₖ₋₁)**.

Since schedule O is valid:

**s(oₖ) ≥ f(oₖ₋₁)**.

Combining both inequalities:

**s(oₖ) ≥ f(oₖ₋₁) ≥ f(gₖ₋₁)**.

Thus activity **oₖ is compatible with the greedy schedule chosen up through gₖ₋₁**. That means when greedy is ready to choose its k-th activity, the candidate set is **non-empty**: at least oₖ is a compatible candidate.

Greedy always selects the activity that **finishes earliest among compatible candidates**, so:

**f(gₖ) ≤ f(oₖ)**.

The invariant continues to hold. Note: in this proof, greedy's activity need not match O's activity; we only compare **finish times** after the same number of selections.

### Optimality Conclusion by Contradiction

Suppose greedy picks r activities and stops, yet there exists a valid schedule O picking **m > r** activities.

From the invariant at k=r:

**f(gᵣ) ≤ f(oᵣ)**.

Since O still has activity oᵣ₊₁:

**s(oᵣ₊₁) ≥ f(oᵣ) ≥ f(gᵣ)**.

Therefore oᵣ₊₁ **is still compatible with greedy's last activity**. Greedy would still have an activity to choose, contradicting that it stopped at r. Thus no valid schedule has more than r activities: **greedy is optimal**.

If the activity set is empty, greedy returns 0; the conclusion holds directly without invoking g₁.

### Key Takeaway in the Proof

We do not compare final counts from the outset; we first prove a metric that enables **extending the solution**. That metric is the finish time of the **k-th activity**. The invariant guarantees an activity from solution O is also valid for greedy at the matching step, ensuring greedy **cannot run out of options sooner** than another schedule with more activities.

## 5. Flawed Greedy Rules for Activity Selection

Just because a rule looks plausible does not mean it produces a staying-ahead invariant.

Consider four intervals:

~~~text
X = [0,10)
Y = [1, 2)
Z = [2, 3)
W = [3, 4)
~~~

If we pick the **earliest-starting** activity, we take X and cannot take Y, Z, W: only **1 activity**. Yet picking Y, Z, W yields **3 activities**.

Why does attempting a staying-ahead proof for "earliest start" fail? Starting early **does not guarantee finishing early** and does not guarantee remaining opportunities afterward. There is no valid inference from **s(gₖ) ≤ s(oₖ)** to "oₖ₊₁ will be compatible with greedy."

Other rules should also be tested with counterexamples:

- Choosing the **longest interval** first can block many short intervals.
- Choosing the **shortest interval** is not always count-optimal if the short interval's position blocks subsequent choices.
- Choosing the **highest-weight** activity does not solve maximum activity count under the same proof.
- If the objective changes to **maximum total weight**, earliest-finish greedy also stops guaranteeing optimality.

Weighted example:

~~~text
A = [0,2), weight = 1
B = [2,4), weight = 1
C = [0,4), weight = 100
~~~

Earliest-finish greedy picks A then B: total weight **2**. The optimal solution for **total weight** picks C: **100**. The "finishes earlier" invariant only proves the **count** objective, not automatically every other objective.

## 6. Example B — Choosing the Fewest Segments to Cover [0,T]

Given a set of continuous segments **[lᵢ,rᵢ]** with **lᵢ < rᵢ**. Multiple segments may be selected; segments are allowed to **overlap or touch**. We need to choose the **fewest segments** whose union covers the entire target interval **[0,T]**, with **T ≥ 0**.

Unlike activity selection, overlapping segments are **not forbidden** here; on the contrary, overlap can help extend continuous coverage.

Example T = 10:

| Segment | Left | Right |
| --- | ---: | ---: |
| P | 0 | 4 |
| Q | 0 | 2 |
| R | 2 | 7 |
| S | 4 | 8 |
| T | 7 | 10 |
| U | 8 | 11 |
| V | 1 | 3 |

One valid choice is **P → S → U**:

~~~text
Start: covered up to 0
Pick P [0,4]:  covered up to 4
Pick S [4,8]:  covered up to 8
Pick U [8,11]: covered up to 11 >= T=10

Result: uses 3 segments.
~~~

Greedy rule:

1. Let **reach** be the right boundary of the continuously covered target prefix **[0,reach]**.
2. Among all segments with **l ≤ reach** and **r > reach**, pick the segment with the **largest r**.
3. Update **reach = r** of the chosen segment.
4. Repeat until **reach ≥ T**; if no segment can extend reach, **covering [0,T] is impossible**.

One can sort segments by l ascending and use a pointer to scan each segment at most once. Segments already seen and not picked **cannot become better choices later** if their r does not exceed the reach already attained.

### Why Pick Largest r, Not Largest Segment Length?

The advantage in covering is **reaching farthest to the right without leaving gaps**, not absolute length r−l.

Example T=10, with segments:

~~~text
A = [-100,1]  (length 101)
B = [0,4]     (length 4)
C = [3,10]    (length 7)
~~~

At reach=0, picking the **longest** segment starting at or before reach chooses A and only reaches 1; then B and C are still needed: **3 segments**. Picking **largest r** takes B (reach=4) then C (reach=10): only **2 segments**.

This is a counterexample to "longest segment," clarifying why the right measure is the **farthest covered coordinate after k segments**.

## 7. Staying-Ahead Proof for Minimum Segment Cover

Consider the greedy algorithm producing boundaries:

**G₀ = 0, G₁, G₂, ...**,

where Gₖ is the farthest position continuously covered by greedy after k selections. Every selection must extend reach, so Gₖ > Gₖ₋₁ while T is not yet covered.

Consider any valid plan selecting segments as a **continuous covering chain from 0**; let O₀=0 and Oₖ be the right boundary covered after k segments. Every solution covering [0,T] in m segments can be ordered/pruned into a gapless chain using **at most m segments**; redundant segments are not needed for the proof.

### Invariant

For every k where the competing plan has made k useful steps:

**Gₖ ≥ Oₖ.**

In other words, **with the same number of segments**, greedy covers at least as far as the adversary achieves.

### Base Case

At k=0, both start at **0**, so G₀=O₀.

At the first step, any segment extending from 0 must have l≤0 and r>0. Greedy picks the largest r in that set, so G₁ ≥ O₁ if the adversary picks any useful segment.

### Inductive Step

Assume **Gₖ₋₁ ≥ Oₖ₋₁**.

The k-th segment of the adversary's plan must have **lₖ ≤ Oₖ₋₁**, to avoid leaving a gap, and it reaches at least Oₖ on the right. Because:

**lₖ ≤ Oₖ₋₁ ≤ Gₖ₋₁**,

this segment **starts at or before the boundary greedy has already covered**.

If the adversary's segment has rₖ > Gₖ₋₁, it is a valid candidate that can extend greedy's reach, and greedy picks the segment with the **farthest right endpoint**, so:

**Gₖ ≥ rₖ ≥ Oₖ**.

If rₖ ≤ Gₖ₋₁, greedy has already gone at least as far as that segment **before step k**. Greedy does not need to pick that specific segment; the invariant still holds with greedy's subsequent steps. If greedy has already reached T, it has finished and needs no further steps.

A left-sorted scan implementation might have skipped an adversary's segment at an earlier step. A skipped segment was discarded only because its right endpoint did not surpass greedy's reach at that time; since reach never decreases, it still cannot help extend reach at the current step. Therefore a one-way scan pointer does not break correctness.

### Conclusion

If a solution covers [0,T] in m segments, by the invariant greedy reaches **Gₘ ≥ Oₘ ≥ T** in **at most m** steps. Thus greedy also covers [0,T] using at most m segments. Choosing an optimal plan as the adversary implies greedy uses the **minimum number of segments**.

Conversely, if greedy stalls at reach<T with no segment having l≤reach and r>reach, any plan covering continuously beyond reach must contain some segment crossing the point reach. No such segment exists, so the problem has **no solution**.

For **T=0**, the target segment is a single point and by this lesson's convention requires **0 segments**; if a problem insists on having an interval containing point 0, that is **a different problem** and must be handled separately.

## 8. Side-by-Side: Why the Two Problems Need Different Invariants

| Criterion | Maximum non-overlapping activities | Cover [0,T] with fewest segments |
| --- | --- | --- |
| Constraint | Chosen intervals do not intersect | Segments must cover continuously, overlap allowed |
| Objective | Maximize count of activities | Minimize count of segments |
| Greedy rule | Pick **earliest-finishing** compatible activity | Pick segment **reaching farthest right** from covered boundary |
| Progress state | finish after k activities | reach after k segments |
| Invariant | Gₖ.finish **≤** Oₖ.finish | Gₖ.reach **≥** Oₖ.reach |
| Inductive bridge | O's k-th activity is also compatible with greedy | O's next segment also starts no farther than greedy's reach |
| Conclusion | Greedy cannot stop earlier than a schedule with more activities | Greedy reaches target no later than a solution using more segments |
| Typical time | O(n log n) due to sorting by finish | O(n log n) due to sorting by left |

A measure is useful only if it guarantees **the candidate set for the future**. For activity selection, smaller finish is better; for covering, larger reach is better. Never assume "ahead" always corresponds to a larger number.

## 9. Java 17+: Two Independent Greedy Algorithms

The program demonstrates both problems and intentionally uses distinct record/class names to tell them apart:

- **Activity** has a half-open interval **[start,end)**, compatible when the next activity starts **≥** the previous one's end.
- **Segment** represents a closed continuous segment **[left,right]**, used to cover [0,target] with the fewest segments.
- The input list is **not sorted in place**; the program makes a copy before sorting.
- The **impossible-to-cover** case returns **Optional.empty()**, distinct from **Optional.of(List.of())** when target=0.
- Validates that every interval has positive length; the algorithm does not interpret intervals with reversed endpoints.

~~~java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.Optional;

public class GreedyStaysAheadDemo {

    record Activity(String id, int start, int end) {}
    record Segment(String id, int left, int right) {}

    static List<Activity> maxNonOverlapping(List<Activity> input) {
        Objects.requireNonNull(input, "input");
        List<Activity> sorted = new ArrayList<>(input);

        for (Activity a : sorted) {
            Objects.requireNonNull(a, "activity");
            Objects.requireNonNull(a.id(), "activity id");
            if (a.start() >= a.end()) {
                throw new IllegalArgumentException("Invalid activity");
            }
        }

        sorted.sort(Comparator
                .comparingInt(Activity::end)
                .thenComparingInt(Activity::start)
                .thenComparing(Activity::id));

        List<Activity> chosen = new ArrayList<>();
        int lastEnd = Integer.MIN_VALUE;

        for (Activity a : sorted) {
            if (a.start() >= lastEnd) {
                chosen.add(a);
                lastEnd = a.end();
            }
        }

        return List.copyOf(chosen);
    }

    static Optional<List<Segment>> minimumCover(
            int target, List<Segment> input) {
        if (target < 0) {
            throw new IllegalArgumentException("target must be >= 0");
        }
        Objects.requireNonNull(input, "input");

        List<Segment> sorted = new ArrayList<>(input);
        for (Segment s : sorted) {
            Objects.requireNonNull(s, "segment");
            Objects.requireNonNull(s.id(), "segment id");
            if (s.left() >= s.right()) {
                throw new IllegalArgumentException("Invalid segment");
            }
        }

        if (target == 0) {
            return Optional.of(List.of());
        }

        sorted.sort(Comparator
                .comparingInt(Segment::left)
                .thenComparingInt(Segment::right)
                .thenComparing(Segment::id));

        List<Segment> chosen = new ArrayList<>();
        int reach = 0;
        int index = 0;

        while (reach < target) {
            Segment best = null;
            int newReach = reach;

            // Each segment is scanned at most once.
            while (index < sorted.size()
                    && sorted.get(index).left() <= reach) {
                Segment candidate = sorted.get(index++);
                if (candidate.right() > newReach) {
                    best = candidate;
                    newReach = candidate.right();
                }
            }

            // No segment starts in time and extends reach.
            if (best == null) {
                return Optional.empty();
            }

            chosen.add(best);
            reach = newReach;
        }

        return Optional.of(List.copyOf(chosen));
    }

    static List<String> activityIds(List<Activity> activities) {
        return activities.stream().map(Activity::id).toList();
    }

    static String coverIds(Optional<List<Segment>> answer) {
        return answer
                .map(parts -> parts.stream()
                        .map(Segment::id).toList().toString())
                .orElse("impossible");
    }

    public static void main(String[] args) {
        List<Activity> activities = List.of(
                new Activity("A", 1, 4),
                new Activity("B", 3, 5),
                new Activity("C", 0, 6),
                new Activity("D", 5, 7),
                new Activity("E", 3, 9),
                new Activity("F", 5, 9),
                new Activity("G", 6, 10),
                new Activity("H", 8, 11),
                new Activity("I", 8, 12),
                new Activity("J", 2, 14),
                new Activity("K", 12, 16)
        );

        List<Activity> chosen = maxNonOverlapping(activities);
        System.out.println("Scheduling: " + activityIds(chosen));
        System.out.println("Selected count: " + chosen.size());

        List<Segment> segments = List.of(
                new Segment("P", 0, 4),
                new Segment("Q", 0, 2),
                new Segment("R", 2, 7),
                new Segment("S", 4, 8),
                new Segment("T", 7, 10),
                new Segment("U", 8, 11),
                new Segment("V", 1, 3)
        );

        System.out.println("Cover [0,10]: "
                + coverIds(minimumCover(10, segments)));

        List<Segment> gap = List.of(
                new Segment("X", 0, 2),
                new Segment("Y", 3, 6)
        );
        System.out.println("Gap [0,6]: "
                + coverIds(minimumCover(6, gap)));
        System.out.println("Empty target: "
                + coverIds(minimumCover(0, segments)));
    }
}
~~~

Save with exact name **GreedyStaysAheadDemo.java**. Compile and run with JDK 17 or newer:

~~~bash
javac GreedyStaysAheadDemo.java
java GreedyStaysAheadDemo
~~~

Output:

~~~text
Scheduling: [A, D, H, K]
Selected count: 4
Cover [0,10]: [P, S, U]
Gap [0,6]: impossible
Empty target: []
~~~

### Implementation and Complexity Analysis

**Activity selection:**

- Sorting ascending by end, then start and id for reproducible output on ties: **O(n log n)** time typically.
- Scanning n activities once, each checking only start ≥ lastEnd: **O(n)**.
- Total time: **O(n log n)**; if input is already trusted to be sorted by end, the selection part alone is O(n).
- Auxiliary space can be **O(n)** for the copy, output, and sort space; the program does not mutate the input list.
- If there are no activities, returns an empty list, meaning optimal count is 0.

**Covering [0,target]:**

- Sorting ascending by left: **O(n log n)**.
- Index `index` advances monotonically without backing up; each segment is inspected at most once in the inner while loop: **O(n)** total for the scan step.
- Number of selections cannot exceed n since each choice must extend reach.
- Total time: **O(n log n)**; auxiliary space **O(n)** for the copy and result.
- A segment can be picked only if it starts **no later than current reach** and has a right endpoint **greater than reach**. Otherwise, the result is **impossible**.
- When target=0, by the program's convention no segment is needed; returns a **successful** empty list, distinct from the impossible case.

**Tied choices:** If two activities share the same end, picking either via the secondary comparison rule does not change the **optimal count**. If two covering segments share the same right, picking either does not change the **reach** achieved at that step; secondary fields only keep output deterministic.

## 10. Step-by-Step Trace of Both Algorithms

### Activity Selection

With the activity table from Section 3, after sorting by end:

~~~text
A(1,4), B(3,5), C(0,6), D(5,7), E(3,9),
F(5,9), G(6,10), H(8,11), I(8,12), J(2,14), K(12,16)
~~~

Updates to lastEnd:

| Activity | Decision | Explanation | lastEnd |
| --- | --- | --- | ---: |
| A [1,4) | Select | Schedule is empty | 4 |
| B [3,5) | Skip | 3 < 4 | 4 |
| C [0,6) | Skip | 0 < 4 | 4 |
| D [5,7) | Select | 5 ≥ 4 | 7 |
| E [3,9) | Skip | 3 < 7 | 7 |
| F [5,9) | Skip | 5 < 7 | 7 |
| G [6,10) | Skip | 6 < 7 | 7 |
| H [8,11) | Select | 8 ≥ 7 | 11 |
| I [8,12) | Skip | 8 < 11 | 11 |
| J [2,14) | Skip | 2 < 11 | 11 |
| K [12,16) | Select | 12 ≥ 11 | 16 |

Skipped decisions do not mean the activity was rejected for "poor absolute quality." They were rejected because they are **incompatible with the selected schedule**; the optimality of choosing the earlier schedule has been proved via the earliest-finish invariant.

### Segment Cover

With segments P...V from Section 6:

| Step | Reach before | Segments able to extend | Chosen | Reach after |
| ---: | ---: | --- | --- | ---: |
| 1 | 0 | P [0,4], Q [0,2] | P | 4 |
| 2 | 4 | R [2,7], S [4,8] (V [1,3] does not extend) | S | 8 |
| 3 | 8 | T [7,10], U [8,11] | U | 11 |

Covered up to 11 ≥ 10 so it stops. **The final right endpoint need not equal T exactly**; overshooting T is fine since the goal is to cover all of [0,T].

With X=[0,2] and Y=[3,6], after X we reach only 2, while Y starts at 3>2. There is a **gap (2,3)** so [0,6] cannot be continuously covered. The algorithm must report impossible, not pick Y and treat [0,6] as covered.

## 11. How Does Staying Ahead Differ from an Exchange Argument?

Both techniques often prove correctness for the same greedy algorithm but take different routes.

### Staying Ahead

Compares a **prefix metric** of greedy against an arbitrary feasible solution:

~~~text
G_1 is no worse than O_1
G_2 is no worse than O_2
...
G_k is no worse than O_k
=> no plan can surpass greedy on the final objective.
~~~

Its strength is proving via a **quantitative invariant**, without needing to construct a modified optimal solution.

### Exchange Argument

Starts from an optimal solution O. If O's first choice differs from greedy, replace part of O with greedy's choice so that:

1. The solution remains **feasible**.
2. The objective value is **no worse**.
3. We can continue adjusting O so it shares initial choices with greedy.

Conclude there exists an optimal solution starting with greedy's choice, then reapply to the remaining subproblem.

Activity selection example: if O starts with o₁, swap it for the earliest-finishing activity g₁. Since f(g₁)≤f(o₁), every activity after o₁ in O can still follow g₁. Activity count does not decrease. That is an exchange proof; stays ahead does not require modifying O, only comparing f(gₖ) against f(oₖ).

### When to Choose Which Technique?

- Clear prefix measure and easy induction proof → **staying ahead**.
- Easy to swap a choice in an optimal solution without degrading quality → **exchange**.
- Remaining problem splits into the same type after each choice → combine **greedy-choice property** and **optimal substructure**.
- Cannot find a valid invariant or exchange → re-examine the greedy strategy; never "force" a proof.

Both techniques are **proof tools**, not algorithms replacing the selection operation.

## 12. Common Logical Mistakes When Writing Proofs

1. **Merely saying "pick locally best so globally best."** That describes greedy, not a proof.
2. **Picking the wrong advantage metric.** Starting early does not mean finishing early; a long segment does not mean reaching far right.
3. **Failing to compare at the same step count.** To prove staying ahead, you must identify the equivalent "step k" across both plans.
4. **Omitting validity of the adversary's candidate.** The inductive step must show the adversary's k-th choice is not ruled out by greedy's constraints, or that greedy already has better progress.
5. **Omitting base cases.** Empty sets, no first activity, or target=0 must be handled explicitly.
6. **Proving an inequality without deducing the final objective.** An invariant alone is incomplete without the optimality conclusion or contradiction.
7. **Applying a count proof to a total-weight objective.** Changing the objective can immediately break the old greedy rule.
8. **Confusing closed and half-open intervals.** With [s,f), an activity starting at f of the previous one is compatible. With closed intervals or other rules, the condition must be adjusted.
9. **Assuming covering segments can be picked independently.** One cannot leave a gap and "jump" to a segment farther out.
10. **Ignoring how scanned segments are discarded.** When scanning by left, you must understand why an old segment failing to extend reach cannot become useful later.
11. **Using a progress state with insufficient information.** If two states share the same index yet differ in future capability, additional comparison quantities are needed.
12. **Assuming the argument holds with weights, waiting times, or extra resources.** New constraints can break the inductive step; re-prove from scratch.
13. **Ignoring ties and output determinism.** Multiple plans sharing the same finish or reach can all be optimal; if a specific schedule is needed, set consistent tie-breakers.
14. **Ignoring algorithm behavior when infeasible.** In covering, having no segment extend reach must return failure rather than a partially covered list.

## 13. When Staying Ahead Cannot Prove It: Coin Change

Consider denominations **{1,3,4}** and target amount **6**, aiming for the **fewest coins**.

Greedy picks the largest denomination not exceeding remaining money:

~~~text
6 -> pick 4, 2 left
2 -> pick 1, 1 left
1 -> pick 1, 0 left

Greedy: [4,1,1] = 3 coins.
~~~

However, plan **[3,3]** uses **2 coins**, which is better.

If we chose "remaining money after k coins" as the metric, greedy has 2 left after the first coin while the optimal plan has 3 left; greedy appears to be **ahead** in money paid. Yet "less money remaining" does not imply "fewer coins still needed," because forming the remainder depends on the denomination set. The inductive step fails.

**Lesson:** an invariant needs both **ability to continue solving** and **connection to the objective**, not just a nice-looking progress metric. When greedy fails, build a small counterexample instead of trying to force a false relation.

## 14. A Reusable Proof Template

When encountering a new greedy problem, use this workflow to design a solution and proof:

**Step 1 — Write the exact objective.** Maximize count, minimize steps, maximize value, or minimize time? Do not mix them.

**Step 2 — Write the selection rule clearly.** At a given state, what is the valid candidate set? Which attribute does greedy pick by? Is sorting needed first?

**Step 3 — Choose the comparison adversary.** Take any feasible solution O, or an optimal solution O with steps ordered appropriately.

**Step 4 — Define a prefix measure.** For example, finish time after k jobs, segment covered after k choices, remaining resource after k actions. State the inequality direction clearly.

**Step 5 — State a strong enough claim.** Not just "greedy is good," but "for every k steps O takes, greedy also takes k steps and greedy's state is no worse under the measure."

**Step 6 — Prove the base case.** Cases k=0 or k=1 must follow from the greedy rule and input preconditions.

**Step 7 — Prove the inductive step.** From the invariant at k−1, prove the adversary's k-th action is **no better than an option available to greedy**. This is usually the hardest step and decides whether the algorithm is right or wrong.

**Step 8 — Conclude optimality.** If O beats greedy, what contradicts the invariant or termination condition? Show it explicitly.

**Step 9 — Check small counterexamples.** Test empty input, tied timestamps, touching intervals, gaps, multiple equal-quality solutions, and a similar-looking alternative objective.

**Step 10 — Analyze complexity.** Separate preparation (sort), scanning/selection, memory, and result construction costs. Greedy's optimality says nothing about runtime if the "pick best" operation is poorly implemented.

### Compact Yet Rigorous Solution Skeleton

~~~text
1. Algorithm:
   - Prepare ...
   - At each step, select ... from the valid candidate set ...
   - Update state ...
   - Stop when ...

2. Staying-ahead invariant:
   - For every plan O and relevant k:
     measure(G_k) <= / >= measure(O_k).

3. Base case:
   - Since greedy selects ... the inequality holds at k=1.

4. Induction:
   - Assume it holds at k-1.
   - O's k-th choice must satisfy ...
   - By the inductive hypothesis, that choice also ...
   - Since greedy picks the best in this set, ...

5. Conclusion:
   - If O achieves a better answer, then ...
   - Contradiction with ...; greedy is optimal.

6. Complexity:
   - Preparation time + selection steps + memory.
~~~

Whenever a solution fails to fill in **"by the inductive hypothesis, that choice also..."**, reconsider the **measure**, **candidate set**, or the **greedy rule itself**.

## 15. Self-Check Exercises

**Question 1.** In selecting the most non-overlapping activities, why must the invariant use **finish time** rather than start time?  
**Answer:** Finishing earlier guarantees the adversary's next activity stays compatible with greedy's schedule; starting early provides no such guarantee.

**Question 2.** If a schedule O has k activities and greedy has selected k−1 activities with **f(gₖ₋₁)≤f(oₖ₋₁)**, explain why oₖ is valid at greedy's k-th step.  
**Answer:** O is valid so s(oₖ)≥f(oₖ₋₁)≥f(gₖ₋₁); thus oₖ does not overlap with greedy's last activity.

**Question 3.** With activities [0,10), [1,2), [2,3), [3,4), how many do earliest-start and earliest-finish pick respectively?  
**Answer:** Earliest-start picks 1; earliest-finish picks 3.

**Question 4.** In covering [0,T], are "longest segment" and "farthest right endpoint" the same rule?  
**Answer:** No. Length is r−l; a segment starting very far to the left can be long yet reach very little to the right, failing to achieve the best reach.

**Question 5.** When covered up to reach=5, with segments [2,6], [4,9], [6,12] available, which segment is picked and what is the new reach?  
**Answer:** [4,9] because it starts ≤5 and has the largest right endpoint among extending candidates; new reach = **9**. Segment [6,12] is not yet valid because it leaves the gap (5,6).

**Question 6.** If a plan covers up to T using m segments while greedy at step m achieves reach ≥ T, what do you conclude?  
**Answer:** Greedy uses at most m segments. Comparing against an optimal m-segment plan, greedy is also optimal in segment count.

**Question 7.** Why is making change for 6 with denominations {1,3,4} a counterexample to picking the largest denomination first?  
**Answer:** Greedy uses 4+1+1 = 3 coins; optimal uses 3+3 = 2 coins. Less money remaining after the first step does not guarantee fewer coins at the end.

**Question 8.** Why is a final **conclusion** section needed after proving the staying-ahead invariant?  
**Answer:** The invariant only compares prefix states. You must also prove it prevents the adversary from achieving a better objective, such as being unable to select another activity after greedy stops, or unable to cover the target with fewer segments than greedy.

**Question 9.** If two activities have equal finish times, does choosing one over the other change the maximum-count proof?  
**Answer:** No, provided the choice is valid and has the same finish time; the finish invariant still holds. A tie-breaking rule is only needed if you want specific, reproducible output.

**Question 10.** If a covering segment starts exactly at the current reach, can it be used?  
**Answer:** Yes when segments represent continuous intervals and touching is allowed: l=reach leaves no gap, provided r>reach.

## 16. Summary

**Proving by staying ahead** turns greedy intuition into a verifiable argument:

- **Choose the right measure** reflecting the ability to continue, not merely how good one current step looks.
- **Compare at the same decision count** between greedy and an adversary's plan.
- **Prove the invariant by induction**, especially showing why the adversary's next step cannot surpass greedy.
- **Deduce the final objective by contradiction or comparing target progress**.
- **Test counterexamples** when a measure lacks sufficient link to solution quality.

In activity selection, greedy **finishes no later** after k choices and thus picks the maximum number of activities. In segment covering, greedy **reaches no shorter** after k choices and thus reaches the target with the minimum number of segments. These are two cornerstone templates of **greedy stays ahead** thinking; use this proof structure to audit other greedy rules instead of assuming every local choice is optimal.
