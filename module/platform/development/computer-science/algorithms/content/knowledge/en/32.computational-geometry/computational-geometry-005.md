# Point-in-Polygon Test and Boundary Point Handling

The **point-in-polygon (PIP)** test is the problem of deciding whether a query point Q lies **inside**, **outside**, or **on the boundary** of a polygon. A solution returning only true/false easily misses the trickiest case: a point lying directly on an edge or coinciding with a vertex. In particular, ray-casting algorithms can fail at vertices if edges are double-counted, and integer geometric calculations can overflow before the programmer notices.

This lesson belongs to the **Computational Geometry** section of Computer Science Algorithms. We build an exact solution for **simple polygons** using integer coordinates and three states: `INSIDE`, `OUTSIDE`, `BOUNDARY`. The focus is on **orientation** via cross product, **point-on-segment** checks, the **ray casting / even–odd** and **winding number** rules, handling horizontal edges and vertices via **half-open** intervals, polygons with holes, closed/open boundary policies, correctness proofs, complexity, standalone Java 17+, and verification against geometric oracles.

## 1. Problem Statement and Output Contract

Given a polygon described by a sequence of vertices ordered around its boundary:

`P=(V₀,V₁,…,V_(n−1))`, with n≥3.

The i-th edge connects:

`Eᵢ=[Vᵢ,V_((i+1) mod n)]`.

The closing edge from the last vertex back to the first is **implicit**, so repeating V₀ at the end of the list is not required. The demo program accepts a closed form repeating V₀ **once** at the end and strips the trailing duplicate before processing.

Given a point `Q=(x,y)`, return:

| State | Meaning | Example for rectangle `[0,8]×[0,6]` |
| --- | --- | --- |
| `INSIDE` | Q lies in the interior, **not on the boundary** | (3,2) |
| `OUTSIDE` | Q lies in the exterior, **not on the boundary** | (9,2) |
| `BOUNDARY` | Q lies on at least one closed edge or coincides with a vertex | (8,3), (0,0) |

Clarify the policy when the final problem requires a boolean result:

- **Include boundary (closed polygon):** `containsInclusive(Q) = (location != OUTSIDE)`.
- **Exclude boundary (open interior):** `containsStrict(Q) = (location == INSIDE)`.

Both can be right depending on the specification. Returning the **three-way state first** and then mapping to boolean reduces confusion.

### Assumptions About the Polygon

The explanation and Java code assume the boundary is a **non-self-intersecting simple polygon**, meaning edges meet only at consecutive vertices to form a valid closed loop. The polygon may be **convex**, **concave**, have horizontal/vertical edges, and be listed **clockwise (CW)** or **counterclockwise (CCW)**.

**Self-intersecting** polygons like bow-ties, or polygons with **multiple rings and holes**, require additional interior definitions. Even–odd and winding rules can disagree on self-intersecting loops. The demo checks vertex count, zero-length edges, and nonzero signed area, but **does not check all edge pairs for intersection**: polygon simplicity remains an **input precondition**.

### Coordinates and Precision

The primary implementation uses **64-bit integer (`long`) coordinates**. Orientation determinants can overflow 64 bits even when all input coordinates are valid, so Java uses **`BigInteger`** to prevent overflow in subtractions or cross products. Handling floating-point data with epsilon is discussed later.

## 2. Mandatory Step Before Ray Casting: On-Segment Check

Given segment AB with:

`A=(aₓ,aᵧ)`, `B=(bₓ,bᵧ)`,

and point `Q=(qₓ,qᵧ)`.

The cross product of vectors AB and AQ is:

`cross(A,B,Q)=(bₓ−aₓ)(qᵧ−aᵧ)−(bᵧ−aᵧ)(qₓ−aₓ)`.

Meaning:

- `cross>0`: Q lies to the **left** of direction A→B.
- `cross<0`: Q lies to the **right** of direction A→B.
- `cross=0`: A, B, Q are **collinear**.

**Collinear does not mean Q lies on the segment.** With A=(0,0), B=(4,0), Q=(7,0), cross=0, yet Q lies outside segment AB.

The **necessary and sufficient** condition for Q to lie on **closed segment** AB:

`cross(A,B,Q)=0`,

and:

`min(aₓ,bₓ)≤qₓ≤max(aₓ,bₓ)`,

`min(aᵧ,bᵧ)≤qᵧ≤max(aᵧ,bᵧ)`.

This works for horizontal and vertical edges as well, and returns true when Q coincides with A or B. The program **runs `onSegment` before ray casting**, avoiding ambiguity over whether a ray passing through a vertex counts as inside or outside.

### Segment Examples

Given A=(0,0), B=(8,0):

| Q | Cross | Inside bounding box? | Conclusion |
| --- | ---: | --- | --- |
| (3,0) | 0 | Yes | On segment |
| (0,0) | 0 | Yes | Coincides with vertex |
| (8,0) | 0 | Yes | Coincides with vertex |
| (9,0) | 0 | No | Outside segment |
| (3,1) | 8 | Yes in x, differs in y | Not on segment |

### Why Use BigInteger Instead of long Multiplication?

If coordinates are `long`, `b.x - a.x` can overflow at subtraction: e.g., `Long.MAX_VALUE - Long.MIN_VALUE` does not fit in `long`. Even when differences fit, the product of two differences can exceed 64 bits.

**Wrong:**

~~~java
long dx = b.x() - a.x(); // Can overflow before multiplication.
long cross = dx * (q.y() - a.y())
        - (b.y() - a.y()) * (q.x() - a.x());
~~~

**Correct across the entire `long` coordinate range:**

~~~java
BigInteger dx = BigInteger.valueOf(b.x())
        .subtract(BigInteger.valueOf(a.x()));
BigInteger dy = BigInteger.valueOf(b.y())
        .subtract(BigInteger.valueOf(a.y()));
BigInteger qx = BigInteger.valueOf(q.x())
        .subtract(BigInteger.valueOf(a.x()));
BigInteger qy = BigInteger.valueOf(q.y())
        .subtract(BigInteger.valueOf(a.y()));

BigInteger cross = dx.multiply(qy).subtract(dy.multiply(qx));
~~~

This is an **illustrative snippet**, assuming `import java.math.BigInteger` and defined points; the full program in Section 12 uses this approach. Do not call `Math.abs(cross)` on an already-overflowed `long` expecting to fix the value.

## 3. Method 1: Horizontal Ray and the Even–Odd Rule

**Ray casting (even–odd rule)**: from Q, cast a horizontal ray infinitely to the **right**. Count how many times the ray **crosses the polygon boundary**.

- If the crossing count is **odd**: Q is inside.
- If **even**: Q is outside.
- If Q lies directly **on the boundary**: return `BOUNDARY`, without using parity.

Intuition: starting far outside the polygon, each boundary crossing of a simple polygon toggles between outside and inside. Scanning rightward from Q, an odd crossing count means Q started inside; an even count means Q started outside.

### A Rectangle Example

~~~text
(0,6) +----------------------+ (8,6)
      |                      |
      |       Q(3,2) *------>+---------- ray to the right
      |                      |
(0,0) +----------------------+ (8,0)
~~~

Q=(3,2) has exactly one rightward ray crossing with edge x=8 ⇒ `INSIDE`. Q=(9,2) is to the right of the rectangle: the ray crosses zero edges ⇒ `OUTSIDE`.

**Complications:** the ray can pass through a **vertex**, an edge can lie **horizontally along the ray**, and a line crossing can lie to the **left of Q**. A correct algorithm must avoid double-counting or counting crossings in the wrong direction.

## 4. Half-Open Interval Rule to Avoid Vertex Double-Counting

Consider edge AB. We treat the edge as a candidate ray crossing only when Q's y-coordinate lies in a **half-open** interval between the edge's two endpoints:

- **Upward edge:** `aᵧ≤qᵧ<bᵧ`.
- **Downward edge:** `bᵧ≤qᵧ<aᵧ`.

In general:

`min(aᵧ,bᵧ)≤qᵧ<max(aᵧ,bᵧ)`.

Because **the lower endpoint is included and the upper endpoint is excluded**, a shared vertex is never counted twice when two adjacent edges meet at the ray's height. For a horizontal edge, min=max, so no y satisfies the inequality; horizontal edges **never flip parity**, though they **are still checked for BOUNDARY first**.

### Checking If the Crossing Is to the Right Without Floating Point

If the edge crosses the horizontal line y=qᵧ, the theoretical crossing x-coordinate is:

`x_intersection = aₓ + (qᵧ−aᵧ)(bₓ−aₓ)/(bᵧ−aᵧ)`.

Conceptually, we want to count a crossing when `x_intersection>qₓ`.

Instead of floating-point division or rounding, use the **sign of cross**:

- If the edge is **upward**, the crossing is to the **right of Q** when `cross(A,B,Q)>0`.
- If the edge is **downward**, the crossing is to the **right of Q** when `cross(A,B,Q)<0`.

You can verify this with upward vertical edge A=(8,0), B=(8,6), Q=(3,2): vector cross gives `(0)(2)−(6)(−5)=30>0`, and the crossing x=8 is indeed to the right of 3. Reversing the edge direction flips cross and flips the corresponding condition.

**If cross=0 and Q is within the edge's y-range**, Q lies on the edge's line and, because qᵧ lies between its endpoints, Q lies on the **segment**: `onSegment` already returned `BOUNDARY` earlier. Thus the parity-toggle step only needs strict inequalities >0 or <0.

### Boundary-Exact Even–Odd Pseudocode

~~~text
LOCATE_EVEN_ODD(P, Q):
    parity = 0
    for every directed edge A->B of P:
        if ON_SEGMENT(A, B, Q):
            return BOUNDARY

        up = A.y <= Q.y < B.y
        down = B.y <= Q.y < A.y

        if up and CROSS(A, B, Q) > 0:
            parity = parity XOR 1
        else if down and CROSS(A, B, Q) < 0:
            parity = parity XOR 1

    return INSIDE if parity == 1 else OUTSIDE
~~~

Here `XOR 1` toggles 0→1 and 1→0. There is no need to store the total crossing count if only parity is required.

**Key detail:** do not check `Q.x≤x_intersection` in double, since Q directly on the boundary was already handled. In the parity step, we only count **crossings strictly to the right** using exact integer signs.

## 5. Why Horizontal Edges and Vertices Break Naive Solutions

### 5.1. Horizontal Edge Lying on the Ray

Consider a rectangle with bottom edge y=0 and Q=(3,0). If code counts a "horizontal edge overlapping the ray" as multiple crossings or skips boundary checking, results become erratic.

Correct approach:

1. Check if Q lies on the bottom edge: if yes ⇒ `BOUNDARY`.
2. **Do not** feed Q into the ray-counting step afterward.
3. For Q at y=0 **outside** the bottom segment, `onSegment` is false; the horizontal edge does not affect parity, and the two vertical edges are handled consistently by the half-open rule.

### 5.2. Ray Passing Through a Vertex

When the ray shares the same y as a vertex, both adjacent edges would be considered if a closed `minY≤qY≤maxY` check were used on both sides. The **half-open** interval guarantees a consistent rule at every vertex.

Miscounting at vertices is why many PIP implementations become unstable for points right at or near a vertex height.

### 5.3. Query Coinciding with a Vertex

Q=Vᵢ is **BOUNDARY** whether the two adjacent edges form a concave or convex angle. Do not let ray casting decide this case; use `onSegment` at the start of each edge.

### 5.4. Reflex (Concave) Vertices

Consider an L-shaped polygon:

~~~text
(0,6) +----+ (2,6)
      |    |
      |    |    cutout region is OUTSIDE
(0,2) |    +------------> (6,2)
      |                   |
(0,0) +-------------------+ (6,0)
~~~

Its vertices can be listed as:

`[(0,0),(6,0),(6,2),(2,2),(2,6),(0,6)]`.

Point (4,4) lies **inside the overall polygon's bounding box** yet **outside** the L-shape. Point (2,2) right on the reflex vertex is `BOUNDARY`. Point (2,4) on the vertical edge of the notch is also `BOUNDARY`.

This is a counterexample to approaches that check only the polygon's **bounding box** or assume every polygon is convex.

## 6. Method 2: Winding Number

The **winding number** method counts signed crossings of the boundary across the rightward horizontal ray:

- On an upward edge with Q to the **left** (`cross>0`): `winding++`.
- On a downward edge with Q to the **right** (`cross<0`): `winding--`.
- Point on boundary: return `BOUNDARY` immediately.
- At the end: `winding≠0` ⇒ inside; `winding=0` ⇒ outside.

Pseudocode:

~~~text
LOCATE_WINDING(P, Q):
    winding = 0

    for every directed edge A->B:
        if ON_SEGMENT(A, B, Q): return BOUNDARY

        if A.y <= Q.y < B.y and CROSS(A,B,Q) > 0:
            winding += 1
        else if B.y <= Q.y < A.y
                and CROSS(A,B,Q) < 0:
            winding -= 1

    return INSIDE if winding != 0 else OUTSIDE
~~~

For a **simple polygon**, inside/outside from winding and even–odd **agree**, even if vertex order is reversed between CW and CCW. Reversing direction negates the winding number, but `winding≠0` remains unchanged.

For **self-intersecting loops**, the two rules can differ:

- Even–odd: inside/outside determined by crossing count modulo 2.
- Nonzero winding: checks whether the total signed winding count is nonzero.

So if an application processes complex self-intersecting shapes, it must specify a **fill rule**. The code here guarantees agreement between both methods only on **valid simple polygons**.

### Comparing the Two Methods

| Property | Even–odd | Winding number |
| --- | --- | --- |
| Core idea | Count crossings mod 2 | Add/subtract by edge direction |
| Needs cross orientation | Yes, to test rightward crossings accurately | Yes, to determine side and sign |
| Needs separate BOUNDARY handling | Yes | Yes |
| On simple polygons | Exact, independent of vertex orientation | Exact, independent of vertex orientation when checking !=0 |
| On self-intersecting loops | Even–odd fill rule | Nonzero winding rule |
| Complexity | O(n) | O(n) |

## 7. Correctness Proof for Simple Polygons

Assume P is a closed simple polygon, Q is not on the boundary, and orientations are computed accurately.

**Step 1: Boundary check is complete.** Every point on the boundary lies on at least one closed edge `[Vᵢ,V_(i+1)]`. `onSegment` checks both collinearity and coordinate intervals, so it detects all and only such points. If Q satisfies it, `BOUNDARY` is returned before any ray counting.

**Step 2: Half-open intervals give consistent crossing counts.** For a horizontal ray not overlapping any edge, crossings through edge interiors are counted once. At a vertex height, `minY≤qY<maxY` consistently selects the lower end and excludes the upper end, preventing double-counting across adjacent edges. Horizontal edges never alter parity when Q is not on the boundary.

**Step 3: Cross sign accurately identifies crossings to the right.** For non-horizontal edges satisfying the y condition, cross is the determinant, and checking its sign by upward/downward direction is equivalent to `x_intersection>q.x`, without needing division.

**Step 4: Parity decides inside/outside.** Far to the right, a point is OUTSIDE. Across a simple closed curve, each boundary crossing toggles outside↔inside. After an odd number of crossings we are inside; after an even number we are outside. Hence ray casting returns `INSIDE` and `OUTSIDE` accurately.

**Step 5: Winding is also correct.** For directed edges, the signed sum of horizontal ray crossings represents the winding number of the boundary around Q. For a simple polygon, exterior points have winding 0, while interior points have winding +1 or −1 depending on traversal direction. Thus `winding≠0` produces the exact same classification as parity.

**Conclusion:** for a valid simple polygon with integer coordinates, the algorithm returns the exact state among the three, including horizontal edges, reflex vertices, and reversed vertex orderings. Using BigInteger ensures cross signs cannot be corrupted by overflow.

## 8. Bounding Box: Proper Optimization Role, Not a Full Algorithm

Before scanning n edges, one can compute:

`minX,maxX,minY,maxY`.

If:

`q.x<minX`, `q.x>maxX`, `q.y<minY`, or `q.y>maxY`,

then Q is definitely **outside** the polygon. This is an O(1) fast-rejection check after O(n) preprocessing.

However, **a point inside the bounding box is not necessarily inside the polygon**, especially for concave polygons. For example, Q=(4,4) of the L-shape lies inside box [0,6]×[0,6] yet is OUTSIDE.

If bounding-box preprocessing is used, `onSegment`/ray casting is still required for points not rejected. A Polygon object can cache its bounding box to speed up many distant queries without changing the core geometric logic.

## 9. Polygons with Holes: Multi-Ring Classification

A polygon with **holes** is typically represented by:

- One outer ring.
- Zero or more hole rings lying strictly inside the outer ring.
- Non-self-intersecting rings that do not touch or cross each other; holes are non-nested in this lesson's simple model.

One way to locate Q:

1. Classify Q against the **outer ring**.
2. If OUTSIDE the outer ring ⇒ OUTSIDE the region.
3. If BOUNDARY of the outer ring ⇒ BOUNDARY of the region.
4. If INSIDE the outer ring, check each hole:
   - If BOUNDARY of a hole ⇒ BOUNDARY of the region.
   - If INSIDE a hole ⇒ OUTSIDE the region (since the point lies inside the cutout).
5. If not in any hole ⇒ INSIDE.

Example:

~~~text
Outer: square [0,12] x [0,12]
Hole:  square [4,8] x [4,8]

Q=(2,2)   -> INSIDE
Q=(6,6)   -> OUTSIDE (inside hole)
Q=(4,6)   -> BOUNDARY (hole edge)
Q=(12,6)  -> BOUNDARY (outer edge)
Q=(13,6)  -> OUTSIDE
~~~

In this model, hole rings are not required to have opposite orientation to the outer ring, because we **subtract hole regions explicitly**. In GIS formats or nonzero fill rules, ring orientation can carry semantic meaning; always follow the chosen data standard.

The Java method `locateWithHoles` implements the model above and **does not** validate whether hole rings are valid, nested, or intersecting. If inputs violate the disjoint-holes-inside-outer structure, this is not a general multi-region/self-intersecting solver.

## 10. Convex Polygons and Query Optimization

A **convex** polygon has the property that the segment connecting any two points in the region lies entirely inside the region. For a convex polygon listed consistently CW or CCW, half-plane checks can use cross signs:

- For CCW, a point lies inside or on the boundary if it is **not to the right of any directed edge**.
- For CW, flip the sign.
- Points on **actual edge segments** must still be separated from points on extended lines.

Scanning all edges is still O(n). If a convex polygon's vertices are ordered and there are many queries, **binary search over fan sectors** from one fixed vertex achieves O(log n) per query after preprocessing. That approach requires careful handling of boundary checks, the first/last fan edges, and winding direction.

**Do not apply the same-side half-plane check to concave polygons**: in the L-shape, an INSIDE point can lie "to the right" of some extended edge lines while still inside the shape. Ray casting and winding handle concave polygons properly.

## 11. Complexity, Coordinate Systems, and Numerical Stability

### Edge-Count Complexity

For an n-edge polygon:

- Even–odd classification: **O(n)** edge checks, O(1) counter.
- Winding classification: **O(n)** edge checks, O(1) counter.
- Storing `List<Point>` for the polygon: **O(n)** space.
- With h holes totaling e edges and an n-edge outer ring: **O(n+e)** per query in the worst case.

In Java, `BigInteger` allocates temporary objects for exact orientation. Because inputs are 64-bit `long`, coordinate differences and cross values have bit lengths bounded by a constant (not arbitrary unbounded bits), so in a fixed-width model each orientation has bounded cost. When extending to arbitrary-length BigInteger coordinates, **bit complexity** must be factored in rather than treating multiplication as O(1).

### Many Query Points

With q query points, scanning n edges per query takes O(qn). Options include:

- Bounding-box preprocessing to reject distant points quickly.
- Spatial data structures (grid, spatial index, R-tree, trapezoidal decomposition / point-location structures) depending on data and query count.
- If the polygon is always convex, O(log n) fan binary search.

Acceleration structures must preserve the exact BOUNDARY policy. Never skip edge checks because a point "looks close/far" when exactness is required.

### Floating-Point Coordinates and Epsilon

If coordinates come from GPS, CAD, or line intersections, they may be floating-point numbers. Computing cross in `double` can suffer rounding errors. You must clarify:

- Are we checking **exact mathematical coincidence** or **near-boundary within a tolerance**?
- What are the units of epsilon (coordinate units, distance to segment, or squared-unit cross product)?
- Should tolerance depend on coordinate magnitude and edge length?
- Are **adaptive/exact predicates** needed instead of `double`?

**Mistake:** checking `Math.abs(cross)<=1e-9` for every edge without normalizing by edge length. Cross scales proportionally with edge length; the same geometric distance can produce vastly different cross magnitudes.

For floating-point point-to-segment checks, the standard approach computes Euclidean distance from Q to segment AB, clamping projection parameter t to [0,1], and compares against a domain-defined **distance tolerance**. For ray casting, near-degenerate orientations require consistent rules; otherwise inconsistencies appear right near vertices.

The main implementation uses **exact integers**, so no epsilon is applied and no arbitrary "near-boundary" decisions are made. For geographic latitude/longitude coordinates, consider **spherical geometry, meridians, projections, poles, and the antimeridian**; applying planar polygon checks directly may violate the geographic model. This lesson covers the Euclidean plane.

## 12. Standalone Java 17+: Ray Casting, Winding, and Holes

Save as **`PointInPolygonBoundaryDemo.java`** and compile on JDK 17+.

Contract:

- `Point(long x,long y)`: integer point.
- `Polygon`: list of n vertices of a **simple ring**. Repeating the first vertex at the end is optional; the constructor strips the trailing duplicate. Rejects fewer than 3 vertices, zero-length edges, and zero signed area. **Does not check all pairs for self-intersection**.
- `Location`: `INSIDE` / `OUTSIDE` / `BOUNDARY`.
- `onSegment`: **exact** point-on-segment test using BigInteger.
- `locateEvenOdd` and `locateWinding`: two classifiers sharing the same contract.
- `locateWithHoles`: outer ring + list of disjoint holes inside outer, using cutout semantics.
- `analyticRectangle`, `analyticRightTriangle`: independent geometric-inequality oracles that do not call either PIP algorithm.
- `randomCheck`: tests 300 rectangles × 50 points = **15,000 queries**, plus 300 right triangles × 30 points = **9,000 queries**. Every query compares both even–odd and winding against the geometric oracle.
- `main`: prints sample cases on edges, vertices, concave polygon, CW order, holes, extreme `long` coordinates, and degenerate input rejections.

### Complete Source Code

~~~java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;
import java.util.Random;

public class PointInPolygonBoundaryDemo {
    record Point(long x, long y) {}

    enum Location {
        INSIDE, OUTSIDE, BOUNDARY
    }

    static final class Polygon {
        final List<Point> vertices;

        Polygon(List<Point> input) {
            Objects.requireNonNull(input, "vertices");
            List<Point> v = new ArrayList<>(input);
            for (Point p : v) Objects.requireNonNull(p, "vertex");

            // Accept optional repeated first vertex at the end.
            if (v.size() > 1 &&
                    v.get(0).equals(v.get(v.size() - 1))) {
                v.remove(v.size() - 1);
            }
            if (v.size() < 3) {
                throw new IllegalArgumentException(
                        "At least three distinct vertices required");
            }

            BigInteger twiceArea = BigInteger.ZERO;
            for (int i = 0; i < v.size(); i++) {
                Point a = v.get(i);
                Point b = v.get((i + 1) % v.size());
                if (a.equals(b)) {
                    throw new IllegalArgumentException(
                            "Zero-length polygon edge");
                }
                twiceArea = twiceArea.add(
                        bi(a.x()).multiply(bi(b.y()))
                        .subtract(
                            bi(b.x()).multiply(bi(a.y()))));
            }
            if (twiceArea.signum() == 0) {
                throw new IllegalArgumentException(
                        "Zero signed area polygon");
            }

            // Caller must supply a SIMPLE polygon.
            // This constructor does not check every edge pair.
            vertices = List.copyOf(v);
        }
    }

    static BigInteger bi(long x) {
        return BigInteger.valueOf(x);
    }

    static Polygon polygon(long... coordinates) {
        if (coordinates.length < 6 ||
                (coordinates.length & 1) != 0) {
            throw new IllegalArgumentException(
                    "Expected at least 3 (x,y) pairs");
        }
        List<Point> points = new ArrayList<>();
        for (int i = 0; i < coordinates.length; i += 2) {
            points.add(new Point(
                    coordinates[i], coordinates[i + 1]));
        }
        return new Polygon(points);
    }

    static Polygon reverse(Polygon p) {
        List<Point> reversed = new ArrayList<>(p.vertices);
        Collections.reverse(reversed);
        return new Polygon(reversed);
    }

    static BigInteger cross(Point a, Point b, Point q) {
        BigInteger dx = bi(b.x()).subtract(bi(a.x()));
        BigInteger dy = bi(b.y()).subtract(bi(a.y()));
        BigInteger qx = bi(q.x()).subtract(bi(a.x()));
        BigInteger qy = bi(q.y()).subtract(bi(a.y()));
        return dx.multiply(qy).subtract(dy.multiply(qx));
    }

    static boolean onSegment(Point a, Point b, Point q) {
        if (cross(a, b, q).signum() != 0) return false;
        return Math.min(a.x(), b.x()) <= q.x()
                && q.x() <= Math.max(a.x(), b.x())
                && Math.min(a.y(), b.y()) <= q.y()
                && q.y() <= Math.max(a.y(), b.y());
    }

    static Location locateEvenOdd(Polygon polygon, Point q) {
        Objects.requireNonNull(q, "query");
        List<Point> v = polygon.vertices;
        int parity = 0;

        for (int i = 0; i < v.size(); i++) {
            Point a = v.get(i);
            Point b = v.get((i + 1) % v.size());

            if (onSegment(a, b, q)) return Location.BOUNDARY;

            boolean upward = a.y() <= q.y()
                    && q.y() < b.y();
            boolean downward = b.y() <= q.y()
                    && q.y() < a.y();

            if (upward || downward) {
                int sign = cross(a, b, q).signum();
                if ((upward && sign > 0) ||
                        (downward && sign < 0)) {
                    parity ^= 1;
                }
            }
        }

        return parity == 1 ? Location.INSIDE : Location.OUTSIDE;
    }

    static Location locateWinding(Polygon polygon, Point q) {
        Objects.requireNonNull(q, "query");
        List<Point> v = polygon.vertices;
        int winding = 0;

        for (int i = 0; i < v.size(); i++) {
            Point a = v.get(i);
            Point b = v.get((i + 1) % v.size());

            if (onSegment(a, b, q)) return Location.BOUNDARY;

            boolean upward = a.y() <= q.y()
                    && q.y() < b.y();
            boolean downward = b.y() <= q.y()
                    && q.y() < a.y();

            if (upward || downward) {
                int sign = cross(a, b, q).signum();
                if (upward && sign > 0) winding++;
                else if (downward && sign < 0) winding--;
            }
        }

        return winding != 0 ? Location.INSIDE
                : Location.OUTSIDE;
    }

    static Location locateWithHoles(
            Polygon outer, List<Polygon> holes, Point q) {
        Objects.requireNonNull(holes, "holes");
        Location boundaryOrOuter = locateEvenOdd(outer, q);
        if (boundaryOrOuter != Location.INSIDE)
            return boundaryOrOuter;

        for (Polygon hole : holes) {
            Location inHole = locateEvenOdd(hole, q);
            if (inHole == Location.BOUNDARY)
                return Location.BOUNDARY;
            if (inHole == Location.INSIDE)
                return Location.OUTSIDE;
        }
        return Location.INSIDE;
    }

    static boolean containsInclusive(Location location) {
        return location != Location.OUTSIDE;
    }

    static boolean containsStrict(Location location) {
        return location == Location.INSIDE;
    }

    static void show(String name, Polygon p, Point q) {
        Location parity = locateEvenOdd(p, q);
        Location winding = locateWinding(p, q);
        if (parity != winding) {
            throw new AssertionError("PIP methods disagree: " + name);
        }
        System.out.println(name + " (" + q.x() + "," + q.y()
                + ") evenOdd=" + parity
                + " winding=" + winding);
    }

    static void showRegion(
            String name, Polygon outer, Polygon hole, Point q) {
        Location actual = locateWithHoles(
                outer, List.of(hole), q);
        System.out.println(name + " (" + q.x() + "," + q.y()
                + ")=" + actual);
    }

    // Independent closed-rectangle oracle, including boundary.
    static Location analyticRectangle(
            long x0, long y0, long x1, long y1, Point q) {
        if (q.x() < x0 || q.x() > x1 ||
                q.y() < y0 || q.y() > y1) {
            return Location.OUTSIDE;
        }
        if (q.x() == x0 || q.x() == x1 ||
                q.y() == y0 || q.y() == y1) {
            return Location.BOUNDARY;
        }
        return Location.INSIDE;
    }

    // Independent oracle for triangle (0,0), (w,0), (0,h).
    // The test chooses w,h positive and small enough for long.
    static Location analyticRightTriangle(
            long w, long h, Point q) {
        if (q.x() < 0 || q.y() < 0)
            return Location.OUTSIDE;
        long weighted = q.x() * h + q.y() * w;
        long limit = w * h;
        if (weighted > limit)
            return Location.OUTSIDE;
        if (q.x() == 0 || q.y() == 0 ||
                weighted == limit) {
            return Location.BOUNDARY;
        }
        return Location.INSIDE;
    }

    static void check(
            Polygon polygon, Point q, Location expected) {
        Location parity = locateEvenOdd(polygon, q);
        Location winding = locateWinding(polygon, q);
        if (parity != expected || winding != expected) {
            throw new AssertionError("Point classification mismatch");
        }
    }

    static void randomCheck() {
        Random random = new Random(2026L);

        // Rectangle oracle: arbitrary positions and either order.
        int rectangleQueries = 0;
        for (int test = 0; test < 300; test++) {
            long x0 = random.nextInt(61) - 30L;
            long y0 = random.nextInt(61) - 30L;
            long width = 1L + random.nextInt(20);
            long height = 1L + random.nextInt(20);
            long x1 = x0 + width;
            long y1 = y0 + height;

            Polygon box = polygon(
                    x0, y0, x1, y0, x1, y1, x0, y1);
            if ((test & 1) != 0) box = reverse(box);

            for (int t = 0; t < 50; t++) {
                long x = x0 - 2L +
                        random.nextInt((int) width + 5);
                long y = y0 - 2L +
                        random.nextInt((int) height + 5);
                Point q = new Point(x, y);
                check(box, q,
                        analyticRectangle(x0, y0, x1, y1, q));
                rectangleQueries++;
            }
        }
        System.out.println("rectangleCheck=PASS ("
                + rectangleQueries + " points)");

        // Independent linear-inequality triangle oracle.
        int triangleQueries = 0;
        for (int test = 0; test < 300; test++) {
            long w = 2L + random.nextInt(30);
            long h = 2L + random.nextInt(30);
            Polygon triangle = polygon(
                    0, 0, w, 0, 0, h);
            if ((test & 1) != 0)
                triangle = reverse(triangle);

            for (int t = 0; t < 30; t++) {
                long x = -2L +
                        random.nextInt((int) w + 5);
                long y = -2L +
                        random.nextInt((int) h + 5);
                Point q = new Point(x, y);
                check(triangle, q,
                        analyticRightTriangle(w, h, q));
                triangleQueries++;
            }
        }
        System.out.println("triangleCheck=PASS ("
                + triangleQueries + " points)");
    }

    public static void main(String[] args) {
        Polygon rectangle = polygon(
                0, 0, 8, 0, 8, 6, 0, 6);

        show("rectInside", rectangle, new Point(3, 2));
        show("rectOutside", rectangle, new Point(9, 2));
        show("rectRightEdge", rectangle, new Point(8, 3));
        show("rectVertex", rectangle, new Point(0, 0));
        show("rectTopEdge", rectangle, new Point(3, 6));
        show("rectNearTopInside",
                rectangle, new Point(3, 5));
        show("rectNearTopOutside",
                rectangle, new Point(3, 7));
        show("rectBottomEdge", rectangle, new Point(3, 0));
        show("rectLeftOutside",
                rectangle, new Point(-1, 0));

        Polygon concave = polygon(
                0, 0, 6, 0, 6, 2, 2, 2, 2, 6, 0, 6);
        show("concaveLeft", concave, new Point(1, 5));
        show("concaveBottom", concave, new Point(5, 1));
        show("concaveNotch", concave, new Point(4, 4));
        show("concaveReflexVertex",
                concave, new Point(2, 2));
        show("concaveVerticalEdge",
                concave, new Point(2, 4));
        show("concaveHorizontalEdge",
                concave, new Point(4, 2));

        Polygon triangle = polygon(0, 0, 6, 0, 3, 6);
        show("triangleInside", triangle, new Point(3, 2));
        show("triangleSlopeEdge",
                triangle, new Point(1, 2));
        show("triangleTop", triangle, new Point(3, 6));
        show("triangleOutside",
                triangle, new Point(6, 6));

        Polygon cw = reverse(rectangle);
        show("clockwiseInside", cw, new Point(3, 2));
        show("clockwiseEdge", cw, new Point(8, 3));

        Polygon outer = polygon(
                0, 0, 12, 0, 12, 12, 0, 12);
        Polygon hole = polygon(4, 4, 8, 4, 8, 8, 4, 8);
        showRegion("regionCore",
                outer, hole, new Point(2, 2));
        showRegion("regionHole",
                outer, hole, new Point(6, 6));
        showRegion("regionHoleEdge",
                outer, hole, new Point(4, 6));
        showRegion("regionHoleVertex",
                outer, hole, new Point(4, 4));
        showRegion("regionOuterEdge",
                outer, hole, new Point(12, 6));
        showRegion("regionOutside",
                outer, hole, new Point(13, 6));

        Polygon extreme = polygon(
                Long.MIN_VALUE, Long.MIN_VALUE,
                Long.MAX_VALUE, Long.MIN_VALUE,
                Long.MAX_VALUE, Long.MAX_VALUE,
                Long.MIN_VALUE, Long.MAX_VALUE);
        show("extremeCenter", extreme, new Point(0, 0));
        show("extremeCorner", extreme,
                new Point(Long.MIN_VALUE, Long.MIN_VALUE));
        System.out.println("extremeCrossBits="
                + cross(
                    extreme.vertices.get(0),
                    extreme.vertices.get(1),
                    extreme.vertices.get(2)).bitLength());

        Location boundary =
                locateEvenOdd(rectangle, new Point(8, 3));
        System.out.println("boundaryPolicy inclusive="
                + containsInclusive(boundary)
                + " strict=" + containsStrict(boundary));

        // Optional duplicated closing vertex is accepted.
        Polygon closed = polygon(
                0, 0, 8, 0, 8, 6, 0, 6, 0, 0);
        check(closed, new Point(3, 2), Location.INSIDE);
        System.out.println("closedRing=PASS");

        try {
            polygon(0, 0, 1, 1, 2, 2);
            throw new AssertionError(
                    "Collinear polygon must be rejected");
        } catch (IllegalArgumentException expected) {
            System.out.println("collinearRing=rejected");
        }

        try {
            polygon(0, 0, 2, 0, 2, 0, 0, 2);
            throw new AssertionError(
                    "Zero-length edge must be rejected");
        } catch (IllegalArgumentException expected) {
            System.out.println("duplicateEdge=rejected");
        }

        randomCheck();
    }
}
~~~

### Compile and Run

~~~bash
javac -encoding UTF-8 PointInPolygonBoundaryDemo.java
java PointInPolygonBoundaryDemo
~~~

**Exact expected output:**

~~~text
rectInside (3,2) evenOdd=INSIDE winding=INSIDE
rectOutside (9,2) evenOdd=OUTSIDE winding=OUTSIDE
rectRightEdge (8,3) evenOdd=BOUNDARY winding=BOUNDARY
rectVertex (0,0) evenOdd=BOUNDARY winding=BOUNDARY
rectTopEdge (3,6) evenOdd=BOUNDARY winding=BOUNDARY
rectNearTopInside (3,5) evenOdd=INSIDE winding=INSIDE
rectNearTopOutside (3,7) evenOdd=OUTSIDE winding=OUTSIDE
rectBottomEdge (3,0) evenOdd=BOUNDARY winding=BOUNDARY
rectLeftOutside (-1,0) evenOdd=OUTSIDE winding=OUTSIDE
concaveLeft (1,5) evenOdd=INSIDE winding=INSIDE
concaveBottom (5,1) evenOdd=INSIDE winding=INSIDE
concaveNotch (4,4) evenOdd=OUTSIDE winding=OUTSIDE
concaveReflexVertex (2,2) evenOdd=BOUNDARY winding=BOUNDARY
concaveVerticalEdge (2,4) evenOdd=BOUNDARY winding=BOUNDARY
concaveHorizontalEdge (4,2) evenOdd=BOUNDARY winding=BOUNDARY
triangleInside (3,2) evenOdd=INSIDE winding=INSIDE
triangleSlopeEdge (1,2) evenOdd=BOUNDARY winding=BOUNDARY
triangleTop (3,6) evenOdd=BOUNDARY winding=BOUNDARY
triangleOutside (6,6) evenOdd=OUTSIDE winding=OUTSIDE
clockwiseInside (3,2) evenOdd=INSIDE winding=INSIDE
clockwiseEdge (8,3) evenOdd=BOUNDARY winding=BOUNDARY
regionCore (2,2)=INSIDE
regionHole (6,6)=OUTSIDE
regionHoleEdge (4,6)=BOUNDARY
regionHoleVertex (4,4)=BOUNDARY
regionOuterEdge (12,6)=BOUNDARY
regionOutside (13,6)=OUTSIDE
extremeCenter (0,0) evenOdd=INSIDE winding=INSIDE
extremeCorner (-9223372036854775808,-9223372036854775808) evenOdd=BOUNDARY winding=BOUNDARY
extremeCrossBits=128
boundaryPolicy inclusive=true strict=false
closedRing=PASS
collinearRing=rejected
duplicateEdge=rejected
rectangleCheck=PASS (15000 points)
triangleCheck=PASS (9000 points)
~~~

### Interpreting the Output

**rectInside / rectOutside:** the rightward ray crosses one edge or zero edges respectively; both algorithms agree.

**rectRightEdge / rectVertex / rectTopEdge / rectBottomEdge:** points on vertical edges, horizontal edges, or coinciding with vertices must be **BOUNDARY**, independent of ray-counting behavior.

**rectNearTopInside / rectNearTopOutside:** shifting y by one unit around the top edge flips the result from INSIDE to OUTSIDE; only points right on y=6 are BOUNDARY.

**rectLeftOutside:** although Q shares the y-coordinate of the extended bottom edge, its x lies outside [0,8], yielding OUTSIDE. This tests against the mistake of treating `cross=0` as on-edge without checking the segment's bounding box.

**concaveLeft / concaveBottom:** both arms of the L-shape are recognized as INSIDE.

**concaveNotch:** Q=(4,4) lies inside the L-shape's bounding box yet outside the actual polygon, hence OUTSIDE.

**concaveReflexVertex / concaveVerticalEdge / concaveHorizontalEdge:** the reflex vertex and both edges forming the notch are labeled BOUNDARY.

**triangleSlopeEdge:** Q=(1,2) lies directly on the slanted edge from (0,0) to (3,6), giving BOUNDARY; checking only horizontal/vertical edges is insufficient.

**clockwiseInside / clockwiseEdge:** reversing vertex order does not alter geometric position or classification.

**regionCore / regionHole:** a point inside the outer ring yet inside the hole must be OUTSIDE; a point on the hole boundary is BOUNDARY.

**extremeCenter / extremeCorner:** exact even for coordinates at `Long.MIN_VALUE` and `Long.MAX_VALUE`; `BigInteger` prevents coordinate-difference overflow. The cross value of the first three vertices uses **128 bits**, far beyond signed `long`.

**boundaryPolicy:** BOUNDARY maps to true under the **inclusive** policy and false under the **strict** policy.

**closedRing:** the program accepts a ring with a repeated starting vertex at the end by stripping the extra trailing element before checking edges.

**collinearRing / duplicateEdge:** rejects completely collinear polygons or zero-length edges instead of pretending those degenerate inputs form valid 2D regions.

**rectangleCheck / triangleCheck:** 24,000 queries are checked against two independent geometric conditions: rectangle using x/y bounds, and right triangle using linear inequality of the hypotenuse. Both even–odd and winding must match the oracle on every point. The tests deliberately alternate CW/CCW and cover interior, exterior, and edge points.

### Scope of Verification

Randomized testing helps catch bugs in half-open y conditions, cross signs, vertex handling, vertex ordering, and boundary cases. However, this test suite does not prove support for self-intersecting polygons, invalid hole rings, or spherical geometry. Those cases lie **outside the stated contract**.

## 13. Common Implementation Mistakes

1. Returning only a boolean without stating whether boundary points count as inside or outside.
2. Checking the bounding box and immediately returning INSIDE for everything inside the box.
3. Forgetting to test point-on-segment before counting ray crossings.
4. Checking `cross=0` and returning BOUNDARY even when Q lies outside the segment on the extended line.
5. Forgetting the closing edge from the last vertex back to the first.
6. Using closed intervals on both y-endpoints, double-counting at vertices.
7. Using open intervals on both y-endpoints, missing necessary crossings at vertices.
8. Computing the crossing x via integer division, truncating and flipping parity incorrectly.
9. Computing the crossing x in double and assuming exactness for large `long` coordinates.
10. Counting a crossing to the **left** of Q as if it were to the right.
11. Using the same cross sign for both upward and downward edges.
12. Letting horizontal edges affect parity when Q is not on the boundary.
13. Skipping horizontal edges when checking BOUNDARY.
14. Forgetting exact vertex coincidence checks.
15. Treating a reflex vertex as outside when Q lands directly on it.
16. Assuming every point in a concave polygon's bounding box is INSIDE.
17. Applying convex-polygon half-plane tests to a concave polygon.
18. Not checking CW/CCW and assuming winding is always positive.
19. Checking `winding>0` instead of `winding!=0`, failing on CW polygons.
20. Assuming even–odd and nonzero winding always agree on self-intersecting loops.
21. Accepting zero-length edges with duplicate endpoints as valid boundary edges without a clear policy.
22. Accepting n<3 as a polygon with non-empty interior.
23. Checking only nonzero signed area and claiming that proves polygon simplicity.
24. Computing cross in `int`, overflowing even on moderate coordinates.
25. Computing cross in `long` while forgetting `long` subtraction can overflow **before** multiplication.
26. Mixing arbitrary epsilons into exact conditions without defining a distance metric.
27. Using a fixed `abs(cross)<=epsilon` for all edges even though cross units scale with edge length.
28. Confusing planar coordinates with spherical latitude/longitude.
29. Checking only the outer ring when holes exist, wrongly classifying points inside holes.
30. Guessing hole semantics from ring orientation without knowing the format's fill rule.
31. Failing to distinguish points **on a hole boundary** from points **inside a hole**.
32. Testing only rectangles and never testing concave L-shapes.
33. Testing only points far from edges, skipping exact horizontal/vertical edges and vertices.
34. Testing only CCW order without reversing to CW.
35. Relying on a single random seed without deterministic boundary test cases.
36. Failing to test negative coordinates or data-type extremes.
37. Not normalizing or handling repeated first/last vertices according to the contract.
38. Using an off-by-one vertex index that drops the last edge or reads out of bounds.
39. Casting rays from boundary points without classifying BOUNDARY first, making results depend on crossing conventions.
40. Labeling INSIDE/OUTSIDE on self-intersecting shapes without defining a fill rule.

## 14. Exercises with Solutions

**Exercise 1.** On rectangle `[0,8]×[0,6]`, where is Q=(3,2)? **Answer:** INSIDE.

**Exercise 2.** Same shape, Q=(8,3)? **Answer:** BOUNDARY because it lies on the right edge.

**Exercise 3.** Where is Q=(0,0)? **Answer:** BOUNDARY because it coincides with a vertex.

**Exercise 4.** Where is Q=(9,2)? **Answer:** OUTSIDE.

**Exercise 5.** Where is Q=(3,6)? **Answer:** BOUNDARY on the upper horizontal edge.

**Exercise 6.** Q=(-1,0) gives cross=0 with the bottom line; is it on the bottom edge? **Answer:** No, because x is outside [0,8]; OUTSIDE.

**Exercise 7.** Orientation formula for A, B, Q? **Answer:** `(bₓ−aₓ)(qᵧ−aᵧ)−(bᵧ−aᵧ)(qₓ−aₓ)`.

**Exercise 8.** Is cross=0 enough to conclude onSegment? **Answer:** No, Q must also be checked inside the segment's bounding box.

**Exercise 9.** Why handle BOUNDARY before ray casting? **Answer:** A ray passing through a boundary point lacks a stable even/odd crossing definition; on-segment checking is exact.

**Exercise 10.** y-condition for an upward edge? **Answer:** `aᵧ≤qᵧ<bᵧ`.

**Exercise 11.** y-condition for a downward edge? **Answer:** `bᵧ≤qᵧ<aᵧ`.

**Exercise 12.** Why is the half-open condition useful? **Answer:** It prevents double-counting a crossing at a shared vertex.

**Exercise 13.** For an upward edge, Q is to the left of the edge; where is the ray crossing? **Answer:** To the right of Q when y is in the half-open range; condition cross>0.

**Exercise 14.** For a downward edge, when is the ray crossing to the right of Q? **Answer:** When cross is negative (cross<0).

**Exercise 15.** Should horizontal edges flip parity? **Answer:** No; yet Q on the edge must still be checked for BOUNDARY.

**Exercise 16.** A ray has 5 valid crossings to the right of Q; result? **Answer:** INSIDE because 5 is odd.

**Exercise 17.** A ray has 4 valid crossings to the right of Q; result? **Answer:** OUTSIDE because 4 is even.

**Exercise 18.** On the L-shape with the listed vertices, Q=(4,4)? **Answer:** OUTSIDE because it lies in the cutout notch, even though inside the bounding box.

**Exercise 19.** On the L-shape, Q=(2,2)? **Answer:** BOUNDARY because it coincides with the reflex vertex.

**Exercise 20.** On the L-shape, Q=(2,4)? **Answer:** BOUNDARY on the vertical edge forming the notch.

**Exercise 21.** On triangle [(0,0),(6,0),(3,6)], Q=(1,2)? **Answer:** BOUNDARY, lying on the edge from (0,0) to (3,6).

**Exercise 22.** Does reversing the rectangle's vertex order turn INSIDE into OUTSIDE? **Answer:** No, for both even–odd and winding!=0 on simple polygons.

**Exercise 23.** With winding=-1 and Q not on the boundary, conclusion? **Answer:** INSIDE because winding is nonzero.

**Exercise 24.** Winding=0 and Q not on the boundary? **Answer:** OUTSIDE.

**Exercise 25.** Why can the two rules differ on self-intersecting loops? **Answer:** Even–odd uses parity while winding uses total signed turns; self-intersecting shapes need an explicit fill rule.

**Exercise 26.** Outer=[0,12]×[0,12], hole=[4,8]×[4,8]; Q=(6,6)? **Answer:** OUTSIDE of the region because it is inside the hole.

**Exercise 27.** Same region, Q=(4,6)? **Answer:** BOUNDARY because it lies on the hole boundary.

**Exercise 28.** Same region, Q=(2,2)? **Answer:** INSIDE.

**Exercise 29.** What boolean does the inclusive policy return for Q on the boundary? **Answer:** true.

**Exercise 30.** What boolean does the strict policy return for Q on the boundary? **Answer:** false.

**Exercise 31.** With n edges, how long does one PIP query take? **Answer:** O(n) edge checks.

**Exercise 32.** With q queries on the same polygon, how long does sequential scanning take? **Answer:** O(qn) before preprocessing optimizations.

**Exercise 33.** Why can subtracting two `long` values in cross overflow? **Answer:** `Long.MAX_VALUE−Long.MIN_VALUE` exceeds the signed 64-bit range.

**Exercise 34.** How to guarantee exact cross signs for `long` coordinates? **Answer:** Convert each coordinate to BigInteger **before subtracting**, then multiply/subtract in BigInteger.

**Exercise 35.** Does checking nonzero signed area alone prove a polygon is simple? **Answer:** No; you must also rule out self-intersections, invalid edge crossings, and other degeneracies.

**Exercise 36.** Why avoid `Math.abs(cross)<=1e-9` to test near-boundary across all edges? **Answer:** Cross depends on edge length and coordinate units; use an appropriate distance tolerance or exact predicate instead.

**Exercise 37.** How can many queries on a convex polygon be accelerated? **Answer:** Order vertices around the boundary and binary search fan sectors from a fixed vertex, handling boundaries properly, for O(log n) per query.

**Exercise 38.** Should a closed ring repeating V₀ at the end create a zero-length edge? **Answer:** No; normalize by removing the redundant trailing element before generating cyclic edges.

## 15. Implementation Checklist

1. Is the **input** guaranteed to be a simple polygon, or can it self-intersect or contain holes?
2. Should the **output** be three-state or boolean? If boolean, is the boundary inside or outside?
3. Are **integer, floating-point, planar, or geographic coordinates** clarified?
4. Are there any zero-length edges or fewer than 3 vertices?
5. Is the closing edge from the **last vertex to the first vertex** handled?
6. Is **on-segment** checked before ray casting?
7. Does `onSegment` combine **cross=0 and the edge's bounding box**?
8. Is overflow avoided in coordinate differences and cross products?
9. Do upward edges use `a.y≤q.y<b.y`?
10. Do downward edges use `b.y≤q.y<a.y`?
11. Are horizontal edges excluded from **parity** while still checked for **BOUNDARY**?
12. Are **only crossings to the right of Q** counted, not to the left?
13. Is the matching cross sign used for each edge direction?
14. Are horizontal, vertical, slanted edges, and vertex coincidences tested?
15. Are **concave polygons** tested, especially points inside the bounding box yet OUTSIDE?
16. Are both CW and CCW vertex orders tested to ensure classification stays identical?
17. If using winding, is `winding!=0` checked instead of `winding>0`?
18. If holes exist, are hole boundaries checked and hole interiors excluded from outer?
19. If self-intersections can occur, are even–odd/nonzero fill rules and validation specified?
20. If epsilon is used, is a **distance/unit tolerance** defined rather than an arbitrary abs(cross)?
21. Are negative coordinates, values near type bounds, and all boundary types tested?
22. Are results cross-checked with an oracle independent of ray casting, such as direct rectangle/triangle inequalities?
23. For many queries, have O(qn), bounding box, spatial index, or O(log n) convex algorithms been evaluated?
24. Is **polygon validity checking** distinguished from **point classification**? They are two different problems.

**Key takeaway:** for accurate point-in-polygon classification, the critical order is **(1) check BOUNDARY via cross and segment bounds; (2) cast a ray with half-open y conditions; (3) use cross signs instead of dividing for the crossing point; (4) interpret parity or winding**. Both methods run in O(n) for convex or concave simple polygons. For `long` integer data, compute orientation in **BigInteger** to guarantee zero overflow across the full range; if regions have holes or self-intersections, apply an appropriate region model and fill rule.
