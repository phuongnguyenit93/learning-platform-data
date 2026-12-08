# Convex Hull via Monotone Chain (Andrew's Monotone Chain)

## 1. What Is a Convex Hull?

For a set of points in the plane, the **convex hull** is the smallest convex set containing all the points. When at least three points are non-collinear, the boundary of the convex hull is a convex polygon. We want to return its **extreme vertices**, excluding points that lie in the interior of an edge.

For example, in the set {(0,0),(2,0),(2,2),(0,2),(1,1),(1,0)}, point (1,1) lies inside the shape and (1,0) lies in the middle of the bottom edge. The convex hull consists of the four corners:

```text
[(0,0), (2,0), (2,2), (0,2)]
```

**Problem contract:** remove duplicate coordinates; for non-degenerate polygons, vertices proceed **counterclockwise (CCW)** starting from the lexicographically smallest point (ascending x, then ascending y), **without repeating the first point at the end**. If all points are collinear, return the two endpoints; if there is only one distinct coordinate, return one point; an empty set returns empty.

Finding a convex hull differs from finding a concave boundary of a point cloud: a convex hull can span empty indentations and does not trace concavities between point clusters.

## 2. Three-Point Orientation: The Cross Product

Given A=(ax,ay), B=(bx,by), C=(cx,cy), examine:

**cross(A,B,C)=(bx-ax)*(cy-ay)-(by-ay)*(cx-ax).**

| Sign of cross | Interpretation |
|---|---|
| `>0` | A -> B -> C turns left (CCW) |
| `<0` | turns right (CW) |
| `=0` | three points are collinear |

```text
A=(0,0), B=(2,0), C=(2,2)  -> cross=4
A=(0,0), B=(2,0), C=(2,-2) -> cross=-4
A=(0,0), B=(1,1), C=(3,3)  -> cross=0
```

This is the core **predicate**: consecutive hull vertices must strictly turn left. The sign must be exact; an overflowed cross sign can mistakenly discard an extreme vertex.

### 2.1. Why Use BigInteger for long Coordinates?

Input `long` values can be `Long.MIN_VALUE` or `Long.MAX_VALUE`. Then `bx-ax` can approach 2^64, which does not fit in a signed `long`; multiplying two differences can approach 2^128. Subtracting in `long` before converting to `BigInteger` **overflows before conversion**.

The safe approach converts each coordinate to `BigInteger` first, then subtracts and multiplies:

```java
BigInteger dx1 = BigInteger.valueOf(b.x())
    .subtract(BigInteger.valueOf(a.x()));
BigInteger dy1 = BigInteger.valueOf(b.y())
    .subtract(BigInteger.valueOf(a.y()));
BigInteger dx2 = BigInteger.valueOf(c.x())
    .subtract(BigInteger.valueOf(a.x()));
BigInteger dy2 = BigInteger.valueOf(c.y())
    .subtract(BigInteger.valueOf(a.y()));
BigInteger cross = dx1.multiply(dy2)
    .subtract(dy1.multiply(dx2));
```

Do not take the absolute value of cross before checking its sign. With small integer coordinates and a proven mathematical bound preventing overflow, `long` can be faster; the Java 17 implementation here prioritizes **exactness across all `long` values**.

For `double` coordinates, near-zero values can get the wrong sign due to rounding; robust orientation predicates or an explicit epsilon contract are needed. Do not use arbitrary epsilons on exact integer data.

## 3. Idea Behind Andrew's Monotone Chain

Imagine a rubber band stretched around the points. Interior points do not hold the band; points in the middle of a straight edge do not need to be listed as corners. Andrew's algorithm builds two chains from sorted points:

1. **Lower chain:** scan points from left to right, keeping the lower convex boundary.
2. **Upper chain:** scan points from right to left, keeping the upper convex boundary.
3. Concatenate both chains and drop the two duplicated endpoints.

The algorithm uses a stack/list for each chain. Whenever a new point causes a **right turn or collinearity**, pop the last point to restore convexity. Both chains use the same `orientation <= 0` pop condition because the upper scan reverses direction.

## 4. Sorting by (x,y) and Removing Duplicates

Lexicographical sort: smaller x first, breaking ties by smaller y. Example:

```text
Input:  (2,0), (0,2), (1,1), (0,0), (2,2), (0,0)
Sorted: (0,0), (0,0), (0,2), (1,1), (2,0), (2,2)
Unique: (0,0),        (0,2), (1,1), (2,0), (2,2)
```

Deduplicate by comparing each point with the previous point after sorting. Repeated points do not alter the hull, yet can introduce zero-length segments, duplicate vertices in output, and failures in verification checks.

In Java, use `Comparator.comparingLong(Point::x).thenComparingLong(Point::y)`. **Do not write comparators using `a.x-b.x`** because subtraction can overflow and invert ordering. Sorting takes O(n log n) and deduplication takes O(n).

## 5. Building the Lower Hull

Scan the unique sorted list from left to right. For each incoming point p, inspect the last two points a, b in `lower`:

```text
lower = []
for p in points ascending by (x,y):
    while lower has >=2 points
          and cross(lower[-2], lower[-1], p) <= 0:
        pop lower[-1]
    append p to lower
```

**Why pop when cross < 0?** The three points form a concave/right turn, so b does not belong on the lower convex boundary. **Why also pop when cross = 0?** This version returns only extreme vertices: if a, b, p are collinear in scan order, b lies in the middle of edge a-p and is not a corner.

For example, `lower` processing (0,0),(1,0),(2,0): when adding (2,0), cross=0, so (1,0) is popped, leaving only the two endpoints (0,0),(2,0).

**Invariant:** after each point is added, consecutive points in `lower` make only strict left turns. Popped points lie on the wrong side of the new edge or strictly between endpoints on a collinear segment, so they cannot be extreme vertices of the lower hull.

## 6. Building the Upper Hull and Merging

Scan the unique list **in reverse**, applying the exact same pop rule:

```text
upper = []
for p in points descending by (x,y):
    while upper has >=2 points
          and cross(upper[-2], upper[-1], p) <= 0:
        pop upper[-1]
    append p to upper
```

Lower runs from lex-min to lex-max; upper runs in reverse. Both chains contain the two extreme endpoints, so before concatenating we **drop the last element of each chain**:

```text
lower = [(0,0),(2,0),(2,2)]
upper = [(2,2),(0,2),(0,0)]

remove last(lower), last(upper)
concat => [(0,0),(2,0),(2,2),(0,2)]
```

For h >= 3, the combined sequence is CCW. Do not repeat the starting vertex at the end. Never concatenate both lists raw without removing the shared endpoints.

## 7. Degenerate Cases

| Number of distinct coordinates | Output |
|---|---|
| 0 | [] |
| 1 | [P] |
| 2 | [A,B] in lexicographical order |
| >=3, all collinear | [smallest endpoint, largest endpoint] |
| >=3, non-collinear | extreme vertices in CCW order |

For example, `(-2,-2),(0,0),(2,2),(4,4),(4,4)` yields hull `[(-2,-2),(4,4)]`. Vertical sets sharing x are handled cleanly via the y tie-breaker. Do not synthesize a three-vertex polygon for a completely collinear point set.

**Edge-interior points:** given (0,0),(1,0),(2,0) on a rectangle, (1,0) is dropped. If a problem requires **all boundary points**, that is a different contract. Merely changing `<=0` to `<0` in both scans can duplicate points and scramble order when all points are collinear; a boundary-inclusive variant must be designed explicitly.

## 8. Proof of Correctness

### 8.1. Lower Forms the Lower Convex Chain

Sorting ensures the sweep advances in non-decreasing x, ordered by y when x ties. Whenever adding p creates a right turn or collinear triple with the last two points, b is discarded because it cannot be an extreme vertex on the lower boundary of the points seen so far. Repeating pops until the last turn is strictly left preserves convexity.

### 8.2. Upper Is Symmetric

Scanning in reverse constructs the upper boundary symmetrically. Combined with `lower`, it captures all extreme vertices; every remaining point lies inside or on segments connecting these vertices. Both shared endpoints are retained exactly once after merging.

### 8.3. The Merged Chain Is the Hull

The merged chain forms a closed non-concave loop whose interior lies to the left of every directed edge when traversed CCW. Every input point lies inside or on the half-planes bounded by the edges; thus the boundary is a convex polygon enclosing the set without redundant vertices. Since every extreme vertex was preserved by lower/upper, this is the smallest convex hull. For collinear sets, the hull degenerates to the segment connecting the two extreme endpoints.

### 8.4. Why Only O(n) Stack Operations?

Each point is pushed at most once and popped at most once **in each chain**. The nested `while` loops inside the `for` loops do not make total pops O(n²); total pushes + pops after sorting are O(n).

## 9. Complexity and Accuracy

For n input points: sort O(n log n), deduplication O(n), two scan passes O(n), giving total **O(n log n) time and O(n) auxiliary space**. The number of orientation tests is O(n). With fixed 64-bit `long` coordinates, intermediate `BigInteger` values have bounded bit lengths, so each orientation has constant cost with respect to n; for unbounded-bit `BigInteger` coordinates, multi-bit arithmetic cost must be included.

**Accuracy:** even with a sound geometric algorithm, an overflowed cross can flip signs and produce a wrong hull silently. Use `BigInteger` for sign calculation to stay safe. Java's `record Point` provides value-based `equals/hashCode`, simplifying deduplication and result comparison.

## 10. Hull Area via Shoelace Formula

Given h>=3 vertices around the boundary, let:

**signedArea2 = sum (x[i]*y[i+1] - y[i]*x[i+1])**, with index i+1 taken modulo h.

A non-degenerate CCW polygon has `signedArea2 > 0`; CW has `< 0`. Geometric area = `abs(signedArea2)/2`. For 0, 1, or 2 points, area is 0 by convention.

Because coordinates are integers, exact area is an integer or ends in `.5`. The sample code computes `signedArea2` in `BigInteger`, divides by 2, and appends `.5` when remainder is 1, avoiding rounding errors.

```text
Square: [(0,0),(2,0),(2,2),(0,2)]
signedArea2 = 8; area = 4

Triangle: [(0,0),(1,0),(0,1)]
signedArea2 = 1; area = 0.5
```

**Perimeter:** for a non-degenerate polygon, sum the lengths of consecutive segments including the closing edge. Since lengths involve square roots, perimeter is typically floating-point; for 1- or 2-point hulls, clarify the convention for "perimeter" of a degenerate shape before returning a value.

## 11. Cross-Checking with Another Algorithm

**Jarvis march (gift wrapping)** starts at the leftmost point and at each step picks the next point such that all other points lie to the left of or on the current directed edge. If multiple points are collinear in that direction, it picks the farthest point to retain only endpoints. It wraps around until returning to the start.

Jarvis takes O(n*h) for h hull vertices, completely different in control flow from Andrew's two-stack scan; this makes it ideal as an **independent algorithm oracle** for small inputs. When h is near n, Jarvis can be much slower than Andrew.

**Graham scan** is also O(n log n) but sorts by polar angle around a pivot and handles collinear ties around that pivot. Andrew is simpler because it needs only lexicographical coordinate sorting.

Additional checks: for a hull with at least 3 vertices, `signedArea2` must be positive, `cross` of every three consecutive vertices must be positive, and every input point must lie on or to the left of every hull edge. For a line-segment hull, every input point must lie on the **segment** between its two endpoints, not merely on the infinite line.


## 12. Complete Java 17+ Implementation

Save as `MonotoneChainHullDemo.java`. The program implements both Andrew's algorithm and a Jarvis oracle, handling `long` integer coordinates with `BigInteger` so cross/area never overflow.

```java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.Collection;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.Random;

public final class MonotoneChainHullDemo {
    private MonotoneChainHullDemo() {}

    public record Point(long x, long y) {
        @Override
        public String toString() {
            return "(" + x + "," + y + ")";
        }
    }

    private static final Comparator<Point> ORDER =
        Comparator.comparingLong(Point::x)
            .thenComparingLong(Point::y);

    private static BigInteger bi(long x) {
        return BigInteger.valueOf(x);
    }

    // No long subtraction/multiplication before BigInteger.
    public static BigInteger cross(
            Point a, Point b, Point c) {
        BigInteger dx1 = bi(b.x()).subtract(bi(a.x()));
        BigInteger dy1 = bi(b.y()).subtract(bi(a.y()));
        BigInteger dx2 = bi(c.x()).subtract(bi(a.x()));
        BigInteger dy2 = bi(c.y()).subtract(bi(a.y()));

        return dx1.multiply(dy2).subtract(dy1.multiply(dx2));
    }

    private static List<Point> sortedUnique(
            Collection<Point> input) {
        Objects.requireNonNull(input, "input");
        ArrayList<Point> sorted = new ArrayList<>(input);

        for (Point p : sorted) Objects.requireNonNull(p);
        sorted.sort(ORDER);

        ArrayList<Point> unique = new ArrayList<>();
        for (Point p : sorted) {
            if (unique.isEmpty()
                || !unique.get(unique.size() - 1).equals(p)) {
                unique.add(p);
            }
        }
        return unique;
    }

    // CCW, starting at lexicographically minimum;
    // keeps only extreme vertices, no repeated first point.
    public static List<Point> hull(Collection<Point> input) {
        List<Point> sorted = sortedUnique(input);
        int n = sorted.size();
        if (n <= 2) return List.copyOf(sorted);

        ArrayList<Point> lower = new ArrayList<>();
        for (Point p : sorted) {
            while (lower.size() >= 2 &&
                    cross(
                        lower.get(lower.size() - 2),
                        lower.get(lower.size() - 1), p
                    ).signum() <= 0) {
                lower.remove(lower.size() - 1);
            }
            lower.add(p);
        }

        ArrayList<Point> upper = new ArrayList<>();
        for (int i = n - 1; i >= 0; i--) {
            Point p = sorted.get(i);
            while (upper.size() >= 2 &&
                    cross(
                        upper.get(upper.size() - 2),
                        upper.get(upper.size() - 1), p
                    ).signum() <= 0) {
                upper.remove(upper.size() - 1);
            }
            upper.add(p);
        }

        // Each end point occurs in both chains.
        lower.remove(lower.size() - 1);
        upper.remove(upper.size() - 1);
        lower.addAll(upper);
        return List.copyOf(lower);
    }

    public static BigInteger signedTwiceArea(List<Point> h) {
        if (h.size() < 3) return BigInteger.ZERO;
        BigInteger result = BigInteger.ZERO;

        for (int i = 0; i < h.size(); i++) {
            Point a = h.get(i);
            Point b = h.get((i + 1) % h.size());
            result = result.add(
                bi(a.x()).multiply(bi(b.y()))
                    .subtract(bi(a.y()).multiply(bi(b.x())))
            );
        }
        return result;
    }

    // Exact because coordinates are integral: area is k or k.5.
    public static String exactArea(List<Point> h) {
        BigInteger a2 = signedTwiceArea(h).abs();
        BigInteger[] dr = a2.divideAndRemainder(
            BigInteger.valueOf(2)
        );
        return dr[0] + (dr[1].signum() == 0 ? "" : ".5");
    }

    private static BigInteger distSquared(Point a, Point b) {
        BigInteger dx = bi(b.x()).subtract(bi(a.x()));
        BigInteger dy = bi(b.y()).subtract(bi(a.y()));
        return dx.multiply(dx).add(dy.multiply(dy));
    }

    // Gift wrapping: independent control flow from Andrew.
    private static List<Point> jarvisOracle(
            Collection<Point> input) {
        List<Point> points = sortedUnique(input);
        if (points.size() <= 2) return List.copyOf(points);

        Point start = points.get(0);
        Point current = start;
        ArrayList<Point> answer = new ArrayList<>();

        do {
            answer.add(current);
            Point next = null;

            for (Point candidate : points) {
                if (candidate.equals(current)) continue;
                if (next == null) {
                    next = candidate;
                    continue;
                }

                int turn = cross(
                    current, next, candidate
                ).signum();

                if (turn < 0 ||
                    (turn == 0 && distSquared(
                        current, candidate
                    ).compareTo(distSquared(current, next)) > 0)) {
                    next = candidate;
                }
            }
            current = next;
            if (answer.size() > points.size()) {
                throw new AssertionError("Jarvis did not close");
            }
        } while (!current.equals(start));

        return List.copyOf(answer);
    }

    private static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    // Geometry-level invariants beyond exact oracle equality.
    private static void verify(
            List<Point> input, List<Point> h) {
        if (h.isEmpty()) {
            check(input.isEmpty(), "empty hull for nonempty data");
            return;
        }

        if (h.size() == 1) {
            for (Point p : input) {
                check(p.equals(h.get(0)), "singleton mismatch");
            }
            return;
        }

        if (h.size() == 2) {
            Point a = h.get(0), b = h.get(1);
            for (Point p : input) {
                check(cross(a, b, p).signum() == 0,
                    "point not on line");
                check(
                    Math.min(a.x(), b.x()) <= p.x()
                    && p.x() <= Math.max(a.x(), b.x())
                    && Math.min(a.y(), b.y()) <= p.y()
                    && p.y() <= Math.max(a.y(), b.y()),
                    "point not on segment"
                );
            }
            return;
        }

        check(signedTwiceArea(h).signum() > 0,
            "hull orientation is not CCW");

        for (int i = 0; i < h.size(); i++) {
            Point a = h.get(i);
            Point b = h.get((i + 1) % h.size());
            Point c = h.get((i + 2) % h.size());

            check(cross(a, b, c).signum() > 0,
                "non-strict vertex turn");

            for (Point p : input) {
                check(cross(a, b, p).signum() >= 0,
                    "input lies outside hull edge");
            }
        }
    }

    public static void main(String[] args) {
        List<Point> square = List.of(
            new Point(0, 0), new Point(2, 0),
            new Point(2, 2), new Point(0, 2),
            new Point(1, 1), new Point(1, 0),
            new Point(0, 0), new Point(2, 2)
        );
        List<Point> sq = hull(square);

        System.out.println("Square hull: " + sq);
        System.out.println(
            "Square twiceArea: " + signedTwiceArea(sq)
        );
        System.out.println("Square area: " + exactArea(sq));

        List<Point> line = List.of(
            new Point(0, 0), new Point(4, 4),
            new Point(-2, -2), new Point(2, 2),
            new Point(-2, -2)
        );
        System.out.println("Collinear: " + hull(line));
        System.out.println(
            "Singleton: " + hull(List.of(
                new Point(5, -7), new Point(5, -7)
            ))
        );
        System.out.println("Empty: " + hull(List.of()));
        System.out.println(
            "Triangle area: " + exactArea(hull(List.of(
                new Point(0, 0), new Point(1, 0),
                new Point(0, 1)
            )))
        );

        BigInteger extreme = cross(
            new Point(Long.MIN_VALUE, Long.MIN_VALUE),
            new Point(Long.MAX_VALUE, Long.MIN_VALUE),
            new Point(Long.MAX_VALUE, Long.MAX_VALUE)
        );
        System.out.println(
            "Extreme cross sign: " + extreme.signum()
        );

        check(sq.equals(jarvisOracle(square)),
            "sample oracle mismatch");
        verify(square, sq);

        Random random = new Random(425L);

        for (int t = 0; t < 2_100; t++) {
            int n = random.nextInt(17);
            ArrayList<Point> input = new ArrayList<>();

            for (int i = 0; i < n; i++) {
                input.add(new Point(
                    random.nextInt(15) - 7,
                    random.nextInt(15) - 7
                ));
            }

            List<Point> actual = hull(input);
            check(actual.equals(jarvisOracle(input)),
                "Jarvis mismatch trial=" + t);
            verify(input, actual);
        }

        for (int t = 0; t < 400; t++) {
            long x0 = random.nextInt(19) - 9;
            long y0 = random.nextInt(19) - 9;
            long dx = random.nextInt(7) - 3;
            long dy = random.nextInt(7) - 3;
            if (dx == 0 && dy == 0) dx = 1;

            ArrayList<Point> input = new ArrayList<>();
            int n = random.nextInt(15);

            for (int i = 0; i < n; i++) {
                long k = random.nextInt(19) - 9;
                input.add(new Point(
                    x0 + k * dx, y0 + k * dy
                ));
            }

            List<Point> actual = hull(input);
            check(actual.equals(jarvisOracle(input)),
                "collinear mismatch trial=" + t);
            check(actual.size() <= 2,
                "too many collinear hull vertices");
            verify(input, actual);
        }

        System.out.println("Random Jarvis: 2100 PASS");
        System.out.println("Collinear oracle: 400 PASS");
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 MonotoneChainHullDemo.java
java MonotoneChainHullDemo
```

**Deterministic output:**

```text
Square hull: [(0,0), (2,0), (2,2), (0,2)]
Square twiceArea: 8
Square area: 4
Collinear: [(-2,-2), (4,4)]
Singleton: [(5,-7)]
Empty: []
Triangle area: 0.5
Extreme cross sign: 1
Random Jarvis: 2100 PASS
Collinear oracle: 400 PASS
```


## 13. Component-by-Component Code Analysis

**Point/ORDER:** record stores exact `long` coordinates; the x-then-y comparator uses overflow-free comparisons. Deduplication relies on `Point.equals`.

**cross:** converts each coordinate to `BigInteger` before subtracting or multiplying; checks `signum` for left turn, right turn, or collinearity.

**hull:** handles 0, 1, 2 points after deduplication; both `lower` and `upper` pop when `cross<=0`; removes the last point of each chain before concatenating. All-collinear lines reduce to two endpoints.

**signedTwiceArea/exactArea:** shoelace computes an exact integer; divides by 2 and appends `.5` if needed. No `double` rounding.

**jarvisOracle:** starts at the lex-min point; at each step selects the next supporting edge via a different algorithm, preferring the farthest point on collinear ties. Complexity O(n*h), used to verify small test sets rather than replacing the main algorithm.

**verify:** checks CCW orientation, strict left turns, and that every input point lies to the left of or on every polygon edge. For line hulls, verifies every point lies on the segment itself (not just the infinite line).

**Random:** 2,100 general cases of 0..16 points with coordinates -7..7, plus 400 random collinear cases including duplicates/repeats. Finite probabilistic testing does not replace invariant proofs.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Forgetting to sort by x then y | Chains built in wrong order | Lexicographical `(x,y)` sort |
| Comparator using coordinate difference | Overflow and wrong order | `Long.compare` or standard long comparator |
| Skipping deduplication | Repeated points, zero-length edges | Deduplicate after sorting |
| Computing cross in `long` for arbitrary `long` coords | Overflow, potential sign flip | Convert to BigInteger before subtracting and multiplying |
| Popping only on `cross<0` | Retains edge-interior points | `<=0` when only extreme vertices are desired |
| Popping on `cross>=0` | Confuses left/right | Verify orientation sign convention |
| Scanning upper in the same direction as lower | Fails to build upper boundary | Scan in reverse |
| Merging without dropping shared endpoints | Duplicate corners | Pop last element of each chain before merging |
| Repeating start vertex at end when problem wants h points | Wrong vertex count | Return open cycle; polygon closes implicitly |
| Treating all-collinear points as a polygon | Wrong area/shape | Return two endpoints |
| Skipping n=0/1/2 checks | List index exceptions | Handle small sizes early |
| Computing shoelace in `long` without bounds | Overflow | Use BigInteger |
| Confusing `area2` with `area` | Result is doubled | `area=abs(area2)/2` |
| Using arbitrary epsilon on near-collinear `double` inputs | Misclassification | Robust predicate or specified tolerance |
| Testing only a single square | Misses duplicate, collinear, and extreme-bound bugs | Jarvis oracle and degenerate tests |

## 15. Exercises with Answers

**Exercise 1.** Convex hull of (0,0),(2,0),(2,2),(0,2),(1,1)? *Answer:* the four corners in CCW order.

**Exercise 2.** Cross((0,0),(2,0),(2,2))? *Answer:* +4, left turn.

**Exercise 3.** Cross((0,0),(2,0),(2,-2))? *Answer:* -4, right turn.

**Exercise 4.** Cross((0,0),(1,1),(3,3))? *Answer:* 0, collinear.

**Exercise 5.** Why must we sort first? *Answer:* to construct x-monotone chains in a consistent order.

**Exercise 6.** Why must we deduplicate? *Answer:* repeated coordinates do not create new extreme vertices.

**Exercise 7.** When do we pop? *Answer:* when cross of the last two vertices and the new point is <=0.

**Exercise 8.** Why also pop when cross=0? *Answer:* to drop intermediate points along a straight edge.

**Exercise 9.** Which direction does upper scan? *Answer:* right to left.

**Exercise 10.** Why drop the last element of each chain when merging? *Answer:* to avoid duplicating the two shared endpoints.

**Exercise 11.** Convex hull of (0,0),(1,0),(2,0)? *Answer:* [(0,0),(2,0)].

**Exercise 12.** Convex hull of one coordinate repeated 5 times? *Answer:* one point.

**Exercise 13.** Convex hull of an empty set? *Answer:* empty list.

**Exercise 14.** Why are total pops in one chain O(n)? *Answer:* each point is pushed once and popped at most once.

**Exercise 15.** Overall complexity of Andrew's algorithm? *Answer:* O(n log n) time, O(n) space.

**Exercise 16.** Area2 and area of a square hull of side 2? *Answer:* 8 and 4.

**Exercise 17.** Area of triangle (0,0),(1,0),(0,1)? *Answer:* 0.5.

**Exercise 18.** What does negative area2 mean? *Answer:* CW order for a non-degenerate simple polygon.

**Exercise 19.** Is `long` enough to compute cross for arbitrary `long` coordinates? *Answer:* no, differences and products can exceed signed `long`.

**Exercise 20.** Are edge-interior hull points returned? *Answer:* no, in this implementation.

**Exercise 21.** Does replacing `<=0` with `<0` always return all boundary points correctly? *Answer:* no; duplicates, ordering, and all-collinear cases must be handled separately.

**Exercise 22.** Which side of a CCW hull edge do all input points lie on? *Answer:* to the left of or directly on the edge.

**Exercise 23.** Why use Jarvis march for cross-checking? *Answer:* it uses a different control structure (supporting edge selection without two stacks).

**Exercise 24.** Should latitude/longitude coordinates be treated as a Euclidean plane by default? *Answer:* no; an appropriate reference model or map projection is needed.

## 16. Checklist and Takeaways

1. Clarify whether the problem wants extreme vertices only or all boundary points.
2. Remove duplicate coordinates after `(x,y)` sorting.
3. Never use overflow-prone coordinate subtractions in comparators or cross calculations.
4. Positive cross is left turn; negative is right turn; 0 is collinear.
5. Lower scans left-to-right, upper right-to-left; both pop on `cross<=0`.
6. Drop the last element of each chain before merging.
7. Ensure the hull is CCW, starts at lex-min, and does not repeat the start point.
8. Handle 0, 1, 2 points and all-collinear sets explicitly.
9. When computing area, use exact shoelace and divide by two.
10. Verify containment, strict convexity, and an independent oracle.

**Summary:** Andrew's algorithm sorts points and uses cross products to maintain two left-turning chains that merge into the convex hull. Total time is O(n log n) with O(n) space. Correctness relies on popped points never being extreme vertices; cross sign stability relies on **overflow-free arithmetic**.
