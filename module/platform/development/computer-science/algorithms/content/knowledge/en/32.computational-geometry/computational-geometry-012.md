# Degenerate Cases: Duplicate Points, Collinearity, Overlapping Edges

In **Computational Geometry**, many algorithms work on "normal" drawings yet fail on **degenerate configurations**: two coincident points, three collinear points, a zero-length segment, two segments lying on the same line and overlapping, a polygon with repeated vertices/edges, or all convex-hull input points lying on one line. These situations must be resolved with **exact definitions**, not with a "skip if weird" statement.

This lesson focuses on the three groups in the title: **duplicate points**, **collinearity**, and **overlapping edges**. Segment intersection classification, polygon simplicity checks, and convex hull construction illustrate how to design algorithms that never mishandle degeneracies. Includes a **complete Java 17+ program** using `BigInteger` for exact orientation signs on `long` coordinates, cross-checked against an independent test suite.

**Conventions used throughout:**

- Cartesian coordinate system, x increasing right, y increasing up.
- Point `P=(x,y)` has integer `long` coordinates.
- Segment `[A,B]` is a **closed segment**, including both endpoints; `[A,A]` is treated as a **point**.
- Two points are **coincident** when both x and y match; two input records with different IDs may share coordinates.
- Segment intersection is classified into four kinds: `NONE`, `TOUCH`, `PROPER`, `OVERLAP` as defined in Section 5.
- A polygon is supplied as a vertex list **without repeating the first vertex at the end**; the program closes the last edge back to the first automatically.
- The sign of `cross(A,B,C)` uses exact integer arithmetic; no epsilon is used to guess collinearity.

## 1. Degeneracies to Recognize

| Degeneracy | Example | Consequence if ignored |
| --- | --- | --- |
| Duplicate points | `P0=(2,3)`, `P2=(2,3)` | Extra hull vertices, zero-length edges, miscounting distinct positions |
| Point segment | `[A,A]` | Division by zero segment length |
| Three collinear points | `(0,0),(2,0),(4,0)` | No positive-area triangle; orientation equals 0 |
| Point on line extension | `A=(0,0),B=(4,0),P=(7,0)` | Cross equals 0, yet P is **not on the segment** |
| Touching segments | `[0,4]` and `[4,7]` on same axis | Exactly one point in common |
| Overlapping segments | `[0,6]` and `[3,9]` on same axis | Intersection is a **positive-length** segment |
| Backtracking edge | `(0,0)→(4,0)→(2,0)` | Two adjacent edges partially overlap; polygon is not simple |
| Collinear hull points | Many points on `y=x` | Minimal hull shrinks to two endpoints |

**Degeneracies are not always input errors.** For closed segment intersection, `[A,A]` is a valid segment even though it contains only one point. For a problem requiring non-degenerate triangles, three collinear vertices must be rejected. For a convex hull, returning one or two points is valid rather than forcing a polygon. Always establish **the output semantics** before implementing.

## 2. Duplicate Points: Geometric Value vs. Record Index

Given two points A=(ax,ay) and B=(bx,by):

```text
samePoint(A,B) <=> ax == bx AND ay == by
```

Example with three records:

```text
id0 -> (2,3)
id1 -> (5,7)
id2 -> (2,3)
```

There are **three records**, yet only **two distinct coordinates**. If counting input records, the count is 3; if counting distinct locations, the count is 2. If one coordinate appears k times, it forms **k(k−1)/2 duplicate record pairs**.

Do not deduplicate automatically in every problem:

- **Convex hull of a position set:** `HashSet<Point>` can safely merge identical coordinates.
- **Frequency counting or duplicate-pair problems:** keep counts or a frequency table.
- **Polygon vertex lists:** repeated vertices can create zero-length edges or self-touching, requiring an explicit validity policy.
- **Two segments `[A,A]`:** do not discard them if point-degenerate segments are allowed.

In Java, `record Point(long x,long y)` defines value-based `equals` on both components. With `double` coordinates, two "very close" points are not automatically equal; using an epsilon to merge points is a domain-specific data policy. The relation "distance ≤ epsilon" is **not transitive** (A close to B, B close to C, yet A not close to C), so never naively use it as `equals` in a Set/Map.

## 3. Collinearity: Exact Cross-Product Sign

For three ordered points A, B, C:

```text
AB = (bx-ax, by-ay)
AC = (cx-ax, cy-ay)

cross(A,B,C)
    = (bx-ax)*(cy-ay) - (by-ay)*(cx-ax)

orientation = sign(cross)

cross > 0: left turn / counterclockwise (CCW)
cross < 0: right turn / clockwise (CW)
cross = 0: collinear or degenerate case
```

If A≠B, `cross=0` means C lies on the **infinite line** through A and B. If A=B, vector AB is zero, so `cross=0` for **every C**; no unique directed line AB exists. If A=C, the second vector is zero as well.

### 3.1. Example

```text
A=(0,0), B=(4,0)

C=(2,3):  cross = 12 >0, CCW
C=(2,-3): cross = -12<0, CW
C=(2,0):  cross = 0, on segment AB
C=(7,0):  cross = 0, outside segment AB
```

**Cross=0 is insufficient to prove P lies on a segment.** Coordinates must also lie between the endpoints.

### 3.2. Triangle Area and Dangerous Divisions

Twice the signed area of triangle ABC is `cross(A,B,C)`. Geometric area is `abs(cross)/2`. When cross=0, the triangle has zero area and no 2D interior. Formulas for barycentric coordinates, circumcenters, or coordinate transforms that divide by a determinant must **check for a nonzero denominator first**.

Integer coordinates can produce `.5` areas; keep **twice the area as an integer** during comparisons to avoid unnecessary rounding.

### 3.3. Overflow Risks

Java snippet:

```java
long area2 = (bx-ax)*(cy-ay) - (by-ay)*(cx-ax);
```

is **unsafe** across the full `long` range. Even `bx-ax` can overflow before multiplying. Writing `BigInteger.valueOf(bx-ax)` is also wrong if `long` subtraction already overflowed.

The right approach converts **each coordinate** to `BigInteger` before subtracting:

```java
BigInteger dx = BigInteger.valueOf(bx)
        .subtract(BigInteger.valueOf(ax));
```

For `Long.MIN_VALUE` and `Long.MAX_VALUE`, differences can exceed signed 64-bit integers and products can reach 39 decimal digits. Section 9's code uses `BigInteger` for all differences and determinants; `signum()` returns -1/0/+1 accurately.

When floating-point inputs are nearly collinear, `double` can also flip signs due to cancellation between two large products. Do not add arbitrary epsilons for exact integer problems; for real-valued inputs, use **robust orientation predicates** matched to domain bounds and error requirements.

## 4. Zero-Length Segments and Point-on-Segment

Closed segment `[A,A]` is the **singleton point set** `{A}`. It has zero length, so parametric formulas dividing by AB's length or squared length cannot be applied without first checking A≠B.

```text
[A,A] intersects [C,D]
    <=> A lies on closed segment [C,D]

[A,A] intersects [C,C]
    <=> A == C
```

If they intersect, the intersection is **one point**, so its kind is `TOUCH`, never `PROPER` or `OVERLAP`.

### 4.1. Point-on-Segment Test Valid Even When A=B

P lies on `[A,B]` if and only if:

```text
cross(A,B,P) == 0

AND min(ax,bx) <= px <= max(ax,bx)
AND min(ay,by) <= py <= max(ay,by)
```

Cross=0 confirms P is on line AB whenever A≠B; the **bounding box** check prevents P from lying on an extension ray. When A=B, the bounding box shrinks to A alone, so P belongs to the segment only when P=A.

| Segment AB | P | Result |
| --- | --- | --- |
| (0,0)–(4,0) | (2,0) | true |
| (0,0)–(4,0) | (7,0) | false even though cross=0 |
| (0,0)–(4,0) | (2,1) | false |
| (3,3)–(3,3) | (3,3) | true |
| (3,3)–(3,3) | (3,4) | false even though cross=0 |

Never check only the x-interval while skipping y, or vice versa. Use `Math.min/Math.max` directly on `long` coordinates to avoid overflow-prone subtractions.

## 5. Classifying Segment Intersection: NONE, TOUCH, PROPER, OVERLAP

For **two closed segments** `[A,B]` and `[C,D]`, define four outcomes:

| Kind | Geometric meaning |
| --- | --- |
| `NONE` | The two segments share no points |
| `TOUCH` | Intersection is **exactly one point**, not in the interior of **both positive-length segments** |
| `PROPER` | Both segments have positive length, are non-collinear, and cross in the interior of **both** |
| `OVERLAP` | Intersection is a **segment of positive length**; both must lie on the same line |

Under this convention, two **coincident point segments** give `TOUCH`, not `OVERLAP`. A point segment lying in the middle of another segment also gives `TOUCH`, since a point segment has no 1D interior.

### 5.1. Same-Line Cases

Two non-degenerate segments on the same line can relate as:

```text
[0,6] and [8,10] -> NONE
[0,6] and [6,10] -> TOUCH at one point
[0,6] and [3,9]  -> OVERLAP on [3,6]
[0,6] and [1,4]  -> OVERLAP, one inside the other
[0,6] and [0,6]  -> OVERLAP, completely identical
```

An exact check compares intervals along the line in **lexicographical `(x,y)` order**:

```text
lo1=minLex(A,B), hi1=maxLex(A,B)
lo2=minLex(C,D), hi2=maxLex(C,D)

left=maxLex(lo1,lo2)
right=minLex(hi1,hi2)

left>right -> NONE
left=right -> TOUCH
left<right -> OVERLAP
```

**Precondition:** Both segments must be **non-degenerate** and **already verified to lie on the same line**. Then lexicographical order provides a consistent 1D ordering: along non-vertical lines x varies monotonically; along vertical lines x is constant and y varies monotonically. Never compare "overlapping x-intervals" before verifying collinearity.

Compare points with `Long.compare`, not subtraction `a.x-b.x` (which can overflow).

### 5.2. Branch Evaluation Order

1. If A=B, check whether A lies on `[C,D]`; return `TOUCH/NONE`.
2. If C=D, check whether C lies on `[A,B]`; return `TOUCH/NONE`.
3. Compute four orientation signs `o1=orient(A,B,C)`, `o2=orient(A,B,D)`, `o3=orient(C,D,A)`, `o4=orient(C,D,B)`.
4. If **all four equal 0**, both positive-length segments lie on the same line; compare intervals to return `NONE/TOUCH/OVERLAP`.
5. Otherwise, check if any endpoint has orientation 0 **and actually lies on the opposing segment**, returning `TOUCH`.
6. If `o1*o2<0 && o3*o4<0`, return `PROPER`.
7. Otherwise return `NONE`.

**Check collinearity before returning TOUCH just because an endpoint lies on the other segment.** Positive-length overlapping segments often contain each other's endpoints; stopping early would misclassify `OVERLAP`.

### 5.3. Example Table

| Segment 1 | Segment 2 | Kind |
| --- | --- | --- |
| (0,0)–(4,4) | (0,4)–(4,0) | `PROPER` |
| (0,0)–(4,0) | (4,0)–(4,3) | `TOUCH` |
| (0,0)–(6,0) | (3,0)–(9,0) | `OVERLAP` |
| (0,0)–(3,0) | (3,0)–(7,0) | `TOUCH` |
| (0,0)–(2,0) | (3,0)–(7,0) | `NONE` |
| (0,0)–(4,0) | (0,2)–(4,2) | `NONE` |
| (0,0)–(0,0) | (0,0)–(0,0) | `TOUCH` |
| (2,0)–(2,0) | (0,0)–(4,0) | `TOUCH` |

The naive formula `o1!=o2 && o3!=o4` fails on edge cases because 0 can occur when a point lies on the **extended line** outside the segment. Always combine orientation with bounding-box checks.

## 6. Overlapping Polygon Edges vs. 180-Degree Vertices

A polygon is an **ordered cyclic list of vertices**, not an unordered point set. Two consecutive edges can be collinear in two very different ways:

```text
(0,0) -> (2,0) -> (4,0)
```

Both edges continue **in the same direction**, sharing only endpoint (2,0). The middle vertex has a 180° angle, yet the two edges **do not overlap**. A simple polygon may contain such a vertex.

```text
(0,0) -> (4,0) -> (2,0)
```

The second edge **backtracks** along part of the first edge, creating an overlap from (2,0) to (4,0). That is an overlapping edge, not merely "collinear", and makes the boundary non-simple under this lesson's contract.

### 6.1. Last Vertex Repeating the First Vertex

Many formats write:

```text
(0,0),(4,0),(4,4),(0,4),(0,0)
```

The validator here expects a list **without repeating the first vertex at the end** because it automatically adds the closing edge from last to first. Keeping a trailing duplicate introduces a duplicate vertex and a zero-length edge, so the validator returns false. That **does not mean the geometric square isn't simple**; normalize the representation before calling.

### 6.2. Simple Polygon Validation Contract

The `isSimpleNonzeroPolygon` function requires:

- At least 3 vertices, **all coordinates distinct**, with no trailing duplicate of the first vertex.
- Nonzero twice signed area.
- Every pair of **adjacent** edges intersects only at **one shared endpoint** (`TOUCH`), never `OVERLAP`.
- Every pair of **non-adjacent** edges does not intersect (`NONE`).

It **allows 180° collinear vertices** as long as adjacent edges only meet at the vertex without overlapping. This checks **simplicity with nonzero area**, not **strict convexity**. Complexity is O(n²) across all edge pairs; for very large n, a sweep-line check can be used, though degeneracies still require explicit rules.

## 7. Convex Hull with Duplicates or All-Collinear Points

Andrew's monotone chain builds a **minimal convex hull**:

1. Deduplicate coordinates using a set.
2. Sort by ascending x, breaking ties by ascending y using `Long.compare`.
3. Build lower/upper hulls, popping middle points when `orientation<=0`.
4. Concatenate both halves and drop duplicated endpoints at the join.

The `<=0` policy **removes intermediate collinear points along hull edges**. If a problem requires keeping **all boundary points**, change the policy and handle the all-collinear case separately.

```text
[(0,0),(0,0),(1,1),(2,2),(3,3),(2,2)]
    -> hull [(0,0),(3,3)]

[] -> hull []
[(0,0),(0,0)] -> hull [(0,0)]
```

Never assume a hull always has ≥3 vertices. An empty set yields an empty hull; one distinct coordinate yields one point; all-collinear points yield **the two extreme endpoints**.

## 8. Crafting Dedicated Tests for Degeneracies

Independent random points in a wide grid **rarely** land collinearly and overlap by chance. To test thoroughly, construct **targeted configurations**:

| Test group | Target |
| --- | --- |
| Coincident / distinct point segments | `TOUCH`, `NONE` |
| Point segment on a longer segment | `TOUCH` |
| Parametric segments along the same line | `NONE`, `TOUCH`, `OVERLAP` |
| Transverse centered crossing pairs | `PROPER` |
| Pairs sharing one endpoint | `TOUCH`, or `OVERLAP` when collinear and backtracking |
| Long.MIN/MAX coordinates | Catching overflow |
| Empty, single-point, all-collinear hulls | Preventing always-polygon assumptions |
| Closed-loop duplicate, bow-tie, backtracking edges | Verifying non-simple boundary detection |

An **independent oracle** helps even further: the program below solves non-parallel line intersections using **rational parameters** to cross-check segment classification, and uses an independently expanded 3×3 determinant to verify cross products.

## 9. Complete Java 17+ Program

Filename: **DegenerateGeometryDemo.java**. Handles zero-length segments, coincident/overlapping segments, endpoints, degenerate hulls, and self-intersecting / edge-overlapping polygons. Also checks segment intersection symmetry under pair swapping and endpoint reversal.

```java
import java.math.BigInteger;
import java.util.*;

public class DegenerateGeometryDemo {
    record Point(long x, long y) {}
    enum Intersection { NONE, TOUCH, PROPER, OVERLAP }

    static BigInteger bi(long x) {
        return BigInteger.valueOf(x);
    }

    static BigInteger cross(Point a, Point b, Point c) {
        BigInteger ux = bi(b.x()).subtract(bi(a.x()));
        BigInteger uy = bi(b.y()).subtract(bi(a.y()));
        BigInteger vx = bi(c.x()).subtract(bi(a.x()));
        BigInteger vy = bi(c.y()).subtract(bi(a.y()));
        return ux.multiply(vy).subtract(uy.multiply(vx));
    }

    static int orientation(Point a, Point b, Point c) {
        return cross(a, b, c).signum();
    }

    static int compare(Point a, Point b) {
        int cx = Long.compare(a.x(), b.x());
        return cx != 0 ? cx : Long.compare(a.y(), b.y());
    }

    static boolean between(long first, long second, long value) {
        return Math.min(first, second) <= value
                && value <= Math.max(first, second);
    }

    static boolean onSegment(Point a, Point b, Point p) {
        return orientation(a, b, p) == 0
                && between(a.x(), b.x(), p.x())
                && between(a.y(), b.y(), p.y());
    }

    static Point minPoint(Point a, Point b) {
        return compare(a, b) <= 0 ? a : b;
    }

    static Point maxPoint(Point a, Point b) {
        return compare(a, b) >= 0 ? a : b;
    }

    // Intersection classification of CLOSED segments [a,b],[c,d].
    static Intersection classify(
            Point a, Point b, Point c, Point d) {
        Objects.requireNonNull(a, "a");
        Objects.requireNonNull(b, "b");
        Objects.requireNonNull(c, "c");
        Objects.requireNonNull(d, "d");

        // Zero-length segments are points.
        if (a.equals(b)) {
            return onSegment(c, d, a)
                    ? Intersection.TOUCH : Intersection.NONE;
        }
        if (c.equals(d)) {
            return onSegment(a, b, c)
                    ? Intersection.TOUCH : Intersection.NONE;
        }

        int o1 = orientation(a, b, c);
        int o2 = orientation(a, b, d);
        int o3 = orientation(c, d, a);
        int o4 = orientation(c, d, b);

        if (o1 == 0 && o2 == 0 && o3 == 0 && o4 == 0) {
            // Both nondegenerate segments lie on the same line.
            // Lexicographic point order is monotone along a line.
            Point left = maxPoint(minPoint(a, b), minPoint(c, d));
            Point right = minPoint(maxPoint(a, b), maxPoint(c, d));
            int relation = compare(left, right);
            if (relation > 0) return Intersection.NONE;
            if (relation == 0) return Intersection.TOUCH;
            return Intersection.OVERLAP;
        }

        if ((o1 == 0 && onSegment(a, b, c))
                || (o2 == 0 && onSegment(a, b, d))
                || (o3 == 0 && onSegment(c, d, a))
                || (o4 == 0 && onSegment(c, d, b))) {
            return Intersection.TOUCH;
        }
        if (o1 * o2 < 0 && o3 * o4 < 0) {
            return Intersection.PROPER;
        }
        return Intersection.NONE;
    }

    // Minimal hull: remove duplicate input points and intermediate
    // collinear points on each boundary edge.
    static List<Point> convexHull(List<Point> input) {
        Objects.requireNonNull(input, "input");
        Set<Point> distinct = new HashSet<>();
        for (Point p : input) {
            distinct.add(Objects.requireNonNull(p, "point"));
        }
        List<Point> points = new ArrayList<>(distinct);
        points.sort(DegenerateGeometryDemo::compare);
        if (points.size() <= 1) return List.copyOf(points);

        List<Point> lower = new ArrayList<>();
        for (Point p : points) {
            while (lower.size() >= 2
                    && orientation(
                            lower.get(lower.size() - 2),
                            lower.get(lower.size() - 1), p) <= 0) {
                lower.remove(lower.size() - 1);
            }
            lower.add(p);
        }

        List<Point> upper = new ArrayList<>();
        for (int i = points.size() - 1; i >= 0; i--) {
            Point p = points.get(i);
            while (upper.size() >= 2
                    && orientation(
                            upper.get(upper.size() - 2),
                            upper.get(upper.size() - 1), p) <= 0) {
                upper.remove(upper.size() - 1);
            }
            upper.add(p);
        }
        lower.remove(lower.size() - 1);
        upper.remove(upper.size() - 1);
        lower.addAll(upper);
        return List.copyOf(lower);
    }

    static BigInteger signedTwiceArea(List<Point> polygon) {
        if (polygon.size() < 3) return BigInteger.ZERO;
        BigInteger area2 = BigInteger.ZERO;
        for (int i = 0; i < polygon.size(); i++) {
            Point a = polygon.get(i);
            Point b = polygon.get((i + 1) % polygon.size());
            area2 = area2.add(
                    bi(a.x()).multiply(bi(b.y()))
                            .subtract(
                                    bi(a.y()).multiply(bi(b.x()))));
        }
        return area2;
    }

    // A simple polygon with nonzero area, distinct vertices,
    // no repeated closing vertex, and no edge overlap.
    // Straight (180-degree) consecutive vertices are allowed.
    static boolean isSimpleNonzeroPolygon(List<Point> polygon) {
        Objects.requireNonNull(polygon, "polygon");
        int n = polygon.size();
        if (n < 3) return false;
        Set<Point> unique = new HashSet<>();
        for (Point p : polygon) {
            if (!unique.add(Objects.requireNonNull(p, "point"))) {
                return false;
            }
        }
        if (signedTwiceArea(polygon).signum() == 0) {
            return false;
        }

        for (int i = 0; i < n; i++) {
            Point a = polygon.get(i);
            Point b = polygon.get((i + 1) % n);
            for (int j = i + 1; j < n; j++) {
                Point c = polygon.get(j);
                Point d = polygon.get((j + 1) % n);
                Intersection kind = classify(a, b, c, d);
                boolean adjacent = j == i + 1
                        || (i == 0 && j == n - 1);
                if (adjacent) {
                    if (kind != Intersection.TOUCH) return false;
                } else if (kind != Intersection.NONE) {
                    return false;
                }
            }
        }
        return true;
    }

    // Independent orientation oracle via expanded 3x3 determinant.
    static BigInteger oracleCross(Point a, Point b, Point c) {
        return bi(a.x()).multiply(
                        bi(b.y()).subtract(bi(c.y())))
                .add(bi(b.x()).multiply(
                        bi(c.y()).subtract(bi(a.y()))))
                .add(bi(c.x()).multiply(
                        bi(a.y()).subtract(bi(b.y()))));
    }

    static boolean oracleContains(Point a, Point b, Point p) {
        return oracleCross(a, b, p).signum() == 0
                && between(a.x(), b.x(), p.x())
                && between(a.y(), b.y(), p.y());
    }

    record Vector(BigInteger x, BigInteger y) {}

    static Vector difference(Point a, Point b) {
        return new Vector(
                bi(b.x()).subtract(bi(a.x())),
                bi(b.y()).subtract(bi(a.y())));
    }

    static BigInteger det(Vector a, Vector b) {
        return a.x().multiply(b.y())
                .subtract(a.y().multiply(b.x()));
    }

    // Independent oracle:
    // solve [a,b] and [c,d] by rational parameters t,u in [0,1].
    static Intersection rationalOracle(
            Point a, Point b, Point c, Point d) {
        if (a.equals(b)) {
            return oracleContains(c, d, a)
                    ? Intersection.TOUCH : Intersection.NONE;
        }
        if (c.equals(d)) {
            return oracleContains(a, b, c)
                    ? Intersection.TOUCH : Intersection.NONE;
        }

        Vector r = difference(a, b);
        Vector s = difference(c, d);
        Vector w = difference(a, c);
        BigInteger den = det(r, s);

        if (den.signum() == 0) {
            if (oracleCross(a, b, c).signum() != 0) {
                return Intersection.NONE;
            }
            Point low = maxPoint(minPoint(a, b), minPoint(c, d));
            Point high = minPoint(maxPoint(a, b), maxPoint(c, d));
            int cmp = compare(low, high);
            return cmp > 0 ? Intersection.NONE
                    : cmp == 0 ? Intersection.TOUCH
                    : Intersection.OVERLAP;
        }

        BigInteger tn = det(w, s);
        BigInteger un = det(w, r);
        if (den.signum() < 0) {
            den = den.negate();
            tn = tn.negate();
            un = un.negate();
        }

        if (tn.signum() < 0 || un.signum() < 0
                || tn.compareTo(den) > 0
                || un.compareTo(den) > 0) {
            return Intersection.NONE;
        }
        boolean strict = tn.signum() > 0 && un.signum() > 0
                && tn.compareTo(den) < 0
                && un.compareTo(den) < 0;
        return strict ? Intersection.PROPER : Intersection.TOUCH;
    }

    static Point smallPoint(Random rng) {
        return new Point(rng.nextInt(31) - 15,
                rng.nextInt(31) - 15);
    }

    static long coordinate(Random rng) {
        return switch (rng.nextInt(12)) {
            case 0 -> Long.MIN_VALUE;
            case 1 -> Long.MAX_VALUE;
            case 2 -> Long.MIN_VALUE + 1;
            case 3 -> Long.MAX_VALUE - 1;
            default -> rng.nextInt(41) - 20;
        };
    }

    static Point extremePoint(Random rng) {
        return new Point(coordinate(rng), coordinate(rng));
    }

    static int[] observed = new int[Intersection.values().length];

    static void checkSegments(
            Point a, Point b, Point c, Point d) {
        Intersection actual = classify(a, b, c, d);
        Intersection oracle = rationalOracle(a, b, c, d);
        if (actual != oracle
                || classify(c, d, a, b) != actual
                || classify(b, a, d, c) != actual) {
            throw new AssertionError(
                    "segment mismatch: "
                    + List.of(a, b, c, d)
                    + " actual=" + actual + " oracle=" + oracle);
        }
        observed[actual.ordinal()]++;
    }

    static void randomizedCrossCheck() {
        Random rng = new Random(20261110L);

        for (int i = 0; i < 3000; i++) {
            Point a = extremePoint(rng);
            Point b = extremePoint(rng);
            Point c = extremePoint(rng);
            BigInteger exact = cross(a, b, c);
            if (!exact.equals(oracleCross(a, b, c))
                    || !exact.equals(cross(b, c, a))
                    || !exact.equals(cross(a, c, b).negate())) {
                throw new AssertionError("orientation mismatch");
            }
        }

        for (int i = 0; i < 2000; i++) {
            checkSegments(extremePoint(rng), extremePoint(rng),
                    extremePoint(rng), extremePoint(rng));
        }

        // Collinear groups, including overlaps, touches and points.
        for (int i = 0; i < 2000; i++) {
            Point origin = smallPoint(rng);
            long dx = rng.nextInt(7) - 3;
            long dy = rng.nextInt(7) - 3;
            if (dx == 0 && dy == 0) dx = 1;
            long t1 = rng.nextInt(15) - 7;
            long t2 = rng.nextInt(15) - 7;
            long t3 = rng.nextInt(15) - 7;
            long t4 = rng.nextInt(15) - 7;
            Point a = new Point(origin.x() + dx * t1,
                    origin.y() + dy * t1);
            Point b = new Point(origin.x() + dx * t2,
                    origin.y() + dy * t2);
            Point c = new Point(origin.x() + dx * t3,
                    origin.y() + dy * t3);
            Point d = new Point(origin.x() + dx * t4,
                    origin.y() + dy * t4);
            checkSegments(a, b, c, d);
        }

        // Guaranteed proper crossing: two transverse centered edges.
        for (int i = 0; i < 1000; i++) {
            Point center = smallPoint(rng);
            long dx = rng.nextInt(9) - 4;
            long dy = rng.nextInt(9) - 4;
            if (dx == 0 && dy == 0) dx = 1;
            checkSegments(
                    new Point(center.x() - dx, center.y() - dy),
                    new Point(center.x() + dx, center.y() + dy),
                    new Point(center.x() - dy, center.y() + dx),
                    new Point(center.x() + dy, center.y() - dx));
        }

        // A common endpoint; sometimes also collinear.
        for (int i = 0; i < 1000; i++) {
            Point a = smallPoint(rng);
            Point b = smallPoint(rng);
            Point d = smallPoint(rng);
            checkSegments(a, b, b, d);
        }

        // Point-like segments, both equal and distinct.
        for (int i = 0; i < 1000; i++) {
            Point a = smallPoint(rng);
            Point c = i % 2 == 0 ? a : smallPoint(rng);
            Point d = i % 3 == 0 ? c : smallPoint(rng);
            checkSegments(a, a, c, d);
        }

        for (int i = 0; i < observed.length; i++) {
            if (observed[i] == 0) {
                throw new AssertionError(
                        "intersection class not covered: " + i);
            }
        }

        for (int i = 0; i < 600; i++) {
            int n = rng.nextInt(18);
            List<Point> input = new ArrayList<>();
            for (int j = 0; j < n; j++) {
                input.add(new Point(
                        rng.nextInt(21) - 10,
                        rng.nextInt(21) - 10));
            }
            List<Point> hull = convexHull(input);
            if (new HashSet<>(hull).size() != hull.size()
                    || !input.containsAll(hull)) {
                throw new AssertionError("duplicate or invented hull");
            }
            if (hull.size() >= 3) {
                if (signedTwiceArea(hull).signum() <= 0) {
                    throw new AssertionError("non-CCW hull");
                }
                for (int j = 0; j < hull.size(); j++) {
                    Point a = hull.get(j);
                    Point b = hull.get((j + 1) % hull.size());
                    for (Point p : input) {
                        if (oracleCross(a, b, p).signum() < 0) {
                            throw new AssertionError(
                                    "input point outside hull");
                        }
                    }
                }
            } else if (hull.size() == 2) {
                for (Point p : input) {
                    if (!oracleContains(
                            hull.get(0), hull.get(1), p)) {
                        throw new AssertionError("incorrect line hull");
                    }
                }
            } else if (input.size() > 0 && hull.size() != 1) {
                throw new AssertionError("missing point hull");
            }
        }

        System.out.println(
                "Random cross-check: PASS "
                + "(3000 triples, 7000 segment pairs, 600 hulls)");
        System.out.println(
                "Observed classes [NONE, TOUCH, PROPER, OVERLAP]: "
                + Arrays.toString(observed));
    }

    public static void main(String[] args) {
        Point o = new Point(0, 0);
        Point x = new Point(4, 0);
        Point top = new Point(2, 3);

        System.out.println(
                "Turn: " + orientation(o, x, top)
                + ", collinearOutside="
                + onSegment(o, x, new Point(7, 0)));

        System.out.println(
                "Duplicate points: " + classify(
                        o, o, o, o));

        System.out.println(
                "Point on segment: " + classify(
                        new Point(2, 0), new Point(2, 0),
                        o, x));

        System.out.println(
                "Distinct points: " + classify(
                        o, o, x, x));

        System.out.println(
                "Proper crossing: " + classify(
                        new Point(0, 0), new Point(4, 4),
                        new Point(0, 4), new Point(4, 0)));

        System.out.println(
                "Endpoint touch: " + classify(
                        o, x, x, new Point(4, 3)));

        System.out.println(
                "Collinear overlap: " + classify(
                        new Point(0, 0), new Point(6, 0),
                        new Point(3, 0), new Point(9, 0)));

        System.out.println(
                "Collinear touch: " + classify(
                        o, new Point(3, 0),
                        new Point(3, 0), new Point(7, 0)));

        System.out.println(
                "Collinear disjoint: " + classify(
                        o, new Point(2, 0),
                        new Point(3, 0), new Point(7, 0)));

        System.out.println(
                "Parallel disjoint: " + classify(
                        o, x,
                        new Point(0, 2), new Point(4, 2)));

        List<Point> candidates = List.of(
                new Point(0, 0), new Point(0, 0),
                new Point(1, 1), new Point(2, 2),
                new Point(3, 3), new Point(2, 2));
        System.out.println(
                "All-collinear hull: " + convexHull(candidates));

        System.out.println(
                "Empty hull: " + convexHull(List.of()));
        System.out.println(
                "Single-point hull: " + convexHull(
                        List.of(o, o)));

        List<Point> square = List.of(
                o, new Point(4, 0),
                new Point(4, 4), new Point(0, 4));
        List<Point> closedSquare = List.of(
                o, new Point(4, 0),
                new Point(4, 4), new Point(0, 4), o);
        List<Point> bowtie = List.of(
                o, new Point(4, 4),
                new Point(0, 4), new Point(4, 0));
        List<Point> overlappingEdge = List.of(
                o, new Point(4, 0),
                new Point(2, 0), new Point(2, 2),
                new Point(0, 2));
        List<Point> straightVertex = List.of(
                o, new Point(2, 0),
                new Point(4, 0), new Point(4, 4),
                new Point(0, 4));

        System.out.println(
                "Simple square: "
                + isSimpleNonzeroPolygon(square));
        System.out.println(
                "Repeated closing vertex accepted: "
                + isSimpleNonzeroPolygon(closedSquare));
        System.out.println(
                "Bowtie simple: "
                + isSimpleNonzeroPolygon(bowtie));
        System.out.println(
                "Overlapping-edge polygon simple: "
                + isSimpleNonzeroPolygon(overlappingEdge));
        System.out.println(
                "Straight boundary vertex simple: "
                + isSimpleNonzeroPolygon(straightVertex));

        Point min = new Point(Long.MIN_VALUE, Long.MIN_VALUE);
        Point maxX = new Point(Long.MAX_VALUE, Long.MIN_VALUE);
        Point maxY = new Point(Long.MIN_VALUE, Long.MAX_VALUE);
        BigInteger hugeCross = cross(min, maxX, maxY);
        System.out.println(
                "Long extremes: sign=" + hugeCross.signum()
                + ", decimalDigits="
                + hugeCross.toString().length());

        randomizedCrossCheck();
    }
}
```

## 10. Compiling, Running, and Verifying Output

Save the code to **DegenerateGeometryDemo.java** and use JDK 17 or higher:

```bash
javac DegenerateGeometryDemo.java
java DegenerateGeometryDemo
```

**Exact stdout of the program:**

```text
Turn: 1, collinearOutside=false
Duplicate points: TOUCH
Point on segment: TOUCH
Distinct points: NONE
Proper crossing: PROPER
Endpoint touch: TOUCH
Collinear overlap: OVERLAP
Collinear touch: TOUCH
Collinear disjoint: NONE
Parallel disjoint: NONE
All-collinear hull: [Point[x=0, y=0], Point[x=3, y=3]]
Empty hull: []
Single-point hull: [Point[x=0, y=0]]
Simple square: true
Repeated closing vertex accepted: false
Bowtie simple: false
Overlapping-edge polygon simple: false
Straight boundary vertex simple: true
Long extremes: sign=1, decimalDigits=39
Random cross-check: PASS (3000 triples, 7000 segment pairs, 600 hulls)
Observed classes [NONE, TOUCH, PROPER, OVERLAP]: [2600, 1763, 1427, 1210]
```

### 10.1. Interpreting the Output Lines

**Turn:** Triple (0,0)→(4,0)→(2,3) has sign +1 (left turn). Point (7,0), though collinear, lies outside the segment, so `collinearOutside=false`.

**Duplicate points:** Two point segments both at (0,0) share exactly one point → `TOUCH`.

**Point on segment:** Point segment at (2,0) lies on horizontal segment (0,0)–(4,0) → `TOUCH`.

**Distinct points:** Two distinct point segments (0,0) and (4,0) → `NONE`.

**Proper crossing:** Both diagonals cross in the interior of both segments → `PROPER`.

**Endpoint touch:** Two segments share only endpoint (4,0) → `TOUCH`.

**Collinear overlap:** Intersection on segment [(3,0),(6,0)] has positive length → `OVERLAP`.

**Collinear touch:** Two horizontal segments share only x=3 → `TOUCH`.

**Collinear disjoint:** Two segments on the same line have disjoint intervals → `NONE`.

**Parallel disjoint:** Two segments lie on y=0 and y=2 → `NONE`.

**All-collinear hull:** Duplicate and collinear input points reduce to the two extreme points (0,0) and (3,3).

**Empty hull / Single-point hull:** Result is `[]` or a single point, without fabricating fake polygons.

**Simple square:** The list of four square corners is a simple polygon with nonzero area.

**Repeated closing vertex accepted=false:** The API adds the closing edge automatically, so a trailing duplicate of the first vertex must be removed before calling. This is an **input format constraint**, not a geometric claim that the square is non-simple.

**Bowtie simple=false:** Non-adjacent edges of the bow-tie cross, so it is not simple.

**Overlapping-edge polygon simple=false:** The bottom edge runs from (0,0) to (4,0) and backtracks to (2,0), so adjacent edges overlap over positive length.

**Straight boundary vertex simple=true:** Two bottom edges advance consecutively through (0,0)→(2,0)→(4,0), sharing only the midpoint without overlapping.

**Long extremes:** Cross computed in BigInteger stays exact, with 39 decimal digits; `sign=1`.

**Random cross-check:** With seed 20261110, the program tests 3,000 triples including extreme coordinates, 7,000 segment pairs spanning random/collinear/crossing/shared-endpoint/point-segment groups, and 600 hull sets. The oracle does not simply repeat the four-sign check: it solves two lines using **rational parameters** to verify non-parallel crossings, and uses an expanded 3×3 determinant to verify cross. Every intersection class is hit at least once; any discrepancy throws `AssertionError`. With the fixed seed, the counts `[NONE,TOUCH,PROPER,OVERLAP]` are `[2600,1763,1427,1210]`, totaling 7,000.

## 11. Proof of Correctness

### 11.1. Point on Segment, Including Degenerate Segments

If P belongs to closed segment `[A,B]`, there exists t∈[0,1] such that P=A+t(B−A). Because AP=tAB, cross(AB,AP)=0; P's coordinates also lie within the endpoint box. Conversely, when A≠B, cross=0 forces AP parallel to AB; the box condition along an axis where AB is nonzero forces t∈[0,1]. When A=B, the box contains only A. Hence both conditions are necessary and sufficient.

### 11.2. Point Segments

If A=B, then `[A,B]={A}`. Its intersection with `[C,D]` is non-empty if and only if `onSegment(C,D,A)` is true. Then the intersection has **only one point**. Thus classifying as `TOUCH` is exact; otherwise `NONE`.

### 11.3. Collinear Non-Degenerate Segments

Two non-degenerate segments on the same line correspond to two closed intervals in lexicographical order. Their intersection is empty, a single point, or a positive-length interval depending on max(lower) vs. min(upper). The three branches match `NONE`, `TOUCH`, and `OVERLAP` exactly.

### 11.4. Non-Collinear Intersections

If they intersect at an endpoint, at least one boundary point lies on the opposing segment and `onSegment` detects it, returning `TOUCH`. If they cross in the interiors of both segments, the endpoints of each segment lie on strictly opposite sides of the other's line; hence `o1*o2<0 && o3*o4<0`. Conversely, two strictly opposite sign pairs guarantee a unique crossing in both interiors, returning `PROPER`. If both boundary and strict conditions fail, they do not intersect. Because point segments and collinear pairs were handled separately first, no case is missed.

### 11.5. Polygon Simplicity

In a cyclic list of distinct vertices, two adjacent edges share one endpoint; to avoid retracing the boundary, they may intersect only at that exact point. Two non-adjacent edges must not intersect at all to prevent self-crossings or self-touches. Nonzero area rules out cycles collapsing to a 1D figure. That defines the contract of `isSimpleNonzeroPolygon`, not a strict convexity check.

## 12. Complexity Analysis

With fixed 64-bit `long` coordinates, each BigInteger orientation has bounded operand bit lengths; the table below measures complexity in the number of points.

| Task | Time | Auxiliary Space |
| --- | --- | --- |
| Coordinate comparison, orientation | O(1) | O(1) |
| Point on segment | O(1) | O(1) |
| Classify two segments | O(1) | O(1) |
| Andrew's monotone chain hull | O(n log n) due to sort; O(n) stack | O(n) |
| Simple polygon check on k vertices | O(k²), compares all edge pairs | O(k) vertex Set |
| Shoelace on k vertices | O(k) | O(1) sum accumulator |

**Do not claim BigInteger is always O(1)** when coordinates have unbounded bit length: addition/subtraction/multiplication cost grows with bit count. For `long` inputs, intermediate sizes are bounded, so O(1) in n is appropriate.

## 13. Common Mistakes

1. Assuming two records with different IDs always have distinct coordinates.
2. Deduplicating before counting record totals or frequencies.
3. Comparing object references instead of coordinates when geometric equality is wanted.
4. Using a non-transitive epsilon as equality in a Set/Map.
5. Treating A=B as defining a standard directed line AB.
6. Using only cross=0 to conclude a point lies on a segment.
7. Checking only the coordinate box without checking cross=0.
8. Checking only the x-interval while skipping the y-interval.
9. Dividing by segment length when A=B.
10. Classifying two coincident point segments as OVERLAP.
11. Treating a point segment lying on a long segment as PROPER.
12. Assuming all collinear segment pairs intersect.
13. Assuming all collinear intersections are positive-length overlaps.
14. Returning TOUCH early before checking for collinear OVERLAP.
15. Comparing lexicographical intervals before verifying both segments lie on the same line.
16. Comparing `long` coordinates via subtraction, risking overflow.
17. Subtracting two `long`s before wrapping in BigInteger.
18. Multiplying `long`s before wrapping in BigInteger.
19. Using `double` near degeneracies without handling sign errors.
20. Using an arbitrary epsilon for exact integer problems.
21. Confusing a continuing 180° vertex with backtracking overlapping edges.
22. Forgetting to strip a trailing repeated start vertex per the polygon API contract.
23. Skipping adjacent edge checks and missing backtracking overlaps.
24. Checking only nonzero area and concluding a polygon is simple.
25. Treating three collinear vertices as a positive-area triangle.
26. Forgetting empty, one-point, and two-point hulls.
27. Not deduplicating when building a minimal convex hull.
28. Leaving ambiguous whether intermediate collinear hull edge points are kept or dropped.
29. Forgetting to drop duplicated endpoints when merging lower and upper hulls.
30. Using `o1!=o2 && o3!=o4` while ignoring orientation=0 cases.
31. Not verifying symmetry when swapping the two segments.
32. Not verifying invariance when reversing a segment's endpoints.
33. Generating only independent random tests that rarely hit collinear overlaps.
34. Not testing identical segments or single-point touches.
35. Not testing extreme signed `long` coordinates.
36. Assuming a validator returning false on a trailing repeated start vertex means a square is geometrically non-simple.
37. Applying a closed-segment algorithm directly to open-segment problems.
38. Having no independent oracle to cross-check degenerate branches.

## 14. Practice Exercises with Answers

**Exercise 1.** When are two integer points coincident?

**Answer:** When both their x and y coordinates match.

**Exercise 2.** How many distinct coordinates exist in the three records [(2,3),(5,7),(2,3)]?

**Answer:** 2.

**Exercise 3.** How many duplicate record pairs does a coordinate appearing k times form?

**Answer:** k(k−1)/2.

**Exercise 4.** If A=B, what is cross(A,B,C)?

**Answer:** 0 for all C, because AB is the zero vector.

**Exercise 5.** With A=(0,0), B=(4,0), P=(7,0), what is `onSegment`?

**Answer:** false even though all three points are collinear.

**Exercise 6.** With A=B=(3,4), P=(3,4), what is `onSegment`?

**Answer:** true.

**Exercise 7.** With A=B=(3,4), P=(3,5), what is `onSegment`?

**Answer:** false.

**Exercise 8.** Two point segments both at (0,0) fall into which intersection kind?

**Answer:** TOUCH.

**Exercise 9.** Two distinct point segments at (0,0) and (1,1)?

**Answer:** NONE.

**Exercise 10.** Point segment at (2,0) and segment [(0,0),(4,0)]?

**Answer:** TOUCH.

**Exercise 11.** Diagonals (0,0)–(4,4) and (0,4)–(4,0)?

**Answer:** PROPER.

**Exercise 12.** [(0,0),(6,0)] and [(3,0),(9,0)]?

**Answer:** OVERLAP on [(3,0),(6,0)].

**Exercise 13.** [(0,0),(3,0)] and [(3,0),(7,0)]?

**Answer:** TOUCH.

**Exercise 14.** [(0,0),(2,0)] and [(3,0),(7,0)]?

**Answer:** NONE.

**Exercise 15.** Two identical non-degenerate segments?

**Answer:** OVERLAP, not TOUCH.

**Exercise 16.** Two identical point segments?

**Answer:** TOUCH because the intersection does not have positive length.

**Exercise 17.** Proper crossing condition when non-collinear?

**Answer:** `o1*o2<0 && o3*o4<0`.

**Exercise 18.** Why test collinearity before checking endpoint touches?

**Answer:** Because overlapping segments can contain endpoints; returning TOUCH too early misses OVERLAP.

**Exercise 19.** When does comparing lexicographical intervals suffice to classify segment intersection?

**Answer:** Only after verifying both non-degenerate segments lie on the same line.

**Exercise 20.** Does `(0,0)→(2,0)→(4,0)` have overlapping edges?

**Answer:** No; the two edges share only one endpoint.

**Exercise 21.** Does `(0,0)→(4,0)→(2,0)` have overlapping edges?

**Answer:** Yes; they overlap from (2,0) to (4,0).

**Exercise 22.** Convex hull of [(0,0),(0,0),(1,1),(2,2),(3,3)]?

**Answer:** The two endpoints [(0,0),(3,3)].

**Exercise 23.** If there is only one distinct coordinate, how many points are in the hull?

**Answer:** 1.

**Exercise 24.** Why is `BigInteger.valueOf(bx-ax)` unsafe?

**Answer:** The `long` subtraction can overflow before conversion; convert each coordinate separately and subtract in BigInteger.

**Exercise 25.** Cost of the validator comparing all edge pairs of an n-vertex polygon?

**Answer:** O(n²).

**Exercise 26.** Is a polygon with nonzero area guaranteed to be simple?

**Answer:** No; non-adjacent edges can still cross or overlap.

**Exercise 27.** Does a 180° collinear vertex necessarily make a polygon non-simple?

**Answer:** No, if adjacent edges meet only at the endpoint without overlapping.

**Exercise 28.** Why generate targeted collinear test configurations?

**Answer:** Independent random tests rarely trigger exact overlapping edges; same-line cases must be built deliberately to cover those branches.

**Exercise 29.** If a problem specifies open segments, does endpoint touching count as intersecting?

**Answer:** No under open-segment definitions; the policy must be adjusted relative to closed-segment code.

**Exercise 30.** Which symmetry checks help catch segment intersection bugs?

**Answer:** Swapping the two segments and reversing endpoints must not change the intersection set or classification.

## 15. Pre-Application Checklist

- [ ] Decide whether point identity is by coordinates or by record ID.
- [ ] Fix closed vs. open segment convention and handle zero-length segments.
- [ ] Compute orientation exactly without dropping the 0 case.
- [ ] Distinguish collinearity from on-segment membership using the bounding box.
- [ ] Handle point segments before two positive-length segment checks.
- [ ] When collinear, distinguish disjoint, single-point touch, and positive-length overlap.
- [ ] When non-collinear, check boundary touches before strict crossing.
- [ ] In polygons, check adjacent edges for backtracking overlap.
- [ ] Normalize trailing duplicate start vertices in polygon vertex lists per contract.
- [ ] In convex hulls, handle 0/1/2 vertices and collinear edge-point policy.
- [ ] Use `Long.compare` and convert coordinates to BigInteger before subtracting/multiplying.
- [ ] Generate intentional degenerate tests and cross-check with an independent oracle.

## Conclusion

Duplicate points, collinearity, and overlapping edges are configurations that force geometric algorithms to be **explicitly defined and carefully implemented**. Zero cross product does not imply a point lies inside a segment; two collinear segments do not necessarily share an overlapping segment; and collinear adjacent polygon edges do not automatically make a polygon non-simple.

A reliable implementation clearly separates **point segments**, **single-point intersections**, and **positive-length overlaps**, while preserving arithmetic precision in orientation predicates. The Java 17 code in this lesson makes each boundary explicit and cross-checks it against independent oracles over thousands of test cases.
