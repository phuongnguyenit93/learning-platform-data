# Keeping Parent, Root, and Auxiliary Metadata Correct on Deletion

Deleting a key from a **Binary Search Tree (BST)** is often described via three cases: a leaf node, a node with one child, and a node with two children. However, when each node also stores a **parent pointer**, the tree maintains a **root pointer**, and each node tracks **subtree size, height, or aggregate sums**, deletion is more than erasing a node from a diagram. Every affected link and every affected piece of auxiliary metadata must be updated consistently.

For example, when deleting a two-child node, we typically replace it with its **inorder successor** (the smallest node in its right subtree). If the successor lies deep below, it must be detached from its old parent, possibly replaced by its own right child, and then moved into the deleted node's slot. A single missing assignment can leave **a node with two parents, an orphaned node, mismatched parent and child pointers, or stale metadata even when key ordering looks valid at first glance**.

This lesson belongs to the **Binary Search Trees** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds data-structure foundations through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while studying invariants, operations, and time/space complexity to choose the right structure. This lesson focuses on **safe BST deletion**, preserving parent links, root, and auxiliary metadata.

## 1. Learning Objectives

After this lesson, you can:

1. State the BST ordering invariant and the parent–child link invariants.
2. Analyze the three deletion cases: **no children, one child, two children**.
3. Use the **transplant** operation to replace a node with a subtree without missing root or parent updates.
4. Delete a two-child node using **successor** or **predecessor**, including when the replacement node lies deep inside a subtree.
5. Maintain `parent`, `root`, `subtree_size`, `height`, and other aggregates accurately.
6. Distinguish **copying key/value** from **moving the node object** and understand the impact on node identity.
7. Implement deletion in Python and verify invariants after every case.
8. Analyze cost in terms of tree height `h`, recognize skewed-tree behavior, and see extensions such as AVL/Red–Black.

## 2. Invariant of a Binary Search Tree

A BST stores keys in order. Under the **distinct-keys** convention and a consistent comparator:

- Every key in the left subtree of node `x` is smaller than `x.key`.
- Every key in the right subtree of node `x` is greater than `x.key`.
- The rule applies recursively to every node.

```text
                 8
               /   \
              3     12
             / \    / \
            1   6  10  14
               / \   \
              4   7   11

For every node x:
    all key(left subtree) < x.key
    all key(right subtree) > x.key
```

If duplicate keys are allowed, choose a consistent policy, such as:

- Equal keys always go to one side (e.g., to the right), while ensuring the rule still holds after all deletions and rotations.
- Each node stores a counter or list of values for the same key.
- A comparator defines equivalent keys and the structure stores only one representative.

This lesson uses the **each key appears at most once** convention to focus on links and metadata. With a comparator, "less than" and "equal to" must be interpreted strictly according to that comparator's ordering relation.

### Parent–Child Link Invariants

If each node stores `left`, `right`, and `parent`, we must maintain:

1. If `x.left = y`, then `y.parent = x`.
2. If `x.right = y`, then `y.parent = x`.
3. If `x.parent = p`, then `x` must be **exactly one of the two children** of `p`.
4. The root node has `parent = None`.
5. There are no cycles, and every node in the tree is reachable from `root`.
6. Every node (except `root`) has exactly one parent.

Updating one direction while forgetting the other is a very common bug. For example, setting `parent.left = child` without setting `child.parent = parent` causes downward traversal to see the child while upward traversal sees the old parent or `None`.

## 3. Node Structure and Auxiliary Metadata

A BST node can store:

```text
Node:
    key
    value
    left
    right
    parent
    subtree_size
    height
    aggregate (e.g., sum)

BST:
    root
    size
```

Fields other than pointer links are **metadata (auxiliary information)**:

| Field | Meaning | Formula/condition |
|---|---|---|
| BST `size` | Number of nodes in the entire tree | Equals the number of nodes reachable from `root` |
| `subtree_size(x)` | Number of nodes in subtree rooted at `x` | `1 + size(left) + size(right)` |
| `height(x)` | Height of subtree rooted at `x` | `1 + max(height(left), height(right))` if leaf height is 1 |
| `sum(x)` | Sum of keys/values in subtree | `value(x) + sum(left) + sum(right)` |
| `balance_factor(x)` | Height difference between branches | `height(left) - height(right)` |
| `min_node`, `max_node` | Pointers to tree extrema | Must point to existing nodes that are the true extrema |

In this lesson, an empty tree has height `0` and a leaf has height `1`. Some texts use leaf height `0`; both conventions are valid if applied consistently.

**Metadata is part of the invariant.** A tree may still satisfy BST key order while having wrong `subtree_size`, causing order-statistic (`k`-th element) queries to return wrong results. Likewise, wrong `height` can cause balancing algorithms to make wrong decisions.

## 4. Why Do We Need the `transplant` Operation?

**Transplant** replaces node `u` in its current slot with the subtree rooted at `v`:

- If `u` is `root`, update `tree.root = v`.
- If `u` is the left child of its parent, set `parent.left = v`.
- If `u` is the right child of its parent, set `parent.right = v`.
- If `v` is non-empty, set `v.parent` to the new parent.

Pseudocode:

```text
transplant(u, v):
    if u.parent == null:
        root = v
    else if u == u.parent.left:
        u.parent.left = v
    else:
        u.parent.right = v

    if v != null:
        v.parent = u.parent
```

`transplant` handles only **structural links**. It does not automatically update `subtree_size`, `height`, `sum`, total tree size, or other indices. Separating these two responsibilities makes deletion easier to verify:

1. Rearrange links so we have a valid BST.
2. Recompute metadata on affected nodes.

A common mistake is writing `parent.left = v` without checking whether `u` is the root itself. Then `tree.root` still points to the removed node.

## 5. Case 1: Deleting a Leaf Node

A leaf node has no children. We simply replace the link from its parent to that node with `None`.

Example deleting `1`:

```text
Before:                After:
        8                      8
       / \                    / \
      3  12                  3  12
     / \                    / \
    1   6                  ·   6
```

Steps:

1. Record `parent = node.parent`.
2. If `node` is `parent`'s left child, set `parent.left = None`; if right child, set `parent.right = None`.
3. Set `node.parent = None` to detach the node object from the tree before returning/destroying it.
4. Update metadata along the path from `parent` up to `root`.
5. Decrement `tree.size` exactly once.

If the deleted node was the sole root of the tree, simply set `root = None` and `size = 0`.

### Case: Leaf Node Is the Root

```text
Before:      After:
   8           ·
```

There is no parent to update. Thus, the algorithm must handle `root` as an explicit case and never assume `node.parent` always exists.

## 6. Case 2: Deleting a Node with Exactly One Child

If node `z` has only one child `c`, we can **move `c` up into `z`'s position**:

```text
Before:                After:
       8                       8
      / \                     / \
     3  12                   6  12
      \
       6
      /
     4
```

Execute `transplant(z, c)`. Result:

- `z`'s old parent (or `root`) points to `c`.
- `c.parent` points to `z`'s old parent.
- `c`'s child links stay intact.
- `z` is detached from the tree.

If `z` is `root` and `c` is its sole child, `root` must become `c`, with `c.parent = None`.

### No Need to Relink `c`'s Children

We do not modify `c.left` or `c.right`: the entire subtree rooted at `c` moves intact into `z`'s position. Therefore, internal metadata within subtree `c` does not change; metadata at ancestors above may need recomputation.

## 7. Case 3: Deleting a Node with Two Children

This case requires the greatest care. For a node `z` with both `left` and `right`, we cannot remove `z` and arbitrarily attach both subtrees to a new node while keeping BST order.

Two standard choices:

- **Successor (inorder successor):** the smallest node in `z`'s right subtree.
- **Predecessor (inorder predecessor):** the largest node in `z`'s left subtree.

This lesson uses **successor** for presentation. Let `y = minimum(z.right)`. Since `y` is the smallest in the right subtree:

- `y.left` is always empty.
- `y` either has no right child or has one right child.
- Every key in `z`'s left subtree is smaller than `y`.
- Every key in `z`'s right subtree other than `y` is greater than `y`.

Hence, moving `y` into `z`'s position preserves BST order, provided links are transferred properly.

## 8. Successor Is the Direct Right Child of the Deleted Node

Example:

```text
Before:
          8
         / \
        3   12  ◀── successor
       / \    \
      1   6    14

Delete 8:

          12
         /  \
        3    14
       / \
      1   6
```

Here `y = z.right` (the successor is the direct right child). We:

1. Replace `z` with `y` via `transplant(z, y)`.
2. Attach `z`'s old left subtree to `y.left`.
3. Update `y.left.parent = y`.
4. Keep `y.right` unchanged since it is already `y`'s right subtree.
5. Update metadata from `y` upward to `root`.
6. Detach `z` from the tree and decrement `size` once.

Do not run `transplant(y, y.right)` in this case and treat it like a deep successor, because `y.parent == z` and that operation is unnecessary; doing it in the wrong order can drop the right link.

## 9. Successor Lies Deep Inside the Right Subtree

Example:

```text
Before:
             8 (z)
            / \
           3   14
              /
             10
            /  \
           9    11 (y = successor)
                  \
                   13

Delete 8:

             9 (y)
            / \
           3   14
              /
             10
                \
                 11
                   \
                    13
```

In this example, successor `y=9` lies deep in the right subtree. It may have a **right child** (if the successor had a left child, it wouldn't be the smallest node). When detaching `y`, we must move `y`'s right child into `y`'s old slot; only then do we move `y` into `z`'s slot.

Correct steps:

1. `y = minimum(z.right)`.
2. Save `old_y_parent = y.parent`.
3. Since `y.parent != z`, call `transplant(y, y.right)`. If `y.right` exists, that child receives `y`'s old parent.
4. Set `y.right = z.right`, then set `y.right.parent = y`.
5. Call `transplant(z, y)` to move `y` into `z`'s old position.
6. Set `y.left = z.left`, then `y.left.parent = y`.
7. Update metadata along the exact affected paths.

**Order matters:** detach `y` from its old position before attaching `z`'s right subtree to `y`. Setting `y.right = z.right` while `y` is still inside that subtree can create a cycle.

## 10. `transplant` and Finding Successor

Python example with distinct keys:

```python
class Node:
    def __init__(self, key):
        self.key = key
        self.left = None
        self.right = None
        self.parent = None
        self.subtree_size = 1
        self.height = 1


class BST:
    def __init__(self):
        self.root = None
        self.size = 0

    def minimum(self, node):
        while node.left is not None:
            node = node.left
        return node

    def transplant(self, old, new):
        parent = old.parent
        if parent is None:
            self.root = new
        elif old is parent.left:
            parent.left = new
        else:
            parent.right = new

        if new is not None:
            new.parent = parent
```

`transplant` does not set `old.parent = None`, because some algorithms need the old parent to update metadata or return the node. When deletion finishes, we explicitly **detach the removed node** so no links point back into the live tree.

## 11. Updating Metadata: Formulas and Propagation Path

For each node `x`, suppose we store `subtree_size` and `height`. Using the convention empty tree height `0`, leaf height `1`:

\[
\mathrm{subtree\_size}(x)=1+
\mathrm{subtree\_size}(x.left)+
\mathrm{subtree\_size}(x.right)
\]

\[
\mathrm{height}(x)=1+
\max(\mathrm{height}(x.left),\mathrm{height}(x.right)).
\]

Code to recompute a single node:

```python
def node_size(node):
    return 0 if node is None else node.subtree_size


def node_height(node):
    return 0 if node is None else node.height


def recompute(node):
    node.subtree_size = (
        1 + node_size(node.left) + node_size(node.right)
    )
    node.height = (
        1 + max(node_height(node.left), node_height(node.right))
    )


def recompute_upwards(node):
    while node is not None:
        recompute(node)
        node = node.parent
```

After a structural change, a node's metadata depends only on itself and its subtrees. Therefore we update **bottom-up**. Updating a parent before its child uses stale child metadata and can produce wrong results.

### Which Metadata Needs Fixing?

| Metadata | Impact on deletion |
|---|---|
| `BST.size` | Decrement by 1 when a key is successfully deleted |
| `subtree_size` | Nodes along the path from the modified position up to `root` |
| `height` | Ancestors may change height; propagate until stable or reaching top |
| Subtree `sum`, `min`, `max` | Ancestors of the changed position may need recomputing |
| `balance_factor` | May change at ancestors; AVL needs checks and rotations |
| `min_node`, `max_node` pointers | Must be recomputed if an extreme node is deleted |
| `rank/select` indices | Depend on `subtree_size`; stale metadata breaks queries |

**Not every node in the tree needs updating.** When deleting a leaf or one-child node, subtrees do not change internally; when deleting a two-child node via successor, at most two key ancestor paths matter for recomputation.

## 12. Updating Metadata When Deleting a Leaf or One-Child Node

For a node `z` with at most one child:

1. Save `old_parent = z.parent`.
2. Choose `replacement = z.left` if present, otherwise `z.right`.
3. `transplant(z, replacement)`.
4. If `old_parent` is non-empty, run `recompute_upwards(old_parent)`.
5. If `z` was root, `replacement` keeps its internal metadata; there are no ancestors to update.
6. Decrement `BST.size` once.

If the root is replaced by a subtree, `replacement.parent` has already been set to `None` by `transplant`. Do not manually reassign root while forgetting the old parent.

## 13. Updating Metadata When the Successor Lies Deep

This is the easiest part to overlook. When `y` is pulled out of its old slot:

- The subtree at `old_y_parent` loses node `y` (and receives `y.right` if present).
- After `y` moves into `z`'s position, it receives new left and right subtrees.

The path upward from `old_y_parent` passes through ancestors in the old right subtree and eventually reaches `y` (once `y` has become the parent of that right subtree's root). If we update metadata **after all links have been transferred**, a single pass of `recompute_upwards(old_y_parent)` walks bottom-up, recomputing intermediate nodes, then `y`, and then `y`'s ancestors.

If the successor was the direct right child of `z`, there is no old path below to start from; simply start updating from `y`.

This is why `old_y_parent` must be saved before `transplant`. Reading `y.parent` after moving `y` into `z`'s slot loses the starting point of the old metadata path.

## 14. Complete Python Implementation: BST with `parent`, `size`, and `height`

The following code implements unique keys ordered as integers, `parent`/`left`/`right` links, `BST.size`, `subtree_size`, and `height`. Two-child deletion works by **moving the successor node**, without overwriting keys.

```python
class Node:
    def __init__(self, key):
        self.key = key
        self.left = None
        self.right = None
        self.parent = None
        self.subtree_size = 1
        self.height = 1


class BST:
    def __init__(self):
        self.root = None
        self.size = 0

    @staticmethod
    def _size(node):
        return 0 if node is None else node.subtree_size

    @staticmethod
    def _height(node):
        return 0 if node is None else node.height

    def _recompute(self, node):
        node.subtree_size = (
            1 + self._size(node.left) + self._size(node.right)
        )
        node.height = (
            1 + max(self._height(node.left), self._height(node.right))
        )

    def _recompute_upwards(self, node):
        while node is not None:
            self._recompute(node)
            node = node.parent

    def find(self, key):
        node = self.root
        while node is not None:
            if key == node.key:
                return node
            if key < node.key:
                node = node.left
            else:
                node = node.right
        return None

    def insert(self, key):
        if self.root is None:
            self.root = Node(key)
            self.size = 1
            return self.root

        parent = None
        current = self.root
        while current is not None:
            parent = current
            if key == current.key:
                raise ValueError("Key already exists")
            if key < current.key:
                current = current.left
            else:
                current = current.right

        node = Node(key)
        node.parent = parent
        if key < parent.key:
            parent.left = node
        else:
            parent.right = node

        self.size += 1
        self._recompute_upwards(parent)
        return node

    def minimum(self, node):
        while node.left is not None:
            node = node.left
        return node

    def _transplant(self, old, new):
        parent = old.parent
        if parent is None:
            self.root = new
        elif old is parent.left:
            parent.left = new
        else:
            parent.right = new

        if new is not None:
            new.parent = parent

    def delete(self, key):
        z = self.find(key)
        if z is None:
            return False

        if z.left is None:
            old_parent = z.parent
            self._transplant(z, z.right)
            repair_start = old_parent

        elif z.right is None:
            old_parent = z.parent
            self._transplant(z, z.left)
            repair_start = old_parent

        else:
            y = self.minimum(z.right)

            if y.parent is not z:
                old_y_parent = y.parent
                self._transplant(y, y.right)

                y.right = z.right
                y.right.parent = y

                self._transplant(z, y)
                y.left = z.left
                y.left.parent = y

                # After relinking, the path upward from old_y_parent
                # eventually reaches y and then z's ancestors.
                repair_start = old_y_parent
            else:
                # y is z.right; y.right stays intact.
                self._transplant(z, y)
                y.left = z.left
                y.left.parent = y
                repair_start = y

        # Detach the removed node z from the tree.
        z.parent = None
        z.left = None
        z.right = None
        z.subtree_size = 1
        z.height = 1

        self.size -= 1
        self._recompute_upwards(repair_start)
        return True


tree = BST()
for key in [8, 3, 12, 1, 6, 10, 14, 4, 7, 11]:
    tree.insert(key)

assert tree.size == 10
assert tree.delete(8) is True
assert tree.root.key == 10
assert tree.root.parent is None
assert tree.find(7) is not None
assert tree.find(8) is None
```

### Why Does `repair_start` Differ?

| Case | Starting point for updates |
|---|---|
| Leaf deletion | Old parent of deleted node |
| One-child deletion | Old parent of deleted node |
| Two children, direct right-child successor | Successor `y` |
| Two children, deep successor | Successor's old parent `old_y_parent` |

In the deep-successor case, once all links are transferred, the `parent` path from `old_y_parent` climbs through the remaining right subtree and reaches `y`. Hence a single upward pass updates the entire affected region bottom-up in the right order.

**Note:** this code is a basic BST, **not self-balancing**. `height` is maintained to illustrate metadata; it does not enforce AVL height-difference bounds.

## 15. Delete by Copying Successor Key vs. Moving the Node?

There are two common implementations when `z` has two children:

### Approach A — Copy Successor Key/Value into `z`

1. Find successor `y`.
2. Copy `y.key` and `y.value` into `z`.
3. Delete node `y` at its old position (it has at most one right child).

Pros: keeps node object `z` in its old slot, linking code can be shorter.

Cons:

- Node `z`'s identity no longer represents the old key.
- External holders of references to `z` see `z.key` change unexpectedly.
- If a node holds key-bound resources (file handles, object IDs, payloads), copying may violate semantics.
- Metadata must be recomputed along the successor-deletion path and at `z`.

### Approach B — Move the Successor Node Itself into `z`'s Slot

This is what the code in Section 14 does. `y` stays the node object holding the successor key; it is wired into the new position. Node `z` is detached from the tree.

Pros:

- Surviving nodes keep the identity bound to their keys.
- Avoids copying payloads or resources of the successor.
- Useful when APIs return node handles/iterators and identity is part of the contract.

Cons:

- Requires extra care with `parent`, `left`, `right`.
- Must handle direct successor and deep successor separately.

Neither approach is universally right for every API. If nodes are internal details with no external references, copying payload can be simple. If node identity matters, **moving the physical node** is usually cleaner.

## 16. Checking Invariants After Deletion

Do not check only `find(key)` for a few values. A good validation suite verifies:

1. `root is None` or `root.parent is None`.
2. Every left child has `child.parent is node`.
3. Every right child has `child.parent is node`.
4. No node is visited twice from `root` (detects cycles or shared children).
5. Keys in left/right branches satisfy BST bounds from all ancestors, not just the direct parent.
6. `subtree_size` and `height` match values recomputed bottom-up.
7. Counted nodes equal `BST.size`.

Example validation using key bounds:

```python
def validate_bst(tree):
    if tree.root is None:
        assert tree.size == 0
        return
    assert tree.root.parent is None

    seen = set()

    def walk(node, lower, upper, expected_parent):
        if node is None:
            return 0, 0

        if node in seen:
            raise AssertionError("Cycle or shared node")
        seen.add(node)

        if node.parent is not expected_parent:
            raise AssertionError("Wrong parent pointer")
        if lower is not None and not (lower < node.key):
            raise AssertionError("BST lower bound violated")
        if upper is not None and not (node.key < upper):
            raise AssertionError("BST upper bound violated")

        left_size, left_height = walk(
            node.left, lower, node.key, node
        )
        right_size, right_height = walk(
            node.right, node.key, upper, node
        )

        expected_size = 1 + left_size + right_size
        expected_height = 1 + max(left_height, right_height)

        if node.subtree_size != expected_size:
            raise AssertionError("Wrong subtree_size")
        if node.height != expected_height:
            raise AssertionError("Wrong height")

        return expected_size, expected_height

    total, _ = walk(tree.root, None, None, None)
    assert total == tree.size


validate_bst(tree)
```

This validator assumes **distinct keys and standard numeric ordering**. For custom comparators, pass the comparator or bounds matching that comparator's rules; do not rely unconditionally on Python's `<` operator.

**Validation cost:** `O(n)` time and `O(n)` auxiliary space for a tree of `n` nodes. Used for testing/debugging, not counted in normal deletion complexity.

## 17. Mandatory Deletion Test Cases

| Test case | Before structure | What to assert |
|---|---|---|
| Delete sole root | Single node | `root=None`, `size=0` |
| Delete left leaf | Leaf is left child | Parent's left link becomes `None` |
| Delete right leaf | Leaf is right child | Parent's right link becomes `None` |
| Delete root with only left child | Root has only `left` | Left child becomes root, `parent=None` |
| Delete root with only right child | Root has only `right` | Right child becomes root, `parent=None` |
| Delete interior one-child node | Has parent and one branch | Parent links properly to child, child's parent matches |
| Two children, direct successor | `y=z.right` | Does not lose `y.right` |
| Two children, deep successor without right child | `y` has deeper parent | Old parent links properly to `None` |
| Two children, deep successor with right child | `y.right` exists | `y`'s right child replaces `y` at old slot |
| Delete min/max node | Has min/max metadata | Extremum pointers updated |
| Delete non-existent key | Node not found | Tree and `size` unchanged |
| Delete all keys sequentially | Tree shrinks to empty | All links and metadata stay valid at every step |

One critical test is deleting a two-child root whose successor lies deep and has a right child. This simultaneously exercises `transplant(y, y.right)`, lifting `y` to root, and updating metadata along both paths.

## 18. Unbalanced Trees: Complexity of Deletion

Let `h` be BST height:

- Find node to delete: `O(h)`.
- Find successor by walking left from right subtree: `O(h)`.
- Replace links via transplant: `O(1)` link updates.
- Update metadata along ancestor paths: `O(h)` if each node recomputes in `O(1)`.

Thus, deletion in a basic BST has:

\[
\boxed{T_{\mathrm{delete}}=O(h).}
\]

However, a basic BST **does not guarantee balance**:

| Shape | Height | Delete/search/insert |
|---|---:|---:|
| Reasonably balanced tree | `O(log n)` | `O(log n)` |
| Skewed chain tree | `O(n)` | `O(n)` |

If worst-case `O(log n)` guarantees are needed, AVL or Red–Black trees can be used. Deletion then also updates **balance factors/colors and performs rotations**; you cannot apply basic BST steps while ignoring balance rules.

## 19. Metadata in AVL and Red–Black Trees

### AVL Tree

AVL stores height or balance factor and requires:

\[
|\mathrm{height}(left)-\mathrm{height}(right)|\le1
\]

at every node. After deletion:

1. Update height upward from the affected region.
2. Compute balance factor.
3. If imbalanced, perform one of the LL, LR, RR, or RL rotations.
4. After each rotation, update **rotated nodes' metadata bottom-up**.
5. Continue checking ancestors because deletion can reduce a branch's height across multiple levels.

AVL deletion may require multiple rotations along the ancestor path, yet keeps height `O(log n)`.

### Red–Black Tree

A Red–Black tree stores red/black colors and maintains rules on root-to-leaf paths. Deleting a node can break color/black-height balance, requiring **fix-up** via recoloring and rotations. In addition to `parent`, `left`, `right`, the process must update **`root`, colors, and affected links**.

Common theme: deletion in a balanced tree is a **sequence of local transformations with tree-wide postconditions**. Metadata and links must be updated in every rotation, not just in the initial transplant step.

## 20. Common Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Replacing root without updating `tree.root` | Tree still starts at the removed node | Handle root inside `transplant` |
| Attaching new child without setting `child.parent` | Downward and upward traversals disagree | Update both directions |
| Deleting one-child node by setting parent link to `None` | Drops an entire subtree | Use `transplant(z, child)` |
| Deep successor: moving `y` up before detaching from old slot | Can create a cycle | Detach `y` and splice `y.right` first |
| Forgetting to move `y.right` on deep successor | Loses successor's right subtree | `transplant(y, y.right)` |
| Forgetting to attach `z.left` to successor | Loses left subtree | Set `y.left=z.left`, update parent |
| Treating direct successor like deep successor | Can corrupt right link | Branch on `y.parent is z` |
| Forgetting to decrement `BST.size` or decrementing twice | Tree size becomes wrong | Decrement once on successful deletion |
| Updating metadata only at deleted node | Ancestors retain stale size/height | Update bottom-up along affected paths |
| Updating parent before child | Uses stale child metadata | Recompute in bottom-up order |
| Copying key without value | Keys and payloads mismatch | Copy both or move node |
| Moving node while keeping stale parent reference | Corrupt parent pointer | Update parent on every changed link |
| Checking BST only against direct parent | Misses distant ancestor violations | Pass lower/upper bounds downward |
| Assuming BST is always `O(log n)` | Tree can skew to `O(n)` | Choose a self-balancing structure when worst-case bounds are needed |

## 21. Practice Exercises

**Exercise 1 — Leaf Deletion.** A BST has root `8`, left child `3`, right child `12`. Delete node `3` if it has no children. Which fields need updating?

**Hint:** `8.left=None`, `3.parent=None` if detaching node, decrement `BST.size` by one; update metadata of `8` and its ancestors.

**Exercise 2 — One-Child Deletion.** Node `3` has right child `6` and no left child. When deleting `3`, who becomes `6`'s parent and which link changes?

**Hint:** `6` replaces `3` in its old slot; `6.parent` becomes `3`'s old parent. If `3` was root, `6` becomes root with parent `None`.

**Exercise 3 — Direct Successor.** Delete `8` in a tree where `8.right=12` and `12.left=None`. Why can `12` replace `8` without first detaching `12` from the right subtree?

**Hint:** `12` is the root of the right subtree itself. Simply transplant `8` with `12`, then attach `8`'s old left subtree to `12.left`; `12.right` stays intact.

**Exercise 4 — Deep Successor.** `z.right` is `14`, `14.left=10`, `10.left=9`, `9.right=11`. When deleting `z`, who is the successor? Which node replaces the successor in its old slot?

**Hint:** Successor is `9`. Since `9` has right child `11`, `11` replaces `9` in its old slot before `9` is moved into `z`'s position.

**Exercise 5 — Parent Pointer.** After `transplant(z, c)`, if you forget `c.parent = z.parent`, give one operation that can break.

**Hint:** Climbing from `c` to ancestors via `parent`, parent-based successor/predecessor lookup, or updating metadata along the ancestor path can go wrong.

**Exercise 6 — `subtree_size`.** A subtree rooted at `y` has `subtree_size=4` and is lifted to replace `z`. Why shouldn't you set `y.subtree_size=1`?

**Hint:** `y` keeps its existing subtrees and receives new left/right subtrees; it must be recomputed from its actual children, not reset to one.

**Exercise 7 — Two Update Paths.** When the successor lies deep, why must `old_y_parent` be saved before `transplant`?

**Hint:** It is the starting point for updating metadata of the branch that lost the successor; after moving `y`, `y.parent` has changed and no longer points to the old path.

**Exercise 8 — Node Identity.** If two-child deletion copies the successor's key into `z`, what happens to an external variable holding a reference to `z`?

**Hint:** The reference still points to the same object `z`, yet `z.key` changes. If node identity is bound to a business key, this can break the API contract.

**Exercise 9 — Height Metadata.** A node has two children with heights `4` and `2`. Under the leaf-height-`1` convention, what is the node's height? If the taller branch shrinks or disappears, how can height change?

**Hint:** Current height is `1+max(4,2)=5`; after the taller branch shrinks or disappears, it must be recomputed from the children.

**Exercise 10 — BST Bounds.** Why is checking `node.left.key < node.key` and `node.right.key > node.key` at each node insufficient to validate the whole BST?

**Hint:** A deep node may satisfy its direct parent yet violate a distant ancestor's bound. Pass `(lower, upper)` intervals downward.

**Exercise 11 — Complexity.** A BST has `n=10000` nodes yet is skewed into a chain. What time complexity order can deleting a key near the end of the tree take?

**Hint:** `h=Θ(n)`, so finding and updating metadata can take `Θ(n)`, not `O(log n)`.

**Exercise 12 — AVL Tree.** After deleting a leaf node in an AVL tree, why might you need to continue updating and rotating at multiple ancestors?

**Hint:** A branch's height can decrease, changing ancestors' balance factors; rebalancing may need to propagate up to the root in some cases.

## 22. Pre-Completion Checklist for Deletion

After implementing BST deletion, verify:

1. **Right node found:** comparator/equality and duplicate-key policy are consistent.
2. **Case classified accurately:** leaf, one child, or two children.
3. **Root:** if the deleted node was `root`, was `tree.root` replaced properly?
4. **Parent:** does `replacement.parent` point to its new parent?
5. **Child:** does the old parent point to `replacement` on the right left/right side?
6. **Successor/predecessor:** in the two-child case, was the replacement node detached cleanly from its old slot?
7. **Successor's subtree:** was a deep successor's right child spliced into its old position?
8. **Leftover links:** does the deleted node still have `parent`/`left`/`right` pointing into the live tree, and does the API intend detach or destroy?
9. **Size:** was `BST.size` decremented once; was `subtree_size` recomputed for ancestors?
10. **Height/aggregates:** were `height`, `sum`, balance factor, or other metadata fixed?
11. **Identity:** does the API require preserving node objects or allow payload copying?
12. **Tree-wide invariants:** no cycles, shared nodes, out-of-order keys, or mismatched parent pointers?
13. **Edge-case tests:** sole root, one-child root, direct successor, deep successor with right child, absent key?

## 23. Summary

**Deletion in a BST is a structural transformation involving multiple coupled invariants.** The leaf case simply clears a link; the one-child case replaces the node with its sole subtree; the two-child case uses successor or predecessor, yet must detach the replacement node from its old slot before attaching it into the new slot. The `transplant` operation centralizes updates to **`root`, the parent's child link, and the replacement's `parent`** in one easily verifiable place.

When nodes store `subtree_size`, `height`, or other aggregates, **recompute bottom-up along affected paths**. In particular, a deep successor creates a metadata repair starting point at the **successor's old parent**, whereas a direct successor typically starts at the successor itself. Checking key order alone is not enough to prove the structure remains valid.

For a basic BST, deletion and metadata updates typically take `O(h)`, where skewed trees can cause `h=Θ(n)`. With AVL or Red–Black trees, color/balance invariants must also be maintained via rotations and fix-ups. A reliable deletion operation must therefore pin down **structure, node ownership, identity, metadata, and postconditions** before making claims about complexity.
