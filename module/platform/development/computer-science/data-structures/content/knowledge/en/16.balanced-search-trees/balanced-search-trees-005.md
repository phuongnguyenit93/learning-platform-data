# Deletion in AVL and Propagating Height Changes

In a plain binary search tree, deleting a key can make a branch shorter. If the tree was balanced, reducing height on one side can cause an ancestor to become unbalanced. An AVL tree must handle that change **from the deletion site walking back up to the root**, updating heights and rotating at nodes wherever needed.

The tricky part of AVL deletion is that a single rotation may **not finish repairing the tree**. After a rotation, the height of the subtree under consideration can still decrease compared to before the deletion; the next ancestor up may then become unbalanced as well. Therefore, AVL deletion may require multiple rebalancings along a single leaf-to-root path.

This lesson belongs to the **Balanced Search Trees** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds data-structure foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; emphasizing invariants, operations, and time/space complexity to select appropriate structures. This lesson focuses on **key deletion in AVL, height updates, rotation selection, and propagating height changes**.

After this lesson, you can:

- State the two AVL invariants: BST ordering and a height difference of at most 1 between subtrees.
- Delete a leaf node, a one-child node, and a two-child node while preserving BST order.
- Update heights and balance factors from the affected node up to the root.
- Choose the correct single LL/RR or double LR/RL rotation after deletion.
- Explain the special case where **the heavy child has a balance factor of 0**.
- Analyze why deletion can trigger rebalancing at multiple ancestors, whereas AVL insertion typically only needs repair at the first unbalanced point.
- Implement AVL deletion and verify invariants after each deletion.

## 1. Recap of AVL Tree Invariants

An **AVL** tree is a self-balancing binary search tree. Each node has a key and at most two subtrees, left and right.

### 1.1. BST Ordering Invariant

For every node `x`:

- Every key in the left subtree is less than `x`'s key.
- Every key in the right subtree is greater than `x`'s key.

This lesson assumes **unique keys**. If an application allows multiple records with the same key, you must specify how to handle them—such as storing a count, holding a list of values, or using a secondary key—rather than letting duplicates make the ordering rule ambiguous.

### 1.2. AVL Balance Invariant

Define height by the number of **nodes**:

- An empty tree has height `0`.
- A leaf node has height `1`.
- A node has height `1 + max(height(left), height(right))`.

Balance factor of node `x`:

`BF(x) = height(x.left) - height(x.right)`.

A valid AVL node must satisfy:

`BF(x) ∈ {-1, 0, +1}`.

If `BF(x)=+1`, the left subtree is taller by one level; if `BF(x)=-1`, the right subtree is taller by one level. If the factor is `+2` or `-2`, the node has become unbalanced and needs restructuring.

This convention is used consistently throughout the lesson and the Python code. Some references define empty-tree height as `-1` and leaf as `0`; height values then shift by one, while **balance factors and rotation decisions remain unchanged**.

### 1.3. Why Is AVL Height Logarithmic?

Let `N(h)` be the minimum number of nodes in an AVL tree of height `h` under the height convention above. To achieve height `h`, one subtree must have height at least `h-1`, and the other at least `h-2`:

`N(h) = 1 + N(h-1) + N(h-2)`.

With `N(0)=0`, `N(1)=1`, this sequence grows like Fibonacci, so the AVL tree height is `O(log n)`. Hence the path from the deletion site up to the root has at most `O(log n)` ancestors.

## 2. Deletion in a BST: What Structure Changes?

Before thinking about AVL rotations, we must delete correctly according to BST rules. There are three cases.

### 2.1. Case 1 — Leaf Node

A node with no children can be removed directly:

```text
Before:            After deleting 3:

      5                  5
     / \                / \
    3   8              ∅   8
```

The link from the parent to the leaf is set to empty. The height of the branch containing that node may decrease by one.

### 2.2. Case 2 — Node with Exactly One Child

Replace the deleted node with its single non-empty subtree:

```text
Before:            After deleting 5:

      8                  8
     /                  /
    5                  3
   /
  3
```

Node `3` is linked directly into `5`'s old position. No rotation is needed purely for this link replacement, yet heights at ancestors must still be recomputed.

### 2.3. Case 3 — Node with Two Children

You cannot remove an interior node and leave its two branches disconnected. We replace the node's key with:

- **Inorder successor**: the minimum node in the right subtree; or
- **Inorder predecessor**: the maximum node in the left subtree.

Then delete the successor/predecessor from its old position. Because that replacement node in its old position is a leaf or has at most one child, its removal reduces to Case 1 or Case 2.

Example using the successor:

```text
Before:
             20
            /  \
          10    30
               /  \
              25   40

Delete key 20:
  - successor is 25, smallest in the right subtree
  - replace key 20 with 25
  - delete node 25 at its old position

After:
             25
            /  \
          10    30
                  \
                   40
```

**Crucial point for AVL:** the path needing height updates starts at **the parent of the successor at its old position**, then moves upward. If the successor was the direct right child of the deleted node, the starting point is the new successor node itself. You must not update only the root whose key changed while skipping the deletion path in the right subtree.

## 3. After Deletion, How Does Height Propagate?

When a node is removed or replaced by a subtree, the height at that site can decrease. We check the parent, grandparent, and higher ancestors in turn.

### 3.1. Height Update Rule

For node `x`:

`height(x) = 1 + max(height(x.left), height(x.right))`.

After the left/right subtree changes, recompute `x`'s height, then compute:

`BF(x) = height(x.left) - height(x.right)`.

There are three possibilities:

1. `BF(x)` remains in `{-1,0,+1}`: node stays balanced.
2. `BF(x)=+2`: left subtree is too tall, needs left-side rotation handling.
3. `BF(x)=-2`: right subtree is too tall, needs right-side rotation handling.

If the height of the subtree at `x` is **unchanged** relative to before the deletion, ancestors above are unaffected by this branch's height; propagation can stop. If height decreased, you must continue checking the parent.

### 3.2. Table of Balance Factor Changes When One Subtree Shrinks

Suppose the left subtree decreases in height by exactly one:

| Prior `BF` | New `BF` | Consequence |
| ---: | ---: | --- |
| `+1` | `0` | Node height decreases by one; continue up to parent |
| `0` | `-1` | Node height unchanged; can stop |
| `-1` | `-2` | Unbalanced; rotation needed |

If the right subtree decreases in height by exactly one, the outcomes are symmetric:

| Prior `BF` | New `BF` | Consequence |
| ---: | ---: | --- |
| `-1` | `0` | Node height decreases by one; continue up to parent |
| `0` | `+1` | Node height unchanged; can stop |
| `+1` | `+2` | Unbalanced; rotation needed |

These tables are a helpful lens for understanding why **deleting a very deep leaf can still alter balance near the root**.

### 3.3. When Can We Stop?

Walking up to the parent does not always mean going all the way to the root. If after updating:

- The parent's subtree height did not decrease relative to before deletion, or
- A rotation restores the branch height to its exact prior value,

then higher ancestors see the exact same height as before and need no rebalancing from this operation.

Nevertheless, a simple recursive implementation can walk all the way back to the root, updating and checking every node along the path. Because AVL height is `O(log n)`, this approach is still `O(log n)` and is often easier to write correctly than early-stopping optimizations.

## 4. Four Rebalancing Cases After Deletion

After updating height, a node `x` can only become unbalanced with `BF=+2` or `BF=-2` if its subtree previously dropped by one level. The balance direction of the **heavy child** determines the rotation.

### 4.1. `BF(x)=+2`, Left Child Has `BF >= 0` — Right Rotation (LL)

Here the left subtree is taller. If the left child is balanced or left-leaning, rotate right once:

```text
Before:                Right-rotate at x:

          x                       y
         / \                     / \
        y   D                   A   x
       / \                         / \
      A   B                       B   D
```

After rotation:

- `y` becomes the subtree root.
- `x` becomes the right child of `y`.
- Subtree `B` moves to become the left child of `x`.

The condition `BF(y)=0` also belongs to this single-rotation branch. This is a particularly important case in AVL deletion.

### 4.2. `BF(x)=+2`, Left Child Has `BF < 0` — Left–Right Double Rotation (LR)

If the left child leans right, left-rotate at `y` first, then right-rotate at `x`:

```text
Before:                 After left-right rotation:

          x                       z
         / \                     / \
        y   D                   y   x
       / \                     / \ / \
      A   z                   A  B C  D
         / \
        B   C
```

`z` becomes the subtree root; `y` and `x` become the two children of `z`.

### 4.3. `BF(x)=-2`, Right Child Has `BF <= 0` — Left Rotation (RR)

This is the mirror image of the LL case. Left-rotate once:

```text
Before:                 Left-rotate at x:

      x                         y
     / \                       / \
    A   y                     x   D
       / \                   / \
      B   D                 A   B
```

If `BF(y)=0`, still use a single left rotation.

### 4.4. `BF(x)=-2`, Right Child Has `BF > 0` — Right–Left Double Rotation (RL)

If the right child leans left, right-rotate at `y`, then left-rotate at `x`:

```text
Before:                 After right-left rotation:

      x                         z
     / \                       / \
    A   y                     x   y
       / \                   / \ / \
      z   D                 A  B C  D
     / \
    B   C
```

### 4.5. Quick Decision Table

| Unbalanced node | Balance factor of heavy child | Rotation |
| --- | ---: | --- |
| `BF(x)=+2` | `BF(x.left) >= 0` | Right rotation (LL) |
| `BF(x)=+2` | `BF(x.left) < 0` | Left rotation at left child, then right rotation (LR) |
| `BF(x)=-2` | `BF(x.right) <= 0` | Left rotation (RR) |
| `BF(x)=-2` | `BF(x.right) > 0` | Right rotation at right child, then left rotation (RL) |

The conditions with equality are the memorable difference: **when the heavy child has `BF=0`, use a single rotation**, not a double rotation.

## 5. Special Case: Heavy Child Has Balance Factor 0

During AVL insertion, the first unbalanced node typically has its heavy child leaning in the same or opposite direction; a heavy child with `BF=0` does not arise in the same way during insertion's first rebalancing step. During deletion, this situation can occur.

Example:

```text
Before deletion:

          4
         / \
        2   6
           / \
          5   7

Delete node 2:

          4
           \
            6
           / \
          5   7

At 4: BF = 0 - 2 = -2
At 6: BF = 1 - 1 = 0
```

We must **left-rotate at 4**:

```text
          6
         / \
        4   7
         \
          5
```

Before deletion, the height of the subtree rooted at `4` was 3. After deletion and rotation, the height is still 3. Hence if this subtree has a parent above it, the parent sees no height decrease and propagation can stop.

Mistaking `BF(6)=0` for an RL case or picking a double rotation produces unnecessary restructuring and can corrupt height updates.

## 6. Why Can Deletion Require Multiple Rotations?

Consider a node `x` whose right subtree is one level taller than its left subtree before deletion:

```text
Before:
             x
            / \
         A(5)  y(6)
              /   \
           B(4)   C(5)

BF(x) = 5 - 6 = -1
BF(y) = 4 - 5 = -1
```

Suppose deletion shrinks subtree `A` from height 5 down to 4. Then `BF(x)=-2`. Right child `y` has `BF=-1`, so left-rotate at `x`.

After rotation:

```text
               y
              / \
             x   C(5)
            / \
          A(4) B(4)

x has height 5; y has height 6
```

Before deletion, the subtree rooted at `x` had height 7; after deletion and rotation, it has height 6. **Height still decreased by one level**, so the parent of `x` may have to update and possibly rotate as well.

If the same situation occurs at multiple ancestors, a single deletion can trigger a chain of rebalancings:

```text
Delete at leaf
   |
   v
Update parent, possibly rotate
   |
   v
Subtree height decreased?
   |
   +---- Yes ---> update grandparent, possibly rotate
   |                    |
   |                    v
   |              continue up to root
   |
   +---- No  ---> stop
```

This is why AVL deletion can require `O(log n)` rotations in the worst case. Each level needs at most one single rotation or one double rotation, yet the process may walk through `O(log n)` levels.

## 7. AVL Deletion Algorithm

A clean implementation lets the recursive function return:

- The new root of the subtree after deletion.
- A `removed` flag indicating whether the key actually existed.

### 7.1. Pseudocode

```text
DELETE(node, key):
    if node == null:
        return (null, false)

    if key < node.key:
        node.left, removed = DELETE(node.left, key)
    else if key > node.key:
        node.right, removed = DELETE(node.right, key)
    else:
        removed = true

        if node.left == null:
            return (node.right, true)
        if node.right == null:
            return (node.left, true)

        successor = MINIMUM(node.right)
        node.key = successor.key
        node.value = successor.value
        node.right, _ = DELETE(node.right, successor.key)

    if not removed:
        return (node, false)

    UPDATE_HEIGHT(node)
    node = REBALANCE(node)
    return (node, true)
```

Key points to note:

1. If the key is not found, do not alter the tree and do not update heights.
2. If the node has one or zero children, return the replacement subtree immediately.
3. If it has two children, copy the successor's contents and then delete the successor in the right subtree.
4. After a subtree changes, update height and rebalance the current node.
5. The subtree's new root value must be assigned back into the parent's link.

### 7.2. Updating Height and Single Rotation

Right rotation at `y`:

```text
        y                 x
       / \               / \
      x   C     ->      A   y
     / \                   / \
    A   B                 B   C
```

After changing links, you must update the height of **the old lower node first**, then the new upper node:

1. `y.height = 1 + max(height(y.left), height(y.right))`
2. `x.height = 1 + max(height(x.left), height(x.right))`

If `x` is updated before `y` has its new height, `x` may use a stale height value from `y`.

Left rotation works symmetrically.

### 7.3. Rebalance Function

```text
REBALANCE(x):
    UPDATE_HEIGHT(x)
    bf = BALANCE_FACTOR(x)

    if bf > 1:
        if BALANCE_FACTOR(x.left) < 0:
            x.left = ROTATE_LEFT(x.left)
        return ROTATE_RIGHT(x)

    if bf < -1:
        if BALANCE_FACTOR(x.right) > 0:
            x.right = ROTATE_RIGHT(x.right)
        return ROTATE_LEFT(x)

    return x
```

The `<0` and `>0` conditions on the heavy child automatically route `BF=0` into the single-rotation branch. This is concise and avoids missing deletion's special case.

## 8. Complete Python Implementation

The following example builds an AVL Map with unique integer keys and arbitrary values. `delete` returns `(new_root, removed)` so the caller knows whether the key was deleted.

```python
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class Node:
    key: int
    value: Any = None
    left: Node | None = None
    right: Node | None = None
    height: int = 1


def height(node: Node | None) -> int:
    return 0 if node is None else node.height


def balance_factor(node: Node | None) -> int:
    if node is None:
        return 0
    return height(node.left) - height(node.right)


def update_height(node: Node) -> None:
    node.height = 1 + max(height(node.left), height(node.right))


def rotate_right(y: Node) -> Node:
    x = y.left
    assert x is not None
    middle = x.right

    x.right = y
    y.left = middle

    update_height(y)  # Old lower node first.
    update_height(x)  # New upper root second.
    return x


def rotate_left(x: Node) -> Node:
    y = x.right
    assert y is not None
    middle = y.left

    y.left = x
    x.right = middle

    update_height(x)
    update_height(y)
    return y


def rebalance(node: Node) -> Node:
    update_height(node)
    bf = balance_factor(node)

    if bf > 1:
        if balance_factor(node.left) < 0:
            assert node.left is not None
            node.left = rotate_left(node.left)
        return rotate_right(node)

    if bf < -1:
        if balance_factor(node.right) > 0:
            assert node.right is not None
            node.right = rotate_right(node.right)
        return rotate_left(node)

    return node


def insert(
    root: Node | None,
    key: int,
    value: Any = None,
) -> Node:
    if root is None:
        return Node(key, value)

    if key < root.key:
        root.left = insert(root.left, key, value)
    elif key > root.key:
        root.right = insert(root.right, key, value)
    else:
        root.value = value
        return root

    return rebalance(root)


def minimum(node: Node) -> Node:
    while node.left is not None:
        node = node.left
    return node


def delete(
    root: Node | None,
    key: int,
) -> tuple[Node | None, bool]:
    if root is None:
        return None, False

    if key < root.key:
        root.left, removed = delete(root.left, key)
    elif key > root.key:
        root.right, removed = delete(root.right, key)
    else:
        removed = True

        # No left child: replace node with right subtree.
        if root.left is None:
            return root.right, True

        # No right child: replace node with left subtree.
        if root.right is None:
            return root.left, True

        # Two children: copy successor then delete successor in right branch.
        successor = minimum(root.right)
        root.key = successor.key
        root.value = successor.value
        root.right, _ = delete(root.right, successor.key)

    if not removed:
        return root, False

    # A subtree changed: update height and fix balance.
    return rebalance(root), True


def inorder(root: Node | None) -> list[int]:
    if root is None:
        return []
    return inorder(root.left) + [root.key] + inorder(root.right)


# Build tree:
#           4
#          / \
#         2   6
#            / \
#           5   7
root: Node | None = None
for key in [4, 2, 6, 5, 7]:
    root = insert(root, key, f"value-{key}")

assert inorder(root) == [2, 4, 5, 6, 7]
assert height(root) == 3

# Delete leaf 2: node 4 gets BF=-2, node 6 has BF=0.
root, removed = delete(root, 2)
assert removed
assert inorder(root) == [4, 5, 6, 7]
assert root is not None and root.key == 6
assert height(root) == 3

# Delete node with two children in the new state.
root, removed = delete(root, 6)
assert removed
assert inorder(root) == [4, 5, 7]

# Deleting a non-existent key does not change contents.
before = inorder(root)
root, removed = delete(root, 999)
assert not removed
assert inorder(root) == before
```

### 8.1. Why Must `delete` Return the New Root?

After rotation, a subtree's root can change. For instance, left rotation makes the right child the new subtree root. Hence the recursive function cannot merely mutate fields of the old node and ignore the return value; the parent must capture the new root:

```python
root.left, removed = delete(root.left, key)
```

and finally the outermost call must also assign:

```python
root, removed = delete(root, key)
```

If you forget to assign the new `root` at the outer level, the tree root may still point to the old node and lose the part rotated upward.

### 8.2. Why Update Height After Deletion?

Height stored in each node is **maintained metadata**—it does not update automatically when links change. Using stale values to compute `BF` can cause the algorithm to choose the wrong rotation or miss an unbalanced node.

Every rotation must also refresh the metadata of the involved nodes. Updating the lower node first and the upper node second is the safe order.

## 9. Tracing Propagation with an Example

Consider deleting a leaf in the left subtree of `x`. We record left/right subtree heights before and after:

```text
Before:
             x
            / \
         L(h) R(h+1)

BF(x) = -1

After deletion shrinks L by one:
             x
            / \
       L(h-1) R(h+1)

BF(x) = -2
```

Node `x` becomes right-heavy unbalanced. If the right subtree has `BF=-1`, left-rotate at `x`; the height of the newly rooted subtree decreases by one compared to before the deletion. The parent of `x` must notice that reduction.

If parent `p` originally had its left subtree taller than its right subtree by one level, and the shrinking branch is the left subtree, `BF(p)` can go from `+1` to `+2`; then `p` also needs rotation. This situation can repeat across multiple levels.

### 9.1. Comparing Three Outcomes After Updating an Ancestor

| Situation at current node | Subtree height after processing | Continue up to parent? |
| --- | --- | --- |
| Balanced, height unchanged | Unchanged | Not needed due to height |
| Balanced, height decreased by one | Decreased by one | Yes |
| Unbalanced, rotated with heavy child `BF=0` | Usually retains pre-deletion height | Can stop |
| Unbalanced, rotated with heavy child `BF=±1` or double rotation | Decreased by one | Yes |

In the last row, the `±1` sign must match the heavy direction of the subtree: `+1` when `BF(x)=+2`, `-1` when `BF(x)=-2`. If the heavy child leans the opposite way, use a double rotation.

### 9.2. Early-Stopping Optimization

An iterative algorithm can record the pre-deletion height of each subtree or use a `height_decreased` flag. After updating/rotating:

1. Compute the new height of the current subtree.
2. Compare against its pre-deletion height.
3. If equal, stop.
4. If lower by one, continue up to the parent.

The recursive version in section 8 does not stop early; it checks every ancestor along the search/deletion path. Both approaches are correct if metadata updates are accurate. Early stopping only saves constant work at unnecessary levels without changing the `O(log n)` bound.

## 10. Deleting the Successor and the Height Propagation Path

When deleting a node with two children, the starting point for updates can be confusing:

```text
              40
             /  \
           20    60
           /  \   /  \
          10  30 50  70
                /
               45
```

Delete `40`:

- Successor is `45`, the smallest node in the right subtree.
- Copy key `45` into the root node holding `40`.
- Delete node `45` at its old position, the left child of `50`.
- Start updating height from `50`, then pass through `60`, and finally reach the new root carrying key `45`.

In this example, the initial tree satisfies AVL: subtree rooted at `20` has height 2, subtree rooted at `60` has height 3. After deleting `45`, node `50` drops from height 2 to 1; node `60` drops from 3 to 2; the new root `45` has two subtrees of height 2 and is balanced. The update path passes through three levels even though no rotation is needed.

If `45` had been the direct right child of the deleted node, the update path starts right at the successor node. If the predecessor is used instead, the update path lies in the left subtree.

**It is not the new key value that unbalances the tree.** The height change comes from removing the successor at its old location. Copying the key merely preserves the BST ordering invariant after replacement.

## 11. How Do AVL Deletion and Insertion Differ?

| Property | AVL Insertion | AVL Deletion |
| --- | --- | --- |
| Initial point of change | New leaf position | Removed node or successor/predecessor position |
| Update direction | From new leaf up to root | From deleted node's site up to root |
| May need rotations | Yes | Yes |
| Number of unbalanced positions to fix | After the first rotation, subtree height usually returns to pre-insertion level; no need to continue due to height | May need to continue after rotation if subtree height still decreased |
| Number of rebalancings | At most one unbalanced position (one single or double rotation) in standard AVL | Up to `O(log n)` positions along the path to the root |
| Time | `O(log n)` | `O(log n)` |

The difference does not lie in the rotation formulas, since both operations use the same rotations. The difference is **whether height continues to change after rotation**.

## 12. Complexity Analysis

For an AVL tree with `n` nodes:

- Finding the key to delete follows one path from root downward, taking `O(log n)`.
- Finding the successor/predecessor follows one path in a subtree, taking `O(log n)` in the worst case.
- Updating height and balance factor at each ancestor takes `O(1)`.
- Number of ancestors along the path is `O(log n)`.
- Each ancestor performs at most one single or one double rotation; total rotations are `O(log n)` in the worst case.

Therefore:

| Operation | Time |
| --- | --- |
| Search for key | `O(log n)` |
| Find successor | `O(log n)` |
| Delete and rebalance | `O(log n)` |
| One single rotation | `O(1)` |
| One double rotation | `O(1)` (two single rotations) |
| Recursion stack memory | `O(log n)` |

A single or double rotation only changes a fixed number of links, so its individual cost is constant. The `O(log n)` bound for deletion comes from **the number of levels that may need to be traversed and rebalanced**, not from a single isolated rotation.

## 13. Checking Invariants After Deletion

After each operation, two sets of conditions should be verified together:

### 13.1. BST Order

An inorder traversal must return keys in strictly increasing order if keys are unique:

```python
def is_strictly_sorted(values: list[int]) -> bool:
    return all(
        values[i] < values[i + 1]
        for i in range(len(values) - 1)
    )
```

If the order is wrong, either the successor/predecessor replacement or child reattachment after rotation was wrong.

### 13.2. Height and Balance

You can write a recursive check returning true height while validating stored node metadata:

```python
def validate_avl(
    node: Node | None,
    low: int | None = None,
    high: int | None = None,
) -> tuple[bool, int]:
    if node is None:
        return True, 0

    if low is not None and node.key <= low:
        return False, 0
    if high is not None and node.key >= high:
        return False, 0

    left_ok, left_height = validate_avl(node.left, low, node.key)
    right_ok, right_height = validate_avl(node.right, node.key, high)

    actual_height = 1 + max(left_height, right_height)
    balanced = abs(left_height - right_height) <= 1
    metadata_ok = node.height == actual_height

    return (
        left_ok and right_ok and balanced and metadata_ok,
        actual_height,
    )


assert validate_avl(root)[0]
```

This check **verifies the whole tree**, so it costs `O(n)` time; do not call it inside every deletion in a performance implementation, or deletion cost will rise to `O(n)`.

### 13.3. Recommended Test Cases

- Deleting from an empty tree.
- Deleting a non-existent key.
- Deleting the root when it is a leaf.
- Deleting a node with one left child or one right child.
- Deleting a node with two children, both direct successor and deeper successor.
- LL, LR, RR, RL imbalances.
- Heavy child with `BF=0`.
- Deleting multiple keys consecutively to trigger multiple rebalancings.
- Checking inorder, metadata height, and balance factor after each deletion.

## 14. Common Mistakes

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Deleting by BST only without updating heights | Stale metadata makes BF wrong | Update from deletion site up to root |
| Rotating only at the first unbalanced node | Ancestors may remain unbalanced after deletion | Continue if subtree height decreased |
| Choosing double rotation when heavy child has `BF=0` | Wrong rotation in special case | `BF=+2`: right-rotate if left child `>=0`; `BF=-2`: left-rotate if right child `<=0` |
| Updating new root height before old node height | Uses stale child height | Update lower node first, upper node second |
| Replacing key with successor without deleting old successor | Two nodes with the same key | Copy successor then delete at old location |
| Updating only deleted node, skipping successor's parent | Right branch changed without metadata updates | Start propagation from old successor's parent |
| Forgetting to return new root after rotation | Parent keeps link to old subtree root | Reassign recursive return and outer root |
| Incrementing/decrementing height with wrong convention | BF and height off by one | Pick one convention and use consistently |
| Allowing duplicates without a rule | BST and deletion unclear which node is removed | Define semantics for duplicate keys |
| Checking only inorder order | Tree may be valid BST yet unbalanced | Check both height and BF |
| Running full-tree validator on every deletion | Turns `O(log n)` operation into `O(n)` | Use validator in tests, not normal execution path |

## 15. Practice Exercises

**Exercise 1 — Updating BF.** A node has `BF=+1`. If its left subtree height decreases by one, what is its new BF? How does the node's height change? What if the node previously had `BF=0`?

**Exercise 2 — Selecting rotation.** Node `x` has `BF=+2` and its left child has `BF=-1`. Which rotation is needed and in what order?

**Exercise 3 — Special case.** Node `x` has `BF=-2` and its right child has `BF=0`. Which rotation do you pick? After rotation, can the subtree height stay the same as before deletion?

**Exercise 4 — Deleting two children.** In a BST, why can a two-child node be replaced by its successor? Where is the successor found? Where does the height-update path begin?

**Exercise 5 — Propagation.** Explain why after a rotation at an ancestor, subtree height can still drop by one and unbalance a node higher up.

**Exercise 6 — Insertion vs. deletion.** Why can AVL deletion require multiple rebalancings whereas standard AVL insertion only needs to handle the first unbalanced point?

**Exercise 7 — Pseudocode.** Write pseudocode for `delete(node,key)` returning the new root and a flag indicating whether the key was found. Show where height is updated and `rebalance` is called.

**Exercise 8 — Cost analysis.** An AVL tree has `n` nodes. State the worst-case costs for key lookup, successor lookup, updating ancestors, number of rotations, and recursion stack space.

**Exercise 9 — Bug hunt.** A function deletes a successor in the right subtree but only updates the height of the root holding the replacement key. Why is this wrong?

**Exercise 10 — Testing.** Propose a test suite covering leaf deletion, one-child deletion, two-child deletion, all four rotation cases, and a heavy child with BF equal to 0. Which invariants should be asserted after each case?

<details>
<summary>Answer Hints</summary>

1. New `BF` is `0`; node height decreases by one. If old BF was `0`, new BF is `-1` and node height is unchanged.
2. Double LR rotation: left-rotate at left child, then right-rotate at `x`.
3. Single left rotation. With a heavy child of BF 0, subtree height after rotation typically equals pre-deletion height, so propagation can stop.
4. The successor is the smallest node in the right subtree, so all remaining keys preserve BST order upon replacement. Updates start at the old successor's parent (or the successor itself if it was the direct right child), then walk up to the root.
5. Deletion can shorten a branch; rotation restores balance without necessarily restoring the old height. The parent sees a shrunken subtree and must update further and possibly rotate.
6. After insertion, rotating at the first unbalanced point usually restores subtree height to its pre-insertion level. After deletion, post-rotation height may still be one lower, so higher ancestors remain affected.
7. Search by BST; 0/1 child returns replacement subtree; 2 children copies successor then deletes successor in right subtree; if deleted, update height and rebalance while unwinding.
8. Search `O(log n)`, successor lookup `O(log n)`, walking up at most `O(log n)` ancestors, total rotations `O(log n)`, recursion stack `O(log n)`.
9. Deleting the successor changes heights along the path from the successor's location up to the right subtree's root. Without updating the successor's parent and intermediate ancestors, BF may use stale metadata and miss imbalances.
10. Verify strictly increasing inorder; each node has height equal to `1+max`; every BF in `{-1,0,+1}`; returned root is correct; deleted key is gone; remaining keys are findable. For the BF-0 heavy-child case, verify single rotation and unchanged subtree height relative to pre-deletion.

</details>

## 16. Takeaways

**AVL deletion is BST deletion plus upward height-change propagation to the root.** After deleting a leaf, a one-child node, or the successor/predecessor of a two-child node, heights must be updated at every ancestor and `BF` checked. When `BF=+2`, choose right rotation if the left child has non-negative BF, otherwise LR double rotation. When `BF=-2`, choose left rotation if the right child has non-positive BF, otherwise RL double rotation.

A heavy child with `BF=0` is the special case of deletion: use a **single rotation**, and the subtree height after rotation may return to its exact pre-deletion level, allowing propagation to stop. In other cases, height can continue to decrease after rotation; thus multiple ancestors may require rebalancing. Because AVL height stays `O(log n)`, search, deletion, and total update/rotation work still have an `O(log n)` bound.
