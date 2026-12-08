# Verification and Practice

## Practicing Range Queries, Prefixes, and Historical Data Versions

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, we learn to choose arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs based on invariants, operations, and time and memory costs. For sequential data, many problems do not need to read every element on each query. We can organize prefix information, Fenwick trees, segment trees, or persistent structures to answer range queries faster and retain past states.

This lesson focuses on designing and verifying three groups of operations: computing a sum or aggregate over a range, updating data, and querying state at a historical version. The key points are specifying index conventions, structure invariants, supported update types, and the exact meaning of each version.

## 1. Define the Range Query Contract

Given a sequence `A` of `n` elements, a range query asks for an aggregate over a contiguous segment. For example:

- Sum of elements from index `l` to `r`.
- Minimum or maximum value in the range.
- Number of elements satisfying a predicate.
- Total weight of events within a time window.
- Count of records whose keys lie inside a sorted range.

Before picking a structure, specify how ranges are represented. This lesson uses the half-open interval `[l, r)`: including the element at `l` and excluding the element at `r`. The validity condition is:

\[
0 \le l \le r \le n.
\]

The segment length is `r - l`. An empty segment has `l == r`; the entire sequence is `[0, n)`. Half-open notation lets two adjacent segments `[l, m)` and `[m, r)` join cleanly without overlap or gaps.

A query API should clearly define:

1. Are start and end indices valid?
2. What does querying an empty segment return? For sum, typically the identity `0`; for min/max, specify infinity or an empty-state indicator.
3. Can the sequence be updated after construction?
4. Does the query apply to the current state or a historical version?
5. Can accumulated values overflow the numeric type?

## 2. Prefix Sums for Static Data

If the sequence never changes after construction, build a prefix sum array `P`:

\[
P[0] = 0, \qquad P[i+1] = P[i] + A[i].
\]

Then the sum over `[l, r)` is:

\[
sum(l,r) = P[r] - P[l].
\]

For example, with `A = [4, 2, 7, 1, 3]`:

| `i` | 0 | 1 | 2 | 3 | 4 | 5 |
|---|---:|---:|---:|---:|---:|---:|
| `P[i]` | 0 | 4 | 6 | 13 | 14 | 17 |

The sum of `[1, 4)` is `2 + 7 + 1 = 10`, which equals `P[4] - P[1] = 14 - 4 = 10`.

```python
class PrefixSum:
    def __init__(self, values):
        self.prefix = [0]
        for value in values:
            self.prefix.append(self.prefix[-1] + value)

    def range_sum(self, left, right):
        if not (0 <= left <= right < len(self.prefix)):
            raise IndexError("invalid query range")
        return self.prefix[right] - self.prefix[left]


data = [4, 2, 7, 1, 3]
prefix = PrefixSum(data)
assert prefix.range_sum(1, 4) == 10
assert prefix.range_sum(2, 2) == 0
assert prefix.range_sum(0, len(data)) == sum(data)
```

Because `prefix` has `n + 1` elements, `right < len(prefix)` is equivalent to `right <= n`. Queries take `O(1)` time after `O(n)` preprocessing; auxiliary space is `O(n)`. Modifying one element `A[i]` changes all prefix sums from `P[i+1]` onward, so a direct point update can cost `O(n)`.

### 2.1. When Are Prefix Sums Appropriate?

Prefix sums fit when:

- Data is mostly static or built once.
- Range-sum queries are frequent.
- Fast answers are needed without frequent point updates.

With `q` queries and no updates, scanning each range directly can cost `O(qn)` when each query spans `O(n)`. Prefix sums reduce total cost to `O(n + q)`.

### 2.2. Prefixes Are Not Limited to Sums

The prefix technique applies whenever subtracting two prefixes yields the range quantity, such as:

- Total occurrences of a character in a string.
- Count of elements matching a condition mapped to `0/1`.
- Total cost or daily event counts.

For example, set `B[i] = 1` if `A[i]` satisfies a condition, else `0`. Prefix sums of `B` give the count of matching elements in a range. However, min/max cannot be recovered by subtracting two prefixes; use structures like a sparse table for static data or a segment tree when updates occur.

## 3. Difference Arrays for Many Range Updates

If you need many updates adding a constant value across whole ranges, use a **difference array**. Define:

\[
D[0] = A[0], \qquad D[i] = A[i] - A[i-1] \quad (i > 0).
\]

When adding `x` to `[l, r)`, simply update:

\[
D[l] \mathrel{+}= x, \qquad D[r] \mathrel{-}= x \quad \text{if } r < n.
\]

After applying many updates, reconstruct the sequence via prefix sums of `D`. Each update takes `O(1)`; rebuilding the full array takes `O(n)`. This fits batching updates before reading final values, rather than answering range-sum queries immediately after every update without auxiliary structures.

Example: initially `A = [2, 2, 2, 2, 2]`, add `3` to `[1, 4)`. The initial difference array is `[2, 0, 0, 0, 0]`; after the update it becomes `[2, 3, 0, 0, -3]`. Taking prefix sums yields `[2, 5, 5, 5, 2]`.

## 4. Fenwick Trees for Point Updates and Prefix Queries

A Fenwick tree (Binary Indexed Tree, BIT) maintains sums of segments whose lengths are powers of two, determined by the lowest set bit of each index. It supports:

- Adding `delta` at one index: `O(log n)`.
- Prefix sum over `[0, r)`: `O(log n)`.
- Range sum over `[l, r)`: difference of two prefix sums, `O(log n)`.
- Space: `O(n)`.

### 4.1. 1-Based Indexing Idea

In a Fenwick tree, internal indexing typically starts at 1. Element `i` in the original array maps to `i + 1`. For internal index `i`, the lowest set bit is computed as:

\[
lowbit(i) = i \mathbin{\&} (-i).
\]

Node `i` stores the sum of a segment ending at `i` of length `lowbit(i)`. During a prefix query, repeatedly subtract `lowbit(i)` to walk non-overlapping segments. During an update, repeatedly add `lowbit(i)` to visit all ancestor nodes covering that index.

```python
class FenwickTree:
    def __init__(self, values):
        self.n = len(values)
        self.tree = [0] * (self.n + 1)
        for index, value in enumerate(values):
            self.add(index, value)

    def add(self, index, delta):
        if not (0 <= index < self.n):
            raise IndexError("invalid update index")
        i = index + 1
        while i <= self.n:
            self.tree[i] += delta
            i += i & -i

    def prefix_sum(self, right):
        # Sum over [0, right).
        if not (0 <= right <= self.n):
            raise IndexError("invalid query bound")
        result = 0
        i = right
        while i > 0:
            result += self.tree[i]
            i -= i & -i
        return result

    def range_sum(self, left, right):
        if not (0 <= left <= right <= self.n):
            raise IndexError("invalid query range")
        return self.prefix_sum(right) - self.prefix_sum(left)


values = [4, 2, 7, 1, 3]
bit = FenwickTree(values)
assert bit.range_sum(1, 4) == 10
bit.add(2, 5)  # A[2] increases from 7 to 12.
assert bit.range_sum(1, 4) == 15
```

In `prefix_sum(right)`, `right` is the exclusive upper bound per half-open convention. `right` serves directly as the internal index because Fenwick uses 1-based indexing: `[0, right)` sums nodes descending from `right`.

### 4.2. Limitations to Remember

A basic Fenwick tree excels at sums and point additions. It does not directly support all range operations. Recovering `[l, r)` from two prefixes relies on addition having an inverse (subtraction). For min/max, you cannot take `min(prefix(r), prefix(l))` to get range min.

To replace a value at `i` from `old` to `new`, you need the old value to compute `delta = new - old`, or keep the original array alongside. If updates are purely additive deltas, reading the old value is unnecessary.

## 5. Segment Trees for More General Queries

A segment tree recursively splits the array into subranges. Each node stores the combined aggregate of its managed segment. For sum, a parent stores the sum of its two children. For min, it stores the smaller value; for max, the larger value.

For a balanced binary split tree:

- Build: `O(n)`.
- Range query: `O(log n)` for any associative combine operation.
- Point update: `O(log n)`.
- Space: `O(n)`; common layouts allocate roughly `4n` array slots or `2n` in iterative form.

### 5.1. Segment Tree Invariants

Each node represents a segment `[left, right)`. Leaves represent single elements. Internal nodes store the combine result of their two children:

\[
tree[v] = combine(tree[2v], tree[2v+1]).
\]

`combine` must be associative so splitting segments in different ways yields the same result:

\[
combine(combine(a,b),c) = combine(a,combine(b,c)).
\]

For example, addition, min, max, and string concatenation are associative. For sum, the identity element is `0`; for min over finite numbers, use positive infinity or a type-appropriate sentinel. Choose the exact identity so out-of-range segments never distort results.

### 5.2. Queries and Updates

When querying `[ql, qr)`:

1. If the node's segment lies completely outside the query, return the identity element.
2. If the node's segment lies completely inside the query, return the node's stored value.
3. If partially overlapping, query both children and combine results.

For a point update at `i`, walk from root to the leaf covering `i`, replace the leaf value, and recompute ancestors along the path back up. Only `O(log n)` nodes change.

### 5.3. When to Use Lazy Propagation?

For range updates—such as adding `x` to every element in `[l, r)`—updating every leaf costs `O(n)`. **Lazy propagation** stores deferred updates on nodes covering large segments. When descending into children is needed, pending updates are pushed down to preserve invariants.

In a segment tree supporting range add and range sum, a range update and range sum query typically run in `O(log n)`. However, lazy propagation requires defining exactly how an update affects the segment aggregate. Adding `x` over length `len` increases the sum by `x * len`. That exact formula does not apply to every combine operation; derive update rules compatible with your aggregate.

## 6. Choosing a Structure for Range Queries

| Requirement | Suitable Structure | Build | Range Query | Update |
|---|---|---:|---:|---:|
| Static sequence, range sum | Prefix sum | `O(n)` | `O(1)` | Point change usually `O(n)` if rebuilt |
| Frequent point additions, range sum | Fenwick tree | `O(n log n)` via per-element adds in example | `O(log n)` | Point add `O(log n)` |
| Min/max/sum with point updates | Segment tree | `O(n)` | `O(log n)` | `O(log n)` |
| Range updates and compatible sum/min/max queries | Segment tree with lazy propagation | `O(n)` | Usually `O(log n)` | Usually `O(log n)` |
| Static data, frequent min/max queries | Sparse table | `O(n log n)` | `O(1)` for idempotent ops like min/max | Unsuitable for point updates |
| Querying past states across updates | Persistent segment tree or matching persistent structure | Depends on structure | Usually `O(log n)` | Creates new version, usually `O(log n)` new nodes per point update |

Do not pick a structure from a single operation. Estimate build frequency, query count, update count, retained versions, and memory limits. If a small array sees only a few queries, an `O(n)` direct scan can be simpler and faster than complex trees.

## 7. Historical Data Versions

Many problems require querying past states rather than only the present state. For example:

- Total revenue from day `l` to `r` as of the end of day `t`.
- Count of elements smaller than `x` in an array after the `k`-th update.
- Scoreboard state prior to an edit.
- Data on an experimental branch forked from a base version.

A naive approach copies the entire array for every version. With `q` updates on `n` elements, this can cost `O(nq)` memory. A **persistent data structure** preserves past versions by sharing unchanged structural parts and allocating new nodes only along modified paths.

### 7.1. Path Copying Idea

In a segment tree, a point update affects only nodes along the root-to-leaf path. A persistent segment tree copies nodes along that path while sharing unchanged subtrees with the previous version.

Suppose `root[k]` is the root of version `k`. When updating index `i` from version `k`, we construct a new root `root[k+1]`. The old root still points to the untouched tree. Since tree height is `O(log n)`, one update creates `O(log n)` new nodes.

```mermaid
flowchart TD
    R0[Version 0 Root] --> A0[Old Left Node]
    R0 --> B0[Old Right Node]
    R1[Version 1 Root] --> A1[New Left Node]
    R1 --> B0
    A1 --> C1[Updated Branch]
    A1 --> D0[Unchanged Subtree]
```

The diagram illustrates structural sharing: the new version gets a new path to the updated region, while unchanged branches reuse nodes from the old version. In real implementations, ensure already-created nodes are never mutated in place once referenced by multiple versions.

### 7.2. Implementing a Persistent Segment Tree for Range Sums

The Python example below treats nodes as logically immutable. Each update allocates new nodes along the path; nodes in unchanged branches are reused.

```python
class Node:
    __slots__ = ("total", "left", "right")

    def __init__(self, total, left=None, right=None):
        self.total = total
        self.left = left
        self.right = right


def build(values, left, right):
    if right - left == 1:
        return Node(values[left])
    mid = (left + right) // 2
    a = build(values, left, mid)
    b = build(values, mid, right)
    return Node(a.total + b.total, a, b)


def update(node, left, right, index, value):
    if right - left == 1:
        return Node(value)
    mid = (left + right) // 2
    if index < mid:
        new_left = update(node.left, left, mid, index, value)
        return Node(new_left.total + node.right.total,
                    new_left, node.right)
    new_right = update(node.right, mid, right, index, value)
    return Node(node.left.total + new_right.total,
                node.left, new_right)


def range_sum(node, left, right, ql, qr):
    if qr <= left or right <= ql:
        return 0
    if ql <= left and right <= qr:
        return node.total
    mid = (left + right) // 2
    return (
        range_sum(node.left, left, mid, ql, qr)
        + range_sum(node.right, mid, right, ql, qr)
    )


values = [4, 2, 7, 1, 3]
root0 = build(values, 0, len(values))
root1 = update(root0, 0, len(values), 2, 12)

assert range_sum(root0, 0, 5, 1, 4) == 10
assert range_sum(root1, 0, 5, 1, 4) == 15
assert range_sum(root0, 0, 5, 0, 5) == 17
assert range_sum(root1, 0, 5, 0, 5) == 22
```

The code assumes a non-empty sequence when calling `build`; for `n == 0`, represent an empty version explicitly or use a sentinel root. `update` assumes `0 <= index < n`, and `range_sum` assumes `0 <= ql <= qr <= n`. A production API must validate these preconditions before descending into the tree.

Each version is represented by a root. You can store `roots = [root0, root1, ...]` and query version `k` via `roots[k]` without reconstructing data. When a new version forks from an arbitrary older version, versions form a version graph (typically a tree or node-sharing DAG), not strictly a linear chain.

### 7.3. Cost of a Persistent Segment Tree

Given `n` initial elements and `q` point updates:

- Building version 0: `O(n)` nodes and `O(n)` time.
- Each update: creates `O(log n)` new nodes in `O(log n)` time.
- Each range query on a version: `O(log n)` for sum or compatible combines.
- Total space: `O(n + q log n)` nodes when retaining all versions.

This improves drastically over `O(nq)` full-array copying per update. The trade-off is pointer overhead per node, potential allocation fragmentation, and lifetime management for nodes shared across versions.

## 8. Querying Historical Snapshots by Version

Suppose versions are `0, 1, 2, ..., q`, where version `k` is the state after `k` updates. With single-element updates, a persistent segment tree supports:

```text
query(version, left, right)
update(version, index, new_value) -> new_version
```

Example:

| Version | Operation | Array After Operation |
|---:|---|---|
| 0 | Initialize | `[4, 2, 7, 1, 3]` |
| 1 | Set `A[2] = 12` | `[4, 2, 12, 1, 3]` |
| 2 | Set `A[0] = 9` from version 1 | `[9, 2, 12, 1, 3]` |

Querying `[1, 4)`:

- Version 0: `2 + 7 + 1 = 10`.
- Version 1: `2 + 12 + 1 = 15`.
- Version 2: `2 + 12 + 1 = 15`.

Version 2 can branch from version 1, or branch from version 0 with a different update. Allowing callers to specify the source root supports experimental branches without disturbing the main history.

### 8.1. Defining Version Number Semantics

A common mistake is confusing "version before the `k`-th update" with "version after the `k`-th update." Clarify explicitly:

- `version 0` is the initial state.
- Each successful update creates a new version.
- Does a failed update create a new version? Usually no.
- Do queries accept version indices in `0..q` or distinct version IDs?
- When updating from an older version, is the new version appended linearly or assigned a branch ID?

If an update does not change the value, returning the existing root avoids allocating nodes, provided the version contract allows two versions to share the exact same state.

## 9. Other Ways to Store History

Persistent segment trees are not the only choice. Several strategies exist:

| Approach | When Suitable | Cost / Limitations |
|---|---|---|
| Full array copy | Small data, few versions, simplicity prioritized | `O(n)` memory and copy time per version |
| Periodic snapshots | Periodic recovery suffices; updates between snapshots can replay | Requires storing and replaying logs; historical queries can be slow |
| Event log | Audit trails or reconstructing state over time | Must replay from nearest snapshot; requires stable event order and format |
| Copy-on-write | Many read-heavy versions, few writes | Shares unchanged portions; requires reference tracking and write-time copying |
| Persistent tree/vector | Accessing many versions with structured updates | Allocates nodes along modified paths; pointer and memory overhead |
| Rollback / undo log | Controlled backtracking along one linear history | Typically undoes in reverse order; awkward for querying arbitrary versions independently |

**Persistence** and **rollback** differ. Persistent structures keep multiple old versions queryable simultaneously. Rollback mutates current state by undoing changes from a log; once rolled back, abandoned branches may no longer be retained unless saved separately.

## 10. Practicing Verification of Range Queries and Versions

To test complex structures, use a simple reference model. For each version, store a plain array copy in tests; when updating the persistent tree, update a matching array copy and compare random queries.

### 10.1. Minimal Test Case Suite

| Group | Input / Operation | What to Confirm |
|---|---|---|
| Empty sequence | `n = 0`, query `[0,0)` | Sum is 0 or API returns empty state per contract; never dereference null root |
| Single element | `n = 1`, query `[0,1)` | Returns exact value; update yields valid new version |
| Empty range | `[k,k)` at start, middle, and end | Includes no elements; sum equals identity |
| Full sequence | `[0,n)` | Matches total array sum |
| First/last element | `[0,1)`, `[n-1,n)` | No off-by-one errors |
| Out of bounds | `l < 0`, `r > n`, `l > r` | Rejected per contract |
| Point update | Update index `0`, `n-1` | Only target index changes |
| Repeated updates | Update same index multiple times | New version reflects latest; old versions keep old values |
| History branching | Create two versions from same root | Both branches stay independent without overwriting each other |
| Negative values | Sequence with negatives | Prefix sums and segment trees work if numeric type supports negatives |
| Large numbers | Values near type limits | No silent overflow; use wide-enough types or overflow checks |

### 10.2. Differential Testing Against Direct Computation

A simple test generates a small array and checks every possible range against `sum(values[left:right])`:

```python
def check_all_ranges(values, range_sum):
    n = len(values)
    for left in range(n + 1):
        for right in range(left, n + 1):
            expected = sum(values[left:right])
            actual = range_sum(left, right)
            assert actual == expected, (left, right, expected, actual)
```

For persistent structures, run checks on every root. After each update, verify old roots still return old answers and the new root matches the new reference array.

### 10.3. Checking Invariants

- **Prefix sum:** `P[0] == 0`; `P[i+1] - P[i] == A[i]` if keeping the original array for checks.
- **Fenwick:** each node holds the exact sum of the segment defined by `lowbit(i)`; prefix sums match direct addition.
- **Segment tree:** parent value equals combine of its two children; leaves match current data.
- **Persistent segment tree:** shared nodes are never mutated in place; each root represents its exact version state; new nodes per update scale with tree height.

### 10.4. Randomized Update Sequence Testing

A simple property-based workflow:

1. Generate a small initial array containing negatives, zeros, and duplicates.
2. Build the structure and a reference copy.
3. Repeat many times: randomly pick a valid point update or range query.
4. For queries, compute the expected result directly on the copy and compare.
5. For persistent updates, pick a random older version as source, create a new version, and save its matching copy.
6. Finally, randomly query all created versions to confirm history remained immutable.
7. Record the seed and operation trace on failure for reproducibility.

Supplement random tests with fixed cases for `n = 0`, `n = 1`, head/tail updates, and empty ranges; random generation may hit those key scenarios too infrequently.

## 11. Complexity Analysis and Arithmetic Limits

Let `n` be element count, `q` be update count, and `h = O(log n)` be balanced tree height.

| Structure | Build | Range Sum Query | Point Update | Space |
|---|---:|---:|---:|---:|
| Direct scan | `O(1)` | `O(n)` | `O(1)` | `O(1)` auxiliary |
| Prefix sum | `O(n)` | `O(1)` | `O(n)` if rebuilt | `O(n)` |
| Fenwick tree | `O(n log n)` in the simple loop build example | `O(log n)` | `O(log n)` | `O(n)` |
| Segment tree | `O(n)` | `O(log n)` | `O(log n)` | `O(n)` |
| Persistent segment tree | `O(n)` | `O(log n)` per version | `O(log n)` new nodes | `O(n + q log n)` retaining all versions |

With negative values, prefix sums remain valid since the formula uses addition and subtraction. However, under fixed-width integer types, intermediate sums can overflow even when the final range answer fits in range. Use sufficiently wide types, overflow checks, or arbitrary-precision integers when needed.

The `O(log n)` complexity assumes balanced segment trees and `O(1)` combine cost. If each node stores a large object or `combine` costs `O(k)`, multiply by that factor. For persistent trees, new node count is `O(log n)`, though allocator, pointer, and lifetime overhead can add notable practical cost.

## 12. Common Mistakes

1. **Mixing `[l,r]` and `[l,r)`:** corrupts segment lengths and boundary queries. Pick one convention and use it consistently.
2. **Forgetting prefix arrays have `n + 1` elements:** `P[r] - P[l]` holds only under that definition.
3. **Using prefix sums for frequently updated data:** a single point update can force recomputing many prefixes.
4. **Mixing 0-based and 1-based indices in Fenwick trees:** updates must start at `index + 1`; queries for `[0, r)` start at `i = r`.
5. **Calling `lowbit` on index 0 in the update loop:** `i += i & -i` makes zero progress when `i == 0`; internal Fenwick indices must start at 1.
6. **Using prefix differences for min/max:** subtraction does not recover range min/max.
7. **Wrong identity element in a segment tree:** out-of-range segments corrupt outcomes if the identity mismatches the combine operation.
8. **Mutating persistent nodes in place:** silently alters older versions sharing those nodes.
9. **Ambiguous version numbering:** failing to specify whether a version reflects state before or after the `k`-th update.
10. **Not testing history branching:** updating from an older root can accidentally corrupt another branch if node sharing is flawed.
11. **Ignoring integer overflow:** large sums can exceed type limits even when every individual element is valid.
12. **Retaining all versions without budgeting memory:** persistence lowers copy cost yet still adds `O(log n)` nodes per update.

## 13. Selection and Practice Workflow

When facing a range-query problem, answer in order:

1. Is data static or updated? If static, prefix sums or a sparse table may suffice.
2. Which aggregate is queried? Sums suit prefixes/Fenwick; min/max or general combines usually need a segment tree.
3. Are updates single-point or range-wide? Range updates may need lazy propagation.
4. Are historical queries needed? If yes, consider persistent structures, snapshots, or event logs.
5. Is branching from older versions required? If yes, persistent structures beat linear rollback.
6. How many versions and what memory limits exist? Estimate new node counts and lifetime management costs.
7. Are index conventions, empty ranges, invalid updates, and overflow defined?
8. Do you have a reference model to check queries across all versions?

Prefix sums answer static range-sum queries rapidly; Fenwick trees balance point updates and sum queries; segment trees support diverse combines and flexible updates; persistent segment trees retain historical states by sharing unchanged parts. Choose structures matching real query and update patterns, then verify via boundary cases and reference models so every version upholds invariants.
