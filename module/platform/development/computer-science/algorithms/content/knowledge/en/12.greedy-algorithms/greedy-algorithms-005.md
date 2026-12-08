# Interval Scheduling for the Maximum Number of Non-Overlapping Intervals

## 1. Problem and Objective

Given `n` jobs (activities, meetings, tasks) on a **single resource**, each job `i` occupies a time interval from `start[i]` to `end[i]`. We want to select **as many jobs as possible** such that no two selected jobs overlap in time.

This is the **activity selection problem** or **interval scheduling maximization**, a classic example of a **greedy algorithm**.

The crucial point is **maximizing the number of selected intervals**, not total working time, revenue, priority level, or idle minutes. For the standard version where **every interval has equal value: 1 job**, the optimal strategy is:

> **Sort intervals by finish time ascending; repeatedly pick the earliest-finishing interval that remains compatible with the already selected intervals.**

Intuition: a job that finishes earlier leaves more time room for subsequent jobs. However, this intuition must be proved via an **exchange argument** to guarantee correctness on all valid inputs.

### Interval Convention in This Lesson

To avoid ambiguity about touching endpoints, this lesson uses **half-open intervals** `[start,end)`:

- Timestamp `start` is considered occupied.
- Timestamp `end` is no longer occupied.
- Two intervals `[a,b)` and `[b,c)` **do not intersect**, so they can be selected back-to-back.
- Every job has **positive duration**: `start < end`. Empty intervals `[t,t)` are outside this version's contract.
- Timestamps can be negative, `0`, or positive; they only need to be comparable and immutable while running.

Given a chosen schedule whose last finish time is `lastEnd`, a new interval `[s,e)` is compatible when **`s >= lastEnd`**.

If a real system treats intervals as **closed** `[start,end]`, two jobs sharing `end=start` intersect at that point. In that case one must require **`s > lastEnd`** (or normalize all intervals to one definition). Never mix two conventions in one solution without stating it explicitly.

## 2. Visual Example

Consider the following 11 jobs, each with a name and a half-open interval:

| Job | Start | End | Interval |
|---|---:|---:|---|
| A | 1 | 4 | `[1,4)` |
| B | 3 | 5 | `[3,5)` |
| C | 0 | 6 | `[0,6)` |
| D | 5 | 7 | `[5,7)` |
| E | 3 | 9 | `[3,9)` |
| F | 5 | 9 | `[5,9)` |
| G | 6 | 10 | `[6,10)` |
| H | 8 | 11 | `[8,11)` |
| I | 8 | 12 | `[8,12)` |
| J | 2 | 14 | `[2,14)` |
| K | 12 | 16 | `[12,16)` |

This list is already sorted by ascending finish time. Scan top to bottom and select when `start >= lastEnd`:

| Inspecting | Condition vs `lastEnd` | Decision | Last end after step |
|---|---|---|---:|
| A `[1,4)` | Nothing chosen yet | **Select A** | 4 |
| B `[3,5)` | `3 < 4` | Skip | 4 |
| C `[0,6)` | `0 < 4` | Skip | 4 |
| D `[5,7)` | `5 >= 4` | **Select D** | 7 |
| E `[3,9)` | `3 < 7` | Skip | 7 |
| F `[5,9)` | `5 < 7` | Skip | 7 |
| G `[6,10)` | `6 < 7` | Skip | 7 |
| H `[8,11)` | `8 >= 7` | **Select H** | 11 |
| I `[8,12)` | `8 < 11` | Skip | 11 |
| J `[2,14)` | `2 < 11` | Skip | 11 |
| K `[12,16)` | `12 >= 11` | **Select K** | 16 |

Result: select **A, D, H, K**, totaling **4 jobs**. We have:

```text
A: [1, 4)
D:      [5, 7)
H:            [8, 11)
K:                      [12, 16)

Intervals do not overlap; 4 is the maximum count.
```

**Optimal does not mean unique.** Another selection achieving `4` jobs may exist. The algorithm only needs to return **one optimal schedule**, not find all optimal schedules.

## 3. Greedy Algorithm by Earliest Finish Time

### Steps

1. Validate that each interval has `start < end` and valid input metadata.
2. Sort intervals by `end` ascending. When two intervals share the same `end`, a secondary rule by `start` then name/ID can make output reproducible; the tie-breaker **does not affect count optimality**.
3. Initialize the selected schedule to empty, and `lastEnd` to a value less than or equal to all possible start times.
4. Scan intervals in sorted order:
   - If `start >= lastEnd`, **select** the interval and set `lastEnd=end`.
   - If `start < lastEnd`, **skip** it, because the new interval overlaps with the most recently selected interval.
5. Return the selected list and count `selected.size()`.

Because we scan in ascending `end` order and each interval has positive duration, the `end` times of selected intervals increase strictly. Therefore we only need to check against the **most recently selected interval**, without comparing each new interval against all previously selected ones: if the new interval's `start` is at least `lastEnd`, it also does not intersect any earlier selected interval.

### Pseudocode

```text
selectMaximumNonOverlapping(intervals):
    sort intervals by ascending end

    selected = []
    lastEnd = -infinity

    for interval in intervals:
        if interval.start >= lastEnd:
            selected.append(interval)
            lastEnd = interval.end

    return selected
```

The variable `-infinity` in pseudocode means **no prior constraint**. In Java, we can use `Long.MIN_VALUE` when timestamps are `long`; since every `start` is greater than or equal to this minimum value, the first interval always qualifies. Another option is a boolean flag `hasSelected` that always picks the first interval, avoiding reliance on a sentinel.

### Scan Invariant

After processing a prefix of the list sorted by `end`:

- `selected` is a set of **pairwise non-overlapping** intervals, in selection order.
- `lastEnd` is the finish time of the last interval in `selected` (or the unselected state).
- Among the intervals examined so far, `selected` has maximum cardinality; moreover, there exists an optimal solution compatible with all greedy choices made so far.

The last claim requires the exchange argument in the proof section. The first two claims can be verified directly from the `start >= lastEnd` check and `lastEnd` update.

## 4. Why Earliest Finish Rather Than Earliest Start?

**Picking earliest start** can block short jobs that could be chained consecutively:

```text
L = [0,10)
A = [1, 2)
B = [2, 3)
C = [3, 4)

If picking the earliest-starting job:
  Select L → cannot select A, B, C → 1 job.

If picking the earliest-finishing job:
  Select A, then B, then C → 3 jobs.
```

**Picking shortest duration** also fails to guarantee optimality:

```text
A = [1,4)  length 3
B = [4,7)  length 3
C = [3,5)  length 2

If picking the shortest interval first:
  Select C → both A and B intersect C → gets 1.

If picking earliest finish:
  Select A, then B → gets 2.
```

**Picking the interval with the fewest conflicts with other intervals** is also not a valid standard rule without a separate proof. Global conflict count and compatibility with the selected schedule are two distinct properties.

**Picking by earliest finish time** has a special property: after choosing it, the remainder is a **subproblem of the exact same form**, consisting of intervals starting no earlier than its finish time. The greedy decision can be embedded into an optimal solution via an exchange.

## 5. Proving Optimality via the Exchange Argument

We prove the algorithm always finds the **maximum number of non-overlapping intervals** in the unweighted problem.

Suppose the available interval set `S` is non-empty. Let:

- `g` be an interval with the **smallest finish time** in `S` (the greedy choice).
- `O=(o_1,o_2,\ldots,o_k)` be any optimal schedule, ordered chronologically, consisting of `k` non-overlapping intervals.

Because `g` finishes earliest among available intervals:

\[
end(g)\le end(o_1).
\]

Replace the first interval `o_1` of schedule `O` with `g`:

\[
O'=(g,o_2,\ldots,o_k).
\]

There are two things to verify:

1. **Count unchanged:** `O'` still contains `k` intervals, since one interval replaced one interval.
2. **Feasibility preserved:** because `O` is feasible, every interval after `o_1` starts no earlier than `end(o_1)`. Since `end(g)\le end(o_1)`, subsequent intervals also start no earlier than `end(g)` and **do not intersect `g`**.

If `g` already appears in `O`, we can take a representation `O` starting with `g` when `g` is earliest-finishing in it; the exchange still shows an optimal solution exists starting with `g`. Thus, **at least one optimal solution shares greedy's first choice**.

After picking `g`, remaining eligible intervals must satisfy `start >= end(g)`. Intervals starting earlier than this threshold cannot enter the selected schedule. We obtain a **subproblem of the same structure** with fewer intervals.

Applying the argument repeatedly to the subproblem: there is an optimal schedule starting with the current greedy choice; then an optimal schedule starting with the entire chosen prefix, and so on. Once no compatible intervals remain, the greedy schedule has the same count as an optimal schedule. Thus it is optimal.

**Meaning of the proof:** that an early-finishing interval "seems to leave more time" is mere intuition. The exchange explains *why* replacing the first interval in an optimal solution with the greedy choice **does not break** the remaining schedule. This is precisely the *greedy-choice property*.

### Tied Finish Times

If two intervals share the same `end`, picking either one initially leaves the same finish bound for subsequent jobs. Therefore breaking ties on `end` by `start` or name only makes the output more **deterministic**; maximum cardinality is preserved.

Example:

```text
A = [1,4)
B = [2,4)
C = [4,5)

Select A then C: 2 jobs.
Select B then C: 2 jobs.
```

That is why we can use a comparator on `end`, then `start` and `name` in the Java example without altering the optimality guarantee.

## 6. Complete Java 17+

The following program takes a list of `Interval` and returns **a list of selected intervals**, not just the count. Implementation details:

- Uses `record Interval` holding name, `start`, and `end`.
- Validates non-`null` `name` and `start < end` upon creation; empty or reversed intervals are rejected.
- Copies the input list before sorting, so **it never mutates the caller's list order**.
- Sorts by `end`, then `start`, then `name` for reproducible output.
- Uses `Long.MIN_VALUE` as initial `lastEnd`; works even with negative timestamps.
- Selects a new interval when `interval.start() >= lastEnd`.

Name the file exactly **`IntervalSchedulingDemo.java`**:

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;

public final class IntervalSchedulingDemo {
    private IntervalSchedulingDemo() {
    }

    public record Interval(String name, long start, long end) {
        public Interval {
            Objects.requireNonNull(name, "name");
            if (start >= end) {
                throw new IllegalArgumentException(
                    "Require start < end for a nonempty interval"
                );
            }
        }

        @Override
        public String toString() {
            return name + "[" + start + "," + end + ")";
        }
    }

    // Select the maximum number of non-overlapping [start,end) intervals.
    // Does not modify the order of the input List.
    public static List<Interval> selectMaximum(
            List<Interval> intervals) {
        Objects.requireNonNull(intervals, "intervals");

        List<Interval> sorted = new ArrayList<>(intervals);
        for (Interval interval : sorted) {
            Objects.requireNonNull(interval, "interval");
        }

        sorted.sort(
            Comparator.comparingLong(Interval::end)
                .thenComparingLong(Interval::start)
                .thenComparing(Interval::name)
        );

        List<Interval> selected = new ArrayList<>();
        long lastEnd = Long.MIN_VALUE;

        for (Interval interval : sorted) {
            if (interval.start() >= lastEnd) {
                selected.add(interval);
                lastEnd = interval.end();
            }
        }
        return selected;
    }

    public static void main(String[] args) {
        List<Interval> sample = List.of(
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
        List<Interval> answer = selectMaximum(sample);
        System.out.println("Max count: " + answer.size());
        System.out.println("Selected: " + answer);

        // Touching endpoints are permitted under [start,end).
        List<Interval> touching = List.of(
            new Interval("P", -3, 0),
            new Interval("Q", 0, 2),
            new Interval("R", 2, 5),
            new Interval("S", 4, 6)
        );
        System.out.println("Touching: " + selectMaximum(touching));

        // One long interval should not block three short ones.
        List<Interval> nested = List.of(
            new Interval("Long", 0, 10),
            new Interval("S1", 0, 3),
            new Interval("S2", 3, 7),
            new Interval("S3", 7, 10)
        );
        System.out.println("Nested: " + selectMaximum(nested));

        // Two intervals with same end: tie-break by start, then name.
        List<Interval> ties = List.of(
            new Interval("B", 2, 4),
            new Interval("A", 1, 4),
            new Interval("C", 4, 5)
        );
        System.out.println("Same finish: " + selectMaximum(ties));

        System.out.println("Empty: " + selectMaximum(List.of()));
        System.out.println("Single: " + selectMaximum(
            List.of(new Interval("Only", -9, -3))
        ));

        boolean invalidRejected = false;
        try {
            new Interval("Bad", 5, 5);
        } catch (IllegalArgumentException expected) {
            invalidRejected = true;
        }
        System.out.println("Invalid rejected: " + invalidRejected);
    }
}
```

**Compile and run** with JDK 17 or newer:

```bash
javac IntervalSchedulingDemo.java
java IntervalSchedulingDemo
```

**Standard output:**

```text
Max count: 4
Selected: [A[1,4), D[5,7), H[8,11), K[12,16)]
Touching: [P[-3,0), Q[0,2), R[2,5)]
Nested: [S1[0,3), S2[3,7), S3[7,10)]
Same finish: [A[1,4), C[4,5)]
Empty: []
Single: [Only[-9,-3)]
Invalid rejected: true
```

### Program and Output Explanation

- `sample` has 11 intervals, selecting **A, D, H, K**. Every adjacent pair in the output satisfies `start(next) >= end(previous)`; the algorithm picks the maximum **4** intervals.
- `touching` shows `P[-3,0)` and `Q[0,2)` are chosen consecutively since `0>=0`. `R[2,5)` remains compatible, while `S[4,6)` overlaps `R` and is skipped.
- `nested` has `Long[0,10)`, while three intervals `S1,S2,S3` finish at `3,7,10` respectively. Choosing the three short intervals gives **3** activities, beating the single long one.
- `ties` has A and B both ending at `4`, so the function uses `start` to order A before B, picking A then C. If the tie-breaker chose B instead of A, the maximum count `2` would still be achieved.
- An empty list is returned as empty; a single valid interval is always selected.
- `start=end` is rejected to preserve the **non-empty interval** contract rather than conflating it with a `0`-duration meeting.
- Selections hold references to immutable `Interval` records; `selectMaximum` neither alters `sample` order nor mutates element timestamps.

The brackets shown in `Selected: [A[1,4), ...]` consist of the **outer square brackets** from `List.toString()` and the `[start,end)` notation inside each `Interval`. This formatting is defined intentionally by the example, not a special Java schedule data type.

## 7. Time and Space Complexity

For `n` intervals:

1. **Sorting:** `O(n log n)` worst-case time for an efficient comparison sort; the Java example uses `List.sort` with a JDK comparator.
2. **Post-sort scan:** a single pass over `n` elements, each comparison and update in `O(1)`; total `O(n)`.
3. **Total time:** **`O(n log n)`** in the general procedure.
4. **Space:** the example clones the list `O(n)` and may store up to `n` intervals in `selected`, giving **`O(n)` auxiliary memory**, excluding internal temporary memory of the sorting routine. No timeline grid needs to be allocated.
5. If input is **already sorted by finish time ascending**, the sort step can be skipped and scanning alone achieves **`O(n)`** time.

Some users care only about the **count** rather than the detailed schedule. Then one can increment a `count` variable instead of storing `selected`. If in-place sorting is allowed, output memory can be reduced, though library sort scratch space and caller mutation permissions must be considered. One should not claim the current code uses only `O(1)` memory: it copies the list and stores the output list.

**Timestamp magnitude does not affect loop iterations.** Timestamps can be `-1,000,000,000` or `+1,000,000,000` and the algorithm still sorts `n` `(start,end)` pairs without stepping unit by unit along the timeline. That is the advantage of **interval/event-based** processing over simulating every tick on the timeline.

### Approach Comparison Table

| Approach | Idea | Typical cost | Optimality reliability |
|---|---|---|---|
| Try all subsets | Test all `2^n` choices, check compatibility | Exponential in `n` | Exact if exhaustive; only for small verification |
| Earliest start | Sort by `start`, pick first valid | `O(n log n)` | **Does not guarantee optimality** |
| Shortest duration | Sort by `end-start` | `O(n log n)` | **Does not guarantee optimality** |
| **Earliest finish** | Sort by `end`, pick compatible | **`O(n log n)`** | **Optimal** when all intervals have equal weight |
| Weighted DP | Sort by `end` and optimize take/skip | Usually `O(n log n)` | For **total value** objective, not mere count |

### Return Order

Returned intervals appear in **ascending finish-time order**, which is also chronological schedule order. This is a valid schedule; **preserving original input order is not guaranteed**. If the problem requires returning **original indices**, store the original ID/index inside the `Interval` record when building the list; sorting references without retaining IDs loses original position info.

## 8. Variants Easily Confused with the Standard Problem

### 8.1. Weighted Intervals: Do Not Use Earliest-Finish Greedy

If each job has a distinct `weight`, `profit`, or `score` and the goal is **maximizing total weight**, picking earliest finish **can fail**.

Example:

```text
L: [0,10), weight = 100
A: [0, 3), weight =   1
B: [3, 7), weight =   1
C: [7,10), weight =   1

Earliest-finish greedy picks A, B, C:
  Count = 3; total weight = 3.

If maximizing weight, pick L:
  Count = 1; total weight = 100.
```

The weighted problem usually uses **dynamic programming**. Sort jobs by `end`. For the `i`-th job, find `p(i)`, the latest-finishing job before `i` that remains compatible: `end(p(i)) <= start(i)` under the half-open convention.

Defining `OPT(i)` as the maximum total weight among the first `i` jobs gives:

\[
OPT(i)=\max(OPT(i-1),\ weight_i+OPT(p(i))).
\]

This is **weighted interval scheduling**, a related problem with a different contract. When all weights equal `1`, earliest-finish greedy solves the unweighted version more simply and cleanly.

### 8.2. Maximizing Total Occupied Time

If the objective is the **sum of lengths of chosen intervals**, the solution can differ from maximum count. Example:

```text
Long = [0,10)  length 10
A    = [0, 3)  length 3
B    = [3, 6)  length 3
C    = [6, 9)  length 3
```

Picking A, B, C reaches **3 jobs** but total time is `9`. Picking Long reaches **1 job** but total time is `10`. The algorithm in this lesson maximizes **count**, and does not promise to maximize **total duration**.

### 8.3. How Many Rooms/Machines to Hold All Jobs?

If **all** jobs must be executed using multiple rooms or machines, the problem is **interval partitioning**, not selecting one maximum non-overlapping subset. The goal may be the **minimum number of resources** to serve all intervals; a common solution sorts by `start` and maintains a min-heap of finish times currently in use. The "earliest finish" rule of this lesson does not directly answer how many rooms are required.

### 8.4. Maximum Simultaneous Overlapping Intervals

Finding the **maximum overlap depth** of all intervals is also distinct. A sweep line with start/end events can be used, noting that at equal timestamps under `[start,end)`, end events should be processed before start events to avoid miscounting touching intervals as overlapping.

### 8.5. Rest or Transition Gaps Between Jobs

If each job requires a `gap` rest period afterward, two intervals are compatible only when:

```text
next.start >= previous.end + gap
```

Use a wide enough numeric type to avoid overflow in addition. If `gap` is a uniform non-negative constant across all pairs, a similar greedy rule can still be proved via exchange after updating the feasibility definition. However, if transition time **depends on pairs of jobs**, or involves resource/precedence constraints, the problem may lose the simple greedy-choice property.

## 9. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Sort by `start` instead of `end` | May pick one long interval and skip many short ones | Sort by **finish time ascending** |
| Pick shortest interval | A short interval in the middle can block two consecutive ones | Use **earliest finish**, not shortest length |
| Use `start > lastEnd` with `[start,end)` | Skips valid boundary-touching intervals | Use **`start >= lastEnd`** |
| Use `start >= lastEnd` with closed `[start,end]` | Selects two intervals sharing a boundary timestamp | Specify interval type clearly; use **`>`** for closed |
| Maximize count and call it maximizing revenue | Wrong objective when weights exist | Separate unweighted and weighted scheduling |
| Omit empty-interval convention | `[t,t)` may be interpreted inconsistently | In this lesson require **`start < end`** |
| Check compatibility only against **previous input element** | May check wrongly since input order is not the chosen schedule | Check against **`lastEnd` of the last selected interval** |
| Forget to update `lastEnd` after selecting | May select overlapping intervals | Update to `end` immediately when adding |
| Update `lastEnd` even when skipping | Wrongly eliminates compatible intervals | Update only when **selecting** |
| Use `int` and compare via `x.end-y.end` | Subtraction can overflow | Use `Comparator.comparingLong` / `Long.compare` |
| Claim selected intervals are unique | Multiple optimal schedules may share max count | Return one optimal plan; use tie-break for deterministic output |
| Mutate input list unintentionally | Caller's input order gets altered | Copy before sorting |
| Omit original ID/index | Cannot return original positions | Store ID with each interval if needed |
| Negative timestamps with `lastEnd=0` | May skip intervals ending before `0` | Use negative infinity for the data type or a "none selected" flag |
| Fail to check `start >= end` | Interval meaning may violate algorithm assumptions | Enforce contract; reject non-positive intervals in code |

### Remember the Difference Between "Skip" and "Select"

When a new interval overlaps the last selected interval, the algorithm **skips** it and leaves `lastEnd` unchanged. If we mistakenly update `lastEnd` to the finish time of a **skipped** interval, we inadvertently impose a constraint from a job **not executed**. That can lose an optimal schedule.

Example: `[1,4)` is selected; upon seeing `[2,100)`, skip it. If you wrongly set `lastEnd=100`, intervals `[5,6)` and `[6,7)` would be unjustly rejected. Correctly, `lastEnd` stays `4` and both can be selected.

## 10. Testing and Optimality Verification

Good tests must verify both **feasibility** and **optimal count**:

1. **Empty and single interval:** results `0` and `1` respectively.
2. **Touching intervals:** `[1,3)` and `[3,5)` both selected.
3. **Nested intervals:** if one long interval encloses several consecutive short intervals, the short ones must be chosen when count is larger.
4. **All overlapping intervals:** at most one selected.
5. **No overlapping intervals:** all selected.
6. **Equal `end` and equal `start`:** check tie-breaking and compatibility.
7. **Negative timestamps and `long` extremes:** no bad `lastEnd` initialization, no subtraction overflow.
8. **Unsorted or reversed input:** must return optimal count regardless of input order.
9. **Invalid inputs:** `start>=end`, `null`, or `null` elements must be rejected per contract.

### Brute-Force Cross-Checking for Small n

For small `n` (e.g., `n<=15`), inspect all `2^n` subsets:

- Keep a subset if its intervals are **pairwise non-overlapping**.
- Compute the maximum size across all valid subsets.
- Compare against the count returned by the greedy algorithm.

This is unusable for large inputs due to exponential cost, but serves as a powerful **testing oracle**: on small random arrays, comparing greedy against brute-force optimum catches boundary bugs, sort-direction mistakes, and touching-interval errors.

**How to validate a returned schedule:** sort the returned schedule by start time (or verify intervals are in ascending finish order) and check `start(next) >= end(previous)` for every adjacent pair. For valid positive-duration intervals in chronological order, this check suffices to ensure **no pair overlaps**.

## 11. Self-Practice Exercises

**Exercise 1 — Touching endpoints.** Given `A=[1,3)`, `B=[3,5)`, `C=[2,4)`. Under half-open intervals, how many intervals can be chosen at most? Which ones does earliest-finish pick?

*Answer:* select **2** intervals: A then B. C overlaps both A and B.

**Exercise 2 — Why is earliest start wrong?** Given `L=[0,10)`, `A=[1,2)`, `B=[2,3)`, `C=[3,4)`. Compare earliest-start vs. earliest-finish.

*Answer:* earliest-start picks L for `1`; earliest-finish picks A, B, C for `3`.

**Exercise 3 — Tie-breaking.** Given `A=[1,4)`, `B=[2,4)`, `C=[4,5)`. Must we always pick A over B to optimize count?

*Answer:* no. Both A+C and B+C have `2` intervals. A secondary rule only makes output predictable.

**Exercise 4 — Interval convention.** Two meetings are `[9,10]` and `[10,11]` as **closed intervals**. Do they overlap? What if changed to `[9,10)` and `[10,11)`?

*Answer:* closed intervals overlap at timestamp `10`; half-open intervals do not overlap. Thus the continuation condition depends on the convention.

**Exercise 5 — Changed objective.** Given `L=[0,10)` weight `100`, `A=[0,3)`, `B=[3,7)`, and `C=[7,10)` each weight `1`. Do maximizing count and maximizing total weight share the same solution?

*Answer:* no. Maximizing count picks A, B, C (`3` jobs); maximizing weight picks L (weight `100`).

**Exercise 6 — Invariant.** Suppose `lastEnd=4`, `[1,4)` was chosen, then we inspect `[2,100)`, `[5,6)`, `[6,7)`. How does the algorithm process them?

*Answer:* skip `[2,100)` **without modifying `lastEnd`**, then select `[5,6)` and `[6,7)`.

**Exercise 7 — Write your own test.** Write a brute-force checker for up to `12` half-open intervals with `start<end`; generate multiple random sets and verify `selectMaximum` returns the exact maximum count. Include cases with `start<0` and multiple equal `end` values.

*Hint:* iterate bitmasks from `0` to `(1<<n)-1`, extract selected intervals, sort them by `start`, and verify compatibility. Take the max size of valid masks.

## Key Takeaways

**Selecting the maximum number of non-overlapping intervals on a single resource with equal-weight jobs is solved optimally by always choosing the earliest-finishing compatible interval.** Sort by `end` ascending, scan intervals, select when `start>=lastEnd` under the `[start,end)` convention, and update `lastEnd` only when actually selecting.

The exchange argument proves that replacing the first interval in an optimal schedule with the earliest-finishing interval **does not forfeit the ability to select subsequent intervals**, allowing greedy to continue on the subproblem. The algorithm runs in **`O(n log n)`** time when sorting is needed and **`O(n)`** if already sorted. Distinguish clearly between **half-open/closed intervals**, **maximizing count vs. maximizing weight**, and **skipping an interval vs. updating state** to avoid misapplication.
