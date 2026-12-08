# Principles of Adding Auxiliary Information to a Base Tree

## 1. When a search tree needs to answer more than finding a key

A balanced binary search tree can find, insert, and delete keys in O(log n) time. However, many problems need to ask more about an entire subtree or a range of keys:

- What position does this element occupy in ascending order?
- Which key is the k-th element?
- What is the sum of values of the keys in a range?
- How many nodes are in this subtree?
- Among the intervals stored in the subtree, what is the largest right endpoint?
- Does any interval intersect the query interval?

If each query had to traverse many nodes to compute the answer on its own, the advantage of a balanced tree could disappear. One solution is an **augmented tree**: keep a base tree, then add auxiliary information at each node to summarize the subtree below that node.

The auxiliary information must be maintained whenever the tree changes. When designed well, we can update the metadata from the current node and the metadata of its two subtrees in O(1). Since the base tree has O(log n) height, updating metadata along the insertion, deletion, or rebalancing path also usually takes only O(log n).

In the **Augmented Trees** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, this lesson presents the general principles for adding auxiliary information to a base tree. We will define the metadata invariant, how to recompute it from the left and right children, how to handle rotations, and then use subtree size and subtree sum to build rank, select, and range-sum queries. At the end of the lesson, a treap illustrates how to combine multiple metadata fields on the same tree.

**After this lesson, you will be able to:**

1. Explain how an augmented tree differs from a base search tree.
2. State the metadata invariant at each node.
3. Determine when metadata can be recomputed in O(1) from the node and its two subtrees.
4. Maintain metadata across insertions, deletions, value updates, and rotations.
5. Use subtree size to support rank and select.
6. Use maximum-endpoint metadata to support interval intersection queries.
7. Analyze the time and space costs of an augmented tree.

## 2. Base tree and auxiliary information

An augmented tree consists of two conceptual layers:

- **Base tree:** the structure that maintains shape and ordering, such as a balanced AVL BST, Red-Black Tree, or Treap.
- **Metadata:** additional information stored at each node, describing a property of the entire subtree rooted at that node.

For example, a BST node can store:

```text
Node
  key
  value
  left
  right

  size       # number of nodes in the subtree
  subtreeSum # sum of values in the subtree
```

`key`, `left`, `right` form the search tree. `size` and `subtreeSum` are the augmented metadata.

If `left` and `right` are the two subtrees of node x, we want:

\[
size(x)=1+size(x.left)+size(x.right)
\]

and:

\[
sum(x)=value(x)+sum(x.left)+sum(x.right).
\]

Convention for the metadata of an empty tree:

\[
size(\varnothing)=0,\qquad sum(\varnothing)=0.
\]

Thanks to this convention, the recomputation formula does not need too many special-case checks.

### 2.1. Metadata describes the subtree, not just the current node

`value(x)` is the data attached directly to node x. In contrast, `subtreeSum(x)` is the sum of every node in the subtree rooted at x, including x, its left subtree, and its right subtree.

Metadata is useful because it summarizes a large region of the tree. When an algorithm skips an entire subtree, metadata lets it use the result for that region without traversing every node.

### 2.2. Do not replace the base tree's invariants

Adding `size`, `sum`, or `maxEnd` does not change the BST rule:

\[
key(left)<key(x)<key(right)
\]

under the unique-keys convention in this lesson.

If the base tree is an AVL tree, the height and balance-factor invariants must still hold. If it is a Red-Black Tree, the color and black-path rules must still hold. Metadata is an additional layer of invariants; it does not repair a broken base tree.

## 3. Principles for recomputing metadata

A maintainable design usually has a function that recomputes metadata for a node. We call this function `pull`, `recompute`, or `update`.

General pattern:

\[
M(x)=F(M(x.left),\,data(x),\,M(x.right)).
\]

Where:

- `M(x)` is the metadata of the subtree rooted at x.
- `data(x)` is the data at node x itself.
- `F` combines the metadata of the two children and the node's data.

If F runs in O(1), we can recompute metadata at a node in constant time.

### 3.1. Example pull function for size and sum

```python
def size(node):
    return node.size if node is not None else 0


def total(node):
    return node.subtree_sum if node is not None else 0


def pull(node):
    if node is None:
        return

    node.size = 1 + size(node.left) + size(node.right)
    node.subtree_sum = (
        node.value
        + total(node.left)
        + total(node.right)
    )
```

Every operation that modifies a subtree must call `pull` in bottom-up order. You must not compute a parent's metadata before its children's metadata has been updated.

### 3.2. Other simple metadata

| Metadata | Formula at node x | Purpose |
| --- | --- | --- |
| `size` | `1 + size(left) + size(right)` | Rank, select, node counting |
| `sum` | `value + sum(left) + sum(right)` | Sum over a key range |
| `minKey` | Min of key and two child mins | Smallest key in the subtree |
| `maxKey` | Max of key and two child maxes | Largest key in the subtree |
| `height` | `1 + max(height(left), height(right))` | Tree balancing |
| `maxEnd` | Max of end at node and two child maxes | Interval tree |
| `hash` | Combine hashes of node and two children | Comparing/identifying tree contents |

Not every piece of metadata is useful for every problem. Only add fields that serve a specific query or help maintain the base tree.

## 4. Metadata and associative combination

Many kinds of metadata can be viewed as the result of combining in inorder traversal order:

1. Metadata of the left subtree.
2. Data at the node.
3. Metadata of the right subtree.

For example, sum is an additive combination:

\[
sum(x)=sum(left)+value(x)+sum(right).
\]

Addition is associative, so how elements are grouped does not change the result.

### 4.1. Monoids as a useful model

A monoid consists of:

- A set of values.
- An associative operation `⊗`.
- An identity element `e` such that `e ⊗ a = a ⊗ e = a`.

Examples:

| Metadata | Combination operation | Identity element |
| --- | --- | --- |
| Sum | Addition | 0 |
| Count | Addition | 0 |
| Maximum | Max | -∞ |
| Minimum | Min | +∞ |
| GCD | GCD | 0 |
| String concatenation | Concatenation | Empty string |

When the combination is associative, metadata can be recomputed across subtree blocks without expanding them into a list of elements.

However, not all metadata is just a simple monoid. `height`, `size`, or a multi-field pair of values can still be recomputed in O(1), as long as the formula only needs the metadata of the two children and the node's data.

### 4.2. Order can matter

For sum, reordering elements does not change the result. But for string concatenation, ordered hashing, or prefix/suffix metadata, the left–node–right order must be preserved:

\[
M(x)=M(left)\otimes data(x)\otimes M(right).
\]

You must not arbitrarily change it to `data(x) ⊗ M(left) ⊗ M(right)` if the combination operation is not commutative.

## 5. Why augmentation can preserve logarithmic complexity

Suppose the base tree has n nodes and always maintains O(log n) height. An insertion or deletion usually modifies structure only along a number of paths of length O(log n), plus a bounded number of rotations or rotations with total cost of the same order.

If each node's metadata is recomputed in O(1):

- Each node along the path requires only constant work.
- Each rotation changes only a fixed number of nodes.
- Metadata can be recomputed at the newly modified nodes.

Therefore, the cost of updating metadata does not increase the time complexity order:

\[
O(\log n)\times O(1)=O(\log n).
\]

### 5.1. Key conditions

The argument above requires the following conditions:

1. The base tree actually maintains O(log n) height or an equivalent guarantee.
2. Metadata at a node can be recomputed from the node's data and the metadata of a fixed number of subtrees.
3. Metadata recomputation takes O(1), or has a separately analyzed cost.
4. Every structural change updates metadata in the right order.

If the metadata requires traversing the entire subtree to recompute, each `pull` can take O(n), and the logarithmic advantage is lost.

### 5.2. Unbalanced base trees

If you use a plain BST, the height can become O(n). Then:

- Search can take O(n).
- Insertion/deletion can take O(n).
- Updating metadata along the path can also take O(n).

Augmentation does not balance the tree by itself. It only adds information to the base structure.

## 6. Maintaining metadata on insertion

When inserting a key into a BST, we walk from the root down to the new leaf position. After creating the node, we walk back up to the ancestor nodes and recompute metadata:

```text
INSERT(x, key, value):
    if x is null:
        return new_node(key, value)

    if key < x.key:
        x.left = INSERT(x.left, key, value)
    else if key > x.key:
        x.right = INSERT(x.right, key, value)
    else:
        update value at x

    PULL(x)
    return x
```

If the base tree is self-balancing, rotations may occur after insertion. In that case, metadata must be recomputed at the nodes whose links were changed by the rotations.

### 6.1. Inserting an existing key

Duplicate-key semantics must be clearly defined:

- Reject duplicate keys.
- Update the value of the existing key.
- Store multiple records with the same key using a list or secondary key.

If the value is updated, `size` does not change, but `sum` can change. Therefore, `pull` must still be called along the path back to the root.

## 7. Maintaining metadata on deletion

Deleting a node has three cases:

1. Leaf node: remove the node.
2. Node with one child: link the node's parent to its only child.
3. Node with two children: replace the node with its successor/predecessor, or merge the two subtrees.

After changing links, the metadata of affected nodes must be recomputed bottom-up.

For AVL or Red-Black Trees, deletion can also trigger rebalancing. Every rotation or related color/structural change must preserve both the base tree invariants and the metadata invariant.

### 7.1. Metadata must not blindly keep stale values

Suppose a subtree has sum 100 and we delete a node with value 7. If we only delete the node without updating the sum on its ancestors, the metadata remains 100 even though the true sum is only 93.

A subsequent query could return a wrong result while the BST shape still looks valid. Therefore, checking key order alone is not enough to verify an augmented tree.

## 8. Maintaining metadata across rotations

Rotations change parent–child relationships without changing the inorder traversal of the BST.

Consider a left rotation at node x, where y is the right child of x:

```text
Before left rotation:        After left rotation:

      x                           y
     / \                         / \
    A   y                       x   C
       / \                     / \
      B   C                   A   B
```

After the rotation:

- `x.right = B`.
- `y.left = x`.
- y becomes the root of the rotated subtree.

Node x's metadata must be recomputed first because x has received new children. Only then is y's metadata computed, because y's left subtree is the newly updated x.

```python
def rotate_left(x):
    y = x.right
    if y is None:
        raise ValueError("left rotation requires a right child")

    x.right = y.left
    y.left = x

    pull(x)  # lower node first
    pull(y)  # new root after x is valid
    return y
```

Right rotation is symmetric:

```python
def rotate_right(y):
    x = y.left
    if x is None:
        raise ValueError("right rotation requires a left child")

    y.left = x.right
    x.right = y

    pull(y)
    pull(x)
    return x
```

### 8.1. Why does pull order matter?

After a left rotation, y's metadata depends on the metadata of its new left subtree, x. If y is computed before x, it will read the old `size` or `sum` of x and store an incorrect result.

Practical rule: **recompute the lower node first, then compute the higher node** following the direction of metadata dependency.

### 8.2. Metadata can depend on tree shape

`size` and `sum` depend on the set of nodes in the subtree, not on the balanced shape of the subtree. Therefore, they can be easily recomputed after rotation.

`height`, however, depends on the current shape, though it can still be computed from the heights of the two children in O(1). More complex metadata may require dedicated formulas to preserve across rotations.

## 9. Important example: subtree size

Store `size(x)` as the number of nodes in the subtree rooted at x:

\[
size(x)=1+size(x.left)+size(x.right).
\]

Example:

```text
             20 [size=7]
            /  \
       10 [3]   30 [3]
         / \      / \
        5  15    25  40

size(10) = 3
size(30) = 3
size(20) = 1 + 3 + 3 = 7
```

The `size` metadata tells us how many keys are in each subtree. Thanks to this, we can skip an entire subtree when searching for an element by order.

## 10. Select query: finding the k-th element

Assume unique keys are sorted in ascending order and `k` uses 0-based indexing:

- `k = 0` is the smallest key.
- `k = 1` is the second smallest key.
- `k = n-1` is the largest key.

At node x, let:

\[
L=size(x.left).
\]

Then:

- If `k < L`, the target element is in the left subtree.
- If `k = L`, x itself is the target element.
- If `k > L`, go to the right subtree with the new index `k-L-1`.

Pseudocode:

```text
SELECT(x, k):
    L = SIZE(x.left)

    if k < L:
        return SELECT(x.left, k)
    if k == L:
        return x
    return SELECT(x.right, k - L - 1)
```

Each step descends into exactly one branch. For a balanced tree, the select query takes O(log n).

### 10.1. Example

With keys in order:

```text
[5, 10, 15, 20, 25, 30, 40]
```

We have:

- `select(0) = 5`.
- `select(3) = 20`.
- `select(6) = 40`.

At root 20, if the left subtree has size 3, then `select(3)` returns the root immediately because there are exactly three keys before it.

### 10.2. Bounds checking

If `k < 0` or `k >= size(root)`, the query is invalid. The API should raise an error or return `None` according to the documented convention, rather than accessing an empty subtree and causing a confusing error.

## 11. Rank query: finding the position of a key

`rank(key)` can be defined as the number of keys smaller than `key`. For an existing key, this is its 0-based position in ascending order.

When passing through a node x:

- If `key <= x.key`, continue to the left.
- If `key > x.key`, every key in the left subtree and x itself are smaller than key; add `size(x.left)+1`, then go right.

Pseudocode:

```text
RANK(x, key):
    result = 0

    while x is not null:
        if key <= x.key:
            x = x.left
        else:
            result += SIZE(x.left) + 1
            x = x.right

    return result
```

If key does not exist, the result is its insertion position in sorted order, i.e., the number of keys smaller than key. This is often a useful definition for `lower_bound rank`.

With a balanced tree, rank takes O(log n).

## 12. Combining size and sum for key-range sum queries

If each node also stores `subtree_sum`, we can compute the sum of values of all keys smaller than a threshold without traversing every node.

When moving right from node x, we can add the entire:

\[
sum(x.left)+value(x)
\]

because all keys in the left subtree and x itself are smaller than the keys in the right branch.

Definitions:

- `prefixSumLT(t)`: sum of values of keys strictly less than t.
- `prefixSumLE(t)`: sum of values of keys less than or equal to t.

The sum over the closed interval [low, high] is:

\[
rangeSum(low,high)=prefixSumLE(high)-prefixSumLT(low).
\]

Each prefix sum follows a single path from the root to a leaf, so it costs O(log n) on a balanced tree. The difference of two prefix sums is still O(log n).

### 12.1. Why does this still work when values are negative?

We are summing values over keys belonging to two disjoint prefixes and subtracting the prefix sums. Addition and subtraction remain valid when some values are negative. Non-negative values are not required.

### 12.2. What about duplicate keys?

The example above assumes each key appears once. If multiple records with the same key are needed, we can:

- Merge them into one node with a `count` and the group's total value.
- Use a composite key `(key, unique_id)` to create a total order.
- Store a bucket of records at the node.

In that case, the size/rank formula must count either the number of records or the number of distinct keys, depending on the API definition.

## 13. Another example: interval tree with maxEnd metadata

An interval tree stores intervals [low, high], usually organized as a BST by low. To quickly find an interval intersecting a query [qLow, qHigh], each node can store:

\[
maxEnd(x)=\max(
high(x),
maxEnd(x.left),
maxEnd(x.right)
).
\]

The `maxEnd` metadata is the largest right endpoint in the entire subtree.

For an empty subtree, we can adopt `maxEnd(∅) = -∞` so that the max formula is always well-defined.

Two closed intervals [a,b] and [c,d] intersect when:

\[
a\le d\quad\text{and}\quad c\le b.
\]

Therefore, an interval [low,high] intersects the query [qLow,qHigh] when:

\[
low\le qHigh\quad\text{and}\quad high\ge qLow.
\]

### 13.1. Using maxEnd to skip subtrees

If:

\[
maxEnd(x.left)<qLow,
\]

then every interval in the left subtree ends before qLow. No interval in the left subtree can intersect the query, so the entire left subtree can be skipped.

If `maxEnd(x.left) >= qLow`, the left subtree can still contain an intersecting interval; we prioritize searching there.

The `maxEnd` metadata helps prune regions guaranteed to contain no answer. Finding a single intersecting interval usually only needs to follow one suitable search path. If all intersecting intervals must be listed, we must traverse subtrees that could still contain answers, and the cost depends on the number of results and visited nodes.

### 13.2. Duplicate keys in an interval tree

Multiple intervals can share the same low. To create a unique BST ordering, use a composite key `(low, interval_id)` or store multiple intervals in a bucket. `maxEnd` is still the max of all right endpoints in the subtree.

## 14. An augmented treap with size and sum

To see multiple metadata fields coexist, let us build a treap storing (key, value) pairs:

- BST invariant: keys on the left are smaller than the node's key; keys on the right are larger.
- Heap invariant: a parent's priority is no smaller than its children's priorities.
- `size`: number of nodes in the subtree.
- `subtree_sum`: sum of values in the subtree.

A treap uses random priorities to achieve O(log n) expected height. This guarantee is expected, not strict worst-case; if worst-case guarantees are needed, an AVL or Red-Black Tree can be used with the same metadata principles.

### 14.1. The pull function

```python
def pull(node):
    if node is None:
        return

    left_size = node.left.size if node.left else 0
    right_size = node.right.size if node.right else 0
    left_sum = node.left.subtree_sum if node.left else 0
    right_sum = node.right.subtree_sum if node.right else 0

    node.size = 1 + left_size + right_size
    node.subtree_sum = node.value + left_sum + right_sum
```

This is the single place where both metadata fields are recomputed. Isolating the formula in one function keeps insert, delete, merge, and rotation from duplicating the logic.

### 14.2. Python implementation

The following implementation uses unique integer keys and integer values. Reinserting a key replaces its current value. `select` uses 0-based indexing; `rank` counts smaller keys; `range_sum` uses a closed interval.

```python
from dataclasses import dataclass
from typing import Optional
import random


@dataclass
class TreapNode:
    key: int
    value: int
    priority: int
    left: Optional["TreapNode"] = None
    right: Optional["TreapNode"] = None
    size: int = 1
    subtree_sum: int = 0

    def __post_init__(self):
        self.subtree_sum = self.value


class AugmentedTreap:
    def __init__(self, seed=0):
        self.root = None
        self._rng = random.Random(seed)

    @staticmethod
    def _size(node):
        return node.size if node is not None else 0

    @staticmethod
    def _sum(node):
        return node.subtree_sum if node is not None else 0

    @classmethod
    def _pull(cls, node):
        if node is None:
            return
        node.size = 1 + cls._size(node.left) + cls._size(node.right)
        node.subtree_sum = (
            node.value + cls._sum(node.left) + cls._sum(node.right)
        )

    @classmethod
    def _rotate_right(cls, y):
        x = y.left
        if x is None:
            raise ValueError("right rotation requires a left child")

        y.left = x.right
        x.right = y

        cls._pull(y)
        cls._pull(x)
        return x

    @classmethod
    def _rotate_left(cls, x):
        y = x.right
        if y is None:
            raise ValueError("left rotation requires a right child")

        x.right = y.left
        y.left = x

        cls._pull(x)
        cls._pull(y)
        return y

    @classmethod
    def _merge(cls, left, right):
        if left is None:
            return right
        if right is None:
            return left

        if left.priority >= right.priority:
            left.right = cls._merge(left.right, right)
            cls._pull(left)
            return left

        right.left = cls._merge(left, right.left)
        cls._pull(right)
        return right

    @classmethod
    def _insert(cls, node, key, value, priority):
        if node is None:
            return TreapNode(key, value, priority)

        if key == node.key:
            node.value = value
            cls._pull(node)
            return node

        if key < node.key:
            node.left = cls._insert(node.left, key, value, priority)
            if node.left.priority > node.priority:
                node = cls._rotate_right(node)
        else:
            node.right = cls._insert(node.right, key, value, priority)
            if node.right.priority > node.priority:
                node = cls._rotate_left(node)

        cls._pull(node)
        return node

    @classmethod
    def _delete(cls, node, key):
        if node is None:
            return None

        if key < node.key:
            node.left = cls._delete(node.left, key)
        elif key > node.key:
            node.right = cls._delete(node.right, key)
        else:
            return cls._merge(node.left, node.right)

        cls._pull(node)
        return node

    def _find_node(self, key):
        node = self.root
        while node is not None:
            if key < node.key:
                node = node.left
            elif key > node.key:
                node = node.right
            else:
                return node
        return None

    def insert(self, key, value):
        priority = self._rng.randrange(1 << 30)
        self.root = self._insert(self.root, key, value, priority)

    def delete(self, key):
        if self._find_node(key) is None:
            return False
        self.root = self._delete(self.root, key)
        return True

    def select(self, index):
        if index < 0 or index >= self._size(self.root):
            raise IndexError("rank index outside the tree")

        node = self.root
        while node is not None:
            left_size = self._size(node.left)

            if index < left_size:
                node = node.left
            elif index == left_size:
                return node.key, node.value
            else:
                index -= left_size + 1
                node = node.right

        raise RuntimeError("invalid subtree size metadata")

    def rank(self, key):
        result = 0
        node = self.root

        while node is not None:
            if key <= node.key:
                node = node.left
            else:
                result += self._size(node.left) + 1
                node = node.right

        return result

    def _prefix_sum(self, key, inclusive):
        result = 0
        node = self.root

        while node is not None:
            belongs = (
                node.key < key
                or (inclusive and node.key == key)
            )

            if belongs:
                result += self._sum(node.left) + node.value
                node = node.right
            else:
                node = node.left

        return result

    def range_sum(self, low, high):
        if low > high:
            return 0
        return (
            self._prefix_sum(high, inclusive=True)
            - self._prefix_sum(low, inclusive=False)
        )

    def __len__(self):
        return self._size(self.root)

    def validate(self):
        seen = set()

        def check(node):
            if node is None:
                return True, 0, 0, None, None

            identity = id(node)
            if identity in seen:
                # A node is referenced more than once: the tree has a cycle
                # or two branches share the same node.
                return False, 0, 0, None, None
            seen.add(identity)

            ok_left, size_left, sum_left, min_left, max_left = check(node.left)
            ok_right, size_right, sum_right, min_right, max_right = check(node.right)

            ordered = (
                (max_left is None or max_left < node.key)
                and (min_right is None or node.key < min_right)
            )
            heap_ok = (
                (node.left is None or node.left.priority <= node.priority)
                and (node.right is None or node.right.priority <= node.priority)
            )

            expected_size = 1 + size_left + size_right
            expected_sum = node.value + sum_left + sum_right
            metadata_ok = (
                node.size == expected_size
                and node.subtree_sum == expected_sum
            )

            minimum = min_left if min_left is not None else node.key
            maximum = max_right if max_right is not None else node.key

            return (
                ok_left and ok_right and ordered and heap_ok and metadata_ok,
                expected_size,
                expected_sum,
                minimum,
                maximum,
            )

        return check(self.root)[0]


tree = AugmentedTreap(seed=7)
for key, value in [(20, 5), (10, 2), (30, 7), (25, 4), (40, 1)]:
    tree.insert(key, value)

assert len(tree) == 5
assert tree.select(0) == (10, 2)
assert tree.select(2) == (25, 4)
assert tree.rank(25) == 2
assert tree.range_sum(20, 30) == 16
assert tree.validate()

tree.insert(25, 6)  # update value without adding a new key
assert len(tree) == 5
assert tree.range_sum(20, 30) == 18
assert tree.delete(20)
assert tree.select(1) == (25, 6)
assert tree.validate()
```

## 15. Reading the implementation: where is metadata maintained?

In the treap above, several points are worth noting:

- `_pull` is the only place that recomputes `size` and `subtree_sum`.
- `_insert` calls `_pull` while unwinding after inserting or updating a value.
- `_rotate_left` and `_rotate_right` recompute the lower node first, then the new root.
- `_merge` recomputes metadata at every node whose child link changes.
- `_delete` uses `_merge` when removing a node and recomputes metadata along the unwinding path.
- `select`, `rank`, and `range_sum` only read metadata; they do not traverse the whole tree.
- `validate` checks BST ordering, heap priority, size, and subtree sum.

A treap has O(log n) expected height with independent random priorities. Thus, the operations above have O(log n) expected time. In the worst case, a treap can still skew to O(n); the metadata does not eliminate this possibility.

| Operation | Augmented Treap | Augmented AVL/Red-Black |
| --- | ---: | ---: |
| Find key | O(log n) expected | O(log n) worst-case |
| Insert/delete | O(log n) expected | O(log n) worst-case |
| Rank/select | O(log n) expected | O(log n) worst-case |
| Sum over key range | O(log n) expected | O(log n) worst-case |
| Metadata per node | O(1) fixed fields | O(1) fixed fields |

The recursive implementations in the example can reach O(n) recursion depth in the worst case of a treap. For untrusted input or very large keys, consider an iterative version or a tree with a worst-case height guarantee.

## 16. Can we add multiple metadata fields to the same tree?

Yes. A node can simultaneously store:

```text
Node
  key
  value
  left
  right
  priority

  size
  subtree_sum
  subtree_min
  subtree_max
  max_interval_end
```

Each field must have its own update formula and be computed inside the same `pull` function.

For example:

\[
subtreeMin(x)=\min(value(x),subtreeMin(left),subtreeMin(right)).
\]

\[
subtreeMax(x)=\max(value(x),subtreeMax(left),subtreeMax(right)).
\]

If each field recomputes in O(1), a fixed total number of metadata fields still keeps `pull` at O(1) with respect to n. However, the constant time and memory overhead per node increase.

If the number of fields grows with n or the metadata contains a large structure that must be copied on each update, the cost is no longer constant. You must analyze the actual size of the metadata.

## 17. Which metadata is suitable for augmentation?

Good metadata typically has three characteristics:

1. Answers or assists an important query.
2. Can be recomputed from the children's metadata and the data at the node.
3. Can be maintained after every structural operation without scanning the entire subtree.

Examples:

| Need | Metadata | Queries supported |
| --- | --- | --- |
| Count elements under a node | `size` | Rank, select |
| Sum values in a subtree | `subtree_sum` | Key-range sums |
| Largest endpoint of intervals | `maxEnd` | Finding intersecting intervals |
| Minimum/maximum value | `subtree_min`, `subtree_max` | Pruning or extremum queries |
| Count nodes by color/type | Per-group counters | Counting by attribute |
| Hash of subtree contents | `subtree_hash` | Fast tree content comparison, finding duplicate candidates |

A hash is only a probabilistic fingerprint; if you need to prove two trees are identical, you still have to handle collisions or compare contents.

## 18. Limitations and common design mistakes

### Mistake 1 — Metadata has no precise definition

Before writing code, write down as a formula what the metadata describes. If you cannot clearly state which subtree it represents, it is easy to under-update or over-update.

### Mistake 2 — Recomputing metadata by re-traversing the subtree

If `pull(x)` traverses all nodes beneath x, every update can become very expensive. The goal is to use the metadata of the two children to recompute in O(1) or at a controlled cost.

### Mistake 3 — Forgetting to update after rotations

Rotations preserve BST ordering but change the subtrees of two nodes. Old metadata no longer accurately describes the new subtrees.

### Mistake 4 — Computing parent before child

Parent metadata may depend on child metadata. Updates must be performed in bottom-up order.

### Mistake 5 — Only updating metadata on insertion

Deletion, value updates, merge, split, and rotation can also change subtree contents. Every code path that alters structure must maintain the invariant.

### Mistake 6 — Thinking augmentation balances the tree by itself

The `size` metadata does not balance a plain BST. To achieve O(log n), the base tree needs an appropriate height guarantee.

### Mistake 7 — Using insufficient metadata to decide a query

For example, `maxEnd` helps prune subtrees guaranteed to have no intersecting interval, but it does not contain the list of all intersecting intervals itself. Reporting queries still have to visit and output the results.

### Mistake 8 — Not defining how duplicate keys are handled

Rank and select differ depending on whether you count distinct keys or individual records. Semantics must be determined before designing `size`.

### Mistake 9 — Oversized metadata

Adding large arrays or lists to every node can sharply increase memory usage and make copying/merging metadata expensive. Prefer compact summaries.

### Mistake 10 — Validator only checks BST ordering

A tree can maintain valid key ordering while `size` or `sum` is already wrong. An augmented tree validator must also check metadata.

## 19. How to validate an augmented tree

A general validator should check:

1. Base tree invariants: BST ordering, AVL balance, or the corresponding Red-Black/Treap rules.
2. For each node, recompute the expected metadata from the node's data and its two children's metadata.
3. Compare stored metadata with expected metadata.
4. Check auxiliary indices or external pointers if any exist.
5. After sequences of insertions, deletions, updates, and rotations, re-run the whole-tree check in the development environment.

Metadata can be checked with a postorder traversal: verify children first, then compute the correct value for the parent node.

In production, it is not necessary to run a whole-tree validator after every operation because of its O(n) cost. During development and testing, however, it catches metadata update bugs early.

## 20. Self-check exercises

**Exercise 1 — Metadata definition.** For each node x, write the formula for the number of nodes in its subtree from the sizes of its two children.

**Exercise 2 — Computing sum.** If value(x)=8, the left subtree sum is 12, and the right subtree sum is -3, what is subtree_sum(x)?

**Exercise 3 — Recomputation.** Why can a pull function compute size and sum in O(1)?

**Exercise 4 — Logarithmic condition.** Why is O(1) metadata recomputation alone not enough to guarantee O(log n) insertion?

**Exercise 5 — Rotations.** After a left rotation at x, why must pull(x) be called before pull(y)?

**Exercise 6 — Select.** At node x, the left subtree has size 4. With 0-based index k=4, which node is the target element?

**Exercise 7 — Rank.** When finding rank(key) and moving right from x, why must size(x.left)+1 be added?

**Exercise 8 — Range sum.** Write the formula for the sum of values of keys in the closed interval [L,R] using prefixSumLT and prefixSumLE.

**Exercise 9 — Intervals.** Why does maxEnd(left) < queryLow allow skipping the entire left subtree?

**Exercise 10 — Duplicate keys.** State two ways to represent multiple records with the same key while keeping a clear order.

**Exercise 11 — Multiple metadata fields.** If a node has 5 metadata fields, each recomputed in O(1), what is the cost of pull with respect to n?

**Exercise 12 — Validator.** Besides BST ordering, what must a validator check in an augmented treap storing size and subtree_sum?

### Selected answer hints

- **Exercise 1:** `size(x)=1+size(x.left)+size(x.right)`.
- **Exercise 2:** `8+12-3=17`.
- **Exercise 3:** It only needs to read two size/sum values from the children and the node's value, then perform a fixed number of operations.
- **Exercise 4:** The base tree must also have O(log n) height; a plain BST can skew to O(n).
- **Exercise 5:** y's metadata depends on the metadata of its new left subtree x; x must be valid first.
- **Exercise 6:** Node x itself, because there are exactly four elements before it in the left subtree.
- **Exercise 7:** Every key in the left subtree and x itself are smaller than key when we move right.
- **Exercise 8:** `prefixSumLE(R) - prefixSumLT(L)`.
- **Exercise 9:** Every interval in the left subtree has a right endpoint at most maxEnd(left), so all of them end before queryLow and cannot intersect.
- **Exercise 10:** Store a bucket at the key's node; or use a composite key `(key, unique_id)`.
- **Exercise 11:** O(1) with respect to n, because only a fixed number of metadata fields are computed.
- **Exercise 12:** BST ordering, heap priority, correct size, correct subtree_sum, and cycle-free child structure.

## 21. Key takeaways

An augmented tree keeps a base tree and adds metadata summarizing the subtree at each node. The metadata invariant typically takes the form `M(x)=F(M(left), data(x), M(right))`. If F can be computed in O(1), we can maintain the information along the insertion/deletion path and after rotations with small overhead; for operations to stay O(log n), the base tree must also maintain O(log n) height. `size` metadata supports rank/select, `subtree_sum` supports key-range sums, and `maxEnd` supports pruning subtrees in interval intersection queries. Any link change must recompute child nodes before parent nodes, and a validator must check both base tree invariants and metadata. Choose compact metadata with a clear formula that directly serves a required query.
