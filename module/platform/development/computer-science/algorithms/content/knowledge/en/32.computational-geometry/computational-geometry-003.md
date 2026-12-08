# Collinearity, Betweenness, and Point-on-Segment Tests

## 1. The Problem and Three Concepts to Distinguish

In **computational geometry**, three questions about points A, B, and P in the plane must be clearly distinguished:

1. **Collinearity:** Do A, B, and P lie on the same line?
2. **Betweenness:** Is P between A and B along that line?
3. **On-segment membership:** Does P belong to the finite segment AB, either including or excluding both endpoints?

Example:

~~~text
A=(1,1)     B=(5,5)     P=(3,3)
Q=(7,7)     R=(3,4)

On the diagonal line containing A,B:
A ------- P ------- B ------- Q

R lies off the line.
~~~

- P is collinear and lies **strictly between** A and B.
- Q is collinear but lies **outside** segment AB.
- R is not collinear.
- A and B belong to the **closed segment [A,B]**, but not to its **interior (A,B)**.
- If A=B, the degenerate segment contains only point A and its interior is empty.

These are not equivalent questions. Checking **collinearity** is necessary for lying on segment AB, but **not sufficient**.

This lesson uses a Cartesian coordinate system with x increasing to the right and y increasing upward. The main examples use integer `long` coordinates and exact `BigInteger` arithmetic to avoid overflow when computing determinants.

### Conventions

- Closed segment [A,B] includes both endpoints.
- Open segment (A,B) excludes both endpoints; if A=B, it is the empty set.
- Line AB is infinite, and uniquely defined only if A≠B.
- Ray A→B is the set A+t(B−A) with t≥0 and A≠B.
- Point P is considered **strictly** between A and B when P lies on the closed segment and P differs from A and B.

In programming problems, read wording such as "on the segment", "between", "strictly between", and "including endpoints" carefully to pick the right predicate.

## 2. Vectors and Cross Product in the Plane

Let:

~~~text
A=(ax,ay), B=(bx,by), P=(px,py)
u = B-A = (bx-ax, by-ay)
v = P-A = (px-ax, py-ay)
~~~

The **2D cross product** is a scalar:

~~~text
cross(u,v) = u.x*v.y - u.y*v.x

orient(A,B,P)
    = (bx-ax)*(py-ay) - (by-ay)*(px-ax)
~~~

The sign of this determinant indicates the position of P relative to the **directed line A→B**:

| orient sign | Meaning in y-up coordinate system |
| --- | --- |
| Positive (>0) | P is to the left of AB (counterclockwise turn) |
| Negative (<0) | P is to the right of AB (clockwise turn) |
| Zero (=0) | Vectors AB and AP are linearly dependent; the three points are algebraically collinear |

Example:

~~~text
A=(1,1), B=(5,5), P=(3,3)
B-A=(4,4), P-A=(2,2)
cross=4*2-4*2=0
~~~

For R=(3,4), we have:

~~~text
R-A=(2,3)
cross(A,B,R)=4*3-4*2=4>0
~~~

Thus R lies to the left of direction A→B.

**Be careful with screen coordinates:** many drawing APIs orient y downward. The determinant value remains unchanged for the given numeric inputs, but the visual "left/right" appearance on screen reverses compared to Cartesian coordinates.

### Why Not Use Slopes?

Comparing two slopes usually requires dividing `(by-ay)/(bx-ax)`, which fails when bx=ax (vertical lines) and suffers from floating-point error. Determinants require no division, square roots, or trigonometry; on integer coordinates, the test can be exact if a wide enough numeric type is used.

## 3. Collinearity: Necessary and Sufficient Condition When A≠B

If A and B are distinct, they uniquely determine a line. Then:

~~~text
P lies on infinite line AB
<=> orient(A,B,P) == 0
~~~

**Proof:** P lies on line AB when there exists a real number t such that `P=A+t(B−A)`. Then AP=t·AB, so `cross(AB,AP)=t·cross(AB,AB)=0`.

Conversely, AB is a nonzero vector and `cross(AB,AP)=0` makes AB and AP linearly dependent, meaning AP=t·AB; hence P lies on the line through A and B.

### Degenerate Segment A=B

If A=B, AB=(0,0), so:

~~~text
cross(A,A,P)=0 for every P
~~~

That is why a function checking only `cross==0` cannot by itself establish that P lies on **the unique line through A and B** when A=B: two coincident endpoints do not define a unique line.

An API may define `areCollinearByCross` to return true algebraically even when A=B, while a "P lies on line through A, B" function should require A≠B or handle degeneracy explicitly. Meanwhile, the **closed segment AA** is the singleton set {A}, so membership requires P==A.

## 4. Collinear Points Can Still Lie Outside the Segment

With A=(1,1), B=(5,5):

~~~text
P=(3,3)  -> orient=0, on segment
Q=(7,7)  -> orient=0, outside segment
T=(-1,-1)-> orient=0, outside segment
R=(3,4)  -> orient=4, off line
~~~

Mathematical definition of a closed segment:

~~~text
[A,B] = { A+t*(B-A) | 0<=t<=1 }
~~~

Definition of its interior:

~~~text
(A,B) = { A+t*(B-A) | 0<t<1 }, A!=B
~~~

An infinite line allows **all** t∈R. Point Q has t=1.5, past B; T has t=−0.5, before A. Hence the "collinear" condition needs an added **constraint bounding t**.

Two equivalent practical techniques are **coordinate bounding box** checks and **projection / dot product** bounds.

## 5. Closed-Segment Test via Cross + Bounding Box

The **necessary and sufficient** condition for P to lie on closed segment AB is:

~~~text
orient(A,B,P)==0

AND

min(ax,bx) <= px <= max(ax,bx)

AND

min(ay,by) <= py <= max(ay,by)
~~~

For example, P=(3,3) lies in [A=(1,1),B=(5,5)] because cross=0, x is in [1,5], and y is in [1,5]. However, Q=(7,7) has cross=0 but x,y outside [1,5], so it is rejected.

### Why Check Both x and y?

Consider a vertical segment:

~~~text
A=(2,-2), B=(2,4), P=(2,1)
~~~

P is collinear and has x=2 and y in [−2,4], so it lies on the segment. However, (2,100) shares the same x and is collinear yet lies **outside** the segment; point (3,1) has y within the range but is not collinear.

Checking both cross and both coordinate intervals handles all orientations, including vertical, horizontal, and diagonal segments.

### Independent of Endpoint Order

[A,B] is the same segment as [B,A]. Using `min/max` keeps the condition valid even when ax>bx or ay>by. Never assume A is to the left of or below B.

### When A=B

The bounding box collapses to a single point (ax,ay). Cross is 0 for every P, yet the two interval checks force P=A. Thus the formula also handles **the degenerate segment properly** under our convention.

## 6. Segment Test via Dot Product and Projection

Let u=B−A, v=P−A. The **dot product** is:

~~~text
dot(u,v)=u.x*v.x+u.y*v.y
lengthSquared(u)=dot(u,u)
~~~

When A≠B and P is collinear, P=A+t(B−A) with:

~~~text
t = dot(P-A,B-A) / dot(B-A,B-A)
~~~

Since the denominator is the squared length of AB, it is positive when A≠B. Thus closed-segment membership is equivalent to:

~~~text
orient(A,B,P)==0
AND 0 <= dot(P-A,B-A) <= ||B-A||^2
~~~

For the open interior, replace both ≤ with < and also require A≠B.

**Do not omit the collinearity condition.** A point off the line can have its projection inside [A,B], placing dot within the valid range while P itself is not on the segment.

### Numerical Example

With A=(1,1), B=(5,5):

~~~text
AB=(4,4)
lengthSquared = 4*4+4*4=32

P=(3,3), AP=(2,2)
dot(AP,AB)=2*4+2*4=16
0 < 16 < 32 -> BETWEEN

Q=(7,7), AQ=(6,6)
dot(AQ,AB)=6*4+6*4=48 > 32 -> AFTER_B

T=(-1,-1), AT=(-2,-2)
dot(AT,AB)=-2*4-2*4=-16 < 0 -> BEFORE_A
~~~

### Alternative Dot Check

If P is collinear with A, B and A≠B:

~~~text
(P-A) dot (P-B) <= 0   <=> P on closed segment
(P-A) dot (P-B) <  0   <=> P in segment interior
~~~

Because `P=A+t(B−A)`, this product equals `t(t−1)||B−A||²`, which is non-positive precisely when t∈[0,1].

## 7. Classifying Position Along a Directed Line

If A≠B, we can classify P accurately in two steps:

1. If cross is nonzero: `OFF_LINE`.
2. If cross=0, compute `along=dot(P-A,B-A)` and `len2=||B-A||²`.

~~~text
along < 0        -> BEFORE_A
along = 0        -> AT_A
0 < along < len2 -> BETWEEN
along = len2     -> AT_B
along > len2     -> AFTER_B
~~~

Cross must be checked first because a non-collinear point can still have `along` within the interval. For A=B, instead of dividing by len2=0, the lesson uses two states:

~~~text
DEGENERATE_POINT: P=A=B
DEGENERATE_OTHER: P != A=B
~~~

### Closed vs. Open Segment

~~~text
onClosedSegment(A,B,P):
    cross==0 AND boundingBoxContains(P)

onOpenSegment(A,B,P):
    A!=B
    AND onClosedSegment(A,B,P)
    AND P!=A AND P!=B
~~~

| P for A=(1,1),B=(5,5) | Cross | Closed segment | Open segment | Classification |
| --- | ---: | --- | --- | --- |
| (3,3) | 0 | true | true | BETWEEN |
| (1,1) | 0 | true | false | AT_A |
| (5,5) | 0 | true | false | AT_B |
| (7,7) | 0 | false | false | AFTER_B |
| (−1,−1) | 0 | false | false | BEFORE_A |
| (3,4) | 4 | false | false | OFF_LINE |

If A and B are swapped, membership booleans stay unchanged, while "before A" and "after B" reflect the reversed direction.

## 8. Edge Cases to Distinguish

### Horizontal, Vertical, and Diagonal Segments

Horizontal segments have ay=by; vertical segments have ax=bx. Both work with cross+bounding box without needing slope formulas.

### Degenerate Segment

~~~text
A=B=(9,-4)
P=(9,-4): closed=true, strict=false
Q=(9,-3): closed=false, strict=false
~~~

Even though cross(A,A,Q)=0, the bounding box rejects Q. If a problem requires positive-length segments, you can reject A=B; the Java example treats a degenerate segment as the set {A}.

### Points on the Extension

P has cross=0 yet along<0 or along>len². This is a frequent bug when relying on the determinant alone.

### Endpoints

P=A or P=B belongs to the closed segment, not the interior. Check point equality using **both x and y**, not just x.

### Negative Coordinates and Reversed Endpoints

Do not check intervals by assuming ax<=bx. `min/max` works for negative coordinates and either endpoint order.

### Extreme Magnitudes

~~~text
A=(Long.MIN_VALUE, Long.MIN_VALUE)
B=(Long.MAX_VALUE, Long.MAX_VALUE)
P=(0,0)
~~~

P lies on segment AB. However, `B.x-A.x` cannot be represented as a `long`. Without overflow handling, a wrong predicate can trigger cascading failures in segment intersection, convex hulls, and polygon boundary tests.

## 9. Overflow: Convert to BigInteger Before Subtracting

A common expression that is **unsafe across the full long coordinate domain**:

~~~java
long dx = b.x() - a.x();
long dy = b.y() - a.y();
long cross = dx * (p.y() - a.y())
        - dy * (p.x() - a.x());
~~~

There are three sources of overflow:

- The difference of two longs can exceed the long range.
- The product of two differences can exceed long even when each difference fits in long.
- Subtracting two products can overflow long again.

**Wrong:**

~~~java
BigInteger dx = BigInteger.valueOf(b.x() - a.x());
~~~

Because the subtraction executes in `long` before conversion, BigInteger receives an already-overflowed value.

**Correct:**

~~~java
BigInteger dx = BigInteger.valueOf(b.x())
        .subtract(BigInteger.valueOf(a.x()));
~~~

From there, compute cross, dot, and len² in BigInteger.

### When Can long Be Used?

If a problem enforces small coordinate bounds, say |x|,|y|≤10^6, then each difference is at most 2·10^6, each product at most 4·10^12, and |cross| at most 8·10^12, fitting comfortably in long. In that case long can be faster.

However, if coordinate bounds are 10^12, 10^18, or unknown, **never silently assume multiplication is safe**. `Math.subtractExact` and `Math.multiplyExact` detect overflow but throw exceptions; BigInteger actually computes exact large results.

### Bounding Box Alone Does Not Overflow

`Math.min(ax,bx)<=px && px<=Math.max(ax,bx)` only compares longs without adding or subtracting, so it cannot overflow. Still, for exact membership, **cross must be computed accurately**.

## 10. Java 17: Standalone Runnable Program

The code includes:

- `record Point(long x,long y)` representing a point.
- Exact `cross(A,B,P)` via BigInteger.
- `orientation` returning −1/0/+1 by sign.
- `areCollinearByCross` testing the determinant, with algebraic semantics when A=B.
- `onClosedSegment`, `onOpenSegment` following explicit conventions.
- `classifyOnDirectedLine` classifying BEFORE_A, AT_A, BETWEEN, AT_B, AFTER_B, OFF_LINE, and degenerate cases.
- `segmentsIntersect` testing whether two **closed** segments intersect, including touches and overlaps.
- `oracleOnSegmentUsingProjection` using dot product as an independent check against the bounding box.
- `verifySmallGrid` checking all **15,625 point triples** from the [−2,2]² grid.

Every geometric arithmetic method converts coordinates to BigInteger **before subtracting**.

Save to **CollinearitySegmentDemo.java**:

~~~java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class CollinearitySegmentDemo {

    public record Point(long x, long y) {}

    public enum Position {
        BEFORE_A,
        AT_A,
        BETWEEN,
        AT_B,
        AFTER_B,
        OFF_LINE,
        DEGENERATE_POINT,
        DEGENERATE_OTHER
    }

    // Convert before subtracting; long subtraction can overflow.
    private static BigInteger delta(long end, long start) {
        return BigInteger.valueOf(end)
                .subtract(BigInteger.valueOf(start));
    }

    // Cross product (B-A) x (P-A), exact for long inputs.
    public static BigInteger cross(Point a, Point b, Point p) {
        Objects.requireNonNull(a, "a");
        Objects.requireNonNull(b, "b");
        Objects.requireNonNull(p, "p");

        BigInteger ux = delta(b.x(), a.x());
        BigInteger uy = delta(b.y(), a.y());
        BigInteger vx = delta(p.x(), a.x());
        BigInteger vy = delta(p.y(), a.y());

        return ux.multiply(vy).subtract(uy.multiply(vx));
    }

    public static int orientation(Point a, Point b, Point p) {
        return cross(a, b, p).signum();
    }

    // Algebraic collinearity: true for any P if A=B.
    public static boolean areCollinearByCross(
            Point a, Point b, Point p) {
        return orientation(a, b, p) == 0;
    }

    private static boolean betweenInclusive(
            long value, long first, long second) {
        return Math.min(first, second) <= value
                && value <= Math.max(first, second);
    }

    // Closed segment [A,B], including endpoints.
    public static boolean onClosedSegment(
            Point a, Point b, Point p) {
        return areCollinearByCross(a, b, p)
                && betweenInclusive(p.x(), a.x(), b.x())
                && betweenInclusive(p.y(), a.y(), b.y());
    }

    // Open segment (A,B), excluding endpoints.
    public static boolean onOpenSegment(
            Point a, Point b, Point p) {
        return !a.equals(b)
                && onClosedSegment(a, b, p)
                && !p.equals(a)
                && !p.equals(b);
    }

    // Dot of (P-A) and (B-A), exact.
    private static BigInteger projectionNumerator(
            Point a, Point b, Point p) {
        BigInteger ux = delta(b.x(), a.x());
        BigInteger uy = delta(b.y(), a.y());
        BigInteger vx = delta(p.x(), a.x());
        BigInteger vy = delta(p.y(), a.y());
        return vx.multiply(ux).add(vy.multiply(uy));
    }

    private static BigInteger squaredLength(Point a, Point b) {
        BigInteger ux = delta(b.x(), a.x());
        BigInteger uy = delta(b.y(), a.y());
        return ux.multiply(ux).add(uy.multiply(uy));
    }

    public static Position classifyOnDirectedLine(
            Point a, Point b, Point p) {
        Objects.requireNonNull(a, "a");
        Objects.requireNonNull(b, "b");
        Objects.requireNonNull(p, "p");

        if (a.equals(b)) {
            return p.equals(a)
                    ? Position.DEGENERATE_POINT
                    : Position.DEGENERATE_OTHER;
        }
        if (orientation(a, b, p) != 0) {
            return Position.OFF_LINE;
        }

        BigInteger along = projectionNumerator(a, b, p);
        BigInteger length2 = squaredLength(a, b);

        if (along.signum() < 0) {
            return Position.BEFORE_A;
        }
        if (along.signum() == 0) {
            return Position.AT_A;
        }
        if (along.compareTo(length2) < 0) {
            return Position.BETWEEN;
        }
        if (along.compareTo(length2) == 0) {
            return Position.AT_B;
        }
        return Position.AFTER_B;
    }

    // Closed segment intersection, including touch and overlap.
    public static boolean segmentsIntersect(
            Point a, Point b, Point c, Point d) {
        int o1 = orientation(a, b, c);
        int o2 = orientation(a, b, d);
        int o3 = orientation(c, d, a);
        int o4 = orientation(c, d, b);

        if (o1 == 0 && onClosedSegment(a, b, c)) {
            return true;
        }
        if (o2 == 0 && onClosedSegment(a, b, d)) {
            return true;
        }
        if (o3 == 0 && onClosedSegment(c, d, a)) {
            return true;
        }
        if (o4 == 0 && onClosedSegment(c, d, b)) {
            return true;
        }

        // Proper crossing has opposite nonzero orientations.
        return o1 * o2 < 0 && o3 * o4 < 0;
    }

    // Independent bounding condition using dot/projection.
    private static boolean oracleOnSegmentUsingProjection(
            Point a, Point b, Point p) {
        if (a.equals(b)) {
            return p.equals(a);
        }
        if (orientation(a, b, p) != 0) {
            return false;
        }

        BigInteger along = projectionNumerator(a, b, p);
        BigInteger len2 = squaredLength(a, b);

        return along.signum() >= 0
                && along.compareTo(len2) <= 0;
    }

    private static int verifySmallGrid() {
        List<Point> points = new ArrayList<>();
        for (long x = -2; x <= 2; x++) {
            for (long y = -2; y <= 2; y++) {
                points.add(new Point(x, y));
            }
        }

        int checked = 0;
        for (Point a : points) {
            for (Point b : points) {
                for (Point p : points) {
                    boolean actual = onClosedSegment(a, b, p);
                    boolean expected =
                            oracleOnSegmentUsingProjection(a, b, p);

                    if (actual != expected) {
                        throw new AssertionError(
                                "Projection mismatch at "
                                + a + ", " + b + ", " + p);
                    }
                    if (actual != onClosedSegment(b, a, p)) {
                        throw new AssertionError(
                                "Endpoint order mismatch");
                    }

                    boolean strictExpected =
                            expected && !a.equals(b)
                            && !p.equals(a) && !p.equals(b);
                    if (onOpenSegment(a, b, p)
                            != strictExpected) {
                        throw new AssertionError(
                                "Strict membership mismatch");
                    }
                    checked++;
                }
            }
        }
        return checked;
    }

    public static void main(String[] args) {
        Point a = new Point(1, 1);
        Point b = new Point(5, 5);
        Point p = new Point(3, 3);
        Point q = new Point(7, 7);
        Point r = new Point(3, 4);

        System.out.println("P: cross=" + cross(a, b, p)
                + ", orientation=" + orientation(a, b, p)
                + ", closed=" + onClosedSegment(a, b, p)
                + ", strict=" + onOpenSegment(a, b, p)
                + ", position=" + classifyOnDirectedLine(a, b, p));

        System.out.println("Q: cross=" + cross(a, b, q)
                + ", closed=" + onClosedSegment(a, b, q)
                + ", position=" + classifyOnDirectedLine(a, b, q));

        System.out.println("R: cross=" + cross(a, b, r)
                + ", orientation=" + orientation(a, b, r)
                + ", closed=" + onClosedSegment(a, b, r)
                + ", position=" + classifyOnDirectedLine(a, b, r));

        System.out.println("before: position="
                + classifyOnDirectedLine(a, b, new Point(-1, -1)));
        System.out.println("endpoint A: closed="
                + onClosedSegment(a, b, a)
                + ", strict=" + onOpenSegment(a, b, a)
                + ", position=" + classifyOnDirectedLine(a, b, a));

        System.out.println("reversed endpoints: closed="
                + onClosedSegment(b, a, p)
                + ", strict=" + onOpenSegment(b, a, p));

        Point va = new Point(2, -2);
        Point vb = new Point(2, 4);
        Point vp = new Point(2, 1);
        System.out.println("vertical: closed="
                + onClosedSegment(va, vb, vp)
                + ", strict=" + onOpenSegment(va, vb, vp));

        Point single = new Point(9, -4);
        Point other = new Point(9, -3);
        System.out.println("degenerate same: closed="
                + onClosedSegment(single, single, single)
                + ", strict=" + onOpenSegment(single, single, single)
                + ", position="
                + classifyOnDirectedLine(single, single, single));
        System.out.println("degenerate other: closed="
                + onClosedSegment(single, single, other)
                + ", strict=" + onOpenSegment(single, single, other)
                + ", position="
                + classifyOnDirectedLine(single, single, other));

        Point lo = new Point(Long.MIN_VALUE, Long.MIN_VALUE);
        Point hi = new Point(Long.MAX_VALUE, Long.MAX_VALUE);
        Point middle = new Point(0, 0);
        Point right = new Point(Long.MAX_VALUE, Long.MIN_VALUE);
        System.out.println("extreme middle: closed="
                + onClosedSegment(lo, hi, middle)
                + ", strict=" + onOpenSegment(lo, hi, middle));
        System.out.println("extreme right orientation="
                + orientation(lo, hi, right));

        System.out.println("segments crossing="
                + segmentsIntersect(
                        new Point(0, 0), new Point(4, 4),
                        new Point(0, 4), new Point(4, 0)));
        System.out.println("segments disjoint="
                + segmentsIntersect(
                        new Point(0, 0), new Point(1, 1),
                        new Point(2, 2), new Point(3, 3)));
        System.out.println("segments overlap="
                + segmentsIntersect(
                        new Point(0, 0), new Point(4, 0),
                        new Point(2, 0), new Point(6, 0)));
        System.out.println("segments touching="
                + segmentsIntersect(
                        new Point(0, 0), new Point(2, 0),
                        new Point(2, 0), new Point(4, 0)));
        System.out.println("point-segment intersection="
                + segmentsIntersect(
                        new Point(2, 2), new Point(2, 2),
                        new Point(0, 0), new Point(4, 4)));

        System.out.println("exhaustive triples="
                + verifySmallGrid());
    }
}
~~~

Compile and run on JDK 17:

~~~bash
javac CollinearitySegmentDemo.java
java CollinearitySegmentDemo
~~~

**Exact stdout:**

~~~text
P: cross=0, orientation=0, closed=true, strict=true, position=BETWEEN
Q: cross=0, closed=false, position=AFTER_B
R: cross=4, orientation=1, closed=false, position=OFF_LINE
before: position=BEFORE_A
endpoint A: closed=true, strict=false, position=AT_A
reversed endpoints: closed=true, strict=true
vertical: closed=true, strict=true
degenerate same: closed=true, strict=false, position=DEGENERATE_POINT
degenerate other: closed=false, strict=false, position=DEGENERATE_OTHER
extreme middle: closed=true, strict=true
extreme right orientation=-1
segments crossing=true
segments disjoint=false
segments overlap=true
segments touching=true
point-segment intersection=true
exhaustive triples=15625
~~~

### Output Analysis

P is collinear and inside the open segment. Q is collinear yet outside the segment. R has cross=4, so it does not lie on line AB. Swapping A and B does not change membership. Degenerate segments handle both coincident and distinct query points. Even when coordinate differences exceed the `long` range, BigInteger preserves the exact cross sign. The segment intersection examples verify proper crossings, disjoint segments, overlaps, touches, and single-point segments.

On the small grid x,y∈[−2,2], there are 25 points. The program tests all **25³=15,625 triples** (A,B,P), comparing two independent boundary predicates while verifying [A,B]=[B,A] symmetry and strict membership.

## 11. Proof of the Cross + Bounding Box Condition

The `onClosedSegment` function uses zero cross and two coordinate intervals. Let us prove both directions.

**Forward direction.** If P lies on segment AB, there exists t∈[0,1] such that:

~~~text
P=A+t*(B-A)
~~~

Then cross(AB,AP)=t cross(AB,AB)=0. Each coordinate of P is `(1−t)*aCoord+t*bCoord`, which always lies between the two endpoints. Thus all three conditions hold.

**Reverse direction.** If A=B, the bounding box forces P=A, which matches the degenerate segment. If A≠B and cross=0, then AP=t·AB. At least one component of AB is nonzero; the coordinate-bound condition along that axis forces 0≤t≤1. Therefore P lies on segment AB.

**Open segment.** For A≠B, P=A corresponds to t=0 and P=B corresponds to t=1. Adding P≠A,B yields 0<t<1.

**Symmetry.** Swapping A and B can flip the sign of cross, but the zero condition is unchanged. Min/max bounds are also preserved, so segment membership does not depend on endpoint order.

## 12. Complexity and Numeric Safety

A single closed-segment check requires a constant number of subtractions, multiplications, additions, comparisons, and min/max operations. With fixed bit-width coordinates, complexity in the number of points is **O(1) time and O(1) auxiliary space**.

The Java version uses `BigInteger` for a few intermediate values. BigInteger arithmetic cost depends on bit length, though for 64-bit `long` inputs the bit length of cross has a constant upper bound and the number of allocated objects per check is finite.

If a problem uses **arbitrary-length integer coordinates**, BigInteger cost must be analyzed in terms of operand bit length; O(1) holds only under a bounded-magnitude arithmetic model.

| Arithmetic type | Pros | Limitations |
| --- | --- | --- |
| int | Fast, concise | Overflows very easily |
| long | Fast when coordinate bounds are small | Unsafe for arbitrary long coordinates |
| `Math.*Exact` | Detects overflow | Throws exceptions instead of computing out-of-range results |
| BigInteger | Exact for large differences and products | More expensive allocation and arithmetic |
| double + tolerance | Useful for approximate measured data | Does not replace exact integer predicates |

If many queries P are run against the same segment AB, you can precompute AB, squared length, and min/max bounds to reduce redundant work while still using an appropriate numeric type.

## 13. Floating-Point Coordinates and Epsilon

For `double` floating-point numbers, testing:

~~~java
cross == 0.0
~~~

may be unsuitable for measured data due to rounding. However, replacing it with `Math.abs(cross)<1e-9` for **all problems** is also semantically flawed: cross has units of **area** and scales quadratically with coordinate magnitude.

### Distance to a Line

If A≠B, the Euclidean distance from P to the infinite line AB is:

~~~text
distanceToLine = abs(cross(B-A,P-A)) / length(B-A)
~~~

This quantity has units of length. If an application tolerates positional error `epsDistance` in coordinate units, you can check:

~~~text
distanceToLine <= epsDistance
~~~

In addition, check the projection along AB:

~~~text
along = dot(P-A, unit(B-A))

-epsDistance <= along <= length(B-A)+epsDistance
~~~

This is an **application-chosen near-segment definition**, not the exact mathematical "on segment" test.

### Warnings When Using double

- Determine data units and practical thresholds before choosing epsilon.
- Handle NaN/Infinity rather than letting them pass through comparisons.
- Subtracting extremely large coordinates can overflow; tiny values can underflow.
- Degenerate or near-degenerate segments require special handling to avoid dividing by near-zero length.
- For robust orientation on double inputs, **adaptive precision geometric predicates** may be necessary.
- When inputs are integer coordinates, prefer **exact arithmetic**; do not arbitrarily cast to double just to use an epsilon.

## 14. Application: Segment–Segment Intersection

To determine whether two closed segments AB and CD intersect, compute four signs:

~~~text
o1 = sign(cross(A,B,C))
o2 = sign(cross(A,B,D))
o3 = sign(cross(C,D,A))
o4 = sign(cross(C,D,B))
~~~

**Proper interior crossing** occurs when:

~~~text
o1*o2<0 AND o3*o4<0
~~~

That is, C and D lie on opposite sides of line AB, and A and B lie on opposite sides of line CD.

**Endpoint touching / overlapping** requires checking:

~~~text
o1==0 AND C on [A,B]
o2==0 AND D on [A,B]
o3==0 AND A on [C,D]
o4==0 AND B on [C,D]
~~~

If any one of these four conditions holds, the two closed segments intersect.

Do not just write `o1!=o2 && o3!=o4` when 0 values are present: a point on the **extension** of a line outside the segment can cause false positives. The Java code checks on-segment cases first before testing **two negative sign products**.

Example table:

| Two segments | Intersect? | Reason |
| --- | --- | --- |
| (0,0)-(4,4) and (0,4)-(4,0) | Yes | Proper crossing |
| (0,0)-(1,1) and (2,2)-(3,3) | No | Collinear yet disjoint |
| (0,0)-(4,0) and (2,0)-(6,0) | Yes | Overlapping |
| (0,0)-(2,0) and (2,0)-(4,0) | Yes | Endpoint touch |
| (2,2)-(2,2) and (0,0)-(4,4) | Yes | Degenerate point segment lies on the other segment |

## 15. Extended Applications in Geometry

### Point on Polygon Boundary

When checking whether a point lies on a **polygon boundary**, iterate through each edge AB and call `onClosedSegment(A,B,P)`. If true for any edge, P lies on the boundary. This is only **one step** and does not by itself solve whether a point is **inside** the polygon (which requires ray casting or winding number).

### Convex Hull

Graham scan and monotone chain algorithms commonly use cross signs to decide turn direction when checking whether a point lies on the convex side of the current edge. Whether to keep or remove **collinear points on a convex hull edge** depends on output requirements; never confuse "collinear" with "between".

### Counting Integer Lattice Points on a Segment

For two distinct integer points:

~~~text
dx = abs(bx-ax)
dy = abs(by-ay)
g  = gcd(dx,dy)

integer points on closed segment   = g+1
strictly interior integer points   = g-1
~~~

For example, A=(0,0), B=(6,4), gcd(6,4)=2, the integer points on the segment are (0,0), (3,2), (6,4): 3 closed points and 1 interior point.

If A=B, the degenerate segment contains exactly one point; the g−1 formula for interior points does not apply in the usual sense. For extreme long coordinates, differences and abs can overflow (such as `Math.abs(Long.MIN_VALUE)`), so BigInteger is required for general counting.

### Ray Membership Test

Ray A→B with A≠B consists of `P=A+t(B-A)` with t≥0. The predicate is:

~~~text
cross(A,B,P)==0
AND dot(P-A,B-A)>=0
~~~

No constraint t≤1 is imposed. Thus Q=(7,7) lies on the ray from (1,1) through (5,5), even though it lies outside the segment between them.

## 16. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Checking only cross==0 for on-segment | Accepts points on line extension | Add bounding box |
| Checking only bounding box | Accepts off-line points | Add cross |
| Checking only projection/dot | Accepts non-collinear points | Add cross |
| Using slope division | Division by 0 on vertical segments | Use determinant |
| Confusing y-down screen coordinates | Misreading left/right signs | Document coordinate axes |
| Confusing closed vs. open segments | Wrong at endpoints | Pick strict vs. inclusive |
| Ignoring A=B | Cross=0 for all P | Degenerate segment contains only A |
| Checking only x or only y | Wrong on vertical/horizontal segments | Check both x and y |
| Assuming ax≤bx | Fails when endpoints are reversed | Use min/max |
| Computing cross in int | Overflow | Bounded long or BigInteger |
| Computing cross in arbitrary long | Overflows on subtraction/product | Prove bounds or use BigInteger |
| Constructing BigInteger from long subtraction | Overflow happens before conversion | Convert before subtracting |
| Using `Math.abs(Long.MIN_VALUE)` | Fails to return expected positive value | Use BigInteger |
| Using fixed EPS on cross | Scale-dependent error | Unit-aware distance tolerance |
| Ignoring NaN/Infinity | Invalid comparisons | Validate doubles |
| Swapping A,B while keeping old BEFORE/AFTER meaning | Wrong directional classification | Distinguish direction from membership |
| Checking only different signs with 0 in intersection | False positives | Check on-segment and negative sign products |
| Not testing degenerate cases | Fails for A=B | Test explicitly |
| Using g−1 lattice formula when A=B | Invalid result | Handle separately |
| Treating infinite line as segment | Accepts points on extension | Bound t∈[0,1] |
| Testing only positive coordinates | Misses min/max and sign bugs | Test negatives and reversed endpoints |

## 17. Testing with an Independent Oracle

### Sample Cases

| A | B | P | Cross | Closed segment | Open segment |
| --- | --- | --- | ---: | --- | --- |
| (1,1) | (5,5) | (3,3) | 0 | true | true |
| (1,1) | (5,5) | (1,1) | 0 | true | false |
| (1,1) | (5,5) | (5,5) | 0 | true | false |
| (1,1) | (5,5) | (7,7) | 0 | false | false |
| (1,1) | (5,5) | (3,4) | 4 | false | false |
| (2,-2) | (2,4) | (2,1) | 0 | true | true |
| (2,-2) | (2,4) | (3,1) | -6 | false | false |
| (9,-4) | (9,-4) | (9,-4) | 0 | true | false |
| (9,-4) | (9,-4) | (9,-3) | 0 | false | false |

### Grid of 15,625 Triples

Take integer points with x,y in [−2,2], giving 5×5=25 points. Iterate over every ordered triple A, B, P:

~~~text
25 * 25 * 25 = 15625
~~~

For each triple:

1. Compare **cross + bounding box** against **cross + projection/dot**.
2. Swapping A and B must preserve closed-segment membership.
3. Strict membership equals `closed && A!=B && P!=A && P!=B`.
4. No out-of-bounds access, division by 0, or arithmetic error occurs.

The oracle avoids duplicating min/max comparisons by using the dot product, increasing the chance of catching segment-bound bugs. Both use the exact determinant for collinearity.

### 64-Bit Boundaries

Test A=(Long.MIN_VALUE,Long.MIN_VALUE), B=(Long.MAX_VALUE,Long.MAX_VALUE), P=(0,0): both closed and open membership are true. Point R=(Long.MAX_VALUE,Long.MIN_VALUE) yields a huge negative orientation; BigInteger `cross` does not overflow.

### Segment Intersection Checks

Explicitly test: interior crossings, disjoint collinear, overlapping collinear, endpoint touches, one or two degenerate segments, vertical and horizontal segments, and coincident lines with disjoint segments.

### Property-Based Tests

- `onOpenSegment => onClosedSegment` always holds.
- `onClosedSegment(A,B,A)` and `onClosedSegment(A,B,B)` are always true.
- `onOpenSegment(A,B,A)` and `onOpenSegment(A,B,B)` are always false.
- Swapping A and B does not change membership.
- If A=B, onClosed is true if and only if P=A.
- If onClosed, then `orientation==0`.
- If P has nonzero orientation, both onClosed and onOpen are false.
- With A≠B and cross=0, classification along AB matches the signs of dot and length².
- Segment intersection is symmetric when swapping the two segments or reversing endpoints of either segment.

## 18. Choosing the Right Predicate for the Question

| Question | Predicate |
| --- | --- |
| "Are A, B, P collinear?" | `cross==0`, clarify behavior on coincident points |
| "Is P to the left of A→B?" | `cross>0` in Cartesian coords and A≠B |
| "Is P on infinite line AB?" | A≠B and `cross==0` |
| "Is P on ray A→B?" | A≠B, cross==0, dot(P−A,B−A)≥0 |
| "Is P on closed segment AB?" | cross==0 + x/y bounding box |
| "Is P strictly between A and B?" | onClosed, A≠B, P≠A and P≠B |
| "Is P before A or after B?" | A≠B, cross==0, compare projection against 0 and len² |
| "Do two closed segments intersect?" | orientation + onClosedSegment when cross=0 |
| "Is P within a tolerance of segment AB?" | Distance/projection and application-defined tolerance |

A solid geometric solution starts by **locking down the semantics**. Two programs using the exact same cross function can return different answers if one models an infinite line, another models a ray, and a third models a segment.

When a problem uses "between" ambiguously, inspect the examples and endpoint constraints to confirm whether A and B are included; do not guess from generic function names.

## 19. Practice Exercises

1. Compute cross(A,B,P) for A=(1,1), B=(5,5), P=(3,3).
2. Compute cross(A,B,R) for R=(3,4); explain the positive sign.
3. For Q=(7,7), explain why cross=0 yet it is not on AB.
4. Write the `onClosedSegment` formula without division.
5. Write `onOpenSegment` and handle A=B.
6. Compute projection/length² for P halfway between A=(1,1) and B=(5,5).
7. Prove dot/length² equals parameter t once collinearity holds.
8. Classify BEFORE_A, AT_A, BETWEEN, AT_B, AFTER_B using dot product.
9. Test vertical segment (2,−2)→(2,4) with (2,1), (2,100), (3,1).
10. Test horizontal segment (−3,5)→(4,5) with (0,5), (0,6).
11. Swap A and B; prove membership is unchanged.
12. Distinguish line AB, ray A→B, and segment AB.
13. Implement ray A→B test and check Q=(7,7).
14. Explain why cross(A,A,P)=0 for every P.
15. Compute cross of (0,0), (4,0), (2,1).
16. Prove dot(P−A,P−B)≤0 for collinear P on the segment.
17. Find a point P whose projection lies on AB while P is not on the line.
18. Construct a case where slope divides by 0 while cross works properly.
19. Prove cross + bounding box is necessary and sufficient using parameter t.
20. Compute the orientation sign when swapping A↔B.
21. Implement BigInteger cross converting each coordinate before subtracting.
22. Find coordinates that make `long` subtraction overflow.
23. Find coordinates that make the product of two `long` differences overflow.
24. Compare `Math.multiplyExact` vs. BigInteger regarding fail-fast behavior.
25. Write an exhaustive test over all 15,625 triples on the [−2,2] grid.
26. Write a symmetry test for `onClosed` under endpoint reversal.
27. Test A=B with P=A and P≠A.
28. Implement `segmentsIntersect` handling touches and overlaps.
29. Create two collinear yet disjoint segments.
30. Create two segments crossing in an X and compute all four orientation signs.
31. Find points on a polygon edge, distinguishing from points inside the polygon.
32. List all integer points on segment (0,0)→(6,4).
33. Prove the number of integer points on a non-degenerate segment is gcd(|dx|,|dy|)+1.
34. Explain why a single EPS on cross is unsuitable across all scales.
35. Design a distance-to-segment criterion using epsDistance.
36. Write a NaN/Infinity validation check for double inputs.
37. Distinguish cross sign direction in a y-down coordinate system.
38. Test the property `onOpen=>onClosed` and give a counterexample to the converse.
39. Design a test suite for Long.MIN_VALUE and Long.MAX_VALUE.
40. Explain why a degenerate segment has an empty interior.

## 20. Checklist and Summary

Before applying a geometric predicate, verify:

- Does the coordinate system point y upward or downward?
- Does the problem ask for collinearity, on-line, on-ray, closed-segment, or strict-betweenness?
- Are A=B, P=A, and P=B handled?
- Are **both cross==0 and both coordinate intervals** checked for segment membership?
- If using dot product, has collinearity already been confirmed?
- Are min/max used in case A and B are in reverse order?
- Can the numeric type hold coordinate differences and products of differences?
- If using BigInteger, are coordinates converted **before** subtracting?
- If using double, are the tolerance scale and units well-defined?
- Are horizontal, vertical, negative, degenerate, extension, and extreme-coordinate cases tested?
- Do you have an independent oracle and symmetry/strict property tests?
- When testing segment intersection, are orientation=0 cases checked with on-segment rather than sign comparisons alone?

**Conclusion:** Three points A, B, P are algebraically collinear when `cross(B−A,P−A)=0`. To test whether P lies on the **closed segment**, combine that with:

~~~text
min(ax,bx) <= px <= max(ax,bx)
min(ay,by) <= py <= max(ay,by)
~~~

For **strict betweenness**, require A≠B and P distinct from both endpoints. Bounding box checks can be replaced by projection/dot bounds once collinearity is verified. With unbounded `long` integer coordinates, use BigInteger for differences and products to avoid overflow. Distinguishing **infinite lines, rays, closed segments, and open segments** along with degenerate cases provides the foundation for larger algorithms such as segment intersection, convex hulls, and polygon boundary tests.
