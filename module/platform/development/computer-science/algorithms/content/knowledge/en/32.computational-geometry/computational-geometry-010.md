# Plane Sweep and Geometric Event Management

**Plane sweep** (*sweep line*) is a geometric algorithm design paradigm: instead of checking all pairs of objects across the entire plane, imagine a **sweep line** moving in one direction, typically left to right along the x-axis. Whenever the sweep line crosses key positions, we update an **active status** (*active set, sweep-line status*) and compute results from the current state.

The essence of the technique is not "drawing a line", but accurately managing three components:

1. **Events:** coordinates where geometric relationships can change, such as segment starts/ends, query points, or newly discovered intersections.
2. **Event processing order:** sorting by the sweep coordinate and resolving **coincident-coordinate** events using rules aligned with the problem's open/closed boundary conventions.
3. **Active status:** the set of objects currently intersecting the sweep line or an aggregate summary of them; maintained with a counter, balanced tree, Fenwick tree, segment tree, or specialized geometric structure.

Used properly, plane sweep often turns an O(n²) all-pairs check into O(n log n), or accumulates geometric areas without scanning every grid cell in the plane.

This lesson explains event design, invariants, and tie-breaking rules, then dives deep into **union area of axis-aligned rectangles** via **x-sweep + y-coordinate compression + segment tree tracking covered length**, a classic O(n log n) example. Includes a **complete Java 17+ program**, deterministic output, an independent small-grid oracle check, a companion active-interval counting problem, large-integer overflow notes, segment intersection notes, and self-check exercises.

## 1. Intuition: Turning a 2D Problem into an Event Sequence

Suppose many rectangles lie in the Oxy plane. To compute their **union area**, the naive approach checks each point/cell to see whether at least one rectangle covers it. That fails when coordinates reach billions or are non-integer.

Observation: as a vertical line `x = const` slides from left to right, the set of rectangles **intersecting the sweep line** changes only at the x-coordinates of **left or right edges**. Between two consecutive event coordinates, no rectangle starts or ends, so the **covered union length along the y-axis stays constant**.

If the distinct event x-coordinates are:

\[
x_0<x_1<\cdots<x_k,
\]

and \(coveredY_i\) is the union length of active y-intervals across strip \([x_i,x_{i+1})\), the area is:

\[
\boxed{
Area=\sum_{i=0}^{k-1}(x_{i+1}-x_i)\,coveredY_i.
}
\]

The 2D problem has become:

- Sort the x milestones.
- When a rectangle "enters" or "exits", update a y-interval.
- After each x-event group, query the **total union length along y** quickly.

This is the plane-sweep framework.

## 2. What Is a Geometric Event?

An **event** is not necessarily an input point; it is a **sweep-coordinate position where state must be updated or output observed**.

Examples:

| Problem | Sweep coordinate | Typical events | Active status |
|---|---|---|---|
| Maximum overlapping time intervals | time t | start / end | counter |
| Rectangle union area | x | left edge / right edge | union of y-intervals |
| Count points inside rectangles | x | add point, prefix query | Fenwick / segment tree on y |
| Segment intersection detection | x | endpoints, intersections | vertical order of active segments |
| Closest pair of points in the plane | x | insert / expire strip points | active points ordered by y |
| Count pairs meeting coordinate bounds | x or y | insert, remove, query | Fenwick, multiset, or balanced tree |

No single data structure fits every sweep problem. Choose the structure based on **the state queries required**.

### Event Queue vs. Active Status

The **event queue** holds the ordered **upcoming events**, usually sorted by x (and secondary keys). When all events are known upfront, store them in an array and sort. If sweeping can discover **new intersections** to process at future x values, you need dynamic insertion, such as a priority queue.

The **active status** represents information **valid at the current sweep-line position**. It must support updates and answer the problem's query: open interval count, y-union length, adjacent segments crossing the sweep line, etc.

A properly sorted event queue is **not enough** for speed; you also need an active status structure whose update/query operations are fast enough.

## 3. Six-Step Design Process for Plane Sweep

A systematic workflow has six steps:

**Step 1 — Pick sweep axis and direction.** Usually ascending x. Some problems swap x/y or sweep over time.

**Step 2 — Identify all event types.** For example, rectangles have `ENTER` at the left edge and `EXIT` at the right edge; point-in-rectangle queries have `QUERY`.

**Step 3 — Fix active semantics at coordinate t.** Are we querying **just before t**, **just after t**, or **exactly at t**? With half-open rectangles, state after the x-event group reflects rectangles covering strip \([x,x_{next})\).

**Step 4 — Define tie-breaking at coincident coordinates.** Events sharing x may need batch processing or a consistent type order. This is critical for overlap counts, boundary intersections, and queries.

**Step 5 — Maintain invariants and query results.** For union area, after processing all events at x, the segment tree must reflect the exact y-union length for the strip immediately to the right of x.

**Step 6 — Analyze complexity across both sorting and updates/queries.** With E events and O(log n) per update, total time is typically O(E log E + E log n). Never assume O(n log n) if updating state scans all active objects at each event.

### General Invariant

After processing all events at coordinate x, **the active status must match the exact set of objects affecting positions immediately after x**.

This invariant explains why algorithms sort/group coincident-x events and evaluate queries **only after the entire group is applied**.

## 4. The Most Common Pitfall: Coincident-Coordinate Events

Suppose time intervals use the **half-open convention \([start,end)\)**:

~~~text
A = [1,3)
B = [3,5)

time: 1---2---3---4---5
A:    [=======)
B:            [=======)
~~~

A and B are **never** simultaneously active at any moment: A ends right as B begins.

Using an event list:

~~~text
A start: (1,+1)
A end:   (3,-1)
B start: (3,+1)
B end:   (5,-1)
~~~

at t=3 we must observe the right state. If updating and **measuring max after each individual event**, the safe rule for half-open intervals is:

\[
\boxed{\text{At the same t: END (-1) before START (+1).}}
\]

If START precedes END, the counter temporarily spikes to 2, falsely reporting maximum concurrent intervals as 2 instead of 1.

### What About Closed Intervals [start,end]?

For **closed** intervals, \([1,3]\) and \([3,5]\) both contain point 3. If counting how many intervals cover a point t, START must take effect **before processing END at the same t**:

\[
\boxed{\text{Closed intervals: START before END when measuring at t.}}
\]

Another approach is **batching all events at the same coordinate**, applying "before/at/after" semantics cleanly, and measuring at the right phase. No single tie-break order works for every geometric problem.

### Rectangle Union Area Differs from Point-Overlap Counting

For area, we sum strip areas **between distinct x-coordinates**. All events sharing x lie on a vertical line of **width 0**, contributing zero area right at x. We can:

1. Add the strip area for \([previousX,x)\) using the state **before events at x**.
2. Apply **all events at x**.
3. Set `previousX=x` and continue.

Internal order among events at the same x **does not affect area** as long as the post-group state is right and no area is added between coincident-x events. The Java code orders **ENTER before EXIT** for determinism, while adding strip area **once per x-group**.

## 5. Axis-Aligned Rectangles and Boundary Conventions

A rectangle is represented as:

\[
\boxed{[x_1,x_2)\times[y_1,y_2)}
\]

with:

\[
x_1<x_2,\qquad y_1<y_2.
\]

Under half-open conventions:

- Left and bottom edges belong to the rectangle.
- Right and top edges are excluded.
- Two rectangles can **touch edges** with zero overlapping area.
- Width = x2−x1, height = y2−y1.

For **area**, making a single edge open or closed does not alter Lebesgue area. However, half-open intervals keep strips and coordinate-compressed segments clean, avoiding boundary double-counting.

This lesson requires **positive-area rectangles** and rejects x1≥x2 or y1≥y2. If degenerate shapes (segments/points) are permitted in another problem, specify whether to discard them or compute metrics beyond area.

### Example Pair of Rectangles

Rectangle A:

\[
[1,4)\times[1,4),\quad area(A)=3\cdot3=9.
\]

Rectangle B:

\[
[3,6)\times[2,5),\quad area(B)=3\cdot3=9.
\]

Intersection:

\[
[3,4)\times[2,4),
\]

with area 1·2=2. Hence union area:

\[
\boxed{area(A\cup B)=9+9-2=16}.
\]

The sweep-line insight is that we only need to stop at x-coordinates **1, 3, 4, 6**.

## 6. Events Generated by a Rectangle

Each rectangle \([x_1,x_2)\times[y_1,y_2)\) generates two events:

~~~text
(x1, y1, y2, +1)   // ENTER
(x2, y1, y2, -1)   // EXIT
~~~

Here `+1` adds y-interval [y1,y2) to the active set; `-1` removes **that exact interval**.

For n rectangles, total events = **2n**, sortable by x in O(n log n).

For A and B from Section 5:

~~~text
x=1: A ENTER, add y in [1,4)
x=3: B ENTER, add y in [2,5)
x=4: A EXIT,  remove y in [1,4)
x=6: B EXIT,  remove y in [2,5)
~~~

Between consecutive event coordinates, the active y-intervals stay constant.

### Strip-by-Strip Area in the Example

| x-strip | Active shapes | Union of y-intervals | y-length | Strip area |
|---|---|---|---:|---:|
| [1,3) | A | [1,4) | 3 | 2×3=6 |
| [3,4) | A and B | [1,5) | 4 | 1×4=4 |
| [4,6) | B | [2,5) | 3 | 2×3=6 |

Total area **6+4+6=16**.

Crucially, at x=3 the two y-intervals [1,4) and [2,5) **overlap**, so their union length is **4**, not 3+3=6. Thus **simply counting active rectangles is insufficient** for area.

## 7. Adding a Third Rectangle

Add rectangle C:

\[
C=[2,5)\times[4,6),\quad area(C)=3\cdot2=6.
\]

Event x-coordinates: x=1 (A enters), x=2 (C enters), x=3 (B enters), x=4 (A exits), x=5 (C exits), x=6 (B exits).

Detailed table:

| x-strip | Active shapes | Union of y-intervals | y-length | Strip area |
|---|---|---|---:|---:|
| [1,2) | A | [1,4) | 3 | 3 |
| [2,3) | A, C | [1,6) | 5 | 5 |
| [3,4) | A, B, C | [1,6) | 5 | 5 |
| [4,5) | B, C | [2,6) | 4 | 4 |
| [5,6) | B | [2,5) | 3 | 3 |

Total:

\[
\boxed{3+5+5+4+3=20}.
\]

Check by inclusion–exclusion: A=9, B=9, C=6; A∩B has area 2, B∩C has area 2, A∩C touches only along y=4 giving area 0. With no positive-area triple intersection:

\[
9+9+6-2-2=20.
\]

This illustrates how **y-union length** evolves across events while strip area remains "strip width × y-union length".

## 8. Y-Coordinate Compression: From Huge Coordinates to Small Indices

Rectangles can have y-coordinates around \(10^{12}\), yet n rectangles produce at most **2n y-endpoints**.

Collect:

\[
Y=\operatorname{sortUnique}(y_1^{(1)},y_2^{(1)},\ldots,y_1^{(n)},y_2^{(n)}).
\]

Suppose Y contains m **distinct** values. They partition the y-axis into **m−1 elementary intervals**:

\[
[Y_0,Y_1), [Y_1,Y_2),\ldots,[Y_{m-2},Y_{m-1}).
\]

These are **intervals with real geometric length**, not unit-length points.

For Y=[1,2,4,5,6], the elementary intervals are:

~~~text
index 0: [1,2) length 1
index 1: [2,4) length 2
index 2: [4,5) length 1
index 3: [5,6) length 1
~~~

Interval y=[2,5) maps to elementary index range **[1,3)**, i.e., [2,4) and [4,5), with total length 3.

### Why Not Compress y to 0, 1, 2, ... and Treat Every Cell as Length 1?

Assigning length 1 to each compressed slot fails whenever endpoints are unevenly spaced.

For example, Y=[0,100,1000]. The two elementary intervals have lengths 100 and 900, **not 1 and 1**. Coordinate compression reduces the **number of tracked slots**, while area calculations must still use **true y-coordinates** for interval lengths.

### Finding Indices via Binary Search

For a y-endpoint in Y, find its index:

~~~text
i = lowerBound(Y, y)
~~~

For y1<y2, update elementary interval range:

\[
\boxed{[lowerBound(Y,y_1),\ lowerBound(Y,y_2))}.
\]

Since the geometry is half-open, half-open index ranges match naturally. **Do not** update the slot at index `right`: it starts at y2 and lies outside [y1,y2).

## 9. Why Use a Segment Tree?

As we sweep left to right, each event **adds or removes a y-interval**. After updating, we need:

\[
\boxed{\text{Total length of y-intervals currently covered by at least one rectangle}.}
\]

Scanning all elementary intervals at every event takes O(n) per event, yielding O(n²).

A **segment tree** over the m−1 elementary intervals supports:

- Adding `+1` or `-1` to an index range.
- Querying the **total y-union length** at the root.

The key design is that each tree node manages a range of elementary indices `[lo,hi)` and stores two values:

- `coverCount[node]`: number of active updates covering **this node's entire range**.
- `coveredLength[node]`: actual **y-union length** covered within this node's range, in original coordinate units.

We do **not** track the exact per-point coverage count everywhere; instead, we track "covered at least once" via a bottom-up merge rule.

## 10. Pulling State from Children to Parent

Suppose a segment tree node manages elementary index range `[lo,hi)`. The full geometric length of this range is:

\[
Y_{hi}-Y_{lo}.
\]

The update rule for `coveredLength[node]` is:

\[
\boxed{
coveredLength(node)=
\begin{cases}
Y_{hi}-Y_{lo},&coverCount(node)>0,\\
0,&coverCount(node)=0\text{ and leaf},\\
coveredLength(left)+coveredLength(right),
&coverCount(node)=0\text{ and internal node}.
\end{cases}}
\]

### Case coverCount>0

At least one active rectangle covers **the node's entire interval**, so the covered union length equals the interval's full length, **regardless of what children hold**.

### Case coverCount=0

No single rectangle covers the node's entire range at this level. Any covered portion comes from its two children. Because the two halves are disjoint in length, we sum `coveredLength` of left and right children.

### Why Not Multiply by coverCount?

If two rectangles both cover \([1,4)\), `coverCount=2` at that node, yet the union length is still **3**, not 2×3=6.

**Union** area measures regions covered **at least once**. If a problem asks for the area covered **exactly k times**, `coveredLength` alone is insufficient; a coverage-distribution structure is needed.

### Does Removing a Rectangle Wipe Child Data?

No. When a parent's `coverCount` is positive, `coveredLength[parent]` is set to the full range length, while children **retain their own state**. When the rectangle covering the parent exits and `coverCount` drops back to 0, summing the two children immediately recovers whatever remains covered by other rectangles.

## 11. X-Sweep Formula Without Off-by-One Timing Bugs

Assume events are sorted by x. Maintain:

- `previousX`: the x-coordinate of the most recently processed event group.
- `tree.coveredLength()`: y-union length after processing events at `previousX`.
- `area`: accumulated area across all strips to the left of the current event.

At a new event coordinate x:

\[
dx=x-previousX.
\]

The current tree state describes strip \([previousX,x)\), so **before applying events at x**, add:

\[
\boxed{area\mathrel{+}=dx\cdot tree.coveredLength()}.
\]

Then apply **all** events at x so the tree reflects the next strip, and set `previousX=x`.

Pseudocode:

~~~text
sort events by x (and tie-break deterministically)
previousX = events[0].x
area = 0
activeY = empty segment tree

i = 0
while i < events.length:
    x = events[i].x

    dx = x - previousX
    area += dx * activeY.coveredLength()

    while i < events.length AND events[i].x == x:
        update [y1,y2) with delta +/-1
        i++

    previousX = x

return area
~~~

### Why Is "Accumulate Area First, Then Update" Correct?

A rectangle starting at x **does not** cover the strip to the left of x; a rectangle ending at x **did** cover the strip immediately before x. Updating events at x **before adding strip [previousX,x)** would apply **future** state to **past** area, undercounting or overcounting.

### What About Multiple Events Sharing the Same x?

Between coincident events, dx=0, so we **never add strip area** between them. We batch all events at x, apply all updates, and only then advance to the next x.

This simple rule eliminates tie-break bugs for union area, including rectangles touching along a vertical edge.

## 12. Java 17+: Complete Rectangle Sweep Program

The program **SweepLineGeometryDemo.java** includes:

- `Rectangle`: positive-area rectangle with `long` coordinates.
- `Event`: `ENTER=+1` at x1 and `EXIT=-1` at x2.
- `CoveredYTree`: segment tree over compressed y elementary segments, maintaining cover counts and union length.
- `unionArea`: sorts events by x, accumulates each strip before applying the coincident-x group; uses `Math.subtractExact`, `Math.multiplyExact`, and `Math.addExact` to **detect `long` overflow** instead of silently returning wrong numbers.
- `maxConcurrent`: companion problem counting maximum simultaneous half-open intervals, ordering **END before START** on ties.
- `verifyRectangleUnion`: checks union area against a small-grid unit-cell counting oracle for small integer coordinates.
- `verifyIntervals`: checks active-interval counts against direct point-sampling tests.
- `main`: prints examples covering overlapping, touching, nested, duplicate, disjoint, empty, and large-coordinate rectangles.

**Full code, compiles on Java 17 or higher:**

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.Random;

public class SweepLineGeometryDemo {

    record Rectangle(long x1, long y1, long x2, long y2) {
        Rectangle {
            if (x1 >= x2 || y1 >= y2) {
                throw new IllegalArgumentException(
                    "rectangle must satisfy x1 < x2 and y1 < y2"
                );
            }
        }
    }

    record Event(long x, long y1, long y2, int delta) {}

    // A leaf represents one elementary y segment [ys[i], ys[i+1]).
    static final class CoveredYTree {
        final long[] ys;
        final int segments;
        final int[] coverCount;
        final long[] coveredLength;

        CoveredYTree(long[] distinctSortedY) {
            this.ys = distinctSortedY;
            this.segments = ys.length - 1;
            if (segments < 1) {
                throw new IllegalArgumentException(
                    "at least two distinct y coordinates required"
                );
            }
            coverCount = new int[4 * segments + 5];
            coveredLength = new long[4 * segments + 5];
        }

        long coveredLength() {
            return coveredLength[1];
        }

        void update(int from, int to, int delta) {
            if (from < 0 || from > to || to > segments) {
                throw new IllegalArgumentException(
                    "invalid compressed y interval"
                );
            }
            if (from == to) {
                return;
            }
            modify(1, 0, segments, from, to, delta);
        }

        private void modify(
            int node, int lo, int hi, int from, int to, int delta
        ) {
            if (to <= lo || hi <= from) {
                return;
            }
            if (from <= lo && hi <= to) {
                coverCount[node] =
                    Math.addExact(coverCount[node], delta);
                if (coverCount[node] < 0) {
                    throw new IllegalStateException(
                        "negative coverage counter"
                    );
                }
                pull(node, lo, hi);
                return;
            }

            int mid = lo + (hi - lo) / 2;
            modify(node * 2, lo, mid, from, to, delta);
            modify(node * 2 + 1, mid, hi, from, to, delta);
            pull(node, lo, hi);
        }

        private void pull(int node, int lo, int hi) {
            if (coverCount[node] > 0) {
                coveredLength[node] =
                    Math.subtractExact(ys[hi], ys[lo]);
            } else if (hi - lo == 1) {
                coveredLength[node] = 0;
            } else {
                coveredLength[node] = Math.addExact(
                    coveredLength[node * 2],
                    coveredLength[node * 2 + 1]
                );
            }
        }
    }

    static int lowerBound(long[] sorted, long target) {
        int lo = 0;
        int hi = sorted.length;
        while (lo < hi) {
            int mid = lo + (hi - lo) / 2;
            if (sorted[mid] < target) {
                lo = mid + 1;
            } else {
                hi = mid;
            }
        }
        return lo;
    }

    static long unionArea(List<Rectangle> rectangles) {
        if (rectangles.isEmpty()) {
            return 0L;
        }

        int n = rectangles.size();
        Event[] events = new Event[2 * n];
        long[] yValues = new long[2 * n];

        for (int i = 0; i < n; i++) {
            Rectangle r = rectangles.get(i);
            events[2 * i] =
                new Event(r.x1(), r.y1(), r.y2(), +1);
            events[2 * i + 1] =
                new Event(r.x2(), r.y1(), r.y2(), -1);
            yValues[2 * i] = r.y1();
            yValues[2 * i + 1] = r.y2();
        }

        Arrays.sort(yValues);
        int distinct = 0;
        for (long y : yValues) {
            if (distinct == 0 || yValues[distinct - 1] != y) {
                yValues[distinct++] = y;
            }
        }
        long[] ys = Arrays.copyOf(yValues, distinct);

        // Deterministic tie-break; area is computed per x group.
        Arrays.sort(
            events,
            Comparator.comparingLong(Event::x)
                .thenComparing(
                    (Event a, Event b) ->
                        Integer.compare(b.delta(), a.delta())
                )
                .thenComparingLong(Event::y1)
                .thenComparingLong(Event::y2)
        );

        CoveredYTree tree = new CoveredYTree(ys);
        long area = 0L;
        long previousX = events[0].x();

        for (int i = 0; i < events.length;) {
            long x = events[i].x();
            long width = Math.subtractExact(x, previousX);
            long strip = Math.multiplyExact(
                width, tree.coveredLength()
            );
            area = Math.addExact(area, strip);

            // Apply ALL changes at this x before the next strip.
            while (i < events.length && events[i].x() == x) {
                Event event = events[i];
                int from = lowerBound(ys, event.y1());
                int to = lowerBound(ys, event.y2());
                tree.update(from, to, event.delta());
                i++;
            }
            previousX = x;
        }
        return area;
    }

    record TimeEvent(long time, int delta) {}

    // Counts maximum simultaneous half-open intervals [start,end).
    static int maxConcurrent(long[][] intervals) {
        List<TimeEvent> events = new ArrayList<>();

        for (long[] interval : intervals) {
            if (interval.length != 2) {
                throw new IllegalArgumentException(
                    "interval must have two endpoints"
                );
            }
            long start = interval[0];
            long end = interval[1];
            if (start > end) {
                throw new IllegalArgumentException(
                    "interval start must be <= end"
                );
            }
            if (start == end) {
                continue; // Empty half-open interval.
            }
            events.add(new TimeEvent(start, +1));
            events.add(new TimeEvent(end, -1));
        }

        // For [start,end): exits (-1) BEFORE entries (+1).
        events.sort(
            Comparator.comparingLong(TimeEvent::time)
                .thenComparingInt(TimeEvent::delta)
        );

        int active = 0;
        int best = 0;
        for (TimeEvent event : events) {
            active = Math.addExact(active, event.delta());
            if (active < 0) {
                throw new AssertionError(
                    "negative active interval count"
                );
            }
            best = Math.max(best, active);
        }
        return best;
    }

    // Oracle for SMALL integer rectangles entirely inside [-5,10)^2.
    static long bruteUnionOnSmallGrid(List<Rectangle> rectangles) {
        long cells = 0L;
        for (int x = -5; x < 10; x++) {
            for (int y = -5; y < 10; y++) {
                for (Rectangle r : rectangles) {
                    if (r.x1() <= x && x < r.x2()
                            && r.y1() <= y && y < r.y2()) {
                        cells++;
                        break;
                    }
                }
            }
        }
        return cells;
    }

    static void verifyRectangleUnion() {
        Random random = new Random(2026L);
        int cases = 300;
        for (int t = 0; t < cases; t++) {
            int n = random.nextInt(9);
            List<Rectangle> rectangles = new ArrayList<>();
            for (int i = 0; i < n; i++) {
                long x1 = random.nextInt(9) - 4;
                long y1 = random.nextInt(9) - 4;
                long x2 = x1 + 1 + random.nextInt(5);
                long y2 = y1 + 1 + random.nextInt(5);
                rectangles.add(new Rectangle(x1, y1, x2, y2));
            }
            long fast = unionArea(rectangles);
            long slow = bruteUnionOnSmallGrid(rectangles);
            if (fast != slow) {
                throw new AssertionError(
                    "rectangle union mismatch at case " + t
                );
            }
        }
        System.out.println(
            "Rectangle grid oracle: PASS (" + cases + " cases)"
        );
    }

    static void verifyIntervals() {
        Random random = new Random(427L);
        int cases = 200;

        for (int t = 0; t < cases; t++) {
            int n = random.nextInt(9);
            long[][] intervals = new long[n][2];
            for (int i = 0; i < n; i++) {
                long start = random.nextInt(9) - 4;
                long end = start + random.nextInt(8);
                intervals[i][0] = start;
                intervals[i][1] = end;
            }

            int brute = 0;
            for (int x = -5; x < 20; x++) {
                int covered = 0;
                for (long[] interval : intervals) {
                    if (interval[0] <= x && x < interval[1]) {
                        covered++;
                    }
                }
                brute = Math.max(brute, covered);
            }

            if (maxConcurrent(intervals) != brute) {
                throw new AssertionError(
                    "active interval mismatch at case " + t
                );
            }
        }
        System.out.println(
            "Interval oracle: PASS (" + cases + " cases)"
        );
    }

    static void show(String label, List<Rectangle> rectangles) {
        System.out.println(label + ": " + unionArea(rectangles));
    }

    public static void main(String[] args) {
        Rectangle a = new Rectangle(1, 1, 4, 4);
        Rectangle b = new Rectangle(3, 2, 6, 5);
        Rectangle c = new Rectangle(2, 4, 5, 6);

        show("Two overlapping", List.of(a, b));
        show("Three overlapping", List.of(a, b, c));
        show("Touching edges", List.of(
            new Rectangle(0, 0, 2, 2),
            new Rectangle(2, 0, 4, 2)
        ));
        show("Nested rectangles", List.of(
            new Rectangle(0, 0, 5, 5),
            new Rectangle(1, 1, 4, 4)
        ));
        show("Duplicate rectangles", List.of(
            new Rectangle(0, 0, 3, 3),
            new Rectangle(0, 0, 3, 3)
        ));
        show("Separated rectangles", List.of(
            new Rectangle(0, 0, 2, 2),
            new Rectangle(3, 1, 5, 3)
        ));
        show("No rectangles", List.of());
        show("Large coordinates", List.of(
            new Rectangle(
                1_000_000_000_000L, 2_000_000_000_000L,
                1_000_000_000_003L, 2_000_000_000_005L
            )
        ));

        System.out.println("Maximum half-open overlaps: "
            + maxConcurrent(new long[][] {
                {1, 4}, {2, 5}, {4, 6}
            }));
        System.out.println("Touching intervals: "
            + maxConcurrent(new long[][] {
                {1, 3}, {3, 5}
            }));
        System.out.println("Empty interval ignored: "
            + maxConcurrent(new long[][] {
                {2, 2}
            }));

        verifyRectangleUnion();
        verifyIntervals();

        try {
            new Rectangle(1, 1, 1, 4);
        } catch (IllegalArgumentException e) {
            System.out.println(
                "Invalid rectangle rejected: " + e.getMessage()
            );
        }

        try {
            maxConcurrent(new long[][] {{4, 3}});
        } catch (IllegalArgumentException e) {
            System.out.println(
                "Invalid interval rejected: " + e.getMessage()
            );
        }
    }
}
~~~

Save the file literally as **SweepLineGeometryDemo.java** and use JDK 17 or higher:

~~~bash
javac -encoding UTF-8 SweepLineGeometryDemo.java
java SweepLineGeometryDemo
~~~

**Exact stdout of the program:**

~~~text
Two overlapping: 16
Three overlapping: 20
Touching edges: 8
Nested rectangles: 25
Duplicate rectangles: 9
Separated rectangles: 8
No rectangles: 0
Large coordinates: 15
Maximum half-open overlaps: 2
Touching intervals: 1
Empty interval ignored: 0
Rectangle grid oracle: PASS (300 cases)
Interval oracle: PASS (200 cases)
Invalid rectangle rejected: rectangle must satisfy x1 < x2 and y1 < y2
Invalid interval rejected: interval start must be <= end
~~~

### Understanding the Key Lines

**`Rectangle`:** uses a Java record whose compact constructor validates \(x_1<x_2,y_1<y_2\). Zero-area shapes are rejected rather than silently ignored; if a problem permits degenerate shapes, update the contract.

**`Event`:** each rectangle creates two events with the exact same y-interval; ENTER=+1 and EXIT=−1. Updating the exact same range keeps segment tree coverage counters balanced.

**Y compression:** collects all y-endpoints, sorts, and deduplicates. `lowerBound` returns the endpoint's compressed index. The segment tree is built over the **m−1 segments between adjacent endpoints**, not over the m endpoints themselves.

**Segment tree:** if `coverCount[node]>0`, covered length is `ys[hi]-ys[lo]`; if `coverCount=0`, sum the covered lengths of its two children. An uncovered leaf has length 0.

**`unionArea`:** computes `width * tree.coveredLength()` before applying the event group at x, then applies all events at x. This prevents post-event state from affecting the preceding strip.

**Coincident-x ordering:** the comparator puts `ENTER(+1)` before `EXIT(-1)` for determinism, yet the area result is invariant under internal same-x ordering since all events at x are applied before advancing to the next strip.

**`maxConcurrent`:** the companion problem has different semantics. Measuring overlap of `[start,end)` intervals requires `END(-1)` before `START(+1)` on ties; otherwise abutting intervals would be miscounted as overlapping.

**`Math.*Exact`:** subtracting coordinates, multiplying width by covered length, and summing area can overflow `long` on extreme coordinates. The code **throws `ArithmeticException`** instead of silently returning negative or wrapped-around results. If a problem needs areas beyond `long`, switch to `BigInteger` and matching arithmetic structures.

**Grid oracle:** tests small integer rectangles contained inside \([-5,10)\times[-5,10)\), where each unit cell contributes 1 unit of area if covered. For floating-point coordinates or slanted edges, this oracle does not directly apply.

## 13. Correctness Proof of the Union-Area Sweep

To prove correctness, we establish two invariants:

### Invariant A — Tree State After an x-Group

After processing all events at coordinate x, a rectangle is active in the tree if and only if:

\[
x_1\le x<x_2.
\]

Because each rectangle is added at left edge x1 and removed at right edge x2, after processing the event group at x, the active rectangles are precisely those covering **the strip immediately to the right of x**.

The segment tree stores the exact union length of active y-intervals: positive `coverCount` at a node means its entire y-range is covered; when no rectangle spans the whole node, the union length is the sum of its two disjoint children.

### Invariant B — Accumulated Area Before an Event Group

Immediately before processing events at x, `previousX` is the x-coordinate of the previous event group. No events exist in the open interval between them, so the active set and y-union length are **constant across strip [previousX,x)**.

The exact area of that strip is:

\[
(x-previousX)\cdot coveredLength.
\]

The algorithm adds this exact value once, then applies all events at x. Induction over event groups shows that after the final group, the accumulated sum equals the **union area of all rectangles**.

### Why Are Overlapping Regions Not Double-Counted?

At each x, the segment tree returns the **union length** along y, not the sum of individual interval lengths. If three rectangles cover the same y-interval, `coveredLength` still counts each unit of length only once. Across disjoint x-strips, total strip area never double-counts any region in the plane.

### Do Edge-Touching Shapes Cause Issues?

If two rectangles touch only along an x or y edge, their intersection has area 0. Half-open intervals and coincident-x batching produce the exact right result without adding spurious boundary area.

## 14. Complexity

Let n be the number of rectangles and m be the number of distinct y-coordinates; m≤2n.

**Building events:** 2n events, O(n) time and space.

**Sorting events by x:** O(n log n).

**Sorting and deduplicating y-coordinates:** O(n log n) time, O(n) space.

**Segment tree updates:** each rectangle triggers two events; each range update on the compressed axis touches O(log m) nodes amortized under standard segment-tree decomposition; total O(n log n).

**Querying union length:** reading the root takes O(1) per event group.

Therefore:

\[
\boxed{\text{Time }O(n\log n),\qquad \text{Space }O(n).}
\]

If **enumerating the actual union y-intervals** were required instead of just total length, output size could be larger and require extra queries/structures. This bound holds specifically for **union area** using total covered length, and does not imply every plane-sweep problem is O(n log n).

### Comparison with Inclusion–Exclusion Over Pairs

For n rectangles, summing individual areas and subtracting pairwise intersections is **insufficient** with more than two shapes: triple, quadruple, and higher-order intersections require inclusion–exclusion across exponentially many subsets.

A segment tree tracks the union length **directly**, handling arbitrary overlap depths automatically without enumerating multi-way intersections.

## 15. Sweeping to Count Maximum Concurrent Intervals

The geometric idea reduces cleanly to **1D** to practice event management:

Given half-open intervals \([s_i,e_i)\), find the **maximum number of simultaneously active intervals** at any point in time.

Create two events per interval:

~~~text
(start, +1)
(end,   -1)
~~~

If start=end, the half-open interval is empty and active nowhere; skip it.

Sort:

1. Ascending by `time`.
2. On ties, **`delta=-1` before `delta=+1`**.

Sweep, update `active+=delta`, and track `maxActive`.

### Touching Boundary Example

~~~text
A=[1,4)
B=[2,5)
C=[4,6)

time:   1 2 3 4 5 6
A:      [=====)
B:        [=====)
C:            [===)
~~~

At t=4, A has ended, C starts, and B remains active. The active count stays 2 rather than 3.

Result:

\[
\boxed{maxActive=2}.
\]

For \([1,3)\) and \([3,5)\), maxActive=1 because the intervals only **touch** at the boundary without overlapping under half-open semantics.

This is an example where a **simple counter** suffices as active status; no segment tree is needed unlike 2D rectangle union area.

### What If the Time Intervals Achieving Maximum Are Also Needed?

You can record spans between adjacent event timestamps after processing each coincident-time batch. Measure `active` **over each interval [time_i,time_{i+1})**, rather than mistaking transient mid-batch counts for positive-duration intervals.

## 16. Other Geometric Problems Using Plane Sweep

### A. Offline Rectangle Point-Counting Sweep

Given many points (x,y) and queries counting points in \([x_1,x_2]\times[y_1,y_2]\) under a chosen boundary policy:

Sort points by x and maintain a **Fenwick tree** or segment tree over compressed y:

- When the sweep line reaches a point, add 1 at its y.
- Split each rectangle query into the difference of two **prefix queries along x**.
- Answer each prefix query by summing a y-range in the tree.

Time is typically O((n+q)log(n+q)) after sorting/compression for n points and q queries. Carefully design tie-breaking between **INSERT POINT** and **QUERY** at the same x to include or exclude boundaries properly. For instance, to count points with x≤X, **insert points at X before** answering the prefix query at X.

### B. Segment Intersection Detection

For arbitrary line segments, a vertical sweep line typically maintains active segments ordered by **current y-coordinate at the sweep line's x**. In **Bentley–Ottmann**-style algorithms, the event queue stores:

- Left endpoints.
- Right endpoints.
- **Intersections** discovered during the sweep.

Adjacent segments in the sweep-line order are tested for upcoming intersections. Under general-position assumptions, output-sensitive complexity is \(\mathcal O((n+k)\log n)\), where k is the number of reported intersections.

**Warning when using Java `TreeSet`:** if a comparator orders two segments by their y-value at a mutable `currentX` variable and the comparator **changes order as `currentX` advances**, balanced-tree invariants break. Never mutate `currentX` and expect `TreeSet` to magically reorder itself. Event handling and segment swaps at intersections must update tree ordering cleanly.

Vertical segments, shared endpoints, multi-segment coincidences, and collinear overlaps also need explicit handling; simple "adjacent neighbors" logic assumes general position.

### C. Closest Pair of Points

Sort points by x and maintain points close enough to the sweep line ordered by y. Given current best distance d, expire points too far behind in x and check candidates in strip \([x-d,x]\) within the relevant y-window. Geometric packing bounds limit how many candidates are checked at each step when managed properly.

Here active status is the set of points inside the **candidate strip**, not all previously seen points.

### D. 1D Interval Union and Covered Length

Computing the covered length of 1D intervals is simpler by sorting endpoints or sorting and merging overlapping intervals directly. A segment tree becomes essential when **dynamically adding/removing intervals** in 2D sweeps or querying covered length after every event.

Avoid overengineering with complex structures when a counter or merged interval suffices.

## 17. Arithmetic Issues: Long Overflow and Geometric Exactness

Sweep algorithms easily fail from **rounding or overflow**, even when sorting and event ordering are completely right.

### A. Large Coordinates and Differences

For `long x1,x2`, `x2-x1` can overflow when the endpoints sit near opposite limits of `long`. In Java, regular `long` addition/subtraction **wraps around** silently.

The code uses:

~~~java
long width = Math.subtractExact(x2, x1);
~~~

If the difference cannot fit in `long`, the program throws `ArithmeticException` rather than returning a meaningless negative value.

### B. Product Width × Covered Height

Even when coordinate differences fit in `long`, their product (area) can overflow `long`:

~~~java
long stripArea = Math.multiplyExact(width, coveredY);
area = Math.addExact(area, stripArea);
~~~

If a problem permits areas larger than `Long.MAX_VALUE`, switch to `BigInteger` or another suitable type. Never silently cast to `double` when **exact integer** area is required.

### C. Comparing Events

Avoid comparators like:

~~~java
(a, b) -> (int) (a.x() - b.x())
~~~

because `long` subtraction can overflow and narrowing to `int` corrupts order. Use:

~~~java
Comparator.comparingLong(Event::x)
~~~

Likewise, never write `(int)(a.x-b.x)` when sorting points.

### D. Cross Product and Intersections

In segment intersection sweeps, orientation uses the cross product:

\[
cross(B-A,C-A)
=(B_x-A_x)(C_y-A_y)-(B_y-A_y)(C_x-A_x).
\]

For large coordinates, subtractions and multiplications in cross products can overflow `long`. When exact geometric decisions are required, use **BigInteger**, multi-precision arithmetic, or robust predicates rather than unchecked `long`/`double`.

### E. Precision with Floating-Point Coordinates

The union-area demo uses **`long` integer coordinates**. With `double` coordinates, consider:

- Should nearly identical values be treated as the same coordinate?
- Sorting and deduplication must align with any coordinate-merging policy.
- Comparators must define a **consistent total order**.
- Area summation accumulates floating-point rounding error.
- Never use an arbitrary epsilon inside a comparator, as "approximately equal" is **not transitive**, breaking sorting and balanced trees.

When decimal inputs have fixed precision, **scaling to integers by the smallest unit** works well if values fit the range.

## 18. Common Mistakes

1. **Missing events that alter state**, leaving geometric transitions unhandled.
2. **Sorting events by coordinate while skipping tie-breaking rules**, failing on abutting boundaries.
3. **Putting START before END for half-open intervals and reading max mid-batch**, counting phantom overlaps.
4. **Putting END before START for closed intervals when counting coverage at a point**, undercounting shared endpoints.
5. **Adding strip area after applying events at current x**, using the wrong time slice's state.
6. **Adding area between coincident-x events**, even though strip width is 0.
7. **Summing individual y-lengths instead of y-union length**, double-counting overlaps.
8. **Omitting y-coordinate compression**, allocating arrays indexed by huge coordinate values.
9. **Compressing y-coordinates and treating every elementary slot as length 1**, breaking uneven coordinate gaps.
10. **Forgetting to deduplicate y-endpoints**, creating zero-length slots or ambiguous trees.
11. **Building the segment tree on m endpoints instead of m−1 intervals between them**, shifting update ranges.
12. **Updating `[from,to]` instead of `[from,to)`** in compressed space, over-covering the slot above y2.
13. **Confusing `coverCount` with `coveredLength`**, especially when multiple shapes overlap.
14. **Computing `coveredLength = coverCount × length`**, double-counting regions.
15. **Failing to sum children when parent's `coverCount` returns to 0**, dropping coverage from remaining rectangles.
16. **Passing mismatched y bounds between ENTER and EXIT events**, leaving phantom coverage behind after exit.
17. **Not batching coincident-x events**, letting transient intermediate states leak into strip area.
18. **Not rejecting or isolating degenerate zero-width/height shapes**, causing empty updates or unexpected zero widths.
19. **Using `int` for large coordinates or areas**, overflowing quickly on differences/products.
20. **Using `long` without checking subtraction/multiplication/addition overflow**, returning silent wrap-around bugs.
21. **Writing comparators with subtraction**, corrupting sort order on large numbers.
22. **Mutating `currentX` used by a `TreeSet` comparator mid-sweep**, corrupting tree invariants.
23. **Confusing union area with union perimeter**, trying to derive perimeter solely from `coveredLength` without extra tracking.
24. **Confusing reporting all k intersections with detecting whether any intersection exists**, forgetting reporting k intersections costs at least O(k).
25. **Skipping vertical segments or multi-segment coincident intersections** in segment sweep algorithms.
26. **Misordering query vs. insert events at equal x in boundary queries**, causing off-by-one boundary errors.
27. **Testing only disjoint rectangles**, missing y-union overlap bugs.
28. **Testing only overlapping rectangles**, missing edge-touching, nested, duplicate, and empty cases.
29. **Checking results against pairwise-only inclusion–exclusion**, failing whenever three or more shapes intersect.
30. **Not cross-checking against a small-grid oracle**, making segment-tree update bugs hard to spot.
31. **Assuming every plane sweep is O(n log n)** without accounting for intersection/query counts or active-status maintenance.
32. **Failing to guard `width*coveredLength` against integer overflow**, breaking reliable output even with sound logic.

## 19. Verification via Independent Oracle

Ideally, verify **the exact set of covered cells** on a small integer domain without events or segment trees in the oracle.

For integer-coordinate rectangles inside \([-5,10)\times[-5,10)\), each unit cell:

\[
[x,x+1)\times[y,y+1)
\]

has area 1. A cell is covered if there exists at least one rectangle R such that:

\[
R.x_1\le x<R.x_2,\qquad R.y_1\le y<R.y_2.
\]

Simple oracle:

~~~text
area = 0

for x = -5 .. 9:
    for y = -5 .. 9:
        if any rectangle covers cell (x,y):
            area++

return area
~~~

This oracle uses no coordinate compression, no events, and no segment tree. Because it has a **completely different mechanism from the main algorithm**, it exposes bugs even when the sweep passes a few hand-picked examples.

### Properties to Verify

- No rectangles ⇒ area 0.
- One rectangle ⇒ area `(x2−x1)(y2−y1)` if it fits the integer type.
- Two disjoint rectangles ⇒ sum of areas.
- Two identical rectangles ⇒ area of one rectangle.
- One rectangle nested inside another ⇒ area of the outer rectangle.
- Two edge-touching rectangles ⇒ sum of areas, zero overlap.
- Permuting input order **does not change** area.
- Adding a new rectangle never **decreases** union area.
- Translating all rectangles by the same vector preserves area.
- If only one x-strip exists between two events, strip area equals width × y-union length.
- Large coordinates with small widths/heights work provided differences/areas do not overflow.
- Varying internal tie-break order at equal x while still applying the full batch preserves area.
- For half-open interval concurrency, \([1,3)\) and \([3,5)\) **must not** return maxConcurrent=2.

### Reference Test Suite

| Rectangles | Union area |
|---|---:|
| [1,4)×[1,4) and [3,6)×[2,5) | 16 |
| Above two plus [2,5)×[4,6) | 20 |
| [0,2)×[0,2) and [2,4)×[0,2) | 8 |
| [0,5)×[0,5) containing [1,4)×[1,4) | 25 |
| Two identical [0,3)×[0,3) | 9 |
| Two disjoint rectangles of area 4 each | 8 |
| No rectangles | 0 |
| One rectangle near 10^12, width 3, height 5 | 15 |

The Java program runs 300 random small rectangle cases against the grid oracle, and 200 random interval sets for `maxConcurrent` against direct integer point sampling.

Do not run the grid oracle on huge coordinates: it is a **QA tool for small inputs**, not a replacement for plane sweep.

## 20. Practice Exercises

**Exercise 1 — Model.** In plane sweep, what is the active status?

*Answer:* The state of objects currently intersecting/affecting the sweep line, updated as events are processed.

**Exercise 2 — Events.** What events does rectangle \([x_1,x_2)\times[y_1,y_2)\) generate?

*Answer:* ENTER at x1 and EXIT at x2, sharing y-interval [y1,y2), with deltas +1 and −1 respectively.

**Exercise 3 — Coincident-x events.** When computing area, why apply the entire batch of events at x before advancing?

*Answer:* Coincident-x events span zero width; the active state needs to reflect the next positive-width strip.

**Exercise 4 — Strip area.** If width=3 and y-union length is 7, what is the strip area?

*Answer:* **21**.

**Exercise 5 — Union.** What is the union area of A=[1,4)×[1,4) and B=[3,6)×[2,5)?

*Answer:* **16**.

**Exercise 6 — Why not sum individual y-lengths?**

*Answer:* Active y-intervals can overlap; only their **union** counts once toward area.

**Exercise 7 — Y compression.** With Y=[1,2,4,5,6], how many elementary segments exist?

*Answer:* **4**, namely [1,2),[2,4),[4,5),[5,6).

**Exercise 8 — Update range.** Which index range in Y above corresponds to y=[2,5)?

*Answer:* **[1,3)**.

**Exercise 9 — Cover count.** If `coverCount[node]=2`, is the node's covered length twice its length or once its length?

*Answer:* **Once the node's length**, because we measure union, not coverage multiplicity.

**Exercise 10 — Cover count returns to 0.** For an internal node with count=0, how is `coveredLength` computed?

*Answer:* **Left child's `coveredLength` + right child's `coveredLength`**.

**Exercise 11 — Area timing.** Why accumulate strip area before processing events at x?

*Answer:* Current active status describes the strip from `previousX` up to just before x, not after x.

**Exercise 12 — Half-open intervals.** At t=3, are [1,3) and [3,5) simultaneously active?

*Answer:* **No**.

**Exercise 13 — Tie-break.** For intervals [start,end), which event comes first at the same time when measuring max after each event?

*Answer:* **END (−1)** before **START (+1)**.

**Exercise 14 — Closed intervals.** Do closed intervals [1,3] and [3,5] share a point?

*Answer:* **Yes**, at t=3; when counting coverage at points, both START and END must be treated as active at t.

**Exercise 15 — Space.** For n rectangles, what is the maximum number of events and distinct y-endpoints?

*Answer:* **2n events** and **2n distinct y-endpoints**.

**Exercise 16 — Complexity.** What are the time and space complexities of rectangle union sweep with y-compression and a segment tree?

*Answer:* **O(n log n)** time, **O(n)** space.

**Exercise 17 — Touching shapes.** Does sharing an edge without interior overlap make union area smaller than the sum of individual areas?

*Answer:* **No**, the boundary intersection has area 0.

**Exercise 18 — Duplicate shapes.** Two identical rectangles of area 9 each. What is the union area?

*Answer:* **9**, not 18.

**Exercise 19 — Large coordinates.** Why does coordinate compression use `ys[hi]-ys[lo]` instead of `hi−lo`?

*Answer:* Compressed slots span intervals of **different true lengths**.

**Exercise 20 — Overflow.** Why can `long area=width*height` fail on large coordinates?

*Answer:* `long` multiplication can overflow; use `Math.multiplyExact` to detect it or `BigInteger` if larger values are required.

**Exercise 21 — Query events.** When counting points with x≤X, should a point at x=X be inserted before or after answering the prefix query at X?

*Answer:* **Before**, to include points on the right boundary under `≤`.

**Exercise 22 — TreeSet.** Why can a comparator depending on `currentX` break a `TreeSet`?

*Answer:* When `currentX` changes, element ordering changes without the tree re-sorting existing nodes.

**Exercise 23 — Output-sensitive runtime.** Why must an algorithm reporting k intersections take at least O(k) time?

*Answer:* It must output k items, even if only n segments were given.

**Exercise 24 — QA.** What is a simple oracle for verifying union area on small integer coordinates?

*Answer:* Loop over every unit cell in the small domain and count cells covered by **at least one rectangle**.

**Summary:** Plane sweep transforms a geometric problem into an **ordered sequence of events** and an **active status** updated as the sweep line crosses each event. Sound design requires locking down the sweep axis, event types, **coincident-coordinate tie-breaking**, state invariants, and update/query costs. For rectangle union area, each rectangle generates **ENTER/EXIT along x**, y-endpoints undergo **coordinate compression**, a segment tree maintains **y-union length**, and each strip adds **\((x_{next}-x_{current})\times coveredY\)**. This runs in **O(n log n)** time and **O(n)** space while handling duplicates, nested shapes, and touching edges. In Java, avoid half-open boundary errors, double-counting overlaps, wrong-time state reads, unstable comparators, and **`long` overflow**. These same principles carry over to point queries, segment intersections, interval scheduling, and other sweep algorithms.
