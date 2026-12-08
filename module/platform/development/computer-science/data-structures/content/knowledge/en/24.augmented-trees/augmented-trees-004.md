# Selecting Elements by Rank and Computing the Rank of a Key

A balanced binary search tree can support search, insertion, and deletion in `O(log n)`. If each node also stores the number of elements in its subtree, we can answer two order queries:

- **Select(k):** find the element at the `k`-th position in ascending order.
- **Rank(key):** compute the position of a key in ascending order, or the position where it would be inserted if it does not yet exist.

This is a classic example of an **augmented tree**: we add metadata to nodes, maintain that metadata after every structural change, and use it to skip an entire subtree during queries.

This lesson belongs to the **Augmented Trees** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; emphasizing invariants, operations, and time/space complexity to choose the right structure. This lesson focuses on **selecting elements by rank and computing the rank of a key**, covering the subtree size invariant, select/rank algorithms, handling duplicate and absent keys, updating metadata in AVL rotations, and a complete Python implementation.

After this lesson, you will be able to:

- Explain why an ordinary search tree lacks enough information for fast rank selection.
- Maintain `subtree_size` for each node under an exact invariant.
- Find the `k`-th element by comparing `k` with the left subtree size.
- Compute a key's rank by summing sizes of subtrees guaranteed to be smaller than the key.
- Define rank clearly when duplicate or absent keys exist.
- Correctly update metadata after insertions, deletions, and AVL rotations.
- Analyze `O(log n)` worst-case time on balanced trees and `O(n)` space.
- Recognize when an augmented tree is more suitable than a sorted array or hash table.

## 1. The ordering problem on a set of keys

Suppose we store the numbers:

`[5, 10, 20, 25, 30, 40]`.

Possible queries include:

- What is the `1`-st smallest element?
- What is the `4`-th smallest element?
- What position does key `25` occupy?
- How many keys are smaller than `25`?
- If `26` is inserted, where will it sit?

If using a sorted array:

- `select(k)` accesses directly by index in `O(1)`.
- `rank(key)` can be found with binary search in `O(log n)`.
- However, inserting or deleting an element requires shifting `O(n)` elements.

If using an unaugmented BST:

- We can go left/right by key.
- However, to know how many elements are in the left subtree, we would have to traverse and count without metadata.

We will augment each node with subtree size to solve this.

## 2. Rank and duplicate-key conventions

Before writing algorithms, we must agree on numbering. This lesson uses **1-based rank** for `select`: the smallest element has rank `1`.

With the sorted sequence:

`[5, 10, 20, 25, 25, 30, 40]`

| Rank `k` | `select(k)` |
| ---: | ---: |
| 1 | 5 |
| 2 | 10 |
| 3 | 20 |
| 4 | 25 |
| 5 | 25 |
| 6 | 30 |
| 7 | 40 |

### 2.1. Definition of `rank(key)`

We define:

`rank(key) = 1 + number of elements smaller than key`.

Therefore:

- If `key` exists, `rank(key)` is the first position where that key appears.
- If `key` does not exist, `rank(key)` is its insertion position in ascending order (*lower-bound position*).

Examples with the sequence above:

- `rank(25) = 4`.
- `rank(26) = 6`, because five elements are smaller than `26`.
- `rank(5) = 1`.
- `rank(50) = 8`, i.e., inserted after the last element.

### 2.2. Upper rank of a duplicate-key group

We additionally define:

`rank_upper(key) = 1 + number of elements less than or equal to key`.

For key `25` appearing twice:

- `rank(25) = 4`.
- `rank_upper(25) = 6`.
- The two copies occupy positions `4` and `5`.
- The number of occurrences is `rank_upper(25) - rank(25) = 2`.

If the key does not exist, `rank_upper(key) == rank(key)` and the occurrence count is `0`.

### 2.3. Why is this convention needed?

In a set of unique keys, the rank of an existing key is unique. In a *multiset*, one key can occupy multiple consecutive positions. The API must specify whether rank returns the first position, the last position, or an arbitrary copy.

In this lesson:

- `select(k)` returns the value at position `k`, so duplicate keys appear multiple times.
- `rank(key)` returns the first position or insertion position.
- `rank_upper(key)` returns the position immediately after the group of keys equal to `key`.
- `count(key)` returns the number of occurrences.

In this lesson, `size` counts **every occurrence**, so a node with `count=3` contributes three elements to rank/select. If a problem needs rank among **distinct keys**, maintain an additional `distinct_size(x) = distinct_size(x.left) + 1 + distinct_size(x.right)`. Then selecting by distinct keys uses `distinct_size`, while selecting across all occurrences continues to use `size`.

## 3. Augmenting nodes with subtree size

For each node `x`, store:

`size(x) = number of elements in the entire subtree rooted at x`.

If each node stores a unique key, the subtree size is:

`size(x) = size(x.left) + 1 + size(x.right)`.

If duplicate keys are allowed and grouped into one node with counter `count(x)`, the formula becomes:

`size(x) = size(x.left) + count(x) + size(x.right)`.

Convention:

`size(None) = 0`.

### 3.1. Example

Consider the tree:

```text
             20 (size=7)
            /  \
           /    \
      10 (2)    30 (4)
      /         /    \
     5 (1)   25 (2)  40 (1)

Numbers in parentheses are subtree sizes at each node.
```

Node `25` represents two occurrences of key `25`; nodes `10`, `20`, `30`, `5`, and `40` each have `count=1`. Therefore:

- `size(5) = 1`.
- `size(10) = size(5) + 1 + 0 = 2`.
- `size(30) = size(25) + 1 + size(40) = 2 + 1 + 1 = 4`.
- `size(20) = size(10) + 1 + size(30) = 2 + 1 + 4 = 7`.

The numbers in the diagram are consistent with the inorder sequence `[5, 10, 20, 25, 25, 30, 40]`.

When writing code, we will use a single function to update metadata, avoiding manual recomputation in multiple places.

### 3.2. Invariants to maintain

For every node `x`:

1. Keys in the left subtree are smaller than the key at `x`.
2. Keys in the right subtree are larger than the key at `x`.
3. `x.count >= 1`.
4. `x.size = size(x.left) + x.count + size(x.right)`.
5. For AVL, the height difference between the two subtrees has absolute value at most `1`.

`size` is augmented metadata. It does not replace the BST invariant or the AVL balance invariant; all three must hold together.

## 4. Finding an element by rank: `select(k)`

Suppose we are at node `x`. Let:

`L = size(x.left)`.

In ascending order:

- The first `L` elements lie in the left subtree.
- Next comes `x.key`, repeated `x.count` times.
- The rest lie in the right subtree.

Therefore:

1. If `k <= L`, the target element is in the left subtree.
2. If `L < k <= L + x.count`, the target element is `x.key`.
3. If `k > L + x.count`, go to the right subtree with new rank `k - L - x.count`.

### 4.1. Pseudocode

```text
select(node, k):
    if node is null or k < 1 or k > size(node):
        error

    left_size = size(node.left)

    if k <= left_size:
        return select(node.left, k)

    if k <= left_size + node.count:
        return node.key

    return select(
        node.right,
        k - left_size - node.count
    )
```

Each step eliminates at least one node and descends exactly one branch. Thus, time complexity is `O(h)`, where `h` is tree height.

### 4.2. Query example

With a tree ordered as:

`[5, 10, 20, 25, 25, 30, 40]`

Find `select(5)`:

1. At root `20`, left subtree has `2` elements. Since `5 > 2+1`, go right with `k = 5-2-1 = 2`.
2. At node `30`, left subtree has `2` elements (two copies of `25`). Since `2 <= 2`, go left.
3. At node `25`, `count=2`, left subtree is empty. Rank `2` falls within the `25` group.
4. The result is `25`.

### 4.3. Why not traverse inorder?

An inorder traversal produces the sorted sequence and then takes the `k`-th element. That takes `O(n)` time.

`select(k)` uses `size(left)` to skip an entire subtree without visiting individual nodes. On a balanced tree, it follows only one path from root to leaf, taking `O(log n)`.

## 5. Computing the rank of a key: `rank(key)`

We want to count the elements smaller than `key`, then add `1`.

At node `x`:

- If `key <= x.key`, all keys in the right subtree are greater than or at least not smaller than `key`; we cannot add them to the count of smaller keys. We go left.
- If `key > x.key`, all elements in the left subtree and all copies at `x` are smaller than `key`. We add `size(x.left) + x.count`, then go right.

### 5.1. Pseudocode

```text
rank(node, key):
    result = 1

    while node is not null:
        if key <= node.key:
            node = node.left
        else:
            result += size(node.left) + node.count
            node = node.right

    return result
```

The initial value `1` makes the rank 1-based. If you want the count of smaller elements (zero-based rank), return `result - 1`.

### 5.2. Example with an existing key

With:

`[5, 10, 20, 25, 25, 30, 40]`

Compute `rank(25)`:

1. At `20`, since `25 > 20`, add `size(left)+count = 2+1 = 3`, go right.
2. At `30`, since `25 <= 30`, go left.
3. At `25`, since `25 <= 25`, go left.
4. Done. Result is `1+3=4`.

Key `25` appears at positions `4` and `5`; `rank` returns the first position.

### 5.3. Example with an absent key

Compute `rank(26)`:

1. At `20`, add `3`, go right.
2. At `30`, since `26 <= 30`, go left.
3. At `25`, since `26 > 25`, add `2`, go right.
4. No more nodes. Result is `1+3+2=6`.

That is the insertion position of `26` in the sorted sequence:

`[5, 10, 20, 25, 25, 26, 30, 40]`.

## 6. `rank_upper`, `count`, and rank spans of duplicate keys

`rank_upper(key)` counts elements less than or equal to `key`, then adds `1`.

The only difference is in the tree-traversal condition:

- `rank`: if `key <= node.key`, go left.
- `rank_upper`: if `key < node.key`, go left; if `key >= node.key`, add both the left subtree and the group at the node, then go right.

Pseudocode:

```text
rank_upper(node, key):
    result = 1

    while node is not null:
        if key < node.key:
            node = node.left
        else:
            result += size(node.left) + node.count
            node = node.right

    return result
```

From the two functions:

- `count(key) = rank_upper(key) - rank(key)`.
- If `count(key) > 0`, the key's positions are `[rank(key), rank_upper(key)-1]`.
- If `count(key) == 0`, the key does not exist; `rank(key)` is still the insertion position.

A regular BST search can be used to get `count(key)`, but the difference of the two ranks shows that the entire group of copies occupies a contiguous interval.

## 7. Updating `subtree_size` on insert, delete, and rotation

Metadata is only useful when it is always accurate. After any structural change, `size` must be updated at affected nodes.

### 7.1. Insertion

When inserting a new key:

- Create a new node with `count=1`, `size=1`.
- As recursion unwinds, update `size` at each node along the path.
- If the key already exists, increment `count` and update `size`.
- If AVL needs rotations, recompute metadata for the nodes involved in the rotations.

Only nodes along the search path and a few nodes in rotations are affected.

### 7.2. Deleting one occurrence

When deleting a key:

- If `count > 1`, decrement `count` by `1` and keep the node.
- If `count == 1` and the node has at most one child, replace the node with the remaining child.
- If the node has two children, replace the key with the successor (smallest node in the right subtree), transfer the successor's entire `count` as well, and then delete the old successor node.

Important point with duplicate keys: if the successor has `count=2`, we must transfer both occurrences to the replacement node and delete the entire old successor node. If only one copy of the successor is deleted, data will be double-counted.

### 7.3. Right rotation

Before:

```text
        y
       /
      x
       \
        T2
```

After right rotation:

```text
       x
        \
         y
        /
       T2
```

After rewiring children:

1. Update `y` first because `y` becomes a child node.
2. Update `x` second because `x` is the new root and depends on `y`'s size.

### 7.4. General update rule

For each node:

`update(x): x.size = size(x.left) + x.count + size(x.right)`.

If the AVL tree also stores height, the same `update` function can update both:

- `height(x) = 1 + max(height(left), height(right))`.
- `size(x) = size(left) + count(x) + size(right)`.

Never update size before finishing left/right link changes and then forget to update again after rotation. This is a common cause of rank/select returning wrong results even when the tree maintains valid BST ordering.

## 8. Python implementation: augmented AVL for rank/select

The example below is an AVL tree storing integer keys. Each key has only one node; duplicate occurrences are grouped in `count`. `size` counts total elements, including duplicates.

The code assumes keys have a total, stable comparison order. For custom data types, comparisons must be consistent; do not mutate a key while it is in the tree. Values like NaN do not form a normal total order and are not suitable for this direct comparison.

```python
class _Node:
    __slots__ = ("key", "count", "height", "size", "left", "right")

    def __init__(self, key):
        self.key = key
        self.count = 1
        self.height = 1
        self.size = 1
        self.left = None
        self.right = None


class OrderStatisticAVL:
    def __init__(self):
        self.root = None

    @staticmethod
    def _height(node):
        return node.height if node is not None else 0

    @staticmethod
    def _size(node):
        return node.size if node is not None else 0

    def _update(self, node):
        node.height = 1 + max(
            self._height(node.left),
            self._height(node.right),
        )
        node.size = (
            self._size(node.left)
            + node.count
            + self._size(node.right)
        )

    def _rotate_right(self, root):
        new_root = root.left
        middle = new_root.right

        new_root.right = root
        root.left = middle

        # Update lower node first, new root second.
        self._update(root)
        self._update(new_root)
        return new_root

    def _rotate_left(self, root):
        new_root = root.right
        middle = new_root.left

        new_root.left = root
        root.right = middle

        self._update(root)
        self._update(new_root)
        return new_root

    def _rebalance(self, node):
        self._update(node)
        balance = self._height(node.left) - self._height(node.right)

        if balance > 1:
            if self._height(node.left.left) < self._height(node.left.right):
                node.left = self._rotate_left(node.left)
            return self._rotate_right(node)

        if balance < -1:
            if self._height(node.right.right) < self._height(node.right.left):
                node.right = self._rotate_right(node.right)
            return self._rotate_left(node)

        return node

    def _insert(self, node, key):
        if node is None:
            return _Node(key)

        if key < node.key:
            node.left = self._insert(node.left, key)
        elif key > node.key:
            node.right = self._insert(node.right, key)
        else:
            node.count += 1

        return self._rebalance(node)

    def insert(self, key):
        self.root = self._insert(self.root, key)

    @staticmethod
    def _minimum(node):
        while node.left is not None:
            node = node.left
        return node

    def _delete_all(self, node, key):
        """Delete the entire node carrying key; used when moving successor."""
        if node is None:
            return None

        if key < node.key:
            node.left = self._delete_all(node.left, key)
        elif key > node.key:
            node.right = self._delete_all(node.right, key)
        else:
            if node.left is None:
                return node.right
            if node.right is None:
                return node.left

            successor = self._minimum(node.right)
            node.key = successor.key
            node.count = successor.count
            node.right = self._delete_all(node.right, successor.key)

        return self._rebalance(node)

    def _delete_one(self, node, key):
        if node is None:
            return None, False

        if key < node.key:
            node.left, removed = self._delete_one(node.left, key)
        elif key > node.key:
            node.right, removed = self._delete_one(node.right, key)
        else:
            if node.count > 1:
                node.count -= 1
                return self._rebalance(node), True

            if node.left is None:
                return node.right, True
            if node.right is None:
                return node.left, True

            successor = self._minimum(node.right)
            node.key = successor.key
            node.count = successor.count
            node.right = self._delete_all(node.right, successor.key)
            return self._rebalance(node), True

        if not removed:
            return node, False
        return self._rebalance(node), True

    def remove(self, key):
        self.root, removed = self._delete_one(self.root, key)
        return removed

    def select(self, k):
        """Return the k-th ranked element, with 1-based k."""
        if not 1 <= k <= self._size(self.root):
            raise IndexError("rank out of range")

        node = self.root
        while node is not None:
            left_size = self._size(node.left)

            if k <= left_size:
                node = node.left
            elif k <= left_size + node.count:
                return node.key
            else:
                k -= left_size + node.count
                node = node.right

        raise RuntimeError("invalid subtree size metadata")

    def rank(self, key):
        """First 1-based position of key, or insertion position if absent."""
        result = 1
        node = self.root

        while node is not None:
            if key <= node.key:
                node = node.left
            else:
                result += self._size(node.left) + node.count
                node = node.right

        return result

    def rank_upper(self, key):
        """1-based position immediately after key's group; also upper-bound insertion position."""
        result = 1
        node = self.root

        while node is not None:
            if key < node.key:
                node = node.left
            else:
                result += self._size(node.left) + node.count
                node = node.right

        return result

    def count(self, key):
        node = self.root
        while node is not None:
            if key < node.key:
                node = node.left
            elif key > node.key:
                node = node.right
            else:
                return node.count
        return 0

    def rank_span(self, key):
        """Inclusive rank interval of key; None if key does not exist."""
        first = self.rank(key)
        last_exclusive = self.rank_upper(key)
        if first == last_exclusive:
            return None
        return first, last_exclusive - 1

    def __len__(self):
        return self._size(self.root)

    def to_list(self):
        """Inorder traversal for verification or exporting data."""
        result = []
        stack = []
        node = self.root

        while stack or node is not None:
            while node is not None:
                stack.append(node)
                node = node.left

            node = stack.pop()
            result.extend([node.key] * node.count)
            node = node.right

        return result
```

### 8.1. Why are there both `_delete_one` and `_delete_all`?

The `remove(key)` API deletes exactly one occurrence. However, when deleting a node with two children, we replace it with its successor. If the successor has multiple copies, the entire group of copies must be moved to the replacement node, and the entire old successor node must be deleted.

`_delete_all` only serves this internal structural step. It is not a public deletion operation for a single occurrence.

### 8.2. Testing the operations

```python
tree = OrderStatisticAVL()
for value in [20, 10, 30, 25, 40, 25, 5]:
    tree.insert(value)

assert tree.to_list() == [5, 10, 20, 25, 25, 30, 40]
assert len(tree) == 7

# Select uses 1-based rank.
assert tree.select(1) == 5
assert tree.select(4) == 25
assert tree.select(5) == 25
assert tree.select(7) == 40

# Rank is the first position or insertion position.
assert tree.rank(25) == 4
assert tree.rank(26) == 6
assert tree.rank(5) == 1
assert tree.rank(50) == 8

# Rank span and occurrence count of duplicate keys.
assert tree.rank_upper(25) == 6
assert tree.rank_span(25) == (4, 5)
assert tree.count(25) == 2
assert tree.count(26) == 0
assert tree.rank_span(26) is None

# Delete one copy, node still remains.
assert tree.remove(25)
assert tree.count(25) == 1
assert tree.rank_span(25) == (4, 4)

# Delete the last copy.
assert tree.remove(25)
assert tree.count(25) == 0
assert tree.to_list() == [5, 10, 20, 30, 40]
assert not tree.remove(25)

# Delete a two-child node when successor has multiple copies.
other = OrderStatisticAVL()
for value in [20, 10, 30, 25, 25, 40]:
    other.insert(value)

assert other.remove(20)
assert other.to_list() == [10, 25, 25, 30, 40]
assert other.count(25) == 2
assert other.select(2) == 25
```

## 9. Why does metadata remain valid after rotation?

AVL rotations change links between a few nodes without changing the inorder sequence of keys.

Example left rotation at `x`:

```text
Before:                After:

      x                     y
     / \                   / \
    A   y                 x   C
       / \               / \
      B   C             A   B
```

The elements of the entire subtree are still `A`, `x`, `B`, `y`, `C` in the same order. However, the subtree sizes of `x` and `y` change:

- After rotation, `x` contains `A`, `x` itself, and `B`.
- `y` contains the entire new subtree consisting of `x`, `B`, `y`, `C`.

Therefore, the lower node `x` must be updated first, then `y`. If `y` is updated first, `y.size` might read `x.size` from before rotation.

This principle applies to left rotation, right rotation, and LR/RL double rotations: update the lowest nodes first, then move up to the new root.

## 10. Complexity analysis

Let:

- `n`: total number of elements, including duplicates.
- `d`: number of distinct keys (number of nodes).
- `h`: tree height.

With AVL:

`h = O(log(d+1))`, and `d <= n`.

| Operation | Time | Reason |
| --- | --- | --- |
| `select(k)` | `O(log(d+1))` | Follows one path from root down |
| `rank(key)` | `O(log(d+1))` | Follows one path, sums subtree sizes |
| `rank_upper(key)` | `O(log(d+1))` | Similar to rank |
| `count(key)` | `O(log(d+1))` | BST search |
| `insert(key)` | `O(log(d+1))` | Find position, update metadata, rebalance |
| `remove(key)` | `O(log(d+1))` | Find node, delete, update metadata, rebalance |
| `to_list()` | `O(n)` | Traverses all elements in order |

Tree memory is `O(d)` nodes. Each node additionally stores `count`, `height`, `size`, and two child links. If duplicate keys are not grouped, each copy could be a separate node; then the node count could equal `n`.

### 10.1. If using an unbalanced BST

The rank/select algorithms remain correct because the `size` invariant does not depend on tree type. However, height can reach `Θ(n)` when keys are inserted in ascending or descending order:

- `rank`: `O(n)` worst-case.
- `select`: `O(n)` worst-case.
- Insert/delete can also be `O(n)`.

Metadata helps skip subtrees; it does not balance the tree shape on its own.

## 11. Augmented trees vs. other choices

| Structure | `select(k)` | `rank(key)` | Insert/delete |
| --- | --- | --- | --- |
| Sorted array | `O(1)` | `O(log n)` via binary search | `O(n)` due to shifting |
| Hash table | Not directly supported | Not directly supported | `O(1)` expected |
| Unbalanced BST + size | `O(h)` | `O(h)` | `O(h)` |
| Size-augmented AVL/Red-Black | `O(log n)` worst-case | `O(log n)` worst-case | `O(log n)` worst-case |
| Fenwick over discrete index domain | `O(log U)` via rank search | `O(log U)` depending on mapping | Suitable when coordinate domain is compressed |

`U` is the index domain size after coordinate compression or a finite value domain. A Fenwick tree is very efficient if keys can be mapped to integer indices and the domain is known in advance; an augmented tree is more flexible when keys are dynamic or the key domain is unsuitable for pre-compression.

### 11.1. When to choose an order-statistic tree?

- Need both dynamic key search/insert/delete and rank/select queries.
- Keys have a comparison order, with a large or unknown value domain.
- Need to count elements smaller than a key.
- Need dynamic median or percentile queries.
- Need to retrieve the `k`-th smallest element after each update.

If data is static, a sorted array may be simpler and more memory-efficient. If only membership is needed, a hash table is usually better suited.

## 12. Applications

### 12.1. Dynamic median

With `n` elements:

- If `n` is odd, the median is `select((n+1)//2)`.
- If `n` is even, the two middle elements are `select(n//2)` and `select(n//2+1)`.

We can insert/delete new values and then obtain the median in `O(log n)` worst-case per operation on an augmented AVL tree.

### 12.2. Percentile

To get percentile `q` (in `[0,1]`) using the nearest-rank convention:

`k = max(1, ceil(q*n))`.

Then call `select(k)`. Statistical systems may use other percentile definitions (interpolating between two positions), so conventions must be agreed upon before implementation.

### 12.3. Counting elements below a threshold

`rank(x)-1` is the number of elements smaller than `x`.

`rank_upper(x)-1` is the number of elements less than or equal to `x`.

The difference of the two values is the number of elements equal to `x`.

### 12.4. Order-based pagination

If data is sorted by key and changes continuously, `select(start)` can find the starting position of a page. However, stable pagination across multiple requests needs to handle updates occurring between pages; rank/select do not automatically create consistent snapshots.

## 13. Common mistakes

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Not storing `subtree_size` | Must traverse subtrees to count, rank/select can be `O(n)` | Maintain size at every node |
| Forgetting `count` with duplicate keys | Ranks and subtree sizes are undercounted | Include multiplicity in size formula |
| Confusing 0-based and 1-based rank | Off-by-one element selection at boundaries | State explicitly that `select(1)` is the smallest element |
| Not defining rank for absent keys | Unclear whether API returns error or insertion position | Choose lower-bound or return rank only when present |
| Using `key < node.key` without handling equal keys | Cannot tell where a duplicate group starts/ends | Define rank and rank_upper separately |
| Updating size before rewiring children | Metadata uses stale sizes | Update after changing links |
| Rotating tree without updating size | BST remains valid but select/rank fail | Update lower node first, new root second |
| Deleting only one copy of successor after copying full count | Copies are double-counted | Delete entire internal successor node |
| Thinking metadata auto-balances BST | Tree can still become a straight line | Use AVL/RB or a balanced structure |
| Mutating node key directly | Breaks BST ordering | Delete old key then insert new key |
| Using percentile without agreeing on convention | Results differ across systems | Define nearest-rank vs. interpolation |

## 14. Applied exercises

**Exercise 1 — Invariant.** Write the `size(x)` formula for a node where duplicate keys are grouped using `count`.

**Exercise 2 — Select.** With sequence `[5,10,20,25,25,30,40]`, what is the result of `select(5)`?

**Exercise 3 — Rank.** With the same sequence, compute `rank(25)`, `rank_upper(25)`, and `count(25)`.

**Exercise 4 — Absent key.** Compute `rank(26)`. What does the result mean?

**Exercise 5 — Tree traversal.** At node `x`, the left subtree has `8` elements and `count(x)=2`. For query `select(10)`, do we go left, return `x.key`, or go right?

**Exercise 6 — Rank counting.** Why can `size(x.left)+x.count` be added to the rank result when `key > x.key`?

**Exercise 7 — Rotation.** After a left rotation, why must the old node be updated first and the new root second?

**Exercise 8 — Deleting duplicate keys.** A successor node with `count=3` is moved up to replace a node with two children. Why must the entire old successor be deleted after copying `count=3`?

**Exercise 9 — Complexity.** If the tree is an unbalanced BST of height `n`, what is the worst-case time for rank and select?

**Exercise 10 — Median.** A tree has 8 elements. Which two ranks must be retrieved to compute the median as the average of the two middle elements?

**Exercise 11 — Choosing a structure.** Data is static, the `k`-th smallest element is queried many times, and there are no updates. Why might a sorted array be suitable?

**Exercise 12 — Design.** A leaderboard needs to insert/delete scores, query the first rank of a score, and retrieve the score at position `k`. Choose a structure and state the metadata to store.

<details>
<summary>Answer hints</summary>

1. `size(x)=size(x.left)+count(x)+size(x.right)`, with `size(None)=0`.
2. `25`.
3. `rank(25)=4`, `rank_upper(25)=6`, `count(25)=2`.
4. `rank(26)=6`; five elements are smaller than `26`, so the 1-based insertion position is `6`.
5. `select(10)` lies in the `x.key` group, because 10 falls in the range 9 to 10 covering the left subtree plus the current node.
6. All elements in the left subtree are smaller than `x.key`, and all `count(x)` copies at the node are also smaller than `key`.
7. The new root depends on the newly updated `size` of the old node; updating in reverse order can read stale metadata.
8. If only one copy is deleted, the remaining copies at the old successor still exist in the tree while also having been copied to the replacement node, doubling those elements.
9. `O(n)` because each query may traverse an entire path of height `n`.
10. `select(4)` and `select(5)`.
11. Select queries are `O(1)` after sorting; there is no shifting cost from updates.
12. Use an AVL or Red-Black tree augmented with `subtree_size`; each node stores key/score, count if scores can tie, and subtree size. Rank/select are `O(log n)` worst-case.

</details>

## 15. Key takeaways

**Subtree size turns a balanced BST into a structure supporting order statistics.** With the invariant `size(x)=size(left)+count(x)+size(right)`, `select(k)` can skip an entire left or right subtree, while `rank(key)` sums the sizes of parts guaranteed to be smaller than the key.

Metadata must be updated after insertion, deletion, and every rotation. With an AVL or Red-Black tree, height is `O(log n)`, so rank, select, insertion, and deletion all have an `O(log n)` worst-case bound. With duplicate keys, first rank, upper rank after the group, and multiplicity must be defined consistently. If only queries on static data are needed, a sorted array may be simpler; if dynamic updates along with rank/select are required, an augmented tree is the right choice.
