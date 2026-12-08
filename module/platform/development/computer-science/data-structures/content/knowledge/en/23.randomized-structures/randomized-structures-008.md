# Splitting and Merging Treaps by Key Range

A treap combines two rules: keys obey a **binary search tree (BST)**, while random priorities obey a **heap**. Thanks to these two invariants, we can split a treap into two treaps at a key boundary, or merge two treaps with disjoint ordered key ranges into a single treap.

The **split(T, k)** operation partitions keys into two ranges: the left side holds all keys smaller than k, and the right side holds all keys greater than or equal to k. The **merge(L, R)** operation joins two treaps when every key in L is smaller than every key in R. Both operations follow a single path in the tree and reattach branches; with independent random priorities, expected cost is O(log n).

Split and merge form the foundation for implementing insert, delete, key-range queries, and many treap-based data structures. The key-range precondition of merge is critical: merge is not an arbitrary union of two key sets.

This lesson belongs to the **Randomized Structures** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** course. The course builds data structure foundations through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; emphasizing **invariants, operations, and time/space complexity**. This lesson presents the two BST/heap invariants, defines key-based split, the precondition and algorithm for merge, maintaining metadata, Python implementation, and applications to insert/delete/range queries.

## 1. Treap preserves two invariants simultaneously

A treap (*tree + heap*) is a binary tree in which each node has:

- **key**: the key used for BST ordering.
- **priority**: a priority typically generated at random.
- **left**, **right**: the two subtrees.

This lesson uses the **max-heap priority** convention:

1. **BST invariant:** every key in the left subtree is smaller than the node's key; every key in the right subtree is larger than the node's key.
2. **Heap invariant:** a parent's priority is greater than the priority of each child.

Example:

~~~text
                 (key=8, priority=95)
                  /                \
       (key=3, priority=70)    (key=12, priority=80)
             /       \                 /
   (key=1,p=20)  (key=5,p=40)   (key=10,p=55)
~~~

Inorder traversal yields keys in ascending order: 1, 3, 5, 8, 10, 12. At the same time, priority at every node exceeds the priorities of its direct children.

### 1.1. Why do random priorities help keep the tree balanced?

If priorities are independent and random, priority order does not depend on key order. A treap is equivalent to the Cartesian tree determined by the `(key, priority)` pairs. With distinct priorities, the tree shape has the same distribution as a BST built from a random insertion order.

Therefore expected height is O(log n), and operations traversing a single root-to-leaf path have O(log n) expected cost.

This is an **expected guarantee over randomization**, not a worst-case bound. An unfavorable set of priorities can still produce a skewed tree of height O(n).

### 1.2. Keys and priorities have different roles

- `key` determines whether an element lies on the left or right.
- `priority` determines which node becomes the root when two subtrees are merged.

Never use priority to compare key ranges, and never choose the merge root by key. Split uses key; merge uses priority once the key-ordering precondition is satisfied.

## 2. Metadata at each node

In addition to key and priority, a treap can store metadata computed from its two subtrees. For example:

- **size**: number of nodes in the subtree rooted at this node.
- **total**: sum of values of nodes in the subtree.

For node x:

\[
size(x)=1+size(x.left)+size(x.right).
\]

\[
total(x)=value(x)+total(x.left)+total(x.right).
\]

By convention, an empty tree has `size = 0` and `total = 0`.

After every modification to left or right child, **pull/update** must be called to recompute metadata from the two children. Split and merge alter tree links, so forgetting pull is a common bug: BST and heap may still be valid, while `rank`, `kth`, or `range_sum` return wrong answers.

## 3. Split by key range

Uniform definition in this lesson:

\[
split(T,k)=(L,R)
\]

where:

- every key in L is **smaller than k**.
- every key in R is **greater than or equal to k**.
- L and R share no nodes.
- Every original node appears exactly once in one of the two results.
- Both L and R are valid treaps with original priorities preserved.

Example:

~~~text
Treap T has keys: 1, 3, 5, 7, 8, 10, 12

split(T, 7)

L (< 7):              R (>= 7):
  1, 3, 5               7, 8, 10, 12
~~~

A key equal to k belongs to R. This convention makes half-open intervals `[lo, hi)` clean: split at `lo`, then split the remainder at `hi`.

### 3.1. Case root.key < k

If `root.key < k`:

- `root` definitely belongs to L.
- The entire left subtree also has keys smaller than `root.key`, so it belongs to L.
- Only the right subtree can contain both keys smaller than k and keys from k upward.

We split the right subtree:

~~~text
                 root (< k)
                 /        \
             left       right_subtree
                           |
                       split(k)
                        /    \
                     partL   partR

Result:
L = root with right = partL
R = partR
~~~

After attaching `partL` as the new right subtree of `root`, we must pull `root`'s metadata.

### 3.2. Case root.key >= k

If `root.key >= k`:

- `root` belongs to R.
- The entire right subtree has keys larger than `root.key`, so it also belongs to R.
- Only the left subtree can contain keys in both ranges.

We split the left subtree:

~~~text
                 root (>= k)
                 /         \
          left_subtree     right
                |
             split(k)
              /    \
           partL   partR

Result:
L = partL
R = root with left = partR
~~~

After attaching `partR` as the new left subtree of `root`, pull metadata.

### 3.3. Split pseudocode

~~~text
split(root, k):
    if root is empty:
        return (None, None)

    if root.key < k:
        (a, b) = split(root.right, k)
        root.right = a
        pull(root)
        return (root, b)

    else:
        (a, b) = split(root.left, k)
        root.left = b
        pull(root)
        return (a, root)
~~~

The algorithm recurses into only one subtree at each step. The other subtrees remain intact.

## 4. Merge: joining two ordered key ranges

Definition:

\[
merge(L,R)=T
\]

with the **mandatory precondition**:

\[
\max key(L)<\min key(R).
\]

In other words, every key in L must be smaller than every key in R. If either tree is empty, the result is the other tree.

If both trees are non-empty:

1. Compare the priorities of the two roots.
2. The root with the higher priority becomes the resulting root.
3. If L's root wins, all of `L.left` stays on the left; simply merge `L.right` with R and attach the result to `L.right`.
4. If R's root wins, all of `R.right` stays on the right; simply merge L with `R.left` and attach the result to `R.left`.
5. Pull metadata of the chosen root.

Pseudocode:

~~~text
merge(L, R):
    if L is empty: return R
    if R is empty: return L

    if L.priority > R.priority:
        L.right = merge(L.right, R)
        pull(L)
        return L

    else:
        R.left = merge(L, R.left)
        pull(R)
        return R
~~~

### 4.1. Why does merge pick the root by priority?

Suppose `priority(L)` is greater than `priority(R)`. Then L must be the root by the heap invariant. Because every key in L is smaller than every key in R:

- `L.left` still contains keys smaller than `L.key`.
- `L.right` contains keys larger than `L.key`.
- All keys of R are larger than all keys in L, so R can be joined into L's right region.

We only need to merge `L.right` with R. Recursive calls continue choosing roots by priority, preserving both the BST invariant and the heap invariant.

If R's root has higher priority, the argument is symmetric: R becomes root and L is merged into `R.left`.

### 4.2. Merge is not an arbitrary union

Example:

~~~text
L has keys: 1, 5, 9
R has keys: 4, 7, 12
~~~

You must not call `merge(L,R)` under the definition above because key 9 in L is greater than key 4 in R. The result can violate the BST invariant.

To join two arbitrary key sets, a specialized treap union algorithm or inserting one tree's elements into the other is needed. Basic split/merge only accepts two already ordered key ranges.

### 4.3. Does split followed by merge restore the original tree?

If `split(T,k)` neither loses nodes nor alters priorities, and then `merge(L,R)` is called on those exact two results, we recover the same set of keys and priorities. When priorities are unique, the Cartesian tree corresponding to the key/priority order is unique, so the logical shape is also restored.

In code, split/merge are **destructive on node links**: the old root is partitioned and pointers are mutated. Do not keep multiple wrappers claiming ownership of the subtrees after a split.

## 5. Proving split and merge preserve invariants

### 5.1. Split preserves BST

Consider the case `root.key < k`:

- `root` and its left subtree have keys `< k`.
- Splitting the right subtree returns `a` with keys `< k` and `b` with keys `>= k`.
- Attaching `a` as `root.right` stays BST-valid because every key in `a` is larger than `root.key` and smaller than `k`.
- `b` is a separate valid treap.

The case `root.key >= k` is symmetric:

- `root` and its right subtree belong to R.
- Splitting the left subtree returns `a` (`<k`) and `b` (`>=k`).
- Attaching `b` as `root.left` stays BST-valid because every key in `b` is smaller than `root.key`.

### 5.2. Split preserves heap priority

Split creates no new priorities and does not change parent-child order inside untouched subtrees. `root` still has higher priority than its original children; the new subtree is attached in the position that already sat beneath `root`. Hence the heap invariant is preserved.

### 5.3. Merge preserves BST and heap

Suppose every key in L < every key in R.

- If L's root has higher priority, L's root must sit above R's root by max-heap. Merging `L.right` with R only replaces the right subtree with a treap containing keys larger than L's root.
- If R's root wins, merging L with `R.left` only replaces the left subtree with a treap containing keys smaller than R's root.
- Recursive calls preserve the same key-ordering precondition.
- The chosen root's priority is higher than the other tree's root; untouched branches already satisfy the heap invariant.

Therefore the result remains a valid treap.

## 6. Python implementation: split and merge with max-heap priority

The example uses unique integer keys and numeric values so `size` and `total` can be maintained. Priorities are generated with `random.Random`; a serial counter breaks ties only if two 64-bit random integers collide, ensuring unique priority tuples.

~~~python
import random


class TreapNode:
    __slots__ = (
        "key", "value", "priority",
        "left", "right", "size", "total",
    )

    def __init__(self, key, value, priority):
        self.key = key
        self.value = value
        self.priority = priority
        self.left = None
        self.right = None
        self.size = 1
        self.total = value


class TreapMap:
    def __init__(self, seed=None):
        self.root = None
        self._rng = random.Random(seed)
        self._serial = 0

    @staticmethod
    def _size(node):
        return 0 if node is None else node.size

    @staticmethod
    def _total(node):
        return 0 if node is None else node.total

    @classmethod
    def _pull(cls, node):
        if node is None:
            return

        node.size = (
            1 + cls._size(node.left) + cls._size(node.right)
        )
        node.total = (
            node.value
            + cls._total(node.left)
            + cls._total(node.right)
        )

    def _new_priority(self):
        self._serial += 1
        return (self._rng.getrandbits(64), self._serial)

    def _contains(self, key):
        node = self.root

        while node is not None:
            if key == node.key:
                return True
            if key < node.key:
                node = node.left
            else:
                node = node.right

        return False

    def _split(self, root, key):
        # Return (left, right):
        # all keys in left < key; all keys in right >= key.
        if root is None:
            return None, None

        if root.key < key:
            left_part, right_part = self._split(root.right, key)
            root.right = left_part
            self._pull(root)
            return root, right_part

        left_part, right_part = self._split(root.left, key)
        root.left = right_part
        self._pull(root)
        return left_part, root

    def _merge(self, left, right):
        # Precondition: all keys in left < all keys in right.
        if left is None:
            return right
        if right is None:
            return left

        if left.priority > right.priority:
            left.right = self._merge(left.right, right)
            self._pull(left)
            return left

        right.left = self._merge(left, right.left)
        self._pull(right)
        return right

    def insert(self, key, value):
        # Example policy: unique keys; do not overwrite duplicate keys.
        if self._contains(key):
            return False

        left, right = self._split(self.root, key)
        node = TreapNode(key, value, self._new_priority())

        self.root = self._merge(
            self._merge(left, node),
            right,
        )
        return True

    def _erase(self, root, key):
        if root is None:
            return None, False

        if key == root.key:
            # Both subtrees have properly ordered key ranges for merge.
            return self._merge(root.left, root.right), True

        if key < root.key:
            root.left, removed = self._erase(root.left, key)
        else:
            root.right, removed = self._erase(root.right, key)

        if removed:
            self._pull(root)

        return root, removed

    def delete(self, key):
        self.root, removed = self._erase(self.root, key)
        return removed

    def rank(self, key):
        # Number of keys strictly smaller than key.
        result = 0
        node = self.root

        while node is not None:
            if key <= node.key:
                node = node.left
            else:
                result += 1 + self._size(node.left)
                node = node.right

        return result

    def kth(self, index):
        # Element with rank index, 0-based.
        if not isinstance(index, int) or isinstance(index, bool):
            raise TypeError("index must be an integer")

        if not 0 <= index < self._size(self.root):
            raise IndexError("rank is outside the treap")

        node = self.root
        k = index

        while node is not None:
            left_size = self._size(node.left)

            if k < left_size:
                node = node.left
            elif k == left_size:
                return node.key, node.value
            else:
                k -= left_size + 1
                node = node.right

        raise AssertionError("size metadata is inconsistent")

    def range_sum(self, low, high):
        # Sum of values for keys in the half-open interval [low, high).
        if not low < high:
            return 0

        left, rest = self._split(self.root, low)
        middle, right = self._split(rest, high)

        answer = self._total(middle)

        # Merge back so the treap continues to own all nodes.
        self.root = self._merge(
            left,
            self._merge(middle, right),
        )
        return answer

    def items(self):
        result = []
        stack = []
        node = self.root

        while stack or node is not None:
            while node is not None:
                stack.append(node)
                node = node.left

            node = stack.pop()
            result.append((node.key, node.value))
            node = node.right

        return result

    def validate(self):
        seen = set()

        def visit(node, lower, upper):
            if node is None:
                return 0, 0

            identity = id(node)
            if identity in seen:
                return None
            seen.add(identity)

            if lower is not None and not lower < node.key:
                return None
            if upper is not None and not node.key < upper:
                return None

            if node.left is not None:
                if not node.priority > node.left.priority:
                    return None

            if node.right is not None:
                if not node.priority > node.right.priority:
                    return None

            left_result = visit(node.left, lower, node.key)
            if left_result is None:
                return None

            right_result = visit(node.right, node.key, upper)
            if right_result is None:
                return None

            left_size, left_total = left_result
            right_size, right_total = right_result

            expected_size = 1 + left_size + right_size
            expected_total = (
                node.value + left_total + right_total
            )

            if node.size != expected_size:
                return None
            if node.total != expected_total:
                return None

            return expected_size, expected_total

        return visit(self.root, None, None) is not None
~~~

### 6.1. Why does the example use unique keys?

When two nodes have the same key, a BST needs a specific convention: place duplicates on one side, aggregate values into one node, or expand the key into a pair `(key, unique_id)`. The example above chooses **each key appears at most once** and `insert` returns `False` if the key already exists.

If a multiset is needed, you can:
- Store a `count` and sum of values per key in one node.
- Or use a composite key `(user_key, unique_id)` so every node has a total order.

When using a composite key, split must follow the exact composite key order, not just `user_key`, if you need to separate duplicate-key records individually.

## 7. Using split and merge to insert elements

To insert `(key,value)` into a treap:

1. Check if `key` already exists when using a unique-key policy.
2. Split the treap at `key` into L with keys `< key` and R with keys `>= key`.
3. Create a new node N with `key` and a new priority.
4. Merge L with N: the condition `max(L) < key` holds.
5. Merge the result with R: `key < min(R)` holds.

~~~text
T before:
        ... keys < k ... | ... keys > k ...

split(T, k):
        L                       R

Create N(k)

merge(L, N) then merge(result, R)
                 |
                 v
                new T
~~~

Because the new key does not yet exist, every key in L is smaller than `key` and every key in R is larger than `key`. Both merge calls satisfy the precondition.

Another approach is priority-driven insertion directly, yet split/merge clearly demonstrates how to build high-level operations from the two primitives.

## 8. Using merge to delete a key

When the node with the key to delete is found:

- Remove that node from the tree.
- Merge its left and right subtrees.

The merge precondition always holds because the BST invariant guarantees:

\[
\forall x\in left,\ \forall y\in right:\ x.key<y.key.
\]

After merging, the subtree replacing the old node still contains all remaining keys and preserves both invariants. Nodes along the search path are pulled as recursion unwinds.

If the key does not exist, the tree is unchanged.

## 9. Key-range queries using two splits

To compute the sum of values of nodes with keys in the half-open interval `[lo,hi)`:

1. `split(T, lo)` into A (`<lo`) and BC (`>=lo`).
2. `split(BC, hi)` into B (`[lo,hi)`) and C (`>=hi`).
3. The aggregate of B is the result.
4. Merge A, B, C back together to restore the treap.

~~~text
T
|
split(lo)
+-------------------+
A (< lo)          BC (>= lo)
                     |
                  split(hi)
                 +---------+
              B [lo,hi)   C (>= hi)

answer = total(B)
T = merge(A, merge(B, C))
~~~

Because each node stores its subtree `total`, reading the aggregate of B takes O(1) after the two splits. Total expected time is O(log n).

This technique also applies to:
- Counting keys in a range via `size(B)`.
- Finding min/max in a range if corresponding metadata is stored.
- Deleting an entire key range by discarding B and merging A with C.
- Extracting a key range into a separate treap.

To keep the original treap intact, you must merge them back as in the example. To detach a range permanently, do not merge B back; ownership of the three treaps must be transferred explicitly.

## 10. Split by key vs. split by rank

Split by key uses the condition `node.key < k`. A useful variant is splitting by element count:

\[
split\_by\_rank(T,k)=(L,R)
\]

where L contains the k smallest keys (in inorder), and R contains the rest.

With `size` stored at each node:

- If `size(left) >= k`, split within the left subtree.
- If `size(left) < k`, `root` and the left subtree belong to L; split the right subtree with `k - size(left) - 1`.

Pseudocode:

~~~text
split_by_rank(root, k):
    if root is empty:
        return (None, None)

    left_size = size(root.left)

    if k <= left_size:
        (a, b) = split_by_rank(root.left, k)
        root.left = b
        pull(root)
        return (a, root)

    else:
        (a, b) = split_by_rank(
            root.right,
            k - left_size - 1
        )
        root.right = a
        pull(root)
        return (root, b)
~~~

The precondition is `0 <= k <= size(T)`. Split by rank is useful when a treap represents a sequence or when partitioning by position rather than by key value.

## 11. Time and space complexity

With n nodes and independent, random priorities:

| Operation | Expected | Worst-case |
| --- | --- | --- |
| Search | O(log n) | O(n) |
| Split by key | O(log n) | O(n) |
| Merge two key ranges | O(log n) | O(n) |
| Insert via split + merge | O(log n) | O(n) |
| Delete via merging two children | O(log n) | O(n) |
| Range aggregate via two splits/merges | O(log n) | O(n) |
| Rank / kth with size | O(log n) | O(n) |
| Inorder traversal | O(n) | O(n) |

Each split/merge traverses only one path in the tree, taking `O(height)` time. With independent random priorities, expected height is O(log n). However, if priorities form an ascending/descending order along keys, the treap can degenerate into a list and operations become O(n).

Memory for a treap is O(n) for nodes and metadata. Recursive split/merge uses `O(height)` call stack, expected O(log n), worst-case O(n). For large datasets or recursion-limited environments, an iterative implementation or a balanced structure with worst-case guarantees may be needed.

## 12. Common pitfalls

1. **Calling merge on two overlapping key ranges.** The result can violate the BST invariant.
2. **Confusing the split condition.** This lesson defines left as `key < k` and right as `key >= k`; keys equal to k belong to right.
3. **Choosing the merge root by key.** Merge must select roots by priority to preserve the heap invariant.
4. **Forgetting to pull after changing children.** BST/heap may remain valid while `size` and `total` become stale.
5. **Not checking for duplicate keys before insert.** The unique-key policy can be violated.
6. **Using split and accidentally dropping a branch.** Split partitions ownership; to retain all data, you must merge back.
7. **Letting two wrappers own the same node.** Split/merge in this implementation mutate links in place; do not reuse old roots as independent copies.
8. **Forgetting the ordering condition during deletion.** `Merge(left,right)` is valid because all left keys are smaller than all right keys by BST.
9. **Assuming O(log n) is worst-case.** It is expected based on random priorities; worst-case is O(n).
10. **Generating priorities dependent on key order.** Priorities must be independent of keys to achieve the randomized balance model.
11. **Failing to handle colliding priorities.** A consistent tie-breaking rule is needed for a total heap order and deterministic shape.
12. **Using duplicate keys without defining semantics.** Choose unique keys, per-node `count`, or composite keys.
13. **Confusing split by key with split by rank.** One uses a value threshold; the other uses an element count.
14. **Not restoring the treap after a destructive range query.** If only querying, the pieces must be merged back together.
15. **Ignoring metadata combine cost.** If combining takes C, split/merge takes `O(height × C)`, no longer simple `O(height)`.

## 13. Invariant checking and testing

A validator for a treap should check:

- BST: left keys `< node.key <` right keys according to propagated bounds.
- Max-heap priority: parent priority exceeds each child's priority.
- Each node appears only once, with no cycles or shared nodes.
- `size` equals `1 + size(left) + size(right)`.
- `total` equals `value + total(left) + total(right)`.

The `validate()` implementation in section 6 checks all five conditions. After each split/merge or high-level operation, verify the validator and compare inorder against a sorted reference model.

### 13.1. Testing example

~~~python
treap = TreapMap(seed=42)

for key, value in [(5, 50), (2, 20), (8, 80), (1, 10), (7, 70)]:
    assert treap.insert(key, value)

assert treap.validate()
assert treap.items() == [
    (1, 10), (2, 20), (5, 50), (7, 70), (8, 80)
]

assert treap.rank(7) == 3
assert treap.kth(2) == (5, 50)
assert treap.range_sum(2, 8) == 140

assert treap.delete(5)
assert not treap.delete(5)
assert treap.validate()
assert treap.items() == [
    (1, 10), (2, 20), (7, 70), (8, 80)
]
assert treap.range_sum(2, 8) == 90
~~~

### 13.2. Testing split and merge directly

For a treap containing keys 1, 2, 5, 7, 8:

- Splitting at 5 must yield L with `[1,2]` and R with `[5,7,8]`.
- Each part must pass the validator individually if wrapped in a treap with the same metadata.
- Merging L,R must restore inorder `[1,2,5,7,8]`.
- Total `size` and `total` before and after must match.

In the internal API, `_split` and `_merge` take root nodes and return new root nodes; they do not make copies. When testing directly, do not continue using the old root after splitting.

### 13.3. Seeded random testing

Generate a sequence of `insert`/`delete`/`range_sum` operations with a fixed seed. A reference model uses a dictionary `key → value`:

- After a successful insert, add key/value to the dictionary.
- After delete, remove the corresponding key.
- For `range_sum(lo,hi)`, sum values of keys satisfying `lo <= key < hi`.
- After each operation, compare `items()`, `rank()`, `kth()`, and `validate()`.

A fixed seed helps reproduce failures. When testing across many seeds, log the seed and minimal failing operation sequence for easier debugging.

## 14. When to use a split/merge treap?

Split/merge is especially useful when problems frequently partition and join key ranges:

- Splitting records at a key threshold.
- Querying or deleting a key range with two splits.
- Joining sorted disjoint key ranges.
- Maintaining an ordered set/map with `rank` and `kth`.
- Processing sequences using an implicit treap and split by rank.
- Dividing workloads into partitions that can be processed independently and merged back.

A treap is not necessarily the best choice for every ordered map. If an O(log n) worst-case guarantee is needed, AVL or Red-Black Trees are more suitable. A treap trades worst-case guarantees for concise split/merge implementation and good expected performance.

## 15. Practice exercises and hints

**Exercise 1.** Under the `split(T, k)` convention in this lesson, does a key equal to k go into the left tree or the right tree?

*Hint:* Left tree holds `key < k`; a key equal to k belongs to the right tree.

**Exercise 2.** A treap has keys 1, 3, 5, 7, 9. What two ranges does splitting at k=6 produce?

*Hint:* `L = {1,3,5}`; `R = {7,9}`.

**Exercise 3.** What is the mandatory precondition for `merge(L,R)` to be valid?

*Hint:* Every key in L must be smaller than every key in R, equivalent to `max(L) < min(R)` when both trees are non-empty.

**Exercise 4.** In merge, why is the root with the larger priority chosen as the resulting root?

*Hint:* The treap uses max-heap priority; a root must have higher priority than its children.

**Exercise 5.** After split, why must we pull the root as recursion unwinds?

*Hint:* One subtree was replaced by a split part; the root's `size`/`total` must be recomputed.

**Exercise 6.** To compute the sum of values for keys in `[10,20)`, at which thresholds do we split?

*Hint:* Split at 10, then split the `>=10` part at 20; the middle piece contains `[10,20)`.

**Exercise 7.** Can we merge two treaps with key ranges `{1,5,9}` and `{4,7,12}`?

*Hint:* Not with basic merge, because the max of the left tree is 9, which exceeds the min of the right tree, 4.

**Exercise 8.** A 100-node treap whose priorities increase with keys forms what tree shape in the worst case?

*Hint:* It can become a skewed list-like tree; split/merge operations then take O(n).

**Exercise 9.** If multiple records with the same `user_key` need to be stored, what policies are available?

*Hint:* Store a count/list inside one node or use a composite key `(user_key, unique_id)`.

**Exercise 10.** Does splitting and then merging back need to create any new nodes?

*Hint:* No. Both operations mutate links in place and preserve nodes/priorities; root ownership must be managed properly.

## 16. Key takeaways

- A treap simultaneously maintains the **BST invariant by key** and the **heap invariant by priority**.
- This lesson uses max-heap priority: a parent's priority exceeds its children's priorities.
- **split(T,k)** returns L containing `key < k` and R containing `key >= k`; nodes equal to k belong to R.
- Split descends a single branch per level, leaves untouched subtrees intact, and pulls metadata while unwinding.
- **merge(L,R)** is only valid when every key in L is smaller than every key in R.
- Merge selects the root with higher priority, recurses into L's right side or R's left side, and pulls.
- Insert can split at `key` and merge L, new node, and R; delete can merge the two subtrees of the deleted node.
- Range query `[lo,hi)` uses two splits; read the aggregate of the middle tree and merge back if keeping the treap intact.
- `size` and `total` must be pulled after any link change; additional metadata can be added if combining is efficient.
- With independent random priorities, split/merge and operations built on them take O(log n) expected time; worst-case is O(n).
- Split/merge are destructive on nodes in this implementation; do not let multiple roots share ownership of a tree.
- Duplicate keys require an explicit policy: unique key, count, or composite key.

Remember two questions before every operation: **are the key ranges properly ordered for merge, and which priority must become the root to preserve the heap invariant?** Split answers the key-range question by partitioning at a threshold; merge uses priority to join two already ordered ranges. Pulling metadata after every child change keeps both the structure and aggregate information consistent.
