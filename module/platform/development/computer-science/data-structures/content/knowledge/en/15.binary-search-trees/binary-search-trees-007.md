# Deleting a Two-Child Node Using Predecessor or Successor

In the **Binary Search Trees** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, deletion in a **binary search tree (BST)** has one case that requires careful handling: the node to delete has **both a left child and a right child**. If we simply remove that node from the tree, both subtrees could lose their connection to the rest of the tree and break search ordering.

The standard solution is to replace the deleted node with a key adjacent to it in inorder order:

- **Inorder predecessor:** the largest key in the left subtree.
- **Inorder successor:** the smallest key in the right subtree.

Both are the keys immediately before or immediately after the deleted key in ascending order. Replacing with either key preserves the BST property; afterward we delete the replacement node from its old position. Conveniently, the predecessor or successor **cannot have two children**, so that final deletion step reduces to the leaf or one-child case.

This lesson explains the BST invariant, proves why both choices are valid, analyzes when the replacement node is a direct child versus deeper down, and implements the operation in Python with parent links. We also compare **copying key/value** against **moving the node**, check edge cases, and analyze time/space complexity by tree height.

In the broader data-structures landscape, BSTs keep data ordered by key; arrays and linked lists store elements by position or links; stacks and queues enforce LIFO/FIFO rules; hash tables prioritize key lookup; heaps prioritize extrema extraction; graphs model general relations. BST deletion shows why **structural invariants** must be preserved after every mutation, a principle that applies across all of those structures.

## 1. Reviewing the Invariant of a Binary Search Tree

A BST stores keys in nodes. Under this lesson's **distinct-keys** convention, at every node `x`:

- Every key in the left subtree of `x` is smaller than `x.key`.
- Every key in the right subtree of `x` is greater than `x.key`.
- Both subtrees must satisfy the same rule.

We can visualize the intervals as:

```text
                 x.key
                /     \
       keys < x.key   keys > x.key
```

This property must hold **at every node**, not only at the root. It enables lookup by comparing keys and descending into only one subtree.

### 1.1. BST Example

```text
                     50
                   /    \
                 30      70
                /  \    /  \
              20   40  60   80
                         /
                        55
```

Inorder traversal (Left → Node → Right) produces:

```text
20, 30, 40, 50, 55, 60, 70, 80
```

This ascending order comes from the BST invariant. When deleting 50, we must preserve this order for the remaining nodes.

### 1.2. Duplicate-Key Convention

This lesson uses **one node per key**. When inserting an existing key, the map example updates the value at that node instead of creating a second node.

If an application needs multiple records with the same key, choose a clear policy:

- Store occurrence counts in a `count` field on the same node.
- Store a list of values at the node.
- Use a unique secondary key, such as a `(key, sequence_id)` pair.
- Route equal keys consistently to one side, maintaining that policy consistently across deletions and rebalancing.

You cannot apply the "all left keys smaller, all right keys greater" argument to a tree allowing duplicate keys without defining a specific rule.

## 2. Three Deletion Cases in a BST

Before examining the two-child node, classify deletion by the number of children of node `z`:

| Case | Structure of `z` | Action |
|---|---|---|
| **0 children** | `z.left is None` and `z.right is None` | Remove link from parent to `z`; if `z` is root, tree becomes empty. |
| **1 child** | Only one child exists | Connect `z`'s parent directly to the sole child. |
| **2 children** | Both `left` and `right` exist | Replace `z` with predecessor or successor, then delete the replacement node from its old slot. |

The first two cases need no replacement key. Only the third case requires preserving the ordering across two subtrees.

### 2.1. Deleting a Leaf Node

Example deleting 20:

```text
Before:                After:

      50                   50
     /  \                 /  \
   30    70              30    70
  / \                   / \
20  40                 -  40
```

Simply set `30.left = None`. Remaining nodes stay in place and still satisfy BST.

### 2.2. Deleting a One-Child Node

Example deleting 60 when 60 has only left child 55:

```text
Before:                After:

      70                   70
     /                    /
    60                   55
   /
  55
```

Connect parent 70 directly to 55. Because 55 already lay in 70's left subtree, ordering remains valid.

### 2.3. Deleting a Two-Child Node

For `z=50`, its two children are 30 and 70. If we immediately remove 50, we need a way to attach both subtrees into one position so that all left keys remain smaller than all right keys. Predecessor and successor provide two natural choices already sitting right next to 50 in inorder order.

## 3. What Are Inorder Predecessor and Successor?

The inorder sequence of a BST is ascending. For a node with key `k`:

- **Predecessor** is the largest key smaller than `k`.
- **Successor** is the smallest key greater than `k`.

If `z` has both subtrees:

\[
predecessor(z)=\max(z.left)
\]

\[
successor(z)=\min(z.right)
\]

### 3.1. Finding Predecessor

Step into the left subtree once, then go right repeatedly until there is no right child:

```text
predecessor(z):
    node = z.left
    while node.right != None:
        node = node.right
    return node
```

Because every key in the left subtree is smaller than `z.key`, going right repeatedly picks the largest key in that subtree.

### 3.2. Finding Successor

Step into the right subtree once, then go left repeatedly until there is no left child:

```text
successor(z):
    node = z.right
    while node.left != None:
        node = node.left
    return node
```

Because every key in the right subtree is greater than `z.key`, going left repeatedly picks the smallest key in that subtree.

### 3.3. Why Can't Predecessor/Successor Have Two Children?

Consider predecessor `y = max(z.left)`:

- `y` cannot have a right child. If it did, that node would have a key larger than `y.key` and still reside in `z`'s left subtree, contradicting that `y` is the largest key.
- `y` may have a left child.

Hence, the predecessor has **at most one child**, and if so, only a left child.

Similarly, consider successor `y = min(z.right)`:

- `y` cannot have a left child, as there would be a smaller key than `y.key` inside `z`'s right subtree.
- `y` may have a right child.

Hence, the successor has **at most one child**, and if so, only a right child.

This is why deleting the replacement node always reduces to the **0 or 1 child** case.

## 4. Deleting Using the Successor

Suppose we have the BST:

```text
                     50
                   /    \
                 30      70
                /  \    /  \
              20   40  60   80
                         /
                        55
```

We want to delete 50. The successor of 50 is 55, because 55 is the smallest key in the right subtree.

There are two order-equivalent implementation strategies:

1. **Copy data:** copy node 55's key and value into node 50, then delete node 55 at its old position.
2. **Move the node:** detach node 55 from its old position and splice node 55 itself into node 50's position.

### 4.1. Successor Lies Deeper in the Right Subtree

In the example, successor 55 is the left child of 60:

```text
Before deleting 50:

                     50
                   /    \
                 30      70
                /  \    /  \
              20   40  60   80
                         /
                        55
```

Step 1: detach 55 from its old slot. Because 55 has no left child but may have a right child, connect its old parent (60) to its right child. Here 55 has no children so `60.left = None`.

Step 2: replace 50 with 55, attaching left subtree 30 and right subtree 70 to node 55.

Result:

```text
                     55
                   /    \
                 30      70
                /  \    /  \
              20   40  60   80
```

Inorder remains:

```text
20, 30, 40, 55, 60, 70, 80
```

We removed exactly key 50, lost no other keys, and preserved ascending order.

### 4.2. Successor Is the Direct Right Child

Consider the case:

```text
       50
      /  \
    30    70
            \
             80
```

The successor is 70, the **direct right child of the node to delete**. We must not detach 70 from its old position before replacing the root node, because 70 is itself the right subtree of the deleted node. The algorithm must distinguish:

- If the successor's parent is `z`, keep the successor's current right subtree as-is.
- If the successor lies deeper, first connect the successor's old parent to the successor's right child, and only then attach `z`'s old right subtree to the successor.

This is a critical branch in the `transplant` algorithm.

## 5. Deleting Using the Predecessor

We can also pick the predecessor instead of the successor. On the sample tree, the predecessor of 50 is 40.

```text
Before:

                     50
                   /    \
                 30      70
                /  \    /  \
              20   40  60   80

After replacing 50 with 40:

                     40
                   /    \
                 30      70
                /       /  \
              20       60   80
```

If 40 is a leaf, simply detach it from its old parent (30), then splice node 40 into 50's slot. The new inorder is `20, 30, 40, 60, 70, 80`.

### 5.1. Predecessor Has a Left Child

The predecessor is the largest node in the left subtree, so it has no right child, yet **may have a left child**. When detaching the predecessor from its old slot, connect its old parent to that left subtree.

```text
                   50
                  /
                30
               /  \
             20    40
                  /
                 35

predecessor(50) = 40
```

When detaching 40 from the left subtree, `30.right` must connect to 35. Then 40 is lifted to replace 50, keeping `40.left = 30` and `40.right = old right subtree of 50`.

### 5.2. Predecessor Is the Direct Left Child

```text
       50
      /  \
    30    70
   /  \
  20  40
```

The predecessor is 40, the direct right child of 30. We replace 50 with 40, keep 40's left subtree (if any), and attach 50's old right subtree to `40.right`.

Just like with the successor, we must distinguish whether the predecessor is the **direct left child** or lies deeper down.

## 6. Algorithm Using the `transplant` Operation

A clean way to implement this is storing `parent` in each node. The `transplant(u, v)` function replaces node `u` in its parent's slot with node `v`:

- If `u` is `root`, `v` becomes `root`.
- If `u` is the left child of its parent, set `parent.left = v`.
- If `u` is the right child, set `parent.right = v`.
- If `v` is not `None`, update `v.parent` to `u`'s old parent.

This function updates only **one link at the parent** and the reverse `parent` link of the replacement node. It does not attach other subtrees automatically; the delete algorithm must perform those steps in the right order.

### 6.1. Complete Python Implementation

The code uses unique integer keys to focus on deletion logic. When inserting an existing key, the map updates the value at the existing node. Nodes hold parent links so `transplant` updates the tree in a constant number of pointer operations.

```python
from __future__ import annotations
from dataclasses import dataclass


@dataclass(eq=False, slots=True)
class Node:
    key: int
    value: object
    left: Node | None = None
    right: Node | None = None
    parent: Node | None = None


class BSTMap:
    def __init__(self):
        self.root: Node | None = None
        self.size = 0

    def find_node(self, key: int) -> Node | None:
        current = self.root
        while current is not None:
            if key == current.key:
                return current
            if key < current.key:
                current = current.left
            else:
                current = current.right
        return None

    def put(self, key: int, value: object) -> None:
        if self.root is None:
            self.root = Node(key, value)
            self.size = 1
            return

        current = self.root
        parent = None

        while current is not None:
            parent = current
            if key == current.key:
                current.value = value
                return
            if key < current.key:
                current = current.left
            else:
                current = current.right

        new_node = Node(key, value, parent=parent)
        if key < parent.key:
            parent.left = new_node
        else:
            parent.right = new_node
        self.size += 1

    @staticmethod
    def minimum(node: Node) -> Node:
        while node.left is not None:
            node = node.left
        return node

    @staticmethod
    def maximum(node: Node) -> Node:
        while node.right is not None:
            node = node.right
        return node

    def _transplant(self, old: Node, new: Node | None) -> None:
        parent = old.parent

        if parent is None:
            self.root = new
        elif old is parent.left:
            parent.left = new
        else:
            parent.right = new

        if new is not None:
            new.parent = parent

    def _detach(self, node: Node) -> None:
        node.left = None
        node.right = None
        node.parent = None

    def delete(self, key: int, replacement: str = "successor") -> bool:
        if replacement not in ("successor", "predecessor"):
            raise ValueError("replacement must be successor or predecessor")

        z = self.find_node(key)
        if z is None:
            return False

        if z.left is None:
            self._transplant(z, z.right)

        elif z.right is None:
            self._transplant(z, z.left)

        elif replacement == "successor":
            y = self.minimum(z.right)

            if y.parent is not z:
                self._transplant(y, y.right)
                y.right = z.right
                y.right.parent = y

            self._transplant(z, y)
            y.left = z.left
            y.left.parent = y

        else:
            y = self.maximum(z.left)

            if y.parent is not z:
                self._transplant(y, y.left)
                y.left = z.left
                y.left.parent = y

            self._transplant(z, y)
            y.right = z.right
            y.right.parent = y

        self._detach(z)
        self.size -= 1
        return True

    def inorder_items(self):
        pending: list[Node] = []
        current = self.root

        while current is not None or pending:
            while current is not None:
                pending.append(current)
                current = current.left

            current = pending.pop()
            yield current.key, current.value
            current = current.right

    def __len__(self) -> int:
        return self.size
```

### 6.2. Reading the Successor Branch

For a deleted node `z` with two children:

1. `y = minimum(z.right)`. Node `y` has no left child.
2. If `y.parent is not z`, `y` lies deeper. Detach `y` by replacing it with `y.right`; this is the only subtree it can have in its old slot.
3. Attach `z`'s old right subtree to `y.right`.
4. Replace `z` with `y`.
5. Attach `z`'s old left subtree to `y.left`.

If `y.parent is z`, the successor is the direct right child. We do not detach `y` from the right subtree first; we simply replace `z` with `y` and attach `z`'s old left subtree.

### 6.3. Reading the Predecessor Branch

Symmetric to successor:

1. `y = maximum(z.left)`. Node `y` has no right child.
2. If `y.parent is not z`, `y` lies deeper. Detach `y` by replacing it with `y.left`.
3. Attach `z`'s old left subtree to `y.left`.
4. Replace `z` with `y`.
5. Attach `z`'s old right subtree to `y.right`.

If `y.parent is z`, the predecessor is the direct left child. We keep `y`'s left subtree intact and only attach `z`'s old right subtree.

### 6.4. Why Must a Direct Replacement Be Distinguished?

If the successor is `z.right` itself, we must not detach it from that slot as in the deeper case before replacing `z`. Doing so could lose the link to the right subtree or assign broken parent–child links. The check `y.parent is not z` distinguishes the two cases:

- **Lies deeper:** must detach `y` from its old parent first, then attach `z`'s right subtree.
- **Direct child:** no need to detach from `z`'s right subtree; simply replace `z` with `y`.

Predecessor follows the symmetric rule.

## 7. Copying Key/Value Instead of Moving Nodes

Another common approach avoids moving the successor/predecessor object into `z`'s position:

1. Find successor `y`.
2. Copy `y.key` and `y.value` into `z`.
3. Delete node `y` at its old position using the at-most-one-child deletion rule.

Using successor:

```python
def delete_by_copying_successor(self, key: int) -> bool:
    z = self.find_node(key)
    if z is None:
        return False

    if z.left is None:
        self._transplant(z, z.right)
    elif z.right is None:
        self._transplant(z, z.left)
    else:
        successor = self.minimum(z.right)
        z.key = successor.key
        z.value = successor.value
        self._transplant(successor, successor.right)
        self._detach(successor)

    self.size -= 1
    return True
```

If using predecessor, replace `minimum(z.right)` with `maximum(z.left)` and when deleting the predecessor, replace it with `predecessor.left`.

### 7.1. Comparing Payload Copying vs. `transplant`

| Criterion | Copying key/value | Moving node via `transplant` |
|---|---|---|
| Original `z` object | Remains at its old position, but carries new key/value. | Detached from the tree. |
| Successor/predecessor object | Detached from its old position. | Moved into `z`'s position. |
| Child links | Often simpler if only left/right exist; still must update parent if `parent` is stored. | Must relink both left and right subtrees in the right order. |
| External references to nodes | References to `z` stay alive, though its key changes. | References to `z` see a detached node; references to `y` stay `y` but at a new position. |
| Complex keys/values | Must define payload copying and ownership. | Moves node object, no deep payload copy needed. |
| BST correctness | Valid if both key/value are copied consistently and the replacement node is deleted properly. | Valid if `transplant` and all parent/child updates are accurate. |

For a map storing key–value pairs, **never copy only the key while forgetting the matching value**. Otherwise `get(key)` could return another key's data.

Both approaches can be right. Choose based on the API contract and whether the application holds external references to **node objects**. If nodes are internal details and nothing holds references, payload copying can be simpler. If preserving the successor/predecessor node's identity is important, `transplant` is often more suitable.

## 8. Validating the BST Invariant and Parent Links

After deletion, two groups of conditions must be checked:

1. **Key order:** every key in the left subtree is smaller than the current node, and every key in the right subtree is greater.
2. **Parent links:** `root` has `parent is None`; if `node.left` is not `None`, then `node.left.parent is node`, and similarly for the right child.

A BST check that compares only with the direct parent is insufficient. For example:

```text
       50
      /
     30
       \
        60   ← greater than 50, invalid even though 60 > 30
```

We must validate using **ancestor bound intervals**.

### 8.1. Validation Function

```python
def validate_bst(node, low=None, high=None, parent=None) -> bool:
    if node is None:
        return True

    if node.parent is not parent:
        return False
    if low is not None and not (low < node.key):
        return False
    if high is not None and not (node.key < high):
        return False

    return (
        validate_bst(node.left, low, node.key, node)
        and validate_bst(node.right, node.key, high, node)
    )


def keys_inorder(tree: BSTMap) -> list[int]:
    return [key for key, _ in tree.inorder_items()]
```

The function assumes integer keys and that `None` is used solely as an unbounded sentinel. If `None` is a valid key, use a dedicated sentinel for unbounded intervals.

### 8.2. Testing Deletion by Successor

```python
def build_sample() -> BSTMap:
    tree = BSTMap()
    for key in [50, 30, 70, 20, 40, 60, 80, 55, 57]:
        tree.put(key, f"value-{key}")
    return tree


tree = build_sample()
assert keys_inorder(tree) == [20, 30, 40, 50, 55, 57, 60, 70, 80]
assert tree.delete(50, replacement="successor")
assert keys_inorder(tree) == [20, 30, 40, 55, 57, 60, 70, 80]
assert tree.size == 8
assert validate_bst(tree.root)
assert tree.find_node(55).value == "value-55"
assert tree.find_node(50) is None
```

### 8.3. Testing Deletion by Predecessor

```python
tree = build_sample()
assert tree.delete(50, replacement="predecessor")
assert keys_inorder(tree) == [20, 30, 40, 55, 57, 60, 70, 80]
assert tree.size == 8
assert validate_bst(tree.root)
assert tree.find_node(40).value == "value-40"
assert tree.find_node(50) is None
```

### 8.4. Direct Replacement Node Cases

```python
successor_direct = BSTMap()
for key in [50, 30, 70, 80]:
    successor_direct.put(key, key)

assert successor_direct.delete(50, replacement="successor")
assert list(successor_direct.inorder_items()) == [
    (30, 30), (70, 70), (80, 80)
]
assert validate_bst(successor_direct.root)

predecessor_direct = BSTMap()
for key in [50, 30, 70, 20]:
    predecessor_direct.put(key, key)

assert predecessor_direct.delete(50, replacement="predecessor")
assert list(predecessor_direct.inorder_items()) == [
    (20, 20), (30, 30), (70, 70)
]
assert validate_bst(predecessor_direct.root)
```

### 8.5. Replacement Node with One Child

```python
# Successor 55 has right child 57.
with_successor_child = BSTMap()
for key in [50, 30, 70, 60, 80, 55, 57]:
    with_successor_child.put(key, key)

assert with_successor_child.delete(50, replacement="successor")
assert list(with_successor_child.inorder_items()) == [
    (30, 30), (55, 55), (57, 57), (60, 60), (70, 70), (80, 80)
]
assert validate_bst(with_successor_child.root)

# Predecessor 45 has left child 43.
with_predecessor_child = BSTMap()
for key in [50, 30, 70, 20, 40, 45, 43]:
    with_predecessor_child.put(key, key)

assert with_predecessor_child.delete(50, replacement="predecessor")
assert list(with_predecessor_child.inorder_items()) == [
    (20, 20), (30, 30), (40, 40), (43, 43), (45, 45), (70, 70)
]
assert validate_bst(with_predecessor_child.root)
```

These examples test the part most easily missed: when detaching the successor, its **right child** must be spliced into its old position; when detaching the predecessor, its **left child** must be spliced into its old position.

## 9. Choosing Predecessor or Successor?

Both methods are valid. Some selection criteria:

### 9.1. Based on Subtree Depth

- Predecessor sits deepest to the right in the left subtree.
- Successor sits deepest to the left in the right subtree.

If one side has a shorter search path, taking the replacement node from that side traverses fewer links. However, in an unbalanced BST, knowing in advance which side is shallower may require subtree-height metadata. Never assume this information is always available.

### 9.2. Based on Subtree Size

Some implementations choose predecessor from the larger subtree or successor from the other side to reduce imbalance in practice. This is a **heuristic**, not a guarantee that the tree stays balanced.

If logarithmic height guarantees are needed, use a self-balancing structure like AVL or Red–Black Trees and update metadata/rotations according to that tree's algorithm. Simply choosing predecessor or successor does not self-balance a BST.

### 9.3. Alternating Choice

You can alternate between predecessor and successor across deletions to avoid bias under certain workloads. Still, this is no substitute for a balancing invariant and does not guard against adversarial input sequences.

### 9.4. Comparison Table

| Criterion | Predecessor | Successor |
|---|---|---|
| Source location | Largest in left subtree | Smallest in right subtree |
| Search path | Go left once, then right all the way | Go right once, then left all the way |
| Which child can replacement have? | Only a left child | Only a right child |
| When detaching from old slot | Replace with left child if present | Replace with right child if present |
| When placing into `z`'s slot | Attach `z`'s old right subtree; keep/attach left subtree | Attach `z`'s old left subtree; keep/attach right subtree |
| BST validity | Valid | Valid |

## 10. Proof That Replacement Preserves the BST

Let `z` be a two-child node, `L` its left subtree, and `R` its right subtree.

By the initial BST invariant:

\[
\forall x\in L:\ x.key<z.key
\]

\[
\forall y\in R:\ y.key>z.key.
\]

### 10.1. Choosing Successor `s = min(R)`

By definition of minimum:

- No key in `R` is smaller than `s.key`.
- Because `s` belongs to `R`, `s.key > z.key`.
- Every key in `L` is smaller than `z.key`, hence also smaller than `s.key`.
- Every remaining key in `R` is greater than `s.key` (since keys are distinct).

Therefore, placing `s` at `z`'s position and attaching `L` as its left tree and the remainder of `R` as its right tree satisfies both ordering conditions.

Detaching `s` from its old position does not break the BST because `s` has no left child; replacing it with its right subtree (if any) keeps that subtree within its old parent's valid interval.

### 10.2. Choosing Predecessor `p = max(L)`

Symmetrically:

- No key in `L` is greater than `p.key`.
- `p.key < z.key`.
- Every key in `R` is greater than `z.key`, hence greater than `p.key`.
- Every remaining key in `L` is smaller than `p.key`.

Thus, placing `p` at `z`'s position with the remaining `L` on the left and `R` on the right preserves ordering.

`p` has no right child; replacing it at its old slot with its left child (if any) preserves the old parent's valid key range.

### 10.3. Node Count

Two-child deletion:

- Moves or copies data of one replacement key.
- Removes exactly one node at the replacement key's old slot (or node `z`, depending on implementation).
- Neither creates extra logical nodes nor drops other keys.

Therefore, the BST size decreases by exactly one if `z` existed. If the key did not exist, `size` is unchanged.

## 11. Time and Space Complexity

Let `n` be the number of nodes in the BST and `h` be the tree height.

| Step | Time |
|---|---:|
| Find node to delete `z` | O(h) |
| Find successor via minimum of right subtree | O(h) |
| Find predecessor via maximum of left subtree | O(h) |
| Transplant and relink a few pointers | O(1) |
| Total deletion by predecessor or successor | O(h) |

Finding the node and finding the replacement traverse paths in the tree; the total length of these paths does not exceed a constant multiple of height. Relinking updates only a constant number of pointers.

### 11.1. Balanced vs. Skewed Trees

| BST shape | Height | Deleting a key |
|---|---:|---:|
| Balanced | O(log n) | O(log n) |
| Skewed into a chain | O(n) | O(n) |

A standard BST **does not automatically guarantee balance**. Inserting ascending keys `10,20,30,40,...` can turn the tree into one long path. Then search, predecessor/successor lookup, and deletion can all become linear.

With AVL or Red–Black Trees, height is kept O(log n). After deletion, the tree may need to **rebalance**; total operation cost remains O(log n) per the guarantees of that balanced structure. Never take the plain-BST `transplant` steps alone and assume every self-balancing tree needs only those exact steps.

### 11.2. Space

With the iterative implementation using `parent`:

- Finding `z`, predecessor/successor, and `transplant` take O(1) auxiliary space.
- No recursion stack is needed.
- Each node stores one extra `parent` reference, i.e., O(n) references across the whole structure.

If implemented recursively without parent pointers, the call stack can take O(h). Copying/moving a pair of key–value references is also O(1) in a fixed-size data model; deep-copying a large object has its own cost.

## 12. Edge Cases to Test

1. **Deleting a non-existent key:** return failure or `False`; do not change `size`.
2. **Deleting a two-child root:** predecessor/successor must become the new root; `root.parent` must be `None`.
3. **Successor is direct right child:** do not detach it via the "deeper" branch.
4. **Predecessor is direct left child:** keep the predecessor's left subtree, only attach `z`'s old right subtree.
5. **Replacement node has one child:** connect that child to the old parent at the old position.
6. **Replacement node is a leaf:** old position becomes `None`.
7. **Single-node tree:** deleting root makes the tree empty and `size=0`.
8. **Node to delete has only one child:** no predecessor/successor needed; `transplant` directly.
9. **Duplicate keys:** must follow the chosen policy; this lesson's code uses one node per key and updates value on duplicate insertion.
10. **Parent pointers:** every `left`/`right` attachment must update `child.parent`; root has no parent.
11. **External references to nodes:** payload copying and `transplant` affect node identity differently.
12. **Balanced trees:** if height/color/size metadata exist, update them and rebalance after changing links.

## 13. Common Mistakes

1. **Picking successor as the largest node in the right subtree.** That is wrong; successor is the **smallest** node in the right subtree.
2. **Picking predecessor as the smallest node in the left subtree.** That is wrong; predecessor is the **largest** node in the left subtree.
3. **Forgetting to delete the successor/predecessor at its old slot.** Only copying the key without deleting the replacement node leaves duplicate keys and wrong `size`.
4. **Copying the key without copying the value.** A map can return data belonging to a different key.
5. **Assuming successor is always the direct left child of `z` (or direct child).** It can lie deeper, following multiple left links.
6. **Forgetting to connect the successor's right child into its old slot.** The successor has no left child, yet may have a right child.
7. **Forgetting to connect the predecessor's left child into its old slot.** The predecessor has no right child, yet may have a left child.
8. **Treating a direct successor like a deeper successor.** This can drop the replacement node's right subtree.
9. **Treating a direct predecessor like a deeper predecessor.** This can drop the replacement node's left subtree.
10. **Forgetting to update parent pointers.** The tree may look right via `left`/`right` yet fail when walking upward via `parent`.
11. **Forgetting to update `root` when deleting `root`.** The new root must be the replacement node or sole child; the new root's parent must be `None`.
12. **Decrementing `size` when the key does not exist.** Logical size no longer matches actual node count.
13. **Assuming a plain BST always has logarithmic height.** Trees can skew; deletion then takes O(n).
14. **Thinking choosing predecessor or successor self-balances the tree.** Neither balances; both only preserve the BST invariant. Dedicated algorithms like AVL or Red–Black Trees are required for balance.
15. **Ignoring node identity.** Payload copying mutates `z`'s key; `transplant` moves the replacement object's position.
16. **Comparing unordered keys directly.** A BST needs a consistent comparator; if a key type lacks a proper ordering, the algorithm is invalid.

## 14. Self-Check

**Question 1.** In a BST, what is the predecessor of key `50` if the left subtree contains `20,30,40`?

**Answer:** `40`, the largest key in the left subtree.

**Question 2.** What is the successor of `50` if the right subtree contains `55,60,70,80`?

**Answer:** `55`, the smallest key in the right subtree.

**Question 3.** Why does the successor have no left child?

**Answer:** If it had a left child, there would exist a key smaller than the successor yet still inside the right subtree, contradicting that the successor is the smallest key in the right subtree.

**Question 4.** Which child can a predecessor have?

**Answer:** It can have a left child, but cannot have a right child. Thus, when detaching the predecessor from its old slot, replace it with its left subtree if present.

**Question 5.** When the successor is the direct right child of the node to delete, how does the reattachment step differ?

**Answer:** Do not detach the successor from its old right-child slot first. It is already `z`'s right subtree; simply replace `z` with the successor and attach `z`'s old left subtree.

**Question 6.** If the successor lies deeper in the right subtree and has a right child, what must be done?

**Answer:** Replace the successor in its old slot with its own right child, then attach `z`'s old right subtree to the successor before lifting the successor into `z`'s position.

**Question 7.** Do both predecessor and successor approaches preserve inorder order?

**Answer:** Yes. Predecessor is the element immediately before `z`, and successor is the element immediately after `z`; placing either into `z`'s slot and removing its old slot preserves the ordering of all remaining keys.

**Question 8.** Why is deleting the replacement node simpler than deleting the original node?

**Answer:** Predecessor has no right child; successor has no left child. Each replacement node has at most one child, so we only need to connect its parent to its sole subtree if present.

**Question 9.** When using `transplant`, why must `new.parent` be updated?

**Answer:** So reverse links reflect the new parent accurately. Otherwise, climbing upward via parent pointers and subsequent operations can break.

**Question 10.** How long can deleting a two-child node in a skewed BST take?

**Answer:** O(h), and h can be O(n) in a skewed tree. A balanced tree has h=O(log n).

**Question 11.** How do copying key/value and moving the node differ for external references?

**Answer:** Copying payload keeps object `z` while changing its key/value contents; `transplant` detaches `z` and moves the actual predecessor/successor node into that slot. APIs exposing node references must consider identity.

**Question 12.** Does choosing successor instead of predecessor guarantee a more balanced tree after deletion?

**Answer:** No. Both only preserve the BST invariant. Balancing requires a dedicated algorithm such as AVL or Red–Black Trees.

## Takeaways

- A BST node with **two children** cannot simply be removed leaving both subtrees unattached; a replacement key preserving inorder order must be chosen.
- **Predecessor = max(left subtree)**; it has no right child and may have a left child.
- **Successor = min(right subtree)**; it has no left child and may have a right child.
- After choosing, detach the replacement node from its old slot by connecting its parent to its sole subtree (if any), then place the replacement key/node into the deleted node's slot.
- Distinguish when the replacement node is a **direct child** versus when it lies deeper; update `left`, `right`, `parent`, `root`, and `size` completely.
- Both methods run in **O(h)** time; balanced trees give O(log n), skewed BSTs can take O(n). Choose between payload copying and `transplant` based on node identity contracts and data management.
