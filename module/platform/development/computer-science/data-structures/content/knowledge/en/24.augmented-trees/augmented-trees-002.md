# Maintaining Subtree Information After Insertion, Deletion, and Rotation

> **Module:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Scope:** Build data structure foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs. Learn invariants, operations, and time/space complexity to select the right structure for each problem.  
> **Chapter:** Augmented Trees

## Learning Objectives

After this lesson, you will be able to:

1. Explain augmented trees and the subtree metadata invariant.
2. Design metadata recomputation from the node, left subtree, and right subtree.
3. Maintain size, sum, min/max, or custom metadata after insertion and deletion.
4. Correctly update metadata when performing left/right rotations in balanced trees.
5. Explain why the old node must be recomputed first and the new root second after a rotation.
6. Use subtree size to support rank and select in an order-statistic tree.
7. Describe how subtree max-endpoint supports an interval tree.
8. Analyze the time and space costs of augmented trees.
9. Verify metadata by reconstructing expected values from the tree structure.

## 1. Why augment trees?

A binary search tree (BST) orders keys as follows:

- Every key in the left subtree is smaller than the key at the node.
- Every key in the right subtree is larger than the key at the node (with any duplicate-key policy defined separately).

A BST supports search, insertion, and deletion proportional to the tree height h. If the tree is balanced, h = O(log n). However, some queries require aggregate information over an entire subtree:

- How many elements are less than or equal to key x?
- What is the k-th element in ascending order?
- What is the sum of values in a subtree?
- Where does the latest-ending interval end in a subtree?
- Does any interval intersect the query [a, b]?

If every query had to traverse the entire subtree, the cost could reach O(n). We can store additional metadata at each node to answer faster.

An **augmented tree** is a tree that stores extra information derived from a node and its subtrees. Metadata is maintained as part of the structural invariant.

For example, each node stores the number of nodes in its subtree:

~~~text
          8 [size=7]
         /          \
     3 [3]          12 [3]
    /   \           /   \
  1 [1] 6 [1]     10 [1] 14 [1]
~~~

The number in brackets is the subtree size including the current node. From this metadata, we can find the k-th element without traversing every node.

## 2. Subtree metadata invariant

Let x be a node. The subtree rooted at x consists of:

- The left subtree of x.
- Node x itself.
- The right subtree of x.

Metadata is usually defined by a function:

~~~text
M(x) = combine(M(left(x)), value(x), M(right(x)))
~~~

Where:

- M(x) is the metadata at node x.
- left(x), right(x) are the two child nodes; an empty tree has a base metadata value.
- value(x) is the data at the node.
- combine is the operation that merges information from the two subtrees and the current node.

We call this recomputation operation **pull**, **recompute**, or **update**.

### 2.1. Metadata must be derivable locally

A good augmented tree design allows computing M(x) solely from:

1. Metadata of the left child.
2. Data of x.
3. Metadata of the right child.

Thus, after a child link changes, we only need to recompute the nodes along the path back to the root.

If computing M(x) requires traversing the entire subtree of x, each insertion/deletion can become very expensive and lose the benefit of a balanced tree.

### 2.2. Example: subtree size

Subtree size:

~~~text
size(null) = 0
size(x) = size(x.left) + 1 + size(x.right)
~~~

This is an O(1) combine operation: just read two integers and add.

### 2.3. Example: subtree sum

If each node stores a numeric value:

~~~text
sum(null) = 0
sum(x) = sum(x.left) + x.value + sum(x.right)
~~~

When changing a node's value, sum must be recomputed at that node and propagated up to its ancestors.

### 2.4. Example: subtree minimum and maximum

With numeric values:

~~~text
min(null) = +infinity
min(x) = min(min(x.left), x.value, min(x.right))

max(null) = -infinity
max(x) = max(max(x.left), x.value, max(x.right))
~~~

The base values +infinity and -infinity avoid needing many special-case branches in formulas. In code, None can be used with explicit checks if the data domain does not have infinity.

## 3. Designing the pull operation

A pull function typically updates all metadata of a node from its current children:

~~~python
def pull(node):
    left_size = node.left.size if node.left else 0
    right_size = node.right.size if node.right else 0
    node.size = left_size + 1 + right_size

    left_sum = node.left.total if node.left else 0
    right_sum = node.right.total if node.right else 0
    node.total = left_sum + node.value + right_sum
~~~

After calling pull(node), the node's size and total fields must match the child structure attached at that moment.

### 3.1. In what order must pull be called?

If an operation modifies x's subtree, recompute x after x's children are already valid.

When updating an entire path from a node up to the root, the order is **bottom-up**:

~~~text
changed node
     |
     v
parent
     |
     v
grandparent
     |
     v
root
~~~

If the parent is updated before the child, the parent will read the child's stale metadata and store an incorrect result.

### 3.2. Multiple metadata fields can share one pull

A node can store:

- size: number of nodes in the subtree.
- total: sum of values.
- minimum: smallest value.
- maximum: largest value.

A single pull can recompute all of them. The cost remains O(1) if each field only requires a fixed number of operations.

### 3.3. Order-dependent metadata

Some information is not just addition or min/max. For example, we might store an inorder hash string, counts of occurrences of a color, or the number of segments intersecting a region.

The combine operation must preserve the exact order:

~~~text
M(x) = combine(M(left), value(x), M(right))
~~~

Do not swap left and right if combine is not commutative. Tree shape can change after rotations, while the inorder sequence of keys must still be preserved.

## 4. When can metadata be updated locally?

Metadata suitable for augmenting a search tree usually has the following properties:

1. It can be computed from the left child's metadata, the node's data, and the right child's metadata.
2. The computation has low cost, typically O(1).
3. Under local structural changes, only a few nodes are directly affected.
4. Those nodes can be recomputed in bottom-up dependency order.

Suitable examples:

| Metadata | Formula at x | Application |
| --- | --- | --- |
| size | size(L) + 1 + size(R) | rank, select |
| sum | sum(L) + value(x) + sum(R) | Sum in key order |
| min | min(min(L), value(x), min(R)) | Minimum value in subtree |
| max | max(max(L), value(x), max(R)) | Maximum value in subtree |
| height | 1 + max(height(L), height(R)) | AVL balancing |
| max_high | max(high(x), max_high(L), max_high(R)) | Interval tree |

Not all metadata updates in O(1). If metadata stores a list of all elements in the subtree, combining can take O(size(subtree)). In that case, either a different design is needed or the higher cost must be accepted.

## 5. Maintaining metadata on insertion

When inserting a new key into a BST:

1. Find the leaf position following BST rules.
2. Create a new node with base metadata.
3. Attach the node to its parent.
4. Recompute the parent's metadata.
5. Continue recomputing metadata for ancestors up to the root.
6. If a balanced tree requires rotations, update metadata at the rotated nodes.

Example of inserting key 4:

~~~text
Before:             After:
      5                  5
     /                  /
    2                  2
                      / \
                     1   4
~~~

After attaching 4, node 2's size increases from 1 to 3; node 5's size increases accordingly. Metadata at other ancestors along the search path must also be recomputed.

### 5.1. Initial metadata on a new node

For a leaf node:

~~~text
size = 1
sum = value
min = value
max = value
height = 1
~~~

If there are other metadata fields, their corresponding base values must be defined. Do not leave fields uninitialized when they are pulled by the parent.

### 5.2. Insertion in balanced trees

In an AVL or red-black tree, insertion can alter structure via one or more rotations. Each rotation changes parent-child relationships in a small region.

We must:

- Recompute metadata for nodes in the rotated region.
- Continue updating ancestors above the rotated region if the overall subtree metadata changed.

Details on pull ordering are covered in section 7.

## 6. Maintaining metadata on deletion

Deleting a node in a BST has three cases:

1. Leaf node: remove the link from the parent.
2. Node with one child: connect the parent directly to the child.
3. Node with two children: replace the node with its successor (or predecessor), then delete the successor from its old position.

In all three cases, metadata of nodes whose subtrees changed must be recomputed bottom-up.

### 6.1. Deleting a leaf node

~~~text
Before:             After deleting 4:
      5                    5
     /                    /
    2                    2
   / \                  /
  1   4                1
~~~

Node 2 and its ancestors have changed metadata. If node 2 is the root, only the root needs to be pulled.

### 6.2. Deleting a node with one child

If deleting x and x only has left child L:

~~~text
parent -> x -> L
~~~

We connect parent directly to L. Metadata updates start at parent and go up to the root. If x is the root, L becomes the new root and L's metadata is already valid for its subtree.

### 6.3. Deleting a node with two children

Suppose x has two children. Choose successor s as the smallest node in the right subtree:

1. Find s and s's old parent.
2. Replace the data/key at x with s's data, or replace the node depending on implementation.
3. Delete s from its old position; s may have a right child but no left child.
4. Recompute metadata from where s was removed going upward, including x.

Common pitfall: if you only copy the successor's key into x and forget to update metadata along the path from the successor's old parent up to x, size/sum/min/max will be wrong.

If the successor is the direct right child of x, the update path starts at x. If the successor lies deeper, the entire path from the successor's old parent must be updated.

### 6.4. Deletion in balanced trees

Deletion can unbalance the tree at multiple ancestors along the path to the root. Each rebalancing step may perform rotations. After each rotation, local metadata must be recomputed before continuing upward.

Thus, a deletion in an AVL tree may require updating metadata and checking balance at O(log n) nodes on the path back to the root.

## 7. Maintaining metadata on tree rotation

Rotations change parent-child relationships in a small region while preserving the inorder ordering of keys. This is a crucial point: metadata based on the **set of elements in a subtree** can be recomputed locally after a rotation.

### 7.1. Right rotation

Before right rotation at x:

~~~text
        x
       / \
      y   C
     / \
    A   B
~~~

After right rotation:

~~~text
        y
       / \
      A   x
         / \
        B   C
~~~

Steps:

1. y = x.left.
2. B = y.right.
3. Set y.right = x.
4. Set x.left = B.
5. Recompute x's metadata.
6. Recompute y's metadata.

**x must be pulled before y** because after rotation, x is the new right child of y. When pulling y, x's metadata must already be valid.

~~~python
def rotate_right(x):
    y = x.left
    if y is None:
        raise ValueError("right rotation requires a left child")

    middle = y.right
    y.right = x
    x.left = middle

    pull(x)  # x received a new left subtree
    pull(y)  # y combines metadata of A and the new x subtree
    return y
~~~

The function returns the new root of the rotated region. The caller must attach this result to the parent link or update the root of the entire tree.

### 7.2. Left rotation

Before left rotation at x:

~~~text
      x
     / \
    A   y
       / \
      B   C
~~~

After left rotation:

~~~text
        y
       / \
      x   C
     / \
    A   B
~~~

We perform the symmetric steps:

1. y = x.right.
2. B = y.left.
3. Set y.left = x.
4. Set x.right = B.
5. Pull x first.
6. Pull y second.

~~~python
def rotate_left(x):
    y = x.right
    if y is None:
        raise ValueError("left rotation requires a right child")

    middle = y.left
    y.left = x
    x.right = middle

    pull(x)
    pull(y)
    return y
~~~

### 7.3. Why does pull order matter?

After a left rotation, y is the new root and x becomes y's left child. The metadata formula for y reads x's metadata:

~~~text
M(y) = combine(M(x), value(y), M(C))
~~~

If y is pulled before x, it will read x's old metadata, which was computed over the old right subtree before the rotation. The result at y may be wrong even though the pointers are right.

General rule: recompute nodes in order **from the lower node in the new structure to the higher node**.

### 7.4. Which metadata stays unchanged at the root of the rotated region?

For shape-independent aggregate metadata, such as:

- subtree size;
- subtree sum;
- subtree min/max;
- sets or associative combinations in inorder sequence;

the overall set of elements in the rotated region does not change. Therefore, the metadata of the rotated region's root after pulling usually equals the metadata of the old root before rotation. If the rotated region's parent depends only on this aggregate metadata, the parent does not necessarily need recomputing just because of the rotation.

However, shape-dependent metadata like **height** can change. AVL balancing also depends on subtree height, so ancestors must continue to be updated according to AVL rules.

Do not conclude that all metadata at ancestors stays unchanged. Clearly determine whether metadata is a function of subtree contents or of tree shape.

## 8. Augmenting an AVL tree: size and sum

We can combine business metadata with balancing metadata:

- height to maintain AVL balance.
- size to count nodes in the subtree.
- total to compute the sum of values in the subtree.

~~~python
class Node:
    def __init__(self, key, value):
        self.key = key
        self.value = value
        self.left = None
        self.right = None
        self.height = 1
        self.size = 1
        self.total = value


def height(node):
    return node.height if node else 0


def size(node):
    return node.size if node else 0


def total(node):
    return node.total if node else 0


def pull(node):
    if node is None:
        return

    node.height = 1 + max(
        height(node.left),
        height(node.right),
    )
    node.size = 1 + size(node.left) + size(node.right)
    node.total = (
        total(node.left)
        + node.value
        + total(node.right)
    )


def balance_factor(node):
    return height(node.left) - height(node.right)
~~~

In this example, keys are unique. If two records share a key, you need a policy to update value, store a list of values, or use a composite key.

### 8.1. Rebalance with metadata

Every rebalance branch must call pull after child links have been updated:

~~~python
def rebalance(node):
    if node is None:
        return None

    pull(node)
    balance = balance_factor(node)

    if balance > 1:
        if balance_factor(node.left) < 0:
            node.left = rotate_left(node.left)
        return rotate_right(node)

    if balance < -1:
        if balance_factor(node.right) > 0:
            node.right = rotate_right(node.right)
        return rotate_left(node)

    return node
~~~

This code uses the rotate functions from section 7. Because rotate also calls pull, height, size, and total are all updated after each rotation.

### 8.2. Recursive insertion and returning the new subtree root

~~~python
def insert(node, key, value):
    if node is None:
        return Node(key, value)

    if key < node.key:
        node.left = insert(node.left, key, value)
    elif key > node.key:
        node.right = insert(node.right, key, value)
    else:
        # Duplicate-key policy: update value.
        node.value = value

    return rebalance(node)
~~~

Each call returns the new root of the subtree. When a rotation happens, the caller receives the new root and reattaches it to the corresponding link.

### 8.3. Recursive deletion and updating from successor

~~~python
def delete(node, key):
    if node is None:
        return None

    if key < node.key:
        node.left = delete(node.left, key)
    elif key > node.key:
        node.right = delete(node.right, key)
    else:
        if node.left is None:
            return node.right
        if node.right is None:
            return node.left

        successor = node.right
        while successor.left is not None:
            successor = successor.left

        node.key = successor.key
        node.value = successor.value
        node.right = delete(node.right, successor.key)

    return rebalance(node)
~~~

For a node with two children, the code copies the successor's key/value and deletes the successor from the right subtree. The recursive call returns the new right subtree and rebalances each node on the way back, so metadata at the successor's old parent and at the deleted node are both updated.

For a node with 0 or 1 child, it directly returns the remaining subtree. That subtree's metadata is already valid; ancestors will be pulled as the recursion unwinds.

## 9. Metadata and associative combination

Many augmentations rely on an associative combination operation. For example, addition:

~~~text
(a + b) + c = a + (b + c)
~~~

Due to associativity, the grouping of elements changes after rotations, but the sum of the entire subtree remains the same.

For data in inorder sequence, we often need an **associative but not necessarily commutative** operation. For example, string concatenation:

~~~text
("ab" + "c") = "a" + ("bc")
~~~

However, "ab" + "c" differs from "c" + "ab". So the order must be kept:

~~~text
aggregate(x) =
    aggregate(x.left)
    ⊗ value(x)
    ⊗ aggregate(x.right)
~~~

If ⊗ is associative, elements can be regrouped when tree shape changes while preserving inorder order. If the combination operation is not associative, a rotation can alter the aggregate result even though the set of keys has not changed.

### 9.1. Base value of an empty tree

The combination operation typically needs an identity value e such that:

~~~text
e ⊗ x = x
x ⊗ e = x
~~~

Examples:

| Combination | Empty tree value |
| --- | --- |
| Sum | 0 |
| Product | 1 |
| Min | +infinity |
| Max | -infinity |
| String concatenation | Empty string |
| Logical OR | False |
| Logical AND | True |

Choosing the right base value keeps the pull formula uniform for nodes with 0, 1, or 2 children.

## 10. Order-statistic tree: rank and select

An **order-statistic tree** is an ordered search tree augmented with subtree size.

For each node x:

~~~text
size(x) = size(x.left) + 1 + size(x.right)
~~~

This metadata allows answering:

- **select(k):** find the k-th element in ascending order.
- **rank(key):** count how many keys are smaller than key.

In this section, k in select is 1-indexed; rank returns the number of keys smaller than key and therefore has range 0 to n.

### 10.1. Finding the k-th element

At node x, let L = size(x.left):

- If k <= L, the target element is in the left subtree.
- If k = L+1, x itself is the k-th element.
- If k > L+1, go to the right subtree with new index k-L-1.

~~~python
def select(node, k):
    if node is None or not 1 <= k <= node.size:
        return None

    while node is not None:
        left_size = size(node.left)

        if k <= left_size:
            node = node.left
        elif k == left_size + 1:
            return node
        else:
            k -= left_size + 1
            node = node.right

    return None
~~~

Each step descends one level. If the tree is balanced, time is O(log n).

### 10.2. Computing the rank of a key

We traverse following BST rules and accumulate the sizes of nodes guaranteed to be smaller than key:

- If key <= node.key, go left; nodes on the right and the current node are not smaller than key.
- If key > node.key, all nodes in the left subtree and the current node are smaller than key; add size(left)+1 and go right.

~~~python
def rank(node, key):
    """Count keys smaller than key; key may not exist."""
    result = 0

    while node is not None:
        if key <= node.key:
            node = node.left
        else:
            result += size(node.left) + 1
            node = node.right

    return result
~~~

If key exists, rank(key) is its 0-based position. If it does not exist, rank is the position where key would be inserted to preserve order.

### 10.3. Sum of keys smaller than a threshold

If each node stores total, we can compute the sum of values of keys smaller than key:

~~~python
def prefix_total_less_than(node, key):
    result = 0

    while node is not None:
        if key <= node.key:
            node = node.left
        else:
            result += total(node.left) + node.value
            node = node.right

    return result
~~~

With unique keys and a consistent comparison order, the sum over the half-open key range [low, high) is:

~~~python
def range_total(root, low, high):
    if high < low:
        raise ValueError("high must be >= low")
    return (
        prefix_total_less_than(root, high)
        - prefix_total_less_than(root, low)
    )
~~~

Two traversals from the root down, each O(h). With a balanced tree, the query is O(log n). The formula remains valid if values are negative because it uses prefix-sum subtraction, without relying on monotonicity.

### 10.4. Example

~~~text
          8 [size=7]
         /          \
     3 [3]          12 [3]
    /   \           /   \
  1 [1] 6 [1]     10 [1] 14 [1]
~~~

- select(1) returns 1.
- select(4) returns 8.
- select(6) returns 12.
- rank(10) returns 4 because there are four keys smaller than 10: 1, 3, 6, 8.
- rank(11) returns 5 because there are five keys smaller than 11.

### 10.5. Duplicate keys in an order-statistic tree

The size formula above assumes each key appears once. If multiple records with the same key are allowed, a model must be chosen:

- Each key stores a count; size counts total records, not just nodes.
- Each node stores a bucket of values with the same key.
- Use a composite key (key, unique_id) to create a total order.

If using count:

~~~text
size(x) = size(left) + count(x) + size(right)
~~~

select must compare k against size(left) and size(left)+count(x). Do not keep size = left + 1 + right when one node represents multiple records.

## 11. Interval tree: augmenting with max endpoint

An **interval tree** stores intervals [low, high] in a search tree, usually ordered by low. Each node additionally stores:

~~~text
max_high(x) =
    max(x.high, max_high(x.left), max_high(x.right))
~~~

For an empty subtree, max_high is negative infinity.

The sample code uses numeric endpoints so that float("-inf") can serve as the base value. If endpoints are datetimes or a type not comparable with float, use a domain-appropriate sentinel or represent empty fields as None and handle them explicitly.

The max_high metadata tells us the largest endpoint among all intervals in the subtree. It lets us prune a branch if all intervals in that branch end before the query.

### 11.1. Intersection condition for two intervals

For closed intervals [a, b] and [c, d], the two intervals intersect when:

~~~text
a <= d and c <= b
~~~

Equivalently:

~~~text
low <= q_high and q_low <= high
~~~

With the node's interval [low, high] and query [q_low, q_high], the condition is:

~~~text
low <= q_high and q_low <= high
~~~

If the application uses half-open intervals [low, high), the boundary conditions must change; do not mix the two conventions.

### 11.2. Finding an interval intersecting the query

Assume the BST is ordered by low. We can find an interval intersecting [q_low, q_high]:

1. If the interval at node intersects the query, return node.
2. If the left subtree exists and left.max_high >= q_low, go left.
3. Otherwise, go right.
4. If the path ends without finding an intersecting interval, return None.

~~~python
def overlaps(node, q_low, q_high):
    return (
        node.low <= q_high
        and q_low <= node.high
    )


def find_any_overlap(root, q_low, q_high):
    if q_high < q_low:
        raise ValueError("invalid query interval")

    node = root
    while node is not None:
        if overlaps(node, q_low, q_high):
            return node

        if (
            node.left is not None
            and node.left.max_high >= q_low
        ):
            node = node.left
        else:
            node = node.right

    return None
~~~

With a balanced tree, finding an intersecting interval takes O(log n) time along the path. max_high allows skipping the left subtree when all intervals there end before q_low.

Example:

~~~python
root = IntervalNode(20, 24, "interval-root")
root.left = IntervalNode(10, 18, "interval-left")
pull_interval(root)

match = find_any_overlap(root, 15, 19)
assert match.interval_id == "interval-left"
~~~

The interval at root starts at 20 and thus does not intersect [15, 19]. The left subtree has max_high = 18 >= 15, so we go left and find [10, 18].

### 11.3. Updating max_high after changes

The pull operation:

~~~python
def pull_interval(node):
    left_max = (
        node.left.max_high
        if node.left is not None
        else float("-inf")
    )
    right_max = (
        node.right.max_high
        if node.right is not None
        else float("-inf")
    )

    node.max_high = max(
        node.high,
        left_max,
        right_max,
    )
~~~

An interval node can be declared as:

~~~python
class IntervalNode:
    def __init__(self, low, high, interval_id):
        if high < low:
            raise ValueError("invalid interval")

        self.low = low
        self.high = high
        self.interval_id = interval_id
        self.left = None
        self.right = None
        self.max_high = high
~~~

The BST key should be the pair (low, interval_id), since multiple intervals can share the same low. interval_id is a stable tie-breaker to form a total order.

After insert/delete, update max_high from the modified node up to its ancestors. After rotation, pull the old node first, then the new root, following the rule in section 7.

If an interval has its low or high modified or is moved to another node, both the BST key and max_high must be updated. Changing high only requires updating metadata along the path upward; changing low can violate BST ordering, so it requires deleting and reinserting under the new key.

## 12. Augmented trees in AVL and Red-Black Trees

Metadata is an additional layer of information; it does not replace the balancing mechanism.

### 12.1. AVL

AVL maintains the height difference of the two subtrees of each node within a small bound. An augmented AVL node can simultaneously store:

- height to check balance.
- size for rank/select.
- total for sum queries.
- max_high if storing intervals.

After insert/delete:

1. Update subtree links.
2. Pull the current node.
3. Compute the balance factor.
4. If needed, perform a single or double rotation.
5. Each rotation pulls nodes in the order of the new structure.
6. Continue up to ancestors.

AVL height is O(log n), so updating O(1) metadata along the path has total cost O(log n).

### 12.2. Red-Black Tree

A Red-Black Tree uses red/black colors and coloring rules to guarantee O(log n) height. An augmented tree can store the same kinds of metadata as AVL.

During insert/delete operations:

- Recoloring does not alter size/sum/min/max/max_high if the metadata depends only on elements in the subtree.
- Rotations change parent-child relationships, so rotated nodes must be pulled.
- If metadata depends on color, such as the number of black nodes on a path, recoloring must also update the relevant metadata.

### 12.3. Do not confuse metadata with balancing information

height or balance factor is information serving the AVL structure. subtree size, sum, min/max, and max_high are metadata serving queries.

They can coexist in the same node, but each field has its own formula and update conditions. One pull can update all of them if each calculation costs O(1).

## 13. Complexity analysis

Let:

- n be the number of nodes.
- h be the tree height.
- C_pull be the cost of recomputing metadata for one node.

If C_pull = O(1), updating metadata along a path from a modified node to the root takes O(h).

| Operation | Unbalanced BST | Balanced tree (AVL/Red-Black) |
| --- | --- | --- |
| Search by key | O(h), worst-case O(n) | O(log n) |
| Insert + metadata update | O(h) | O(log n) |
| Delete + metadata update | O(h) | O(log n) |
| Pull one node | O(1) if formula is local | O(1) if formula is local |
| One rotation and pulling affected nodes | O(1) | O(1) |
| Rank/select with subtree size | O(h) | O(log n) |
| Prefix aggregate by key | O(h) | O(log n) |

### 13.1. Cost depends on the combination operation

The bounds above assume metadata can be recomputed in O(1). If a pull has to concatenate two long lists or scan the entire subtree, C_pull can be larger than O(1), and the total update cost scales as:

~~~text
O(h * C_pull)
~~~

With fixed-size metadata like size, sum, min, max, or max_high, C_pull is usually O(1).

### 13.2. Number of pulls after rotation

A single rotation changes the structure of two main nodes. We pull the old node first (which now sits lower), then pull the new root. Thus the metadata cost of one rotation is O(1) if each pull is O(1).

A double rotation consists of two single rotations, so it is still O(1) pulls. Updating the entire insert/delete path in a balanced tree remains O(log n).

### 13.3. Memory

Each fixed-size metadata field adds O(1) memory per node, for O(n) total. Storing a large data structure like a list of every element in the subtree can increase memory to O(n log n) or O(n²), depending on copying and sharing.

## 14. Validating metadata invariants

Do not only check that keys remain sorted. A tree can have valid ordering while size, sum, or height is already wrong after a rotation.

A validator should reconstruct metadata from leaves to root and compare against stored values.

### 14.1. Validator for AVL with size, total, and height

~~~python
def validate_augmented_avl(root):
    def visit(node):
        if node is None:
            return 0, 0, 0, None, None

        left_height, left_size, left_total, left_min, left_max = (
            visit(node.left)
        )
        right_height, right_size, right_total, right_min, right_max = (
            visit(node.right)
        )

        if left_max is not None:
            assert left_max < node.key
        if right_min is not None:
            assert node.key < right_min

        expected_height = 1 + max(left_height, right_height)
        expected_size = 1 + left_size + right_size
        expected_total = left_total + node.value + right_total

        assert node.height == expected_height
        assert node.size == expected_size
        assert node.total == expected_total
        assert abs(left_height - right_height) <= 1

        subtree_min = (
            left_min if left_min is not None else node.key
        )
        subtree_max = (
            right_max if right_max is not None else node.key
        )

        return (
            expected_height,
            expected_size,
            expected_total,
            subtree_min,
            subtree_max,
        )

    visit(root)
    return True
~~~

The validator assumes unique keys, addable numeric values, and that the tree must satisfy the AVL invariant. It visits each node once, taking O(n) time and O(h) recursion stack.

### 14.2. Checking after rotation

~~~python
root = Node(3, 30)
root.left = Node(2, 20)
root.left.left = Node(1, 10)

pull(root.left.left)
pull(root.left)
pull(root)

root = rotate_right(root)

assert root.key == 2
assert root.size == 3
assert root.total == 60
assert root.left.key == 1
assert root.right.key == 3
~~~

After right rotation, the new root is 2. The total sum and node count of the entire rotated region remain unchanged, while the metadata of the two nodes are pulled in the proper order.

### 14.3. Checking rank and select

Suppose the insert function in section 8 is used to build an AVL tree:

~~~python
root = None
for key in (8, 3, 12, 1, 6, 10, 14):
    root = insert(root, key, key)

assert validate_augmented_avl(root)
assert select(root, 1).key == 1
assert select(root, 4).key == 8
assert select(root, 7).key == 14
assert select(root, 8) is None
assert rank(root, 10) == 4
assert rank(root, 11) == 5

root = delete(root, 3)
assert validate_augmented_avl(root)
assert select(root, 1).key == 1
assert select(root, 3).key == 8
assert rank(root, 10) == 3
~~~

In the example, value equals key, so the sum on [10, 15) is 10 + 12 + 14 = 36:

~~~python
assert range_total(root, 10, 15) == 36
~~~

## 15. Design workflow for an augmented tree

When adding metadata to a BST/AVL/Red-Black tree, you can follow this workflow:

1. Identify the new query to be answered.
2. Determine the minimal metadata sufficient to answer the query.
3. Write the metadata formula from the two subtrees and node data.
4. Define base values for an empty tree.
5. Check whether the computation is O(1).
6. Identify operations that change metadata: insert, delete, value update, rotate, split/join.
7. Write a single pull function to recompute all metadata fields.
8. Call pull bottom-up after changing links.
9. In rotations, pull the lower node first, then the new root.
10. Write a validator that reconstructs metadata independently from structure.

A good metadata design makes update rules clear. If each operation has separate snippets modifying metadata in ad-hoc ways, the risk of missing a field or updating in the wrong order increases.

## 16. Common mistakes

1. **Forgetting to update metadata on the path to the root:** the tree maintains valid key order, but rank/sum queries return wrong results.
2. **Pulling parent before child:** the parent reads stale child metadata.
3. **Pulling the new root before the old node after rotation:** the new root reads wrong metadata from its new child.
4. **Updating only level 0 of the tree:** ancestor nodes can retain old size/total.
5. **Deleting a node with two children but forgetting the successor path:** metadata at the successor's old location is not updated.
6. **Assuming all metadata stays unchanged after rotation:** height or shape-dependent metadata can change.
7. **Assuming metadata is always O(1):** the combination operation must be analyzed separately.
8. **Using a non-associative combination operation while expecting results not to change under rotation:** changing grouping can change the result.
9. **Confusing inorder order with commutative combination:** string or matrix operations may not be commutative.
10. **Not defining empty-tree values:** min/max and combine can break at nodes missing a child.
11. **Forgetting duplicate-key policy:** subtree size may count nodes when queries expect record counts.
12. **Using 0-based select while code uses 1-based indexing:** off-by-one position error.
13. **Using max endpoint with the wrong interval type:** closed and half-open intervals have different overlap conditions.
14. **Updating interval low in place:** can break BST ordering; delete and reinsert instead.
15. **Checking only BST order:** fails to detect corrupted metadata or AVL imbalance.
16. **Not updating color-dependent metadata when recoloring:** if metadata counts colors/black height, recoloring changes it too.

## 17. Practice exercises

**Question 1.** What is an augmented tree?

**Question 2.** State the subtree size formula.

**Question 3.** Why is pull usually called bottom-up?

**Question 4.** For subtree sum, what is the base value of an empty tree?

**Question 5.** After a right rotation at x, why must x be pulled first and then y?

**Question 6.** What metadata usually stays unchanged at the root of a rotated region if it depends only on the set of elements in the subtree?

**Question 7.** Why might height need to be updated at ancestors after a rotation?

**Question 8.** In an order-statistic tree, what quantity at each node does select(k) compare k against?

**Question 9.** What does rank(key) return in this lesson?

**Question 10.** If multiple records with the same key are allowed, how should the size formula change when each node stores count?

**Question 11.** Why does an interval tree store max_high?

**Question 12.** For closed interval [low, high] and query [q_low, q_high], what is the intersection condition?

**Question 13.** If an interval's low changes, why might the node have to be deleted and reinserted?

**Question 14.** Does recoloring in a red-black tree change subtree sum?

**Question 15.** What condition enables updating metadata in O(1) at a node?

**Question 16.** If pull takes O(s) where s is subtree size, what bound can updating a path of height h reach?

**Question 17.** Why must a validator reconstruct metadata instead of just reading existing fields?

<details>
<summary>Answer hints</summary>

1. A tree that stores additional metadata at nodes, derived from the node and its subtrees to support efficient queries.
2. size(x) = size(left) + 1 + size(right), with size(null)=0.
3. Because a parent's metadata depends on its children's metadata; children must be valid before pulling the parent.
4. 0.
5. After right rotation, x is the new right child of y; pulling y needs to read x's updated metadata.
6. size, sum, min/max, or inorder combinations if element ordering in the rotated region is preserved.
7. Height depends on subtree shape; rotation changes subtree heights.
8. size of the left subtree.
9. The number of keys smaller than key; key need not exist.
10. size(x) = size(left) + count(x) + size(right).
11. To tell whether a subtree can contain an interval ending late enough to intersect the query, enabling branch pruning.
12. low <= q_high and q_low <= high.
13. low is a BST key component; modifying it in place can violate tree ordering.
14. No, if subtree sum depends only on values and the structure holding elements; recoloring does not change values.
15. Metadata must be computable from the two children's metadata and the node's data using a fixed number of operations.
16. O(h * C_pull); if pull takes O(s), the total can be much larger and can reach O(n) or higher depending on recomputed subtrees.
17. To detect stale or wrong values; re-reading current fields does not prove they match the structure.

</details>

## Summary

An augmented tree stores metadata at each node following a local invariant: a node's metadata is computed from its two subtrees' metadata and the node's data. The pull operation should cost O(1) and be called bottom-up after insertion, deletion, or value changes.

When rotating, update the lower-lying old node first, then the new root. Content-based metadata like size, sum, and min/max typically preserve the aggregate across the entire rotated region; shape-dependent metadata like height can change and must propagate updates to ancestors. Subtree size supports rank/select, and max endpoint supports interval trees. With a balanced tree and O(1) pull, update operations stay O(log n); an independent validator catches corrupted metadata that plain BST order checks cannot see.
