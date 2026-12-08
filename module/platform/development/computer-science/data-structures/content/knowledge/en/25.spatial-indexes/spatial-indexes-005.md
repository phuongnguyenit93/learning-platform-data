# Rectangular Range Queries on k-d Trees

When storing many points in space, we often need to find all points lying inside a rectangle or rectangular box. Checking every point takes `O(n)` time per query. A **k-d tree** (*k-dimensional tree*) organizes points across multiple coordinate axes, helping eliminate entire regions of data that are guaranteed to lie outside the query range.

For reporting points in a 2D rectangle, each tree node represents a point and a split along the `x` or `y` axis. A subtree can also store a **bounding box** enclosing all points beneath it. When this box does not intersect the query rectangle, we skip the entire subtree; when the box lies completely inside the query range, we can collect all points in the subtree without checking individual coordinates.

This lesson belongs to the **Spatial Indexes** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** course. The course builds foundations in arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, emphasizing invariants, operations, and time/space complexity to choose suitable structures. This lesson focuses on **rectangular range queries on k-d trees**, including tree construction, subtree bounding boxes, spatial pruning, reporting and counting queries, boundary/duplicate handling, Python implementation, and practical limitations.

After this lesson, you will be able to:

- Describe how a k-d tree partitions space along coordinate axes.
- Build a balanced k-d tree by selecting medians along alternating axes.
- Compute the bounding box enclosing all points in a subtree.
- Prune a subtree when its bounding box does not intersect the query rectangle.
- Rapidly collect a subtree when its bounding box lies completely inside the query range.
- Implement point reporting queries and point counting queries.
- Correctly handle closed boundaries, duplicate coordinates, and empty trees.
- Analyze construction, query, and memory costs as well as degradation cases.

## 1. The Rectangular Range Query Problem

Given a 2D point set:

```text
P = {
  (2, 3), (5, 4), (9, 6), (4, 7),
  (8, 1), (7, 2), (5, 4)
}
```

We want to answer the query: find all points `(x,y)` satisfying:

`x_min <= x <= x_max` and `y_min <= y <= y_max`.

For example, the rectangle:

`[4,8] × [2,6]`

contains the points:

`(5,4), (5,4), (7,2)`.

The point `(5,4)` appears twice in the data, so the result must also keep both copies if the input contains two such records.

### 1.1. Linear Scan

The simplest approach:

```python
def range_query_linear(points, lower, upper):
    result = []
    for point in points:
        if all(
            lower[i] <= point[i] <= upper[i]
            for i in range(len(point))
        ):
            result.append(point)
    return result
```

With `n` points and `d` dimensions, time complexity is `O(dn)`. When dimension `d` is fixed (such as 2 or 3), we often write `O(n)` for brevity.

Linear scan has the advantage of being simple, requiring no auxiliary index, and suiting small or frequently changing datasets. When many queries run against the same static point set, scanning all data repeatedly can be too expensive.

## 2. How Does a k-d Tree Partition Space?

A k-d tree is a binary search tree generalized to `d` dimensions. Each node stores:

- A point with `d` coordinates.
- A splitting `axis`.
- A left subtree and a right subtree.

At depth `0`, we can split along the `x` axis; at depth `1` along `y`; at depth `2` along `x` again, alternating continuously. In `d` dimensions, the axis is commonly `depth % d`.

For a node with point `p` and axis `axis`:

- Points in the left subtree have coordinates along that axis no greater than `p`'s coordinate.
- Points in the right subtree have coordinates along that axis no less than `p`'s coordinate.

When coordinates coincide at the splitting plane, both sides may contain points with equal coordinates. Selecting the median by element count still keeps the tree balanced in node count.

### 2.1. Two-Dimensional Split Example

Suppose the root splits along `x` at `x=5`. Points with `x` less than or equal to `5` are placed on the left; points with `x` greater than or equal to `5` are placed on the right, according to the chosen duplicate-handling rule.

At the next level, each subtree splits along `y`. Space is divided into rectangular cells; descending the tree corresponds to entering a subregion.

```text
                    split x
                   /       \
             x <= pivot   x >= pivot
                split y     split y
                /   \       /   \
             region region region region
```

Unlike a one-dimensional BST, a k-d node does not have a single total ordering across all coordinates. Comparisons at each node depend on the split axis at that node.

## 3. Building a Balanced Tree Using the Median

A common static construction approach:

1. Select `axis = depth % d`.
2. Sort points by their coordinate on that axis.
3. Choose the median point as the current node.
4. Recursively build the left subtree from the lower half and the right subtree from the upper half.

Because each split divides point counts nearly evenly, tree height is `O(log n)`, even when many points share identical coordinates on the splitting axis. Balance in node count does not guarantee geometrically disjoint or well-shaped regions; duplicate points can cause bounding boxes of the two branches to overlap heavily.

### 3.1. Why Choose the Median?

Always picking the first point as the node can turn sorted input into a degenerate tree like a linked list. Picking the median divides the number of points into two nearly equal halves:

```text
                 median
                /      \
          left half    right half
             /            \
       split further  split further
```

Thus, height in terms of node count is `O(log n)`. This is an important structural advantage for queries.

### 3.2. Construction Cost

In this lesson's illustrative implementation, each recursive call re-sorts its point list. At each level, the total number of points sorted is `n`, and each point participates in sorting across roughly `log n` levels. Hence total time is `O(n log² n)` for fixed `d`.

This can be optimized to `O(n log n)` by pre-sorting along each axis and partitioning sorted lists in linear time at each level. That approach requires more complex build code; this lesson prioritizes a version that is easy to verify.

## 4. Bounding Box of a Subtree

To make rectangular queries efficient, each node stores a **bounding box** enclosing all points in the subtree rooted at that node.

In 2D, a bounding box is described by:

- `min_x`, `max_x`.
- `min_y`, `max_y`.

In `d` dimensions, two vectors are stored:

- `min_coords[i]`: minimum coordinate along dimension `i`.
- `max_coords[i]`: maximum coordinate along dimension `i`.

For node `v`, the bounding box is merged from:

1. The point at `v` itself.
2. The left subtree's bounding box, if present.
3. The right subtree's bounding box, if present.

### 4.1. Bounding Box Invariant

For every node `v` and every point `p` in `v`'s subtree:

`v.min_coords[i] <= p[i] <= v.max_coords[i]`

for every dimension `i`.

A bounding box may contain positions with no points. It is an outer enclosing rectangle, not an exact dense data region.

### 4.2. Subtree Size Invariant

We also store:

`subtree_size(v) = 1 + subtree_size(v.left) + subtree_size(v.right)`.

With the convention that an empty tree has size `0`, this metadata allows counting points in a subtree immediately whenever its entire bounding box lies inside the query range.

### 4.3. Bounding Box Example

Suppose a subtree contains:

`(2,3), (5,4), (4,7), (7,2)`.

The bounding box of the subtree is:

`[2,7] × [2,7]`.

If the query is `[10,12] × [1,5]`, the two regions do not intersect; the entire subtree can be skipped without examining the four points.

If the query is `[1,8] × [1,8]`, the bounding box lies completely inside the query; all points in the subtree belong to the result.

## 5. Three Cases When Traversing a Query

Let `Q` be the query rectangle and `B(v)` be the bounding box of the subtree at node `v`.

### 5.1. Bounding Box Disjoint from Query

Two rectangles do not intersect if there is at least one dimension along which they are separated:

`B.max[i] < Q.min[i]` or `B.min[i] > Q.max[i]`.

With closed ranges, equality means the two regions still touch, so do not prune when merely touching the boundary.

If an API uses half-open ranges `[lower, upper)`, all three checks must be updated consistently: a point satisfies `lower <= p < upper`; bounding boxes are disjoint when `box.max < lower` or `box.min >= upper`; and a bounding box is fully contained when `lower <= box.min` and `box.max < upper`. Never change only the point check while leaving pruning conditions unchanged.

If the bounding box is disjoint, all points in the subtree lie outside the query. Return immediately.

### 5.2. Bounding Box Completely Inside Query

If for every dimension:

`Q.min[i] <= B.min[i]` and `B.max[i] <= Q.max[i]`,

then every point in the subtree lies inside the query range.

- For reporting queries, collect all points in the subtree.
- For counting queries, directly add `subtree_size(v)`.

There is no need to check individual coordinates of points in the subtree.

### 5.3. Bounding Box Partially Intersects Query

If the two regions intersect but the bounding box does not lie completely inside the query:

1. Check whether the point at the current node belongs to the query.
2. Recurse into the left subtree.
3. Recurse into the right subtree.

Each subtree will then be pruned or traversed further under the same rules.

### 5.4. Decision Diagram

```text
                 visit node v
                      |
             Does B(v) intersect Q?
                /          \
              No            Yes
               |             |
             skip     Is B(v) inside Q?
                            /       \
                          Yes        No
                           |          |
                    collect subtree  check node v's point
                    or add size      then visit children
```

## 6. Python Implementation: k-d Tree with Bounding Boxes

We implement a static k-d tree for points with finite integer or floating-point coordinates. Each point record is kept separately, even if two records have identical coordinates.

Query ranges use two vectors `lower` and `upper`, each with `d` coordinates. This lesson uses **closed ranges**: points lying directly on a rectangle edge or corner are included.

```python
import math


class _KDNode:
    __slots__ = (
        "point",
        "axis",
        "left",
        "right",
        "min_coords",
        "max_coords",
        "subtree_size",
    )

    def __init__(self, point, axis, left, right):
        self.point = point
        self.axis = axis
        self.left = left
        self.right = right

        minimum = list(point)
        maximum = list(point)

        for child in (left, right):
            if child is None:
                continue
            for i in range(len(point)):
                minimum[i] = min(minimum[i], child.min_coords[i])
                maximum[i] = max(maximum[i], child.max_coords[i])

        self.min_coords = tuple(minimum)
        self.max_coords = tuple(maximum)
        self.subtree_size = (
            1
            + (left.subtree_size if left is not None else 0)
            + (right.subtree_size if right is not None else 0)
        )


class KDTree:
    def __init__(self, points, dimensions=None):
        items = [tuple(point) for point in points]

        if dimensions is None:
            dimensions = len(items[0]) if items else 2

        if not isinstance(dimensions, int) or isinstance(dimensions, bool):
            raise ValueError("dimensions must be a positive integer")
        if dimensions <= 0:
            raise ValueError("dimensions must be a positive integer")

        self.dimensions = dimensions

        for point in items:
            if len(point) != dimensions:
                raise ValueError("all points must have the same dimension")
            if not all(self._valid_coordinate(value) for value in point):
                raise ValueError("coordinates must be finite int or float values")

        self.root = self._build(items, depth=0)

    @staticmethod
    def _valid_coordinate(value):
        if isinstance(value, bool):
            return False
        if not isinstance(value, (int, float)):
            return False
        return not isinstance(value, float) or math.isfinite(value)

    def _build(self, points, depth):
        if not points:
            return None

        axis = depth % self.dimensions
        points.sort(key=lambda point: point[axis])
        middle = len(points) // 2

        point = points[middle]
        left = self._build(points[:middle], depth + 1)
        right = self._build(points[middle + 1:], depth + 1)

        return _KDNode(point, axis, left, right)

    def _validate_box(self, lower, upper):
        lower = tuple(lower)
        upper = tuple(upper)

        if len(lower) != self.dimensions or len(upper) != self.dimensions:
            raise ValueError("query bounds have the wrong dimension")

        for low, high in zip(lower, upper):
            if not self._valid_coordinate(low) or not self._valid_coordinate(high):
                raise ValueError("query bounds must be finite int or float values")
            if low > high:
                raise ValueError("each lower bound must be <= its upper bound")

        return lower, upper

    @staticmethod
    def _disjoint(node, lower, upper):
        for i in range(len(lower)):
            if node.max_coords[i] < lower[i]:
                return True
            if node.min_coords[i] > upper[i]:
                return True
        return False

    @staticmethod
    def _box_inside(node, lower, upper):
        return all(
            lower[i] <= node.min_coords[i]
            and node.max_coords[i] <= upper[i]
            for i in range(len(lower))
        )

    @staticmethod
    def _point_inside(point, lower, upper):
        return all(
            lower[i] <= point[i] <= upper[i]
            for i in range(len(lower))
        )

    @staticmethod
    def _collect_subtree(node, output):
        if node is None:
            return
        output.append(node.point)
        KDTree._collect_subtree(node.left, output)
        KDTree._collect_subtree(node.right, output)

    def range_query(self, lower, upper):
        """Return all points in the closed box [lower, upper], preserving duplicates."""
        lower, upper = self._validate_box(lower, upper)
        result = []

        def visit(node):
            if node is None:
                return

            if self._disjoint(node, lower, upper):
                return

            if self._box_inside(node, lower, upper):
                self._collect_subtree(node, result)
                return

            if self._point_inside(node.point, lower, upper):
                result.append(node.point)

            visit(node.left)
            visit(node.right)

        visit(self.root)
        return result

    def range_count(self, lower, upper):
        """Count points in the closed box without building a result list."""
        lower, upper = self._validate_box(lower, upper)

        def visit(node):
            if node is None:
                return 0

            if self._disjoint(node, lower, upper):
                return 0

            if self._box_inside(node, lower, upper):
                return node.subtree_size

            current = int(self._point_inside(node.point, lower, upper))
            return current + visit(node.left) + visit(node.right)

        return visit(self.root)
```

### 6.1. Verifying with Examples

```python
points = [
    (2, 3),
    (5, 4),
    (9, 6),
    (4, 7),
    (8, 1),
    (7, 2),
    (5, 4),  # duplicate records are preserved
]

tree = KDTree(points)

found = tree.range_query((4, 2), (8, 6))
assert sorted(found) == [(5, 4), (5, 4), (7, 2)]
assert tree.range_count((4, 2), (8, 6)) == 3

# Points on the boundary are included because the range is closed.
assert sorted(tree.range_query((5, 4), (5, 4))) == [
    (5, 4), (5, 4)
]

# Box enclosing all points: returns full record count.
assert tree.range_count((0, 0), (10, 10)) == 7

# Range disjoint from data.
assert tree.range_query((20, 20), (30, 30)) == []
assert tree.range_count((20, 20), (30, 30)) == 0

# Empty tree still accepts valid queries.
empty_tree = KDTree([], dimensions=2)
assert empty_tree.range_query((0, 0), (1, 1)) == []
assert empty_tree.range_count((0, 0), (1, 1)) == 0
```

Results of `range_query` follow tree traversal order and are not guaranteed to be sorted by `x` or `y`. If lexicographical order is needed, call `sorted(found)` at an additional cost of `O(k log k)`, where `k` is the number of returned points.

## 7. Why Do Bounding Boxes Help Prune?

Consider a subtree with bounding box:

`B = [2,7] × [2,7]`.

### 7.1. Query Completely to the Right

Query:

`Q = [10,12] × [1,5]`.

Along the `x` axis, `B.max_x=7 < Q.min_x=10`. The two regions are disjoint. No point in the subtree can lie inside `Q`; skip the entire subtree.

### 7.2. Query Enclosing the Subtree

Query:

`Q = [0,10] × [0,10]`.

We have:

- `Q.min_x <= B.min_x`.
- `B.max_x <= Q.max_x`.
- Similarly along the `y` axis.

Every point in the subtree belongs to `Q`. For `range_count`, simply add `subtree_size`; for `range_query`, traverse and collect points without checking individual coordinates.

### 7.3. Partially Intersecting Query

Query:

`Q = [4,8] × [4,6]`.

The bounding box intersects `Q` but does not lie completely inside `Q`. We must check the node's point and continue examining its subtrees. Child bounding boxes will determine which branches can be skipped.

Tighter bounding boxes give stronger pruning. If bounding boxes are overly wide or overlap heavily, the algorithm may need to visit many nodes.

## 8. Reporting Queries and Counting Queries

Both queries can use the same geometric rules while taking different actions when a subtree is fully contained.

### 8.1. Range Reporting

Goal: return a list of all points inside the range.

- If the subtree is outside: do nothing.
- If the subtree is fully inside: collect all points underneath.
- If partially intersecting: check the current node and continue with both children.

If there are `k` results, simply emitting the output requires `Ω(k)` time. No algorithm can report `k` points without outputting at least `k` records.

### 8.2. Range Counting

Goal: return only the count of points, without building a list.

If a subtree's bounding box lies completely inside the query range, immediately add:

`subtree_size(node)`.

If partially intersecting, add `1` if the node's point lies in the range and recurse on both children.

For counting queries, `subtree_size` metadata avoids traversing all points in fully enclosed subtrees.

### 8.3. Range Existence

If you only need to know whether at least one point lies inside the range:

- Skip disjoint subtrees.
- Return `True` immediately upon encountering a point inside the range.
- Stop traversing once one branch finds a result.

Existence queries can terminate early, though the worst case still visits many nodes if no point lies inside the range and bounding boxes fail to prune.

## 9. Complexity and Limitations

Let:

- `n`: number of points.
- `d`: number of dimensions.
- `k`: number of points inside the query range.
- `v`: number of nodes actually visited by the algorithm.

### 9.1. Construction

With re-sorting at each call:

- Time: `O(n log² n)` for fixed `d`.
- Nodes: `O(n)`.
- Height: `O(log n)` due to median selection.
- Bounding box metadata: `O(dn)` coordinates; `O(n)` for fixed `d`.

### 9.2. Queries

Actual time of the implementation is:

- `O(dv + k)` for reporting points, including collecting results.
- `O(dv)` for counting points.

`v` depends on point distribution shape, query range size, and bounding box tightness.

For a balanced k-d tree, fixed dimension `d >= 2`, and standard geometric assumptions on point partitioning, the classic bound commonly cited for orthogonal range queries is `O(n^(1-1/d) + k)`. In 2D, this expression is `O(sqrt(n) + k)`. The one-dimensional case can be handled like interval search on a balanced BST with an `O(log n + k)` bound.

This is not a promise that every real dataset achieves that bound. When many points coincide, lie on a line/lower-dimensional subspace, or bounding boxes of multiple branches overlap heavily, a query may visit `Θ(n)` nodes. The general worst-case bound of this traversal is `O(n+k)`, which is `O(n)` since `k <= n`.

### 9.3. Memory

- One node per point: `O(n)`.
- Each node stores a `d`-dimensional point and two `d`-dimensional bound vectors: `O(dn)` coordinates.
- For fixed dimensionality, space is `O(n)`.
- Recursion stack during construction or querying of a balanced tree: `O(log n)` in this implementation; collecting a subtree also has depth `O(log n)`.

Bounding boxes aid pruning at the cost of extra memory and construction work. Storing only splitting planes uses less metadata, though queries may not prune as strongly as with actual bounding boxes.

## 10. Dimensionality and Degradation Phenomena

K-d trees are typically useful in 2D or 3D. As dimensionality rises, many bounding boxes may intersect the query even when most points lie outside. The algorithm must then visit many branches.

This is a form of the **curse of dimensionality**:

- Increasing dimensions gives bounding boxes more axes to test.
- The query range volume may cover a large portion of the space.
- Enclosing regions of branches may overlap heavily.
- Pruning benefits drop and queries approach linear scans.

There is no single fixed dimension threshold valid for all datasets. Measure on actual point distributions and query patterns.

### 10.1. Duplicate Points and Degenerate Coordinates

Selecting the median by count keeps tree height balanced even when many points share the splitting coordinate. However:

- Points with identical coordinates may appear in both branches.
- Bounding boxes of both branches may share the same bound along a dimension.
- A query intersecting the overlapping region may have to descend both sides.

Do not assume "balanced by node count" means "spatially well-separated regions".

### 10.2. Points with Weights or IDs

If multiple records share identical coordinates but carry different IDs or weights, store payloads alongside points:

`(coordinates, record_id, payload)`.

Bounding boxes use only `coordinates`; when reporting, return the full records. If two points have identical coordinates, do not merge them unless domain logic defines them as the same entity.

## 11. Dynamic Updates

A k-d tree built by medians is well suited to static point sets or batch updates. Frequent point insertions/deletions can unbalance the tree or require updating bounding boxes across many ancestors.

### 11.1. Point Insertion

A simple method follows split axes to find a leaf position, adds the new node, and updates bounding boxes and `subtree_size` on the way back up. However, adverse insertion patterns can increase height significantly.

### 11.2. Point Deletion

Deleting a point requires locating its node, handling node replacement according to k-d tree rules, and updating metadata. Replacement is more complex than in a 1D BST because splitting alternates across axes.

### 11.3. Rebuild

A practical strategy:

- Buffer updates in a small delta buffer.
- Query the base tree and check the buffer as well.
- When the buffer grows large enough or the tree becomes unbalanced, rebuild the tree from the current point set.

Rebuilding costs `O(n log² n)` with the construction method in this lesson, but restores balance and tight bounding boxes. This strategy trades immediate update cost for batched rebuilds.

## 12. Comparison with Other Spatial Indexes

| Structure | Data Model | Strengths | Limitations |
| --- | --- | --- | --- |
| Linear scan | List of points | Simple, easy updates | `O(n)` per query |
| K-d tree | Points in `d` dimensions | Good box queries in low dimensions | Degrades at high dimensions or degenerate distributions |
| Quadtree | Splits 2D region into four cells | Suits 2D space and region-based partitioning | Depth depends on resolution/distribution |
| Grid/spatial hash | Partitions space into fixed cells | Fast cell lookup, easy updates | Hard to choose cell size; queries must check many cells |
| R-tree | Bounding boxes of geometric objects | Suits regions, lines, polygons, and GIS | Branches may overlap, requires split management |
| Range tree | Multi-level structure ordered by coordinates | Stronger orthogonal query bounds in some dimensions | Higher memory and build cost |

A k-d tree stores points; if data consists of geometry with extent such as polygons or lines, an R-tree is usually a better model because it indexes the bounding box of the entire object.

## 13. Common Mistakes and Testing

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Pruning when bounding box merely touches query boundary | Drops points lying on boundaries | For closed ranges, exclude only when `max < lower` or `min > upper` |
| Checking only the split axis at the node without inspecting subtrees | May miss points in regions with duplicate coordinates | Use bounding boxes covering the entire subtree |
| Selecting median and assuming branches are geometrically disjoint | Two branches may overlap when coordinates coincide | Distinguish node-count balance from partition quality |
| Not updating bounding boxes after changes | Wrong pruning, losing results | Recompute from node point and both child bounding boxes |
| Not updating `subtree_size` | Range count returns wrong counts | Maintain `1 + size(left) + size(right)` |
| Accidentally merging duplicate points | Loss of records or weights | Keep each record separate or define merging explicitly |
| Claiming range queries are always `O(log n + k)` | Inaccurate bound for general k-d trees | Specify dimensions, distribution, and query bounds |
| Using k-d trees for very high dimensions without benchmarking | Pruning effectiveness drops | Compare with scan, vectorized scan, or other indexes |
| Expecting sorted output order | Output follows tree traversal order | Sort separately if the API requires ordering |
| Using a static median tree for continuous update workloads | Tree can become unbalanced with loose boxes | Buffer updates and rebuild in batches |

When testing an implementation, compare k-d tree results against linear scan across many random boxes and edge cases:

- Box intersecting no points.
- Box enclosing the entire dataset.
- Box touching only a single edge or corner.
- Box containing a single point.
- Many duplicate-coordinate points.
- Empty point set.
- One dimension with identical coordinates across all points.

## 14. Practice Exercises

**Exercise 1 — Query.** With the point set in the opening example, list the points inside rectangle `[4,8] × [2,6]`.

**Exercise 2 — Bounding Box.** Compute the bounding box of points `(2,3)`, `(5,4)`, `(4,7)`, `(7,2)`.

**Exercise 3 — Pruning.** Does bounding box `[2,7] × [2,7]` intersect query `[10,12] × [1,5]`? State a dimension sufficient to conclude.

**Exercise 4 — Full Containment.** If a subtree's bounding box lies completely inside the query range, what can `range_count` do?

**Exercise 5 — Boundary.** For closed range `[4,8] × [2,6]`, does point `(8,6)` belong to the range? Why do pruning conditions use `<` and `>` instead of `<=` and `>=`?

**Exercise 6 — Balance.** Why does median selection by point count still yield a tree of height `O(log n)` when all points have the same `x` coordinate?

**Exercise 7 — Build Complexity.** Why does re-sorting at each recursive level yield `O(n log² n)` time?

**Exercise 8 — Range Reporting.** If there are `k` points inside the range, why cannot reporting time be less than `Ω(k)`?

**Exercise 9 — Range Counting.** Which metadata enables fast counting when an entire subtree's bounding box lies inside the query?

**Exercise 10 — Dimensionality.** Why do k-d trees often degrade as dimensionality increases?

**Exercise 11 — Structure Choice.** Data consists of polygons on a map rather than discrete points. Why is an R-tree usually better suited than a k-d tree?

**Exercise 12 — Updates.** Propose a strategy for a mostly static point set that occasionally receives batch insertions/deletions.

<details>
<summary>Suggested Answers</summary>

1. `(5,4)`, `(5,4)`, and `(7,2)`; the duplicate point is returned twice.
2. `[2,7] × [2,7]`.
3. No. Along the `x` axis, `7 < 10`, so the two boxes are disjoint.
4. Immediately add the node's `subtree_size` without scanning points individually to check the range.
5. Yes, because both coordinates lie right on the boundary and the range is closed. Exclude only on strict separation; touching a boundary still counts as intersecting.
6. Median divides element count into two nearly equal halves; height depends on node count per branch, not whether coordinates are distinct.
7. Each level processes `O(n)` total elements and there are `O(log n)` levels; each call sorts its elements, so total cost is `O(n log² n)`.
8. The algorithm must output every record in the result; writing `k` points requires at least `Ω(k)` time.
9. `subtree_size`, maintained as `1 + size(left) + size(right)`.
10. Bounding boxes intersect queries more easily, preventing many branches from being pruned; visited node counts can approach `n`.
11. R-trees index bounding boxes of geometric objects, suiting polygons/lines/regions with extent; k-d trees primarily organize points.
12. Keep a base k-d tree, batch changes in a buffer/delta, query both, and rebuild the tree in batches when the buffer grows large or tree quality degrades.

</details>

## 15. Takeaways

**A k-d tree speeds up rectangular range queries by organizing points across axes and pruning entire subtrees.** Each subtree's bounding box indicates the region enclosing all points beneath it: disjoint means skip; completely inside the query means collect the subtree or add `subtree_size`; partially intersecting means check the node and continue into both branches.

A median-built tree has height `O(log n)`, yet balanced height does not guarantee bounding boxes are always tight. In low dimensions with suitable data, queries can be much faster than linear scans; in the worst case, a query may still visit `Θ(n)` nodes. Define closed/open ranges clearly, preserve duplicate points per data semantics, benchmark on real distributions, and consider batched rebuilds when data changes.
