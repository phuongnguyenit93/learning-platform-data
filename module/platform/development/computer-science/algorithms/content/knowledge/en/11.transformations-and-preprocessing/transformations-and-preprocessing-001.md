# Transforming a Problem into a Known Problem

When encountering a new algorithmic problem, sometimes the hardest part is not writing an entirely new algorithm, but **recognizing a familiar structure** hidden behind the problem statement. We can transform the input or perspective of the problem into another representation, solve it using an understood and verified method, and transform the result back into the exact output required by the original problem.

This approach is called **problem transformation** or **reduction to a known problem**. In the **Transformations and Preprocessing** chapter of Computer Science Algorithms, the key skill is not memorizing "tricks," but knowing how to establish an answer-preserving mapping, verify preconditions, and account for both the transformation cost and the solving cost.

This lesson moves from a general design template to two in-depth examples: **contiguous subarray sum → difference of two prefix sums → HashMap lookup**, and **minimum meeting rooms → maximum number of concurrent intervals → sweep over sorted timestamps**. Both include standalone Java 17+ programs and independent brute-force test suites.

## 1. What Does It Mean to Transform One Problem into Another?

Let A be the original problem and B be a problem with a known solution. A valid transformation requires three parts:

1. **Input encoding:** from an instance x of A, construct an instance f(x) for B.
2. **Solving the known problem:** use the known algorithm to compute y = solveB(f(x)).
3. **Output decoding:** convert y back to z = g(x, y), which is a valid result for A.

Diagram:

~~~text
Data of A
   |
   v
Transformation f (with conditions to satisfy)
   |
   v
Data / queries of B
   |
   v
Known algorithm solveB
   |
   v
Answer of B
   |
   v
Recovery g or reinterpretation
   |
   v
Answer per A's contract
~~~

For example, a problem asking "is there any contiguous subarray with sum T?" can be rephrased as "among the prefix sums seen so far, is there a value equal to the current sum minus T?" The two phrasings look different, yet they are connected by an exact algebraic identity.

**Distinction from approximation:** a transformation that only preserves an approximate optimal value is insufficient for use as an exact reduction. If an exact answer is required, you must prove that the reconstructed result is also exact.

**Distinction from changing the problem:** if A requires a *contiguous* segment, you cannot drop the contiguity condition and solve an arbitrary subset selection problem; that is a different problem, even though both contain the word "sum."

## 2. Contracts to Preserve: Soundness, Completeness, and Recovery

Before trusting a reduction, explicitly state:

- **Soundness:** every chosen and decoded solution of B must yield a valid answer for A. Never return a candidate to A that violates the original constraints.
- **Completeness:** every valid solution of A that needs to be considered must be reflected in B; the transformation must not miss a better answer.
- **Preservation of optimality objective:** when A asks for "longest," "shortest," or "minimum," you must prove that choosing the optimal result in B is also optimal for A, not merely prove existence.
- **Output recovery:** A may require original indices, a sequence of operations, a list of vertices, or a concrete schedule, rather than just a numeric value.
- **Computability at reasonable cost:** the costs of constructing f, solving B, and constructing g must all be included in the analysis.

For instance, sorting data may enable the two-pointers technique, but it alters element positions. If the problem requires returning **original indices**, keep `(value, index)` pairs or maintain a valid reverse mapping. If the problem only asks for a count or a value, restoring the input order may not be necessary.

A good transformation often turns **the invariant of a known algorithm into the invariant of the original problem**. The proof must go through the mapping rather than merely claiming "this algorithm usually works."

## 3. Recognizing Familiar Structures from Problem Phrasing

| Cue in the problem | Reformulation | Familiar technique to consider | Conditions to check |
| --- | --- | --- | --- |
| Sum of a **contiguous segment** | Difference of two prefix sums | Prefix sum + HashMap, or prefix queries | Segment boundaries, overflow, whether negative numbers exist |
| Multiple range sum queries | Precompute prefix sum array | Answer queries in O(1) after O(n) | Whether the array changes between queries |
| Number of concurrent activities | Start/end points of intervals | Sweep line, sorting events | Closed/half-open interval convention and tie-breaking |
| Minimum rooms/resources for intervals | Peak number of overlapping intervals | Endpoint sweep | Whether a resource can be reused immediately upon completion |
| Shortest path on an unweighted grid | Valid cells as vertices, moves as edges | BFS on an implicit graph | Uniform step cost, movement rules |
| Very wide integer keys with few distinct values | Ranks 0..k−1 of the keys | Coordinate compression, Fenwick / segment tree | Need to preserve order relations and reverse mapping |
| Multi-choice problem with dependency constraints | State + state transitions | Dynamic programming / state graph | Whether states carry enough information without dropping conditions |
| Problem with order or intervals on an axis | Sort then process sequentially | Two pointers, binary search, greedy | Whether sorting preserves information needed for the return value |

This table is a **list of heuristics**, not a proof that a technique always applies. For example, BFS only gives the shortest path by edge count when all steps have equal weight; if edges have varying positive weights, consider Dijkstra or another suitable algorithm.

## 4. Main Example: Finding the Longest Contiguous Subarray with Sum T

**Problem A:** given an integer array `a` of length n (allowing negatives, zeros, and duplicates) and a target T. Find the **longest non-empty contiguous subarray** with sum equal to T.

Result contract:

- Return the index pair **[start, end)**, comprising positions `start, start+1, ..., end−1`.
- If multiple subarrays tie for the maximum length, choose the one with the **smallest start**.
- If no suitable subarray exists, return **[-1, -1]**.
- An empty array has no non-empty subarray, so it also returns `[-1, -1]`.
- The array must not be reordered; indices must belong to the original input array.

Brute force checks every `start` and every `end > start` to compute each subarray's sum, taking O(n²) if using a running sum from each `start`; naively recomputing the sum for every subarray costs even more.

We want to apply a known problem: **looking up the existence of a key in a HashMap**. What is missing is the exact mapping from "subarray sum" to "key to look up."

## 5. Transforming via Prefix Sums and Two-Way Equivalence

Define `P[0] = 0` and `P[r] = a[0] + a[1] + ... + a[r−1]` for `1 ≤ r ≤ n`.

The sum of subarray `[l, r)`, with `0 ≤ l < r ≤ n`, equals:

~~~text
sum(a[l .. r-1]) = P[r] - P[l].
~~~

Therefore, the condition that the sum equals T is equivalent to:

~~~text
P[r] - P[l] = T
<=> P[l] = P[r] - T.
~~~

This is a **two-way equivalence (if and only if)**. Every subarray with sum T produces a pair of prefix sums with difference T, and every pair of prefix indices `l < r` with difference T produces a unique valid contiguous subarray.

As we iterate `r` in increasing order, we know `P[r]`. We only need to ask: **has the HashMap seen the key `P[r] − T` at any earlier position `l`?**. Thus, we reduce the subarray sum problem to an **exact key lookup problem**, taking O(1) average time per lookup.

**Why must we also store the index?** If we only record a "prefix seen" boolean flag, we can tell whether a matching subarray exists, but we cannot recover `[l, r)`. Problem A's contract requires indices, so we need a mapping from prefix value to position `l`.

## 6. Why Must We Store the Earliest Occurrence Index?

At the start of processing `r`, the `earliest` map holds each prefix sum `P[l]` → **the smallest index `l` seen so far**, with `0 ≤ l < r`.

If `P[r] − T` appears multiple times, choosing the **smallest `l`** yields the subarray `[l, r)` with the **largest length `r − l`** among all subarrays ending at `r`. Therefore, keeping only the earliest position for each prefix sum suffices to find the global longest answer.

Three implementation details:

1. Initialize **earliest[0] = 0** before reading the first element. Omitting `P[0]` would miss all subarrays starting at index 0.
2. For each `r` from 1 to n, compute the current prefix, **look up `P[r] − T` first**, and only then call **putIfAbsent(prefix, r)**. This guarantees only `l < r` are considered, so the subarray is non-empty.
3. Do not overwrite an already stored index for the same prefix sum. Overwriting with a newer position can cause a longer subarray to be lost.

When a candidate `[l, r)` is found, update the answer if it is longer than the current best; if lengths are equal, replace only when `l` is smaller. At the end, the global longest result across all `r` is found. This tie-breaking rule makes the result deterministic.

**Two-pointers warning:** a sum-based sliding window usually adjusts monotonically in one direction only when numbers are non-negative. With negative numbers, expanding can decrease the sum and shrinking can increase it, so do not mechanically apply "sum too large, advance left." The prefix sum formula requires no non-negativity assumption.

## 7. Tracing an Example with Negative Numbers and Tied Lengths

With `a = [3, −2, 5, −1, 2, −2]` and `T = 4`, the prefix sums are:

~~~text
P[0..6] = [0, 3, 1, 6, 5, 7, 5].
~~~

We look up the target key `P[r] − 4`.

| r (end boundary) | P[r] | P[r]−4 | Earlier prefix exists? | Result / action |
| ---: | ---: | ---: | --- | --- |
| 1 | 3 | −1 | No | Store P[1]=3 at r=1 |
| 2 | 1 | −3 | No | Store P[2]=1 at r=2 |
| 3 | 6 | 2 | No | Store P[3]=6 at r=3 |
| 4 | 5 | 1 | Yes, P[2]=1 | `[2,4)`, sum 5+(−1)=4, length 2 |
| 5 | 7 | 3 | Yes, P[1]=3 | `[1,5)`, sum −2+5−1+2=4, length 4 |
| 6 | 5 | 1 | Yes, P[2]=1 | `[2,6)`, sum 5−1+2−2=4, length 4 |

Subarrays `[1,5)` and `[2,6)` both have length 4. By the **smallest start** tie-breaking rule, the answer is **[1,5)**. Storing an arbitrary index for `P[l]`, or stopping at the first candidate, could return a shorter subarray or break ties incorrectly.

**Case `T = 0` with multiple zeros:** with `[0,0,0]`, the prefix sum at every step is 0. Keeping `earliest[0]=0` yields the longest subarray `[0,3)`, rather than three length-1 subarrays.

## 8. Proving Correctness of the Transformation and HashMap Algorithm

**Soundness:** any candidate `[l,r)` retrieved by the algorithm from the lookup satisfies `0 ≤ l < r ≤ n` and `P[l] = P[r]−T`, so the subarray sum equals T. The algorithm never returns a subarray with the wrong sum.

**Completeness:** consider any valid subarray `[l,r)`. When reaching `r`, `P[l]` is already in `earliest` because `l < r`. The map might hold an index `l0 ≤ l` instead of `l` if the prefix sum `P[l]` appeared earlier, but `[l0,r)` still sums to T and is no shorter than `[l,r)`. Thus, no opportunity to achieve optimal length is missed.

**Optimality and tie-breaking:** at each `r`, the algorithm considers the longest candidate among subarrays ending at `r`. Comparing across all `r` yields the global maximum length; on equal lengths, the smallest-start condition preserves the tie-breaking rule.

**Termination:** the `for` loop executes exactly n times, with no recursion; every computation and lookup in a pass is finite. When `n = 0`, the loop is skipped and `[-1,-1]` is returned directly.

**Data preservation:** the algorithm only reads the input array; it neither sorts nor alters original indices. This is a crucial condition for output recovery.

**Complexity:** prefix sums are computed in one pass; each HashMap operation takes O(1) **average** time, so total average time is O(n), with O(n) auxiliary space for at most `n+1` prefix values. Do not claim HashMap's O(1) as an absolute worst-case guarantee under all hash collision scenarios.

## 9. Integer Overflow: Algebraically Sound Transformation, Wrong Data Type

The sum of `int` elements can exceed the `int` range. For example, `Integer.MAX_VALUE + Integer.MAX_VALUE = 4,294,967,294`, which `int` cannot hold. If prefixes overflow and wrap around, the difference condition between two prefixes may no longer reflect mathematical integer addition, causing false matches or misses.

The Java program uses **`long`** for prefix sums and `target`, along with `HashMap<Long,Integer>`. For any Java `int` array of valid length, the sum of its elements fits within `long`, so this addition satisfies the example's data domain. Problems with `long` inputs and very large element counts must re-evaluate overflow and may require `BigInteger`.

Do not confuse a transformation proved over mathematical integers with safe execution in finite-width data types. **A correctness proof must include assumptions about numeric representation.**

## 10. Second Example: Minimum Meeting Rooms Reduced to Maximum Overlapping Intervals

**Problem A:** given n meetings, where meeting `i` occupies the time interval **[start_i, end_i)** with `start_i < end_i`. What is the minimum number of rooms needed so that no two meetings occupy the same room at overlapping times?

The half-open convention is critical: a meeting `[0,2)` ending right at 2 and a meeting `[2,4)` starting at 2 **can share the same room**. An empty array of meetings requires 0 rooms.

**Transformation:** the minimum required number of rooms equals the **maximum number of concurrent meetings**. We do not need to try all room assignments. Instead, extract two sequences of start times and end times, sort them, and sweep through the start timestamps in order.

- Each ongoing meeting requires a room, so the minimum number of rooms **cannot be less than** the peak number of overlapping meetings.
- Conversely, if `q` meetings are active, `q` rooms are needed. When a meeting ends, its room becomes available for reuse. Processing the schedule in start-time order lets us allocate a freed room before opening a new one. Hence, the schedule can always be organized using exactly the peak overlap count of rooms.

This is a **two-sided argument**: one side gives a mandatory lower bound, and the other proves that the lower bound is achievable.

## 11. Endpoint Sorting Rules and the Sweep Line Invariant

Create two arrays `starts[]` and `ends[]` of equal length n, then **sort each array independently**. Iterate over each start time in non-decreasing order:

1. Release all meetings with `end ≤ start` under consideration.
2. Increment the active meeting count by one for the newly started meeting.
3. Record the maximum active count.

**Invariant:** right before adding the meeting starting at `start`, after processing all `end ≤ start`, the variable `active` equals the number of meetings that started earlier and have not yet ended at `start`. After incrementing, `active` is the number of currently active meetings including the new one. The maximum value across all additions equals the peak overlap.

**Why must `end = start` be released first?** With `[s,e)`, time `e` no longer belongs to the interval. If a start event were processed before an end event at the same timestamp, the program would overcount active meetings by one and could request an unnecessary extra room.

**Why can `starts` and `ends` be sorted separately, losing their original pairings?** To count active meetings, we only need how many starts and ends occurred prior to each timestamp, without knowing "which meeting this end belongs to." This **does not mean** we can use that result directly to construct an explicit room assignment; if the problem asks for each meeting's assigned room, we must retain meeting identities and use an appropriate allocation structure.

**Assumption:** all intervals satisfy `start < end`. If empty intervals `[t,t)` were allowed, their handling would need to be specified because such a meeting occupies zero duration; the example program rejects intervals with `start ≥ end` rather than silently treating them as real meetings.

## 12. Tracing the Meeting Schedule Example

Meetings:

~~~text
A: [0,3)
B: [2,4)
C: [2,5)
D: [4,6)
~~~

After transforming into two sorted sequences:

~~~text
starts = [0, 2, 2, 4]
ends   = [3, 4, 5, 6]
~~~

| Meeting opened | start | Ends released before opening | active after opening | max |
| --- | ---: | --- | ---: | ---: |
| A | 0 | None | 1 | 1 |
| B | 2 | None | 2 | 2 |
| C | 2 | None | 3 | 3 |
| D | 4 | 3 and 4 | 2 | 3 |

At time 2, three meetings A, B, and C are concurrently active, so at least 3 rooms are mandatory. By time 4, A and B have ended; D can reuse one of the freed rooms, and no timestamp exceeds 3. Therefore, the minimum number of rooms is **3**.

Changing just one boundary convention—such as treating `end = start` as overlapping—can change the answer. Thus, boundary conventions must be stated explicitly before choosing the sweep-line algorithm.

## 13. Both Examples: Preprocessing, Preservation, and Complexity

| Property | Longest subarray with sum T | Minimum meeting rooms |
| --- | --- | --- |
| Original problem | Maximize length of contiguous subarray with sum T | Minimize resources for intervals |
| Transformation | Subarray sum → difference of two prefix sums | Room allocation → peak concurrent interval count |
| Known tool | HashMap key lookup | Sorting and sweeping two endpoint arrays |
| Auxiliary data | Prefix value → earliest index | Two arrays `starts` and `ends` |
| Critical preconditions | Non-empty subarray, sums stored as `long` | `start < end`, half-open intervals |
| Recovery | Return `[start,end)` in original array | Return peak meeting count |
| Time | O(n) average | Typically O(n log n) due to sorting |
| Auxiliary space | O(n) | O(n) for the two endpoint arrays |
| Information loss? | Preserves positions needed for recovery | Loses pairing IDs, not needed for room count output |

We must count **the transformation cost as well**: prefix sums can be built on the fly in one pass; creating the two endpoint arrays takes O(n), sorting typically takes O(n log n), and sweeping takes O(n). Reporting only the O(n) sweep cost and concluding the entire meeting-rooms algorithm is O(n) overlooks the preprocessing step.

For Java primitive integer sorting, specific worst-case behavior depends on the JDK version/implementation of `Arrays.sort`. The O(n log n) conclusion is the standard analysis for the endpoint-sorting approach and can be strictly guaranteed with an appropriate comparison sort if the problem imposes hard worst-case bounds.

## 14. Java 17+: Standalone Program Verifying Both Transformations

The following file **KnownProblemReductions.java** implements two public methods:

- `longestTargetSubarray(a, target)` returns `[start,end)` with maximum length, preferring smallest `start`; does not modify `a`, and allows negative numbers, zeros, and sums exceeding `int`.
- `minRooms(intervals)` returns the minimum number of rooms for non-empty half-open intervals; does not modify `intervals`, but allocates and sorts two auxiliary arrays.
- Two brute-force oracles are used exclusively in testing: `bruteLongest` checks all subarrays; `bruteRooms` counts active intervals at each integer time point on test cases with endpoints from 0 to 4.

Public methods throw `IllegalArgumentException` on null inputs or invalid intervals, rather than silently producing answers for out-of-contract inputs.

~~~java
import java.util.Arrays;
import java.util.HashMap;
import java.util.Map;

public final class KnownProblemReductions {
    private KnownProblemReductions() {
    }

    public static int[] longestTargetSubarray(int[] a, long target) {
        if (a == null) {
            throw new IllegalArgumentException("array must not be null");
        }

        Map<Long, Integer> earliest = new HashMap<>();
        earliest.put(0L, 0);
        long prefix = 0L;
        int bestStart = -1;
        int bestEnd = -1;
        int bestLength = 0;

        for (int end = 1; end <= a.length; end++) {
            prefix += a[end - 1];
            Integer start = earliest.get(prefix - target);
            if (start != null) {
                int length = end - start;
                if (length > bestLength
                        || (length == bestLength && start < bestStart)) {
                    bestStart = start;
                    bestEnd = end;
                    bestLength = length;
                }
            }
            earliest.putIfAbsent(prefix, end);
        }
        return new int[] {bestStart, bestEnd};
    }

    public static int minRooms(int[][] intervals) {
        if (intervals == null) {
            throw new IllegalArgumentException("intervals must not be null");
        }

        int n = intervals.length;
        int[] starts = new int[n];
        int[] ends = new int[n];

        for (int i = 0; i < n; i++) {
            if (intervals[i] == null || intervals[i].length != 2
                    || intervals[i][0] >= intervals[i][1]) {
                throw new IllegalArgumentException("require start < end");
            }
            starts[i] = intervals[i][0];
            ends[i] = intervals[i][1];
        }

        Arrays.sort(starts);
        Arrays.sort(ends);
        int finished = 0;
        int active = 0;
        int maxActive = 0;

        for (int start : starts) {
            while (finished < n && ends[finished] <= start) {
                active--;
                finished++;
            }
            active++;
            if (active > maxActive) {
                maxActive = active;
            }
        }
        return maxActive;
    }

    private static int[] bruteLongest(int[] a, long target) {
        int bestStart = -1;
        int bestEnd = -1;
        int bestLength = 0;
        for (int start = 0; start < a.length; start++) {
            long sum = 0;
            for (int end = start + 1; end <= a.length; end++) {
                sum += a[end - 1];
                int length = end - start;
                if (sum == target && (length > bestLength
                        || (length == bestLength && start < bestStart))) {
                    bestStart = start;
                    bestEnd = end;
                    bestLength = length;
                }
            }
        }
        return new int[] {bestStart, bestEnd};
    }

    private static int bruteRooms(int[][] intervals) {
        int best = 0;
        for (int time = 0; time < 4; time++) {
            int active = 0;
            for (int[] interval : intervals) {
                if (interval[0] <= time && time < interval[1]) {
                    active++;
                }
            }
            best = Math.max(best, active);
        }
        return best;
    }

    private static void verify() {
        int[] alphabet = {-2, -1, 0, 1, 2};
        int checkedSubarrays = 0;
        for (int n = 0; n <= 5; n++) {
            int combinations = 1;
            for (int i = 0; i < n; i++) {
                combinations *= alphabet.length;
            }
            for (int code = 0; code < combinations; code++) {
                int[] a = new int[n];
                int remaining = code;
                for (int i = 0; i < n; i++) {
                    a[i] = alphabet[remaining % alphabet.length];
                    remaining /= alphabet.length;
                }
                for (int target = -4; target <= 4; target++) {
                    int[] expected = bruteLongest(a, target);
                    int[] actual = longestTargetSubarray(a, target);
                    if (!Arrays.equals(expected, actual)) {
                        throw new AssertionError("Subarray mismatch on "
                                + Arrays.toString(a) + ", target=" + target);
                    }
                    checkedSubarrays++;
                }
            }
        }

        int[][] choices = {
            {0, 1}, {0, 2}, {1, 2}, {1, 3},
            {2, 3}, {2, 4}, {3, 4}
        };
        int checkedIntervals = 0;
        for (int n = 0; n <= 4; n++) {
            int combinations = 1;
            for (int i = 0; i < n; i++) {
                combinations *= choices.length;
            }
            for (int code = 0; code < combinations; code++) {
                int[][] intervals = new int[n][2];
                int remaining = code;
                for (int i = 0; i < n; i++) {
                    int[] choice = choices[remaining % choices.length];
                    intervals[i][0] = choice[0];
                    intervals[i][1] = choice[1];
                    remaining /= choices.length;
                }
                if (minRooms(intervals) != bruteRooms(intervals)) {
                    throw new AssertionError("Interval mismatch");
                }
                checkedIntervals++;
            }
        }
        System.out.println("Verified " + checkedSubarrays
                + " subarray cases: PASS");
        System.out.println("Verified " + checkedIntervals
                + " interval cases: PASS");
    }

    public static void main(String[] args) {
        int[] a = {3, -2, 5, -1, 2, -2};
        System.out.println("subarray target 4 = "
                + Arrays.toString(longestTargetSubarray(a, 4)));
        System.out.println("subarray target 0 = "
                + Arrays.toString(longestTargetSubarray(
                        new int[] {0, 0, 0}, 0)));
        System.out.println("no match = "
                + Arrays.toString(longestTargetSubarray(
                        new int[] {1, 2, 3}, 20)));
        System.out.println("large sum = "
                + Arrays.toString(longestTargetSubarray(
                        new int[] {Integer.MAX_VALUE, Integer.MAX_VALUE,
                                   Integer.MIN_VALUE, -1},
                        2L * Integer.MAX_VALUE)));
        System.out.println("rooms = "
                + minRooms(new int[][] {
                    {0, 3}, {2, 4}, {2, 5}, {4, 6}
                }));
        System.out.println("touching rooms = "
                + minRooms(new int[][] {{0, 2}, {2, 4}}));
        System.out.println("empty rooms = " + minRooms(new int[0][2]));
        verify();
    }
}
~~~

Compile and run:

~~~bash
javac KnownProblemReductions.java
java KnownProblemReductions
~~~

Exact output:

~~~text
subarray target 4 = [1, 5]
subarray target 0 = [0, 3]
no match = [-1, -1]
large sum = [0, 2]
rooms = 3
touching rooms = 1
empty rooms = 0
Verified 35154 subarray cases: PASS
Verified 2801 interval cases: PASS
~~~

The line **Verified 35154 subarray cases: PASS** is the result of checking all arrays of lengths 0 through 5 over the set `{-2,−1,0,1,2}`, corresponding to:

~~~text
Number of arrays = 5^0 + 5^1 + 5^2 + 5^3 + 5^4 + 5^5 = 3906.
Each array tested with target from -4 to 4: 9 values.
Total cases = 3906 × 9 = 35154.
~~~

The line **Verified 2801 interval cases: PASS** is the result of checking all lists of lengths 0 through 4 chosen from 7 valid intervals: `1+7+49+343+2401 = 2801` lists. Because the test intervals only have integer endpoints `0..4`, counting `active` at times `0,1,2,3` suffices to determine the peak: the number of active intervals only changes at integer endpoints, and empty intervals are excluded.

This testing approach compares the **reduction method** against an independent **direct oracle**, rather than using the same implementation as its own reference. Even though all small cases PASS, soundness and completeness proofs remain necessary to establish correctness for arbitrary inputs.

## 15. Common Pitfalls When Reducing to a Known Problem

1. **Solving the wrong variant.** Using the "does a subarray with sum T exist" solution for a "longest subarray" requirement without storing the earliest prefix position.
2. **Dropping original constraints.** Turning a *contiguous* subarray into an arbitrary subset selection, or losing IDs when the problem requires returning IDs.
3. **Proving only one direction.** "If B has an answer then A has an answer" is insufficient if the transformation misses A's optimal answers.
4. **Forgetting solution recovery.** Returning a count when the problem asks for indices, a path, a room schedule, or a sequence of operations.
5. **Ignoring arithmetic overflow.** Using `int` for prefix sums and subtraction when sums can exceed `int`.
6. **Forgetting the initial prefix.** Omitting `P[0]=0` misses all subarrays starting at index 0.
7. **Overwriting the earliest position.** Using `map.put(prefix,r)` instead of `putIfAbsent`, causing longer candidates to disappear.
8. **Looking up after inserting the current prefix.** With `T=0`, this can produce an "empty subarray" `[r,r)` if `l < r` is not enforced.
9. **Applying sliding window regardless of negative numbers.** Monotonicity of sum increase/decrease breaks when negative numbers are present.
10. **Handling tied endpoints incorrectly.** With intervals `[start,end)`, `end` equal to `start` must be released before opening a new meeting.
11. **Ignoring transformation cost.** Analyzing the O(n) endpoint sweep while forgetting the O(n log n) sort.
12. **Converting to the wrong graph model.** Modeling a shortest-path problem with varying weights and still applying BFS as if the graph were unweighted.
13. **Inconsistent indexing conventions.** Using `[l,r)` in one place and `[l,r]` in another causes off-by-one errors in sums and lengths.
14. **Neglecting edge inputs.** Empty arrays, no matching solution, `target=0`, touching intervals, or extreme boundary values.

A reduction should make the problem **simpler without weakening the specification**. If you must add too many assumptions absent from the problem statement, reconsider your choice of B.

## 16. Workflow for Choosing a Transformation in Exams or Projects

Use a practical checklist:

1. **Specify the requirements clearly.** Inputs and outputs; do you need to return original positions, order, a concrete plan, or just a single value?
2. **Identify the core expression or relationship.** Sum, overlap count, path, value order, existence condition, or a monotonic relationship?
3. **List familiar tools.** Prefix sum, HashMap, sorting/sweep line, binary search, BFS, Dijkstra, DP, union-find, state graph, coordinate compression.
4. **Propose mapping f.** State precisely what data is constructed, including how original information is retained or discarded.
5. **Prove both directions.** Every answer of B decodes validly for A; every optimality-relevant answer of A has a corresponding representative in B.
6. **Verify the optimality objective.** Are length, count, total cost, and tie-breaking order preserved under the transformation?
7. **Account for true cost.** Data construction + sorting/preprocessing + solving B + recovery; include auxiliary memory and overflow risk.
8. **Write a small oracle.** Exhaustively test small `n`, then compare against the new algorithm on generated cases, including edge cases.
9. **Check hidden assumptions.** Negative numbers, duplicate elements, touching intervals, weights, cycles, null/empty inputs, initial indices, and stability.

If you cannot prove both directions, try finding a **small counterexample** instead of continuing to optimize by intuition. Counterexamples usually expose an overlooked precondition.

## 17. Practice Exercises and Extensions

**Exercise 1 — Shortest subarray with sum T:** modify `longestTargetSubarray` to find the **shortest non-empty subarray** with sum T, preferring the smallest `start` on ties. Analyze why keeping the **earliest prefix** is no longer suitable for the shortest objective, and how to ensure the current index `r` is not used before lookup.

**Exercise 2 — Subarray with sum 0 exists:** the input contains both negative and positive numbers. Turn "has a prefix sum repeated?" into an algorithm that checks whether a non-empty subarray with sum 0 exists. Prove that `P[l]=P[r]` with `l<r` is equivalent to having a subarray `[l,r)` with sum 0.

**Exercise 3 — Constructing an actual room schedule:** beyond the minimum room count, assign a `roomId` to each meeting. Explain why two independently sorted `starts`/`ends` arrays no longer hold enough ID information, then design an algorithm that preserves each meeting and uses a min-heap ordered by end time to reuse rooms.

**Exercise 4 — Closed vs. half-open intervals:** change the specification so that a meeting ending at `t` and a meeting starting at `t` **cannot** share a room. Rewrite the concurrency rule and tie-breaking behavior for simultaneous events. Give an example where the answer differs.

**Exercise 5 — Graph reduction:** given a character grid where each empty cell is a vertex and four-directional moves are edges of uniform cost 1. Define coordinate-to-vertex encoding, neighbor generation rules, and path reconstruction from BFS's `parent` array. Explain why if some steps cost 2, standard BFS is usually no longer sufficient to minimize total cost.

**Summary:** solving problems via reduction is the ability to **recognize a known problem behind a new representation**. A reliable transformation has a clear mapping, a two-way proof, preserved optimality objectives, accurate output recovery, and full accounting of preprocessing costs. Combining these with reference testing turns an unfamiliar prompt into a solution that is both efficient and well-founded.
