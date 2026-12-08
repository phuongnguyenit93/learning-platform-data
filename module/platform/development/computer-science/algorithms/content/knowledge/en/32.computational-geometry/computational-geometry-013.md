# Predicate Precision and Choosing Between Integers and Floating Point

In **computational geometry**, many questions demand an **absolute true-or-false decision**: whether three points turn left or right, whether two segments intersect, whether a point lies on an edge or inside a polygon, or whether a point is a convex hull vertex. These decisions are known as **geometric predicates**. They differ from approximate measurements such as Euclidean length, angle, and perimeter. Even a tiny error in a cross product can flip a predicate's sign, corrupting the topological structure of an entire geometric algorithm.

This lesson belongs to **Computational Geometry** in Computer Science Algorithms. We learn how to choose among `int`, `long`, `BigInteger`, `double`, `BigDecimal`, and **exact rational fractions**; prove overflow bounds; spot IEEE-754 rounding errors; implement **orientation, on-segment, segment intersection, shoelace area, convex hull, point-in-polygon, and rational line intersection**; understand when `EPS` is a dangerous heuristic; and see when **robust/adaptive predicates** are needed.

The Java 17 program at the end uses **BigInteger for every exact decision on signed `long` coordinates**, includes counterexamples for `double`, and cross-checks independent oracles across **77,932 test cases**.

## 1. Predicate or Measurement?

A **geometric predicate** returns a discrete result:
- `orientation(A,B,C)`: positive (left turn), negative (right turn), zero (collinear).
- `onSegment(A,B,P)`: whether P lies on **closed segment** AB.
- `segmentsIntersect(A,B,C,D)`: whether two segments share at least one point, **including endpoint touches and overlaps**.
- `pointInPolygon(P)`: `INSIDE`, `BOUNDARY`, or `OUTSIDE`.
- `inCircle(A,B,C,D)` in Delaunay triangulation: whether D lies inside/outside/on the circle, depending on the orientation of the first three points.

A **measurement** returns a numeric quantity such as distance, angle, intersection coordinates, or area. Sometimes printing to 6 decimal places makes floating point sufficient; yet when a measurement is used to decide **exact ordering**, comparing squared values in integer arithmetic avoids approximate square roots.

| Requirement | Suitable approach for integer inputs |
| --- | --- |
| Determine left / right / collinear | **Exact integer** cross product |
| Point on edge, segment intersection | Orientation + closed interval checks |
| Compare distances | **Squared distance**, no `sqrt` needed |
| Polygon area | Exact integer **twice area** |
| Convex hull | Strict comparator sorting + exact orientation |
| Line–line intersection | Coordinates can be **rational fractions** |
| Print distance, angle, perimeter | `double` with controlled error requirements |

**Rule:** choose types based on **intermediate values that can arise**, not solely on the type of input coordinates.

## 2. Three-Point Orientation via Cross Product

Given A=(aₓ,aᵧ), B=(bₓ,bᵧ), C=(cₓ,cᵧ), define:

\[
\boxed{
D(A,B,C)=(b_x-a_x)(c_y-a_y)
-(b_y-a_y)(c_x-a_x).
}
\]

D is the **cross product** of vectors B−A and C−A; it is also **twice the signed area** of triangle ABC.

- `D>0`: A→B→C is **counterclockwise (CCW)**, C lies to the **left** of ray A→B.
- `D<0`: turns right, clockwise.
- `D=0`: collinear, including when two points coincide.

Examples:

~~~text
A=(0,0), B=(4,0), C=(2,3)
D(A,B,C) = 4*3 - 0*2 = 12     LEFT
D(A,C,B) = 2*0 - 3*4 = -12   RIGHT
D(A,B,(2,0)) = 0             COLLINEAR
~~~

Do not reorder arguments arbitrarily: swapping B and C flips the sign. Algorithms like Andrew's convex hull, segment intersection, ray casting, and polygon clipping depend on **signs**, making them highly sensitive to overflow and rounding.

## 3. Why Can long Arithmetic Still Fail?

`int` has 32 bits and `long` has 64 signed bits, yet **the product of two coordinate differences** can require much more.

### A. Overflow During Multiplication

~~~text
A=(0,0)
B=(4000000000,0)
C=(0,4000000000)

D exact = 4000000000 * 4000000000
        = 16000000000000000000
~~~

`Long.MAX_VALUE=9223372036854775807`. The exact product above **exceeds the `long` limit**, so `(b.x-a.x)*(c.y-a.y)` in `long` wraps around to a negative number. A **left** turn can be misread as a **right** turn.

### B. Overflow Immediately at Subtraction

~~~text
A=(Long.MIN_VALUE,0)
B=(Long.MAX_VALUE,0)
C=(0,1)

B.x - A.x = 18446744073709551615
D exact   = 18446744073709551615
~~~

The mathematical difference already exceeds `long`. Writing `BigInteger.valueOf(b.x-a.x)` overflows **before** conversion, passing a wrong value to `BigInteger`.

Correct code:

~~~java
BigInteger dx = BigInteger.valueOf(b.x())
        .subtract(BigInteger.valueOf(a.x()));
~~~

Always **convert each raw operand first**, then subtract/multiply/add.

### C. Proving Bounds Where long Suffices

If all coordinates satisfy `|x|,|y|≤B`, each difference has magnitude at most 2B, so:

\[
|D|\le |dx_1dy_2|+|dy_1dx_2|\le 8B^2.
\]

If `8B²≤Long.MAX_VALUE`, that is a **conservative sufficient condition** to compute a single D in `long` (with all subtractions and products in `long`). For B=10^9, `8×10^{18}<9.22×10^{18}`, so `long` works for a single cross. Yet for B=2×10^9, `32×10^{18}` already exceeds `long`.

A bound for one orientation **does not automatically ensure** that a shoelace sum across thousands of edges fits in `long`. For arbitrary signed `long` magnitudes, the program uses `BigInteger` to avoid extra assumptions.

`Math.subtractExact` and `Math.multiplyExact` help **detect** overflow on a `long` fast path; when high throughput is needed, use checked `long` with `BigInteger` fallback rather than silently wrapping.

## 4. Squared Distance and Measurements

Euclidean distance between A and B is:

\[
\sqrt{(b_x-a_x)^2+(b_y-a_y)^2}.
\]

When merely comparing two distances, **compare squares**:

\[
\boxed{D^2(A,B)=(b_x-a_x)^2+(b_y-a_y)^2.}
\]

Square root is increasing on non-negative numbers, so comparing D² yields the exact same order without `sqrt` rounding error.

Example A=(0,0), B=(4×10^9,4×10^9):

~~~text
D² = (4000000000)^2 + (4000000000)^2
   = 32000000000000000000 (> Long.MAX_VALUE)
~~~

Here all subtractions, squares, and additions use `BigInteger`. If **printing distance to a given decimal accuracy** is required, `Math.hypot` on `double` is an **approximate measurement**, distinct from exact order comparisons.

Similarly, to test whether P lies inside or on a circle with integer center O and integer radius r, compare `D²(O,P)≤r²` in `BigInteger`. If radius/center are rational or a problem needs Delaunay's `inCircle` determinant sign, design dedicated predicates and bounds.

## 5. Point on Segment AB

Collinearity of three points is **insufficient** to prove P lies on finite segment AB. We need:

\[
D(A,B,P)=0
\]

and:

\[
\min(a_x,b_x)\le p_x\le\max(a_x,b_x),\quad
\min(a_y,b_y)\le p_y\le\max(a_y,b_y).
\]

Example AB=(0,0)–(4,0):
- P=(2,0): on segment.
- P=(7,0): collinear yet **outside** segment.
- P=(4,0): endpoint, still on segment.

**Degenerate case A=B:** the segment contains only **one point**. Cross(A,B,P) is always 0, while the degenerate x/y intervals force P=A. Thus the formula handles zero-length segments as well.

Do not use `|AP|+|PB|≈|AB|` with EPS for integer coordinates: that needlessly introduces square roots and rounding error.

## 6. Segment–Segment Intersection, Including Endpoints and Overlaps

For AB and CD, compute:

\[
o_1=D(A,B,C),\quad o_2=D(A,B,D),
\quad o_3=D(C,D,A),\quad o_4=D(C,D,B).
\]

If `o₁,o₂` have **strictly opposite signs** and `o₃,o₄` have strictly opposite signs, the segments **cross in their interiors**, not merely at endpoints.

However, zero cases must be checked explicitly:
- o₁=0 and **C lies on AB**;
- o₂=0 and **D lies on AB**;
- o₃=0 and **A lies on CD**;
- o₄=0 and **B lies on CD**.

If any of these holds, the segments intersect. Otherwise, if strict crossing also fails, they do not intersect.

| AB | CD | Intersect? |
| --- | --- | --- |
| (0,0)–(4,0) | (2,−2)–(2,2) | Yes, proper crossing |
| (0,0)–(4,0) | (4,0)–(5,5) | Yes, endpoint touch |
| (0,0)–(4,0) | (2,0)–(6,0) | Yes, overlap |
| (0,0)–(2,0) | (3,0)–(4,0) | No, collinear disjoint |
| (2,0)–(2,0) | (0,0)–(4,0) | Yes, degenerate point on segment |
| (2,1)–(2,1) | (0,0)–(4,0) | No |

**Important counterexample:** all four orientations can be 0 when AB and CD are **collinear yet disjoint**. Checking only `o₁×o₂≤0` and `o₃×o₄≤0` without **closed-interval** checks gives the wrong answer.

Compare signs via `signum()` rather than multiplying two `BigInteger` values solely to test opposite signs; it is simpler and avoids unneeded multiplication.

## 7. When Intersection Coordinates Are Needed, Use Fractions

Integer inputs do not guarantee integer line intersection coordinates. Given:

\[
A+t(B-A)=C+u(D-C).
\]

Let `r=B−A`, `s=D−C`, `q=C−A`. If the lines are not parallel (`den=cross(r,s)≠0`):

\[
\boxed{t=\frac{cross(q,s)}{cross(r,s)},\qquad I=A+t\,r.}
\]

Coordinates of I are ratios of integer determinants. Store **`BigInteger` numerator and denominator**, normalize the denominator positive, and divide by `gcd` to reduce, avoiding any cast to `double`.

Example:

~~~text
AB: (0,0)–(3,2)
CD: (0,2)–(3,0)

Line intersection: (3/2,1)
~~~

If `den=0`, the two lines are **parallel distinct or coincident**, so there is no **unique single intersection point**. The function returns `null` in both cases under a documented contract.

Intersection of two **infinite lines** differs from intersection of two **finite segments**. When `den` is nonzero, to check whether the crossing lies on both segments you must verify `t,u∈[0,1]` (comparing exact integer numerators/denominators) or run the segment intersection predicate. When segments are collinear, their intersection may be empty, a point, or a segment.

## 8. Polygon Area via Shoelace Formula

For ordered boundary vertices `P_0,...,P_{h-1}` with `P_h=P_0`, **twice the signed area** is:

\[
\boxed{2S_{\rm signed}=
\sum_{i=0}^{h-1}(x_i y_{i+1}-y_i x_{i+1}).}
\]

- CCW vertices: `2S_signed>0`.
- CW vertices: `2S_signed<0`.
- Geometric area is `|2S_signed|/2`; for integer coordinates, twice area is an **exact integer**.

For example, rectangle `[(0,0),(4,0),(4,3),(0,3)]` has `2S=24`, area 12. Reversing vertex order gives `2S=−24`.

Use `BigInteger` for both products and **the running sum**, because polygons with many edges can overflow `long` in the sum even when individual products fit in `long`. If `|2S|` is odd, print exact area as `|2S|/2` or integer plus `.5`.

Distinguish **simple** polygons from self-intersecting ones: shoelace gives signed algebraic area, not automatically union area under every fill rule.

## 9. Andrew's Monotone Chain Convex Hull

The **convex hull** is the smallest convex set containing all input points. Monotone chain steps:

1. Sort ascending by x then y; use `Long.compare` or `comparingLong`, never `(int)(a.x-b.x)`.
2. Remove duplicate coordinates.
3. Build **lower hull** scanning left to right.
4. Build **upper hull** scanning right to left.
5. Whenever the last three vertices give `orientation≤0`, pop the middle vertex (not a strict left turn).
6. Drop both duplicated endpoints and concatenate lower and upper.

Using `≤0` **drops intermediate collinear edge points**, keeping only **extreme vertices**. If a problem wants **all points on hull edges**, change the policy and handle the all-collinear case separately.

Example:

~~~text
Input set:
[(0,0),(4,0),(4,3),(0,3),(2,2),(4,0)]

CCW convex hull:
[(0,0),(4,0),(4,3),(0,3)]
~~~

An empty input gives an empty hull; one point gives a one-point hull; an all-collinear set with at least two distinct positions gives **the two extreme endpoints**.

Complexity: `O(h log h)` comparisons to sort h points, then `O(h)` amortized orientation calls; space `O(h)`. A wrong orientation sign from overflow or `double` rounding can drop a genuine extreme corner, not just cause a tiny area error.

## 10. Point in Polygon: Exact-Boundary Ray Casting

Given a non-self-intersecting **simple polygon** ordered around its boundary without repeating the start vertex at the end, classify P:
- `BOUNDARY` if P lies on any edge (via `onSegment`).
- `INSIDE` if a rightward ray from P crosses the boundary an **odd** number of times.
- `OUTSIDE` if it crosses an **even** number of times.

**Avoid double-counting vertices:** edge A→B crosses horizontal line y=P.y when:

~~~text
(A.y > P.y) != (B.y > P.y)
~~~

This is the **half-open y rule**. Horizontal edges never cross that condition, while points lying on them are already handled by `onSegment`.

For crossing edges, there is no need to divide in `double` for the crossing x-coordinate. Let `o=D(A,B,P)`:
- Upward edge (`B.y>A.y`): ray crossing lies **to the right of P** when `o>0`.
- Downward edge (`B.y<A.y`): ray crossing lies to the right when `o<0`.

When true, toggle boolean `inside`.

Example:

~~~text
Rectangle=[(0,0),(4,0),(4,3),(0,3)]
P=(2,2): INSIDE
P=(4,1): BOUNDARY
P=(5,1): OUTSIDE
~~~

The code includes an independent **winding number** oracle to cross-check ray casting on simple polygons. On self-intersecting polygons, parity and winding number can define different interiors; never assume equivalence when the simple-polygon contract is broken.

## 11. Double Rounding Errors and the EPS Problem

Java `double` is binary64, having **53 bits of significand precision**, so the gap between adjacent representable values (*ULP*) grows with magnitude. Not every large integer has an exact `double` representation.

### Example Where double Loses Even the Orientation Sign

Consider **exact integer** points:

~~~text
A=(0,0)
B=(1000000000000000000,1000000000000000000)
C=(1000000000000000001,1000000000000000002)

Exact cross = 1000000000000000000  (>0)
Double cross after casting coords = 0.0
~~~

`10^18+1` and `10^18+2` are both closer to `10^18` than the ULP spacing there, so they round to the exact same `double`. Information is lost **before** computing cross; shrinking EPS cannot recover a positive sign from 0.0.

### An Absolute EPS Can Be Too Large or Too Small

Much code writes:

~~~text
if (abs(cross) < 1e-9) return COLLINEAR;
else return sign(cross);
~~~

Yet cross has units of **squared coordinates**; scaling coordinates by k scales cross by k². With:

~~~text
A=(0,0)
B=(1e-12,0)
C=(0,1e-12)

Mathematical cross = 1e-24 > 0
EPS = 1e-9 => misclassified as COLLINEAR
~~~

Conversely, on huge coordinates, the rounding error of subtracting two large products can exceed 1e-9 while still tiny relative to the data; a fixed EPS ignores numerical conditioning.

**The right approach:** if you have a **proven error bound** for the `double` calculation and the computed determinant magnitude exceeds that bound, its sign is certified. If uncertain, fall back to higher precision. A heuristic like `eps*(|dx1*dy2|+|dy1*dx2|)` acts as a **certificate** only when `eps` is rigorously derived from floating-point error analysis of those operations.

### EPS Can Break Comparators

The relation "a≈b if |a−b|<EPS" is **not transitive**. You can have a≈b and b≈c without a≈c. If a sort comparator returns 0 when two coordinates differ by less than EPS, it can violate ordering contracts, break sweep lines, or cause Java sort to fail with inconsistent-comparator exceptions.

In code:
- Sort integer coordinates using `Long.compare` / `Comparator.comparingLong`.
- Sort finite `double` coordinates using `Double.compare` for a consistent total order.
- If **clustering nearby points** by a threshold, use a dedicated clustering rule rather than turning "close" into comparator "equality".

### NaN, Infinity, and −0.0

Floating point includes NaN, ±Infinity, and ±0.0. Checks like `det>eps` and `det<−eps` both evaluate to false when `det` is NaN, silently misclassifying as "collinear". For algorithms requiring finite coordinates, validate `Double.isFinite` and explicitly reject or handle invalid inputs. Never assume float comparisons obey real-number ordering axioms.

## 12. Choosing Between int, long, BigInteger, BigDecimal, or Rational

| Type | Benefits | Key Caveats |
| --- | --- | --- |
| `int` | Compact, fast, small coordinates | Differences/products overflow `int` easily |
| `long` | Safe for many bounded problems | Must prove bounds on differences, products, **and sums** |
| `BigInteger` | Exact on signed `long` inputs and huge intermediates | Allocation overhead and multi-bit multiplication cost |
| `double` | Good for approximate metrics, sqrt, angles, measured inputs | ULP spacing, cancellation, NaN; near-zero predicates are hard |
| `BigDecimal(String)` | Preserves finite decimal strings exactly | Cannot recover original precision if already cast to `double` |
| `Rational(BigInteger)` | **Exact** rational intersection coordinates | Must reduce; compare safely via cross-multiplication / common denominator |

**Choose by data source:**
- **Exact integer** coordinates needing predicates: prefer `long` with proven bounds, or `BigInteger`.
- **Finite decimal strings** such as `"0.125"`: parse `new BigDecimal("0.125")`, scale to integers or `Rational`, then compute exact determinants.
- Coordinates already in **`double`**: if exact predicates on **the stored binary64 values** are required, use **robust/adaptive exact predicates** (e.g., adaptive orientation) to certify determinant signs on binary64 inputs. `BigDecimal.valueOf(double)` converts the stored `double` value's decimal string; it cannot recover digits lost prior to rounding.
- Outputs needing only **approximate distance/angle**: `Math.hypot` and `Math.atan2` are appropriate within required error tolerances.

A practical optimization pairs a **`long` fast path with `Math.*Exact`**, falling back to `BigInteger` on overflow — provided no `long` operation can silently overflow before the fallback condition triggers.

## 13. Java 17: Exact Geometry Program and Verification

File **GeometryPrecisionDemo.java** is a standalone program containing:
- `Pt(long x,long y)`, `BigInteger` `orientation`, `distanceSquared`;
- `onSegment`, `segmentsIntersect`, `lineIntersection` returning `RationalPt`;
- `twiceSignedArea`, Andrew's `convexHull`, exact `pointInPolygon`;
- `orientationDouble` and `fixedEpsSign` illustrating **non-robust** pitfalls;
- Three oracles: expanded determinant, segment intersection via **rational linear system**, and point-in-polygon via **winding number**.
- Deterministic test suite covering a 4×4 grid, degenerate segments, and extreme signed `long` coordinates.

~~~java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

public class GeometryPrecisionDemo {
    static final BigInteger ZERO = BigInteger.ZERO;
    static final BigInteger ONE = BigInteger.ONE;

    record Pt(long x, long y) {
        @Override public String toString() {
            return "(" + x + "," + y + ")";
        }
    }
    record DoublePt(double x, double y) {}
    enum Location { INSIDE, BOUNDARY, OUTSIDE }

    static BigInteger bi(long x) {
        return BigInteger.valueOf(x);
    }
    // Convert both coordinates separately before subtracting.
    static BigInteger diff(long a, long b) {
        return bi(a).subtract(bi(b));
    }
    static BigInteger crossVec(
            BigInteger ax, BigInteger ay,
            BigInteger bx, BigInteger by) {
        return ax.multiply(by).subtract(ay.multiply(bx));
    }
    // Exact across the entire signed long coordinate range.
    static BigInteger orientation(Pt a, Pt b, Pt c) {
        return crossVec(
                diff(b.x(), a.x()), diff(b.y(), a.y()),
                diff(c.x(), a.x()), diff(c.y(), a.y()));
    }
    // Oracle via expanded determinant formula.
    static BigInteger orientationOracle(Pt a, Pt b, Pt c) {
        return bi(a.x()).multiply(diff(b.y(), c.y()))
                .add(bi(b.x()).multiply(diff(c.y(), a.y())))
                .add(bi(c.x()).multiply(diff(a.y(), b.y())));
    }
    static BigInteger distanceSquared(Pt a, Pt b) {
        BigInteger dx = diff(b.x(), a.x());
        BigInteger dy = diff(b.y(), a.y());
        return dx.multiply(dx).add(dy.multiply(dy));
    }
    static boolean between(long a, long x, long b) {
        return Math.min(a, b) <= x
                && x <= Math.max(a, b);
    }
    static boolean onSegment(Pt a, Pt b, Pt p) {
        return orientation(a,b,p).signum() == 0
                && between(a.x(), p.x(), b.x())
                && between(a.y(), p.y(), b.y());
    }
    static boolean opposite(BigInteger x, BigInteger y) {
        return x.signum() * y.signum() < 0;
    }
    // Intersection includes endpoint touches, overlaps, and degenerate segments.
    static boolean segmentsIntersect(
            Pt a, Pt b, Pt c, Pt d) {
        BigInteger o1 = orientation(a,b,c);
        BigInteger o2 = orientation(a,b,d);
        BigInteger o3 = orientation(c,d,a);
        BigInteger o4 = orientation(c,d,b);
        if (o1.signum()==0 && onSegment(a,b,c)) return true;
        if (o2.signum()==0 && onSegment(a,b,d)) return true;
        if (o3.signum()==0 && onSegment(c,d,a)) return true;
        if (o4.signum()==0 && onSegment(c,d,b)) return true;
        return opposite(o1,o2) && opposite(o3,o4);
    }

    // Alternative oracle: A+t(B-A)=C+u(D-C), 0<=t,u<=1.
    static boolean segmentOracle(Pt a, Pt b, Pt c, Pt d) {
        if (a.equals(b)) return onSegment(c,d,a);
        if (c.equals(d)) return onSegment(a,b,c);
        BigInteger rx=diff(b.x(),a.x()), ry=diff(b.y(),a.y());
        BigInteger sx=diff(d.x(),c.x()), sy=diff(d.y(),c.y());
        BigInteger qx=diff(c.x(),a.x()), qy=diff(c.y(),a.y());
        BigInteger den=crossVec(rx,ry,sx,sy);

        if (den.signum()==0) {
            if (crossVec(qx,qy,rx,ry).signum()!=0)
                return false;
            // Same line: intersection of both x/y projections.
            return Math.max(Math.min(a.x(),b.x()),
                            Math.min(c.x(),d.x()))
                    <= Math.min(Math.max(a.x(),b.x()),
                                Math.max(c.x(),d.x()))
                && Math.max(Math.min(a.y(),b.y()),
                            Math.min(c.y(),d.y()))
                    <= Math.min(Math.max(a.y(),b.y()),
                                Math.max(c.y(),d.y()));
        }
        BigInteger t=crossVec(qx,qy,sx,sy);
        BigInteger u=crossVec(qx,qy,rx,ry);
        if (den.signum()<0) {
            den=den.negate(); t=t.negate(); u=u.negate();
        }
        return t.signum()>=0 && t.compareTo(den)<=0
                && u.signum()>=0 && u.compareTo(den)<=0;
    }

    // Fraction with positive, reduced denominator.
    record Fraction(BigInteger num, BigInteger den) {
        Fraction {
            if (den.signum()==0)
                throw new ArithmeticException("Zero denominator");
            if (den.signum()<0) {
                num=num.negate(); den=den.negate();
            }
            BigInteger g=num.gcd(den);
            num=num.divide(g); den=den.divide(g);
        }
        @Override public String toString() {
            return den.equals(ONE)
                    ? num.toString() : num+"/"+den;
        }
    }
    record RationalPt(Fraction x, Fraction y) {
        @Override public String toString() {
            return "("+x+","+y+")";
        }
    }
    // Infinite LINE intersection, null if not unique.
    static RationalPt lineIntersection(
            Pt a, Pt b, Pt c, Pt d) {
        BigInteger rx=diff(b.x(),a.x()), ry=diff(b.y(),a.y());
        BigInteger sx=diff(d.x(),c.x()), sy=diff(d.y(),c.y());
        BigInteger qx=diff(c.x(),a.x()), qy=diff(c.y(),a.y());
        BigInteger den=crossVec(rx,ry,sx,sy);
        if (den.signum()==0) return null;
        BigInteger tNum=crossVec(qx,qy,sx,sy);
        BigInteger xNum=bi(a.x()).multiply(den)
                .add(rx.multiply(tNum));
        BigInteger yNum=bi(a.y()).multiply(den)
                .add(ry.multiply(tNum));
        return new RationalPt(
                new Fraction(xNum,den),
                new Fraction(yNum,den));
    }
    static BigInteger twiceSignedArea(List<Pt> poly) {
        BigInteger sum=ZERO;
        for (int i=0; i<poly.size(); i++) {
            Pt a=poly.get(i);
            Pt b=poly.get((i+1)%poly.size());
            sum=sum.add(bi(a.x()).multiply(bi(b.y()))
                    .subtract(bi(a.y()).multiply(bi(b.x()))));
        }
        return sum;
    }

    static void appendHull(List<Pt> chain, Pt p) {
        while (chain.size()>=2
                && orientation(chain.get(chain.size()-2),
                    chain.get(chain.size()-1),p).signum()<=0)
            chain.remove(chain.size()-1);
        chain.add(p);
    }
    // CCW hull, dropping duplicates and intermediate collinear points.
    static List<Pt> convexHull(List<Pt> input) {
        List<Pt> sorted=new ArrayList<>(input);
        sorted.sort(Comparator.comparingLong(Pt::x)
                .thenComparingLong(Pt::y));
        List<Pt> unique=new ArrayList<>();
        for (Pt p:sorted)
            if (unique.isEmpty()
                    || !unique.get(unique.size()-1).equals(p))
                unique.add(p);
        if (unique.size()<=1) return unique;

        List<Pt> lower=new ArrayList<>();
        List<Pt> upper=new ArrayList<>();
        for (Pt p:unique) appendHull(lower,p);
        for (int i=unique.size()-1;i>=0;i--)
            appendHull(upper,unique.get(i));
        lower.remove(lower.size()-1);
        upper.remove(upper.size()-1);
        lower.addAll(upper);
        return lower;
    }

    // SIMPLE polygon, without repeating the first vertex at the end.
    static Location pointInPolygon(List<Pt> poly, Pt p) {
        if (poly.size()<3)
            throw new IllegalArgumentException(
                    "Need simple polygon with >=3 vertices");
        boolean inside=false;
        for (int i=0;i<poly.size();i++) {
            Pt a=poly.get(i), b=poly.get((i+1)%poly.size());
            if (onSegment(a,b,p)) return Location.BOUNDARY;

            if ((a.y()>p.y()) != (b.y()>p.y())) {
                int s=orientation(a,b,p).signum();
                boolean right=b.y()>a.y() ? s>0 : s<0;
                if (right) inside=!inside;
            }
        }
        return inside?Location.INSIDE:Location.OUTSIDE;
    }
    // PIP oracle using winding number instead of parity.
    static Location polygonOracle(List<Pt> poly, Pt p) {
        int winding=0;
        for (int i=0;i<poly.size();i++) {
            Pt a=poly.get(i), b=poly.get((i+1)%poly.size());
            if (onSegment(a,b,p)) return Location.BOUNDARY;
            int s=orientation(a,b,p).signum();
            if (a.y()<=p.y()) {
                if (b.y()>p.y() && s>0) winding++;
            } else {
                if (b.y()<=p.y() && s<0) winding--;
            }
        }
        return winding==0?Location.OUTSIDE:Location.INSIDE;
    }

    // NOT robust: only demonstrates double precision loss.
    static double orientationDouble(
            DoublePt a, DoublePt b, DoublePt c) {
        return (b.x()-a.x())*(c.y()-a.y())
                -(b.y()-a.y())*(c.x()-a.x());
    }
    static int fixedEpsSign(double det, double eps) {
        if (!Double.isFinite(det) || !Double.isFinite(eps)
                || eps<0)
            throw new IllegalArgumentException(
                    "Finite det/epsilon required");
        return det>eps ? 1 : det<-eps ? -1 : 0;
    }

    static int seed=4302026;
    static long nextUnsigned32() {
        seed=seed*1664525+1013904223;
        return Integer.toUnsignedLong(seed);
    }
    static long randomCoordinate() {
        int kind=(int)(nextUnsigned32()%6L);
        return switch(kind) {
            case 0 -> Long.MAX_VALUE;
            case 1 -> Long.MIN_VALUE;
            case 2 -> 1_000_000_000_000_000_000L;
            case 3 -> -1_000_000_000_000_000_000L;
            default -> nextUnsigned32()%2_000_001L
                    -1_000_000L;
        };
    }
    static Pt randomPoint() {
        return new Pt(randomCoordinate(),randomCoordinate());
    }
    record Stats(int orient, int segments, int polygons,
                 int randomOrient, int randomSegments) {
        int total() {
            return orient+segments+polygons
                    +randomOrient+randomSegments;
        }
    }

    static Stats verify() {
        List<Pt> grid=new ArrayList<>();
        for (long x=-1;x<=2;x++)
            for (long y=-1;y<=2;y++)
                grid.add(new Pt(x,y));

        int orient=0, segments=0;
        for (Pt a:grid) for (Pt b:grid) for (Pt c:grid) {
            if (!orientation(a,b,c).equals(
                    orientationOracle(a,b,c)))
                throw new AssertionError("Orientation mismatch");
            orient++;
        }
        for (Pt a:grid) for (Pt b:grid)
            for (Pt c:grid) for (Pt d:grid) {
                if (segmentsIntersect(a,b,c,d)
                        != segmentOracle(a,b,c,d))
                    throw new AssertionError("Segment mismatch");
                segments++;
            }

        List<Pt> rectangle=List.of(
                new Pt(0,0),new Pt(4,0),
                new Pt(4,3),new Pt(0,3));
        List<Pt> concave=List.of(
                new Pt(0,0),new Pt(5,0),new Pt(5,5),
                new Pt(3,2),new Pt(0,5));
        List<Pt> reversed=List.of(
                new Pt(0,3),new Pt(4,3),
                new Pt(4,0),new Pt(0,0));
        int polygons=0;
        for (List<Pt> poly:List.of(
                rectangle,concave,reversed))
            for (long x=-2;x<=7;x++)
                for (long y=-2;y<=7;y++) {
                    Pt p=new Pt(x,y);
                    if (pointInPolygon(poly,p)
                            != polygonOracle(poly,p))
                        throw new AssertionError("Polygon mismatch");
                    polygons++;
                }

        int randomOrient=0, randomSegments=0;
        for (int i=0;i<4000;i++) {
            Pt a=randomPoint(), b=randomPoint();
            Pt c=randomPoint(), d=randomPoint();
            if (!orientation(a,b,c).equals(
                    orientationOracle(a,b,c)))
                throw new AssertionError(
                        "Random orientation mismatch");
            randomOrient++;
            if (segmentsIntersect(a,b,c,d)
                    != segmentOracle(a,b,c,d))
                throw new AssertionError(
                        "Random segment mismatch");
            randomSegments++;
        }
        Stats stats=new Stats(
                orient,segments,polygons,
                randomOrient,randomSegments);
        if (orient!=4096 || segments!=65536
                || polygons!=300 || randomOrient!=4000
                || randomSegments!=4000 || stats.total()!=77932)
            throw new AssertionError("Unexpected test count");
        return stats;
    }

    public static void main(String[] args) {
        Pt zero=new Pt(0,0), right=new Pt(4,0),
                top=new Pt(2,3);
        System.out.println("orientation.left="
                +orientation(zero,right,top));
        System.out.println("orientation.right="
                +orientation(zero,top,right));
        System.out.println("orientation.collinear="
                +orientation(zero,right,new Pt(2,0)));

        System.out.println("orientation.large="
                +orientation(zero,new Pt(4_000_000_000L,0),
                    new Pt(0,4_000_000_000L)));
        System.out.println("orientation.subtractionOverflow="
                +orientation(new Pt(Long.MIN_VALUE,0),
                    new Pt(Long.MAX_VALUE,0),new Pt(0,1)));

        Pt nearB=new Pt(
                1_000_000_000_000_000_000L,
                1_000_000_000_000_000_000L);
        Pt nearC=new Pt(
                1_000_000_000_000_000_001L,
                1_000_000_000_000_000_002L);
        System.out.println("orientation.nearExact="
                +orientation(zero,nearB,nearC));
        System.out.println("orientation.nearDouble="
                +orientationDouble(
                    new DoublePt(0,0),
                    new DoublePt((double)nearB.x(),
                                 (double)nearB.y()),
                    new DoublePt((double)nearC.x(),
                                 (double)nearC.y())));

        double tiny=orientationDouble(
                new DoublePt(0,0),
                new DoublePt(1e-12,0),
                new DoublePt(0,1e-12));
        System.out.println("tiny.doubleDet="+tiny);
        System.out.println("tiny.fixedEpsSign="
                +fixedEpsSign(tiny,1e-9));

        System.out.println("segments.cross="
                +segmentsIntersect(zero,right,
                    new Pt(2,-2),new Pt(2,2)));
        System.out.println("segments.touch="
                +segmentsIntersect(zero,right,
                    right,new Pt(5,5)));
        System.out.println("segments.overlap="
                +segmentsIntersect(zero,right,
                    new Pt(2,0),new Pt(6,0)));
        System.out.println("segments.disjoint="
                +segmentsIntersect(zero,new Pt(2,0),
                    new Pt(3,0),right));
        System.out.println("segments.pointOn="
                +segmentsIntersect(new Pt(2,0),
                    new Pt(2,0),zero,right));
        System.out.println("segments.pointOff="
                +segmentsIntersect(new Pt(2,1),
                    new Pt(2,1),zero,right));

        System.out.println("line.intersection="
                +lineIntersection(zero,new Pt(3,2),
                    new Pt(0,2),new Pt(3,0)));

        List<Pt> rect=List.of(zero,right,
                new Pt(4,3),new Pt(0,3));
        List<Pt> reverse=List.of(
                new Pt(0,3),new Pt(4,3),right,zero);
        System.out.println("polygon.twiceArea="
                +twiceSignedArea(rect));
        System.out.println("polygon.reversedTwiceArea="
                +twiceSignedArea(reverse));
        System.out.println("polygon.inside="
                +pointInPolygon(rect,new Pt(2,2)));
        System.out.println("polygon.boundary="
                +pointInPolygon(rect,new Pt(4,1)));
        System.out.println("polygon.outside="
                +pointInPolygon(rect,new Pt(5,1)));

        List<Pt> input=new ArrayList<>(rect);
        input.add(new Pt(2,2));
        input.add(right);
        System.out.println("hull="+convexHull(input));
        System.out.println("distanceSquared.large="
                +distanceSquared(zero,
                    new Pt(4_000_000_000L,
                           4_000_000_000L)));

        Stats s=verify();
        System.out.println("verified.orientation="+s.orient());
        System.out.println("verified.segments="+s.segments());
        System.out.println("verified.polygon="+s.polygons());
        System.out.println("verified.randomTriples="
                +s.randomOrient());
        System.out.println("verified.randomSegments="
                +s.randomSegments());
        System.out.println("verified.total="+s.total());
    }
}
~~~

Save to **GeometryPrecisionDemo.java**, run with **JDK 17 or higher**:

~~~bash
javac GeometryPrecisionDemo.java
java GeometryPrecisionDemo
~~~

**Expected output:**

~~~text
orientation.left=12
orientation.right=-12
orientation.collinear=0
orientation.large=16000000000000000000
orientation.subtractionOverflow=18446744073709551615
orientation.nearExact=1000000000000000000
orientation.nearDouble=0.0
tiny.doubleDet=1.0E-24
tiny.fixedEpsSign=0
segments.cross=true
segments.touch=true
segments.overlap=true
segments.disjoint=false
segments.pointOn=true
segments.pointOff=false
line.intersection=(3/2,1)
polygon.twiceArea=24
polygon.reversedTwiceArea=-24
polygon.inside=INSIDE
polygon.boundary=BOUNDARY
polygon.outside=OUTSIDE
hull=[(0,0), (4,0), (4,3), (0,3)]
distanceSquared.large=32000000000000000000
verified.orientation=4096
verified.segments=65536
verified.polygon=300
verified.randomTriples=4000
verified.randomSegments=4000
verified.total=77932
~~~

### Interpreting the Output

`orientation.large` and `orientation.subtractionOverflow` exceed `Long.MAX_VALUE`, yet `BigInteger` returns the exact sign and value. `orientation.nearExact` is **positive 10^18**, whereas `orientation.nearDouble=0.0` because coordinates were rounded upon casting. `tiny.doubleDet` is positive while `fixedEpsSign=0`, showing EPS can erase a genuine turn.

Segment intersections handle **proper crossing, endpoint touch, overlap, collinear disjoint, and degenerate segments**. Line intersection returns the exact fraction `(3/2,1)`. Rectangle twice area is `24` or `−24` depending on vertex order. Convex hull drops interior point (2,2) and duplicate (4,0). Large squared distance exceeds signed `long`.

These counts **do not measure performance**: they count verification checks, not execution time or a certificate over all inputs.

## 14. Independent Verification Across 77,932 Cases

To avoid "an algorithm validating itself", the code uses oracles built on **different reasoning**:
1. **Orientation:** main formula uses `(B−A)×(C−A)`. The oracle uses expanded `a_x(b_y−c_y)+b_x(c_y−a_y)+c_x(a_y−b_y)`.
2. **Segment intersection:** main function uses four orientation signs and `onSegment`. The oracle solves the **rational parametric linear system**; when parallel, checks collinearity and projected interval overlap; when degenerate, checks points.
3. **Point in polygon:** main function is ray-casting **parity**; oracle is **winding number**. For simple polygons, both must match.

| Test Suite | Number of Checks |
| --- | ---: |
| All triples from a 4×4 grid of 16 points | `16^3=4096` |
| All quadruples (two ordered segments) from the same grid | `16^4=65536` |
| Three simple polygons, 100 query positions each | 300 |
| 4,000 pseudorandom quadruples, comparing orientation | 4,000 |
| Same 4,000 quadruples, comparing segment intersection | 4,000 |
| **Total** | **77,932** |

Tested segments may be **degenerate or coincident**, since start and end points are chosen independently. Polygons include a CCW rectangle, a CW rectangle, and a concave polygon. Random inputs include `Long.MIN_VALUE`, `Long.MAX_VALUE`, ±10^18, and small values, with a fixed seed for reproducibility.

The exact determinant model, parametric segment test, and winding-number polygon test agreed independently across all these groups: **zero discrepancies observed**. Finite testing does not replace mathematical proofs of determinants, closed-interval bounds, and exact integer arithmetic.

### Why Use Adversarial Tests?

If you only test coordinates in `0..10`, unsafe `int` or `double` math can pass millions of tests. Real edge cases include:
- Inputs fitting in `long` whose product of two differences **overflows `long`**.
- **Coordinate subtraction** overflowing before multiplication.
- Two integers near 10^18 collapsing to the same `double`.
- Nonzero cross values much smaller than an arbitrary absolute EPS.
- Disjoint collinear, endpoint-touching, overlapping, and degenerate segments.
- Concave polygons, CW/CCW reversals, and exact edge points.
- Hulls with duplicates and intermediate collinear points.

These cases target **boundary conditions** where geometry programs commonly fail.

## 15. Why Are These Exact Predicates Correct?

**Orientation:** the cross product is the 2×2 determinant of B−A and C−A. Its sign identifies the exact half-plane. `BigInteger` preserves every subtraction and product on `long` coordinates, preventing sign flips from overflow or rounding.

**On-segment:** P lies on AB if and only if it is collinear with A, B and lies within both closed coordinate intervals. The formula stays valid even for degenerate A=B.

**Segment intersection:** when non-collinear segments cross internally, each segment's endpoints lie on opposite sides of the other's line, giving two pairs of strictly opposite signs. For boundary intersections or collinear overlap, at least one endpoint lies on the other segment; `onSegment` covers those cases.

**Convex hull:** on each insertion, popping the middle vertex on right turns or collinearity maintains the convex boundary in lower and upper chains. After sorting, non-extreme interior and edge-interior points are discarded, and both chains concatenate into the hull. Exact orientation preserves the invariant.

**Ray casting:** for a simple polygon, the parity of rightward ray crossings decides inside/outside. Half-open y-intervals avoid double-counting vertices; orientation signs detect rightward crossings in integer arithmetic without floating-point division.

**Rational intersection:** the parametric solution `t=cross(C−A,D−C)/cross(B−A,D−C)` of two non-parallel lines is a ratio of integers. `BigInteger` and gcd reduction preserve exact coordinates. For **segment** intersection, also require `t,u∈[0,1]`.

## 16. Complexity

| Operation | Arithmetic Operations | Auxiliary Space |
| --- | --- | --- |
| Orientation, D², onSegment | O(1) additions/multiplications/comparisons | O(1) big integers |
| Segment intersection | O(1) orientations | O(1) big integers |
| Line–line intersection | O(1) determinants and gcd | O(1) fractions |
| Twice signed area for h vertices | O(h) | O(1) big integers beyond input |
| Convex hull of h points | O(h log h) comparisons, O(h) amortized orientations | O(h) |
| Point in h-edge polygon | O(h) | O(1) big integers |

In this table, O(1) counts **operations on numeric values**, not bit complexity of b-bit `BigInteger` multiplication. For signed `long` inputs, cross-product operands have bounded bit widths, making `BigInteger` practical for learning; for massive n, benchmark and consider a checked fast path.

## 17. Common Mistakes

| Mistake | Cause of Failure | Fix |
| --- | --- | --- |
| `long D=(bx-ax)*(cy-ay)-...` on unbounded coords | `long` subtraction/product overflows | Convert to BigInteger before subtracting |
| `BigInteger.valueOf(bx-ax)` | `long` overflows before conversion | Convert each raw operand separately |
| `(int)(x1-x2)` in Comparator | Overflows, violates ordering | `Long.compare` |
| Using `int` cross for `int` coordinates | Products can reach ~10^18 | Prove bounds and widen before multiplying |
| Comparing `double` cross against fixed EPS | Fails across scales and loses precision bits | Robust/exact predicates |
| Using EPS "approx equal" in a comparator | Relation is non-transitive | Strict total-order comparator |
| Casting large `long` to `double` then `BigDecimal` | Lost low bits cannot be recovered | Keep original integer data |
| Using only orientation=0 for `onSegment` | Collinear points outside segment | Check closed coordinate intervals |
| Using only `o₁o₂≤0` and `o₃o₄≤0` for intersection | Disjoint collinear segments have o=0 | Handle `onSegment` explicitly |
| Confusing line intersection with segment intersection | Crossing may lie outside segments | Check `t,u` in `[0,1]` |
| Returning `long` intersection when value is 3/2 | Truncates fractional part | Use `Rational` |
| Computing shoelace in `long` for large polygons | Running sum can overflow | `BigInteger` for products and sum |
| Skipping boundary checks before ray casting | Boundary points misclassified | Check `onSegment` first |
| Counting both adjacent edges at a shared vertex | Breaks parity | Half-open y-rule |
| Skipping deduplication in convex hull | Produces duplicate edges/vertices | Deduplicate points |
| Leaving collinear hull policy unspecified | Mismatches output contract | Fix `cross≤0` vs. `<0` |
| Not checking NaN/Infinity | `double` comparisons break real-number logic | Validate `isFinite` |
| Testing only small coordinates | Misses overflow and precision loss | Test `long` extremes |

## 18. Exercises and Solutions

**Exercise 1.** A=(0,0), B=(4,0), C=(2,3). Orientation?

*Answer:* 12>0, C lies to the left of A→B.

**Exercise 2.** What sign does swapping B and C in Exercise 1 give?

*Answer:* −12, because swapping the two vectors in cross negates the sign.

**Exercise 3.** Does P=(8,0) lie on AB with A=(0,0), B=(4,0)?

*Answer:* No; collinear yet outside x=[0,4].

**Exercise 4.** Does P=(2,0) lie on degenerate segment A=B=(2,0)?

*Answer:** Yes, the degenerate segment consists of that single point.

**Exercise 5.** Does `4×10^9×4×10^9` fit in signed `long`?

*Answer:* No, it equals `16×10^18 > Long.MAX_VALUE`.

**Exercise 6.** Why is converting `bx-ax` to `BigInteger` after subtracting insufficient?

*Answer:* `long` subtraction can overflow before conversion; convert both `bx` and `ax` separately.

**Exercise 7.** What is D² between (0,0) and (4×10^9,4×10^9)?

*Answer:* `32×10^18`, exceeding signed `long`.

**Exercise 8.** Do AB=(0,0)–(4,0) and CD=(2,−2)–(2,2) intersect?

*Answer:* Yes, at (2,0).

**Exercise 9.** Do two segments touching only at (4,0) intersect under this lesson's rules?

*Answer:* Yes, the lesson's contract uses closed segments including endpoints.

**Exercise 10.** Do collinear segments AB with x∈[0,2] and CD with x∈[3,4] intersect?

*Answer:* No, their projected intervals do not overlap.

**Exercise 11.** Line intersection of (0,0)–(3,2) and (0,2)–(3,0)?

*Answer:* (3/2,1); requires fractions if exactness is needed.

**Exercise 12.** What is 2S for rectangle (0,0),(4,0),(4,3),(0,3)?

*Answer:* 24. Reversing vertex order yields 2S=−24.

**Exercise 13.** Point-in-polygon for (4,1) on the rectangle above?

*Answer:* BOUNDARY, neither INSIDE nor OUTSIDE.

**Exercise 14.** Convex hull of the four rectangle corners plus (2,2)?

*Answer:* Still the four corners since (2,2) lies inside.

**Exercise 15.** When all points lie on a single line, what does Andrew's `cross≤0` drop?

*Answer:* Intermediate collinear points; it keeps only the two extreme points when at least two distinct points exist.

**Exercise 16.** Cross=10^−24 > 0, while EPS=10^−9. Is concluding collinear accurate?

*Answer:* No; EPS is 10^15 times larger than cross.

**Exercise 17.** Why can `long` values 10^18+1 and 10^18+2 collapse to the same `double`?

*Answer:* ULP spacing around 10^18 is larger than gaps of 1 or 2.

**Exercise 18.** Does calling `BigDecimal.valueOf` after casting `long` to `double` recover lost bits?

*Answer:* No, low-order bits were lost in the initial cast.

**Exercise 19.** Input `"0.125"` is an exact decimal. How do you compute exact orientation?

*Answer:* Parse via `BigDecimal(String)`, scale to common integers or `Rational`, then evaluate the `BigInteger` determinant.

**Exercise 20.** Why can a comparator treating two `double`s within EPS as equal fail?

*Answer:* Approximate equality is not transitive, causing inconsistent sort orderings.

**Exercise 21.** Why does ray casting use `(A.y>P.y)!=(B.y>P.y)`?

*Answer:* It applies the half-open rule so vertices are never double-counted.

**Exercise 22.** Can `long` compute a single orientation safely for `|x|,|y|≤10^9`?

*Answer:* Yes, by the sufficient bound `|D|≤8×10^18<Long.MAX_VALUE`, provided all intermediate steps use `long`. Multi-edge shoelace sums still need separate bounds.

**Exercise 23.** If you only need to print distance to 6 decimal places, is `BigInteger` required for `sqrt`?

*Answer:* No. `Math.hypot`/`double` is fine within error bounds; use integer D² for exact distance ordering.

**Exercise 24.** What is the complexity of Andrew's monotone chain convex hull?

*Answer:* O(n log n) sort comparisons plus O(n) amortized orientations, before bit complexity.

**Exercise 25.** Inputs are genuine `double`s and cross is very near 0. Can you claim an exact sign using an arbitrary EPS?

*Answer:* No; you need an **operation-specific certified error bound** or an adaptive/exact predicate for the binary64 inputs.

## 19. Checklist

1. Clarify whether coordinates are **exact integers, exact decimals, or measured doubles**.
2. Clarify whether you need an **exact predicate** or an **approximate measurement** within tolerance.
3. Prove bounds on **differences, products, and sums** if using `int`/`long`.
4. With `BigInteger`, **convert each coordinate before subtracting**.
5. For segment intersection, handle **boundaries and collinearity** rather than checking only sign products.
6. For line intersection, use `Rational` when crossings can be non-integer; check `t,u` for **segments**.
7. For polygons, compute integer `twiceArea`, run `onSegment` before parity, and apply half-open y rules.
8. For convex hulls, use a strict comparator, deduplicate, and lock down the collinear policy.
9. Never treat a fixed EPS or "tiny decimal" as an exactness guarantee.
10. For `double`, check NaN/Infinity and consider robust/adaptive predicates.
11. Test extreme `long` inputs, `double` precision loss, endpoint touches, degenerate segments, and concave/CW polygons.
12. Cross-check with **oracles using different formulas** and state tested case counts transparently without equating finite tests with proofs.

## Summary

In computational geometry, **predicates** are discrete decisions where a single wrong sign can corrupt an entire algorithm. Integer coordinates should use sufficiently wide integers or `BigInteger` for determinants, segment intersection, squared distances, and twice area. When line intersections yield fractional coordinates, `Rational` preserves exactness. For `double`, a fixed EPS cannot restore lost input bits and is not a universal guarantee for cross signs.

The Java 17 program provides a set of **exact predicates across the entire signed `long` domain** using `BigInteger` and `Rational`, while demonstrating how `double` can turn a large positive cross into 0.0. Checks were cross-verified against independent oracles across **77,932 cases**, including 65,536 small segment pairs and thousands of extreme `long` coordinates. General reliability still rests on **mathematical determinants, closed-interval checks, and exact integer arithmetic**, not solely on test counts.
