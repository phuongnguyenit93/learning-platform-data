# Insertion, Node Splitting, and the Impact of Overlap in R-Trees

An **R-tree** is a tree-based spatial index structure used to quickly find objects whose position or geometry is near a query region. Each entry in the tree stores an **MBR** (*Minimum Bounding Rectangle*) enclosing the object or an entire subtree. When inserting an object, the R-tree selects a leaf to expand, updates MBRs along the path, and splits nodes if capacity is exceeded. The quality of leaf selection and node splitting directly affects **overlap between MBRs**: the greater the overlapping region, the more branches a query must descend.

This lesson belongs to the **Spatial Indexes** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. We will construct the R-tree structure from MBRs, trace insertion and split propagation, analyze Linear Split, Quadratic Split, and R*-tree heuristics, and implement rectangle metrics along with Quadratic Split in Python. The focus is on understanding why reducing enlargement area and overlap can make queries faster, while recognizing that R-trees rely on heuristics so actual performance depends on data distribution.

## 1. The Spatial Indexing Problem

A map database can store millions of objects:

- Locations of stores, bus stops, or ATMs.
- Geometries of land parcels, buildings, and administrative areas.
- Roads, coverage zones, or flood zones.
- Objects in 2D games or simulation systems.

A query might ask:

- Which stores lie inside a map region?
- Which geometries intersect a planning zone?
- Does any object contain a clicked point?
- Which regions are near an area of interest?

If every object is scanned sequentially, a query requires O(N) geometric checks for N objects. An R-tree builds a hierarchical index to eliminate groups of objects outside the query region early.

## 2. MBR – Minimum Bounding Rectangle

In a 2D R-tree, an axis-aligned rectangle is represented by:

\[
R=(x_{min},y_{min},x_{max},y_{max}).
\]

The MBR of an object is the smallest axis-aligned rectangle enclosing the entire object. The object may be a point, polyline, polygon, or complex geometry.

Example:

~~~text
Polygon object:

       /------\
      /        \
     |          |
      \        /
       \------/

MBR:
   +-------------+
   |  /------\   |
   | /        \  |
   ||          | |
   | \        /  |
   |  \------/   |
   +-------------+
~~~

An R-tree tests MBRs first because intersection between two rectangles is much cheaper than exact intersection between two complex polygons. An MBR is a candidate filter; after finding objects whose MBRs intersect the query region, the system may need to check true geometry to eliminate false positives.

## 3. Structure of R-Tree Nodes

An R-tree has two types of nodes:

- **Leaf node:** contains entries pointing to data objects; each entry stores the object's MBR.
- **Internal node:** contains entries pointing to child nodes; each entry stores an MBR covering that entire child node.

~~~text
                       Root
                    /        \
               MBR Region A   MBR Region B
                 /   \         /   \
              Leaf  Leaf     Leaf  Leaf
               |     |        |     |
             Obj... Obj...   Obj... Obj...
~~~

Each entry in a node can be viewed as a pair (MBR, pointer). At a leaf node, the pointer leads to the object. At an internal node, the pointer leads to a child node.

An R-tree maintains these properties:

1. Every data object appears in exactly one leaf entry (in the basic model).
2. The MBR of each internal entry covers all MBRs in its corresponding child node.
3. All leaf nodes sit at the same depth.
4. Each node holds at most M entries; non-root nodes typically hold at least m entries.
5. The root has an exception rule: a leaf root may hold fewer entries; an internal root usually needs at least two children.

The minimum count is typically chosen so that `2m <= M+1`, allowing an overflowing node with M+1 entries to split into two nodes that each still satisfy at least m entries.

## 4. Why Are MBRs Needed at Every Level?

The MBR of an internal node is the smallest rectangle enclosing all child MBRs:

\[
MBR(parent)=cover(MBR(child_1),\ldots,MBR(child_k)).
\]

This is not an exact geometric union; it is the minimum enclosing rectangle of the child rectangles.

Example:

~~~text
Two child MBRs:

 A: (1, 2) -------- (4, 5)
 B:       (3, 1) -------- (7, 4)

Parent MBR:
 (1, 1) ---------------- (7, 5)
~~~

When querying, if the parent MBR does not intersect the search region, the entire subtree underneath can be skipped. If the parent MBR intersects the search region, we must inspect child entries; therefore, wider MBRs or heavy overlap with sibling MBRs mean fewer branches can be pruned early.

## 5. Area, Union, and MBR Enlargement

For a 2D rectangle:

\[
area(R)=(x_{max}-x_{min})(y_{max}-y_{min}).
\]

The MBR enclosing two rectangles A and B has coordinates:

\[
union(A,B)=
(\min x_{min},\min y_{min},\max x_{max},\max y_{max}).
\]

When considering adding a new entry R to a node with current MBR E, the enlargement area is:

\[
enlargement(E,R)=area(union(E,R))-area(E).
\]

This is the extra area the MBR must grow by to cover R. If R already lies inside E, enlargement equals 0.

Example:

~~~text
Current MBR E: [0,0] to [4,4], area = 16
New entry R:   [3,3] to [6,5]

union(E,R):    [0,0] to [6,5], area = 30
enlargement = 30 - 16 = 14
~~~

When choosing a leaf, the basic heuristic prefers the node with the smallest enlargement. This generally curbs MBR bloat.

## 6. Overlap Between Two MBRs

Two rectangles A and B have an intersection with width and height:

\[
w=\max(0,\min(x^A_{max},x^B_{max})-\max(x^A_{min},x^B_{min}))
\]

\[
h=\max(0,\min(y^A_{max},y^B_{max})-\max(y^A_{min},y^B_{min})).
\]

The area of the intersection is:

\[
overlap(A,B)=w\cdot h.
\]

If two rectangles touch only at an edge or corner, overlap area is 0. Some applications need to distinguish geometric intersection from positive-area intersection; use a consistent convention for intersection checks.

**Overlap** is the shared area between sibling MBRs. If the MBRs of two child nodes overlap, a query entering the intersection region may have to visit both branches.

~~~text
Low overlap:                 High overlap:

+------+  +------+            +----------+
|  A   |  |  B   |            |  A   +---+|
+------+  +------+            |      | B ||
                              +------+---+
~~~

MBR area and overlap are two distinct criteria:

- Small area keeps enclosing regions compact.
- Small overlap reduces how many branches must be traversed simultaneously.
- Two MBRs can each have small area yet still overlap heavily if placed close together.

## 7. Procedure for Inserting an Object

Suppose we want to insert an object with MBR R. The basic procedure:

1. **ChooseLeaf:** from the root, select a path down to a leaf node.
2. **Insert entry:** add entry (R, object pointer) to the leaf.
3. **Handle overflow:** if the entry count exceeds M, split the node into two nodes.
4. **AdjustTree:** update the parent's MBR; if the parent overflows, keep splitting upward.
5. **Grow root:** if the old root splits, create a new root with two entries pointing to the two resulting nodes.

~~~text
Insert new MBR
     |
     v
 ChooseLeaf
     |
     v
Add to leaf node
     |
     v
Exceeds capacity?
   /       \
 No         Yes
  |          |
  v          v
Update     Split node
parent MBR    |
  |           v
  +------> AdjustTree
               |
         Root overflow?
           /     \
         Yes      No
          |        |
       New root   Done
~~~

Insertion is not merely appending an entry to a leaf. It can expand the MBRs of all ancestors and trigger a chain of splits propagating up to the root.

## 8. ChooseLeaf: Which Branch to Pick?

For each child entry with MBR E, compute the enlargement when adding the new MBR R. Basic heuristic:

1. Choose the entry with the smallest enlargement.
2. On ties, choose the entry with the smaller current area.
3. If still tied, choose the node with fewer entries or apply another deterministic rule.

~~~text
New entry R
    |
    +---- Candidate A: enlargement = 12, area = 50
    |
    +---- Candidate B: enlargement =  4, area = 80
    |
    +---- Candidate C: enlargement =  4, area = 30

Choose C:
smallest enlargement, then smallest area among tied candidates.
~~~

The goal is to pick the subtree whose coverage of the new object increases area the least. However, this heuristic looks only at one branch's enlargement at the current moment; it does not guarantee reducing global overlap.

## 9. ChooseLeaf and MBR Update Pseudocode

~~~python
def choose_leaf(root, new_mbr):
    node = root

    while not node.is_leaf:
        # Each entry has an MBR and a pointer to child.
        entry = min(
            node.entries,
            key=lambda item: (
                area(union_rect(item.mbr, new_mbr)) - area(item.mbr),
                area(item.mbr),
            ),
        )
        node = entry.child

    return node
~~~

This is illustrative pseudocode. A real implementation needs to define the Node class, handle an empty root, check capacity, update MBRs after insertion, and propagate splits.

When a child node changes, the MBR of the parent entry pointing to it must be replaced with the child node's new MBR. If the new MBR still lies inside the old MBR, keeping the old MBR is possible but makes it looser; updating tightly generally makes queries more efficient.

## 10. Overflow and Split Objectives

A node with capacity M overflows when receiving entry M+1. We must partition M+1 entries into two groups:

- Each group has at least m entries.
- Each group has at most M entries.
- Group MBRs accurately enclose the entries assigned to each group.
- Both groups should have small MBRs and minimal overlap.

Two geometric objectives are commonly considered:

1. **Dead space / area:** avoid creating MBRs that enclose excessive empty space.
2. **Overlap:** avoid excessive intersection between the MBRs of the two resulting nodes.

A good split lowers future query costs. A poor split can leave one branch representing a huge region that intersects many query areas.

## 11. Linear Split

Linear Split chooses two seeds using a separation metric along each dimension:

1. Along each axis x and y, find the rectangle with the greatest low edge and the rectangle with the smallest high edge.
2. Measure the separation distance between those two extremes.
3. Normalize by the total width of the domain along the corresponding axis.
4. Pick the axis with the largest normalized separation.
5. Select those two extreme entries as seeds for the two groups.
6. Distribute remaining entries using enlargement/area heuristics while enforcing min fill.

The advantage of Linear Split is speed, typically O(M) in node entry count for fixed dimensionality. The disadvantage is that the seeds may not yield the best partition in terms of area or overlap.

## 12. Quadratic Split: Choosing the Most Wasteful Pair of Seeds

Quadratic Split finds the pair of entries that, if placed together in one group, would create the most wasted bounding area.

For two MBRs A and B, define waste:

\[
waste(A,B)=area(union(A,B))-area(A)-area(B).
\]

The pair with the largest waste is chosen as the two initial seeds.

~~~text
Seeds A and B:

   +---+                 +---+
   | A |                 | B |
   +---+                 +---+
        \               /
         \             /
          +-----------+
          MBR covering A and B

Empty space inside the enclosing MBR is dead space.
~~~

After selecting seeds, the algorithm distributes each remaining entry into the better-fitting group.

## 13. PickNext and Distribution Rules in Quadratic Split

For each unassigned entry E, compute:

- d1: enlargement if E is added to group 1.
- d2: enlargement if E is added to group 2.

Select the entry with the largest difference:

\[
|d1-d2|.
\]

This entry has the clearest preference between groups. Then:

1. Assign E to the group with the smaller enlargement.
2. On ties, choose the group whose MBR has smaller area.
3. If still tied, choose the group with fewer entries.
4. If still tied, use a deterministic rule for reproducible results.

Before each selection step, check the min fill constraint. If the number of remaining entries is just enough for one group to reach m, all remaining entries must be assigned to that group.

## 14. Implementing MBR Metrics and Quadratic Split in Python

The code below represents MBRs as tuples `(xmin, ymin, xmax, ymax)`. Each entry has the form `(mbr, payload)`. The split function returns two lists of entries; it is not a complete R-tree because parent creation and split propagation belong to the insertion procedure.

~~~python
from itertools import combinations


def validate_rect(rect):
    xmin, ymin, xmax, ymax = rect
    if xmin > xmax or ymin > ymax:
        raise ValueError("invalid MBR")


def area(rect):
    validate_rect(rect)
    xmin, ymin, xmax, ymax = rect
    return (xmax - xmin) * (ymax - ymin)


def union_rect(a, b):
    validate_rect(a)
    validate_rect(b)
    return (
        min(a[0], b[0]),
        min(a[1], b[1]),
        max(a[2], b[2]),
        max(a[3], b[3]),
    )


def cover_rect(rectangles):
    rectangles = list(rectangles)
    if not rectangles:
        raise ValueError("at least one rectangle is required")

    result = rectangles[0]
    for rect in rectangles[1:]:
        result = union_rect(result, rect)
    return result


def enlargement(current_mbr, candidate_mbr):
    return area(union_rect(current_mbr, candidate_mbr)) - area(current_mbr)


def overlap_area(a, b):
    validate_rect(a)
    validate_rect(b)
    width = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    height = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    return width * height


def quadratic_split(entries, min_entries):
    """Partition entries[(mbr, payload), ...] using Quadratic Split."""
    entries = list(entries)
    count_entries = len(entries)

    if min_entries < 1:
        raise ValueError("min_entries must be >= 1")
    if count_entries < 2 * min_entries:
        raise ValueError("not enough entries to satisfy min fill for two groups")
    if count_entries < 2:
        raise ValueError("at least two entries are required")

    # PickSeeds: choose the pair with the largest waste.
    best_pair = None
    best_waste = float("-inf")

    for i, j in combinations(range(count_entries), 2):
        rect_i = entries[i][0]
        rect_j = entries[j][0]
        waste = (
            area(union_rect(rect_i, rect_j))
            - area(rect_i)
            - area(rect_j)
        )
        if waste > best_waste:
            best_waste = waste
            best_pair = (i, j)

    first_index, second_index = best_pair
    group_a = [entries[first_index]]
    group_b = [entries[second_index]]
    remaining = [
        entry
        for i, entry in enumerate(entries)
        if i not in best_pair
    ]

    mbr_a = group_a[0][0]
    mbr_b = group_b[0][0]

    while remaining:
        # If one group can only reach min fill by taking all
        # remaining entries, assign all remaining entries to that group.
        if len(group_a) + len(remaining) == min_entries:
            group_a.extend(remaining)
            break
        if len(group_b) + len(remaining) == min_entries:
            group_b.extend(remaining)
            break

        # PickNext: entry with the largest enlargement difference.
        best_position = 0
        best_difference = float("-inf")
        best_enlargements = None

        for position, entry in enumerate(remaining):
            rect = entry[0]
            grow_a = enlargement(mbr_a, rect)
            grow_b = enlargement(mbr_b, rect)
            difference = abs(grow_a - grow_b)

            if difference > best_difference:
                best_difference = difference
                best_position = position
                best_enlargements = (grow_a, grow_b)

        entry = remaining.pop(best_position)
        grow_a, grow_b = best_enlargements

        if grow_a < grow_b:
            choose_a = True
        elif grow_b < grow_a:
            choose_a = False
        elif area(mbr_a) < area(mbr_b):
            choose_a = True
        elif area(mbr_b) < area(mbr_a):
            choose_a = False
        elif len(group_a) <= len(group_b):
            choose_a = True
        else:
            choose_a = False

        if choose_a:
            group_a.append(entry)
            mbr_a = union_rect(mbr_a, entry[0])
        else:
            group_b.append(entry)
            mbr_b = union_rect(mbr_b, entry[0])

    return group_a, group_b


rectangles = [
    ((0, 0, 2, 2), "A"),
    ((1, 1, 3, 3), "B"),
    ((8, 0, 10, 2), "C"),
    ((9, 1, 11, 3), "D"),
    ((4, 7, 5, 8), "E"),
]

assert area((0, 0, 2, 3)) == 6
assert enlargement((0, 0, 2, 2), (3, 0, 4, 2)) == 4
assert overlap_area((0, 0, 3, 3), (2, 2, 4, 4)) == 1

left_group, right_group = quadratic_split(rectangles, min_entries=2)
assert len(left_group) >= 2
assert len(right_group) >= 2
assert len(left_group) + len(right_group) == len(rectangles)
assert {entry[1] for entry in left_group + right_group} == {
    "A", "B", "C", "D", "E"
}
~~~

With K entries in an overflowing node, checking every seed pair takes O(K²). Each PickNext round may scan remaining entries and compute enlargements, so total cost remains O(K²) for fixed dimensionality. K is typically M+1 and bounded by node capacity.

## 15. AdjustTree and Split Propagation to the Root

After a leaf is split into two nodes:

1. Update the MBR of the parent entry pointing to the old leaf.
2. Add a new entry pointing to the newly created leaf.
3. If the parent does not overflow, keep updating MBRs up through ancestors.
4. If the parent overflows, split the parent into two nodes and keep propagating the two new entries upward.
5. If a split reaches the root, create a new root with two entries pointing to the two resulting nodes.

~~~text
Before split:

             Parent
            /      \
        Leaf A    Leaf B

Leaf A overflows and is split:

             Parent
           /    |     \
      Leaf A1 Leaf A2 Leaf B

If Parent overflows:

              New Root
              /     \
          Parent 1  Parent 2
~~~

The R-tree keeps all leaves at the same depth because a split replaces one node with two nodes at the same level; when the root splits, the new root adds one level for the entire tree.

## 16. R*-Tree: Optimizing Overlap More Carefully

The R*-tree is a variant that improves R-tree insertion and splitting heuristics. Key ideas include:

- When choosing a branch near leaves, consider **overlap enlargement with siblings** first, before enlargement and area.
- When splitting, choose the split axis based on the sum of margins across valid distributions.
- Along the chosen axis, pick the distribution with the smallest overlap; on ties, consider total area.
- Can use **forced reinsertion**: when a non-root node overflows for the first time at a level during an insertion, remove some entries farthest from the node center and reinsert them from the root. This redistributes entries instead of splitting immediately.

R*-trees typically produce indexes with better query quality than basic R-tree heuristics, especially when data is non-uniformly distributed or contains many overlapping rectangles. In return, insertion is more complex and can trigger extra reinsertion work.

### Overlap Enlargement During Branch Selection

For candidate E and new MBR R, compare the total overlap of E with sibling MBRs before and after expansion:

\[
\Delta overlap =
\sum_{S\ne E}overlap(union(E,R),S)
-\sum_{S\ne E}overlap(E,S).
\]

At the level just above leaves, the R*-tree prefers the candidate with small delta overlap; it then uses enlargement and area to break ties. The goal is to avoid creating extra intersections between leaf branches, where a range query might otherwise have to visit multiple subtrees.

Example pseudocode for this criterion:

~~~python
def overlap_enlargement(candidate_mbr, new_mbr, sibling_mbrs):
    before = sum(
        overlap_area(candidate_mbr, sibling)
        for sibling in sibling_mbrs
    )
    expanded = union_rect(candidate_mbr, new_mbr)
    after = sum(
        overlap_area(expanded, sibling)
        for sibling in sibling_mbrs
    )
    return after - before


def choose_subtree(entries, new_mbr, at_leaf_parent):
    # entries contains (mbr, child) pairs.
    def score(index):
        candidate_mbr = entries[index][0]
        grow = enlargement(candidate_mbr, new_mbr)
        siblings = [
            entry[0]
            for j, entry in enumerate(entries)
            if j != index
        ]
        if at_leaf_parent:
            return (
                overlap_enlargement(candidate_mbr, new_mbr, siblings),
                grow,
                area(candidate_mbr),
            )
        return (grow, area(candidate_mbr))

    return min(range(len(entries)), key=score)
~~~

This illustrates the branch-selection criterion; a complete R*-tree also requires margin- and overlap-based splitting along with forced reinsertion.

## 17. Why Does Overlap Affect the Number of Branches Searched?

A range query Q typically follows this rule:

1. Check whether Q intersects the MBR of the current entry.
2. If disjoint, skip the entire subtree.
3. If intersecting, descend into the child node.
4. At leaves, check object MBRs; exact geometric checks may follow.

If sibling MBRs do not overlap, a small query region typically intersects only one or a few branches. If MBRs overlap heavily, the same Q can intersect multiple parent entries and force the query to visit many branches.

~~~text
Low overlap:

      +------+  +------+
      |  A   |  |  B   |
      +------+  +------+
          Q
       +--+
       |Q |
       +--+

High overlap:

      +-------------+
      |   A     +---+--+
      |         |  B   |
      +---------+------+
             Q
          +------+
          |  Q   |
          +------+

Q may have to descend into both A and B.
~~~

Overlap is not the sole factor: MBR area, object shapes, query size, data distribution, and fanout all affect visited node counts. A good split heuristic reduces expected overlap, without guaranteeing that every query follows a single branch.

## 18. Complexity and Query Performance

Let N be the number of objects, M be the maximum entries per node, m be the minimum entries, and h be tree height.

| Operation | Typical Cost |
| --- | --- |
| Check whether one MBR intersects query | O(1) for fixed dimensionality |
| Scan entries in a node | O(M) |
| ChooseLeaf | O(Mh) |
| Linear Split of an overflowing node | O(M) for fixed dimensionality |
| Quadratic Split of an overflowing node | O(M²) |
| Update MBRs along path | O(Mh) if each node must be rescanned |
| Range query | Depends on number of nodes whose MBRs intersect query; worst-case O(N) |

With minimum fill m, height tends to be bounded by O(log_m N) (excluding the root). Insertion descends a single path to pick a leaf, then splits may propagate back up that path. For fixed M, insertion cost generally grows with tree height plus split costs across levels.

Never claim that all R-tree queries are O(log N). Because MBRs overlap, a range query may have to traverse multiple branches and in the worst case visit nearly the entire tree, O(N). In practice, MBR quality and overlap usually dictate performance more than a simple logarithmic formula.

R-trees are designed for paged indexes: M is typically chosen so a node fits in a storage page or block. High fanout reduces tree height and page reads, yet overly large entries or overly wide MBRs reduce branch-pruning effectiveness.

## 19. Common Mistakes and Verification

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Treating MBRs as exact object geometry | Many false positive candidates | Check true geometry in the final step |
| Minimizing area while ignoring overlap | Multiple query branches visited simultaneously | Monitor overlap among sibling MBRs |
| Choosing a leaf based solely on current area | New MBR may have to expand dramatically | Compare enlargement first, area second |
| Splitting without enforcing min fill | Sparse nodes, wasted pages, capacity imbalance | Check m and remaining-entry assignment condition |
| Not updating parent MBRs after splitting | Queries may miss objects | Propagate new MBRs up to the root |
| Forgetting to handle root split | Broken tree structure or lost branch | Create a new root with two child entries |
| Confusing overlap with enlargement | Wrong branch or split objective | Compute area enlargement and overlap area separately |
| Using Quadratic Split without checking min fill | One group may end up underfull | Force-assign remaining entries when needed |
| Assuming R-tree queries are always O(log N) | Overly optimistic performance estimates | Analyze overlap and O(N) worst case |
| Using coordinates from inconsistent reference systems | MBRs and queries are no longer in the same space | Normalize CRS before indexing |
| Ignoring elongated or very large geometries | Wide MBRs, high overlap | Choose an appropriate data strategy or index variant |

### Checklist After Every Insertion

1. Every leaf MBR accurately encloses its corresponding object.
2. Every internal MBR encloses all MBRs of its child node.
3. Every non-root node has an entry count in [m,M].
4. All leaves are at the same depth.
5. If the root split, the new root has two valid branches.
6. Every data entry appears exactly once.
7. Area, enlargement, and overlap calculations are non-negative when applied properly.
8. Range queries are cross-checked against sequential scans on small datasets.

## 20. Heuristic Selection Workflow and Self-Check Questions

When implementing or evaluating an R-tree:

1. **Define geometry:** points, segments, polygons, or multi-dimensional MBRs; standardize the coordinate system.
2. **Choose capacity:** pick M for page/node size and set a valid min fill m.
3. **Define MBRs:** guarantee parent MBRs always cover all child entries.
4. **Choose branches:** start with minimal enlargement; consider overlap enlargement near leaves like R*-tree.
5. **Choose split:** Linear Split for speed; Quadratic Split for a better dead-space heuristic; R*-tree for tighter overlap reduction.
6. **Propagate changes:** update parent MBRs, split overflowing nodes, and create a new root if needed.
7. **Measure quality:** track MBR areas, sibling overlap, visited nodes per query, and page reads.
8. **Test hard data:** clustered points, long thin rectangles, huge regions, grouped data, and varying query sizes.
9. **Compare with baseline:** run the same query set with sequential scan to confirm no results are missed.

### Self-Check Questions

1. What is an MBR and why does an R-tree use MBRs instead of checking true geometry at every level?
2. What kinds of entries do R-tree leaf nodes and internal nodes store?
3. Why must all leaf nodes lie at the same depth?
4. How are area(R) and enlargement(E,R) computed?
5. How does overlap between two MBRs differ from enlargement?
6. What basic criterion does ChooseLeaf use to select a branch?
7. What happens when a node receives its (M+1)-th entry?
8. What quantity does Quadratic Split's PickSeeds maximize?
9. Which difference does PickNext use to pick an unassigned entry?
10. Why must a split enforce min fill?
11. How does Linear Split pick seeds based on separation along dimensions?
12. At which step does R*-tree use overlap enlargement?
13. What is the purpose of forced reinsertion?
14. Why does high overlap force range queries to visit many branches?
15. Why can we not claim every R-tree query is O(log N)?

**Key Takeaways:** An R-tree stores MBRs at every level to eliminate subtrees that do not intersect the query region. On insertion, ChooseLeaf typically minimizes **area enlargement**; when a node overflows, splitting must satisfy min fill and try to minimize **dead space/overlap**. Linear Split is fast, Quadratic Split picks seeds by waste and distributes by enlargement difference, while R*-tree optimizes overlap more carefully and can perform forced reinsertion. The more MBRs overlap, the more easily queries must descend multiple branches; hence split quality is a crucial factor in R-tree performance.
