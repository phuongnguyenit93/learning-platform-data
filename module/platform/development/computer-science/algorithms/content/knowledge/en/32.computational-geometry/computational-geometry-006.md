# Polygon Area via Signed Sum (Shoelace Formula)

**Computing polygon area via signed sum** (the **shoelace** or **Gauss area formula**) is a computational geometry technique for finding a polygon's area from its ordered boundary vertex coordinates. There is no need to partition the shape with a separate triangulation algorithm, nor must the polygon be convex.

Given vertices P₀=(x₀,y₀), P₁=(x₁,y₁), ..., Pₙ₋₁=(xₙ₋₁,yₙ₋₁) listed in order around the boundary, with Pₙ=P₀:

**2A_s = Σ from i=0 to n−1 of (xᵢ·yᵢ₊₁ − xᵢ₊₁·yᵢ)**.

Here **A_s** is the *signed area*:

- If vertices are traversed **counterclockwise (CCW)** in a coordinate system with x pointing right and y pointing up, A_s>0.
- If traversed **clockwise (CW)**, A_s<0.
- If the boundary is a **simple polygon** (non-self-intersecting), the geometric area is **|A_s|**.
- If the vertex path **self-intersects**, the signed sum is still algebraically well-defined, yet **|A_s| is not necessarily the geometric union area**. Regions can receive opposite signs and cancel out.

Because the formula requires only a single pass over the edges, the number of coordinate operations is **O(n)**. This is a foundational tool in **Computational Geometry**, applied to land parcel area measurement, polygon orientation detection, handling outer rings and holes, polygon comparison, lattice polygon problems, and many geometric structures.

This lesson develops the formula, explains cross-product signs, walks through convex and concave examples, proves correctness via edge summation and Green's theorem, handles negative and huge coordinates, provides **exact Java 17+ code using BigInteger**, covers independent oracles, and highlights common mistakes.

## 1. Input Data: An Ordered Vertex Cycle

In this lesson, a **polygon** is given as a sequence of vertices along its boundary:

**P₀→P₁→...→Pₙ₋₁→P₀**.

Consecutive vertices are connected by straight edges; the final edge connects the last vertex back to the first. This ordering is **part of the input** and cannot be replaced by an unordered point set.

Rectangle example:

~~~text
P3 (0,3) ------- P2 (5,3)
   |                |
   |                |
P0 (0,0) ------- P1 (5,0)

Order: P0 -> P1 -> P2 -> P3 -> P0
~~~

This is **CCW** in the mathematical plane: right along the bottom edge, up the right edge, left along the top edge, and down the left edge.

Reversing the order to P₀→P₃→P₂→P₁→P₀ traverses **CW**, flipping the sign of the signed area.

### Simple Polygons vs. Self-Intersecting Polygons

A **simple polygon** has a boundary that does not intersect itself (except closing at the first/last vertex). Collinear vertices or zero-length edges from consecutive duplicate vertices may appear if the representation allows them, though such degeneracies should be explicitly specified.

Any vertex sequence can be fed into the shoelace formula, yet if edges cross in the middle or loops overlap, the returned value represents an **algebraic signed sum**, not automatically the area of a single enclosed region.

**Precondition on input if using |A_s| as geometric area:** the vertex list must describe a simple boundary in valid traversal order around the polygon.

## 2. 2D Cross Product of Two Vectors

For two vectors u=(uₓ,uᵧ) and v=(vₓ,vᵧ), the scalar 2D cross product in the plane is:

**cross(u,v)=uₓ·vᵧ−uᵧ·vₓ**.

This is the determinant:

~~~text
|u_x  u_y|
|v_x  v_y| = u_x*v_y - u_y*v_x
~~~

The absolute value |cross(u,v)| equals the area of the parallelogram spanned by the two vectors. The sign indicates the turn direction from u to v:

- cross>0: counterclockwise turn (CCW) in a y-up coordinate system.
- cross<0: clockwise turn (CW).
- cross=0: collinear vectors or at least one zero vector.

For the edge from Pᵢ to Pᵢ₊₁, shoelace adds:

**cross(Pᵢ,Pᵢ₊₁)=xᵢ·yᵢ₊₁−yᵢ·xᵢ₊₁**.

Here Pᵢ is treated as a position vector from the origin O=(0,0).

### Distinguishing Two Forms of Cross

**cross(Pᵢ,Pᵢ₊₁)** is the cross product of **two position vectors**, which is the shoelace term.

**cross(B−A,C−A)** is the cross product of **two edge vectors** starting at A, used for three-point turn orientation and triangle ABC area.

The two expressions are related but not identical if points are substituted carelessly. Never accidentally write `sum cross(Pᵢ₊₁−Pᵢ, Pᵢ₊₂−Pᵢ₊₁)` and mistake it for shoelace.

## 3. The Full Shoelace Formula

Given Pᵢ=(xᵢ,yᵢ), with Pₙ=P₀:

**S = Σᵢ (xᵢ·yᵢ₊₁−xᵢ₊₁·yᵢ)**.

Then:

**A_s=S/2** is the signed area.

If the polygon is simple:

**A=|S|/2** is the non-negative geometric area.

Written as two separate sums:

**S=(x₀y₁+x₁y₂+...+xₙ₋₁y₀) − (y₀x₁+y₁x₂+...+yₙ₋₁x₀)**.

This motivates the name "shoelace": cross-multiplying consecutive coordinates in two directions, subtracting, and dividing by two.

### No Need to Close the Loop by Repeating the First Point

Two common conventions exist:

- Store n vertices and use **next=(i+1)%n**.
- Store n+1 vertices with Pₙ=P₀ and loop i=0..n−1.

Do not **both append the first point and mismanage the loop bound**, causing out-of-bounds reads. In the Java demo, a list may repeat the first vertex at the end; the closing edge from P₀ to P₀ contributes cross=0 and does not alter the result. Still, the cleaner convention is storing **n distinct vertices** and closing with modulo.

### Why Is It Called a "Signed Sum"?

For each edge, cross can be positive, negative, or 0. We sum **the signed terms directly**, never taking absolute values term by term. Contributions cancel out, and that exact cancellation handles concave polygons and CW traversals.

## 4. Triangle Example: Term-by-Term Calculation

Triangle with vertices:

**P₀=(0,0), P₁=(4,0), P₂=(0,3)**.

The order P₀→P₁→P₂ is CCW.

| Edge | xᵢ·yᵢ₊₁ | yᵢ·xᵢ₊₁ | Cross |
| --- | ---: | ---: | ---: |
| (0,0)→(4,0) | 0 | 0 | 0 |
| (4,0)→(0,3) | 12 | 0 | +12 |
| (0,3)→(0,0) | 0 | 0 | 0 |
| **Sum** | 12 | 0 | **12** |

Thus:

**S=12**, **A_s=12/2=6**, **A=6**.

This matches the triangle area formula with base 4 and height 3:

**A=(4·3)/2=6**.

Listing in reverse order P₂→P₁→P₀ yields **S=−12**, so A_s=−6 while geometric area remains 6.

### Triangle with Half-Unit Area

Given P₀=(0,0), P₁=(3,0), P₂=(0,1), we get:

**S=3**, hence **A=3/2=1.5**.

When all coordinates are **integers**, S is an integer, so the area is always an **integer or ends in .5**. Do not use integer division S/2 and lose the .5 part.

Example:

~~~text
S = 3
S / 2 by Java integer division = 1 (WRONG if area is needed)
Exact area = 1.5
~~~

That is why the code keeps **signedDoubleArea=S** as a BigInteger and formats `"1.5"` only for display.

## 5. Rectangle and Concave Polygon Examples

Rectangle vertices:

~~~text
(1,1) -> (6,1) -> (6,4) -> (1,4)
~~~

Width 5, height 3, so geometric area is **15**.

Shoelace:

~~~text
(1,1) to (6,1): 1*1 - 1*6  = -5
(6,1) to (6,4): 6*4 - 1*6  = 18
(6,4) to (1,4): 6*4 - 4*1  = 20
(1,4) to (1,1): 1*1 - 4*1  = -3

S = -5 + 18 + 20 - 3 = 30
A = |30|/2 = 15
~~~

Not every cross term is positive even when the polygon is traversed CCW. **Only the sign of the total sum S** determines the orientation of the entire simple boundary.

### Concave L-Shaped Polygon

Vertices in CCW order:

~~~text
(0,0) -> (6,0) -> (6,2) ->
(2,2) -> (2,5) -> (0,5) -> (0,0)
~~~

This shape is concave at the corner (6,2)→(2,2)→(2,5), yet its boundary does not self-intersect.

It splits into two interior-disjoint rectangles:

- Bottom rectangle: width 6, height 2, area 12.
- Upper-left rectangle: width 2, height 3, area 6.

Total area is **18**.

Shoelace returns:

**S=36**, **A=18**.

**Convexity is not required.** The key condition is that vertex ordering forms a simple boundary.

## 6. Why Does the Formula Work? Signed-Triangle Perspective

Using the origin O=(0,0), each consecutive pair Pᵢ, Pᵢ₊₁ defines a **signed triangle O Pᵢ Pᵢ₊₁**. Its signed area is:

**(1/2)·cross(Pᵢ,Pᵢ₊₁)**.

Summing these signed triangles across every edge of a closed polygon, regions outside the polygon are added and subtracted so they **cancel out**, while the interior is covered with multiplicity matching the traversal orientation.

Therefore:

**A_s=(1/2)·Σ cross(Pᵢ,Pᵢ₊₁)**.

This signed-triangle argument does not require any triangle to lie inside the polygon. For concave polygons or polygons far from the origin, some signed triangles are negative, which is completely normal.

### Unsigned Area Differs from Signed Area

For a simple polygon, traversal direction sets the sign. **The absolute value of the sum** gives the geometric area:

**A=|Σcross|/2**.

Do not compute:

**(1/2)·Σ|cross(Pᵢ,Pᵢ₊₁)|**.

That wrong formula overcounts triangles, especially when the polygon is offset from the origin or is concave.

## 7. Alternative Proof via Green's Theorem

The formula also follows from **Green's theorem** for a simple, positively oriented (CCW) boundary:

**A_s = (1/2)∮(x\,dy − y\,dx)**.

Consider a straight edge from P=(x₁,y₁) to Q=(x₂,y₂). Parameterize:

**x(t)=x₁+t(x₂−x₁)**, **y(t)=y₁+t(y₂−y₁)**, for t from 0 to 1.

Let Δx=x₂−x₁, Δy=y₂−y₁. Then:

**x\,dy−y\,dx = (x₁+tΔx)Δy\,dt − (y₁+tΔy)Δx\,dt**.

The terms containing t cancel:

**x\,dy−y\,dx = (x₁Δy−y₁Δx)\,dt**.

Integrating along the edge:

**∫(x\,dy−y\,dx)=x₁(y₂−y₁)−y₁(x₂−x₁)=x₁y₂−y₁x₂**.

Summing over all edges and dividing by 2 yields the shoelace formula directly.

This proof explains why only **vertex coordinates** are needed without knowing how the interior is triangulated.

### Scope of Application

Green's theorem gives the signed area enclosed by an oriented curve. For a self-intersecting curve, the integral gives a **sum weighted by winding number**, not automatically the area of points "inside" under a specific fill rule.

## 8. Reordering Vertices, Cyclic Rotation, and Polygon Orientation

Three common operations:

**1. Reversing vertex order:** changing P₀,P₁,...,Pₙ₋₁ to Pₙ₋₁,...,P₁,P₀ reverses every edge. Every cross term flips sign, so:

**S_reversed = −S_original**.

For the triangle example, +12 becomes −12 while geometric area stays 6.

**2. Cyclically rotating the start vertex:** changing P₀,P₁,... to P_k,Pₖ₊₁,...,Pₖ₋₁ keeps the exact same directed edges, so:

**S_rotated = S_original**.

The starting vertex does not matter as long as cyclic order is preserved.

**3. Arbitrary vertex permutation:** can create new edges, self-intersections, or a different shape. **S is not guaranteed to be preserved.** You cannot sort vertices by x/y and call the result the original polygon cycle.

### Detecting CCW/CW

In mathematical coordinates (x right, y up):

- S>0 → **CCW** for a simple polygon of positive area.
- S<0 → **CW**.
- S=0 → **ZERO_SIGNED_AREA**.

**S=0 does not prove the polygon is degenerate** if the input can self-intersect, because oppositely oriented regions can cancel out.

To conclude that a cycle is geometrically CCW/CW, ensure it is a **simple boundary with nonzero area**.

## 9. Screen Coordinates Where y Points Downward

In planar mathematics, the y-axis typically points **upward**. In images, canvases, and many screen coordinate systems, y points **downward**.

If x stays the same while **y_screen = −y_math + constant**, the signs of cross and shoelace flip:

**S_screen = −S_math**.

Thus a polygon that looks visually CCW on screen can yield a negative S when evaluated with the standard cross-product convention under y-down coordinates.

What remains invariant is the **non-negative area**:

**|S_screen|/2 = |S_math|/2**, when the transform is solely y-inversion and translation.

### Orientation Conventions in APIs

If you build an `isClockwise` function for screen coordinates, explicitly document whether it expects **y-down or y-up**. Never rely solely on the name "clockwise" without specifying the coordinate system.

In this lesson's Java program, orientation labels are defined **in x-right, y-up coordinates**. For y-down pixel data, invert the orientation interpretation or transform the coordinates.

## 10. Translating a Polygon Does Not Change Its Area

Suppose every vertex is shifted by the same vector T=(a,b):

**Pᵢ'=(xᵢ+a,yᵢ+b)**.

The new term for edge i is:

**(xᵢ+a)(yᵢ₊₁+b) − (xᵢ₊₁+a)(yᵢ+b)**.

Expanding:

**cross(Pᵢ',Pᵢ₊₁') = cross(Pᵢ,Pᵢ₊₁) + a(yᵢ₊₁−yᵢ) + b(xᵢ−xᵢ₊₁)**.

Summing around a closed loop:

**Σ(yᵢ₊₁−yᵢ)=0** and **Σ(xᵢ−xᵢ₊₁)=0**.

Hence the translation terms telescope to zero:

**S'=S**.

### Practical Significance

A triangle of area 6 near the origin still has area 6 when shifted to coordinates around **10^30**. However, in `double`, huge products lose low-order precision bits before cancelling, yielding results near 0 or wrong values.

Using **BigInteger with integer coordinates** makes translation and cancellation mathematically exact, within available memory and CPU limits.

## 11. Polygons with Collinear or Repeated Vertices

Inserting a point B on the straight edge A→C and replacing that edge with A→B→C leaves the signed sum unchanged.

If B lies on segment AC in order, the two new cross terms replace the old one with the same sum because triangle ABC has area 0.

Example:

~~~text
(0,0) -> (5,0) -> (5,3) -> (0,3)
~~~

and:

~~~text
(0,0) -> (2,0) -> (5,0) -> (5,3) -> (0,3)
~~~

both produce area **15**, S=30.

### Repeating the First Point at the End of the List

If a polygon already lists P₀ at the end:

~~~text
[(0,0), (4,0), (0,3), (0,0)]
~~~

then the closing edge from (0,0) to (0,0) has cross=0, still giving S=12.

However, **do not arbitrarily repeat vertices**, as doing so can create non-simple boundaries or unintended zero-length edges. A general polygon library should specify its contract for duplicate vertices, zero-length edges, and validation.

### n Less Than 3

For n=0, 1, 2, no simple polygon has positive area. The demo code returns **S=0**, **A=0** for safe handling.

If a system's API requires n≥3 and non-degenerate polygons, rejecting such inputs is also valid. Both choices are sound when documented clearly.

## 12. Self-Intersecting Polygons: Algebraic Sum Is Not Union Area

Consider a "bow-tie" path:

~~~text
(0,0) -> (4,4) -> (0,4) -> (4,0) -> (0,0)
~~~

The two diagonal edges cross at (2,2). Shoelace sum:

~~~text
cross((0,0),(4,4)) = 0
cross((4,4),(0,4)) = 16
cross((0,4),(4,0)) = -16
cross((4,0),(0,0)) = 0

S = 0
A_s = 0
~~~

Yet the upper and lower triangles each have **positive geometric area**; the geometric union of the two triangles in this bow-tie has total area **8**.

**Never interpret "S=0" as having an empty interior** when self-intersection is possible. This is a crucial counterexample to treating |S|/2 as union area for arbitrary vertex sequences.

### If a Problem Asks for the Region Area of a Self-Intersecting Polygon

You must specify the **interior fill rule**:

- **Even-odd fill rule:** a point belongs to the region if a ray from it crosses the boundary an odd number of times.
- **Nonzero winding rule:** a point belongs to the region if its winding number is nonzero.
- **Geometric union of pieces** after splitting intersections: requires planar arrangement and region union.

These definitions can yield different areas on complex self-intersecting loops. The raw shoelace formula computes the **signed path integral**, not automatically all three conventions.

You may need to **find edge intersections, split into simple regions, and sum non-overlapping areas** when union area is required.

## 13. Polygons with Holes: Summing Oriented Rings

A region can consist of:

- One or more **outer rings**.
- One or more **hole rings**.

When rings are simple, non-intersecting, and have clear containment/nesting, **signed areas** can sum the components directly.

Standard convention in x-right, y-up coordinates:

- Outer ring goes **CCW**, S positive.
- Hole ring goes **CW**, S negative.

Then:

**S_net = Σ S_outer + Σ S_hole**,

and **A_net = S_net/2** when all rings follow consistent orientation for the same region.

### Example: Outer Ring and One Hole

Outer 10×10 square:

~~~text
(0,0) -> (10,0) -> (10,10) -> (0,10)
S_outer = +200
A_outer = 100
~~~

Square hole from (2,2) to (5,5), ordered CW:

~~~text
(2,2) -> (2,5) -> (5,5) -> (5,2)
S_hole = -18
A_hole = 9
~~~

Summing:

**S_net = 200−18=182**,

**A_net = 182/2=91**.

Do not take absolute values **before summing** when relying on ring orientation to subtract holes: |200|+|−18| gives 109, which is wrong.

### Constraints to Verify

- Hole rings must strictly lie inside the outer region.
- Rings must follow valid containment/nesting relationships.
- Outer/hole orientations must be normalized to the application contract.
- Intersecting, touching, or multi-level nested rings require dedicated geometric rules.

With multiple disjoint polygons and multi-level holes, never blindly sum signed rings without checking **orientation and nesting depth**. Some geographic data standards define different ring orientation rules for interiors.

## 14. Integer Coordinates: Keep "Twice Area" for Exactness

If all xᵢ, yᵢ are **integers**, every cross term is an integer, so:

**S=2A_s is an integer**.

Therefore the area of a simple polygon with integer vertices always belongs to:

**{0, 0.5, 1, 1.5, 2, 2.5, ...}**.

Instead of computing A in double or integer division, keep **S** exact throughout and output:

- If |S| is even: **(|S|/2).0**.
- If |S| is odd: **floor(|S|/2).5**.

For signed area, prepend '-' if S<0.

Examples:

~~~text
S = +12 -> signed area  6.0, area 6.0
S = -12 -> signed area -6.0, area 6.0
S =  +3 -> signed area  1.5, area 1.5
S =  -3 -> signed area -1.5, area 1.5
~~~

This provides **exact decimal formatting** of area for integer coordinates without BigDecimal or double.

### BigInteger and Negative Division

`BigInteger.divideAndRemainder` on negative numbers follows BigInteger's remainder sign convention, which does not automatically make signed fractional formatting trivial. The demo takes **abs(S)**, divides by 2, and prepends the minus sign afterward, guaranteeing `"-1.5"` formats accurately.

## 15. Why Can long Overflow Even When Coordinates Look Small?

Some write:

~~~java
long sum = 0;
sum += x[i] * y[j] - y[i] * x[j];
~~~

There are at least three risks:

1. **x·y overflows long** when coordinates are large enough.
2. **Subtracting two products overflows long** even if one or both products fit.
3. **Accumulating across n edges overflows long**, even when each individual cross term fits.

Square example:

~~~text
(0,0)
(10000000000,0)
(10000000000,10000000000)
(0,10000000000)
~~~

Geometric area:

**10^10·10^10 = 10^20**.

Shoelace sum:

**S = 2·10^20 = 200000000000000000000**.

`Long.MAX_VALUE` is only about 9.22·10^18, so both area and S exceed `long`.

### Use BigInteger for Exactness on Integer Coordinates

Java `BigInteger.multiply` and `subtract` perform exact integer arithmetic without `long` wrap-around:

~~~java
BigInteger cross = x1.multiply(y2)
        .subtract(y1.multiply(x2));
sum = sum.add(cross);
~~~

If input coordinates themselves can exceed `long`, **parse them with `new BigInteger(String)`**. Do not parse via `Long.parseLong` or cast to `double` first.

### When Can long Be Used?

You can use `long` if you **strictly prove** upper bounds on each product, difference, and total sum. For instance, if |x|,|y|≤M with n edges:

**|cross(Pᵢ,Pᵢ₊₁)|≤2M²**,

and:

**|S|≤2nM²**.

This is a coarse yet easy bound to verify. If these bounds fit within `Long.MAX_VALUE`, `long` is safe. Compute the bound check itself in a wide enough type so checking does not overflow.

## 16. Coordinate Subtraction Can Also Overflow

Another way to write triangle area is:

**cross(B−A,C−A)**.

If coordinates are `long` and A is near `Long.MIN_VALUE` while B is near `Long.MAX_VALUE`, subtracting:

**B.x − A.x**

can overflow `long` even though each coordinate is valid.

Wrong:

~~~java
long dx = bx - ax; // Can overflow.
BigInteger dxBig = BigInteger.valueOf(dx);
~~~

By the time `dxBig` is created, the value is already wrong.

Correct:

~~~java
BigInteger dxBig =
        BigInteger.valueOf(bx)
                .subtract(BigInteger.valueOf(ax));
~~~

Similarly, when computing xᵢ·yⱼ in BigInteger, **convert each coordinate before multiplying**.

### Is Using double Acceptable?

If coordinates are measured floating-point values and the problem permits rounding error, `double` may be appropriate. Still, analyze error carefully:

- Multiplying large coordinates can lose low-order bits.
- Summing cross terms can suffer severe **cancellation error**.
- Near-degenerate polygons can get the wrong sign for S.
- Robust geometric computations sometimes require exact orientation predicates.

When coordinates are integers and exactness is required, BigInteger is the clearer choice.

## 17. What If Coordinates Are Finite Decimals?

The shoelace formula remains valid for real coordinates. However, the BigInteger code in this lesson accepts only **integers**.

If inputs have at most k digits after the decimal point, you can **multiply all coordinates by SCALE=10^k** to convert to integers, provided both axes use the same scale.

Then:

**x'=SCALE·x**, **y'=SCALE·y**.

The scaled area is:

**A' = SCALE²·A**.

Therefore:

**A = |S'| / (2·SCALE²)**,

where S' is the signed sum computed on the scaled integer coordinates.

Example: a rectangle of length 1.2 and width 0.5:

- Choose SCALE=10.
- Scaled dimensions are 12 and 5.
- Scaled area is 60.
- True area is 60/100=**0.6**.

If the x and y axes are scaled by different factors Sₓ and Sᵧ, divide by **Sₓ·Sᵧ**, rather than blindly squaring one factor.

### Do Not Mix BigDecimal and BigInteger Carelessly

`BigDecimal` is convenient for finite decimal arithmetic, though division still requires specifying precision/scale. When exact fractional results are needed from rational coordinates, you can represent values as **BigInteger numerator/denominator** instead of converting to double.

## 18. Triangle Area Formula and Three-Point Orientation

For three points A, B, C:

**2A_s(ABC)=cross(B−A,C−A)**.

Expanding:

**cross(B−A,C−A)=cross(A,B)+cross(B,C)+cross(C,A)**.

This is precisely the shoelace sum of triangle A→B→C→A.

The `orientation(A,B,C)` predicate relies on the sign of cross(B−A,C−A):

- >0: left turn (CCW).
- <0: right turn (CW).
- =0: collinear.

### Do Not Confuse Three-Point Orientation with Overall Polygon Orientation

A **concave** polygon has consecutive vertex triples making both left turns and right turns. The sign of a single local cross **does not determine** the overall boundary orientation.

To find the overall orientation of a simple polygon, use the **sign of the shoelace sum S**, or an equivalent global boundary method.

### Other Uses of Cross

The same cross operator also appears in:

- Testing collinearity of three points.
- Testing segment–segment intersection.
- Building a convex hull via monotone chain.
- Computing triangle area.
- Determining half-planes and edge orientation.

When switching between problems, pay close attention to **where the two vectors originate** so you do not flip signs or use the wrong origin.

## 19. Lattice Point Counting and Pick's Theorem

For a **simple polygon** whose vertices are integer lattice points (a lattice polygon), area relates to lattice point counts via **Pick's theorem**:

**A = I + B/2 − 1**,

where:

- I is the number of **integer lattice points strictly inside** the polygon.
- B is the number of **integer lattice points on the boundary**.

Multiplying both sides by 2:

**2A = 2I + B − 2**.

This formula applies only under the appropriate simple lattice polygon assumptions; do not apply it directly to self-intersecting polygons or polygons with holes without adjusting for the Euler characteristic.

### Counting B via Edge GCD

For an edge with displacement vector:

**Δx=x₂−x₁**, **Δy=y₂−y₁**,

the number of elementary lattice segments on the edge is:

**gcd(|Δx|,|Δy|)**.

For a simple polygon without overlapping edges, the total is:

**B = Σ gcd(|Δxᵢ|,|Δyᵢ|)**.

Each vertex shared by two edges is counted accurately when summing lattice step counts rather than adding both endpoints separately.

### 5×3 Rectangle Example

For the rectangle with corners (0,0), (5,0), (5,3), (0,3):

- Interior points: I=(5−1)(3−1)=**8**.
- Boundary points: B=2(5+3)=**16**.
- Pick's theorem: A=8+16/2−1=**15**.

Shoelace also yields A=15.

### Value for Testing

Pick's theorem makes a great **independent oracle** for small integer polygons:

1. Count strictly interior integer points via point-in-polygon.
2. Compute B via edge gcd.
3. Compare **2I+B−2** against **|S|**.

This approach is completely independent of summing shoelace cross products, helping catch sign or vertex-order bugs.

## 20. Connection to Perimeter and Centroid

From a polygon's vertex list, you can also compute:

- **Perimeter:** sum the Euclidean lengths of all edges.
- **Squared edge lengths:** avoid square roots in many comparison tasks.
- **Polygon orientation:** sign of S.
- **Polygon centroid:** also has a cross-based signed-sum formula, requiring nonzero signed area.
- **Area of multiple rings:** sum signed totals with consistent orientation and nesting.

### Perimeter Does Not Follow from Area

Two polygons can have the same area yet vastly different perimeters. Shoelace does not compute perimeter; use edge lengths:

**perimeter=Σ sqrt((Δx)²+(Δy)²)**.

With very large integer coordinates, squaring differences for edge lengths also requires overflow protection.

### Centroid: Distinguish Area Centroid from Boundary/Vertex Average

The centroid of the **2D area** differs from the average of the vertices and from the centroid of the boundary wire. You cannot average vertex coordinates xᵢ, yᵢ and treat that as the area centroid for general polygons.

## 21. Java 17+: Exact Shoelace Program Using BigInteger

This standalone program uses **BigInteger** for all coordinates and cross products. Thus:

- No `long` overflow when coordinates or total area are huge.
- Preserves **S=2A_s** as an exact integer.
- Prints exact area with **.0 or .5** suffix.
- Returns **CCW, CW, or ZERO_SIGNED_AREA** under the x-right, y-up convention.
- Closes the last edge back to the first via **(i+1)%n**.
- Accepts a list with the first vertex repeated at the end; the zero-length closing edge does not change S.
- Returns 0 for n<3.
- **Does not validate polygon simplicity**: for self-intersecting polygons, returns the algebraic signed sum rather than pretending it is union area.
- Demonstrates subtracting a CW hole ring from a CCW outer ring.

**Save file: ShoelacePolygonAreaDemo.java**

~~~java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public class ShoelacePolygonAreaDemo {

    static final BigInteger ZERO = BigInteger.ZERO;
    static final BigInteger TWO = BigInteger.valueOf(2L);

    record Point(BigInteger x, BigInteger y) {
        Point {
            Objects.requireNonNull(x, "x");
            Objects.requireNonNull(y, "y");
        }
    }

    static Point p(long x, long y) {
        return new Point(
                BigInteger.valueOf(x),
                BigInteger.valueOf(y));
    }

    static Point p(String x, String y) {
        return new Point(
                new BigInteger(x),
                new BigInteger(y));
    }

    static BigInteger signedDoubleArea(List<Point> polygon) {
        Objects.requireNonNull(polygon, "polygon");

        int n = polygon.size();

        if (n < 3) {
            return ZERO;
        }

        BigInteger sum = ZERO;

        for (int i = 0; i < n; i++) {
            Point a = Objects.requireNonNull(
                    polygon.get(i), "vertex");
            Point b = Objects.requireNonNull(
                    polygon.get((i + 1) % n), "vertex");

            BigInteger cross =
                    a.x().multiply(b.y())
                    .subtract(a.y().multiply(b.x()));

            sum = sum.add(cross);
        }

        return sum;
    }

    // Exact half-integer formatting for integer coordinates.
    static String formatHalf(BigInteger twiceArea) {
        Objects.requireNonNull(twiceArea, "twiceArea");

        BigInteger abs = twiceArea.abs();
        BigInteger[] quotientAndRemainder =
                abs.divideAndRemainder(TWO);

        String sign = twiceArea.signum() < 0 ? "-" : "";
        String fraction =
                quotientAndRemainder[1].signum() == 0
                        ? ".0" : ".5";

        return sign + quotientAndRemainder[0] + fraction;
    }

    // Interpretation assumes x-right, y-up coordinates.
    static String orientation(BigInteger twiceArea) {
        int sign = twiceArea.signum();
        if (sign > 0) return "CCW";
        if (sign < 0) return "CW";
        return "ZERO_SIGNED_AREA";
    }

    static List<Point> reversed(List<Point> original) {
        List<Point> copy = new ArrayList<>(original);
        Collections.reverse(copy);
        return copy;
    }

    static void show(String label, List<Point> polygon) {
        BigInteger twice = signedDoubleArea(polygon);

        System.out.println(label
                + ": signed2=" + twice
                + ", signedArea=" + formatHalf(twice)
                + ", area=" + formatHalf(twice.abs())
                + ", orientation=" + orientation(twice));
    }

    public static void main(String[] args) {

        List<Point> triangle = List.of(
                p(0, 0), p(4, 0), p(0, 3));

        show("Triangle", triangle);
        show("Triangle reversed", reversed(triangle));

        show("Half-unit triangle", List.of(
                p(0, 0), p(3, 0), p(0, 1)));

        show("Rectangle", List.of(
                p(1, 1), p(6, 1), p(6, 4), p(1, 4)));

        show("Concave L", List.of(
                p(0, 0), p(6, 0), p(6, 2),
                p(2, 2), p(2, 5), p(0, 5)));

        show("Collinear edge", List.of(
                p(0, 0), p(2, 0), p(5, 0),
                p(5, 3), p(0, 3)));

        show("Repeated first", List.of(
                p(0, 0), p(4, 0), p(0, 3), p(0, 0)));

        show("Collinear triangle", List.of(
                p(0, 0), p(1, 1), p(2, 2)));

        // Self-intersection: signed area is not union area.
        show("Bow-tie (algebraic)", List.of(
                p(0, 0), p(4, 4), p(0, 4), p(4, 0)));

        show("Huge square", List.of(
                p("0", "0"),
                p("10000000000", "0"),
                p("10000000000", "10000000000"),
                p("0", "10000000000")));

        show("Translated triangle", List.of(
                p("123456789012345678901234567890",
                  "-98765432109876543210987654321"),
                p("123456789012345678901234567894",
                  "-98765432109876543210987654321"),
                p("123456789012345678901234567890",
                  "-98765432109876543210987654318")));

        List<Point> outer = List.of(
                p(0, 0), p(10, 0), p(10, 10), p(0, 10));

        List<Point> clockwiseHole = List.of(
                p(2, 2), p(2, 5), p(5, 5), p(5, 2));

        show("Outer ring", outer);
        show("Clockwise hole", clockwiseHole);

        BigInteger netDoubleArea =
                signedDoubleArea(outer)
                .add(signedDoubleArea(clockwiseHole));

        System.out.println("Outer + hole: signed2="
                + netDoubleArea
                + ", netArea=" + formatHalf(netDoubleArea.abs()));
    }
}
~~~

Compile and run with **JDK 17 or higher**:

~~~bash
javac -encoding UTF-8 ShoelacePolygonAreaDemo.java
java ShoelacePolygonAreaDemo
~~~

**Exact program output:**

~~~text
Triangle: signed2=12, signedArea=6.0, area=6.0, orientation=CCW
Triangle reversed: signed2=-12, signedArea=-6.0, area=6.0, orientation=CW
Half-unit triangle: signed2=3, signedArea=1.5, area=1.5, orientation=CCW
Rectangle: signed2=30, signedArea=15.0, area=15.0, orientation=CCW
Concave L: signed2=36, signedArea=18.0, area=18.0, orientation=CCW
Collinear edge: signed2=30, signedArea=15.0, area=15.0, orientation=CCW
Repeated first: signed2=12, signedArea=6.0, area=6.0, orientation=CCW
Collinear triangle: signed2=0, signedArea=0.0, area=0.0, orientation=ZERO_SIGNED_AREA
Bow-tie (algebraic): signed2=0, signedArea=0.0, area=0.0, orientation=ZERO_SIGNED_AREA
Huge square: signed2=200000000000000000000, signedArea=100000000000000000000.0, area=100000000000000000000.0, orientation=CCW
Translated triangle: signed2=12, signedArea=6.0, area=6.0, orientation=CCW
Outer ring: signed2=200, signedArea=100.0, area=100.0, orientation=CCW
Clockwise hole: signed2=-18, signedArea=-9.0, area=9.0, orientation=CW
Outer + hole: signed2=182, netArea=91.0
~~~

### Program Design Explanation

**Point record:** holds `BigInteger` x, y coordinates with null validation. The two helper methods `p(long,long)` and `p(String,String)` handle both small and huge coordinates conveniently.

**signedDoubleArea:** never divides by 2 inside the loop; accumulates exact S in `BigInteger`. For n<3, returns 0. For n≥3, closes the final edge via modulo n.

**formatHalf:** takes the absolute value of S, divides by 2 in `BigInteger`, picks `.0` or `.5` from the remainder, and prepends a minus sign when S<0. This avoids losing `.5` or producing `-0.0`.

**orientation:** interprets only the sign of `signedDoubleArea`, without checking polygon simplicity. The `ZERO_SIGNED_AREA` label is deliberate since S=0 can happen for both degenerate curves and self-canceling self-intersections.

**reversed:** copies the list before reversing so the original polygon is untouched; in particular, `List.of` is immutable and does not support in-place `Collections.reverse`.

**Outer + hole:** adds `signedDoubleArea` of the two rings when outer is CCW and hole is CW. If the hole were ordered CCW, its area would wrongly be added instead of subtracted.

### Demo Limitations

- Accepts only **integer** coordinates, not decimals or radicals directly.
- Does not check self-intersection, sort vertices, or resolve nesting of multiple rings.
- Does not compute geometric union area for self-intersecting loops.
- Does not verify that a hole actually lies inside the outer ring.
- Does not output arbitrary fractional areas for rational coordinates, only `.0`/`.5` for integer coordinates.
- `BigInteger` guarantees arithmetic correctness but not low CPU/memory cost on arbitrarily huge inputs.

These limitations are intentional to keep the **shoelace formula** cleanly separated from polygon validation and complex region operations.

## 22. Complexity Under the Arithmetic Model

Let n be the number of vertices.

A single `for` loop processes each edge once, doing per edge:

- Two coordinate multiplications.
- One subtraction.
- One addition to the sum.

Number of coordinate operations:

**O(n)**.

Treating coordinates as fixed-width machine words with O(1) multiplication/addition, total time is **O(n)** and auxiliary space is **O(1)** excluding input storage.

### With BigInteger, Clarify Bit Complexity

`BigInteger` allocates intermediate values and runs multiplications whose cost depends on coordinate bit length. Thus the Java code does not run in O(n) bit-time independently of coordinate magnitudes.

An accurate statement is:

**O(n) BigInteger operations**, with actual runtime also depending on the bit sizes of coordinates, products, and sums.

Storing the n-vertex list uses **O(n)** Point/BigInteger objects. Without storing the whole list, a streaming version needs only the first vertex, previous vertex, and running sum, i.e., O(1) extra vertices plus the memory of the BigInteger sum and intermediates.

### Streaming Formula

~~~text
first = readFirstPoint()
prev = first
sum = 0

for each nextPoint:
    sum += cross(prev, nextPoint)
    prev = nextPoint

sum += cross(prev, first)
answer = abs(sum) / 2
~~~

This works well when the polygon does not need to be retained for other operations. When reading from large files, it avoids holding all n vertices in RAM.

## 23. Independent Testing with Rectangles and L-Shaped Polygons

A strong test suite **should not merely re-implement shoelace in two separate functions**, as both functions could share the same indexing or sign bug.

### Rectangle Oracle

Given corner (x,y), width w>0, height h>0, geometric area must be:

**A=w·h**,

**|S|=2·w·h**.

Generate many rectangles with negative/positive x, y and varying w, h. Test both CCW and CW:

- CCW → S=+2wh.
- CW → S=−2wh.
- Reversing order → flips sign.
- Translating by the same vector → preserves S.

This tests directly against the rectangle area formula, **independent of summing cross products**.

### Concave L-Shaped Polygon Oracle

With vertices:

~~~text
(0,0), (w,0), (w,b),
(a,b), (a,h), (0,h)
~~~

where **0<a<w** and **0<b<h**, the area from two rectangles is:

**A=w·b+a·(h−b)**.

Shoelace must return **S=2A** in the order above, and **−2A** when reversed.

Using hundreds of random w, h, a, b tuples catches bugs that pass on convex polygons yet fail on concave ones.

### Translation with Huge Coordinates

Adding Tₓ=10^30, Tᵧ=−10^30 to all vertices must keep S **unchanged**. This test easily exposes implementations that multiply/subtract in `long` or `double` before converting to `BigInteger`.

### Self-Intersecting Polygons

Include a bow-tie example with S=0 in tests to verify the API distinguishes **signed area** from **union area** and never falsely claims "the geometric union area is 0" on self-intersecting input.

## 24. Independent Testing via Pick's Theorem

For small simple lattice polygons, Pick's theorem provides another oracle:

**|S| = 2I+B−2**.

A testing workflow:

1. Generate random integer points and take their **convex hull** to ensure a simple boundary.
2. Compute S using the shoelace function under test.
3. For every integer point in a small bounding box, check if it lies **strictly inside** the hull. Count I.
4. Compute B via **Σ gcd(|Δx|,|Δy|)** along hull edges.
5. Compare **|S|** with **2I+B−2**.

This is a fundamentally different oracle: counting lattice points rather than summing cross products.

### Boundary Points

When counting I, **do not count edge points** as interior points. A point lies on segment AB if:

- cross(B−A,P−A)=0.
- P's x and y lie within the inclusive coordinate bounds between A and B.

If point-in-polygon uses ray casting, handle boundary points first so they are never miscounted.

### Scope of Pick's Theorem Testing

Use only for **simple lattice polygons**. Polygons with holes require an Euler-characteristic adjustment; self-intersecting polygons or overlapping edges do not satisfy raw 2I+B−2.

## 25. Common Mistakes

1. **Forgetting to connect the last vertex back to the first**, missing the final cross term.
2. **Double-counting the closing term** when both repeating P₀ in the list and looping incorrectly.
3. **Swapping x/y order in cross**, flipping the sign.
4. **Using xᵢyᵢ instead of xᵢyᵢ₊₁**, breaking the formula.
5. **Taking abs of each cross before summing**, instead of abs of the total sum.
6. **Forgetting to divide by 2**, returning twice the area.
7. **Using integer division S/2**, losing the `.5` for integer coordinates.
8. **Forgetting abs when non-negative area is required** for a simple polygon.
9. **Taking abs too early on each hole ring**, adding holes instead of subtracting them.
10. **Confusing CW/CCW signs under y-down screen coordinates**, without documenting the axis convention.
11. **Sorting vertices by x or y before computing**, changing the boundary and potentially introducing self-intersections.
12. **Applying |S|/2 to a self-intersecting polygon and calling it union area**, yielding large errors.
13. **Claiming S=0 means empty geometry**, even though a bow-tie has S=0 and positive regions.
14. **Assuming polygons must be convex**, overlooking applicability to simple concave polygons.
15. **Mishandling collinear edges or consecutive duplicate vertices**, introducing bugs if points are removed improperly.
16. **Using `int` for coordinate products**, overflowing rapidly.
17. **Using `long` without proving bounds on products and sums**, overflowing on large coordinates.
18. **Multiplying in `long` before calling `BigInteger.valueOf`**, passing an already-corrupted value.
19. **Subtracting `long` coordinates before converting to `BigInteger`**, risking overflow.
20. **Converting huge integer coordinates to `double`**, losing precision and reporting wrong areas.
21. **Using `BigDecimal`/`double` to print `.5` when S is an integer**, adding unnecessary complexity/risk.
22. **Printing signed area with the wrong sign for odd negative S**, e.g., -3/2 must be -1.5.
23. **Failing to specify simple vs. self-intersecting polygons**, leaving "area" ambiguous.
24. **Failing to specify outer/hole ring conventions**, summing signed rings incorrectly.
25. **Confusing vertex count with edge count**, a closed ring of n vertices has n edges.
26. **Mishandling array bounds for n=0/1/2**, causing out-of-bounds access.
27. **Assuming every edge cross term has the same sign when a polygon is CCW**, which is false.
28. **Confusing three-point `orientation(A,B,C)` with the sign of the total sum for a concave polygon**, drawing wrong conclusions.
29. **Applying Pick's formula to self-intersecting polygons or polygons with holes without adjustment**, violating its hypotheses.
30. **Failing to test area under huge coordinate translations**, missing cancellation/overflow bugs.
31. **Failing to test vertex-order reversal**, missing sign bugs in the sum.
32. **Assuming `BigInteger` uses negligible resources**, ignoring memory/CPU limits on huge inputs.
33. **Rounding areas too early before summing multiple shapes**, accumulating error.
34. **Forgetting that scaling both coordinates by k scales area by k²**, getting wrong units.
35. **Passing points in scan/input order rather than boundary order**, computing the area of a different path.
36. **Arbitrarily removing repeated vertices when doing so alters topology**, especially with multi-ring or non-simple boundaries.
37. **Failing to distinguish even–odd and winding interiors**, getting wrong results on self-intersecting curves.
38. **Treating signed area 0 as a defined CCW/CW orientation**, when orientation has no sign there.
39. **Using y-down winding conventions with a y-up algorithm**, inverting orientation results.
40. **Believing `BigInteger` shoelace directly returns area units**, forgetting S is **twice** the signed area.

## 26. Practice Exercises

**Exercise 1 — Triangle.** Compute S and A for (0,0),(4,0),(0,3).  
**Answer:** S=12, A=6, CCW.

**Exercise 2 — Reversal.** Reverse the vertex order of the triangle in Exercise 1.  
**Answer:** S=−12, signed area −6, area still 6.

**Exercise 3 — Half unit.** Given (0,0),(3,0),(0,1).  
**Answer:** S=3, A=1.5.

**Exercise 4 — Rectangle.** Given (1,1),(6,1),(6,4),(1,4).  
**Answer:** A=15.

**Exercise 5 — Concave.** Given (0,0),(6,0),(6,2),(2,2),(2,5),(0,5).  
**Answer:** A=18.

**Exercise 6 — Collinear vertex.** Insert (2,0) between (0,0) and (5,0) on the bottom edge of a rectangle.  
**Answer:** Area is unchanged.

**Exercise 7 — Closing edge.** If a list already ends with P₀, how much does the closing edge from P₀ to P₀ contribute?  
**Answer:** cross(P₀,P₀)=0.

**Exercise 8 — Bow-tie.** Given (0,0),(4,4),(0,4),(4,0).  
**Answer:** S=0, yet one must not conclude the union area is 0.

**Exercise 9 — Hole ring.** Outer ring area 100, CW hole area 9.  
**Answer:** S_net=182, A_net=91.

**Exercise 10 — Translation.** Shift all vertices by vector (12345678901234567890,−9999999999999999999).  
**Answer:** S and A are unchanged with exact arithmetic.

**Exercise 11 — Long overflow.** What is S for a square of side 10^10?  
**Answer:** S=2·10^20, exceeding `long`.

**Exercise 12 — Decimal coordinates.** Multiplying both x and y by SCALE=100 changes S' relative to original S how?  
**Answer:** S'=10000S; the area in original units must be divided by 10000.

**Exercise 13 — Pick.** What are I and B for a 5×3 rectangle?  
**Answer:** I=8, B=16; A=8+8−1=15.

**Exercise 14 — Spot the bug.** Why cannot `Σ|cross(Pᵢ,Pᵢ₊₁)|` replace `|Σcross|`?  
**Answer:** It loses the cancellation of signed areas, overcounting regions.

**Exercise 15 — Screen orientation.** Negate every y-coordinate of a mathematically CCW polygon.  
**Answer:** S flips sign, while area |S|/2 stays unchanged.

**Exercise 16 — Streaming sum.** Write a version keeping only the first vertex, previous vertex, and sum.  
**Hint:** After reading all points, remember to add `cross(last,first)`.

**Exercise 17 — Exactness guarantee.** If coordinates reach 10^30 and exactness is required, which Java type should be used?  
**Answer:** `BigInteger` for coordinates, products, and the sum.

**Exercise 18 — Self-intersecting union.** If a problem asks for the even-odd area of a self-intersecting path, is shoelace alone sufficient?  
**Answer:** No; region decomposition or an algorithm implementing the chosen fill rule is needed.

**Exercise 19 — Testing.** Why are random rectangles and Pick's theorem more valuable than comparing two shoelace implementations?  
**Answer:** Those two oracles use independent geometric formulas capable of catching bugs shared across shoelace implementations.

**Exercise 20 — Complexity.** With n vertices and O(1) coordinate operations, what is shoelace's time complexity?  
**Answer:** O(n), a single pass over the edges.

## 27. Summary and Application Checklist

Before applying the shoelace formula, verify:

1. Is the **vertex list in boundary traversal order**, rather than an unsorted point set?
2. Is the polygon **simple and non-self-intersecting**? If self-intersecting, does the problem ask for signed area or union area under a specific fill rule?
3. Is the coordinate system **y-up or y-down**, and how are CCW/CW defined?
4. Is the **last-to-first closing edge** included in the sum?
5. Is **S=Σ(xᵢyᵢ₊₁−xᵢ₊₁yᵢ)** computed with consistent signs?
6. When computing geometric area of a simple polygon, is **|S|/2** used rather than Σ|cross|/2?
7. With integer coordinates, is **exact integer S** preserved so `.5` is not lost?
8. Could any product, difference, or sum overflow **`int`/`long`**? If so, convert to `BigInteger` **before calculating**.
9. With multiple rings, do outer/hole rings follow **compatible orientations** and known containment?
10. With scaled decimal coordinates, is area divided by **the product of both axis scale factors**?
11. Have **triangles, rectangles, concave polygons, CW order, collinear points, bow-ties, and huge coordinates** been tested?
12. Have you verified **reversing order flips sign**, **translation preserves S**, and areas of basic shapes against independent oracles?
13. Is **simple-polygon validation**, edge intersection handling, clipping, or region union needed? Those capabilities **do not come automatically** from a shoelace loop.
14. In complexity analysis, distinguish **O(n) arithmetic operations** from bit complexity when coordinates are `BigInteger`.

**Conclusion:** For a simple polygon with properly ordered vertices, summing the cross products of consecutive vertex pairs, taking the absolute value, and dividing by two yields the area in **O(n)** operations. Keeping **twice the signed area** as an exact integer is safe, clean, and easy to test; self-intersecting paths, hole rings, and differing coordinate conventions must be handled according to the problem's **specific geometric semantics**.
