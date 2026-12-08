# Order-Statistic Tree with Subtree Size

## 1. Why does a search tree need extra information?

A binary search tree (BST) stores keys in order:

- Every key in the left subtree is smaller than the key at the node.
- Every key in the right subtree is larger than the key at the node.

With a balanced BST, searching for a key costs O(log n). However, if an application needs to ask for **the k-th smallest element**, **what position a key occupies**, or **how many keys are smaller than x**, storing only keys and left/right pointers is not enough to answer efficiently.

We could perform an inorder traversal to collect all keys and count, but that takes O(n) time. A better approach is to augment each node with the number of nodes in its subtree.

An **order-statistic tree** stores an additional subtree_size field at each node:

\[
size(x)=1+size(x.left)+size(x.right).
\]

By convention, an empty tree has size 0. Knowing the number of nodes on the left allows us to decide whether the target element lies in the left subtree, at the current node, or in the right subtree.

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, learners build foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; the focus is on invariants, operations, and time/space complexity to select the right structure. This lesson in the **Augmented Trees** chapter focuses on adding subtree size to support rank and order-based selection queries.

After this lesson, you will be able to:

1. Explain augmentation and the subtree_size invariant.
2. Compute subtree size after modifying a branch.
3. Implement select(k) with 0-based indexing.
4. Implement rank(key) to count keys smaller than a key.
5. Maintain metadata on insertion, deletion, and AVL rotation.
6. Analyze why rank/select run in O(log n) on a balanced tree.
7. Distinguish the cost of a balanced tree from a potentially degenerate BST.

## 2. What is augmentation?

Augmentation is the technique of storing additional metadata at each node to support new queries while preserving the base structure and its invariants.

A basic BST node typically has:

~~~text
Node
  key
  left
  right
~~~

A node in an order-statistic tree also has:

~~~text
Node
  key
  value
  left
  right
  height
  subtree_size
~~~

In this lesson, height is used to maintain AVL balance; subtree_size serves order-statistic queries.

### 2.1. Metadata must be computable from the node and its children

An easy-to-maintain augmentation property typically has the form:

\[
metadata(x)=F(metadata(x.left),metadata(x.right),data(x)).
\]

For subtree size:

\[
size(x)=size(x.left)+1+size(x.right).
\]

We only need to know the sizes of the two subtrees and recompute a constant number of additions. There is no need to scan the entire subtree on every update.

### 2.2. The invariant is mandatory

Every node must always satisfy:

~~~text
subtree_size(x)
    = 1
    + subtree_size(x.left)
    + subtree_size(x.right)
~~~

If a rotation changes left/right children but forgets to update subtree_size, the tree may still look valid under inorder traversal, yet rank and select will return wrong results.

## 3. Example tree and subtree sizes

Consider a tree with keys 5, 10, 15, 20, 25, 30, 35:

~~~text
                  20 (size=7)
                 /          \
          10 (size=3)      30 (size=3)
           /     \          /     \
       5 (1)   15 (1)   25 (1)   35 (1)
~~~

At node 10:

\[
size(10)=1+1+1=3.
\]

At node 30:

\[
size(30)=1+1+1=3.
\]

At root 20:

\[
size(20)=1+3+3=7.
\]

### 3.1. Left subtree size reveals the node's position

At root 20, the left subtree has 3 nodes. In inorder order:

1. The first three elements are in the left subtree: 5, 10, 15.
2. The next element is node 20 itself.
3. The remaining elements are in the right subtree: 25, 30, 35.

Therefore:

- Indices 0, 1, 2 belong to the left subtree.
- Index 3 is node 20.
- Indices 4, 5, 6 belong to the right subtree.

This is the foundation of select(k).

## 4. Rank and indexing conventions

In this lesson, select(k) uses 0-based indexing:

- select(0) returns the smallest key.
- select(1) returns the second smallest key.
- select(n - 1) returns the largest key.

rank(key) returns the number of keys **strictly smaller than** key. If key exists, this is its zero-based position in ascending order. If key does not exist, the result is the insertion position of key in the sorted sequence.

Example with keys:

~~~text
5, 10, 15, 20, 25, 30, 35
~~~

| Query | Result | Meaning |
| --- | --- | --- |
| select(0) | 5 | Smallest element |
| select(3) | 20 | Fourth smallest element |
| select(6) | 35 | Largest element |
| rank(5) | 0 | No keys smaller than 5 |
| rank(20) | 3 | 3 keys smaller than 20 |
| rank(22) | 4 | 4 keys smaller than 22 |
| rank(40) | 7 | All 7 keys are smaller than 40 |

### 4.1. Distinguishing zero-based rank from one-based rank

Some texts refer to the smallest element as rank 1. In that case:

\[
rank_{1-based}(key)=rank(key)+1
\]

if key exists.

We use the zero-based convention throughout to match array and Python indexing. If an API needs one-based ranks, convert at the interface layer and document the contract clearly.

## 5. Select(k) query: choosing the element by order

At node x, let:

\[
L=size(x.left).
\]

In inorder sequence:

- The first L elements lie in the left subtree.
- Node x stands at index L within the current subtree.
- Elements with index greater than L lie in the right subtree.

Therefore:

1. If k < L, go left; k stays unchanged.
2. If k = L, return x.
3. If k > L, go right with new index k - L - 1.

### 5.1. Pseudocode

~~~text
select(x, k):
    L = size(x.left)

    if k < L:
        return select(x.left, k)

    if k == L:
        return x

    return select(x.right, k - L - 1)
~~~

Example select(5) at root 20:

- left subtree size = 3.
- 5 > 3, so move to the right subtree with new k = 5 − 3 − 1 = 1.
- At node 30, left subtree has size 1.
- New k equals 1, so choose node 30.

The result is 30, the element at index 5 in the sorted sequence.

### 5.2. Bounds checking

If the tree has n nodes, valid indices are:

\[
0\le k<n.
\]

If k is negative or k ≥ n, the API should raise an index error rather than returning an arbitrary node.

## 6. Rank(key) query: counting smaller keys

We walk down from the root like a BST search, while adding the sizes of regions guaranteed to be smaller than key.

At node x:

- If key < x.key, every node in the right subtree and x itself are larger than key; go left.
- If x.key < key, the entire left subtree and x itself are smaller than key; add size(x.left) + 1, then go right.
- If the two keys are equivalent according to the comparator, add size(x.left) and finish.

If we reach an empty tree without encountering the key, the accumulated sum is the number of keys smaller than key, i.e., key's insertion position.

### 6.1. Pseudocode

~~~text
rank(root, key):
    result = 0
    current = root

    while current exists:
        if key < current.key:
            current = current.left
        else if current.key < key:
            result += size(current.left) + 1
            current = current.right
        else:
            return result + size(current.left)

    return result
~~~

Example rank(22):

- At 20: 20 < 22, add size(left) + 1 = 3 + 1 = 4, go right.
- At 30: 22 < 30, go left.
- At 25: 22 < 25, go left.
- Reached NIL, return 4.

There are four keys smaller than 22: 5, 10, 15, 20.

### 6.2. Rank of a missing key

If key is not in the tree, the algorithm still returns the number of keys smaller than key. This is the position where key would be inserted to preserve order.

For example, rank(22) = 4 even though 22 is not stored.

## 7. From BST to an augmented balanced tree

If we only augment an unbalanced BST, rank and select remain correct, but paths can be O(n) long. To achieve O(log n), augmentation must be combined with a self-balancing tree.

Many types of trees can be augmented:

- AVL tree.
- Red-black tree.
- Treap.

In this lesson, we choose an **AVL tree** for illustration. AVL keeps the height difference between the two subtrees of every node at most 1. Each node stores both height and subtree_size.

### 7.1. Metadata at an AVL node

Conventions:

- An empty tree has height = 0 and size = 0.
- A leaf node has height = 1 and size = 1.

For node x:

\[
height(x)=1+\max(height(x.left),height(x.right))
\]

\[
size(x)=1+size(x.left)+size(x.right).
\]

Both metadata fields are recomputed in the same refresh function.

### 7.2. Balance factor

Definition:

\[
BF(x)=height(x.left)-height(x.right).
\]

AVL requires:

\[
-1\le BF(x)\le 1.
\]

When insert/delete causes imbalance, the tree rotates to restore this condition. After any link change, height and subtree_size must be updated in the proper order.

## 8. Updating subtree_size on insertion

When inserting a new key, first follow BST rules to find the leaf position. On backtracking:

1. Update height from the two children.
2. Update subtree_size from the two children.
3. Check the balance factor.
4. If needed, perform AVL rotation(s) and update metadata at modified nodes.

Example adding 17 to the tree in section 3:

- 17 enters the right subtree of 15.
- size(15) increases from 1 to 2.
- size(10) increases from 3 to 4.
- size(20) increases from 7 to 8.

If no rotation occurs, only nodes on the path from the insertion point back to the root need updating.

### 8.1. Inserting an existing key

The implementation below uses map semantics:

- If key does not exist, create a node and increment subtree_size along the path.
- If key already exists, only update value; the node count does not change.

Thus, a duplicate update does not increase subtree_size.

## 9. Updating subtree_size on deletion

When deleting a node:

- If the node is a leaf, remove the link from its parent.
- If the node has one child, replace the node with that subtree.
- If the node has two children, find the successor (smallest node in the right subtree), move the successor into the deleted node's position, and rebalance.

On the backtracking path, recompute height, subtree_size, and AVL balance.

### 9.1. Why does deleting a two-child node require care?

Suppose we delete node 20. The successor is the smallest node in the right subtree, say 25. After moving 25 into node 20's position:

- The replacement node's left subtree is the old left subtree of 20.
- The right subtree is the old right subtree after removing 25.
- The replacement node's subtree_size must be recomputed from its two new subtrees.

Do not keep the successor's old size because the subtree size at its new position is different.

### 9.2. Deleting a missing key

If key is not found, the tree does not change:

- Do not change subtree_size.
- Do not change height or shape.
- Do not decrement element count.

## 10. AVL rotations must update metadata

Consider a right rotation at node y:

~~~text
       y                 x
      / \               / \
     x   C     -->     A   y
    / \                   / \
   A   B                 B   C
~~~

Changed links:

- y.left receives B.
- x.right points to y.

After rewiring, metadata update order:

1. Refresh y first because y becomes a child node.
2. Refresh x second because x becomes the new subtree root.

### 10.1. Formula

~~~python
y.left = x.right
x.right = y
refresh(y)
refresh(x)
~~~

Left rotation is symmetric: update the old lower node first, then the new upper node.

If refreshed in reverse order, x can read y's stale size and store an incorrect result.

## 11. Implementing OrderStatisticTree with AVL

We build a simple ordered map:

- key determines order.
- value is associated data.
- Each key appears at most once.
- Inserting a duplicate key updates value without changing node count.
- Select uses zero-based indexing.
- Rank counts strictly smaller keys.

Each node stores:

~~~text
Node
  key
  value
  left
  right
  height
  subtree_size
~~~

The refresh and rebalance functions are called on the backtracking path after insert/delete and after every rotation.

### 11.1. Node and metadata helpers

~~~python
class Node:
    def __init__(self, key, value):
        self.key = key
        self.value = value
        self.left = None
        self.right = None
        self.height = 1
        self.subtree_size = 1


class OrderStatisticTree:
    def __init__(self):
        self.root = None

    @staticmethod
    def _height(node):
        return node.height if node is not None else 0

    @staticmethod
    def _size(node):
        return node.subtree_size if node is not None else 0

    def _refresh(self, node):
        node.height = 1 + max(
            self._height(node.left),
            self._height(node.right),
        )
        node.subtree_size = (
            1 + self._size(node.left) + self._size(node.right)
        )

    def _balance_factor(self, node):
        return self._height(node.left) - self._height(node.right)
~~~

Refresh runs in O(1): it only reads the metadata of two children and recomputes two values at the current node.

### 11.2. Rotations

~~~python
    def _rotate_right(self, y):
        x = y.left
        middle = x.right

        x.right = y
        y.left = middle

        self._refresh(y)
        self._refresh(x)
        return x

    def _rotate_left(self, x):
        y = x.right
        middle = y.left

        y.left = x
        x.right = middle

        self._refresh(x)
        self._refresh(y)
        return y
~~~

The lower old node is refreshed first, followed by the new subtree root.

### 11.3. Restoring balance

~~~python
    def _rebalance(self, node):
        self._refresh(node)
        balance = self._balance_factor(node)

        if balance > 1:
            if self._balance_factor(node.left) < 0:
                node.left = self._rotate_left(node.left)
            return self._rotate_right(node)

        if balance < -1:
            if self._balance_factor(node.right) > 0:
                node.right = self._rotate_right(node.right)
            return self._rotate_left(node)

        return node
~~~

The two double-rotation cases:

- Left-Right: left subtree leans right; rotate left at the left child, then rotate right at the current node.
- Right-Left: right subtree leans left; rotate right at the right child, then rotate left at the current node.

All rotations use functions that already refresh metadata.

## 12. Inserting keys and updating sizes

The recursive insert returns the new subtree root after insertion along with a flag indicating whether a new node was created.

~~~python
    def _insert(self, node, key, value):
        if node is None:
            return Node(key, value), True

        if key < node.key:
            node.left, inserted = self._insert(node.left, key, value)
        elif node.key < key:
            node.right, inserted = self._insert(node.right, key, value)
        else:
            node.value = value
            return node, False

        if not inserted:
            return node, False
        return self._rebalance(node), True

    def insert(self, key, value):
        if key is None:
            raise ValueError("None cannot be used as a key")
        self.root, inserted = self._insert(self.root, key, value)
        return inserted
~~~

When key is a duplicate, the function returns immediately without changing subtree_size. When a new node is created, each ancestor along the path is refreshed and possibly rotated to restore AVL balance.

### 12.1. Standard search

~~~python
    def search(self, key):
        if key is None:
            raise ValueError("None cannot be used as a key")

        current = self.root
        while current is not None:
            if key < current.key:
                current = current.left
            elif current.key < key:
                current = current.right
            else:
                return True, current.value
        return False, None
~~~

Search returns a (found, value) pair so that a value of None is not confused with a missing key.

## 13. Selecting an element by index

~~~python
    def select(self, k):
        if type(k) is not int or not 0 <= k < self._size(self.root):
            raise IndexError("k is out of range")

        current = self.root
        while current is not None:
            left_size = self._size(current.left)

            if k < left_size:
                current = current.left
            elif k == left_size:
                return current.key, current.value
            else:
                k -= left_size + 1
                current = current.right

        raise AssertionError("inconsistent subtree_size")
~~~

The initial range check uses size at the root. Each loop iteration descends only one branch; there is no need to build an inorder array or traverse preceding nodes.

## 14. Computing rank and counting elements in a range

### 14.1. Strict rank

~~~python
    def rank(self, key):
        if key is None:
            raise ValueError("None cannot be used as a key")

        result = 0
        current = self.root

        while current is not None:
            left_size = self._size(current.left)
            if key < current.key:
                current = current.left
            elif current.key < key:
                result += left_size + 1
                current = current.right
            else:
                return result + left_size

        return result
~~~

When moving right, both the left subtree and the current node are smaller than key and are added to the result. When encountering an equivalent key, only the left subtree is added.

### 14.2. Rank less than or equal to key

Sometimes an application needs to count keys less than or equal to key. We define rank_le:

~~~python
    def rank_le(self, key):
        if key is None:
            raise ValueError("None cannot be used as a key")

        result = 0
        current = self.root
        while current is not None:
            if key < current.key:
                current = current.left
            else:
                result += self._size(current.left) + 1
                current = current.right
        return result
~~~

### 14.3. Counting keys in closed interval [low, high]

With unique keys:

\[
count([low,high])=rank\_le(high)-rank(low).
\]

~~~python
    def count_range(self, low, high):
        if low is None or high is None:
            raise ValueError("None cannot be used as a key")
        if high < low:
            return 0
        return self.rank_le(high) - self.rank(low)
~~~

Example with keys 5, 10, 15, 20, 25, 30, 35:

- rank(15) = 2.
- rank_le(30) = 6.
- count_range(15, 30) = 6 − 2 = 4.

The keys in the interval are 15, 20, 25, 30.

## 15. Deleting a node and taking the successor

To delete a node with two children, we take the smallest node in the right subtree. The pop_min helper returns the subtree after removing the smallest node along with that smallest node itself.

~~~python
    def _pop_min(self, node):
        if node.left is None:
            return node.right, node

        node.left, minimum = self._pop_min(node.left)
        return self._rebalance(node), minimum
~~~

Ancestors of the smallest node are refreshed and rebalanced as the recursion unwinds.

### 15.1. Deleting by key

~~~python
    def _delete(self, node, key):
        if node is None:
            return None, False

        if key < node.key:
            node.left, deleted = self._delete(node.left, key)
        elif node.key < key:
            node.right, deleted = self._delete(node.right, key)
        else:
            if node.left is None:
                return node.right, True
            if node.right is None:
                return node.left, True

            new_right, successor = self._pop_min(node.right)
            successor.left = node.left
            successor.right = new_right
            node = successor
            deleted = True

        if not deleted:
            return node, False
        return self._rebalance(node), True

    def delete(self, key):
        if key is None:
            raise ValueError("None cannot be used as a key")
        self.root, deleted = self._delete(self.root, key)
        return deleted
~~~

When a node has two children, the successor is detached from the right subtree first. It then receives the old left subtree and the updated right subtree. Rebalance recomputes both height and subtree_size at the new position.

If the key does not exist, deleted is False and nodes along the search path are returned unchanged.

## 16. Inorder traversal and tree size

~~~python
    def items(self):
        stack = []
        current = self.root

        while stack or current is not None:
            while current is not None:
                stack.append(current)
                current = current.left

            current = stack.pop()
            yield current.key, current.value
            current = current.right

    def __len__(self):
        return self._size(self.root)
~~~

Inorder traversal yields key/value pairs in ascending order. It takes O(n) time; len uses metadata at the root and thus takes O(1).

## 17. Complete usage example

The method snippets in sections 11–16 belong to the same OrderStatisticTree class. Once combined into one class, it can be used as follows:

~~~python
tree = OrderStatisticTree()
for key in [20, 10, 30, 5, 15, 25, 35]:
    tree.insert(key, str(key))

assert len(tree) == 7
assert tree.select(0) == (5, "5")
assert tree.select(3) == (20, "20")
assert tree.select(6) == (35, "35")

assert tree.rank(5) == 0
assert tree.rank(20) == 3
assert tree.rank(22) == 4
assert tree.rank(40) == 7
assert tree.rank_le(30) == 6
assert tree.count_range(15, 30) == 4

# Duplicate key only updates value, without increasing size.
assert tree.insert(20, "twenty") is False
assert len(tree) == 7
assert tree.select(3) == (20, "twenty")

assert tree.delete(20) is True
assert len(tree) == 6
assert tree.delete(999) is False
assert [key for key, _value in tree.items()] == [5, 10, 15, 25, 30, 35]
~~~

After deleting 20, the order of remaining keys stays unchanged and rank/select must reflect the new size.

## 18. Validating tree invariants

A tree can pass inorder traversal while its metadata is still wrong. Therefore, tests need to check separately:

1. BST ordering: all left keys smaller than node, all right keys larger than node.
2. AVL: height difference of the two subtrees does not exceed 1.
3. Height: equals 1 + max(left height, right height).
4. Subtree size: equals 1 + left size + right size.
5. Size at root equals the actual number of nodes.

Add the following validate method to the OrderStatisticTree class:

~~~python
    def validate(self):
        def inspect(node):
            if node is None:
                return 0, 0, None, None

            left_height, left_size, left_min, left_max = inspect(node.left)
            right_height, right_size, right_min, right_max = inspect(node.right)

            if left_max is not None and not left_max < node.key:
                raise AssertionError("BST order violation in left subtree")
            if right_min is not None and not node.key < right_min:
                raise AssertionError("BST order violation in right subtree")

            expected_height = 1 + max(left_height, right_height)
            expected_size = 1 + left_size + right_size

            if node.height != expected_height:
                raise AssertionError("incorrect height metadata")
            if node.subtree_size != expected_size:
                raise AssertionError("incorrect subtree_size metadata")
            if abs(left_height - right_height) > 1:
                raise AssertionError("AVL balance factor out of bounds")

            minimum = left_min if left_min is not None else node.key
            maximum = right_max if right_max is not None else node.key
            return expected_height, expected_size, minimum, maximum

        _height, actual_size, _minimum, _maximum = inspect(self.root)
        if actual_size != len(self):
            raise AssertionError("root size mismatch")
        return True
~~~

The inspect function visits each node once, so validate takes O(n) time and O(log n) recursion stack when the tree is AVL. Use it only in tests/debugging, not after every routine query.

### 18.1. Testing after each update

~~~python
tree = OrderStatisticTree()
for key in [30, 20, 10, 40, 50, 25, 35, 5]:
    tree.insert(key, key)
    assert tree.validate()

for key in [30, 5, 40, 999, 20]:
    tree.delete(key)
    assert tree.validate()
~~~

Checking after each operation pinpoints the exact first update that corrupts height, subtree_size, or AVL links.

## 19. Complexity analysis

Let n be the number of distinct keys stored and h be the tree height.

For any BST:

- Search: O(h).
- Insert: O(h).
- Delete: O(h).
- Rank: O(h).
- Select: O(h).

If balanced as an AVL tree, then h = O(log n). Thus:

| Operation | AVL order-statistic tree | Unbalanced BST |
| --- | --- | --- |
| Search | O(log n) worst-case | O(h), can be O(n) |
| Insert | O(log n) worst-case | O(h), can be O(n) |
| Delete | O(log n) worst-case | O(h), can be O(n) |
| Select(k) | O(log n) worst-case | O(h), can be O(n) |
| Rank(key) | O(log n) worst-case | O(h), can be O(n) |
| Rank_le(key) | O(log n) worst-case | O(h), can be O(n) |
| Count range | O(log n) worst-case | O(h), can be O(n) |
| Min/Max | O(log n) | O(h), can be O(n) |
| Inorder traversal | O(n) | O(n) |
| Get whole-tree size | O(1) | O(1) if metadata at root |

Each refresh or AVL rotation takes O(1). One insert/delete operation traverses O(log n) nodes and performs a constant number of rotations per level, so total time remains O(log n).

### 19.1. Memory

- Each node additionally stores one integer subtree_size.
- An AVL tree additionally stores height.
- Total number of nodes is n, so structural memory is O(n).
- The recursion stack of insert/delete/validate has depth O(log n) when the AVL invariant is maintained.

The subtree_size metadata adds only O(1) fields per node; it does not increase the asymptotic memory order.

### 19.2. Comparison with inorder traversal

Without storing subtree_size:

- Select(k) typically requires O(n) in the worst case if traversing inorder.
- Rank(key) needs to find the position by traversing or counting many nodes, which can also be O(n).

With subtree_size, each decision only needs to read the left subtree size and follow one branch. A balanced tree keeps the number of decisions at O(log n).

## 20. Why does augmentation stay valid after rotation?

AVL rotations preserve inorder order. Example right rotation:

~~~text
Before:                After:
       y                   x
      / \                 / \
     x   C               A   y
    / \                     / \
   A   B                   B   C
~~~

The set of keys and inorder order do not change. However, the sets of nodes belonging to the subtrees rooted at x and y change:

- Before rotation, y spans A, x, B, and C.
- After rotation, x spans that entire same set of nodes.
- After rotation, node y only spans B and C.

Therefore, y's size must be recomputed first; then x's size is computed from the new size of y and A.

A rotation with correct pointers but wrong metadata will break rank/select. This is why rotate always calls refresh in bottom-up order.

## 21. Extension: storing multiplicities instead of only distinct keys

The main implementation uses an ordered map: each key has at most one node. If a problem needs a multiset, each node can additionally store count as the number of times the key appears.

In that case, metadata must count the **total number of elements**, not just the number of nodes:

\[
weight(x)=weight(x.left)+count(x)+weight(x.right).
\]

select(k) compares k against the weight of the left subtree:

- If k is smaller than left_weight, go left.
- If k lies in the range from left_weight to left_weight + count(x) − 1, return the current key.
- If larger, go right with new k minus left_weight and count(x).

rank(key) adds left_weight when going right. Inserting a duplicate key increments count; deleting one occurrence decrements count, and only deletes the node when count reaches 0.

Do not use subtree_size = node count when select needs to count occurrences. Name the metadata clearly as subtree_count or subtree_weight to avoid confusion.

## 22. Practical applications

### 22.1. Leaderboards

Store scores as keys or store a composite key (score, user_id). Rank gives a person's position in score order; select(k) retrieves the person at position k.

If scores can tie, a composite key creates a deterministic order. If tied players should share the same rank, a rank-by-score-group rule is needed rather than just ranking by unique key.

### 22.2. Dynamic median statistics

With n elements and zero-based indexing:

- If n is odd, the median is select(n // 2).
- If n is even, the two middle elements are select(n // 2 − 1) and select(n // 2).

If data changes continuously, a balanced tree with subtree_size supports finding the median in O(log n) after each update.

### 22.3. Counting elements in a range

To count keys in [low, high], use:

\[
rank\_le(high)-rank(low).
\]

This is useful for counting transactions in a price range, events in a timestamp interval, or versions in an ID range.

### 22.4. Order-based allocation

A system may need to pick the k-th free slot or select the task at position k in an ordered priority queue. When each node stores the number of elements in its subtree, order-based queries do not need to scan all preceding elements.

## 23. Common mistakes

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Not updating subtree_size after insert | Rank/select calculate wrongly | Refresh every ancestor along the path |
| Not updating after delete | Subtree size is inflated | Refresh while unwinding after deletion |
| Rotating tree while keeping old metadata | Nodes have wrong size despite valid BST order | Refresh lower node first, upper node second |
| Using left subtree size after rotation before refresh | Select goes down the wrong branch | Update metadata in dependency order |
| Select uses one-based indexing while API is zero-based | Returns wrong element | Document the indexing contract clearly |
| Rank counts keys equal to query key | Violates strict rank definition | Only add left_size when encountering an equivalent key |
| Rank of missing key raises error | Cannot obtain insertion position | Return number of smaller keys even when key is absent |
| Unbalanced BST advertised as O(log n) | Misunderstands performance guarantee | Distinguish O(h) from AVL O(log n) |
| Duplicate increments size even when only updating value | Metadata mismatches key count | Clearly choose set/map/multiset |
| Multiset only counts nodes | Select is wrong with repeated keys | Use count and subtree weight |
| Deleting two-child node without updating successor | Wrong subtree size | Pop successor, attach both new branches, then refresh |
| Using value to decide ordering | Unstable ordering | Compare keys using the comparator |

## 24. Mini project: dynamic leaderboard

**Context:** A learning platform stores student scores. The system needs to update scores, find the student at position k, determine a student's rank, and count students with scores in a range.

### 24.1. Requirements

- Each student has a unique ID.
- The sort key is (score, student_id), creating a deterministic order on score ties.
- Value stores student name and auxiliary info.
- Insert/update a student's score.
- Delete a student when leaving the system.
- Select retrieves the student at a zero-based position.
- Rank returns the number of keys before a given key.
- Count range counts students within a key range.

### 24.2. Invariants

- Each composite key (score, student_id) has a single node.
- Each node has subtree_size equal to 1 + left size + right size.
- Every node keeps AVL balance factor in [-1, 1].
- Score updates must delete the old key and insert the new key.
- Select/rank always use the same composite-key comparator.

### 24.3. Test data

~~~python
ranking = OrderStatisticTree()
ranking.insert((920, "s-02"), {"name": "Binh"})
ranking.insert((870, "s-01"), {"name": "An"})
ranking.insert((920, "s-03"), {"name": "Chi"})
ranking.insert((990, "s-04"), {"name": "Dung"})

assert len(ranking) == 4
assert ranking.select(0)[0] == (870, "s-01")
assert ranking.select(3)[0] == (990, "s-04")
assert ranking.rank((920, "s-03")) == 2
assert ranking.count_range((900, ""), (950, "zz")) == 2
assert ranking.validate()
~~~

When a student's score changes, delete the old key before inserting the new key so no stale leaderboard record remains.

### 24.4. Completion criteria

The project meets requirements when rank/select are accurate even on score ties, updates do not create duplicate records, deletions update size, the validator always passes, and operations run in O(log n) worst-case thanks to AVL.

## 25. Practice exercises and hints

### Exercise 1 — subtree_size formula

A node has a left subtree of 4 nodes and a right subtree of 6 nodes. What is the node's subtree_size?

**Hint:** 1 + 4 + 6 = 11.

### Exercise 2 — Empty tree size

By the convention of this lesson, what is the size of an empty tree?

**Hint:** 0.

### Exercise 3 — Select index 0

In a tree with keys 5, 10, 15, which key does select(0) return?

**Hint:** 5, the smallest key.

### Exercise 4 — Select at root

If the root's left subtree has 3 nodes, at what zero-based index does the root sit in that subtree's inorder traversal?

**Hint:** Index 3.

### Exercise 5 — Moving right

At node x, left_size = 4 and k = 6. If x is not chosen, what is the new index when moving right?

**Hint:** 6 − 4 − 1 = 1.

### Exercise 6 — Strict rank

There are 4 keys smaller than key. What is rank(key)?

**Hint:** 4.

### Exercise 7 — Rank of a missing key

The keys are 5, 10, 20. What does rank(15) return?

**Hint:** 2, because there are two keys smaller than 15; that is also the insertion position.

### Exercise 8 — Rank equal to key

Why does rank add size(x.left) instead of size(x.left) + 1 when key is found at node x?

**Hint:** Rank counts strictly smaller keys, excluding key itself.

### Exercise 9 — Rank_le

What is the difference between rank(key) and rank_le(key)?

**Hint:** rank counts smaller keys; rank_le counts keys less than or equal.

### Exercise 10 — Count range

If rank(15) = 2 and rank_le(30) = 6, how many keys are in [15,30]?

**Hint:** 6 − 2 = 4.

### Exercise 11 — Duplicate update

In the ordered map of this lesson, does inserting an existing key change subtree_size?

**Hint:** No; only the value is updated.

### Exercise 12 — Updating on insertion

After adding a new leaf, which nodes need refreshing?

**Hint:** Ancestors on the path from the insertion point back to the root, along with nodes involved in rotations.

### Exercise 13 — Updating on right rotation

After a right rotation at y, which node should be refreshed first?

**Hint:** Refresh y (the lower node) first, then refresh x (the new root).

### Exercise 14 — Deleting two children

What is a node's successor?

**Hint:** The node with the smallest key in its right subtree.

### Exercise 15 — Unbalanced BST

If a BST has height h, how much time do rank/select take?

**Hint:** O(h), which can be O(n).

### Exercise 16 — AVL

Why does AVL give rank/select O(log n) worst-case complexity?

**Hint:** AVL keeps tree height O(log n), and each query follows a single path down from the root.

### Exercise 17 — Metadata

Which operations can break if a rotation does not update subtree_size?

**Hint:** Rank, select, and count_range.

### Exercise 18 — Multiset

If a key appears 5 times in a multiset, what must the metadata count?

**Hint:** Total number of occurrences in the subtree, not just distinct nodes.

### Exercise 19 — Median

For a set of 9 elements, what is the zero-based index of the median?

**Hint:** 9 // 2 = 4; take select(4).

### Exercise 20 — Testing

After insert/delete, which invariants must be verified besides BST ordering?

**Hint:** AVL balance, height metadata, subtree_size metadata, and root size.

## 26. Checklist and summary

Before finalizing an order-statistic tree, check:

1. **Structure:** does the base tree preserve valid BST ordering?
2. **Balance:** does AVL keep balance factor in [-1, 1]?
3. **Size:** does every node have size = 1 + left size + right size?
4. **Empty tree:** do size and height have consistent conventions?
5. **Refresh:** are height and subtree_size updated together?
6. **Rotation:** is the lower node refreshed before the upper node?
7. **Insert:** do duplicate updates preserve size?
8. **Delete:** is the successor popped from the right subtree and attached to both branches properly?
9. **Select:** is the index zero-based and bounds-checked?
10. **Rank:** does it count strictly smaller keys?
11. **Rank_le:** does it count keys less than or equal?
12. **Range:** does count use rank_le(high) − rank(low)?
13. **Duplicates:** does set/map/multiset have a clear contract?
14. **Complexity:** do you distinguish BST O(h) from AVL O(log n)?
15. **Testing:** is metadata checked after every insert/delete/rotation?

### Key points to remember

- An order-statistic tree is a search tree augmented with subtree size.
- subtree_size(x) = 1 + subtree_size(left) + subtree_size(right).
- Select compares k with the left subtree size to pick the right branch.
- Rank adds size(left) + 1 when moving right; when finding key, it adds size(left).
- Rank of a missing key still tells you its insertion position.
- Insert, delete, and rotation must all maintain subtree_size.
- With AVL, rank/select/insert/delete are all O(log n) worst-case.
- With an unbalanced BST, operations are only O(h) and can degrade to O(n).
- Multisets need subtree weight counting occurrences, not just node counts.

**Conclusion:** Subtree size is a small yet powerful augmentation. Each node stores the number of elements in its subtree, enabling the tree to answer rank and select by following a single path down from the root. Combined with AVL, order-statistic queries and update operations run in O(log n) worst-case. The most important point is maintaining subtree_size after every link change, especially during rotations and when deleting a node with two children.
