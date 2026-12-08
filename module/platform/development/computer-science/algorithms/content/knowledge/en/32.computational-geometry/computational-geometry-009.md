# Closest Pair of Points via Divide and Conquer

## Goal

In **Computational Geometry**, the **closest pair of points** problem asks for two distinct points in a 2D point set whose **Euclidean distance is minimized**.

Checking every pair takes **O(n²)** time. Using **divide and conquer** while properly maintaining both X and Y orderings solves the problem in **O(n log n)** time and **O(n)** auxiliary space. The crucial part is not merely splitting in half: we must check pairs crossing the dividing line without testing all cross pairs.

After this lesson, you will be able to:

- State the problem precisely, understanding n<2, duplicate coordinates, and tied pairs.
- Compare **squared distances** to avoid square roots and floating-point errors when selecting the minimum.
- Write a brute-force solution as a test oracle.
- Explain the dividing line, left/right halves, and the **strip** around the split line.
- Prove why each point only needs to be compared against at most **the next 7 points by Y** in the 2D Euclidean model.
- Maintain a Y-sorted array via **merging**, avoiding re-sorting at every recursive node.
- Prove the recurrence `T(n)=2T(n/2)+O(n)=O(n log n)`.
- Implement in Java 17+ with `long` coordinates and exact `BigInteger` distance measurement, including `long` extremes.
- Test duplicate points, shared x or y coordinates, negative coordinates, optimal cross-split pairs, and tied inputs.
- Distinguish O(n log n) divide-and-conquer from O(n log² n) variants, as well as sweep line and brute force.

---

## 1. Problem Statement and Output

Given n points:

\[
P=\{p_0,p_1,\ldots,p_{n-1}\},\qquad
p_i=(x_i,y_i),
\]

with `n≥2`.

Find two indices `i\ne j` minimizing:

\[
d(p_i,p_j)=
\sqrt{(x_i-x_j)^2+(y_i-y_j)^2}.
\]

The metric in this lesson is **Euclidean** in the **2D plane**. If a problem uses Manhattan, Chebyshev, or 3D space, the technique and neighbor bound must be re-analyzed.

### 1.1. An Input Point Is an Element, Not Just a Coordinate

Example:

```text
id=0 -> (7,7)
id=1 -> (1,3)
id=2 -> (7,7)
```

Points id 0 and id 2 are **two elements with distinct indices**, even though their coordinates match. They form a valid pair with distance **0**.

Do not deduplicate identical coordinates if the problem asks for a pair among input elements, because removing duplicates would erase the optimal distance-0 pair.

### 1.2. Tied Pairs

Multiple pairs can share the same minimum distance, such as the sides of a square. This lesson only requires returning **any optimal pair**, not necessarily the lexicographically smallest id pair.

This convention matters: the Java code updates only when a **strictly smaller distance** is found. Equal-distance ties do not all need to be listed. If a problem requires all tied pairs or a canonical tie-break, add dedicated handling.

### 1.3. Inputs with n<2

When fewer than two elements exist, no valid pair exists. The sample program throws `IllegalArgumentException` for n<2. A specific problem may specify a different output format; follow the problem statement when applicable.

---

## 2. Why Use Squared Distance?

The squared Euclidean distance between two points is:

\[
\boxed{D(p,q)=(x_p-x_q)^2+(y_p-y_q)^2.}
\]

Because square root is strictly increasing on non-negative numbers:

\[
D(p,q)<D(u,v)
\iff
\sqrt{D(p,q)}<\sqrt{D(u,v)}.
\]

Therefore, comparing two pairs by distance **does not require `sqrt`**.

### Benefits

1. Avoids computing a square root for every pair.
2. With integer coordinates and exact arithmetic, D is an **integer** that can be compared with zero rounding error.
3. Strip filtering can also use squares:
   \[
   (x-splitX)^2<D_{\mathrm{best}}.
   \]
4. Early termination along Y uses:
   \[
   (y_j-y_i)^2\ge D_{\mathrm{best}}
   \]
   to conclude no further improvement is possible.

Only when **displaying the actual distance** do we take the square root of D. The Java code returns exact D and provides a helper returning an approximate `double` distance for display.

### 2.1. Overflow Issues

Do not write:

```java
long dx = p.x() - q.x();
long squared = dx * dx;
```

when coordinates can lie near `Long.MIN_VALUE` or `Long.MAX_VALUE`. The difference can already overflow `long` **before squaring**, and squaring can overflow further.

The program uses:

```java
BigInteger dx = BigInteger.valueOf(p.x())
        .subtract(BigInteger.valueOf(q.x()));

BigInteger dxSquared = dx.multiply(dx);
```

That is, convert each operand to `BigInteger` **before subtracting**. This keeps results exact across all 64-bit `long` coordinates.

---

## 3. Brute-Force Solution in O(n²)

There are:

\[
\binom n2=\frac{n(n-1)}2
\]

index pairs `i<j`.

Pseudocode:

```text
BRUTE_FORCE(points):
    require n>=2

    best = distanceSquared(points[0], points[1])
    pair = (0,1)

    for i = 0..n-1:
        for j = i+1..n-1:
            candidate = distanceSquared(points[i],points[j])
            if candidate < best:
                best = candidate
                pair = (i,j)

    return (pair,best)
```

**Correctness:** every valid pair is checked once, and `best` tracks the minimum seen so far. After the loop finishes, `best` is the global optimum.

**Cost:** O(n²) distance computations and O(1) auxiliary space beyond input and output.

For small n, this is a great choice because it is simple and bug-free. For large n, it serves as an **independent reference oracle** to test divide-and-conquer on small random point sets.

---

## 4. Divide-and-Conquer Structure

Idea:

1. Sort points by the X-axis.
2. Split the array at the **middle index**, producing nearly equal left and right halves.
3. Recursively solve the left half, getting closest distance `d_L`.
4. Recursively solve the right half, getting closest distance `d_R`.
5. Let:
   \[
   \delta=\min(d_L,d_R).
   \]
6. Check whether any **cross-split pair** (one point in each half) has distance strictly less than δ.
7. Return the pair with the smallest distance.

Every pair of points falls into one of three cases: left–left, right–right, or left–right. The two recursive calls handle the first two, and the combine step handles the third.

### 4.1. Split by Index, Not by x<splitX

After sorting by X, for subarray `[lo,hi)`:

```text
mid = lo + (hi-lo)/2

left  = [lo,mid)
right = [mid,hi)

splitX = byX[mid].x
```

Each half gets roughly half the points.

If many points share the same X-coordinate, splitting strictly by `x<splitX` vs. `x≥splitX` could leave one side empty. Splitting **by index in the X-sorted array** preserves balance even when all X values are identical.

### 4.2. Base Cases

When a range has **2 or 3 points**:

- Brute-force all pairs inside the range.
- Sort that exact subarray of the working array by Y.
- Return the best pair.

With n≥2 and splitting ranges larger than 3, no single-point recursive branch ever occurs.

### 4.3. The Combine Step Is the Tricky Part

Returning `min(d_L,d_R)` alone can miss a closer pair spanning one point on the left and one on the right.

Checking all cross-split pairs could take Θ(n²), destroying the benefit of splitting. We need a fast way to check cross-split pairs: **X-strip filtering, Y-ordering, and checking a few neighbors**.

---

## 5. The Strip Around the Dividing Line

Suppose the minimum distance found across both halves is:

\[
\delta=\min(d_L,d_R)>0.
\]

Consider a cross-split pair p, q with a better distance:

\[
d(p,q)<\delta.
\]

Its horizontal separation satisfies:

\[
|x_p-x_q|\le d(p,q)<\delta.
\]

Since the two points lie in opposite halves in X order, each must be strictly **within δ** horizontally of the dividing line x=splitX. Thus both lie in:

\[
\boxed{|x-splitX|<\delta}.
\]

This region of width 2δ is called the **strip**.

### 5.1. Filtering Without sqrt

Let `D=\delta^2`. The condition for point p to enter the strip is:

\[
\boxed{(x_p-splitX)^2<D.}
\]

Because the program only seeks a **strict improvement**, points at exact horizontal distance δ from the dividing line cannot form a strictly better pair.

### 5.2. When δ=0

Distances are non-negative, so 0 cannot be improved upon. The program can skip scanning the strip.

However, it must **still maintain the Y-sorted invariant** before returning to its parent. The Java code merges by Y first and only then checks `D=0` for an early return.

### 5.3. Proximity to the Dividing Line Alone Is Not Enough

Only points in the strip can form a better cross-split pair. Yet if the strip contains many points, checking all pairs in the strip is still O(n²). We must combine **Y-ordering** with a geometric packing bound to make the combine step linear.

---

## 6. Why Are at Most the Next 7 Points in Y Sufficient?

This is the signature property of **closest pair in 2D Euclidean distance**.

Let δ>0 be the best distance across both halves. Any two points in the **same half** are at distance at least δ.

Consider a point p in the strip. To form a better pair, a point q appearing **after p in Y-order** must satisfy:

\[
0\le y_q-y_p<\delta.
\]

Hence candidate points must lie inside a rectangle:

- Width at most 2δ centered on the split line.
- Height δ starting upward from p's y-coordinate.

### 6.1. Partitioning the Rectangle into Sub-Squares

Consider the left-half portion and right-half portion separately. Each half has width at most δ and height δ.

Divide each half into **4 small squares**, each of side δ/2.

Diagonal of each small square:

\[
\sqrt{(\delta/2)^2+(\delta/2)^2}
=\frac{\delta}{\sqrt2}<\delta.
\]

Because no two points in the same half can be at distance **strictly less than δ**, no small square can hold two points from the **same half**.

Each half holds at most 4 points in this region, so both halves combined hold at most:

\[
4+4=8
\]

points, **including p**.

Therefore, after p in Y-order, at most **7 consecutive points** need to be checked to find any pair at distance <δ.

### 6.2. The Strip Loop

When the strip is sorted by Y:

```text
for i from 0 to stripCount-1:
    for j from i+1 to min(i+7,stripCount-1):
        if (y[j]-y[i])^2 >= bestSquared:
            break

        candidate = squaredDistance(strip[i],strip[j])

        if candidate < bestSquared:
            update best
```

There are at most a constant 7 geometric comparisons per strip point, so scanning the strip takes **O(n)** time.

### 6.3. Why Can We Break When dy²≥D?

If:

\[
(y_q-y_p)^2\ge D,
\]

then:

\[
d^2(p,q)=(x_q-x_p)^2+(y_q-y_p)^2
\ge D.
\]

This pair cannot improve `best`. Because subsequent points in the Y-sorted strip have equal or larger Y differences, we can **break** out of the inner loop immediately.

### 6.4. When best Decreases Mid-Strip Scan

The strip may be constructed using the initial D, and `bestSquared` may shrink when a closer pair is found. The strip then contains **more points than strictly necessary**, never missing any valid candidate.

The `dy²` termination check can use the updated `bestSquared` to prune further. The 7-neighbor bound from the geometric packing argument with the initial D still covers every pair below the initial δ.

### 6.5. Scope Limits of the Number 7

The bound 7 is proved under these exact conditions:

- Points in the **2D plane**.
- **Euclidean** distance.
- Both halves already solved accurately.
- Finding **one minimum**, not listing all tied pairs.
- Strip sorted by **Y**.
- Seeking only pairs **strictly closer** than the current candidate.

Never apply 7 blindly to 3D, Manhattan distance, Chebyshev distance, k-closest pairs, or enumerating all tied pairs.

---

## 7. Maintaining Y-Order to Achieve O(n log n)

An easier-to-write variant sorts all points by X, recurses, and then **sorts the strip by Y at every node**.

If a node has k points, sorting its strip takes O(k log k), yielding recurrence:

\[
T(n)=2T(n/2)+O(n\log n)
=\boxed{O(n\log^2 n)}.
\]

To reach O(n log n), the combine step must run in O(k) by maintaining a **`byY`** array.

### 7.1. Two Arrays with Distinct Roles

- `byX`: points sorted by `(x,y,id)` **once**, untouched thereafter.
- `byY`: working array, initially `byY=byX.clone()`, incrementally sorted by Y during recursion.

**Invariant:** when `solveRange(lo,hi)` returns, the slice `byY[lo..hi)` contains the exact same points as `byX[lo..hi)`, sorted by `(y,x,id)`.

### 7.2. Why Not Pre-Sort byY Globally and Split Using byX's Midpoint?

If `byY` were sorted globally by Y upfront, `byY[lo..mid)` would **not contain the points of the left X-half**. Splitting would partition the wrong point sets, breaking correctness.

In the sample code, `byY` is **initialized as a copy of `byX`**, so at the start of every recursive call each subarray corresponds to the exact X-half. Each branch sorts only **within its own subarray**.

### 7.3. Merging by Y

After recursing on left and right halves, we have two slices:

```text
byY[lo..mid)  sorted by Y
byY[mid..hi)  sorted by Y
```

Just like merge sort, use two pointers to **merge in O(hi-lo)** into `mergeBuffer` and copy back to `byY`.

Consequently, `byY[lo..hi)` is Y-sorted, and filtering into `stripBuffer` preserves Y-order automatically; **no strip re-sorting is needed**.

### 7.4. Why Are Shared Buffers Safe?

In sequential recursion, a parent node uses the buffers **only after both child calls have returned**. No two active stack frames access the buffers simultaneously.

The two n-length arrays `mergeBuffer` and `stripBuffer` are reused across every node, keeping total auxiliary space at O(n) rather than O(n log n).

---

## 8. Trace of a Cross-Split Closest Pair

Input:

```text
id    coordinates
0     (0,0)
1     (0,10)
2     (1,2)
3     (1,20)
```

After X-sorting and splitting:

- Left: id 0, 1. Best squared distance is `100`.
- Right: id 2, 3. Best squared distance is `324`.

The combine step starts with:

\[
D=\min(100,324)=100,\quad
\delta=10.
\]

Dividing line has `splitX=1`.

All points satisfy `(x-1)^2<100` and enter the strip. In Y-order:

```text
(0,0), (1,2), (0,10), (1,20)
```

First pair:

\[
d^2((0,0),(1,2))
=(0-1)^2+(0-2)^2
=1+4
=\boxed5.
\]

This is a **cross-split** pair, closer than either half.

Global minimum distance:

\[
d=\sqrt5\approx2.236068.
\]

Returning only the minimum of left and right halves would wrongly output `sqrt(100)=10`. The strip combine step is essential.

### 8.1. Six-Point Example

```text
id  coordinates
0   (0,0)
1   (5,4)
2   (3,1)
3   (9,8)
4   (3,2)
5   (4,3)
```

Unique closest pair: **id 2 and id 4**.

\[
D=((3-3)^2+(1-2)^2)=1,
\]

so distance equals 1.

### 8.2. Duplicate Coordinates

```text
id  coordinates
0   (7,7)
1   (1,3)
2   (7,7)
3   (9,10)
```

Id 0 and id 2 form a pair with D=0. This is optimal and detected by the code even though both points share coordinates.

### 8.3. Two Points Forming a 3–4–5 Triangle

`(0,0)` and `(3,4)` yield:

\[
D=3^2+4^2=25,\quad d=5.
\]

This is a basic sanity test for squared distance and square-root display.

---

## 9. Complete Java 17+ Implementation

The code achieves the O(n log n) bound in point count with fixed-width `long` coordinates:

- Sorts `byX` once by `x,y,id`.
- `byY` starts as a copy of `byX` and maintains per-segment Y-order via merge.
- Base case brute-forces 2–3 points.
- Each node filters the strip and checks at most the next 7 elements by Y.
- Uses `BigInteger` for **exact** squared distance comparisons even when coordinate differences overflow `long`.
- Keeps `id` to distinguish duplicate coordinates.
- Returns one optimal pair, **without guaranteeing a canonical tie-break** when multiple pairs tie.

File: **`ClosestPairDivideConquerDemo.java`**.

```java
import java.math.BigInteger;
import java.util.Arrays;
import java.util.Comparator;
import java.util.Objects;

public final class ClosestPairDivideConquerDemo {

    public record Point(long x, long y, int id) {
    }

    public record Result(
            Point first,
            Point second,
            BigInteger distanceSquared) {

        // For display only; pair selection uses exact d^2.
        public double approximateDistance() {
            return Math.sqrt(distanceSquared.doubleValue());
        }
    }

    private static final Comparator<Point> BY_X =
            Comparator.comparingLong(Point::x)
                    .thenComparingLong(Point::y)
                    .thenComparingInt(Point::id);

    private static final Comparator<Point> BY_Y =
            Comparator.comparingLong(Point::y)
                    .thenComparingLong(Point::x)
                    .thenComparingInt(Point::id);

    // Exact even for Long.MIN_VALUE and Long.MAX_VALUE.
    private static BigInteger squareDifference(
            long a, long b) {

        BigInteger delta = BigInteger.valueOf(a)
                .subtract(BigInteger.valueOf(b));

        return delta.multiply(delta);
    }

    private static BigInteger squaredDistance(
            Point a, Point b) {

        return squareDifference(a.x(), b.x())
                .add(squareDifference(a.y(), b.y()));
    }

    private static Result candidate(Point a, Point b) {
        return new Result(a, b, squaredDistance(a, b));
    }

    private static Result chooseSmaller(
            Result a, Result b) {

        return a.distanceSquared()
                .compareTo(b.distanceSquared()) <= 0
                ? a : b;
    }

    private static final class Solver {

        private final Point[] byX;
        private final Point[] byY;
        private final Point[] mergeBuffer;
        private final Point[] stripBuffer;

        private Solver(Point[] points) {
            byX = points.clone();
            Arrays.sort(byX, BY_X);

            // Initially, each interval matches byX.
            byY = byX.clone();

            mergeBuffer = new Point[points.length];
            stripBuffer = new Point[points.length];
        }

        private Result solve() {
            return solveRange(0, byX.length);
        }

        // Both halves are already Y-sorted.
        private void mergeByY(int lo, int mid, int hi) {
            int i = lo;
            int j = mid;
            int out = lo;

            while (i < mid && j < hi) {
                if (BY_Y.compare(byY[i], byY[j]) <= 0) {
                    mergeBuffer[out++] = byY[i++];
                } else {
                    mergeBuffer[out++] = byY[j++];
                }
            }

            while (i < mid) {
                mergeBuffer[out++] = byY[i++];
            }

            while (j < hi) {
                mergeBuffer[out++] = byY[j++];
            }

            System.arraycopy(
                    mergeBuffer, lo, byY, lo, hi - lo);
        }

        // On return, byY[lo..hi) is sorted by Y.
        private Result solveRange(int lo, int hi) {
            int count = hi - lo;

            if (count <= 3) {
                Result best = null;

                for (int i = lo; i < hi; i++) {
                    for (int j = i + 1; j < hi; j++) {
                        Result current =
                                candidate(byX[i], byX[j]);

                        if (best == null
                                || current.distanceSquared()
                                        .compareTo(
                                          best.distanceSquared()) < 0) {
                            best = current;
                        }
                    }
                }

                Arrays.sort(byY, lo, hi, BY_Y);
                return best;
            }

            int mid = lo + (hi - lo) / 2;
            long splitX = byX[mid].x();

            Result leftBest = solveRange(lo, mid);
            Result rightBest = solveRange(mid, hi);

            Result best = chooseSmaller(leftBest, rightBest);

            // Keep the Y-order invariant before returning.
            mergeByY(lo, mid, hi);

            // Distance 0 cannot be improved.
            if (best.distanceSquared().signum() == 0) {
                return best;
            }

            int stripCount = 0;

            for (int i = lo; i < hi; i++) {
                Point p = byY[i];

                if (squareDifference(p.x(), splitX)
                        .compareTo(best.distanceSquared()) < 0) {
                    stripBuffer[stripCount++] = p;
                }
            }

            // Strip is already sorted by Y.
            for (int i = 0; i < stripCount; i++) {
                for (int j = i + 1;
                        j < stripCount && j <= i + 7;
                        j++) {

                    BigInteger dySquared = squareDifference(
                            stripBuffer[j].y(),
                            stripBuffer[i].y());

                    if (dySquared.compareTo(
                            best.distanceSquared()) >= 0) {
                        break;
                    }

                    Result current = candidate(
                            stripBuffer[i], stripBuffer[j]);

                    if (current.distanceSquared()
                            .compareTo(
                              best.distanceSquared()) < 0) {
                        best = current;
                    }
                }
            }

            return best;
        }
    }

    public static Result closestPair(long[][] coordinates) {
        Objects.requireNonNull(
                coordinates, "coordinates");

        if (coordinates.length < 2) {
            throw new IllegalArgumentException(
                    "At least two points are required");
        }

        Point[] points = new Point[coordinates.length];

        for (int i = 0; i < coordinates.length; i++) {
            if (coordinates[i] == null
                    || coordinates[i].length != 2) {
                throw new IllegalArgumentException(
                        "Each point must have exactly x and y");
            }

            points[i] = new Point(
                    coordinates[i][0],
                    coordinates[i][1],
                    i);
        }

        return new Solver(points).solve();
    }

    private static String pairIds(Result result) {
        return result.first().id()
                + ", " + result.second().id();
    }

    public static void main(String[] args) {
        Result basic = closestPair(new long[][] {
                {0, 0},
                {5, 4},
                {3, 1},
                {9, 8},
                {3, 2},
                {4, 3}
        });

        System.out.println(
                "Basic ids: " + pairIds(basic));
        System.out.println(
                "Basic squared: "
                        + basic.distanceSquared());
        System.out.println(
                "Basic distance: "
                        + basic.approximateDistance());

        Result cross = closestPair(new long[][] {
                {0, 0},
                {0, 10},
                {1, 2},
                {1, 20}
        });

        System.out.println(
                "Cross ids: " + pairIds(cross));
        System.out.println(
                "Cross squared: "
                        + cross.distanceSquared());

        Result duplicates = closestPair(new long[][] {
                {7, 7},
                {1, 3},
                {7, 7},
                {9, 10}
        });

        System.out.println(
                "Duplicate ids: " + pairIds(duplicates));
        System.out.println(
                "Duplicate squared: "
                        + duplicates.distanceSquared());

        Result two = closestPair(new long[][] {
                {0, 0},
                {3, 4}
        });

        System.out.println(
                "Two-point squared: "
                        + two.distanceSquared());
        System.out.println(
                "Two-point distance: "
                        + two.approximateDistance());

        Result sameX = closestPair(new long[][] {
                {2, 4},
                {2, 3},
                {2, 0},
                {2, 10},
                {2, 8}
        });

        System.out.println(
                "Same-X squared: "
                        + sameX.distanceSquared());

        Result extreme = closestPair(new long[][] {
                {Long.MIN_VALUE, 0},
                {Long.MAX_VALUE, 0}
        });

        System.out.println(
                "Extreme squared: "
                        + extreme.distanceSquared());

        boolean tooFewRejected = false;

        try {
            closestPair(new long[][] { {1, 2} });
        } catch (IllegalArgumentException ex) {
            tooFewRejected = true;
        }

        System.out.println(
                "Too few rejected: "
                        + tooFewRejected);

        boolean invalidShapeRejected = false;

        try {
            closestPair(new long[][] {
                    {1, 2},
                    {3}
            });
        } catch (IllegalArgumentException ex) {
            invalidShapeRejected = true;
        }

        System.out.println(
                "Invalid shape rejected: "
                        + invalidShapeRejected);

        boolean nullRejected = false;

        try {
            closestPair(null);
        } catch (NullPointerException ex) {
            nullRejected = true;
        }

        System.out.println(
                "Null rejected: " + nullRejected);
    }
}
```

### 9.1. Run Command

Use JDK 17 or newer:

```bash
javac ClosestPairDivideConquerDemo.java
java ClosestPairDivideConquerDemo
```

**Expected stdout:**

```text
Basic ids: 2, 4
Basic squared: 1
Basic distance: 1.0
Cross ids: 0, 2
Cross squared: 5
Duplicate ids: 0, 2
Duplicate squared: 0
Two-point squared: 25
Two-point distance: 5.0
Same-X squared: 1
Extreme squared: 340282366920938463426481119284349108225
Too few rejected: true
Invalid shape rejected: true
Null rejected: true
```

### 9.2. Component Breakdown

**Point:** record holding x, y, and input `id`. The `id` distinguishes elements sharing identical coordinates.

**Result:** returns the pair and squared distance as a `BigInteger`. `approximateDistance()` uses `Math.sqrt` for approximate floating-point display; minimum-pair selection **does not rely on floating point**.

**BY_X / BY_Y:** comparators using `Comparator.comparingLong` with `id` as the final tie-breaker. No subtracting two `long`s inside comparators.

**squareDifference:** converts each coordinate to `BigInteger` before subtracting, then multiplies the result by itself. Thus no overflow occurs even at extreme coordinates.

**Solver:** `byX`, `byY`, `mergeBuffer`, and `stripBuffer` all have length n. `byX` is X-sorted once; `byY` starts with the same index ordering and is Y-merged up the recursion tree.

**Base case:** brute-forces 2 or 3 points, sorts that subarray of `byY` by Y, and returns the optimal pair.

**Recursive case:** splits at `mid`, takes the min of both halves, merges Y, skips the strip if D=0, otherwise filters points near `splitX` and checks at most 7 subsequent elements.

### 9.3. Exact Result at long Extremes

For:

```text
(Long.MIN_VALUE, 0)
(Long.MAX_VALUE, 0)
```

the mathematical x-difference is:

\[
2^{64}-1
=18\,446\,744\,073\,709\,551\,615.
\]

Squared distance:

\[
(2^{64}-1)^2
=\boxed{340282366920938463426481119284349108225}.
\]

`long` cannot represent either the difference or its square. `BigInteger` returns the exact value.

### 9.4. BigInteger and Complexity in n

Coordinates in the code are **fixed 64-bit `long`s**. The difference of two coordinates needs at most ~65 signed bits, and the sum of squares under 130 bits.

The bit length of intermediate `BigInteger` values is thus **bounded by a constant independent of n**. Under a fixed-width RAM model, each distance calculation has bounded cost, and the entire algorithm remains O(n log n) in n. In practice, `BigInteger` has higher overhead than `long`.

If coordinates were **unbounded-bit** `BigInteger`s, multi-bit arithmetic costs would need to be added; O(n log n) would then count only abstract geometric steps.

### 9.5. Why Is Strip Sorting Unnecessary?

After the left/right recursive calls, `mergeByY` produces a Y-sorted `byY` for the full range. Filtering points into `stripBuffer` in that order automatically keeps them sorted by ascending Y.

This matters both for the **correctness** of the 7-neighbor bound and for **O(n log n)** time. Filtering from `byX` would leave the strip in X-order, invalidating the 7-element array bound.

---

## 10. Proof of Correctness by Induction

We prove two invariants simultaneously for `solveRange(lo,hi)`:

1. The returned result is a pair with **minimum squared distance** within `byX[lo..hi)`.
2. Upon return, `byY[lo..hi)` contains the exact points of that slice, **sorted by Y**.

### 10.1. Base Case: Two or Three Points

The function checks every pair, guaranteeing the minimum. It sorts that exact slice of `byY` by Y before returning. Both invariants hold.

### 10.2. Inductive Hypothesis

For k>3 points, split into two halves. Assume both recursive calls return optimal internal pairs and that both `byY` halves are Y-sorted and contain their respective point sets.

### 10.3. Merge Preserves the Second Invariant

The two Y-sorted halves are merged linearly into a single Y-sorted slice without mixing outside points, dropping points, or duplicating points. The `byY` invariant holds.

### 10.4. Internal Pairs Are Covered

All left–left pairs were evaluated in the left call, and all right–right pairs in the right call. Taking the minimum of the two covers all intra-half pairs.

### 10.5. Better Cross-Split Pairs Are Never Missed

Suppose a cross-split pair (p,q) exists with distance strictly less than internal δ. By Euclidean distance bounds, each point is closer than δ to `splitX`, so both p and q enter the strip.

Assume p precedes q in Y-order. Then `0≤y_q-y_p<δ`. The sub-square packing argument in the 2δ×δ rectangle proves q lies within at most the next seven positions in Y-order (unless a sufficiently close pair was already found earlier). Thus the strip loop checks all necessary candidates and never misses a better pair.

### 10.6. Tied Pairs Do Not Affect the Minimum

If a cross-split pair has distance **equal** to δ, no update is needed since the minimum distance value is already optimal. The algorithm only needs to detect pairs **strictly closer** than the current `best`.

### 10.7. Conclusion

The algorithm takes the minimum across all three pair classes and maintains Y-order. By induction, the top-level call on all n points returns a valid closest pair.

---

## 11. Time and Space Complexity Analysis

### 11.1. Preprocessing

Sorting n points by X:

\[
O(n\log n).
\]

Copying `byY` and allocating buffers:

\[
O(n).
\]

### 11.2. Combine Step at a k-Point Node

- Merging two Y-sorted slices: **O(k)**.
- Scanning `byY` and filtering the strip: **O(k)**.
- Checking at most 7 pairs per strip point: **O(k)**.

Thus:

\[
Merge(k)=O(k).
\]

### 11.3. Recurrence

\[
T(n)=2T(n/2)+O(n).
\]

Across O(log n) recursion levels, total elements processed per level is O(n), so:

\[
\boxed{T(n)=O(n\log n)}.
\]

Adding preprocessing keeps total time O(n log n).

### 11.4. Why Re-Sorting at Each Level Is Slower

If the strip at a size-k node is sorted in O(k log k), the recurrence becomes:

\[
T(n)=2T(n/2)+O(n\log n)
=\boxed{O(n\log^2 n)}.
\]

Hence saying "dividing in half gives O(n log n)" is false. You must analyze the **combine cost**.

### 11.5. Space

`byX`, `byY`, `mergeBuffer`, and `stripBuffer` are all O(n) arrays. Recursion depth is O(log n).

Total auxiliary space:

\[
\boxed{S(n)=O(n)}.
\]

It is neither O(1) nor O(n log n), because the buffers are reused rather than allocated per level.

---

## 12. Edge Cases That Must Be Handled Properly

### 12.1. Zero or One Point

No valid pair exists. Java throws `IllegalArgumentException`.

### 12.2. Two or Three Points

Brute force suffices; remember to sort `byY` before returning so the recursive invariant is preserved.

### 12.3. Duplicate Points

Two distinct ids with identical coordinates give D=0. The code retains them. If either half finds D=0, strip scanning can be skipped **after merging Y**.

### 12.4. All X Coordinates Identical

Example:

```text
(2,4),(2,3),(2,0),(2,10),(2,8)
```

Closest pair: `(2,3),(2,4)` with D=1. Index-based splitting still balances the recursion without needing distinct X values.

### 12.5. All Y Coordinates Identical

When Y values match, strip points have Y difference 0 and must definitely be compared. Never skip them. When all points lie on one horizontal line, the closest pair consists of two adjacent X-coordinates after X-sorting.

### 12.6. Negative Coordinates

Does not affect correctness because coordinate differences are squared accurately. No need to take absolute values before subtracting when using `BigInteger`.

### 12.7. Huge Coordinates

Subtracting two `long`s can overflow. Convert to `BigInteger` before subtracting; do not call `Math.abs` on an already-overflowed `long` difference.

### 12.8. Multiple Optimal Pairs

The code returns any optimal pair. When cross-checking against brute force, compare **the value D** rather than requiring identical id pairs on ties.

### 12.9. Input Array Shape

`closestPair` accepts `long[][]`; every row must be `[x,y]`. If a row is null or does not have length 2, the program throws `IllegalArgumentException` explicitly rather than ignoring or misreading coordinates.

---

## 13. Common Mistakes

1. **Forgetting pairs spanning both halves**, returning only min(dL,dR).
2. **Checking all cross pairs**, reverting the combine step to O(n²).
3. **Sorting the strip by Y at every node** while claiming O(n log n), when it can be O(n log² n).
4. **Failing to keep `byY` sorted by Y on return**, breaking parent merges.
5. **Returning early on D=0 before merging Y**, breaking the parent invariant.
6. **Sorting `byY` globally upfront and splitting by X index**, splitting the wrong point sets.
7. **Splitting by `x<splitX`**, causing unbalanced recursion when many X values tie.
8. **Writing comparator `(int)(a.x-b.x)`**, overflowing `long` and inverting order.
9. **Subtracting `long`s before converting to `BigInteger`**, passing an overflowed difference.
10. **Squaring in `long` before converting to `BigInteger`**, failing to fix an already-overflowed square.
11. **Computing `sqrt` for every pair**, adding cost and potential precision loss.
12. **Forgetting the strip must be sorted by Y**, checking the next 7 elements in X-order instead.
13. **Skipping pairs with equal Y** even though dy=0 can belong to the optimal pair.
14. **Ignoring duplicate points**, missing distance 0.
15. **Removing duplicate coordinates**, altering the problem when distinct ids share coordinates.
16. **Confusing squared distance D with distance δ**, writing `dx²<δ` instead of `dx²<D`.
17. **Applying "7" to 3D or another metric** without re-proving the bound.
18. **Inconsistently flipping `<` to `<=`** when attempting tie-breaking, breaking contracts.
19. **Claiming O(log n) space** from recursion depth alone while forgetting O(n) buffers.
20. **Assuming `BigInteger` is O(1) for arbitrary bit-length coordinates**, ignoring bit complexity.
21. **Not testing cases where the closest pair crosses the split line**, a common logic blind spot.
22. **Not testing all-equal X or all-equal Y inputs**, missing split/sort bugs.
23. **Not testing negative coordinates and `long` extremes**, missing overflow bugs.
24. **Not testing n=2 and n=3**, missing base-case and small-slice sorting bugs.
25. **Comparing pair ids against an oracle when ties exist**, causing false test failures even when distance is exact.
26. **Not verifying that the returned pair actually has distance D**, missing bugs in constructing `Result`.
27. **Confusing Euclidean distance with Manhattan distance**, invalidating both algorithm and answer.
28. **Assuming divide and conquer is automatically O(n log n)** without analyzing per-level merge costs.

---

## 14. Testing with an Independent Oracle

### 14.1. Brute-Force Oracle

For small inputs, check every `i<j` to find minimum D:

```text
BRUTE_FORCE_SQUARED(points):
    best = +infinity

    for i=0..n-1:
        for j=i+1..n-1:
            best = min(
                best,
                exactSquaredDistance(points[i],points[j]))

    return best
```

Require:

```text
fast.distanceSquared == brute.distanceSquared
```

Both algorithms do not need to return **the same ids** when ties occur.

### 14.2. Targeted Test Suite

| Input | Result |
| --- | --- |
| `(0,0),(3,4)` | D=25 |
| `(0,0),(5,4),(3,1),(9,8),(3,2),(4,3)` | D=1, ids 2 and 4 |
| `(0,0),(0,10),(1,2),(1,20)` | D=5, ids 0 and 2 |
| `(7,7),(1,3),(7,7),(9,10)` | D=0, ids 0 and 2 |
| `(2,4),(2,3),(2,0),(2,10),(2,8)` | D=1 |
| `(0,5),(6,5)` | D=36 |
| X = `Long.MIN_VALUE`, `Long.MAX_VALUE`; Y=0 | D=`(2^64-1)^2` |
| Single point | Throws `IllegalArgumentException` |
| Input row with only x | Throws `IllegalArgumentException` |
| Null input | Throws `NullPointerException` |

### 14.3. Randomized Testing

Use n from 2 up to ~25 so brute force stays fast:

1. Generate random integer coordinates in −20..20.
2. Allow duplicates to test distance 0.
3. Run divide-and-conquer.
4. Run the brute-force oracle.
5. Compare exact D from both algorithms.
6. Verify the two ids in `Result` are distinct, valid input indices, and actually achieve the returned D.
7. Repeat thousands of times with a fixed seed for reproducibility.
8. Also test X-sorted, reverse-X-sorted, all-equal-X, and all-equal-Y inputs.

This Java algorithmic pattern has been cross-checked independently against brute force on numerous short point sequences including optimal cross-split pairs and duplicates; **proofs remain the foundation of correctness**, while random tests catch implementation errors.

### 14.4. Merge Invariant Checks

In debug builds, assert at the start and end of each recursive call:

- The `byY` slice contains **the exact same ids** as the corresponding `byX` slice.
- Upon return, `byY` is ascending by `(y,x,id)`.
- `Result` holds two ids from the slice with the exact squared distance D.
- When internal `best` is 0, early return occurs only **after merging**.
- Because the strip is filtered from `byY`, it stays sorted in ascending Y order.

A broken `byY` invariant can cause the 7-neighbor scan to miss a closer pair even when every distance formula is right.

---

## 15. Comparison with Other Approaches

| Algorithm | Time | Auxiliary Space | Notes |
| --- | --- | --- | --- |
| Brute force | O(n²) | O(1) | Easy to code, exact, great oracle |
| Divide & conquer + strip sort per node | Can be O(n log² n) | Implementation-dependent | Easy to write, loses optimal bound |
| **Divide & conquer + Y-merge** | **O(n log n)** | **O(n)** | Exact with strong 2D worst-case bound |
| Sweep line + balanced set | O(n log n) if careful | O(n) | Sweeps X, maintains active set by Y |
| KD-tree and nearest neighbor | Structure/data-dependent | Varies | Suited for per-query neighbor search, differs from global closest pair |
| Randomized / grid hashing | Assumption-dependent | Varies | Good expected time under probabilistic models |

### 15.1. Sweep Line

Another exact solution sorts points by X and maintains a sliding window of points near the sweep line. Given candidate distance δ, drop points too far behind in X and query points within the relevant Y-band.

In Java, if using `TreeSet`, the comparator must break ties by `id` when two points share coordinates; otherwise `TreeSet` treats them as equal keys and drops one point.

### 15.2. Nearest-Neighbor Queries vs. Global Closest Pair

If a problem asks "for each query point q, find its nearest point", that is **nearest neighbor search**. KD-trees help in many scenarios, though worst-case bounds depend on dimensionality and distribution.

This lesson seeks only **one closest pair across the entire static set**, not a data structure for online queries.

### 15.3. Extension to Higher Dimensions

In fixed d-dimensional space, generalized divide-and-conquer and geometric algorithms exist, where the number of neighbors checked in the combine region depends on d. The constant 7 is specific to 2D Euclidean geometry above and does not carry over unchanged to higher dimensions.

---

## 16. Frequently Confused Questions

### "Why can't we just take the minimum of the two halves?"

Because the global closest pair can consist of **one point from each half**, e.g., `(0,0),(0,10),(1,2),(1,20)` has cross-split pair D=5, whereas internal best D is 100.

### "Which points belong in the strip?"

Only points satisfying `(x-splitX)^2<D`, where D is the minimum squared distance from the two halves. When D=0, no improvement is possible.

### "Must the strip be sorted by Y?"

**Yes.** The bound 7 applies to the **next points by y-coordinate**, not the next points in an arbitrary or X-sorted array.

### "Do we need to call sqrt inside the algorithm?"

**No.** Comparing squared distances and squared X/Y differences is sufficient. `sqrt` is only for displaying an approximate real distance.

### "Do many points with the same X cause infinite recursion?"

No, when splitting **by index**. Each half shrinks toward size 2 or 3 regardless of coordinate values.

### "Why must we keep byY sorted when best=0?"

Because the parent node still needs to merge both Y-sorted slices. Returning before merging breaks the invariant and corrupts the parent's strip scan.

### "Isn't double more convenient than BigInteger?"

If a problem uses floating-point coordinates, `double` may be appropriate. For large `long` integers requiring **exactness**, `double` loses precision and `long` subtractions/squares can overflow. `BigInteger` keeps D exact.

### "Do we have to pick the smallest-id pair on ties?"

Only if specified. This lesson returns any optimal pair; enforcing a canonical tie-break requires explicit specification and careful tie handling.

---

## 17. Self-Check Exercises

### Exercise 1
State the closest pair problem and its minimum input requirement.

### Exercise 2
Why can we compare d² without computing `sqrt`?

### Exercise 3
For n points, how many index pairs `i<j` exist?

### Exercise 4
Compute D and d for `(0,0)` and `(3,4)`.

### Exercise 5
Given left `(0,0),(0,10)` and right `(1,2),(1,20)`, find internal D and global D.

### Exercise 6
Prove that any improving cross-split pair has both points within δ horizontally of `splitX`.

### Exercise 7
Write the strip filter condition using squares without `sqrt`.

### Exercise 8
Why check at most the next 7 points by Y in the strip?

### Exercise 9
Why doesn't the constant 7 apply directly to 3D?

### Exercise 10
If D=0 is already found, do we still need to scan cross-split pairs?

### Exercise 11
When D=0, why must we still merge Y before returning?

### Exercise 12
Why is splitting by index `mid` better than splitting by `x<splitX` when X values repeat?

### Exercise 13
Distinguish `byX` and `byY` in the implementation.

### Exercise 14
If the strip is sorted by Y at every node in O(k log k), what is the recurrence?

### Exercise 15
If Y-merging is linear, what are the recurrence and resulting complexity?

### Exercise 16
Which structures account for O(n) auxiliary space?

### Exercise 17
Two points with distinct ids share the same coordinates; what is their distance?

### Exercise 18
For `(2,4),(2,3),(2,0),(2,10),(2,8)`, find the minimum D.

### Exercise 19
Explain why a comparator like `a.x-b.x` is dangerous with `long`.

### Exercise 20
What is the exact difference between `Long.MAX_VALUE` and `Long.MIN_VALUE`?

### Exercise 21
Why convert each coordinate to `BigInteger` before subtracting?

### Exercise 22
Why should tests compare D rather than pair ids when ties can occur?

### Exercise 23
Outline how to build a brute-force oracle for tests with n≤25.

### Exercise 24
List the key edge-case test inputs to include.

### Exercise 25
When switching from Euclidean to Manhattan distance, what must be re-proved?

### Exercise 26
Why is O(n log n) only the count of geometric operations if coordinates are unbounded-bit `BigInteger`s?

### Exercise 27
Contrast brute force and divide-and-conquer costs for large n.

### Exercise 28
State the two invariants preserved when `solveRange(lo,hi)` returns.

### Exercise 29
Explain why `dy²≥D` permits breaking out of the inner Y-sorted strip loop.

### Exercise 30
Compute D between `(Long.MIN_VALUE,0)` and `(Long.MAX_VALUE,0)`.

### Suggested Answers

1. Select two points with **distinct indices** minimizing Euclidean distance; requires n≥2.
2. Because `sqrt` is strictly increasing on non-negative numbers, d² and d induce the same order.
3. `n(n-1)/2` pairs.
4. `D=9+16=25`; d=5.
5. Left D=100, right D=324; cross pair `(0,0),(1,2)` gives optimal D=5.
6. The pair's horizontal span is strictly under δ, and since they lie on opposite sides of the split line, each is within δ of it.
7. `(x-splitX)^2<bestSquared`.
8. The 2δ×δ rectangle splits into two halves, each partitioned into four δ/2×δ/2 squares; no two same-half points can share a square, leaving at most 8 points including the base point ⇒ at most 7 following points.
9. Sub-cell counts and geometric packing bounds depend on dimension d and metric.
10. No, distance is non-negative so 0 is already optimal.
11. To preserve the Y-sorted `byY` slice for parent merging.
12. Index splitting ensures near-balanced halves even when all X values match.
13. `byX` is X-sorted once; `byY` starts as a copy of `byX` and on return each slice is sorted by Y.
14. `T(n)=2T(n/2)+O(n log n)=O(n log² n)`.
15. `T(n)=2T(n/2)+O(n)=O(n log n)`.
16. Arrays `byX`, `byY`, `mergeBuffer`, `stripBuffer` (O(n) each), plus O(log n) stack.
17. D=0.
18. D=1 between `(2,3)` and `(2,4)`.
19. `long` subtraction can overflow and invert comparator order; use `Long.compare`.
20. `2^64-1=18446744073709551615`, exceeding signed `long`.
21. If `long` subtraction runs first, it overflows; converting afterward cannot recover the true difference.
22. Multiple optimal pairs can exist; the contract requires only one pair, so compare exact D.
23. Iterate over all `i<j`, compute exact D in `BigInteger`, and take the minimum.
24. n=2, 3; duplicates; shared X/Y; negative coordinates; extreme `long`s; cross-split optimal pairs; malformed/null inputs.
25. Strip bounds and neighbor counts must be re-derived for the new metric instead of reusing the Euclidean bound 7.
26. When coordinates have unbounded bit length, `BigInteger` additions/multiplications are not O(1), so bit cost must be included.
27. Brute force is O(n²), whereas divide-and-conquer with Y-merge is O(n log n), suited for large n.
28. Optimal pair within the slice, and `byY` holding the slice's exact points sorted by Y.
29. Squared distance is always ≥ dy²; subsequent Y-sorted points only increase dy², so they cannot improve best.
30. `(2^64-1)^2=340282366920938463426481119284349108225`.

---

## Takeaways

**Closest pair of points via divide and conquer** in the 2D Euclidean plane achieves:

\[
\boxed{O(n\log n)\text{ time, }O(n)\text{ auxiliary space}.}
\]

Core steps:

1. Sort by X once; split by midpoint index `mid`.
2. Recursively find the best pair in each half.
3. Merge the Y-sorted `byY` slices in O(n).
4. If `bestSquared=D>0`, filter points with `(x-splitX)^2<D` into the strip.
5. With the strip sorted by Y, check at most the **next 7 points** per point, breaking early if `dy²≥D`.
6. Update only on strictly smaller D, and return an optimal pair.

**Do not** re-sort the strip at every node if you want O(n log n). **Do not** subtract or square `long`s directly when coordinates can reach extremes; `BigInteger` keeps D comparisons exact. Always validate against a brute-force oracle, especially covering duplicate points, shared X/Y coordinates, and optimal pairs **crossing the dividing line**.
