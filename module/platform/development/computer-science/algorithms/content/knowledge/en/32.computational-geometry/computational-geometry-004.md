# Segment–Segment Intersection

**Topic:** Computer Science Algorithms · Computational Geometry

## 1. The Geometric Problem and Meaning of Intersection

Given two **closed line segments** AB and CD in the coordinate plane. Each segment contains **both endpoints** and all points between them:

\[
AB=\{A+t(B-A)\mid 0\le t\le1\},
\qquad
CD=\{C+u(D-C)\mid 0\le u\le1\}.
\]

We need to determine the intersection of these two point sets. Even if the supporting lines of the two segments intersect, **the segments themselves do not necessarily intersect**: the intersection of the infinite lines may lie outside one or both segments.

The intersection of two closed line segments in the plane falls into only three categories:

1. **NONE:** no common points.
2. **POINT:** exactly one common point. This point may be an interior crossing of both segments, a shared endpoint, or an endpoint of one segment lying in the interior of the other.
3. **OVERLAP:** infinitely many common points along a **segment of positive length**; the two segments lie on the same line and their overlap is larger than a single point.

Geometric examples:

~~~text
Crossing at center:
A(0,0) --------- B(4,4)
C(0,4) --------- D(4,0)
Intersection: POINT (2,2)

Lying on the same line:
AB from (0,0) to (5,0)
CD from (2,0) to (7,0)
Intersection: OVERLAP [(2,0)..(5,0)]

Touching only at an endpoint:
AB from (0,0) to (2,0)
CD from (2,0) to (5,0)
Intersection: POINT (2,0)
~~~

This lesson presents an algorithm with **O(1) geometric checks** on two segments, based on the **cross product** and axis-aligned bounding box (AABB) filtering, returning one of the three kinds above. Because orientation is foundational to correctness, the Java 17 program uses **BigInteger** for exact computation on `long` integer inputs. For non-integer crossings, it returns **exact rational fractions** rather than double approximations.

**Single-point degenerate segments**, collinear segments, endpoints, negative coordinates, reversed endpoint orderings, and coordinates near `long` limits are all handled explicitly.

## 2. Points, Vectors, and Orientation

Points A=(Ax,Ay), B=(Bx,By). Vector AB=(Bx−Ax,By−Ay). For two vectors u=(ux,uy) and v=(vx,vy), the **2D cross product** is defined as a scalar:

\[
\operatorname{cross}(u,v)=u_xv_y-u_yv_x.
\]

For three points A, B, P:

\[
\boxed{
\operatorname{orient}(A,B,P)=
(B_x-A_x)(P_y-A_y)
-(B_y-A_y)(P_x-A_x)
}.
\]

This value is **twice the signed triangle area**, carrying relative position information of P with respect to the directed line A→B.

| Sign of orient(A,B,P) | Interpretation |
|---|---|
| Positive | P lies to the **left** of A→B (counterclockwise turn) |
| Negative | P lies to the **right** of A→B (clockwise turn) |
| Zero | A, B, P are algebraically **collinear** |

Swapping A and B flips the orientation sign. The sign does not depend on segment length: only on point order and collinearity.

Examples:
- A=(0,0), B=(4,0), P=(2,3): orient=4×3−0×2=**12>0**, P is on the left.
- A=(0,0), B=(4,0), P=(2,−3): orient=**−12<0**, P is on the right.
- A=(0,0), B=(4,0), P=(2,0): orient=**0**, three points are collinear.

### 2.1. Collinearity Does Not Imply On-Segment

With AB from (0,0) to (4,0), point P=(7,0) gives orient(A,B,P)=0 yet lies outside the segment.

Hence, **P lies on closed segment AB** if and only if:
1. orient(A,B,P)=0, and
2. P lies inside the bounding box of the two endpoints:

\[
\min(A_x,B_x)\le P_x\le\max(A_x,B_x),
\]

\[
\min(A_y,B_y)\le P_y\le\max(A_y,B_y).
\]

The bounding-box condition works alongside exact orientation, not as a replacement for it.

### 2.2. Why Compare Signs Instead of Multiplying Two Orientation Values?

To test whether P and Q lie on **strictly opposite sides** of line AB, compare signs:

~~~text
orient(A,B,P) > 0 and orient(A,B,Q) < 0
or vice versa
~~~

Once normalized to signum values in {−1,0,1}, checking `sign1*sign2<0` is safe. However, **never multiply two large determinants directly** to test signs: even when each determinant fits in `long`, their product can overflow.

The code uses a function returning only the **sign** via `BigInteger.signum` and checks for opposite signs.

## 3. Why Can long and double Break Geometry?

### 3.1. Overflow Immediately at Coordinate Subtraction

Two valid `long` coordinates:

~~~text
Ax = Long.MIN_VALUE
Bx = Long.MAX_VALUE
~~~

Yet the difference **Bx−Ax = 2^64−1** cannot be stored in `long`. Thus, writing:

~~~java
long dx = bx - ax; // can overflow
BigInteger corrected = BigInteger.valueOf(dx); // already too late
~~~

cannot recover the true value. You must **convert each coordinate to BigInteger before subtracting**:

~~~java
BigInteger dx = BigInteger.valueOf(bx)
        .subtract(BigInteger.valueOf(ax));
~~~

Beyond coordinate differences, the cross product of two differences can far exceed `long`. The code uses BigInteger for **every subtraction, multiplication, and addition** involved in orientation and intersection coordinates.

### 3.2. Using double and an Arbitrary Epsilon Threshold

A common implementation:

~~~text
if abs(cross) < EPS: treat as collinear
~~~

The issue is that an absolute EPS does not fit all coordinate scales. With very large inputs or nearly parallel lines, floating-point rounding can flip the sign of cross or merge distinct lines into collinearity. Moreover, `double` cannot represent all `long` integers distinctly.

For **integer coordinates**, BigInteger makes orientation signs and intersection classification **100% exact**. No EPS is needed for these predicates.

For **measured floating-point coordinates**, the problem is different: geometric error models, input precision, and potentially **robust/adaptive orientation predicates** are required. Never treat a magic EPS as a geometric proof.

## 4. Fast Rejection with Axis-Aligned Bounding Boxes (AABB)

The bounding box of AB is the Cartesian product of two intervals:

\[
[\min(A_x,B_x),\max(A_x,B_x)]
\times
[\min(A_y,B_y),\max(A_y,B_y)].
\]

If two bounding boxes **do not overlap along either the x-axis or y-axis**, then the two segments definitely **do not intersect**.

Necessary condition for intersection:

\[
\max(\min(A_x,B_x),\min(C_x,D_x))
\le
\min(\max(A_x,B_x),\max(C_x,D_x)),
\]

and the analogous condition along the y-axis.

For **closed** segments, equality is accepted because endpoints belong to the segments.

This is a **sufficient rejection filter**, not a sufficient condition to confirm intersection. For example:
- AB from (0,0) to (4,4).
- CD from (0,3) to (2,4).

Their bounding boxes overlap, yet the line through CD meets the line through AB outside the segment ranges, so the result is still **NONE**.

The code runs the AABB check first to avoid BigInteger work when axis intervals are already disjoint. `min/max` comparisons on `long` are safe even at type boundaries.

## 5. Proper Crossing in Segment Interiors

Let:

\[
o_1=\operatorname{sign}(\operatorname{orient}(A,B,C)),
\qquad
o_2=\operatorname{sign}(\operatorname{orient}(A,B,D)),
\]

\[
o_3=\operatorname{sign}(\operatorname{orient}(C,D,A)),
\qquad
o_4=\operatorname{sign}(\operatorname{orient}(C,D,B)).
\]

If **none of the signs is 0**, the two segments cross strictly at a point in the interior of both when:

\[
\boxed{o_1o_2<0\quad\land\quad o_3o_4<0}.
\]

Because:
- C and D lie on **opposite sides** of infinite line AB.
- A and B lie on **opposite sides** of infinite line CD.

For two non-degenerate segments without special collinear endpoints, this condition is necessary and sufficient for an intersection **in the relative interior** of each segment.

Example:
- AB=(0,0)→(4,4).
- CD=(0,4)→(4,0).

The two segments cross at **(2,2)**. Both orientation pairs change sign in each direction.

### 5.1. Crossing at Rational Coordinates

Even when all endpoints have integer coordinates, the intersection point need not have integer coordinates.

Example:
- AB=(0,0)→(4,4), line y=x.
- CD=(0,3)→(4,0), line y=3−3x/4.

Solving:

\[
x=3-\frac34x
\Longrightarrow
\frac74x=3
\Longrightarrow
x=\frac{12}{7},
\quad y=\frac{12}{7}.
\]

The exact result is **POINT (12/7,12/7)**, not (2,2) and not rounded to integer coordinates.

## 6. Endpoint Touches and T-Junctions

The strict crossing condition in Section 5 **misses** endpoint intersections because one of the orientations is 0.

For closed segments, **four** cases must be checked:

1. C is collinear and lies on segment AB.
2. D is collinear and lies on segment AB.
3. A is collinear and lies on segment CD.
4. B is collinear and lies on segment CD.

If any condition holds, the intersection contains at least the corresponding endpoint.

Example **endpoint touch**:
- AB=(0,0)→(4,0).
- CD=(4,0)→(5,3).
- Result POINT (4,0).

Example **T-junction**:
- AB=(0,0)→(4,0).
- CD=(2,0)→(2,3).
- Result POINT (2,0).

Both cases have the same type **POINT**, since the intersection set contains exactly one point. If another problem needs to distinguish strict crossing from touching, you can keep separate labels like **CROSS_INTERIOR** or **TOUCH_ENDPOINT**, provided conventions are explicitly defined. This lesson's API returns one general geometric category POINT.

**Check order matters:** handle **collinear overlap** before returning an endpoint touch. If two segments share an interval, an endpoint may also lie on the other segment, yet the true intersection is **OVERLAP**, not POINT.

## 7. Collinear Segments: Distinguishing a Point from a Shared Segment

If all four orientations o1, o2, o3, o4 equal 0, the two segments lie on the same line (including compatible interpretations when one or both degenerate into a point). We must find the **intersection of two intervals** along that line.

A simple approach requiring no division and unaffected by vertical lines: **sort endpoints in lexicographical order of (x,y)**:
- The point with smaller x comes first.
- If x values are equal, the point with smaller y comes first.

For points on the same line:
- If the line is non-vertical, x varies monotonically along the line; sorting by (x,y) orders points along the segment.
- If the line is vertical, all x are equal and y varies monotonically; comparing y suffices.
- If a segment is a single point, its left and right ends in this ordering coincide.

Let:
- lo1=minLex(A,B), hi1=maxLex(A,B).
- lo2=minLex(C,D), hi2=maxLex(C,D).

Intersection:

\[
lo=\max_{\mathrm{lex}}(lo_1,lo_2),\qquad
hi=\min_{\mathrm{lex}}(hi_1,hi_2).
\]

There are three outcomes:
- **lo>hi:** disjoint intervals → NONE.
- **lo=hi:** share only one point → POINT (lo).
- **lo<hi:** share a segment of positive length → OVERLAP [lo..hi].

### 7.1. Horizontal, Vertical, and Negative-Slope Segments

Horizontal example:
- AB=(0,0)→(5,0).
- CD=(2,0)→(7,0).
- Common part is **[(2,0)..(5,0)]**.

Vertical example:
- AB=(0,0)→(0,5).
- CD=(0,2)→(0,7).
- Common part is **[(0,2)..(0,5)]**.

Negative-slope example:
- AB=(0,5)→(5,0).
- CD=(2,3)→(8,−3).
- Common part is **[(2,3)..(5,0)]**.

Lexicographical (x,y) ordering still works on lines with negative slope, even though y decreases as x increases.

### 7.2. Collinear but Non-Overlapping

AB=(0,0)→(1,0) and CD=(3,0)→(4,0): all four points lie on y=0, but the intervals do not overlap. Result **NONE**.

AB=(0,0)→(2,0) and CD=(2,0)→(5,0): lo=hi=(2,0), so the result is **POINT (2,0)**, not OVERLAP.

## 8. Degenerate Segments and Easily Missed Cases

A **degenerate segment** has coincident endpoints. Geometrically, it is a **singleton point set**.

Cases:
- One segment is point P, the other contains P → POINT (P).
- One segment is point P, the other does not contain P → NONE.
- Both are the same point P → POINT (P).
- Both are distinct points → NONE.

Because orient(A,A,P)=0 for **every** P, relying on only one pair of orientations anchored at a degenerate segment can falsely conclude collinearity.

Therefore the algorithm uses all **four orientations**, checks **AABB**, and then tests point-on-segment conditions. When all four orientations are 0, lexicographical (x,y) interval intersection still handles degenerate segments correctly.

Examples:
- AB=(2,0)→(2,0); CD=(0,0)→(4,0) → **POINT (2,0)**.
- AB=(5,0)→(5,0); CD=(0,0)→(4,0) → **NONE**.
- AB=(1,1)→(1,1); CD=(1,1)→(1,1) → **POINT (1,1)**.
- AB=(1,1)→(1,1); CD=(2,2)→(2,2) → **NONE**.

Never base the core algorithm on slopes (By−Ay)/(Bx−Ax): the denominator can be 0 for vertical or degenerate segments. Cross-product orientation avoids that division.

## 9. Exact Intersection Coordinates via Parameters and Rational Numbers

When two segments **cross strictly** and are not parallel, we know the unique intersection point belongs to both segments. Let:

\[
r=B-A,\qquad s=D-C.
\]

A point on the first line is:

\[
P=A+tr.
\]

On the second line:

\[
P=C+us.
\]

From A+tr=C+us, take the cross product with s:

\[
t\operatorname{cross}(r,s)=\operatorname{cross}(C-A,s).
\]

Because the lines are not parallel, \(\operatorname{cross}(r,s)\ne0\). Thus:

\[
\boxed{
t=\frac{\operatorname{cross}(C-A,s)}
        {\operatorname{cross}(r,s)}
}.
\]

Let:

\[
den=\operatorname{cross}(r,s),\qquad
tNum=\operatorname{cross}(C-A,s).
\]

Intersection coordinates:

\[
\boxed{
P_x=\frac{A_x\cdot den+r_x\cdot tNum}{den},
\quad
P_y=\frac{A_y\cdot den+r_y\cdot tNum}{den}.
}
\]

Every term in the numerators and denominators is an **integer** if the input coordinates are integers. Thus, to represent P exactly, simply store a rational number (num,den) and normalize:
- If den is negative, negate both num and den.
- Reduce num/den by gcd(|num|,den).
- Ensure den is positive.
- If num=0, normalize to 0/1.
- If den=1, it may be displayed as an integer.

### 9.1. Do Not Use Integer Division for Coordinates

If P=(12/7,12/7), integer division 12/7 produces 1 and discards precision. Using `double` yields 1.714285714..., which is approximate. Storing BigInteger fractions keeps the result **exact** and allows comparing two rational intersection points without epsilon.

### 9.2. Intersection at an Endpoint

When the intersection is already a known endpoint, there is no need to solve two line equations. Return the integer coordinates directly as fractions with denominator 1. This also avoids calling the line-crossing formula on collinear cases (den=0).

### 9.3. Extreme long Coordinates

Take the two diagonals of the square spanning extreme coordinate bounds:
- A=(Long.MIN_VALUE,Long.MIN_VALUE).
- B=(Long.MAX_VALUE,Long.MAX_VALUE).
- C=(Long.MIN_VALUE,Long.MAX_VALUE).
- D=(Long.MAX_VALUE,Long.MIN_VALUE).

Since Long.MIN_VALUE + Long.MAX_VALUE = −1, the exact intersection is **(−1/2,−1/2)**.

Even though each input coordinate fits in `long`, the difference Bx−Ax and the determinants overflow `long`. Because the program converts to BigInteger **before subtracting**, it outputs:

~~~text
Extreme long crossing: POINT (-1/2,-1/2)
~~~

## 10. Complete Classification Procedure

A safe procedure returning the exact intersection type:

~~~text
intersect(AB,CD):
    if AABB(AB) and AABB(CD) do not overlap:
        return NONE

    o1 = sign(orient(A,B,C))
    o2 = sign(orient(A,B,D))
    o3 = sign(orient(C,D,A))
    o4 = sign(orient(C,D,B))

    if o1=o2=o3=o4=0:
        sort endpoints of each segment by lex(x,y)
        lo = max(lower endpoints)
        hi = min(upper endpoints)
        if lo>hi: return NONE
        if lo=hi: return POINT(lo)
        return OVERLAP([lo..hi])

    if C on AB: return POINT(C)
    if D on AB: return POINT(D)
    if A on CD: return POINT(A)
    if B on CD: return POINT(B)

    if o1 and o2 have strict opposite signs
       and o3 and o4 have strict opposite signs:
        compute exact rational line intersection
        return POINT(intersection)

    return NONE
~~~

**Do not swap the order of "collinear" and "endpoint on other segment"** if you want to distinguish OVERLAP. A collinear overlap often has one or more endpoints lying on the opposing segment; the interval intersection must be computed first.

### 10.1. Why Is This Partition Correct for All Cases?

- If the bounding boxes are disjoint, no common point can exist: returning NONE is safe.
- If all four orientations are 0, the segments share a supporting line (or are degenerate point configurations) and can be checked by lexicographical interval intersection, returning NONE, POINT, or OVERLAP matching the intersection set size.
- If an endpoint lies on the opposing segment outside the collinear case, that endpoint is the unique common point; non-collinear segments cannot share a positive-length segment.
- If no endpoint lies on the opposing segment yet both orientation pairs have strictly opposite signs, the segment intersection theorem guarantees a crossing in the interior of both segments.
- If all conditions above fail, no common point can remain: return NONE.

This partition covers touching, proper crossing, collinearity, parallelism, and degenerate segments.

### 10.2. Useful Invariants

1. **Symmetry:** intersect(AB,CD) equals intersect(CD,AB).
2. **Reversal:** replacing AB with BA or CD with DC does not alter the intersection geometry.
3. **Accuracy:** if POINT is returned, those coordinates lie on both segments.
4. **Maximality:** if OVERLAP is returned, both endpoints of the shared segment lie on both segments and no common point lies outside the returned interval.
5. **Closedness:** touching at an endpoint counts as an intersection.
6. **Normalization:** OVERLAP endpoints are sorted ascending by (x,y), and fractions have positive reduced denominators.

The first two invariants are particularly effective for **property-based testing**. To compare results cleanly across different endpoint orderings, normalize OVERLAP endpoints and fractions as done in the code.

## 11. Complete Java 17: NONE, POINT, OVERLAP

Save file **SegmentIntersectionDemo.java**. The code uses:
- Java records **Point**, **Segment**, **Rational**, **RationalPoint**, and **Result**.
- BigInteger for orientation signs and intersection arithmetic.
- Long.compare and Math.min/max for endpoint/bounding-box comparisons, avoiding overflow-prone `long` subtractions.
- Overlapping subsegments returned as **two integer endpoints** sorted lexicographically.
- Single-point crossings in reduced rational coordinates.
- No EPS; input coordinates are **`long` integers**.
- Classification of degenerate points and closed segments.

~~~java
import java.math.BigInteger;
import java.util.Objects;

public final class SegmentIntersectionDemo {
    private SegmentIntersectionDemo() {
    }

    public enum Kind {
        NONE, POINT, OVERLAP
    }

    public record Point(long x, long y) {
        @Override
        public String toString() {
            return "(" + x + "," + y + ")";
        }
    }

    public record Segment(Point from, Point to) {
        public Segment {
            Objects.requireNonNull(from, "from");
            Objects.requireNonNull(to, "to");
        }
    }

    public record Rational(
            BigInteger numerator, BigInteger denominator) {
        public Rational {
            Objects.requireNonNull(numerator, "numerator");
            Objects.requireNonNull(denominator, "denominator");

            if (denominator.signum() == 0) {
                throw new IllegalArgumentException(
                        "Denominator cannot be zero");
            }
            if (denominator.signum() < 0) {
                numerator = numerator.negate();
                denominator = denominator.negate();
            }

            BigInteger divisor = numerator.gcd(denominator);
            numerator = numerator.divide(divisor);
            denominator = denominator.divide(divisor);
        }

        public static Rational whole(long value) {
            return new Rational(
                    BigInteger.valueOf(value), BigInteger.ONE);
        }

        @Override
        public String toString() {
            if (denominator.equals(BigInteger.ONE)) {
                return numerator.toString();
            }
            return numerator + "/" + denominator;
        }
    }

    public record RationalPoint(Rational x, Rational y) {
        public RationalPoint {
            Objects.requireNonNull(x, "x");
            Objects.requireNonNull(y, "y");
        }

        public static RationalPoint from(Point p) {
            return new RationalPoint(
                    Rational.whole(p.x()),
                    Rational.whole(p.y()));
        }

        @Override
        public String toString() {
            return "(" + x + "," + y + ")";
        }
    }

    public record Result(
            Kind kind, RationalPoint point, Segment overlap) {
        public Result {
            Objects.requireNonNull(kind, "kind");
            switch (kind) {
                case NONE -> {
                    if (point != null || overlap != null) {
                        throw new IllegalArgumentException(
                                "NONE cannot carry geometry");
                    }
                }
                case POINT -> {
                    if (point == null || overlap != null) {
                        throw new IllegalArgumentException(
                                "POINT requires exactly one point");
                    }
                }
                case OVERLAP -> {
                    if (point != null || overlap == null) {
                        throw new IllegalArgumentException(
                                "OVERLAP requires a segment");
                    }
                }
            }
        }

        public static Result none() {
            return new Result(Kind.NONE, null, null);
        }

        public static Result at(RationalPoint p) {
            return new Result(Kind.POINT, p, null);
        }

        public static Result along(Segment segment) {
            return new Result(Kind.OVERLAP, null, segment);
        }

        @Override
        public String toString() {
            return switch (kind) {
                case NONE -> "NONE";
                case POINT -> "POINT " + point;
                case OVERLAP -> "OVERLAP ["
                        + overlap.from() + ".." + overlap.to() + "]";
            };
        }
    }

    private static BigInteger bi(long value) {
        return BigInteger.valueOf(value);
    }

    // Sign of twice the signed area of triangle ABC.
    public static int orientation(Point a, Point b, Point c) {
        BigInteger abx = bi(b.x()).subtract(bi(a.x()));
        BigInteger aby = bi(b.y()).subtract(bi(a.y()));
        BigInteger acx = bi(c.x()).subtract(bi(a.x()));
        BigInteger acy = bi(c.y()).subtract(bi(a.y()));

        return abx.multiply(acy)
                .subtract(aby.multiply(acx))
                .signum();
    }

    // Uses only min/max and long comparison, no coordinate subtraction.
    private static boolean boxesOverlap(
            Point a, Point b, Point c, Point d) {
        long left = Math.max(
                Math.min(a.x(), b.x()),
                Math.min(c.x(), d.x()));
        long right = Math.min(
                Math.max(a.x(), b.x()),
                Math.max(c.x(), d.x()));

        long bottom = Math.max(
                Math.min(a.y(), b.y()),
                Math.min(c.y(), d.y()));
        long top = Math.min(
                Math.max(a.y(), b.y()),
                Math.max(c.y(), d.y()));

        return left <= right && bottom <= top;
    }

    // Checks both collinearity and bounding-box containment.
    public static boolean onSegment(
            Point a, Point b, Point p) {
        return orientation(a, b, p) == 0
                && p.x() >= Math.min(a.x(), b.x())
                && p.x() <= Math.max(a.x(), b.x())
                && p.y() >= Math.min(a.y(), b.y())
                && p.y() <= Math.max(a.y(), b.y());
    }

    // Compare by (x,y); do not compute x1-x2 as it can overflow.
    private static int compareLex(Point a, Point b) {
        int cx = Long.compare(a.x(), b.x());
        return cx != 0 ? cx : Long.compare(a.y(), b.y());
    }

    private static Point minLex(Point a, Point b) {
        return compareLex(a, b) <= 0 ? a : b;
    }

    private static Point maxLex(Point a, Point b) {
        return compareLex(a, b) >= 0 ? a : b;
    }

    private static boolean opposite(int a, int b) {
        return (a < 0 && b > 0) || (a > 0 && b < 0);
    }

    // Only invoke when the two supporting lines are not parallel.
    private static RationalPoint lineCrossing(
            Point a, Point b, Point c, Point d) {
        BigInteger rx = bi(b.x()).subtract(bi(a.x()));
        BigInteger ry = bi(b.y()).subtract(bi(a.y()));
        BigInteger sx = bi(d.x()).subtract(bi(c.x()));
        BigInteger sy = bi(d.y()).subtract(bi(c.y()));

        BigInteger cax = bi(c.x()).subtract(bi(a.x()));
        BigInteger cay = bi(c.y()).subtract(bi(a.y()));

        BigInteger den = rx.multiply(sy)
                .subtract(ry.multiply(sx));
        if (den.signum() == 0) {
            throw new IllegalArgumentException(
                    "Parallel supporting lines");
        }

        BigInteger tNum = cax.multiply(sy)
                .subtract(cay.multiply(sx));

        BigInteger xNum = bi(a.x()).multiply(den)
                .add(rx.multiply(tNum));
        BigInteger yNum = bi(a.y()).multiply(den)
                .add(ry.multiply(tNum));

        return new RationalPoint(
                new Rational(xNum, den),
                new Rational(yNum, den));
    }

    public static Result intersect(
            Segment first, Segment second) {
        Objects.requireNonNull(first, "first");
        Objects.requireNonNull(second, "second");

        Point a = first.from();
        Point b = first.to();
        Point c = second.from();
        Point d = second.to();

        if (!boxesOverlap(a, b, c, d)) {
            return Result.none();
        }

        int o1 = orientation(a, b, c);
        int o2 = orientation(a, b, d);
        int o3 = orientation(c, d, a);
        int o4 = orientation(c, d, b);

        // Collinear / point-degenerate:
        // take the intersection of the two intervals in lex order.
        if (o1 == 0 && o2 == 0 && o3 == 0 && o4 == 0) {
            Point low = maxLex(
                    minLex(a, b), minLex(c, d));
            Point high = minLex(
                    maxLex(a, b), maxLex(c, d));

            int comparison = compareLex(low, high);
            if (comparison > 0) {
                return Result.none();
            }
            if (comparison == 0) {
                return Result.at(RationalPoint.from(low));
            }
            return Result.along(new Segment(low, high));
        }

        // Closed segments: endpoint lying on opposing segment.
        if (o1 == 0 && onSegment(a, b, c)) {
            return Result.at(RationalPoint.from(c));
        }
        if (o2 == 0 && onSegment(a, b, d)) {
            return Result.at(RationalPoint.from(d));
        }
        if (o3 == 0 && onSegment(c, d, a)) {
            return Result.at(RationalPoint.from(a));
        }
        if (o4 == 0 && onSegment(c, d, b)) {
            return Result.at(RationalPoint.from(b));
        }

        // Strict crossing in the interior of both segments.
        if (opposite(o1, o2) && opposite(o3, o4)) {
            return Result.at(lineCrossing(a, b, c, d));
        }
        return Result.none();
    }

    private static Segment segment(
            long ax, long ay, long bx, long by) {
        return new Segment(
                new Point(ax, ay), new Point(bx, by));
    }

    private static void show(
            String label, Segment first, Segment second) {
        System.out.println(label + ": "
                + intersect(first, second));
    }

    public static void main(String[] args) {
        Segment diagA = segment(0, 0, 4, 4);
        Segment diagB = segment(0, 4, 4, 0);

        show("Crossing diagonals", diagA, diagB);
        show("Fractional crossing",
                segment(0, 0, 4, 4),
                segment(0, 3, 4, 0));
        show("Endpoint touch",
                segment(0, 0, 4, 0),
                segment(4, 0, 5, 3));
        show("T-junction",
                segment(0, 0, 4, 0),
                segment(2, 0, 2, 3));
        show("Collinear overlap",
                segment(0, 0, 5, 0),
                segment(2, 0, 7, 0));
        show("Collinear endpoint",
                segment(0, 0, 2, 0),
                segment(2, 0, 5, 0));
        show("Collinear disjoint",
                segment(0, 0, 1, 0),
                segment(3, 0, 4, 0));
        show("Parallel disjoint",
                segment(0, 0, 4, 0),
                segment(0, 2, 4, 2));
        show("Boxes overlap but segments do not",
                segment(0, 0, 4, 4),
                segment(0, 3, 2, 4));
        show("Crossing reversed",
                segment(4, 4, 0, 0),
                segment(4, 0, 0, 4));
        show("Vertical overlap",
                segment(0, 0, 0, 5),
                segment(0, 2, 0, 7));
        show("Negative-slope overlap",
                segment(0, 5, 5, 0),
                segment(2, 3, 8, -3));
        show("Degenerate on segment",
                segment(2, 0, 2, 0),
                segment(0, 0, 4, 0));
        show("Degenerate outside segment",
                segment(5, 0, 5, 0),
                segment(0, 0, 4, 0));
        show("Two identical points",
                segment(1, 1, 1, 1),
                segment(1, 1, 1, 1));
        show("Two distinct points",
                segment(1, 1, 1, 1),
                segment(2, 2, 2, 2));

        Segment hugeA = segment(
                Long.MIN_VALUE, Long.MIN_VALUE,
                Long.MAX_VALUE, Long.MAX_VALUE);
        Segment hugeB = segment(
                Long.MIN_VALUE, Long.MAX_VALUE,
                Long.MAX_VALUE, Long.MIN_VALUE);
        show("Extreme long crossing", hugeA, hugeB);

        System.out.println("Extreme orientation: "
                + orientation(
                        hugeA.from(), hugeA.to(),
                        hugeB.from()));

        Result original = intersect(diagA, diagB);
        Result swapped = intersect(diagB, diagA);
        Result reversed = intersect(
                new Segment(diagA.to(), diagA.from()),
                new Segment(diagB.to(), diagB.from()));
        System.out.println("Symmetry: "
                + (original.equals(swapped)
                   && original.equals(reversed)));
    }
}
~~~

### 11.1. Compiling and Running

Requires **JDK 17 or higher**, saved under the exact public class name:

~~~bash
javac -encoding UTF-8 SegmentIntersectionDemo.java
java SegmentIntersectionDemo
~~~

**Expected stdout:**

~~~text
Crossing diagonals: POINT (2,2)
Fractional crossing: POINT (12/7,12/7)
Endpoint touch: POINT (4,0)
T-junction: POINT (2,0)
Collinear overlap: OVERLAP [(2,0)..(5,0)]
Collinear endpoint: POINT (2,0)
Collinear disjoint: NONE
Parallel disjoint: NONE
Boxes overlap but segments do not: NONE
Crossing reversed: POINT (2,2)
Vertical overlap: OVERLAP [(0,2)..(0,5)]
Negative-slope overlap: OVERLAP [(2,3)..(5,0)]
Degenerate on segment: POINT (2,0)
Degenerate outside segment: NONE
Two identical points: POINT (1,1)
Two distinct points: NONE
Extreme long crossing: POINT (-1/2,-1/2)
Extreme orientation: 1
Symmetry: true
~~~

### 11.2. Explanation of Java Components

**Point and Segment:** Point holds `long` coordinates; Segment permits `from==to` to represent a degenerate segment. Segment rejects null endpoints.

**orientation:** converts **each coordinate** from `long` to BigInteger before computing differences and products. Thus even when endpoints are at Long.MIN_VALUE and Long.MAX_VALUE, the cross sign is computed accurately. Returns -1, 0, or 1 rather than a large determinant value.

**boxesOverlap:** uses min/max and safe `long` comparisons. This is a prefilter; returning true does not prove the segments intersect.

**onSegment:** checks both `orientation==0` and all four axis-bound conditions. When AB is a single point, it returns true only if P equals that point.

**compareLex:** compares x first, then y on ties. Avoids computing `x1−x2` because subtraction can overflow.

**Rational:** always normalizes the denominator to be positive and reduces by gcd. Two mathematically equal fractions share the exact same canonical representation, making `Result.equals` and property tests straightforward.

**RationalPoint:** represents potentially non-integer crossings. For intersections at known endpoints, `Rational.whole` produces denominator 1.

**Result:** NONE carries no geometry, POINT carries exactly one RationalPoint, and OVERLAP carries a Segment. The compact constructor enforces data consistency. Because records provide value-based equality, reversed/swapped cases can be compared directly.

**lineCrossing:** computes intersection coordinates from `tNum/den` entirely in BigInteger. It is invoked only when both orientation pairs have strictly opposite signs, ensuring `den` is nonzero. If called directly on parallel lines, it rejects denominator 0.

**intersect:** handles AABB filtering, four orientation signs, all-zero collinearity, four endpoint touches, and strict interior crossing. All remaining cases do not intersect. Collinear segments may have reversed endpoints, yet the shared segment is normalized in `(x,y)` order.

**main:** covers integer/fractional crossings, endpoint touches, T-junctions, horizontal/vertical/negative-slope overlaps, disjoint segments, degenerate segments, extreme `long` coordinates, reversal, and segment swapping tests.

## 12. Complexity and Practical Limits

The **number of geometric operations** for two segments is **O(1)**:
- One AABB check.
- At most four orientations.
- A few point comparisons and on-segment checks.
- If strictly crossing, one rational intersection computation.

Under a fixed bit-width integer model where primitive arithmetic is O(1), segment intersection is typically stated as **O(1) time and O(1) auxiliary space**.

However, the program uses **BigInteger** to prevent overflow. In a bit-level analysis, multiplying and taking the gcd of multi-bit integers **are not free**, so runtime depends on the bit length of coordinates and intermediate values. Because inputs are four `long` coordinates per segment, intermediate bit lengths are still bounded by a theoretical constant; in practice, BigInteger allocates objects and carries higher overhead than fixed-width integer arithmetic.

If inputs are guaranteed to be small enough that every determinant fits in `long`, BigInteger can be replaced with fixed-width integers for speed. Never make that switch solely because "input coordinates fit in long": **differences and products of differences** can exceed `long`.

### 12.1. Need Only a Boolean?

If a problem asks only for boolean intersection, we can stop as soon as a touch, collinear overlap, or proper crossing is detected; **there is no need to compute the rational intersection point**. This saves multi-bit BigInteger operations.

This lesson returns all three kinds and intersection coordinates/intervals to provide complete geometric semantics.

### 12.2. Open and Half-Open Segments

This lesson uses **closed segments**: 0≤t≤1, so endpoint touches count as intersections.

If a problem uses **open segments** (0<t<1) or half-open segments, endpoint outcomes change. You cannot simply replace every `≤` with `<` in AABB and expect all collinear cases to remain valid: you must define which endpoints are included, and an overlap itself may be an open or half-open interval.

## 13. Testing with an Independent Oracle

Tests should not merely call the same orientation formula again and compare against itself. You can build a **parametric oracle**:

Let r=B−A, s=D−C, q=C−A.

\[
den=\operatorname{cross}(r,s).
\]

If den≠0, compute:

\[
t=\frac{\operatorname{cross}(q,s)}{den},
\qquad
u=\frac{\operatorname{cross}(q,r)}{den}.
\]

The **necessary and sufficient condition for two closed segments to cross at a point** when non-parallel is:

\[
0\le t\le1,\qquad0\le u\le1.
\]

These inequalities can be checked **without floating point**: compare the numerators with 0 and `den`, reversing the inequalities when `den` is negative. If valid, the intersection is A+tr and must match the orientation-based algorithm.

If den=0, the supporting lines are parallel or one segment is degenerate; handle separately:
- Two degenerate segments: compare the two points directly.
- One degenerate segment: check whether the point lies on the other segment.
- Two non-degenerate segments: test collinearity via cross with q; if collinear, intersect the projected intervals.

This method has **a different control-flow structure** from orientation+endpoint checks, making it valuable for catching logic bugs, especially at edge cases.

### 13.1. Minimal Intentional Test Suite

| Two segments | Result |
|---|---|
| Two diagonals of square 0..4 | POINT (2,2) |
| AB=(0,0)→(4,4), CD=(0,3)→(4,0) | POINT (12/7,12/7) |
| Two segments sharing an exact endpoint | POINT at endpoint |
| Endpoint of one lies in interior of the other | POINT, T-junction |
| Two collinear segments overlapping with positive length | OVERLAP |
| Two collinear segments touching at boundary | POINT |
| Two disjoint collinear segments | NONE |
| Two parallel segments on distinct lines | NONE |
| Overlapping AABBs with non-intersecting segments | NONE |
| Two collinear vertical segments | OVERLAP ordered by y |
| Two segments on same negative-slope line | Exact OVERLAP |
| One segment is a point on the other | POINT |
| One segment is a point outside the other | NONE |
| Both segments are the same point | POINT |
| Both segments are two distinct points | NONE |
| Two segments spanning Long.MIN_VALUE to Long.MAX_VALUE | Correct kind and crossing (-1/2,-1/2) |

### 13.2. Property-Based Tests

Generate many small integer coordinates, including negative/0/positive values, for arbitrary endpoint pairs. For each test case:
1. Compare the algorithm's result with the parametric oracle using exact integer fractions.
2. Swap the two segments: the result must be invariant.
3. Reverse the endpoints of each segment: the result must be invariant.
4. If POINT is returned, verify via rational parameters that the point lies on both segments.
5. If OVERLAP is returned, verify both endpoints of the shared segment lie on both segments and that the overlap is maximal.

To increase coverage of collinear boundaries, do not rely solely on independent random coordinates; **deliberately generate four points on one line** by picking an integer origin P and integer vector v, then taking P+t_iv for various integers t_i. Include degenerate segments v=(0,0) as well as fixed-x cases to test vertical lines.

Random testing does not replace a proof. It is especially effective at catching branching errors, endpoint ordering bugs, negative fractions, and boundary comparisons when projections meet.

## 14. Common Mistakes

1. **Checking only whether infinite lines intersect**, without verifying the crossing lies on both segments.
2. **Checking only AABB**, even though overlapping bounding boxes do not prove intersection.
3. **Using only two orientations** and forgetting the two orientations from the other segment, causing false positives.
4. **Requiring all orientations to be nonzero**, missing endpoint touches.
5. **Using `<` instead of `≤`** for closed segments, dropping boundary touches.
6. **Treating orientation=0 as on-segment**, omitting min/max bounds.
7. **Returning POINT as soon as one endpoint lies on the other segment**, missing collinear OVERLAP.
8. **Failing to handle collinear segments**, relying only on opposite-sign pairs.
9. **Treating collinear segments meeting at an endpoint as positive-length OVERLAP**, when the intersection is a single point.
10. **Failing to handle degenerate segments**, because orient(A,A,P) is always 0.
11. **Computing slopes via division** and hitting denominator 0 on vertical or degenerate segments.
12. **Subtracting long coordinates before converting to BigInteger**, overflowing before conversion.
13. **Taking `Math.abs(Long.MIN_VALUE)` as a regular long**, which overflows since −Long.MIN_VALUE is not representable in long.
14. **Multiplying two long determinants to test sign** and overflowing.
15. **Using an arbitrary absolute EPS on integer coordinates**, wrongly merging points near a line.
16. **Using double for orientations of large longs**, losing integer precision during conversion.
17. **Truncating rational intersection coordinates to long via integer division**, losing fractional parts.
18. **Forgetting to normalize denominator sign and reduce by gcd**, leaving multiple representations for the same point.
19. **Failing to check den=0 before computing t**, dividing by 0 on parallel lines.
20. **Using lexicographical ordering to compute overlap without verifying collinearity**, which is completely invalid for segments on distinct lines.
21. **Comparing only x in collinear cases**, failing on vertical segments with constant x.
22. **Assuming y increases as x increases**, failing on lines with negative slope.
23. **Not normalizing OVERLAP segment direction**, causing results to vary with input endpoint order.
24. **Not testing API symmetry**, even though set intersection is independent of pair order.
25. **Failing to distinguish single-point intersections from infinite-point overlaps**, losing critical information for downstream algorithms.
26. **Using floating point and then comparing Points with `==`**, failing due to rounding error.
27. **Testing only perpendicular crossings at integer coordinates**, missing fractional crossings.
28. **Skipping endpoint, degenerate, collinear, and extreme-coordinate cases**, leaving code working only on easy cases.
29. **Using an oracle built on the exact same orientation helper as the main code**, hiding shared bugs.
30. **Failing to check closed/open segment and touch conventions**, leading to mismatched expectations even when the algorithm matches a different convention.

## 15. Self-Check Questions

**Question 1.** What intersection kinds exist for two closed line segments?

**Answer:** NONE, POINT, and OVERLAP (sharing a positive-length segment).

**Question 2.** Meaning of orient(A,B,P)>0?

**Answer:** P lies to the left of directed line A→B, corresponding to a counterclockwise turn.

**Question 3.** When orient(A,B,P)=0, does P necessarily lie on AB?

**Answer:** No. P must also lie inside the bounding box of A and B along both axes.

**Question 4.** Strict interior crossing condition when no points are collinear?

**Answer:** o1 and o2 have strictly opposite signs, and o3 and o4 have strictly opposite signs.

**Question 5.** Why must all-zero orientations be handled separately?

**Answer:** Two segments on the same supporting line can overlap along a segment, touch at a single point, or be completely disjoint.

**Question 6.** Why not use slope calculations for all cases?

**Answer:** Vertical and degenerate segments have a 0 denominator; cross product avoids division altogether.

**Question 7.** Why is AABB filtering insufficient to prove intersection?

**Answer:** Bounding boxes can overlap even when the segments point in directions that do not meet within their finite spans.

**Question 8.** Intersection of AB=(0,0)→(5,0) and CD=(2,0)→(7,0)?

**Answer:** OVERLAP [(2,0)..(5,0)].

**Question 9.** Intersection of AB=(0,0)→(2,0) and CD=(2,0)→(5,0)?

**Answer:** POINT (2,0), because they share only one endpoint.

**Question 10.** Intersection of AB=(0,0)→(4,4) and CD=(0,3)→(4,0)?

**Answer:** POINT (12/7,12/7).

**Question 11.** If A=B, does orientation(A,B,P) tell whether P lies on the degenerate segment?

**Answer:** No. It is 0 for every P; you must check P equals A or use a segment check with bounding box.

**Question 12.** Why convert each `long` coordinate to BigInteger before subtracting?

**Answer:** The difference of two `long` coordinates can exceed the `long` range, so converting afterwards cannot recover the true value.

**Question 13.** How to return exact non-integer intersection coordinates?

**Answer:** Store a rational number num/den with BigInteger, normalize denominator sign, and reduce by gcd.

**Question 14.** Does replacing AB with BA change the geometric intersection?

**Answer:** No. Orientation signs may flip, but the point set of the segment is unchanged.

**Question 15.** Why not use one fixed epsilon for all real-valued data?

**Answer:** Rounding error depends on coordinate scale and measurement model; an absolute EPS can misclassify nearly collinear configurations.

**Question 16.** For two diagonals with symmetric extreme `long` coordinates, what is the intersection?

**Answer:** POINT (−1/2,−1/2), because Long.MIN_VALUE+Long.MAX_VALUE=−1.

**Question 17.** How can you test independently of the orientation-based algorithm?

**Answer:** Use parametric t, u equations with exact rational comparisons, plus separate handling for parallel/collinear cases.

**Question 18.** If a problem only asks for a boolean, must you construct a RationalPoint?

**Answer:** No. Orientation, onSegment, and overlap predicates alone are enough to decide whether segments intersect.

**Key takeaway:** Intersecting two **closed** line segments requires distinguishing **no intersection, single-point intersection, and segment overlap**. Use **exact cross-product orientation**, add **onSegment** for endpoints, handle **collinear cases first** so OVERLAP is not misclassified as POINT, and compute rational coordinates only when needed. With `long` coordinates, **convert each value to BigInteger before subtracting or multiplying** to prevent overflow from breaking correctness.
