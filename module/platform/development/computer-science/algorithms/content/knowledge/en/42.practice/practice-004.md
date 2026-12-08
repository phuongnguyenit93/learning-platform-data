# Combining Sorting, Two Pointers, and Event Processing

## Learning Objectives

The three techniques **sorting**, **two pointers**, and **event processing (sweep line)** are frequently combined in pair problems, time scheduling, interval intersections, and counting simultaneously active objects.

- Sorting establishes an order to exploit monotonicity.
- Two pointers scans two ordered sequences without testing every pair.
- Sweep line orders change points and updates state as it passes each event.

This lesson implements three examples: counting pairs whose sum does not exceed a threshold; intersecting two sorted, non-overlapping interval lists; and finding the maximum number of simultaneously active intervals. The Java 17+ program at the end includes optimal solutions, independent brute-force oracles, reproducible randomized tests, and deterministic stdout.

---

## 1. Choosing the Model and Conventions Before Coding

Specify:

1. Are objects numbers, index pairs, time intervals, or events?
2. Is the condition sum ≤K or <K? Are intervals closed [s,e] or half-open [s,e)?
3. Is the output a count, maximum value, list of solutions, or a concrete witness?
4. Can inputs be empty, negative, duplicate, unsorted, or how large can values be?

Interval conventions are critical. For half-open intervals [s,e), time s is included and time e is excluded. Thus [1,2) and [2,3) **do not intersect**. For closed intervals [1,2] and [2,3], they intersect at 2.

A comparator with ambiguous tie-breaking can break the entire algorithm even when the scan logic is right. Never rely on accidental ordering when multiple elements share a key.

### 1.1. Why Sorting Helps

Unordered sequence:

```text
[8, 1, 5, 2, 9]
```

After sorting ascending:

```text
[1, 2, 5, 8, 9]
```

When sequences are sorted ascending, if the sum of the smallest element A[i] and largest element B[j] is already too large, pairing B[j] with any remaining element of A cannot be valid either. A single comparison eliminates an entire column instead of testing pairs one by one.

### 1.2. Baseline Complexities

- Sorting n elements: typically O(n log n).
- Scanning one sequence: O(n).
- Scanning two sequences with two pointers: O(n+m) excluding sorting.
- Creating 2n events, sorting, and sweeping: O(n log n).

If inputs are already sorted by the required key, do not re-sort.

---

## 2. Problem A: Count Pairs with Sum at Most K

Given two integer arrays A and B. Count the number of **index** pairs (i,j) such that:

\[
\boxed{A[i]+B[j]\le K}.
\]

Two different positions holding the same value are still distinct elements. Therefore, index pairs are counted separately.

### 2.1. Example

```text
A = [1, 4, 2]
B = [3, 0, 5, 2]
K = 5
```

Sort both arrays:

```text
A = [1, 2, 4]
B = [0, 2, 3, 5]
```

- For A=1, B=0,2,3 are valid: 3 pairs.
- For A=2, B=0,2,3 are valid: 3 pairs.
- For A=4, only B=0 is valid: 1 pair.

Result:

\[
\boxed{3+3+1=7}.
\]

### 2.2. Brute-Force Oracle O(nm)

Test every pair directly:

```text
count = 0
for i = 0..n-1:
    for j = 0..m-1:
        if A[i] + B[j] <= K:
            count++
return count
```

This is easy to prove correct and does not depend on sorting or two pointers, making it a strong oracle for small inputs.

### 2.3. Sort + Two Pointers

Sort A and B ascending. Set i=0 and j=m−1. Loop while i<n and j≥0.

If:

\[
A[i]+B[j]\le K,
\]

then because B is non-decreasing, every B[0..j] is no larger than B[j]. All j+1 of those elements paired with A[i] are valid. Add j+1 to `count` and increment i.

Conversely, if:

\[
A[i]+B[j]>K,
\]

all remaining elements in A are ≥A[i]. Thus no remaining element in A can pair with B[j] to yield sum ≤K. Discard column j by decrementing j.

### 2.4. Pseudocode

```text
sort(A)
sort(B)
i = 0
j = m - 1
count = 0

while i < n and j >= 0:
    if A[i] + B[j] <= K:
        count += j + 1
        i++
    else:
        j--

return count
```

### 2.5. Invariant and Proof

At the start of each iteration, the undecided pair domain is:

\[
A[i..n-1]\times B[0..j].
\]

- If A[i]+B[j]≤K, the entire row i in this domain is valid; add exactly j+1 pairs and discard the row.
- If the sum >K, the entire column j is invalid; discard the column.
- No pair is counted twice because each row A[i] is processed at most once.
- No valid pair is skipped because every row/column elimination is justified.

Each iteration increments i or decrements j, giving at most n+m steps.

### 2.6. Complexity and Arithmetic

Sorting both arrays takes O(n log n + m log m); scanning takes O(n+m). Auxiliary space is O(n+m) for two sorted copies.

If elements are `int`, cast to `long` **before adding**:

```java
long sum = (long) a[i] + b[j];
```

Writing `long sum = a[i] + b[j]` can still overflow `int` before assignment. For `long` inputs risking overflow, use `Math.addExact` or `BigInteger` per specification.

The variant `<K` changes only the comparison. Counting distinct value pairs is a different problem from counting index pairs and requires dedicated duplicate handling.

---

## 3. Problem B: Intersection of Two Sorted Interval Lists

Each interval is half-open [start,end), start<end. Within **each list**, intervals are sorted by start and non-overlapping; they may touch at boundaries.

Example:

```text
A = [[0,3), [5,8), [10,12)]
B = [[1,2), [2,6), [7,11)]
```

We want to list every non-empty intersection between an interval from A and an interval from B.

### 3.1. Intersection of Two Intervals

For X=[a_s,a_e), Y=[b_s,b_e):

\[
lo=\max(a_s,b_s),\qquad hi=\min(a_e,b_e).
\]

Intersection is non-empty when:

\[
\boxed{lo<hi}.
\]

Example output:

```text
[[1,2), [2,3), [5,6), [7,8), [10,11)]
```

The two intersections [1,2) and [2,3) touch at 2 yet remain two distinct intervals sharing no point at 2.

### 3.2. Brute-Force Oracle

For each interval A[i], check all B[j], compute max(start) and min(end), and append the intersection if lo<hi. This oracle is O(nm) and does not rely on sorting or the two-pointer discard logic.

### 3.3. Two Pointers O(n+m)

Start i and j at the beginning of both lists. Each iteration:

1. Compute the intersection of A[i] and B[j].
2. If lo<hi, add the intersection.
3. Save endA=A[i].end and endB=B[j].end.
4. If endA≤endB, increment i.
5. If endB≤endA, increment j.

When both ends are equal, both pointers advance.

### 3.4. Why Discarding the Earlier-Ending Interval Is Safe

Suppose endA≤endB. Because B is sorted and disjoint:

\[
B[j+1].start\ge B[j].end.
\]

Hence:

\[
A[i].end\le B[j].end\le B[j+1].start.
\]

A[i] cannot intersect B[j+1] or any later interval in B. Discarding A[i] is therefore safe. A symmetric argument holds when endB≤endA.

Each step advances at least one pointer; total steps are O(n+m), plus O(k) to build k output intervals.

### 3.5. Critical Precondition

Two pointers here requires each list to be **sorted and internally disjoint**. If a list has overlapping intervals, discarding the earlier-ending interval may miss intersections with later intervals. In that case, merge/normalize first or use an appropriate sweep algorithm.

The Java code validates this precondition and rejects invalid lists instead of returning incomplete results.

---

## 4. Problem C: Maximum Overlap via Event Sweep

Given n half-open intervals [start,end), start<end. Find the maximum number of intervals active simultaneously.

Applications: minimum meeting rooms, concurrent connections, running jobs, on-duty staff, or rented vehicles.

### 4.1. Converting Intervals to Events

Each interval [s,e) creates:

- Event (s,+1): an interval starts.
- Event (e,−1): an interval ends.

Sort events by time. During the sweep, update active += delta. After each START, update best=max(best,active).

### 4.2. Tie-Order for Half-Open Intervals

At exact time e, interval [s,e) has already ended. Thus if one interval ends at t and another starts at t, they are not simultaneous.

**At equal timestamps, END must be processed before START.**

In code, END has delta −1 and START has delta +1. Sorting by time ascending then delta ascending places −1 before +1.

Example:

```text
[0,2)
[2,4)
```

Maximum overlap is 1, not 2.

### 4.3. Example

```text
[1,4)
[2,5)
[4,7)
[3,4)
[7,9)
```

At t=1 active=1; t=2 active=2; t=3 active=3. At t=4, two ENDs are processed before START: active drops from 3 to 1, then rises to 2. The maximum remains:

\[
\boxed{3}.
\]

### 4.4. Proof

Between two timestamps, no interval starts or ends, so `active` is constant. At a timestamp, under half-open semantics, we remove all ending intervals first and then add starting intervals. After STARTs, `active` equals the exact number of intervals containing that instant. `active` increases only at START, so a new peak can occur only after a START. Sweeping all events therefore finds the maximum.

Creating 2n events takes O(n), sorting O(n log n), sweeping O(n); total O(n log n) time and O(n) space.

### 4.5. If Closed Intervals [s,e] Are Used

For closed intervals, [1,2] and [2,3] overlap at 2. Tie-order must switch to **START before END**, updating the peak during the START phase before subtracting END. Never mix the two conventions.

Empty intervals start==end are rejected in this lesson.

---

## 5. How Two Pointers and Sweep Line Differ

**Two pointers** maintains two current positions across two sorted sequences. Each step compares two objects and eliminates one side using monotonicity.

**Sweep line** maintains an aggregate state along a time/coordinate axis. Each object contributes events at change points.

Maximum overlap can be written using an event list or using two sorted start/end arrays with two pointers. An event list is more flexible when multiple event types or payloads exist; two separate arrays can save event object allocations.

For complex sweep lines, the active state may require a Fenwick tree, segment tree, balanced BST, priority queue, or interval tree. Sweep line defines event ordering; the auxiliary structure handles state queries.

### 5.1. Coordinate Compression

If coordinates are huge but few distinct values appear, sort the appearing coordinates and map them to indexes 0..k−1. Order is preserved:

\[
x<y\iff index(x)<index(y).
\]

Combining compression with a Fenwick/segment tree helps when a sweep needs to query coverage or event counts over ranges.

---

## 6. Comparators and Arithmetic Bugs

Never write comparators using subtraction:

```java
// Overflow risk:
(x, y) -> x.end - y.end
```

Use `Integer.compare` or `Comparator.comparingInt`; for `long`, use `Comparator.comparingLong`. Chain tie-breakers with `thenComparing*` in exact priority order.

For pair counting, cast before adding two `int` values. For active counts, ensure interval counts do not exceed `int`; if using large weights, use `long` and check overflow.

---

## 7. Java 17+: Standalone Combined Program

File: **SortTwoPointersSweepDemo.java**.

The program implements three optimal solutions:

- `countPairsAtMost`: sorts two array copies and counts pairs via two pointers.
- `intersections`: two pointers on two sorted, disjoint interval lists.
- `maximumOverlapHalfOpen`: sorts events by time, END before START, then sweeps `active`.

Three independent oracles:

- `brutePairCount`: checks every index pair.
- `bruteIntersections`: checks every interval pair.
- `bruteMaximumOverlap`: directly counts intervals containing each start time.

Testing uses a fixed seed: 10,000 pair-count cases, 5,000 maximum-overlap cases, and 5,000 intersection list pairs.

### 7.1. Complete Source Code

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.StringJoiner;
import java.util.SplittableRandom;

public final class SortTwoPointersSweepDemo {

    private static final long SEED = 20261110L;

    public record Interval(long start, long end) {
        public Interval {
            if (start >= end) {
                throw new IllegalArgumentException(
                        "Expected start < end for [start,end)");
            }
        }
    }

    private record Event(long time, int delta) {
    }

    // Count index pairs, not distinct value pairs.
    // Inputs may be unsorted; sort independent copies.
    public static long countPairsAtMost(
            int[] left, int[] right, long limit) {

        if (left == null || right == null) {
            throw new IllegalArgumentException(
                    "Input arrays must not be null");
        }

        int[] a = left.clone();
        int[] b = right.clone();
        Arrays.sort(a);
        Arrays.sort(b);

        int i = 0;
        int j = b.length - 1;
        long count = 0L;

        while (i < a.length && j >= 0) {
            long sum = (long) a[i] + b[j];

            if (sum <= limit) {
                count = Math.addExact(count, (long) j + 1L);
                i++;
            } else {
                j--;
            }
        }

        return count;
    }

    // Independent O(n*m) oracle.
    public static long brutePairCount(
            int[] left, int[] right, long limit) {

        if (left == null || right == null) {
            throw new IllegalArgumentException(
                    "Input arrays must not be null");
        }

        long count = 0L;
        for (int x : left) {
            for (int y : right) {
                if ((long) x + y <= limit) {
                    count = Math.addExact(count, 1L);
                }
            }
        }
        return count;
    }

    private static void validateIntervals(Interval[] intervals) {
        if (intervals == null) {
            throw new IllegalArgumentException(
                    "Intervals must not be null");
        }
        for (Interval interval : intervals) {
            if (interval == null) {
                throw new IllegalArgumentException("Null interval");
            }
        }
    }

    // Each list must already be sorted and internally disjoint.
    private static void validateDisjointSorted(
            List<Interval> intervals) {

        if (intervals == null) {
            throw new IllegalArgumentException(
                    "Interval list must not be null");
        }

        boolean first = true;
        long previousEnd = 0L;

        for (Interval current : intervals) {
            if (current == null) {
                throw new IllegalArgumentException("Null interval");
            }
            if (!first && current.start() < previousEnd) {
                throw new IllegalArgumentException(
                        "Intervals must be sorted and disjoint");
            }
            previousEnd = current.end();
            first = false;
        }
    }

    // O(n+m) after both lists are sorted and disjoint.
    public static List<Interval> intersections(
            List<Interval> left, List<Interval> right) {

        validateDisjointSorted(left);
        validateDisjointSorted(right);

        List<Interval> result = new ArrayList<>();
        int i = 0;
        int j = 0;

        while (i < left.size() && j < right.size()) {
            Interval a = left.get(i);
            Interval b = right.get(j);

            long lo = Math.max(a.start(), b.start());
            long hi = Math.min(a.end(), b.end());

            if (lo < hi) {
                result.add(new Interval(lo, hi));
            }

            long endA = a.end();
            long endB = b.end();

            if (endA <= endB) {
                i++;
            }
            if (endB <= endA) {
                j++;
            }
        }

        return result;
    }

    // Independent O(n*m) pairwise oracle.
    public static List<Interval> bruteIntersections(
            List<Interval> left, List<Interval> right) {

        validateDisjointSorted(left);
        validateDisjointSorted(right);

        List<Interval> result = new ArrayList<>();

        for (Interval a : left) {
            for (Interval b : right) {
                long lo = Math.max(a.start(), b.start());
                long hi = Math.min(a.end(), b.end());
                if (lo < hi) {
                    result.add(new Interval(lo, hi));
                }
            }
        }

        result.sort(
                Comparator.comparingLong(Interval::start)
                        .thenComparingLong(Interval::end));
        return result;
    }

    // Maximum simultaneous overlap for half-open intervals.
    // At equal times, END (-1) precedes START (+1).
    public static int maximumOverlapHalfOpen(
            Interval[] intervals) {

        validateIntervals(intervals);

        List<Event> events = new ArrayList<>();
        for (Interval interval : intervals) {
            events.add(new Event(interval.start(), +1));
            events.add(new Event(interval.end(), -1));
        }

        events.sort(
                Comparator.comparingLong(Event::time)
                        .thenComparingInt(Event::delta));

        int active = 0;
        int best = 0;

        for (Event event : events) {
            active += event.delta();

            if (active < 0) {
                throw new IllegalStateException(
                        "Active count became negative");
            }
            if (event.delta() > 0) {
                best = Math.max(best, active);
            }
        }

        return best;
    }

    // Independent oracle: check all interval start times.
    public static int bruteMaximumOverlap(
            Interval[] intervals) {

        validateIntervals(intervals);
        int best = 0;

        for (Interval candidate : intervals) {
            long time = candidate.start();
            int active = 0;

            for (Interval interval : intervals) {
                if (interval.start() <= time
                        && time < interval.end()) {
                    active++;
                }
            }
            best = Math.max(best, active);
        }

        return best;
    }

    private static String formatIntervals(
            List<Interval> intervals) {

        StringJoiner joiner =
                new StringJoiner(", ", "[", "]");

        for (Interval x : intervals) {
            joiner.add(
                    "[" + x.start() + "," + x.end() + ")");
        }
        return joiner.toString();
    }

    private static void verifyPairs(
            int[] a, int[] b, long limit, String context) {

        long expected = brutePairCount(a, b, limit);
        long actual = countPairsAtMost(a, b, limit);

        if (expected != actual) {
            throw new AssertionError(
                    context
                    + " A=" + Arrays.toString(a)
                    + " B=" + Arrays.toString(b)
                    + " K=" + limit
                    + " expected=" + expected
                    + " actual=" + actual);
        }
    }

    private static void verifyOverlap(
            Interval[] intervals, String context) {

        int expected = bruteMaximumOverlap(intervals);
        int actual = maximumOverlapHalfOpen(intervals);

        if (expected != actual) {
            throw new AssertionError(
                    context
                    + " intervals=" + Arrays.toString(intervals)
                    + " expected=" + expected
                    + " actual=" + actual);
        }
    }

    private static void verifyIntersections(
            List<Interval> a, List<Interval> b,
            String context) {

        List<Interval> expected = bruteIntersections(a, b);
        List<Interval> actual = intersections(a, b);

        if (!expected.equals(actual)) {
            throw new AssertionError(
                    context + " A=" + a + " B=" + b
                    + " expected=" + expected
                    + " actual=" + actual);
        }
    }

    private static long randomPairTests(
            SplittableRandom random, int trials) {

        for (int t = 0; t < trials; t++) {
            int n = random.nextInt(0, 13);
            int m = random.nextInt(0, 13);
            int[] a = new int[n];
            int[] b = new int[m];

            for (int i = 0; i < n; i++) {
                a[i] = random.nextInt(-10, 11);
            }
            for (int j = 0; j < m; j++) {
                b[j] = random.nextInt(-10, 11);
            }

            long limit = random.nextInt(-15, 16);
            verifyPairs(a, b, limit,
                    "seed=" + SEED + " pairTrial=" + t);
        }

        return trials;
    }

    private static long randomOverlapTests(
            SplittableRandom random, int trials) {

        for (int t = 0; t < trials; t++) {
            int n = random.nextInt(0, 13);
            Interval[] intervals = new Interval[n];

            for (int i = 0; i < n; i++) {
                long start = random.nextInt(-5, 11);
                long end = start + random.nextInt(1, 8);
                intervals[i] = new Interval(start, end);
            }

            verifyOverlap(intervals,
                    "seed=" + SEED + " overlapTrial=" + t);
        }

        return trials;
    }

    // Generate sorted, internally disjoint intervals.
    private static List<Interval> randomDisjointList(
            SplittableRandom random) {

        int n = random.nextInt(0, 9);
        List<Interval> result = new ArrayList<>();
        long cursor = random.nextInt(-10, 1);

        for (int i = 0; i < n; i++) {
            cursor += random.nextInt(0, 4);
            long start = cursor;
            long end = start + random.nextInt(1, 5);
            result.add(new Interval(start, end));
            cursor = end;
        }

        return result;
    }

    private static long randomIntersectionTests(
            SplittableRandom random, int trials) {

        for (int t = 0; t < trials; t++) {
            List<Interval> a = randomDisjointList(random);
            List<Interval> b = randomDisjointList(random);
            verifyIntersections(a, b,
                    "seed=" + SEED + " intersectionTrial=" + t);
        }

        return trials;
    }

    public static void main(String[] args) {
        int[] a = {1, 4, 2};
        int[] b = {3, 0, 5, 2};

        System.out.println(
                "Pair count <= 5: "
                + countPairsAtMost(a, b, 5));

        Interval[] meetings = {
                new Interval(1, 4),
                new Interval(2, 5),
                new Interval(4, 7),
                new Interval(3, 4),
                new Interval(7, 9)
        };

        System.out.println(
                "Maximum concurrent half-open intervals: "
                + maximumOverlapHalfOpen(meetings));

        Interval[] touching = {
                new Interval(0, 2),
                new Interval(2, 4)
        };

        System.out.println(
                "Touching intervals maximum: "
                + maximumOverlapHalfOpen(touching));

        List<Interval> left = List.of(
                new Interval(0, 3),
                new Interval(5, 8),
                new Interval(10, 12));

        List<Interval> right = List.of(
                new Interval(1, 2),
                new Interval(2, 6),
                new Interval(7, 11));

        System.out.println(
                "Intersections: "
                + formatIntervals(intersections(left, right)));

        SplittableRandom random =
                new SplittableRandom(SEED);

        System.out.println(
                "Random pair-count cases: "
                + randomPairTests(random, 10_000) + " PASS");

        System.out.println(
                "Random overlap cases: "
                + randomOverlapTests(random, 5_000) + " PASS");

        System.out.println(
                "Random intersection cases: "
                + randomIntersectionTests(random, 5_000)
                + " PASS");

        System.out.println(
                "Empty pair count: "
                + countPairsAtMost(
                        new int[0], new int[] {1, 2}, 5));

        System.out.println(
                "Empty overlap: "
                + maximumOverlapHalfOpen(new Interval[0]));

        boolean invalidIntervalRejected = false;
        try {
            new Interval(2, 2);
        } catch (IllegalArgumentException ex) {
            invalidIntervalRejected = true;
        }

        System.out.println(
                "Invalid interval rejected: "
                + invalidIntervalRejected);

        boolean invalidListRejected = false;
        try {
            intersections(
                    List.of(
                            new Interval(3, 4),
                            new Interval(0, 1)),
                    List.of());
        } catch (IllegalArgumentException ex) {
            invalidListRejected = true;
        }

        System.out.println(
                "Invalid disjoint-list order rejected: "
                + invalidListRejected);
    }
}
```

### 7.2. Compile and Run

Requires JDK 17 or higher:

```bash
javac SortTwoPointersSweepDemo.java
java SortTwoPointersSweepDemo
```

**Expected stdout:**

```text
Pair count <= 5: 7
Maximum concurrent half-open intervals: 3
Touching intervals maximum: 1
Intersections: [[1,2), [2,3), [5,6), [7,8), [10,11)]
Random pair-count cases: 10000 PASS
Random overlap cases: 5000 PASS
Random intersection cases: 5000 PASS
Empty pair count: 0
Empty overlap: 0
Invalid interval rejected: true
Invalid disjoint-list order rejected: true
```

### 7.3. Explanation of Tests

- Pair count clones and sorts both arrays; the oracle loops over every pair directly. Duplicates are counted by index.
- Intersections require both lists sorted and disjoint; the oracle tests every pair of intervals and sorts the output.
- Maximum overlap uses an event comparator for the optimal solution; the oracle directly counts intervals containing each start time.
- Two touching intervals [0,2), [2,4) have maximum overlap 1.
- Empty inputs for pair count and overlap return 0.
- Intervals with start==end and unsorted lists are rejected.

For half-open intervals, `active` increases only at `start` and decreases at `end`. A positive maximum occurs right after a `start`, so the oracle only needs to test `start` timestamps. This oracle does not reuse the event list or comparator of the sweep solution.

A fixed seed reproduces the input sequence. When a mismatch occurs, still save the concrete input and trial number, because generators may change in the future.

---

## 8. Boundary Testing and Extensions

### 8.1. Pair Counting

Test cases to include:

| A | B | K | Result |
| --- | --- | ---: | ---: |
| [] | [1] | 5 | 0 |
| [1] | [] | 5 | 0 |
| [1] | [2] | 3 | 1 |
| [1,1] | [2,2] | 3 | 4 |
| [-3,0,5] | [-2,2] | 0 | 3 |
| [Integer.MIN_VALUE] | [Integer.MAX_VALUE] | -1 | 1 |

The last case catches adding `int` values before casting to `long`.

### 8.2. Intersections

Test both lists empty, one list empty, touching-only intervals, nested intervals, negative times, duplicate intervals, and unsorted/overlapping inputs.

### 8.3. Maximum Overlap

Test zero intervals, one interval, disjoint intervals, shared start times, shared end times, touching intervals, nested intervals, negative times, and start==end.

### 8.4. Variants

- Count pairs with sum in [L,R]: `count(sum≤R)` minus `count(sum<L)`. Watch for L−1 overflowing when L=`Long.MIN_VALUE`.
- Count pairs with difference at most K: sort one array and use two pointers with the appropriate invariant.
- Merge two sorted sequences: pick the smaller front element and advance its pointer.
- Meeting rooms: sort by start and use a min-heap `(end,roomId)` to reuse rooms when end≤start.
- Geometric sweep line: events along x, auxiliary structure maintaining active state along y.
- Event simulation: priority queue retrieving earliest event; equal timestamps need explicit ordering rules.

### 8.5. When Is an Auxiliary Data Structure Needed?

If the active state is just a count, a single counter variable suffices. If you need range coverage queries, object counts by coordinate, or maximum values over active intervals, use a Fenwick tree, segment tree, balanced BST, priority queue, or interval tree.

---

## 9. Common Mistakes

1. Using two pointers on unsorted sequences without proving monotonicity.
2. Sorting and losing original indexes when output needs original positions.
3. Subtracting inside a comparator, risking overflow.
4. Missing tie-breakers for equal keys.
5. Adding two `int` values before casting to `long`.
6. Confusing index pairs with distinct value pairs.
7. Adding `j` instead of `j+1`, missing B[0].
8. Incrementing `i` instead of decrementing `j` when sum is too large.
9. Failing to handle empty arrays.
10. Using interval-intersection two pointers on overlapping lists.
11. Advancing the wrong pointer in interval intersection.
12. Reading `endA` after incrementing `i`, accidentally reading the next interval.
13. Not advancing both pointers when both ends are equal.
14. Confusing closed [s,e] with half-open [s,e).
15. Processing START before END for half-open intervals, creating a false peak.
16. Processing END before START for closed intervals, missing a peak at a shared point.
17. Updating max before adding START.
18. Forgetting to subtract from `active` at END.
19. Inconsistent event deltas making `active` negative.
20. Not tie-breaking events at the same timestamp.
21. Iterating every time unit instead of only event timestamps.
22. Using start==end without defining empty intervals.
23. Sorting caller's input in-place when order must be preserved.
24. Oracle reusing the same comparator/logic as the fast solution.
25. Testing only positive numbers, skipping negatives and negative thresholds.
26. Not testing duplicates.
27. Not testing touching intervals.
28. Not testing multiple simultaneous events.
29. Testing only non-overlapping intervals, missing nested ones.
30. Generating invalid interval lists that violate preconditions and calling two pointers anyway.
31. Not validating intersection outputs.
32. Unseeded random tests making mismatches irreproducible.
33. Not saving the concrete failing input.
34. Using sweep line when two pointers suffices.
35. Using two pointers on dynamic state that breaks the invariant.
36. Claiming O(n) while ignoring sorting cost.
37. Not checking overflow of `count`/`active`.
38. Confusing maximum overlap with allocated room count without proof.
39. Leaving simultaneous event ordering unspecified.
40. Leaving output undefined for empty input or empty intersection.

---

## 10. Self-Test Exercises

### Exercise 1
Why can sorting reduce complexity from O(nm) to O(n log n + m log m)?

### Exercise 2
In pair counting, why do we add j+1 when A[i]+B[j]≤K?

### Exercise 3
When A[i]+B[j]>K, why must we decrement j?

### Exercise 4
For A=[1,2,4], B=[0,2,3,5], K=5, how many index pairs are there?

### Exercise 5
Why cast to `long` before adding two `int` values?

### Exercise 6
If counting pairs with sum <K, what condition changes?

### Exercise 7
Given two sorted sequences, what is the maximum number of scan steps?

### Exercise 8
Do [1,2) and [2,3) intersect?

### Exercise 9
What is the intersection formula for [a_s,a_e) and [b_s,b_e)?

### Exercise 10
When is the intersection of two intervals non-empty?

### Exercise 11
Why does interval intersection two pointers require sorted, disjoint lists?

### Exercise 12
If A[i].end < B[j].end, which pointer advances?

### Exercise 13
If both ends are equal, which pointer advances?

### Exercise 14
At most how many times can each pointer advance in `intersections`?

### Exercise 15
For interval [s,e), what events are created?

### Exercise 16
At the same timestamp for half-open intervals, is END or START processed first?

### Exercise 17
Why do [0,2) and [2,4) have maximum overlap 1?

### Exercise 18
For [1,4),[2,5),[4,7),[3,4),[7,9), what is the maximum overlap?

### Exercise 19
Why is half-open maximum overlap achieved at a start time?

### Exercise 20
What is the complexity of event sort + sweep?

### Exercise 21
If closed intervals [s,e] are used, how does the tie-order change?

### Exercise 22
Why can comparator `x.end - y.end` fail?

### Exercise 23
Why save `endA`/`endB` before advancing pointers?

### Exercise 24
How is the pair-count oracle independent of two pointers?

### Exercise 25
At which timestamps does the maximum-overlap oracle count directly?

### Exercise 26
Can an unsorted interval list be passed directly to two pointers?

### Exercise 27
If intervals within a list overlap, what must be done?

### Exercise 28
Which property does coordinate compression preserve?

### Exercise 29
When does sweep line need an auxiliary data structure?

### Exercise 30
When is an event list more useful than two start/end arrays?

### Exercise 31
Why are duplicate values in pair counting still counted separately?

### Exercise 32
If the problem asks for distinct value pairs, can index pair counting be used directly?

### Exercise 33
Why do interval tests need touching-boundary cases?

### Exercise 34
Give a counterexample for greedy interval selection by earliest start.

### Exercise 35
Why do random tests need a fixed seed?

### Exercise 36
If both the oracle and fast solution use the same buggy comparator, can tests falsely pass?

### Exercise 37
Do two touching half-open intervals require separate rooms?

### Exercise 38
With n=0 intervals, what is the maximum overlap?

### Exercise 39
If an END makes `active` negative, what should you do?

### Exercise 40
Distinguish the state maintained by two pointers vs. sweep line.

### Suggested Answers

1. Sorting creates monotone order; each step eliminates a row/column instead of testing all pairs.
2. Because every B[0..j]≤B[j] is also valid with A[i].
3. B[j] is too large for A[i] and for all larger remaining elements of A.
4. 7.
5. Adding in `int` overflows before the assignment occurs.
6. Change `<= K` to `< K`.
7. At most n+m pointer increments.
8. No, they only touch at the boundary.
9. `[max(a_s,b_s), min(a_e,b_e))`.
10. When `max(start) < min(end)`.
11. The proof for discarding the earlier-ending interval relies on sorting and non-overlap.
12. Increment i.
13. Increment both i and j.
14. i at most n times, j at most m times.
15. (s,+1) and (e,-1).
16. END before START.
17. At t=2 the first interval has already ended before the second begins.
18. 3.
19. `active` increases only at `start`, while `end` only decreases it.
20. O(n log n).
21. START before END, and update peak during the START phase.
22. `int` subtraction can overflow.
23. Avoids mistakenly reading the end of the next interval after incrementing i.
24. The oracle tests every pair directly without sorting or eliminating rows/columns.
25. At the start time of each interval.
26. No, it must be sorted or rejected per contract.
27. Merge/normalize first or use a different sweep algorithm.
28. The `<`, `=`, `>` ordering of coordinates.
29. When `active` needs richer queries/updates than a single counter.
30. When events have multiple types, payloads, or tie-ordering rules.
31. The specification counts index pairs, so two positions form distinct pairs.
32. No, duplicates must be handled per requirements.
33. To test exact `<` vs. `<=` boundary rules.
34. `[0,10),[1,2),[2,3),[3,4)`; earliest start takes only one, while the optimum is three.
35. To reproduce inputs and mismatches.
36. Yes; two implementations with the same bug still match.
37. No; the same room can be reused.
38. 0.
39. Check events, tie-order, and input; fail on invariant violation instead of continuing.
40. Two pointers maintains two positions in sequences; sweep line maintains active state along a time/coordinate axis.

---

## Key Takeaways

**Sorting** creates order, **two pointers** exploits monotonicity, and **event sweep** updates state at change points.

- Count pairs with sum ≤K: sort both arrays; if sum is small enough add j+1, otherwise decrement j.
- Intersect two interval lists: compute `[max(start),min(end))`, discard the earlier-ending interval; each list must be sorted and non-overlapping.
- Maximum overlap: START +1, END −1; for `[start,end)`, process END before START.
- Comparators must be arithmetic-safe with explicit tie-breakers.
- All `<`, `<=` comparisons must match interval definitions.
- Use independent brute-force oracles and fixed random seeds to verify optimal solutions.

\[
\boxed{
\text{Correct model}
+\text{correct order}
+\text{correct invariant}
+\text{correct tie-order}
+\text{independent testing}
}
\]

together form a reliable solution combining sorting, two pointers, and event processing.
