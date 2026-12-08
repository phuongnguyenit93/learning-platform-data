# Points, Bounding Boxes, and Queries on Multi-Dimensional Data

## 1. Why Do We Need Spatial Indexes?

Many problems store data with positions or coordinates:

- Maps store coordinates of stores, bus stops, and intersections.
- Image systems store positions of detected regions in images.
- CAD applications store points, line segments, and rectangles in drawings.
- Analytics systems store data points with multiple numeric attributes.
- Games store positions of characters and objects in 2D or 3D space.

If we need to find all points inside a region, the simple approach is to iterate through all n points and check each point. Such a query costs O(n) checks. When the number of points is large and queries repeat frequently, we need a **spatial index** to eliminate regions that are guaranteed to contain no results early.

Two foundational concepts are:

- **Multi-dimensional point:** a position described by d coordinates.
- **Bounding box:** a rectangular region in 2D or a box in d dimensions that encloses a set of points or an object.

The index stores points or groups of objects together with their bounding boxes. When querying, we compare the search region with the bounding boxes; if two regions do not intersect, the entire corresponding group can be skipped.

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, learners build foundations through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; the focus is on invariants, operations, and time/space complexity to choose the appropriate structure. This lesson in the **Spatial Indexes** chapter introduces points, bounding boxes, and how to use them to organize queries on multi-dimensional data.

After this lesson, you will be able to:

1. Represent points in d-dimensional space.
2. Construct an axis-aligned bounding box (AABB) for a set of points or an object.
3. Check whether a point lies inside a box and whether two boxes intersect.
4. Describe range queries and nearest-neighbor queries.
5. Explain how bounding boxes help prune branches in an index.
6. Implement a simple KD-tree with a bounding box at each node.
7. Analyze query cost, worst-case bounds, and the effect of dimensionality.

## 2. Points in d-Dimensional Space

A d-dimensional point is an ordered tuple of d coordinates:

\[
p=(x_1,x_2,\ldots,x_d).
\]

Examples:

| Space | Point | Meaning |
| --- | --- | --- |
| 1D | (7) | A position on a number line |
| 2D | (3, 5) | Position on a plane |
| 3D | (2, 4, 1) | Position in space |
| 4D | (0.2, 0.8, 12, 5) | Four numeric attributes of a record |

Coordinates do not have to be geographic locations. They can be normalized attributes, image features, or measured quantities.

### 2.1. Coordinate Order Is Part of the Data

The point (2, 7) is different from the point (7, 2). All operations must use the same dimension order:

- Dimension 0 could be x or longitude.
- Dimension 1 could be y or latitude.
- Subsequent dimensions must have defined meanings and units.

If (longitude, latitude) is used when building the index, but (latitude, longitude) is used when querying, the results may be wrong even though every value is valid.

### 2.2. Points Must Have the Same Number of Dimensions

A d-dimensional index requires every point to have exactly d coordinates. A 2D point cannot be compared directly with a 3D point unless a mapping or conversion rule is defined.

A dimension can be an integer or a floating-point number. In the Python example, coordinates are converted to float and must be finite numbers; NaN and infinity are rejected so that comparisons behave consistently.

### 2.3. Coincident Points

Two records can have the same coordinates:

~~~text
P1 = (4, 6)
P2 = (4, 6)
~~~

They may be two different objects at the same location. A point index can store both records. If the application needs to distinguish them, store an additional record ID alongside the coordinates.

## 3. Axis-Aligned Bounding Box (AABB)

An **axis-aligned bounding box (AABB)** is a bounding box whose edges are parallel to the coordinate axes. In d dimensions, a box is defined by two vectors:

- **lower = (l1, l2, ..., ld):** the minimum coordinate along each dimension.
- **upper = (u1, u2, ..., ud):** the maximum coordinate along each dimension.

Validity condition:

\[
l_i\le u_i\quad\text{for all }i.
\]

A point p lies inside the closed box B when:

\[
l_i\le p_i\le u_i\quad\text{for all }i.
\]

2D box example:

~~~text
y
^
|       upper=(8,7)
|       +---------+
|       |  * P    |
|       |         |
|   +---+---------+
|   lower=(2,2)
+--------------------> x
~~~

A bounding box may contain only a single point; in that case lower = upper = that point. It can also have width 0 along some dimensions.

### 3.1. Bounding Box of a Set of Points

For a set of points S, the smallest axis-aligned bounding box is computed independently along each dimension:

\[
l_i=\min_{p\in S}p_i,\qquad
u_i=\max_{p\in S}p_i.
\]

Example:

~~~text
P1 = (1, 4)
P2 = (5, 2)
P3 = (3, 8)
P4 = (7, 5)

lower = (1, 2)
upper = (7, 8)
~~~

This box contains all four points. It may also contain many positions that have no data points; that is the empty space inside the bounding box.

### 3.2. Bounding Box of Geometric Objects

A line segment, polygon, or complex shape can also be enclosed by an AABB. For a polygon, we simply take the min/max of all vertex coordinates to form the bounding box.

The bounding box is usually larger than or equal to the true region of the object. Therefore, bounding boxes are suitable for **fast candidate filtering**, though they are not always sufficient to conclude that two geometries actually intersect.

## 4. Bounding Boxes in d Dimensions

In 3D, an AABB is a rectangular cuboid with six faces parallel to the coordinate planes. In d dimensions, it is the Cartesian product of d intervals:

\[
B=[l_1,u_1]\times[l_2,u_2]\times\cdots\times[l_d,u_d].
\]

Each dimension contributes an independent interval. A point belongs to the box when it belongs to all d intervals.

3D example:

~~~text
lower = (0, 2, 1)
upper = (5, 8, 4)

P = (3, 5, 2)  -> inside the box
Q = (3, 9, 2)  -> outside the box because the second dimension exceeds 8
~~~

The number of dimensions d directly affects the cost:

- Checking whether a point is in a box takes O(d).
- Checking whether two boxes intersect takes O(d).
- Computing the distance from a point to a box takes O(d).

When d is a small constant such as 2 or 3, these operations are very cheap. As d grows high, both computation cost and pruning effectiveness can change significantly.

## 5. Boundary Conventions: Closed and Half-Open Boxes

In this lesson, an AABB defaults to a **closed box**:

\[
[l_i,u_i].
\]

Points lying exactly on the boundary are considered to belong to the box. Two boxes that only touch at an edge or a corner are also considered to intersect.

Example of two 1D boxes:

~~~text
A = [1, 4]
B = [4, 7]
~~~

Under the closed convention, they intersect at point 4.

Some applications, such as grid-cell partitioning, use half-open boxes [lower, upper) to avoid a point on a boundary belonging to two adjacent cells simultaneously. Both conventions can be used, but they must be consistent across:

- Constructing boxes.
- Checking point-in-box containment.
- Checking intersection.
- Partitioning and pagination.

Do not mix `<` and `<=` conditions arbitrarily.

## 6. Checking Point-in-Box Containment

For a closed box B and a point p, the condition is:

\[
contains(B,p)=
\bigwedge_{i=1}^{d}(l_i\le p_i\le u_i).
\]

Example:

~~~text
B = [(2, 2), (7, 8)]
P = (7, 8) -> inside the box because boundaries are included
Q = (7.1, 8) -> outside the box
~~~

The algorithm iterates through each dimension and returns False immediately when it detects a coordinate out of bounds. If all dimensions are valid, it returns True.

## 7. Checking Whether Two Boxes Intersect

Two closed boxes A and B intersect when their projected intervals intersect along **every dimension**.

Along dimension i, two intervals [a_i, A_i] and [b_i, B_i] do not intersect if:

\[
A_i < b_i\quad\text{or}\quad B_i < a_i.
\]

Therefore, two boxes intersect when no dimension is separated:

\[
intersects(A,B)=
\bigwedge_{i=1}^{d}
(a_i\le B_i\land b_i\le A_i).
\]

2D example:

~~~text
A = [(1,1), (5,5)]
B = [(4,3), (7,6)]  -> intersect
C = [(6,1), (8,4)]  -> does not intersect with A
~~~

Boxes A and C are separated along the x dimension because 5 < 6. Separation along a single dimension is sufficient to conclude that two boxes do not intersect.

## 8. Box Containment and Union of Two Boxes

### 8.1. Box A Contains Box B

For closed boxes, A contains B when:

\[
a_i\le b_i\quad\text{and}\quad B_i\le A_i
\]

for every dimension i.

This is useful when an index node has a bounding box covering all child nodes. If the query box completely contains the node's box, every point in the node satisfies the range query; we can collect the entire group without checking each point individually.

### 8.2. Bounding Box of Two Boxes

The smallest axis-aligned bounding box containing A and B has:

\[
lower_i=\min(a_i,b_i),\qquad
upper_i=\max(A_i,B_i).
\]

This is the bounding-box union operation. It does not mean the interior geometric region is the exact union of A and B; it is only the smallest rectangular box covering both.

## 9. Point-to-Point Distance

For two points p and q in d-dimensional Euclidean space, the Euclidean distance is:

\[
dist(p,q)=\sqrt{\sum_{i=1}^{d}(p_i-q_i)^2}.
\]

In distance-comparison algorithms, squared distance can be used:

\[
dist^2(p,q)=\sum_{i=1}^{d}(p_i-q_i)^2.
\]

No square root is needed until returning the final result, because square root is an increasing function on non-negative numbers.

### 9.1. 2D Example

With p=(1,2), q=(4,6):

\[
dist^2=3^2+4^2=25,\qquad dist=5.
\]

### 9.2. Unit Normalization

If one dimension is measured in meters and another in milliseconds, direct Euclidean distance may not be meaningful. Dimensions need to be normalized or assigned weights before using nearest-neighbor search.

For geographic latitude/longitude data, Euclidean distance on degrees of longitude/latitude is not accurate ground distance. Geographic applications require an appropriate projection or spherical distance formula, and the index must use bounding bounds compatible with that metric.

## 10. Minimum Distance from a Point to a Box

This is an essential calculation for pruning nearest-neighbor queries.

Given a point q and a box B, along each dimension:

- If q_i lies within [l_i,u_i], the deviation in that dimension is 0.
- If q_i < l_i, the deviation is l_i − q_i.
- If q_i > u_i, the deviation is q_i − u_i.

Let:

\[
\delta_i=
\max(l_i-q_i,\ 0,\ q_i-u_i).
\]

Then:

\[
dist^2(q,B)=\sum_{i=1}^{d}\delta_i^2.
\]

This is a lower bound on the distance from q to any point inside B. No point inside the box can be closer to q than the minimum distance from q to the box.

### 10.1. Example

~~~text
B = [(2, 3), (6, 7)]
q = (8, 5)

delta_x = 8 - 6 = 2
delta_y = 0

distance_squared(q, B) = 2^2 + 0^2 = 4
~~~

Every point in B is at least 2 units away from q. If we have already found a point only 1.5 units away from q, the entire box B can be skipped.

## 11. Range Query

A range query takes a query box Q and returns all points lying inside Q:

\[
R(Q)=\{p\in S\mid contains(Q,p)\}.
\]

Brute-force approach:

1. Iterate over every point p.
2. Check whether p lies inside Q.
3. If so, add p to the result.

The cost is O(nd) for n d-dimensional points. A spatial index tries to skip groups of points whose bounding boxes do not intersect Q.

### 11.1. Three Relationships Between a Node Box and a Query Box

For a bounding box N of a group of points and a query box Q:

- **Disjoint:** skip the entire group.
- **Q contains N:** every point in the group lies inside the query region; the entire group can be collected.
- **Partial intersection:** child nodes must be examined or points at the leaf must be checked.

This is the basic **pruning** principle.

### 11.2. Bounding Boxes Are Not Exact Results for All Geometries

If the index stores polygons or lines, intersection between an object's AABB and Q only indicates that the object may be relevant. When bounding boxes intersect, an exact geometric check is still required if the query demands that the polygon/line truly lies inside or intersects region Q.

For a set of points, the query box and the point-in-box check form the exact condition.

## 12. Nearest-Neighbor Query

A nearest-neighbor query takes a point q and finds the data point p with the smallest distance to q:

\[
NN(q)=\arg\min_{p\in S}dist(q,p).
\]

Brute force computes the distance to every point, costing O(nd). An index with bounding boxes can eliminate groups whose distance lower bound is greater than the best distance found so far.

### 12.1. Pruning Procedure

1. Start from the index root.
2. Compute the minimum distance from q to the node's bounding box.
3. If the lower bound is greater than the current best distance, skip the node.
4. If it is a leaf node, compute the distance to each point in the leaf.
5. If it is an internal node, visit the child whose box is closer to q first to obtain a good candidate early.
6. Update the best result when a closer point is found.

Comparing squared distances avoids taking square roots inside the loop.

### 12.2. The Pruning Condition Must Be Safe

If the box's lower bound is **greater than** the best distance, it is guaranteed that no point in the box improves the result.

If the lower bound equals the best distance, the box may contain a tied point. If the API needs to return all tied points or has a tie-breaking rule, the equality case must not be skipped arbitrarily.

In the Python example below, we only prune when the lower bound is strictly greater than the best distance and choose the point with the smaller coordinate tuple when distances are tied. Therefore, branches that could contain tied results are still examined.

## 13. Families of Spatial Indexes

Bounding boxes appear in many structures, though how they partition data differs:

| Structure | Organization | Suitable for |
| --- | --- | --- |
| Uniform grid | Partitions space into fixed-size cells | Relatively uniform data distribution, local queries |
| Quadtree | Divides a 2D region into four subregions | Maps, images, non-uniform 2D data |
| Octree | Divides a 3D region into eight subregions | 3D space, object models |
| KD-tree | Splits points along alternating or chosen coordinate axes | Point sets, nearest-neighbor and range queries in low dimensions |
| R-tree | Groups objects using potentially overlapping bounding boxes | Geometric objects with extent such as lines, polygons, regions |

### 13.1. KD-tree

A KD-tree typically partitions points along one dimension at each node. A node may store a splitting axis and a split value; points are routed to the left/right branch based on their coordinate along that axis.

The leaf-oriented variant in this lesson stores points at leaf nodes. Each node stores an AABB covering all points in its subtree. During range queries or nearest-neighbor queries, the AABB helps prune branches.

### 13.2. R-tree

An R-tree is designed for objects with area/volume such as boxes, lines, and polygons. Each internal node stores the bounding boxes of its child nodes. Boxes may overlap, so a query may need to visit multiple branches.

An R-tree uses bounding boxes to produce a candidate set; exact geometric checks are still performed in the final filtering step if needed.

## 14. Implementing Bounding Boxes in Python

We use closed boxes with two tuples lower and upper. This example requires finite numeric coordinates and matching dimensions.

~~~python
import math


def coordinates(values):
    result = tuple(float(value) for value in values)
    if not result:
        raise ValueError("point must have at least one dimension")
    if not all(math.isfinite(value) for value in result):
        raise ValueError("coordinates must be finite")
    return result


class Box:
    def __init__(self, lower, upper):
        self.lower = coordinates(lower)
        self.upper = coordinates(upper)
        if len(self.lower) != len(self.upper):
            raise ValueError("lower and upper must have the same number of dimensions")
        if any(lo > hi for lo, hi in zip(self.lower, self.upper)):
            raise ValueError("each lower must be less than or equal to upper")

    @property
    def dimensions(self):
        return len(self.lower)

    def contains_point(self, point):
        point = coordinates(point)
        if len(point) != self.dimensions:
            raise ValueError("dimension mismatch")
        return all(
            lo <= value <= hi
            for lo, value, hi in zip(self.lower, point, self.upper)
        )

    def intersects(self, other):
        if self.dimensions != other.dimensions:
            raise ValueError("dimension mismatch")
        return all(
            a_lo <= b_hi and b_lo <= a_hi
            for a_lo, a_hi, b_lo, b_hi in zip(
                self.lower, self.upper, other.lower, other.upper
            )
        )

    def contains_box(self, other):
        if self.dimensions != other.dimensions:
            raise ValueError("dimension mismatch")
        return all(
            a_lo <= b_lo and b_hi <= a_hi
            for a_lo, a_hi, b_lo, b_hi in zip(
                self.lower, self.upper, other.lower, other.upper
            )
        )

    def distance_squared_to_point(self, point):
        point = coordinates(point)
        if len(point) != self.dimensions:
            raise ValueError("dimension mismatch")

        total = 0.0
        for value, lo, hi in zip(point, self.lower, self.upper):
            if value < lo:
                delta = lo - value
            elif value > hi:
                delta = value - hi
            else:
                delta = 0.0
            total += delta * delta
        return total

    @classmethod
    def from_points(cls, points):
        points = [coordinates(point) for point in points]
        if not points:
            raise ValueError("at least one point is required")
        dimensions = len(points[0])
        if any(len(point) != dimensions for point in points):
            raise ValueError("points must have the same number of dimensions")

        lower = tuple(min(p[i] for p in points) for i in range(dimensions))
        upper = tuple(max(p[i] for p in points) for i in range(dimensions))
        return cls(lower, upper)
~~~

### 14.1. Box Check Example

~~~python
box = Box((2, 2), (7, 8))

assert box.contains_point((2, 2))
assert box.contains_point((7, 8))
assert not box.contains_point((7.1, 8))

touching = Box((7, 3), (9, 6))
separate = Box((8, 3), (9, 6))

assert box.intersects(touching)  # Touches boundary at x = 7.
assert not box.intersects(separate)
assert box.distance_squared_to_point((9, 5)) == 4
~~~

## 15. KD-Tree Augmented with Bounding Boxes

We build a leaf-oriented KD-tree:

- Internal nodes store the splitting axis, split value, and two child nodes.
- Leaf nodes store a small group of points.
- Every node, both internal and leaf, stores an AABB covering all points in its subtree.

During a range query, if a node's AABB does not intersect the query box, the entire subtree can be skipped. During a nearest-neighbor query, if the minimum distance to the AABB is greater than the best result, the subtree can also be skipped.

### 15.1. Choosing the Axis and Splitting Points

At each node, choose the dimension with the largest spread:

\[
axis=\arg\max_i(upper_i-lower_i).
\]

Sort the points by their coordinate along that axis and split at the median. Splitting at the median keeps the number of points in both branches nearly equal, avoiding an unbalanced tree simply because the data was already ordered.

If the number of points does not exceed leaf_size, create a leaf node. If all points have the same coordinates, also keep them in a single leaf because further splitting does not produce a useful spatial partition.

### 15.2. Node Structure

~~~text
KDNode
  box          # AABB of all points in the subtree
  axis         # splitting axis at internal node
  split        # split coordinate
  left
  right
  points       # present only at leaf nodes
~~~

The parent node's bounding box contains the bounding boxes of its two child nodes. This is the invariant that keeps the query algorithm safe when pruning.

## 16. Implementing the KD-Tree in Python

The example below is a static index for d-dimensional real-valued points. Each point is normalized into a float tuple; points with duplicate coordinates are still kept as separate elements.

~~~python
class KDNode:
    def __init__(
        self,
        box,
        points=None,
        axis=None,
        split=None,
        left=None,
        right=None,
    ):
        self.box = box
        self.points = points
        self.axis = axis
        self.split = split
        self.left = left
        self.right = right

    @property
    def is_leaf(self):
        return self.points is not None


class KDTree:
    def __init__(self, points, leaf_size=8):
        if type(leaf_size) is not int or leaf_size < 1:
            raise ValueError("leaf_size must be a positive integer")

        normalized = [coordinates(point) for point in points]
        if normalized:
            dimensions = len(normalized[0])
            if any(len(point) != dimensions for point in normalized):
                raise ValueError("points must have the same number of dimensions")
        else:
            dimensions = None

        self.dimensions = dimensions
        self.leaf_size = leaf_size
        self.root = self._build(normalized) if normalized else None

    def _build(self, points):
        box = Box.from_points(points)
        dimensions = len(box.lower)
        spread = [
            box.upper[i] - box.lower[i]
            for i in range(dimensions)
        ]

        if len(points) <= self.leaf_size or max(spread) == 0:
            return KDNode(box, points=tuple(points))

        axis = max(range(dimensions), key=lambda i: spread[i])
        ordered = sorted(points, key=lambda point: point[axis])
        middle = len(ordered) // 2

        if middle == 0 or middle == len(ordered):
            return KDNode(box, points=tuple(points))

        return KDNode(
            box=box,
            axis=axis,
            split=ordered[middle][axis],
            left=self._build(ordered[:middle]),
            right=self._build(ordered[middle:]),
        )

    def range_query(self, query_box):
        if not isinstance(query_box, Box):
            raise TypeError("query_box must be a Box")
        if self.root is None:
            return []
        if query_box.dimensions != self.dimensions:
            raise ValueError("dimension mismatch")

        result = []

        def visit(node):
            if not node.box.intersects(query_box):
                return

            if node.is_leaf:
                for point in node.points:
                    if query_box.contains_point(point):
                        result.append(point)
                return

            visit(node.left)
            visit(node.right)

        visit(self.root)
        return result

    def nearest(self, query_point):
        if self.root is None:
            return None

        query_point = coordinates(query_point)
        if len(query_point) != self.dimensions:
            raise ValueError("dimension mismatch")

        best_point = None
        best_distance_squared = math.inf

        def visit(node):
            nonlocal best_point, best_distance_squared

            lower_bound = node.box.distance_squared_to_point(query_point)
            if lower_bound > best_distance_squared:
                return

            if node.is_leaf:
                for point in node.points:
                    distance_squared = sum(
                        (a - b) ** 2
                        for a, b in zip(point, query_point)
                    )
                    if (
                        distance_squared < best_distance_squared
                        or (
                            distance_squared == best_distance_squared
                            and (
                                best_point is None
                                or point < best_point
                            )
                        )
                    ):
                        best_point = point
                        best_distance_squared = distance_squared
                return

            children = [node.left, node.right]
            children.sort(
                key=lambda child:
                    child.box.distance_squared_to_point(query_point)
            )
            for child in children:
                visit(child)

        visit(self.root)
        return best_point, math.sqrt(best_distance_squared)
~~~

### 16.1. Why Store a Box at Every Node?

A range query can check the query box against the node box before going deeper. A nearest query can compute a lower bound to the node box without inspecting every point in the subtree.

If the box does not intersect the query region or its distance lower bound is already greater than the best result, we eliminate the entire group with a single O(d) check.

### 16.2. Leaf Nodes and leaf_size

leaf_size controls the maximum number of points in a leaf, except when all points share identical coordinates, in which case a leaf may exceed the threshold to avoid pointless splitting.

- Small leaves: tighter bounding boxes, potentially better pruning, but the tree has more nodes.
- Large leaves: fewer nodes in the tree, but each query must check more points inside a leaf.

There is no single best leaf_size for every data distribution; it must be measured on the actual workload.

## 17. Range Query and Nearest-Neighbor Examples

~~~python
points = [
    (2, 3),
    (5, 4),
    (9, 6),
    (4, 7),
    (8, 1),
    (7, 2),
]

index = KDTree(points, leaf_size=2)

window = Box((3, 1), (8, 5))
found = index.range_query(window)

assert set(found) == {
    (5.0, 4.0),
    (8.0, 1.0),
    (7.0, 2.0),
}

nearest_point, distance = index.nearest((6, 3))
assert nearest_point == (5.0, 4.0)
assert math.isclose(distance, math.sqrt(2))
~~~

Points (5,4) and (7,2) are both at distance sqrt(2) from (6,3). The implementation uses lexicographical tie-breaking on the coordinate tuple, so (5,4) is selected.

The order of points in a range query result depends on the tree traversal order; if the API requires deterministic ordering, sort the result by key or ID at the final step.

### 17.1. Empty Index

~~~python
empty_index = KDTree([])

assert empty_index.range_query(Box((0, 0), (1, 1))) == []
assert empty_index.nearest((0, 0)) is None
~~~

For an empty index, there is no dimension to validate the query against; the example returns an empty result/None without needing to know the query's dimensionality.

### 17.2. Cross-Checking Against Brute Force

In testing, brute force is a simple oracle to verify index results:

~~~python
expected_range = [
    point for point in points
    if window.contains_point(point)
]
assert sorted(found) == sorted(expected_range)

expected_nearest = min(
    points,
    key=lambda point: (
        sum((a - b) ** 2 for a, b in zip(point, (6.0, 3.0))),
        point,
    ),
)
assert nearest_point == expected_nearest
assert index.validate()
~~~

Brute force is only for testing or small datasets; it is not the query method the index is optimizing.

### 17.3. Validating KD-Tree Invariants

Add the following method to the KDTree class:

~~~python
    def validate(self):
        if self.root is None:
            return True

        def inspect(node):
            if node.is_leaf:
                if not node.points:
                    raise AssertionError("leaf node has no points")
                exact_box = Box.from_points(node.points)
                if (
                    node.box.lower != exact_box.lower
                    or node.box.upper != exact_box.upper
                ):
                    raise AssertionError("leaf box does not match points")
                return

            if node.left is None or node.right is None:
                raise AssertionError("internal node must have two children")
            if not node.box.contains_box(node.left.box):
                raise AssertionError("parent box does not contain left box")
            if not node.box.contains_box(node.right.box):
                raise AssertionError("parent box does not contain right box")
            if node.left.box.upper[node.axis] > node.split:
                raise AssertionError("left branch point exceeds split plane")
            if node.right.box.lower[node.axis] < node.split:
                raise AssertionError("right branch point precedes split plane")

            inspect(node.left)
            inspect(node.right)

        inspect(self.root)
        return True
~~~

The validator checks that leaf boxes match their points, parent boxes contain child boxes, and both branches respect the split plane. It traverses every node so it takes O(n) time and should only be used in tests/debugging.

## 18. How Range Query Prunes Branches

Suppose the root has bounding box N covering all points in the tree. Query Q:

1. If N does not intersect Q, return immediately.
2. If N intersects Q and is an internal node, examine both child nodes.
3. If N intersects Q and is a leaf node, check each point in the leaf.

~~~text
                 Root box
                /        \
          Left box      Right box
           /   \          /   \
         leaf  leaf     leaf  leaf

Query box only intersects Right box
=> skip entire Left box
=> only examine leaves on the right whose box intersects query
~~~

A node's bounding box is an outer bound. If it does not intersect Q, it is guaranteed that no descendant point lies in Q. If it does intersect Q, it is not yet guaranteed that any point lies in Q; we must descend further or check points.

## 19. How Nearest-Neighbor Prunes Branches

Suppose the best candidate found so far is at squared distance D from q. For a node with bounding box B:

\[
LB^2=dist^2(q,B).
\]

If LB² > D, every point in B is farther from q than the best candidate; the node can be skipped.

If LB² ≤ D, the node may still contain a better or tied point; it must be examined further.

### 19.1. Why Visit the Closer Child First?

Visiting the box with the smaller lower bound first often helps find a good candidate early. The smaller D becomes, the more distant boxes can be pruned.

This is a performance-improving heuristic; correctness comes from the box lower bound and the safe pruning condition, not from choosing the closer branch first.

## 20. Complexity and Limitations of Spatial Indexes

Let:

- n: number of points.
- d: number of dimensions.
- k: number of returned points.
- v: number of index nodes visited during a query.

### 20.1. Building a KD-Tree

The implementation in this lesson sorts points at each recursive level to split at the median. For fixed d:

\[
T_{build}=O(n\log^2 n).
\]

Each level processes O(n log n) total work from sorting groups; the tree has O(log n) levels when split evenly. Creating boxes takes an additional O(d n log n), which is absorbed into the upper bound for fixed d.

Build cost can be reduced using expected linear-time selection or maintaining pre-sorted lists along each axis, at the expense of a more complex algorithm.

### 20.2. Range Query

Cost depends on the number of nodes and points actually examined:

\[
O(dv+d\,c),
\]

where c is the number of points in the visited leaves. The upper bound remains O(nd) if bounding boxes fail to prune.

One should not claim that range queries are always O(log n + k). With unfavorable data distributions or large query boxes, a KD-tree may have to visit almost the entire tree.

### 20.3. Nearest Neighbor

Nearest-neighbor queries can be significantly faster than brute force when bounding boxes prune well. However, the worst case remains O(nd), as the algorithm may have to check every point.

### 20.4. Memory

Each point is stored in a leaf. Index nodes store a bounding box with d min/max pairs, along with links and split metadata. With fixed leaf_size and fixed d, total memory is O(nd) coordinates plus O(n) nodes; this can be written concisely as O(nd+n).

## 21. Curse of Dimensionality

KD-trees are typically most effective in low or moderate dimensions. As d increases:

- Box checks increase in cost with d.
- Bounding boxes of many groups may intersect the query region.
- Distance lower bounds to boxes may become loose.
- Many branches cannot be pruned, making queries approach brute force.

This is a manifestation of the **curse of dimensionality**: high-dimensional space becomes sparse relative to geometric intuition, and space-partitioning indexes struggle to eliminate candidates.

When d is high, consider:

- Reducing dimensionality with PCA or an appropriate embedding.
- Using approximate nearest neighbor (ANN) if approximate results are acceptable.
- Using a specialized vector index suited to the metric and workload.
- Comparing against brute force optimized with vectorization.

Always measure recall, latency, and memory on real data before choosing.

## 22. Geometry Bounding Boxes and Two-Phase Filtering

For complex objects such as polygons, a spatial query typically has two phases:

1. **Filter:** use AABBs to retrieve objects whose bounding boxes intersect the query region.
2. **Refine:** perform exact geometric checks on the candidate set.

For example, two polygons may have intersecting bounding boxes while the actual polygons do not touch. AABBs prevent missing results, but can return false positives.

For point-in-box queries, the filter step is the exact check. For polygon intersection, line containment, or distance to a shape, the corresponding geometric predicate is needed in the refine step.

### 22.1. Tight and Loose Bounding Boxes

A tight bounding box fits the min/max coordinates snugly. A loose bounding box is larger to support updates or group moving objects.

A loose bounding box remains safe as long as it always contains the entire object, though it usually increases candidate counts and reduces pruning effectiveness.

## 23. Coordinate Systems, Metrics, and Real-World Data

Before building an index, specify:

- Coordinate system and axis order.
- Units of measurement for each dimension.
- Data transformations or normalization.
- Metric used for nearest-neighbor search.
- Closed or half-open boundary convention.
- How missing data and non-finite values are handled.

### 23.1. Geographic Data

Latitude/longitude typically represent angles, not planar coordinates in meters. A longitude/latitude box near the poles or crossing the 180-degree meridian requires special rules; flat Euclidean formulas should not be applied directly without considering the coordinate system.

### 23.2. Data with Different Scales

Suppose the first dimension lies in [0, 1] while the second lies in [0, 1,000,000]. Euclidean distance will be dominated by the second dimension. If both dimensions are equally important, normalize before indexing and querying.

### 23.3. Data Updates

The KD-tree in this lesson is a static index: data is partitioned when the tree is built. If points change continuously, bounding boxes and split positions may become outdated.

Options include:

- Rebuilding the index in batches.
- Using a structure that supports insert/delete, such as certain R-tree variants.
- Keeping a buffer for new data and periodically merging/rebuilding.

Never modify a point's coordinates inside the tree without updating the relevant bounding boxes.

## 24. Comparing Brute Force, Grid, KD-Tree, and R-Tree

| Structure | Strengths | Limitations |
| --- | --- | --- |
| Brute force | Simple, no index build cost | Examines O(n) points per query |
| Uniform grid | Fast local queries under uniform distribution | Sensitive to cell size and non-uniform density |
| KD-tree | Good for low-dimensional points, range/nearest queries | Worst-case O(n), effectiveness degrades at high d |
| R-tree | Suited to geometry with extent and intersection queries | Boxes may overlap, queries may visit many branches |
| Quadtree/Octree | Intuitive hierarchical space partitioning | Can become deep/skewed under unfavorable distributions or split rules |

No single structure is best for every data type. Choose based on object type (points vs. geometry), dimensionality, update frequency, and query types.

## 25. Common Mistakes

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Swapping axis order between build and query | Wrong region results | Document coordinate schema explicitly |
| Mixing points with different dimensions | Invalid comparisons | Validate dimension at input |
| Inconsistent closed/half-open boundary rules | Missing or duplicate boundary points | Pick one convention system-wide |
| Checking box intersection on only one dimension | False intersection results | Must check all d dimensions |
| Treating intersecting AABBs as intersecting polygons | False positives | Add exact geometric refinement step |
| Not updating bounding boxes after changing points | Pruning may drop valid results | Update/rebuild the index |
| Using Euclidean directly on latitude/longitude | Geographically inaccurate distances | Use projection or spherical metric |
| Not normalizing dimensions with different units | One dimension dominates the others | Normalize or weight dimensions |
| Pruning when lower bound equals best distance | May miss tied points | Prune only according to a proven tie-break rule |
| Assuming KD-tree is always O(log n) | Overestimating performance | State expected/practical and worst-case O(n) |
| Using KD-tree at very high dimensions without measuring | Almost no pruning | Benchmark and consider ANN/vector indexes |
| Ignoring duplicate coordinates | Loss of distinct records | Store IDs or keep multiple points in leaves |

## 26. Mini Project: Finding Places in a Region and Nearest Place

**Context:** A map application stores coordinates of service locations in a projected plane. Users can select a region on the map to list service locations inside it and find the place closest to their current position.

### 26.1. Requirements

- Each place has an ID, name, and 2D coordinates.
- Build a KD-tree from the coordinates.
- Accept an AABB selected by the user.
- Return all points inside the AABB.
- Return the place closest to a query point.
- Handle duplicate coordinates.
- Clearly state the coordinate system and units.

### 26.2. Invariants

- All points have the same dimensionality.
- Every node's box contains all points in its subtree.
- Child boxes lie within the parent box.
- Range queries only skip a node when the node's box does not intersect the query box.
- Nearest queries only skip a node when the lower bound is greater than the best distance under the tie-breaking rule.
- Every place record is preserved, even when two places share the same coordinates.

### 26.3. Test Data

~~~python
places = [
    ("p-01", (106.700, 10.770)),
    ("p-02", (106.705, 10.775)),
    ("p-03", (106.710, 10.765)),
    ("p-04", (106.690, 10.780)),
    ("p-05", (106.700, 10.770)),
]

ids_by_point = {}
for place_id, point in places:
    coordinate = tuple(float(value) for value in point)
    ids_by_point.setdefault(coordinate, []).append(place_id)

# Merge duplicate coordinates in the index; auxiliary map still keeps all record IDs.
place_index = KDTree(ids_by_point.keys(), leaf_size=2)
map_window = Box((106.695, 10.768), (106.708, 10.778))

inside_points = place_index.range_query(map_window)
inside_ids = [
    place_id
    for point in inside_points
    for place_id in ids_by_point[point]
]
nearest = place_index.nearest((106.702, 10.772))
nearest_ids = ids_by_point[nearest[0]]

assert set(inside_ids) == {"p-01", "p-02", "p-05"}
assert nearest is not None
assert set(nearest_ids) == {"p-01", "p-05"}
assert place_index.validate()
~~~

The coordinate example only illustrates how to use AABBs on a numeric plane. A real geographic system must specify the CRS, projection, and appropriate distance metric before indexing.

### 26.4. Completion Criteria

The project meets requirements when range queries do not miss points inside the box, nearest returns the closest point under the chosen metric, duplicate points are preserved, and the report clearly states best/worst-case complexities along with dimensionality limits.

## 27. Practice Exercises and Hints

### Exercise 1 — 3D Point

How many dimensions does the point (2, 5, 7) have?

**Hint:** 3 dimensions.

### Exercise 2 — Bounding Box

For two points (1, 4) and (6, 2), what are lower and upper of the smallest AABB?

**Hint:** lower = (1, 2), upper = (6, 4).

### Exercise 3 — Point Check

Does point (3, 8) belong to box [(2, 2), (7, 8)] under the closed convention?

**Hint:** Yes, the point lies on the upper boundary along the y dimension.

### Exercise 4 — Box Intersection

Do the two boxes [1,4] and [4,7] intersect under the closed convention?

**Hint:** Yes, they touch at 4.

### Exercise 5 — Disjoint Boxes

If two boxes are separated along one dimension but overlap along the remaining dimensions, do they intersect?

**Hint:** No; separation along a single dimension is enough.

### Exercise 6 — Box Containment

What is the condition for A to contain B in d dimensions?

**Hint:** Each lower of A is less than or equal to the corresponding lower of B, and each upper of B is less than or equal to the corresponding upper of A.

### Exercise 7 — Distance

What is the Euclidean distance between (1,2) and (4,6)?

**Hint:** 5.

### Exercise 8 — Squared Distance

Why can nearest-neighbor search compare squared distances?

**Hint:** Square root is monotonically increasing on non-negative numbers, so it preserves order.

### Exercise 9 — Lower Bound to a Box

q=(8,5), the box has upper=(6,7), and q lies outside along the x dimension. What is the minimum squared distance?

**Hint:** (8−6)^2 = 4.

### Exercise 10 — Range Query

Why does a node box not intersecting the query box allow skipping the entire subtree?

**Hint:** Every point in the subtree lies inside the node box; if the node box does not intersect the query, no point belongs to the query.

### Exercise 11 — False Positive

Does the intersection of two AABBs prove that the two polygons inside them intersect?

**Hint:** No; a refine step using an exact polygon check is required.

### Exercise 12 — KD-Tree

Why does median splitting usually keep the tree more balanced than splitting at a fixed value?

**Hint:** Both branches receive nearly equal numbers of points.

### Exercise 13 — Leaf Size

What is the effect of a leaf size that is too large?

**Hint:** Fewer nodes, but more points must be checked inside each leaf.

### Exercise 14 — Nearest Pruning

When can a node be pruned in nearest-neighbor search?

**Hint:** When the distance lower bound to the box is greater than the current best distance.

### Exercise 15 — Tie

If the lower bound equals the best distance, can the node be skipped?

**Hint:** No, if tied results must be preserved or tie-breaking has not ruled out that node.

### Exercise 16 — Worst-Case

In what situation can a range query on a KD-tree take O(nd)?

**Hint:** When the query box intersects many node boxes or the data renders pruning ineffective.

### Exercise 17 — Dimensionality

Why does a KD-tree often become less effective when the number of dimensions grows high?

**Hint:** Bounding boxes overlap heavily and distance lower bounds become loose, so few branches are pruned.

### Exercise 18 — Geometric Objects

When querying polygons intersecting a region, at which step is the AABB used?

**Hint:** Candidate filtering; then refine with an exact polygon intersection check.

### Exercise 19 — Geographic Data

Why should you not default to using Euclidean distance directly on latitude/longitude?

**Hint:** Latitude/longitude are angles whose scale varies with position; a projection or spherical metric is required.

### Exercise 20 — Updates

If a point's coordinates change after building a KD-tree, what must be done?

**Hint:** Update the index properly or rebuild; do not leave stale bounding boxes.

## 28. Checklist and Summary

Before building a spatial index, check:

1. **Dimension:** do all points and queries have the same number of dimensions?
2. **Axis order:** is the axis order consistent?
3. **Units:** do the dimensions have compatible units?
4. **Bounds:** is lower always less than or equal to upper?
5. **Boundary:** are closed or half-open boxes used?
6. **Containment:** does point-in-box check all dimensions?
7. **Intersection:** do two boxes check separation across all dimensions?
8. **Union:** does the parent box cover all child boxes?
9. **Range query:** do you prune only when the node box does not intersect the query?
10. **Nearest:** is the lower bound to the box valid for the metric?
11. **Ties:** is there a rule for handling tied points?
12. **Geometry:** is there a refine step after AABB filtering when needed?
13. **Duplicates:** are records with duplicate coordinates preserved?
14. **Dimension curse:** have you benchmarked on the actual dimensionality?
15. **Updates:** are bounding boxes updated when data changes?
16. **Complexity:** is the worst-case O(nd) stated clearly?

### Key Takeaways

- A d-dimensional point is an ordered tuple of d coordinates.
- An AABB is defined by lower and upper vectors.
- A point lies inside a box when all coordinates lie within their corresponding intervals.
- Two boxes intersect when their projected intervals intersect along every dimension.
- The minimum distance from a point to a box is a lower bound for pruning nearest-neighbor queries.
- A range query skips a subtree if its bounding box does not intersect the query box.
- AABBs of geometries typically only filter candidates; refinement is needed to confirm exact geometric relationships.
- A KD-tree uses bounding boxes to speed up point queries in low dimensions, but its worst case remains O(n).
- High dimensionality can reduce pruning effectiveness.
- Coordinate systems, metrics, units, and boundary conventions must be consistent.

**Conclusion:** Points and bounding boxes are the foundation of spatial indexes. A bounding box summarizes the extent of a point, group of points, or geometric object via per-dimension min/max values. Containment, intersection, and point-to-box distance checks enable range and nearest-neighbor queries to eliminate regions that cannot contain results early. A KD-tree illustrates how storing an AABB at each node supports query pruning; practical performance depends on data distribution and dimensionality, while the worst case may still require examining every point.
