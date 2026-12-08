# Segment Trees and Index Domain Partitioning

> **Chapter:** Range Queries
> **Course:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

A segment tree stores aggregated results over contiguous intervals of an array. Each node represents a half-open range `[l,r)`. Internal nodes split their range into two disjoint children; leaf nodes represent single elements. We partition the root domain `[0,n)`, maintain the invariant that the two children combine into the parent's range, and use fully covered nodes to answer queries.

## 1. Domain Convention

Given array `A[0..n-1]`. A node represents `[l,r)` with `0≤l<r≤n` and stores the aggregate of elements `A[l],...,A[r-1]`. Range length is `r-l`; leaf `i` represents `[i,i+1)`. Empty range `[l,l)` is a valid query input, not a tree node.

## 2. Splitting a Range in Half

Choose the midpoint:

\[
m=l+\lfloor(r-l)/2\rfloor.
\]

The two children are `[l,m)` and `[m,r)`. Stop at a leaf when `r-l=1`.

The two children are disjoint because the left child excludes `m`, while the right child starts at `m`. Their union equals the parent range:

\[
[l,r)=[l,m)\;\dot\cup\;[m,r).
\]

For `n=5`, the recursive tree splits `[0,5)` into `[0,2)` and `[2,5)`, continuing until reaching five leaves. No padding is needed to build a recursive tree.

## 3. Node Invariants

Node `v` representing `[l,r)` must satisfy:

1. The node value is the aggregate of all elements in the range.
2. If `r-l=1`, the node is a leaf and its value equals `A[l]`.
3. If `r-l>1`, the two children represent `[l,m)` and `[m,r)`.
4. The parent value is the combination of the left result followed by the right result.

For `n>0`, the tree has `n` leaves, `n-1` internal nodes, and `2n-1` nodes total. Its height is `O(log n)`.

## 4. Queries

For query `[ql,qr)`, examine node `[l,r)`:

- Disjoint if `qr≤l` or `r≤ql`.
- Fully covered if `ql≤l` and `r≤qr`.
- Otherwise partially overlapping, requiring descent into both children.

The fully covered nodes form disjoint ranges whose union equals the query; this set of nodes is called the **canonical cover**. At each level there are at most two partially overlapping branches along the two boundaries, so a query visits `O(log n)` nodes. An empty range returns the combine operation's identity.

### 4.1. Query Example on a Small Tree

Given array `[2,1,3,5]`. The sum tree has root `[0,4)` storing 11; children `[0,2)` and `[2,4)` store 3 and 8 respectively. Leaves store 2, 1, 3, and 5 in order.

Query `[1,4)` cannot use the root directly because the root also includes index 0. We descend: take leaf `[1,2)` with value 1, and take entire node `[2,4)` with value 8. The result is `1+8=9`.

If querying `[0,4)`, the root is fully covered so 11 is returned immediately without descending. If querying `[2,2)`, the empty range returns identity 0.

## 5. Point Updates

When changing `A[i]`, walk from the root down to leaf `[i,i+1)`, choosing left if `i<m` and right otherwise. Write the new value at the leaf, then recompute ancestor nodes while unwinding. Only one path of length `O(log n)` needs updating.

## 6. Python: Recursive Sum Tree

```python
class SumSegmentTree:
    def __init__(self, values):
        self.n = len(values)
        self.tree = [0] * (4 * max(1, self.n))
        if self.n:
            self._build(1, 0, self.n, values)

    def _build(self, node, left, right, values):
        if right - left == 1:
            self.tree[node] = values[left]
            return
        mid = left + (right - left) // 2
        self._build(node * 2, left, mid, values)
        self._build(node * 2 + 1, mid, right, values)
        self.tree[node] = self.tree[node * 2] + self.tree[node * 2 + 1]

    def range_sum(self, ql, qr):
        if not (0 <= ql <= qr <= self.n):
            raise IndexError("invalid range")
        if ql == qr:
            return 0
        return self._query(1, 0, self.n, ql, qr)

    def _query(self, node, left, right, ql, qr):
        if qr <= left or right <= ql:
            return 0
        if ql <= left and right <= qr:
            return self.tree[node]
        mid = left + (right - left) // 2
        return (
            self._query(node * 2, left, mid, ql, qr)
            + self._query(node * 2 + 1, mid, right, ql, qr)
        )

    def set_value(self, index, value):
        if not 0 <= index < self.n:
            raise IndexError("point index out of bounds")
        self._set_value(1, 0, self.n, index, value)

    def _set_value(self, node, left, right, index, value):
        if right - left == 1:
            self.tree[node] = value
            return
        mid = left + (right - left) // 2
        if index < mid:
            self._set_value(node * 2, left, mid, index, value)
        else:
            self._set_value(node * 2 + 1, mid, right, index, value)
        self.tree[node] = self.tree[node * 2] + self.tree[node * 2 + 1]


tree = SumSegmentTree([2, 1, 3, 5])
assert tree.range_sum(1, 4) == 9
tree.set_value(2, 10)
assert tree.range_sum(1, 4) == 16
assert SumSegmentTree([]).range_sum(0, 0) == 0
```

## 7. C++ Implementation: Sum Segment Tree

The C++17 example below preserves the same half-open convention. The constructor handles empty arrays separately; the query method validates bounds before descending into the tree.

```cpp
#include <cstddef>
#include <stdexcept>
#include <vector>

class SumSegmentTree {
public:
    explicit SumSegmentTree(const std::vector<long long>& values)
        : n_(values.size()),
          tree_(4 * (values.empty() ? 1 : values.size()), 0) {
        if (n_ > 0) {
            build(1, 0, n_, values);
        }
    }

    long long range_sum(std::size_t left, std::size_t right) const {
        check_range(left, right);
        if (left == right) {
            return 0;
        }
        return query(1, 0, n_, left, right);
    }

    void set_value(std::size_t index, long long value) {
        if (index >= n_) {
            throw std::out_of_range("point index out of bounds");
        }
        update(1, 0, n_, index, value);
    }

private:
    std::size_t n_;
    std::vector<long long> tree_;

    void check_range(std::size_t left, std::size_t right) const {
        if (left > right || right > n_) {
            throw std::out_of_range("invalid half-open range");
        }
    }

    void build(std::size_t node, std::size_t left,
               std::size_t right,
               const std::vector<long long>& values) {
        if (right - left == 1) {
            tree_[node] = values[left];
            return;
        }

        const std::size_t mid = left + (right - left) / 2;
        build(node * 2, left, mid, values);
        build(node * 2 + 1, mid, right, values);
        tree_[node] = tree_[node * 2] + tree_[node * 2 + 1];
    }

    long long query(std::size_t node, std::size_t seg_left,
                    std::size_t seg_right, std::size_t ql,
                    std::size_t qr) const {
        if (qr <= seg_left || seg_right <= ql) {
            return 0;
        }
        if (ql <= seg_left && seg_right <= qr) {
            return tree_[node];
        }

        const std::size_t mid =
            seg_left + (seg_right - seg_left) / 2;
        const long long left_value =
            query(node * 2, seg_left, mid, ql, qr);
        const long long right_value =
            query(node * 2 + 1, mid, seg_right, ql, qr);
        return left_value + right_value;
    }

    void update(std::size_t node, std::size_t left,
                std::size_t right, std::size_t index,
                long long value) {
        if (right - left == 1) {
            tree_[node] = value;
            return;
        }

        const std::size_t mid = left + (right - left) / 2;
        if (index < mid) {
            update(node * 2, left, mid, index, value);
        } else {
            update(node * 2 + 1, mid, right, index, value);
        }
        tree_[node] = tree_[node * 2] + tree_[node * 2 + 1];
    }
};
```

Because parameters use `std::size_t`, this API cannot directly accept negative bounds. If inputs are signed integers, check for negative values before converting to unsigned. `long long` still has finite limits; the application must ensure sums stay within the representable domain.

## 8. Complexity and Storage Layout

| Operation | Cost |
|---|---:|
| Build | `O(n)` |
| Range query | `O(log n)` |
| Point update | `O(log n)` |
| Memory | `O(n)` |

A recursive tree has exactly `2n-1` nodes; a heap-indexed array typically allocates `4n` cells as a simple upper bound when `n` is not a power of 2.

An iterative layout typically chooses `S` as the smallest power of 2 not less than `n`, places leaves at `[S,2S)`, and fills padding leaves with the identity. Only the first `n` leaves hold real data; the API must still validate against `[0,n)`.

For non-commutative associative operations, iterative queries need two accumulators: append left-side pieces to the end of the left accumulator; prepend right-side pieces to the start of the right accumulator; finally combine left with right to preserve order.

## 9. Common Mistakes

- Splitting left child `[l,m]` and right child `[m+1,r)` causes boundary errors.
- Using midpoint `(l+r)/2` can overflow; use `l+(r-l)/2`.
- Returning a node's aggregate when it only partially overlaps the query includes extra data.
- Forgetting to recompute ancestors after an update leaves tree values stale.
- Querying into padding leaves extends past the valid data domain.
- Using identity 0 for min/max can return wrong results on empty ranges.

## 10. Practice Exercises

1. With `n=9`, what is the root domain? What are the first two children when split?
   *Hint:* `[0,9)`; midpoint 4, two children `[0,4)` and `[4,9)`.
2. Prove that the two children `[l,m)` and `[m,r)` are disjoint.
   *Hint:* Every index in the left child is less than m; every index in the right child is greater than or equal to m.
3. How many total nodes does a tree with 13 leaves have?
   *Hint:* `2n-1=25`.
4. Can node `[2,5)` be used directly for query `[1,6)`?
   *Hint:* Yes, because the node is fully covered.
5. Can node `[0,4)` be used directly for query `[1,3)`?
   *Hint:* No, we must descend.
6. What does query `[3,3)` return on a sum tree?
   *Hint:* Identity 0.
7. When updating `A[6]`, which nodes are recomputed?
   *Hint:* The leaf containing 6 and its ancestors up to the root.
8. For `n=6`, what is `S` in an iterative layout and how many padding leaves exist?
   *Hint:* `S=8`, two padding leaves.
9. Why must non-commutative queries preserve left-to-right order?
   *Hint:* String concatenation or matrix multiplication depends on order.
10. When is prefix sum preferable to a segment tree?
    *Hint:* Static array, many sum queries, no updates.
11. Why is a `4n`-cell array usually sufficient for a recursive tree?
    *Hint:* It is a simple allocation bound for a heap-indexed tree of arbitrary size.
12. Describe how to verify tree results after many updates.
    *Hint:* Compare random queries against direct scans on a reference array.

---

## 11. Correctness Proofs of Build, Query, and Update

### 11.1. Build Produces the Correct Aggregate at Every Node

Proof by induction on range length:

- **Base case:** if `r-l=1`, the node stores `A[l]`, the exact aggregate of a single-element range.
- **Inductive step:** assume both subtrees store exact aggregates for `[l,m)` and `[m,r)`. The two ranges are disjoint and their union is `[l,r)`. Combining the two child values in order yields the exact aggregate of the parent range.

Hence every node after build stores the correct value.

### 11.2. Query Returns the Exact Result Over the Requested Range

During a query:

- Disjoint nodes are skipped, contributing no out-of-range elements.
- Fully covered nodes contribute the aggregate of their exact range.
- Partially overlapping nodes split into two children without omitting or double-counting elements because the children form a disjoint partition.

At the end, the selected covered nodes form disjoint ranges whose union equals the query. Combining their aggregates in left-to-right order yields the query result.

### 11.3. Point Update Preserves the Invariant

A point update modifies exactly one leaf. After writing the new value, each ancestor node is recomputed from two already-correct children. Nodes not on the leaf-to-root path represent ranges that do not contain the updated index, so their values remain valid.

Therefore, after an update, the aggregate invariant holds for every node.

## 12. Iterative Layout and Padding

An iterative layout typically picks `S` as the smallest power of 2 such that `S≥n`. Leaves occupy `[S,2S)`:

- Leaf `S+i` stores `A[i]` for `0≤i<n`.
- Remaining leaves store the identity.
- Parent of `v` is at `v//2`; the two children are `2v` and `2v+1`.

For example, `n=5` gives `S=8`. The last three leaves are padding and represent no real elements. For sum, they store 0; for min, they store +∞ or an appropriate identity representation.

### 12.1. Iterative Query and Combination Order

When processing a range on an iterative layout, covered nodes can be collected by lifting both boundaries toward parents. If the combine operation is commutative like addition, a single result variable suffices. If non-commutative, use two accumulators:

Before the loop, shift both boundaries into the leaf region by adding `S`: `left += S`, `right += S`. The right boundary remains exclusive. If the range is empty, return the identity immediately.

```text
left_result = IDENTITY
right_result = IDENTITY

while left < right:
    if left % 2 == 1:
        left_result = combine(left_result, tree[left])
        left += 1

    if right % 2 == 1:
        right -= 1
        right_result = combine(tree[right], right_result)

    left //= 2
    right //= 2

return combine(left_result, right_result)
```

Segments taken from the left side are appended to the end of the left result. Segments taken from the right side are prepended to the start of the right result because nodes from the right may be visited in reverse order relative to the data. Finally combine left before right.

### 12.2. Padding Does Not Expand the Data Domain

Even though the iterative tree has `S` leaves, the API still accepts only queries satisfying `0≤l≤r≤n`. Do not allow queries up to `S` merely because the tree array is padded. Identities in padding leaves protect the combine operation; they do not turn padding into real elements.

## 13. Choosing an Implementation by Workload

| Requirement | Suitable approach | Reason |
|---|---|---|
| Understand partitioning clearly and debug easily | Recursive tree storing intervals | Each node's boundaries are directly visible |
| Concise code, child indices via multiplication | Recursive tree on `4n` array | No node objects needed |
| Iterative loops, no recursion | Iterative layout | Compact storage in a flat array |
| Array with n not a power of 2 | Recursive tree or iterative padding | Both work as long as API validates against n |
| Non-commutative combine | Recursive or two-accumulator iterative | Preserves left-to-right order |

A recursive tree partitions `[0,n)` directly, having exactly `n` leaves and `2n-1` logical nodes. An iterative layout has simple index arithmetic but pads up to `S`; since `n≤S<2n` for `n>1`, space remains `O(n)`.

---

**Key takeaway:** A segment tree partitions the root index domain `[0,n)` into half-open ranges. Node `[l,r)` has two children `[l,m)` and `[m,r)` that are disjoint and whose union equals the parent range; when `r-l=1`, the node is a leaf. Query `[ql,qr)` combines fully covered nodes, skips disjoint nodes, and descends when partially overlapping. Build takes `O(n)`, range queries and point updates take `O(log n)`, and space is `O(n)`. Arrays need not have power-of-two sizes; only iterative layouts typically pad to a power of 2. Keep boundary conventions, identity, and combination order consistent across all operations to avoid missing or double-counting elements.
