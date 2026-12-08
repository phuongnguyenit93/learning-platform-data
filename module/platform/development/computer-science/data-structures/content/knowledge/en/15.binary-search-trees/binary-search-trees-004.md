# Finding Minimum, Maximum, Predecessor, and Successor Keys

> **Module:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Scope:** Building data structure foundations through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs. Learning invariants, operations, and time/space complexity to choose the right structure for each problem.  
> **Chapter:** Binary Search Trees

## Learning Objectives

After this lesson, you can:

1. Explain why inorder traversal of a binary search tree (BST) yields keys in ascending order when the tree obeys the invariant.
2. Find the **minimum** and **maximum** keys by following the left or right branch.
3. Determine the **successor** and **predecessor** of a key in sorted order.
4. Implement these operations both when nodes store a **parent link** and when only root/left/right are available.
5. Handle empty trees, absent keys, extreme nodes, and nodes with or without the relevant subtrees.
6. Analyze cost in terms of tree height h, distinguishing balanced trees from skewed trees.

## 1. The Problem: What Comes Before or After a Key?

A binary search tree stores ID numbers:

~~~text
                 50
               /    \
             30      70
            /  \    /  \
          20   40  60   80
              / \   \
             35 45   65
~~~

To find the smallest ID, we do not need to traverse the entire tree. To find the ID immediately after **40** in ascending order, the answer is **45**. To find the ID immediately before **35**, the answer is **30**.

Key concepts:

- **Minimum:** the first key in ascending order.
- **Maximum:** the last key in ascending order.
- **Successor:** the smallest key **greater than** the given key.
- **Predecessor:** the largest key **smaller than** the given key.

With distinct keys in the example tree, the inorder sequence is:

~~~text
20 -> 30 -> 35 -> 40 -> 45 -> 50 -> 60 -> 65 -> 70 -> 80
~~~

Therefore:

| Key | Predecessor | Successor |
| ---: | ---: | ---: |
| 20 | None | 30 |
| 30 | 20 | 35 |
| 35 | 30 | 40 |
| 40 | 35 | 45 |
| 45 | 40 | 50 |
| 50 | 45 | 60 |
| 60 | 50 | 65 |
| 65 | 60 | 70 |
| 70 | 65 | 80 |
| 80 | 70 | None |

**Key insight:** successor/predecessor are neighbors of a key in **sorted order**, not necessarily direct children of the node.

## 2. BST Invariant and Inorder Traversal

For a BST with distinct keys, the invariant is:

- Every key in the left subtree of node x is **smaller than x**.
- Every key in the right subtree of node x is **greater than x**.
- Both subtrees must also satisfy the BST invariant.

~~~text
                x
              /   \
       all keys   all keys
         < x        > x
~~~

During **inorder traversal (Left - Node - Right)**:

1. Traverse the entire left subtree.
2. Process the current node.
3. Traverse the entire right subtree.

Because all left keys are smaller than the node and all right keys are greater than the node, the inorder result of a BST with distinct keys is an **ascending sequence**.

~~~python
def inorder_values(root):
    stack = []
    current = root

    while current is not None or stack:
        while current is not None:
            stack.append(current)
            current = current.left

        current = stack.pop()
        yield current.key
        current = current.right
~~~

For the tree in Section 1, the generator yields sequentially:

~~~text
20, 30, 35, 40, 45, 50, 60, 65, 70, 80
~~~

We will use this property to derive min, max, successor, and predecessor **without materializing the full inorder list**.

## 3. Finding the Minimum and Maximum Keys

### 3.1. Where Does the Minimum Key Live?

In a BST, if a node has a left child, all keys in the left subtree are smaller than its key. To find the minimum key, keep going left until **there is no left child**:

~~~text
                 50
               /
             30
            /
          20   <- minimum
~~~

Pseudocode:

~~~text
minimum(node):
    if node == null:
        return null

    while node.left != null:
        node = node.left

    return node
~~~

### 3.2. Maximum Key

Symmetrically, follow the right branch until reaching a node with no right child:

~~~text
                 50
                   \
                    70
                      \
                       80   <- maximum
~~~

Pseudocode:

~~~text
maximum(node):
    if node == null:
        return null

    while node.right != null:
        node = node.right

    return node
~~~

### 3.3. Python Implementation

~~~python
def minimum_node(node):
    if node is None:
        return None

    while node.left is not None:
        node = node.left
    return node


def maximum_node(node):
    if node is None:
        return None

    while node.right is not None:
        node = node.right
    return node
~~~

These functions return the **node**, not just the key. That way, the caller can query its successor/predecessor or read the payload attached to the node.

### 3.4. Example

~~~python
smallest = minimum_node(root)
largest = maximum_node(root)

assert smallest.key == 20
assert largest.key == 80
~~~

If `root` is None, both functions return None, because an empty tree has no minimum or maximum key.

**Note:** Calling `minimum_node(subtree_root)` finds the minimum within the **subtree rooted at that node**, not necessarily the global minimum of the whole tree. To find global extrema, pass `root`.

## 4. Successor: The Node Immediately Following in Ascending Order

Given node x, **Successor(x)** is the smallest key greater than x, if it exists.

There are exactly two cases:

1. x has a right subtree: the successor is the **minimum node in the right subtree**.
2. x has no right subtree: the successor is the **nearest ancestor such that x lies in that ancestor's left subtree**.

### 4.1. Case with a Right Subtree

Consider node 40:

~~~text
        40
       /  \
      35  45
~~~

Every key in the right subtree is greater than 40. The smallest key in the right subtree is precisely the key immediately after 40:

~~~text
successor(40) = minimum(40.right) = 45
~~~

If the right subtree is more complex:

~~~text
          40
            \
             60
            /
           50
          /
         45  <- successor
~~~

It is not 60 (the direct right child), but **45**, the leftmost node of the right subtree.

### 4.2. Case Without a Right Subtree

Consider node 45 in the example tree. This node has no right child:

~~~text
                 50
                /
              30
                \
                 40
                /  \
               35  45
~~~

To find the nearest key greater than 45, we climb up the ancestors:

- 45 is the right child of 40: 40 is smaller than 45, skip.
- 40 is the right child of 30: 30 is smaller than 45, continue.
- 30 is the left child of 50: 50 is greater than 45; this is the successor.

~~~text
successor(45) = 50
~~~

**Climbing rule:** While we are on a right child, that ancestor is smaller than the current node and cannot be the successor. Stop at the first ancestor where the current node lies in its left branch.

### 4.3. If the Node Is the Maximum

Node 80 has no right subtree, and every step upward comes from a right branch. No ancestor greater than it exists:

~~~text
successor(80) = None
~~~

This is not a bug. The maximum node **has no successor**.

## 5. Predecessor: The Node Immediately Preceding in Ascending Order

**Predecessor(x)** is the largest key smaller than x, if it exists. The rule is symmetric to successor:

1. If x has a left subtree: the predecessor is the **maximum node in the left subtree**.
2. If x has no left subtree: the predecessor is the **nearest ancestor such that x lies in that ancestor's right subtree**.

### 5.1. Case with a Left Subtree

Consider node 40:

~~~text
        40
       /
      35
~~~

The largest key in the left subtree is 35:

~~~text
predecessor(40) = maximum(40.left) = 35
~~~

If the left subtree has multiple nodes:

~~~text
             50
            /
           30
             \
              40
             /
            35
~~~

To find the predecessor of 50, enter its left subtree and go right all the way. The result is **40**, because 40 is the largest key in the left subtree of 50.

### 5.2. Case Without a Left Subtree

Consider node 35. It has no left child:

~~~text
                 50
                /
              30
                \
                 40
                /
               35
~~~

Climb up:

- 35 is the left child of 40: 40 is greater than 35, skip.
- 40 is the right child of 30: 30 is smaller than 35; this is the predecessor.

~~~text
predecessor(35) = 30
~~~

**Climbing rule:** While on a left child, that ancestor is greater than the current node and cannot be the predecessor. Stop at the first ancestor where the current node lies in its right branch.

### 5.3. If the Node Is the Minimum

Node 20 is the minimum. It has no left subtree and while climbing upward it always lies in the left branch of its ancestors. Hence:

~~~text
predecessor(20) = None
~~~

## 6. Implementation with Parent Links

A BST can store a link from each child node back to its **parent**. Then, after checking the right/left subtree, we can climb directly up the ancestors without starting over from the root.

Node model:

~~~python
class Node:
    __slots__ = ("key", "value", "left", "right", "parent")

    def __init__(self, key, value=None, parent=None):
        self.key = key
        self.value = value
        self.left = None
        self.right = None
        self.parent = parent
~~~

### 6.1. Finding Successor with `parent`

~~~python
def successor(node):
    if node is None:
        return None

    # Has right subtree: return the minimum node in that subtree.
    if node.right is not None:
        return minimum_node(node.right)

    # No right subtree: climb up until leaving a right branch.
    current = node
    ancestor = current.parent

    while ancestor is not None and current is ancestor.right:
        current = ancestor
        ancestor = ancestor.parent

    return ancestor
~~~

When the loop ends:

- If `ancestor` is not None, it is the first ancestor for which `current` is in the left branch.
- If `ancestor` is None, we climbed past the root without finding a qualifying ancestor; the starting node is the maximum.

### 6.2. Finding Predecessor with `parent`

~~~python
def predecessor(node):
    if node is None:
        return None

    # Has left subtree: return the maximum node in that subtree.
    if node.left is not None:
        return maximum_node(node.left)

    # No left subtree: climb up until leaving a left branch.
    current = node
    ancestor = current.parent

    while ancestor is not None and current is ancestor.left:
        current = ancestor
        ancestor = ancestor.parent

    return ancestor
~~~

### 6.3. Visualizing Both Climbing Loops

~~~text
SUCCESSOR:
    while current == ancestor.right:
        climb up
    return first remaining ancestor

PREDECESSOR:
    while current == ancestor.left:
        climb up
    return first remaining ancestor
~~~

The two algorithms are symmetric:

| Operation | If subtree exists | If subtree does not exist | Climbing condition |
| --- | --- | --- | --- |
| **Successor** | `minimum(node.right)` | Search ancestors | While `current` is a right child |
| **Predecessor** | `maximum(node.left)` | Search ancestors | While `current` is a left child |

## 7. Implementation Without a Parent Pointer

Not every BST stores parent links. We can still find predecessor/successor by **descending from the root** and keeping track of the best candidate.

### 7.1. Successor by Key

Assume distinct keys and that `key` must exist in the tree:

~~~python
def find_successor(root, key):
    current = root
    candidate = None

    while current is not None:
        if key < current.key:
            # current is greater than key; could be the successor.
            candidate = current
            current = current.left
        elif key > current.key:
            current = current.right
        else:
            # Found the node with key.
            if current.right is not None:
                return minimum_node(current.right)
            return candidate

    return None  # key not found.
~~~

If `key` is smaller than `current.key`, the successor could be `current`, yet there might be a closer key in the left subtree; so we **record `current` and continue left**. If `key` is greater than `current.key`, `current` and its entire left subtree are smaller than `key`, so we go right.

When `key` is found:

- Right subtree exists: return the minimum of the right subtree.
- No right subtree: the recorded candidate is the nearest ancestor greater than `key`.

### 7.2. Predecessor by Key

~~~python
def find_predecessor(root, key):
    current = root
    candidate = None

    while current is not None:
        if key > current.key:
            # current is smaller than key; could be the predecessor.
            candidate = current
            current = current.right
        elif key < current.key:
            current = current.left
        else:
            if current.left is not None:
                return maximum_node(current.left)
            return candidate

    return None
~~~

If `key` is greater than `current.key`, `current` could be the predecessor, yet an even larger key still smaller than `key` might lie in the right subtree; so we continue right and keep `current` as the candidate. If `key` is smaller than `current.key`, we go left.

### 7.3. Why Is the Candidate Never Lost?

For successor, every time we go left because `key < current.key`, `current` is a key greater than `key`. If we later find a key greater than `key` yet smaller than `current`, it will lie in the left search region, and `candidate` is updated to that closer key. If no more suitable key exists, the nearest `candidate` is preserved.

Predecessor is symmetric: every time we go right because `key > current.key`, `current` is a candidate smaller than `key`; we keep searching the right region to possibly find a larger key that is still smaller than `key`.

**Condition:** Both functions return None if `key` does not exist. They do not automatically return the successor/predecessor of an arbitrary absent value; that is the `lower_bound`/`upper_bound` problem and requires a separate contract.

## 8. Finding Successor/Predecessor for a Value Not in the Tree

There are two distinct questions:

- **Successor of an existing node:** find the smallest key strictly greater than that node's key.
- **Lower bound of a value x:** find the smallest key **greater than or equal to x**, whether x is in the tree or not.

Similarly:

- **Predecessor of an existing node:** find the largest key strictly smaller than that node's key.
- **Strict predecessor of a value x:** find the largest key **smaller than x**.

If a problem supplies a value that may not exist, we must know which comparison rule is expected. We can find the candidate in a single pass from `root`:

~~~python
def lower_bound(root, key):
    """Node with smallest key >= key; None if none exists."""
    current = root
    candidate = None

    while current is not None:
        if current.key >= key:
            candidate = current
            current = current.left
        else:
            current = current.right

    return candidate


def strict_predecessor_of_value(root, key):
    """Node with largest key < key; None if none exists."""
    current = root
    candidate = None

    while current is not None:
        if current.key < key:
            candidate = current
            current = current.right
        else:
            current = current.left

    return candidate
~~~

Example:

~~~text
Keys: 20, 30, 35, 40, 45, 50, 60, 65, 70, 80

lower_bound(42)                 -> 45
strict_predecessor_of_value(42) -> 40
lower_bound(45)                 -> 45
strict_predecessor_of_value(45) -> 40
~~~

**Lower bound** uses greater-than-or-equal-to; successor of an existing key uses **strictly greater than**. Do not swap the two contracts.

## 9. Complete BST Implementation with Parent Pointers for Examples

So the functions in Section 6 can run on the same model, we add key search and insertion. This lesson uses the convention **one node per key**; inserting an existing key updates the value at the existing node.

~~~python
def find_node(root, key):
    current = root
    while current is not None:
        if key == current.key:
            return current
        if key < current.key:
            current = current.left
        else:
            current = current.right
    return None


def bst_insert(root, key, value=None):
    if root is None:
        return Node(key, value)

    current = root
    while True:
        if key == current.key:
            current.value = value
            return root

        if key < current.key:
            if current.left is not None:
                current = current.left
            else:
                current.left = Node(key, value, parent=current)
                return root
        else:
            if current.right is not None:
                current = current.right
            else:
                current.right = Node(key, value, parent=current)
                return root


root = None
for key in (50, 30, 70, 20, 40, 60, 80, 35, 45, 65):
    root = bst_insert(root, key, str(key))
~~~

Because each new node receives its `parent` as soon as it is attached, bidirectional parent–child links stay consistent. The first root node created has `parent` equal to None.

### 9.1. Verifying Key Results

~~~python
assert minimum_node(root).key == 20
assert maximum_node(root).key == 80

n40 = find_node(root, 40)
n45 = find_node(root, 45)
n35 = find_node(root, 35)
n80 = find_node(root, 80)

assert successor(n40).key == 45
assert predecessor(n40).key == 35
assert successor(n45).key == 50
assert predecessor(n35).key == 30
assert successor(n80) is None

assert find_successor(root, 40).key == 45
assert find_predecessor(root, 40).key == 35
assert find_successor(root, 999) is None
assert find_predecessor(root, 999) is None
~~~

### 9.2. Checking the Parent Invariant

For a tree with parent pointers, in addition to the BST ordering invariant, we must maintain:

1. Root has `parent` equal to None.
2. If `node.left` exists, `node.left.parent` must be `node` itself.
3. If `node.right` exists, `node.right.parent` must be `node` itself.
4. Whenever a child link changes, the corresponding parent link must also be updated.

An illustrative check function:

~~~python
def assert_parent_links(node, expected_parent=None, lower=None, upper=None):
    if node is None:
        return

    assert node.parent is expected_parent
    if lower is not None:
        assert lower < node.key
    if upper is not None:
        assert node.key < upper

    if node.left is not None:
        assert_parent_links(node.left, node, lower, node.key)
    if node.right is not None:
        assert_parent_links(node.right, node, node.key, upper)


assert_parent_links(root)
~~~

The function above assumes distinct keys compared using standard ordering. Two bounds `lower`/`upper` are passed down recursively so it checks ordering across **entire subtrees**, not just direct children; at the same time it verifies that every `parent` link points to the right parent node.

**Note on deletion or tree rotation:** This lesson does not implement delete/rotation. If an operation modifies tree structure, all affected parent pointers must be updated together; otherwise, parent-based successor/predecessor can climb along the wrong branch or return the wrong node.

## 10. Step-by-Step Trace on the Example Tree

~~~text
                 50
               /    \
             30      70
            /  \    /  \
          20   40  60   80
              / \   \
             35 45   65
~~~

### 10.1. Minimum and Maximum

- From root 50, go left: 30 → 20. No more left child, so min = **20**.
- From root 50, go right: 70 → 80. No more right child, so max = **80**.

### 10.2. Successor of 40

40 has right subtree 45. Go as far left as possible in the right subtree:

~~~text
40.right = 45
minimum(45) = 45
~~~

Thus `successor(40) = 45`.

### 10.3. Successor of 45

45 has no right subtree. Climb:

~~~text
45 -> parent 40   (45 is right child, continue)
40 -> parent 30   (40 is right child, continue)
30 -> parent 50   (30 is left child, stop)
~~~

Thus `successor(45) = 50`.

### 10.4. Predecessor of 60

60 has no left subtree. Climb:

~~~text
60 -> parent 70   (60 is left child, continue)
70 -> parent 50   (70 is right child, stop)
~~~

Thus `predecessor(60) = 50`.

### 10.5. Predecessor of 50

50 has a left subtree. Enter the left subtree and go right to the end:

~~~text
50.left = 30
30.right = 40
40.right = 45
~~~

Thus `predecessor(50) = 45`.

## 11. Complexity in Terms of Height h

Let **h** be the BST height, counted as the number of nodes on the longest path from the root to a leaf.

| Operation | With parent pointer | Without parent pointer |
| --- | --- | --- |
| Find min/max from a node | O(h) | O(h) |
| Find successor/predecessor of a node | O(h) | O(h) if path is accessible or starting from root |
| Find node by key from root | O(h) | O(h) |
| Find successor/predecessor of a key from root | O(h) | O(h) |
| Auxiliary space for iterative ops | O(1) | O(1) |

### 11.1. Balanced Trees

If the tree is reasonably balanced, height is typically **O(log n)**:

~~~text
               8
             /   \
            4     12
           / \    / \
          2   6  10  14
~~~

Finding min, max, successor, or predecessor traverses a path of length at most O(log n).

### 11.2. Skewed Trees

If ascending data is inserted into a non-self-balancing BST:

~~~text
10
  \
   20
     \
      30
        \
         40
           \
            50
~~~

Height can be **h = O(n)**. Finding min/max or successor/predecessor in the worst case is also O(n).

Therefore, **a BST does not automatically guarantee O(log n)**. To guarantee logarithmic height, a self-balancing variant such as an AVL tree or red-black tree, or a structure with equivalent balance guarantees, is needed.

### 11.3. What Does a Parent Pointer Change?

A parent pointer allows a successor/predecessor operation to start directly from a **known node** and climb up. It does not shrink tree height, so worst-case time remains O(h). In exchange, each node needs an extra `parent` reference, and every rotation/deletion/relinking must maintain this link.

## 12. Stepping Sequentially via Successor: A Way to Build an Inorder Iterator

If the tree has parent pointers, we can start at the minimum node and loop via `successor`:

~~~python
def inorder_by_successor(root):
    current = minimum_node(root)
    while current is not None:
        yield current.key
        current = successor(current)
~~~

Usage:

~~~python
assert list(inorder_by_successor(root)) == [
    20, 30, 35, 40, 45, 50, 60, 65, 70, 80
]
~~~

A single call to `successor` can take **O(h)**. However, when stepping through the entire tree via `successor`, the total number of descents into right subtrees and climbs along edges is **O(n)**: each edge is traversed a constant number of times across the entire sequence.

Thus, traversing the whole tree this way takes **O(n) total time**, equivalent to standard inorder traversal. It is useful when you need to:

- Start from an arbitrary node and step to subsequent keys.
- Traverse a key range without building a full list.
- Implement an ascending iterator on a BST with parent pointers.

### 12.1. Finding the First Node in a Range

Suppose we need to list keys in the interval **[low, high]**:

~~~python
def range_values(root, low, high):
    node = lower_bound(root, low)

    while node is not None and node.key <= high:
        yield node.key
        node = successor(node)
~~~

The cost includes finding the lower bound in O(h) and stepping through k output nodes; with parent pointers, the sequential traversal takes O(k) total. Total time is **O(h + k)**, excluding complex key processing/comparison cost.

If the tree has no parent pointers, an inorder iterator with a stack can be used and stopped once keys exceed `high`; with an appropriate implementation, this also achieves O(h + k).

## 13. Duplicate Keys and Comparison Rules

The algorithms above assume **distinct keys** and the strict BST rule:

~~~text
all left keys < key(node) < all right keys
~~~

If duplicate keys are allowed, a policy must be chosen before defining predecessor/successor:

### 13.1. Store Occurrence Count at One Node

A common approach has one node per key, with the node storing **count**:

~~~text
Node:
    key
    count
    left
    right
~~~

Ordering among **distinct keys** remains strict. The successor of key x is the smallest distinct key greater than x, not another copy of x itself. If an application needs to iterate every occurrence, the iterator can yield `key` `count` times.

### 13.2. Use a Composite Key to Distinguish Records

If each record needs its own node, a composite key can be used:

~~~text
(business_key, unique_id)
~~~

The comparator orders by `business_key` first, then `unique_id`. Two records with the same `business_key` then remain distinct in the BST. However, successor/predecessor will follow the **composite key**; finding neighbors purely by `business_key` requires redefining the operation.

### 13.3. The Comparator Must Be Consistent

A BST is not restricted to storing integers. It can store strings or objects as long as there is a consistent comparison rule. Search, insertion, min/max, successor, and predecessor must all use the **same comparator**.

Do not mix:

- Inserting with case-normalized ordering.
- Searching with case-sensitive ordering.
- Finding successor with a different comparator.

If the comparator changes across operations, the tree may no longer satisfy the invariant and results become unreliable.

## 14. Edge Cases and Return Contracts

| Case | Minimum | Maximum | Successor | Predecessor |
| --- | --- | --- | --- | --- |
| Empty tree | None | None | None if no node | None if no node |
| Single node x | x | x | None | None |
| Minimum node | — | — | May exist | None |
| Maximum node | — | — | None | May exist |
| Node with right subtree | — | — | Min of right subtree | — |
| Node without right subtree | — | — | Climb ancestors | — |
| Node with left subtree | — | — | — | Max of left subtree |
| Node without left subtree | — | — | — | Climb ancestors |
| Absent key | Not applicable | Not applicable | Key-based function here returns None | Key-based function here returns None |

An API may choose to raise an exception instead of returning None. What matters is clearly distinguishing:

- **No result node** because the key is an extreme value.
- **Input key not found**.
- **Empty tree**.

If these cases require different handling, return a result type with an explicit status rather than collapsing all of them to None.

## 15. Common Mistakes When Finding Predecessor/Successor

1. **Successor is always the right child:** False. If a right subtree exists, the successor is the minimum node in that subtree; otherwise, you must climb ancestors.
2. **Predecessor is always the left child:** False. If a left subtree exists, the predecessor is the maximum node in that subtree.
3. **Picking a direct child instead of the subtree extremum:** Skips closer keys lying deeper down.
4. **Stopping at just any first ancestor:** Direction matters. Successor stops when leaving a left branch; predecessor stops when leaving a right branch.
5. **Wrong climbing condition:** Successor climbs while `current` is a right child; predecessor climbs while `current` is a left child.
6. **Failing to handle extreme nodes:** Min has no predecessor; max has no successor.
7. **Confusing node successor with `lower_bound` of an absent value:** The two contracts differ, especially at equality.
8. **Assuming a BST is always balanced:** A skewed tree can make operations O(n).
9. **Parent pointers not updated:** During rotation or deletion, stale parent links make climbing go wrong.
10. **Comparing value instead of key:** The BST is ordered by key; payloads need not be ordered.
11. **Allowing duplicate keys without defining a policy:** Predecessor/successor results become ambiguous.
12. **Using different comparators between insert and search:** Breaks the tree's ordering invariant.
13. **Running inorder into a list just to get one successor:** Wastes O(n) space and time when a BST finds it directly in O(h).
14. **Calling key-based successor repeatedly from root without keeping the current node:** Repeats an O(h) search per element; use parent pointers or an inorder iterator for efficient full traversal.

## 16. Testing the Operations

On the example tree, we can verify:

~~~python
assert minimum_node(root).key == 20
assert maximum_node(root).key == 80

expected = {
    20: (None, 30),
    30: (20, 35),
    35: (30, 40),
    40: (35, 45),
    45: (40, 50),
    50: (45, 60),
    60: (50, 65),
    65: (60, 70),
    70: (65, 80),
    80: (70, None),
}

for key, (pred_key, succ_key) in expected.items():
    node = find_node(root, key)
    pred = predecessor(node)
    succ = successor(node)

    assert (None if pred is None else pred.key) == pred_key
    assert (None if succ is None else succ.key) == succ_key
~~~

### 16.1. Empty Tree and Single Node

~~~python
assert minimum_node(None) is None
assert maximum_node(None) is None
assert successor(None) is None
assert predecessor(None) is None

one = Node(7)
assert minimum_node(one) is one
assert maximum_node(one) is one
assert successor(one) is None
assert predecessor(one) is None
~~~

### 16.2. Non-Existent Keys

~~~python
assert find_node(root, 999) is None
assert find_successor(root, 999) is None
assert find_predecessor(root, 999) is None

assert lower_bound(root, 42).key == 45
assert strict_predecessor_of_value(root, 42).key == 40
~~~

### 16.3. Checking Parent Links After Insertion

~~~python
assert root.parent is None
assert root.left.parent is root
assert root.right.parent is root
assert_parent_links(root)
~~~

The snippets above are **illustrative tests** for the `Node` class and the functions defined in this lesson. When implementing a BST with deletion or rotation, add parent-pointer checks after every kind of structural change.

## 17. Practice Exercises

Given the tree:

~~~text
                 50
               /    \
             30      70
            /  \    /  \
          20   40  60   80
              / \   \
             35 45   65
~~~

**Exercise 1.** Find the minimum and maximum of the tree. State the path from the root.

**Exercise 2.** Find the successor of 30, 40, 50, and 70. Classify which cases have a right subtree and which require climbing ancestors.

**Exercise 3.** Find the predecessor of 30, 40, 60, and 80. Explain each step.

**Exercise 4.** A node x has a right subtree, and that right subtree has no left child. Which node is the successor of x?

**Exercise 5.** A node x has no right subtree, its parent is p, and x is the right child of p. Can p be the successor of x? Why?

**Exercise 6.** A node x has no left subtree; while climbing up, it encounters ancestor p where the branch descending toward x is the right branch of p. Can p be the predecessor of x?

**Exercise 7.** Find `lower_bound(42)` and `strict_predecessor_of_value(42)` in the example tree.

**Exercise 8.** If `root` is None, what should minimum/maximum/successor/predecessor return under the lesson's API?

**Exercise 9.** If 10, 20, 30, 40 are inserted sequentially into an unbalanced BST, what is the height in nodes? How many steps does finding the maximum take?

**Exercise 10.** Why does a parent pointer allow successor to start from the current node without reducing worst-case time from O(h) to O(1)?

**Exercise 11.** If two nodes with the same key are allowed to exist, what must be specified before defining predecessor/successor?

**Exercise 12.** When only ascending traversal of all keys is needed, compare stack-based inorder with iterating from minimum via successor.

<details>
<summary>Answer Hints</summary>

1. Min = **20**, path 50 → 30 → 20. Max = **80**, path 50 → 70 → 80.
2. `successor(30)=35` (has right subtree, take min of right subtree); `successor(40)=45`; `successor(50)=60`; `successor(70)=80`.
3. `predecessor(30)=20`; `predecessor(40)=35`; `predecessor(60)=50` (no left child, climb through left branch then meet 50 where 70 is a right child); `predecessor(80)=70`.
4. The **direct right child** of x itself, because it is also the smallest node in the right subtree when there is no left branch.
5. **No.** p is smaller than x because x lies in the right subtree of p; you must keep climbing up.
6. **Yes.** p is smaller than x because x lies in the right subtree of p; that is the stopping condition for p to be the predecessor.
7. `lower_bound(42)=45`; `strict predecessor=40`.
8. Under the sample API, all return **None**.
9. The right-skewed tree has h=**4**; maximum visits 10 → 20 → 30 → 40, which is O(h) and 4 nodes examined.
10. Parent pointers eliminate the need to search from the root, but you may still have to climb through many ancestors; the longest path remains O(h).
11. The duplicate-key policy: counting at one node, placing copies on one side with a clear invariant, or using a composite key with a unique ID; and whether successor is defined per key or per record.
12. Both can take O(n) total. Inorder uses an O(h) stack; stepping by successor requires parent pointers and takes O(n) total when scanning the whole tree, though an individual successor call can still take O(h).

</details>

## Summary

In a BST with distinct keys, inorder yields an ascending sequence. **Minimum** is the leftmost node; **maximum** is the rightmost node. The **successor** of a node is the minimum in its right subtree if that subtree exists; otherwise, climb up to the first ancestor for which the node is in the left branch. **Predecessor** is symmetric: the maximum in its left subtree, or climb up to the first ancestor for which the node is in the right branch.

These operations take **O(h)** time. Balanced trees have h = O(log n), whereas skewed BSTs can have h = O(n). Parent pointers allow climbing directly from a known node, but require maintaining bidirectional parent–child links. Always clarify whether the key exists, the duplicate-key policy, and the difference between a node's successor and the lower bound of an arbitrary value.
