# Lazy Propagation for Range Updates

An array often needs to support two common operations: **adding a value to every element in a range** and **computing the sum of any range**. Updating each element directly can take time proportional to the range length. Using static prefix sums gives fast queries, yet one update invalidates all subsequent prefixes. A **segment tree with lazy propagation** solves both requirements in `O(log n)` per operation.

The idea behind lazy propagation is deferring updates down to child nodes. When an update covers the entire range managed by a node, we immediately update the sum stored at that node and record a **lazy tag**. Only when a later operation needs to descend into part of that range is the tag propagated down to its children. That way, we avoid touching every leaf on each range update.

This lesson belongs to the **Range Queries** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** course. The course builds data structure foundations through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while teaching invariants, operations, and time/space complexity to select appropriate structures. This lesson focuses on **lazy propagation for range updates**, with range add and range sum as the primary example, then extending to range assignment and how to compose multiple tag types.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why a standard segment tree needs lazy propagation for whole-range updates.
2. Describe the node invariant: the node's sum already reflects updates applied to its entire range, even if its children have not yet received the tag.
3. Distinguish `apply`, `push`, and `pull`.
4. Implement range add and range sum on half-open ranges `[l, r)`.
5. Explain why both updates and queries have `O(log n)` complexity in a standard segment tree.
6. Combine range assignment and range addition by composing lazy tags in the right order.
7. Identify updates that admit simple lazy tags versus those requiring more advanced structures.
8. Handle empty ranges, empty arrays, negative numbers, and index boundaries.
9. Compare lazy segment trees with prefix sums, difference arrays, and Fenwick trees.
10. Spot common bugs when pushing tags, updating sums, or merging child results.

## 2. Problem: Range Updates and Range Sum Queries

Given an array:

```text
A = [2, 1, 3, 4, 5]
```

The application needs to support:

- `range_add(1, 4, 10)`: add `10` to elements at indices `1`, `2`, `3`.
- `range_sum(0, 5)`: get the sum of the entire array.
- `range_add(2, 5, -2)`: subtract `2` from elements in the trailing range.
- `range_sum(1, 4)`: get the sum of any range.

If updating directly:

```text
for i in range(left, right):
    A[i] += delta
```

then a range update of length `k` takes `O(k)`, up to `O(n)`. A segment tree normally answers range sum queries in `O(log n)`, but if each range update still visits every leaf, that advantage is lost. Lazy propagation allows storing updates at nodes representing large ranges.

## 3. Which Ranges Does a Segment Tree Manage?

A segment tree is a binary tree in which each node manages a contiguous range of the array. This lesson uses the half-open convention:

\[
[l,r)=\{l,l+1,\ldots,r-1\}.
\]

A node managing `[l,r)`:

- If `r-l=1`, the node is a leaf, representing `A[l]`.
- If `r-l>1`, split at `mid=(l+r)//2`.
- The left child manages `[l,mid)`.
- The right child manages `[mid,r)`.

Example with `n=5`:

```text
                         [0,5)
                       /       \
                  [0,2)         [2,5)
                  /   \         /    \
              [0,1) [1,2)   [2,3)  [3,5)
                                      / \
                                  [3,4) [4,5)
```

Each node stores the sum of elements in the range it manages. The number of leaves does not have to be a power of two; recursive range splitting handles every `n`.

## 4. Why Do Range Updates Need Lazy Propagation?

Suppose a node manages `[0,8)` and we want to add `5` across that whole range. Updating every leaf would touch eight elements. However, the parent node already stores the sum of the entire range, so the new sum simply needs:

\[
\operatorname{sum}'=\operatorname{sum}+5\cdot 8.
\]

We can update the parent node's sum immediately, then record that every element in the range still needs to receive `+5` whenever an operation descends into its children.

That is a lazy tag:

```text
Node [0,8):
    sum  = old sum + 5 * 8
    lazy = 5

Child nodes do not need updating immediately.
```

When a later query or update touches only `[0,3)`, we must push the tag `5` down to both children before handling a single branch separately. Otherwise, the child data would be stale and produce wrong results.

## 5. Core Invariant of a Lazy Segment Tree

For the range add/range sum problem, each node `v` managing `[l,r)` stores:

- `sum[v]`: the **current true sum** of all elements in `[l,r)`, already including every update applied to the node.
- `lazy[v]`: the addition amount already reflected in `sum[v]` that has not yet been propagated down to its child nodes.

Key invariant:

**`sum[v]` is always up to date for the entire range managed by the node. Tag `lazy[v]` only indicates pending work to propagate to children; it does not mean the node's own sum is outdated.**

If the node is a leaf, there are no children to push to. If the node has two children and no pending tag, the node's sum equals the sum of its two children:

\[
sum[v]=sum[left(v)]+sum[right(v)].
\]

If `lazy[v]` is non-zero, the node's sum already includes that pending addition, whereas the two child sums may not yet include it. After `push`, the children are updated and the parent's tag is cleared; the parent's sum remains accurate.

Understanding this distinction clearly prevents common bugs: updating the tag while forgetting to update `sum`, or updating `sum` twice when pushing the tag.

## 6. Three Internal Operations: apply, push, and pull

Lazy propagation typically revolves around three operations:

| Operation | Role |
|---|---|
| `apply(node, segment, delta)` | Apply an update to the entire range managed by a node |
| `push(node, segment)` | Propagate pending tags from a node down to its children |
| `pull(node)` | Recompute a node's info from its children after they have been updated |

### 6.1. Apply

Adding `delta` to every element in a range of length `len=r-l` increases the sum by `delta*len`:

\[
\boxed{sum[v]\mathrel{+}=delta\cdot(r-l)}
\]

At the same time:

\[
\boxed{lazy[v]\mathrel{+}=delta.}
\]

No need to iterate over elements or children.

### 6.2. Push

If a node has tag `lazy[v]=d` and has two children:

- Call `apply` on the left child with the left range length.
- Call `apply` on the right child with the right range length.
- Reset `lazy[v]=0`.

The tag is pushed down once to each child. The parent's sum does not change because the sum of the two children after receiving the tag still equals the sum stored at the parent.

### 6.3. Pull

After recursively updating one or both children, recompute:

\[
\boxed{sum[v]=sum[left(v)]+sum[right(v)].}
\]

Call `pull` only after the children reflect all relevant updates. If a node still holds an unpushed tag, never overwrite the parent sum with stale child sums.

## 7. Pseudocode for apply, push, and pull

For a node managing `[l,r)`:

```text
APPLY(v, l, r, delta):
    sum[v] += delta * (r - l)
    lazy[v] += delta

PUSH(v, l, r):
    if r - l == 1:
        return

    if lazy[v] == 0:
        return

    mid = (l + r) // 2
    d = lazy[v]

    APPLY(left(v), l, mid, d)
    APPLY(right(v), mid, r, d)

    lazy[v] = 0

PULL(v):
    sum[v] = sum[left(v)] + sum[right(v)]
```

Each child's segment bounds are passed separately to `APPLY`, because when `n` is not a power of two, the two child segments may have different lengths.

## 8. Range Update: range add

We want to add `delta` to every element in the query range `[ql,qr)`.

At a node managing `[l,r)`:

1. If the two ranges are disjoint, do nothing.
2. If `[l,r)` lies completely inside `[ql,qr)`, call `apply` and stop at this node.
3. If partially overlapping, call `push` to synchronize the children.
4. Recursively update both children.
5. Call `pull` to recompute the parent's sum.

Pseudocode:

```text
RANGE-ADD(v, l, r, ql, qr, delta):
    if qr <= l or r <= ql:
        return

    if ql <= l and r <= qr:
        APPLY(v, l, r, delta)
        return

    PUSH(v, l, r)
    mid = (l + r) // 2

    RANGE-ADD(left(v), l, mid, ql, qr, delta)
    RANGE-ADD(right(v), mid, r, ql, qr, delta)

    PULL(v)
```

The key to efficiency: when a node is fully covered, the algorithm stops right at that node instead of descending to every leaf.

## 9. Range Sum Query: range sum

A range sum query `[ql,qr)` also has three cases:

1. Disjoint: return `0`, the additive identity.
2. Fully covered: return `sum[v]`.
3. Partially overlapping: `push` first, then sum the results from both children.

Pseudocode:

```text
RANGE-SUM(v, l, r, ql, qr):
    if qr <= l or r <= ql:
        return 0

    if ql <= l and r <= qr:
        return sum[v]

    PUSH(v, l, r)
    mid = (l + r) // 2

    left_sum = RANGE-SUM(left(v), l, mid, ql, qr)
    right_sum = RANGE-SUM(right(v), mid, r, ql, qr)

    return left_sum + right_sum
```

Because `push` propagates the tag to the children and clears the parent's tag without changing the parent's sum, `pull` is not needed solely for answering a query. For range sums, `push` preserves the parent node's sum.

## 10. Step-by-Step Example

Given:

```text
A = [2, 1, 3, 4, 5]
```

Perform `range_add(1, 4, 10)`, adding `10` to `[1,4)`:

```text
new A = [2, 11, 13, 14, 5]
Total array sum = 45
```

The segment tree does not necessarily update every leaf right away. Nodes representing fully covered subranges receive tag `+10`; deeper child nodes may remain unchanged.

Next, query `range_sum(0, 3)`. If a node holding a tag covers a larger range, the algorithm must `push` before descending into the partially overlapping branch. After receiving the tag, the child sums reflect the new values and the query returns:

\[
2+11+13=\boxed{26}.
\]

Finally, `range_add(2, 5, -2)` produces:

```text
final A = [2, 11, 11, 12, 3]
Total array sum = 39
sum(1,4) = 11 + 11 + 12 = 34
```

Results do not depend on whether tags have been pushed all the way down. They depend on the invariant: a node's sum is always accurate for the range it manages.

## 11. Python Implementation: range add and range sum

The code below uses a recursive tree with half-open ranges `[left,right)`. Each node stores a sum and a pending addition:

```python
class LazyRangeSum:
    def __init__(self, values):
        self.n = len(values)
        capacity = max(1, 4 * self.n)
        self.tree = [0] * capacity
        self.lazy = [0] * capacity

        if self.n:
            self._build(1, 0, self.n, values)

    def _build(self, node, left, right, values):
        if right - left == 1:
            self.tree[node] = values[left]
            return

        mid = (left + right) // 2
        self._build(node * 2, left, mid, values)
        self._build(node * 2 + 1, mid, right, values)
        self._pull(node)

    def _apply(self, node, left, right, delta):
        self.tree[node] += delta * (right - left)
        self.lazy[node] += delta

    def _push(self, node, left, right):
        if right - left == 1 or self.lazy[node] == 0:
            return

        mid = (left + right) // 2
        delta = self.lazy[node]
        self._apply(node * 2, left, mid, delta)
        self._apply(node * 2 + 1, mid, right, delta)
        self.lazy[node] = 0

    def _pull(self, node):
        self.tree[node] = (
            self.tree[node * 2] + self.tree[node * 2 + 1]
        )

    def _check_range(self, left, right):
        if not (0 <= left <= right <= self.n):
            raise IndexError("invalid half-open range")

    def range_add(self, left, right, delta):
        self._check_range(left, right)
        if left == right:
            return
        self._range_add(1, 0, self.n, left, right, delta)

    def _range_add(self, node, left, right, ql, qr, delta):
        if qr <= left or right <= ql:
            return

        if ql <= left and right <= qr:
            self._apply(node, left, right, delta)
            return

        self._push(node, left, right)
        mid = (left + right) // 2
        self._range_add(node * 2, left, mid, ql, qr, delta)
        self._range_add(node * 2 + 1, mid, right, ql, qr, delta)
        self._pull(node)

    def range_sum(self, left, right):
        self._check_range(left, right)
        if left == right:
            return 0
        return self._range_sum(1, 0, self.n, left, right)

    def _range_sum(self, node, left, right, ql, qr):
        if qr <= left or right <= ql:
            return 0

        if ql <= left and right <= qr:
            return self.tree[node]

        self._push(node, left, right)
        mid = (left + right) // 2
        return (
            self._range_sum(node * 2, left, mid, ql, qr)
            + self._range_sum(node * 2 + 1, mid, right, ql, qr)
        )

    def total(self):
        return 0 if self.n == 0 else self.tree[1]
```

Public methods validate bounds before making recursive calls. An empty array still supports querying `[0,0)` returning `0`; updating an empty range is a no-op.

## 12. Usage and Verification with Examples

```python
values = [2, 1, 3, 4, 5]
st = LazyRangeSum(values)

print(st.range_sum(0, 5))  # 15

st.range_add(1, 4, 10)
print(st.range_sum(0, 5))  # 45
print(st.range_sum(0, 3))  # 26

st.range_add(2, 5, -2)
print(st.range_sum(0, 5))  # 39
print(st.range_sum(1, 4))  # 34
print(st.range_sum(2, 2))  # 0
```

When verifying an implementation, compare it against a plain array updated directly on small tests:

```python
values = [2, 1, 3, 4, 5]
st = LazyRangeSum(values)
plain = values[:]

operations = [
    ("add", 1, 4, 10),
    ("add", 2, 5, -2),
    ("add", 0, 2, 3),
]

for kind, left, right, delta in operations:
    st.range_add(left, right, delta)
    for i in range(left, right):
        plain[i] += delta

    for ql in range(len(plain) + 1):
        for qr in range(ql, len(plain) + 1):
            assert st.range_sum(ql, qr) == sum(plain[ql:qr])
```

This is differential testing: using a plain array as an oracle for the optimized structure on small datasets.

## 13. Complexity of Lazy Propagation

For a balanced binary segment tree over `n` elements:

| Operation | Complexity |
|---|---:|
| Build | `O(n)` |
| Range add | `O(log n)` |
| Range sum | `O(log n)` |
| Memory | `O(n)` |

Why are range updates and queries `O(log n)`?

- Any contiguous interval decomposes into `O(log n)` canonical nodes in the segment tree.
- Only a few boundary paths must descend across levels; each level has a constant number of boundary nodes.
- When a node is fully covered, the lazy tag lets us stop there instead of descending to leaves.
- `apply`, `push`, and `pull` each take `O(1)` per node.

Without lazy propagation, updating every leaf would take `O(n)` in the worst case for a range update.

## 14. Why Push Before Descending into a Partial Range?

Suppose a parent node managing `[0,8)` has `lazy=5`. The parent sum increased by `5*8`, while its two children have not received the addition yet:

```text
                [0,8)
            sum is up to date
               lazy = +5
              /         \
         [0,4)           [4,8)
        old sum         old sum
```

If we query only `[0,2)` without pushing, the algorithm reads the stale child sum and returns a result short by `5` for every element in that range. Thus we must push before processing a partial segment of a node.

Conversely, if a query takes all of `[0,8)`, we can return `sum` at the parent immediately without pushing. The parent sum is already accurate; propagating the tag down is unnecessary for that query.

Concise rule:

- **Full cover:** use information at the current node.
- **Partial cover:** push before descending.
- **After updating children:** pull to update the parent.

## 15. Extension: Range Assignment and Range Addition

Besides adding a value, an application may need to set every element in a range to `x`:

- `range_add(l,r,d)`: `A[i] ← A[i]+d`.
- `range_assign(l,r,x)`: `A[i] ← x`.

Both can be supported with lazy propagation for sum queries. However, the tag is no longer a single addition value; we must represent and **compose update order**.

One way to store the tag:

```text
has_set[v]   // whether an assignment is pending
set_value[v] // value to assign
add_value[v] // pending addition amount
```

We use the convention: if `has_set[v]` is true, `set_value[v]` already incorporates every addition arriving after the assignment; `add_value[v]` is then kept at `0`.

### Applying Assignment

For a segment of length `len`:

\[
sum[v]=x\cdot len.
\]

Set:

```text
has_set[v] = true
set_value[v] = x
add_value[v] = 0
```

A new assignment overwrites all older tags because every value in the range will become `x`.

### Applying Addition

For addition `d`:

\[
sum[v]\mathrel{+}=d\cdot len.
\]

If the node already has a pending assignment, add directly to the assigned value:

```text
if has_set[v]:
    set_value[v] += d
else:
    add_value[v] += d
```

Thus, `set(5)` followed by `add(3)` equals `set(8)`.

## 16. Composition Order of Lazy Tags

Updates are non-commutative; swapping order changes the outcome:

| Updates in order | Final result on each element |
|---|---|
| `add(3)` then `add(2)` | Total addition of `5` |
| `set(5)` then `add(2)` | Assigned to `7` |
| `add(2)` then `set(5)` | Assigned to `5` |
| `set(5)` then `set(9)` | Assigned to `9` |

With the `has_set`, `set_value`, `add_value` representation above:

- `apply_set(x)` replaces prior tags: enable `has_set`, set `set_value=x`, clear `add_value`.
- `apply_add(d)` increments `set_value` if a set is active; otherwise add to `add_value`.
- When pushing, propagate the set to children first (if any), then propagate the add (if any), then clear the parent's tags.

Because the convention folds additions into `set_value` whenever `has_set=true`, both tag types do not coexist at a node in this implementation. If using an alternative representation allowing both tags to remain pending together, push order must preserve the exact function composition order.

## 17. Tag Implementation for Range Assign + Range Add + Range Sum

The extension below shows tag management; tree structure and range-splitting rules match the earlier example:

```text
APPLY-SET(v, l, r, x):
    sum[v] = x * (r - l)
    has_set[v] = true
    set_value[v] = x
    add_value[v] = 0

APPLY-ADD(v, l, r, d):
    sum[v] += d * (r - l)
    if has_set[v]:
        set_value[v] += d
    else:
        add_value[v] += d

PUSH(v, l, r):
    if r - l == 1:
        return

    mid = (l + r) // 2

    if has_set[v]:
        APPLY-SET(left(v), l, mid, set_value[v])
        APPLY-SET(right(v), mid, r, set_value[v])
        has_set[v] = false

    if add_value[v] != 0:
        d = add_value[v]
        APPLY-ADD(left(v), l, mid, d)
        APPLY-ADD(right(v), mid, r, d)
        add_value[v] = 0
```

`range_assign` has the same recursive structure as `range_add`: if fully covered, call `APPLY-SET`; if partially covered, `PUSH`, recurse on both children, and `PULL`. Sum queries also push when descending partially.

## 18. Viewing a Lazy Tag as a Transformation

A general way to think about it is treating each per-element update as a function:

\[
f(x)=a x+b.
\]

For the sum of a range of length `len`:

\[
\boxed{sum'=a\cdot sum+b\cdot len.}
\]

Operations:

- Add `d`: `a=1`, `b=d`.
- Assign `x`: `a=0`, `b=x`.
- Multiply by `c`: `a=c`, `b=0`.

If the existing tag is `f(x)=a_f x+b_f` and a new tag applied afterward is `g(x)=a_g x+b_g`, the composed tag is:

\[
g(f(x))=(a_g a_f)x+(a_g b_f+b_g).
\]

Composition order is critical: the newly applied tag wraps outside the older function. This is the general way to design lazy propagation for affine updates when data types and combine operations allow.

Not every update can be represented by a constant-size tag. You must ensure enough information is maintained to update node aggregates and compose tags accurately.

## 19. Other Queries: Range Minimum and Range Maximum

Lazy propagation is not limited to sums. For nodes storing minimums:

- Adding `d` to every element in a range increases `min` by exact `d`.
- An additive tag can still be stored and pushed down in the same way.

For nodes storing maximums, range addition also increases `max` by `d`.

However, choose the aggregate and `apply` formula accordingly:

| Aggregate | How does range add affect it? |
|---|---|
| Sum | `sum += d * len` |
| Minimum | `min += d` |
| Maximum | `max += d` |

If a node stores multiple fields (e.g., sum, min, and max), `apply` must update every field using its respective formula.

## 20. Not Every Range Update Has a Simple Lazy Tag

For example, suppose we want to **cap above** all elements in a range:

\[
A[i]\leftarrow\min(A[i],x)
\]

If nodes only store sum and length, we cannot compute the new sum solely from `sum`, `len`, and `x`. Two ranges with identical sums can have different value distributions and thus yield different sums after `chmin`.

An advanced technique like **Segment Tree Beats** stores extra info (such as maximum, second maximum, and count of maximum) along with conditions to apply updates quickly at a node. When those conditions fail, the algorithm must descend further.

Before designing a lazy tag, ask:

1. Can the new aggregate be computed from the old aggregate, range length, and tag?
2. Can two tags be composed into a single constant-size tag?
3. On push, can the tag be passed to each child while preserving its exact meaning?

If the answer is no, extra metadata or a different structure is required.

## 21. Half-Open Ranges, Boundaries, and Empty Arrays

This lesson uses `[l,r)` and requires:

\[
0\le l\le r\le n.
\]

Cases:

- `[0,n)`: full array.
- `[i,i+1)`: single element.
- `[i,i)`: empty range.
- `[0,0)`: empty range at the start.
- `[n,n)`: empty range at the end.

For empty ranges:

- `range_add(l,l,d)` leaves data unchanged.
- `range_sum(l,l)` returns `0`.

An empty array has `n=0` and builds no meaningful root node; the API can define `sum(0,0)=0` and update `[0,0)` as a no-op. Do not invoke recursive helpers on a zero-length segment.

If a problem uses 1-based indexing or closed ranges, convert at the API boundary. For example, closed range `[L,R]` corresponds to half-open `[L,R+1)` after converting to 0-based.

## 22. Comparison with Prefix Sums, Difference Arrays, and Fenwick Trees

| Structure | Range sum query | Range-add update | Best-fit model |
|---|---:|---:|---|
| Static prefix sum | `O(1)` | `O(n)` to fix index in worst case | Immutable data |
| Difference array | Not a direct dynamic query | `O(1)` per range update if only final array is needed | Many offline updates, read results at the end |
| Single Fenwick tree | `O(log n)` for prefix/range sum | Supports `O(log n)` point updates | Prefix sums and point updates |
| Two Fenwick trees | `O(log n)` | `O(log n)` for range add + range sum | Range addition updates, sum queries |
| Lazy segment tree | `O(log n)` | `O(log n)` for many range updates with valid tags | Flexible range queries and updates |

If updates are offline and only the final array is needed at the end, a difference array is usually simpler. If both range add and range sum are needed online, either two Fenwick trees or a lazy segment tree can fit. A lazy segment tree is more flexible when aggregates and tags are complex.

## 23. Common Mistakes

| Mistake | Consequence | Correct approach |
|---|---|---|
| Recording tag without updating sum | Parent returns stale sum | `apply` must update aggregate immediately |
| Updating sum without saving tag | Later descent loses updates at children | Store unpropagated update amount |
| Partial update without push | Children use stale data | Push before recursing |
| Partial query without push | Query reads stale child aggregate | Push before reading a partial range |
| Full cover still descending to leaves | Loses `O(log n)` efficiency | Apply tag at fully covered node |
| Forgetting pull after updating children | Parent sum mismatches children | Pull after update branches |
| Using wrong range length | Sum increases by wrong amount on apply | Multiply delta by `r-l` |
| Pushing the same tag twice | Update is doubled | Clear parent tag after propagating |
| Pulling when parent tag is unpushed | Overwrites accurate sum with stale child sums | Push before handling partial overlap |
| Not handling empty ranges | Recurses on zero-length segment | Return no-op or 0 at API |
| Mixing inclusive and half-open | Off-by-one at boundary | Stick to one convention throughout |
| Range set overwriting add in wrong order | Result depends on wrong update order | Compose tags chronologically |
| Using a single lazy integer for both set and add | Cannot represent assignments | Use set state tag or general transformation |
| Assuming every update has an O(1) lazy tag | May lack info to update aggregate | Check map and compose feasibility |

## 24. Practice Exercises

**Exercise 1 — Apply.** A node managing 6 elements has sum `20`. Add `4` to the entire range. What are the new sum and lazy tag?

**Hint:** New sum `20+4·6=44`; pending add tag is `4`.

**Exercise 2 — Query.** Why doesn't a query covering a node's entire range need to push tags?

**Hint:** The node's aggregate already reflects updates over the whole range; pushing is only needed when descending partially.

**Exercise 3 — Partial query.** A parent has `lazy=3`, and children have not received the tag. What must a query for half of a child range do first?

**Hint:** Push the tag down to both children before querying the relevant branch.

**Exercise 4 — Pull.** After updating left and right children, how is the parent node's sum computed?

**Hint:** `sum[parent]=sum[left]+sum[right]`.

**Exercise 5 — Length.** Why must applying range add multiply `delta` by `r-l`?

**Hint:** There are `r-l` elements, and each element increases by `delta`.

**Exercise 6 — Tag order.** `set(5)` then `add(2)` is equivalent to what operation? What about `add(2)` then `set(5)`?

**Hint:** `set(7)` and `set(5)`, respectively.

**Exercise 7 — Static array.** If there are only sum queries and no updates, should a lazy segment tree be used?

**Hint:** Usually no; prefix sums are simpler and answer in `O(1)`.

**Exercise 8 — Offline.** If there are many range adds and only the final array is needed, which structure may fit?

**Hint:** Difference array.

**Exercise 9 — Range minimum.** When adding `d` to an entire range, how does the minimum change?

**Hint:** `min += d`.

**Exercise 10 — Chmin.** Why are storing only sum and length insufficient for updating `A[i]=min(A[i],x)`?

**Hint:** The value distribution is needed; two ranges with identical sum/length can yield different sums after capping above.

**Exercise 11 — Invariant.** State the meaning of `lazy[v]` in range add/range sum.

**Hint:** An update already reflected in `sum[v]`, but not yet propagated down to child nodes.

**Exercise 12 — Testing.** Build a small test with overlapping adds, negative adds, empty queries, and full-array queries; compare against a plain array.

**Hint:** Use an array as an oracle and check every valid `[l,r)` after each update.

## 25. Lazy Propagation Design Checklist

Before implementing, verify:

1. **Aggregate:** Does each node store sum, min, max, or other info?
2. **Interval:** Is `[l,r)` used consistently?
3. **Apply:** Which formula updates the aggregate from tag and range length?
4. **Tag meaning:** Does the tag represent updates not yet reflected at the node, or already reflected at the node but not yet at children?
5. **Push:** Is the order of pushing tags to children correct?
6. **Compose:** How do two consecutive updates compose?
7. **Pull:** When must parent nodes be recomputed?
8. **Full cover:** Does it stop at the node and save the tag?
9. **Partial cover:** Does it push before descending?
10. **Query:** Does a node's aggregate reflect every update on its range?
11. **Empty range:** Are updates no-ops and sums returning the identity?
12. **Data type:** Could sums and `delta × length` overflow?
13. **Workload:** Are prefix sums, difference arrays, Fenwick trees, or lazy segment trees best suited?
14. **Update family:** Can the update map aggregates and compose tags in constant time?
15. **Validation:** Is it cross-checked against a plain array on small tests and overlapping updates?

## 26. Summary

**Lazy propagation enables segment trees to handle range updates without descending to every element.** When a node is fully covered, we update the node's aggregate and save a lazy tag; when an operation needs to descend into part of a node, we push the tag down to its children. After updating children, we pull to restore the parent's aggregate.

For range add and range sum, each node stores total `sum` and pending addition `lazy`. Adding `d` to a range of length `len` increases sum by `d·len` and increases tag by `d`. Thanks to the segment tree's canonical range decomposition, build takes `O(n)`, each range add and range sum takes `O(log n)`, and space is `O(n)`.

When supporting both range assignment and range addition, represent tag state and compose updates chronologically: a new assignment overwrites previous state, whereas an addition after an assignment increases the assigned value. For more complex updates, verify whether aggregates can be updated from existing node info. **Node invariants, the apply formula, and tag push order** are the three pillars determining lazy propagation correctness.
