# Inserting into a B-tree by Splitting Full Nodes

> **Chapter:** Multiway Trees  
> **Module:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

A B-tree is a multiway search tree designed to store multiple keys in each node. This structure is commonly used in database indexes, file systems, and external-memory storage: one node can fit inside a page or block, so each node read retrieves many keys and multiple outgoing branches.

The challenge on insertion is that each node can hold only a maximum number of keys. When descending into a **full child node**, the algorithm must split that node into two nodes and **promote the middle key to the parent**. If the parent is also full, the split must be handled before descending further. This lesson uses the **top-down insertion** strategy: split a full root first, then split any full child before entering it. Consequently, the final leaf node always has space to accept the new key.

This lesson uses the minimum degree `t` convention, clarifies invariants on key count, child count, key intervals, and leaf depth; presents the split operation, handling a full root, Python/C++ examples, duplicate-key policies, correctness proofs, and CPU, memory, and I/O cost analysis. It is a concrete application of choosing data structures based on invariants and complexity within `COMPUTER_SCIENCE_DATA_STRUCTURES`.

## 1. B-trees Store Multiple Keys per Node

A B-tree is an ordered search tree. Each node holds a sorted sequence of keys:

```text
                 [ 20 | 40 ]
                /     |     \
               /      |      \
       [5 | 10]  [25 | 30]  [45 | 50 | 60]

Keys within a node are sorted.
Each key interval corresponds to a subtree.
```

If a node contains `r` keys:

\[
k_0 < k_1 < \cdots < k_{r-1},
\]

then an internal node has `r+1` subtrees. Keys in each subtree must lie within the interval defined by the separator keys:

- Child 0 contains keys less than `k_0`.
- Child `i` with `0<i<r` contains keys between `k_{i-1}` and `k_i`.
- Child `r` contains keys greater than `k_{r-1}`.

When searching for key `x`, the algorithm finds its position in the node's key sequence. If not found, the interval to which `x` belongs identifies the next subtree.

B-trees are commonly used for database indexes, file systems, and external-memory storage. A node can be sized to fit a page/block; reading one page fetches many keys and child links, reducing page accesses on a root-to-leaf path.

## 2. Minimum Degree t Convention

B-tree literature may use the word "order" under different conventions. To avoid confusion, this lesson uses **minimum degree `t`**, with `t≥2`. The following formulas always adhere to this convention.

| Property | Count |
|---|---:|
| Max keys in a node | `2t-1` |
| Min keys in a non-root node | `t-1` |
| Max children of an internal node | `2t` |
| Min children of a non-root internal node | `t` |
| Min keys of root when tree is non-empty | 1 |
| Max keys of root | `2t-1` |

The root is an exception to the minimum bound. If the root is an internal node, it has at least two children. If the tree is empty, the root may be a leaf node containing zero keys.

### 2.1. Example with t = 2

When `t=2`:

- Each node holds at most 3 keys.
- Each non-root node holds at least 1 key.
- Non-root internal nodes have from 2 to 4 children.
- Splitting a full node of 3 keys pushes the middle key up to the parent, leaving 1 key in each new node.

```text
Full node before split:

       [ 10 | 20 | 30 ]

After split:

             20
            /  \
         [10]  [30]
```

### 2.2. B-tree Invariants

A valid B-tree of minimum degree `t` satisfies:

1. Keys within each node are sorted in strictly increasing order.
2. A node with `r` keys, if internal, has exactly `r+1` children.
3. Every key in each subtree lies within the interval defined by its parent's separator keys.
4. Every non-root node has from `t-1` to `2t-1` keys.
5. A non-empty root has from 1 to `2t-1` keys; an empty root appears only when the tree is empty.
6. All leaves lie at **the same depth**.
7. Each node belongs to a single position in the tree; there are no cycles or child nodes shared by two parents.

These invariants explain why B-trees maintain search order while keeping height small. Insertion must preserve all of them, not just key ordering within one node.

## 3. Why Must Full Nodes Split?

A node can hold at most `2t-1` keys. Descending into a full child node and inserting another key into it would give `2t` keys, violating the limit.

The top-down strategy **splits a child node before entering it**. The parent node then has room to receive the median key:

```text
Parent before split:

             [ 40 ]
             /    \
       [10|20|30] [50|60]

Split full left child, push 20 to parent:

           [20 | 40]
          /    |    \
       [10]  [30] [50|60]

Now we can pick one of the three children to continue.
```

Key point: before splitting, the parent must be **non-full**. The algorithm guarantees this by splitting the root first if the root is full, and thereafter only splitting children of a non-full parent.

Without splitting the root first, the root might lack space for a promoted median. Without splitting children before descending, the algorithm would have to handle overflow during backtracking and potentially split a chain of ancestors.

## 4. Splitting a Full Child Node

Suppose `x` is a non-full parent node and `y=x.child[i]` is a full child node with `2t-1` keys:

\[
y.keys=[a_0,a_1,\ldots,a_{2t-2}].
\]

The key at index `t-1` is promoted to the parent:

\[
median=a_{t-1}.
\]

After the split:

- Left node `y` retains keys `a_0,\ldots,a_{t-2}` — exactly `t-1` keys.
- New right node `z` receives keys `a_t,\ldots,a_{2t-2}` — exactly `t-1` keys.
- Parent `x` inserts `median` at index `i` and inserts `z` as child `i+1`.

```text
Full node before split:

       [ 10 | 20 | 30 | 40 | 50 ]

Split, push 30 to parent:

               [ 30 ]
               /    \
        [10 | 20]  [40 | 50]
```

### 4.1. If the Full Node Is an Internal Node

An internal node with `2t-1` keys has exactly `2t` children. When splitting:

- Left node retains the first `t` children.
- Right node receives the last `t` children.
- The children remain in the proper key intervals after the median is promoted to the parent.

```text
Node y before split (t=2):

          [10 | 20 | 30]
         /    |    |    \
        C0   C1   C2    C3

After split, 20 is promoted:

              [20]
             /    \
         [10]     [30]
         /  \     /  \
        C0  C1   C2  C3
```

Not only must keys be divided, but **subtree pointers** must also be divided. Forgetting to transfer the children may leave keys looking ordered while losing part of the data or attaching it to the wrong interval.

### 4.2. Updating Arrays in the Parent Node

If the parent currently has `r` keys and inserts median at index `i`:

1. Shift keys from index `i` onward one slot to the right.
2. Place median at index `i`.
3. Shift children from index `i+1` onward one slot to the right.
4. Place the new right node at child index `i+1`.
5. Increment the parent's key count by one.

Shifting must proceed from **back to front** so unshifted data is not overwritten. For an array/vector inside a node, shifting takes `O(t)` work.

## 5. Top-Down Insertion Algorithm

The algorithm consists of two operations:

- `split_child(x,i)`: splits full child `x.children[i]`, given that `x` is non-full.
- `insert_non_full(x,k)`: inserts `k` into the subtree rooted at non-full node `x`; before entering any full child, splits that child.

### 5.1. Inserting into a Non-Full Leaf

Locate the position for the new key in the key sequence, shift larger keys right, and place the new key:

```text
Before: [ 10 | 20 | 40 ]
Insert 30:

Shift 40 to the right
[ 10 | 20 | 30 | 40 ]
```

The example above only illustrates insertion placement. If a node has `2t-1` keys, direct insertion is forbidden. Top-down guarantees any reached leaf is non-full.

### 5.2. Inserting into an Internal Node

Given node `x` with sorted keys, find the child index `i` to which the new key belongs. If that child is full:

1. Call `split_child(x,i)`.
2. The promoted median introduces an additional boundary.
3. Compare the new key with the median to select the child to the left or right of the median.
4. Continue insertion into the chosen child node.

If the new key is less than the median, descend into the left node; if greater than the median, descend into the right node. Under a distinct-key policy, matching the median has already been ruled out.

### 5.3. Splitting the Root When Full

The root is a special case: it has no parent to receive a median. If the root is full:

1. Allocate a new root `s`.
2. Make the old root the sole child `s.children[0]`.
3. Split child 0 of `s`.
4. The median is placed in `s`; the two halves become two children.
5. Continue inserting from the new non-full root.

```text
Before:

             [10 | 20 | 30]
             (full root)

Create new root then split:

                  [20]
                 /    \
              [10]    [30]

Then insert into one of the two branches.
```

This is the moment tree height increases by exactly one level. Because all old leaves share the same depth, creating a new root above everything preserves equal leaf depth.

## 6. Full Pseudocode

This lesson uses a **distinct keys** policy. Check whether the key already exists before modifying the tree so duplicate keys return without performing unnecessary splits.

```text
B_TREE_INSERT(T, k):
    if SEARCH(T.root, k) == FOUND:
        return DUPLICATE

    r = T.root

    if r has 2t - 1 keys:
        s = new empty internal node
        s.children[0] = r
        T.root = s
        SPLIT_CHILD(s, 0)

    INSERT_NON_FULL(T.root, k)
    return INSERTED


SPLIT_CHILD(x, i):
    require x is not full
    y = x.children[i]
    require y has exactly 2t - 1 keys

    z = new node with same leaf status as y
    median = y.keys[t - 1]

    z.keys = y.keys[t .. 2t - 2]
    y.keys = y.keys[0 .. t - 2]

    if y is internal:
        z.children = y.children[t .. 2t - 1]
        y.children = y.children[0 .. t - 1]

    insert median into x.keys at index i
    insert z into x.children at index i + 1


INSERT_NON_FULL(x, k):
    i = first index where x.keys[i] >= k

    if x is a leaf:
        insert k into x.keys at index i
        return

    if x.children[i] is full:
        SPLIT_CHILD(x, i)

        if k > x.keys[i]:
            i = i + 1

    INSERT_NON_FULL(x.children[i], k)
```

Here, search runs first to enforce a **no-duplicate-keys** policy. If the B-tree implements a map, instead of returning duplicate status it can update the associated value; if it implements a multiset, increment the key's counter. Do not leave duplicate semantics implicitly decided by insertion position.

## 7. Complete Python Example

The implementation below uses `t` as minimum degree, distinct integer keys, and Python lists for storing keys and children. In an actual B-tree, these lists correspond to fixed-capacity storage inside a node/page.

```python
from __future__ import annotations

from bisect import bisect_left
from dataclasses import dataclass, field


@dataclass(eq=False)
class BTreeNode:
    keys: list[int] = field(default_factory=list)
    children: list[BTreeNode] = field(default_factory=list)

    @property
    def is_leaf(self) -> bool:
        return len(self.children) == 0


class BTree:
    def __init__(self, min_degree: int = 2):
        if min_degree < 2:
            raise ValueError("minimum degree must be at least 2")

        self.t = min_degree
        self.max_keys = 2 * min_degree - 1
        self.root = BTreeNode()

    def search(self, key: int) -> bool:
        node = self.root

        while True:
            i = bisect_left(node.keys, key)

            if i < len(node.keys) and node.keys[i] == key:
                return True

            if node.is_leaf:
                return False

            node = node.children[i]

    def _split_child(self, parent: BTreeNode, index: int) -> None:
        t = self.t
        child = parent.children[index]

        if len(parent.keys) >= self.max_keys:
            raise AssertionError("parent must be non-full")
        if len(child.keys) != self.max_keys:
            raise AssertionError("child must be full")

        median = child.keys[t - 1]

        right = BTreeNode(
            keys=child.keys[t:],
            children=child.children[t:],
        )

        child.keys = child.keys[:t - 1]
        if child.children:
            child.children = child.children[:t]

        parent.keys.insert(index, median)
        parent.children.insert(index + 1, right)

    def _insert_non_full(self, node: BTreeNode, key: int) -> None:
        i = bisect_left(node.keys, key)

        if node.is_leaf:
            node.keys.insert(i, key)
            return

        if len(node.children[i].keys) == self.max_keys:
            self._split_child(node, i)

            promoted = node.keys[i]
            if key == promoted:
                raise AssertionError("duplicate check should catch this")
            if key > promoted:
                i += 1

        self._insert_non_full(node.children[i], key)

    def insert(self, key: int) -> bool:
        if self.search(key):
            return False

        if len(self.root.keys) == self.max_keys:
            old_root = self.root
            self.root = BTreeNode(children=[old_root])
            self._split_child(self.root, 0)

        self._insert_non_full(self.root, key)
        return True

    def inorder(self) -> list[int]:
        result: list[int] = []

        def walk(node: BTreeNode) -> None:
            if node.is_leaf:
                result.extend(node.keys)
                return

            for i, key in enumerate(node.keys):
                walk(node.children[i])
                result.append(key)

            walk(node.children[-1])

        walk(self.root)
        return result

    def validate(self) -> bool:
        leaf_depths: set[int] = set()
        seen: set[int] = set()

        def walk(
            node: BTreeNode,
            lower: int | None,
            upper: int | None,
            depth: int,
            is_root: bool,
        ) -> None:
            if id(node) in seen:
                raise AssertionError("cycle or shared child")
            seen.add(id(node))

            count = len(node.keys)

            if count > self.max_keys:
                raise AssertionError("node has too many keys")

            if is_root:
                if count == 0:
                    if not node.is_leaf:
                        raise AssertionError("empty root must be a leaf")
                    leaf_depths.add(depth)
                    return
            elif count < self.t - 1:
                raise AssertionError("non-root node has too few keys")

            if any(node.keys[i - 1] >= node.keys[i]
                   for i in range(1, count)):
                raise AssertionError("keys are not strictly increasing")

            for key in node.keys:
                if lower is not None and key <= lower:
                    raise AssertionError("key violates lower bound")
                if upper is not None and key >= upper:
                    raise AssertionError("key violates upper bound")

            if node.is_leaf:
                leaf_depths.add(depth)
                return

            if len(node.children) != count + 1:
                raise AssertionError("internal node needs key_count + 1 children")

            for i, child in enumerate(node.children):
                child_lower = lower if i == 0 else node.keys[i - 1]
                child_upper = upper if i == count else node.keys[i]
                walk(child, child_lower, child_upper, depth + 1, False)

        walk(self.root, None, None, 0, True)

        if len(leaf_depths) != 1:
            raise AssertionError("all leaves must have the same depth")

        return True


tree = BTree(min_degree=2)

for value in [10, 20, 5, 6, 12, 30, 7, 17]:
    assert tree.insert(value)

assert tree.inorder() == [5, 6, 7, 10, 12, 17, 20, 30]
assert tree.search(17)
assert not tree.search(99)
assert not tree.insert(10)
assert tree.validate()
```

### 7.1. Reading Key Parts of the Code

- `search` locates positions via binary search inside a node, then returns the result or descends to the corresponding child.
- `_split_child` is only called when parent is non-full and child has exactly `2t-1` keys.
- Right node receives keys from index `t` onward; key at `t-1` is promoted to parent; left node keeps the keys before median.
- For internal nodes, right node gets the second half of children from index `t`, while left node keeps the first `t` children.
- `_insert_non_full` splits a full child before descending; after splitting, compares against the new median to pick the right half.
- `insert` splits the root first if needed; the new root has space for the median.
- `validate` checks key count, child count, key bounds, no duplicate nodes, and uniform leaf depth.

The code uses slicing and `list.insert` to illustrate the mechanics. These operations incur shifting/copying costs within a single node, up to `O(t)` elements; they are not globally free insertions.

## 8. Step-by-Step Trace of Insertion and Root Split

Use `t=2`, at most three keys per node. Insert sequentially:

```text
10, 20, 5, 6, 12, 30, 7, 17
```

### Steps 1–3: Filling the Root

```text
Insert 10:     [10]

Insert 20:     [10 | 20]

Insert 5:      [5 | 10 | 20]   (root is now full)
```

The root currently has `2t-1=3` keys. Before inserting the fourth key, we must split the root.

### Step 4: Splitting Root Then Inserting 6

Middle key 10 is promoted to the new root:

```text
              [10]
             /    \
           [5]    [20]

6 < 10 so go into left child:

              [10]
             /    \
         [5 | 6]  [20]
```

The new root is non-full; the left child is also non-full after the split.

### Steps 5–6: Inserting 12 and 30

```text
After inserting 12:

              [10]
             /    \
         [5 | 6] [12 | 20]

After inserting 30:

              [10]
             /    \
         [5 | 6] [12 | 20 | 30]
```

The right node is now full. When inserting 7, the algorithm chooses the left branch, so it does not need to split the right node.

### Step 7: Inserting 7

```text
              [10]
             /    \
      [5 | 6 | 7] [12 | 20 | 30]
```

### Step 8: Inserting 17, Splitting Full Right Child Before Descending

The right child is full, so split it and promote 20 to the root:

```text
                 [10 | 20]
                /    |    \
       [5 | 6 | 7] [12]   [30]

17 lies between 10 and 20 so it is inserted into the middle child:

                 [10 | 20]
                /    |    \
       [5 | 6 | 7] [12 | 17] [30]
```

All leaves remain at the same depth. Every non-root node has at least one key and no node exceeds three keys.

## 9. C++ Example: Splitting a Node with Fixed-Capacity Arrays

In C++, a node can use fixed-size arrays to match page size. The example below chooses `T=3`, meaning at most five keys and six children. The snippet focuses on splitting a full child; the caller must ensure the parent is non-full.

```cpp
#include <array>
#include <cassert>
#include <cstddef>
#include <memory>
#include <utility>

constexpr std::size_t T = 3;
constexpr std::size_t MAX_KEYS = 2 * T - 1;

struct Node {
    bool leaf;
    std::size_t count = 0;
    std::array<int, MAX_KEYS> keys{};
    std::array<std::unique_ptr<Node>, 2 * T> children{};

    explicit Node(bool is_leaf) : leaf(is_leaf) {}
};

void split_child(Node& parent, std::size_t index) {
    assert(parent.count < MAX_KEYS);
    assert(index <= parent.count);
    assert(parent.children[index] != nullptr);

    Node& left = *parent.children[index];
    assert(left.count == MAX_KEYS);

    auto right = std::make_unique<Node>(left.leaf);
    right->count = T - 1;

    const int median = left.keys[T - 1];

    for (std::size_t j = 0; j < T - 1; ++j) {
        right->keys[j] = left.keys[j + T];
    }

    if (!left.leaf) {
        for (std::size_t j = 0; j < T; ++j) {
            right->children[j] = std::move(left.children[j + T]);
        }
    }

    left.count = T - 1;

    for (std::size_t j = parent.count + 1; j > index + 1; --j) {
        parent.children[j] = std::move(parent.children[j - 1]);
    }
    parent.children[index + 1] = std::move(right);

    for (std::size_t j = parent.count; j > index; --j) {
        parent.keys[j] = parent.keys[j - 1];
    }
    parent.keys[index] = median;
    ++parent.count;
}
```

Checks needed when turning this snippet into a library:

- Every `index` must lie within the active child range.
- `parent.count < MAX_KEYS` is a precondition; if the parent is full, handle the parent first via the top-down strategy.
- If internal, child ownership transfers via `std::move`; do not copy `unique_ptr`.
- After shrinking `left.count`, trailing array slots no longer belong to the logical range. Moved-from handles are null.
- The example does not store raw `parent` pointers in nodes. If back-links are added, update the parent of every child moved to the right node.

## 10. Proving Split and Insertion Preserve Invariants

### 10.1. Key Ordering After Split

Before the split, keys in `y` are ascending. The median is the key at index `t-1`:

- Every key kept on the left is smaller than the median.
- Every key moved to the right is larger than the median.
- The median is inserted into the parent between existing separator keys.

Thus key ordering of the parent and both child nodes is preserved.

### 10.2. Key Count After Split

A full node has `2t-1` keys. After the split:

- Left keeps `t-1`.
- One key is promoted to the parent.
- Right keeps `t-1`.

Total keys are neither lost nor duplicated:

\[
(t-1)+1+(t-1)=2t-1.
\]

Both new nodes meet the non-root minimum and stay within the maximum bound.

### 10.3. Child Count After Split

If the full node is internal, it has `2t` children. After the split:

- Left node keeps `t` children.
- Right node keeps `t` children.

Each internal node has child count equal to key count plus one:

\[
t=(t-1)+1.
\]

Child key intervals are also preserved because the median partitions the key domain into two halves.

### 10.4. Balance by Equal Leaf Depth

Splitting a node does not add or remove a leaf level, except when splitting the root:

- Splitting a non-root node replaces one node with two nodes **at the same depth** and promotes the median to the parent.
- Splitting the root creates a new root above the entire existing tree, increasing all leaves' depth uniformly by one.

Therefore, equal leaf depth is preserved.

### 10.5. Why Doesn't `insert_non_full` Overflow Nodes?

The algorithm only calls `insert_non_full` on a non-full node:

- If a leaf, adding one key raises key count at most from `2t-2` to `2t-1`.
- If an internal node, before descending into a full child, split that child. The current node has space to accept the median; the chosen child after splitting has `t-1` keys, which is non-full.
- A full root is split upfront, so the initial call also receives a non-full root.

Hence no node ever exceeds `2t-1` keys.

## 11. Complexity: CPU, Memory, and I/O

Let `n` be the number of keys and `t` be the minimum degree. Each node holds at most `2t-1` keys, so a node holds more keys when `t` is larger.

### 11.1. Tree Height

Since every non-root internal node has at least `t` children, B-tree height is bounded logarithmically in base `t` with respect to key count:

\[
h=O(\log_t n).
\]

Increasing `t` reduces the number of levels traversed. This is why B-trees are efficient when each node/page holds many keys.

### 11.2. Node Accesses

A search or insertion traverses at most one path from root to leaf. Along that path, each node is read/processed a constant number of times:

- Nodes visited: `O(log_t n)`.
- If one node maps to one page on disk, page reads/writes are `O(log_t n)`.
- A top-down insertion splits at most one node per level, so splits are `O(log_t n)`.

### 11.3. In-Node Work

If finding the key position via linear scan inside a node:

- Comparisons per node: `O(t)`.
- Shifting keys/children to insert median or new key: `O(t)`.

Since there are `O(log_t n)` levels, a simple CPU bound is:

\[
O(t\log_t n)
\]

for one insertion using key arrays inside nodes. If using binary search in nodes, comparison count drops, though array shifting may still take `O(t)`.

In external-memory systems, the goal is usually minimizing page I/O; nodes are sized so reading one page fetches many keys, making `O(log_t n)` page accesses far more consequential than small CPU comparisons inside the page.

### 11.4. Memory

- Tree storing `n` keys: `O(n)`.
- Each node has at most `2t` child links.
- Recursive top-down algorithm uses `O(log_t n)` call stack.
- An iterative version storing paths and child indices also needs `O(log_t n)` frames if backtracking were needed.
- Each split allocates at most one new node at the active level.

Actual memory depends on node capacity, page allocation, metadata, pointers, and unused free space within each node.

## 12. Top-Down vs. Bottom-Up Insertion

There are two common strategies:

| Criterion | Top-down | Bottom-up |
|---|---|---|
| When splits happen | Split full child before descending | Insert first, handle overflow while backtracking |
| Precondition | Current parent is non-full when splitting child | May need to propagate overflow status to parent |
| Root split | Split root before starting | May create new root after overflow reaches root |
| Reasoning | Every node entered is already non-full | Must handle cascading overflow on return |
| Suitability | Easy to implement in a single downward pass | May suit designs that update/record overflow differently |

This lesson chooses **top-down** because the split precondition is clean: the parent is non-full. During insertion, the algorithm never backtracks to fix a chain of overfull nodes.

## 13. Common Mistakes

| Mistake | Consequence | How to avoid |
|---|---|---|
| Confusing order and minimum degree conventions | Wrong min/max key counts | Explicitly state `t` and `2t-1` |
| Promoting the wrong median key to parent | Both key intervals are wrong | With 0-based indexing, promote index `t-1` |
| Giving each half `t` keys | Exceeds total keys or loses median | Each half keeps exactly `t-1` keys |
| Forgetting to split children when splitting internal node | Loses branches or breaks intervals | Transfer first `t` children and last `t` children |
| Splitting a child when parent is already full | Parent also overflows | Split root first and only split children of non-full parents |
| Picking the wrong branch after split | Key enters wrong interval | Compare new key with newly promoted median |
| Shifting array from front to back | Overwrites unshifted keys/children | Shift from end back to insertion index |
| Splitting a leaf but creating bogus children | Breaks leaf/internal status | New right node must inherit leaf status of left node |
| Ignoring duplicate keys | Can insert duplicates or break invariant | Choose map/multiset/unique-key policy |
| Checking only key count, not leaf depth | Can accept an unbalanced tree | Verify all leaves share the same depth |
| Thinking every split increases height | Misunderstands all splits | Only root splits add a level to the tree |
| Applying binary-tree intuition to B-trees | Misses multiple children and intervals | A node with r keys has r+1 children |

## 14. Edge Cases to Test

- **Empty tree:** root is an empty leaf; inserting the first key creates a 1-key root.
- **Full root:** must allocate a new root and split child 0 before inserting.
- **Full child at start/end position:** array shifts for children and keys must handle boundaries cleanly.
- **Splitting a leaf:** both resulting nodes are leaves with empty child lists.
- **Splitting an internal node:** both halves have exactly `t` children.
- **New key less than median:** descend left; greater than median: descend right.
- **Key matching median:** under a unique-key policy, detect before mutating the tree or update value per contract.
- **Root with one key and two children:** valid internal root.
- **Non-root node with only `t-1` keys:** valid, must not be treated as underflowing.
- **Node with `2t-1` keys:** full yet still valid; only split when about to descend into it or per chosen maintenance policy.

## 15. When Is a B-tree Appropriate?

B-trees are suitable when:

- Data exceeds main memory or resides on SSD/HDD.
- Reads/writes occur in pages/blocks; reducing levels and I/Os is crucial.
- Key ordering must be maintained and range queries supported.
- Each node can hold many keys, reducing pointer overhead and tree depth.
- Dynamic insertions/deletions must be handled while preserving occupancy bounds.

A binary BST can have logarithmic height if balanced, but each node usually holds only one key; traversing many nodes can trigger many memory/page accesses. B-trees pack many keys into a node, reducing level traversals.

If data fits entirely in RAM and the workload is mostly single-key lookups without ordering, a hash table may be another option. If ordering is needed and data is smaller, AVL/Red–Black trees may fit. B-trees are a deliberate choice for **many keys per node and I/O efficiency**.

## 16. Self-Practice Exercises and Hints

**Exercise 1 — Capacity formulas.** For minimum degree `t=4`, what are the max keys and max children of a node? What are the min keys of a non-root node?

*Hint:* Max 7 keys, 8 children; min 3 keys.

**Exercise 2 — Finding the median.** A full node with `t=3` has keys `[2, 5, 8, 11, 14]`. Which key is promoted to the parent? Which keys do the two halves retain?

*Hint:* Index `t-1=2`, median 8; left `[2,5]`, right `[11,14]`.

**Exercise 3 — Partitioning children.** A full internal node with `t=2` has three keys and four children `[C0,C1,C2,C3]`. After splitting, which children does each half keep?

*Hint:* Left keeps C0,C1; right keeps C2,C3.

**Exercise 4 — Why non-full parent?** If a parent already has `2t-1` keys and receives another median from a split, what happens?

*Hint:* Parent overflows. Top-down avoids this by splitting the root first and only splitting children under a non-full parent.

**Exercise 5 — Splitting the root.** Full root `[10,20,30]` with `t=2`. Draw the tree right after creating the new root and splitting, before inserting the next key.

*Hint:* New root `[20]`, left child `[10]`, right child `[30]`.

**Exercise 6 — Choosing a branch.** Parent has keys `[20,40]` after a split. Which child does new key 35 belong to?

*Hint:* Between 20 and 40, goes into child index 1.

**Exercise 7 — Array shift order.** When inserting a median into the middle of the parent's key array, why must shifting proceed from back to front?

*Hint:* Shifting from front overwrites elements not yet moved; going backward preserves existing data.

**Exercise 8 — Child-count invariant.** An internal node has 4 keys. How many children must it have? What is wrong if it has 4 children?

*Hint:* 5 children; child count always equals key count plus one.

**Exercise 9 — Leaf depth.** Why doesn't splitting a child node push leaves in that branch one level deeper, whereas splitting the root pushes all leaves one level deeper?

*Hint:* Splitting a child replaces one node with two nodes at the same depth; splitting the root adds a new parent level above the whole tree.

**Exercise 10 — Duplicate keys.** If a B-tree is a map and key 17 already exists, what should insert do?

*Hint:* Return duplicate status or update the value per API; do not create a second key 17 if the invariant requires distinct keys.

**Exercise 11 — Complexity.** Why is the number of nodes visited in a search/insert `O(log_t n)`?

*Hint:* Every non-root internal node has at least t children, so levels grow logarithmically base t in key count.

**Exercise 12 — CPU inside a node.** If locating a key uses linear scan, what is the in-node cost? Why can total cost be written `O(t log_t n)`?

*Hint:* O(t) comparisons/shifts per node, times O(log_t n) levels.

**Exercise 13 — Page I/O.** Why does storing many keys per node reduce disk I/O in a B-tree?

*Hint:* One page read fetches many keys and branches; a shallower tree requires fewer page accesses.

**Exercise 14 — Top-down vs. bottom-up.** State the core difference in when splitting occurs.

*Hint:* Top-down splits full children before entering them; bottom-up handles overflow after insertion while backtracking.

**Exercise 15 — Trace.** With `t=2`, insert `[10,20,5,6,12,30,7,17]`. Draw the tree after each insertion and note when root split and child split happen.

*Hint:* Root fills after 5, 10, 20; root splits before inserting 6; right child splits before inserting 17. Final inorder `[5,6,7,10,12,17,20,30]`.

**Exercise 16 — Design.** A system stores millions of keyed records, performs range reads, and accesses pages by block. Why is a B-tree generally more reasonable than a binary BST?

*Hint:* Many keys per node/page reduce height and I/O; still preserves order for range lookups.

---

**Key takeaways:** A B-tree of minimum degree `t` allows up to `2t-1` keys per node. When a child is full, **promote the median key at index `t-1` to the parent**, retain `t-1` keys in each half, and evenly partition children if internal. Top-down insertion always splits a full root first, then splits every full child **before descending**, so the parent receiving the median always has space and the final leaf is non-full. Ordering, occupancy, and equal-leaf-depth invariants are preserved; height is `O(log_t n)`, search/insert page accesses share that order, and key shifting within a single node is at most `O(t)`. Clarify duplicate-key policies and the minimum degree convention up front to avoid mixing them with other order definitions.
