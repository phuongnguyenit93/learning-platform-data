# Dynamic Segment Trees for Large and Sparse Index Domains

A system may need to track visit counts by user ID from 0 to one billion, event counts by 64-bit timestamp, or scores across a very wide coordinate grid. Regular arrays must allocate space for the entire index domain, even if most positions are never used. A **dynamic segment tree** solves this by creating only the nodes needed when updates occur.

A dynamic segment tree is also known as an *implicit segment tree* or *sparse segment tree*. Each node represents a range of the index domain; its two children represent the left half and right half. If a region has no data and has never been updated, its corresponding node can remain unallocated and be interpreted as a range holding default values.

This lesson uses a dynamic segment tree supporting **range addition and range sum queries** over a large integer domain. The tree uses lazy propagation for O(log U) range updates, O(log U) sum queries, and allocates nodes only along required branches. Queries create no new nodes: when encountering an unallocated branch, the algorithm computes its contribution from inherited lazy values.

This lesson belongs to the **Range Queries** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations through **arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs**, focusing on invariants, operations, and time/space complexity to select appropriate structures. This lesson focuses on very large index domains where only a small portion is updated, on-demand node allocation, lazy propagation, memory analysis, and choosing between dynamic segment trees versus coordinate compression or other structures.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why arrays and fully allocated segment trees waste memory on large and sparse index domains.
2. Describe a dynamic segment tree via nodes representing nested intervals.
3. Use a half-open domain [lo, hi) to define ranges and halve the domain.
4. Implement a dynamic segment tree that allocates nodes only when an update visits that branch.
5. Use lazy propagation to support range addition and range sum queries.
6. Answer queries over unallocated branches without creating nodes.
7. Analyze O(log U) time and O(Q log U) space, where U is domain width and Q is the number of updates.
8. Distinguish dynamic segment trees from fully allocated segment trees, Fenwick trees, and coordinate compression.
9. Recognize when coordinate compression is simpler, and when real segment lengths must be preserved.
10. Choose a suitable structure for online updates on large coordinate domains.

## 2. Why Use a Dynamic Segment Tree?

### 2.1. Large Index Domain with Sparse Data

Suppose we need to store total events by integer ID from 0 to 1,000,000,000. Only a few thousand IDs actually appear.

Using an array of one billion elements allocates most memory for zero-valued slots. A regular fully allocated segment tree also has node count proportional to domain size:

\[
O(U)
\]

where U is the number of possible positions.

A dynamic segment tree creates nodes only along necessary paths. If Q positions are updated, the number of nodes is typically on the order of O(Q log U), rather than O(U).

### 2.2. Application Examples

- Event counters by 64-bit timestamp.
- Transaction counts by product code with a huge ID domain.
- Scores by coordinates in games or simulations.
- Frequency counters by large integer keys.
- Sum queries over time intervals updated online.
- Geometry problems, sweep-line algorithms, or coordinate processing on large domains.

The common trait is a very wide index domain where only a small fraction of regions is updated at any time.

### 2.3. Dynamic Segment Trees Do Not Shrink the Logical Domain

The tree still represents the entire domain [lo, hi). Logically, it does not discard unused indices; unallocated regions are interpreted as holding the default value.

For example, before any updates occur, root can be None. In the problem model, every element exists with value 0; in memory, no node needs to be created for individual elements yet.

## 3. Domain Model and Node Structure

### 3.1. Half-Open Domain [lo, hi)

This lesson uses the integer domain:

\[
[lo,hi)=\{lo,lo+1,\ldots,hi-1\}.
\]

Domain width:

\[
U=hi-lo.
\]

Initialization condition:

\[
lo<hi.
\]

Every range update or query must lie within the domain:

\[
lo\le L\le R\le hi.
\]

Range [L,R) has length R−L. A point update at index x corresponds to range [x,x+1).

The domain need not start at 0, nor does its width have to be a power of two. The tree halves via midpoint until reaching a segment of length 1.

### 3.2. What Does a Node Store?

In the range add/range sum example, each node stores:

- total: total value across the entire range managed by the node.
- lazy: addition value pending propagation down to both children.
- left: left child, possibly unallocated.
- right: right child, possibly unallocated.

If a node manages [a,b), the midpoint is:

\[
mid=a+\lfloor(b-a)/2\rfloor.
\]

The two children represent:

- Left child: [a, mid).
- Right child: [mid, b).

Every integer index in the parent's range belongs to exactly one of the two child ranges.

### 3.3. What Does an Unallocated Node Mean?

In this example, the initial value at every position is 0. Therefore:

- A None branch holds no dedicated updates.
- Without lazy tags from ancestors, the sum of that branch is 0.
- If an ancestor holds an unpushed lazy tag, the None branch still receives that addition at every position.

The third point is crucial. You cannot always treat a missing branch as having sum 0 if a parent node holds a pending lazy tag.

## 4. How the Tree Grows on Demand

### 4.1. Creating Only Paths to Updated Regions

Suppose the domain is [0,16) and we update point 13.

~~~text
[0,16)
       \
      [8,16)
          \
         [12,16)
             /
          [12,14)
              \
             [13,14)
~~~

Only nodes on the path to leaf [13,14) need to be created. Unrelated branches remain None.

If an update covers the entire [0,16), we only create root and store lazy at root; neither child needs to be created yet.

### 4.2. Halving Domains Without Powers of Two

For domain [0,10):

~~~text
             [0,10)
             /    \
         [0,5)   [5,10)
         /  \      /  \
      [0,2) [2,5) [5,7) [7,10)
~~~

Maximum depth remains O(log U), because each split roughly halves the range width.

### 4.3. Difference from Fully Allocated Segment Trees

A fully allocated segment tree preallocates nodes for the entire domain, including unused regions. A dynamic segment tree creates nodes only when an operation enters that region.

| Property | Full segment tree | Dynamic segment tree |
| --- | --- | --- |
| Index domain | Typically moderate | Can be huge |
| Initial nodes | Allocated for entire domain | Can be just root or no nodes |
| Memory | O(U) | Proportional to touched regions, typically O(Q log U) |
| Update/query | O(log U) | O(log U) |
| Unused regions | Still occupy space | Not allocated |
| Online updates | Yes | Yes |

Dynamic here refers to allocating structure at runtime and supporting updates. It does not mean the tree automatically preserves historical versions; persistence is a separate variant.

## 5. Lazy Propagation for Range Add and Range Sum

### 5.1. Two Operations

We support:

- range_add(L, R, delta): add delta to every element in [L,R).
- range_sum(L, R): return the sum of elements in [L,R).

If a node manages [a,b) and delta is added to the whole range, the sum increases by:

\[
delta\cdot(b-a).
\]

We update total immediately and add delta to lazy. No need to descend to both children yet.

### 5.2. Meaning of the Lazy Tag

The lazy tag indicates an addition already applied to the node's entire range that has not yet been reflected in its child nodes.

Example:

~~~text
Node [0,8):
total = 24
lazy  = 3

This means every position in [0,8) has had 3 added.
Total increased by 3 * 8 = 24.
~~~

The children may not exist yet or may not reflect this addition. When an update needs to descend into part of the range, we push lazy down to both children.

### 5.3. Pushing Lazy Down

If a node managing [a,b) has lazy = d and b−a > 1:

1. Create left and right children if they do not exist yet.
2. Add d × left range length to the left child's total.
3. Add d to the left child's lazy.
4. Do the same for the right child.
5. Reset the parent node's lazy to 0.

Afterward, both children fully reflect previous updates. We can proceed to update one branch without losing the effect of earlier additions.

## 6. Dynamic Segment Tree Implementation in Python

### 6.1. Node and DynamicSegmentTree Class

The implementation below uses a fixed integer domain [lo, hi), initial values of 0, and supports range add/range sum.

~~~python
class _Node:
    __slots__ = ("total", "lazy", "left", "right")

    def __init__(self):
        self.total = 0
        self.lazy = 0
        self.left = None
        self.right = None


class DynamicSegmentTree:
    def __init__(self, lo, hi):
        if not isinstance(lo, int) or not isinstance(hi, int):
            raise TypeError("lo and hi must be integers")
        if lo >= hi:
            raise ValueError("domain must satisfy lo < hi")

        self.lo = lo
        self.hi = hi
        self.root = None

    @staticmethod
    def _sum(node):
        return node.total if node is not None else 0

    @staticmethod
    def _apply(node, seg_lo, seg_hi, delta):
        node.total += delta * (seg_hi - seg_lo)
        node.lazy += delta

    def _push(self, node, seg_lo, seg_hi):
        if node.lazy == 0 or seg_hi - seg_lo == 1:
            return

        mid = (seg_lo + seg_hi) // 2

        if node.left is None:
            node.left = _Node()
        if node.right is None:
            node.right = _Node()

        self._apply(node.left, seg_lo, mid, node.lazy)
        self._apply(node.right, mid, seg_hi, node.lazy)

        node.lazy = 0

    def range_add(self, left, right, delta):
        self._check_range(left, right)

        if left == right or delta == 0:
            return

        self.root = self._range_add(
            self.root, self.lo, self.hi, left, right, delta
        )

    def _range_add(self, node, seg_lo, seg_hi, ql, qr, delta):
        if qr <= seg_lo or seg_hi <= ql:
            return node

        if node is None:
            node = _Node()

        if ql <= seg_lo and seg_hi <= qr:
            self._apply(node, seg_lo, seg_hi, delta)
            return node

        self._push(node, seg_lo, seg_hi)

        mid = (seg_lo + seg_hi) // 2

        node.left = self._range_add(
            node.left, seg_lo, mid, ql, qr, delta
        )
        node.right = self._range_add(
            node.right, mid, seg_hi, ql, qr, delta
        )

        node.total = self._sum(node.left) + self._sum(node.right)
        return node

    def range_sum(self, left, right):
        self._check_range(left, right)

        if left == right:
            return 0

        return self._range_sum(
            self.root, self.lo, self.hi, left, right, 0
        )

    def _range_sum(self, node, seg_lo, seg_hi, ql, qr, carry):
        overlap_lo = max(seg_lo, ql)
        overlap_hi = min(seg_hi, qr)

        if overlap_lo >= overlap_hi:
            return 0

        if node is None:
            # Unallocated branch inherits lazy from ancestors,
            # so every position has value carry.
            return carry * (overlap_hi - overlap_lo)

        if ql <= seg_lo and seg_hi <= qr:
            # node.total already includes this node's own lazy;
            # carry only holds unpushed lazy from ancestors.
            return node.total + carry * (seg_hi - seg_lo)

        carry += node.lazy
        mid = (seg_lo + seg_hi) // 2

        return (
            self._range_sum(
                node.left, seg_lo, mid, ql, qr, carry
            )
            + self._range_sum(
                node.right, mid, seg_hi, ql, qr, carry
            )
        )

    def point_add(self, index, delta):
        self._check_range(index, index + 1)
        self.range_add(index, index + 1, delta)

    def point_value(self, index):
        self._check_range(index, index + 1)
        return self.range_sum(index, index + 1)

    def point_set(self, index, value):
        self._check_range(index, index + 1)
        old_value = self.point_value(index)
        self.point_add(index, value - old_value)

    def _check_range(self, left, right):
        if not isinstance(left, int) or not isinstance(right, int):
            raise TypeError("query boundaries must be integers")
        if not self.lo <= left <= right <= self.hi:
            raise IndexError("range must lie within domain [lo, hi)")
~~~

### 6.2. Why Don't Queries Need to Create Nodes?

In _range_sum, if node is None, the algorithm returns:

\[
carry\times\text{overlap length}.
\]

carry is the sum of lazy tags from ancestors that have not been pushed down. Because an unallocated branch has no individual updates, every position in the branch has the default value plus carry.

Queries only read the tree. They do not call _push, create nodes, or mutate lazy tags. This ensures node count does not grow merely from many queries over untouched regions.

For instance, after adding 2 across the entire domain, root holds lazy = 2 while both children may still not exist. Querying the left half returns 2 times the left half's length without creating the left child.

~~~python
lazy_tree = DynamicSegmentTree(0, 16)
lazy_tree.range_add(0, 16, 2)

assert lazy_tree.root.left is None
assert lazy_tree.range_sum(0, 8) == 16
assert lazy_tree.root.left is None
~~~

### 6.3. Example on a One-Billion Index Domain

~~~python
tree = DynamicSegmentTree(0, 1_000_000_000)

tree.range_add(10, 20, 3)
tree.range_add(15, 25, 2)

assert tree.range_sum(10, 25) == 50
assert tree.range_sum(15, 20) == 25
assert tree.range_sum(0, 10) == 0

tree.point_set(17, 1)

assert tree.point_value(17) == 1
assert tree.range_sum(10, 25) == 46
assert tree.range_sum(0, 1_000_000_000) == 46
~~~

Explanation:

- First add 3 to 10 positions; sum increases by 30.
- Next add 2 to 10 positions; sum increases by another 20.
- Range [15,20) received both additions, so each position has value 5, total 25.
- point_set(17, 1) changes position 17 from 5 to 1; total domain sum drops by 4 to 46.

Even though the domain has one billion positions, operations create only the necessary nodes along branches covering the two updated ranges.

### 6.4. Point Updates and Point Assignment

- point_add(x, delta) is equivalent to range_add(x, x+1, delta).
- point_value(x) is equivalent to querying sum [x,x+1).
- point_set(x, value) reads the old value and adds the difference.

point_set uses two O(log U) operations, so it remains O(log U).

## 7. Invariants and Correctness

### 7.1. Node Sum Invariant

For a node managing [a,b), total always equals the sum of logical values at all positions in that range, including updates stored in lazy. When lazy has not been pushed down, the invariant is:

\[
node.total=sum(left)+sum(right)+node.lazy\cdot(b-a),
\]

where an unallocated child contributes 0 to the two child sums. After pushing lazy, the children receive the pending addition, the parent's lazy becomes 0, and the sum of the two children equals the parent's total.

### 7.2. Lazy Invariant

lazy = d means every position in the range managed by the node has received +d, while its child nodes have not yet received that addition.

When pushing lazy, each child receives the same d. Because child totals grow proportionally to their subrange lengths, the total increases of both children sum to:

\[
d\cdot(mid-a)+d\cdot(b-mid)=d\cdot(b-a).
\]

Thus pushing preserves the node's logical total.

### 7.3. Unallocated Branch Invariant

If a branch is None, that branch has no individual updates. Any influence from ancestors is carried via the carry parameter.

Therefore, over an overlap of length t, the missing branch's sum is:

\[
carry\cdot t.
\]

This is why queries return exact answers without creating nodes.

### 7.4. Partial Range Update

When an update only partially covers a node:

1. Push the node's lazy down to children if needed.
2. Recursively update children intersecting the query range.
3. Recompute the node's total as the sum of its two children.

Thanks to the total and lazy invariants, every update preserves exact results for subsequent queries.

## 8. Complexity

Let U = hi−lo be the number of integer positions in the domain, Q be the number of update operations, and H = O(log U) be the tree height.

### 8.1. Time

| Operation | Complexity |
| --- | --- |
| Initialization | O(1) |
| Range-add update | O(log U) |
| Range sum query | O(log U) |
| Point update | O(log U) |
| Point read | O(log U) |
| Point assignment | O(log U) |

Each operation traverses a number of nodes proportional to tree height. Range updates with lazy propagation only visit boundary nodes and fully covered nodes; the number of visited nodes is O(log U).

### 8.2. Space

Each update only needs to create nodes along touched branches. For Q updates, a standard upper bound is:

\[
O(Q(1+\log U)).
\]

The number of nodes also cannot exceed that of a full tree over U leaves, which is O(U). A general bound can be written as:

\[
O(\min(U,Q(1+\log U)))
\]

for a sequence of Q range updates in this model, ignoring constant factors and object overhead.

If many updates repeatedly hit the same region, existing nodes are reused so actual node count can be much smaller. Queries allocate no nodes.

### 8.3. Comparison with Fully Allocated Segment Trees

A full segment tree requires O(U) nodes upfront. A dynamic segment tree only consumes memory for touched regions.

When data becomes dense or most of the domain gets updated, a dynamic tree can approach O(U) size and lose its memory advantage. In that case, a flat array or fully allocated segment tree is simpler and faster.

## 9. Comparison with Coordinate Compression

### 9.1. What Is Coordinate Compression?

If all coordinates that will appear are known ahead of time, we can sort the distinct coordinates and map them to indices 0,1,2,...

Example:

~~~text
Original coords:   [10, 1000, 1000000000]
Compressed index:  [ 0,    1,          2]
~~~

When we only need to store values at known coordinates, coordinate compression shrinks a huge domain into a small domain equal to the number of distinct coordinates.

### 9.2. When Is Coordinate Compression Better?

- All update and query points are known upfront.
- The number of distinct coordinates is small.
- You want to use a standard segment tree or Fenwick tree.
- You need to reduce tree depth or node allocation overhead.

If there are K distinct coordinates and K is small, a segment tree on the compressed domain uses O(K) space, which can be simpler than a dynamic segment tree over a huge U.

### 9.3. Beware of Real Segment Lengths

Coordinate compression preserves order but does not preserve distances between coordinates.

Example:

~~~text
Coordinates:  [10, 1000, 1000000000]
Indices:      [ 0,    1,          2]
~~~

The gap between 10 and 1000 is not equal to the gap between 1000 and 1,000,000,000. If a problem adds a value to **every integer in an interval** and queries the sum over integer points, you cannot treat each compressed index as having weight 1.

You must split the axis into elementary intervals between compressed boundaries and store the real length of each interval. When adding d across a segment of length L, the sum increases by d×L.

Coordinate compression is simpler when elements are treated as discrete points; for updates over continuous intervals or integers where length matters, real length weights must be preserved.

### 9.4. Dynamic Segment Tree vs. Coordinate Compression

| Criterion | Dynamic segment tree | Coordinate compression + segment tree |
| --- | --- | --- |
| Known coordinates upfront | Not required | Usually required |
| Online updates at new coordinates | Natural within fixed domain | Needs rebuilding or another structure |
| Index domain | Very large, continuous | K known coordinates |
| Memory | Proportional to touched regions | O(K) |
| Real distances | Preserved directly by domain | Must store lengths if needed |
| Implementation | More complex | Usually simpler |

## 10. Comparison with Fenwick Trees and Other Structures

### 10.1. Fenwick Tree

A Fenwick tree typically uses an array of size U and runs in O(log U) for point updates and prefix sum queries. If U is huge, a full Fenwick array still needs O(U) memory.

A sparse Fenwick tree can be built using a hash map to store only touched internal indices, though managing indices and large domains requires care. For range add/range sum on a sparse domain, a dynamic segment tree is a more general option and easier to extend with lazy tags.

### 10.2. Standard Segment Tree

If U is moderate, a fully allocated segment tree offers advantages:

- Contiguous array, low object overhead.
- Good cache locality.
- No None node checks needed.
- Simpler to implement and debug.

Only pay the complexity cost of a dynamic tree when a large domain or sparse allocation yields clear benefits.

### 10.3. Persistent Dynamic Segment Tree

The dynamic segment tree in this lesson is mutable: updates modify the current root. A persistent variant creates new nodes along the update path and shares unchanged branches with prior versions.

A persistent dynamic segment tree is useful when querying multiple historical versions, at the cost of extra memory for newly created nodes per version. Do not confuse dynamic allocation with persistence: dynamic allocation saves space on unused regions; persistence retains old states.

## 11. Extensions: Large Domains, Default Data, and Lazy Tags

### 11.1. Non-Zero Default Values

If every initial position has value c, an unallocated branch no longer has sum 0. The default sum of range [a,b) is:

\[
c\cdot(b-a).
\]

We can replace the missing-node sum function with that default sum and adjust lazy tags accordingly. Maintain consistency between base values and additive updates.

### 11.2. Operations Other Than Sum

A dynamic segment tree is not limited to sums. Each node can store min, max, gcd, or another aggregate given a suitable associative combine operation.

However, handling missing nodes depends on the operation's identity/default. For example:

- Sum: identity 0.
- Min: typically needs +∞ if no values exist yet.
- Max: typically needs −∞.
- GCD: identity 0.

With range updates, the lazy tag must act properly on the aggregate. You cannot reuse the sum-increment formula for every operation.

### 11.3. Lazy Assignment and Other Update Types

Besides range add, we can support:

- Assigning a whole range to a single value.
- Adding and assigning in a specified order.
- Affine transformations x ↦ ax+b.

With multiple tag types, define **lazy tag composition** rules: whether the new tag applies before or after the old tag, and the formula for the combined tag. Wrong order causes bugs when pushing down to children.

## 12. Common Mistakes

**Mistake 1 — Preallocating the entire tree upfront.** Defeats the main benefit of a dynamic segment tree on large domains.

**Mistake 2 — Forgetting that a None node can still inherit lazy from ancestors.** Returning 0 for every missing branch fails after a full-range update at a parent node.

**Mistake 3 — Query calling push and creating nodes.** Results may be right, but queries mutate memory; if read-only queries are desired, pass ancestor lazy via a carry parameter.

**Mistake 4 — Pushing lazy without scaling child sums by segment length.** Each child must increase by delta × child segment length.

**Mistake 5 — Forgetting to clear parent lazy after push.** Without resetting parent lazy to 0, subsequent queries can double-count the same tag.

**Mistake 6 — Not recomputing node total after a partial update.** Parent total must equal the sum of both children once lazy has been pushed.

**Mistake 7 — Mixing up closed and half-open domains.** This lesson uses [lo,hi), so the largest index is hi−1 and segment length is hi−lo.

**Mistake 8 — Computing midpoint wrongly.** Use a midpoint strictly between both halves so child domains shrink; never let recursion repeat the same segment.

**Mistake 9 — Using None for both unallocated regions and valid data values.** A missing node is a structural state, not a data value; define default values explicitly.

**Mistake 10 — Assuming coordinate compression preserves lengths.** Order compression does not preserve distances; range updates needing real length must store length weights.

**Mistake 11 — Choosing a dynamic tree despite a small domain.** A full tree can be faster and have less overhead when U is moderate.

**Mistake 12 — Forgetting domain bounds.** All updates and queries must lie within [lo,hi); out-of-domain indices must be rejected or handled per an explicit policy.

**Mistake 13 — Thinking persistent and dynamic are the same concept.** Dynamic refers to on-demand node allocation; persistent refers to retaining multiple versions.

**Mistake 14 — Not testing a full-domain update followed by a partial query.** This case readily catches bugs in propagating lazy across unallocated child branches.

## 13. Practice Exercises with Answers

Use a dynamic segment tree over domain [0, 16), initially all zeros.

### Exercise 1 — Index Domain

Which integer indices are valid in [0,16)?

**Answer:** 0 through 15.

### Exercise 2 — Point Update

Call point_add(5, 7). What is the value at index 5?

**Answer:** 7.

### Exercise 3 — Range Query

After the update above, what does range_sum(0, 8) return?

**Answer:** 7.

### Exercise 4 — Range Update

Call range_add(4, 10, 3). By how much does the sum on [4,10) increase?

**Answer:** 6 positions × 3 = 18.

### Exercise 5 — Two Overlapping Updates

After Exercise 2 and Exercise 4, what is the value at index 5?

**Answer:** 10, receiving 7 from the point update plus 3 from the range update.

### Exercise 6 — Range Sum

After both updates above, what is range_sum(4,10)?

**Answer:** 25: six positions receive 3, and position 5 additionally receives 7.

### Exercise 7 — Unallocated Branch

If root has lazy = 2 across all of [0,16) while its left child has not been created, what is the logical sum of [0,8)?

**Answer:** 2 × 8 = 16. A missing branch still inherits lazy from its ancestors.

### Exercise 8 — Does Query Create Nodes?

In this lesson's implementation, does calling range_sum on an untouched region create new nodes?

**Answer:** No. The query function passes carry and returns the sum of a None branch directly.

### Exercise 9 — Depth

A domain has U = 1,024 positions. What is the order of tree height?

**Answer:** O(log₂ 1,024) = O(10), roughly 10 halvings from root to leaf.

### Exercise 10 — Memory

If there are Q distinct point updates, what is the typical memory bound?

**Answer:** O(Q log U) nodes, while never exceeding the O(U) nodes of a full tree.

### Exercise 11 — Coordinate Compression

There are three coordinates: 10, 1000, 1,000,000,000. After compression, are the gaps between consecutive indices equal?

**Answer:** No. Compression preserves order, not actual distances.

### Exercise 12 — Choosing a Structure

If all K coordinates are known upfront and K is very small, which choice is usually simpler?

**Answer:** Compress coordinates and use a Fenwick tree or segment tree over K indices.

### Exercise 13 — Persistence

Does the mutable dynamic segment tree in this lesson automatically retain versions prior to each update?

**Answer:** No. Querying multiple versions requires a persistent segment tree or a separate versioning mechanism.

### Exercise 14 — Testing Lazy

Why should you test a full-domain update followed by querying half the domain?

**Answer:** To verify whether the query properly carries parent lazy across unallocated child branches.

## 14. Workflow for Choosing a Dynamic Segment Tree

Before selecting a structure, determine:

1. **Index domain U:** Is it too large to allocate a full array or tree?
2. **Sparsity:** How many positions or regions are actually updated?
3. **Online nature:** Are all coordinates known upfront or can new updates arrive anytime?
4. **Operation types:** Point update, range update, range sum, min/max, or other queries?
5. **Default value:** What data does an unallocated branch represent?
6. **Lazy tag:** Can updates be applied to aggregates without descending to every leaf?
7. **Real length:** If using coordinate compression, do distances between coordinates affect results?
8. **Memory:** Is O(Q log U) smaller than O(U) allocation in the expected workload?
9. **Versioning:** Must old states be retained for concurrent querying? If so, consider persistence.
10. **Testing:** Full-domain update, single-point update, two overlapping ranges, querying uncreated regions, single-element domain, and [lo,hi) boundaries.

Rules of thumb:

- Use a **dynamic segment tree** when the continuous domain is huge, coordinates may arrive online, and only a small portion of regions is touched.
- Use **coordinate compression + segment tree/Fenwick** when the coordinate set is known upfront and the number of distinct coordinates is small.
- Use a **fully allocated segment tree** when the domain is moderate or most of the domain is used.
- Use a **Fenwick tree** for simple prefix sum / point update problems if the compressed domain is small enough.
- Use a **persistent segment tree** when multiple versions must be retained.
- Explicitly define default values and how lazy affects missing ranges before adding new operations.

## 15. Summary

A **dynamic segment tree** represents a large index domain with nodes created on demand. Each node manages a range; two children manage the two halves. Unallocated branches represent regions without dedicated updates and are interpreted using default values plus ancestor lazy tags.

In the range add/range sum example, both range updates and range queries take O(log U). With Q updates, the node count is typically O(Q log U), rather than preallocating O(U) nodes upfront. Queries can preserve tree structure by passing ancestor lazy via carry without creating nodes for missing branches.

Dynamic segment trees fit when the domain is large, data is sparse, and updates arrive online. If coordinates are known upfront, coordinate compression can be simpler and leaner; if the domain is small, a full segment tree usually has less overhead; if multiple versions are needed, consider a persistent segment tree.

Remember three points: **allocate only necessary regions, do not ignore ancestor lazy on missing branches, and choose a dynamic tree when memory savings outweigh node management overhead**.
