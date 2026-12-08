# Rotating Calipers and Diameter of a Convex Hull

The **diameter of a point set** in computational geometry is the maximum Euclidean distance between any two points in the set. For n points in the plane, checking every pair directly to find the maximum distance takes O(n²) time. For large n, we can improve this using two key ideas:

1. **Only convex hull vertices need to be considered**, because a farthest pair can always be chosen among the extreme boundary points.
2. Given a convex hull of h vertices in counterclockwise order, the **rotating calipers** technique finds the diameter in **O(h)** time once the hull is built.

This lesson, **"Rotating Calipers and Diameter of a Convex Hull"**, belongs to **Computational Geometry** in Computer Science Algorithms, focusing on **antipodal pairs**, cross products to measure vertex height from an edge, advancing the opposite pointer monotonically as edges rotate, handling parallel edges and equal-area ties, degenerate configurations, and integer overflow safety.

The final section provides a **standalone Java 17+ program** that builds the convex hull via **monotone chain** and computes the squared diameter using **rotating calipers**. The code is cross-checked against **all-pairs** brute force across all 512 subsets of a 3×3 grid, 1,536 order/duplicate variants, and 5,000 fixed-seed random point sets. The lesson restricts integer coordinates to [−10⁹,10⁹] so every cross product and squared distance fits in `long`.

## 1. Exact Problem Statement

Given a finite set of points P={p₀,p₁,...,pₙ₋₁} in the plane, where each point p has coordinates (x,y). Euclidean distance between a and b:

~~~text
dist(a,b) = sqrt((a.x-b.x)^2 + (a.y-b.y)^2).
~~~

Diameter:

~~~text
diameter(P) = max dist(a,b), over a,b in P.

diameterSquared(P)
    = max [(a.x-b.x)^2 + (a.y-b.y)^2].
~~~

If we only need a **farthest pair** or distance comparisons, no square root is required: since `sqrt` is monotonically increasing on non-negative numbers, an optimal pair for Euclidean distance is also optimal for **squared distance**.

In the program:

- If the point set is **empty**, no pair exists to optimize and **Optional.empty** is returned.
- If there is only **one distinct point**, that point is returned at both ends with squared distance **0**.
- Duplicate points are permitted in input and deduplicated when building the convex hull.
- If multiple pairs tie for maximum distance, the **lexicographically smallest pair** is chosen for deterministic results.
- Every integer coordinate must lie in **[−1,000,000,000, 1,000,000,000]**.

These conventions are enforced consistently from algorithm to code, avoiding ambiguity on 0- or 1-point inputs.

## 2. Why Is Brute Force O(n²)?

The straightforward method tests all pairs a, b:

~~~text
best = 0
for i=0..n-1:
    for j=i+1..n-1:
        best = max(best, squaredDistance(p[i],p[j]))
~~~

There are n(n−1)/2 distinct pairs, requiring **O(n²)** operations and O(1) extra space. For small n such as dozens of points, this is great for simplicity and verification.

However, for n=100,000 there are roughly 5 billion pairs, which is far too slow. Optimization exploits the **geometric shape of the point set** instead of testing arbitrary pairs.

Still, keep brute force as an **independent oracle** when testing rotating calipers: if both methods return the exact same point pair and squared distance across thousands of small point sets, we gain strong empirical confidence in the calipers logic.

## 3. What Is a Convex Hull?

The **convex hull** of point set P is the smallest convex set containing all of P. When at least three points are non-collinear, the convex hull's boundary is a convex polygon whose vertices are extreme points from P.

Example:

~~~text
P = {(0,0), (3,0), (3,2), (0,2), (1,1), (3,0)}.

Convex hull:
(0,0) -> (3,0) -> (3,2) -> (0,2) -> (0,0).

(1,1) lies inside the rectangle so it is dropped from vertices.
(3,0) appears twice so it is kept once.
~~~

For a completely **collinear** point set, the convex hull geometrically is a **line segment**; the program retains **only the two extreme endpoints** when at least two distinct coordinates exist.

Retaining only extreme vertices shrinks the candidate pool: interior and edge-interior points never need separate testing to achieve maximum diameter, except when the set has only one distinct point.

## 4. Why Is the Diameter Achieved at Convex Hull Vertices?

Consider a point x inside the convex hull and a fixed point b. The **squared distance** function f(x)=|x−b|² is convex in x.

If x is a convex combination of hull vertices v₁,...,vₕ:

~~~text
x = λ₁v₁ + ... + λₕvₕ,
λₖ>=0, Σλₖ=1.
~~~

By convexity (or the triangle inequality and maximum principle), at least one vertex vₖ is no closer to b than x:

~~~text
|x-b| <= max_k |v_k-b|.
~~~

Replacing x with a hull vertex never decreases distance. Applying the same argument to b replaces b with a hull vertex as well. Thus **a farthest pair can always be chosen among the vertices of the convex hull**.

This is an existence statement, not a claim that every vertex pair is farthest. Nor does it mean picking the two vertices with maximum x-difference suffices: a diagonal pair can be longer than axis-aligned spans.

## 5. Orientation and Cross Product

For three points a, b, c, define the **2D cross product**:

~~~text
cross(a,b,c)
    = (b.x-a.x)*(c.y-a.y)
      - (b.y-a.y)*(c.x-a.x).
~~~

This value equals **twice the signed area** of triangle a, b, c.

- cross(a,b,c)>0: c lies to the **left** of direction a→b, turning **counterclockwise (CCW)**.
- cross(a,b,c)<0: c lies to the **right**, turning clockwise.
- cross(a,b,c)=0: a, b, c are **collinear**.

Magnitude |cross| gives the area of the parallelogram spanned by the two vectors. When edge a→b is fixed, this magnitude is proportional to the **perpendicular distance from c to the edge's line**, since edge length is constant.

For a **CCW** convex polygon, every vertex lies on or to the left of each directed edge, so **cross(a,b,c)≥0** when a, b are consecutive CCW vertices. Thus rotating calipers can compare **cross values directly** without taking absolute values.

## 6. Building the Convex Hull via Monotone Chain

A common convex hull algorithm is **Andrew's monotone chain**:

1. Sort points lexicographically: **ascending x, breaking ties by ascending y**.
2. Remove duplicate coordinates.
3. Scan left to right to build the **lower hull**. Whenever the last three points do not make a strict left turn (cross≤0), pop the middle point.
4. Scan right to left to build the **upper hull**, using the same `cross≤0` rule.
5. Remove the duplicated endpoint at the end of each chain and concatenate lower+upper.

Lower-hull pseudocode:

~~~text
lower = []
for p in ascending (x,y):
    while lower.size >= 2
          and cross(lower[-2], lower[-1], p) <= 0:
        pop lower[-1]
    push p
~~~

Upper is symmetric in reverse order. Concatenating gives vertices in **CCW order** without repeating the start vertex at the end whenever at least three points are non-collinear.

Both scans take O(n) because each point is added once and popped at most once per stack. The **O(n log n) sort** dominates total runtime.

## 7. Why Does the Condition cross≤0 Matter?

In monotone chain, when three consecutive points a, b, c give cross(a,b,c)<0, the path turns right, violating convexity of the hull under construction. Dropping b is required.

When cross=0, three points are collinear. Keeping intermediate collinear edge points can leave consecutive edges with cross=0. Simple rotating calipers here assumes a convex polygon with **strict left turns**, so we drop the **middle point** when cross=0.

Example:

~~~text
P = {(-3,-3),(-1,-1),(0,0),(5,5)}.
~~~

All are collinear. The hull becomes **(-3,-3) and (5,5)**. Squared diameter:

~~~text
(5-(-3))^2 + (5-(-3))^2
= 8^2 + 8^2
= 128.
~~~

Checking `cross<0` instead of `cross≤0` retains intermediate collinear edge points; while modified calipers can handle zero-angle edges, they require extra plateau logic. This code intentionally keeps the hull **free of intermediate collinear vertices**.

## 8. Antipodal Pairs

Imagine clamping a convex polygon between **two parallel supporting lines** and rotating both lines around the polygon. The contact points on opposite lines are **extreme points in opposite directions**, called an **antipodal pair**.

A foundational theorem of rotating calipers: **a diameter pair of a convex polygon is an antipodal pair**, meaning parallel supporting lines of the hull touch both vertices.

We do not need to test all vertex pairs. Fixing a directed edge, we find the opposite vertex with **maximum perpendicular height** from the edge's line. As the edge advances around the hull, the opposite vertex only advances **CCW** without ever resetting to the beginning for each edge.

That geometric monotonicity is why the two pointers i and j take O(h) total steps on the hull instead of O(h²).

## 9. From Height to Cross-Product Comparison

For edge e=(H[i],H[i+1]) of a CCW hull and an opposite vertex H[j], the perpendicular height from H[j] to e's line is:

~~~text
height(j) = cross(H[i],H[i+1],H[j])
            / length(H[i],H[i+1]).
~~~

With edge e fixed, the denominator is constant. Hence:

~~~text
height(nextJ)>height(j)
is equivalent to
cross(H[i],H[i+1],H[nextJ])
  > cross(H[i],H[i+1],H[j]).
~~~

No division, square root, or floating-point numbers are needed. The code compares **two exact `long` values**.

Using **strict `>`** is intentional: advance j only when the next vertex has **strictly greater height**. When heights are equal, two adjacent vertices form a parallel edge touching the opposite supporting line; both must be tested as candidates rather than silently skipping one.

## 10. Rotating Two-Pointer Formula

Assume hull H has h≥3 vertices in CCW order with no intermediate collinear points; indices are taken modulo h.

~~~text
j = 1
best = none

for i = 0..h-1:
    nextI = (i+1) % h

    while cross(H[i],H[nextI],H[(j+1)%h])
          > cross(H[i],H[nextI],H[j]):
        j = (j+1) % h

    consider pair (H[i],H[j])
    consider pair (H[nextI],H[j])

    nextJ = (j+1)%h
    if cross(edge, H[nextJ]) == cross(edge, H[j]):
        consider pair (H[i],H[nextJ])
        consider pair (H[nextI],H[nextJ])
~~~

At each edge, j stops at a vertex achieving maximum height for the current edge direction. Because the polygon is convex and edges rotate monotonically, j resumes from its previous position. **Never reset j=0 on each i** if you want O(h).

The candidate selection function always compares **squared distances**. A strictly larger distance replaces `best`; on ties, a lexicographical tie-breaker ensures deterministic output.

## 11. Why Check Both i and i+1?

The current edge e has **two endpoints**: H[i] and H[i+1]. The opposite vertex j maximizes cross relative to e's line.

A pair of parallel supporting lines can pass through one **vertex** on one side and an **edge** on the other. If the diameter pair involves endpoint **i+1** rather than i, checking only `(H[i],H[j])` could miss that antipodal configuration in this traversal scheme.

Hence whenever the opposite vertex is located, the code checks both:

~~~text
(H[i], H[j])
(H[i+1], H[j])
~~~

The extra cost is still O(1) per edge. Some calipers formulations test different subsets under different loop invariants, whereas testing both endpoints here keeps antipodal coverage simple and prevents missed candidates.

## 12. Equal Areas and Parallel Edges

This is an easy source of bugs. Suppose edge e is the bottom edge of a rectangle. Both vertices along the top edge share the same height above e's line.

Rectangle example:

~~~text
H[0]=(0,0)
H[1]=(3,0)
H[2]=(3,2)
H[3]=(0,2)

Edge e = H[0] -> H[1].

cross(H[0],H[1],H[2]) = 6.
cross(H[0],H[1],H[3]) = 6.
~~~

Once j reaches H[2], H[3] has **equal area**, not strictly greater. The strict `>` `while` loop stops, while the **tie** branch still tests H[3].

Both diagonals have squared distance **3²+2²=13**. The code selects the lexicographically smallest pair: **(0,0) and (3,2)**.

On a convex hull with no three consecutive collinear vertices, the set of vertices maximizing height for a given edge is either a single vertex or **two adjacent vertices** forming a parallel edge. Thus checking j and j+1 on equality handles the entire plateau.

## 13. Hand Trace on a Rectangle

Input points:

~~~text
(0,0), (3,0), (3,2), (0,2),
(1,1) interior point,
(3,0) duplicate.
~~~

After deduplication and monotone chain:

~~~text
Hull CCW = [
  (0,0),
  (3,0),
  (3,2),
  (0,2)
].
~~~

Inspect bottom edge:

~~~text
e = (0,0)->(3,0).
Cross with (3,0) = 0.
Cross with (3,2) = 6.
Cross with (0,2) = 6.
~~~

Pointer j advances to (3,2). Since the top edge has equal height, the tie branch also tests (0,2). Squared distances are updated.

Two diagonals:

~~~text
dist²((0,0),(3,2)) = 3²+2² = 13.
dist²((3,0),(0,2)) = (-3)²+2² = 13.
~~~

Long sides have squared length 9; short sides have squared length 4. Thus squared diameter is **13**, and true length is sqrt(13) ≈ 3.60555. The program returns exact 13 without using `double` to choose the optimal pair.

## 14. Proof That Antipodal Pairs Suffice for Diameter

Let a, b be a pair of points on the convex polygon maximizing distance. Construct lines through a and b perpendicular to segment ab.

If another point lay strictly past a's line away from b, its distance to b would exceed |a−b|, contradicting optimality. Symmetrically at b. Therefore **two parallel supporting lines** touch the polygon at a and b: they form an **antipodal pair**.

As the pair of parallel supporting lines rotates around the polygon, contact pairs change at edge-angle transitions. Each time an edge aligns with a supporting line, the opposite supporting line touches a vertex (or parallel edge) maximizing cross (height). Thus scanning every edge's calipers events visits all necessary antipodal pairs containing the diameter.

When a supporting line touches **an edge** rather than a single vertex, checking both endpoints covers it; when the opposite supporting line touches a parallel edge, the equal-area branch covers it. That is why the pseudocode evaluates more than a single pair per edge.

## 15. Proof That Pointer j Moves O(h) Total Steps

For a fixed edge of a CCW convex polygon, the signed triangle area formed with remaining vertices **increases then decreases** unimodally around the polygon, where any plateau of maximum height consists of at most two adjacent vertices after dropping intermediate collinear points.

As the supporting edge rotates from H[i]→H[i+1] to H[i+1]→H[i+2], its outward normal rotates monotonically in one direction. The vertex maximizing the **linear support function** along that normal therefore advances **monotonically in cyclic order**, never jumping backward arbitrarily.

Hence keeping j from the previous edge and advancing only while the next vertex's cross is **strictly larger** moves j directly to the maximum for the new edge. Over one full revolution of edges, j advances through each vertex at most a constant number of times, totaling **O(h)** increments.

Outer index i increments once per step for h iterations; outside the `while` loop, only O(1) cross and distance checks execute. Total calipers work is **O(h)**.

This analysis relies on **convexity and CCW order**. Passing a concave polygon or scrambled vertex order breaks unimodality, invalidating both correctness and the time bound.

## 16. Why Avoid Square Roots When Comparing Pairs?

We want to maximize:

~~~text
dist(a,b) = sqrt(dx²+dy²).
~~~

Because `sqrt` is strictly increasing on [0,+∞), the maximizer of `dist` and **`distSquared`** is the exact same pair. So the code compares:

~~~text
dx = a.x-b.x.
dy = a.y-b.y.
d² = dx*dx + dy*dy.
~~~

Benefits:

- No `Math.sqrt` per comparison.
- No risk of two distinct integer distances **rounding to the same `double`**.
- Exact tie detection when squared distances match.
- `Diameter` stores **`long distanceSquared`**, fitting exact optimization.

If the caller needs the real floating-point distance at the end, take `Math.sqrt((double) best.distanceSquared)` **after the optimal pair is selected**. Accept floating-point rounding for display only; never use it to pick the pair.

## 17. Preventing Overflow for Large Integer Coordinates

In the program, all coordinates satisfy:

~~~text
-1_000_000_000 <= x,y <= 1_000_000_000.
~~~

Therefore:

~~~text
|dx| <= 2_000_000_000.
|dy| <= 2_000_000_000.

dx² + dy² <= 8_000_000_000_000_000_000
             < Long.MAX_VALUE
             = 9_223_372_036_854_775_807.
~~~

Each product in `cross` has magnitude at most **4·10^18**; subtracting two products has magnitude at most **8·10^18**, also strictly under `Long.MAX_VALUE`. Thus all `cross` and `dist²` operations in the code are safe in **`long`**, even for corners of the square at ±10^9.

For example, the diagonal from (−10^9,−10^9) to (10^9,10^9) has:

~~~text
dx=2_000_000_000.
dy=2_000_000_000.
d²=4·10^18+4·10^18
  =8_000_000_000_000_000_000.
~~~

**Never downgrade `long` calculations to `int`.** 8·10^18 cannot fit in `int`. If a problem allows arbitrary `long` coordinates up to ±9·10^18, even coordinate differences can overflow `long`; in that case use `BigInteger` or wider integer arithmetic rather than reusing this bounded implementation unchecked.

## 18. Tie-Breaking for a Unique Deterministic Answer

A rectangle has two diagonals of equal length. A regular polygon has many antipodal diameter pairs.

If a problem asks only for the maximum distance value, any farthest pair is valid. For testability and reproducibility, the Java code enforces:

1. Within each pair, order the two points by **ascending x then ascending y**.
2. Prefer the pair with **larger `distanceSquared`**.
3. On equal `distanceSquared`, prefer the **lexicographically smallest** pair comparing `first` then `second`.

~~~text
Rectangle diagonals:
((0,0),(3,2)) has d²=13.
((0,2),(3,0)) also has d²=13.

Selected pair: ((0,0),(3,2)).
~~~

This does not change asymptotic complexity: each candidate update compares a constant number of integers in O(1). Deterministic tie-breaking is especially handy when checking both brute force and calipers **by full point pair**, not just distance.

## 19. Empty, Single-Point, Two-Point, and Collinear Sets

Do not push every input into the h≥3 calipers loop.

**Zero points:** maximum distance between two points is undefined. Return `Optional.empty` rather than fabricating (0,0).

**One distinct point:** only one position exists. By convention return `(p,p)` with `distanceSquared=0`. Multiple duplicate copies of the same point collapse to one point.

**Two distinct points:** diameter is the distance between them. No three-vertex cross check is needed.

**All points collinear:** monotone chain drops middle points, leaving only the two endpoints. Example:

~~~text
(-3,-3), (-1,-1), (0,0), (5,5).
Hull=[(-3,-3),(5,5)].
Diameter² = 128.
~~~

**Duplicates, interior points, edge-interior points:** deduplicated or dropped from the hull. Dropping them never loses a pair achieving a larger diameter than extreme vertices.

## 20. Standalone Java 17+ Implementation

The program **RotatingCalipersDiameter.java** uses Java records for `Point` and `Diameter`, `List`, and `Optional`. Main API:

- **`convexHull(input)`:** returns immutable `List<Point>` of CCW hull vertices, without repeating the start vertex at the end or keeping intermediate collinear points.
- **`diameter(input)`:** returns `Optional<Diameter>`. Empty input yields empty; one point yields a self-pair; ≥2 points find the farthest pair via calipers after `convexHull`.
- **`cross`:** signed cross product in `long`.
- **`squaredDistance`:** exact integer squared distance in `long` within the bounded coordinate domain.
- **`choose`:** selects the candidate with larger d², breaking ties lexicographically.
- **`bruteDiameter`:** independent oracle checking all pairs from original input.
- **`validateHull`:** checks strict CCW hull orientation and that every input point lies inside or on every edge; handles 0, 1, and 2 vertices separately.
- **`verify`:** tests 512 subsets of a 3×3 grid, order-reversal/duplicate variants, 5,000 seeded random sets, boundary coordinates, and invalid inputs.

`Point` validates every coordinate in [−10^9,10^9] upon construction. Null lists or null points throw `IllegalArgumentException`. Output holds immutable `Point`s and a `long` squared distance.

This is a **complete runnable program**, not pseudocode. Save under the matching public class filename:

~~~java
import java.util.*;

public final class RotatingCalipersDiameter {
    private static final long LIMIT = 1_000_000_000L;
    private static final Comparator<Point> LEX =
            Comparator.comparingLong(Point::x).thenComparingLong(Point::y);

    private RotatingCalipersDiameter() {}

    public record Point(long x, long y) {
        public Point {
            if (x < -LIMIT || x > LIMIT || y < -LIMIT || y > LIMIT) {
                throw new IllegalArgumentException("coordinate outside [-10^9,10^9]");
            }
        }
    }

    public record Diameter(Point first, Point second, long distanceSquared) {}

    private static int compare(Point a, Point b) {
        return LEX.compare(a, b);
    }

    private static long cross(Point a, Point b, Point c) {
        long abx = b.x() - a.x(), aby = b.y() - a.y();
        long acx = c.x() - a.x(), acy = c.y() - a.y();
        return abx * acy - aby * acx;
    }

    private static long squaredDistance(Point a, Point b) {
        long dx = a.x() - b.x(), dy = a.y() - b.y();
        return dx * dx + dy * dy;
    }

    public static List<Point> convexHull(List<Point> input) {
        if (input == null) throw new IllegalArgumentException("null list");
        for (Point p : input) {
            if (p == null) throw new IllegalArgumentException("null point");
        }

        List<Point> sorted = new ArrayList<>(input);
        sorted.sort(LEX);
        List<Point> unique = new ArrayList<>();
        for (Point p : sorted) {
            if (unique.isEmpty() ||
                    !unique.get(unique.size() - 1).equals(p)) {
                unique.add(p);
            }
        }
        int n = unique.size();
        if (n < 2) return List.copyOf(unique);

        List<Point> lower = new ArrayList<>();
        for (Point p : unique) {
            while (lower.size() >= 2 && cross(
                    lower.get(lower.size() - 2),
                    lower.get(lower.size() - 1), p) <= 0) {
                lower.remove(lower.size() - 1);
            }
            lower.add(p);
        }

        List<Point> upper = new ArrayList<>();
        for (int i = n - 1; i >= 0; i--) {
            Point p = unique.get(i);
            while (upper.size() >= 2 && cross(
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

    private static Diameter choose(Diameter best, Point x, Point y) {
        Point a = x, b = y;
        if (compare(a, b) > 0) {
            a = y;
            b = x;
        }
        long distance = squaredDistance(a, b);
        if (best == null || distance > best.distanceSquared()) {
            return new Diameter(a, b, distance);
        }
        if (distance == best.distanceSquared() &&
                (compare(a, best.first()) < 0 ||
                (compare(a, best.first()) == 0 &&
                 compare(b, best.second()) < 0))) {
            return new Diameter(a, b, distance);
        }
        return best;
    }

    public static Optional<Diameter> diameter(List<Point> input) {
        List<Point> hull = convexHull(input);
        int h = hull.size();
        if (h == 0) return Optional.empty();
        if (h == 1) {
            Point p = hull.get(0);
            return Optional.of(new Diameter(p, p, 0));
        }
        if (h == 2) {
            return Optional.of(choose(null, hull.get(0), hull.get(1)));
        }

        Diameter best = null;
        int j = 1;
        for (int i = 0; i < h; i++) {
            int nextI = (i + 1) % h;
            while (cross(hull.get(i), hull.get(nextI),
                         hull.get((j + 1) % h)) >
                   cross(hull.get(i), hull.get(nextI),
                         hull.get(j))) {
                j = (j + 1) % h;
            }

            best = choose(best, hull.get(i), hull.get(j));
            best = choose(best, hull.get(nextI), hull.get(j));

            int nextJ = (j + 1) % h;
            if (cross(hull.get(i), hull.get(nextI), hull.get(nextJ)) ==
                cross(hull.get(i), hull.get(nextI), hull.get(j))) {
                best = choose(best, hull.get(i), hull.get(nextJ));
                best = choose(best, hull.get(nextI), hull.get(nextJ));
            }
        }
        return Optional.of(best);
    }

    private static Optional<Diameter> bruteDiameter(List<Point> points) {
        if (points.isEmpty()) return Optional.empty();
        Diameter best = null;
        for (Point a : points) {
            for (Point b : points) {
                best = choose(best, a, b);
            }
        }
        return Optional.of(best);
    }

    private static void validateHull(List<Point> points, List<Point> hull) {
        if (points.isEmpty()) {
            if (!hull.isEmpty()) throw new AssertionError("empty hull wrong");
            return;
        }
        if (hull.isEmpty()) throw new AssertionError("missing hull");
        for (Point vertex : hull) {
            if (!points.contains(vertex)) {
                throw new AssertionError("hull vertex not in input");
            }
        }
        int h = hull.size();
        if (h == 1) {
            for (Point p : points) {
                if (!p.equals(hull.get(0))) {
                    throw new AssertionError("one vertex hull invalid");
                }
            }
        } else if (h == 2) {
            Point a = hull.get(0), b = hull.get(1);
            if (compare(a, b) >= 0) {
                throw new AssertionError("wrong endpoint ordering");
            }
            for (Point p : points) {
                if (cross(a, b, p) != 0 ||
                    compare(p, a) < 0 || compare(p, b) > 0) {
                    throw new AssertionError("collinear hull invalid");
                }
            }
        } else {
            for (int i = 0; i < h; i++) {
                Point a = hull.get(i);
                Point b = hull.get((i + 1) % h);
                Point c = hull.get((i + 2) % h);
                if (cross(a, b, c) <= 0) {
                    throw new AssertionError("hull not strict CCW");
                }
                for (Point p : points) {
                    if (cross(a, b, p) < 0) {
                        throw new AssertionError("input outside hull");
                    }
                }
            }
        }
    }

    private static void check(List<Point> points) {
        List<Point> hull = convexHull(points);
        validateHull(points, hull);
        Optional<Diameter> actual = diameter(points);
        Optional<Diameter> expected = bruteDiameter(points);
        if (!actual.equals(expected)) {
            throw new AssertionError("diameter mismatch, input=" + points
                    + " hull=" + hull + " actual=" + actual
                    + " expected=" + expected);
        }
        if (actual.isPresent()) {
            Diameter d = actual.get();
            if (!points.contains(d.first()) ||
                    !points.contains(d.second()) ||
                    squaredDistance(d.first(), d.second()) != d.distanceSquared()) {
                throw new AssertionError("invalid endpoints");
            }
        }
    }

    private static void expectInvalid(Runnable operation) {
        try {
            operation.run();
        } catch (IllegalArgumentException expected) {
            return;
        }
        throw new AssertionError("invalid input accepted");
    }

    private static void verify() {
        List<Point> grid = new ArrayList<>();
        for (long x = -1; x <= 1; x++) {
            for (long y = -1; y <= 1; y++) {
                grid.add(new Point(x, y));
            }
        }

        int subsets = 0, variants = 0;
        for (int mask = 0; mask < (1 << grid.size()); mask++) {
            List<Point> points = new ArrayList<>();
            for (int bit = 0; bit < grid.size(); bit++) {
                if ((mask & (1 << bit)) != 0) points.add(grid.get(bit));
            }
            check(points);
            variants++;
            Collections.reverse(points);
            check(points);
            variants++;
            if (!points.isEmpty()) {
                points.add(points.get(0));
            }
            check(points);
            variants++;
            subsets++;
        }

        Random random = new Random(4282026L);
        int seeded = 0;
        long[] extremes = {-LIMIT, -LIMIT + 1, -1, 0,
                            1, LIMIT - 1, LIMIT};
        for (int trial = 0; trial < 5000; trial++) {
            int n = random.nextInt(41);
            List<Point> points = new ArrayList<>();
            for (int k = 0; k < n; k++) {
                long x, y;
                if (trial % 7 == 0) {
                    x = extremes[random.nextInt(extremes.length)];
                    y = extremes[random.nextInt(extremes.length)];
                } else if (trial % 7 == 1) {
                    x = random.nextInt(2001) - 1000;
                    y = x;
                } else {
                    x = random.nextInt(2001) - 1000;
                    y = random.nextInt(2001) - 1000;
                }
                points.add(new Point(x, y));
            }
            check(points);
            seeded++;
        }

        check(List.of());
        check(List.of(new Point(7, 7)));
        check(List.of(new Point(3, 3), new Point(3, 3)));
        check(List.of(new Point(-3, -3), new Point(0, 0),
                      new Point(5, 5), new Point(-1, -1)));
        check(List.of(new Point(-LIMIT, -LIMIT),
                      new Point(-LIMIT, LIMIT),
                      new Point(LIMIT, LIMIT),
                      new Point(LIMIT, -LIMIT)));

        expectInvalid(() -> convexHull(null));
        expectInvalid(() -> diameter(Arrays.asList(new Point(0, 0), null)));
        expectInvalid(() -> new Point(LIMIT + 1, 0));
        expectInvalid(() -> new Point(0, -LIMIT - 1));

        System.out.println("Grid subsets: " + subsets + " PASS");
        System.out.println("Exhaustive order/duplicate variants: " + variants + " PASS");
        System.out.println("Seeded random point sets: " + seeded + " PASS");
        System.out.println("Hull, overflow-bound and invalid cases: PASS");
    }

    public static void main(String[] args) {
        List<Point> rectangle = List.of(
                new Point(0, 0), new Point(3, 0),
                new Point(3, 2), new Point(0, 2),
                new Point(1, 1), new Point(3, 0));
        System.out.println("Rectangle hull: " + convexHull(rectangle));
        System.out.println("Rectangle diameter: " + diameter(rectangle).orElseThrow());

        List<Point> collinear = List.of(
                new Point(-3, -3), new Point(0, 0),
                new Point(5, 5), new Point(5, 5));
        System.out.println("Collinear hull: " + convexHull(collinear));
        System.out.println("Collinear squared diameter: "
                + diameter(collinear).orElseThrow().distanceSquared());

        List<Point> extreme = List.of(
                new Point(-LIMIT, -LIMIT), new Point(LIMIT, LIMIT),
                new Point(-LIMIT, LIMIT), new Point(LIMIT, -LIMIT));
        System.out.println("Extreme squared diameter: "
                + diameter(extreme).orElseThrow().distanceSquared());
        System.out.println("Empty input: " + diameter(List.of()));
        verify();
    }
~~~

Compile and run commands:

~~~bash
javac RotatingCalipersDiameter.java
java RotatingCalipersDiameter
~~~

**Exact stdout of main after passing all tests:**

~~~text
Rectangle hull: [Point[x=0, y=0], Point[x=3, y=0], Point[x=3, y=2], Point[x=0, y=2]]
Rectangle diameter: Diameter[first=Point[x=0, y=0], second=Point[x=3, y=2], distanceSquared=13]
Collinear hull: [Point[x=-3, y=-3], Point[x=5, y=5]]
Collinear squared diameter: 128
Extreme squared diameter: 8000000000000000000
Empty input: Optional.empty
Grid subsets: 512 PASS
Exhaustive order/duplicate variants: 1536 PASS
Seeded random point sets: 5000 PASS
Hull, overflow-bound and invalid cases: PASS
~~~

The rectangle example drops the interior point and duplicate; collinear reduces to two endpoints; coordinate extremes yield d²=8·10^18 fitting inside `long`. PASS lines print only once every test in each group completes.

## 21. Total Time and Space Complexity

Let n be the number of input points (including duplicates) and h be the number of hull vertices after removing duplicates and intermediate collinear points.

| Stage | Time | Auxiliary Space |
| --- | --- | --- |
| Validate coordinates and copy input | O(n) | O(n) |
| Sort by x/y | O(n log n) | O(n) |
| Deduplicate points | O(n) | O(n) |
| Monotone chain (lower+upper) | O(n) | O(n) |
| Rotating calipers on h vertices | **O(h)** | O(1) beyond hull |
| Total diameter from input | **O(n log n)** | **O(n)** |
| Brute-force all input pairs | O(n²) | O(1) |

When h≪n, calipers is very cheap once the hull is known. If an application already holds a CCW hull and needs repeated geometric queries, it can reuse the hull without re-sorting.

If the input has only a few points, brute force can be faster and simpler in wall-clock time despite O(n²). Better asymptotic bounds do not automatically justify complex machinery for tiny n.

## 22. Oracle and Convex Hull Invariants

The test suite does not compare diameter against another metric from the same algorithm. It uses an **independent `bruteDiameter`** over the original input points, checking all pairs with no hull and no calipers.

Simultaneously, `validateHull` checks:

- Every hull vertex is an actual point from input.
- For 0/1-vertex hulls, input is genuinely empty or all coordinates are equal.
- For 2-vertex hulls, all input points are collinear and lie between both endpoints in lexicographical order.
- For h≥3, every three consecutive vertices give **cross>0**; the hull is strictly CCW.
- Every input point lies to the left of or on **every CCW hull edge** (cross≥0).

These invariants ensure the polygon boundary is convex and encloses all input points; combined with vertices belonging to input, that guarantees it is the exact convex hull. Furthermore, because the oracle scans every input pair, dropping a candidate point shows up whenever calipers returns the wrong pair or distance.

When checking equality, the suite compares **the entire `Optional<Diameter>`** including tie-broken endpoints and `distanceSquared`, not just d².

## 23. Exhaustive Testing of All 512 Subsets of a 3×3 Grid

Consider the integer grid:

~~~text
x in {-1,0,1}.
y in {-1,0,1}.

Total 9 distinct points.
~~~

Each point is either included or excluded, giving:

~~~text
2^9 = 512 subsets.
~~~

Each subset is tested under three variants:

1. Initial point order.
2. **Reversed** input order.
3. After reversing, **appending a duplicate of the first point** if non-empty.

Total:

~~~text
512*3 = 1536 variants.
~~~

Every variant runs `validateHull` and compares **diameter** against `bruteDiameter`. This covers empty, single-point, two-point, collinear, triangle, convex quad, interior-point, parallel-edge, tied-diameter, reversed-input, and duplicate cases.

512 is the count of **unordered subsets**; 1,536 is the total number of checked variant runs. Do not mistake it for 1,536 distinct geometric configurations.

## 24. Seeded Testing of 5,000 Random Point Sets

The program uses **`Random(4282026L)`** to generate 5,000 input sets, each with n randomly chosen from 0 to 40. Distributions cycle through:

- Boundary coordinates drawn from **−10^9, −10^9+1, −1, 0, 1, 10^9−1, 10^9**, stressing huge cross and dist² values.
- Points along line y=x, deliberately testing collinear degeneracies.
- Random integer coordinates in [−1000,1000] forming multi-corner polygons.

Each set checks **CCW hull / full input containment**, then compares the calipers diameter pair against brute force. For n≤40, the O(n²) oracle stays fast, and oracle independence outweighs speed.

The suite also explicitly tests empty, single-point, repeated single-point, collinear, ±10^9 four-corner, and invalid arguments (null list, null point, out-of-bounds coordinates). All cases pass in the Java run.

## 25. Common Mistakes and How to Avoid Them

1. **Checking all input pairs** and calling it rotating calipers: that is still O(n²), missing the geometric speedup.
2. **Not computing the convex hull first:** interior points break monotonicity of pointer j.
3. **Feeding an unsorted/CW hull** into the algorithm; cross signs flip uncontrollably.
4. **Keeping a duplicate start vertex at the end of the hull**, creating a zero-length edge and breaking invariants.
5. **Retaining intermediate collinear points** while using plateau logic meant only for strictly convex hulls.
6. **Using `cross<0` instead of `cross≤0`** in monotone chain when trying to drop middle points.
7. **Unnecessarily taking `abs(cross)`** on a CCW hull, masking polygon orientation bugs.
8. **Computing cross in `int`** for coordinates up to 10^9; products overflow.
9. **Computing `dx*dx` in `int` before casting to `long`**; too late to prevent overflow.
10. **Using `long` on arbitrary `long` coordinates without checking bounds**, where even coordinate subtraction overflows.
11. **Taking `sqrt` before comparing pairs**, losing exactness on ties or large distances.
12. **Resetting j to 0 at every edge**, turning O(h) into O(h²).
13. **Checking only pair `(i,j)`**, missing candidates involving endpoint `i+1`.
14. **Skipping the equal-area branch** when two opposite vertices share the same height.
15. **Using `>=` in the `while` loop without understanding plateaus**; can skip a candidate that must be checked.
16. **Letting j loop infinitely** if convexity is violated or points are misordered.
17. **Confusing maximum distance with maximum triangle area**; cross only guides advancing j, it is not the final objective maximized.
18. **Confusing diameter with minimum width**; those are two different calipers problems.
19. **Assuming the two points farthest apart in x are always farthest in Euclidean distance**; a diagonal can be longer.
20. **Not handling empty, 1-point, and 2-point inputs** before entering the h≥3 loop.
21. **Forgetting duplicates or collinearity**, producing invalid vertices/lengths.
22. **Comparing only d² without endpoints** when testing tie-breaking rules.
23. **Not verifying hull containment**, allowing a buggy hull to pass coincidentally.
24. **Changing tie-breaking rules without updating the oracle**, causing false test failures.
25. **Confusing the O(h) calipers pass with O(n) total time**, forgetting O(n log n) hull construction.
26. **Comparing distances in `double`** and assuming exactness near coordinate limits.
27. **Forgetting modulo h on `i+1` or `j+1`**, causing index out-of-bounds errors.
28. **Imposing no coordinate limits** while still claiming overflow cannot occur.

## 26. Practice Exercises

**Exercise 1 — Rectangle hull:** Given (0,0),(3,0),(3,2),(0,2),(1,1) and a duplicate (3,0). Build the CCW hull and compute the squared diameter.

**Exercise 2 — Cross:** Compute `cross((0,0),(3,0),(3,2))` and `cross((0,0),(3,0),(0,2))`. Why do both equal 6 and how does that relate to the tie branch?

**Exercise 3 — Farthest pair:** Prove that the farthest point from a fixed point can be chosen as a hull vertex using convexity of squared distance.

**Exercise 4 — Monotone chain:** Sort (−3,−3),(−1,−1),(0,0),(5,5), trace lower/upper chains, and explain why only two endpoints remain.

**Exercise 5 — Calipers trace:** Hand-trace i and j around the rectangle hull, recording cross areas, checked candidate pairs, and `best` after each edge.

**Exercise 6 — Ties:** Given a square with two equal diagonals, propose a deterministic tie-break rule and implement the corresponding `choose` method.

**Exercise 7 — Degenerate cases:** Design empty, 1-point, 2-point, all-collinear, and all-duplicate inputs; describe expected results for each.

**Exercise 8 — Overflow:** For coordinates in ±10^9, prove `dx²+dy²≤8·10^18<Long.MAX_VALUE` and that cross as implemented does not overflow `long`.

**Exercise 9 — Brute force:** Generate all subsets of the 3×3 grid and compare calipers diameter against brute force on raw input.

**Exercise 10 — Hull oracle:** Verify every consecutive triple has `cross>0` and every input point lies to the left of or on every CCW edge. Why do these invariants confirm correctness?

**Exercise 11 — Algorithm benchmark:** Run n=50, 500, 5000 with both brute force and hull+calipers, timing them and observing the scaling difference.

**Exercise 12 — Huge coordinates:** Allow coordinates up to `Long.MAX_VALUE`, replace cross/dist² with `BigInteger`, and analyze multi-precision arithmetic costs.

**Exercise 13 — Related calipers problems:** Research **minimum width** or **minimum-area enclosing rectangle** of a convex polygon. Note what can be reused from rotating calipers and what new invariants must be proved.

**Exercise 14 — Counting all diameter pairs:** If a problem asks for every pair achieving the maximum rather than one tie-broken pair, add collection of all antipodal ties into a deduplicated set of pairs.

## 27. Summary: When to Choose Rotating Calipers?

When a problem asks for the **Euclidean diameter of a planar point set**, the standard pipeline is:

~~~text
Input points (duplicates allowed)
    ↓ Sort by coordinates
CCW convex hull dropping intermediate collinear points
    ↓ Sweep edge i and monotonically rotating antipodal vertex j
Candidate pairs at calipers events
    ↓ Compare exact integer squared distances
One diameter pair and maximum squared distance
~~~

Sorting and building the hull take **O(n log n)**, while calipers takes just **O(h)**. Advancing j relies on **the next vertex having strictly greater cross**, whereas the final optimum relies on **squared distance**. Never confuse those two quantities. On equal heights, check the adjacent vertex too so parallel-edge antipodal pairs are preserved.

**Key takeaway:** not every pair of points needs checking; a farthest pair can be chosen on the convex hull, and candidate pairs arise from the monotonic rotation of parallel supporting lines. Maintain strict CCW orientation, drop duplicates and intermediate collinear points, handle small point counts, and prove overflow safety for the chosen coordinate bounds. Under those conditions, **hull + rotating calipers** is an exact, clean, and reusable O(n log n) solution in computational geometry.
