# Four Imbalance Cases When Inserting Into an AVL Tree

## 1. Why Does an AVL Tree Need Rotations After Insertion?

A **Binary Search Tree (BST)** stores keys in order: smaller keys go to the left branch, and larger keys go to the right branch according to the chosen comparison rule. If keys 10, 20, 30 are inserted sequentially into a plain BST, the tree can become a right-leaning path:

~~~text
10
  \
   20
     \
      30
~~~

Searching then has to traverse many nodes; with n keys, height can grow to n−1 edges and search/insert/delete can take O(n). An **AVL tree** keeps the BST height-balanced so height stays O(log n). After insertion, if a node becomes unbalanced, AVL repairs the shape using **rotations**.

The four classic imbalance cases on insertion are:

- **LL (Left-Left):** inserting into the left branch of the left child.
- **RR (Right-Right):** inserting into the right branch of the right child.
- **LR (Left-Right):** inserting into the right branch of the left child.
- **RL (Right-Left):** inserting into the left branch of the right child.

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, we study data structures such as arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; focusing on **invariants, operations, and time/space complexity** to select the right structure. This lesson in the **Balanced Search Trees** chapter focuses on recognizing the four patterns and choosing the right rotation to restore the AVL invariant after insertion.

After this lesson, you can:

1. State the BST invariant and the AVL balance condition.
2. Compute height and **balance factor (BF)** under a consistent convention.
3. Identify LL, RR, LR, and RL from the insertion path.
4. Perform right rotation, left rotation, double rotations, and parent/child link updates accurately.
5. Trace height updates from the newly inserted node up to the root.
6. Explain why AVL insertion takes O(log n) time.
7. Write and test rotation functions along with basic insertion.

## 2. Two Invariants Must Hold Simultaneously

An AVL tree is a **self-balancing BST**. Every node must obey two sets of conditions.

### 2.1. BST Ordering Invariant

For a node with key k:

- Every key in the left subtree must be less than k.
- Every key in the right subtree must be greater than k.
- The duplicate-key policy must be clearly specified; for example, this lesson **disallows duplicate keys**.

This condition applies to the **entire subtree**, not just the two direct children. If a node 25 sits in the left subtree of 30, 25 must still be less than 30, even if it lies many levels deeper.

### 2.2. AVL Balance Invariant

For every node v, the heights of the left and right subtrees differ by at most 1:

\[
\boxed{|height(v.left)-height(v.right)|\le1.}
\]

If this condition holds at **every node**, the tree is an AVL tree.

### 2.3. Height Convention in This Lesson

We measure height by the **number of edges**:

- An empty tree has height −1.
- A leaf node has height 0.
- A node with children has height \(1+\max(h_L,h_R)\).

\[
height(v)=1+\max(height(v.left),height(v.right)).
\]

Under this convention, a leaf node has two empty subtrees, so:

\[
height(leaf)=1+\max(-1,-1)=0.
\]

This convention keeps the rotation formulas and code below consistent. Some references assign height=0 to an empty tree and height=1 to a leaf; values shift by 1, but **the balance rule and shapes stay unchanged**.

## 3. Balance Factor: Tool for Detecting Imbalance

In this lesson, the **balance factor** of node v is defined as:

\[
\boxed{BF(v)=height(v.left)-height(v.right).}
\]

Therefore:

| BF | Meaning |
| ---: | --- |
| +1 | Left subtree is taller by 1 |
| 0 | Both subtrees have equal height |
| −1 | Right subtree is taller by 1 |
| +2 | Excessively left-heavy, needs repair |
| −2 | Excessively right-heavy, needs repair |

A node satisfies AVL when:

\[
BF(v)\in\{-1,0,+1\}.
\]

**Sign caution:** Some references use \(BF=height(right)-height(left)\), flipping all signs. Never take the sign table from one convention and apply it to code using the other convention.

### 3.1. Example of Reading BF

~~~text
       30
      /
     20
    /
   10
~~~

At node 30, the left subtree has height 1 and the empty right subtree has height −1:

\[
BF(30)=1-(-1)=+2.
\]

Node 30 is left-unbalanced. Yet to pick a single or double rotation, we must look at **the direction of the taller child branch**, namely node 20 and the path beyond it.

## 4. Identifying the Pattern from the Insertion Path

Suppose the tree is an AVL tree before insertion. When inserting a new key by BST rules, only nodes along the path from the insertion site back to the root can change height.

Let z be the **first lowest unbalanced ancestor** encountered when walking from the newly inserted node back up toward the root. Let:

- y be the child of z on the path toward the new key.
- x be the child of y next along the path toward the new key.

The directions of the two edges z→y and y→x determine the case:

| z→y | y→x | Case | Fix |
| --- | --- | --- | --- |
| Left | Left | **LL** | Right-rotate at z |
| Right | Right | **RR** | Left-rotate at z |
| Left | Right | **LR** | Left-rotate at y, then right-rotate at z |
| Right | Left | **RL** | Right-rotate at y, then left-rotate at z |

~~~text
Path from z to insertion site:

LL: z -> left  -> left
RR: z -> right -> right
LR: z -> left  -> right
RL: z -> right -> left
~~~

The names reflect **two consecutive turns**, not key magnitudes measured in some independent way.

## 5. LL Case — Left-Left

### 5.1. How LL Arises

Insert keys in the order **30, 20, 10**:

~~~text
After inserting 30:
    30

After inserting 20:
    30
   /
  20

After inserting 10:
      30  <- BF = +2
     /
    20
   /
  10
~~~

The new key 10 goes left from 30 (to 20), then continues left (to 10). This is the **LL** pattern.

### 5.2. Right Rotation at z

Let z = 30 and y = 20. We right-rotate around z:

~~~text
Before:
        z(30)
        /
      y(20)
      /
    x(10)

Right-rotate at z:

       y(20)
       /   \
    x(10)  z(30)
~~~

Node y rises to become the root of the tree region; z becomes the right child of y. If y has a right subtree T2, T2 moves to become the **left subtree of z**:

~~~text
Before:
          z
         /
        y
       / \
      T1 T2

After:
          y
         / \
        T1  z
           /
          T2
~~~

BST order is preserved because:

\[
T1<y<T2<z
\]

under the appropriate key boundaries; keys in T2 originally lay between y and z, so after rotation they still reside in the left subtree of z.

### 5.3. Result

~~~text
       20
      /  \
    10    30
~~~

- BST order: 10 < 20 < 30.
- BF of 20 = 0.
- BF of 10 and 30 = 0.
- Overall tree height decreases from 2 edges to 1 edge.

**LL rule: one right rotation at z.**

## 6. RR Case — Right-Right

### 6.1. How RR Arises

Insert keys **10, 20, 30**:

~~~text
After inserting 10:
    10

After inserting 20:
    10
      \
       20

After inserting 30:
    10  <- BF = -2
      \
       20
         \
          30
~~~

The path from z=10 goes right then right, so this is **RR**.

### 6.2. Left Rotation at z

~~~text
Before:
    z(10)
       \
       y(20)
          \
          x(30)

Left-rotate at z:

       y(20)
       /   \
    z(10)  x(30)
~~~

If y has a left subtree T2, T2 moves to become the **right subtree of z**:

~~~text
Before:
    z
     \
      y
     / \
    T2 T3

After:
       y
      / \
     z  T3
      \
      T2
~~~

T2 was greater than z yet less than y; after rotation it sits to the right of z and to the left of y, preserving BST order.

### 6.3. Result

~~~text
       20
      /  \
    10    30
~~~

**RR rule: one left rotation at z.** This case is symmetric to LL.

## 7. LR Case — Left-Right

### 7.1. How LR Arises

Insert keys **30, 10, 20**:

~~~text
After inserting 30:
    30

After inserting 10:
    30
   /
  10

After inserting 20:
      30  <- BF = +2
     /
    10
      \
       20
~~~

The path from z=30 goes left to y=10, then turns right to x=20. This is **LR**. Rotating right immediately at 30 will not resolve the shape properly; x must be brought into the middle first.

### 7.2. Step 1: Left Rotation at y

~~~text
Before:
      z(30)
     /
   y(10)
      \
       x(20)

Left-rotate at y:

      z(30)
     /
   x(20)
   /
 y(10)
~~~

After this step, the region becomes an LL pattern at z.

### 7.3. Step 2: Right Rotation at z

~~~text
       x(20)
       /   \
    y(10)  z(30)
~~~

Node x becomes the root of the tree region, y is its left child, and z is its right child. BST order 10 < 20 < 30 is preserved.

### 7.4. General LR Case with Subtrees T1, T2, T3, T4

~~~text
Before:
             z
            /
           y
          / \
         T1  x
            / \
           T2 T3

After two rotations:
             x
           /   \
          y     z
         / \   / \
        T1 T2 T3 T4
~~~

The subtrees keep their exact key intervals:

\[
T1<y<T2<x<T3<z<T4.
\]

Here the symbols denote ordering boundaries, not a requirement that every key in each subtree be a single value.

**LR rule: left-rotate at y, then right-rotate at z.**

## 8. RL Case — Right-Left

### 8.1. How RL Arises

Insert keys **10, 30, 20**:

~~~text
After inserting 10:
    10

After inserting 30:
    10
      \
       30

After inserting 20:
    10  <- BF = -2
      \
       30
      /
     20
~~~

From z=10, go right to y=30, then turn left to x=20. This is **RL**.

### 8.2. Step 1: Right Rotation at y

~~~text
Before:
    z(10)
       \
       y(30)
       /
      x(20)

Right-rotate at y:

    z(10)
       \
       x(20)
          \
          y(30)
~~~

Now we have an RR pattern at z.

### 8.3. Step 2: Left Rotation at z

~~~text
       x(20)
       /   \
    z(10)  y(30)
~~~

Node x rises to the middle, z becomes the left child, and y becomes the right child. BST order is preserved.

### 8.4. General RL Case

~~~text
Before:
       z
        \
         y
        / \
       x   T4
      / \
     T2 T3

After:
         x
       /   \
      z     y
     / \   / \
    T1 T2 T3 T4
~~~

Here z has left subtree T1 and y has right subtree T4; after rotation, subtrees T2 and T3 move to positions preserving the exact order:

\[
T1<z<T2<x<T3<y<T4.
\]

**RL rule: right-rotate at y, then left-rotate at z.**

## 9. Summary Table of the Four Cases

Under the convention \(BF=height(left)-height(right)\):

| Case | Sign at z | Insertion path | Action |
| --- | --- | --- | --- |
| **LL** | BF(z) = +2, left branch heavy | Left → left | Right-rotate(z) |
| **RR** | BF(z) = −2, right branch heavy | Right → right | Left-rotate(z) |
| **LR** | BF(z) = +2, left branch heavy but left child leans right | Left → right | Left-rotate(y), right-rotate(z) |
| **RL** | BF(z) = −2, right branch heavy but right child leans left | Right → left | Right-rotate(y), left-rotate(z) |

A short mnemonic:

~~~text
Two same directions (LL, RR)     -> single rotation.
Two opposite directions (LR, RL) -> double rotation.

LL: right at z
RR: left at z
LR: left at y, then right at z
RL: right at y, then left at z
~~~

## 10. Insertion Procedure and Finding the First Unbalanced Node

Assume the initial tree is an AVL tree and the new key does not duplicate an existing key. Insertion procedure:

1. **Descend as in a BST:** compare the new key with the current key, going left if smaller, right if larger.
2. **Insert at an empty slot:** create a new leaf node.
3. **Walk back up to the root:** update the height of each node along the path.
4. **Check BF:** if BF is outside −1..+1, that node is unbalanced.
5. **Inspect the insertion path:** identify LL, RR, LR, or RL and rotate at the right node.
6. **Reattach the tree:** the new subtree root after rotation must be attached back to the old parent; if rotated at the tree root, update root.

### 10.1. Why Can Only the Path from the New Node to the Root Change?

Inserting a leaf does not modify subtrees outside the ancestor path of the insertion site. Height can only increase at:

~~~text
          root
           |
           A
           |
           B
           |
        parent
           |
        new leaf
~~~

Therefore, there is no need to scan the entire tree after every insertion. We update from the new leaf's parent upward, stopping when we reach the root or when we know the subtree height no longer increases.

### 10.2. The First Unbalanced Node

Walking upward from the newly inserted node, **z is the first lowest ancestor with |BF(z)| = 2**. This is the first unbalanced node encountered on the way up. We identify y as the child of z on the insertion path and x as the child of y on the insertion path.

For **insertion** into a valid AVL tree, handling the case at z restores the height of the subtree rooted at z back to its height **before the latest insertion**. Hence ancestors above it experience no further height increase from this branch; only one rebalancing at the first node z is needed.

This is an important contrast with **deletion** in AVL: after deletion and rotation, subtree height may continue decreasing, so rebalancing may need to continue at multiple higher ancestors. This lesson focuses on **insertion**.

### 10.3. Child BF Sign Helps Select the Rotation

Under the convention BF = height(left) − height(right):

- If BF(z) = +2, y = z.left. If y leans left or is balanced in general-purpose handling, right-rotate; if y leans right, perform LR double rotation.
- If BF(z) = −2, y = z.right. If y leans right or is balanced in general-purpose handling, left-rotate; if y leans left, perform RL double rotation.

In **AVL insertion**, at the first unbalanced node, BF(y) is non-zero: the height of subtree y increased due to the branch containing the new key. Thus LL/LR can be distinguished by positive/negative sign, and RR/RL similarly. When writing a shared helper for **deletion**, the BF(y)=0 case must be handled explicitly.

## 11. Updating Height on Rotation

Rotations change node positions without creating or deleting keys. After reattaching pointers, the height field must be updated.

### 11.1. Right Rotation

Before:

~~~text
          z
         /
        y
       / \
      T1 T2
~~~

After:

~~~text
          y
         / \
        T1  z
           /
          T2
~~~

Steps:

1. Save y = z.left.
2. Save T2 = y.right.
3. Attach y.right = z.
4. Attach z.left = T2.
5. Update height(z) first.
6. Update height(y) second.
7. Return y as the new subtree root.

**Why update z first?** After rotation, z is the lower node. The new height of y depends on the heights of y's new children, one of which is z. If y is updated first, its value may rely on a stale height(z).

### 11.2. Left Rotation

Symmetric to right rotation:

~~~text
Before:
    z
     \
      y
     / \
    T2 T3

After:
       y
      / \
     z  T3
      \
      T2
~~~

Steps:

1. Save y = z.right.
2. Save T2 = y.left.
3. Attach y.left = z.
4. Attach z.right = T2.
5. Update height(z) first.
6. Update height(y) second.
7. Return y.

### 11.3. Double Rotation Is Not Key Swapping

LR and RL are **two consecutive pointer rotations**. We do not swap keys between nodes; each node retains its own key. This is crucial if nodes also carry payloads, IDs, or external references.

## 12. Python: Implementing AVL with the Four Insertion Cases

The code below uses empty-tree height = −1, leaf = 0, and **disallows duplicate keys**. Each rotation returns the **new subtree root**; recursive calls must capture that return value to reattach the tree properly.

~~~python
class AVLNode:
    def __init__(self, key):
        self.key = key
        self.left = None
        self.right = None
        self.height = 0  # A new node is a leaf.


def node_height(node):
    return -1 if node is None else node.height


def update_height(node):
    node.height = 1 + max(
        node_height(node.left),
        node_height(node.right),
    )


def balance_factor(node):
    if node is None:
        return 0
    return node_height(node.left) - node_height(node.right)


def rotate_right(z):
    y = z.left
    if y is None:
        raise ValueError("right rotation requires a left child")
    t2 = y.right

    y.right = z
    z.left = t2

    update_height(z)  # Lower node updates first.
    update_height(y)
    return y


def rotate_left(z):
    y = z.right
    if y is None:
        raise ValueError("left rotation requires a right child")
    t2 = y.left

    y.left = z
    z.right = t2

    update_height(z)
    update_height(y)
    return y


def avl_insert(root, key):
    if root is None:
        return AVLNode(key)

    if key < root.key:
        root.left = avl_insert(root.left, key)
    elif key > root.key:
        root.right = avl_insert(root.right, key)
    else:
        raise ValueError("duplicate keys are not allowed")

    update_height(root)
    bf = balance_factor(root)

    # LL: left-heavy and new key lies to the left of left child.
    if bf > 1 and key < root.left.key:
        return rotate_right(root)

    # RR: right-heavy and new key lies to the right of right child.
    if bf < -1 and key > root.right.key:
        return rotate_left(root)

    # LR: left-heavy, new key lies to the right of left child.
    if bf > 1 and key > root.left.key:
        root.left = rotate_left(root.left)
        return rotate_right(root)

    # RL: right-heavy, new key lies to the left of right child.
    if bf < -1 and key < root.right.key:
        root.right = rotate_right(root.right)
        return rotate_left(root)

    return root
~~~

### 12.1. Why Must root Be Reassigned?

For example:

~~~python
root = avl_insert(root, 30)
root = avl_insert(root, 20)
root = avl_insert(root, 10)
~~~

After inserting 10, right rotation makes 20 the new root. If you write **avl_insert(root, 10)** and discard the return value, the outer root variable still points to the old node 30. The tree can lose the new root in the application's reference management.

Likewise, in recursion, **root.left = ...** or **root.right = ...** is how the rotated subtree's new root is reattached.

### 12.2. Why Omit parent Pointers in the Example?

To keep the focus on the four rotation patterns, AVLNode has no parent link. The recursive function returns the new subtree root to its calling parent. In an implementation with parent pointers, each rotation must also update:

- The link from the old parent to the new subtree root.
- The parent of the new root.
- The parent of the demoted node.
- The parent of the middle subtree T2 if it exists.

Forgetting any one of those links may keep the local diagram looking fine while breaking upward traversal or creating inconsistent parent pointers.

## 13. Testing the Four Insertion Cases

Each sequence below starts from an empty tree. We insert exactly three keys to create the simplest unbalanced shape:

~~~python
def inorder(root):
    if root is None:
        return []
    return inorder(root.left) + [root.key] + inorder(root.right)


def build_avl(values):
    root = None
    for value in values:
        root = avl_insert(root, value)
    return root


ll_root = build_avl([30, 20, 10])
rr_root = build_avl([10, 20, 30])
lr_root = build_avl([30, 10, 20])
rl_root = build_avl([10, 30, 20])

for tree in (ll_root, rr_root, lr_root, rl_root):
    assert tree.key == 20
    assert tree.left.key == 10
    assert tree.right.key == 30
    assert tree.height == 1
    assert inorder(tree) == [10, 20, 30]
~~~

All four sequences produce the same final tree:

~~~text
       20
      /  \
    10    30
~~~

However, **the path creating the imbalance differs**, so the order and type of rotations must match the pattern. A correct final result on three-node examples is not enough to prove the rotation functions work on trees with non-empty subtrees T1..T4; further testing is needed in section 15.

## 14. Validating BST and AVL Invariants

We need to check simultaneously:

1. Keys in the tree satisfy BST ordering.
2. The height field stored in each node matches the actual structure.
3. The BF of every node is in −1, 0, +1.

~~~python
def validate_avl(root):
    def visit(node, lower, upper):
        if node is None:
            return -1

        if lower is not None and not lower < node.key:
            raise AssertionError("BST lower bound violated")
        if upper is not None and not node.key < upper:
            raise AssertionError("BST upper bound violated")

        left_h = visit(node.left, lower, node.key)
        right_h = visit(node.right, node.key, upper)
        actual_h = 1 + max(left_h, right_h)

        if node.height != actual_h:
            raise AssertionError("stored height is incorrect")
        if abs(left_h - right_h) > 1:
            raise AssertionError("AVL balance violated")
        return actual_h

    return visit(root, None, None)


for tree in (ll_root, rr_root, lr_root, rl_root):
    assert validate_avl(tree) == 1
~~~

The function uses **lower/upper bounds** to check ordering across the whole tree. Comparing a parent only with its two direct children is insufficient: a node deep inside the left subtree could still be larger than an ancestor higher up, making the BST invalid even when every direct parent–child pair looks fine.

With n nodes, validate visits each node once, taking **O(n) time** and O(h) recursion space. It is suitable for testing and debugging; there is no need to run it over the entire tree after every insertion in an optimized system if the operations already guarantee the invariants.

## 15. Testing Rotations with Intermediate Subtrees

Three-key examples do not cover cases where **T1, T2, T3, T4** are non-empty subtrees. To be certain rotations do not lose them, test inorder order before and after rotation.

### 15.1. Verifying That Right Rotation Preserves Order

~~~python
#        40
#       /
#     20
#    /  \
#  10   30
#
# Subtrees T1=10, T2=30 and right subtree T4=None
# are preserved when right-rotating at 40 (LL pattern).
z = AVLNode(40)
y = AVLNode(20)
y.left = AVLNode(10)
y.right = AVLNode(30)
z.left = y

before = inorder(z)
rotated = rotate_right(z)
after = inorder(rotated)

assert before == [10, 20, 30, 40]
assert after == before
assert validate_avl(rotated) >= 0
~~~

The example above constructs a node z with BF=+2 in an LL pattern, along with a non-empty subtree T2. It checks that rotation **preserves order** and updates height.

### 15.2. Verifying Left Rotation

~~~python
#        20
#       /  \
#     10    40
#          /  \
#        30    50
#                \
#                 60
z = AVLNode(20)
z.left = AVLNode(10)
y = AVLNode(40)
y.left = AVLNode(30)
y.right = AVLNode(50)
y.right.right = AVLNode(60)
z.right = y

before = inorder(z)
rotated = rotate_left(z)
after = inorder(rotated)

assert before == [10, 20, 30, 40, 50, 60]
assert after == before
assert validate_avl(rotated) >= 0
~~~

### 15.3. Testing Long Insertion Sequences

~~~python
def check_sequence(values):
    root = None
    for value in values:
        root = avl_insert(root, value)
        validate_avl(root)
    return root


ascending = check_sequence(list(range(100)))
descending = check_sequence(list(range(99, -1, -1)))
mixed = check_sequence([
    50, 20, 80, 10, 30, 70, 90, 25, 27, 26,
    60, 65, 64, 63, 62, 61, 5, 4, 3, 2, 1
])

assert len(inorder(ascending)) == 100
assert len(inorder(descending)) == 100
assert len(inorder(mixed)) == 21
~~~

Ascending or descending insertions are inputs that easily turn a plain BST into a chain. AVL must maintain logarithmic height and valid inorder order after **every single insertion**, not merely after all insertions finish.

## 16. Why Is AVL Height O(log n)?

The AVL balance condition bounds the height difference between the two subtrees at every node. To attain maximum height h with the fewest nodes, a node can have:

- One subtree of height h−1.
- The other subtree of minimum height h−2.

If \(N(h)\) is the minimum number of nodes in an AVL tree of height h (counting edges), we have:

\[
N(-1)=0,\qquad N(0)=1,
\]

\[
\boxed{N(h)=1+N(h-1)+N(h-2).}
\]

This is a Fibonacci-like recurrence. The sequence grows exponentially with h, so the node count n must grow at least exponentially as h increases:

\[
n\ge N(h)\quad\Longrightarrow\quad h=O(\log n).
\]

This result explains why search and insertion operations following a path from root downward or leaf upward take a logarithmic number of steps.

### 16.1. Illustrating the Minimum Node Sequence

| Height h (edges) | Minimum N(h) |
| ---: | ---: |
| −1 | 0 |
| 0 | 1 |
| 1 | 2 |
| 2 | 4 |
| 3 | 7 |
| 4 | 12 |
| 5 | 20 |
| 6 | 33 |

An AVL tree 6 edges tall requires at least 33 nodes. If a tree has 33 nodes and exceeds this height, at least one node has violated the balance condition.

## 17. Complexity of AVL Insertion

Let n be the number of nodes and h be the AVL height. We have h = O(log n).

| Step | Cost | Reason |
| --- | --- | --- |
| Find insertion position | O(h) = O(log n) | Follows one BST path |
| Create leaf node | O(1) | Allocate and initialize one node |
| Update height along return path | O(h) | Each ancestor is processed once |
| Check BF at each ancestor | O(1) per node | Reads two height fields |
| Single rotation | O(1) | Changes a fixed number of links |
| Double rotation | O(1) | Two single rotations |
| Total insertion | **O(log n)** | Search and update along an O(log n)-tall path |
| Recursion stack space | O(log n) | Call depth follows tree height |

In a single **AVL insertion**, rebalancing is only needed at the **first unbalanced node** from bottom to top; a single or double rotation uses at most two primitive rotations. Height updates may continue along the return path, but the rebalanced subtree's height no longer grows beyond its pre-insertion height, so no new imbalance arises at higher ancestors.

### 17.1. Comparison with Plain BST

| Structure | Search | Insert | Worst-case height |
| --- | --- | --- | --- |
| Unbalanced BST | O(h), worst O(n) | O(h), worst O(n) | n−1 |
| AVL | O(log n) | O(log n) | O(log n) |

In exchange, AVL must store **height or balance factor**, perform rotations, and update metadata. If an application performs very frequent lookups and wants tight height, AVL is a good fit. If updates are frequent and a different balance trade-off is acceptable, other self-balancing trees may be considered based on requirements.

## 18. Common Mistakes When Rotating in AVL

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Mixing up BF sign | Selects wrong rotation case | Write BF = left − right clearly at top of code |
| Left-rotating on LL | Tree stays skewed or order breaks | LL uses right rotation at z |
| Right-rotating on RR | Tree stays skewed or order breaks | RR uses left rotation at z |
| Only right-rotating once on LR | Middle node fails to rise into place | Left-rotate at y then right-rotate at z |
| Only left-rotating once on RL | Middle node fails to rise into place | Right-rotate at y then left-rotate at z |
| Dropping subtree T2 | Loses nodes or breaks BST | Save T2 before modifying links |
| Updating new root's height before old node's | Height uses stale data | Update demoted node first |
| Not reassigning subtree root | Loses new root after rotation | Rotation returns new root, caller reassigns |
| Not attaching new root to old parent | Tree splits into disconnected parts | Update parent link or assign from recursion |
| Comparing only parent with direct children | Can miss BST errors deeper down | Validate with global lower/upper bounds |
| Forgetting duplicate keys | Insertion behavior undefined | Explicitly specify reject, count, or bucket |
| Using insertion logic for deletion | May miss ancestors needing balance | AVL deletion has its own update/rotation rules |

### 18.1. Subtree T2 Is the Easiest Part to Lose

In a right rotation, T2 sits between y and z. After y rises to root, T2 must become the **left child of z**. In a left rotation, T2 becomes the **right child of z**. Never overwrite before saving the reference to T2.

~~~text
Right rotation:
    y.right = z
    z.left  = T2

Left rotation:
    y.left  = z
    z.right = T2
~~~

If T2 is dropped, keys in that subtree vanish from the tree; if attached to the wrong side, BST order is violated.

## 19. Choosing the Rotation from BF of z and y

Besides inspecting the path of the new key, we can identify the case from BFs:

Under the convention \(BF=height(left)-height(right)\):

- **BF(z)=+2:** tree is left-heavy.
  - If **BF(y)≥0** in general rotation logic, right-rotate at z.
  - If **BF(y)<0**, left-rotate at y then right-rotate at z.
- **BF(z)=−2:** tree is right-heavy.
  - If **BF(y)≤0** in general rotation logic, left-rotate at z.
  - If **BF(y)>0**, right-rotate at y then left-rotate at z.

During **insertion**, node y along the insertion path typically has non-zero BF at the moment z reaches ±2, so this sign rule correctly identifies LL/RR/LR/RL. The zero-equality condition is noted here to avoid confusion when reading the **AVL deletion** algorithm, where it can occur.

~~~text
If z leans left (BF=+2):
    y = z.left
    BF(y) >= 0 -> Right rotation(z)
    BF(y) <  0 -> Left(y), Right(z)

If z leans right (BF=-2):
    y = z.right
    BF(y) <= 0 -> Left rotation(z)
    BF(y) >  0 -> Right(y), Left(z)
~~~

## 20. Mini Project: Building a Lookup Index with AVL

**Context:** A record-ID management application needs lookups by integer ID. Data arrives in any order—ascending, descending, or random batches. A plain BST risks turning into a chain when inputs are sorted. We use AVL to keep height low.

### 20.1. Functional Requirements

Build an index supporting:

1. **insert(id):** add a unique ID; clearly report if the ID already exists.
2. **contains(id):** look up an ID by BST rules.
3. **inorder():** output IDs in ascending order.
4. **height():** return height by edges, empty tree = −1.
5. **validate():** verify BST order, stored heights, and BF at every node.
6. **report():** return node count, height, rotation counts, and rotation types used.

### 20.2. Invariants

- Each ID appears at most once.
- Every ID in the left subtree is smaller than the node's key; every ID in the right subtree is larger.
- Height of each node equals \(1+\max(h_L,h_R)\).
- For every node, \(|BF|\le1\).
- After each successful insert, the new root is returned and retained.
- Rotations do not lose subtree T2 or alter inorder order.

### 20.3. Test Scenarios

| Scenario | Insertion sequence | Expected outcome |
| --- | --- | --- |
| LL | 30, 20, 10 | Root 20, one right rotation |
| RR | 10, 20, 30 | Root 20, one left rotation |
| LR | 30, 10, 20 | Root 20, left then right rotation |
| RL | 10, 30, 20 | Root 20, right then left rotation |
| Ascending | 1..1000 | Valid AVL after every single insertion |
| Descending | 1000..1 | Valid AVL after every single insertion |
| Mixed | Unsorted sequence | Ascending inorder, all BFs valid |
| Duplicate key | Insert an ID twice | Raise error or return duplicate status per API |

### 20.4. Measure and Explain

For each input sequence, record:

- Number of keys n.
- Final height h.
- Number of single and double rotations.
- Number of key comparisons during insertions.
- Number of nodes checked during validate.

Compare against a plain BST on ascending input. A plain BST can reach h=n−1; AVL keeps h=O(log n). **O(n) validate** is full-tree verification work, not counted as part of standard O(log n) insert cost.

### 20.5. Completion Criteria

The project succeeds when all four cases are triggered accurately, every insertion preserves invariants, inorder stays sorted, duplicates are handled consistently, and measurements demonstrate the difference between a plain BST and AVL on ordered inputs.

## 21. Practice Exercises and Hints

### Exercise 1 — Identifying LL

Insert 40, 25, 10 sequentially into an empty AVL tree. Which node becomes unbalanced first? What rotation is needed?

**Hint:** 40 leans left; left–left path. Right-rotate at 40; new root is 25.

### Exercise 2 — Identifying RR

Insert 5, 15, 27. Identify the case and the root after rebalancing.

**Hint:** Right–right, RR; left-rotate at 5; new root is 15.

### Exercise 3 — Identifying LR

Insert 50, 20, 35. Why is a single right rotation at 50 insufficient? State the order of the two rotations.

**Hint:** Left–right path. Left-rotate at 20 to bring 35 up, then right-rotate at 50.

### Exercise 4 — Identifying RL

Insert 20, 60, 40. Draw the before/after trees and name the two rotations.

**Hint:** Right–left path; right-rotate at 60, then left-rotate at 20. Subtree root is 40.

### Exercise 5 — Computing Balance Factor

A node z has left subtree height 3 and right subtree height 1. Compute BF under this lesson's convention. Does z violate AVL?

**Hint:** BF=3−1=+2; yes, excessively left-heavy.

### Exercise 6 — Confusing BF Conventions

A textbook defines BF = right height − left height. If a node's BF under that textbook is −2, which side is heavy?

**Hint:** Left-heavy. Signs are reversed relative to this lesson's convention.

### Exercise 7 — Right Rotation and Subtree T2

Before right-rotating at z, y=z.left and T2=y.right. After rotation, where does T2 end up?

**Hint:** T2 becomes z.left. You must save T2 before assigning y.right=z.

### Exercise 8 — Left Rotation and Subtree T2

Before left-rotating at z, y=z.right and T2=y.left. After rotation, where does T2 end up?

**Hint:** T2 becomes z.right.

### Exercise 9 — Updating Height

After a right rotation, node z is demoted to become the right child of y. Should height(z) or height(y) be updated first?

**Hint:** Update z first because height(y) depends on the new height(z).

### Exercise 10 — New Root

A rotation at the root returns a new node. If the caller fails to reassign root, what is the risk?

**Hint:** The caller keeps a reference to the old node, which may no longer point to the tree root; part of the tree can become unreachable from the main handle.

### Exercise 11 — Only the Ancestor Path Changes

After inserting a leaf, which nodes can change height? Why not every node in the tree?

**Hint:** Only ancestors along the path from the new leaf's parent up to the root; subtrees off that path do not change.

### Exercise 12 — First Unbalanced Node

Walking back up from the newly inserted leaf, we encounter two nodes with BF=2. Which node is called z for the first repair?

**Hint:** The lower node, i.e., the first ancestor encountered when walking upward from the insertion site.

### Exercise 13 — Full BST Does Not Imply AVL

A BST has every internal node with exactly two children, yet leaves sit at depths 2 and 10. Is it guaranteed to be AVL?

**Hint:** No. Full only describes child count; AVL bounds height difference at each node.

### Exercise 14 — Height Analysis

An AVL tree has 100,000 keys. Does height grow linearly with 100,000? State the asymptotic bound.

**Hint:** No; height is O(log n), because the minimum node count by height grows like the Fibonacci sequence.

### Exercise 15 — Duplicate Keys

Function avl_insert in section 12 raises ValueError on a duplicate key. Why must this policy be defined clearly?

**Hint:** Without clarity, equal keys might be dropped, multi-counted, or placed arbitrarily on one side, affecting the BST invariant and search/delete.

### Exercise 16 — Full-Tree Validation

Why is checking BF only at the root insufficient to conclude a tree is AVL?

**Hint:** A deep subtree below may already be unbalanced even when the root's BF is within −1..1. Every node must be checked.

### Exercise 17 — Double Rotation

Draw subtrees T1, T2, T3, T4 before and after LR. Which subtree moves to become the right subtree of y after rotation?

**Hint:** T2; after LR rotation, y becomes the left child of x and holds T1/T2.

### Exercise 18 — Inserting an Ascending Sequence

Insert 1,2,3,4,5,6 into a plain BST and an AVL tree. Which structure can grow linearly in height, and which maintains logarithmic height?

**Hint:** A plain BST can become a chain; AVL rotates to stay balanced after each insertion.

### Exercise 19 — Testing Invariants

Write tests after every insertion to verify inorder order, stored height, BF of every node, and key count.

**Hint:** Use validate_avl, compare inorder against a sorted sequence, and verify len(inorder(root)) equals the number of unique inserted keys.

### Exercise 20 — Distinguishing Insertion and Deletion

Why does an insertion only need repair at the first unbalanced node, whereas deletion may need further rebalancing at higher ancestors?

**Hint:** After a rotation due to insertion, subtree height is restored to its pre-insertion level; after deletion, subtree height may continue to decrease across multiple levels.

## 22. Checklist and Summary

Before performing a rotation in AVL, check:

1. **Height convention:** is an empty tree −1 or 0?
2. **BF convention:** left−right or right−left?
3. **Node z:** have you found the lowest unbalanced ancestor?
4. **Nodes y and x:** is the path from z to the new key LL, RR, LR, or RL?
5. **Single/double rotation:** are the two turns in the same direction or opposite directions?
6. **T2:** did you save the intermediate subtree before changing links?
7. **BST order:** does inorder before and after rotation stay identical?
8. **Height:** did you update the demoted node before the promoted node?
9. **New root:** did the caller reassign the subtree root or whole-tree root?
10. **Parent pointers:** if present, did you update all bidirectional links?
11. **Duplicate keys:** does the API have a clear policy?
12. **Testing:** have you tested all four insertion sequences, subtrees T1..T4, ascending/descending sequences, and validated every node?

### Key Points to Remember

- AVL simultaneously preserves **BST order** and the **balance condition** at every node.
- With \(BF=height(left)-height(right)\), BF=+2 is left-heavy and BF=−2 is right-heavy.
- **LL:** right-rotate at z; **RR:** left-rotate at z.
- **LR:** left-rotate at y then right-rotate at z.
- **RL:** right-rotate at y then left-rotate at z.
- Right rotation moves T2 to z's left child; left rotation moves T2 to z's right child.
- Always update the height of the demoted node before the promoted node.
- AVL insertion takes O(log n), with at most one rebalancing at the first unbalanced node (one single rotation or two single rotations forming a double rotation).

**Conclusion:** The four cases LL, RR, LR, and RL accurately describe the path directions that unbalance an AVL tree after insertion. Identifying the two turns tells you whether to use a single or double rotation; executing the rotation correctly requires preserving the middle subtree, BST order, height updates, and reattaching the subtree root. When these invariants hold, AVL keeps height O(log n), making search and insertion efficient even on ordered input key sequences.


