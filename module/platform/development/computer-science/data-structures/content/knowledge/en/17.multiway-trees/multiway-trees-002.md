# 2–3 Trees, 2–3–4 Trees, and the Child-Count Rule

A binary search tree has at most two branches at each node. When data grows large, we can let a single node hold multiple keys and have more subtrees. That organization forms a **multiway search tree**. Two foundational structures are the **2–3 tree** and the **2–3–4 tree**.

Their names describe the number of children an internal node can have, not the number of levels or total keys in the tree. A node with `k` keys sorted in ascending order has exactly `k+1` subtrees if it is an internal node. This rule partitions the key domain into disjoint intervals, preserves search ordering, and forms the foundation of the B-tree family.

This lesson belongs to the **Multiway Trees** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; it emphasizes invariants, operations, and time/space complexity for choosing the right structure. This lesson focuses on **2–3 trees, 2–3–4 trees, and the child-count rule**, covering key bounds, value interval partitioning, height, node splitting, and handling key underflow.

After this lesson, you will be able to:

- State the rule of `k` keys requiring `k+1` subtrees at an internal node.
- Distinguish 2–3 trees and 2–3–4 trees by their minimum/maximum key and child counts.
- Explain the root exception and the condition that all leaves sit at the same depth.
- Determine the exact key interval belonging to each subtree.
- Compute key bounds by height and deduce `O(log K)` search time.
- Describe node splitting on insertion and borrowing/merging on deletion.
- Implement search, validate invariants, and detect nodes with invalid child counts.

## 1. What Is a Multiway Search Tree?

In a binary search tree (BST), a node typically holds one key and has at most two subtrees:

```text
          40
         /  \
       <40  >40
```

In a multiway search tree, a node can contain a sorted sequence of keys. Those keys act as **separators** to partition the value domain into multiple intervals.

For example, a node with two keys `20` and `50`:

```text
             [20 | 50]
             /   |   \
            C0  C1   C2

C0: key < 20
C1: 20 < key < 50
C2: key > 50
```

If the searched key equals `20` or `50`, we stop at the current node. Otherwise, we descend only into the subtree belonging to the matching interval.

### 1.1. Relationship Between Key Count and Child Count

Suppose an internal node contains distinct keys:

`k1 < k2 < ... < kr`.

The node needs `r+1` subtrees to represent the intervals:

| Subtree position | Key interval |
| --- | --- |
| `C0` | `key < k1` |
| `C1` | `k1 < key < k2` |
| `C2` | `k2 < key < k3` |
| ... | ... |
| `Cr` | `key > kr` |

Therefore:

```text
Number of subtrees = Number of keys + 1
Number of keys = Number of subtrees - 1
```

This is a structural rule for **internal nodes**. A leaf node has no real subtrees, even though conceptually it has empty child slots. Never look at a leaf containing two keys and conclude it must have three actual child nodes.

### 1.2. Why Must the Intervals Be Exact?

If a node contains `[20 | 50]`, the middle subtree may only contain keys between `20` and `50`. If a key `60` appears in the middle subtree, searching for `60` will branch the wrong way and miss the target value.

For every node:

- Keys inside the node must be strictly increasing.
- Every key in a subtree must fall within the interval defined by the two bounding separator keys.
- Subtrees must preserve this invariant at every level.

These rules guarantee that a key can be found along a unique path from the root down.

## 2. Terminology Convention: Order Means Maximum Number of Children

In this lesson, the **order `m` of a B-tree is understood as the maximum number of subtrees of an internal node**. Under this convention, a node has at most `m-1` keys.

Some texts use the word "order" under different conventions. To avoid confusion when describing a structure, explicitly state the **maximum number of children** and **maximum number of keys**.

- A 2–3 tree has at most **3 children** and at most **2 keys** per node.
- A 2–3–4 tree has at most **4 children** and at most **3 keys** per node.

For a 2–3–4 tree, another way to refer to it is a B-tree of minimum degree `t=2`: a non-root node has at least `t-1=1` key and at most `2t-1=3` keys; if internal, it has from `t=2` to `2t=4` children.

## 3. 2–3 Trees: One or Two Keys per Node

A **2–3 tree** is a balanced multiway search tree in which each node holds one or two keys.

### 3.1. Key and Child-Count Rules

| Node type | Key count | Actual child count |
| --- | ---: | ---: |
| Non-root internal node | 1–2 | 2–3 |
| Internal root | 1–2 | 2–3 |
| Leaf node | 1–2 | 0 |
| Empty tree | 0 | 0 |

At an internal node:

- One key creates two intervals and needs two subtrees.
- Two keys create three intervals and need three subtrees.

Example:

```text
                [30 | 60]
               /    |    \
          [10 | 20] [40] [70 | 80]

All leaves are at the same depth 1.
```

The root node has two keys and thus three children. The leaves have no actual children and all sit at the same level. This is a valid 2–3 tree.

### 3.2. Balance Condition

Not only is the child count bounded. A 2–3 tree must also ensure **all leaves lie at the same depth**. If one branch terminates earlier than another, the tree no longer satisfies the balance invariant.

Invalid example:

```text
              [30]
             /    \
           [10]   [50]
                  /  \
                [40] [60]
```

Leaf `[10]` is at depth 1, while `[40]` and `[60]` are at depth 2. Even though the key and child counts at each node look valid, the equal-leaf-depth condition is violated.

### 3.3. A 2–3 Tree Can Be a Single Leaf Node

A 2–3 tree consisting only of a leaf root containing one or two keys is still valid:

```text
      [12 | 25]
```

The height measured in edges is `0`. This case is important when computing height bounds: not every tree has internal nodes.

## 4. 2–3–4 Trees: One, Two, or Three Keys per Node

A **2–3–4 tree** extends the 2–3 tree by allowing a node to hold up to three keys.

### 4.1. Key and Child-Count Rules

| Node type | Key count | Actual child count |
| --- | ---: | ---: |
| Non-root internal node | 1–3 | 2–4 |
| Internal root | 1–3 | 2–4 |
| Leaf node | 1–3 | 0 |
| Empty tree | 0 | 0 |

A node with three keys `[20 | 40 | 60]` must have four subtrees:

```text
                [20 | 40 | 60]
               /    |    |    \
              C0   C1   C2    C3

C0: key < 20
C1: 20 < key < 40
C2: 40 < key < 60
C3: key > 60
```

Example of a valid 2–3–4 tree:

```text
             [30 | 60 | 90]
            /      |      |      \
        [10|20] [40|50] [70|80] [100|110]
```

The root has three keys and four children. All four leaves are at depth 1; each leaf has two keys, falling inside its proper interval.

### 4.2. Quick Comparison of 2–3 and 2–3–4

| Property | 2–3 Tree | 2–3–4 Tree |
| --- | ---: | ---: |
| Max keys per node | 2 | 3 |
| Max children of internal node | 3 | 4 |
| Min keys in non-root node | 1 | 1 |
| Min children of non-root internal node | 2 | 2 |
| Intervals created by node with `k` keys | `k+1` | `k+1` |
| Leaf condition | All leaves at same depth | All leaves at same depth |

A 2–3–4 tree can hold more keys in each node and branch wider. With the same total number of keys, it can have a smaller height than a 2–3 tree.

## 5. Root Exception and Occupancy Rules

In the B-tree family, the root has its own rule. Mechanically applying non-root minimum conditions to the root makes it easy to mistakenly reject valid trees.

### 5.1. Non-Root Nodes

In both 2–3 trees and 2–3–4 trees:

- Each non-root node has at least **one key**.
- If internal, it has at least **two children**.
- Child count always equals key count plus one.
- Key count does not exceed the tree type's limit.

### 5.2. The Root

- If the tree has only one node, the root is a leaf and has at least one key, up to the maximum for the tree type.
- If the root has children, the root has at least one key and at least two children.
- When deletion leaves the root with no keys and only one child, that child becomes the new root.
- If the root loses its last key and has no children, the tree becomes empty.

The root does not need to meet the minimum key count of a non-root node during all intermediate algorithm stages. This exception must be remembered when validating trees after split/merge.

### 5.3. Summary Table of Child-Count Rules

| Structure | Non-root internal | Internal root | Leaf |
| --- | --- | --- | --- |
| 2–3 | 2–3 children, 1–2 keys | 2–3 children, 1–2 keys | 0 children, 1–2 keys |
| 2–3–4 | 2–4 children, 1–3 keys | 2–4 children, 1–3 keys | 0 children, 1–3 keys |

**Do not apply `k+1` to the actual child count of a leaf.** The `k+1` rule describes the interval-partitioning subtrees at internal nodes; leaves have no actual subtrees.

## 6. How to Search Inside a Multi-Key Node

Suppose a node contains `r` sorted keys:

`k1 < k2 < ... < kr`.

Search for key `x`:

1. Compare `x` against the keys in the node.
2. If equal to a key, return the found position.
3. If less than `k1`, go into `C0`.
4. If between `ki` and `k(i+1)`, go into `Ci`.
5. If greater than `kr`, go into `Cr`.
6. If at a leaf and not found, the key is not in the tree.

Example for node `[20 | 50]`:

| Search key | Action |
| --- | --- |
| `20` | Found at current node |
| `10` | Descend into `C0` |
| `35` | Descend into `C1` |
| `70` | Descend into `C2` |

### 6.1. Pseudocode

```text
SEARCH(node, x):
    if node == null:
        return NOT_FOUND

    i = first index where node.keys[i] >= x

    if i < key count and node.keys[i] == x:
        return FOUND(node, i)

    if node is leaf:
        return NOT_FOUND

    return SEARCH(node.children[i], x)
```

In a 2–3 tree, each node has at most two keys; in a 2–3–4 tree, at most three keys. Because the key count per node is a small constant, finding the position inside a node takes `O(1)` comparisons under this model. The primary cost is the number of levels traversed.

### 6.2. Python: Searching Inside a Multi-Key Node

The code below uses a sorted key list and a child list. `children=[]` denotes a leaf node.

```python
from bisect import bisect_left
from dataclasses import dataclass, field


@dataclass
class MultiwayNode:
    keys: list[int]
    children: list["MultiwayNode"] = field(default_factory=list)

    @property
    def is_leaf(self) -> bool:
        return len(self.children) == 0


def search(root: MultiwayNode | None, key: int):
    node = root
    while node is not None:
        i = bisect_left(node.keys, key)
        if i < len(node.keys) and node.keys[i] == key:
            return node, i
        if node.is_leaf:
            return None
        # Invariant requires len(children) == len(keys) + 1.
        node = node.children[i]
    return None


tree23 = MultiwayNode(
    [30, 60],
    [
        MultiwayNode([10, 20]),
        MultiwayNode([40]),
        MultiwayNode([70, 80]),
    ],
)

assert search(tree23, 40) == (tree23.children[1], 0)
assert search(tree23, 55) is None
```

The function above illustrates search assuming the input tree is already valid. A parser or data structure used in a real application should check child counts and key ordering when building or loading the tree.

## 7. Height and Key Count: Why Is Search Logarithmic?

Let:

- `h`: height measured in edges; root is at depth `0`.
- `K`: total number of actual keys in the tree, not node count.
- `m`: maximum number of children of an internal node.

For a 2–3 tree, `m=3`; for a 2–3–4 tree, `m=4`. In both types, every internal node has at least two children and every non-empty node has at least one key.

### 7.1. Lower Bound on Keys by Height

To have height `h`, all leaves must be at depth `h`. The root has at least one key and at least two children if it has children. Each node at subsequent levels also has at least one key; each internal node has at least two children.

The minimum number of nodes at each level is:

```text
Level 0: 1 node
Level 1: 2 nodes
Level 2: 4 nodes
...
Level h: 2^h nodes (leaves)
```

Each node has at least one key, so:

`K >= 1 + 2 + 4 + ... + 2^h`

Therefore:

`K >= 2^(h+1) - 1`.

### 7.2. Upper Bound on Keys by Height

When every internal node has all `m` children, the number of nodes at level `d` is at most `m^d`. Each node has at most `m-1` keys.

Thus the maximum total number of keys is:

```text
K <= (m-1) * (1 + m + m^2 + ... + m^h)
  <= m^(h+1) - 1
```

### 7.3. Combining Both Bounds

For a non-empty 2–3 or 2–3–4 tree:

```text
2^(h+1) - 1 <= K <= m^(h+1) - 1
```

Hence:

`ceil(log_m(K+1)) - 1 <= h <= floor(log_2(K+1)) - 1`.

Height grows as `O(log K)`. Search visits at most `h+1` nodes; each node has at most 2 or 3 keys, so:

`T_search(K) = O(log K)`.

### 7.4. Illustrative Bounds Table

| Height `h` | Min keys (both types) | Max for 2–3 (`m=3`) | Max for 2–3–4 (`m=4`) |
| ---: | ---: | ---: | ---: |
| 0 | 1 | 2 | 3 |
| 1 | 3 | 8 | 15 |
| 2 | 7 | 26 | 63 |
| 3 | 15 | 80 | 255 |

The upper bound is reached when every node at every level holds its maximum keys and levels are filled with the maximum children. The lower bound is reached when every node has only one key and every internal node has two children.

## 8. Insertion: Splitting Nodes When Key Limits Are Exceeded

Insertion begins by finding the leaf where the new key belongs. If the leaf has room, insert the key in ascending position. If the node is full, adding the key temporarily creates an **overflow node**; we split the node and push the median key up to the parent.

### 8.1. Splitting a Node in a 2–3 Tree

A 2–3 node has at most two keys. Inserting into a full node temporarily yields three keys:

`[a | b | c]`, with `a < b < c`.

Split:

```text
             [a | b | c]
                  |
              push b to parent
                /   \
              [a]   [c]
```

If the node is an internal node, the four subtrees on the temporary overflow node are distributed:

- Left node `[a]` receives the first two subtrees.
- Right node `[c]` receives the last two subtrees.
- Key `b` is inserted into the parent node, along with the two new subtree links.

If the parent also overflows, splitting continues upward. If the root overflows, create a new root holding the median key; height increases by one.

### 8.2. Splitting a Node in a 2–3–4 Tree

A full node has three keys:

`[a | b | c]`.

When splitting, the middle key `b` is promoted to the parent; two child nodes hold `[a]` and `[c]`:

```text
              [b]
             /   \
           [a]   [c]
```

If the old node had four subtrees `C0,C1,C2,C3`, distribute:

```text
       [a | b | c] with C0,C1,C2,C3

                 |
               [b]
              /   \
        [a]         [c]
       /  \         /  \
      C0  C1       C2  C3
```

A common strategy for 2–3–4 trees is **top-down split**: before descending into a full child node, split it so the parent has room to receive the median key. Consequently, upon reaching a leaf, the target node will not overflow in a way that requires backtracking through multiple levels.

### 8.3. Insertion Example in a 2–3–4 Tree

Suppose the root is a full node `[20 | 40 | 60]`, and we insert `10`. Split the root first:

```text
Before:
             [20 | 40 | 60]

After splitting root:
                  [40]
                 /    \
               [20]   [60]
```

Key `10` is less than `40`, so it goes into the left node `[20]` and becomes `[10 | 20]`:

```text
                  [40]
                 /    \
           [10 | 20]  [60]
```

All leaves remain at the same depth; the root has one key and two children.

## 9. Deletion: Borrowing Keys or Merging Nodes on Underflow

After deletion, a non-root node may have zero keys left. This is **underflow**, violating the minimum one-key rule.

If deleting a key from an internal node, first replace it with its predecessor or successor in a leaf, then fix underflow at that leaf position.

### 9.1. Case Where Leaf Still Has Keys After Deletion

If a leaf has two keys and one is deleted, one key remains:

```text
Before: [10 | 20]
Delete 10
After:  [20]
```

The node remains valid; no borrowing or merging is needed.

### 9.2. Borrowing from a Sibling with Extra Keys (Redistribution)

If an underflowing node has an adjacent sibling containing more than the minimum keys, it can **borrow through the parent's separator key**:

```text
Parent before:         Parent after:
     [30]                   [40]
    /    \                 /    \
   []    [40 | 50]        [30]  [50]

Description:
  - 40 moves from sibling up to parent.
  - 30 moves from parent down to underflowing node.
```

In the example, the left node is underflowing; the right sibling has two keys. We move key `40` up to replace separator `30`, then bring `30` down to the left node. As a result, each node has at least one key and interval order remains valid: keys in the left branch are less than `40`, and keys in the right branch are greater than `40`.

If the node is an internal node, an additional subtree must also be transferred from the sibling to the receiving node so that the relation child count = key count + 1 holds.

### 9.3. Merging When the Sibling Is Also at Minimum

If the sibling has only one key, it cannot lend. We merge the underflowing node, the parent's separator key, and the sibling into one node:

```text
Parent: [30]

Before:
       [30]
      /    \
     []    [40]

Merge:
      [30 | 40]
```

The parent loses one key and one child link. If the parent still has at least one key, the tree is valid. If the parent becomes an empty non-root node, underflow continues propagating upward.

### 9.4. Shrinking the Root

If the root loses its last key and has only one subtree left, that subtree becomes the new root:

```text
Before:            After:
       []           [20 | 30]
        \
       [20 | 30]
```

Height decreases by one. If the root is empty and has no subtrees, the entire tree becomes an empty tree.

### 9.5. Summary of Fixing Underflow

1. Check if the left or right adjacent sibling has spare keys.
2. If so, borrow via the parent's separator key and transfer the corresponding subtree if internal.
3. If no sibling has spare keys, merge with a sibling and pull the separator key down from the parent.
4. If the parent underflows, continue fixing from the parent.
5. If the root becomes empty with one child left, replace the root with that child.

The borrow/merge rules are identical in principle for 2–3 and 2–3–4 trees; only the maximum key count per node differs.

## 10. Validating Multiway Trees in Python

A node structure can be represented by:

- `keys`: list of keys in ascending order.
- `children`: list of subtrees in interval order.
- Leaf nodes have `children=[]`.
- Internal nodes must have `len(children) == len(keys) + 1`.

### 10.1. Validator for 2–3 and 2–3–4 Trees

The following function checks:

- Minimum/maximum key counts.
- Keys in each node are strictly increasing.
- Internal nodes have exactly `k+1` children.
- Children fall within the proper key intervals.
- All leaves share the same depth.
- The root obeys the root exception.

```python
def validate_multiway(
    root: MultiwayNode | None,
    max_children: int,
) -> bool:
    if max_children not in (3, 4):
        raise ValueError("Only 2-3 or 2-3-4 trees are supported")
    if root is None:
        return True

    min_keys = (max_children + 1) // 2 - 1
    leaf_depth: list[int | None] = [None]

    def visit(
        node: MultiwayNode,
        depth: int,
        is_root: bool,
        low: int | None,
        high: int | None,
    ) -> bool:
        keys = node.keys

        if not (1 <= len(keys) <= max_children - 1):
            return False
        if not is_root and len(keys) < min_keys:
            return False
        if any(keys[i] >= keys[i + 1] for i in range(len(keys) - 1)):
            return False
        if low is not None and keys[0] <= low:
            return False
        if high is not None and keys[-1] >= high:
            return False
        if any(low is not None and key <= low for key in keys):
            return False
        if any(high is not None and key >= high for key in keys):
            return False

        if node.is_leaf:
            if leaf_depth[0] is None:
                leaf_depth[0] = depth
            return leaf_depth[0] == depth

        if len(node.children) != len(keys) + 1:
            return False
        if len(node.children) > max_children:
            return False
        if len(node.children) < 2:
            return False

        for i, child in enumerate(node.children):
            child_low = low if i == 0 else keys[i - 1]
            child_high = high if i == len(keys) else keys[i]
            if not visit(child, depth + 1, False,
                         child_low, child_high):
                return False
        return True

    return visit(root, 0, True, None, None)


assert validate_multiway(tree23, max_children=3)

tree234 = MultiwayNode(
    [30, 60, 90],
    [
        MultiwayNode([10, 20]),
        MultiwayNode([40, 50]),
        MultiwayNode([70, 80]),
        MultiwayNode([100, 110]),
    ],
)
assert validate_multiway(tree234, max_children=4)
```

This validator assumes integer keys and no duplicates. It verifies structure and leaf depth, but does not fix the tree itself. If inputs are untrusted, validate before invoking search/insert/delete operations.

### 10.2. Checking the Child-Count Rule Specifically

If a node has `k` keys and is internal:

`len(node.children) == k + 1`.

Example:

| Node keys | Required child count |
| --- | ---: |
| `[10]` | 2 |
| `[10, 20]` | 3 |
| `[10, 20, 30]` | 4 |

A node `[10,20]` with four children is invalid; a node `[10,20,30]` with three children is also invalid. A leaf with one, two, or three keys still has `0` actual children.

## 11. Relationship to B-trees and Applications

2–3 and 2–3–4 trees are small special cases for learning how B-trees keep key and child counts within bounds.

### 11.1. Generalization

If an internal node has at most `m` children, it has at most `m-1` keys. In a B-tree under this lesson's order `m` convention:

- A non-root node has at least `ceil(m/2)` children if internal.
- A non-root node has at least `ceil(m/2)-1` keys.
- A node has at most `m` children and `m-1` keys.
- The root has exception rules.
- All leaves have the same depth.

With `m=3`, we get a 2–3 tree. With `m=4`, we get a 2–3–4 tree.

### 11.2. Why Does External Storage Need Multiway Branching?

In RAM, following a pointer has low cost. But when data sits on SSD or disk, each page read can be much more expensive than a few comparisons in RAM.

A B-tree node is usually designed to hold many keys and pointers within one data page. A node with high fanout makes the tree shallower, reducing the number of page reads to find a key.

2–3 and 2–3–4 trees use small fanout to illustrate the invariants. Real-world structures for databases usually use B-trees/B+ trees with much higher child counts and node sizes chosen based on page size.

### 11.3. Relationship to Red–Black Trees

A 2–3–4 tree can be represented as a binary red–black tree by encoding keys within the same multi-key node as red links inside a binary tree. This representation allows implementing a multiway structure using binary nodes and rotations.

This is a representational correspondence; it does not mean every red–black tree can be drawn directly as a 2–3–4 tree without specifying color conventions and node-merging rules.

## 12. Common Mistakes

| Mistake | Why is it wrong? | How to avoid |
| --- | --- | --- |
| Thinking a 2–3 tree has two or three keys | The name refers to child counts; nodes have 1–2 keys | Remember 2–3 children correspond to 1–2 keys at an internal node |
| Thinking a 2–3–4 tree has 2–4 keys | Nodes have at most 3 keys, 4 children | At most `m` children, `m-1` keys |
| Giving a node with `k` keys `k` children | Missing an interval for the smallest or largest key | Internal nodes must have `k+1` children |
| Applying the `k+1` rule to leaves | Leaves have no actual children | Apply only to internal nodes |
| Ignoring the root exception | May misclassify a valid tree as invalid | Check the root separately |
| Failing to keep all leaves at the same depth | The tree is no longer balanced | Check the depth of every leaf |
| Placing a key in the wrong subtree | Violates partition intervals | Compare against separator keys |
| Splitting without pushing the middle key to parent | Loses ordering or loses a key | Split into two nodes and promote median to parent |
| Merging without pulling the parent key down | Loses the separator key | Merge sibling with parent's separator |
| Borrowing a key without transferring a child | Child count no longer equals key count plus one | Also transfer the boundary subtree if internal |
| Using "order" without defining it | Literature uses varying conventions | Explicitly state max children |
| Checking only child counts without key bounds | Structure may have right child count yet wrong order | Check bounds recursively |

## 13. Practice Exercises

**Exercise 1 — Child count.** An internal node contains two keys `[15, 40]`. How many subtrees does it need? What key interval does each subtree hold?

**Exercise 2 — Classification.** Node `[10,20]` has four children. Is it valid in a 2–3 tree? Is node `[10,20,30]` with four children valid in a 2–3–4 tree?

**Exercise 3 — Root exception.** Why is a leaf root with only one key still valid? If a root has one key and is internal, what is its minimum number of children?

**Exercise 4 — 2–3 tree.** Draw a 2–3 tree of height 2 edges with a two-key root, three subtrees, and all leaves at the same depth. Label the key interval of each branch.

**Exercise 5 — 2–3–4 tree.** A node has three keys `[20,40,60]`. Write the four key intervals and explain why exactly four subtrees are needed.

**Exercise 6 — Height bounds.** A 2–3–4 tree has height `h=2`. What are the minimum and maximum numbers of keys? Describe the shapes achieving both bounds.

**Exercise 7 — Search.** In node `[25,50,75]`, which subtree does key `62` enter? Where is key `50` handled?

**Exercise 8 — Split.** Split the full node `[12, 25, 40]`. Which key is pushed up to the parent? Which keys do the two new nodes hold? If the node has four subtrees, how are they divided?

**Exercise 9 — Underflow.** A leaf node becomes empty after deletion. When its sibling has two keys, how is it fixed? When its sibling has only one key, how is it fixed?

**Exercise 10 — Validator.** List at least five conditions that must be checked to confirm a 2–3–4 tree is valid.

**Exercise 11 — Complexity.** Why is search in a 2–3–4 tree `O(log K)` even though each node compares up to three keys?

**Exercise 12 — Application.** Why do B-trees use large fanout when data resides on disk? What makes the tree shallower as key count grows?

<details>
<summary>Answer Hints</summary>

1. Three subtrees: `C0` contains keys less than 15; `C1` contains keys between 15 and 40; `C2` contains keys greater than 40.
2. `[10,20]` with four children is invalid in a 2–3 tree because two keys only require three children. `[10,20,30]` with four children is valid in a 2–3–4 tree.
3. A leaf root is the entire tree so it needs no branching; an internal root with one key must have two children to divide two intervals.
4. Example: root `[30|60]` has three internal children `[10]`, `[40]`, and `[70]`. Each of these internal nodes has two leaf children: `[10]` has `[5]` and `[20]`; `[40]` has `[35]` and `[50]`; `[70]` has `[65]` and `[80]`. All leaves are at depth 2 and fall within ancestor intervals.
5. Four intervals: `<20`, `(20,40)`, `(40,60)`, `>60`; each interval requires one subtree.
6. Minimum `2^(2+1)-1=7` keys; maximum `4^(2+1)-1=63` keys. The lower bound has two children and one key per node; the upper bound has four children and three keys per node.
7. `62` belongs to the subtree for interval `(50,75)`, i.e., `C2` under 0-based indexing; `50` is found directly in the node.
8. Promote `25` to the parent; the two new nodes are `[12]` and `[40]`. The four old children split into the first two for `[12]` and the last two for `[40]`.
9. If the sibling has spare keys, borrow via the parent's separator and transfer the boundary subtree if internal. If the sibling is at minimum, merge the underflowing node, separator, and sibling; then check for underflow at the parent.
10. Keys in nodes strictly increasing; key counts within bounds; internal nodes have `k+1` children; child counts within bounds; key intervals valid; all leaves at same depth; root follows exception.
11. Each node has at most three keys so in-node comparison cost is constant. Tree height is `O(log K)` because every internal node has at least two children and all leaves share the same depth.
12. Large fanout lets each node hold many keys/pointers, reducing levels and page reads needed to reach the target key.

</details>

## 14. Key Takeaways

**An internal node with `k` keys must have exactly `k+1` subtrees.** A 2–3 tree allows 1–2 keys and 2–3 children; a 2–3–4 tree allows 1–3 keys and 2–4 children. Leaves have 0 actual children, and the root has its own exception when the tree shrinks or contains only one node. Both types require keys inside a node to be ascending, subtrees to reside within the proper separator intervals, and all leaves to be at the same depth.

On insertion, an overflowing node is split and the middle key moves up to the parent. On deletion, an underflowing node can borrow via a separator or merge with a sibling; underflow can propagate upward and shrink the root by one level. Because every internal node has at least two children, height is `O(log K)`; search only needs to traverse `O(log K)` nodes and perform a constant number of key comparisons in each node.
