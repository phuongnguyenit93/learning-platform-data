# Left Rotation, Right Rotation, and Preserving BST Order

A binary search tree (BST) can be valid in key order yet still skew into a long path. When that happens, search, insertion, and deletion can cost O(n) instead of O(log n). Balanced search trees solve this problem by **adjusting the tree shape while preserving the exact key order**. The foundational tools for doing so are **left rotation** and **right rotation**.

A rotation changes a small local group of parent–child links. It does not change keys, does not add or remove nodes, and does not alter the inorder sequence. As a result, the structure remains a BST after rotation. Algorithms such as AVL and red-black trees use rotations alongside balance or coloring rules to restore their respective invariants.

This lesson belongs to the **Balanced Search Trees** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, focusing on **invariants, operations, and time/space complexity**. The focus of this lesson is understanding exactly which links change during a rotation, why BST order is preserved, how to update roots/subtrees/metadata, and the role of single and double rotations in balanced trees.

## 1. Why Are Rotations Needed?

A BST maintains the ordering invariant:

- Every key in the entire left subtree of node k is less than k.
- Every key in the entire right subtree of node k is greater than k.
- Both subtrees are themselves BSTs under the same comparator and duplicate-key policy.

This invariant lets search commit to one side after each comparison. However, it **does not control height on its own**.

If ascending keys 10, 20, 30, 40, 50 are inserted sequentially into a non-self-balancing BST, the tree can become:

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

The tree is still a BST because every node on the right is greater than the node above it. Yet the height is n-1. Finding 50 requires traversing nearly every node, costing O(n).

Rotations can transform this structure into a shorter shape without re-sorting the data:

~~~text
Before rotations:             After some rebalancing steps:

10                            30
  \                          /  \
   20                       20    40
     \                     /        \
      30                 10          50
        \
         40
           \
            50
~~~

The diagram on the right illustrates a more balanced shape, not the result of just one rotation. Each single rotation only changes a local region; the balancing algorithm decides where and how many times to rotate.

## 2. Notation for Subtrees A, B, C

To understand rotations without being distracted by specific keys, we use labeled subtrees A, B, C. Each letter represents **a BST that may be empty or contain multiple nodes**.

Before a left rotation, the structure has the form:

~~~text
             x
            / \
           A   y
              / \
             B   C
~~~

Because this is a BST, all keys must follow the order:

\[
A < x < B < y < C
\]

This notation means:

- Every key in A is less than x.
- x is less than every key in B.
- Every key in B is less than y.
- y is less than every key in C.

If A, B, or C is empty, the corresponding conditions are vacuously satisfied.

After a left rotation at x:

~~~text
               y
              / \
             x   C
            / \
           A   B
~~~

The nodes are unchanged; only local parent–child relationships change:

- y becomes the new root of the rotated region.
- x becomes the left child of y.
- C remains the right child of y.
- B moves to become the right child of x.
- A remains the left child of x.

This is a **left rotation at x**.

## 3. Left Rotation: Every Link That Changes

The precondition for rotating left at x is that **x has a right child y**. If x.right is empty, there is no node to lift as the new root, so a left rotation cannot be performed.

Before:

~~~text
             x
            / \
           A   y
              / \
             B   C
~~~

After:

~~~text
               y
              / \
             x   C
            / \
           A   B
~~~

The pointer steps can be described in order:

1. Save y = x.right.
2. Save B = y.left.
3. Set y.left = x.
4. Set x.right = B.
5. Return y as the new root of the subtree.

Pseudocode:

~~~text
rotate_left(x):
    if x is empty or x.right is empty:
        raise error or return cannot-rotate status

    y = x.right
    B = y.left

    y.left = x
    x.right = B

    return y
~~~

**You must save B before overwriting y.left.** Skipping that step loses the link to subtree B. Nodes in B are then detached from the tree even though they were never intentionally deleted.

### 3.1. Example with Concrete Keys

Before:

~~~text
          20
         /  \
       10    40
            /  \
           30   50
~~~

Here x = 20, y = 40, and B is the subtree rooted at 30. Left-rotate at 20:

~~~text
           40
          /  \
        20    50
       /  \
      10   30
~~~

Subtree 30 moves from the left of 40 to the right of 20. It still lies between 20 and 40, so the new position is valid.

### 3.2. Do Not Lose the Middle Subtree B

B is the easiest part to overlook. Before rotation, B is **to the left of y**, so every key in B is less than y. At the same time, B is **to the right of x**, so every key in B is greater than x. Therefore:

\[
x < B < y.
\]

After rotation, B becomes the right subtree of x, still in a valid position because every key in B is greater than x. B also lies in the left subtree of y, so every key in B is less than y. The global bounds are preserved.

## 4. Right Rotation: Symmetric to Left Rotation

A right rotation at y requires **y to have a left child x**.

Before:

~~~text
               y
              / \
             x   C
            / \
           A   B
~~~

By the BST property:

\[
A < x < B < y < C.
\]

After right rotation:

~~~text
             x
            / \
           A   y
              / \
             B   C
~~~

Steps:

1. Save x = y.left.
2. Save B = x.right.
3. Set x.right = y.
4. Set y.left = B.
5. Return x as the new root of the tree region.

Pseudocode:

~~~text
rotate_right(y):
    if y is empty or y.left is empty:
        raise error or return cannot-rotate status

    x = y.left
    B = x.right

    x.right = y
    y.left = B

    return x
~~~

### 4.1. Example with Concrete Keys

Before:

~~~text
          40
         /  \
       20    50
      /  \
     10   30
~~~

Right-rotate at 40:

~~~text
          20
         /  \
       10    40
            /  \
           30   50
~~~

Middle subtree B rooted at 30 moves from the right of 20 to the left of 40. Because 20 < every key in B < 40, the new position still satisfies the BST property.

### 4.2. The Two Rotations Are Mirror Images

| Rotation | Precondition | New root | Middle subtree B moves to |
| --- | --- | --- | --- |
| Left rotate at x | x.right = y exists | y | x.right |
| Right rotate at y | y.left = x exists | x | y.left |

Left rotation brings the new root up from the right; right rotation brings the new root up from the left. The two operations are structurally symmetric.

## 5. Proving That Rotations Preserve BST Order

A rotation does not preserve the link structure, but it preserves the **inorder sequence** of all keys.

Before left rotation, the inorder traversal of the subtree is:

\[
inorder(A),\ x,\ inorder(B),\ y,\ inorder(C).
\]

After left rotation, the tree has root y, left child x, right child C; its inorder traversal is still:

\[
inorder(A),\ x,\ inorder(B),\ y,\ inorder(C).
\]

Because the order of the segments is unchanged, the inorder key sequence is unchanged.

Similarly for right rotation:

- Before right rotation at y: A, x, B, y, C.
- After right rotation at y: A, x, B, y, C.

Because a BST with unique keys has a strictly increasing inorder sequence, rotation preserves the BST property.

### 5.1. Proof via Key Intervals

Before left rotation, we have:

\[
A < x < B < y < C.
\]

After left rotation:

- A remains in x's left subtree.
- B is in x's right subtree, yet still in y's left subtree.
- C remains in y's right subtree.

Every subtree remains within the valid bounds of all ancestors outside the rotated region. Therefore rotation does not break the BST invariant inside or outside that region.

The symmetric argument applies to right rotation.

### 5.2. What a Rotation Does Not Change

A standard left/right rotation:

- Does not create or delete nodes.
- Does not change keys or payloads.
- Does not change the node count of the tree.
- Does not change the inorder sequence.
- Does not alter the set of keys.
- Only changes a few parent–child links in the local region and the root position of that region.

It **can change node depths, node heights, and subtree heights**. That is the very purpose of rotations in balancing algorithms.

## 6. Reattaching the Subtree Root to the Parent Tree

Rotation diagrams often show only a subtree region. In a larger tree, that region may be:

- The entire tree, when x or y is the root.
- The left subtree of a parent node.
- The right subtree of a parent node.

If you rotate a subtree without connecting the **new root** back to the old parent, the rest of the tree will no longer reference the rotated region.

For example:

~~~text
          P
         /
        x
         \
          y
         / \
        B   C
~~~

Left-rotating at x produces:

~~~text
          P
         /
        y
       / \
      x   C
       \
        B
~~~

If x was P's left child, you must assign P.left = y. If x was P's right child, you must assign P.right = y. If x was the root of the entire tree, you must update root = y.

### 6.1. Rotation Functions Returning the New Root

A simple API design has each rotation take the subtree root and **return the new root**:

~~~python
def rotate_left(x):
    if x is None or x.right is None:
        raise ValueError("Cannot rotate left: missing right child")

    y = x.right
    beta = y.left

    y.left = x
    x.right = beta

    return y


def rotate_right(y):
    if y is None or y.left is None:
        raise ValueError("Cannot rotate right: missing left child")

    x = y.left
    beta = x.right

    x.right = y
    y.left = beta

    return x
~~~

The caller is responsible for reattaching the result in the right place:

~~~python
# Rotate whole tree
root = rotate_left(root)

# Or rotate parent's left subtree
parent.left = rotate_right(parent.left)

# Or rotate parent's right subtree
parent.right = rotate_left(parent.right)
~~~

This implementation style fits when nodes **do not store parent pointers**. If nodes have parent pointers, the rotation must also update the corresponding parent references.

### 6.2. When Using Parent Pointers

If each node stores a parent pointer, rotating requires updating:

- The old parent of the rotated region's root must point to the new root.
- The new root's parent becomes the old parent.
- The old root's parent becomes the new root.
- The middle subtree B, if it exists, gets the old root as its parent after moving.
- The tree-wide root pointer must change if the rotated region was the whole tree.

Updating only left/right while forgetting parent makes the structure inconsistent. Subsequent operations that walk upward to parents, compute ancestors, or delete nodes can fail.

## 7. Complete Python Example: Rotations and BST Validation

This example uses nodes without parent pointers. Rotation functions return the new root. The validator passes min/max bounds to check the BST invariant across the entire tree.

~~~python
class Node:
    def __init__(self, key):
        self.key = key
        self.left = None
        self.right = None


def rotate_left(x):
    if x is None or x.right is None:
        raise ValueError("Cannot rotate left")

    y = x.right
    beta = y.left

    y.left = x
    x.right = beta
    return y


def rotate_right(y):
    if y is None or y.left is None:
        raise ValueError("Cannot rotate right")

    x = y.left
    beta = x.right

    x.right = y
    y.left = beta
    return x


def inorder(root):
    result = []
    stack = []
    node = root

    while node is not None or stack:
        while node is not None:
            stack.append(node)
            node = node.left

        node = stack.pop()
        result.append(node.key)
        node = node.right

    return result


def validate_bst(root):
    def check(node, lower, upper):
        if node is None:
            return True

        if lower is not None and not (lower < node.key):
            return False
        if upper is not None and not (node.key < upper):
            return False

        return (
            check(node.left, lower, node.key)
            and check(node.right, node.key, upper)
        )

    return check(root, None, None)
~~~

### 7.1. Testing Left Rotation and Inorder Preservation

~~~python
#        20                 40
#       /  \              /  \
#     10    40    -->    20   50
#          /  \         /  \
#         30  50       10  30

root = Node(20)
root.left = Node(10)
root.right = Node(40)
root.right.left = Node(30)
root.right.right = Node(50)

before = inorder(root)
assert before == [10, 20, 30, 40, 50]
assert validate_bst(root)

root = rotate_left(root)

assert inorder(root) == before
assert validate_bst(root)
assert root.key == 40
assert root.left.key == 20
assert root.left.right.key == 30
~~~

### 7.2. Right-Rotating Back to the Initial Structure

~~~python
root = rotate_right(root)

assert inorder(root) == [10, 20, 30, 40, 50]
assert validate_bst(root)
assert root.key == 20
assert root.right.key == 40
~~~

### 7.3. Rotating a Subtree and Reattaching

~~~text
             80
            /
           40
          /  \
         20   60
~~~

If we left-rotate at 40, the result is:

~~~text
             80
            /
           60
          /
         40
        /
       20
~~~

Calling code:

~~~python
parent.left = rotate_left(parent.left)
~~~

If you omit the reassignment to parent.left, the parent still points to the old root 40 and no longer reflects the rotated region's new root 60.

### 7.4. Limitations of the Illustrative Validator

The validator uses None to represent absent bounds, so the example limits keys to integers; if None could be a valid key, a separate sentinel is required. The code also assumes unique keys and numeric comparison. In a production system, the validator must use the tree's exact comparator and duplicate-key policy.

## 8. Complexity of a Single Rotation

A rotation performs only a fixed number of reference operations:

- Read one or two nodes.
- Save the middle subtree.
- Reassign two child links.
- Return the new root.
- Optionally update some local metadata such as height or balance factor.

Because the number of assignments does not depend on the number of nodes in A, B, C:

\[
T_{\text{rotation}}=O(1).
\]

Auxiliary memory is also O(1) if only a few temporary reference variables are used.

However, **an O(1) rotation does not mean the entire insert/delete operation of a balanced tree is O(1)**. The algorithm still has to locate the update position and walk back up the ancestor path to update metadata or rebalance. In an O(log n)-height balanced tree, that path is typically O(log n).

### 8.1. Updating Height After Rotation

If each node stores height, nodes whose structure changed must be updated. Under the convention:

- Empty tree has height = -1.
- Leaf has height = 0.
- Other nodes have height = 1 + max(height(left), height(right)).

After left-rotating at x to y:

1. Update x's height first, because x has become a child of y.
2. Update y's height second, because y's height depends on x's new height.

Pseudocode:

~~~text
update_height(node):
    node.height = 1 + max(height(node.left), height(node.right))

rotate_left(x):
    y = x.right
    B = y.left

    y.left = x
    x.right = B

    update_height(x)
    update_height(y)
    return y
~~~

If updated in the reverse order, y's height may be computed from x's stale height and become wrong.

## 9. Single and Double Rotations in AVL

An AVL tree is a self-balancing BST with the condition at every node:

\[
|height(left)-height(right)|\le 1.
\]

Define balance factor:

\[
BF(v)=height(v.left)-height(v.right).
\]

- BF = +1, 0, or -1: node is balanced.
- BF > +1: left subtree is excessively taller.
- BF < -1: right subtree is excessively taller.

After insertion or deletion, some nodes along the path from the modified position up to the root may violate the condition. The algorithm identifies the case based on the direction of imbalance and where the deeper imbalance lies.

### 9.1. LL Case: Left–Left Skew

Node z is left-heavy; left child y is also left-heavy or balanced. Right-rotate at z:

~~~text
Before:                 After right rotation:

          z                       y
         / \                     / \
        y   C                   A   z
       / \                         / \
      A   B                       B   C
~~~

This is **a single right rotation**.

### 9.2. RR Case: Right–Right Skew

Node z is right-heavy; right child y is also right-heavy or balanced. Left-rotate at z:

~~~text
Before:                 After left rotation:

      z                         y
     / \                       / \
    A   y                     z   C
       / \                   / \
      B   C                 A   B
~~~

This is **a single left rotation**.

### 9.3. LR Case: Left–Right Skew

Node z is left-heavy, but left child y is right-heavy. A single right rotation at z will not work because the middle structure needs to rise. Perform:

1. Left-rotate at y.
2. Right-rotate at z.

~~~text
Before:                   After two rotations:

          z                       x
         / \                     / \
        y   D                   y   z
       / \                     / \ / \
      A   x                   A  B C  D
         / \
        B   C
~~~

After the first step, x becomes the root of z's left subtree; the second step brings x up as the region's root.

### 9.4. RL Case: Right–Left Skew

Node z is right-heavy, but right child y is left-heavy. Perform:

1. Right-rotate at y.
2. Left-rotate at z.

~~~text
Before:                   After two rotations:

      z                           x
     / \                         / \
    A   y                       z   y
       / \                     / \ / \
      x   D                   A  B C  D
     / \
    B   C
~~~

### 9.5. Identification Table for the Four Cases

| Case | Direction from z to heavier node | Rotations |
| --- | --- | --- |
| LL | Left then left | Right-rotate at z |
| RR | Right then right | Left-rotate at z |
| LR | Left then right | Left-rotate at left child, then right-rotate at z |
| RL | Right then left | Right-rotate at right child, then left-rotate at z |

The names LL/RR/LR/RL describe the path from the unbalanced node toward the insertion site that made the branch heavier in insertion cases. For deletion, choosing the case requires checking the child's balance factor; it should not be inferred solely from the direction of the deleted node.

## 10. Rotations in Red-Black Trees and Other Trees

Red-black trees also use left/right rotations to adjust shape, but their invariants include:

- Every node is red or black.
- The root is conventionally black.
- A red node has no red children.
- Every path from a node to NIL leaves has the same number of black nodes (black-height), per the variant's definition.

**Rotation itself only preserves BST order**. It does not automatically ensure red/black color rules after insertion or deletion. The red-black algorithm must combine rotations with **recoloring** and violation-fixup cases.

Other structures also use rotations:

- **Splay tree:** brings the recently accessed node near or to the root via rotation sequences to achieve amortized guarantees.
- **Treap:** combines BST order by key with heap order by priority; rotates to restore priority after insert/delete.
- **AVL:** uses height/balance factor and LL/RR/LR/RL cases.

You should not apply a rotation rule in isolation while ignoring the additional invariants of the tree type being implemented.

## 11. Common Mistakes When Implementing Rotations

1. **Not saving B before reassigning links.** Loses the entire middle subtree.
2. **Not returning the new root.** The caller keeps holding the old root, losing paths to part of the tree.
3. **Rotating a subtree without reattaching it to the parent.** The rotated portion gets detached from the overall structure.
4. **Forgetting to update the tree-wide root.** When rotating at the root, the new root must be saved.
5. **Swapping left/right by mistake.** Left and right rotations are symmetric; mixing up directions can create cycles or invalid BSTs.
6. **Forgetting to update parent pointers.** Downward and upward links become inconsistent.
7. **Forgetting to update height or balance metadata.** The tree may remain a BST, yet balance validators fail or later operations use stale metadata.
8. **Updating heights in the wrong order.** The old node becoming a child must be updated before the new root.
9. **Thinking rotation automatically balances the whole tree.** Rotation is only a local operation; the algorithm must choose the right location and rotation sequence.
10. **Confusing preserving BST with preserving AVL/red-black.** Key order can be valid while balance/color conditions remain broken.
11. **Assuming rotations alter inorder order.** When implemented properly, the inorder sequence must remain unchanged.
12. **Not checking for a missing pivot child.** Left rotation requires a right child; right rotation requires a left child.
13. **Testing only a few key lookups.** A global validator and before/after inorder comparison are needed.
14. **Ignoring duplicates/comparator.** Strict ordering conditions in the validator must match the data policy.

## 12. Testing Rotations via Invariants

For a correct rotation, you can simultaneously verify:

- The set of keys before and after is identical.
- The inorder traversal before and after is identical.
- The BST validator returns true after rotation.
- Node count is unchanged.
- The rotated region's root matches expectation.
- Middle subtree B remains reachable.
- If parent pointers or metadata exist, they remain consistent.

Example of key checks:

~~~python
root = Node(20)
root.left = Node(10)
root.right = Node(40)
root.right.left = Node(30)
root.right.right = Node(50)

before = inorder(root)
before_size = len(before)

new_root = rotate_left(root)

assert inorder(new_root) == before
assert len(inorder(new_root)) == before_size
assert validate_bst(new_root)
assert new_root.key == 40
assert new_root.left.right.key == 30

restored_root = rotate_right(new_root)

assert inorder(restored_root) == before
assert validate_bst(restored_root)
assert restored_root.key == 20
~~~

Negative tests:

~~~python
try:
    rotate_left(Node(10))  # no right child
    assert False, "Should reject left rotation"
except ValueError:
    pass

try:
    rotate_right(Node(10))  # no left child
    assert False, "Should reject right rotation"
except ValueError:
    pass
~~~

In a real environment, you should add tests for rotating a parent's left/right subtree, an empty middle subtree, a multi-node middle subtree, the whole-tree root, and post-rotation metadata updates.

## 13. Complexity and Role in Balancing Operations

A single rotation:

- Link-modification time: **O(1)**.
- Auxiliary memory: **O(1)**.
- Node count: unchanged.
- Inorder order: unchanged.

A double rotation is two single rotations, so the link-modification part remains **O(1)**.

However, an insert/delete operation on an AVL or red-black tree still has to:

1. Find the node position: O(log n) when the tree is balanced.
2. Add/remove and relink.
3. Update height, balance factor, or color along the ancestor path.
4. Perform appropriate rotations.

Thus the overall update operation remains O(log n) under the balanced structure's guarantee. **Do not take the O(1) cost of one rotation and conclude insert/delete is O(1).**

## 14. Practice Exercises and Hints

**Exercise 1.** Given a tree with root x = 20, left subtree A = {10}, right child y = 40, left subtree B = {30}, right subtree C = {50}, draw the result after left-rotating at x.

*Hint:* New root 40; 20 becomes left child; 30 moves to become right child of 20; 50 remains right child of 40.

**Exercise 2.** Why must B = y.left be saved before assigning y.left = x in a left rotation?

*Hint:* B is the subtree lying between x and y in key order. Overwriting before saving loses the reference to B.

**Exercise 3.** Prove that inorder before and after left rotation is A, x, B, y, C.

*Hint:* Before rotation: traverse A, x, subtree y containing B, y, C. After rotation: subtree x containing A, x, B, then y and C.

**Exercise 4.** A subtree is currently the right child of P. After right-rotating at the subtree root, which link must the caller update?

*Hint:* Assign P.right to the new root returned by the rotation function.

**Exercise 5.** If nodes have parent pointers, which nodes need their parent updated after a left rotation?

*Hint:* New root y takes x's old parent; x.parent = y; B.parent = x if B exists; the old parent must point to y or the whole-tree root must change.

**Exercise 6.** Does a left rotation always make a tree shorter in every case?

*Hint:* No. Rotation preserves order while changing shape locally; the balancing algorithm chooses rotations based on specific metadata and shape.

**Exercise 7.** An AVL tree has a left-then-right (LR) skew. Which rotations are needed and in what order?

*Hint:* Left-rotate at the left child first, then right-rotate at the unbalanced node.

**Exercise 8.** Why might a rotation preserve the BST property yet fail to restore a red-black tree?

*Hint:* Rotations do not automatically update colors and black-height. Separate recoloring/violation-fixup rules are needed.

**Exercise 9.** Roughly how many core reference operations does a single rotation take and what is its complexity, excluding ancestor-path metadata updates?

*Hint:* A fixed number of link reads/assignments; O(1) time and O(1) auxiliary space.

**Exercise 10.** Why must a BST that had an increasing inorder sequence before rotation still be validated after implementing rotation?

*Hint:* Pointer bugs can drop a subtree or attach it in the wrong place. Inorder comparison and a global validator check both data and structure after the operation.

## 15. Key Takeaways

- **Left rotation** at x requires x to have a right child y; y rises as the region root, x becomes y's left child, and middle subtree B moves to become x's right child.
- **Right rotation** at y requires y to have a left child x; x rises as the region root, y becomes x's right child, and B moves to become y's left child.
- Key order before and after rotation remains **A, x, B, y, C**; therefore inorder is unchanged and the BST invariant is preserved.
- You must **save the middle subtree before overwriting links**, return the new root, and reattach it properly to the parent or tree-wide root.
- If parent pointers or metadata like height/subtree size exist, update them consistently; in AVL, update the lower old node first, then the new root.
- A single or double rotation has **O(1)** local cost; that does not make the entire balanced-tree insert/delete O(1).
- AVL uses LL, RR, LR, RL to select single/double rotations; red-black trees also require recoloring and black-height checks.
- **Rotation preserves BST order, not all balance invariants on its own**. Each tree type's algorithm dictates when to rotate and which metadata to update.

Rotation is a small operation with a big role: it reshapes a tree to reduce height while keeping key order intact. Once you understand where the middle subtree B goes and can prove inorder invariance, you can read, implement, and test AVL or red-black tree algorithms on a much firmer foundation.
