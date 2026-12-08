# Points, Vectors, and Basic Geometric Predicates

> **Topic:** Computer Science Algorithms → **Computational Geometry**.  
> **Goal:** Learn how to represent points/vectors in the plane; compute coordinate differences, dot product, cross product, turn orientation, collinearity, area, line/segment intersection, distance, projection, polygon area, point-in-polygon tests, and convex hull. In particular, distinguish **exact computation** on integer coordinates from approximate measurements on floating-point numbers, handle endpoints/boundaries/degenerate cases, and avoid Java overflow. All standalone Java 17 examples include compile commands and expected stdout.

## 1. How Do Points and Vectors Differ?

A **point** P=(x,y) is a location in a coordinate system. A **vector** u=(ux,uy) describes a displacement and is not tied to a fixed position.

Given two points A=(ax,ay) and B=(bx,by):

`AB = B−A = (bx−ax, by−ay)`.

For example, if A=(1,2) and B=(4,6), then AB=(3,4). You can perform:

- **Point + vector → point:** `(ax,ay)+(ux,uy)=(ax+ux,ay+uy)`.
- **Point − point → vector:** `B−A`.
- **Vector + vector → vector:** `(ux+vx,uy+vy)`.
- **Scalar multiplication of a vector:** `λu=(λux,λuy)`.
- **Zero vector:** `(0,0)`, length 0, with no defined direction.

Do not confuse adding two **positions** with a vector operation that is meaningful in every context. A midpoint M=(A+B)/2 is an affine combination: M=A+(B−A)/2.

### 1.1. Coordinate System Convention

Default: x-axis points right, y-axis points **up**, i.e., the standard Cartesian system. In this system:

- Turning from a vector pointing right to one pointing up is **counterclockwise** (*CCW*).
- Turning from a vector pointing right to one pointing down is **clockwise** (*CW*).

In many screen coordinate systems, y points **down**, so the visual intuition for CCW/CW signs is **inverted**. Always state the convention before writing or testing `orientation`.

### 1.2. Lines and Line Segments

For A≠B, the line passing through A and B consists of the points:

`P(t)=A+t·(B−A)`, where t is any real number.

The **closed line segment** AB consists of all P(t) with `0≤t≤1`. It **includes both endpoints A and B**. In this lesson, intersections at endpoints count as intersections.

- t=0 ⇒ P=A.
- t=1 ⇒ P=B.
- 0<t<1 ⇒ P is in the interior of the segment.
- t<0 or t>1 ⇒ P is on the extended line but not on the segment.

If A=B, the segment degenerates into **a single point**; no unique line is determined by two coincident points.

### 1.3. Translation Preserves Geometric Predicates

If you add the same vector t to all points, coordinate differences remain unchanged:

`(B+t)−(A+t)=B−A`.

Therefore, **turn orientation, segment intersection, distance, and area** are invariant under translation. You can use this as a *metamorphic testing* invariant instead of checking only against a few illustrative diagrams.

## 2. Dot Product

For u=(ux,uy) and v=(vx,vy):

`dot(u,v)=ux·vx+uy·vy`.

When both vectors are nonzero:

`dot(u,v)=|u|·|v|·cosθ`.

Therefore:

- dot>0: the angle θ between the two vectors is **acute**.
- dot=0: the two vectors are **perpendicular**.
- dot<0: the angle is **obtuse**.

If either vector is 0, then dot=0, but **the angle between the zero vector and a nonzero vector is undefined**; do not conclude there is a 90° angle.

### 2.1. Example

u=(3,4), v=(-4,3):

`dot(u,v)=3·(-4)+4·3=−12+12=0`.

Both vectors are nonzero, so they are perpendicular.

Squared length:

`normSquared(u)=dot(u,u)=3²+4²=25`.

Thus |u|=5. Similarly, |v|=5.

### 2.2. Comparing Lengths Without Square Roots

If you only need to check whether |u| is smaller than |v|, compare:

`dot(u,u)` with `dot(v,v)`.

Because square root is increasing on non-negative numbers, both give the same ordering. Do not compute `sqrt` unless you need to output an actual floating-point length.

### 2.3. Projection onto a Line

Given A≠B, r=B−A, and a point P:

`t=dot(P−A,r)/dot(r,r)`.

The orthogonal projection foot onto the **infinite line** AB is:

`H=A+t·r`.

To find the closest point to P on the **closed segment** AB, clamp the parameter:

`t_segment = max(0,min(1,t))`.

Then use `A+t_segment·r`. For a degenerate segment A=B, the closest point on the segment is simply A; never divide by `dot(r,r)=0`.

## 3. 2D Cross Product

For u=(ux,uy) and v=(vx,vy):

`cross(u,v)=ux·vy−uy·vx`.

This is the 2×2 determinant. It gives the **signed area** of the parallelogram formed by u and v.

- cross>0: v lies to the left of u in a y-up coordinate system; rotating from u to v is CCW.
- cross<0: rotating CW.
- cross=0: the two vectors are parallel/collinear, including when one vector is 0.

Properties:

`cross(u,v)=−cross(v,u)`;

`cross(u,u)=0`;

`|cross(u,v)|=|u|·|v|·|sinθ|`.

### 3.1. Example u=(3,4), v=(-4,3)

`cross(u,v)=3·3−4·(-4)=9+16=25`.

Combining dot=0 and positive cross, the two vectors are perpendicular and rotating from u to v is 90° CCW.

### 3.2. Why Sign Flipping Causes Bugs Easily

If you write `cross(C−A,B−A)` instead of `cross(B−A,C−A)`, the result **flips sign**, turning CCW into CW. Any algorithm such as segment intersection or convex hull that relies on signs must use **a consistent point ordering**.

### 3.3. When to Take the Absolute Value?

- To check orientation: **keep the sign**.
- To compute non-negative area: take `abs(cross)`.
- To check if two vectors are parallel: test `cross==0`, using exact arithmetic for integer data.

## 4. Orientation Test of Three Points

Given A, B, C:

`orient(A,B,C) = cross(B−A,C−A)`.

| orient | Meaning in a y-up coordinate system |
|---|---|
| >0 | C is to the left of line A→B; the three points form a CCW turn |
| <0 | C is to the right of line A→B; the three points form a CW turn |
| =0 | A, B, C are collinear according to the determinant |

Example A=(0,0), B=(4,0), C=(2,3):

`orient = (4,0)×(2,3) = 12>0`.

Conclusion: CCW; C is to the left of direction A→B.

### 4.1. Triangle Area

`twiceArea(ABC)=abs(orient(A,B,C))`.

With A=(0,0), B=(4,0), C=(2,3), `twiceArea=12`, so the area is 6.

With integer coordinates, twiceArea is an integer, whereas the area can be an integer or a half-integer. **Keep twiceArea as an integer** if you do not need to output the real area.

### 4.2. Collinear Does Not Imply On-Segment

If A=(0,0), B=(4,0), C=(5,0), then orientation=0, yet C is **outside segment AB**. You must also check coordinate bounds.

### 4.3. Independent Expanded Formula

You can write:

`orient(A,B,C) = (bx−ax)(cy−ay) − (by−ay)(cx−ax)`,

or the expanded determinant:

`ax(by−cy)+bx(cy−ay)+cx(ay−by)`.

Both expressions are equal in exact arithmetic. Use them as an **oracle to cross-check signs** in tests.

### 4.4. Avoiding Overflow: Convert to BigInteger Before Subtracting

Never compute a `long` difference and only then convert to BigInteger:

```java
// WRONG when b.x() - a.x() overflows long:
BigInteger dx = BigInteger.valueOf(b.x() - a.x());
```

Correct way:

```java
BigInteger dx = BigInteger.valueOf(b.x())
        .subtract(BigInteger.valueOf(a.x()));
```

Coordinates A.x=Long.MIN_VALUE and B.x=Long.MAX_VALUE yield a mathematical difference of `2^64−1`, exceeding `long`. The cross product of two differences can require even more than 64 bits. If you need **100% exact** orientation/intersection decisions over the entire `long` range, you must use BigInteger (or a sufficiently wide type with proven bounds).

## 5. Point on a Closed Line Segment

For segment AB and point P, the necessary and sufficient conditions are:

1. `orient(A,B,P)=0`: P lies on line AB (or AB is degenerate).
2. `min(ax,bx)≤px≤max(ax,bx)`.
3. `min(ay,by)≤py≤max(ay,by)`.

The latter two conditions form the **bounding box** of the segment.

### 5.1. Example

A=(0,0), B=(4,0):

- P=(2,0) ⇒ **on the segment**.
- P=(4,0) ⇒ **on the segment** because a closed segment contains its endpoints.
- P=(5,0) ⇒ **not on the segment**, although collinear.
- P=(2,1) ⇒ **not on the segment**, although x and y lie within the bbox.

Thus, checking only orientation or only the bbox is **insufficient**.

### 5.2. Degenerate Segment A=B

If A=B=(2,0), orient(A,A,P)=0 **for every P** because vector AA=(0,0). However, the bbox collapses to a single point, so the formula above still returns true **only when P=A**.

No special branch is needed in `onSegment` if **both orientation and bbox** are combined properly.

## 6. Segment–Segment Intersection — Exact Classification

Given two closed segments AB and CD, return one of four states:

- `NONE`: no points in common.
- `PROPER`: intersects at a point strictly **in the interior of both segments**, not at an endpoint.
- `TOUCH`: intersects at exactly **one point**, but not PROPER (e.g., endpoint touch or a degenerate segment).
- `OVERLAP`: both segments lie on the same line and share a segment of **positive length**.

A four-level classification is more informative than a boolean in many collision and convex hull problems.

### 6.1. Four-Way Orientation Test

Let:

`o1=orient(A,B,C)`,
`o2=orient(A,B,D)`,
`o3=orient(C,D,A)`,
`o4=orient(C,D,B)`.

If o1, o2 have **strictly opposite signs** and o3, o4 have strictly opposite signs:

`o1·o2<0` and `o3·o4<0`,

then the two segments have a **PROPER** intersection.

In code, take `signum()` first and multiply the -1/0/+1 signs, or compare signs directly; **do not multiply two large determinants** that might overflow.

### 6.2. Boundary or Endpoint Touch

If one orientation is 0 **and** the corresponding point satisfies `onSegment` of the other segment, there is a boundary intersection. For example:

AB=(0,0)–(4,0), CD=(4,0)–(4,5) ⇒ `TOUCH` at (4,0).

Remember that orientation=0 is **not** enough: the point may lie outside the segment on the extended line.

### 6.3. Two Collinear Segments

If all four orientations are 0, examine the intersection of **two intervals in lexicographical coordinate order** `(x,y)`.

Let:

`lowAB = minLex(A,B)`, `highAB=maxLex(A,B)`;

`lowCD = minLex(C,D)`, `highCD=maxLex(C,D)`.

`lo=maxLex(lowAB,lowCD)`,
`hi=minLex(highAB,highCD)`.

When all points are collinear, lexicographical order follows along the line (if x is constant, y is used):

- lo>hi ⇒ `NONE`.
- lo==hi ⇒ `TOUCH`.
- lo<hi ⇒ `OVERLAP`.

This handles horizontal, vertical, negative-slope, and degenerate segments.

### 6.4. Example Table

| AB | CD | Result |
|---|---|---|
| (0,0)–(4,4) | (0,4)–(4,0) | `PROPER` at (2,2) |
| (0,0)–(4,0) | (4,0)–(4,5) | `TOUCH` |
| (0,0)–(5,0) | (2,0)–(8,0) | `OVERLAP` |
| (0,0)–(2,0) | (3,0)–(5,0) | `NONE` |
| (0,0)–(4,0) | (0,2)–(4,2) | `NONE` parallel on distinct lines |
| (2,0)–(2,0) | (0,0)–(4,0) | `TOUCH` point–segment |
| (2,1)–(2,1) | (0,0)–(4,0) | `NONE` point outside segment |
| (2,1)–(2,1) | (2,1)–(2,1) | `TOUCH` two coincident point segments |

### 6.5. Strong Invariants

The result **does not depend** on the order in which the segments are listed:

`classify(A,B,C,D)=classify(C,D,A,B)`.

Reversing endpoints also does not change the intersection kind:

`classify(A,B,C,D)=classify(B,A,D,C)`.

Translating all points by the same vector does not change the intersection either. These are quick, effective tests for catching sign/boundary bugs.

## 7. Line–Line Intersection — Exact Rational Fractions

Two infinite lines AB and CD (A≠B, C≠D) have parametric equations:

`L1=A+t·r`, with r=B−A;

`L2=C+u·s`, with s=D−C.

Let w=C−A. From A+t·r=C+u·s, take the cross product with s:

`t·cross(r,s)=cross(w,s)`.

If the denominator `den=cross(r,s)≠0`, it follows that:

`t=cross(w,s)/den`.

Similarly:

`u=cross(w,r)/den`.

If the input coordinates are integers, t, u, and the intersection coordinates are **rational numbers**; you can use `BigInteger` for numerator/denominator and **reduce** by gcd.

### 7.1. Example Intersection at 3/2

The line through (0,0), (3,3) has equation y=x. The line through (0,3), (3,0) has equation y=3−x.

Intersection:

`x=3−x` ⇒ `x=3/2`, `y=3/2`.

This is a **PROPER** intersection of the two corresponding segments.

### 7.2. Segment Intersection Differs from Line Intersection

Two **infinite lines** can intersect outside either segment. For the intersection to lie on **both closed segments**, we require:

`0≤t≤1` and `0≤u≤1`.

If all four inequalities are strict, the intersection is PROPER. If equality holds at 0 or 1 on one side, it is typically TOUCH.

Compare t and u using **integer numerators/denominators** after normalizing the denominator to be positive, without needing to convert to double.

### 7.3. When the Denominator Is 0

If `cross(r,s)=0`, the two directions are parallel:

- Two distinct lines ⇒ no intersection.
- Two coincident lines ⇒ infinitely many common points.
- A degenerate segment ⇒ does not define a unique line through two distinct points.

Never divide by a 0 denominator. If you need to classify the **intersection of two collinear segments**, use interval intersection as in Section 6.

## 8. Java 17 — Integer Predicates and Rational Intersection

The complete program uses `record Point(long x,long y)` and `Vector(BigInteger x,y)`. **All subtractions and multiplications of the determinant are performed in BigInteger**, even when input coordinates are Long.MIN/MAX.

Save **ExactGeometryPredicatesDemo.java**:

```java
import java.math.BigInteger;

public class ExactGeometryPredicatesDemo {
    record Point(long x, long y) {}
    record Vector(BigInteger x, BigInteger y) {
        BigInteger dot(Vector v) {
            return x.multiply(v.x).add(y.multiply(v.y));
        }
        BigInteger cross(Vector v) {
            return x.multiply(v.y).subtract(y.multiply(v.x));
        }
        BigInteger normSquared() {
            return dot(this);
        }
    }

    enum IntersectionKind { NONE, PROPER, TOUCH, OVERLAP }

    record Rational(BigInteger num, BigInteger den) {
        Rational {
            if (den.signum() == 0) {
                throw new IllegalArgumentException("Zero denominator");
            }
            if (den.signum() < 0) {
                num = num.negate();
                den = den.negate();
            }
            BigInteger g = num.gcd(den);
            num = num.divide(g);
            den = den.divide(g);
        }
        @Override
        public String toString() {
            return den.equals(BigInteger.ONE)
                    ? num.toString() : num + "/" + den;
        }
    }

    record RationalPoint(Rational x, Rational y) {
        @Override
        public String toString() {
            return "(" + x + ", " + y + ")";
        }
    }

    static Vector difference(Point from, Point to) {
        return new Vector(
                BigInteger.valueOf(to.x())
                        .subtract(BigInteger.valueOf(from.x())),
                BigInteger.valueOf(to.y())
                        .subtract(BigInteger.valueOf(from.y())));
    }

    static BigInteger orient(Point a, Point b, Point c) {
        return difference(a, b).cross(difference(a, c));
    }

    static String direction(Point a, Point b, Point c) {
        int s = orient(a, b, c).signum();
        return s > 0 ? "CCW" : s < 0 ? "CW" : "COLLINEAR";
    }

    static boolean between(long a, long b, long p) {
        return Math.min(a, b) <= p && p <= Math.max(a, b);
    }

    static boolean onSegment(Point a, Point b, Point p) {
        return orient(a, b, p).signum() == 0
                && between(a.x(), b.x(), p.x())
                && between(a.y(), b.y(), p.y());
    }

    static int compare(Point a, Point b) {
        int x = Long.compare(a.x(), b.x());
        return x != 0 ? x : Long.compare(a.y(), b.y());
    }
    static Point lower(Point a, Point b) {
        return compare(a, b) <= 0 ? a : b;
    }
    static Point upper(Point a, Point b) {
        return compare(a, b) >= 0 ? a : b;
    }

    static IntersectionKind classify(
            Point a, Point b, Point c, Point d) {
        int o1 = orient(a, b, c).signum();
        int o2 = orient(a, b, d).signum();
        int o3 = orient(c, d, a).signum();
        int o4 = orient(c, d, b).signum();

        if (o1 == 0 && o2 == 0 && o3 == 0 && o4 == 0) {
            Point lo = upper(lower(a, b), lower(c, d));
            Point hi = lower(upper(a, b), upper(c, d));
            int cmp = compare(lo, hi);
            return cmp > 0 ? IntersectionKind.NONE
                    : cmp == 0 ? IntersectionKind.TOUCH
                    : IntersectionKind.OVERLAP;
        }

        if (o1 * o2 < 0 && o3 * o4 < 0) {
            // o1...o4 are only -1/0/+1 signs, so multiplication is safe.
            return IntersectionKind.PROPER;
        }

        if ((o1 == 0 && onSegment(a, b, c))
                || (o2 == 0 && onSegment(a, b, d))
                || (o3 == 0 && onSegment(c, d, a))
                || (o4 == 0 && onSegment(c, d, b))) {
            return IntersectionKind.TOUCH;
        }
        return IntersectionKind.NONE;
    }

    static RationalPoint lineIntersection(
            Point a, Point b, Point c, Point d) {
        Vector r = difference(a, b);
        Vector s = difference(c, d);
        Vector w = difference(a, c);
        BigInteger den = r.cross(s);

        if (den.signum() == 0) return null;

        BigInteger tNum = w.cross(s);
        BigInteger xNum = BigInteger.valueOf(a.x())
                .multiply(den).add(r.x().multiply(tNum));
        BigInteger yNum = BigInteger.valueOf(a.y())
                .multiply(den).add(r.y().multiply(tNum));

        return new RationalPoint(
                new Rational(xNum, den),
                new Rational(yNum, den));
    }

    static void printKind(
            String label, Point a, Point b, Point c, Point d) {
        System.out.println(label + ": " + classify(a, b, c, d));
    }

    public static void main(String[] args) {
        Point a = new Point(0, 0);
        Point b = new Point(4, 0);
        Point c = new Point(2, 3);
        Vector u = new Vector(BigInteger.valueOf(3),
                              BigInteger.valueOf(4));
        Vector v = new Vector(BigInteger.valueOf(-4),
                              BigInteger.valueOf(3));

        System.out.println("dot(u,v) = " + u.dot(v));
        System.out.println("cross(u,v) = " + u.cross(v));
        System.out.println("|u|^2 = " + u.normSquared());
        System.out.println("orientation(A,B,C) = "
                + direction(a, b, c));
        System.out.println("twice triangle area = "
                + orient(a, b, c).abs());
        System.out.println("(2,0) on AB = "
                + onSegment(a, b, new Point(2, 0)));
        System.out.println("(5,0) on AB = "
                + onSegment(a, b, new Point(5, 0)));

        printKind("Proper",
                new Point(0, 0), new Point(4, 4),
                new Point(0, 4), new Point(4, 0));
        printKind("Touch",
                new Point(0, 0), new Point(4, 0),
                new Point(4, 0), new Point(4, 5));
        printKind("Overlap",
                new Point(0, 0), new Point(5, 0),
                new Point(2, 0), new Point(8, 0));
        printKind("Disjoint",
                new Point(0, 0), new Point(2, 0),
                new Point(3, 0), new Point(5, 0));
        printKind("Point segment",
                new Point(2, 0), new Point(2, 0),
                new Point(0, 0), new Point(4, 0));

        RationalPoint intersection = lineIntersection(
                new Point(0, 0), new Point(3, 3),
                new Point(0, 3), new Point(3, 0));
        System.out.println("rational intersection = "
                + intersection);

        BigInteger extreme = orient(
                new Point(Long.MIN_VALUE, 0),
                new Point(Long.MAX_VALUE, 0),
                new Point(0, Long.MAX_VALUE));
        System.out.println("extreme cross bitLength = "
                + extreme.bitLength());
    }
}
```

Run:

```bash
javac -encoding UTF-8 ExactGeometryPredicatesDemo.java
java ExactGeometryPredicatesDemo
```

Stdout:

```text
dot(u,v) = 0
cross(u,v) = 25
|u|^2 = 25
orientation(A,B,C) = CCW
twice triangle area = 12
(2,0) on AB = true
(5,0) on AB = false
Proper: PROPER
Touch: TOUCH
Overlap: OVERLAP
Disjoint: NONE
Point segment: TOUCH
rational intersection = (3/2, 3/2)
extreme cross bitLength = 127
```

### 8.1. Do Not Confuse Multiplying Signs with Multiplying Determinants

`o1,o2,o3,o4` in Java are **-1, 0, +1** obtained via `signum()`. Thus `o1*o2` does not overflow. Replacing them with the product of the raw cross values as int/long can overflow and flip the result.

### 8.2. Infinite Lines Differ from Finite Segments

`lineIntersection` returns a single intersection point whenever two lines are non-parallel; it may lie outside either segment. To find the intersection of **two segments**, call `classify` or check 0≤t,u≤1; if two segments `OVERLAP`, the result is **a segment**, not a RationalPoint.

### 8.3. Long-Range Overflow Example

The difference `Long.MAX_VALUE−Long.MIN_VALUE=2^64−1` already overflows long. The final example produces a large positive cross with `bitLength=127`, illustrating why converting to `BigInteger` **after** long overflows is insufficient.

## 9. Floating-Point Numbers and Precision

For **integer** data, we can decide determinant signs **exactly** using BigInteger. For coordinates from sensors, graphics, GIS, or simulations stored as **double**, IEEE 754 operations introduce rounding error.

For example:

`0.1+0.2 != 0.3`

under standard `==` comparison, even though decimal notation suggests equality.

### 9.1. EPS Is Not a Universal Rule

A useful approximate comparison is:

`|x−y| ≤ absTol + relTol·max(|x|,|y|)`,

where tolerances depend on units and magnitude. However, `orient` is a cross product with **units of area**, so using `abs(cross)<=1e-9` across all scales is not a reliable geometric orientation check.

For combinatorial decisions like intersection or collinearity, integer data should use **exact** arithmetic. For near-degenerate double data, **robust/adaptive predicates** may be needed rather than picking an arbitrary absolute EPS.

### 9.2. Better Distance Calculation with hypot

With double, `Math.sqrt(dx*dx+dy*dy)` can overflow or underflow at extremes. `Math.hypot(dx,dy)` is generally more stable. Even so, if coordinate differences have already been rounded or turned into Infinity, no formula can automatically recover lost information.

### 9.3. Euclidean Geometry vs. Geographic Coordinates

Distances in longitude/latitude coordinates are not planar distances in meters. An appropriate geographic model or map projection must be chosen. Formulas in this lesson assume a **Cartesian plane** and consistent units.

### 9.4. Non-Finite Data

If inputs contain `NaN` or `Infinity`, double comparisons and multiplications can produce meaningless results. When accepting external data, check `Double.isFinite` and handle invalid inputs before running geometry.

## 10. Distance and Projection

Given A, B, P with A≠B, r=B−A.

**Distance from P to the infinite line AB**:

`distanceLine = |cross(r,P−A)| / |r|`.

**Closest foot on the closed segment AB**:

`t = dot(P−A,r)/dot(r,r)`,

`t_segment = max(0,min(1,t))`,

`H = A+t_segment·r`.

**Distance from P to the segment**:

`distanceSegment = |P−H|`.

If A=B, the segment contains only A and the distance is |P−A|. A line through two coincident points is not uniquely defined; a **line** distance API should throw an error rather than dividing by 0.

### 10.1. Two Examples

A=(0,0), B=(4,0), P=(2,3):

`t=0.5`, H=(2,0), both distance to segment and distance to line are **3**.

Q=(6,3):

`t=1.5`, the projection foot on the line is (6,0), **outside the segment**. The closest point on the segment is B=(4,0):

`distanceSegment(Q,AB)=√13≈3.605551`, whereas `distanceLine(Q,AB)=3`.

This is the most common mistake when computing distance to a segment: forgetting to **clamp** the parameter.

### 10.2. Degenerate Segment

A=B=(1,2), P=(4,6):

`distanceSegment=√(3²+4²)=5`.

Do not compute t using denominator `|AB|²=0`. The closest point is always A.

## 11. Java 17 — Distance, Projection Foot, and Floating Point

Save **MetricGeometryDemo.java**:

```java
import java.util.Locale;

public class MetricGeometryDemo {
    record Point(double x, double y) {}

    static double dot(double ax, double ay,
                      double bx, double by) {
        return ax * bx + ay * by;
    }

    static Point nearestOnSegment(Point p, Point a, Point b) {
        double dx = b.x() - a.x();
        double dy = b.y() - a.y();
        double lengthSquared = dot(dx, dy, dx, dy);

        if (lengthSquared == 0.0) return a;

        double t = dot(p.x() - a.x(), p.y() - a.y(),
                       dx, dy) / lengthSquared;
        t = Math.max(0.0, Math.min(1.0, t));
        return new Point(a.x() + t * dx, a.y() + t * dy);
    }

    static double distanceSegment(Point p, Point a, Point b) {
        Point foot = nearestOnSegment(p, a, b);
        return Math.hypot(p.x() - foot.x(), p.y() - foot.y());
    }

    static double distanceLine(Point p, Point a, Point b) {
        double dx = b.x() - a.x();
        double dy = b.y() - a.y();
        double length = Math.hypot(dx, dy);
        if (length == 0.0) {
            throw new IllegalArgumentException(
                    "Line requires distinct points");
        }

        double cross = dx * (p.y() - a.y())
                - dy * (p.x() - a.x());
        return Math.abs(cross) / length;
    }

    static boolean approximatelyEqual(double x, double y) {
        final double absTol = 1e-12;
        final double relTol = 1e-12;
        return Math.abs(x - y) <= absTol
                + relTol * Math.max(Math.abs(x), Math.abs(y));
    }

    public static void main(String[] args) {
        Point a = new Point(0, 0), b = new Point(4, 0);
        Point p = new Point(2, 3), q = new Point(6, 3);
        Point footP = nearestOnSegment(p, a, b);

        System.out.printf(Locale.ROOT,
                "P foot=(%.1f,%.1f), segment=%.6f, line=%.6f%n",
                footP.x(), footP.y(),
                distanceSegment(p, a, b),
                distanceLine(p, a, b));

        Point footQ = nearestOnSegment(q, a, b);
        System.out.printf(Locale.ROOT,
                "Q foot=(%.1f,%.1f), segment=%.6f, line=%.6f%n",
                footQ.x(), footQ.y(),
                distanceSegment(q, a, b),
                distanceLine(q, a, b));

        Point same = new Point(1, 2);
        Point outside = new Point(4, 6);
        System.out.printf(Locale.ROOT,
                "Degenerate segment distance=%.6f%n",
                distanceSegment(outside, same, same));

        try {
            distanceLine(outside, same, same);
        } catch (IllegalArgumentException e) {
            System.out.println("Degenerate line rejected: true");
        }

        double sum = 0.1 + 0.2;
        System.out.println("0.1+0.2==0.3: " + (sum == 0.3));
        System.out.println("approximatelyEqual: "
                + approximatelyEqual(sum, 0.3));
    }
}
```

Run:

```bash
javac -encoding UTF-8 MetricGeometryDemo.java
java MetricGeometryDemo
```

Stdout:

```text
P foot=(2.0,0.0), segment=3.000000, line=3.000000
Q foot=(4.0,0.0), segment=3.605551, line=3.000000
Degenerate segment distance=5.000000
Degenerate line rejected: true
0.1+0.2==0.3: false
approximatelyEqual: true
```

**Limitations:** This is a double demo with moderate coordinates. `lengthSquared` can overflow/underflow for very large/small values; production code must validate inputs or use numerically controlled formulas. **Do not use** this metric demo's epsilon as a definitive predicate for integer orientation or segment intersection.

## 12. Polygon Area: The Shoelace Formula

Given a simple polygon with sequential vertices:

`P0=(x0,y0),...,P(n−1)=(x(n−1),y(n−1))`.

Sum of determinants:

`S = Σ_i [xi·y(i+1) − yi·x(i+1)]`

where index `i+1` is taken modulo n, thus including the **last-to-first closing edge**.

Non-negative area:

`Area=|S|/2`.

`S` is **twice the signed area**:

- CCW vertices ⇒ S>0 when the polygon is non-degenerate.
- CW vertices ⇒ S<0.
- Reversing vertex order ⇒ S flips sign while |S|/2 stays the same.

### 12.1. Square Example

`(0,0),(2,0),(2,2),(0,2)` yields:

`S=0+4+4+0=8`.

Thus the area is 4. If vertex order is reversed, S=-8 and the area is still 4.

### 12.2. Concave Polygon Example

`(0,0),(6,0),(6,6),(3,3),(0,6)` yields S=54, area **27**. The shoelace formula still holds for **simple concave polygons**.

If the polygon is **self-intersecting**, the formula produces the **signed algebraic area** along the boundary, not necessarily the geometric union area a user might expect. A region model must be defined separately.

## 13. Point in Polygon: INSIDE / OUTSIDE / BOUNDARY

For a **simple non-self-intersecting polygon**, a point Q has three states:

- `BOUNDARY`: coincides with a vertex or lies on an edge.
- `INSIDE`: inside the region enclosed by the polygon.
- `OUTSIDE`: outside.

A common test is **ray casting / even–odd rule**: shoot a horizontal ray from Q to the right; if the number of edge crossings is odd, it is INSIDE; if even, OUTSIDE.

### 13.1. Check BOUNDARY First

Before counting ray crossings, iterate over edges AB and call `onSegment(A,B,Q)`. If true, return BOUNDARY immediately.

Otherwise, cases where Q coincides with a vertex or lies on a horizontal edge may be classified differently depending on ray-crossing details.

### 13.2. Half-Open y Rule

An edge AB crosses the horizontal line `y=qy` when:

`(A.y>Q.y) != (B.y>Q.y)`.

This is a **half-open** test, avoiding double-counting a vertex shared by two edges. Horizontal edges are never counted as ray crossings, since Q lying on the edge has already been handled by BOUNDARY.

To check whether this crossing lies **to the right of Q**, no floating-point division is needed:

- Upward edge (`B.y>A.y`): `orient(A,B,Q)>0` means the ray crossing is to the right of Q.
- Downward edge (`B.y<A.y`): `orient(A,B,Q)<0` means the ray crossing is to the right of Q.

Thus, only the **BigInteger cross sign** is needed to toggle parity.

### 13.3. Rectangle Example

Polygon `(0,0),(6,0),(6,4),(0,4)`:

| Q | Result |
|---|---|
| (3,2) | INSIDE |
| (6,2) | BOUNDARY |
| (7,2) | OUTSIDE |
| (0,0) | BOUNDARY |

Reversing the vertex list **does not** change the point classification.

### 13.4. Concave Polygon Example

Polygon `(0,0),(6,0),(6,6),(3,3),(0,6)`:

- Q=(3,2) ⇒ INSIDE.
- Q=(3,5) ⇒ OUTSIDE (inside the concave notch, even though inside the bbox).
- Q=(4,4) ⇒ BOUNDARY on the diagonal edge.

Therefore **bbox is insufficient** to conclude a point is inside a concave polygon.

### 13.5. Model Limitations

- The code assumes a **simple polygon** with at least three vertices.
- Self-intersecting polygons have multiple fill definitions, such as even–odd and nonzero winding; results may differ.
- Polygons with **holes** require multi-ring representations and corresponding rules.
- If inputs can have duplicate edges or degenerate polygons, validate first rather than assuming a valid simple region.

## 14. Convex Hull via Andrew's Monotone Chain

The convex hull is the smallest convex set containing all points. For a finite set of 2D points, we can return the convex boundary vertices in CCW order.

**Andrew's monotone chain**:

1. Sort points in ascending `(x,y)` order and remove duplicates.
2. Scan left to right to build the **lower hull**.
3. Scan right to left to build the **upper hull**.
4. When adding a new point, if the last three vertices do not form a **strict left turn** (`orient≤0`), pop the middle vertex and retry.
5. Concatenate both halves without duplicating endpoints.

### 14.1. Why Use orient≤0?

`orient<0` is a right turn that breaks convexity in the current orientation. `orient=0` means three points are collinear: if only **extreme vertices** are desired, the middle point on the same edge does not need to be kept.

Under this convention:

- Points lying in the interior of a hull edge are removed.
- If all points are collinear, the hull contains **the two endpoints**.
- If **all boundary points** must be listed, both the algorithm and deduplication must be adjusted deliberately, not by arbitrarily flipping a sign.

### 14.2. Example with Duplicate and Interior Points

Input:

`(0,0),(2,0),(2,2),(0,2),(1,1),(2,0),(1,0),(1,2)`.

CCW Hull:

`(0,0),(2,0),(2,2),(0,2)`.

Interior point (1,1), edge-interior points (1,0)/(1,2), and duplicate (2,0) are not extreme vertices.

### 14.3. Degenerate Cases

- n=0 ⇒ empty hull.
- Only one distinct coordinate ⇒ single-point hull.
- Two distinct coordinates ⇒ two-point hull.
- All collinear ⇒ two extreme endpoints.
- Duplicate points ⇒ deduplicate before building.

### 14.4. Complexity

Sorting n points: O(n log n).

Each point is pushed and popped from each hull chain at most a constant number of times: O(n) after sorting.

Total **O(n log n)** comparisons, O(n) memory for points/hull. For very large coordinates, each BigInteger orientation incurs additional bit-level arithmetic cost.

## 15. Java 17 — Exact Convex Hull, Shoelace, and Ray Casting

This program uses **one consistent BigInteger orient predicate** for all three operations: building the convex hull, computing area, and checking point-in-polygon (inside/outside/boundary).

Save **HullAndPolygonGeometryDemo.java**:

```java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;
import java.util.TreeSet;
import java.util.StringJoiner;

public class HullAndPolygonGeometryDemo {
    record Point(long x, long y) {}
    enum Location { INSIDE, OUTSIDE, BOUNDARY }

    static final Comparator<Point> LEX =
            Comparator.comparingLong(Point::x)
                    .thenComparingLong(Point::y);

    static BigInteger bi(long n) {
        return BigInteger.valueOf(n);
    }

    static BigInteger orient(Point a, Point b, Point c) {
        BigInteger abx = bi(b.x()).subtract(bi(a.x()));
        BigInteger aby = bi(b.y()).subtract(bi(a.y()));
        BigInteger acx = bi(c.x()).subtract(bi(a.x()));
        BigInteger acy = bi(c.y()).subtract(bi(a.y()));
        return abx.multiply(acy).subtract(aby.multiply(acx));
    }

    static boolean between(long a, long b, long p) {
        return Math.min(a, b) <= p && p <= Math.max(a, b);
    }

    static boolean onSegment(Point a, Point b, Point p) {
        return orient(a, b, p).signum() == 0
                && between(a.x(), b.x(), p.x())
                && between(a.y(), b.y(), p.y());
    }

    static List<Point> convexHull(List<Point> points) {
        TreeSet<Point> unique = new TreeSet<>(LEX);
        unique.addAll(points);
        List<Point> sorted = new ArrayList<>(unique);
        if (sorted.size() <= 1) return sorted;

        List<Point> lower = new ArrayList<>();
        for (Point p : sorted) {
            while (lower.size() >= 2
                    && orient(lower.get(lower.size() - 2),
                              lower.get(lower.size() - 1), p)
                              .signum() <= 0) {
                lower.remove(lower.size() - 1);
            }
            lower.add(p);
        }

        List<Point> upper = new ArrayList<>();
        for (int i = sorted.size() - 1; i >= 0; i--) {
            Point p = sorted.get(i);
            while (upper.size() >= 2
                    && orient(upper.get(upper.size() - 2),
                              upper.get(upper.size() - 1), p)
                              .signum() <= 0) {
                upper.remove(upper.size() - 1);
            }
            upper.add(p);
        }

        lower.remove(lower.size() - 1);
        upper.remove(upper.size() - 1);
        lower.addAll(upper);
        return lower;
    }

    static BigInteger signedTwiceArea(List<Point> polygon) {
        BigInteger sum = BigInteger.ZERO;
        if (polygon.size() < 3) return sum;
        for (int i = 0; i < polygon.size(); i++) {
            Point a = polygon.get(i);
            Point b = polygon.get((i + 1) % polygon.size());
            sum = sum.add(bi(a.x()).multiply(bi(b.y()))
                    .subtract(bi(a.y()).multiply(bi(b.x()))));
        }
        return sum;
    }

    static Location locate(List<Point> polygon, Point p) {
        if (polygon.size() < 3) {
            throw new IllegalArgumentException(
                    "A polygon needs at least 3 vertices");
        }
        boolean inside = false;
        for (int i = 0; i < polygon.size(); i++) {
            Point a = polygon.get(i);
            Point b = polygon.get((i + 1) % polygon.size());

            if (onSegment(a, b, p)) return Location.BOUNDARY;

            boolean crosses = (a.y() > p.y()) != (b.y() > p.y());
            if (crosses) {
                int sign = orient(a, b, p).signum();
                boolean right = b.y() > a.y()
                        ? sign > 0 : sign < 0;
                if (right) inside = !inside;
            }
        }
        return inside ? Location.INSIDE : Location.OUTSIDE;
    }

    static String display(List<Point> points) {
        StringJoiner out = new StringJoiner(" ");
        for (Point p : points) {
            out.add("(" + p.x() + "," + p.y() + ")");
        }
        return out.toString();
    }

    public static void main(String[] args) {
        List<Point> cloud = List.of(
                new Point(0, 0), new Point(2, 0),
                new Point(2, 2), new Point(0, 2),
                new Point(1, 1), new Point(2, 0),
                new Point(1, 0), new Point(1, 2));
        List<Point> hull = convexHull(cloud);
        System.out.println("Hull: " + display(hull));
        System.out.println("Hull signed twice area: "
                + signedTwiceArea(hull));

        List<Point> rectangle = List.of(
                new Point(0, 0), new Point(6, 0),
                new Point(6, 4), new Point(0, 4));
        System.out.println("Rectangle twice area: "
                + signedTwiceArea(rectangle));
        System.out.println("Rectangle (3,2): "
                + locate(rectangle, new Point(3, 2)));
        System.out.println("Rectangle (6,2): "
                + locate(rectangle, new Point(6, 2)));
        System.out.println("Rectangle (7,2): "
                + locate(rectangle, new Point(7, 2)));
        System.out.println("Rectangle (0,0): "
                + locate(rectangle, new Point(0, 0)));

        List<Point> reversed = new ArrayList<>(rectangle);
        Collections.reverse(reversed);
        System.out.println("Reversed rectangle twice area: "
                + signedTwiceArea(reversed));
        System.out.println("Reversed rectangle (3,2): "
                + locate(reversed, new Point(3, 2)));

        List<Point> concave = List.of(
                new Point(0, 0), new Point(6, 0),
                new Point(6, 6), new Point(3, 3),
                new Point(0, 6));
        System.out.println("Concave twice area: "
                + signedTwiceArea(concave));
        System.out.println("Concave (3,2): "
                + locate(concave, new Point(3, 2)));
        System.out.println("Concave (3,5): "
                + locate(concave, new Point(3, 5)));
        System.out.println("Concave (4,4): "
                + locate(concave, new Point(4, 4)));

        List<Point> collinear = List.of(
                new Point(0, 0), new Point(1, 1),
                new Point(2, 2), new Point(1, 1));
        System.out.println("Collinear hull: "
                + display(convexHull(collinear)));
        System.out.println("Empty hull size: "
                + convexHull(List.of()).size());
    }
}
```

Compile/run:

```bash
javac -encoding UTF-8 HullAndPolygonGeometryDemo.java
java HullAndPolygonGeometryDemo
```

Stdout:

```text
Hull: (0,0) (2,0) (2,2) (0,2)
Hull signed twice area: 8
Rectangle twice area: 48
Rectangle (3,2): INSIDE
Rectangle (6,2): BOUNDARY
Rectangle (7,2): OUTSIDE
Rectangle (0,0): BOUNDARY
Reversed rectangle twice area: -48
Reversed rectangle (3,2): INSIDE
Concave twice area: 54
Concave (3,2): INSIDE
Concave (3,5): OUTSIDE
Concave (4,4): BOUNDARY
Collinear hull: (0,0) (2,2)
Empty hull size: 0
```

### 15.1. Why Is the Hull in CCW Order?

Sorting by x and building lower and upper hulls by removing non-left turns produces a CCW hull whenever there are three non-collinear vertices, so `signedTwiceArea(hull)` is positive.

### 15.2. Why Does PIP Not Need Double Ray-Intersection Coordinates?

We only need to know whether an edge crosses the point's y-level and whether the crossing lies to the right of the point. With integer coordinates, the **BigInteger orientation sign** suffices, eliminating division rounding errors on the ray crossing x-coordinate.

### 15.3. Degenerate and Self-Intersecting Polygons

If the vertex list does not describe a simple polygon, INSIDE/OUTSIDE results can depend on the fill convention. The demo code checks `n>=3` without proving boundary simplicity; in production systems, validate the polygon first.

## 16. Independent Oracle for Segment Intersection Using Rational Parameters

To test a `classify` function based on four orientations, you can compare it against an **independent implementation** based on line intersection.

Given r=B−A, s=D−C, w=C−A, `den=cross(r,s)`.

### 16.1. If den Is Nonzero

Let:

`tNum=cross(w,s)`, `uNum=cross(w,r)`.

Normalize by negating den, tNum, and uNum if den is negative so that den>0.

- If tNum<0, tNum>den, uNum<0, or uNum>den ⇒ `NONE`.
- If `0<tNum<den` and `0<uNum<den` ⇒ `PROPER`.
- If within both closed intervals [0,den] with a boundary equality ⇒ `TOUCH`.

There are no `double` values or imprecise divisions: only **BigInteger** comparisons.

### 16.2. If den=0

The two direction vectors are parallel:

- If `cross(r,w)≠0`: two distinct lines ⇒ `NONE`.
- If on the same line: use endpoint interval intersection as in Section 6.

If either segment is **a single point** (A=B or C=D), handle it first using point equality or `onSegment` because r=0 makes denominator 0 for any s.

### 16.3. Why Is This a Useful Oracle?

The main function analyzes the **signs of four orientations**. This oracle solves for the **parameters t, u of the two lines**. The two formulations differ, making them effective at catching each other's boundary-condition bugs.

Do not compare only boolean "intersects" because `PROPER`, `TOUCH`, and `OVERLAP` are all true yet carry distinct meanings. Compare **the exact enum values**.

## 17. Java 17 — Differential Test on 2,000 Segment Pairs

The following program contains two implementations:

- `byOrientation`: four orientations, point-on-segment, and collinear interval intersection.
- `byRationalParameters`: BigInteger parametric solver; handles point segments separately.

It cross-checks **all intersection types**, swaps segment order, and reverses endpoints across 7 fixed cases and 2,000 reproducible random cases.

Save **SegmentIntersectionOracleDemo.java**:

```java
import java.math.BigInteger;
import java.util.Random;

public class SegmentIntersectionOracleDemo {
    record Point(long x, long y) {}
    record Vector(BigInteger x, BigInteger y) {
        BigInteger cross(Vector b) {
            return x.multiply(b.y).subtract(y.multiply(b.x));
        }
    }
    enum Kind { NONE, PROPER, TOUCH, OVERLAP }

    static Vector delta(Point a, Point b) {
        return new Vector(
                BigInteger.valueOf(b.x()).subtract(
                        BigInteger.valueOf(a.x())),
                BigInteger.valueOf(b.y()).subtract(
                        BigInteger.valueOf(a.y())));
    }

    static BigInteger orient(Point a, Point b, Point c) {
        return delta(a, b).cross(delta(a, c));
    }

    static int cmp(Point a, Point b) {
        int x = Long.compare(a.x(), b.x());
        return x != 0 ? x : Long.compare(a.y(), b.y());
    }

    static Point min(Point a, Point b) {
        return cmp(a, b) <= 0 ? a : b;
    }
    static Point max(Point a, Point b) {
        return cmp(a, b) >= 0 ? a : b;
    }
    static boolean between(long a, long b, long p) {
        return Math.min(a, b) <= p && p <= Math.max(a, b);
    }
    static boolean onSegment(Point a, Point b, Point p) {
        return orient(a, b, p).signum() == 0
                && between(a.x(), b.x(), p.x())
                && between(a.y(), b.y(), p.y());
    }

    static Kind collinearOverlap(
            Point a, Point b, Point c, Point d) {
        Point lo = max(min(a, b), min(c, d));
        Point hi = min(max(a, b), max(c, d));
        int rel = cmp(lo, hi);
        return rel > 0 ? Kind.NONE
                : rel == 0 ? Kind.TOUCH : Kind.OVERLAP;
    }

    static Kind byOrientation(
            Point a, Point b, Point c, Point d) {
        int o1 = orient(a, b, c).signum();
        int o2 = orient(a, b, d).signum();
        int o3 = orient(c, d, a).signum();
        int o4 = orient(c, d, b).signum();

        if (o1 == 0 && o2 == 0 && o3 == 0 && o4 == 0) {
            return collinearOverlap(a, b, c, d);
        }
        if (o1 * o2 < 0 && o3 * o4 < 0) return Kind.PROPER;

        if ((o1 == 0 && onSegment(a, b, c))
                || (o2 == 0 && onSegment(a, b, d))
                || (o3 == 0 && onSegment(c, d, a))
                || (o4 == 0 && onSegment(c, d, b))) {
            return Kind.TOUCH;
        }
        return Kind.NONE;
    }

    static Kind byRationalParameters(
            Point a, Point b, Point c, Point d) {
        if (a.equals(b) && c.equals(d)) {
            return a.equals(c) ? Kind.TOUCH : Kind.NONE;
        }
        if (a.equals(b)) {
            return onSegment(c, d, a) ? Kind.TOUCH : Kind.NONE;
        }
        if (c.equals(d)) {
            return onSegment(a, b, c) ? Kind.TOUCH : Kind.NONE;
        }

        Vector r = delta(a, b);
        Vector s = delta(c, d);
        Vector w = delta(a, c);
        BigInteger den = r.cross(s);

        if (den.signum() == 0) {
            return r.cross(w).signum() == 0
                    ? collinearOverlap(a, b, c, d) : Kind.NONE;
        }

        BigInteger t = w.cross(s);
        BigInteger u = w.cross(r);
        if (den.signum() < 0) {
            den = den.negate();
            t = t.negate();
            u = u.negate();
        }

        BigInteger zero = BigInteger.ZERO;
        if (t.compareTo(zero) < 0 || t.compareTo(den) > 0
                || u.compareTo(zero) < 0 || u.compareTo(den) > 0) {
            return Kind.NONE;
        }

        boolean strictT = t.signum() > 0 && t.compareTo(den) < 0;
        boolean strictU = u.signum() > 0 && u.compareTo(den) < 0;
        return strictT && strictU ? Kind.PROPER : Kind.TOUCH;
    }

    static void check(Point a, Point b, Point c, Point d) {
        Kind first = byOrientation(a, b, c, d);
        Kind second = byRationalParameters(a, b, c, d);
        Kind swapped = byOrientation(c, d, a, b);
        Kind reversed = byOrientation(b, a, d, c);
        if (first != second || first != swapped
                || first != reversed) {
            throw new IllegalStateException(
                    "Mismatch " + a + b + c + d
                    + ": orient=" + first + " rational=" + second);
        }
    }

    static Point randomPoint(Random rng) {
        return new Point(rng.nextInt(21) - 10,
                         rng.nextInt(21) - 10);
    }

    public static void main(String[] args) {
        Point p00 = new Point(0, 0);
        Point p40 = new Point(4, 0);
        check(p00, new Point(4, 4),
                new Point(0, 4), new Point(4, 0));
        check(p00, p40, p40, new Point(4, 5));
        check(p00, new Point(5, 0),
                new Point(2, 0), new Point(8, 0));
        check(p00, new Point(2, 0),
                new Point(3, 0), new Point(5, 0));
        check(new Point(2, 0), new Point(2, 0),
                p00, p40);
        check(new Point(2, 1), new Point(2, 1),
                p00, p40);
        check(new Point(2, 1), new Point(2, 1),
                new Point(2, 1), new Point(2, 1));

        System.out.println("Fixed segment cases: 7");

        Random random = new Random(4182026L);
        int cases = 2000;
        for (int i = 0; i < cases; i++) {
            Point a = randomPoint(random);
            Point b = randomPoint(random);
            Point c = randomPoint(random);
            Point d = randomPoint(random);
            check(a, b, c, d);
        }

        System.out.println("Random segment cases: " + cases);
        System.out.println("All exact classifications agree: true");
    }
}
```

Run:

```bash
javac -encoding UTF-8 SegmentIntersectionOracleDemo.java
java SegmentIntersectionOracleDemo
```

Stdout:

```text
Fixed segment cases: 7
Random segment cases: 2000
All exact classifications agree: true
```

### 17.1. Why Handle Degenerate Segments Separately?

If A=B, then r=0, making `den=cross(r,s)=0` for any s. Two coincident points do not define a distinct line; you must compare points directly or call `onSegment` on the other segment.

### 17.2. Why Can't You Just Brute-Force Integer Grid Points?

The intersection of two segments with integer endpoints can have **fractional** coordinates such as (3/2, 3/2). An oracle that tests only integer (x,y) points can **miss genuine intersections**. The rational parameter method avoids this flaw.

### 17.3. Checking Invariants

The intersection of AB and CD does not depend on the order of the two segments or the order of endpoints. If the two functions disagree after swapping, there is usually a bug in determinant signs or endpoint handling.

## 18. Testing Polygons and Hulls with Alternative Methods

Besides segment intersection checks, several other independent checks are useful:

### 18.1. Orient via Expanded Determinant

Compare:

`(bx−ax)(cy−ay)−(by−ay)(cx−ax)`

with:

`ax(by−cy)+bx(cy−ay)+cx(ay−by)`.

Test extreme coordinates as well as the invariant `orient(A,B,C)=−orient(A,C,B)`.

### 18.2. Hull via Jarvis March

For small point sets, use an independent **gift wrapping / Jarvis march** algorithm to compare hull vertices against Andrew's monotone chain:

- Pick the lexicographically smallest point.
- Pick the next point so that all remaining points lie **to the left of or on** the edge; when collinear, pick the farthest point.
- Repeat until returning to the starting point.

Use the same convention of **dropping intermediate collinear points**. Both algorithms should return the same CCW hull vertices (or at least the same vertex set after normalization).

### 18.3. Point-in-Polygon via Winding Number

For a **simple** polygon, ray-casting parity and **winding number** should agree on inside/outside once boundary is handled separately. On self-intersecting polygons, the two rules can differ; do not apply that test when the simple-polygon assumption is violated.

### 18.4. Reversing Vertex Order

Reversing the vertex order of a simple polygon:

- `signedTwiceArea` flips sign.
- Unsigned area remains unchanged.
- Point-in-polygon yields the same INSIDE/OUTSIDE/BOUNDARY result.

### 18.5. Uniform Translation

Adding t to all points does not change orientation, intersection, area, or Euclidean distance. Thousands of tests can be generated from a single figure by translation.

## 19. Common Implementation Mistakes

### Mistake 1 — Confusing Points and Vectors

A point is a position; a vector is a displacement. B−A must yield a vector, not a point with an arbitrary origin.

### Mistake 2 — Using the Wrong y-Axis Convention

Standard math has y pointing up, whereas screens often have y pointing down; CCW/CW can appear inverted relative to drawings.

### Mistake 3 — Swapping Cross Product Operands

`cross(B−A,C−A)` and `cross(C−A,B−A)` have opposite signs.

### Mistake 4 — Taking abs(cross) Before Checking Orientation

Abs discards the sign that distinguishes left from right.

### Mistake 5 — Using long to Multiply Large Determinants

Products of two coordinate differences can overflow; use BigInteger or proven safe bounds.

### Mistake 6 — Converting to BigInteger After long Subtraction

Subtraction overflows before conversion; convert each coordinate before subtracting.

### Mistake 7 — Multiplying Two Large Orientations to Check Opposite Signs

This can overflow; call `signum()` first.

### Mistake 8 — Concluding dot=0 Always Means a 90° Angle

The zero vector has dot=0 with every vector, yet its angle is undefined.

### Mistake 9 — Using sqrt When Only Comparing Lengths

Compare normSquared instead of sqrt, provided squared lengths are computed accurately/without overflow.

### Mistake 10 — Checking onSegment Using Only orient=0

The point may lie outside the segment on the extended line.

### Mistake 11 — Checking onSegment Using Only bbox

The point may lie inside the bbox without being collinear.

### Mistake 12 — Excluding Endpoints of a Closed Segment

`TOUCH` at an endpoint still counts as an intersection.

### Mistake 13 — Checking Only PROPER Intersection

Two segments can `TOUCH` or `OVERLAP` without having two pairs of strictly opposite signs.

### Mistake 14 — Treating Any orient=0 as an Intersection

You must check the bbox/interval. Collinear and disjoint segments yield NONE.

### Mistake 15 — Failing to Distinguish OVERLAP and TOUCH

OVERLAP shares a positive-length segment; TOUCH shares only a single point.

### Mistake 16 — Using Infinite Line Intersection as Segment Intersection

The intersection of two lines may lie outside the segments. Check parameters t,u in [0,1].

### Mistake 17 — Dividing by Zero cross r×s

Parallel, coincident, or degenerate segments do not have a unique line intersection given by the fraction formula.

### Mistake 18 — Truncating Fractional Intersections to Integers

An intersection can be 3/2; do not use integer division/rounding when exact coordinates are needed.

### Mistake 19 — Using One EPS for All double Cases

Units, scales, and conditioning vary. Near-boundary topological decisions require robust predicates.

### Mistake 20 — Comparing Measured double Values with `==`

`0.1+0.2` and `0.3` may not be bitwise equal.

### Mistake 21 — Forgetting to Check NaN/Infinity

Comparisons and arithmetic with such values can break logic.

### Mistake 22 — Mixing Longitude/Latitude with Planar Coordinates

Euclidean distance on raw longitude/latitude does not directly give meters on the globe.

### Mistake 23 — Forgetting to Clamp Projection When Computing Distance to a Segment

The foot on the infinite line may lie outside the segment; clamp t.

### Mistake 24 — Dividing by normSquared=0 When A=B

A degenerate segment is a single point; handle it separately.

### Mistake 25 — Forgetting the Last→First Edge in Shoelace

The formula uses index `(i+1)%n`, including the closing edge.

### Mistake 26 — Confusing Twice Area with Area

`S=2*areaSigned`; non-negative area is `abs(S)/2`.

### Mistake 27 — Using bbox to Test Point-in-Concave-Polygon

Bbox is necessary but not sufficient.

### Mistake 28 — PIP Not Checking Boundary First

Points on an edge or vertex must return BOUNDARY, not inside/outside depending on ray-crossing details.

### Mistake 29 — Ray Casting Double-Counting Vertices

Use the half-open rule `(a.y>qy)!=(b.y>qy)`.

### Mistake 30 — PIP on Self-Intersecting Polygons Without Specifying a Fill Rule

Even–odd and winding number can differ; define according to the specification.

### Mistake 31 — Convex Hull Without Deduplication

Duplicate points produce degenerate edges and repeated vertices.

### Mistake 32 — Convex Hull Using the Wrong Collinear Convention

If only extreme vertices are wanted, use `orient≤0`; if keeping all boundary points, adjust the algorithm intentionally.

### Mistake 33 — Convex Hull n=0/1 Out-of-Bounds Access

Handle small sizes before removing the last point from each chain.

### Mistake 34 — Forgetting All-Collinear Inputs

A hull of many collinear points typically needs only the two extreme endpoints.

### Mistake 35 — Comparing Boolean Intersection Instead of Enum

PROPER, TOUCH, and OVERLAP are all true for "intersects" yet convey different information.

### Mistake 36 — Failing to Test Segment Symmetry

Swapping AB/CD or reversing endpoints must not change the intersection type.

### Mistake 37 — Not Testing Long.MIN/MAX Coordinates

Coordinate differences can overflow long even when both coordinates are valid.

### Mistake 38 — Mixing Exact and Approximate Approaches

Metric dot/distance queries may use double; integer orientation/intersection requires exact signs. Separate the two layers.

## 20. Edge-Case Summary Table

| Input | Expected Result |
|---|---|
| Three non-collinear points | Correct orient sign |
| Three collinear points | orient=0 |
| A=B | Point segment; onSegment true only when P=A |
| C on extended line outside AB | onSegment=false |
| C inside bbox but off line AB | onSegment=false |
| Two segments crossing in interiors | PROPER |
| Two segments meeting at an endpoint | TOUCH |
| Two collinear segments overlapping with positive length | OVERLAP |
| Two disjoint collinear segments | NONE |
| Two parallel segments on distinct lines | NONE |
| Two point segments at the same coordinate | TOUCH |
| Two distinct point segments | NONE |
| Two lines intersecting at (3/2,3/2) | Exact Rational |
| Two parallel lines | No unique intersection |
| Long.MIN/MAX | BigInteger preserves exact sign |
| A=B when computing segment distance | Distance to A |
| Projection outside segment | Clamp t=0 or 1 |
| Reversed polygon | PIP unchanged; signed area flips sign |
| Point coinciding with polygon vertex | BOUNDARY |
| Point in concave polygon bbox but outside region | OUTSIDE |
| Hull of duplicate points | Single vertex |
| All-collinear hull | Two extreme endpoints |
| Hull with interior or edge-interior points | No redundant vertices added |
| Double coordinates NaN/Infinity | Validate beforehand |

## 21. Exercises with Answers

### Exercise 1 — Point Difference

A=(1,2), B=(4,6), find AB.

**Answer:** (3,4).

### Exercise 2 — Dot

u=(3,4), v=(-4,3), compute dot.

**Answer:** 0.

### Exercise 3 — Cross

With the same u, v, compute cross.

**Answer:** 25, positive.

### Exercise 4 — Norm

|u| for u=(3,4)?

**Answer:** 5; normSquared 25.

### Exercise 5 — Orientation

A=(0,0), B=(4,0), C=(2,3)?

**Answer:** orient 12>0, CCW.

### Exercise 6 — Triangle Area

What is the area of the triangle in Exercise 5?

**Answer:** 6.

### Exercise 7 — Point Outside Segment

Is P=(5,0) on segment (0,0)–(4,0)?

**Answer:** No, even though collinear.

### Exercise 8 — Bbox Insufficient

Is P=(1,3) on segment (0,0)–(4,4)?

**Answer:** No, because it is not collinear.

### Exercise 9 — Closed Segment Endpoint

Is P=(4,0) on segment (0,0)–(4,0)?

**Answer:** Yes.

### Exercise 10 — Degenerate Segment

Does [A,A] with A=(2,0) contain P=(2,0)?

**Answer:** Yes; for P≠A, no.

### Exercise 11 — Proper Intersection

(0,0)–(4,4) and (0,4)–(4,0)?

**Answer:** PROPER at (2,2).

### Exercise 12 — Touch Intersection

(0,0)–(4,0) and (4,0)–(4,5)?

**Answer:** TOUCH at (4,0).

### Exercise 13 — Overlap

(0,0)–(5,0) and (2,0)–(8,0)?

**Answer:** OVERLAP on (2,0)–(5,0).

### Exercise 14 — Disjoint Collinear

(0,0)–(2,0) and (3,0)–(5,0)?

**Answer:** NONE.

### Exercise 15 — Rational Intersection

y=x and y=3−x?

**Answer:** (3/2,3/2).

### Exercise 16 — Zero Cross Denominator

Can the division formula be used to get a unique line intersection when r×s=0?

**Answer:** No.

### Exercise 17 — BigInteger

Why can `BigInteger.valueOf(bx-ax)` be wrong?

**Answer:** The long subtraction can overflow before conversion.

### Exercise 18 — Swapping Cross Order

How does `cross(v,u)` compare to `cross(u,v)`?

**Answer:** Opposite sign.

### Exercise 19 — Projection

What is the foot from P=(2,3) to segment (0,0)–(4,0)?

**Answer:** (2,0), distance 3.

### Exercise 20 — Projection Outside Segment

What is the distance from Q=(6,3) to the same segment?

**Answer:** √13≈3.605551, not 3.

### Exercise 21 — Degenerate Distance

P=(4,6) to segment [(1,2),(1,2)]?

**Answer:** 5.

### Exercise 22 — Shoelace

What are S and area for square (0,0),(2,0),(2,2),(0,2)?

**Answer:** S=8, area 4.

### Exercise 23 — Reversing a Polygon

Does reversing vertex order change the unsigned area?

**Answer:** No; it only flips the sign of S.

### Exercise 24 — Concave Polygon

Is Q=(3,5) inside the polygon (0,0),(6,0),(6,6),(3,3),(0,6) whose bbox contains it?

**Answer:** OUTSIDE because it lies in the concave notch.

### Exercise 25 — Boundary

Q=(6,2) on the right edge of rectangle x∈[0,6], y∈[0,4]?

**Answer:** BOUNDARY.

### Exercise 26 — Half-Open Ray Casting

Why use `(a.y>qy)!=(b.y>qy)`?

**Answer:** To avoid double-counting a shared vertex when the ray passes through it.

### Exercise 27 — Hull with Interior Point

What convex hull do the corners of a square and its center point form?

**Answer:** Just the four corners.

### Exercise 28 — Collinear Hull

Convex hull of (0,0),(1,1),(2,2) under the drop-middle convention?

**Answer:** (0,0),(2,2).

### Exercise 29 — Hull Complexity

Andrew's monotone chain?

**Answer:** O(n log n) time, O(n) space.

### Exercise 30 — Grid Oracle

Why is checking integer points on two segments insufficient to find all intersections?

**Answer:** Intersections can have fractional coordinates such as (3/2,3/2).

### Exercise 31 — EPS

Is there a single fixed EPS valid for all double-precision geometry problems?

**Answer:** No; scale and robust predicates must be considered.

### Exercise 32 — Duplicate Points in Hull

What should be done before building the hull?

**Answer:** Sort/unique to remove duplicate points.

### Exercise 33 — Screen Coordinate System

If y points down, how does visual CCW/CW perception change?

**Answer:** The sign from standard orient can be opposite to the visually perceived turn on screen.

### Exercise 34 — Comparing Lengths

When you do not need to print the length, should you compute sqrt?

**Answer:** No; compare squared lengths with sufficiently wide arithmetic.

## 22. Implementation Checklist

1. Are points and vectors clearly distinguished?
2. Are the coordinate system and y-axis direction agreed upon?
3. Are segments treated as **closed** or open?
4. Is the degenerate segment A=B handled?
5. For integer coordinates, are values converted to BigInteger before subtracting/multiplying?
6. Is `dot(u,v)=ux·vx+uy·vy` implemented correctly?
7. Is `cross(u,v)=ux·vy−uy·vx` implemented correctly?
8. Does orient compute `(B−A)×(C−A)`?
9. Is the cross sign preserved for turn direction?
10. Does triangle area take abs(orient)/2?
11. Does point-on-segment check both orient=0 and bbox?
12. Are both endpoints verified to belong to a closed segment?
13. Does segment intersection classify PROPER/TOUCH/OVERLAP/NONE?
14. Are collinear segments handled by interval intersection?
15. Are point segments handled?
16. Are parallel segments on distinct lines checked?
17. Is denominator=0 checked in line intersection?
18. Are rational intersection coordinates kept when exactness is needed?
19. Are t, u in [0,1] checked when segment intersection is needed?
20. Is projection onto a segment clamped on t?
21. Is dividing by normSquared=0 avoided when A=B?
22. For double, are NaN/Infinity validated?
23. Is it understood that EPS does not replace exact predicates?
24. Is Math.hypot used appropriately for metric distance?
25. Does shoelace close the last edge back to the first?
26. Is twice area distinguished from area?
27. Does point-in-polygon check BOUNDARY first?
28. Does ray casting handle y half-openly?
29. Does the polygon satisfy the simple, non-self-intersecting assumption?
30. Does hull sort/deduplicate?
31. Does hull have a clear collinearity policy?
32. Does hull handle n=0/1/2?
33. Are Long.MIN/MAX coordinates tested?
34. Is segment intersection cross-checked with an independent rational parameter oracle?
35. Are swapping segments and reversing endpoints tested?
36. Are hull cross-checked with Jarvis march and PIP with winding number?
37. Are translation and polygon reversal invariants tested?
38. Are **exact** topological decisions separated from **approximate** metric measurements?

**Summary:** A point is a position, and a vector is a displacement. `dot` serves angles/projections/distances; `cross` serves turn orientation/area. `orient(A,B,C)=cross(B−A,C−A)` is the central predicate for collinearity, point-on-segment, segment intersection, convex hull, and point-in-polygon. With integer coordinates, compute exact signs using **BigInteger** (converting before subtracting) instead of arbitrary EPS; with floating-point coordinates, check constraints, error bounds, degenerate cases, and distinguish infinite lines from closed segments.
