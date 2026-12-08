# k-d Trees and Split Axis Selection

When storing thousands of points on a plane or in multi-dimensional space, scanning every point for each query can cost `O(n)`. A **k-d tree (k-dimensional tree)** is a binary search tree that partitions space coordinate by coordinate. Each node selects an axis and uses coordinates along that axis to split the point set into two parts. Thanks to these splits, range queries and nearest-neighbor searches can skip many irrelevant points.

A critical decision when building the tree is **which split axis to choose at each node**. One can cycle axes by depth, pick the axis with the largest range (spread), or pick the axis with the largest variance. The split axis shapes the spatial regions and affects query pruning capability; the best choice depends on data distribution and query types. To keep the tree balanced by point count, the median point along the chosen axis is typically used as the split point.

This lesson belongs to the **Spatial Indexes** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** course. The course builds data-structure foundations through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while teaching invariants, operations, and time/space complexity to choose the right structure. This lesson focuses on **k-d trees and split axis selection**, including median-split construction, rectangular box queries, nearest neighbor, bounding boxes, and dimensionality trade-offs.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain how a k-d tree partitions a multi-dimensional point set.
2. Describe the partitioning invariant at a node along a split axis.
3. Distinguish cyclic, largest spread, and largest variance axis selection.
4. Explain why median split balances point counts better than midpoint split in many distributions.
5. Handle duplicate coordinates and points lying directly on the splitting plane.
6. Build a static k-d tree using median split.
7. Use bounding boxes to prune range queries and nearest-neighbor searches.
8. Analyze construction cost, memory usage, expected query cost, and worst-case behavior.
9. Recognize the effects of dimensionality, measurement units, and data distribution.
10. Compare k-d trees with linear scans, grid indexes, R-trees, and other spatial indexes.

## 2. The Spatial Indexing Problem

Suppose an application stores coordinates of locations:

```text
P = {
    (2, 3), (5, 4), (9, 6), (4, 7),
    (8, 1), (7, 2), (6, 5)
}
```

The application may need to answer:

- Find all points lying inside a rectangular box.
- Find the point closest to the user's location.
- Find points near a coordinate within a given radius.
- Filter points inside a map region.

If every point is scanned, a query requires O(n) checks. A k-d tree organizes points by coordinate splits to discard an entire branch when it is certain that branch cannot contain results.

## 3. k-Dimensional Space and Coordinate Axes

A point in k-dimensional space is a vector:

\[
p=(p_0,p_1,\ldots,p_{k-1}).
\]

Examples:

- k=1: a number on a line.
- k=2: a point (x,y) on a plane.
- k=3: a point (x,y,z) in space.
- k>3: a feature vector in higher-dimensional space.

Each node of a k-d tree chooses an axis in [0,k). A point's coordinate along that axis determines whether it belongs to the left or right side of the split.

In this lesson, the tree stores one point at each node. Practical implementations may also use bucket leaves containing multiple points to reduce node count and management overhead.

## 4. Partitioning Invariant of a k-d Tree

For a node v storing point p and split axis a, the basic definition is:

- Points in the left subtree have coordinates along axis a less than or equal to p[a].
- Points in the right subtree have coordinates along axis a greater than or equal to p[a].

When coordinates are distinct, this corresponds to splitting into strictly less than and strictly greater than p[a]. When coordinates are equal, a tie-breaking convention is needed to distribute points between the two branches without losing points. Thus, with duplicate coordinates, both geometric sides may touch the splitting plane.

Every point in a subtree must also satisfy constraints from all ancestor nodes. Because the split axis typically changes from node to node, a k-d tree is not a standard BST under a single global ordering.

## 5. Partitioning Example on a Plane

Consider the points:

```text
(2,3), (5,4), (9,6), (4,7), (8,1), (7,2), (6,5)
```

If the root selects the x-axis and median point (6,5), we split:

- Left side: points with x no greater than 6, excluding the root point.
- Right side: points with x no less than 6, excluding the root point.

Child nodes then choose another axis, such as y, and continue splitting their respective point sets. On the plane, each node creates a vertical or horizontal line; these lines divide the plane into nested rectangular regions.

```text
                   x = 6
                     |
       x < 6         |         x > 6
                     |
       points        |        points
       on left       |        on right

At the next node, the axis may switch to y:
       y < y_split / y > y_split
```

In a k-d tree, splitting planes do not necessarily form a uniform grid. They depend on the point set at each subtree and the axis selection strategy.

## 6. Choosing the Split Axis: Three Common Strategies

At a node, let S be the set of points in the subtree and k be the number of dimensions.

### 6.1. Cyclic Axis Selection

Choose:

\[
axis=depth\bmod k.
\]

Example in 2D:

```text
depth 0: x
depth 1: y
depth 2: x
depth 3: y
...
```

Advantages:

- Very simple and cheap to compute.
- Easy to build and reconstruct.
- Suitable when dimensions have relatively uniform distributions.

Limitations:

- May split along a dimension with almost no variation.
- Does not adapt to data elongated mainly along one direction.

### 6.2. Largest Spread Axis

For each dimension j, compute:

\[
spread_j=\max_{p\in S}p_j-\min_{p\in S}p_j.
\]

Choose:

\[
axis=\arg\max_j spread_j.
\]

The idea is to split along the dimension where points span the widest range in the current subtree. This often produces partitioned regions with better aspect ratios when data is stretched along certain dimensions.

Advantages:

- Adapts to the data shape at each subtree.
- Avoids splitting along a nearly constant dimension when another has a wide range.

Limitations:

- A single outlier can drastically inflate spread and dominate the choice.
- Different measurement units can make comparing spreads meaningless.

### 6.3. Largest Variance Axis

For each dimension j, compute the mean:

\[
\mu_j=\frac{1}{|S|}\sum_{p\in S}p_j
\]

and variance:

\[
variance_j=\frac{1}{|S|}\sum_{p\in S}(p_j-\mu_j)^2.
\]

Choose the dimension with the largest variance. Variance measures dispersion around the mean rather than looking only at two extreme values.

Advantages:

- Can better reflect the direction along which the bulk of the data is dispersed.
- Does not depend solely on two extreme endpoints.

Limitations:

- Still sensitive to outliers because deviations are squared.
- Requires extra computation of mean and variance.
- If scales differ, a dimension with larger units may always win.

## 7. Comparing Axis Selection Strategies

| Strategy | Criterion | Axis Selection Cost at Subtree | Best Suited When |
|---|---|---:|---|
| Cyclic | depth mod k | O(1) | Dimensions are fairly uniform and simplicity is desired |
| Largest spread | Largest max-min | O(km) for m points in subtree | Adapting to data extent is desired |
| Largest variance | Largest variance | O(km) | Considering dispersion around the mean |

No single strategy is always best. Axis selection affects bounding box shapes and how many branches can be pruned during queries. Evaluate on real workloads: point distribution, query box sizes, nearest-neighbor query counts, and dimensionality.

## 8. Median Split or Midpoint Split?

After choosing the axis, we must also choose the split position.

**Median split:** sort points by their coordinate on the axis and choose the median point as the node. Both subtrees receive nearly equal numbers of points.

**Midpoint split:** choose the midpoint between the minimum and maximum coordinates:

\[
split=\frac{\min p_a+\max p_a}{2}.
\]

Then distribute points to the two sides of that plane.

Median split typically balances height by node count. Midpoint split can create one huge branch and one empty branch if data clusters toward one side. Conversely, midpoint split can fit when partitioning into spatial cells of specific geometric sizes is needed.

In this lesson, we choose median split to ensure point counts in each subtree halve roughly at each step, even when point density is uneven.

## 9. Why Does Median Split Produce a Balanced Tree?

With n points sorted along the axis, choosing the middle element as the node:

- The left subtree gets about floor(n/2) points.
- The right subtree gets about floor((n-1)/2) points.

Thus the height roughly satisfies:

\[
H(n)=1+H(\lfloor n/2\rfloor),
\]

so:

\[
H(n)=O(\log n).
\]

This balance refers to **node count along paths**, not equal spatial areas or volumes. When many coordinates coincide, median split can still balance point counts via tie-breaking, though the two geometric regions may overlap on the splitting plane.

## 10. Handling Duplicate Coordinates and Points on the Splitting Plane

Suppose many points share coordinate x=5. If only strictly less than 5 and strictly greater than 5 were used, points equal to 5 would belong to neither branch. Clear rules are needed:

- Sort by `(coordinate_on_axis, full_point)` to establish a deterministic order.
- Choose the median according to this order.
- Points before the median go left; points after the median go right.
- Geometrically, points in both branches may have axis coordinates equal to the node's coordinate.

When querying, include the splitting plane on both sides if the query can touch that coordinate. Using an incorrect strict condition can miss duplicate-coordinate points.

If the data contains very many completely identical points, they can be grouped into a single point with a count or list of IDs to reduce node count.

If exact point lookup is needed, the same composite ordering (current axis coordinate, then full vector) can decide which branch to take when axis coordinates match. Comparing only the axis coordinate without tie-breaking requires searching both branches whenever the query lies right on the splitting plane.

## 11. Building a Static k-d Tree

Recursive build algorithm:

1. If the point set is empty, return an empty node.
2. Choose the axis according to the strategy.
3. Sort points by axis coordinate, breaking ties with the full vector.
4. Pick the median as the node's point.
5. Build the left subtree from the half before the median.
6. Build the right subtree from the half after the median.
7. Compute the subtree's bounding box from the node's point and both children's bounding boxes.

Pseudocode:

```text
BUILD(points, depth):
    if points is empty:
        return NIL

    axis = CHOOSE-AXIS(points, depth)
    sort points by (point[axis], point)

    mid = length(points) // 2
    node.point = points[mid]
    node.axis = axis

    node.left = BUILD(points[0:mid], depth + 1)
    node.right = BUILD(points[mid+1:], depth + 1)

    node.bbox = BOUNDING-BOX(node.point, node.left, node.right)
    return node
```

Storing a bounding box is a form of **node augmentation**: each node carries extra information enclosing all points in its subtree. This metadata lets queries discard an entire subtree with one box check.

## 12. Bounding Box of a Subtree

For a node managing a set of points S, the bounding box is:

\[
B(S)=\prod_{j=0}^{k-1}
[\min_{p\in S}p_j,\ \max_{p\in S}p_j].
\]

It stores two vectors:

- bbox_min[j]: minimum coordinate of the subtree in dimension j.
- bbox_max[j]: maximum coordinate of the subtree in dimension j.

When combining a node with its two children:

\[
bbox\_min[j]=\min(point[j],left.min[j],right.min[j])
\]

and similarly using max for bbox_max.

The bounding box does not necessarily match the exact partition region defined by splitting planes; it is the smallest axis-aligned box containing all points in the subtree. Tighter boxes yield better pruning.

## 13. Orthogonal Range Query

Given a query box:

\[
Q=\prod_{j=0}^{k-1}[low_j,high_j].
\]

We want to find all points lying inside this box. For each node:

1. If the subtree's bounding box does not intersect the query box, skip the entire subtree.
2. If the point at the node lies inside the box, add it to the result.
3. Continue checking the remaining two subtrees.

Two boxes do not intersect if there exists a dimension j such that:

\[
bbox\_max[j]<low_j
\quad\text{or}\quad
bbox\_min[j]>high_j.
\]

If no dimension is separated, the two boxes may intersect and the subtree must be examined further.

Pseudocode:

```text
RANGE-QUERY(node, low, high, result):
    if node is NIL:
        return

    if node.bbox does not intersect [low, high]:
        return

    if low[j] <= node.point[j] <= high[j] for every j:
        append node.point to result

    RANGE-QUERY(node.left, low, high, result)
    RANGE-QUERY(node.right, low, high, result)
```

With m output points, queries are often described as output-sensitive: runtime depends on the number of visited nodes plus the number of results. In standard analysis of balanced k-d trees using appropriate partitioning rules for orthogonal box queries, a common bound is O(n^(1-1/k)+m) under corresponding geometric assumptions. Do not assume this bound applies to every adaptive axis-selection heuristic; for specific data and queries, the actual number of visited nodes determines the cost. The worst case can still be O(n) if the query box forces examining nearly the entire tree.

## 14. Nearest-Neighbor Search

Given query q, find point p in the set minimizing Euclidean distance:

\[
\operatorname{dist}^2(p,q)=
\sum_{j=0}^{k-1}(p_j-q_j)^2.
\]

We use squared distance to avoid square roots during comparisons.

Strategy:

1. Start at the root, check the node's point, and update the best candidate.
2. Compute the distance from q to each subtree's bounding box.
3. Visit the subtree with the smaller distance lower bound first.
4. If the remaining subtree's lower bound exceeds the current best distance, skip that subtree.
5. Otherwise, continue searching inside the subtree.

Squared distance from point q to bounding box [lo,hi]:

\[
d^2(q,B)=\sum_j
\begin{cases}
(lo_j-q_j)^2,&q_j<lo_j\\
(q_j-hi_j)^2,&q_j>hi_j\\
0,&lo_j\le q_j\le hi_j.
\end{cases}
\]

This is a lower bound: no point in the subtree can be closer to q than the distance from q to the box enclosing the subtree.

## 15. Pruning Nearest Neighbor Using the Splitting Plane

Even without storing bounding boxes, the splitting plane at a node provides a lower bound. If a node splits along dimension a at coordinate s, the distance from the query to the plane is:

\[
|q_a-s|.
\]

Under Euclidean distance, if the square of this distance exceeds the best candidate's squared distance, the branch on the other side of the plane cannot contain a better point and can be skipped.

Bounding boxes generally give a stronger lower bound because they consider all dimensions, whereas a splitting plane considers only one dimension at the current node. However, bounding boxes require extra memory and update effort when the tree changes.

## 16. Range Query and Nearest-Neighbor Examples

For the point set:

```text
(2,3), (5,4), (9,6), (4,7), (8,1), (7,2), (6,5)
```

Box query:

\[
[4,7]\times[2,7]
\]

returns:

```text
(5,4), (4,7), (7,2), (6,5)
```

Nearest-neighbor query at:

\[
q=(6,4.5)
\]

yields nearest point (6,5) with distance 0.5.

In practice, the tree does not need to visit every point. It uses bounding boxes to discard subtrees outside the query box or whose distance lower bound already exceeds the current candidate.

## 17. Python Implementation: Building a k-d Tree and Axis Selection

The code below supports three strategies:

- cyclic: alternating by depth.
- spread: choosing the dimension with the largest max-min in the subtree.
- variance: choosing the dimension with the largest variance in the subtree.

Each node stores a point, split axis, two children, and a bounding box. The tree is built statically from a point set; dynamic updates are outside the scope of this implementation.

```python
from math import sqrt


class _KDNode:
    __slots__ = (
        "point", "axis", "left", "right", "bbox_min", "bbox_max"
    )

    def __init__(self, point, axis):
        self.point = point
        self.axis = axis
        self.left = None
        self.right = None
        self.bbox_min = point
        self.bbox_max = point


class KDTree:
    def __init__(self, points, axis_strategy="spread"):
        if axis_strategy not in {"cyclic", "spread", "variance"}:
            raise ValueError("unknown axis strategy")

        normalized = [tuple(point) for point in points]
        self.axis_strategy = axis_strategy
        self.dimension = len(normalized[0]) if normalized else 0

        if self.dimension == 0 and normalized:
            raise ValueError("points must have at least one dimension")
        if any(len(point) != self.dimension for point in normalized):
            raise ValueError("all points must have the same dimension")

        self.root = self._build(normalized, depth=0)

    def _choose_axis(self, points, depth):
        if self.axis_strategy == "cyclic":
            return depth % self.dimension

        if self.axis_strategy == "spread":
            spreads = [
                max(point[j] for point in points)
                - min(point[j] for point in points)
                for j in range(self.dimension)
            ]
            return max(range(self.dimension), key=spreads.__getitem__)

        variances = []
        for j in range(self.dimension):
            mean = sum(point[j] for point in points) / len(points)
            variance = sum(
                (point[j] - mean) ** 2 for point in points
            ) / len(points)
            variances.append(variance)
        return max(range(self.dimension), key=variances.__getitem__)

    def _build(self, points, depth):
        if not points:
            return None

        axis = self._choose_axis(points, depth)
        ordered = sorted(points, key=lambda point: (point[axis], point))
        middle = len(ordered) // 2

        node = _KDNode(ordered[middle], axis)
        node.left = self._build(ordered[:middle], depth + 1)
        node.right = self._build(ordered[middle + 1:], depth + 1)
        self._pull_bbox(node)
        return node

    def _pull_bbox(self, node):
        low = list(node.point)
        high = list(node.point)

        for child in (node.left, node.right):
            if child is None:
                continue
            for j in range(self.dimension):
                low[j] = min(low[j], child.bbox_min[j])
                high[j] = max(high[j], child.bbox_max[j])

        node.bbox_min = tuple(low)
        node.bbox_max = tuple(high)

    def _check_query_point(self, point):
        point = tuple(point)
        if len(point) != self.dimension:
            raise ValueError("query dimension does not match the tree")
        return point

    def range_query(self, low, high):
        low = self._check_query_point(low)
        high = self._check_query_point(high)
        if any(low[j] > high[j] for j in range(self.dimension)):
            raise ValueError("lower bound exceeds upper bound")

        result = []

        def visit(node):
            if node is None:
                return

            for j in range(self.dimension):
                if (node.bbox_max[j] < low[j]
                        or node.bbox_min[j] > high[j]):
                    return

            if all(
                low[j] <= node.point[j] <= high[j]
                for j in range(self.dimension)
            ):
                result.append(node.point)

            visit(node.left)
            visit(node.right)

        visit(self.root)
        return result

    def nearest(self, query):
        query = self._check_query_point(query)
        if self.root is None:
            return None

        best_point = None
        best_distance2 = float("inf")

        def box_distance2(node):
            total = 0
            for j in range(self.dimension):
                if query[j] < node.bbox_min[j]:
                    delta = node.bbox_min[j] - query[j]
                    total += delta * delta
                elif query[j] > node.bbox_max[j]:
                    delta = query[j] - node.bbox_max[j]
                    total += delta * delta
            return total

        def point_distance2(point):
            return sum(
                (point[j] - query[j]) ** 2
                for j in range(self.dimension)
            )

        def visit(node):
            nonlocal best_point, best_distance2
            if node is None or box_distance2(node) > best_distance2:
                return

            distance2 = point_distance2(node.point)
            if distance2 < best_distance2:
                best_point = node.point
                best_distance2 = distance2

            children = [
                child for child in (node.left, node.right)
                if child is not None
            ]
            children.sort(key=box_distance2)
            for child in children:
                if box_distance2(child) <= best_distance2:
                    visit(child)

        visit(self.root)
        return best_point, sqrt(best_distance2)
```

The code uses closed bounding boxes for pruning. When a query touches a box boundary exactly, the subtree is still examined because the exclusion condition uses strict less-than and greater-than rather than discarding equality cases.

## 18. Using and Comparing Axis Strategies

```python
points = [
    (2, 3), (5, 4), (9, 6), (4, 7),
    (8, 1), (7, 2), (6, 5),
]

cyclic_tree = KDTree(points, axis_strategy="cyclic")
spread_tree = KDTree(points, axis_strategy="spread")
variance_tree = KDTree(points, axis_strategy="variance")

print(sorted(spread_tree.range_query((4, 2), (7, 7))))
# [(4, 7), (5, 4), (6, 5), (7, 2)]

print(spread_tree.nearest((6, 4.5)))
# ((6, 5), 0.5)
```

All three trees contain the same point set and return the same exact results. The difference lies in tree shape, subtree bounding boxes, and how many nodes must be visited. To compare performance, measure the number of visited nodes on a representative query set rather than comparing height alone.

## 19. Construction Complexity

Let:

- n: number of points.
- k: number of dimensions.

In the illustrative implementation, each subtree is re-sorted along the chosen axis. At a node with m points, sorting takes O(m log m) (ignoring vector comparison factors), and choosing spread/variance takes O(km).

Since each level has n total points across subtrees and a median tree has O(log n) levels, a simple bound for sorting at every node is:

\[
O(k n\log^2 n)
\]

with comparison and per-dimension statistic costs folded into the k factor.

Construction cost can be reduced using quickselect to find the median in expected linear time per subtree, or by maintaining pre-sorted lists of points along each dimension. Those techniques are more complex but can achieve O(k n log n) in standard construction models.

For a tree storing one node per point and a size-k bounding box at each node, space is O(kn) for coordinates and metadata, plus O(n) node links.

## 20. Query Complexity and the Effect of Dimensionality

| Operation | Favorable / Common Case | Worst Case |
|---|---:|---:|
| Point search along partition path | O(log n) for balanced tree | O(n) if multiple regions must be verified or tree is unbalanced |
| Range query | Output-sensitive; often good when box is small and pruning is strong | O(n) |
| Nearest neighbor | Often near O(log n) in low-dimensional space with favorable distribution | O(n) |
| Traverse all points | O(n) | O(n) |

As dimensionality grows, bounding boxes become less selective: many child boxes may intersect the query region or have small distance lower bounds. This is one manifestation of the **curse of dimensionality**. For vectors with hundreds or thousands of dimensions, a linear scan or an approximate index can be faster than a k-d tree.

Never advertise k-d tree nearest-neighbor search as always O(log n). That bound is typically expected/empirical in low-dimensional data with effective pruning; the worst case remains linear.

## 21. Coordinate Normalization and Measurement Units

Suppose data has two dimensions:

- x: distance measured in meters, varying from 0 to 100000.
- y: temperature, varying from 10 to 40.

Largest spread will almost always choose x, partly due to units and scale. That may not reflect the data structure the application cares about.

Options include:

1. Standardize/normalize each dimension separately when the goal is to make scales comparable.
2. Use relative spread `spread_j / scale_j` with `scale_j` defined by the data domain.
3. Choose the metric and coordinate transformation according to problem semantics.
4. Use cyclic selection if axis selection should not depend on scale.

Note: normalizing coordinates also changes Euclidean distance if the normalized coordinates are used for nearest-neighbor search. If you only want to change the split axis, distinguish the axis-selection heuristic from the metric used to evaluate distance.

## 22. Outliers and Skewed Distributions

Largest spread considers only extreme values. A single distant outlier can cause one dimension to be chosen repeatedly, even when most points lie in a narrow band.

Largest variance considers all squared deviations, so it is also sensitive to outliers, though it does not depend solely on two endpoints.

Ways to mitigate this:

- Use percentiles or robust scale instead of min/max when choosing the axis.
- Normalize data according to meaningful domains.
- Choose cyclic or a hybrid strategy between cyclic and largest spread.
- Measure pruning effectiveness on real queries.

No axis selection based solely on data statistics guarantees fast queries for every workload. Small range queries, nearest neighbor, and large box queries may favor different partition shapes.

## 23. Bucket Leaves and Dynamic Updates

Instead of storing one point at every node, a k-d tree can stop splitting when a subtree has at most B points and store them in a bucket leaf. This reduces node count, lowers pointer overhead, and lets queries linearly scan a small bucket.

Choosing B is a trade-off:

- Small B: more nodes, finer pruning.
- Large B: fewer nodes, but each leaf requires scanning more points.

Median-split k-d trees are usually built statically. Dynamic insertions/deletions can unbalance the tree or loosen bounding boxes. Systems can:

- Insert into a leaf and split the leaf when exceeding a threshold.
- Track imbalance and rebuild subtrees.
- Use specialized dynamic structures or a different index if updates are continuous.

Periodic rebuilding is a common strategy when updates are not overly frequent relative to queries.

## 24. Comparing with Other Spatial Indexes

| Structure | Organization | Strengths | Limitations |
|---|---|---|---|
| Linear scan | Iterate over all points | Simple, effective for small sets or high dimensions | O(n) per query |
| Grid index | Divide space into uniform cells | Good for well-distributed data and queries matching cell size | Skewed density causes overly full/empty buckets |
| K-d tree | Recursively split along coordinate axes | Good range and nearest-neighbor queries in low dimensions | Performance degrades at high dimensions or difficult distributions |
| R-tree | Group objects by bounding rectangles | Suited to spatial data with shape/extent, e.g., geometry and maps | Overlap between bounding boxes can force visiting many branches |
| Ball tree | Partition using spherical regions | Can fit certain metrics and clustered data | Construction and pruning depend on metric and distribution |

Choose an index based on data and queries, not just structure name. A k-d tree is often a natural choice for points in low dimensions; an R-tree is often suited to objects with bounding boxes such as lines, regions, or map geometry.

## 25. Common Mistakes

| Mistake | Consequence | Correct Approach |
|---|---|---|
| Using the same axis at every node | Tree fails to exploit all dimensions | Use cyclic or an adaptive strategy |
| Selecting the axis from the whole dataset at every node | Ignores the subtree's local distribution | Compute spread/variance on the current point subset |
| Confusing median split with midpoint split | Misjudging balance | Median balances point count; midpoint splits by coordinate |
| Using only strict inequalities with duplicate coordinates | Drops points lying on the plane | Clear tie-breaking and inclusive rules |
| Pruning boxes when only touching boundaries | Misses points on query boundaries | Exclude only when two boxes are strictly disjoint |
| Using largest spread with different units | One dimension dominates due to scale | Normalize or pick an appropriate criterion |
| Believing largest variance is immune to outliers | Outliers can still dominate squared deviations | Use robust scale or measure on workload |
| Checking only tree height | Does not show whether bounding boxes prune well | Measure visited nodes and returned points |
| Claiming nearest neighbor is always O(log n) | Underestimates worst-case cost | Clearly state expected/typical vs. worst-case O(n) |
| Ignoring the curse of dimensionality | Tree can be slower than linear scan | Benchmark across dimensions and distributions |
| Not updating bounding boxes after tree changes | Wrong pruning, may miss results | Recompute metadata on rebuild/update |
| Accidentally using normalized distances | Changes nearest-neighbor semantics | Separate axis heuristic from domain metric |

## 26. Practice Exercises

**Exercise 1 — Cyclic Axis.** In 3D space, which axis does a node at depth 5 choose under cyclic selection?

**Hint:** 5 mod 3 = 2, i.e., the third dimension if zero-indexed.

**Exercise 2 — Largest Spread.** A subtree has spreads of 4, 12, and 7 along three dimensions. Which axis is chosen?

**Hint:** The second dimension, with spread 12.

**Exercise 3 — Median.** There are 9 points in a subtree. How many points does median split put in each subtree if the node holds the median point?

**Hint:** 4 points on the left, 4 points on the right.

**Exercise 4 — Midpoint.** Why can midpoint split create an unbalanced tree when points cluster toward one side?

**Hint:** The plane at the middle of the coordinate range does not guarantee equal point counts on both sides.

**Exercise 5 — Duplicate.** If many points share the same coordinate on the split axis, how can they be distributed without losing points?

**Hint:** Break ties with the full vector or ID; queries must check any side that can touch the splitting plane.

**Exercise 6 — Range Query.** When can an entire subtree be skipped based on its bounding box?

**Hint:** When there exists a dimension where the subtree's bbox lies completely outside the query interval.

**Exercise 7 — Nearest Neighbor.** Why is the distance from the query to the bbox a lower bound for all points in the subtree?

**Hint:** Every point in the subtree lies inside the bbox; distance to the point set cannot be less than distance to the enclosing box.

**Exercise 8 — Complexity.** What is the worst-case nearest-neighbor cost of a k-d tree?

**Hint:** O(n) when nearly every node must be visited.

**Exercise 9 — Dimensionality.** Why does a k-d tree often become less selective as dimensionality increases?

**Hint:** Bounding boxes of many subtrees can intersect the query region or have small distance lower bounds.

**Exercise 10 — Outlier.** What weakness do largest spread and largest variance share?

**Hint:** Both can be dominated by outliers.

**Exercise 11 — Bounding Box.** If a subtree changes without updating its bbox, how can queries go wrong?

**Hint:** A stale bbox may falsely prune a subtree containing new points or fail to reflect the actual region.

**Exercise 12 — Choosing a Structure.** Data consists of polygons and geographic regions with extent; which index is usually worth considering?

**Hint:** R-tree, because it manages bounding rectangles of objects.

## 27. k-d Tree Design Checklist

Before building the tree, check:

1. **Dimension:** how many dimensions does the data have, and do all points have the same dimensionality?
2. **Axis strategy:** is cyclic, largest spread, or largest variance appropriate?
3. **Subtree statistics:** are axis statistics computed over the whole dataset or per subtree?
4. **Split position:** are you using median or midpoint?
5. **Balance:** does median split divide point counts roughly equally?
6. **Duplicates:** how are duplicate coordinates and points on the splitting plane handled?
7. **Tie-break:** is there a deterministic order when axis coordinates are equal?
8. **Bounding box:** does every node have an accurate bbox for its entire subtree?
9. **Range query:** do box intersection checks preserve boundary-touching cases?
10. **Nearest neighbor:** under which metric is the distance lower bound computed?
11. **Scale:** are dimension units comparable when selecting the axis?
12. **Outliers:** can spread/variance be dominated by outliers?
13. **Dimension:** is dimensionality low enough for effective pruning?
14. **Updates:** is the tree static, periodically rebuilt, or supporting dynamic updates?
15. **Benchmark:** have you measured visited nodes on a real workload?
16. **Alternative:** would a grid, R-tree, ball tree, or linear scan be more appropriate?

## 28. Summary

**A k-d tree organizes multi-dimensional points by recursively partitioning space along one coordinate axis at each node.** Median split chooses the median point on the selected axis to keep point counts in both subtrees nearly balanced. Axes can cycle by depth or be chosen adaptively via largest spread or largest variance. Each strategy has strengths and weaknesses; none is best for every dataset.

Partitioning invariants must handle duplicate coordinates and points lying on the splitting plane explicitly. Storing a bounding box for each subtree is a form of node augmentation that helps prune range and nearest-neighbor queries with geometric bounds. Balanced k-d trees are often effective for low-dimensional spatial queries, yet queries still have an O(n) worst case and performance can degrade as dimensionality rises.

When choosing an axis, consider per-subtree distribution, scale, and outliers; when choosing a structure, consider object types and workload. **Point-count balance, spatial partition quality, and query pruning capability are three related but distinct factors.**
