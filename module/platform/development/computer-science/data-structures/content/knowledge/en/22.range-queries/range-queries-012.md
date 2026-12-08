# Building Segment Trees, Point Updates, and Range Queries

A **segment tree** is a tree-based data structure used to answer queries over a contiguous interval of an array while also supporting element updates. With a suitable combine operation such as sum, min, max, or gcd, a segment tree can be built in O(n), update a single element in O(log n), and query a range in O(log n).

The core idea is partitioning the array into subranges. Each node stores the aggregated result of a range; a parent node is computed by combining the results of its two child nodes. When an element changes, only the nodes along the path from the corresponding leaf back to the root need recalculation. When querying a range, we combine the subnodes that cover the requested range.

This lesson focuses on **point updates** and **range queries**, using the half-open range convention [l, r). We will build the tree, query sums/mins, update an element, prove costs, and clarify the algebraic conditions enabling segment trees to support diverse aggregation operations.

This lesson belongs to the **Range Queries** chapter of the data structures course. Segment trees are an essential tool for maintaining information over mutable arrays, especially when queries go beyond prefix sums.

## Learning Objectives

After this lesson, you will be able to:

- Describe a segment tree and the range managed by each node.
- Build a tree for an n-element array, even when n is not a power of 2.
- Implement build, point update, and range query.
- Use half-open ranges [l, r) to avoid off-by-one boundary errors.
- Explain the roles of an associative combine operation and an identity element.
- Analyze O(n) time, O(log n) time, and O(n) memory.
- Handle empty ranges, invalid indices, and empty arrays.
- Recognize when lazy propagation is needed for whole-range updates.
- Compare segment trees with Fenwick trees and static query structures.

## 1. The Range Query Problem

Given an array:

~~~text
A = [2, 1, 3, 4, 5, 2, 6, 7]
      0  1  2  3  4  5  6  7
~~~

We may need to interleave operations such as:

- Compute the sum A[l] + A[l+1] + ... + A[r-1].
- Find the minimum or maximum value in a range.
- Update A[i] to a new value.
- Continue querying after many updates.

If every query scans the range directly, one query can take O(n). With q queries and u updates, rescanning can cost O(qn + u) or more depending on range lengths.

A segment tree precomputes subranges to reuse results, giving logarithmic cost for both queries and point updates.

### Half-Open Range Convention

Throughout this lesson, range [l, r) includes l and excludes r:

\[
[l,r)=\{l,l+1,\ldots,r-1\}.
\]

Examples:

- [0, 3) consists of indices 0, 1, 2.
- [2, 5) consists of indices 2, 3, 4.
- [4, 4) is an empty range.
- [0, n) is the entire array.

Half-open ranges ensure the length is always r-l and two adjacent ranges [l,m), [m,r) concatenate cleanly into [l,r).

## 2. Segment Tree Structure

For an n-element array, the root represents the entire range [0,n). Each internal node manages a range [l,r) and splits it into two child ranges:

\[
m=\left\lfloor\frac{l+r}{2}\right\rfloor.
\]

- Left child manages [l,m).
- Right child manages [m,r).

When r-l=1, the node is a leaf and manages a single element A[l].

Example for n=8:

~~~text
                         [0,8)
                    /             \
                [0,4)             [4,8)
               /     \           /     \
           [0,2)   [2,4)      [4,6)   [6,8)
           / \      / \       / \      / \
         [0,1)[1,2)[2,3)[3,4)[4,5)[5,6)[6,7)[7,8)
~~~

Each leaf corresponds to an array position. Each parent node stores the combined result of its two children.

### Not a Binary Search Tree

A segment tree partitions **array indices** into ranges. It does not sort values and has no "smaller on left, larger on right" rule like a BST. Values at leaves can be arbitrary and unordered.

## 3. What Does a Node Store? Combine Operation and Identity

A segment tree is not just for sums. Each node stores the aggregated result for the range it manages.

Let the combine operation be \(\oplus\). A parent node is computed as:

\[
tree[node]=tree[left]\oplus tree[right].
\]

To split and merge results in various ways, the operation should be **associative**:

\[
(a\oplus b)\oplus c=a\oplus(b\oplus c).
\]

We also need an identity element e such that:

\[
e\oplus a=a\oplus e=a.
\]

A set equipped with an associative operation and an identity element is called a **monoid**.

| Query | Combine operation \(\oplus\) | Identity element |
|---|---|---|
| Sum | a + b | 0 |
| Min | min(a, b) | +∞ |
| Max | max(a, b) | −∞ |
| GCD | gcd(a, b) | 0 |
| Ordered string concatenation | a + b | empty string |

For min, +∞ ensures that when a branch does not intersect the query, combining that branch does not alter the result. For max, use −∞.

### Is Commutativity Required?

No. The combine operation **does not have to be commutative**. String concatenation, matrix multiplication, or an ordered transformation can be used as long as the operation is associative and we maintain left-to-right order when merging results.

Associativity allows changing parenthesization, not reversing operand order. Hence during queries, the left range result must be combined before the right range result.

## 4. Segment Tree Representing Sums

For sum queries, each leaf stores an array value, while parent nodes store the sum of their two children.

Given:

~~~text
A = [2, 1, 3, 4]
~~~

The tree holds the values:

~~~text
                 10                 [0,4)
              /      \
             3        7
           /  \     /  \
          2    1   3    4
~~~

- Node [0,2) stores 2+1=3.
- Node [2,4) stores 3+4=7.
- Root [0,4) stores 3+7=10.

If A[2] changes from 3 to 8, only leaf [2,3), node [2,4), and the root need updating. Branch [0,2) does not change.

## 5. Three Primary Operations

A basic segment tree has three operations:

1. **Build:** create the tree from the initial array.
2. **Point update:** assign A[i] to a new value and update ancestor nodes.
3. **Range query:** combine information from nodes covering exactly [l,r).

### Build

Recursively halve the range down to leaves. Once leaves hold values, compute parent nodes bottom-up via the combine operation.

### Point Update

Walk from the root down to the single leaf i. Write the new value at the leaf, then as recursion unwinds, recompute each parent node from its two children.

### Range Query

For a node managing range [L,R), there are three cases:

- **Disjoint:** the node's range does not intersect [l,r); return the identity element.
- **Fully covered:** the node's range lies completely inside [l,r); return the node's value immediately.
- **Partially overlapping:** query both children and combine left result first, right result second.

These three cases are the core of segment tree querying.

## 6. General Segment Tree Implementation in Python

The class below takes three inputs:

- `values`: initial array.
- `combine`: function combining two results.
- `identity`: identity element of the combine operation.

The tree uses 1-based node indexing in an internal array: root at index 1, left child at 2*node, and right child at 2*node+1. An array of size 4n suffices for a recursive tree with n leaves; if n=0, allocate one slot to represent the empty structure.

~~~python
class SegmentTree:
    def __init__(self, values, combine, identity):
        self.n = len(values)
        self.combine = combine
        self.identity = identity
        self.tree = [identity] * max(1, 4 * self.n)

        if self.n > 0:
            self._build(1, 0, self.n, values)

    def _build(self, node, left, right, values):
        if right - left == 1:
            self.tree[node] = values[left]
            return

        mid = (left + right) // 2
        self._build(node * 2, left, mid, values)
        self._build(node * 2 + 1, mid, right, values)
        self.tree[node] = self.combine(
            self.tree[node * 2],
            self.tree[node * 2 + 1],
        )

    def update(self, index, value):
        if not 0 <= index < self.n:
            raise IndexError("index out of range")

        self._update(1, 0, self.n, index, value)

    def _update(self, node, left, right, index, value):
        if right - left == 1:
            self.tree[node] = value
            return

        mid = (left + right) // 2
        if index < mid:
            self._update(node * 2, left, mid, index, value)
        else:
            self._update(node * 2 + 1, mid, right, index, value)

        self.tree[node] = self.combine(
            self.tree[node * 2],
            self.tree[node * 2 + 1],
        )

    def query(self, ql, qr):
        if not 0 <= ql <= qr <= self.n:
            raise IndexError("invalid query interval")

        if ql == qr:
            return self.identity

        return self._query(1, 0, self.n, ql, qr)

    def _query(self, node, left, right, ql, qr):
        # Disjoint.
        if qr <= left or right <= ql:
            return self.identity

        # Node is fully covered.
        if ql <= left and right <= qr:
            return self.tree[node]

        mid = (left + right) // 2
        result_left = self._query(
            node * 2, left, mid, ql, qr
        )
        result_right = self._query(
            node * 2 + 1, mid, right, ql, qr
        )

        # Preserve order: left first, right second.
        return self.combine(result_left, result_right)


values = [2, 1, 3, 4, 5, 2, 6, 7]
sum_tree = SegmentTree(values, lambda a, b: a + b, 0)

assert sum_tree.query(0, 8) == 30
assert sum_tree.query(2, 6) == 14
assert sum_tree.query(1, 4) == 8
assert sum_tree.query(4, 4) == 0

sum_tree.update(3, 10)
values[3] = 10
assert sum_tree.query(2, 6) == 20
assert sum_tree.query(0, 8) == 36


min_tree = SegmentTree(
    [7, 2, 9, 4, 1],
    min,
    float("inf"),
)
assert min_tree.query(1, 4) == 2
min_tree.update(1, 8)
assert min_tree.query(0, 3) == 7

empty_tree = SegmentTree([], lambda a, b: a + b, 0)
assert empty_tree.query(0, 0) == 0
~~~

### Why Does the Tree Array Have 4n Cells?

A balanced binary tree with n leaves has fewer than 2n nodes if represented with node objects. When stored with heap-style array indexing, slots may not be filled contiguously if n is not a power of 2. Allocating 4n is a simple, safe upper bound for this recursive indexing scheme.

Another option is rounding the size up to a power of 2 and using a 2S array; a later section compares this. Here 4n is the allocated capacity, which does not mean every cell corresponds to a meaningful node.

### Why Does Query Return the Identity When Disjoint?

A branch completely outside the query range contributes no elements. Returning the identity allows the parent's combine expression to work without extra special-case checks:

\[
combine(resultLeft,resultRight).
\]

For sum, an outside branch returns 0; for min, it returns +∞. An empty range [l,l) also returns the identity.

## 7. How Does a Range Query Work?

Suppose we query the sum of [2,7) on an 8-element array. The tree decomposes the query range into covered node intervals, such as:

~~~text
[2,7) = [2,4) + [4,6) + [6,7)
~~~

We do not need to descend to every leaf. Each covered subrange is read directly from the value stored at its node.

At each node:

1. If the node's range is disjoint from the query, skip it by returning the identity.
2. If the node's range lies completely inside the query, return the node's value immediately.
3. If partially overlapping, query both children and combine left first, right second.

A query only descends along the left and right boundaries of the query range; fully covered branches are captured at large nodes. Because tree height is O(log n), the number of visited nodes is O(log n) under the standard bound.

### Sum Example

~~~text
A = [2, 1, 3, 4, 5, 2, 6, 7]
Query [2, 7)

Elements: 3 + 4 + 5 + 2 + 6 = 20
~~~

With direct querying, we add 5 elements. A segment tree reads results from a few precomputed nodes, and the advantage becomes dramatic on large arrays with many queries.

## 8. How Does a Point Update Work?

Suppose we update A[5] from 2 to 9.

1. Start at root [0,n).
2. Compare index 5 with the midpoint to pick the child containing it.
3. Repeat down to leaf [5,6).
4. Set the new value at the leaf.
5. While unwinding, recompute each parent node from its two children.

~~~text
Before:
          root
         /    \
       ...    [4,8)
              /   \
           [4,6) [6,8)
            / \
         [4,5)[5,6)  <- update this leaf

After:
- update leaf [5,6)
- recompute [4,6)
- recompute [4,8)
- recompute ancestors up to root
~~~

Only one root-to-leaf path is updated. All other branches stay unchanged.

### Assigning a Value vs. Adding a Delta

`update(index, value)` in the code **assigns** A[index] = value. If you want to add delta, you must know the current value or keep the original array separately:

~~~python
current = values[index]
delta = 3
new_value = current + delta
sum_tree.update(index, new_value)
values[index] = new_value
~~~

The tree class only stores aggregates in nodes; it does not automatically update the `values` list passed by the caller. Hence the caller must keep the original array in sync if using it to compute deltas. Without the original array, you can read the current value via a single-element query [index,index+1), though that adds an extra query operation.

## 9. Proofs and Complexity Analysis

Let n be the number of elements.

### Build: O(n)

Each leaf is initialized once. Each internal node combines its two children once. A full binary tree with n leaves has O(n) nodes, so total build time is O(n).

It is not O(n log n): we do not run a separate query for each node; each node is computed once from its two children.

### Point Update: O(log n)

The tree roughly halves the range at each level. Height is O(log n). An update walks from the root to a single leaf and recomputes nodes on the way back; the number of nodes processed is proportional to tree height.

### Range Query: O(log n)

A contiguous query range has at most two boundaries. At each level, only nodes partially overlapping those two boundaries need further splitting; nodes fully inside the range return immediately. Thus the number of visited nodes is O(log n), not O(n).

### Memory: O(n)

The tree stores O(n) nodes. The 4n array in the implementation is linear in n. Recursive build/update/query uses stack depth O(log n).

| Operation | Complexity |
|---|---:|
| Build | O(n) |
| Query [l,r) | O(log n) |
| Point assignment update | O(log n) |
| Read full-range result | O(1) at root |
| Tree memory | O(n) |

These bounds assume each call to `combine` takes O(1). If the combine operation costs T_combine, build takes O(n·T_combine), while query/update take O(log n·T_combine).

## 10. Choosing a Combine Operation per Problem

The same tree structure serves many query types by swapping `combine` and `identity`.

~~~python
# Range sum
sum_tree = SegmentTree([4, 1, 7], lambda a, b: a + b, 0)

# Minimum value
min_tree = SegmentTree([4, 1, 7], min, float("inf"))

# Maximum value
max_tree = SegmentTree([4, 1, 7], max, float("-inf"))

# Greatest common divisor
from math import gcd
gcd_tree = SegmentTree([12, 18, 30], gcd, 0)
~~~

The combine operation must be consistent with the identity element. For example, using min with identity=0 is wrong if the array has positive numbers: querying a range could return 0 even though no element equals 0.

### Non-Commutative Combine Operations Still Work

For example, ordered string concatenation:

~~~python
text_tree = SegmentTree(
    list("abcde"),
    lambda left, right: left + right,
    "",
)
assert text_tree.query(1, 4) == "bcd"
~~~

Do not combine the right segment before the left segment. With sum or min, an inverted order bug goes unnoticed because those operations are commutative; with string concatenation or matrix multiplication, the result will be wrong.

### Not Every Operation Can Be Used

If an operation is non-associative, grouping segments according to the tree shape can yield a different result from sequential array evaluation. A standard segment tree requires an associative combine operation and a suitable identity.

## 11. Arrays Whose Size Is Not a Power of 2

No padding to a power of 2 is needed for the recursive implementation in Section 6. The root manages [0,n), then splits at mid=floor((l+r)/2) until each segment has one element.

Example n=5:

~~~text
                 [0,5)
               /       \
           [0,2)       [2,5)
           /  \        /    \
        [0,1)[1,2)  [2,3)  [3,5)
                            /  \
                         [3,4)[4,5)
~~~

Leaves still represent indices 0 through 4 accurately. The tree may not have equal node counts across branches, yet height remains O(log n) because every split roughly halves segment size.

### Iterative Approach with Powers of Two

Another implementation picks S as the smallest power of 2 not less than n, places elements at leaves S through S+n-1, and computes parent nodes bottom-up. Remaining leaves are padded with the identity. This is convenient for iterative array trees, though it may allocate nearly 2S cells; it does not change the underlying combine semantics.

## 12. Segment Trees and Fenwick Trees

A **Fenwick tree** (*Binary Indexed Tree*) also supports point updates and prefix sum queries in O(log n). Range sums are obtained via prefix(r) − prefix(l).

| Criterion | Segment tree | Fenwick tree |
|---|---|---|
| Point update | O(log n) | O(log n) |
| Range sum | O(log n) directly | O(log n) via two prefix sums |
| Range min/max | Directly supported with suitable combine and identity | Not generally supported like segment tree; variants have restricted conditions |
| Combine operation | Monoid, even non-commutative if order preserved | Common usage relies on addition/group and specialized variants |
| Memory | Usually O(4n) in recursive version | O(n) |
| Implementation | More flexible, more edge cases | Usually shorter for prefix sums |

If a problem only needs point adds and range sums, a Fenwick tree is usually smaller and simpler. If min/max, gcd, string concatenation, or a general combine operation is needed, a segment tree is more flexible.

Do not conclude that a segment tree is always better: it has more nodes and more intricate operations. Pick the structure matching the exact query requirements.

## 13. Point Updates Differ from Range Updates

The implementation in this lesson only supports assigning one element A[i]. If you need to add delta to every element in [l,r), calling point update repeatedly on every leaf takes O((r-l)log n).

To support range updates efficiently, **lazy propagation** is typically needed: store pending updates at parent nodes and push them down to children when necessary. This is an additional technique requiring clear definitions of how updates compose and how they transform node values.

For example, with range add and range sum, adding delta to the entire range of a node of length len increases the node sum by delta*len. A lazy tag stores the delta not yet pushed to children. When a query or update descends, the tag is propagated to both children before continuing.

Lazy propagation does not apply automatically to every operation; you must derive how a range update transforms a node's aggregate.

## 14. Real-World Applications

Segment trees fit well when data is an ordered sequence needing queries over contiguous ranges:

- Total revenue over a date range, alongside daily figure adjustments.
- Min/max temperature or price across an index window.
- Total events, counts, or scores over a range.
- GCD of values in a range.
- Statistical queries on an array after many point updates.
- Maintaining ordered aggregations such as string concatenation or matrix multiplication.

If data changes size continuously, an expansion mechanism or another structure is needed. The segment tree here assumes a fixed number of positions n after building.

## 15. Common Mistakes

1. **Confusing a segment tree with a BST:** a segment tree splits index intervals, not sorted values.
2. **Mixing closed and half-open ranges:** consistently use [l,r) across build/query/update.
3. **Assuming r is included:** query(l,r) does not read A[r].
4. **Splitting ranges wrongly:** left child is [l,mid), right child is [mid,r); do not let children overlap or skip elements.
5. **Forgetting the leaf base case:** stop recursion when r-l=1.
6. **Updating a leaf without recomputing ancestors:** parent node results become stale.
7. **Combining branches in the wrong order:** for non-commutative operations, combine left before right.
8. **Choosing the wrong identity:** a bad identity causes empty range queries or disjoint branches to return wrong results.
9. **Using a non-associative operation:** the segment tree does not guarantee matching sequential array evaluation.
10. **Using 0 as identity for min:** 0 is not the identity of min over real numbers; use +∞.
11. **Forgetting bounds checks:** index must be in [0,n), query must satisfy 0≤l≤r≤n.
12. **Not handling empty arrays:** do not call recursive build on [0,0); empty range queries return identity.
13. **Thinking every query is O(1):** only a full-range query at the root reads O(1); arbitrary ranges take O(log n).
14. **Thinking range updates are already supported:** repeated point updates do not equal lazy propagation.
15. **Not distinguishing assignment from increment:** update(index,value) in the example assigns a new value.
16. **Assuming n must be a power of 2:** the recursive approach handles every positive n directly.
17. **Allocating too few cells for the tree array:** recursive heap-style indexing uses 4n to stay safe.
18. **Confusing aggregates with underlying data:** the tree stores range results; to increment, you must know the current value or keep a separate array.

## 16. Self-Check Exercises

Given array:

~~~text
A = [5, 2, 8, 6, 1, 4]
      0  1  2  3  4  5
~~~

**Question 1.** Under convention [l,r), what is the sum of range [1,4)?

**Question 2.** What is the min of range [2,6)?

**Question 3.** After assigning A[3]=10, what is the sum of range [1,5)?

**Question 4.** With n=6, which range does the root of the recursive tree manage? Which ranges do the leaves represent?

**Question 5.** Why does build take O(n) time instead of O(n log n)?

**Question 6.** Why does a point update only recompute O(log n) nodes?

**Question 7.** What should query [2,2) return on a sum tree and on a min tree?

**Question 8.** What are the identities of max and gcd respectively?

**Question 9.** Can string concatenation be used in a segment tree? Why must queries combine left before right?

**Question 10.** If min uses identity=0 on an all-positive array, what bug can happen?

**Question 11.** Does the standard segment tree in this lesson support adding delta to the entire range [l,r) in O(log n)? What technique is needed?

**Question 12.** When can a Fenwick tree be a more compact choice than a segment tree?

### Answer Hints

1. [1,4) includes A[1], A[2], A[3]: 2+8+6 = **16**.
2. [2,6) includes 8, 6, 1, 4; min is **1**.
3. After the update, range [1,5) is 2+8+10+1 = **21**.
4. Root manages [0,6); leaves are [0,1), [1,2), ..., [5,6).
5. Each leaf and each internal node is created/computed once; total number of nodes is O(n).
6. An index lies on a single root-to-leaf path; tree height is O(log n).
7. Identity: sum tree returns 0; min tree returns +∞.
8. Identity of max is −∞; identity of gcd is 0 since gcd(a,0)=|a|.
9. Yes, because string concatenation is associative and the empty string is its identity. Preserve left-to-right order so the resulting string is not reversed.
10. Disjoint branches return 0; min(0,x)=0, so a query can return 0 even when no element is 0.
11. No. Lazy propagation and metadata suited to the range update operation are needed.
12. When mainly point adds and prefix/range sums are needed; Fenwick trees typically use less memory and shorter code.

## Takeaways

A segment tree stores aggregates of subranges. For an n-element array, build takes O(n), point assignment updates take O(log n), range queries [l,r) take O(log n), and memory is O(n). The root manages [0,n), internal nodes split into [l,mid) and [mid,r), and leaves manage single elements.

A general segment tree needs an associative combine operation and a matching identity. During queries, disjoint branches return identity, fully covered branches return the node value, and partially overlapping branches combine left result before right result. This supports sum, min, max, gcd, and even non-commutative associative combines.

This implementation supports point updates. Whole-range updates require lazy propagation. Fenwick trees are usually leaner if only prefix/range sums are needed, whereas segment trees fit when diverse aggregations and flexible range queries are required.
