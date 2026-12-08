# Splay Trees and Moving the Recently Accessed Node to the Root

> **Chapter:** Balanced Search Trees
> **Module:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

A *splay tree* is a self-adjusting binary search tree. Whenever a node is accessed, the tree performs a sequence of rotations to bring that node to the root. As a result, a recently used item sits in a convenient position for the next access. Frequently accessed items tend to stay closer to the root, exploiting workload locality.

Unlike an AVL tree or a red-black tree, a splay tree stores no height or balance factor to enforce a strict height bound after every single operation. A single individual search can still cost `O(n)`. A splay tree's guarantee is **amortized**: provided tree size does not exceed n, the amortized cost per operation is `O(log n)`. Over m operations with the initial tree already accounted for in the analysis, total cost is `O(m log n)`; starting from an arbitrary tree of n nodes adds an initial potential term of at most `O(n log n)`.

This lesson explains the binary search tree invariant, the three splaying steps `zig`, `zig-zig`, and `zig-zag`, how search/insert/delete work, amortized analysis, and a Python implementation with parent pointers. The focus is understanding why moving the accessed node to the root improves operation sequences without keeping the tree perfectly balanced at all times.

Module description: Build data-structure foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs. Study invariants, operations, and time/space complexity to choose the right structure for each problem. Splay trees serve as a concrete case showing how the BST invariant is preserved under rotations and how operation cost shifts with access history.

## 1. What Is a Splay Tree?

A splay tree is a *binary search tree* (BST) in which accessing a node normally concludes by splaying that node to the root. Splaying is a sequence of local rotations around the node, its parent, and its grandparent.

For distinct keys, a BST maintains the invariant:

- Every key in the left subtree of node `x` is smaller than `x.key`.
- Every key in the right subtree of node `x` is larger than `x.key`.
- Both left and right subtrees also satisfy the BST invariant.

A splay tree preserves this invariant after every rotation. The structure may become skewed after a sequence of updates or accesses, yet subsequent accesses reshape the relevant path.

### 1.1. Self-Adjusting Idea

Suppose a tree holds many keys. If a program repeatedly accesses key `k`, leaving `k` deep down forces every search to traverse many edges. Splaying moves `k` to the root upon access. The next search for `k` needs only one comparison at the root.

If the workload shifts to a different group of keys, subsequent splays reorganize the tree around the new group. The structure adapts to access history without knowing per-key frequencies in advance.

### 1.2. Is a Splay Tree Always Balanced?

No. A splay tree can be a straight path of n nodes. At that point, a specific operation may traverse n nodes and take `O(n)` time.

Its strength lies in the total cost of a sequence of operations. Rotations that spend time during one operation can make future operations cheaper. Amortized analysis accounts for both that cost and that potential benefit.

## 2. Basic Rotations

Splaying is built from two BST rotations: right rotation and left rotation. Each rotation updates parent–child links across three regions while preserving the inorder sequence.

### 2.1. Right Rotation

If `x` has a left child `y`, right-rotating around `x` brings `y` up to `x`'s position; `x` becomes `y`'s right child. The previous right subtree of `y` moves to become `x`'s left subtree.

```text
        x                    y
       / \                  / \
      y   C      -->       A   x
     / \                      / \
    A   B                    B   C
```

Inorder sequence before and after is `A, y, B, x, C`. Thus the BST invariant is preserved.

### 2.2. Left Rotation

Left rotation is symmetric: if `x` has a right child `y`, bring `y` up to `x`'s position; `x` becomes `y`'s left child, and `y`'s old left subtree moves to become `x`'s right subtree.

```text
      x                         y
     / \                       / \
    A   y        -->          x   C
       / \                   / \
      B   C                 A   B
```

In an implementation with parent pointers, each rotation must consistently update:

1. The link between the rotated node and the relocated subtree.
2. The `parent` pointer of the relocated subtree.
3. The link from the old parent to the new subtree head.
4. The `parent` pointers of the two nodes participating in the rotation.
5. `root` if the rotated node was previously the root.

A single parent-pointer update bug can cause upward parent walks to mismatch child links, corrupting subsequent splays.

## 3. Three Splaying Cases

Let `x` be the node being moved to the root, `p` be `x`'s parent, and `g` be `x`'s grandparent. Each loop iteration handles one of three cases.

### 3.1. Zig: Parent of x Is the Root

If `p` has no parent, only a single rotation around `p` is needed:

- If `x` is the left child of `p`, right-rotate `p`.
- If `x` is the right child of `p`, left-rotate `p`.

```text
       p                  x
      / \                / \
     x   C     -->      A   p
    / \                    / \
   A   B                  B   C
```

After one rotation, `x` becomes the root of the tree.

### 3.2. Zig-zig: x and p Are on the Same Side

Both `x` and `p` lie on the same side relative to `g`.

**Left-left:** `x` is the left child of `p`, and `p` is the left child of `g`. Right-rotate around `g`, then right-rotate around `p`.

```text
          g                    p                    x
         / \                  / \                  / \
        p   D      -->       x   g      -->       A   p
       / \                  / \ / \                  / \
      x   C                A  B C  D                B   g
     / \                                              / \
    A   B                                            C   D
```

**Right-right:** the symmetric case. `x` is the right child of `p`, and `p` is the right child of `g`; left-rotate around `g`, then left-rotate around `p`.

Two same-direction rotations move `x` up two levels. Rotation order matters: rotate the grandparent first, then the parent.

### 3.3. Zig-zag: x and p Are on Opposite Sides

The two nodes lie on opposite sides relative to `g`.

**Left-right:** `p` is the left child of `g`, while `x` is the right child of `p`. Left-rotate around `p`, then right-rotate around `g`.

```text
          g                    g                    x
         / \                  / \                  / \
        p   D      -->       x   D      -->       p   g
       / \                  / \                  / \ / \
      A   x                p   C                A  B C  D
         / \              / \
        B   C            A   B
```

**Right-left:** the symmetric case. Right-rotate around `p`, then left-rotate around `g`.

Zig-zag lifts `x` two levels using two opposite-direction rotations. After the first step, `x` sits in the middle position; the second step lifts it above both `p` and `g`.

### 3.4. Summary Table

| Case | Relationship | Rotation sequence |
|---|---|---|
| Left zig | p is root, x is left child | Right-rotate p |
| Right zig | p is root, x is right child | Left-rotate p |
| Left-left zig-zig | x left of p, p left of g | Right-rotate g, then right-rotate p |
| Right-right zig-zig | x right of p, p right of g | Left-rotate g, then left-rotate p |
| Left-right zig-zag | x right of p, p left of g | Left-rotate p, then right-rotate g |
| Right-left zig-zag | x left of p, p right of g | Right-rotate p, then left-rotate g |

Repeat until `x.parent` is `None`. At that point `x` is the root.

## 4. Splaying After a Search Operation

Searching in a splay tree follows standard BST rules. The difference is that after finding the key, the found node is splayed to the root.

### 4.1. Key Found

Suppose the tree has the shape:

```text
        40
       /
      20
        \
         30
```

Searching for key 30 goes left from 40 to 20, then right to 30. Node 30 is the right child of 20, and 20 is the left child of 40: this is a left-right zig-zag. Left-rotate around 20 then right-rotate around 40:

```text
        30
       /  \
      20   40
```

The next search for 30 only checks the root.

### 4.2. Key Not Found

When a search misses, there is no target node to splay. A common convention is splaying the last accessed node—the node where the search path terminated due to a missing left or right branch.

For instance, searching for key 27 in a tree containing 20, 30, 40 may end at node 30 because 30's left branch is empty. Splay 30 to the root. This brings the tree region around the failed lookup close to the root for similar subsequent queries.

If the tree is empty, search reports not found and there is no node to splay.

### 4.3. Does Searching Modify the Tree?

Yes. A `get` or `contains` operation in a splay tree can change the tree's shape even when the set of key–value pairs does not change. This is a key distinction from pure-lookup BSTs or read-only structures.

If multiple threads access the tree concurrently, splay operations must be synchronized because they mutate node links. A splay tree is not inherently thread-safe just because the requested operation is a lookup.

## 5. Inserting Keys

To insert a new key:

1. Find the insertion slot according to BST rules.
2. If the key already exists, update its value per the map's policy and splay that node.
3. If the key does not exist, create a node at the appropriate leaf slot.
4. Splay the newly inserted node to the root.

After the operation, the BST invariant still holds. The new node sits at the root, so the next access to that key takes constant time to find, barring intervening updates that reshape the tree.

### 5.1. Why Splay the New Node?

If you insert a key and leave it at a leaf, the tree fails to adapt immediately to the newly added key that may soon be used again. Splaying brings it to the root, unifying insertion handling with successful lookups.

### 5.2. Duplicate Keys

Choose a clear data contract. A map typically keeps one value per key: inserting an existing key again updates the value and splays the old node. If multiple entries with the same key must be stored, define how duplicates are grouped inside a node or use a secondary key; never accidentally create two separate nodes with the same key, which makes the BST invariant ambiguous.

## 6. Deleting Keys

Deletion in a splay tree typically has two phases:

1. Search for the key and splay that node to the root.
2. Join the root's left and right subtrees into a single BST.

After splaying, the root holds the key to delete. Let `L` be the left subtree and `R` be the right subtree. Every key in L is less than the root; every key in R is greater than the root.

If L is empty, the new root is R. If L is non-empty:

- Temporarily set the root to L.
- Find the largest node in L.
- Splay that largest node to the root of L.
- Because it is L's maximum element, the new root has no right child.
- Attach R as the right child of the new root.

```text
Before deletion:            After joining:

       x                         max(L)
      / \                        /    \
     L   R                      L'     R

L' is tree L after splaying max(L).
```

Every key in L' remains smaller than every key in R, so the new link preserves the BST invariant.

If the key is not found, splay the last accessed node and report deletion failure. Splaying on a miss can still help repeated queries around that region.

## 7. Reference Python Implementation

The following example implements a splay tree map for integer keys. Each node stores `parent`, `left`, `right`, `key`, and `value`. Rotations update both parent–child links and `root`. The `get`, `set`, `delete`, and `items` APIs demonstrate the core operations.

The implementation uses parent pointers to present the three splaying cases clearly. The example uses Python 3.10+ union types and `dataclass(slots=True)`. For pedagogical clarity, the code prioritizes readability; production libraries may use top-down splaying or different node-management optimizations.

```python
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterator


@dataclass(slots=True)
class SplayNode:
    key: int
    value: Any
    left: SplayNode | None = None
    right: SplayNode | None = None
    parent: SplayNode | None = None


class SplayTreeMap:
    def __init__(self) -> None:
        self.root: SplayNode | None = None
        self._size = 0

    def __len__(self) -> int:
        return self._size

    def _rotate_left(self, x: SplayNode) -> None:
        y = x.right
        if y is None:
            raise ValueError("left rotation requires a right child")

        x.right = y.left
        if y.left is not None:
            y.left.parent = x

        y.parent = x.parent
        if x.parent is None:
            self.root = y
        elif x is x.parent.left:
            x.parent.left = y
        else:
            x.parent.right = y

        y.left = x
        x.parent = y

    def _rotate_right(self, x: SplayNode) -> None:
        y = x.left
        if y is None:
            raise ValueError("right rotation requires a left child")

        x.left = y.right
        if y.right is not None:
            y.right.parent = x

        y.parent = x.parent
        if x.parent is None:
            self.root = y
        elif x is x.parent.left:
            x.parent.left = y
        else:
            x.parent.right = y

        y.right = x
        x.parent = y

    def _splay(self, x: SplayNode) -> None:
        while x.parent is not None:
            parent = x.parent
            grand = parent.parent

            # Zig: parent is root.
            if grand is None:
                if x is parent.left:
                    self._rotate_right(parent)
                else:
                    self._rotate_left(parent)

            # Left-left zig-zig.
            elif x is parent.left and parent is grand.left:
                self._rotate_right(grand)
                self._rotate_right(parent)

            # Right-right zig-zig.
            elif x is parent.right and parent is grand.right:
                self._rotate_left(grand)
                self._rotate_left(parent)

            # Left-right zig-zag.
            elif x is parent.right and parent is grand.left:
                self._rotate_left(parent)
                self._rotate_right(grand)

            # Right-left zig-zag.
            else:
                self._rotate_right(parent)
                self._rotate_left(grand)

        self.root = x

    def _find_node(self, key: int) -> SplayNode | None:
        current = self.root
        last: SplayNode | None = None

        while current is not None:
            last = current
            if key == current.key:
                self._splay(current)
                return current
            if key < current.key:
                current = current.left
            else:
                current = current.right

        # On miss, splay the last accessed node.
        if last is not None:
            self._splay(last)
        return None

    def get(self, key: int, default: Any = None) -> Any:
        node = self._find_node(key)
        return default if node is None else node.value

    def __contains__(self, key: int) -> bool:
        return self._find_node(key) is not None

    def set(self, key: int, value: Any) -> bool:
        """Insert or update; return True if key is newly inserted."""
        if self.root is None:
            self.root = SplayNode(key, value)
            self._size = 1
            return True

        current = self.root
        parent: SplayNode | None = None

        while current is not None:
            parent = current
            if key == current.key:
                current.value = value
                self._splay(current)
                return False
            if key < current.key:
                current = current.left
            else:
                current = current.right

        assert parent is not None
        node = SplayNode(key, value, parent=parent)

        if key < parent.key:
            parent.left = node
        else:
            parent.right = node

        self._size += 1
        self._splay(node)
        return True

    def delete(self, key: int) -> bool:
        node = self._find_node(key)
        if node is None:
            return False

        # _find_node has already splayed the target node to root.
        left = node.left
        right = node.right

        if left is not None:
            left.parent = None
        if right is not None:
            right.parent = None

        node.left = None
        node.right = None
        node.parent = None

        if left is None:
            self.root = right
        else:
            self.root = left

            # Splay the maximum element of L to root.
            maximum = left
            while maximum.right is not None:
                maximum = maximum.right
            self._splay(maximum)

            # maximum has no right child, so R can attach here.
            self.root.right = right
            if right is not None:
                right.parent = self.root

        self._size -= 1
        return True

    def min_item(self) -> tuple[int, Any] | None:
        if self.root is None:
            return None

        node = self.root
        while node.left is not None:
            node = node.left
        self._splay(node)
        return node.key, node.value

    def max_item(self) -> tuple[int, Any] | None:
        if self.root is None:
            return None

        node = self.root
        while node.right is not None:
            node = node.right
        self._splay(node)
        return node.key, node.value

    def items(self) -> Iterator[tuple[int, Any]]:
        """Inorder traversal yielding pairs in ascending key order."""
        stack: list[SplayNode] = []
        current = self.root

        while stack or current is not None:
            while current is not None:
                stack.append(current)
                current = current.left

            current = stack.pop()
            yield current.key, current.value
            current = current.right


tree = SplayTreeMap()
tree.set(40, "forty")
tree.set(20, "twenty")
tree.set(30, "thirty")

assert tree.get(30) == "thirty"
assert tree.root is not None and tree.root.key == 30

assert tree.set(30, "updated") is False
assert tree.get(30) == "updated"

assert tree.delete(20) is True
assert tree.delete(99) is False
assert list(tree.items()) == [(30, "updated"), (40, "forty")]
```

### 7.1. Notable Points in the Code

- `_rotate_left` and `_rotate_right` update `root` when the rotated node is currently the root.
- `_splay` picks zig, zig-zig, or zig-zag based on the relative positions of `x`, `parent`, and `grand`.
- `_find_node` splays the found node; on a miss, it splays the last accessed node.
- `set` splays the newly created node or the existing node.
- `delete` splays the key to remove, then joins the two subtrees by splaying the maximum of the left tree.
- `items` traverses inorder with an explicit stack, so it does not depend on recursive tree depth.

### 7.2. Parent Pointers Are Part of the Implementation Invariant

In addition to the BST invariant, this implementation requires link invariants:

- If `x.left` exists, then `x.left.parent is x`.
- If `x.right` exists, then `x.right.parent is x`.
- Root always has `parent is None`.
- If `x.parent` exists, then `x` must be exactly one of the two children of its parent.

Every rotation must preserve both sets of invariants: key ordering and pointer consistency.

## 8. Amortized Analysis: Why Are Operation Sequences Efficient?

A splay tree can grow as tall as n, so we cannot claim every individual operation runs in `O(log n)`. The amortized guarantee rests on the fact that an expensive splay requiring many rotations alters the tree's potential in a way that benefits subsequent operations.

### 8.1. Actual Cost vs. Amortized Cost

- **Actual cost:** the number of nodes traversed and rotations performed in the current operation.
- **Potential:** a quantity measuring how much "difficulty" remains in the structure.
- **Amortized cost:** actual cost plus the change in potential.

Across a sequence of operations, potential changes telescope and cancel out in the middle of the sequence. An expensive operation can be offset by making the tree more favorable afterward.

### 8.2. Potential Function

A standard analysis assigns to each node `x`:

- `size(x)`: the number of nodes in the subtree rooted at x.
- `rank(x)=log2(size(x))`.

The tree's potential function is:

`Φ(T)=Σ rank(x)` summed over all nodes.

The access lemma shows that the amortized cost of splaying node `x` is bounded by a constant times the rank difference between root and x, plus a constant. Because rank ranges from 0 to `log2(n)`, the amortized cost is `O(log n)`.

The tree does not need logarithmic height at every moment. The analysis tracks changes in the potential function across the entire sequence of operations.

### 8.3. Amortized Results

With n bounded by the maximum size of the structure, search, insertion, and deletion in a splay tree have `O(log n)` amortized cost per operation. An individual operation can still be `O(n)`.

| Measure | Guarantee |
|---|---|
| A single specific search | Worst-case `O(n)` |
| A single specific splay | Worst-case `O(n)` |
| Sequence of m operations | `O(m log n)` amortized once initialization is accounted for; an arbitrary initial tree can add `O(n log n)` potential |
| Memory for storing n keys | `O(n)` |
| Single rotation | `O(1)` |
| Find min/max | `O(log n)` amortized; a single call can be `O(n)` |
| Inorder traversal | `O(n)` total time, `O(h)` auxiliary stack where h is current height |

When insert/delete change n, the precise statement is that amortized cost depends on current size; in sequence analyses, an upper bound N on tree size throughout the sequence is often used.

## 9. Locality and Adaptability

Splay trees are especially useful when a workload exhibits locality: certain keys are accessed repeatedly or consecutive accesses lie close together in key order.

### 9.1. Frequently Accessed Keys

An accessed key is moved to the root. If it continues to be used, subsequent accesses are very cheap. Other operations may push it down, yet the next access brings it right back up.

### 9.2. Working-Set Intuition

If a key was accessed recently, it tends to remain closer to the root than keys unused for a long time. This is the intuition behind the working-set property: the amortized cost of an access can be related to the number of distinct keys accessed since that key's previous access.

This property lets a splay tree adapt to workloads whose active working set shifts over time. There is no need to supply frequencies upfront or maintain separate frequency counters per key.

### 9.3. Sequential Access

Splay trees perform well on certain ordered or sequential access patterns. For example, traversing all keys in inorder order has linear total cost in the number of nodes under the sequential access theorem. This is a guarantee for the whole sequence, not a claim that every single traversal step is worst-case `O(1)`.

### 9.4. Not Always Faster Than AVL or Red-Black

If a workload consists of random queries and requires a worst-case bound per operation, an AVL or red-black tree may be more suitable. A splay tree trades per-operation worst-case bounds for good amortized cost and adaptation to access history.

## 10. Comparison with Other Balanced Search Trees

| Criterion | Splay tree | AVL tree | Red-black tree |
|---|---|---|---|
| Balancing mechanism | Self-adjusts on access | Maintains height difference | Maintains color rules |
| Balance metadata | No height/color needed | Stores height or balance factor | Stores color |
| Worst-case search | `O(n)` | `O(log n)` | `O(log n)` |
| Amortized search | `O(log n)` | `O(log n)` | `O(log n)` |
| Update | Splays involved nodes | Rebalances by height | Rebalances by color |
| Exploits locality | Yes, adapts to accesses | Not directly | Not directly |
| Implementation | Rotations and parent links; no balance metadata | Must handle multiple rebalance cases | Must handle color rules and rotations |

A splay tree is suitable when amortized cost is acceptable and locality has value. AVL or red-black is more suitable when the application needs depth and latency bounds on every individual operation.

## 11. Common Mistakes and Verification

| Mistake | Consequence | Prevention |
|---|---|---|
| Using one rotation for all cases | Node does not move to root properly | Distinguish zig, zig-zig, zig-zag |
| Reversing rotation order in zig-zig | Shape does not achieve proper splay effect | Rotate grandparent first, then parent |
| Confusing zig-zag with zig-zig | Produces wrong shape and can break links | Check directions of x vs. p and p vs. g |
| Forgetting to update parent pointers | Next splay climbs to wrong parent or loops | Verify both child and parent links |
| Forgetting to update root when rotating at root | Root no longer points to top node | Handle `parent is None` case |
| Not splaying after a failed search | Skips adjustment at search termination point | Splay the last accessed node |
| Deleting root and joining subtrees arbitrarily | Violates BST order | Splay max of left subtree then attach right subtree |
| Joining trees while forgetting parents | Root or subtree has stale parent | Set parents of both subtrees to None before joining |
| Claiming every operation is worst-case `O(log n)` | Misrepresents guarantee | Distinguish per-operation worst-case from amortized |
| Treating lookup as read-only | Another thread sees mid-change tree | Synchronize accesses that splay |

When testing an implementation, verify after every operation that inorder traversal stays ascending, root has no parent, parent–child links match bidirectionally, and node count equals `_size`.

## 12. Practice Exercises and Hints

**Exercise 1 — BST invariant.** After a right rotation, why does the inorder sequence remain unchanged?

*Hint:* Subtrees A, B, C still appear in the order A, y, B, x, C.

**Exercise 2 — Zig.** If x is the left child of root p, which rotation brings x to the root?

*Hint:* Right-rotate around p.

**Exercise 3 — Zig-zig.** x is the left child of p, and p is the left child of g. What is the order of the two rotations?

*Hint:* Right-rotate g first, then right-rotate p.

**Exercise 4 — Zig-zag.** x is the right child of p, and p is the left child of g. Which rotation executes first?

*Hint:* Left-rotate around p, then right-rotate around g.

**Exercise 5 — Successful search.** A key is found at depth 4. Once splaying finishes, where is it located?

*Hint:* At the root; rotations preserve the BST invariant.

**Exercise 6 — Failed search.** Why do many implementations splay the last accessed node when a key is not found?

*Hint:* That node lies on the boundary where the search path ended; bringing it to the root helps nearby queries.

**Exercise 7 — Insert.** When inserting a key that does not yet exist, which node is splayed?

*Hint:* The newly created node at the leaf position.

**Exercise 8 — Duplicate key.** If a map already contains key k and set(k, new_value) is called, how does size change?

*Hint:* Unchanged; update the existing node's value and splay that node.

**Exercise 9 — Delete.** After splaying the node to delete to the root, why can the right tree be attached to the maximum of the left tree?

*Hint:* The maximum of the left tree has no right child, and every key on the left is smaller than every key in the right tree.

**Exercise 10 — Worst-case.** Can a single search operation take O(n) in a splay tree?

*Hint:* Yes; the tree may currently be a straight chain.

**Exercise 11 — Amortized.** Why does an O(n) worst-case for one operation not contradict O(log n) amortized?

*Hint:* Cost is evaluated over a sequence of operations; one expensive operation can reduce potential and make later operations cheaper.

**Exercise 12 — Locality.** Where will a key that is accessed repeatedly tend to reside?

*Hint:* Near the root; immediately after a successful splay, it sits right at the root.

**Exercise 13 — Parent pointer.** After a left rotation around x, which node must be the parent of subtree beta?

*Hint:* Beta becomes the left child of x, so beta.parent must be x.

**Exercise 14 — Comparing trees.** When worst-case O(log n) is required for every lookup, why is a red-black tree usually preferable to a splay tree?

*Hint:* A red-black tree maintains a logarithmic height bound after every update.

**Exercise 15 — Choosing a structure.** A cache has a working set of keys accessed repeatedly in phases and does not require a strict per-operation worst-case bound. What advantage does a splay tree offer?

*Hint:* It automatically moves recently accessed keys to the root and adapts to the working set without storing separate frequency counts.

---

**Key points to remember:** A splay tree is a self-adjusting BST that brings the recently accessed node to the root. Zig uses one rotation; zig-zig rotates grandparent then parent in the same direction; zig-zag rotates parent then grandparent in opposite directions. A search miss typically splays the last accessed node; insert splays the new node; delete splays the target node then joins the two subtrees using the maximum of the left tree. An individual operation can take O(n), yet a sequence of operations has O(log n) amortized cost per operation via potential analysis. Splay trees suit workloads with locality and acceptable amortized guarantees; AVL or red-black trees are better when logarithmic worst-case per operation is required.
