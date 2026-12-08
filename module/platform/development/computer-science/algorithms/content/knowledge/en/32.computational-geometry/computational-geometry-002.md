# Cross Product and Orientation of Three Points

The **cross product** is a foundational operation in **Computational Geometry**. Given three ordered points A, B, and C, the sign of `cross(AB, AC)` tells whether the polyline A→B→C turns left, turns right, or is collinear. The same operation also helps compute triangle area, classify points by half-plane, test point-on-segment membership, intersect two segments, and build a *convex hull*.

**Lesson scope:** Focus on understanding the exact formula, sign semantics, and degenerate cases of **three-point** orientation. Segment intersection, polygon area, and convex hull are practical applications showing how this predicate is used; you do not need to understand them beforehand to learn the cross product definition.

**Conventions throughout:** Cartesian coordinate system with x increasing to the right and y increasing upward; three points examined **in order A, B, C**. Coordinates in Java are `long` integers, while all subtractions and multiplications for cross are performed using `BigInteger` to prevent overflow. Line segments are treated as **closed segments**, including both endpoints; A=B is a segment degenerating to a point. If a problem uses screen coordinates with y pointing downward or open segments, adjust the interpretation accordingly.

## 1. Definition: Vectors and Determinant

For two vectors in the plane:

```text
u = (ux, uy)
v = (vx, vy)

cross(u,v) = ux * vy - uy * vx
```

This operation is called the 2D cross product, though it **returns a signed scalar**, not a 2D vector. If u and v are embedded as 3D vectors with z-coordinate 0, the 3D cross product is the vector (0,0,cross(u,v)). The 2D scalar value is its z-component.

For three points:

```text
A = (ax, ay)
B = (bx, by)
C = (cx, cy)

AB = (bx-ax, by-ay)
AC = (cx-ax, cy-ay)

cross(A,B,C)
    = cross(AB, AC)
    = (bx-ax)*(cy-ay)
      - (by-ay)*(cx-ax)
```

Both vectors **originate at A**. Order must stay consistent: `cross(AB, AC)` has the **opposite sign** to `cross(AC, AB)`. One could replace AC with BC in `cross(AB,BC)` since AC=AB+BC and cross(AB,AB)=0, but defining via AB and AC makes turn direction clearer.

## 2. Sign Rules and Left/Right Position

| Cross product value | Turn direction A→B→C | Position of C relative to directed line A→B |
| --- | --- | --- |
| `cross>0` | Turn **left**, counterclockwise (CCW) | On the left |
| `cross<0` | Turn **right**, clockwise (CW) | On the right |
| `cross=0` | **Collinear** or degenerate | On line AB if A≠B |

Identifying "left/right" depends on the **direction A→B**, not solely on the y-coordinate of C. Going from B to A flips the side. The cross product gives the signed area, **not** a turn angle in degrees.

### 2.1. Hand-Calculating Three Cases

```text
A = (0,0), B = (4,0)

C1 = (2, 3):
cross = 4*3-0*2 = 12 > 0
=> CCW, left.

C2 = (2,-3):
cross = 4*(-3)-0*2 = -12 < 0
=> CW, right.

C3 = (8,0):
cross = 4*0-0*8 = 0
=> collinear.
```

**Note:** C3=(8,0) lies outside segment A(0,0)→B(4,0) even though cross=0. A cross product of 0 is insufficient to prove a point belongs to a **finite segment**.

### 2.2. Screen Coordinate Systems Where y Increases Downward

In many UI/bitmap image systems, a larger y means the point is **lower**. When flipping the y-axis from Cartesian y-up to screen y-down, **the determinant sign flips** if geometric coordinates are transformed accordingly. The same algebraic expression still computes correctly, but the visual CCW/CW interpretation on screen must match the axis convention.

Do not insert negative signs arbitrarily; document the problem's coordinate system clearly. For Cartesian x-right/y-up geometry, positive=left is the convention used in the program below.

## 3. Cross Product Equals Twice the Signed Area

Two vectors AB and AC form a parallelogram of area `|cross(A,B,C)|`. Triangle ABC is half of that shape:

```text
signedTwiceTriangleArea = cross(A,B,C)

triangleArea = abs(cross(A,B,C)) / 2
```

With integer coordinates, cross is always an integer, while the area can be an integer **or have a .5 fraction**. For example:

```text
A=(0,0), B=(1,0), C=(0,1)
cross=1
triangleArea=0.5
```

If you only compare areas or test collinearity, keep **twice the area** as an integer to avoid floating-point numbers. If you need to print exact area for integer coordinates, divide BigInteger by 2 and print suffix `.0` or `.5`; do not use integer division and drop the .5 part.

## 4. Important Algebraic Properties

**Swapping the two vectors flips the sign:**

```text
cross(u,v) = -cross(v,u)
cross(A,B,C) = -cross(A,C,B)
```

**Cyclic permutation of three points preserves the value:**

```text
cross(A,B,C) = cross(B,C,A) = cross(C,A,B)
```

**Translating all points by the same vector preserves the value:**

```text
cross(A+t, B+t, C+t) = cross(A,B,C)
```

Because both difference vectors B−A and C−A are unchanged.

**Scaling both axes by λ:**

```text
cross(λA, λB, λC) = λ² * cross(A,B,C)
```

If λ≠0, the sign is preserved. However, **reflecting one axis** is a transformation with a negative determinant, so it reverses turn orientation.

**When cross equals 0:** AB and AC are linearly dependent. If A≠B, C lies on line AB. If A=B, AB is the zero vector and cross=0 **for every C**; that is a degenerate case with no true direction AB to speak of left/right.

These sign-flip and cyclic-permutation identities are very useful for automated tests.

## 5. Point on a Line Segment

Given a **closed** segment [A,B], P lies on the segment if and only if:

1. `cross(A,B,P)=0`: P is collinear.
2. P lies inside the coordinate bounding box of the two endpoints, inclusive of boundaries:

```text
min(ax,bx) <= px <= max(ax,bx)
min(ay,by) <= py <= max(ay,by)
```

In summary:

```text
onSegment(A,B,P) =
    cross(A,B,P) == 0
    AND px is between ax and bx
    AND py is between ay and by
```

Example A=(0,0), B=(4,0):

| P | Cross | On segment? |
| --- | ---: | --- |
| (0,0) | 0 | Yes, endpoint |
| (2,0) | 0 | Yes, midpoint |
| (4,0) | 0 | Yes, endpoint |
| (5,0) | 0 | **No**, outside box |
| (2,1) | 4 | **No**, off line |
| (−1,0) | 0 | **No**, on extended ray |

**Degenerate segment:** If A=B, cross(A,B,P)=0 for all P; the bounding box contains only point A. Thus onSegment(A,A,P) is true if and only if P=A. There is no need to divide by segment length or compute a parameter t that could divide by 0.

**Infinite line vs. finite segment:** If a problem asks whether P lies on **line** AB with A≠B, cross=0 alone suffices. If it asks whether P lies on **segment** AB, checking the coordinate box is mandatory.

## 6. Segment–Segment Intersection Test

Consider two closed segments [A,B] and [C,D]. Compute:

```text
o1 = orientation(A,B,C)
o2 = orientation(A,B,D)
o3 = orientation(C,D,A)
o4 = orientation(C,D,B)
```

Each oi is only −1, 0, or +1.

### 6.1. Crossing in the Interior of Both Segments

When no endpoint is collinear with the other line, the two segments cross in their **interiors** when:

```text
o1*o2 < 0 AND o3*o4 < 0.
```

Meaning: C and D lie on opposite sides of line AB, and A and B lie on opposite sides of line CD.

### 6.2. Endpoint Touching and Collinear Overlap

The strict crossing condition **does not cover** endpoint touching or collinear overlap. Check the four special cases first:

```text
if o1 == 0 AND onSegment(A,B,C): true
if o2 == 0 AND onSegment(A,B,D): true
if o3 == 0 AND onSegment(C,D,A): true
if o4 == 0 AND onSegment(C,D,B): true

otherwise:
    o1*o2 < 0 AND o3*o4 < 0
```

This solution also supports degenerate (single-point) segments. **Do not** just write `o1!=o2 && o3!=o4` when 0s are present: an endpoint may be collinear with the **extended line** while lying outside the segment.

Examples:

| Segment AB | Segment CD | Intersect? |
| --- | --- | --- |
| (0,0)–(4,4) | (0,4)–(4,0) | true: crosses at (2,2) |
| (0,0)–(4,0) | (4,0)–(6,3) | true: endpoint touch |
| (0,0)–(6,0) | (3,0)–(10,0) | true: overlap |
| (0,0)–(2,0) | (3,0)–(5,0) | false: collinear but disjoint |
| (0,0)–(4,0) | (0,1)–(4,1) | false: parallel disjoint |
| (1,1)–(1,1) | (0,0)–(2,2) | true: one segment is a point on the other |

These functions return a **boolean indicating whether they intersect**, not the intersection coordinates. Computing exact intersection coordinates is a separate problem typically requiring fractions/solving parametric equations.

## 7. Application: Andrew's Monotone Chain Convex Hull

The convex hull is the smallest convex polygon containing a set of points. A popular O(n log n) algorithm:

1. Remove duplicates and sort points by ascending x, breaking ties by ascending y.
2. Scan left→right to build the **lower hull**.
3. Scan right→left to build the **upper hull**.
4. Whenever the last three points make a right turn or are **collinear** (cross≤0), drop the middle point.
5. Concatenate both halves and remove the duplicated endpoints.

Pseudocode:

```text
for each p in points sorted by (x,y):
    while lower has at least two points and
          cross(lower[-2],lower[-1],p) <= 0:
        remove the last point in lower
    append p to lower
```

The **≤0** policy means the algorithm removes collinear points **in the interior of hull edges**. If a problem requires keeping all boundary points, you must change the policy and handle the all-collinear case separately; do not merely flip `<` and assume every case works.

For example, the set [(0,0),(2,0),(2,2),(0,2),(1,1),(1,0),(0,0)] has minimal hull:

```text
[(0,0),(2,0),(2,2),(0,2)]
```

Interior point (1,1), edge-interior point (1,0), and duplicate (0,0) — none add extra vertices. The hull is in **CCW** order, starting from the leftmost point (and lowest y on ties).

When all points are **collinear**, the hull under this policy consists of **the two extreme endpoints**; if there is one distinct point, the hull has 1 element; an empty set produces 0 elements.

## 8. Application: Polygon Area via Shoelace

Given the vertices of a **simple polygon** (non-self-intersecting) in order around the boundary `P0,...,P(k−1)`:

```text
signedTwiceArea =
    SUM (xi*y(i+1) - yi*x(i+1))
    for i=0..k-1
    with P(k)=P0.

area = |signedTwiceArea|/2.
```

If vertices are CCW and y points up, signedTwiceArea is positive; reversing direction makes it negative.

For square [(0,0),(2,0),(2,2),(0,2)], the sum of determinants is 8, so the area is 4. The `signedTwicePolygonArea` function in the program uses BigInteger and can be applied to the hull.

**Do not** call |shoelace|/2 the geometric union area if edges cross; in that case the sum is a **signed algebraic area** where regions may cancel out. First, define what area means for a self-intersecting shape.

## 9. Overflow and Precision Issues

### 9.1. Overflow Can Happen at the Subtraction Step

A common expression that is **unsafe for arbitrary long coordinates**:

```java
long cross = (bx-ax)*(cy-ay) - (by-ay)*(cx-ax);
```

Not only can multiplication overflow, `bx−ax` itself can exceed the signed 64-bit range. Once overflow has occurred, wrapping the result in BigInteger cannot recover it:

```java
// Wrong when long subtraction has already overflowed:
BigInteger.valueOf(bx - ax)
```

Correct way:

```java
BigInteger dx = BigInteger.valueOf(bx)
        .subtract(BigInteger.valueOf(ax));
```

Then compute all multiplications and subtractions in BigInteger. The `orientation` function returns `cross.signum()`, always yielding −1, 0, or +1 without casting BigInteger back to long.

With three points near Long.MIN_VALUE/Long.MAX_VALUE, differences can reach `2^64−1`, exceeding long. The product can have **39 digits**. The program tests this case.

### 9.2. Floating-Point Error When Nearly Collinear

With `X=10^16`:

```text
A=(0,0)
B=(X,X-1)
C=(X+1,X)

cross(A,B,C)
    = X*X-(X-1)*(X+1)
    = 1 > 0
```

The exact mathematical sign is **positive** even though both products are around 10³². In `double`, consecutive integers around 10¹⁶ are no longer distinguishable and subtracting two huge products causes catastrophic cancellation, potentially rounding the result to 0. If that predicate determines a hull or segment intersection, this error can take the wrong branch.

For **integer** data, use exact integer arithmetic. Do not arbitrarily check `Math.abs(cross)<epsilon` and declare collinearity: that changes the problem definition. For **floating-point** data, robust orientation predicates and domain-aware error management are needed.

### 9.3. When Is long Still Acceptable?

If the problem bounds coordinates tightly enough, you can prove upper bounds on every difference, product, and final subtraction and use long. Integer (`int`) input coordinates **do not guarantee** that the product of two differences fits in `int`. The code uses BigInteger to avoid guessing bounds, at the cost of allocating arithmetic objects.

## 10. Correctness Proofs of the Three Predicates

**Orientation:** The determinant `D=ux*vy−uy*vx` is the signed area of the parallelogram. For non-degenerate vectors, D has the same sign as the sine of the directed angle from AB to AC. Positive corresponds to CCW in the standard coordinate system, negative to CW; D=0 when the vectors are linearly dependent.

**Point on segment:** If P=A+t(B−A) with 0≤t≤1, clearly cross=0 and P lies inside the coordinate box. Conversely, if A≠B, cross=0 forces AP=tAB for some t; the box condition along an axis where AB is nonzero forces 0≤t≤1. If A=B, the box contains only A. Thus combining cross=0 and the box is **necessary and sufficient**.

**Segment intersection:** When the two supporting lines are not parallel, if they cross at interior points of both segments, each pair of endpoints lies on opposite sides of the other line, so the orientation pairs have strictly opposite signs. Conversely, if both pairs have strictly opposite signs, the continuous segments must intersect internally. If they intersect at an endpoint or overlap collinearly, at least one endpoint lies on the other segment; the `onSegment` checks detect this correctly. Combining both groups is necessary and sufficient for **closed-segment** intersection.

**Convex hull:** After sorting, the monotone chain loop removes vertices that form a right turn or lie in the interior of a collinear edge, since they cannot be needed as extreme vertices on the convex boundary under the minimal-hull policy. Both halves built in opposite directions concatenate to form a CCW boundary containing all points. Each point is pushed/popped finitely many times, making the scan linear after sorting.

## 11. Complete Java 17 Implementation

The source file is **`CrossProductOrientationDemo.java`**. Cross, orientation, area, bounding box, and hull algorithms share the same conventions. Tests include **an expanded-determinant oracle distinct from the vector formula** and **a rational-parameter oracle for segment intersection**, so functions are not merely tested using their own logic. Closed segments and degenerate points are supported.


```java
import java.math.BigInteger;
import java.util.*;

public class CrossProductOrientationDemo {
    record Point(long x, long y) {}
    record Vector(BigInteger x, BigInteger y) {}

    static BigInteger bi(long value) {
        return BigInteger.valueOf(value);
    }

    static Vector vector(Point from, Point to) {
        Objects.requireNonNull(from, "from");
        Objects.requireNonNull(to, "to");
        return new Vector(
                bi(to.x()).subtract(bi(from.x())),
                bi(to.y()).subtract(bi(from.y())));
    }

    static BigInteger determinant(Vector u, Vector v) {
        return u.x().multiply(v.y())
                .subtract(u.y().multiply(v.x()));
    }

    // Exact signed twice-area of triangle (a,b,c).
    static BigInteger cross(Point a, Point b, Point c) {
        return determinant(vector(a, b), vector(a, c));
    }

    // +1 = CCW/left, -1 = CW/right, 0 = collinear.
    static int orientation(Point a, Point b, Point c) {
        return cross(a, b, c).signum();
    }

    static String turnName(Point a, Point b, Point c) {
        return switch (orientation(a, b, c)) {
            case 1 -> "COUNTERCLOCKWISE";
            case -1 -> "CLOCKWISE";
            default -> "COLLINEAR";
        };
    }

    static boolean withinBox(Point a, Point b, Point p) {
        return Math.min(a.x(), b.x()) <= p.x()
                && p.x() <= Math.max(a.x(), b.x())
                && Math.min(a.y(), b.y()) <= p.y()
                && p.y() <= Math.max(a.y(), b.y());
    }

    // CLOSED segment membership (including endpoints).
    static boolean onSegment(Point a, Point b, Point p) {
        return orientation(a, b, p) == 0
                && withinBox(a, b, p);
    }

    static boolean intersects(
            Point a, Point b, Point c, Point d) {
        int o1 = orientation(a, b, c);
        int o2 = orientation(a, b, d);
        int o3 = orientation(c, d, a);
        int o4 = orientation(c, d, b);

        if (o1 == 0 && onSegment(a, b, c)) return true;
        if (o2 == 0 && onSegment(a, b, d)) return true;
        if (o3 == 0 && onSegment(c, d, a)) return true;
        if (o4 == 0 && onSegment(c, d, b)) return true;
        return o1 * o2 < 0 && o3 * o4 < 0;
    }

    static BigInteger signedTwicePolygonArea(
            List<Point> polygon) {
        Objects.requireNonNull(polygon, "polygon");
        if (polygon.size() < 3) return BigInteger.ZERO;
        BigInteger sum = BigInteger.ZERO;
        for (int i = 0; i < polygon.size(); i++) {
            Point a = Objects.requireNonNull(
                    polygon.get(i), "polygon vertex");
            Point b = Objects.requireNonNull(
                    polygon.get((i + 1) % polygon.size()),
                    "polygon vertex");
            sum = sum.add(
                    bi(a.x()).multiply(bi(b.y()))
                            .subtract(
                                    bi(a.y()).multiply(bi(b.x()))));
        }
        return sum;
    }

    static String halfIntegerArea(BigInteger twiceArea) {
        BigInteger[] pair = twiceArea.abs()
                .divideAndRemainder(BigInteger.TWO);
        return pair[0] + (pair[1].signum() == 0 ? ".0" : ".5");
    }

    // Strict hull: exclude intermediate collinear boundary points.
    static List<Point> convexHull(List<Point> input) {
        Objects.requireNonNull(input, "points");
        Set<Point> unique = new HashSet<>();
        for (Point p : input) {
            unique.add(Objects.requireNonNull(p, "point"));
        }
        List<Point> sorted = new ArrayList<>(unique);
        sorted.sort(
                Comparator.comparingLong(Point::x)
                        .thenComparingLong(Point::y));
        if (sorted.size() <= 1) return List.copyOf(sorted);

        List<Point> lower = new ArrayList<>();
        for (Point p : sorted) {
            while (lower.size() >= 2
                    && orientation(
                            lower.get(lower.size() - 2),
                            lower.get(lower.size() - 1), p) <= 0) {
                lower.remove(lower.size() - 1);
            }
            lower.add(p);
        }

        List<Point> upper = new ArrayList<>();
        for (int i = sorted.size() - 1; i >= 0; i--) {
            Point p = sorted.get(i);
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

    // Independent 3x3 determinant expansion.
    static BigInteger triangleDeterminantOracle(
            Point a, Point b, Point c) {
        return bi(a.x()).multiply(
                        bi(b.y()).subtract(bi(c.y())))
                .add(bi(b.x()).multiply(
                        bi(c.y()).subtract(bi(a.y()))))
                .add(bi(c.x()).multiply(
                        bi(a.y()).subtract(bi(b.y()))));
    }

    static boolean oracleContains(Point a, Point b, Point p) {
        return triangleDeterminantOracle(a, b, p).signum() == 0
                && withinBox(a, b, p);
    }

    // Oracle uses rational segment parameters t and u.
    static boolean segmentOracle(
            Point a, Point b, Point c, Point d) {
        if (a.equals(b)) {
            return oracleContains(c, d, a);
        }
        if (c.equals(d)) {
            return oracleContains(a, b, c);
        }

        Vector r = vector(a, b);
        Vector s = vector(c, d);
        Vector w = vector(a, c);
        BigInteger denominator = determinant(r, s);

        if (denominator.signum() == 0) {
            if (triangleDeterminantOracle(a, b, c)
                    .signum() != 0) {
                return false;
            }
            return Math.max(Math.min(a.x(), b.x()),
                            Math.min(c.x(), d.x()))
                            <= Math.min(Math.max(a.x(), b.x()),
                                    Math.max(c.x(), d.x()))
                    && Math.max(Math.min(a.y(), b.y()),
                            Math.min(c.y(), d.y()))
                            <= Math.min(Math.max(a.y(), b.y()),
                                    Math.max(c.y(), d.y()));
        }

        BigInteger t = determinant(w, s);
        BigInteger u = determinant(w, r);
        if (denominator.signum() < 0) {
            denominator = denominator.negate();
            t = t.negate();
            u = u.negate();
        }
        return t.signum() >= 0 && t.compareTo(denominator) <= 0
                && u.signum() >= 0
                && u.compareTo(denominator) <= 0;
    }

    static long randomCoordinate(Random rng) {
        return switch (rng.nextInt(12)) {
            case 0 -> Long.MIN_VALUE;
            case 1 -> Long.MAX_VALUE;
            case 2 -> Long.MIN_VALUE + 1;
            case 3 -> Long.MAX_VALUE - 1;
            default -> rng.nextInt(41) - 20;
        };
    }

    static Point randomPoint(Random rng) {
        return new Point(
                randomCoordinate(rng),
                randomCoordinate(rng));
    }

    static void randomizedCrossCheck() {
        Random rng = new Random(20261110L);

        for (int trial = 0; trial < 2000; trial++) {
            Point a = randomPoint(rng);
            Point b = randomPoint(rng);
            Point c = randomPoint(rng);
            BigInteger actual = cross(a, b, c);
            BigInteger expected =
                    triangleDeterminantOracle(a, b, c);
            if (!actual.equals(expected)
                    || !actual.equals(cross(b, c, a))
                    || !actual.equals(cross(a, c, b).negate())) {
                throw new AssertionError(
                        "cross identity mismatch: " + trial);
            }
        }

        for (int trial = 0; trial < 2000; trial++) {
            Point a = randomPoint(rng);
            Point b = randomPoint(rng);
            Point c = randomPoint(rng);
            Point d = randomPoint(rng);
            boolean actual = intersects(a, b, c, d);
            boolean expected = segmentOracle(a, b, c, d);
            if (actual != expected) {
                throw new AssertionError(
                        "segment mismatch: " + trial
                        + " a=" + a + " b=" + b
                        + " c=" + c + " d=" + d);
            }
        }

        for (int trial = 0; trial < 500; trial++) {
            int count = rng.nextInt(17);
            List<Point> points = new ArrayList<>();
            for (int i = 0; i < count; i++) {
                points.add(new Point(
                        rng.nextInt(17) - 8,
                        rng.nextInt(17) - 8));
            }
            List<Point> hull = convexHull(points);
            if (new HashSet<>(hull).size() != hull.size()
                    || !points.containsAll(hull)) {
                throw new AssertionError("invalid hull vertices");
            }
            if (hull.size() >= 3) {
                if (signedTwicePolygonArea(hull).signum() <= 0) {
                    throw new AssertionError("non-CCW hull");
                }
                for (int i = 0; i < hull.size(); i++) {
                    Point a = hull.get(i);
                    Point b = hull.get((i + 1) % hull.size());
                    for (Point p : points) {
                        if (triangleDeterminantOracle(a, b, p)
                                .signum() < 0) {
                            throw new AssertionError(
                                    "point outside convex hull");
                        }
                    }
                }
            } else if (hull.size() == 2) {
                for (Point p : points) {
                    if (!oracleContains(
                            hull.get(0), hull.get(1), p)) {
                        throw new AssertionError(
                                "two-point hull not collinear");
                    }
                }
            } else if (!points.isEmpty()
                    && hull.size() != 1) {
                throw new AssertionError("empty hull with points");
            }
        }
        System.out.println(
                "Random cross-check: PASS "
                + "(2000 triples, 2000 segment pairs, 500 hulls)");
    }

    public static void main(String[] args) {
        Point a = new Point(0, 0);
        Point b = new Point(4, 0);
        Point left = new Point(2, 3);
        Point right = new Point(2, -3);
        Point far = new Point(8, 0);

        System.out.println(
                "Left turn: cross=" + cross(a, b, left)
                + ", orientation=" + turnName(a, b, left)
                + ", triangleArea="
                + halfIntegerArea(cross(a, b, left)));

        System.out.println(
                "Right turn: cross=" + cross(a, b, right)
                + ", orientation=" + turnName(a, b, right));

        System.out.println(
                "Far collinear: cross=" + cross(a, b, far)
                + ", onSegment=" + onSegment(a, b, far));

        System.out.println(
                "Boundary points: inside="
                + onSegment(a, b, new Point(2, 0))
                + ", outside="
                + onSegment(a, b, new Point(5, 0)));

        System.out.println(
                "Half-integer area: "
                + halfIntegerArea(cross(
                        a, new Point(1, 0), new Point(0, 1))));

        System.out.println(
                "Proper crossing: "
                + intersects(new Point(0, 0), new Point(4, 4),
                        new Point(0, 4), new Point(4, 0)));

        System.out.println(
                "Touching endpoint: "
                + intersects(new Point(0, 0), new Point(4, 0),
                        new Point(4, 0), new Point(6, 3)));

        System.out.println(
                "Overlapping collinear: "
                + intersects(new Point(0, 0), new Point(6, 0),
                        new Point(3, 0), new Point(10, 0)));

        System.out.println(
                "Parallel disjoint: "
                + intersects(new Point(0, 0), new Point(4, 0),
                        new Point(0, 1), new Point(4, 1)));

        System.out.println(
                "Collinear disjoint: "
                + intersects(new Point(0, 0), new Point(2, 0),
                        new Point(3, 0), new Point(5, 0)));

        System.out.println(
                "Point segment: "
                + intersects(new Point(1, 1), new Point(1, 1),
                        new Point(0, 0), new Point(2, 2)));

        List<Point> square = List.of(
                new Point(0, 0), new Point(2, 0),
                new Point(2, 2), new Point(0, 2),
                new Point(1, 1), new Point(1, 0),
                new Point(0, 0));
        List<Point> squareHull = convexHull(square);
        System.out.println(
                "Square hull: " + squareHull
                + ", area="
                + halfIntegerArea(signedTwicePolygonArea(
                        squareHull)));

        List<Point> collinear = List.of(
                new Point(0, 0), new Point(1, 1),
                new Point(2, 2), new Point(3, 3),
                new Point(3, 3));
        System.out.println(
                "Collinear hull: " + convexHull(collinear));

        Point e1 = new Point(Long.MIN_VALUE, Long.MIN_VALUE);
        Point e2 = new Point(Long.MAX_VALUE, Long.MIN_VALUE);
        Point e3 = new Point(Long.MIN_VALUE, Long.MAX_VALUE);
        BigInteger extremeCross = cross(e1, e2, e3);
        System.out.println(
                "Long extremes: sign=" + extremeCross.signum()
                + ", decimalDigits="
                + extremeCross.abs().toString().length());

        System.out.println(
                "Zero vector: " + turnName(
                        new Point(1, 1),
                        new Point(1, 1),
                        new Point(100, -100)));

        randomizedCrossCheck();
    }
}
```


### 11.2. Compiling and Running

Use JDK 17 or newer. Save the code to `CrossProductOrientationDemo.java`:

```bash
javac CrossProductOrientationDemo.java
java CrossProductOrientationDemo
```

**Exact stdout:**

```text
Left turn: cross=12, orientation=COUNTERCLOCKWISE, triangleArea=6.0
Right turn: cross=-12, orientation=CLOCKWISE
Far collinear: cross=0, onSegment=false
Boundary points: inside=true, outside=false
Half-integer area: 0.5
Proper crossing: true
Touching endpoint: true
Overlapping collinear: true
Parallel disjoint: false
Collinear disjoint: false
Point segment: true
Square hull: [Point[x=0, y=0], Point[x=2, y=0], Point[x=2, y=2], Point[x=0, y=2]], area=4.0
Collinear hull: [Point[x=0, y=0], Point[x=3, y=3]]
Long extremes: sign=1, decimalDigits=39
Zero vector: COLLINEAR
Random cross-check: PASS (2000 triples, 2000 segment pairs, 500 hulls)
```

### 11.3. Output Meaning and Verification

- **Left/Right:** Triples with cross=12 and −12 give left/right turns; triangle area is 6.
- **Far collinear:** cross=0, yet C lies outside segment AB; demonstrates why bounding-box checking is mandatory.
- **Boundary points:** A closed segment contains interior points and both endpoints, not points on the extended line.
- **Half-integer:** Unit right triangle has area 0.5; not rounded down to 0.
- **Proper crossing / touching / overlap:** All three intersection kinds are recognized; **parallel disjoint** and **collinear disjoint** return false.
- **Point segment:** A segment degenerating to point (1,1) still intersects a diagonal segment containing that point.
- **Square hull:** Removes duplicate points, interior points, and edge-interior points; the CCW cycle has area 4.
- **Collinear hull:** Retains exact extreme endpoints.
- **Long extremes:** Sign is computed accurately with a 39-digit result even though coordinate differences overflow long.
- **Zero vector:** The COLLINEAR label here reflects **a zero determinant of a degenerate triple** rather than a genuine directed line AB.

The test suite evaluates **2,000 point triples**, comparing cross against an independently expanded determinant formula as well as cyclic-permutation and sign-flip identities. Next, **2,000 segment pairs** are checked against a rational parametric intersection solver (t,u∈[0,1]), including parallel and degenerate cases. Finally, **500 convex hull point sets** are verified for unique vertices, membership in input, CCW order, and all input points lying on or inside every hull edge. If any condition fails, the program throws `AssertionError`; PASS is printed only when all checks succeed.

## 12. Complexity

Let n be the number of input points and h be the number of vertices on the convex hull.

| Task | Time | Auxiliary Space |
| --- | --- | --- |
| Cross/Orientation of three long points | O(1) BigInteger ops bounded by long bit-width | O(1) |
| Point on segment | O(1) | O(1) |
| Segment–segment intersection | O(1), finite number of orientations | O(1) |
| Andrew's convex hull | O(n log n) due to sort; two O(n) stack passes | O(n) |
| Shoelace of h-vertex polygon | O(h) | O(1) besides accumulator |

This analysis is **in terms of the number of points**, since fixed 64-bit `long` inputs bound the bit length of intermediate BigInteger operands in cross. For **unbounded** BigInteger coordinates, multiplication and subtraction costs depend on bit length and **bit complexity** must be analyzed separately.

## 13. Common Mistakes

1. Swapping B and C while keeping the same sign interpretation; cross flips sign.
2. Computing `cross(AC,AB)` and calling it `cross(AB,AC)`.
3. Thinking cross is a turn angle in degrees; it is a signed area.
4. Taking |cross| before determining CCW/CW, losing the sign.
5. Treating cross=0 as P belonging to segment AB; P may lie on the extension.
6. Checking only coordinate box bounds while omitting cross=0.
7. Checking only x without checking y for P on diagonal/vertical segments.
8. Failing to handle A=B; cross=0 for every P, yet only P=A lies on the segment.
9. Treating A=B as a well-defined directed line.
10. Forgetting y-down screen coordinates in graphics applications.
11. Using `int` for products of differences, overflowing even on moderate coordinates.
12. Subtracting two longs before wrapping in BigInteger; subtraction may overflow first.
13. Multiplying two longs before wrapping in BigInteger; the result has already overflowed.
14. Using double near collinearity without accounting for precision loss.
15. Choosing an arbitrary epsilon for integer data without mathematical justification.
16. Forgetting to divide |cross| by 2 when computing triangle area.
17. Using integer division by 2 and losing the .5 fraction of area.
18. Assuming two intersecting **lines** imply intersecting finite **segments**.
19. Checking only o1≠o2 and o3≠o4 while ignoring 0 cases outside segments.
20. Missing endpoint-touching intersections.
21. Missing collinear overlapping intersections.
22. Assuming two collinear segments always intersect even when their intervals are disjoint.
23. Treating two segments sharing an endpoint as non-intersecting because they "only touch".
24. Counting endpoint touch as intersection when the problem specifies **open** segments without adjusting conditions.
25. Building a hull without removing duplicate points; easily produces duplicate vertices.
26. Using `cross<0` vs. `<=0` for hulls without specifying whether collinear edge points are kept or dropped.
27. Failing to handle empty, single-point, two-point, or all-collinear hulls.
28. Forgetting to drop the two shared endpoints before concatenating lower and upper hulls.
29. Computing shoelace on a point list not ordered along the boundary cycle.
30. Treating |shoelace|/2 of a self-intersecting polygon as the union area of its regions.
31. Subtracting long coordinates inside a sort comparator; can overflow and break ordering.
32. Assuming positive cross always means C has a larger y than B; it depends on direction AB.
33. Reflecting one axis while assuming turn orientation stays unchanged.
34. Using cross sign alone to sort angles across a full 360° circle; the comparator may not be transitive.
35. Failing to test collinear triples and duplicate points.
36. Failing to test endpoint touches, overlaps, parallel disjoint, and degenerate segments.
37. Failing to test Long.MIN_VALUE/Long.MAX_VALUE even though the algorithm uses long.
38. Assuming BigInteger is O(1) for unbounded bit-length coordinates; bit complexity is needed.
39. Lacking an independent oracle to catch sign errors or segment intersection conditions.
40. Confusing point-in-non-degenerate-triangle with three collinear vertices: degenerate cases need explicit rules.

## 14. Practice Exercises with Answers

**Exercise 1.** Formula for cross of u=(ux,uy), v=(vx,vy)?

**Answer:** `ux*vy−uy*vx`.

**Exercise 2.** Orientation formula for triple A, B, C?

**Answer:** `(bx−ax)(cy−ay)−(by−ay)(cx−ax)`.

**Exercise 3.** A=(0,0), B=(4,0), C=(2,3): cross, orientation, and area?

**Answer:** Cross=12, CCW, area=6.

**Exercise 4.** Change C=(2,−3)?

**Answer:** Cross=−12, CW, area still 6.

**Exercise 5.** A=(0,0), B=(4,0), C=(8,0): on segment AB?

**Answer:** No; cross=0, but C is outside the bounding box.

**Exercise 6.** How does swapping B and C change cross?

**Answer:** Flips sign.

**Exercise 7.** Does cyclic permutation of A, B, C change the sign?

**Answer:** No, `cross(A,B,C)=cross(B,C,A)`.

**Exercise 8.** Does translating all three points by the same vector change cross?

**Answer:** No.

**Exercise 9.** Scaling both axes by λ≠0 changes cross how?

**Answer:** Multiplies by λ², sign stays the same.

**Exercise 10.** A=(0,0), B=(1,0), C=(0,1): area?

**Answer:** 0.5.

**Exercise 11.** What is needed besides cross=0 to test whether P lies on closed segment AB?

**Answer:** Two conditions ensuring P's coordinates lie between the endpoints along both x and y.

**Exercise 12.** If A=B=(3,4), P=(3,5), what are cross and onSegment?

**Answer:** Cross=0, onSegment=false because P≠A.

**Exercise 13.** Four orientation signs used to test intersection of segments AB and CD?

**Answer:** `orientation(A,B,C)`, `orientation(A,B,D)`, `orientation(C,D,A)`, `orientation(C,D,B)`.

**Exercise 14.** Condition for strict crossing at interior points when non-collinear?

**Answer:** `o1*o2<0 && o3*o4<0`.

**Exercise 15.** Do segments (0,0)–(4,0) and (4,0)–(6,3) intersect if closed?

**Answer:** Yes, sharing endpoint (4,0).

**Exercise 16.** Segments (0,0)–(6,0) and (3,0)–(10,0)?

**Answer:** Yes, overlapping on x∈[3,6].

**Exercise 17.** Segments (0,0)–(2,0) and (3,0)–(5,0)?

**Answer:** No, collinear but disjoint.

**Exercise 18.** What is the convex hull of the four corners of a square and its center point?

**Answer:** The four corners in CCW order; the center point is not a vertex.

**Exercise 19.** What does monotone chain dropping the middle point when the last three have cross<=0 mean?

**Answer:** Drops right turns and intermediate collinear edge points, keeping minimal convex vertices.

**Exercise 20.** All points lie on a single line, with at least two distinct points: how many vertices are on the hull?

**Answer:** Two extreme endpoints under the drop-middle policy.

**Exercise 21.** Time complexity to build the hull from n points?

**Answer:** O(n log n) due to sorting; the scan itself is O(n).

**Exercise 22.** What does shoelace compute?

**Answer:** The sum of consecutive edge determinants is **twice the signed area**; geometric area of a simple polygon is its absolute value divided by 2.

**Exercise 23.** Reversing vertex order of a square with area 4 changes signedTwiceArea how?

**Answer:** From +8 to −8 or vice versa; area remains 4.

**Exercise 24.** Why is BigInteger.valueOf(bx−ax) unsafe?

**Answer:** The long subtraction can overflow beforehand; wrap bx and ax separately then call subtract.

**Exercise 25.** With X=10^16, A=(0,0), B=(X,X−1), C=(X+1,X), exact cross?

**Answer:** 1; double can lose the small difference.

**Exercise 26.** Does positive cross always mean C has greater y than B?

**Answer:** No, because the sign measures left of the **directed line A→B**, not direct y comparison.

**Exercise 27.** Why is using cross(u,v)>0 alone as a full-circle angle comparator wrong?

**Answer:** The relation does not form a transitive total order; you must partition into half-planes/quadrants first.

**Exercise 28.** Does segment intersection via four orientations need boundary checks?

**Answer:** Yes, orientation=0 cases must be handled via `onSegment` before testing strictly opposite signs.

**Exercise 29.** Do two parallel non-collinear segments intersect?

**Answer:** No.

**Exercise 30.** Can a segment degenerating to a point intersect another segment?

**Answer:** Yes, when that point lies on the other segment.

## 15. Pre-Application Checklist

- [ ] Confirm x/y axes and A→B→C ordering.
- [ ] Use the exact `cross(AB,AC)` formula without unintended sign flips.
- [ ] Clearly define +1/−1/0 signs and zero-vector handling.
- [ ] If testing segment membership, include coordinate bounding box; if testing infinite line, omit it.
- [ ] If testing segment intersection, handle touches and overlaps per closed/open segment semantics.
- [ ] If building a hull, define whether intermediate collinear edge points are kept or dropped.
- [ ] If computing area, divide |cross| by 2 and do not lose the .5 fraction.
- [ ] Prove integer types do not overflow, or convert to BigInteger before subtracting.
- [ ] Test CCW, CW, collinear triples, duplicate points, and points outside segments.
- [ ] Test crossing, touching, overlapping, parallel, and degenerate segment pairs.
- [ ] Test very large coordinates and cross-check with an independent formula.

## Conclusion

**Orientation of three points** is determined by one determinant:

```text
cross(A,B,C)
    = (bx-ax)*(cy-ay) - (by-ay)*(cx-ax)

>0: left turn / CCW
<0: right turn / CW
=0: collinear or degenerate
```

This single sign check underpins many computational geometry techniques. However, keep four boundaries in mind: **collinearity differs from segment membership**, **segment intersection must handle boundary cases**, **orientation depends on point order and axis convention**, and **rounding or overflow can flip signs**. With long coordinates and Java 17, using BigInteger for coordinate differences and determinants preserves exact mathematical results.
