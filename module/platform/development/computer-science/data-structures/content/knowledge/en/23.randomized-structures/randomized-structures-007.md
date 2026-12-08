# Insertion, Deletion, and Rotations in a Treap

A binary search tree (BST) can become very tall if keys are inserted in ascending order: the tree then resembles a linked list, making search and updates take `O(n)`. A **treap** combines two rules: BST search order by key and heap order by random priority. Rotations preserve key order while altering tree structure to restore heap order.

Each node has a `key` and a `priority` chosen randomly and independently of the key. A treap typically maintains keys in BST order and priorities in max-heap order: a parent node has a higher priority than its children. On insertion, the new node is placed at its proper BST position and then rotated upward if its priority exceeds its parent's. On deletion, the target node is rotated downward until it can be removed from the tree.

This lesson belongs to the **Randomized Structures** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** course. The course builds data structure foundations through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; along with invariants, operations, and time/space complexity to choose suitable structures. This lesson focuses on **insertion, deletion, and rotations in a treap**, how the BST and heap invariants coordinate, and why random priorities yield an expected height of `O(log n)`.

## 1. Learning objectives

After this lesson, you can:

1. Explain how a treap combines BST order by key and heap order by priority.
2. Distinguish search keys from random priorities.
3. Describe the two invariants every valid treap must maintain.
4. Perform right and left rotations, and explain why inorder sequence does not change.
5. Insert a key via BST insertion followed by upward rotations according to priority.
6. Delete a key by rotating the node downward and removing it, or by merging its two subtrees.
7. Handle duplicate keys using multiplicity without creating multiple nodes with the same key.
8. Analyze `O(log n)` expected complexity and `O(n)` worst-case complexity.
9. Explain the role of randomness and the assumptions behind expected analysis.
10. Compare treaps with ordinary BSTs, AVL trees, Red-Black trees, and skip lists.

## 2. What is a treap?

The name **treap** combines *tree* and *heap*. Each node carries two values:

- `key`: determines the node's position in the binary search tree.
- `priority`: determines the node's position in the heap.

This lesson uses a **max-heap by priority**:

\[
priority(parent)\ge priority(child).
\]

At the same time, the treap must satisfy the BST rule:

\[
\text{every key in left subtree}<key(node)
<\text{every key in right subtree}.
\]

Example:

```text
                  40 (priority 90)
                 /                \
        20 (priority 70)       60 (priority 80)
          /       \              /       \
      10 (20)  30 (50)        50 (30)  70 (40)
```

The keys satisfy BST order: `10 < 20 < 30 < 40 < 50 < 60 < 70`. The priorities also satisfy max-heap order: `90` is greater than `70` and `80`; every parent node continues to have priority no smaller than its children.

If only the BST invariant is maintained, the tree can become skewed. If only the heap invariant by priority is maintained, key ordering is not guaranteed. A treap needs **both invariants simultaneously**.

## 3. Two invariants of a treap

A valid treap maintains:

**Invariant 1 — BST by key**

- For every node in the left subtree of `x`, its key is smaller than `x.key`.
- For every node in the right subtree of `x`, its key is larger than `x.key`.
- In this lesson, each distinct key has a single node; occurrence count is stored in `count`.

**Invariant 2 — Max-heap by priority**

- A parent node's priority is greater than or equal to its child's priority.
- In code, we compare the pair `(priority, key)` to obtain a total order even if two random priorities collide.

The inorder traversal of a treap is always the keys in ascending order. Priority determines tree shape, but does not change the sorted order of keys.

## 4. Why are random priorities needed?

With pure BST insertion, tree shape depends heavily on input order. Inserting the keys:

```text
10, 20, 30, 40, 50
```

can create a long right spine:

```text
10
  \
  20
    \
    30
      \
      40
        \
        50
```

The height is `n-1`, and search can take `O(n)`.

A treap assigns random priorities independent of keys. For a fixed set of keys and independent, continuous priorities, the priority ordering produces a shape equivalent to a random BST. Thus the expected height is `O(log n)`.

Priorities must not be chosen by a simple deterministic formula depending on keys, such as `priority = key`, because data could then intentionally produce a skewed tree.

## 5. What is a tree rotation?

A rotation is a local operation that changes the parent-child relationship between a node and one of its children. Rotating right around `x` brings its left child `y` up to `x`'s position; rotating left does the symmetric operation with the right child.

Rotations have three properties:

1. They change only a small number of links between nodes.
2. They preserve inorder sequence, thereby preserving the BST invariant.
3. They can fix heap order in the modified region when the proper rotation direction is used during insertion.

Each rotation takes `O(1)` time because it updates only a few pointers.

## 6. Right rotation

Suppose `y` is the left child of `x`:

```text
          x                         y
         / \                       / \
        y   D       rotate        A   x
       / \          right            / \
      A   B                        B   D
```

Before rotation, the key order is:

\[
A<y<B<x<D.
\]

After rotation, the inorder sequence remains:

\[
A,\ y,\ B,\ x,\ D.
\]

Thus the BST invariant is preserved.

Link update steps:

```text
ROTATE-RIGHT(x):
    y = x.left
    x.left = y.right
    y.right = x
    return y
```

Subtree `B` moves from being `y`'s right child to being `x`'s left child. Node `y` becomes the new root of the subtree. Subtree `D` is unchanged.

During insertion, we rotate right when the left child has a higher priority than the parent:

\[
priority(y)>priority(x).
\]

Then `y` is lifted up and max-heap order is restored at the rotated edge.

## 7. Left rotation

Left rotation is the mirror image of right rotation:

```text
        x                              y
       / \                            / \
      A   y          rotate          x   D
         / \         left           / \
        B   D                      A   B
```

Key order before and after remains:

\[
A<x<B<y<D.
\]

Pseudocode:

```text
ROTATE-LEFT(x):
    y = x.right
    x.right = y.left
    y.left = x
    return y
```

During insertion, rotate left when the right child has a higher priority than the parent.

## 8. Why do rotations preserve the BST invariant?

Consider right rotation. Before rotating, the key intervals satisfy:

\[
A<y<B<x<D.
\]

After rotating, the tree has:

- `A` still below `y` on the left.
- `B` moved to become the left subtree of `x`.
- `D` still on the right of `x`.
- `y` preceding `B`, `x`, and `D` in inorder.

No key crosses to the wrong side of any node. Therefore the inorder sequence is unchanged and the BST rule still holds.

Left rotation has a symmetric proof.

Note: **a rotation by itself does not always preserve heap order**. During insertion, we only rotate when a child has higher priority than its parent, so the rotation fixes the newly introduced heap violation. During deletion by rotating the target node down, the edge connecting to the node being deleted may temporarily violate heap order; the target node is removed before the tree is returned. The remaining tree is then a valid treap.

## 9. Inserting a key: BST first, heap second

Suppose we want to insert key `k`:

1. Create a new node with a random priority.
2. Insert the node as in a standard BST by `key`.
3. As recursion unwinds upward, if a child node has higher priority than its parent, perform a rotation to move the child up.
4. Continue up to the root; if the new node has higher priority than the current root, it becomes the new root.

Pseudocode:

```text
INSERT(node, key):
    if node is NIL:
        return new Node(key, random_priority())

    if key == node.key:
        node.count += 1
        return node

    if key < node.key:
        node.left = INSERT(node.left, key)
        if higher(node.left, node):
            node = ROTATE-RIGHT(node)
    else:
        node.right = INSERT(node.right, key)
        if higher(node.right, node):
            node = ROTATE-LEFT(node)

    return node
```

Here `higher(a,b)` compares priorities under the max-heap convention. If duplicate keys are allowed, we increment `count` on the existing node and do not generate a new priority.

## 10. Insertion example and rotations

Suppose illustrative priorities have been assigned as follows:

| Key | Priority |
|---:|---:|
| 40 | 50 |
| 20 | 80 |
| 30 | 55 |

**Step 1:** Insert `40`; the tree has only one node:

```text
40 (50)
```

**Step 2:** Insert `20`. By BST, `20` sits on the left of `40`. However, priority `80` is greater than `50`, so rotate right:

Before:

```text
       40 (50)
       /
   20 (80)
```

After:

```text
   20 (80)
       \
       40 (50)
```

**Step 3:** Insert `30`. By BST, `30` is the left child of `40`. Priority `55` is greater than `50`, so rotate right around `40`:

Before:

```text
   20 (80)
       \
       40 (50)
       /
    30 (55)
```

After:

```text
   20 (80)
       \
       30 (55)
           \
           40 (50)
```

The result preserves BST (`20 < 30 < 40`) and max-heap (`80 > 55 > 50`).

In real implementations, priorities are generated at node creation time. The table above fixes values only so we can trace the rotations by hand.

## 11. Deleting a key by rotating the node downward

When the target node `x` to delete is found:

- If `count > 1`, just decrement `count` and keep the node.
- If the node has no left child, replace it with its right child.
- If the node has no right child, replace it with its left child.
- If it has both children, promote the child with higher priority via a rotation; then continue deleting `x` at its new position.

With a max-heap, choose the child with higher priority of the two children to bring upward. Repeat until the target node has at most one child and can be unlinked from the tree.

Pseudocode:

```text
DELETE(node, key):
    if node is NIL:
        return NIL, false

    if key < node.key:
        node.left, deleted = DELETE(node.left, key)
    else if key > node.key:
        node.right, deleted = DELETE(node.right, key)
    else:
        if node.count > 1:
            node.count -= 1
            return node, true

        if node.left is NIL:
            return node.right, true
        if node.right is NIL:
            return node.left, true

        if higher(node.left, node.right):
            node = ROTATE-RIGHT(node)
            node.right, deleted = DELETE(node.right, key)
        else:
            node = ROTATE-LEFT(node)
            node.left, deleted = DELETE(node.left, key)

    return node, deleted
```

In the two-child case, the rotation pushes the target node down one level. The edge between the newly promoted node and the target node may temporarily violate heap order because the target node still has higher priority; the algorithm keeps pushing the target node down and removes it before returning the tree. Once the target node disappears, both treap invariants are restored.

## 12. Example deleting a node with two children

Consider the tree:

```text
             20 (80)
            /       \
        10 (70)    30 (55)
                       \
                       40 (50)
```

We want to delete `20`, which has two children. Left child `10` has priority `70`, higher than right child `30` with priority `55`, so rotate right around `20`:

```text
       10 (70)
             \
             20 (80)
                 \
                 30 (55)
                     \
                     40 (50)
```

Node `20` now lies to the right of `10` and has only one right child `30`. Replace node `20` with node `30`:

```text
       10 (70)
             \
             30 (55)
                 \
                 40 (50)
```

The final result has BST order `10 < 30 < 40` and max-heap priorities `70 > 55 > 50`.

## 13. Deleting by merging two subtrees

Another way to express this is to **merge** the two subtrees of the deleted node. Suppose node `x` has left subtree `L` and right subtree `R`. Every key in `L` is smaller than `x.key`, and every key in `R` is larger than `x.key`, so they can be merged without breaking BST order.

With a max-heap:

1. If one tree is empty, return the other.
2. If the root of `L` has higher priority than the root of `R`, `L`'s root becomes the new root; merge `L.right` with `R`.
3. Otherwise, `R`'s root becomes the new root; merge `L` with `R.left`.

Pseudocode:

```text
MERGE(L, R):
    if L is NIL:
        return R
    if R is NIL:
        return L

    if higher(L, R):
        L.right = MERGE(L.right, R)
        return L
    else:
        R.left = MERGE(L, R.left)
        return R
```

When the node to delete is found, return `MERGE(node.left, node.right)`. Merging preserves both BST order and max-heap order throughout the join. It produces the equivalent result to rotating the target node down and removing it.

## 14. Python implementation: treap with duplicate keys

The code below uses:

- Max-heap on `(priority, key)` pairs.
- One node per distinct key.
- `count` storing the number of occurrences of the key.
- Insertion via BST insert combined with rotations.
- Deleting one occurrence; when `count` reaches `0`, deleting the node via rotations.
- `contains` and `inorder` to demonstrate queries.

```python
import random


class _TreapNode:
    __slots__ = ("key", "priority", "count", "left", "right")

    def __init__(self, key, priority):
        self.key = key
        self.priority = priority
        self.count = 1
        self.left = None
        self.right = None


class Treap:
    def __init__(self, seed=None):
        self.root = None
        self._rng = random.Random(seed)

    @staticmethod
    def _higher(a, b):
        # Key breaks the extremely rare equal-priority tie.
        return (a.priority, a.key) > (b.priority, b.key)

    @staticmethod
    def _rotate_right(node):
        pivot = node.left
        node.left = pivot.right
        pivot.right = node
        return pivot

    @staticmethod
    def _rotate_left(node):
        pivot = node.right
        node.right = pivot.left
        pivot.left = node
        return pivot

    def insert(self, key):
        self.root = self._insert(self.root, key)

    def _insert(self, node, key):
        if node is None:
            priority = self._rng.getrandbits(64)
            return _TreapNode(key, priority)

        if key == node.key:
            node.count += 1
            return node

        if key < node.key:
            node.left = self._insert(node.left, key)
            if self._higher(node.left, node):
                node = self._rotate_right(node)
        else:
            node.right = self._insert(node.right, key)
            if self._higher(node.right, node):
                node = self._rotate_left(node)

        return node

    def contains(self, key):
        node = self.root
        while node is not None:
            if key == node.key:
                return True
            if key < node.key:
                node = node.left
            else:
                node = node.right
        return False

    def delete(self, key):
        self.root, deleted = self._delete(self.root, key)
        return deleted

    def _delete(self, node, key):
        if node is None:
            return None, False

        if key < node.key:
            node.left, deleted = self._delete(node.left, key)
        elif key > node.key:
            node.right, deleted = self._delete(node.right, key)
        else:
            if node.count > 1:
                node.count -= 1
                return node, True

            if node.left is None:
                return node.right, True
            if node.right is None:
                return node.left, True

            if self._higher(node.left, node.right):
                node = self._rotate_right(node)
                node.right, deleted = self._delete(node.right, key)
            else:
                node = self._rotate_left(node)
                node.left, deleted = self._delete(node.left, key)

        return node, deleted

    def inorder(self):
        result = []

        def visit(node):
            if node is None:
                return
            visit(node.left)
            result.extend([node.key] * node.count)
            visit(node.right)

        visit(self.root)
        return result
```

`random.Random(seed)` makes the priority sequence reproducible in examples or test runs. 64-bit priorities can collide; the code uses `key` as a tie-breaker so heap order is always deterministic. Theoretical analysis usually assumes continuous, distinct priorities; with 64-bit priorities, collisions have very small probability.

## 15. Treap usage example

```python
tree = Treap(seed=7)

for key in [40, 20, 60, 10, 30, 50, 70, 30]:
    tree.insert(key)

print(tree.inorder())
# [10, 20, 30, 30, 40, 50, 60, 70]

print(tree.contains(50))  # True
print(tree.contains(99))  # False

print(tree.delete(30))    # True: decrement count of 30 from 2 to 1
print(tree.delete(40))    # True: remove node 40 since count is 1
print(tree.delete(99))    # False: key does not exist

print(tree.inorder())
# [10, 20, 30, 50, 60, 70]
```

The inorder result is always ascending even as the tree shape changes after rotations. When deleting a non-existent key, the structure is unchanged and the method returns `False`.

## 16. Verifying both invariants

When debugging a treap, do not inspect only the inorder list. A tree can yield a valid inorder list while still violating heap order. Both can be checked simultaneously:

```python
def validate_treap(root):
    def check(node, low, high, parent_rank):
        if node is None:
            return True

        if low is not None and not low < node.key:
            return False
        if high is not None and not node.key < high:
            return False

        rank = (node.priority, node.key)
        if parent_rank is not None and parent_rank < rank:
            return False

        return (
            check(node.left, low, node.key, rank)
            and check(node.right, node.key, high, rank)
        )

    return check(root, None, None, None)
```

The validation function uses key bounds to verify BST order and compares parent rank against child rank to verify max-heap order. This function takes `O(n)` and should only be used in debugging/testing, not called after every operation in high-performance systems.

## 17. Why does a treap have O(log n) expected height?

Consider `n` distinct keys assigned independent, continuous random priorities. The largest priority is equally likely to belong to any key.

In a max-heap treap, the node with the largest priority becomes the root. Keys smaller than it form the left subtree; keys larger than it form the right subtree. Within each subtree, the root is again the key with the largest priority in that partition.

This is identical to how a random BST is formed if the key insertion order is a random permutation. Therefore:

- Expected height is `O(log n)`.
- Expected depth of a key is `O(log n)`.
- Search, insert, and delete have `O(log n)` expected time.

This is an **expectation over randomization**, not a worst-case guarantee for every run.

## 18. Worst-case is still O(n)

If priorities happen to increase or decrease monotonically with key order, a treap can become a long path:

```text
10 (10)
  \
  20 (20)
    \
    30 (30)
      \
      40 (40)
        \
        50 (50)
```

Then:

- Height is `O(n)`.
- Search can take `O(n)`.
- Insert and delete can also take `O(n)` due to walking the tall path.

Randomization makes this case extremely unlikely when priorities are generated independently, yet does not eliminate it from the worst case. If an application requires an `O(log n)` worst-case guarantee, an AVL tree or Red-Black tree is more suitable.

## 19. Number of rotations and per-operation cost

Each rotation modifies only a few links and thus takes `O(1)`. Total operation time also depends on the number of levels traversed and the number of rotations.

| Operation | Expected cost | Worst case |
|---|---:|---:|
| Search | `O(log n)` | `O(n)` |
| Insert | `O(log n)` | `O(n)` |
| Delete | `O(log n)` | `O(n)` |
| Single rotation | `O(1)` | `O(1)` |
| Inorder traversal | `O(n)` | `O(n)` |
| Memory | `O(n)` | `O(n)` |

For insertion by rotating the new node up, the BST search path and rotations all lie along the path from the new leaf to the root. For deletion, the target node is pushed down through levels of the tree. Since expected height is `O(log n)`, expected time for both operations is also `O(log n)`.

## 20. Randomization must be independent of key

Expected analysis assumes priorities are assigned randomly, independently of key values and insertion order. If priorities are derived directly from keys, a dataset can intentionally induce a bad shape.

Implementation notes:

- Generate priority exactly once when creating a new node.
- Do not change priority on search or `count` update.
- When inserting a duplicate key, increment `count`; do not create a new node or priority.
- To replay a bug, use a fixed seed to reproduce the structure.
- If an adversary can observe priorities and adaptively choose inputs, the independent randomization assumption may no longer apply.

A treap uses `random` for the data structure, not to protect secrets or provide security functionality. Do not use these priorities as a cryptographic mechanism.

## 21. Treap compared to other balanced trees

| Structure | Balancing mechanism | Search/insert/delete | Guarantee |
|---|---|---:|---|
| Ordinary BST | None | `O(h)` | Worst-case `O(n)` |
| Treap | Random priority + rotation | `O(log n)` expected | Worst-case `O(n)` |
| AVL tree | Strict height balancing | `O(log n)` | Worst-case `O(log n)` |
| Red-Black tree | Color rules and black-height | `O(log n)` | Worst-case `O(log n)` |
| Skip list | Random multi-level links | `O(log n)` expected | Worst-case `O(n)` |

Treaps typically have easy-to-explain logic: one BST invariant, one heap invariant, and two rotations. AVL/Red-Black trees are more complex yet provide worst-case guarantees. Skip lists achieve a similar goal using a multi-level structure instead of a binary tree.

## 22. When should you use a treap?

Consider a treap when:

- You need a search tree with fast average operations.
- You want insert/delete implementations with relatively compact rotation rules.
- You can tolerate an exceedingly rare linear worst case under the random model.
- You need extensions via split/merge, order statistics, or subtree metadata.
- You want a balanced structure without maintaining color/height rules like AVL or Red-Black.

Prefer deterministic balanced trees when:

- The contract requires `O(log n)` worst-case.
- Data or priorities may be controlled by an adversary.
- Performance variance from randomness is unacceptable.
- A tested and suitable AVL/Red-Black library is already available.

Do not look solely at expected complexity. Consider worst-case requirements, priority generation, bug reproducibility, and per-node memory cost.

## 23. Extensions: split, merge, and order statistics

A treap can support additional operations using the same two invariants:

**Split:** divide a treap into two treaps:

- `L` contains keys `< key`.
- `R` contains keys `≥ key` (or another explicitly stated convention).

**Merge:** join two treaps when every key in the left tree is smaller than every key in the right tree. Pick the root with higher priority, then recursively merge into the corresponding branch.

**Order statistics:** if each node also stores `subtree_size`, you can find the k-th smallest element, a key's rank, or count keys in a range. After insert/delete/rotation, `subtree_size` must be updated on affected nodes.

These extensions follow the same principle: link changes must preserve BST and heap order; auxiliary metadata must be recomputed after subtree structure changes.

## 24. Common pitfalls

| Error | Consequence | Correct approach |
|---|---|---|
| Maintaining only BST order, forgetting heap order | Tree is no longer a treap for the assigned priorities | Check both invariants |
| Maintaining only heap order, forgetting BST order | Key search may miss nodes | Rotations must preserve inorder |
| Rotating in the wrong direction | Can corrupt structure or fail to fix violation | Left child higher priority -> rotate right; right child higher -> rotate left |
| Not updating root after rotation | Loses part of tree or keeps old root | Assign rotation return value back to node/subtree root |
| Regenerating priority on duplicate insertion | Unnecessarily alters tree shape | Use `count` for multiplicity |
| Deleting a two-child node by arbitrary linking | Can violate BST or heap | Rotate node down or merge two subtrees |
| Using key-dependent priorities | Can intentionally produce skewed trees | Generate random priorities independently |
| Confusing expectation with worst-case | Makes overly strong performance promises | State expected `O(log n)`, worst-case `O(n)` |
| Not handling colliding priorities | Heap order lacks clear tie-breaking rule | Use unique priorities or deterministic tie-breaker |
| Updating `count` incorrectly | Prematurely deletes a key with remaining copies | Only remove node when `count` reaches 0 |
| Forgetting to return the new node after rotation | Parent still points to old subtree root | Rotation must return the new subtree root |
| Checking only via inorder | Fails to catch heap violations | Verify BST and heap separately |

## 25. Applied exercises

**Exercise 1 — Invariants.** Which two orders must a treap maintain?

**Hint:** BST by key and max-heap by priority.

**Exercise 2 — Rotation.** When the left child has a higher priority than the parent during insertion, which rotation should be used?

**Hint:** Rotate right around the parent.

**Exercise 3 — BST.** Why does right rotation not alter the inorder sequence?

**Hint:** Key groups remain ordered `A < y < B < x < D`; only parent-child positions change.

**Exercise 4 — Insert.** Insert `40(p=50)`, `20(p=80)`, `30(p=55)` in order. What is the root of the final treap?

**Hint:** Root `20(p=80)`, right branch is `30(p=55)`, then `40(p=50)`.

**Exercise 5 — Delete.** When a node has two children, why must the child with higher priority be brought upward?

**Hint:** After the target node is removed, the chosen root must have high enough priority to sit above the rest of both subtrees.

**Exercise 6 — Duplicate.** If key `12` is inserted three times, how many nodes represent key `12` in this lesson's implementation?

**Hint:** One node with `count=3`.

**Exercise 7 — Priority.** Why should `priority = key` not be used?

**Hint:** Priority then depends entirely on key; ascending data can produce a skewed tree.

**Exercise 8 — Complexity.** What are the expected and worst-case complexities of search in a treap?

**Hint:** Expected `O(log n)`, worst-case `O(n)`.

**Exercise 9 — Deletion by merge.** What key condition must hold before merging `L` and `R`?

**Hint:** Every key of `L` must be smaller than every key of `R`.

**Exercise 10 — Testing.** Why is checking ascending inorder insufficient to verify a valid treap?

**Hint:** The tree can still satisfy BST while violating max-heap by priority.

**Exercise 11 — Randomness.** Why must priority be independent of insertion order?

**Hint:** So expected shape is not dictated by a fixed-order input.

**Exercise 12 — Choosing a structure.** A system requires an `O(log n)` worst-case guarantee. Does a treap satisfy that contract?

**Hint:** No; consider an AVL or Red-Black tree.

## 26. Checklist when implementing a treap

Before putting a treap into service, verify:

1. **Key order:** is the left subtree smaller and right subtree larger than the node?
2. **Priority order:** does each parent have priority/rank no lower than its children?
3. **Randomness:** are priorities generated independently of keys and insertion order?
4. **Tie-breaking:** are colliding priorities handled by a total-order rule?
5. **Insert:** does it insert via BST first, then rotate the node up when needed?
6. **Rotate right:** is the middle child moved to the right branch properly?
7. **Rotate left:** is the middle child moved to the left branch properly?
8. **Root update:** does the caller receive the new root after rotation?
9. **Delete:** is a two-child node rotated down or merged properly?
10. **Duplicates:** is multiplicity incremented/decremented and the node removed only when `count` reaches 0?
11. **Search:** are keys compared under a proper total order?
12. **Complexity:** are expected `O(log n)` and worst-case `O(n)` distinguished?
13. **Testing:** are BST order, heap order, and inorder all checked?
14. **Reproducibility:** is there a seed to reproduce bugs during debugging?
15. **Requirements:** is a worst-case guarantee needed, warranting AVL/Red-Black instead of treap?

## 27. Summary

**A treap combines BST order by key with max-heap order by random priority.** Inserting a key places the node at its BST position, then rotates it upward if its priority exceeds its parent's. Right and left rotations alter local links while preserving inorder sequence, keeping the BST invariant intact.

When deleting, if the key has multiple copies, decrement `count`. If the node has at most one child, replace it with the remaining child. If the node has two children, rotate the target node downward by promoting the higher-priority child, or join the two subtrees with `merge`. When rotating downward, heap order on the edge to the node being deleted may be temporarily broken; that node is removed before returning the tree.

With independent random priorities, a treap has **expected `O(log n)`** height and search/insert/delete time, though worst-case remains `O(n)`. Each rotation takes `O(1)`; total operation time still depends on tree height and the number of levels traversed. Use a treap when expected bounds fit your requirements, and choose an AVL or Red-Black tree when a worst-case guarantee is needed.
