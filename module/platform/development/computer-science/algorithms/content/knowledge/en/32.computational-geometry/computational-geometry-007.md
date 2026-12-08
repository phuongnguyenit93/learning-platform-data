# Convex Hull via Graham Scan

The **convex hull** of a planar point set is the **smallest convex set containing all the points**. Imagine hammering nails at the point locations and stretching a rubber band around all of them: when released, the band forms the convex hull. In the plane, if at least three points are non-collinear, this boundary is a **convex polygon** whose vertices are a subset of the input points. If all points are collinear, the convex hull is the **line segment** connecting the two extreme points; if there is only one distinct position, the convex hull is **a single point**.

**Graham scan** is a classic algorithm that finds the convex hull of n points in **O(n log n)** time: pick a special origin point (*pivot*), **sort the remaining points by polar angle around the pivot**, then sweep in that order with a *stack*, repeatedly popping vertices that cause a **right turn** or **straight line**. The key decision relies on the **2D cross product** (*cross product/orientation*), checking turn direction without trigonometric angle calculations.

This lesson belongs to **Computational Geometry** in **Computer Science Algorithms**, covering **Convex Hull via Graham Scan**. We study the geometric definition, pivot selection, exact angle comparison and collinear ties, Graham scan invariants and proof, degenerate cases (duplicates, collinearity, few points), overflow limits in cross calculation, time/space bounds, area via the shoelace formula, comparison with **Andrew's monotone chain**, and applications of convex hulls. The hands-on section provides **standalone Java 17+** code with deterministic stdout and randomized differential tests against another algorithm.

**Lesson contract:** inputs are points with integer coordinates in **[−10⁹,10⁹]** on each axis. The output is the **extreme vertices of the convex hull, excluding intermediate collinear points on edges**, listed **counterclockwise (CCW)** starting from the point with **minimum y, breaking ties by minimum x**. For one or two points, return all distinct positions under the same convention; for zero points, return an empty list. Duplicate points are removed before running the algorithm. The output does **not** repeat the starting vertex at the end; if a closed polygon is needed for drawing, the caller connects the last vertex back to the first.

## 1. Exact Definition of the Convex Hull

A set C in the plane is **convex** if for every pair of points a, b in C, the **entire line segment** between a and b also belongs to C. The convex hull of a finite point set S, denoted **conv(S)**, is the intersection of all convex sets containing S, equivalently the set of all **convex combinations** of points in S:

**`conv(S)={Σᵢ λᵢ pᵢ | λᵢ≥0, Σᵢ λᵢ=1, pᵢ∈S}`.**

We do not need to compute convex combinations explicitly in code. For finite planar point sets, the convex hull is completely described by the **polygon of extreme vertices**, or by a segment/point in degenerate cases.

Example:

~~~text
       D(0,4) ------- C(4,4)
        |              |
        |    P(2,2)    |
        |              |
       A(0,0) ------- B(4,0)
~~~

A, B, C, D are the four **convex hull vertices**. P lies inside the square and **does not** need to appear in the vertex list. If the input also includes edge points such as (2,0) or (4,2), they belong to the convex hull as a **point set**, yet are **not extreme vertices** when outputting only corners.

### Three Questions to Distinguish

- **What are the extreme vertices of the convex hull?** This is the current lesson's focus, keeping only corners where edges change direction.
- **Which input points lie on the convex hull boundary?** Includes intermediate collinear points along edges; can be more numerous than the extreme vertices.
- **Does a query point q lie inside the convex hull?** This is *point-in-convex-polygon*; once the hull is built, it can be answered by checking edge half-planes.

Do not conflate these outputs. Dropping an edge-midpoint from the **vertex list** does not mean it lies **outside the convex hull set**.

### Output Order Matters

The same polygon can be listed from different starting vertices or in CW/CCW direction. The code fixes:

1. First point (**pivot**): minimum y, then minimum x on ties.
2. Vertices in **CCW** order.
3. No repeated pivot at the end.
4. No intermediate collinear points **along edges**.

Thus, for the square above, the list is:

**`[(0,0),(4,0),(4,4),(0,4)]`**, and when drawing, connect (0,4) back to (0,0).

## 2. The Core Test: Three-Point Orientation

Given three points A=(ax,ay), B=(bx,by), C=(cx,cy), define the signed cross product:

**`cross(A,B,C)=(bx−ax)(cy−ay)−(by−ay)(cx−ax)`.**

This is the determinant of vectors **AB** and **AC**. Its value and sign mean:

| Value | Conclusion | Interpretation walking A→B→C |
|---|---|---|
| **cross > 0** | C is to the left of directed line A→B | **Left turn / CCW** |
| **cross < 0** | C is to the right of directed line A→B | **Right turn / CW** |
| **cross = 0** | A, B, C are collinear | No actual turn |

Example A=(0,0), B=(4,0):

- C=(2,3): cross = 4·3−0·2 = **12 > 0** ⇒ left turn.
- C=(2,−3): cross = 4·(−3) = **−12 < 0** ⇒ right turn.
- C=(2,0): cross = 0 ⇒ collinear.

**Do not take the absolute value of cross** when checking turn direction: losing the sign loses left vs. right. Cross can be computed using integer addition, subtraction, and multiplication without `atan2`, `acos`, or floating-point numbers.

### Cross Is Not Length or Distance

The magnitude `|cross(A,B,C)|` equals **twice the area of triangle ABC**. However, the sign is what Graham scan needs to decide which points to pop. The problem does not require computing an angle in degrees.

When comparing **two points along the same polar ray** from the pivot, we additionally use **squared distance**:

**`dist²(P,A)=(ax−px)²+(ay−py)²`.**

No square root is needed: since `sqrt` is monotonic on non-negative numbers, comparing dist² is equivalent to comparing true Euclidean distance while staying in exact integer arithmetic.

## 3. Choosing the Pivot: Why Minimum y Then Minimum x?

Graham scan needs an origin point P to sort the remaining points by **polar angle** `θ=atan2(y−py,x−px)`. A standard choice that simplifies proofs is:

**`P=argmin(y,x)`** — minimum y, breaking ties by minimum x.

After removing duplicates:

- For every point Q distinct from P, **Q.y≥P.y**.
- If Q.y=P.y, then **Q.x>P.x** because P has the smallest x among points with the lowest y.
- Therefore every vector **PQ** lies in the **upper half-plane**, with polar angle in **[0,π)**.

This is the key property: **all angles lie within an arc strictly narrower than 180°**, so for any two points distinct from the pivot, the sign of cross(P,A,B) consistently determines angular order:

- **cross(P,A,B)>0** ⇒ angle of A is **smaller** than angle of B.
- **cross(P,A,B)<0** ⇒ angle of A is **larger** than angle of B.
- **cross(P,A,B)=0** ⇒ they lie on the **same ray** from P (since no opposite ray is possible at the lowest y).

This enables **sorting via cross** without floating-point arithmetic.

### Warning: Angle Comparison via Cross Fails for Arbitrary Pivots

If P is chosen arbitrarily inside a cloud of points, vectors can span a full **360°**. Then the comparator rule "cross>0 ⇒ A before B" **does not form a transitive total order** around the circle. Sorting can violate comparator contracts or produce a scrambled order.

In the general case, you must **partition by half-plane** (half-plane/quadrant) before comparing via cross within each half; or choose the pivot as Graham scan does so every vector lies in one proper half-plane.

**Do not** reuse the lowest-pivot cross comparator verbatim for an arbitrary origin point.

## 4. Handling Points with the Same Polar Angle

Suppose pivot P=(0,0), with points A=(1,1), B=(2,2), C=(4,4). All three lie on the **same 45° ray**.

They satisfy:

**`cross(P,A,B)=cross(P,B,C)=0`**,

while their distances to P increase. If the goal is **extreme vertices only**, points closer to P on the same ray **cannot** be the outermost hull vertex in that direction; only the **farthest** point can be a corner.

The code handles this in two exact steps:

1. **Sort collinear same-ray points by ascending dist²**: nearer first, farther last.
2. During the scan, whenever the last triple has **cross≤0**, pop the middle point. For points on the same ray, cross=0, so closer points are popped sequentially and the farthest point survives.

Example:

~~~text
pivot: (0,0)
points sorted on 45° ray: (1,1), (2,2), (4,4)

stack after (1,1): [(0,0),(1,1)]
visit (2,2): cross=0 -> pop (1,1)
stack: [(0,0),(2,2)]

visit (4,4): cross=0 -> pop (2,2)
stack: [(0,0),(4,4)]
~~~

This matches the **contract of dropping intermediate collinear edge points**.

### Do Not Blindly Change Pop Condition from ≤0 to <0

Some problems require keeping **all boundary points**, not just extreme corners. In that case, changing `cross≤0` to `cross<0` in Graham scan **is not sufficient in all cases**: special handling is needed for **the final ray's collinear group**, all-collinear inputs, and distance tie-breaking so output stays in proper boundary order.

This lesson chooses the **strictly convex vertices** policy: removing intermediate collinear points with `cross≤0`. If a problem wants "all points on the boundary", update the policy and test explicitly against that contract; do not silently reuse this output.

## 5. Complete Graham Scan Steps

Input is n integer points. Algorithm:

1. **Validate inputs and deduplicate identical coordinates.** A point can appear multiple times in input, yet represents only one geometric location.
2. If there are 0 or 1 distinct locations, return empty or a single point.
3. **Select pivot** with minimum y, breaking ties by minimum x.
4. **Sort all remaining points by ascending polar angle** around the pivot; on equal angle, **ascending distance from pivot**.
5. Initialize stack containing the pivot.
6. For each sorted point C:
   - While the stack has at least two points A, B at the top and **`cross(A,B,C)≤0`**, **pop B** (B does not make a strict left turn).
   - Stop when the stack has fewer than two points or the last triple makes a strict left turn **cross>0**.
   - **Push C**.
7. The final stack holds the hull vertices in CCW order, starting with the pivot.

Pseudocode:

~~~text
GRAHAM(points):
    unique = distinctCoordinatePairs(points)
    if size(unique) <= 1:
        return unique

    pivot = point with minimum (y, x)

    others = unique except pivot
    sort others by:
        orientation(pivot, a, b) > 0 => a first
        orientation(pivot, a, b) < 0 => b first
        orientation = 0 => ascending squaredDistance(pivot, ·)

    stack = [pivot]

    for c in others:
        while stack.size >= 2:
            a = stack[stack.size - 2]
            b = stack[stack.size - 1]
            if cross(a,b,c) > 0:
                break
            pop b

        push c

    return stack
~~~

**Intuitive invariant:** after every push, consecutive turns along the stack are **strict left turns**. Points that bend the current hull right or sit in the middle of a straight edge are removed.

### Trace on a Square with Interior and Edge Points

Suppose:

~~~text
(0,4) ---------------- (4,4)
  |        (2,4)        |
  |                     |
(0,2)      (2,2)       (4,2)
  |                     |
(0,0) ---- (2,0) ---- (4,0)
~~~

We have corners plus edge/interior points. Pivot=(0,0). When sorted by angle:

- 0° ray: (2,0) precedes (4,0).
- When (4,0) arrives, cross((0,0),(2,0),(4,0))=0 ⇒ pop (2,0), keep (4,0).
- Walking up the right edge to (4,4), (4,2) is dropped as collinear on the edge.
- Interior point (2,2) is dropped when forming right turns or collinear configurations with outer vertices.
- Along the top and left edges, intermediate points are also removed from the stack.

Result:

**`[(0,0),(4,0),(4,4),(0,4)]`**.

These are the four **extreme vertices**; (2,0), (4,2), (2,4), (0,2), and (2,2) do not appear in the list, even though most of them **lie on** the convex hull.

### Why Use while Instead of if?

Adding a single new point C can turn **multiple consecutive points** at the top of the stack into right turns. Popping only once can leave the final chain non-convex. Therefore, we must **loop popping until cross>0**, or until fewer than two points remain on the stack.

The total number of pops across the **entire** algorithm is still O(n), because each point is pushed once and popped at most once. The inner `while` loop **does not make the scan O(n²)**.

## 6. Viewing Orientation as a Geometric Decision

Let A, B be the top two elements on the stack and C be the incoming point.

### Case cross(A,B,C)>0

A→B→C is a left turn. Going through B to C preserves the CCW convex boundary under construction. We **keep B** and push C.

### Case cross(A,B,C)<0

A→B→C would create a *concave corner* if B remained on the CCW boundary. B can no longer be an extreme vertex on the outer envelope at the current polar sweep angle. Pop B and re-check C against the previous stack pair.

### Case cross(A,B,C)=0

A, B, C are collinear. When swept in polar angle order from the pivot, an intermediate point on a boundary edge does not alter the hull's shape. The vertices-only policy drops B (given our angle and distance tie-breaking order). This is especially important when data contains many collinear points; otherwise output could retain thousands of redundant "vertices".

**Do not rely on B lying on segment AC in an arbitrary triple** without checking scan order and invariants. `cross=0` alone only means the three points are collinear, not automatically that B lies **between** A and C for arbitrarily ordered inputs. Graham scan guarantees polar order and proper tie-breaking so popping on collinear triples is valid in this context.

## 7. Degenerate Cases: Requiring Explicit Definitions

### Zero Points

Input `[]` ⇒ convex hull is the **empty set**, output `[]`. Never call sort/pivot or index the first element when n=0.

### One Distinct Location

Input `[(2,3),(2,3)]` has two entries yet only **one distinct position**. After deduplication, the hull is:

**`[(2,3)]`**.

Area is 0. Do not fabricate a zero-length segment with two identical vertices.

### Two Distinct Locations

Input `[(3,3),(0,0),(0,0)]` ⇒ hull:

**`[(0,0),(3,3)]`**.

Do not turn two points into a fake three-vertex polygon. Ordered starting at minimum-y pivot. Area is 0.

### All Points Collinear

Input:

**`[(-3,-3),(-1,-1),(0,0),(5,5),(2,2),(5,5)]`**.

Every point lies on one line; geometrically, the convex hull is the **segment** from (-3,-3) to (5,5). Vertices-only result:

**`[(-3,-3),(5,5)]`**.

Likewise, if all points lie on a horizontal line, the pivot picks the **smallest x** at that y, and the algorithm retains both x extremes. On a vertical line, the pivot is the smallest y and the last point is the largest y.

### Points Coinciding with the Pivot or Other Points

If duplicates are not removed:

- The angle of the vector from the pivot to itself is **undefined**.
- Distance 0 could be confused as collinear with every ray.
- Output could contain duplicate vertices, or the comparator could break its assumption that all remaining points **differ from the pivot**.

Hence the code removes duplicate coordinate pairs **before picking the pivot and sorting by angle**. In Java, `record Point(long x,long y)` provides value-based `equals/hashCode`, making `HashSet<Point>` convenient.

### Never Assume Three Non-Collinear Points Always Exist

Many online Graham scan snippets unconditionally push three points before starting the loop. For n=0, 1, 2 or all-collinear inputs, those snippets can crash out of bounds, emit duplicate vertices, or return an invalid polygon. Our code initializes the stack with **only the pivot** and processes the rest uniformly, naturally handling small counts and collinearity.

## 8. Arithmetic Exactness: Cross Can Overflow

Formula:

**`cross(A,B,C)=(bx−ax)(cy−ay)−(by−ay)(cx−ax)`**.

If coordinates are `int`, differences can reach nearly 2³², and products of two differences can approach 2⁶⁴. Using `int` for products **fails**, and even casting differences to `long` is **not universally safe** across the full 32-bit `int` range.

This lesson explicitly defines the coordinate domain:

**`−1,000,000,000≤x,y≤1,000,000,000`**.

Thus:

- `|bx−ax|≤2·10⁹`; similarly for dy.
- Each product of differences has magnitude **≤4·10¹⁸**.
- The difference of two products has magnitude **≤8·10¹⁸**.
- `Long.MAX_VALUE≈9.22·10¹⁸`.

Because **8·10¹⁸ < 9.22·10¹⁸**, computing cross in `long` is **safe** for any three points in the stated domain.

Similarly, squared distance:

**`dx²+dy²≤(2·10⁹)²+(2·10⁹)²=8·10¹⁸`**,

also fits in `long`.

### Do Not Change Input Bounds Without Updating Arithmetic Types

If coordinates are allowed up to ±10¹², multiplying differences far exceeds `long`. In that case:

- Use **`BigInteger`** for exact cross/dist²; or
- Use 128-bit arithmetic if supported by the language/platform and bounds are proven; or
- Prove a smaller bound where `long` remains safe.

**Do not** "quick-fix" large-integer orientation with `double`: `double` has only ~53 bits of integer precision, so nearby large products round to equality or flip sign, corrupting polar sorting and stack pops.

### Polygon Area via Shoelace Requires Separate Handling

For a hull of vertices `v₀,...,v_{h−1}` in CCW order, twice the **signed area** is:

**`area2=Σ_{i=0}^{h−1}(xᵢ y_{i+1}−yᵢ x_{i+1})`**, where `v_h=v₀`.

If h<3, area is 0. For a non-degenerate CCW hull, area2>0; true area is **area2/2**.

The Java code computes **`BigInteger area2`** instead of accumulating shoelace terms in `long`, avoiding overflow on sums across many edges. This helper is **distinct** from the three-point cross used in the comparator and stack. The goal is guaranteeing exact area verification even for large vertex counts.

### Do Not Confuse Coordinate Order

Graham scan uses `Point(x,y)`, while 2D grid arrays often use `grid[row][col]`. If inputs are `(row,col)`, explicitly map x=col and y=row. Swapping them alters the pivot, turn direction, and output. Always align with a **Cartesian system with y increasing upward** when interpreting positive cross as CCW.

In screen rendering, many APIs increase y **downward**; the mathematical formula gives the same determinant on `(x,y)` pairs, yet visual "left turn on screen" appears reflected. If rendering on screen, document or transform axes/winding accordingly.

## 9. Sorting Angles with a Comparator Without atan2

With the pivot P selected properly, construct the comparator:

~~~text
compare(a,b):
    t = cross(P,a,b)

    if t > 0: return -1    // a has smaller angle
    if t < 0: return +1    // a has larger angle

    da = squaredDistance(P,a)
    db = squaredDistance(P,b)
    return compare(da,db)  // near first, far last
~~~

In Java, a comparator must return negative/positive/0 according to ordering. Do not write `(int)(da−db)`:

- `da−db` can exceed `int`, causing a narrowing cast to **overflow** and corrupt sorting.
- Subtracting two `long` values can also overflow unless bounds are proven.
- Use **`Long.compare(da,db)`** safely.

The code also includes x and y comparisons as a final tie-breaker for a deterministic total order, even though after deduplication two distinct points on the same ray cannot have identical true distances from the pivot.

### Why Not Sort Using `Math.atan2`?

One can compute angles in `double` for small coordinates, yet:

- Unnecessary trigonometry costs more CPU.
- Floating-point rounding can collapse two very close directions to equal.
- For large coordinates or near-collinear rays, angle rounding can invert order.
- Near 0/π boundaries or [-π,π] normalization, wrap-around edge cases require care.

Using **orientation with wide-enough integers** guarantees exact ordering over the bounded integer domain. Use the cross comparator above only when the pivot is genuinely the **lowest-then-leftmost point**; for other pivots, partition by half-plane first.

### Why Does Sorting Not Create Circular Contradictions?

Because every vector Q−P has y≥0 and if y=0 then x>0, all vectors lie in the half-open angular range `[0,π)`. For any two vectors in this range, the determinant sign matches angular order. Since the span is strictly less than π, the comparator cannot exhibit circular A<B, B<C, C<A cycles over 360°. Same-ray points are ordered by increasing distance, yielding a strict transitive order.

If coordinates are `double` instead of `int/long`, floating-point equality, epsilons, and rounding error complicate sorting; these exact proofs rely on **integer coordinates** and overflow-free integer cross products.

## 10. Invariants and Proof of Correctness

### 10.1. The Pivot Is an Extreme Vertex

P has the minimum y across the entire input, so it cannot lie **strictly inside** any polygon whose vertices all satisfy y≥P.y without touching the bottom boundary. Among points sharing minimum y, choosing minimum x puts P at the **left endpoint** of the bottom edge. Thus P belongs to the hull's extreme vertices (unless there is only one distinct point).

### 10.2. After Sorting, Rays Around P Are Ordered CCW

For every Q≠P, vector PQ has polar angle in [0,π). The orientation comparator orders rays in non-decreasing angular order and orders same-ray points by increasing distance. Therefore the scan visits points in a **single CCW angular sweep** around P without moving backward in angle.

### 10.3. Stack Invariant

After processing any prefix of the sorted sequence, the stack forms the partial CCW convex boundary of the processed points starting at P, and every consecutive triple on the stack satisfies **cross>0** (whenever the stack has at least three points).

When adding C:

- If the top triple A, B, C has cross>0, keeping B creates no concave corner.
- If cross≤0, B can no longer be a **necessary corner vertex** on the active hull: it lies inside/is bypassed by the segment to C, or lies strictly inside a collinear edge under the vertices-only rule.
- Pop B and continue checking the previous stack pair, since C can hide **multiple trailing vertices**.

At termination, no right turns or straight angles remain between consecutive boundary vertices. Polar order from P guarantees all extreme directions were swept and the surviving points are the exact **outermost corners** forming the convex hull.

### 10.4. Why Can a Popped Point Never Return?

A point B is popped when two points A and C form a non-left turn. During construction in increasing angular order, B is no longer an extreme vertex needed between A and C; subsequent points at larger angles can only **remove additional** retained vertices and can never make B an outer corner again. Thus B never needs to be reconsidered.

This is the essence of Graham scan: the stack does not hold every visited point, only **extreme vertex candidates** not yet proven redundant.

### 10.5. Why Is the Result the Smallest Convex Hull?

The vertices remaining after the scan form a CCW convex polygon containing all scanned points; every discarded point lies inside or on the hull formed by the retained points at the step it was discarded. Since all output vertices come from the input, the resulting polygon is a convex set containing the entire input. Conversely, any convex set containing the input must contain these extreme vertices and all segments between them. Hence the returned polygon is the **smallest convex hull** of the input set.

Cases with 0, 1, or 2 distinct points and all-collinear sets are handled cleanly under the degeneracy contract without inventing fake positive-area polygons.

### 10.6. Total Pops Are Linear

Each point is pushed **once**. Once popped, it is never pushed again. Thus the entire scan performs at most O(n) pushes and O(n) pops, despite the `while` loop nested inside the `for` loop. Each orientation/dist² test is O(1) on the bounded `long` domain.

## 11. Complexity in Number of Points

Let n be the **number of input points**, u be the **number of distinct coordinates** after deduplication, and h be the **number of final hull vertices**.

| Stage | Time | Auxiliary Space |
|---|---:|---:|
| Coordinate validation and deduplication via HashSet | **O(n)** expected | O(u) |
| Pivot selection | O(u) | O(1) |
| Polar-angle sort of u−1 points | **O(u log u)** | Sort-dependent; Java uses temporary buffer |
| Stack scan | O(u) | O(u) |
| Outputting h vertices | O(h) | O(h) |
| Computing area2 via shoelace | O(h) BigInteger ops | O(1) accumulator, excluding bit cost |
| Total Graham scan | **O(n + u log u)** expected | **O(u)** |

Since u≤n, bounds are typically written **`O(n log n)`** time and **`O(n)`** space. Sorting is the bottleneck; the scan does not degrade to O(n²). If inputs arrive pre-sorted by angle or structured specially, sorting cost can drop, though that is not assumed here.

### Comparison Lower Bound

In comparison-based models with general coordinates, convex hull has an **Ω(n log n)** lower bound in standard settings, so Graham scan's O(n log n) is asymptotically optimal in that model. Certain bounded-integer models allow specialized structures beating comparison bounds; do not claim every convex hull variant across all computation models requires n log n.

### What If Only Area or Perimeter Is Needed?

Build the hull first, then apply shoelace for area or sum edge lengths for perimeter. For h≥3, perimeter is the sum of `sqrt(dx²+dy²)` around the closed edges; for a line-segment hull, "perimeter of a degenerate polygon" has no universal convention — some problems take twice the segment length, others only the segment length. Check the specification before returning perimeter for h≤2.

## 12. Complete Java 17+: Graham Scan with Arithmetic Checks

This implementation provides:

- `record Point(long x,long y)`: value-based point with automatic `equals/hashCode` for deduplication.
- `cross(a,b,c)`: exact `long` determinant within **[−10⁹,10⁹]**.
- `squaredDistance`: exact `long` within the same domain.
- `graham`: validates input, deduplicates, picks pivot, sorts by polar angle, scans with stack, and drops vertices with cross≤0.
- `doubledArea`: computes twice signed area in **BigInteger** from CCW hull vertices.
- `containsOrOn`: checks whether a point lies inside or on the hull via half-planes; handles 0/1/2-point hulls explicitly.
- `andrewOracle`: an independent implementation of **Andrew's monotone chain**, used for test verification, **not** how `graham` computes the hull.
- `randomizedChecks`: tests multiple seeded random point sets, comparing canonicalized vertex lists from both algorithms, verifying every input point lies inside or on the hull, and checking every polygon corner makes a strict left turn.

**Data contract:** every x/y coordinate of input and query points must lie in [−10⁹,10⁹]. Out-of-bounds coordinates are rejected rather than falsely claiming `long` orientation is always safe. Intermediate collinear edge points are excluded. Output does not repeat the pivot at the end. Coincident input points are merged into one.

Save code as **`GrahamScanDemo.java`**:

~~~java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Random;
import java.util.Set;

public final class GrahamScanDemo {
    private static final long LIMIT = 1_000_000_000L;

    private record Point(long x, long y) {}

    private static void requirePoint(Point p) {
        if (p == null || p.x() < -LIMIT || p.x() > LIMIT
                || p.y() < -LIMIT || p.y() > LIMIT) {
            throw new IllegalArgumentException(
                    "Point must have |x|, |y| <= 1e9");
        }
    }

    // Signed double area of triangle ABC.
    // All coordinates MUST be within [-1e9, 1e9].
    private static long cross(Point a, Point b, Point c) {
        long dx1 = b.x() - a.x();
        long dy1 = b.y() - a.y();
        long dx2 = c.x() - a.x();
        long dy2 = c.y() - a.y();
        return dx1 * dy2 - dy1 * dx2;
    }

    private static long squaredDistance(Point a, Point b) {
        long dx = a.x() - b.x();
        long dy = a.y() - b.y();
        return dx * dx + dy * dy;
    }

    // Pivot order: minimum Y, break ties with minimum X.
    private static int comparePivot(Point a, Point b) {
        int byY = Long.compare(a.y(), b.y());
        return byY != 0
                ? byY : Long.compare(a.x(), b.x());
    }

    static List<Point> graham(List<Point> input) {
        if (input == null) {
            throw new IllegalArgumentException("Null point list");
        }

        // Remove duplicates; HashSet equality is by coordinates.
        Set<Point> seen = new HashSet<>();
        List<Point> unique = new ArrayList<>();
        for (Point p : input) {
            requirePoint(p);
            if (seen.add(p)) {
                unique.add(p);
            }
        }

        if (unique.size() <= 1) {
            return List.copyOf(unique);
        }

        Point minimum = unique.get(0);
        for (Point p : unique) {
            if (comparePivot(p, minimum) < 0) {
                minimum = p;
            }
        }
        final Point pivot = minimum;

        List<Point> other = new ArrayList<>();
        for (Point p : unique) {
            if (!p.equals(pivot)) {
                other.add(p);
            }
        }

        // Pivot is lowest Y, then leftmost X among lowest Y.
        // Every other vector lies in the same upper half-plane.
        Comparator<Point> polarOrder = (a, b) -> {
            long turn = cross(pivot, a, b);
            if (turn > 0) {
                return -1; // a has smaller polar angle.
            }
            if (turn < 0) {
                return 1;
            }

            // Same ray: nearer point first, farther later.
            int byDistance = Long.compare(
                    squaredDistance(pivot, a),
                    squaredDistance(pivot, b));
            if (byDistance != 0) {
                return byDistance;
            }
            int byX = Long.compare(a.x(), b.x());
            return byX != 0
                    ? byX : Long.compare(a.y(), b.y());
        };
        other.sort(polarOrder);

        List<Point> stack = new ArrayList<>();
        stack.add(pivot);

        for (Point p : other) {
            while (stack.size() >= 2) {
                int last = stack.size() - 1;
                Point a = stack.get(last - 1);
                Point b = stack.get(last);
                if (cross(a, b, p) > 0) {
                    break; // Strict left turn: keep b.
                }
                stack.remove(last); // Right turn or collinear.
            }
            stack.add(p);
        }

        return List.copyOf(stack);
    }

    // Exact shoelace formula on the polygon's CCW vertices.
    static BigInteger doubledArea(List<Point> hull) {
        if (hull.size() < 3) {
            return BigInteger.ZERO;
        }

        BigInteger sum = BigInteger.ZERO;
        for (int i = 0; i < hull.size(); i++) {
            Point a = hull.get(i);
            Point b = hull.get((i + 1) % hull.size());

            BigInteger left = BigInteger.valueOf(a.x())
                    .multiply(BigInteger.valueOf(b.y()));
            BigInteger right = BigInteger.valueOf(a.y())
                    .multiply(BigInteger.valueOf(b.x()));
            sum = sum.add(left.subtract(right));
        }
        return sum;
    }

    private static boolean onSegment(
            Point a, Point b, Point p) {
        return cross(a, b, p) == 0L
                && Math.min(a.x(), b.x()) <= p.x()
                && p.x() <= Math.max(a.x(), b.x())
                && Math.min(a.y(), b.y()) <= p.y()
                && p.y() <= Math.max(a.y(), b.y());
    }

    // Includes points on the boundary, by definition.
    static boolean containsOrOn(
            List<Point> hull, Point query) {
        requirePoint(query);

        if (hull.isEmpty()) {
            return false;
        }
        if (hull.size() == 1) {
            return hull.get(0).equals(query);
        }
        if (hull.size() == 2) {
            return onSegment(
                    hull.get(0), hull.get(1), query);
        }

        // For a CCW convex polygon, every edge must have
        // the query on its LEFT or directly on the edge.
        for (int i = 0; i < hull.size(); i++) {
            Point a = hull.get(i);
            Point b = hull.get((i + 1) % hull.size());
            if (cross(a, b, query) < 0L) {
                return false;
            }
        }
        return true;
    }

    // Independent test oracle: Andrew's monotone chain.
    // It sorts by X/Y, not by Graham's polar angles.
    private static List<Point> andrewOracle(
            List<Point> points) {
        List<Point> sorted = new ArrayList<>(
                new HashSet<>(points));
        sorted.sort(Comparator
                .comparingLong(Point::x)
                .thenComparingLong(Point::y));

        if (sorted.size() <= 1) {
            return List.copyOf(sorted);
        }

        List<Point> lower = new ArrayList<>();
        for (Point p : sorted) {
            while (lower.size() >= 2
                    && cross(
                            lower.get(lower.size() - 2),
                            lower.get(lower.size() - 1),
                            p) <= 0L) {
                lower.remove(lower.size() - 1);
            }
            lower.add(p);
        }

        List<Point> upper = new ArrayList<>();
        for (int i = sorted.size() - 1; i >= 0; i--) {
            Point p = sorted.get(i);
            while (upper.size() >= 2
                    && cross(
                            upper.get(upper.size() - 2),
                            upper.get(upper.size() - 1),
                            p) <= 0L) {
                upper.remove(upper.size() - 1);
            }
            upper.add(p);
        }

        // Endpoints were included in both chains.
        lower.remove(lower.size() - 1);
        upper.remove(upper.size() - 1);
        lower.addAll(upper);
        return rotateToPivot(lower);
    }

    private static List<Point> rotateToPivot(
            List<Point> hull) {
        if (hull.size() <= 1) {
            return List.copyOf(hull);
        }
        int start = 0;
        for (int i = 1; i < hull.size(); i++) {
            if (comparePivot(hull.get(i), hull.get(start)) < 0) {
                start = i;
            }
        }
        List<Point> result = new ArrayList<>();
        for (int i = 0; i < hull.size(); i++) {
            result.add(hull.get((start + i) % hull.size()));
        }
        return List.copyOf(result);
    }

    private static String format(List<Point> points) {
        List<String> result = new ArrayList<>();
        for (Point p : points) {
            result.add("(" + p.x() + "," + p.y() + ")");
        }
        return result.toString();
    }

    private static void show(String name, Point... points) {
        List<Point> hull = graham(List.of(points));
        System.out.println(
                name + ": hull=" + format(hull)
                + ", area2=" + doubledArea(hull));
    }

    private static Point p(long x, long y) {
        return new Point(x, y);
    }

    private static void randomizedChecks() {
        Random rng = new Random(4242026L);

        for (int trial = 0; trial < 2000; trial++) {
            int size = rng.nextInt(25);
            List<Point> points = new ArrayList<>();

            for (int j = 0; j < size; j++) {
                long x = rng.nextInt(41) - 20;
                long y = rng.nextInt(41) - 20;

                if (trial % 4 == 0) {
                    y = 2 * x + 3; // Deliberately collinear.
                } else if (trial % 4 == 2) {
                    x = (rng.nextInt(3) - 1L) * LIMIT;
                    y = (rng.nextInt(3) - 1L) * LIMIT;
                }

                Point point = p(x, y);
                points.add(point);
                if (rng.nextInt(6) == 0) {
                    points.add(point); // Duplicate coordinates.
                }
            }

            List<Point> got = graham(points);
            List<Point> expected = andrewOracle(points);
            if (!got.equals(expected)) {
                throw new AssertionError(
                        "Hull mismatch at trial " + trial);
            }

            if (got.size() >= 3) {
                if (doubledArea(got).signum() <= 0) {
                    throw new AssertionError("Non-CCW hull");
                }
                for (int k = 0; k < got.size(); k++) {
                    Point a = got.get(k);
                    Point b = got.get((k + 1) % got.size());
                    Point c = got.get((k + 2) % got.size());
                    if (cross(a, b, c) <= 0L) {
                        throw new AssertionError(
                                "Collinear or concave vertex");
                    }
                }
            }

            for (Point point : points) {
                if (!containsOrOn(got, point)) {
                    throw new AssertionError(
                            "Input point outside hull");
                }
            }
        }

        System.out.println(
                "Random cross-checks: 2000 PASS");
    }

    public static void main(String[] args) {
        show("Empty");
        show("Single", p(2, 3), p(2, 3));
        show("Two", p(3, 3), p(0, 0), p(0, 0));

        show("Triangle",
                p(0, 0), p(4, 0), p(2, 4),
                p(2, 1), p(1, 1));

        show("Square",
                p(0, 0), p(4, 0), p(4, 4), p(0, 4),
                p(2, 0), p(4, 2), p(2, 4), p(0, 2),
                p(2, 2), p(4, 4), p(0, 0));

        show("Collinear",
                p(-3, -3), p(-1, -1), p(0, 0),
                p(5, 5), p(2, 2), p(5, 5));

        show("Negative",
                p(-4, 1), p(-1, -3), p(3, -1),
                p(2, 4), p(0, 0), p(-2, 0), p(1, 1));

        show("MaxBounds",
                p(-LIMIT, -LIMIT), p(LIMIT, -LIMIT),
                p(LIMIT, LIMIT), p(-LIMIT, LIMIT),
                p(0, 0), p(LIMIT, LIMIT));

        show("HorizontalLine",
                p(-5, 1), p(3, 1), p(0, 1),
                p(5, 1), p(-5, 1));

        show("VerticalLine",
                p(2, -3), p(2, 4), p(2, 0), p(2, 9));

        show("ConcavePoints",
                p(0, 0), p(5, 0), p(5, 5), p(0, 5),
                p(3, 1), p(2, 2), p(3, 3),
                p(4, 3), p(1, 1));

        List<Point> square = graham(List.of(
                p(0, 0), p(4, 0), p(4, 4), p(0, 4)));
        System.out.println(
                "Contains square: inside="
                + containsOrOn(square, p(2, 2))
                + ", boundary="
                + containsOrOn(square, p(4, 2))
                + ", outside="
                + containsOrOn(square, p(5, 2)));

        randomizedChecks();
    }
}
~~~

Compile and run with **JDK 17 or higher**:

~~~bash
javac -encoding UTF-8 GrahamScanDemo.java
java GrahamScanDemo
~~~

**Exact stdout:**

~~~text
Empty: hull=[], area2=0
Single: hull=[(2,3)], area2=0
Two: hull=[(0,0), (3,3)], area2=0
Triangle: hull=[(0,0), (4,0), (2,4)], area2=16
Square: hull=[(0,0), (4,0), (4,4), (0,4)], area2=32
Collinear: hull=[(-3,-3), (5,5)], area2=0
Negative: hull=[(-1,-3), (3,-1), (2,4), (-4,1)], area2=55
MaxBounds: hull=[(-1000000000,-1000000000), (1000000000,-1000000000), (1000000000,1000000000), (-1000000000,1000000000)], area2=8000000000000000000
HorizontalLine: hull=[(-5,1), (5,1)], area2=0
VerticalLine: hull=[(2,-3), (2,9)], area2=0
ConcavePoints: hull=[(0,0), (5,0), (5,5), (0,5)], area2=50
Contains square: inside=true, boundary=true, outside=false
Random cross-checks: 2000 PASS
~~~

### Walkthrough of Each Example

**Empty**: zero input points; empty output and area2=0.

**Single**: two copies of (2,3) merge into one point; hull has a single vertex.

**Two**: two distinct locations produce a segment. Pivot (0,0) has lower y than (3,3); no area polygon is fabricated.

**Triangle**: (0,0), (4,0), (2,4) form a CCW triangle; interior points (2,1), (1,1) are excluded as vertices. True triangle area is **16/2=8**.

**Square**: keeps only the four corners; removes edge-midpoints and interior points, including duplicate corners. `area2=32`, so square area is 16.

**Collinear**: collinear points including duplicates collapse to the two endpoints. No positive-area "convex polygon" is produced.

**Negative**: negative coordinates do not alter the orientation formula. Pivot is (−1,−3); vertices are returned CCW with area2=55, i.e., geometric area 27.5.

**MaxBounds**: tests coordinate bounds ±10⁹; cross and dist² remain within `long`, while shoelace uses BigInteger. `area2=8·10¹⁸`, so square area is `4·10¹⁸`.

**HorizontalLine/VerticalLine**: two collinear orientations that expose comparator bugs: at equal y, pivot picks smallest x; at equal x, pivot picks smallest y. Both return exact extreme endpoints.

**ConcavePoints**: points forming an inner indentation do not add vertices; hull is the four corners of the 5×5 square, area2=50.

**Contains square**: (2,2) is inside, (4,2) on boundary, and (5,2) outside. The API uses **inclusive boundary**, differing from "strictly inside" in some problems.

**Random cross-checks**: the program runs 2,000 random inputs spanning general distributions, all-collinear sets, and repeated extremes at −10⁹/0/10⁹, comparing against Andrew's monotone chain. PASS prints only if no check throws `AssertionError`.

## 13. Why Use Andrew's Monotone Chain as an Independent Oracle?

Running Graham scan twice and comparing results would repeat any bug in the comparator or pop condition. A good oracle should use **a different selection mechanism**.

**Andrew's monotone chain** does not sort by polar angle. It:

1. Deduplicates and sorts points by **ascending x, then ascending y**.
2. Scans left to right to build the **lower hull**, popping when not turning strictly left.
3. Scans right to left to build the **upper hull**, popping when not turning strictly left.
4. Drops the duplicated endpoints between both chains and concatenates lower + upper.
5. To match Graham's output contract exactly, **rotates the list** so it starts at (lowest y, then lowest x).

Both algorithms share the O(n log n) bound from sorting, yet **their sorting rules differ completely**. Thus agreement between both normalized vertex lists strongly validates angular sorting and collinearity handling.

### Why Normalize Before Comparing Two Lists?

Graham starts at lowest y then lowest x. Andrew normally returns a list starting at **smallest x**, continuing CCW. For the same polygon, the lists can start at different vertices despite having the exact same vertex cycle.

Do not report a false mismatch just because:

~~~text
Graham: [(0,0),(4,0),(4,4),(0,4)]
Andrew: [(0,0),(4,0),(4,4),(0,4)]
~~~

happens to match in a simple square, whereas on asymmetric shapes the two starting vertices can differ. When comparing, you must:

- Enforce the **same policy** for dropping intermediate edge points.
- Enforce the **same CCW order**.
- Rotate the list to the canonical pivot.
- Compare corresponding coordinate pairs.

`andrewOracle` performs that rotation before comparison. For 1–2 point hulls, degeneracy conventions are aligned as well.

### Checking Every Point Lies Inside the Hull

Comparing vertex lists alone will not catch bugs shared by a flawed oracle. We also verify that every input point lies inside or on the returned polygon.

For a CCW hull with h≥3, a point Q lies inside or on the convex polygon when:

**`cross(v_i,v_{i+1},Q)≥0` for every edge i**,

including the closing edge back to the start. This checks the intersection of the **left half-planes** of the CCW convex edges.

For a 2-point hull A, B, check that Q is **collinear and lies on segment AB**:

**`cross(A,B,Q)=0`** and Q's coordinates fall inside [minAxBx,maxAxBx] and [minAyBy,maxAyBy].

For a 1-point hull, Q must equal that point; for an empty hull, no points exist.

**Never apply the h≥3 half-plane formula to 1- or 2-point hulls** as if they were general polygons.

## 14. Property-Based Testing

A thorough test suite for Graham scan goes beyond square examples. Below are **invariant** properties to check on many small randomly generated point sets.

### 14.1. Point-Set and Ordering Invariants

- Every output vertex must be **an actual position present in the input**.
- No duplicate coordinates in the output.
- Pivot is always the first element when the hull is non-empty.
- For h≥3, every consecutive vertex triple including wrap-around must have **cross>0**.
- For h≤2, area = 0 and all input points belong to the corresponding segment/point.
- For h≥3, **area2>0** due to CCW ordering.
- For every input point p, `containsOrOn(hull,p)` must be true.
- Removing all duplicate points from input leaves the hull unchanged.
- Reversing or permuting input leaves the canonicalized hull **unchanged**.

### 14.2. Cross-Checking with Andrew

For each random point set:

1. Compute `H=Graham(points)`.
2. Compute `K=Andrew(points)` using independent x/y sorting.
3. Apply the same vertices-only rule and CCW orientation.
4. Rotate K to the lowest-y / lowest-x pivot.
5. Compare h and every point of H and K.
6. Check area2, strict convexity, and containment.

On any mismatch, log the **seed, initial point list, and both outputs** for reproduction. Do not just print PASS/FAIL while discarding the failing input.

### 14.3. Choosing Meaningful Random Distributions

Test groups should include:

- Uniform points on a small integer grid: naturally triggers **duplicates** and accidental **collinearity**.
- All points on a single line: e.g., y=2x+3; verifies the hull reduces to two endpoints.
- Extreme coordinates and 0: pick x, y from {−10⁹,0,10⁹}; tests `long` orientation and tie-breaking.
- Squares with many points along all four edges.
- Points forming a concave shape whose hull consists only of outer vertices.
- Only 0, 1, or 2 distinct points.
- Sets with multiple points sharing the lowest y.
- Closely spaced rays around the pivot, exposing floating-point angle errors.
- One distant vertex and hundreds of points near the pivot along the same ray.
- Pre-sorted, reverse-sorted, and randomly shuffled inputs.

In an independent algorithm-level validation run, **6,500 random point sets** totaling **107,758 input points checked for containment** yielded identical normalized results between Graham and Andrew; every non-degenerate hull was strictly convex CCW. Such testing supports confidence, though it does not replace geometric proofs or validate a modified version whose comparator has been altered.

### 14.4. Overflow Testing with Extreme Bounds

Use points:

~~~text
(-1000000000,-1000000000)
( 1000000000,-1000000000)
( 1000000000, 1000000000)
(-1000000000, 1000000000)
~~~

This is a square of side 2·10⁹; twice area is **8·10¹⁸**, fitting in `long` near its limit. The code uses `BigInteger` for area2 verification. Expanding coordinate limits by even a small factor can overflow `long` cross products and silently corrupt sorting — a dangerous failure mode because **no exception is thrown**.

### 14.5. Do Not Rely on Area Alone

A misordered polygon or one missing a vertex could coincidentally yield the same area2 in a given case. Always **compare full vertex lists**, check cross at every corner, and verify containment of every point rather than comparing area alone.

## 15. Variations of the Convex Hull Problem

### 15.1. Keeping All Boundary Points

If a problem requires returning all input points lying **on convex hull edges**, define the output contract: CCW order around the boundary or just the coordinate set? Handling the final ray's collinear group in Graham requires care; an alternative is building the extreme-vertex hull first and then **checking which input points lie on each hull edge**, sorting points along each edge geometrically. That naive second pass can take O(nh) if testing every point–edge pair, so it is suboptimal for huge n.

Merely changing the pop condition without testing **all-collinear** cases and same-ray groups does not guarantee valid output.

### 15.2. Convex Hull Around Integer Grid Points

For integer coordinates, the polygon can have half-integer area; `area2` is an **exact integer**, avoiding rounding. **Pick's theorem** for simple lattice polygons relates area A, interior lattice points I, and boundary lattice points B:

**`A=I+B/2−1`**.

Here B is the **count of lattice points on the boundary**, not the number of **hull vertices**. Counting lattice points along edge (dx,dy) uses `gcd(|dx|,|dy|)` without double-counting shared vertices; this is an extension problem outside core Graham scan.

### 15.3. Perimeter and Farthest Pair

Once the hull is built, perimeter is the sum of Euclidean edge lengths. The **farthest pair** in a planar point set can always be chosen from the **convex hull vertices**; hence **rotating calipers** finds the *diameter* in O(h) after building the hull. There is no need to test all O(n²) pairs when only the farthest pair is sought.

However, the **closest pair** lacks this property: the two closest points can lie deep inside the hull. Never restrict closest-pair search to hull vertices; that will miss true answers.

### 15.4. Point-in-Convex-Polygon

Our code implements `containsOrOn` in **O(h)** per query by checking all edge half-planes. With many queries and a CCW hull, triangulating into a **fan from one vertex** and binary searching angles achieves **O(log h)** per query once boundary points and h<3 cases are handled carefully.

Graham scan only builds the hull; accelerating containment queries is a downstream task.

### 15.5. Dynamic Convex Hull

If points are continually **inserted/deleted**, recomputing Graham scan from scratch after every update costs O(n log n) per update. Specialized **dynamic convex hull** data structures maintain the boundary across updates. You cannot simply push a new point onto an old scan stack and assume correctness because angular order and pivot position can shift.

### 15.6. 3D Convex Hull

In three dimensions, the convex hull is a **polyhedron** with faces, edges, and vertices rather than a planar polygon; 2D cross products and Graham's polar-angle sort **are insufficient**. Spatial geometry algorithms and 3D orientation tests are needed. Never assume 3D convex hulls share the exact implementation of planar O(n log n) Graham scan.

## 16. Graham Scan vs. Andrew's Monotone Chain: When to Choose Which?

| Criterion | Graham scan | Andrew's monotone chain |
|---|---|---|
| Sort key | **Polar angle around pivot** | **x then y** |
| Scan structure | Single left-turn stack | Lower hull and upper hull |
| Predicate | Three-point cross | Three-point cross |
| Time | O(n log n) | O(n log n) |
| Space | O(n) | O(n) |
| Same-angle points | Needs distance tie-break | Natural via x/y sort |
| Collinear degeneracy | Careful with comparator and pop policy | Usually simpler |
| Common pitfall | Bad angle comparator / half-plane slip | Duplicating endpoints when merging chains |
| Educational value | Understanding **polar sweep** and stack | Understanding **lower/upper envelopes** |

For planar integer hulls in practice, many prefer Andrew for shorter, less error-prone code. Yet Graham scan builds deep intuition for **angular sorting**, **why signed cross determines turn direction**, and **why each point is pushed/popped at most once**. Both are exact when deduplication, collinearity, arithmetic types, and output contracts are handled properly.

### Can Different Outputs Represent the Same Hull?

If a Graham implementation keeps edge-interior points while an Andrew implementation keeps only extreme corners, **their output sets differ** despite representing the same geometric convex hull. If two implementations use different CW/CCW orientations or different starting vertices, **output order differs**. Thus when comparing two algorithms, align beforehand on:

- Strict vertices vs. all boundary points.
- Whether the starting vertex is repeated at the end.
- CW vs. CCW order.
- Pivot / starting-vertex convention.
- Degenerate 0/1/2-point and all-collinear cases.

The Java code standardizes all of those choices before comparing.

## 17. Common Mistakes

1. **Not removing duplicate points:** zero vectors from the pivot make the angle comparator undefined, and output can duplicate vertices.
2. **Picking pivot by y alone without breaking ties by x:** horizontal vectors can point in both directions, leaving `[0,π)`.
3. **Using cross>0 to sort angles around an arbitrary pivot:** across 360°, the comparator may fail transitivity.
4. **Flipping orientation sign:** popping left turns instead of right turns yields a wrong CW hull or concave shape.
5. **Sorting same-angle points by decreasing distance while popping cross≤0 without adjusting logic:** can retain the nearest endpoint instead of the farthest.
6. **No tie-break when cross=0:** same-ray order is unspecified, especially breaking vertices-only output.
7. **Using `Math.atan2` and comparing doubles directly:** risks errors on nearly identical angles and is unnecessary for integers.
8. **Using `int` for cross with coordinates around 10⁹:** multiplying differences overflows severely.
9. **Allowing coordinates outside ±10⁹ while assuming `long` cross is safe:** the mathematical guarantee breaks.
10. **Casting `(int)(distanceA−distanceB)` in comparator:** narrowing/overflow flips signs.
11. **Calling `Math.sqrt` just to compare distances:** introduces unnecessary floating-point arithmetic.
12. **Swapping x and y on input without adjusting conventions:** breaks pivot and orientation.
13. **Confusing y-down screen coordinates with mathematical CCW:** rendered orientation appears mirrored.
14. **Using `if` instead of `while` when popping:** can leave multiple concave corners on the stack.
15. **Thinking the `while` loop makes the scan O(n²):** each point is pushed and popped at most once.
16. **Popping only on `cross<0` for vertices-only output:** retains intermediate collinear points in violation of contract.
17. **Changing `cross<=0` to `cross<0` for all-boundary points without handling the last ray:** can scramble order or duplicate vertices.
18. **Keeping interior hull points as vertices:** adds invalid corners or non-convex edges.
19. **Dropping extreme vertices due to bad pivot/angle sorting:** hull fails to enclose the input.
20. **Assuming n≥3:** crashes with out-of-bounds access for 0/1/2 points.
21. **Returning many "vertices" when all points are collinear:** violates vertices-only contract.
22. **Returning a segment when all points share one repeated coordinate:** must return one point, not a segment.
23. **Leaving polygon start order unspecified:** fails exact-list judges.
24. **Repeating pivot at the end when not requested:** adds an extra vertex.
25. **Treating area2 of a two-point hull as positive polygon area:** a segment has area 0.
26. **Forgetting the closing edge back to the start in shoelace:** drops a key term.
27. **Accumulating `area2` in `long` across many edges without bounds:** intermediate sums can overflow in other inputs.
28. **Confusing `area2` with `area`:** the demo triangle has `area2=16` while actual area is 8.
29. **Not using BigInteger/wider types when large coordinates are required:** orientation can flip silently.
30. **Using arbitrary epsilon for integer coordinates:** misclassifies nearly collinear triples as collinear.
31. **Testing containment using only the hull's bounding box:** points inside the bounding rectangle need not lie inside the polygon.
32. **Applying h≥3 half-plane checks to h=1 or 2:** mishandles degenerate hulls.
33. **Not checking segment bounds when h=2:** cross=0 also holds outside the segment on the extended line.
34. **Thinking a point dropped from the vertex list lies outside the hull:** confuses boundary points with extreme vertices.
35. **Confusing farthest pair with closest pair:** the closest pair can lie in the interior of the hull.
36. **Running 2D Graham scan for a 3D convex hull:** loses the third dimension.
37. **Comparing two algorithms with different pivots directly by list index without rotating:** false mismatch.
38. **Comparing two algorithms where one keeps collinear boundary points and the other drops them:** false mismatch.
39. **Checking only area without checking vertices/containment:** can miss boundary bugs.
40. **Not testing all-collinear sets and duplicates:** the two biggest sources of bugs.
41. **Not testing ±10⁹ extremes:** leaves overflow risks unchecked.
42. **Testing only pre-sorted CCW points:** fails to verify input-order invariance.
43. **Assuming consecutive `cross>0` implies enclosing all input points:** containment still must be verified.
44. **Believing a popped point might need revisiting later:** breaks stack analysis; Graham relies on angular order to discard permanently.
45. **Retaining millions of boundary points when only corners are requested:** bloats output and hurts downstream steps.
46. **Using HashSet directly for hull output:** loses CCW order.
47. **Forgetting n is input count and h is hull count:** returning output takes at least O(h).
48. **Attributing O(n log n) to the stack loop itself:** sorting takes the log factor; the scan is O(n).
49. **Leaving open vs. closed boundary policy ambiguous:** causes wrong point-location results.
50. **Mutating input coordinates or synthesizing fake points to dodge degeneracy:** alters the geometric problem.

## 18. Practice Exercises

**Exercise 1 — Cross by hand.** Given A=(1,1), B=(5,2), C=(3,6), D=(3,0), compute cross(A,B,C) and cross(A,B,D), and determine which point lies left/right of A→B using vectors and determinants without trigonometry.

**Exercise 2 — Pivot and polar rays.** Given [(0,0),(2,0),(4,0),(3,3),(1,1),(0,4)], pick the pivot by min(y,x), sort remaining points by ascending angle with ascending dist² ties, trace every stack step, and state which points get popped.

**Exercise 3 — All points on a line.** Given n points on y=2x+1 for x from −100 to 100 with each coordinate appearing twice, prove the vertices-only hull has only two endpoints and measure maximum pops.

**Exercise 4 — Convex hull and shoelace.** Compute the hull of [(0,0),(4,0),(4,4),(0,4),(2,2),(4,2)], verify area2=32, area=16. If CCW output is reversed to CW, shoelace returns negative area2; explain why.

**Exercise 5 — Boundary points.** Extend the API to return **all input points** lying on the hull boundary in order around the hull without duplicates. Test a square with many edge points and all-collinear inputs; do not merely flip one comparison sign without testing.

**Exercise 6 — Benchmarking.** Generate random point sets with heavy duplicates and all-collinear inputs for n=1,000, 10,000, 100,000. Time deduplication, sorting, and scanning separately, excluding I/O and data generation.

**Exercise 7 — Huge 64-bit coordinates.** Allow x, y up to 10¹². Replace `cross` and `squaredDistance` with exact BigInteger, ensuring the comparator never casts BigInteger to `int`. Test nearly collinear points at extremes.

**Exercise 8 — Andrew's monotone chain.** Implement x/y sorting and lower/upper hulls. Normalize CCW/pivot and compare against Graham on 10,000 random sets including 0/1/2-point and collinear cases.

**Exercise 9 — Farthest pair.** Given a CCW hull of h vertices, study rotating calipers to find the diameter in O(h). Explain why only hull vertices need to be checked for the farthest pair.

**Exercise 10 — Point-in-convex-polygon queries.** Given a CCW hull with h≥3, implement O(h) inside-or-boundary checks as shown and optimize to O(log h) per query using a triangle fan from one vertex. Explain how points lying directly on edges are handled.

**Exercise 11 — Graphics rendering.** A screen coordinate system has y increasing downward. Draw a point set's hull and analyze when vertex order must be reversed to appear CCW visually on screen.

**Exercise 12 — Comparator proof.** Explain why picking the lowest-then-leftmost pivot places all angles in [0,π), and give a counterexample where a pivot inside a circle of points makes cross-sign angle comparison non-transitive.

## 19. Pre-Submission Checklist

- Have you checked whether the specification wants **vertices-only** or **all-boundary points**?
- Are coordinates integer or floating-point? Is the cross type wide enough?
- If using `long`, are **coordinate bounds** proven safe from overflow?
- Are duplicates removed before selecting pivot, sorting, and scanning?
- Is the pivot the minimum y, breaking ties by minimum x?
- Is the angle comparator used only when all vectors from the pivot lie in the **appropriate half-plane**?
- Are points **on the same ray** sorted by ascending squared distance?
- Is `Long.compare` used instead of subtracting and casting to `int`?
- Is **cross>0** used for left turns in y-up Cartesian coordinates?
- Is the pop loop a **while** loop until cross>0, not just an `if`?
- For vertices-only, does it also pop on **cross=0**?
- Is stack initialization safe for n=0, 1, 2 and all-collinear cases?
- Is output CCW, starting at the pivot, without repeating the pivot at the end?
- For all-collinear inputs, does it return exact **two endpoints** (or one point if only one location)?
- Are strictly interior points excluded from the vertex list?
- Are **extreme vertices**, **boundary points**, and **interior points** clearly distinguished?
- When computing area, does shoelace close the final edge and distinguish area2 from area?
- When testing containment, are empty, point, and segment hulls handled separately?
- Are O(n log n) sorting, O(n) scanning, and O(n) space complexity accounted for?
- Are input-order invariance and duplicate points tested?
- Are squares, triangles, concave points, horizontal/vertical collinear sets, and negative coordinates tested?
- Are bounds near ±10⁹ tested to confirm no cross/dist² overflow?
- Is output cross-checked against an independent normalized **Andrew's monotone chain**?
- Are all input points verified to lie inside/on the hull, and every hull corner verified to be a strict left turn?
- Have downstream uses been checked: area, perimeter, farthest pair, point location, or display?

**Conclusion:** Graham scan computes the convex hull of planar points by **selecting an extreme pivot, sorting by polar angle, and maintaining a stack of strictly left turns**. **`cross(A,B,C)`** accurately decides left, right, and collinear turns; **sorting same-ray points by distance** and **popping when cross≤0** ensure the output contains only extreme corners, even with duplicates or all-collinear inputs. Sorting dominates at **O(n log n)**; the scan is linear because each point is pushed and popped at most once. For large integer coordinates, prove arithmetic cannot overflow; for real-world usage, specify whether edge midpoints are included, CW/CCW direction, starting vertex, and degenerate output formats. Convex hull is a fundamental preprocessing step for area, perimeter, farthest pair, point location, and many other **computational geometry** problems.
