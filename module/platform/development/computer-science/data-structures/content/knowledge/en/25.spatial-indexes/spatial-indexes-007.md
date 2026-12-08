# R-Trees and Grouping Potentially Overlapping Bounding Boxes

An **R-tree** is a data structure for indexing objects with geometric extent, such as rectangles, geographic regions, maps, images, memory regions, or bounding boxes of 3D objects. Rather than sorting objects by a scalar key, an R-tree groups nearby objects into nodes and stores a **minimum bounding rectangle (MBR)** for each group.

A range query only needs to descend into branches whose MBR intersects the query region. Branches whose MBRs do not intersect are eliminated immediately. However, MBRs of different groups can overlap; when they do, a single query may have to descend multiple branches. Grouping quality therefore directly impacts how many nodes must be read.

This lesson covers dynamic R-trees, choosing a group on insertion, splitting full nodes, range queries, and the effects of overlapping MBRs. We will also distinguish intersection of two bounding boxes from true geometric intersection, as this is a primary source of redundant candidate results.

After this lesson, you will be able to:

1. Explain MBRs and the hierarchical structure of an R-tree.
2. Understand why MBRs at the same level can overlap.
3. Choose a subtree for insertion based on bounding-area enlargement.
4. Describe how to split a full node and maintain ancestor MBRs.
5. Execute intersection queries by pruning irrelevant branches.
6. Distinguish MBR results from exact geometric checks.
7. Analyze the impact of overlap, fanout, and heuristics on performance.
8. Recognize when to use an R-tree, R*-tree, or another spatial structure.

## 1. From Spatial Objects to Bounding Boxes

A spatial object can be a point, line, polygon, or multi-dimensional geometry. An R-tree typically does not store full complex geometry in every node. Instead, it stores an axis-aligned rectangle enclosing the object.

In 2D space, an MBR is represented as:

\[
B=[x_{\min},y_{\min},x_{\max},y_{\max}].
\]

The box must satisfy:

\[
x_{\min}\le x_{\max},\qquad y_{\min}\le y_{\max}.
\]

For example, a multi-sided polygon can be enclosed by a rectangle whose edges are parallel to the x and y axes:

~~~text
       y
       ^
  10   |       +----------------+
       |       |   polygon      |
       |       |    /\          |
       |       |   /  \___      |
   4   |       |  /       \     |
       |       +----------------+
       +----------------------------> x
~~~

An MBR is cheap to store, compare, and combine. It may contain large amounts of empty space not belonging to the original object; hence it is a fast spatial filter, not necessarily an exact geometric description.

### MBR of a Group

If a node holds multiple bounding boxes B1, B2, ..., Bm, the node's MBR is the smallest box containing all of those boxes.

In 2D:

\[
x_{\min}=\min_i x_{\min}^{(i)},\quad
y_{\min}=\min_i y_{\min}^{(i)}
\]

\[
x_{\max}=\max_i x_{\max}^{(i)},\quad
y_{\max}=\max_i y_{\max}^{(i)}.
\]

A parent node stores the MBR of each child node. As a result, a query can discard an entire group of objects without reading every object inside.

## 2. Hierarchical Structure of an R-Tree

An R-tree is a multi-way tree. Each node holds at most M entries; the MBR in each entry covers either an object or a child node.

- **Leaf node:** each entry stores the MBR of an object and an ID or pointer to that object.
- **Internal node:** each entry stores the MBR of a child node and a pointer to that child node.
- **Root:** starting point of queries; has special occupancy rules when the tree consists of a single node.
- **Leaves:** all leaf nodes sit at the same depth, so the tree is height-balanced.

Example:

~~~text
                         ROOT
                    /             \
                MBR A             MBR B
               /     \           /     \
            Leaf 1  Leaf 2     Leaf 3  Leaf 4
             / \     / \        / \     / \
           obj obj obj obj    obj obj  obj obj
~~~

In the diagram, MBR A covers all of Leaf 1 and Leaf 2; MBR B covers Leaf 3 and Leaf 4. Each leaf in turn holds the MBRs of data objects.

### Entry Limits in a Node

Let:

- M: maximum number of entries in a node.
- m: minimum number of entries in a non-root node.

Typically:

\[
2\le m\le \left\lfloor\frac{M+1}{2}\right\rfloor.
\]

Every non-root node must contain between m and M entries. The root may have fewer than m entries; if the root has only one child, it is typically collapsed down to that child. Occupancy rules prevent the tree from accumulating overly sparse nodes after many updates.

### An R-Tree Is Not a BST

A BST has at most two subtrees and usually orders by a single key. An R-tree can hold many entries per node, with each entry representing a spatial region. Entry ordering does not form a total order like numeric keys, instead relying on heuristics that group nearby regions and limit overlap.

## 3. Do Two Bounding Boxes Intersect?

Given two closed rectangles in 2D:

\[
A=[a_x^-,a_y^-,a_x^+,a_y^+]
\]

\[
B=[b_x^-,b_y^-,b_x^+,b_y^+],
\]

they intersect if their projected intervals intersect along both axes:

\[
a_x^-\le b_x^+,\quad b_x^-\le a_x^+
\]

and:

\[
a_y^-\le b_y^+,\quad b_y^-\le a_y^+.
\]

Equivalently, they do not intersect if there is at least one axis along which box A lies completely before or after box B.

~~~text
Two intersecting boxes:

      +-------------+
      |      A      |
      |    +--------|----+
      +----|--------+    |
           |      B      |
           +-------------+

Two disjoint boxes:

      +------+        +------+
      |  A   |        |  B   |
      +------+        +------+
~~~

In this lesson, touching at a boundary or corner counts as intersecting. If an application uses half-open geometry, adjust the comparisons accordingly and apply them consistently in both the index and queries.

### Extending to d Dimensions

A box in d dimensions has a lower/upper bound pair per axis. Two boxes intersect when their intervals intersect along **every** axis. Checking two MBRs costs O(d), where d is the number of dimensions.

## 4. Why Can Group MBRs Overlap?

An R-tree does not require sibling node MBRs to be disjoint. Objects belonging to different groups may lie close together or interleave in space. When MBRs are formed for each group, two bounding boxes can cover the same region.

Example:

~~~text
             MBR of group A
        +----------------------+
        |   +------------------|------+
        |   | overlap region   |      |
        +---|------------------+      |
            |      MBR of group B     |
            +------------------------+
~~~

A query inside the overlap region can intersect both MBR A and MBR B. The R-tree must descend into both branches because it cannot yet know which branch contains matching objects.

### How Is Overlap Costly?

- A query can fan out across multiple sibling nodes.
- A single query may read many branches even when the final result has few objects.
- Large MBRs or lots of empty space increase false positives.
- Overlap near the root has a large impact because it multiplies the branches traversed at lower levels.

Therefore, the design goal is not merely keeping the tree shallow. Objects should be grouped so MBRs stay compact, small in area, and minimally overlapping.

### Overlap Between MBRs Does Not Mean True Objects Intersect

Two polygons can lie inside two intersecting MBRs while the polygons themselves are disjoint. An R-tree uses MBRs to filter candidates; applications typically must run exact geometric checks afterward.

## 5. Inserting Objects: Choosing a Subtree

When inserting a new object with MBR B, the R-tree must pick a path from the root down to a leaf node.

The basic heuristic chooses the entry whose MBR requires the **least area enlargement** to include B.

Given current MBR R:

\[
enlargement(R,B)=area(MBR(R\cup B))-area(R).
\]

In 2D:

\[
area(R)=(x_{\max}-x_{\min})(y_{\max}-y_{\min}).
\]

Steps:

1. Start at the root.
2. For each child entry, compute the area enlargement if its MBR expands to include B.
3. Choose the entry with the smallest enlargement.
4. On ties, choose the current MBR with the smaller area; child entry count can serve as a secondary tie-breaker.
5. Repeat until reaching a leaf.
6. Insert the data entry into the leaf.

### Example

An internal node has two groups:

- Group A has area 20; adding B makes the area 27, enlargement = 7.
- Group C has area 35; adding B makes the area 38, enlargement = 3.

Choose Group C because the enlargement is only 3, even though C's current MBR is larger. The goal is to minimize the extra area added by this insertion.

### Why Not Always Pick the Smallest MBR?

A currently small MBR may require substantial expansion to cover B. Enlargement measures the expansion cost caused by the new object, whereas area serves as a tie-breaker or secondary criterion. The two quantities answer different questions.

## 6. Full Nodes and the Split Operation

If a node holds M entries and another entry is inserted, it has M+1 entries, exceeding the limit. The R-tree must split the entries into two groups to form two valid nodes.

Split goals typically include:

- Each group has at least m entries.
- Each group has at most M entries.
- Each group's MBR is small.
- The intersection area between the two MBRs is small.
- Total perimeter or margin is small if the heuristic considers that criterion.

After splitting:

1. The old node retains one group.
2. Create a new sibling node holding the remaining group.
3. Update the MBRs of both nodes in the parent's entries.
4. If the parent becomes full, continue splitting upward.
5. If the root splits, create a new root containing the two resulting nodes.

Tree height grows only when the root splits.

### Illustration

~~~text
Before split:

             [ A B C D E ]

After split:

              Parent
              /    \
          [A B C] [D E]
~~~

The diagram only illustrates partitioning; an actual split groups entries based on MBR positions and sizes rather than simply splitting by list order.

## 7. Quadratic Split: Choosing Two Seeds

Quadratic split is a classic heuristic for picking two initial entries for the two groups. The idea is to find the pair of MBRs that would create the most wasted empty space if merged together.

For two boxes A and B:

\[
waste(A,B)=area(MBR(A\cup B))-area(A)-area(B).
\]

Pick the pair with the largest waste as the two seeds. The two seeds initiate the two distinct groups.

Then repeat:

1. For each remaining entry, compute the enlargement if added to group 1 and to group 2.
2. Pick the entry with the largest absolute difference between the two enlargements.
3. Assign that entry to the group requiring smaller enlargement.
4. On ties, prefer the group with smaller area; if still tied, prefer the group with fewer entries.
5. If assigning all remaining entries to one group is needed just to reach the minimum entry count, assign all remaining entries to that group immediately.

### Intuitive Example

Suppose an entry X:

- Increases group A's MBR area by 2 units.
- Increases group B's MBR area by 30 units.

Putting X in group A bloats the bounding box much less. An entry with a large difference like X is assigned early because its preference is clear.

### Cost and Limitations

Quadratic split examines pairs of seeds, so seed selection costs O(M²). Distributing remaining entries also scales with the node's entry count. M is typically a small constant tied to page size, yet the split heuristic still affects write latency.

Quadratic split generally forms better groups than naive splitting, though it does not guarantee globally minimal overlap.

## 8. Linear Split and R*-Tree

R-trees have several split variants and grouping criteria.

### Linear Split

Linear split picks seeds by finding entries separated along an axis, typically based on normalized distances between bounds. It is fast and easy to implement, though group quality can suffer on complex data distributions.

### Quadratic Split

Quadratic split finds the seed pair with the largest dead space if combined. It inspects more pairs and usually uses more CPU than linear split.

### R*-Tree

The R*-tree improves quality by considering multiple criteria:

- **Margin:** total perimeter length of the MBR.
- **Overlap:** intersection area among sibling MBRs.
- **Area:** area of the MBR.

When choosing a subtree near leaves, an R*-tree may prioritize overlap enlargement first, because overlap forces queries down multiple branches. When splitting, the algorithm evaluates distributions by margin, overlap, and area.

An R*-tree also uses **forced reinsertion**: on certain non-root overflows, it removes some entries farthest from the node center and reinserts them from the root. This can improve global grouping without splitting immediately.

R*-trees usually reduce the number of nodes queries must visit, at the cost of extra work during insertion and splitting. No heuristic is optimal for every data distribution.

## 9. Range Queries

Given query region Q. Start at the root:

1. Check each entry's MBR.
2. If the MBR does not intersect Q, skip that entry.
3. If the entry points to a child node and its MBR intersects Q, descend into the child node.
4. If the entry is leaf data and its MBR intersects Q, add the object to the candidate list.
5. If exact geometry is required, verify each candidate using the geometry predicate.

Pseudocode:

~~~text
search(node, Q):
    results = []
    for entry in node.entries:
        if not intersects(entry.mbr, Q):
            continue

        if node is leaf:
            results.append(entry.object_id)
        else:
            results.extend(search(entry.child, Q))

    return results
~~~

### Example

A query Q lies only in the left region:

~~~text
             ROOT
           /      \
       MBR A      MBR B
        / \        / \
       ... ...   ... ...

Q intersects MBR A but not MBR B
=> traverse only branch A
~~~

If Q intersects both MBR A and MBR B, both must be traversed. That is why overlap between sibling MBRs matters.

### Point Query

A point query p can be represented as a degenerate box:

\[
Q=[x,y,x,y].
\]

Traverse MBRs containing that point. If the underlying object is a polygon, checking whether the point truly lies inside the polygon is still required after the MBR step.

## 10. MBR Filtering and Exact Geometric Checks

R-trees typically run in two phases:

1. **Filter:** use MBRs to rapidly discard objects guaranteed to be irrelevant.
2. **Refine:** check true geometry on the remaining candidates.

For instance, two curves may have intersecting MBRs while the actual curves do not touch. An MBR query returns candidates; exact checks determine the geometric relationship.

### False Positive

An object is a false positive if its MBR intersects Q while its true geometry does not intersect Q.

False positives do not lose valid results, but they increase the number of refine checks.

### False Negative

If MBRs truly enclose entire objects and MBR intersection checks are correct, the filter step must never miss an object that truly intersects Q. False negatives typically arise only when MBRs are miscomputed, coordinate systems are inconsistent, or endpoint rules are misapplied.

### Measuring Index Quality

Practical metrics include:

- Number of nodes visited per query.
- Number of MBRs checked.
- Number of candidates at leaves.
- Number of exact geometric results.
- False positive rate.
- Number of disk page reads or cache misses.

Tree height alone is insufficient to evaluate R-tree quality.

## 11. Deleting and Updating Objects

Deleting an object typically involves:

1. Locate the data entry by ID or MBR.
2. Remove the entry from the leaf node.
3. If a non-root node drops below m entries, remove that node from its parent.
4. Collect remaining entries of removed nodes to reinsert from the root.
5. Update MBRs of remaining ancestors.
6. If the root has only one child left, replace the root with that child.

Removing underfull nodes and reinserting their entries is called **condense tree**.

### Updating Geometry

If a geometry changes position or size, its old MBR is no longer accurate. A simple and safe approach is to delete the old entry and insert the new MBR. Some systems optimize in-place updates if the new MBR stays within the old MBR, while ensuring all tree invariants hold.

### Why Not Update Only the Leaf MBR?

A parent node's MBR is the union of its children's MBRs. If an object expands beyond its current parent box, all ancestors must be expanded. If an object shrinks or is deleted, parent MBRs may need recomputation to shrink; keeping stale wider boxes preserves correctness yet increases false positives.

## 12. Time and Space Complexity

Let:

- n be the number of objects.
- M be the maximum entries per node.
- m be the minimum entries per non-root node.
- h be tree height.
- v be the number of nodes actually visited in a query.
- k be the number of candidates or returned results.

Because the tree is height-balanced and each non-root node has at least m entries, height scales as:

\[
h=O(\log_m n).
\]

### Typical Costs

| Operation | Cost |
| --- | --- |
| Range / point query | Depends on number of nodes intersecting query; often near O(log n + k) on well-distributed data |
| Insert | Follows one path down and may split upward; often near O(log n) for fixed M |
| Delete | Locate entry, condense tree, and possibly reinsert; often near O(log n) for search path plus cost of handling evicted entries |
| Traverse all objects | O(n) |
| Space | O(n) data entries and child entries |

The "typical" bounds above depend on data distribution and grouping quality, not a worst-case guarantee for spatial queries.

### Query Worst-Case

If MBRs of many nodes overlap widely, even a small query may intersect very many MBRs. Then the tree must traverse many branches, or even nearly the entire tree:

\[
T_{\text{query}}=O(n)
\]

in the worst case, excluding exact geometric check cost.

An R-tree guarantees balanced tree height, but does not guarantee disjoint sibling MBRs. Thus it has no worst-case logarithmic guarantee for arbitrary range queries.

### How Does Fanout M Affect Performance?

- Large M: fewer levels, but more MBRs to check per node and potentially costlier splits.
- Small M: more levels and more node accesses, but fewer entries per node.
- M is typically chosen according to page/cache size and entry size (MBR + pointer/ID).

In databases, a node is usually sized to fit a disk page or an appropriately sized memory block.

## 13. Illustrative Python Implementation: 2D R-Tree

The example below implements a small R-tree for 2D rectangles:

- Nodes hold at most M entries.
- Subtrees are chosen by minimal area enlargement.
- On overflow, quadratic split is used.
- Supports insert and range search over MBRs.
- Each leaf entry returns an object ID.

This is an educational version illustrating grouping and overlap; it omits deletion, condense tree, R*-reinsertion, disk persistence, and page-layout optimization.

~~~python
from dataclasses import dataclass, field
from math import ceil


Box = tuple[float, float, float, float]


def area(box: Box) -> float:
    xmin, ymin, xmax, ymax = box
    return max(0.0, xmax - xmin) * max(0.0, ymax - ymin)


def union(a: Box, b: Box) -> Box:
    return (
        min(a[0], b[0]),
        min(a[1], b[1]),
        max(a[2], b[2]),
        max(a[3], b[3]),
    )


def intersects(a: Box, b: Box) -> bool:
    # Closed boxes: touching edges/corners count as intersecting.
    return (
        a[0] <= b[2] and b[0] <= a[2]
        and a[1] <= b[3] and b[1] <= a[3]
    )


def enlargement(current: Box, added: Box) -> float:
    return area(union(current, added)) - area(current)


@dataclass
class Entry:
    box: Box
    child: object


@dataclass
class Node:
    leaf: bool
    entries: list[Entry] = field(default_factory=list)


class RTree:
    def __init__(self, max_entries=4, min_fill=0.4):
        if max_entries < 3:
            raise ValueError("max_entries must be >= 3")
        if not 0 < min_fill <= 0.5:
            raise ValueError("min_fill must lie in (0, 0.5]")

        self.max_entries = max_entries
        self.min_entries = max(2, ceil(max_entries * min_fill))
        if 2 * self.min_entries > max_entries + 1:
            raise ValueError("min_fill prevents valid split partitioning")

        self.root = Node(leaf=True)
        self.size = 0

    @staticmethod
    def _mbr(entries):
        if not entries:
            raise ValueError("cannot compute MBR of an empty group")
        result = entries[0].box
        for entry in entries[1:]:
            result = union(result, entry.box)
        return result

    @staticmethod
    def _validate_box(box):
        xmin, ymin, xmax, ymax = box
        if xmin > xmax or ymin > ymax:
            raise ValueError("min coordinate must be <= max coordinate")

    def _choose_child(self, node, box):
        # Pick smallest enlargement; break ties by area then entry count.
        return min(
            range(len(node.entries)),
            key=lambda i: (
                enlargement(node.entries[i].box, box),
                area(node.entries[i].box),
                len(node.entries[i].child.entries),
            ),
        )

    def _quadratic_split(self, node):
        entries = list(node.entries)
        best_pair = None
        best_waste = float("-inf")

        for i in range(len(entries)):
            for j in range(i + 1, len(entries)):
                waste = (
                    area(union(entries[i].box, entries[j].box))
                    - area(entries[i].box)
                    - area(entries[j].box)
                )
                if waste > best_waste:
                    best_waste = waste
                    best_pair = (i, j)

        i, j = best_pair
        group_a = [entries[i]]
        group_b = [entries[j]]
        remaining = [
            entry for index, entry in enumerate(entries)
            if index not in (i, j)
        ]

        while remaining:
            if len(group_a) + len(remaining) == self.min_entries:
                group_a.extend(remaining)
                break
            if len(group_b) + len(remaining) == self.min_entries:
                group_b.extend(remaining)
                break

            box_a = self._mbr(group_a)
            box_b = self._mbr(group_b)

            # Pick entry with largest enlargement difference.
            selected_index = max(
                range(len(remaining)),
                key=lambda index: abs(
                    enlargement(box_a, remaining[index].box)
                    - enlargement(box_b, remaining[index].box)
                ),
            )
            entry = remaining.pop(selected_index)
            grow_a = enlargement(box_a, entry.box)
            grow_b = enlargement(box_b, entry.box)

            if grow_a < grow_b:
                group_a.append(entry)
            elif grow_b < grow_a:
                group_b.append(entry)
            elif area(box_a) < area(box_b):
                group_a.append(entry)
            elif area(box_b) < area(box_a):
                group_b.append(entry)
            elif len(group_a) <= len(group_b):
                group_a.append(entry)
            else:
                group_b.append(entry)

        node.entries = group_a
        sibling = Node(leaf=node.leaf, entries=group_b)
        return sibling

    def _insert(self, node, box, object_id):
        if node.leaf:
            node.entries.append(Entry(box, object_id))
        else:
            index = self._choose_child(node, box)
            child = node.entries[index].child
            sibling = self._insert(child, box, object_id)

            node.entries[index].box = self._mbr(child.entries)
            if sibling is not None:
                node.entries.append(
                    Entry(self._mbr(sibling.entries), sibling)
                )

        if len(node.entries) > self.max_entries:
            return self._quadratic_split(node)
        return None

    def insert(self, box, object_id):
        self._validate_box(box)
        sibling = self._insert(self.root, box, object_id)
        if sibling is not None:
            old_root = self.root
            self.root = Node(
                leaf=False,
                entries=[
                    Entry(self._mbr(old_root.entries), old_root),
                    Entry(self._mbr(sibling.entries), sibling),
                ],
            )
        self.size += 1

    def search(self, query_box):
        self._validate_box(query_box)
        results = []

        def visit(node):
            for entry in node.entries:
                if not intersects(entry.box, query_box):
                    continue
                if node.leaf:
                    results.append(entry.child)
                else:
                    visit(entry.child)

        visit(self.root)
        return results


index = RTree(max_entries=4, min_fill=0.4)
index.insert((0, 0, 2, 2), "A")
index.insert((1, 1, 4, 4), "B")
index.insert((8, 8, 10, 10), "C")
index.insert((9, 0, 11, 2), "D")
index.insert((3, 3, 5, 5), "E")
index.insert((20, 20, 22, 22), "F")

assert set(index.search((1.5, 1.5, 3.5, 3.5))) == {"A", "B", "E"}
assert set(index.search((19, 19, 21, 21))) == {"F"}
assert index.size == 6
~~~

### Reading Key Parts

- `union()` forms the smallest MBR enclosing two boxes.
- `enlargement()` measures the area increase required to add a box to a group.
- `_choose_child()` selects the branch with the smallest enlargement.
- `_quadratic_split()` selects two seeds with high dead space, then distributes remaining entries.
- `_insert()` descends one branch, updates parent MBRs, and propagates sibling splits upward.
- `search()` descends only into entries whose MBRs intersect the query.

The code uses `min_fill` to determine minimum occupancy and verifies that M+1 entries can be split into two groups. This example uses M=4 for illustration; production systems usually pick M based on page size and entry size.

## 14. Common Mistakes and Improvements

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Assuming sibling MBRs are always disjoint | Missing branches to query or underestimating cost | Allow and check every branch whose MBR intersects query |
| Confusing intersecting MBRs with intersecting true geometry | Wrong application-level results | Use MBRs to filter, then refine with true geometry |
| Minimizing area while ignoring overlap | Range queries may have to visit many branches | Evaluate overlap, margin, and area; consider R*-tree |
| Splitting without enforcing min occupancy | Overly sparse nodes, poor tree efficiency, or broken invariants | Force groups to reach m entries before free assignment |
| Inserting without updating ancestor MBRs | Queries may miss new objects | Update MBRs from leaf up to root |
| Splitting a node without updating parent | Tree structure and MBRs diverge | Add entry for sibling and propagate split |
| Deleting without condensing the tree | Underfull nodes and stale MBRs linger | Evict underflow nodes, reinsert entries, and shrink root |
| Using inconsistent coordinates or units | MBRs and queries are incomparable | Normalize coordinate system, units, and boundary rules |
| Measuring only tree height | Hides cost caused by overlap | Measure visited nodes, candidates, and false positives |
| Using R-trees for very high dimensions without measuring | Heavy MBR overlap, weak pruning | Evaluate dimensionality; consider specialized indexes |

### Directions for Improvement

- **Bulk loading:** if initial data is already available, sorting and grouping spatially then building level by level can yield a better structure than inserting one by one.
- **STR (Sort-Tile-Recursive):** partitions data into slices along one or more axes and packs nodes with high occupancy; commonly used when building static R-trees.
- **R*-tree:** optimizes overlap and margin better than basic heuristics, at higher write cost.
- **Workload monitoring:** use a representative query set to measure visited nodes and false positives before changing heuristics.

## 15. Self-Check Exercises

### Exercise 1 — MBR

Three boxes have x intervals [1,3], [2,6], [5,8] and y intervals [0,2], [1,4], [3,7]. What is the MBR enclosing all three boxes?

**Answer:** [1,0,8,7], taking the min of lower bounds and max of upper bounds along each axis.

### Exercise 2 — Intersection Check

Do two closed boxes A=[0,0,4,4] and B=[4,2,7,5] intersect?

**Answer:** Yes, they touch along boundary segment x=4, y in [2,4].

### Exercise 3 — Choosing a Subtree

Group A requires an area increase of 8 to enclose a new box; group B requires an increase of 3. Under the basic enlargement heuristic, which group is chosen?

**Answer:** Group B because its area enlargement is smaller.

### Exercise 4 — Split Objective

A node has M=5 maximum entries and just received a sixth entry. Why is a split needed?

**Answer:** The node has 6 entries, exceeding capacity 5. It must be split into two nodes while ensuring each meets minimum occupancy.

### Exercise 5 — Quadratic Seeds

In quadratic split, why pick the seed pair with the largest waste?

**Answer:** Merging that pair into one group creates lots of empty space; separating them into two seeds avoids groups with bloated bounding boxes.

### Exercise 6 — Overlap in Internal Nodes

Query Q intersects the MBRs of two child nodes A and B. Can the R-tree skip either branch?

**Answer:** Neither branch can be discarded based on MBR alone; both must be searched because each may contain matching objects.

### Exercise 7 — False Positive

A polygon's MBR intersects the query while the true polygon does not. What kind of result is this?

**Answer:** A false positive in the filter phase. Refinement via an exact geometric check is needed.

### Exercise 8 — Height

If every node has at least m entries and there are n objects, how does R-tree height scale?

**Answer:** O(log_m n), because the tree is height-balanced and every non-root node has minimum occupancy m.

### Exercise 9 — Worst-Case

Why can a range query on an R-tree still cost O(n)?

**Answer:** Many sibling MBRs may overlap with the query, forcing the algorithm to visit nearly every branch despite logarithmic tree height.

### Exercise 10 — Deletion

When deletion leaves a non-root node with fewer than m entries, what does condense tree do?

**Answer:** Removes the underfull node from its parent, collects its remaining entries to reinsert from the root, updates MBRs, and possibly shrinks the root.

### Exercise 11 — R-Tree and R*-Tree

Besides area enlargement, what additional criteria does an R*-tree typically optimize?

**Answer:** Overlap, margin, and area; some operations also use forced reinsertion to improve grouping.

### Exercise 12 — Choosing a Structure

A map has millions of polygons, requires frequent range queries, and data changes over time. Why is an R-tree a reasonable choice, and what step is still needed after querying?

**Answer:** An R-tree groups MBRs to prune irrelevant regions and supports dynamic updates. After collecting candidates whose MBRs intersect the query, an exact intersection check on original geometries is needed to eliminate false positives.

---

**Key Takeaways:** An R-tree groups spatial objects using MBRs and organizes those groups into a height-balanced multi-way tree. On insertion, pick the branch with small area enlargement; when a node fills, split into two groups and update parent MBRs. Queries descend only into branches whose MBRs intersect the search region, yet sibling MBRs can overlap so a query may visit multiple branches; the worst case can still be O(n). MBRs are a candidate filter, not a replacement for exact geometric checks. Grouping quality, overlap, margin, fanout, and workload determine real-world performance.
