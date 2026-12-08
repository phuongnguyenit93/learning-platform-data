# Quadtrees, Octrees, and Region-Based Space Partitioning

Quadtrees and octrees are tree structures that partition a spatial domain into smaller regions. A **quadtree** divides a two-dimensional cell into four subcells; an **octree** divides a three-dimensional box into eight subboxes. Each node represents a region, while data is stored at leaves or at nodes appropriate to the rules of the variant.

The key idea is to subdivide deeply only in regions with dense data. Empty or sparse regions can remain coarse, whereas point-dense regions are subdivided to limit the number of objects that must be checked inside a cell. This adaptive partitioning makes positional or rectangular queries efficient in relatively well-distributed spatial data.

Quadtrees and octrees do not automatically guarantee O(log n) for every query. If many points share identical coordinates, cluster in a tiny region, or the data has an unfavorable shape, the tree can grow deep or a single leaf can still hold many records. Therefore, practical implementations need consistent boundary rules, bucket capacity, a depth limit, and a strategy for handling objects crossing multiple regions.

This lesson belongs to the **Spatial Indexes** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** course. The course builds data-structure foundations through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; the focus is on **invariants, operations, and time/space complexity**. This lesson focuses on bucket point-region quadtrees, extending the idea to octrees, range queries, nearest-neighbor search, and decisions when indexing objects with extent.

## 1. Why Partition Space into Regions?

A list of points can answer simple queries by checking each point. For example, to find all points inside a rectangle R, we scan all n points and check their coordinates:

\[
O(n)
\]

When data is large and spatial queries are frequent, we want to eliminate regions guaranteed to contain no results quickly. A space-partitioning tree organizes points by cells:

- If a cell does not intersect the query, skip the entire subtree.
- If a cell lies completely inside the query, all data or a summary of the cell can be taken directly.
- If a cell intersects partially, continue examining its child cells.

This is the principle of **spatial pruning**. The tree structure provides bounding boxes to indicate where results could exist.

### 1.1. Visual Example

Suppose a square map is divided into four regions:

~~~text
+-------------------+-------------------+
|                   |                   |
|     Northwest     |     Northeast     |
|                   |                   |
+-------------------+-------------------+
|                   |                   |
|     Southwest     |     Southeast     |
|                   |                   |
+-------------------+-------------------+
~~~

If a query only cares about the Northeast region, we do not need to check points in the remaining three regions. If the Northeast region has too many points, we can further subdivide that region alone into four smaller regions.

## 2. What Is a Quadtree?

A quadtree is a tree that partitions a two-dimensional domain. Each internal node has up to four children, typically corresponding to:

1. Southwest (SW).
2. Southeast (SE).
3. Northwest (NW).
4. Northeast (NE).

A node stores a rectangle or square representing the region it manages. When splitting, we take the midpoint along the x and y axes:

\[
m_x=(x_{min}+x_{max})/2,\qquad
m_y=(y_{min}+y_{max})/2.
\]

The four subregions are formed by combining the left/right halves and the bottom/top halves.

### 2.1. Point-Region Quadtree and Bucket Quadtree

There are many quadtree variants. Two common choices are:

- **Point-region quadtree (PR quadtree):** the spatial domain is split at the geometric midpoint, independent of specific point locations. Leaf nodes hold points or references to points.
- **Bucket PR quadtree:** a leaf holds at most a fixed number of points. When capacity is exceeded, the leaf is split into four children and points are redistributed.

This lesson uses a bucket PR quadtree. This avoids requiring an internal node to store a point as a pivot like another style of point quadtree. All points reside in leaves; internal nodes only route by region.

Another variant is the **region quadtree**, used to represent images or regions with uniform attributes: a cell is split only when it contains multiple distinct states. Do not confuse that variant with a bucket tree storing a set of points.

### 2.2. When Is a Leaf Split?

A leaf is typically split when:

- The number of points exceeds bucket_capacity.
- The depth has not reached max_depth.
- The region is still large enough to split under coordinate arithmetic.

If many points share identical coordinates, they always follow the same branch. Without a depth limit, splitting could continue forever without separating the points. max_depth ensures termination; leaves at the maximum depth may hold more than capacity.

Some implementations also use min_cell_size or stop when the midpoint can no longer distinguish the two boundaries due to floating-point precision.

## 3. Boundary Conventions and Point Distribution

A point lying directly on a split line must be routed into **exactly one** child cell. Without a consistent rule, the same point could appear twice or be missed during splitting.

This lesson uses the convention:

- If x < mx, the point belongs to the left half; if x >= mx, it belongs to the right half.
- If y < my, the point belongs to the bottom half; if y >= my, it belongs to the top half.

Therefore:
- A point exactly on the vertical center line goes to the right side.
- A point exactly on the horizontal center line goes to the top side.
- A point exactly at the intersection of both center lines belongs to the Northeast cell.

The geometric bounds of child cells are recorded with closed boundaries to keep rectangle intersection checks simple. Adjacent child boxes may touch along boundaries, but the routing rule ensures each point is stored in only one leaf.

### 3.1. Root Domain and Points on Outer Boundaries

We must define the root domain before inserting. This lesson uses the box:

\[
[x_{min},x_{max}]\times[y_{min},y_{max}]
\]

and allows points on all four outer boundaries. Points with coordinates outside the root domain are rejected.

If a system uses a half-open domain or normalized geographic coordinates, a different convention can be chosen; what matters is that insertion, search, and region checks follow the exact same rule.

## 4. Invariants of a Bucket Quadtree

A valid bucket quadtree must maintain:

1. Every node represents a valid spatial box.
2. Leaves have children = None and hold point records.
3. Internal nodes have exactly four children and hold no points directly in this lesson's implementation.
4. The boxes of the four children match the midpoint split of the parent box.
5. Every point lies inside the box of the leaf containing it.
6. Every point is routed through every ancestor according to the rule `< midpoint` for left/bottom and `>= midpoint` for right/top.
7. Every record is stored exactly once; two records with identical coordinates can still be two separate objects.
8. Leaves do not exceed capacity if splitting is still possible and max_depth has not been reached.
9. There are no cycles or child nodes shared by multiple parents.

Invariant 6 is stronger than merely checking that a point lies inside its leaf box. Because adjacent geometric boxes can share boundaries, a validator must verify that the point entered the right branch according to the partitioning rule.

## 5. Octree Structure in Three-Dimensional Space

An octree extends the quadtree to three dimensions. Each node represents a box (often a cube) and splits at the midpoints of x, y, and z:

\[
m_x=(x_{min}+x_{max})/2,\quad
m_y=(y_{min}+y_{max})/2,\quad
m_z=(z_{min}+z_{max})/2.
\]

Each coordinate has two choices: lower than midpoint or greater than/equal to midpoint. The total number of subregions is:

\[
2^3=8.
\]

In d dimensions, the analogous split creates up to 2^d subregions.

### 5.1. Eight Octants

The eight regions can be named by the low/high combinations of the three axes:

| Octant | x | y | z |
| --- | --- | --- | --- |
| 000 | low | low | low |
| 001 | high | low | low |
| 010 | low | high | low |
| 011 | high | high | low |
| 100 | low | low | high |
| 101 | high | low | high |
| 110 | low | high | high |
| 111 | high | high | high |

One way to compute the index is using bits:
- Bit 0 represents the high side along x.
- Bit 1 represents the high side along y.
- Bit 2 represents the high side along z.

If a coordinate lies exactly on the midpoint, the `>=` rule sends the point to the high side on that axis.

### 5.2. How Do Quadtrees and Octrees Differ?

| Feature | Quadtree | Octree |
| --- | --- | --- |
| Dimensions | 2D | 3D |
| Max subregions | 4 | 8 |
| Midpoints | x, y | x, y, z |
| Example data | Maps, images, 2D points | Point clouds, voxels, 3D objects |
| One level deeper | Smaller cell along two axes | Smaller box along three axes |
| Children per node | 4 | 8 |

An octree increases the number of children per node and usually increases memory per internal node. It is appropriate when data truly has a third dimension; using an octree for flat data can waste many regions.

## 6. Point Location and Range Queries

### 6.1. Point Location

To locate a point with coordinates (x,y):

1. Check that the point lies inside the root domain.
2. At each internal node, compute the midpoint and select one of the four children.
3. Descend to a leaf.
4. Compare points in the leaf's bucket to find records with matching coordinates.

The cost is O(depth + bucket_size). With a small bucket capacity and moderate tree depth, the operation is usually fast. If many points share coordinates or stop at max_depth, a bucket can grow larger than capacity.

### 6.2. Range Query

Rectangular query:

\[
Q=[q_{xmin},q_{xmax}]\times[q_{ymin},q_{ymax}].
\]

For each node:
- If the node's box does not intersect Q, skip it.
- If it is a leaf, check each point in the bucket.
- If it is an internal node, recurse into children whose boxes intersect Q.

A point is returned if:

\[
q_{xmin}\le x\le q_{xmax}
\quad\text{and}\quad
q_{ymin}\le y\le q_{ymax}.
\]

If the query contains a node's entire box and the application only needs count/sum, aggregates can be stored at the node to return the result without descending to leaves. If individual points must be listed, the underlying records must still be emitted.

### 6.3. Why Can Range Queries Be Fast?

A small query in a relatively uniformly distributed dataset usually intersects only a small fraction of cells. Regions outside the query are eliminated early instead of scanning all n points.

However, a very large query, clustered data in one region, or many cells intersecting the query can force the algorithm to visit most of the tree. Complexity depends on geometry, data distribution, and query shape.

## 7. Nearest-Neighbor Queries

Quadtrees and octrees can support nearest-neighbor search via **branch and bound**:

1. Start with a best candidate and distance d_best.
2. Compute a distance lower bound from the query point to each node box.
3. If the lower bound is greater than or equal to d_best, the node cannot contain a better point; skip it.
4. If the node is a leaf, compute exact distances to points in the bucket.
5. If the node is internal, visit children in increasing order of their lower bounds to find a good candidate quickly.
6. Update d_best when a closer point is found.

For point q=(qx,qy) and box [xmin,xmax] × [ymin,ymax], the minimum squared Euclidean distance from q to the box is computed by:

\[
dx=\max(xmin-qx,0,qx-xmax),
\]

\[
dy=\max(ymin-qy,0,qy-ymax),
\]

\[
d_{min}^2=dx^2+dy^2.
\]

Using squared distances avoids square roots when only comparisons are needed. This is a safe lower bound because every point inside the box has a distance at least as large as the distance to the box.

A quadtree does not guarantee O(log n) nearest-neighbor search. In the worst case, the algorithm may still have to check O(n) points.

## 8. Python Implementation: Bucket Point-Region Quadtree

The following example builds a quadtree for 2D points:

- The root domain is (xmin, ymin, xmax, ymax).
- Each leaf holds at most bucket_capacity points before splitting.
- Points exactly on the midpoint go to the right or top half.
- Points with duplicate coordinates are still stored as separate records.
- max_depth bounds splitting when points coincide or lie too close together.

~~~python
import math


class QuadNode:
    __slots__ = ("bounds", "points", "children")

    def __init__(self, bounds):
        self.bounds = bounds
        self.points = []
        self.children = None


class PointQuadtree:
    def __init__(self, bounds, bucket_capacity=8, max_depth=24):
        xmin, ymin, xmax, ymax = bounds

        if not (xmin < xmax and ymin < ymax):
            raise ValueError("root domain must have positive width and height")
        if (
            not isinstance(bucket_capacity, int)
            or isinstance(bucket_capacity, bool)
            or bucket_capacity < 1
        ):
            raise ValueError("bucket_capacity must be a positive integer")
        if (
            not isinstance(max_depth, int)
            or isinstance(max_depth, bool)
            or max_depth < 0
        ):
            raise ValueError("max_depth must be a non-negative integer")

        self.root = QuadNode((xmin, ymin, xmax, ymax))
        self.bucket_capacity = bucket_capacity
        self.max_depth = max_depth
        self.size = 0

    @staticmethod
    def _point_in_bounds(point, bounds):
        x, y = point
        xmin, ymin, xmax, ymax = bounds
        return xmin <= x <= xmax and ymin <= y <= ymax

    @staticmethod
    def _can_split(bounds):
        xmin, ymin, xmax, ymax = bounds
        mx = (xmin + xmax) / 2
        my = (ymin + ymax) / 2

        # Avoid splitting when floating-point arithmetic cannot produce an interior midpoint.
        return xmin < mx < xmax and ymin < my < ymax

    @staticmethod
    def _child_index(point, bounds):
        x, y = point
        xmin, ymin, xmax, ymax = bounds
        mx = (xmin + xmax) / 2
        my = (ymin + ymax) / 2

        east = x >= mx
        north = y >= my

        # SW=0, SE=1, NW=2, NE=3.
        return (2 if north else 0) + (1 if east else 0)

    @staticmethod
    def _child_bounds(bounds):
        xmin, ymin, xmax, ymax = bounds
        mx = (xmin + xmax) / 2
        my = (ymin + ymax) / 2

        return [
            (xmin, ymin, mx, my),  # SW
            (mx, ymin, xmax, my),  # SE
            (xmin, my, mx, ymax),  # NW
            (mx, my, xmax, ymax),  # NE
        ]

    @staticmethod
    def _intersects(a, b):
        ax0, ay0, ax1, ay1 = a
        bx0, by0, bx1, by1 = b

        return not (
            ax1 < bx0 or bx1 < ax0
            or ay1 < by0 or by1 < ay0
        )

    def _split_leaf(self, node, depth):
        old_points = node.points
        node.points = []
        child_boxes = self._child_bounds(node.bounds)
        node.children = [QuadNode(box) for box in child_boxes]

        for point in old_points:
            index = self._child_index(point, node.bounds)
            self._insert(
                node.children[index],
                point,
                depth + 1,
            )

    def _insert(self, node, point, depth):
        if node.children is not None:
            index = self._child_index(point, node.bounds)
            self._insert(node.children[index], point, depth + 1)
            return

        node.points.append(point)

        if (
            len(node.points) > self.bucket_capacity
            and depth < self.max_depth
            and self._can_split(node.bounds)
        ):
            self._split_leaf(node, depth)

    def insert(self, point):
        if len(point) != 2:
            raise ValueError("point must have two coordinates")

        x, y = point
        if not (math.isfinite(x) and math.isfinite(y)):
            raise ValueError("coordinates must be finite")

        point = (x, y)
        if not self._point_in_bounds(point, self.root.bounds):
            raise ValueError("point lies outside the root domain")

        self._insert(self.root, point, 0)
        self.size += 1

    def _query(self, node, query_bounds, result):
        if not self._intersects(node.bounds, query_bounds):
            return

        if node.children is None:
            qxmin, qymin, qxmax, qymax = query_bounds

            for x, y in node.points:
                if qxmin <= x <= qxmax and qymin <= y <= qymax:
                    result.append((x, y))
            return

        for child in node.children:
            if self._intersects(child.bounds, query_bounds):
                self._query(child, query_bounds, result)

    def range_query(self, query_bounds):
        qxmin, qymin, qxmax, qymax = query_bounds

        if qxmin > qxmax or qymin > qymax:
            raise ValueError("invalid query rectangle")

        result = []
        self._query(self.root, query_bounds, result)
        return result

    def validate(self):
        def visit(node, depth, path):
            if node.children is None:
                if (
                    len(node.points) > self.bucket_capacity
                    and depth < self.max_depth
                    and self._can_split(node.bounds)
                ):
                    return None

                for point in node.points:
                    if not self._point_in_bounds(point, node.bounds):
                        return None

                    for parent_bounds, expected_index in path:
                        actual_index = self._child_index(
                            point, parent_bounds
                        )
                        if actual_index != expected_index:
                            return None

                return len(node.points)

            if node.points:
                return None
            if len(node.children) != 4:
                return None
            if depth >= self.max_depth or not self._can_split(node.bounds):
                return None

            expected_boxes = self._child_bounds(node.bounds)
            total = 0

            for index, child in enumerate(node.children):
                if child.bounds != expected_boxes[index]:
                    return None

                child_result = visit(
                    child,
                    depth + 1,
                    path + [(node.bounds, index)],
                )
                if child_result is None:
                    return None

                total += child_result

            return total

        counted = visit(self.root, 0, [])
        return counted is not None and counted == self.size
~~~

### 8.1. Why Do Internal Nodes Hold No Points?

The implementation adopts the convention that all points reside in leaves. When a leaf exceeds capacity, it is replaced by four child nodes and all old points are redistributed. As a result:
- Range queries only need to inspect points at leaves.
- Each point has a unique location.
- Internal nodes serve solely for partitioning and routing.

Some variants allow storing objects at internal nodes, especially when objects span multiple cells. In that case, queries must inspect both objects at the current node and the subtrees.

### 8.2. Why Is max_depth Needed?

If multiple records share identical coordinates, all of them always go into the same child after every split. No geometric split can separate them. max_depth ensures the algorithm terminates and keeps duplicate records in a bucket at the deepest level.

## 9. Insertion and Range Query Example

~~~python
points = [
    (2, 3),
    (5, 12),
    (10, 4),
    (14, 13),
    (8, 8),
    (8, 8),  # Duplicate-coordinate records are still kept separately.
]

tree = PointQuadtree(
    bounds=(0, 0, 16, 16),
    bucket_capacity=1,
    max_depth=8,
)

for point in points:
    tree.insert(point)

assert tree.size == 6
assert tree.validate()

# Closed rectangle [0,9] x [0,9].
found = tree.range_query((0, 0, 9, 9))
assert len(found) == 3
assert found.count((8, 8)) == 2

# Take only points in the upper-right area.
upper_right = tree.range_query((8, 8, 16, 16))
assert len(upper_right) == 3

# Query outside the data domain.
assert tree.range_query((20, 20, 30, 30)) == []
~~~

Point (8,8) lies directly on both center split lines of the root domain. The `>= midpoint` rule places both records into the Northeast cell. Because these are two separate records, the query returns that coordinate twice.

Child boxes in the code use closed bounds and touch at the midpoint. A query may visit an additional cell that only touches the boundary, yet a point still resides in only one leaf thanks to the routing rule. This is a simple trade-off to keep intersection-checking code easy to follow.

## 10. Indexing Objects with Extent

A point has a single coordinate so it is routed into exactly one cell. Geometric objects often have extent: line segments, rectangles, polygons, or bounding boxes can cross multiple cells.

There are three common strategies:

### 10.1. Replicate into Every Intersecting Cell

An object is stored in every leaf cell that its bounding box intersects.

Advantages:
- Range queries can find the object from the cells intersecting the query.
- No need to walk up to ancestors to find objects straddling boundaries.

Disadvantages:
- A large object may be stored redundantly in very many cells.
- Query results may contain the same object ID multiple times; deduplication is required.
- Updates/deletes must remove copies across all cells.

### 10.2. Store at the Smallest Ancestor Containing the Object

If an object crosses the boundary between children, store it at the parent node instead of pushing it down into a child. This organization is common in MX-CIF quadtree variants.

Advantages:
- Each object is stored only once.
- No duplication of objects across multiple leaves.

Disadvantages:
- Queries must check objects stored at internal nodes along the path.
- A single node may accumulate many large objects, increasing check cost.

### 10.3. Loose Quadtree

A loose quadtree expands the management box of each cell so objects can move within a wider region without constant reclassification.

Advantages:
- Useful for simulating moving objects and broad-phase collision detection.
- Reduces how often objects move between nodes.

Disadvantages:
- Node boxes can overlap.
- Queries must process more candidates.
- Deduplication and correctness rules are more complex than in a point quadtree.

Do not use the point quadtree code in Section 8 directly for polygons or bounding boxes without first explicitly choosing one of these strategies.

## 11. Point Deletion and Region Collapse

When deleting a point from a bucket leaf:
1. Follow the midpoint rule to the leaf containing the point.
2. Delete exactly one matching record; if duplicate-coordinate records exist, an ID or a single-record deletion policy is needed.
3. Walk back up through ancestors.
4. If the total number of points across the four subtrees does not exceed capacity, gather them into the parent node and turn the parent node into a leaf.

The final step is called **collapse/merge**. It allows the tree to shrink after heavy deletions.

To merge correctly, you must:
- Collect all records from the four subtrees.
- Ensure the total number of records is `<= bucket_capacity`.
- Only then release or unlink the child nodes.
- Update size/count if nodes carry metadata.

An implementation with object IDs should delete by ID to avoid accidentally deleting another record with the same coordinates.

## 12. Complexity and Performance Limits

Let:
- n be the number of records.
- h be the maximum depth.
- k be the number of query results.
- v be the number of visited nodes/regions.

| Operation | Cost |
| --- | --- |
| Find leaf containing point | O(h + bucket_size) |
| Insert point | O(h) if no split needed; when splitting, redistributes at most one bucket per level |
| Range query | O(v + p_v), where p_v is the number of points in visited leaves |
| Traverse all points | O(n + number of nodes) |
| Space | O(n + number of nodes) |

If every visited leaf is bounded by bucket capacity C, then p_v does not exceed C times the number of visited leaves; for fixed C, query cost is O(v) plus result output cost. In the code in Section 8, leaves at max_depth can exceed capacity, so p_v is the safe general notation. Under relatively uniform distributions and fixed bucket capacity, depth typically grows logarithmically with point count in dense areas, and local queries usually prune most of the tree. However, there is no worst-case O(log n) guarantee for a basic quadtree.

The worst case can approach O(n) when:
- All points share identical coordinates.
- Points cluster along a line or within a very small region.
- A query covers almost the entire domain.
- Large bounding boxes overlap many cells.
- Early depth limiting causes leaf buckets to hold many points.

Therefore, measure actual data distribution and workload before choosing a quadtree/octree.

## 13. Improvements and Variants

### 13.1. Storing Aggregates at Nodes

If queries often ask for point counts, total weight, or a statistic over an entire region, store a summary at each node:

- count: number of records in the subtree.
- sum_weight: total weight.
- min/max attributes.
- bounding box of objects.

After insert/delete, update metadata along the path. If a query covers an entire cell, return the summary in O(1) at that node.

### 13.2. Morton Code / Z-Order

Positions can be encoded by interleaving bits of x and y (or x, y, z) coordinates. Morton codes turn a multi-dimensional position into a one-dimensional key, enabling:
- Sorting points in an approximate spatial order.
- Indexing in a B-tree or sorted array.
- Building a linear quadtree by code prefixes.

Morton order preserves locality to a degree, though it does not map every rectangular region to a single contiguous interval; a range query may require multiple code intervals.

### 13.3. Linear Quadtree

Instead of creating node objects and four pointers, a linear quadtree stores path codes or Morton codes of active cells in a sorted array/table.

Advantages:
- Low pointer overhead.
- Easy to serialize and distribute.
- Good locality when scanning.

Disadvantages:
- Finding parents/children and updating require code manipulation.
- Insertions/deletions may require sorting or updating many elements.
- Clear depth/prefix conventions are required.

### 13.4. Comparison with R-Tree and k-d Tree

- **R-tree:** suited for indexing bounding boxes of objects with extent; nodes hold multiple bounding rectangles that may overlap.
- **k-d tree:** splits along one axis at each level, often used for points and nearest-neighbor search.
- **Quadtree/octree:** splits axes simultaneously at each level; subregions have regular shapes, suited for raster, voxel, and hierarchical spatial data.
- **Spatial hash/grid:** maps cells to buckets via hashing; simple and fast when cell size fits, but does not adapt to density like a quadtree.

No single structure is best for all data. Choose based on object size, point distribution, query type, update frequency, and memory requirements.

## 14. Common Mistakes

1. **Not defining the root domain.** Points outside the region may be missed or routed unpredictably.
2. **Inconsistent handling of points on the midpoint.** A point may fall into two cells or none.
3. **Infinite splitting when many points share coordinates.** max_depth or min_cell_size is required.
4. **Using a point quadtree for area objects without a strategy.** Objects crossing multiple cells will be missed or duplicated.
5. **Querying without checking bounding box intersection.** Regions that cannot contain results must be pruned.
6. **Assuming every leaf never exceeds bucket capacity.** At max_depth or unsplittable regions, leaves can exceed capacity.
7. **Using child boxes with overlapping edges without a routing rule.** Closed boxes may intersect at the midpoint; each point must still belong to a single child.
8. **Not deduplicating when objects are replicated across cells.** An object may appear multiple times in results.
9. **Collapsing nodes after delete without counting child records properly.** Data can be lost.
10. **Assuming a quadtree always has O(log n) height.** Skewed or duplicate data can create deep branches.
11. **Using distance to the cell center as a nearest-neighbor lower bound.** Distance to the cell box is required for a safe lower bound.
12. **Confusing an eight-child octree with a four-child quadtree.** Region count scales as 2^d.
13. **Not checking for NaN/infinity.** Midpoint and boundary comparisons become meaningless.
14. **Checking only that a point lies in the leaf box without verifying the routing path.** A point can be placed in the wrong branch while still lying on a shared boundary.
15. **Picking cell size or max_depth without measuring workload.** This can create too many nodes or overly large buckets.

## 15. Practice Exercises and Hints

**Exercise 1.** A quadtree splits a square into four regions. Each region splits once more. What is the maximum number of regions at the second level?

*Hint:* Each region has four children, so 4×4 = 16.

**Exercise 2.** For domain [0,16] × [0,16], what is the midpoint? Which quadrant does point (8,8) belong to under this lesson's rules?

*Hint:* The midpoint is (8,8); because `>=` is used for right/top, the point belongs to NE.

**Exercise 3.** Why does a bucket quadtree need max_depth?

*Hint:* Multiple points with identical coordinates will keep entering the same child at every level.

**Exercise 4.** A rectangular query does not intersect a node's bounding box. What should the algorithm do?

*Hint:* Skip that entire subtree.

**Exercise 5.** What is the maximum number of subregions at each internal node of an octree?

*Hint:* Eight, corresponding to two choices along each of the three axes.

**Exercise 6.** A polygon crosses three child cells. If the polygon is stored in every intersecting cell, what issue must queries handle?

*Hint:* The same object ID may appear multiple times; deduplication and updating/deleting all copies are required.

**Exercise 7.** Why is a quadtree range query not always O(log n)?

*Hint:* Queries may intersect many regions or data may cluster, forcing visits to O(n) points/nodes.

**Exercise 8.** For nearest-neighbor search via branch and bound, why use distance to the box instead of the box center?

*Hint:* Distance to the box is a safe lower bound for every point inside; distance to the center does not have that property.

**Exercise 9.** When deleting a point, what condition allows collapsing four children into one leaf?

*Hint:* Total records in the four subtrees do not exceed bucket capacity.

**Exercise 10.** Data consists of millions of large, heavily overlapping bounding boxes. Should a quadtree be chosen by default?

*Hint:* No. An R-tree or an ancestor-storage strategy may be more appropriate; consider overlap level and workload.

## 16. Core Takeaways

- A quadtree splits a 2D domain into four regions; an octree splits a 3D domain into eight regions.
- A bucket PR quadtree splits regions by midpoint and stores points at leaves.
- Any point on a midpoint must be routed by a single rule; this lesson uses `< midpoint` for the low side and `>= midpoint` for the high side.
- Bucket capacity decides when to split; max_depth prevents infinite splitting when points coincide or lie too close together.
- Range queries prune nodes whose bounding boxes do not intersect the query; point location follows a single branch to a leaf.
- Nearest-neighbor search can use branch and bound with the minimum distance to a node's box as a lower bound.
- Points are stored in a single leaf; objects with extent require replication, ancestor storage, or loose-cell policies.
- After delete, nodes can collapse if total child data fits within bucket capacity.
- Quadtrees/octrees are typically useful for relatively well-distributed data but have no worst-case O(log n) guarantee.
- A validator should check child boxes, routing paths, points in leaves, capacity/depth, and absence of shared nodes.
- R-trees, k-d trees, spatial hashes/grids, and linear quadtrees are alternatives depending on workload.

Quadtrees and octrees speed up spatial queries by organizing data by region and eliminating irrelevant regions early. To build them correctly, define the root domain, boundary rules, split conditions, and how multi-cell objects are stored before writing the algorithms.
