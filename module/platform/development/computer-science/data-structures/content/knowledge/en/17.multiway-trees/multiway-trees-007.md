# Deletion via Key Borrowing, Node Merging, and Root Shrinking

A **B-tree** is a multiway search tree designed to store multiple keys in each node. When deleting a key, we must keep the key count of every node within permitted bounds while preserving key ordering and subtree intervals. Three essential operations are **borrowing a key from a sibling node**, **merging two nodes through a parent separator key**, and **shrinking the root** when the root has no keys left.

Unlike a binary BST, a B-tree node can contain multiple sorted keys and multiple subtrees. Thus deletion is not merely removing a link. If a node ends up with too few keys after deletion, we must redistribute keys or merge nodes to restore structural invariants.

This lesson uses the **minimum degree t** convention, with t ≥ 2. This convention precisely expresses key limits and borrow/merge operations. The content focuses on standard B-trees; **B+ trees have different key-distribution and leaf-data rules**, so do not mechanically apply this algorithm to B+ trees.

After this lesson, you will be able to:

1. State the key-count bounds of root and non-root nodes in a B-tree of minimum degree t.
2. Delete keys located in leaf nodes or internal nodes.
3. Replace keys in internal nodes using predecessors or successors.
4. Borrow keys from left/right siblings via a parent separator key.
5. Merge two nodes along with a separator key and update the child list.
6. Shrink the root when it runs out of keys while maintaining equal leaf depth.
7. Explain why the standard top-down deletion algorithm runs in O(log n) time relative to B-tree height.

## 1. B-tree Invariants

A B-tree has the following properties:

- Each node contains a **strictly increasing** sequence of keys.
- A node with k keys, if internal, has exactly k+1 children.
- Keys in each subtree lie within intervals defined by keys in the parent node.
- All leaves lie at **the same depth**.
- Every non-root node has at least t−1 and at most 2t−1 keys.
- Every node has at most 2t−1 keys; therefore internal nodes have at most 2t children.
- The root is a special case: if the tree is non-empty, the root has at least 1 key; if internal, it has at least 2 children. The root may have fewer than t−1 keys.

With t = 2:

- Every non-root node has from **1 to 3 keys**.
- Every non-root internal node has from **2 to 4 children**.
- A node with 3 keys can have at most 4 children.

### Example B-tree of Minimum Degree 2

~~~text
                 [20 | 40]
                /    |    \
          [5 | 10] [25 | 30] [50 | 60]
~~~

Keys in the first subtree are less than 20; the middle subtree lies between 20 and 40; the last subtree is greater than 40. All three leaf nodes share the same depth. The root has 2 keys and each leaf has 2 keys, satisfying t=2 bounds.

### Notation Used in This Lesson

| Symbol | Meaning |
| --- | --- |
| t | Minimum degree, t ≥ 2 |
| n | Total number of keys across the entire tree |
| h | Tree height, measured in edges from root to leaf |
| x | Key to delete |
| parent | Parent node containing the separator key |
| child[i] | Subtree lying between corresponding separator keys |
| sibling | Sibling node sharing the same parent as child |

If a node has keys `[k0, k1, ..., k(q-1)]`, it has q+1 subtrees `C0 ... Cq`:

\[
C_0 < k_0 < C_1 < k_1 < \cdots < k_{q-1} < C_q.
\]

This is the ordering invariant every deletion operation must preserve.

## 2. Why Does Deletion Need Borrowing or Merging?

Suppose t=2, so every non-root node must have at least 1 key. If a leaf node currently has exactly one key and we delete it, the node is left with 0 keys — an **underflow** state, invalid for a non-root node.

~~~text
Before:                 If deleting 25 directly:

      [20]                     [20]
      /  \                     /  \
    [10] [25]                [10] []

Node [] is invalid because it is a non-root node with 0 keys.
~~~

To fix this, we have two options:

- **Borrow (redistribution/rotation):** if a sibling node has more than the minimum keys, move a key through the parent so the underflowing node gets enough keys.
- **Merge:** if both sibling nodes are at the minimum bound, combine one node, the parent's separator key, and the other node into a valid node.

Both borrowing and merging must also transfer **subtree pointers** when nodes are internal; moving keys without moving children breaks key intervals.

### Bounds After Operations

For non-root nodes:

\[
t-1 \le \#keys \le 2t-1.
\]

For a non-empty root:

\[
1 \le \#keys(root) \le 2t-1.
\]

The root may temporarily have 0 keys during a merge; in that case we must **shrink the root** following the rules in Section 9.

## 3. Deleting a Key Located in a Leaf Node

If key x lies in a leaf node, we can remove the key directly from its sorted sequence. Then check the key count:

- If the node still has at least t−1 keys (or it is the root), no borrowing/merging is needed. Specifically, if a leaf root loses its last key, set root to null to represent an empty tree.
- If the node is non-root and has fewer than t−1 keys, fix underflow via borrowing or merging.

Example t=2:

~~~text
Before:                   After deleting 10:

       [20 | 40]                 [20 | 40]
       /   |   \                 /   |   \
    [5|10] [25] [50|60]        [5]  [25] [50|60]
~~~

The left leaf still has one key, matching the minimum limit. No borrow or merge is needed.

As another example, if a leaf has only [10] and we delete 10, that node has 0 keys left. If it is not the root, this is underflow; we must inspect its adjacent siblings under the same parent.

**Never arbitrarily delete a whole leaf node and drop it from the child list** when the parent still needs exact child counts matching its keys. Every node removal must update the parent's separator keys and pointers.

## 4. Deleting a Key Located in an Internal Node

If key x sits in an internal node, we cannot simply remove it from the key array because its two adjacent subtrees need a separator key. We replace x with an adjacent key in inorder sequence:

- **Predecessor:** largest key in the subtree immediately to the left of x.
- **Successor:** smallest key in the subtree immediately to the right of x.

After copying the replacement key up to the current node, delete the copy of that key from the leaf where it was taken. There are three cases.

### 4.1. Replacing with Predecessor from a Sufficiently Full Left Subtree

If the left subtree adjacent to x has at least t keys, find the predecessor (descend rightmost children to the final leaf), copy the predecessor into x's position, then delete the predecessor from its original location.

~~~text
Before:

             [20 | 40]
            /    |    \
      [5 | 10] [25] [50 | 60]

Suppose we delete 20:
predecessor(20) = 10

After replacing 20 with 10 and deleting 10 from the leaf:

             [10 | 40]
            /    |    \
          [5]   [25] [50 | 60]
~~~

In this t=2 example, the left subtree has 2 keys, exceeding minimum 1, so after taking 10 it still validly holds [5].

### 4.2. Replacing with Successor from a Sufficiently Full Right Subtree

If the left subtree has only t−1 keys while the right subtree has at least t keys, take the successor (descend leftmost children to the first leaf), replace x with the successor, then delete the successor from its original location.

~~~text
Before:

             [20 | 40]
            /    |    \
          [5]  [25] [50 | 60]

Suppose we delete 40:
successor(40) = 50

After replacing 40 with 50 and deleting 50 from the leaf:

             [20 | 50]
            /    |    \
          [5]  [25]  [60]
~~~

The right leaf retains [60], still meeting the minimum limit.

### 4.3. Both Adjacent Subtrees Are at Minimum Capacity

If both the left subtree and right subtree have only t−1 keys, neither predecessor nor successor can be taken without underflowing one side. We **merge**:

\[
left + [x] + right.
\]

With each side having t−1 keys, the merged node has:

\[
(t-1)+1+(t-1)=2t-1
\]

keys — matching the maximum bound. Then delete x from the merged node.

~~~text
Before:

           [20]
          /    \
        [5]    [30]

Merge across key 20:

          [5 | 20 | 30]

Delete 20:

            [5 | 30]
~~~

If the parent is the root containing only key 20, the root ends up with 0 keys after merging; the merged subtree becomes the new root.

## 5. Borrowing a Key from the Left Sibling

When preparing to descend into child i which has exactly t−1 keys, if its left sibling has at least t keys, we can **borrow the largest key from the left sibling**.

Steps:

1. Move the parent's separator key immediately preceding child i down to the **front** of child's key list.
2. Move the largest key of the left sibling up to replace that separator key in the parent.
3. If internal, transfer the **last child** of the left sibling to become the first child of child.

Example t=2:

~~~text
Before:

              [20 | 40]
             /    |    \
        [5 | 10] [25] [50 | 60]

Middle child is short on keys; left sibling has [5 | 10].

Borrow via parent:
10 moves up to parent, 20 moves down to front of middle child.

After:

              [10 | 40]
             /    |    \
           [5] [20 | 25] [50 | 60]
~~~

Ordering remains valid:

- [5] is less than 10.
- [20 | 25] lies between 10 and 40.
- [50 | 60] is greater than 40.

### If Nodes Are Internal

Suppose the left sibling has children `A0, A1, ..., Aq`. The last child Aq sits after the left sibling's largest key. When borrowing:

- Separator from parent moves to front of child.
- Last key of left sibling moves up to parent.
- Last child Aq of left sibling moves to become the first child of child.

Key counts and child counts remain matched: child gains one key and one child if internal.

## 6. Borrowing a Key from the Right Sibling

Symmetric to left borrowing. If the right sibling has at least t keys:

1. Move the parent's separator key immediately following child down to the **end** of child's key list.
2. Move the smallest key of the right sibling up to the parent.
3. If internal, transfer the **first child** of the right sibling to become the last child of child.

Example t=2:

~~~text
Before:

              [20 | 40]
             /    |    \
           [5]  [25] [50 | 60]

Middle child is short on keys; right sibling has [50 | 60].

Borrow via parent:
50 moves up to parent, 40 moves down to end of middle child.

After:

              [20 | 50]
             /    |    \
           [5] [25 | 40] [60]
~~~

Ordering remains valid: middle child [25 | 40] lies between 20 and 50; right sibling [60] is greater than 50.

### If Nodes Are Internal

When borrowing from the right sibling:

- Separator from parent moves to end of child.
- First key of right sibling moves up to parent.
- First child of right sibling moves to become the last child of child.

Failing to transfer that first child loses a key interval or assigns the wrong key interval to child.

## 7. Merging Child with a Sibling and Separator Key

If child has t−1 keys and available siblings also have only t−1 keys, borrowing is impossible. We merge child with a sibling and the **separator key between them in the parent**.

Example merging child i with right sibling i+1:

~~~text
Parent before:             Parent after:
       [20 | 40]                 [20]
       /   |   \                 /  \
     [5] [25] [50]             [5] [25 | 40 | 50]

Merge middle child [25] with separator 40 and right child [50].
~~~

The new node has:

\[
(t-1)+1+(t-1)=2t-1
\]

keys. The separator key is removed from the parent; one of the two old child pointers is also removed from the parent's child list. If internal, concatenate the left child list followed by the right child list in order.

### Merging with the Left Sibling

If child i is the last child, there is no right sibling. We merge left sibling i−1 with separator i−1 and child i:

~~~text
Parent:    [20 | 40]
Children:  [5] [25] [50]

Merge [25] with separator 40 and [50]:
New parent:[20]
New child: [5] [25 | 40 | 50]
~~~

In implementation, the left node is kept as the receiving node; the separator key is appended to the end of the left node, followed by the keys and children of the right node.

## 8. Preparing a Child Before Descending (Top-Down Deletion)

A common B-tree deletion algorithm prevents underflow **before recursing into a child**. When preparing to enter child i:

- If child has at least t keys, descend directly.
- If child has t−1 keys, first try borrowing from the left or right sibling that has at least t keys.
- If neither sibling has enough keys, merge child with a sibling via the parent's separator, then descend into the merged node.

As a result, any non-root node we enter always has at least t keys. If a key is subsequently deleted inside that node, it still retains at least t−1 keys and will not underflow on return.

~~~text
delete(node, key):
    find position i of key in node

    if key is in node:
        if node is leaf:
            remove key
        else:
            handle predecessor / successor / merge
    else:
        if node is leaf:
            report not found
        child = node.children[i]
        if child has only t-1 keys:
            borrow from sibling if possible
            if cannot borrow:
                merge child with sibling and separator
        recursively delete key in prepared child
~~~

### Why Prepare Before Descending?

If we descend into a child already at minimum capacity and delete a key inside it, we can create underflow deep down and have to fix it while unwinding. A bottom-up approach can still be implemented correctly, but it must propagate underflow state and repair at parents after recursion returns.

Top-down proactively guarantees the child has a spare key before entering it. Consequently, upon deleting successfully inside the child, the child still meets minimum key count. Structural repairs happen on the way down, making the algorithm straightforward to reason about via invariants.

**Note:** top-down may borrow or merge along the search path even when the target key is ultimately not found. In that case, the set of keys in the tree stays unchanged, while tree shape and key distribution may have been validly adjusted. If an API requires failed searches to leave the structure untouched, perform a search pass first before deleting, trading an extra O(h) traversal.

## 9. Shrinking the Root After Merging

A B-tree root is allowed fewer keys than regular nodes. However, if a merge leaves the root without its last key, the root has 0 keys and only one subtree remaining. We then discard the old root and promote its sole subtree to become the new root.

Two scenarios:

- If the old root is an **internal node** with zero keys left, its sole child becomes the root.
- If the old root is a **leaf** with zero keys left, the tree becomes empty.

Example t=2:

~~~text
Before:

           [20]
          /    \
        [5]    [30]

Merge both leaves across key 20:

          [5 | 20 | 30]

Old root [] has 0 keys and one child.
Promote [5 | 20 | 30] to be the new root.

If deleting 20 next:

          [5 | 30]
~~~

In code, after the recursive deletion finishes, check:

~~~text
if root has 0 keys:
    if root is leaf:
        root = null
    else:
        root = root.children[0]
~~~

This check must run at the **tree root**. Never apply the root exception to any other internal node: every non-root node must still hold at least t−1 keys.

### Why Does Height Decrease by Exactly One?

Before shrinking the root, all leaves share the same depth. When the old root is discarded, its sole subtree becomes the root; every leaf in that subtree drops in depth by exactly one. Thus, **all leaves at the same depth** still holds, while total tree height decreases by one level.

## 10. Python Implementation: B-tree with Borrow, Merge, and Root Shrink

The example below uses integer keys, disallows duplicates, and represents each node with two lists:

- `keys`: keys in ascending order.
- `children`: child nodes in order; an empty list denotes a leaf node.

The class implements **top-down deletion**. Before descending into a child with t−1 keys, it borrows from a sibling with enough keys or merges through a parent separator.

~~~python
from bisect import bisect_left
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class BTreeNode:
    keys: list[int] = field(default_factory=list)
    children: list["BTreeNode"] = field(default_factory=list)

    @property
    def leaf(self) -> bool:
        return len(self.children) == 0


class BTree:
    def __init__(self, min_degree: int):
        if min_degree < 2:
            raise ValueError("B-tree requires minimum degree t >= 2")
        self.t = min_degree
        self.root: Optional[BTreeNode] = None

    @staticmethod
    def _max_key(node: BTreeNode) -> int:
        while node.children:
            node = node.children[-1]
        return node.keys[-1]

    @staticmethod
    def _min_key(node: BTreeNode) -> int:
        while node.children:
            node = node.children[0]
        return node.keys[0]

    def _borrow_from_prev(self, parent: BTreeNode, index: int) -> None:
        child = parent.children[index]
        sibling = parent.children[index - 1]

        # Parent separator moves down to the front of child.
        child.keys.insert(0, parent.keys[index - 1])
        # Largest key of sibling moves up to parent.
        parent.keys[index - 1] = sibling.keys.pop()

        # For internal nodes, move sibling's last child to front of child.
        if sibling.children:
            child.children.insert(0, sibling.children.pop())

    def _borrow_from_next(self, parent: BTreeNode, index: int) -> None:
        child = parent.children[index]
        sibling = parent.children[index + 1]

        # Parent separator moves down to the end of child.
        child.keys.append(parent.keys[index])
        # Smallest key of sibling moves up to parent.
        parent.keys[index] = sibling.keys.pop(0)

        # For internal nodes, move sibling's first child to end of child.
        if sibling.children:
            child.children.append(sibling.children.pop(0))

    @staticmethod
    def _merge_children(parent: BTreeNode, index: int) -> BTreeNode:
        left = parent.children[index]
        right = parent.children[index + 1]
        separator = parent.keys.pop(index)

        left.keys.append(separator)
        left.keys.extend(right.keys)
        if right.children:
            left.children.extend(right.children)

        parent.children.pop(index + 1)
        return left

    def _delete(self, node: BTreeNode, key: int) -> bool:
        index = bisect_left(node.keys, key)

        # Case A: key is in the current node.
        if index < len(node.keys) and node.keys[index] == key:
            if node.leaf:
                node.keys.pop(index)
                return True

            left = node.children[index]
            right = node.children[index + 1]

            # A1: take predecessor from sufficiently full left subtree.
            if len(left.keys) >= self.t:
                predecessor = self._max_key(left)
                node.keys[index] = predecessor
                return self._delete(left, predecessor)

            # A2: take successor from sufficiently full right subtree.
            if len(right.keys) >= self.t:
                successor = self._min_key(right)
                node.keys[index] = successor
                return self._delete(right, successor)

            # A3: both children are at minimum, merge across current key.
            merged = self._merge_children(node, index)
            return self._delete(merged, key)

        # Case B: key is not in the current node.
        if node.leaf:
            return False

        child = node.children[index]

        # Prepare child before descending: child must have at least t keys.
        if len(child.keys) == self.t - 1:
            if (
                index > 0
                and len(node.children[index - 1].keys) >= self.t
            ):
                self._borrow_from_prev(node, index)

            elif (
                index < len(node.children) - 1
                and len(node.children[index + 1].keys) >= self.t
            ):
                self._borrow_from_next(node, index)

            else:
                # Neither sibling can lend: merge with one side.
                if index < len(node.children) - 1:
                    child = self._merge_children(node, index)
                else:
                    child = self._merge_children(node, index - 1)

        return self._delete(child, key)

    def delete(self, key: int) -> bool:
        if self.root is None:
            return False

        deleted = self._delete(self.root, key)

        # Shrink root if a merge emptied the root.
        if len(self.root.keys) == 0:
            if self.root.leaf:
                self.root = None
            else:
                self.root = self.root.children[0]

        return deleted

    def inorder_keys(self) -> list[int]:
        result: list[int] = []

        def visit(node: BTreeNode) -> None:
            if node.leaf:
                result.extend(node.keys)
                return
            for index, key in enumerate(node.keys):
                visit(node.children[index])
                result.append(key)
            visit(node.children[-1])

        if self.root is not None:
            visit(self.root)
        return result

    def validate(self) -> bool:
        if self.root is None:
            return True

        leaf_depth: Optional[int] = None

        def walk(
            node: BTreeNode,
            low: Optional[int],
            high: Optional[int],
            is_root: bool,
            depth: int,
        ) -> None:
            nonlocal leaf_depth
            keys = node.keys

            if any(keys[i] >= keys[i + 1] for i in range(len(keys) - 1)):
                raise ValueError("Keys in node are not strictly increasing")
            if low is not None and any(key <= low for key in keys):
                raise ValueError("Key violates lower bound")
            if high is not None and any(key >= high for key in keys):
                raise ValueError("Key violates upper bound")
            if len(keys) > 2 * self.t - 1:
                raise ValueError("Node exceeds max key count")

            if is_root:
                if len(keys) == 0:
                    raise ValueError("Empty root was not shrunk")
            elif len(keys) < self.t - 1:
                raise ValueError("Non-root node underflows")

            if node.leaf:
                if leaf_depth is None:
                    leaf_depth = depth
                elif leaf_depth != depth:
                    raise ValueError("Leaves are not at the same depth")
                return

            if len(node.children) != len(keys) + 1:
                raise ValueError("Child count must equal key count + 1")
            if len(node.children) > 2 * self.t:
                raise ValueError("Node exceeds max child count")
            if is_root and len(node.children) < 2:
                raise ValueError("Internal root must have at least two children")

            for index, child in enumerate(node.children):
                child_low = low if index == 0 else keys[index - 1]
                child_high = high if index == len(keys) else keys[index]
                walk(child, child_low, child_high, False, depth + 1)

        walk(self.root, None, None, True, 0)
        return True
~~~

### Reading Key Functions

- `_borrow_from_prev` and `_borrow_from_next` rotate a separator between parent and child; if internal, they also move a subtree.
- `_merge_children` retains the left node as the receiving node, appends the separator, and then appends the keys and children of the right node.
- `_delete` handles keys inside the current node and keys deeper down; before descending into a minimum-capacity child, it ensures the child can survive one deletion.
- `delete` shrinks the root after recursion completes.
- `validate` checks key order, key count, child count, and leaf depth.

The code assumes distinct integer keys, properly initialized node structures, and no concurrent operations. `validate` is an illustrative verification helper; real systems must also verify node identifiers, record payloads, and allocation failures.

### Testing on Sample Trees

Because the class focuses on deletion, the example initializes valid trees directly. The first case borrows from the right sibling; the second merges and shrinks the root:

~~~python
# Borrow from right sibling then delete 25.
tree = BTree(min_degree=2)
tree.root = BTreeNode(
    keys=[20, 40],
    children=[
        BTreeNode(keys=[5]),
        BTreeNode(keys=[25]),
        BTreeNode(keys=[50, 60]),
    ],
)

assert tree.validate()
print(tree.inorder_keys())
# [5, 20, 25, 40, 50, 60]

print(tree.delete(25))
# True
print(tree.root.keys)
# [20, 50]
print(tree.inorder_keys())
# [5, 20, 40, 50, 60]
assert tree.validate()


# Delete key at root: merge two minimum children then shrink root.
small = BTree(min_degree=2)
small.root = BTreeNode(
    keys=[20],
    children=[
        BTreeNode(keys=[5]),
        BTreeNode(keys=[30]),
    ],
)

assert small.delete(20)
print(small.root.keys)
# [5, 30]
print(small.inorder_keys())
# [5, 30]
assert small.validate()
~~~

The example excludes insertion; manually initialized nodes must satisfy B-tree invariants before calling `delete`. In a complete application, constructors/loaders should validate input data or only allow building trees through invariant-preserving operations.

## 11. Tracing Three Scenarios by Example

All following examples use t=2, so every non-root node must hold 1 to 3 keys.

### 11.1. Borrowing from Right Sibling Before Deletion

Initially:

~~~text
             [20 | 40]
            /    |    \
          [5]  [25] [50 | 60]
~~~

Delete 25. Middle child has exactly t−1=1 key. Right sibling has 2 keys, so borrow:

~~~text
             [20 | 50]
            /    |    \
          [5] [25 | 40] [60]
~~~

Then delete 25 from the middle node:

~~~text
             [20 | 50]
            /    |    \
          [5]  [40]  [60]
~~~

Every leaf still has at least one key; no merge is needed.

### 11.2. Borrowing from Left Sibling Before Deletion

Initially:

~~~text
             [20 | 40]
            /    |    \
       [5 | 10] [25] [50 | 60]
~~~

Delete 25. Middle child lacks spare keys, but left sibling has 2 keys. Borrow:

~~~text
             [10 | 40]
            /    |    \
          [5] [20 | 25] [50 | 60]
~~~

Delete 25:

~~~text
             [10 | 40]
            /    |    \
          [5]  [20] [50 | 60]
~~~

### 11.3. Merging When No Sibling Has Spare Keys

Initially:

~~~text
             [20 | 40]
            /    |    \
          [5]  [25]  [50]
~~~

Delete 25. Both left/right siblings have only one key, so borrowing is impossible. Merge middle child with separator 40 and right child:

~~~text
              [20]
             /    \
           [5] [25 | 40 | 50]
~~~

Then delete 25:

~~~text
              [20]
             /    \
           [5] [40 | 50]
~~~

The receiving node after merge has three keys before deletion, matching max limit 2t−1=3; after deletion two keys remain.

### 11.4. Shrinking the Root

Initially:

~~~text
              [20]
             /    \
           [5]    [30]
~~~

Delete 20 at internal node. Both children are at minimum so merge into [5 | 20 | 30], then delete 20:

~~~text
Old root: []  →  sole child node: [5 | 30]
~~~

Node [5 | 30] becomes the root. Height decreases by one; the remaining two keys are still found properly.

## 12. Proving Operations Preserve Invariants

### Borrowing from Left Sibling

Suppose child sits immediately right of left sibling, with separator s in parent. By B-tree ordering:

\[
keys(sibling) < s < keys(child).
\]

The largest key of sibling is smaller than s. Moving s down to the front of child and moving sibling's largest key up to parent keeps ordering across all three regions valid. If internal, sibling's last child contains keys between the newly promoted largest key and s; transferring that child to the front of child preserves key intervals.

### Borrowing from Right Sibling

Similarly, with separator s:

\[
keys(child) < s < keys(sibling).
\]

The smallest key of sibling is greater than s. Moving s down to the end of child and moving sibling's smallest key up to parent preserves order. Sibling's first child transfers to the end of child because it holds the key interval between s and the newly promoted smallest key.

### Merging Two Nodes

Two sibling nodes with the same parent have a separator s between them. Every key in left is less than s; every key in right is greater than s. Therefore, concatenating:

\[
left.keys \;+\; [s] \;+\; right.keys
\]

still forms an ascending key sequence. If each node has t−1 keys, the sum is 2t−1 — not exceeding maximum capacity. For internal nodes, concatenating child lists in the same order also preserves key-interval relationships.

### Replacing with Predecessor or Successor

The predecessor is the largest key in the left subtree, so it is smaller than every key in the right subtree and larger than all remaining keys in the corresponding left portion. Replacing key x with predecessor and then deleting the old copy preserves ordering. The argument for successor is symmetric.

### Shrinking the Root

An empty root after merging has only one child. Promoting that child to root changes neither key ordering nor relative depths among leaves; all leaves uniformly rise by one level. If an empty root has no children, the tree has no keys left and is represented by null root.

## 13. Complexity and Significance of Minimum Degree

In a B-tree of minimum degree t, each node has many branches. Height grows slowly with key count:

\[
h=O(\log_t n).
\]

At the tree-operation level:

| Operation | Cost by nodes/height |
| --- | --- |
| Descend from root to key's node | O(h) node accesses |
| Borrow a key from sibling | O(1) nodes; may shift O(t) array elements |
| Merge two nodes | O(t) key/child operations in array layout |
| Find predecessor/successor | O(h) descents |
| Shrink root | O(1) root update |
| Overall deletion | O(h) node accesses; equivalently O(log_t n) node I/Os |

If each node holds at most 2t−1 keys, finding a position inside a node via binary search requires O(log t) comparisons; linear scan takes O(t). Inserting/deleting elements in the middle of a list/array can shift O(t) keys. Thus, in detailed CPU time analysis:

- In-node search: O(log t) if using binary search.
- Moving keys/children on borrow or merge: O(t) in array representation.
- Nodes traversed: O(log_t n).

In databases and file systems, B-trees typically choose a large t so each node approximates a storage **page/block**. The aim is reducing page reads/writes; hence the O(log_t n) node-access (I/O) bound outweighs individual key comparison counts.

### Why Does Larger t Make the Tree Shallower?

Each internal node can have up to 2t children. As t grows, a level accommodates more branches, so storing the same n keys usually requires fewer levels. However, larger nodes mean search/insert/delete inside a single node may process more keys. Real designs balance page size, I/O cost, caching, and in-memory shifting cost.

## 14. Common Mistakes

| Mistake | Consequence | How to avoid |
|---|---|---|
| Using binary BST key limits | Allows B-tree nodes to underflow or overflow | Lock in minimum degree t and use t−1..2t−1 |
| Forgetting the root exception | Falsely flags a root with < t−1 keys | Apply separate root rules |
| Borrowing directly from sibling without going through parent | Breaks order between the two key regions | Rotate via parent's separator |
| Borrowing a key without transferring child | Internal node has wrong intervals or missing child | Move corresponding last/first child alongside the key |
| Merging two nodes without separator | Loses parent's separator key | Merge left + separator + right |
| Merging without removing separator from parent | Duplicate key and mismatched child count | Remove separator and right child from parent |
| Choosing predecessor when left subtree is at minimum | Can cause underflow | Only pick a side with at least t keys |
| Forgetting to shrink root after merge | Leaves an empty root with one child | Promote sole child to root |
| Shrinking root without updating tree reference | API still points to old root | Reassign tree object's root reference |
| Checking keys only inside one node | Misses interval violations in descendants | Recursively check lower/upper bounds |
| Assuming failed search cannot change shape | Surprised when top-down already borrowed/merged en route | Specify API clearly; pre-search if failures must not mutate |
| Applying B-tree algorithm to B+ trees | Corrupts separators or leaf records | Use a B+ tree-specific specification |

### Post-Deletion Checklist

1. Target key is gone once; if not found, key count is unchanged.
2. Every non-root node has from t−1 to 2t−1 keys.
3. Non-empty root has at least one key; internal root has at least two children.
4. Internal node with k keys has exactly k+1 children.
5. Keys in each node are ascending; each child's key interval is valid.
6. All leaves share the same depth.
7. No node is lost or referenced from two invalid positions.
8. If root became empty after merge, root was shrunk or tree set to empty.

## 15. B-tree vs. B+ Tree: Do Not Confuse Deletion Rules

In a **standard B-tree**, keys and records (or values attached to keys) can reside in internal nodes or leaves. Therefore, when deleting a key inside an internal node, we usually replace it with its predecessor/successor or merge two subtrees.

In a **B+ tree**, records usually reside at leaves; keys in internal nodes mainly act as separators/routing guides. Leaves are commonly linked together for range scans. On deletion, we must handle records at leaves and possibly update separators in internal nodes according to the B+ tree variant's rules. Consequently:

- Do not copy B-tree internal-node predecessor/successor deletion verbatim to a B+ tree.
- Separator rules may be the smallest key of the right subtree or another convention.
- When merging leaves, previous/next leaf links and related metadata must be updated.
- Borrow/merge rules depend on minimum leaf record counts and minimum internal separator counts.

This lesson uses a **standard B-tree with minimum degree t**. When implementing a B+ tree, use the invariants and deletion algorithm matching that system's B+ tree specification.

## 16. Self-Check Exercises

### Exercise 1 — Key-Count Bounds

A B-tree has minimum degree t=3. At least and at most how many keys does each non-root node have? At most how many children can an internal node have?

**Answer:** At least t−1=2 keys, at most 2t−1=5 keys; internal nodes have at most 2t=6 children.

### Exercise 2 — Leaf Deletion Without Underflow

With t=2, a leaf has [10, 20]. If 10 is deleted, are borrowing or merging needed?

**Answer:** No. The leaf still has [20], matching the minimum of one key.

### Exercise 3 — Borrowing from Right Sibling

Parent has [20 | 40], three leaves are [5], [25], [50 | 60]. Preparing to descend into the middle child to delete 25. Which key is borrowed, and which separator changes?

**Answer:** 50 from right sibling moves up to parent replacing 40; 40 moves down to the end of middle child. Before deletion, parent is [20 | 50], middle child is [25 | 40], right sibling is [60].

### Exercise 4 — Borrowing from Left Sibling

Parent has [20 | 40], leaves are [5 | 10], [25], [50 | 60]. Preparing to descend into middle child. What is the result after borrowing?

**Answer:** 10 moves up to parent replacing 20; 20 moves down to the front of middle child. Parent becomes [10 | 40], leaves become [5], [20 | 25], [50 | 60].

### Exercise 5 — Computing Key Count After Merge

With t=4, how many keys does each minimum node have? After merging with the separator, how many keys does the new node have?

**Answer:** Each node has t−1=3 keys. After merging: 3+1+3=7=2t−1 keys, matching the maximum bound.

### Exercise 6 — Merging the Last Child

A parent has two keys [20 | 40] and three children [5], [25], [50]. If the last child [50] is short on keys and cannot borrow, which node and separator must it merge with?

**Answer:** Merge with left sibling [25] via separator 40. The receiving node becomes [25 | 40 | 50], and the parent becomes [20].

### Exercise 7 — Deleting Internal Key via Predecessor

An internal node has key 20, and its adjacent left subtree has at least t keys. Which predecessor is chosen and what must happen next?

**Answer:** Pick the largest key in the left subtree, replace 20 with that key, then delete the predecessor copy from its old location. If the path to the predecessor hits minimum-capacity children, top-down must still prepare children before descending.

### Exercise 8 — Deleting Internal Key via Successor

When is successor chosen instead of predecessor?

**Answer:** When the left subtree has only t−1 keys while the right subtree has at least t keys. Pick the smallest key in the right subtree, replace the target key, then delete the successor from its old location.

### Exercise 9 — Shrinking the Root

Root has one key and two leaf children both at minimum occupancy. Merging both children via the root key leaves how many keys in the root? What must be done?

**Answer:** The old root has 0 keys left and one child, which is the merged node. Promote that child to be the new root; height decreases by one.

### Exercise 10 — Internal Nodes When Borrowing

When borrowing from the left sibling for an internal child, which child of the sibling transfers to the child?

**Answer:** The **last child** of the left sibling transfers to become the **first child** of child, because it spans the key interval between the sibling's last key and the separator brought down.

### Exercise 11 — Failed Lookup in Top-Down

A deletion fails to find the key, yet the algorithm already borrowed a key along the path. Is this a bug?

**Answer:** Not necessarily. Standard top-down algorithms adjust nodes before knowing whether the key exists deeper down. The tree remains valid and key count is unchanged; if the API requires failed lookups not to alter structure, pre-search first.

### Exercise 12 — Distinguishing B-tree and B+ Tree

Why can't B-tree internal-node predecessor/successor replacement be applied verbatim to a B+ tree?

**Answer:** B+ trees usually store records at leaves, while internal-node keys are only separators. Deleting leaf records and updating separators follow their own rules; it is not deleting an actual record residing in an internal node as in a standard B-tree.

---

**Key takeaways:** In a B-tree of minimum degree t, non-root nodes must have **t−1 to 2t−1 keys**. During deletion, if the child to descend into has only t−1 keys, **borrow** via a separator from a sibling with at least t keys; if no sibling has spare keys, **merge** the child with the separator and a sibling. When deleting a key in an internal node, use predecessor/successor if a subtree has enough keys; if both are at minimum, merge both subtrees across that key. If the root runs out of keys, promote its sole child to be the new root or set the tree to empty. Always keep key ordering, child counts, and leaf depths consistent.
