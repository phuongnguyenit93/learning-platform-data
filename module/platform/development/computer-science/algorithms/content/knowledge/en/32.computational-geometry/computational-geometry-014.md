# Testing Geometry via Symmetry and Preserving Transformations

**Topic:** Computer Science Algorithms · Computational Geometry

## 1. Metamorphic Testing Mindset

In computational geometry, an algorithm can pass easy examples while failing on collinear points, endpoint touches, duplicates, integer overflow, or inverted orientation signs. When testing, we cannot always compute exact answers by hand for thousands of large inputs. **Metamorphic testing** exploits **proven mathematical relationships** between the output on an original input and the output on a transformed input.

For example, the intersection of two closed segments is the intersection of two point sets. Because set intersection is commutative:

\[
G(AB,CD)=G(CD,AB).
\]

If an algorithm returns NONE for one order and POINT for the other, it is definitely buggy, even without knowing the true intersection coordinates.

Another relationship: for any **invertible** affine transformation T, meaning its matrix has nonzero determinant:

\[
\boxed{G(T(AB),T(CD))=G(AB,CD)}
\]

when G is just the geometric intersection kind **NONE, POINT, or OVERLAP**. Because T is bijective and preserves line segments, it can never turn an empty intersection into a non-empty one or collapse a non-degenerate overlap into a single point.

Still, do not assume every output stays invariant:
- **Translation, rotation, and reflection** preserve Euclidean distance.
- **Reflection** flips the signs of orientation and signed area.
- **Uniform scaling by s** scales lengths by |s|, and scales squared distances and non-negative areas by s² in 2D.
- **Shear** can preserve area (when determinant equals 1) yet **does not preserve distances or angles**.

A strong test suite combines **invariants**, **transformation laws**, **counterexamples for false properties**, and **independent oracles** whenever possible.

## 2. Input-Reordering Tests

### 2.1. Two Segments and Endpoints

Closed segment AB consists of points \(A+t(B-A)\) for 0≤t≤1, so AB and BA represent the exact same segment. Hence:

\[
G(AB,CD)=G(BA,CD)=G(AB,DC)=G(CD,AB).
\]

This is a **representation-symmetry** test requiring no point movement in the plane.

An intersection classifier returns one of three kinds:
- **NONE:** no common points.
- **POINT:** exactly one common point, including endpoint touches.
- **OVERLAP:** two collinear segments sharing a positive-length segment.

Reordering tests should pass across X-crossings, T-junctions, endpoint touches, overlaps, parallel disjoint pairs, and single-point degenerate segments.

### 2.2. Reordering in Orientation

For three points A, B, C, orientation is:

\[
\operatorname{orient}(A,B,C)
=(B_x-A_x)(C_y-A_y)
-(B_y-A_y)(C_x-A_x).
\]

Swapping B and C flips the sign:

\[
\boxed{\operatorname{orient}(A,C,B)
=-\operatorname{orient}(A,B,C)}.
\]

Reversing directed segment AB flips the orientation value, even though the **point set of the segment** is unchanged. Thus do not impose the same invariance rule blindly on every function.

Example A=(0,0), B=(4,0), C=(1,3):

~~~text
orient(A,B,C) = 12
orient(A,C,B) = -12
~~~

### 2.3. Convex Hull and Input Permutations

The convex hull conv(P) is the smallest convex set enclosing all points in P. It does not depend on the order points are supplied, nor does it change if duplicates of existing points are inserted.

However, the **returned vertex list** can change cyclic rotation, starting vertex, or reverse winding under reflection. Lock down the contract:
- Here, `convexHull` **removes duplicates** and **drops intermediate collinear edge points**, keeping only extreme corners.
- When testing transformations, compare **sets of vertices**, not element-by-element list indices.
- When validating output formatting for an API requiring CCW order or a specific starting vertex, test that formatting rule separately.

## 3. 2D Affine Transformations and Determinants

An affine transformation T has the form:

\[
T(p)=Mp+t,\qquad
M=\begin{pmatrix}a&b\\c&d\end{pmatrix},
\quad t=(t_x,t_y).
\]

In coordinates:

\[
x'=ax+by+t_x,\qquad y'=cx+dy+t_y.
\]

**Determinant**:

\[
\boxed{\det(M)=ad-bc}.
\]

When det(M)≠0, both the linear part and the full affine map are invertible. An invertible affine map is a bijection of the plane that preserves collinearity, betweenness along a segment, and segment-intersection structure.

Transformations used in the program:

| Transform | Matrix M | t | det | Properties |
|---|---|---|---:|---|
| Translation | [[1,0],[0,1]] | (10,−7) | 1 | Preserves distances/orientation |
| 90° Rotation | [[0,−1],[1,0]] | (0,0) | 1 | Preserves distances/orientation |
| Reflection across Ox | [[1,0],[0,−1]] | (0,0) | −1 | Preserves distances, flips orientation |
| Uniform ×2 scale | [[2,0],[0,2]] | (0,0) | 4 | Distances ×2, areas ×4 |
| Shear along x | [[1,1],[0,1]] | (0,0) | 1 | Preserves signed area, changes distances |

### 3.1. Zero Determinant Is a Critical Boundary

If det(M)=0, the map is no longer one-to-one. For instance, projection S(x,y)=(x,0) collapses the entire plane onto the x-axis.

Before projection:
- AB=(0,0)→(1,0).
- CD=(0,1)→(1,1).
- Two parallel disjoint segments: **NONE**.

After projection, both map to (0,0)→(1,0), turning their intersection into **OVERLAP**.

~~~text
Before singular projection: NONE
After singular projection: OVERLAP
~~~

A test demanding "segment intersection is invariant under all affine maps including det=0" rests on a false hypothesis. The Java code deliberately rejects constructing `Affine` with det=0, and demonstrates singular projection as a separate counterexample.

## 4. Orientation: Determinant Multiplication Law

Let u=B−A, v=C−A. Translation t cancels in differences:

\[
T(B)-T(A)=Mu,\qquad T(C)-T(A)=Mv.
\]

Algebraic identity of the 2D cross product:

\[
\operatorname{cross}(Mu,Mv)
=\det(M)\operatorname{cross}(u,v).
\]

This yields the exact relation:

\[
\boxed{
\operatorname{orient}(TA,TB,TC)
=\det(M)\operatorname{orient}(A,B,C).
}
\]

When det>0, orientation sign is preserved. When det<0, the sign flips. If original orientation is 0, it remains 0 under every affine map, even singular ones.

For A=(0,0), B=(4,0), C=(1,3), orientation=12:
- After translation: **12**.
- After 90° rotation: **12**.
- After reflection across Ox: **−12**.
- After uniform ×2 scale: **48**.
- After shear x'=x+y: **12**.

This is **equivariance**, not raw value invariance for every matrix. When comparing signs rather than magnitudes, apply `sign(orient')=sign(det)×sign(orient)` for det≠0.

## 5. Point-on-Segment Relation

Point P belongs to closed segment AB if and only if there exists t in [0,1] such that:

\[
P=A+t(B-A).
\]

Under affine T:

\[
T(P)=T(A)+t(T(B)-T(A)).
\]

Thus P∈AB implies T(P)∈T(AB). If T is invertible, the converse holds too:

\[
\boxed{P\in AB\iff T(P)\in T(AB)}.
\]

An exact `onSegment` predicate on integer coordinates checks:
1. orient(A,B,P)=0.
2. P.x lies between the x-coordinates of A and B, inclusive.
3. P.y lies between the y-coordinates of A and B, inclusive.

When A=B is a single-point degenerate segment, `orientation(A,A,P)=0` for all P, yet the two interval checks accept only P=A. Thus **both orientation and bounding box** are required, never `cross=0` alone.

Metamorphic testing of `onSegment` is great for covering vertical segments, negative slopes, endpoints, collinear off-segment points, and degenerate segments.

## 6. Segment Intersection Classification Under Preserving Maps

For two closed segments S1, S2 and invertible T:

\[
T(S_1\cap S_2)=T(S_1)\cap T(S_2).
\]

Proof: forward inclusion holds because the image of any shared point lies in both image segments. Reverse inclusion holds because T is one-to-one, so any intersection point in the image has a unique pre-image belonging to both original segments. Thus **NONE/POINT/OVERLAP** is invariant, even under reflection and shear.

### 6.1. Orientation-Based Algorithm

Let:

\[
o_1=\operatorname{sign}(\operatorname{orient}(A,B,C)),
\quad
o_2=\operatorname{sign}(\operatorname{orient}(A,B,D)),
\]

\[
o_3=\operatorname{sign}(\operatorname{orient}(C,D,A)),
\quad
o_4=\operatorname{sign}(\operatorname{orient}(C,D,B)).
\]

- If the two AABBs are disjoint along either axis: **NONE**.
- If all four orientations are 0: handle **collinearity** by intersecting endpoint intervals in lexicographical `lex(x,y)` order. Disjoint: NONE; single point: POINT; positive-length overlap: OVERLAP.
- If C or D lies on AB, or A or B lies on CD: **POINT**.
- If o1, o2 have strictly opposite signs and o3, o4 have strictly opposite signs: **POINT**.
- Otherwise: **NONE**.

**Put the collinear branch before the endpoint-touch branch.** When two segments overlap along an interval, an endpoint often lies on the opposing segment; returning POINT early would be wrong.

In this lesson, **closed segments** include endpoints. For open or half-open segments, boundary touch conventions differ, so test relations cannot be reused blindly without adjusting conditions.

### 6.2. Testing Tricky Branches

Sample table:

| Configuration | Result |
|---|---|
| Two square diagonals crossing | POINT |
| Two collinear overlapping segments | OVERLAP |
| Two collinear segments touching at boundary | POINT |
| Two parallel segments on distinct lines | NONE |
| Overlapping AABBs with disjoint segments | NONE |
| Point segment lying on another segment | POINT |
| Point segment outside another segment | NONE |
| Two identical point segments | POINT |
| Two distinct point segments | NONE |

In metamorphic tests, apply **endpoint reversal**, **segment swapping**, and invertible matrices to each of these patterns.

## 7. Signed Area via Shoelace Formula

Given an ordered vertex cycle P0,...,P(n−1) with Pn=P0, let:

\[
S_2=\sum_{i=0}^{n-1}
(x_i y_{i+1}-y_i x_{i+1}).
\]

For simple polygons, `|S2|/2` is the geometric area and the sign reflects traversal orientation. For self-intersecting cycles, `S2` remains well-defined as an **algebraic signed sum**, not blindly equal to geometric region area.

An affine map with determinant det(M) satisfies:

\[
\boxed{S_2(T(P))=\det(M)S_2(P)}.
\]

Translation has no effect because shift terms telescope around the closed loop; the linear matrix scales cross products by its determinant.

### Rectangle Example

Polygon (0,0)→(3,0)→(3,2)→(0,2) has S2=12 and geometric area 6.

~~~text
Rectangle area2: 12
Reflected rectangle area2: -12
Sheared rectangle area2: 12
Scaled rectangle area2: 48
~~~

Reflection flips **signed area** without making non-negative area negative. Uniform ×2 scaling multiplies area by ×4.

## 8. Convex Hull and Transformations

For any affine map T, even singular:

\[
T(\operatorname{conv}(P))=\operatorname{conv}(T(P)).
\]

Reason: affine maps preserve all convex combinations \(\sum\lambda_ip_i\) with \(\lambda_i\ge0\) and \(\sum\lambda_i=1\).

If T is **invertible**, every extreme vertex of the original hull maps bijectively to an extreme vertex of the image hull. Thus:

\[
\operatorname{vertices}(\operatorname{conv}(T(P)))
=T(\operatorname{vertices}(\operatorname{conv}(P))).
\]

Distinguish two levels:
- The **convex hull point set** satisfies the identity above even under singular affine maps.
- **Extreme vertex correspondence** requires invertibility. Projection can merge vertices or turn formerly non-extreme points into extreme vertices of the projected image.

### 8.1. Monotone Chain in This Lesson

The Java implementation:
1. Removes duplicate points.
2. Sorts by x, then y.
3. Builds lower and upper chains; while consecutive edges fail to turn strictly left (`orientation≤0`), drops the middle vertex.
4. Concatenates both chains without duplicating endpoints.

The result retains only **extreme vertices**, dropping edge-interior collinear points. If all points are collinear, the hull is two distinct endpoints; if all points coincide, one point; empty input gives empty list.

Reflection can reverse CCW↔CW winding, so tests compare the **HashSet of extreme vertices** of the transformed hull against the **HashSet of mapped vertices of the original hull**, rather than comparing lists index by index.

## 9. Distance and the Fallacy "Every Affine Map Preserves Distance"

Squared Euclidean distance:

\[
d^2(P,Q)=(P_x-Q_x)^2+(P_y-Q_y)^2.
\]

If T(p)=Mp+t:

\[
d^2(T(P),T(Q))=(P-Q)^TM^TM(P-Q).
\]

- For **isometries** (MᵀM=I), squared distance is invariant: translation, rotation, reflection.
- For **uniform scaling by s** (MᵀM=s²I), squared distance multiplies by **s²**.
- For **general affine maps** like shear, no distance-preserving law holds.

Take P=(0,0), Q=(1,1):
- Original: d²=1²+1²=2.
- 90° rotation: d²=2.
- Reflection: d²=2.
- Uniform ×2 scale: d²=8.
- Shear (x,y)→(x+y,y): Q'=(2,1), d²=**5**.

Even though shear has det=1 and thus preserves signed area and segment-intersection classification, that **does not** imply it preserves distances, angles, perpendicularity, perimeter, radii, or nearest-neighbor order.

Similarly, AABBs (axis-aligned bounding boxes) are not invariant under rotation or shear. An AABB filter must be recomputed in the transformed coordinate frame.

## 10. Independent Oracles and Data Generators

Metamorphic relations catch inconsistencies, yet a systematically flawed algorithm can still satisfy symmetries by coincidence. Hence we pair them with **oracles using distinct mechanisms** plus known ground-truth examples.

### 10.1. Parametric Segment-Intersection Oracle

Let r=B−A, s=D−C, q=C−A, den=cross(r,s).

When den≠0, the infinite supporting lines meet at:

\[
t=\frac{\operatorname{cross}(q,s)}{den},
\qquad
u=\frac{\operatorname{cross}(q,r)}{den}.
\]

Two **closed segments** intersect at a single point if and only if **0≤t≤1 and 0≤u≤1**. With `BigInteger` numerators and denominators, compare against 0 and `den`, flipping inequality directions when `den` is negative, without using `double`.

When den=0:
- If one/both segments are points, compare points directly or test point-on-segment.
- If parallel on distinct lines, result is NONE.
- If collinear, project to intervals in `lex(x,y)` order: disjoint, single-point touch, or positive-length overlap.

This parametric oracle avoids the four orientation signs in the non-parallel branch, making it **mechanically distinct enough** to serve as a meaningful cross-check. Still, both share exact integer arithmetic and collinear interval logic, so it does not replace mathematical proof.

### 10.2. Intentionally Generating Degenerate Cases

Picking four or six independent random points on a large grid rarely triggers exact collinearity. Add a second generator:
- Pick an integer origin P.
- Pick an integer vector v=(dx,dy).
- Pick integer parameters t1,...,t6.
- Generate points \(P+t_iv\).

This deliberately produces collinear points, duplicates whenever ti values match, vertical lines when dx=0, and degenerate point segments when v=(0,0).

The demo runs:
- 2,000 independent random point sets.
- 500 deliberately collinear point sets.
- 5 invertible affine transforms per set.
- Total **2,500 test cases, 12,500 transform checks**.
- `Random(4312026L)` for full reproducibility.

### 10.3. When a Test Fails

Log the seed, `trialIndex`, matrix/translation, and original points. Then try **shrinking the counterexample**: reduce point count, shrink coordinates to small integers, and drop unneeded transforms. Save the minimal case as a permanent regression test.

The harness uses a `check` helper throwing `AssertionError` unconditionally, **not Java's `assert` keyword** which depends on JVM `-ea`. Failures can never be silently skipped under default execution.

## 11. Complete Java 17 Program

Save as **GeometryMetamorphicDemo.java**. Includes immutable `Point`, `Segment`, and `Affine` records; `BigInteger` determinants, orientation, signed area, and `distanceSquared`; segment intersection classification; monotone-chain convex hull; parametric oracle; and property-based checks across the five affine transforms.

~~~java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Random;
import java.util.Set;

public final class GeometryMetamorphicDemo {
    private GeometryMetamorphicDemo() {
    }

    private static final BigInteger ZERO = BigInteger.ZERO;
    private static final BigInteger FOUR = BigInteger.valueOf(4);

    public record Point(long x, long y) {
    }

    public record Segment(Point a, Point b) {
        public Segment {
            Objects.requireNonNull(a, "a");
            Objects.requireNonNull(b, "b");
        }

        public Segment reversed() {
            return new Segment(b, a);
        }
    }

    public record Affine(
            long xx, long xy, long yx, long yy,
            long dx, long dy) {
        public Affine {
            if (determinantOf(xx, xy, yx, yy).signum() == 0) {
                throw new IllegalArgumentException(
                        "Affine matrix must be invertible");
            }
        }

        public BigInteger det() {
            return determinantOf(xx, xy, yx, yy);
        }

        public Point map(Point p) {
            BigInteger x = bi(xx).multiply(bi(p.x()))
                    .add(bi(xy).multiply(bi(p.y())))
                    .add(bi(dx));
            BigInteger y = bi(yx).multiply(bi(p.x()))
                    .add(bi(yy).multiply(bi(p.y())))
                    .add(bi(dy));
            return new Point(
                    x.longValueExact(), y.longValueExact());
        }

        public Segment map(Segment s) {
            return new Segment(map(s.a()), map(s.b()));
        }
    }

    public enum Kind {
        NONE, POINT, OVERLAP
    }

    private static BigInteger bi(long value) {
        return BigInteger.valueOf(value);
    }

    private static BigInteger determinantOf(
            long xx, long xy, long yx, long yy) {
        return bi(xx).multiply(bi(yy))
                .subtract(bi(xy).multiply(bi(yx)));
    }

    private static BigInteger cross(
            BigInteger ux, BigInteger uy,
            BigInteger vx, BigInteger vy) {
        return ux.multiply(vy).subtract(uy.multiply(vx));
    }

    public static BigInteger orientation(
            Point a, Point b, Point c) {
        return cross(
                bi(b.x()).subtract(bi(a.x())),
                bi(b.y()).subtract(bi(a.y())),
                bi(c.x()).subtract(bi(a.x())),
                bi(c.y()).subtract(bi(a.y())));
    }

    public static boolean onSegment(
            Point a, Point b, Point p) {
        return orientation(a, b, p).signum() == 0
                && p.x() >= Math.min(a.x(), b.x())
                && p.x() <= Math.max(a.x(), b.x())
                && p.y() >= Math.min(a.y(), b.y())
                && p.y() <= Math.max(a.y(), b.y());
    }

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

    private static final Comparator<Point> LEX =
            Comparator.comparingLong(Point::x)
                    .thenComparingLong(Point::y);

    private static Point low(Point a, Point b) {
        return LEX.compare(a, b) <= 0 ? a : b;
    }

    private static Point high(Point a, Point b) {
        return LEX.compare(a, b) >= 0 ? a : b;
    }

    private static boolean opposite(int x, int y) {
        return (x > 0 && y < 0) || (x < 0 && y > 0);
    }

    public static Kind intersectionKind(
            Segment first, Segment second) {
        Point a = first.a(), b = first.b();
        Point c = second.a(), d = second.b();

        if (!boxesOverlap(a, b, c, d)) {
            return Kind.NONE;
        }

        int o1 = orientation(a, b, c).signum();
        int o2 = orientation(a, b, d).signum();
        int o3 = orientation(c, d, a).signum();
        int o4 = orientation(c, d, b).signum();

        if (o1 == 0 && o2 == 0 && o3 == 0 && o4 == 0) {
            Point start = high(low(a, b), low(c, d));
            Point end = low(high(a, b), high(c, d));
            int cmp = LEX.compare(start, end);
            return cmp > 0 ? Kind.NONE
                    : cmp == 0 ? Kind.POINT : Kind.OVERLAP;
        }

        if ((o1 == 0 && onSegment(a, b, c))
                || (o2 == 0 && onSegment(a, b, d))
                || (o3 == 0 && onSegment(c, d, a))
                || (o4 == 0 && onSegment(c, d, b))) {
            return Kind.POINT;
        }

        return opposite(o1, o2) && opposite(o3, o4)
                ? Kind.POINT : Kind.NONE;
    }

    // Check 0 <= numerator/denominator <= 1.
    private static boolean withinUnit(
            BigInteger numerator, BigInteger denominator) {
        if (denominator.signum() > 0) {
            return numerator.signum() >= 0
                    && numerator.compareTo(denominator) <= 0;
        }
        return numerator.signum() <= 0
                && numerator.compareTo(denominator) >= 0;
    }

    // Oracle for point-on-segment: collinear + dot product <= 0.
    private static boolean referenceOnSegment(
            Point a, Point b, Point p) {
        BigInteger px = bi(p.x()).subtract(bi(a.x()));
        BigInteger py = bi(p.y()).subtract(bi(a.y()));
        BigInteger vx = bi(b.x()).subtract(bi(a.x()));
        BigInteger vy = bi(b.y()).subtract(bi(a.y()));
        if (cross(px, py, vx, vy).signum() != 0) {
            return false;
        }
        BigInteger qx = bi(p.x()).subtract(bi(b.x()));
        BigInteger qy = bi(p.y()).subtract(bi(b.y()));
        return px.multiply(qx).add(py.multiply(qy))
                .signum() <= 0;
    }

    // Oracle using line parameters instead of four orientation signs.
    public static Kind referenceKind(
            Segment first, Segment second) {
        Point a = first.a(), b = first.b();
        Point c = second.a(), d = second.b();

        BigInteger rx = bi(b.x()).subtract(bi(a.x()));
        BigInteger ry = bi(b.y()).subtract(bi(a.y()));
        BigInteger sx = bi(d.x()).subtract(bi(c.x()));
        BigInteger sy = bi(d.y()).subtract(bi(c.y()));
        BigInteger qx = bi(c.x()).subtract(bi(a.x()));
        BigInteger qy = bi(c.y()).subtract(bi(a.y()));

        BigInteger den = cross(rx, ry, sx, sy);
        if (den.signum() != 0) {
            BigInteger t = cross(qx, qy, sx, sy);
            BigInteger u = cross(qx, qy, rx, ry);
            return withinUnit(t, den) && withinUnit(u, den)
                    ? Kind.POINT : Kind.NONE;
        }

        if (a.equals(b) && c.equals(d)) {
            return a.equals(c) ? Kind.POINT : Kind.NONE;
        }
        if (a.equals(b)) {
            return referenceOnSegment(c, d, a)
                    ? Kind.POINT : Kind.NONE;
        }
        if (c.equals(d)) {
            return referenceOnSegment(a, b, c)
                    ? Kind.POINT : Kind.NONE;
        }

        if (cross(qx, qy, rx, ry).signum() != 0) {
            return Kind.NONE;
        }

        Point start = high(low(a, b), low(c, d));
        Point end = low(high(a, b), high(c, d));
        int cmp = LEX.compare(start, end);
        return cmp > 0 ? Kind.NONE
                : cmp == 0 ? Kind.POINT : Kind.OVERLAP;
    }

    public static BigInteger signedDoubleArea(
            List<Point> vertices) {
        BigInteger sum = ZERO;
        for (int i = 0; i < vertices.size(); i++) {
            Point p = vertices.get(i);
            Point q = vertices.get((i + 1) % vertices.size());
            sum = sum.add(bi(p.x()).multiply(bi(q.y())))
                    .subtract(bi(p.y()).multiply(bi(q.x())));
        }
        return sum;
    }

    public static BigInteger distanceSquared(
            Point a, Point b) {
        BigInteger dx = bi(a.x()).subtract(bi(b.x()));
        BigInteger dy = bi(a.y()).subtract(bi(b.y()));
        return dx.multiply(dx).add(dy.multiply(dy));
    }

    // Monotone chain: keep extreme vertices only, drop duplicates and intermediate collinear points.
    public static List<Point> convexHull(List<Point> input) {
        List<Point> points = new ArrayList<>(
                new HashSet<>(input));
        points.sort(LEX);
        if (points.size() <= 1) {
            return points;
        }

        List<Point> lower = new ArrayList<>();
        for (Point p : points) {
            while (lower.size() >= 2
                    && orientation(
                        lower.get(lower.size() - 2),
                        lower.get(lower.size() - 1), p
                    ).signum() <= 0) {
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
                        upper.get(upper.size() - 1), p
                    ).signum() <= 0) {
                upper.remove(upper.size() - 1);
            }
            upper.add(p);
        }
        lower.remove(lower.size() - 1);
        upper.remove(upper.size() - 1);
        lower.addAll(upper);
        return lower;
    }

    private static List<Point> mappedPoints(
            List<Point> points, Affine transform) {
        List<Point> result = new ArrayList<>();
        for (Point p : points) {
            result.add(transform.map(p));
        }
        return result;
    }

    private static boolean sameHullVertexSet(
            List<Point> points, Affine transform) {
        Set<Point> transformedOriginal = new HashSet<>();
        for (Point vertex : convexHull(points)) {
            transformedOriginal.add(transform.map(vertex));
        }
        Set<Point> actual = new HashSet<>(
                convexHull(mappedPoints(points, transform)));
        return actual.equals(transformedOriginal);
    }

    private static void check(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    private static Point randomPoint(Random rng) {
        return new Point(
                rng.nextInt(25) - 12,
                rng.nextInt(25) - 12);
    }

    private static List<Point> randomCase(
            Random rng, boolean collinear) {
        List<Point> points = new ArrayList<>();
        if (!collinear) {
            for (int i = 0; i < 6; i++) {
                points.add(randomPoint(rng));
            }
            return points;
        }

        Point origin = randomPoint(rng);
        long vx = rng.nextInt(7) - 3;
        long vy = rng.nextInt(7) - 3;
        for (int i = 0; i < 6; i++) {
            long t = rng.nextInt(11) - 5;
            points.add(new Point(
                    Math.addExact(origin.x(),
                            Math.multiplyExact(t, vx)),
                    Math.addExact(origin.y(),
                            Math.multiplyExact(t, vy))));
        }
        return points;
    }

    private static void checkCase(
            List<Point> points,
            List<Affine> transforms, int trial) {
        Point a = points.get(0), b = points.get(1);
        Point c = points.get(2), d = points.get(3);
        Point p = points.get(4);
        Segment first = new Segment(a, b);
        Segment second = new Segment(c, d);

        Kind kind = intersectionKind(first, second);
        boolean belongs = onSegment(a, b, p);
        BigInteger orientationValue = orientation(a, b, c);
        BigInteger area = signedDoubleArea(
                List.of(a, b, c, d));
        BigInteger distance = distanceSquared(a, b);

        check(kind == referenceKind(first, second),
                "Original reference mismatch trial=" + trial);
        check(kind == intersectionKind(second, first),
                "Segment swap mismatch trial=" + trial);
        check(kind == intersectionKind(
                first.reversed(), second.reversed()),
                "Endpoint reversal mismatch trial=" + trial);
        check(orientation(a, c, b)
                .equals(orientationValue.negate()),
                "Orientation antisymmetry mismatch trial=" + trial);

        for (int index = 0; index < transforms.size(); index++) {
            Affine affine = transforms.get(index);
            List<Point> mapped = mappedPoints(points, affine);
            Point aa = mapped.get(0), bb = mapped.get(1);
            Point cc = mapped.get(2), dd = mapped.get(3);
            Point pp = mapped.get(4);
            Segment left = new Segment(aa, bb);
            Segment right = new Segment(cc, dd);
            String tag = "trial=" + trial
                    + " transform=" + index;

            check(intersectionKind(left, right) == kind,
                    "Intersection relation failed: " + tag);
            check(intersectionKind(left, right)
                    == referenceKind(left, right),
                    "Transformed oracle mismatch: " + tag);
            check(onSegment(aa, bb, pp) == belongs,
                    "Point-on-segment changed: " + tag);
            check(orientation(aa, bb, cc).equals(
                    orientationValue.multiply(affine.det())),
                    "Cross determinant law failed: " + tag);
            check(signedDoubleArea(
                    List.of(aa, bb, cc, dd)).equals(
                    area.multiply(affine.det())),
                    "Area determinant law failed: " + tag);
            check(sameHullVertexSet(points, affine),
                    "Hull vertex relation failed: " + tag);

            BigInteger newDistance = distanceSquared(aa, bb);
            if (index <= 2) {
                check(newDistance.equals(distance),
                        "Isometry distance failed: " + tag);
            } else if (index == 3) {
                check(newDistance.equals(distance.multiply(FOUR)),
                        "Scale-square distance failed: " + tag);
            }
            // index==4 is shear: distance invariance is not expected.
        }
    }

    public static void main(String[] args) {
        Affine translation = new Affine(
                1, 0, 0, 1, 10, -7);
        Affine rotation = new Affine(
                0, -1, 1, 0, 0, 0);
        Affine reflection = new Affine(
                1, 0, 0, -1, 0, 0);
        Affine scale2 = new Affine(
                2, 0, 0, 2, 0, 0);
        Affine shear = new Affine(
                1, 1, 0, 1, 0, 0);
        List<Affine> transforms = List.of(
                translation, rotation, reflection, scale2, shear);

        Point a = new Point(0, 0);
        Point b = new Point(4, 0);
        Point c = new Point(1, 3);
        System.out.println("Orientation original: "
                + orientation(a, b, c));
        System.out.println("Orientation swapped: "
                + orientation(a, c, b));
        System.out.println("Orientation reflected: "
                + orientation(
                    reflection.map(a), reflection.map(b),
                    reflection.map(c)));
        System.out.println("Orientation scaled: "
                + orientation(
                    scale2.map(a), scale2.map(b),
                    scale2.map(c)));

        List<Point> rectangle = List.of(
                new Point(0, 0), new Point(3, 0),
                new Point(3, 2), new Point(0, 2));
        System.out.println("Rectangle area2: "
                + signedDoubleArea(rectangle));
        System.out.println("Reflected rectangle area2: "
                + signedDoubleArea(
                    mappedPoints(rectangle, reflection)));
        System.out.println("Sheared rectangle area2: "
                + signedDoubleArea(
                    mappedPoints(rectangle, shear)));
        System.out.println("Scaled rectangle area2: "
                + signedDoubleArea(
                    mappedPoints(rectangle, scale2)));

        Point p = new Point(0, 0);
        Point q = new Point(1, 1);
        System.out.println("Distance2 original: "
                + distanceSquared(p, q));
        System.out.println("Distance2 rotate90: "
                + distanceSquared(
                    rotation.map(p), rotation.map(q)));
        System.out.println("Distance2 shear: "
                + distanceSquared(
                    shear.map(p), shear.map(q)));
        System.out.println("Distance2 scale2: "
                + distanceSquared(
                    scale2.map(p), scale2.map(q)));

        Segment diagonalA = new Segment(
                new Point(0, 0), new Point(4, 4));
        Segment diagonalB = new Segment(
                new Point(0, 4), new Point(4, 0));
        Segment overlapA = new Segment(
                new Point(0, 0), new Point(5, 0));
        Segment overlapB = new Segment(
                new Point(2, 0), new Point(7, 0));

        System.out.println("Crossing kind: "
                + intersectionKind(diagonalA, diagonalB));
        System.out.println("Crossing reflected kind: "
                + intersectionKind(
                    reflection.map(diagonalA),
                    reflection.map(diagonalB)));
        System.out.println("Overlap kind: "
                + intersectionKind(overlapA, overlapB));

        Segment horizontal0 = new Segment(
                new Point(0, 0), new Point(1, 0));
        Segment horizontal1 = new Segment(
                new Point(0, 1), new Point(1, 1));
        Kind beforeProjection = intersectionKind(
                horizontal0, horizontal1);
        Kind afterProjection = intersectionKind(
                horizontal0, horizontal0);
        System.out.println("Singular projection changes kind: "
                + (beforeProjection == Kind.NONE
                   && afterProjection == Kind.OVERLAP));

        List<Point> hullPoints = new ArrayList<>(rectangle);
        hullPoints.add(new Point(1, 1));
        System.out.println("Hull vertex count: "
                + convexHull(hullPoints).size());
        System.out.println("Hull reflected vertex set: "
                + sameHullVertexSet(hullPoints, reflection));

        try {
            new Affine(1, 0, 0, 0, 0, 0);
            System.out.println("Reject singular matrix: false");
        } catch (IllegalArgumentException expected) {
            System.out.println("Reject singular matrix: true");
        }

        try {
            scale2.map(new Point(Long.MAX_VALUE, 0));
            System.out.println("Reject long overflow: false");
        } catch (ArithmeticException expected) {
            System.out.println("Reject long overflow: true");
        }

        Point extremeA = new Point(
                Long.MIN_VALUE, Long.MIN_VALUE);
        Point extremeB = new Point(
                Long.MAX_VALUE, Long.MIN_VALUE);
        Point extremeC = new Point(
                Long.MIN_VALUE, Long.MAX_VALUE);
        System.out.println("Extreme orientation positive: "
                + (orientation(
                    extremeA, extremeB, extremeC).signum() > 0));

        Random rng = new Random(4312026L);
        int trials = 2500;
        for (int trial = 0; trial < trials; trial++) {
            List<Point> points = randomCase(
                    rng, trial >= 2000);
            checkCase(points, transforms, trial);
        }
        System.out.println("Randomized cases: " + trials);
        System.out.println("Affine relation checks: "
                + (trials * transforms.size()));
        System.out.println("All assertions passed: true");
    }
}
~~~

### 11.1. Compiling and Running

With **JDK 17 or higher**, save under the exact public class name:

~~~bash
javac -encoding UTF-8 GeometryMetamorphicDemo.java
java GeometryMetamorphicDemo
~~~

**Expected stdout:**

~~~text
Orientation original: 12
Orientation swapped: -12
Orientation reflected: -12
Orientation scaled: 48
Rectangle area2: 12
Reflected rectangle area2: -12
Sheared rectangle area2: 12
Scaled rectangle area2: 48
Distance2 original: 2
Distance2 rotate90: 2
Distance2 shear: 5
Distance2 scale2: 8
Crossing kind: POINT
Crossing reflected kind: POINT
Overlap kind: OVERLAP
Singular projection changes kind: true
Hull vertex count: 4
Hull reflected vertex set: true
Reject singular matrix: true
Reject long overflow: true
Extreme orientation positive: true
Randomized cases: 2500
Affine relation checks: 12500
All assertions passed: true
~~~

### 11.2. Implementation Walkthrough

**Point and Segment** are immutable records; coincident endpoints are permitted to represent degenerate segments.

**Affine** holds a 2×2 matrix and translation. Its constructor rejects det=0. `map` uses `BigInteger` before multiplying and adding, then calls `longValueExact` to catch mapped coordinates outside `long`.

**orientation** returns the full determinant rather than just its sign, allowing exact verification of the `det × original orientation` scaling law.

**intersectionKind** uses AABB filtering, four orientation signs, collinear handling before endpoint touch, and strict crossing. For independence, **referenceKind** solves line parameters t and u, checking numerator/denominator within [0,1], and handles parallel and degenerate cases separately.

**signedDoubleArea** computes shoelace on an ordered cycle. On four random points that may self-intersect, it remains the algebraic sum and still scales by `det` under affine maps.

**convexHull** uses monotone chain with `BigInteger` orientation, dropping duplicates and edge-interior collinear points. **sameHullVertexSet** compares two `HashSet`s: mapped original hull vertices vs. the hull built from all mapped points.

**checkCase** checks segment-swap/endpoint-reversal symmetries, the parametric oracle, orientation sign flip, five affine transforms, intersection kind, `onSegment`, cross/area scaling, and hull vertices. For the first three isometries, squared distance stays constant; for `scale2`, it increases ×4; for shear, no invalid distance assertion is made.

**randomCase** generates seeded random inputs: 2,000 general sets and 500 deliberately collinear sets, including degenerate segments.

**check** always throws `AssertionError` on failure regardless of JVM `-ea`. If any trial fails, the final success stdout is omitted; the error message includes the trial index and transform.

## 12. Complexity and Scope of Guarantees

For two segments and integer `long` coordinates, a single orientation, `onSegment`, or intersection check performs **O(1) geometric operations** under a unit-cost arithmetic model. In `BigInteger`, actual runtime depends on bit length, though with `long` inputs and `long` matrices intermediate bit sizes remain bounded.

For h points:
- `signedDoubleArea` takes O(h).
- Monotone chain `convexHull` takes O(h log h) time and O(h) space for sorting and two scan passes.
- Transforming h points through K matrices takes O(Kh) to map; checking the hull brings total time to **O(Kh log h)**.

Across T test cases, the harness scales as:

\[
\boxed{O(TK h\log h)}
\]

for the hull checks, plus `BigInteger` and oracle cross-check costs. The demo uses T=2500, K=5, h=6; this is a small functional verification harness, not a million-point hull benchmark.

**Important limitation:** Metamorphic tests provide empirical evidence and find bugs, yet **they do not prove correctness on all inputs**. Combine them with mathematical proofs, independent oracles, and regression cases.

## 13. Common Mistakes

1. Expecting every invertible affine map to preserve Euclidean distance.
2. Expecting reflection to preserve orientation sign.
3. Expecting `scale2` to preserve area or squared distance.
4. Including a det=0 projection in a test asserting segment-intersection invariance.
5. Comparing raw hull lists by index after reflection without normalizing cyclic order.
6. Ignoring collinear points and duplicates in the convex hull contract.
7. Generating only independent random endpoints without deliberate collinear cases.
8. Forgetting that endpoints count in closed segments.
9. Assuming overlapping AABBs imply segment intersection.
10. Checking orientation in `long` by subtracting before converting to `BigInteger`.
11. Using `double` and an arbitrary absolute epsilon on integer coordinates.
12. Calling Java `longValue` without overflow checks when mapping affine images.
13. Comparing raw cross magnitudes instead of multiplying by `det(M)` in tests.
14. Comparing signed area against non-negative geometric area without taking absolute value.
15. Claiming the hull vertex correspondence holds under singular affine maps.
16. Equating geometric set equality with vertex serialization order.
17. Not testing segment swapping or endpoint reversal.
18. Using the main algorithm itself as its own oracle.
19. Failing to test duplicates, degenerate segments, vertical lines, and collinear points.
20. Using Java `assert` without `-ea`, disabling checks silently.
21. Not logging seed/trial when catching a rare failure.
22. Treating an `ArithmeticException` from `long` overflow as a counterexample to a mathematical theorem.
23. Expecting AABBs to stay invariant under rotation or shear.
24. Assuming shear preserves distance simply because shear has det=1.
25. Checking only orientation sign rather than the determinant multiplication law.
26. Failing to distinguish "invariant" properties from "equivariant/scaling" laws.
27. Omitting counterexamples of false assumptions from the test suite.
28. Assuming passing thousands of tests equals a complete proof.
29. Not shrinking and saving regression cases from discovered bugs.
30. Failing to check collinear hull policies or closed/open segment conventions.

## 14. Self-Check Questions

**Question 1.** What is metamorphic testing?

**Answer:** Testing proven mathematical relationships between outputs on original inputs and transformed inputs; useful when ground-truth outputs are hard to compute directly for every case.

**Question 2.** Does swapping the two segments change their intersection set?

**Answer:** No, because S1∩S2=S2∩S1.

**Question 3.** How does swapping A, B to B, A change orientation?

**Answer:** It flips the sign; meanwhile segments AB and BA are the exact same point set.

**Question 4.** Condition for an affine map to preserve segment intersection kind NONE/POINT/OVERLAP?

**Answer:** det(M)≠0, i.e., the affine map is invertible.

**Question 5.** Formula for orientation after an affine map?

**Answer:** orient(TA,TB,TC)=det(M)orient(A,B,C).

**Question 6.** Why does reflection flip orientation sign?

**Answer:** Reflection has a negative determinant.

**Question 7.** Why does `scale2` multiply area by 4?

**Answer:** det([[2,0],[0,2]])=4.

**Question 8.** Scaling by ×2 multiplies squared distance by what factor?

**Answer:** Four, since d'²=s²d².

**Question 9.** Shear x'=x+y turns d²((0,0),(1,1)) into what?

**Answer:** 5, from mapped point (2,1), compared to 2 originally.

**Question 10.** When testing convex hull across reflection, what should be compared?

**Answer:** The sets of extreme vertices after transformation, not raw list elements by index.

**Question 11.** Why generate collinear points intentionally?

**Answer:** Independent random coordinates rarely hit tricky collinear branches.

**Question 12.** Does projection (x,y)→(x,0) preserve segment intersection kind?

**Answer:** No; two parallel disjoint segments can collapse into overlapping segments.

**Question 13.** How does `BigInteger` help when testing orientation on `long` coordinates?

**Answer:** Prevents overflow in coordinate differences and products before taking the sign.

**Question 14.** Condition for a linear matrix M to preserve squared distance?

**Answer:** MᵀM=I.

**Question 15.** How does the parametric oracle differ from four-orientation segment intersection?

**Answer:** It checks t,u∈[0,1] of the line intersection using exact integer fractions instead of comparing endpoint sides.

**Question 16.** What is the risk of using Java `assert` without `-ea`?

**Answer:** Assertions can be disabled, making tests report completion without actually checking conditions.

**Question 17.** Why is a fixed random seed useful?

**Answer:** It reproduces failing cases deterministically so they can be shrunk and saved as regression tests.

**Question 18.** Does passing 2,500 test cases prove correctness for all inputs?

**Answer:** No. Prove the relationships mathematically and treat tests/oracles as supporting evidence.

**Summary:** Design geometric tests using **symmetries, invertible affine transformations, and determinant laws**. Segment intersection kind, point-on-segment membership, and extreme hull vertex sets are preserved appropriately; orientation and signed area **multiply by det(M)**; distances are preserved only by isometries or scale by s² under uniform scaling. For reliable tests, use **integer coordinates computed with BigInteger**, deliberate collinear/degenerate cases, fixed seeds, parametric oracles, and counterexamples to false assumptions.
