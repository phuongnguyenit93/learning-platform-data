# Event Sweep Combined with Coordinate Compression and Query Structures

In many algorithmic problems, inputs contain **hundreds of thousands of points, segments, intervals, or events**, accompanied by numerous questions: how many points lie before a threshold, how many points fall inside a rectangle, how many objects are active at time `t`, or what is the total weight in a coordinate region. Checking every element per query typically takes O(nq) and is too slow.

A very powerful design pattern is **event sweep (sweep line)** combined with **coordinate compression** and a **query structure (Fenwick Tree or Segment Tree)**. We turn a multidimensional or multi-time problem into an ordered sequence of events; while sweeping, we maintain currently "active" objects in a data structure and answer queries right at their required point.

This lesson, **"Event Sweep Combined with Coordinate Compression and Query Structures"**, belongs to **Queries and Offline** in Computer Science Algorithms. It progresses from the offline nature, defining events and tie-breaking rules at equal coordinates, compressing the query axis, updating and querying prefix sums with Fenwick, to a 2D dominance counting example (`x≤X` and `y≤Y`), and then extends to counting points inside **closed rectangles** via four inclusion–exclusion events. The Java 17+ example handles negative coordinates, duplicates, `Long.MIN_VALUE`/`Long.MAX_VALUE`, and empty queries, backed by independent verification across 7,381 exhaustive point streams, 1,500 seeded datasets, and a 20,000-point stress test.

## 1. Context: queries and offline processing

Suppose we know the point set and list of q queries up front. **Offline** means we may reorder processing to accelerate computation, as long as results return in **original query order**. Unlike online queries, users do not require an immediate answer before submitting the next question.

Point example:

~~~text
(-2,5), (0,-1), (0,5), (0,5), (3,2), (3,9)
~~~

Ask how many points satisfy `x≤0` and `y≤5`. We get **4**, consisting of `(-2,5)`, `(0,-1)`, and **both copies** of `(0,5)`. With 100,000 points and 100,000 queries, scanning all points per query performs roughly `10^10` checks.

Because queries are known up front, we can sort points and queries by `x` and advance monotonically left to right **without revisiting older points**. At each query `x=X`, exactly those points satisfying the `x` condition have already been inserted into a structure indexed by `y`.

## 2. Three components and their individual roles

A sweep + compression + query-structure solution typically has three parts:

1. **Event sweep:** pick a time/coordinate axis to sort all events—for instance, ascending `x`.
2. **Coordinate compression:** map huge, negative, or sparse `y` coordinates into order-preserving indices `1..m`.
3. **Query structure:** supports point updates upon encountering a point and prefix/range sum/count queries over compressed indices.

~~~text
x coordinate: decides which points are currently active.
y coordinate: decides which active points meet the second condition.
Fenwick: holds counts of active points at each compressed y.
Query: reads count of points with y <= Y in the current active set.
~~~

**Separating the two dimensions** is crucial: event ordering resolves one inequality (`x`); Fenwick resolves the second inequality (`y`). That avoids allocating a 2D grid across the full coordinate space.

## 3. Sample problem: 2D dominance counting

Given n points `P_i=(x_i,y_i)`. Each query `Q=(X,Y)` asks for:

~~~text
answer(X,Y)
 = count of indices i such that:
       x_i <= X
   and y_i <= Y.
~~~

This is **2D dominance counting**. The `<=` sign means **boundaries are inclusive**. If multiple elements share identical coordinates, every element in the input still contributes once to the count; do not deduplicate points with a `Set` when counting input points.

The problem can switch counts to weighted sums `w_i` simply by changing the Fenwick update from `+1` to `+w_i` and picking a wide enough numeric type. Here, the Java program performs **unweighted point counting** to explain mechanisms and proofs clearly.

## 4. Direct O(nq) solution

The simplest method:

~~~text
for each query (X,Y):
    count = 0
    for each point (x,y):
        if x<=X and y<=Y:
            count++
    answer[query.id] = count
~~~

With n points and q queries, time is O(nq) and extra memory is O(q). Easy to read and great when `n,q` are small, making it an **independent oracle** for testing the optimized solution.

The sweep's goal is not to alter the meaning of `answer`, but to **share work across queries**. As `X` increases from one query to the next, earlier points need not be removed: points satisfying `x≤X` still satisfy any larger `X`.

## 5. Designing two event types

From each point `(x_i,y_i)`, emit an event:

~~~text
POINT at x=x_i:
    Fenwick.add(compressed(y_i), +1).
~~~

From each query `(X,Y,id)`, emit an event:

~~~text
QUERY at x=X:
    answer[id] = Fenwick.prefixCount(y <= Y).
~~~

Sort all events by ascending `x`. After processing points with `x≤X`, the Fenwick tree holds the exact subset meeting the `x` condition. Querying `y≤Y` simply reads a **prefix sum**.

For strict `x<X` queries or closed rectangles, care is needed when a point's `x` equals a query's `x`. The code generalizes this via three distinct **phases** rather than subtracting 1 from `x`.

## 6. Tie-breaking order when `x` values match

One of the most frequent sweep-line bugs is sorting by `x` **without defining the order among events sharing the same `x`**.

The Java code uses phases:

~~~text
phase 0: QUERY with condition x < X.
phase 1: POINT at x = X.
phase 2: QUERY with condition x <= X.
~~~

Sorting by `(x ascending, phase ascending)` means:

~~~text
At exact coordinate X:
    queries with x<X run first,
    then all POINTs at X are inserted,
    finally queries with x<=X run last.
~~~

Thus when an inclusive `x≤X` query runs, **every point on boundary `x=X` has already been added**. When an exclusive `x<X` query runs, **no point at `x=X` has been added yet**.

Sorting only by `x` and leaving equal-`x` order arbitrary makes results depend on sort order and fail right on boundary cases.

## 7. Tie-breaking example with multiple points at identical `x`

Consider three points:

~~~text
(0,5), (0,5), (0,-1).
~~~

Query `x≤0, y≤5` has answer **3**. With `phase 2`, the query event runs after all three `POINT`s at `x=0`, so Fenwick has added all three.

Query `x<0, y≤5` has answer **0**, because `phase 0` runs before `POINT`s at `x=0`. A query `x≤0, y<5` has answer **1**, containing only `(0,-1)`; that third case is governed by the **`lowerBound` rule on `y`**.

Phases handle `<`/`≤` along the sweep axis; binary search during coordinate compression handles `<`/`≤` along the data-structure axis.

## 8. Why is coordinate compression of `y` necessary?

`y` coordinates can be `-10^12`, `0`, `+10^12`, or `Long.MAX_VALUE`. If Fenwick required an array indexed directly up to `y`, it couldn't be allocated; negative coordinates cannot index arrays directly either.

Collect the `y` values that need **updating** (here, only point `y`s), sort ascending, and deduplicate:

~~~text
Point y: [5, -1, 5, 5, 2, 9].

Sorted unique:
[-1, 2, 5, 9].

Fenwick 1-based index:
-1 -> 1
 2 -> 2
 5 -> 3
 9 -> 4
~~~

Compression preserves **order and equality**, not arithmetic spacing between coordinates. For counts and ordered prefix sums, that is all we need.

## 9. When query `y` does not appear in the data

Not every threshold `Y` equals a point coordinate. Given compressed `y`s `[-1,2,5,9]`, querying `y≤4` must include `-1` and `2`, even though **4 is not in the array**.

Define:

~~~text
lowerBound(sorted,Y)
 = count of distinct coordinates < Y.

upperBound(sorted,Y)
 = count of distinct coordinates <= Y.
~~~

For `y<Y`, call `Fenwick.prefix(lowerBound(Y))`. For `y≤Y`, call `Fenwick.prefix(upperBound(Y))`.

These functions return counts of **distinct coordinates** before/up to the threshold, matching the prefix length in the compressed array. Fenwick stores counts of **actual points** at each index, so the prefix sum naturally includes multiplicities of duplicate `y` points.

We do not need to insert query `Y`s into the compressed array if updates only occur at point `y`s; binary searching the update `y` array suffices to find the prefix length.

## 10. Fenwick Tree (Binary Indexed Tree)

Fenwick maintains a frequency array `freq[1..m]` with two operations:

~~~text
add(i, delta):
    freq[i] += delta.

prefix(k):
    returns sum(freq[1..k]).
    prefix(0)=0.
~~~

Fenwick organizes block sums by lowest set bit `i & -i`:

~~~java
for (int i=oneBased; i<tree.length; i+=i&-i) {
    tree[i]+=delta;
}

for (int i=k; i>0; i-=i&-i) {
    result+=tree[i];
}
~~~

Each operation takes O(log m) time and O(m) memory. `oneBased` must be at least 1: calling `add(0,...)` stalls the loop because `0 & -0 = 0`. When `m=0`, no points can be added, yet `prefix(0)` remains valid and returns 0.

In Java, each Fenwick entry is `long`, preventing `int` overflow when `n` or total weights are large; when `n` is a `List` size (`int`), counts never exceed `n`, yet `long` leaves room for generalization.

## 11. Translating real `y` to Fenwick indices

When adding a point whose `y` is in the compressed array:

~~~text
index = lowerBound(ys, point.y) + 1.
Fenwick.add(index, 1).
~~~

For example, `point.y=5` in `[-1,2,5,9]` gives `lowerBound=2`, so 1-based index is 3. Two distinct points with `y=5` both call `add(3,+1)`, so `Fenwick.freq[3]` becomes 2 or more.

When querying `y≤5`:

~~~text
prefixLength = upperBound(ys, 5) = 3.
answer = Fenwick.prefix(3).
~~~

When querying `y<5`:

~~~text
prefixLength = lowerBound(ys, 5) = 2.
answer = Fenwick.prefix(2).
~~~

Never pass `lowerBound` directly as a 1-based update index, and never mechanically add `+1` to `prefixLength`: these are two different index roles.

## 12. Dominance algorithm pseudocode

~~~text
countDominance(points, queries):
    ys = sort(unique(all point.y)).
    fenwick = Fenwick(ys.length).

    events = []
    for p in points:
        add Event(p.x, phase=1, point=p).

    for (X,Y,id) in queries:
        add Event(X, phase=2, query=(Y,id)).

    sort events by (x asc, phase asc).
    ans[q] = 0.

    for event in events:
        if POINT:
            i=lowerBound(ys, event.y)+1.
            fenwick.add(i,+1).
        else:
            k=upperBound(ys, event.Y).
            ans[id]=fenwick.prefix(k).

    return ans in original query order.
~~~

Reordering queries does not change result ordering because each query carries its original **`id`**. The difference between offline and online lies in **internal processing order**, not output order.

## 13. Hand-trace on six sample points

Given `n=6`:

~~~text
P0=(-2,5)
P1=(0,-1)
P2=(0,5)
P3=(0,5)
P4=(3,2)
P5=(3,9)
~~~

Distinct `y` coordinates `[-1,2,5,9]`.

| After sweeping `x` | Active point set | Prefix `y≤5` |
| --- | --- | ---: |
| `x<-2` | Empty | 0 |
| `x=-2` after `POINT` | `(-2,5)` | 1 |
| `x=0` after `POINT` | adds `(0,-1),(0,5),(0,5)` | 4 |
| `x=3` after `POINT` | adds `(3,2),(3,9)` | 5 |

At `x=3`, all 6 points sit in Fenwick, yet query `y≤5` counts only 5 because `(3,9)` lies outside the prefix. Query `x≤0,y≤4` returns 1 because among points with `x≤0`, only `(0,-1)` has `y≤4`.

Results in order of sample queries:

~~~text
(X,Y)=(-3,100) -> 0.
(X,Y)=(-2,5)   -> 1.
(X,Y)=(0,5)    -> 4.
(X,Y)=(0,4)    -> 1.
(X,Y)=(3,5)    -> 5.
(X,Y)=(3,9)    -> 6.
(X,Y)=(0,-2)   -> 0.
~~~

## 14. Extension: counting points inside closed rectangles

Stronger problem: for each axis-aligned rectangle:

~~~text
[x1,x2] x [y1,y2]
where x1<=x2, y1<=y2.
~~~

Count points `(x,y)` satisfying:

~~~text
x1 <= x <= x2
and
y1 <= y <= y2.
~~~

A single `x≤X,y≤Y` dominance query cannot answer this directly, yet we can **add and subtract four prefixes**. This is 2D inclusion–exclusion.

Let `H(A,B)` = count of points with `x≤A` and `y≤B`. The familiar integer-coordinate formula is:

~~~text
rectangleCount =
    H(x2,y2)
  - H(x1-1,y2)
  - H(x2,y1-1)
  + H(x1-1,y1-1).
~~~

However, writing `x1-1`, `y1-1` can **underflow** if `x1` or `y1` is `Long.MIN_VALUE`. Furthermore, for real or non-discrete coordinates, "one unit before `x1`" makes no sense.

## 15. Avoid subtracting 1: use closed and open prefixes

Instead of `x1-1`, define four prefix types by boundary inequality:

~~~text
F(<= X, <= Y).
F(<  X, <= Y).
F(<= X, <  Y).
F(<  X, <  Y).
~~~

Then exactly:

~~~text
count([x1,x2] x [y1,y2]) =
    F(x<=x2, y<=y2)
  - F(x< x1, y<=y2)
  - F(x<=x2, y< y1)
  + F(x< x1, y< y1).
~~~

Use `phase=0` for `x<X` queries and `phase=2` for `x≤X`. Use `lowerBound` for `y<Y` and `upperBound` for `y≤Y`. Coordinates `X,Y` stay **untouched**, never computing `X−1` or `Y−1`.

This is a crucial transformation pattern: **replace boundary subtraction with inequality type**, preserving open/closed semantics while avoiding overflow at extreme bounds.

## 16. Four events per rectangle

For rectangle `r=(x1,y1,x2,y2)` and original `id`, emit:

| Coefficient | `x` bound | `y` bound | Meaning |
| ---: | --- | --- | --- |
| +1 | `x≤x2` | `y≤y2` | Prefix up/right |
| -1 | `x<x1` | `y≤y2` | Exclude left region |
| -1 | `x≤x2` | `y<y1` | Exclude bottom region |
| +1 | `x<x1` | `y<y1` | Restore doubly subtracted intersection |

Each probe carries `coefficient=+1/-1` and `answerIndex=id`. When sweeping past a probe, query the matching `y` prefix and **add `coefficient × value`** into `answer[id]`.

Because each rectangle generates four probes, event count is O(n+4q), still O(n+q) in Big-O notation. No separate passes for `x1`/`x2` or four sorts are needed; one single event list suffices.

## 17. Closed-boundary rectangle examples

Using the six points from Section 13:

~~~text
Rectangle A:
    x in [-2,0], y in [5,5].
    Contains (-2,5), (0,5), (0,5).
    count=3.

Rectangle B:
    x in [0,3], y in [-1,5].
    Contains (0,-1), (0,5), (0,5), (3,2).
    count=4.

Rectangle C:
    x in [0,0], y in [5,5].
    Contains two copies of (0,5).
    count=2.

Rectangle D:
    all long x/y.
    count=6.

Rectangle E:
    x in [1,2], y in [-100,100].
    count=0.
~~~

Points with `x=x1`, `x=x2`, `y=y1`, or `y=y2` must all be counted because the rectangle is **closed**. Mixing up a phase or `lowerBound`/`upperBound` typically shows up first on zero-width or zero-height rectangles.

## 18. Proof of sweep invariants

Events sort by `(x,phase)`, phase 0 before 1 before 2. While processing an event at `x=X`:

- **At `phase 0`:** no point with `x=X` has been added yet, while all points with `x<X` have been added. Fenwick represents the exact set for open prefix `x<X`.
- **At `phase 1`:** each point with `x=X` is added once at its `y` index.
- **At `phase 2`:** all points with `x≤X` have been added, and no point with `x>X` has been added. Fenwick represents the exact set for closed prefix `x≤X`.

Induction over event order: initially Fenwick is empty and no points lie to the left. Only `POINT` events mutate Fenwick; queries never mutate state. Every `POINT` runs once after all smaller-`x` events and before all larger-`x` events, so both invariants hold at each phase.

Then `Fenwick.prefix(k)` sums exactly those active points whose `y` belongs to the first `k` compressed coordinates. By definition of `lowerBound`/`upperBound`, `k` is the exact count of `y` indices satisfying the chosen inequality. Hence every probe returns the exact **2D prefix**.

## 19. Proof of rectangle inclusion–exclusion

Take any point `p`. In the four-prefix expression:

~~~text
I[x<=x2 & y<=y2]
- I[x<x1  & y<=y2]
- I[x<=x2 & y<y1]
+ I[x<x1  & y<y1].
~~~

where `I[condition]` is 1 if true, 0 if false. Factoring:

~~~text
(I[x<=x2] - I[x<x1])
*
(I[y<=y2] - I[y<y1]).
~~~

For `x1≤x2`, the first factor equals 1 **if and only if `x1≤x≤x2`**, and 0 otherwise. The second factor behaves analogously for `y1≤y≤y2`. Their product equals 1 precisely when the point lies in the closed rectangle.

Summing across all points (including duplicate coordinates) yields the exact count inside the rectangle. Because this proof uses **indicator functions**, it generalizes naturally from counts to **weighted sums** when addition/subtraction are valid.

## 20. Why is compressing only point `y`s sufficient?

Fenwick needs indices only for **updated positions**, i.e., `POINT` `y`s. Query thresholds `y1,y2,Y` only query how many updated `y` indices lie below a bound.

For example, `ys=[-1,2,5,9]` with query `y≤4` gives `upperBound(4)=2`; lacking `y=4` in the array causes no issue. Including query `y`s in compression would still work, yet creates unused Fenwick slots, using more memory without simplifying the algorithm.

Other problems **must** compress both event coordinates and query endpoints—for instance, when doing range updates over intervals or measuring covered length. What to compress must follow from actual **update** locations.

## 21. Which relations does coordinate compression preserve?

If `a<b` then `compressed(a)<compressed(b)`, and if `a=b` then `compressed(a)=compressed(b)`. These relations suffice for order-based queries, selecting prefixes, and threshold counting.

Compression **does not preserve distances**:

~~~text
Real coordinates: [10, 11, 1_000_000].
Compressed indices: [1, 2, 3].
~~~

The real distance from 11 to 1,000,000 is huge, whereas their index difference is 1. If a problem asks for **total covered segment length** or area of rectangle union, a Segment Tree must store true gaps between original coordinates rather than subtracting compressed indices.

That is why we distinguish **point counting** here from **geometric length/area sweeps**: both use sweeps and compression, yet store different information in tree nodes.

## 22. Solution complexity

Let n be the number of points, q the number of dominance or rectangle queries, and m the number of distinct point `y` coordinates (`m≤n`). Event counts:

~~~text
Dominance: n+q.
Rectangle: n+4q.
~~~

Steps:

1. Sort and deduplicate point `y`s: **O(n log(n+1))**.
2. Build events: O(n+q).
3. Sort events by `x`/phase: **O((n+q) log(n+q+1))**.
4. Each `POINT`: `lowerBound` O(log(m+1)) and `Fenwick.add` O(log(m+1)).
5. Each `QUERY` probe: `lower`/`upperBound` and `Fenwick.prefix` O(log(m+1)).
6. Write answers to original `id`: O(1) per probe.

Total time is concisely written **O((n+q) log(n+q+1))**; auxiliary memory is **O(n+q)** for `y`s, Fenwick, events, probes, and answers. When `m=0`, every query returns 0 without touching Fenwick.

For rectangles, the factor of 4 is constant, keeping O((n+q) log(n+q+1)). The O(nq) brute oracle is not part of the main algorithm and is used only on small tests.

## 23. Notes on arithmetic and coordinate comparison

Coordinates use `long`, allowing negatives and `Long.MIN_VALUE`/`Long.MAX_VALUE`. Never compare `x` via `(int)(a.x-b.x)` or `a.x-b.x`: `long` subtraction can overflow and break sort order. Use:

~~~java
Comparator.comparingLong(Event::x)
          .thenComparingInt(Event::phase)
~~~

and compare directly in binary search via `a[mid]<value` or `a[mid]<=value`. Never compute `x1-1`, `y1-1` in rectangles.

Counts use `long`. With point count `n` bounded by `List` `int` size, actual counts fit in `[0,n]`. If switching counts to weighted sums, analyze overflow risks separately in case weight sums exceed `long`.

## 24. When to choose Segment Tree over Fenwick?

**Fenwick** fits this problem well because each `POINT` only **adds 1 at a single position** and queries only need **prefix sums**. Both operations take O(log m) with short code and minimal memory overhead.

A **Segment Tree** is better when queries need:

- Min/max on an arbitrary `y` interval.
- Multiple statistics and complex merges.
- Range add or range assign via lazy propagation.
- Measuring covered `y`-length for rectangle union area.
- Finding k-th element by frequency in dynamic variants.

Do not reach for a Segment Tree merely because the problem is 2D: **one dimension was already swept**. Only the remaining dimension dictates structure requirements. For point-add + prefix-sum, Fenwick is usually the minimal choice.

## 25. Variants sharing the same pattern

Beyond dominance and rectangle counts, this pattern solves:

- **Counting intervals covering point `t`:** open-interval event, query at `t`, close-interval event; tie rules decide open/closed endpoints.
- **Inversion counting:** sweep left to right, compress `a_i`, Fenwick counts prior larger elements (or sweep backward to count smaller ones).
- **Pair counting with time and value conditions:** sort events by time, maintain value frequencies in Fenwick.
- **Weighted sum queries in rectangles:** add weights instead of `+1` and apply inclusion–exclusion.
- **Counting points with `x` in range and `y` in range:** exactly the four rectangle probes implemented here.
- **Offline threshold queries:** sort objects by size threshold, activate upon reaching threshold, and use Segment Tree/Fenwick for positional queries.

The shared template is: **pick a sweep order to turn one condition into active state; turn the remaining condition into queries on an incrementally maintained structure**.

## 26. When can't you use a straight offline sweep?

If queries arrive continuously and must be answered immediately without knowing future events, you cannot sort all queries and sweep once offline as shown here. Instead, use **online dynamic queries** or batching designs.

If points can be **deleted** or coordinates change after processing, an add-only Fenwick state no longer suffices; add deletion events with `-1`, or handle the time dimension with another method.

If there are millions of events, storing and sorting all events also takes substantial memory. External sorting or ordered streaming can help when inputs arrive pre-sorted, though tie rules must still be preserved.

For top-k under complex rules, minimum queries, or intersecting geometric segments, plain Fenwick counts aren't enough. Redesign node state and sweep invariants accordingly.

## 27. Java 17+: structure and API contract

The sample program uses `record` and Java 17+ standard library:

- `Point(x,y)`: an observation, including duplicate coordinates.
- `DominanceQuery(X,Y)`: asks count of points with `x≤X` and `y≤Y`.
- `Rectangle(x1,y1,x2,y2)`: closed boundaries; constructor rejects `x1>x2` or `y1>y2`.
- `Probe`: a 2D prefix query carrying `includeX/includeY` flags, `±1` coefficient, and answer id.
- `Event`: holds `x`, phase `0/1/2`, and `POINT`/`Probe` payload.
- `Fenwick`: `long` point-add and prefix-sum.
- `lowerBound`, `upperBound`: compute `y` prefix lengths for open/closed boundaries.
- `sweep`: single shared engine sorting events and returning results by original id.
- `dominance` and `rectangles`: emit probes per query type without duplicating sweep logic.
- `bruteDominance` and `bruteRectangles`: independent O(nq) oracles.
- `verify`: exhaustive, random, extreme `long`, stress test, and invalid-input checks.

**Contract:** input `List`s may be empty, never `null` or containing `null` elements. Zero-area rectangles are valid when `x1=x2` or `y1=y2`. Queries do not mutate inputs; the program allocates its own events and results.

## 28. Complete Java 17+ program

Save the code below verbatim as **`SweepCompressionFenwick.java`**. No external libraries are needed; `verify` is for testing, while `dominance` and `rectangles` are the actual offline algorithms.

~~~java
import java.util.*;

public final class SweepCompressionFenwick {
    private SweepCompressionFenwick() { }

    public record Point(long x, long y) { }
    public record DominanceQuery(long x, long y) { }
    public record Rectangle(long x1, long y1, long x2, long y2) {
        public Rectangle {
            if (x1 > x2 || y1 > y2) {
                throw new IllegalArgumentException("invalid inclusive rectangle");
            }
        }
    }

    private record Probe(long x, boolean includeX,
                         long y, boolean includeY,
                         int coefficient, int answerIndex) { }
    private record Event(long x, int phase, Point point, Probe probe) { }

    private static final class Fenwick {
        private final long[] tree;
        Fenwick(int size) { tree = new long[size + 1]; }
        void add(int oneBased, long delta) {
            if (oneBased <= 0 || oneBased >= tree.length) {
                throw new IllegalArgumentException("bad compressed index");
            }
            for (int i = oneBased; i < tree.length; i += i & -i) {
                tree[i] += delta;
            }
        }
        long prefix(int size) {
            if (size < 0 || size >= tree.length) {
                throw new IllegalArgumentException("bad prefix size");
            }
            long result = 0;
            for (int i = size; i > 0; i -= i & -i) {
                result += tree[i];
            }
            return result;
        }
    }

    private static int lowerBound(long[] a, long value) {
        int low = 0, high = a.length;
        while (low < high) {
            int mid = low + (high - low) / 2;
            if (a[mid] < value) low = mid + 1;
            else high = mid;
        }
        return low;
    }

    private static int upperBound(long[] a, long value) {
        int low = 0, high = a.length;
        while (low < high) {
            int mid = low + (high - low) / 2;
            if (a[mid] <= value) low = mid + 1;
            else high = mid;
        }
        return low;
    }

    private static void validatePoints(List<Point> points) {
        if (points == null || points.stream().anyMatch(Objects::isNull)) {
            throw new IllegalArgumentException("null points");
        }
    }

    private static long[] sweep(List<Point> points,
                                List<Probe> probes, int answersCount) {
        validatePoints(points);
        if (probes == null || answersCount < 0) {
            throw new IllegalArgumentException("invalid events");
        }

        long[] ys = points.stream()
                .mapToLong(Point::y)
                .sorted().distinct().toArray();
        Fenwick fenwick = new Fenwick(ys.length);
        ArrayList<Event> events = new ArrayList<>();
        for (Point point : points) {
            events.add(new Event(point.x(), 1, point, null));
        }
        for (Probe probe : probes) {
            if (probe == null || probe.answerIndex() < 0
                    || probe.answerIndex() >= answersCount
                    || (probe.coefficient() != -1
                        && probe.coefficient() != 1)) {
                throw new IllegalArgumentException("invalid probe");
            }
            events.add(new Event(probe.x(),
                    probe.includeX() ? 2 : 0, null, probe));
        }

        // At equal x: exclusive-prefix probes, then points,
        // then inclusive-prefix probes.
        events.sort(Comparator.comparingLong(Event::x)
                .thenComparingInt(Event::phase));
        long[] answers = new long[answersCount];
        for (Event event : events) {
            if (event.phase() == 1) {
                int index = lowerBound(ys, event.point().y()) + 1;
                fenwick.add(index, 1);
            } else {
                Probe probe = event.probe();
                int prefixLength = probe.includeY()
                        ? upperBound(ys, probe.y())
                        : lowerBound(ys, probe.y());
                long partial = fenwick.prefix(prefixLength);
                answers[probe.answerIndex()] +=
                        probe.coefficient() * partial;
            }
        }
        return answers;
    }

    public static long[] dominance(List<Point> points,
                                   List<DominanceQuery> queries) {
        validatePoints(points);
        if (queries == null || queries.stream().anyMatch(Objects::isNull)) {
            throw new IllegalArgumentException("null queries");
        }
        ArrayList<Probe> probes = new ArrayList<>();
        for (int i = 0; i < queries.size(); i++) {
            DominanceQuery query = queries.get(i);
            probes.add(new Probe(query.x(), true, query.y(), true, 1, i));
        }
        return sweep(points, probes, queries.size());
    }

    public static long[] rectangles(List<Point> points,
                                    List<Rectangle> rectangles) {
        validatePoints(points);
        if (rectangles == null || rectangles.stream().anyMatch(Objects::isNull)) {
            throw new IllegalArgumentException("null rectangles");
        }
        ArrayList<Probe> probes = new ArrayList<>();
        for (int i = 0; i < rectangles.size(); i++) {
            Rectangle r = rectangles.get(i);
            // Four terms, with no x1-1 or y1-1 overflow.
            probes.add(new Probe(r.x2(), true, r.y2(), true, 1, i));
            probes.add(new Probe(r.x1(), false, r.y2(), true, -1, i));
            probes.add(new Probe(r.x2(), true, r.y1(), false, -1, i));
            probes.add(new Probe(r.x1(), false, r.y1(), false, 1, i));
        }
        return sweep(points, probes, rectangles.size());
    }

    private static long[] bruteDominance(List<Point> points,
                                         List<DominanceQuery> queries) {
        long[] answers = new long[queries.size()];
        for (int i = 0; i < queries.size(); i++) {
            DominanceQuery q = queries.get(i);
            for (Point p : points) {
                if (p.x() <= q.x() && p.y() <= q.y()) answers[i]++;
            }
        }
        return answers;
    }

    private static long[] bruteRectangles(List<Point> points,
                                          List<Rectangle> rectangles) {
        long[] answers = new long[rectangles.size()];
        for (int i = 0; i < rectangles.size(); i++) {
            Rectangle r = rectangles.get(i);
            for (Point p : points) {
                if (r.x1() <= p.x() && p.x() <= r.x2()
                        && r.y1() <= p.y() && p.y() <= r.y2()) {
                    answers[i]++;
                }
            }
        }
        return answers;
    }

    private static void check(List<Point> points,
                              List<DominanceQuery> dom,
                              List<Rectangle> rect) {
        long[] fastDom = dominance(points, dom);
        long[] slowDom = bruteDominance(points, dom);
        long[] fastRect = rectangles(points, rect);
        long[] slowRect = bruteRectangles(points, rect);
        if (!Arrays.equals(fastDom, slowDom)
                || !Arrays.equals(fastRect, slowRect)) {
            throw new AssertionError("oracle mismatch points=" + points
                    + " fastD=" + Arrays.toString(fastDom)
                    + " slowD=" + Arrays.toString(slowDom)
                    + " fastR=" + Arrays.toString(fastRect)
                    + " slowR=" + Arrays.toString(slowRect));
        }
        for (long x : fastDom) {
            if (x < 0 || x > points.size()) {
                throw new AssertionError("dominance answer out of range");
            }
        }
        for (long x : fastRect) {
            if (x < 0 || x > points.size()) {
                throw new AssertionError("rectangle answer out of range");
            }
        }
    }

    private static void expectInvalid(Runnable action) {
        try {
            action.run();
        } catch (IllegalArgumentException expected) {
            return;
        }
        throw new AssertionError("invalid input accepted");
    }

    public static void verify() {
        List<DominanceQuery> gridQueries = new ArrayList<>();
        for (int x = -2; x <= 2; x++) {
            for (int y = -2; y <= 2; y++) {
                gridQueries.add(new DominanceQuery(x, y));
            }
        }
        List<Rectangle> gridRects = new ArrayList<>();
        for (int x1 = -1; x1 <= 1; x1++) {
            for (int x2 = x1; x2 <= 1; x2++) {
                for (int y1 = -1; y1 <= 1; y1++) {
                    for (int y2 = y1; y2 <= 1; y2++) {
                        gridRects.add(new Rectangle(x1, y1, x2, y2));
                    }
                }
            }
        }

        List<Point> positions = new ArrayList<>();
        for (int x = -1; x <= 1; x++) {
            for (int y = -1; y <= 1; y++) {
                positions.add(new Point(x, y));
            }
        }

        int exhaustive = 0;
        for (int length = 0; length <= 4; length++) {
            int cases = 1;
            for (int j = 0; j < length; j++) cases *= positions.size();
            for (int mask = 0; mask < cases; mask++) {
                int code = mask;
                List<Point> points = new ArrayList<>();
                for (int j = 0; j < length; j++) {
                    points.add(positions.get(code % positions.size()));
                    code /= positions.size();
                }
                check(points, gridQueries, gridRects);
                exhaustive++;
            }
        }

        Random rng = new Random(5062026L);
        long[] coordinates = {
                Long.MIN_VALUE, -100, -1, 0, 0, 1, 5, 100,
                Long.MAX_VALUE
        };
        int seeded = 0;
        for (int test = 0; test < 1500; test++) {
            int n = rng.nextInt(41), q = rng.nextInt(41);
            List<Point> points = new ArrayList<>();
            List<DominanceQuery> dom = new ArrayList<>();
            List<Rectangle> rect = new ArrayList<>();
            for (int i = 0; i < n; i++) {
                points.add(new Point(
                        coordinates[rng.nextInt(coordinates.length)],
                        coordinates[rng.nextInt(coordinates.length)]));
            }
            for (int i = 0; i < q; i++) {
                long x = coordinates[rng.nextInt(coordinates.length)];
                long y = coordinates[rng.nextInt(coordinates.length)];
                dom.add(new DominanceQuery(x, y));

                long x1 = coordinates[rng.nextInt(coordinates.length)];
                long x2 = coordinates[rng.nextInt(coordinates.length)];
                long y1 = coordinates[rng.nextInt(coordinates.length)];
                long y2 = coordinates[rng.nextInt(coordinates.length)];
                rect.add(new Rectangle(
                        Math.min(x1, x2), Math.min(y1, y2),
                        Math.max(x1, x2), Math.max(y1, y2)));
            }
            check(points, dom, rect);
            seeded++;
        }

        List<Point> large = new ArrayList<>();
        for (int i = 0; i < 20000; i++) {
            large.add(new Point(i, i));
        }
        List<DominanceQuery> largeQueries = new ArrayList<>();
        for (int i = -5; i < 20050; i += 11) {
            largeQueries.add(new DominanceQuery(i, i));
        }
        long[] largeResults = dominance(large, largeQueries);
        for (int i = 0; i < largeQueries.size(); i++) {
            long xy = largeQueries.get(i).x();
            long expected = Math.max(0, Math.min(20000, xy + 1));
            if (largeResults[i] != expected) {
                throw new AssertionError("large analytical mismatch");
            }
        }
        long[] largeRect = rectangles(large,
                List.of(new Rectangle(100, 200, 999, 800),
                        new Rectangle(Long.MIN_VALUE, Long.MIN_VALUE,
                                      Long.MAX_VALUE, Long.MAX_VALUE),
                        new Rectangle(2, 20001, 500, 30000)));
        if (!Arrays.equals(largeRect, new long[]{601, 20000, 0})) {
            throw new AssertionError("large rectangle mismatch");
        }

        expectInvalid(() -> dominance(null, List.of()));
        expectInvalid(() -> rectangles(null, List.of()));
        expectInvalid(() -> dominance(List.of(), null));
        expectInvalid(() -> rectangles(List.of(), null));
        expectInvalid(() -> dominance(Arrays.asList((Point)null),
                                      List.of()));
        expectInvalid(() -> rectangles(List.of(),
                      Arrays.asList((Rectangle)null)));
        expectInvalid(() -> dominance(List.of(),
                      Arrays.asList((DominanceQuery)null)));
        expectInvalid(() -> new Rectangle(2, 0, 1, 1));
        expectInvalid(() -> new Rectangle(0, 2, 1, 1));

        System.out.println("Exhaustive point streams: " + exhaustive + " PASS");
        System.out.println("Seeded extreme-coordinate cases: " + seeded + " PASS");
        System.out.println("Large diagonal n=20000: PASS");
        System.out.println("Boundary ordering and invalid inputs: PASS");
    }

    public static void main(String[] args) {
        List<Point> points = List.of(
                new Point(-2, 5), new Point(0, -1),
                new Point(0, 5), new Point(0, 5),
                new Point(3, 2), new Point(3, 9));
        List<DominanceQuery> dom = List.of(
                new DominanceQuery(-3, 100),
                new DominanceQuery(-2, 5),
                new DominanceQuery(0, 5),
                new DominanceQuery(0, 4),
                new DominanceQuery(3, 5),
                new DominanceQuery(3, 9),
                new DominanceQuery(0, -2));
        List<Rectangle> rect = List.of(
                new Rectangle(-2, 5, 0, 5),
                new Rectangle(0, -1, 3, 5),
                new Rectangle(0, 5, 0, 5),
                new Rectangle(Long.MIN_VALUE, Long.MIN_VALUE,
                              Long.MAX_VALUE, Long.MAX_VALUE),
                new Rectangle(1, -100, 2, 100));
        System.out.println("Dominance counts: "
                + Arrays.toString(dominance(points, dom)));
        System.out.println("Inclusive rectangle counts: "
                + Arrays.toString(rectangles(points, rect)));
        verify();
    }
}
~~~

Compile with JDK 17 or newer and run:

~~~bash
javac SweepCompressionFenwick.java
java SweepCompressionFenwick
~~~

**Exact stdout observed in an actual run:**

~~~text
Dominance counts: [0, 1, 4, 1, 5, 6, 0]
Inclusive rectangle counts: [3, 4, 2, 6, 0]
Exhaustive point streams: 7381 PASS
Seeded extreme-coordinate cases: 1500 PASS
Large diagonal n=20000: PASS
Boundary ordering and invalid inputs: PASS
~~~

`[0,1,4,1,5,6,0]` corresponds to the seven dominance queries in input order. `[3,4,2,6,0]` corresponds to the five closed rectangles. The `PASS` lines print after `verify` checks the fast algorithm against independent oracles and boundary checks.

## 29. Exhaustive testing on 7,381 point streams

To check per-event accuracy, the test generates every **ordered point stream** of length `L` from 0 to 4 on the grid:

~~~text
x in {-1,0,1}.
y in {-1,0,1}.
Distinct coordinate positions: 3*3=9.
~~~

For length `L`, there are `9^L` streams, allowing repeated coordinates. Total:

~~~text
sum_(L=0)^4 9^L
 = 1+9+81+729+6561
 = 7381.
~~~

For every stream, `check` verifies:

- 25 dominance queries: `X,Y` ranging from -2 to 2.
- 36 closed rectangles: bounds chosen from `{-1,0,1}` with `x1≤x2, y1≤y2`.
- Two oracles scanning every point directly per query.
- Every fast result must match its oracle exactly.
- Every result lies in `[0,n]`.

Enumerating ordered streams (not just sets of distinct points) is critical because it exercises **duplicate points and different input orders**. Run result: **7,381 streams PASS**.

## 30. Randomized testing, extreme coordinates, and large case

The second suite creates **1,500 seeded inputs** (`Random(5062026L)`), each with `n` from 0 to 40 points and `q` from 0 to 40 queries per type. Coordinates come from:

~~~text
Long.MIN_VALUE, -100, -1, 0, 0, 1, 5, 100, Long.MAX_VALUE.
~~~

`0` is repeated in the pool to increase tie frequency. Rectangles normalize bounds with `min`/`max`, without requiring query coordinates to exist in the point set. All answers match the brute oracles; **1,500 cases PASS**.

The stress test creates **20,000 points along the diagonal** `(i,i)`, `i=0..19999`. For dominance query `(t,t)`, the analytical answer is:

~~~text
answer(t,t) = clamp(t+1, 0, 20000).
~~~

Queries span various `t`; the fast solution must match that formula without scanning `n` points per query.

Rectangle `[100,999] × [200,800]` contains exactly points `(i,i)` for `200≤i≤800`, i.e., **601 points**. The full-`long` rectangle contains 20,000 points; a rectangle with `y>20000` returns 0. Tests also verify rejection of `null` inputs and inverted rectangle bounds.

## 31. Common implementation bugs

1. **Sorting events by `x` without `phase`**, failing when `POINT` and `QUERY` share `x`.
2. **Processing `x≤X` queries before `POINT` at `x=X`**, accidentally solving `x<X`.
3. **Processing `x<X` queries after `POINT` at `x=X`**, accidentally solving `x≤X`.
4. **Using `lowerBound` for `y≤Y`** instead of `upperBound`.
5. **Using `upperBound` for `y<Y`** instead of `lowerBound`.
6. **Indexing Fenwick with raw `y` coordinates**, breaking on negatives or huge numbers.
7. **Forgetting `+1` when updating 1-based compressed index**, causing `add(0)` to stall.
8. **Adding `+1` erroneously to `prefixLength`**, always counting one extra coordinate.
9. **Deduplicating points with a `Set`**, dropping observations that must be counted individually.
10. **Compressing only point `y`s while requiring query `Y` to exist in the compressed array**, even though binary search handles missing keys.
11. **Computing `x1-1` when `x1=Long.MIN_VALUE`**, underflowing.
12. **Computing `y1-1` when `y1=Long.MIN_VALUE`**, underflowing.
13. **Forgetting the `+1` term on the doubly subtracted intersection**, breaking inclusion–exclusion.
14. **Returning answers in event order instead of original query `id`**.
15. **Sorting coordinates via subtraction `a-b`**, risking overflow.
16. **Confusing Fenwick entry count with largest coordinate value**.
17. **Not handling `n=0`** and an empty Fenwick tree.
18. **Rejecting zero-width or zero-height rectangles**, when closed boundaries make them completely valid.
19. **Skipping rectangle validation `x1≤x2` and `y1≤y2`**, breaking model assumptions.
20. **Summing `long` weights into an `int`**, overflowing when extending to weighted sums.
21. **Using compressed index difference as real geometric length**, breaking union-of-intervals sweeps.
22. **Calling Fenwick a 2D structure**, when the `x` dimension was already handled by the sweep.
23. **Calling an offline algorithm online**, when all queries must be known up front to sort.
24. **Forgetting queries must never mutate Fenwick state**.
25. **Inserting all points up front**, making the query's `x` condition meaningless.
26. **Failing to deduplicate the compressed array**, breaking `y` mapping and index counts.
27. **Not testing equal `x`/`y` coordinates**, missing the easiest place for bugs.
28. **Checking only the first few queries**, missing `id` and later-query ordering bugs.
29. **Confusing `O((n+q) log(n+q))` with the brute oracle's `O(nq)`**.
30. **Applying the closed-rectangle formula to half-open rectangles without adjusting phases/`lowerBound`**.
31. **Confusing coordinate compression with numerical rounding**, when compression is purely an order-preserving relabeling.
32. **Parallelizing the sweep loop without keeping event ordering**, breaking the prefix invariant.

## 32. Self-study exercises

**Exercise 1 — Hand trace:** using the six sample points, evaluate `(X,Y)=(0,5)` and `(3,5)`, noting which points are excluded by `x` vs. `y`.

**Exercise 2 — Tie rule:** given three points at `x=0`, order `phase 0`, `POINT`, `phase 2` and evaluate `x<0` vs. `x≤0`.

**Exercise 3 — Coordinate compression:** for `y=[-10,100,100,5,-10]`, build the unique sorted array and find `lowerBound`/`upperBound` of `0,5,100,101`.

**Exercise 4 — Fenwick:** trace `add(1,+1)`, `add(3,+2)`, `prefix(0)`, `prefix(2)`, `prefix(3)` with `m=4`.

**Exercise 5 — Invariant:** prove Fenwick at `phase 0` holds only points with `x<X`, while at `phase 2` it holds points with `x≤X`.

**Exercise 6 — Rectangle:** write the four prefixes of `[0,0]×[5,5]` and explain why two duplicate `(0,5)` points count as 2.

**Exercise 7 — Overflow:** with `x1=y1=Long.MIN_VALUE`, explain why open boundaries are correct and safe compared to `x1−1`/`y1−1`.

**Exercise 8 — Oracle:** write `bruteDominance` and `bruteRectangles`, enumerate point streams of length `≤4` on a 3×3 grid, and verify every query.

**Exercise 9 — Complexity:** count `n+q` dominance events and `n+4q` rectangle events, deriving the complexity of event sorting and Fenwick queries.

**Exercise 10 — Weighted sum query:** extend `Point` to `(x,y,w)`, update Fenwick by `w`, and explain when inclusion–exclusion still holds.

**Exercise 11 — Interval sweep:** a time interval `[l,r]` emits start/end events. Construct the event ordering for counting active intervals at `t`, distinguishing closed and half-open intervals.

**Exercise 12 — Inversions:** apply compression + Fenwick to count pairs `i<j, a_i>a_j` in a sequence with negatives and duplicates.

**Exercise 13 — Segment Tree:** if `sum` becomes `min` or range add is needed, why doesn't a plain Fenwick tree fit? Pick a replacement structure.

**Exercise 14 — Geometric length:** with coordinates `[10,11,1000000]`, explain why compressed index differences cannot serve as interval union length.

**Exercise 15 — Stress test:** run the diagonal `n=20,000` test and query `(t,t)` against `clamp(t+1,0,n)`.

**Exercise 16 — Custom design:** for a problem with `time`, `score`, and queries counting `score≤Y` at time `T`, identify the sweep axis, compression axis, and Fenwick operation.

## 33. Final checklist and conclusion

When facing an **event sweep + coordinate compression + query structure** problem, ask in order:

- **Can it be solved offline?** If queries are known up front, sort events to share work.
- **Which axis to sweep?** Pick a coordinate/threshold along which active state changes monotonically.
- **Which objects are active?** Write the invariant clearly before coding.
- **`<` or `≤` at boundaries?** Define tie-breaking order at equal coordinates.
- **Which coordinates need compression?** At least all update coordinates of the structure.
- **Which aggregate do queries need?** Counts/sums use Fenwick; min/max or lazy/range updates may need Segment Tree.
- **How to preserve original answer order?** Every probe must carry its query `id`.
- **Open/closed rectangles?** Use inclusion–exclusion with matching phases and `lower`/`upperBound`, avoiding `-1` underflow.
- **Duplicates, negatives, extremes, `n=0`?** Test all of them before optimizing.
- **Small independent oracle?** Scan every point per query to verify the entire test suite.

**Conclusion:** Event sweep moves one condition into **processing order**, coordinate compression maps the remaining axis into small indices, and Fenwick/Segment Tree maintains **statistics of active objects**. When these three parts tie together with a crisp invariant, an O(nq) 2D counting problem becomes an offline solution in roughly **O((n+q) log(n+q))**, handling duplicates and open/closed boundaries accurately. The main lesson is not merely remembering Fenwick, but **designing events, tie rules, and the exact semantics of the queried prefix**.
