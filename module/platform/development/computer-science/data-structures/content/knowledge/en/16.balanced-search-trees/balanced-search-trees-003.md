# AVL Trees: Height and Balance Factor

## 1. Why Do Search Trees Need Self-Balancing?

A binary search tree (**Binary Search Tree — BST**) stores keys according to an ordering relation. When searching for a key, we compare against the current node and branch into the left or right subtree. If the tree has a balanced shape, each step can eliminate a substantial portion of the search space.

However, a plain BST does not guarantee that shape on its own. Inserting ascending keys such as `10, 20, 30, 40, 50` sequentially can produce a chain leaning to the right. Searching then has to step through nearly every node.

An **AVL tree** is a self-balancing BST. In addition to the BST ordering invariant, it maintains a height invariant: at every node, the heights of its two subtrees may differ by at most one. If an insertion or deletion breaks the invariant, the algorithm uses **rotations** to restore it.

This lesson focuses on two core quantities:

- **Height**: the length of the longest path from a node down to a leaf.
- **Balance factor**: the height difference between the left and right subtrees.

In the **Balanced Search Trees** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, these two quantities explain why AVL keeps key-based operations logarithmic. They also illustrate how a data structure preserves invariants after updates, much as arrays, linked lists, stacks, queues, hash tables, heaps, and graphs must uphold their own rules.

**After this lesson, you can:**

1. Compute the height and balance factor of every node under a consistent convention.
2. State the AVL condition at every node in a tree.
3. Explain why the AVL condition bounds height to `O(log n)`.
4. Identify the four imbalance cases: LL, RR, LR, and RL.
5. Trace height updates before and after rotations.
6. Analyze the cost of AVL search, insertion, deletion, and auxiliary space.

## 2. Height Convention Must Be Defined First

In this lesson, height is measured by the **number of edges** on the longest path from a node to a leaf:

- An empty tree has height `-1`.
- A leaf node has height `0`.
- A node with children has height `1 + max(height(left), height(right))`.

We define:

\[
h(\varnothing)=-1
\]

\[
\boxed{h(v)=1+\max(h(v.left),h(v.right))}
\]

Under this convention, a single-node tree has height 0; a tree whose root connects to a leaf by one edge has height 1.

Examples:

```text
Empty tree:     height = -1

    A           height = 0

    A           height = 1
   /
  B

    A           height = 2
   /
  B
 /
C
```

Some references measure height by **number of nodes**: empty tree is 0, leaf node is 1. Every non-empty tree height then increases by 1, but the **difference between two heights** stays unchanged. Since the balance factor is a height difference, the AVL condition does not depend on choosing the edge or node convention, provided it is used consistently.

### 2.1. Computing Height Bottom-Up

To compute a node's height, you must know the heights of its two subtrees first:

```text
HEIGHT(node):
    if node is empty:
        return -1
    left_h  = HEIGHT(node.left)
    right_h = HEIGHT(node.right)
    node.height = 1 + max(left_h, right_h)
    return node.height
```

This is a **postorder** computation: process the children first, then compute the parent. Each node only reads the heights of its two children and takes a maximum.

In a properly maintained AVL tree, height is usually **stored directly in each node** so you do not have to traverse the entire tree every time you compute a balance factor. After modifying a child or rotating, you update metadata on the path back upward.

## 3. Balance Factor

In this lesson, we adopt the convention:

\[
\boxed{BF(v)=h(v.left)-h(v.right)}
\]

This means:

- `BF = +1`: the left subtree is taller than the right subtree by one edge.
- `BF = 0`: both subtrees have the same height.
- `BF = -1`: the right subtree is taller than the left subtree by one edge.

Some references define `BF = height(right) - height(left)`, reversing the sign. Both conventions are valid; what matters is **not mixing the formula of one convention with the rotation-case table of the other**.

### 3.1. AVL Balance Condition

A node is balanced when:

\[
|BF(v)|\le 1.
\]

A tree is an AVL tree when that condition holds **at every node**, while the tree also satisfies the BST ordering invariant.

Therefore:

- BF in `{-1, 0, +1}`: balanced node.
- `BF = +2`: left subtree is too tall.
- `BF = -2`: right subtree is too tall.

During an insertion into a valid AVL tree, the first unbalanced node typically has `BF = +2` or `BF = -2`. During deletion, a subtree's height can decrease; the algorithm must also inspect and repair ancestor nodes.

### 3.2. Example of Computing Height and BF

Consider the tree:

```text
              30
             /  \
           20    40
          /  \
        10    25
```

Computing from leaves upward:

| Node | Left height | Right height | Node height | BF = left − right |
| --- | ---: | ---: | ---: | ---: |
| `10` | -1 | -1 | 0 | 0 |
| `25` | -1 | -1 | 0 | 0 |
| `40` | -1 | -1 | 0 | 0 |
| `20` | 0 | 0 | 1 | 0 |
| `30` | 1 | 0 | 2 | +1 |

Every node has `|BF| ≤ 1`, so the tree satisfies the AVL balance condition.

**Note:** A node's BF is neither its child count nor the number of nodes on each side. It is strictly the **height difference** between its two subtrees.

## 4. Why Does AVL Keep Height Logarithmic?

The local balance condition limits how much longer one branch can be than the other. To find the maximum possible height for `n` nodes, we consider the AVL tree with the **fewest nodes for a given height**.

Let `N(h)` be the minimum number of nodes in an AVL tree of exact height `h` measured in edges.

### 4.1. Recurrence for Minimum Node Count

For height `h`:

- An empty tree has height `-1` and contains 0 nodes.
- A tree of height 0 needs at least one node.
- For the root to have height `h`, the taller subtree must have height `h-1`.
- By the AVL property, the other subtree must have height at least `h-2`.

Thus:

\[
N(-1)=0,\qquad N(0)=1
\]

\[
\boxed{N(h)=1+N(h-1)+N(h-2)\quad (h\ge1)}
\]

Initial values:

| `h` | Minimum `N(h)` |
| ---: | ---: |
| -1 | 0 |
| 0 | 1 |
| 1 | 2 |
| 2 | 4 |
| 3 | 7 |
| 4 | 12 |
| 5 | 20 |
| 6 | 33 |
| 7 | 54 |

For example, an AVL tree of height 4 edges needs at least 12 nodes. With only 7 nodes, the maximum possible height is 3 edges.

### 4.2. Connection to the Fibonacci Sequence

Define the Fibonacci sequence:

\[
F_0=0,\quad F_1=1,\quad F_k=F_{k-1}+F_{k-2}.
\]

From the recurrence for `N(h)`, we have:

\[
\boxed{N(h)=F_{h+3}-1}.
\]

The Fibonacci sequence grows exponentially with the golden ratio base `φ ≈ 1.618`. Because `n` must be at least `N(h)`, the height `h` can only grow logarithmically with the number of nodes:

\[
\boxed{h=O(\log n)}.
\]

This is the mathematical foundation of the AVL guarantee. The tree does not need to be perfect or have all leaves at the same depth; maintaining the height-difference condition at each node suffices.

### 4.3. The AVL Condition Is Stronger Than "The Root Looks Balanced"

A tree whose root looks balanced while a deep internal subtree is unbalanced is still **not an AVL tree**.

```text
Illustrative example:

                 50
               /    \
             20      80
            /       /  \
          10       70   90
         /         /      \
        5         65       95
       /          /          \
      2          60           97

Both subtrees of 50 have height 3 edges, so BF(50) = 0.
Yet deep nodes on the left and right branches may be unbalanced.
```

You must check `|BF(v)| ≤ 1` for **every node**, not just the root. A tree with small height difference at the root but a violating subtree still fails the AVL definition.

## 5. Storing Height in Each Node

To compute BF quickly, an AVL node typically stores:

- `key`: the key.
- `left`, `right`: links to the two subtrees.
- `height`: the current height of the node.

Additional fields such as `parent`, `size`, or other metadata may be stored if needed by the application, though each extra field increases memory usage and requires updating after rotations.

Python class example:

```python
class AVLNode:
    def __init__(self, key):
        self.key = key
        self.left = None
        self.right = None
        self.height = 0  # A leaf node has height 0 by edge count.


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
```

Both `node_height` and `balance_factor` run in `O(1)` because height is stored. If you replaced `node_height` with a traversal of the entire subtree to recompute height, checking balance across many nodes would become substantially slower.

### 5.1. Metadata Invariant

Beyond the BST and balance invariants, every node must preserve:

\[
node.height=1+\max(h(node.left),h(node.right)).
\]

A tree with valid BFs yet a stale `height` field can cause subsequent updates to select the wrong rotation. Therefore, **the height stored in each node is part of the state that must be preserved**.

## 6. Four Imbalance Cases

When a node `z` has `|BF(z)| = 2`, we inspect the direction of the taller branch and the direction in which the update made that subtree taller. There are four cases:

| Case | Shape | Recovery |
| --- | --- | --- |
| LL | Left of left | Right-rotate at `z` |
| RR | Right of right | Left-rotate at `z` |
| LR | Right of left | Left-rotate at left child, then right-rotate at `z` |
| RL | Left of right | Right-rotate at right child, then left-rotate at `z` |

The names LL/RR/LR/RL describe **the path from the unbalanced node to the modified region** in the insertion case. For deletion, selecting the case also requires examining the child's BF, including when the child's BF is 0.

## 7. LL Case: Right Rotation

Insert keys `30, 20, 10` into a plain BST:

```text
Before rebalancing:

       30
      /
     20
    /
   10

BF(30) = +2
```

The left branch of the left child grew taller. We **right-rotate at 30**:

```text
After right rotation:

       20
      /  \
     10   30

BF(20) = 0
```

Node `20` becomes the subtree root. The inorder sequence remains `10, 20, 30`, so the BST invariant is preserved.

### 7.1. General Right Rotation Structure

```text
        z                 y
       / \               / \
      y   T4    --->    T1  z
     / \                   / \
    T1 T3                 T3 T4

Before: y is left child of z.
After:  z becomes right child of y.
        T3 moves to become left child of z.
```

`T1, T3, T4` represent subtrees with compatible key ordering. Subtree `T3` changes position, yet the global ordering remains:

\[
T1 < y < T3 < z < T4.
\]

## 8. RR Case: Left Rotation

Insert `10, 20, 30`:

```text
Before:

   10
     \
      20
        \
         30

BF(10) = -2
```

Left-rotate at `10`:

```text
After:

       20
      /  \
     10   30
```

General structure:

```text
    z                     y
   / \                   / \
  T1  y       --->      z  T4
     / \               / \
    T3 T4             T1 T3

Key order remains T1 < z < T3 < y < T4.
```

## 9. LR Case: Left Rotation Then Right Rotation

Insert `30, 10, 20`:

```text
Before:

       30
      /
     10
       \
        20

BF(30) = +2
BF(10) = -1
```

The left branch of `30` is taller, but the tall part lies on the **right side of the left child**. Rotating right directly will not bring the tree back into balance. We perform two steps:

1. Left-rotate at node `10`.
2. Right-rotate at node `30`.

```text
Step 1: left-rotate at 10

       30
      /
     20
    /
   10

Step 2: right-rotate at 30

       20
      /  \
     10   30
```

## 10. RL Case: Right Rotation Then Left Rotation

Insert `10, 30, 20`:

```text
Before:

   10
     \
      30
     /
    20

BF(10) = -2
BF(30) = +1
```

The right branch of `10` is taller, but the tall part lies on the **left side of the right child**. Perform:

1. Right-rotate at node `30`.
2. Left-rotate at node `10`.

```text
Step 1: right-rotate at 30

   10
     \
      20
        \
         30

Step 2: left-rotate at 10

       20
      /  \
     10   30
```

### 10.1. Quick Identification Table

Under the convention `BF = height(left) - height(right)`:

| Condition at `z` | Condition at taller child | Case | Action |
| --- | --- | --- | --- |
| `BF(z) = +2` | `BF(z.left) >= 0` | LL (on insert) | Right-rotate `z` |
| `BF(z) = +2` | `BF(z.left) < 0` | LR | Left-rotate left child, right-rotate `z` |
| `BF(z) = -2` | `BF(z.right) <= 0` | RR (on insert) | Left-rotate `z` |
| `BF(z) = -2` | `BF(z.right) > 0` | RL | Right-rotate right child, left-rotate `z` |

During **insertion**, the newly inserted key can be used to determine the LL/RR/LR/RL path. A more general approach is checking the child node's BF as in the table above. During **deletion**, a child BF of 0 can occur and must be handled properly.

## 11. Implementing Rotations and Height Update Order

Rotations alter links without creating or deleting keys. Therefore:

- The inorder sequence must remain unchanged.
- Each node still appears exactly once.
- Subtrees are attached to positions with valid key ranges.
- Height metadata must be updated for the **new** structure.

### 11.1. Right Rotation

```python
def rotate_right(z):
    y = z.left
    middle = y.right

    # Reassign links.
    y.right = z
    z.left = middle

    # Update the lower node first, then the new root.
    update_height(z)
    update_height(y)
    return y
```

### 11.2. Left Rotation

```python
def rotate_left(z):
    y = z.right
    middle = y.left

    y.left = z
    z.right = middle

    update_height(z)
    update_height(y)
    return y
```

**Why update `z` before `y`?** After rotation, `z` sits lower and its new height depends on its new subtrees. `y` becomes the subtree root and `y`'s height depends on the newly updated height of `z`. Updating `y` first could read stale metadata from `z`.

## 12. AVL Insertion and Rebalancing

AVL insertion has three phases:

1. Find the insertion spot and insert the key as in a standard BST.
2. As recursion unwinds upward, update the height of each node along the path.
3. Compute BF; if a node is unbalanced, apply the corresponding rotation and return the new subtree root.

### 12.1. Pseudocode

```text
AVL_INSERT(node, key):
    if node is empty:
        return new_node(key)

    if key < node.key:
        node.left = AVL_INSERT(node.left, key)
    if key > node.key:
        node.right = AVL_INSERT(node.right, key)
    if equal:
        handle duplicate; return node

    update node.height
    bf = height(node.left) - height(node.right)

    if bf > 1 and key < node.left.key:
        return ROTATE_RIGHT(node)          # LL

    if bf < -1 and key > node.right.key:
        return ROTATE_LEFT(node)            # RR

    if bf > 1 and key > node.left.key:
        node.left = ROTATE_LEFT(node.left)
        return ROTATE_RIGHT(node)           # LR

    if bf < -1 and key < node.right.key:
        node.right = ROTATE_RIGHT(node.right)
        return ROTATE_LEFT(node)            # RL

    return node
```

### 12.2. Complete Python Implementation for Insertion Ignoring Duplicate Keys

The code below follows a **one node per key** policy; if the key already exists, the operation returns `inserted=False` without creating a new node.

```python
class AVLNode:
    def __init__(self, key):
        self.key = key
        self.left = None
        self.right = None
        self.height = 0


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
    middle = y.right

    y.right = z
    z.left = middle

    update_height(z)
    update_height(y)
    return y


def rotate_left(z):
    y = z.right
    middle = y.left

    y.left = z
    z.right = middle

    update_height(z)
    update_height(y)
    return y


def avl_insert(node, key):
    if node is None:
        return AVLNode(key), True

    if key < node.key:
        node.left, inserted = avl_insert(node.left, key)
    elif key > node.key:
        node.right, inserted = avl_insert(node.right, key)
    else:
        # Set policy: duplicate keys do not create a new node.
        return node, False

    update_height(node)
    bf = balance_factor(node)

    # LL: left of left.
    if bf > 1 and key < node.left.key:
        return rotate_right(node), inserted

    # RR: right of right.
    if bf < -1 and key > node.right.key:
        return rotate_left(node), inserted

    # LR: right of left.
    if bf > 1 and key > node.left.key:
        node.left = rotate_left(node.left)
        return rotate_right(node), inserted

    # RL: left of right.
    if bf < -1 and key < node.right.key:
        node.right = rotate_right(node.right)
        return rotate_left(node), inserted

    return node, inserted


def inorder_keys(node, output):
    if node is None:
        return
    inorder_keys(node.left, output)
    output.append(node.key)
    inorder_keys(node.right, output)


root = None
for key in (30, 20, 10, 25, 28, 27, 5, 4):
    root, inserted = avl_insert(root, key)

keys = []
inorder_keys(root, keys)
print(keys)  # [4, 5, 10, 20, 25, 27, 28, 30]
```

When a recursive child call returns, it may return **a new subtree root after rotation**. Thus assigning to `node.left` or `node.right` is essential to reattach the tree. At the outermost level, you must also reassign `root` because a rotation may change the root of the entire tree.

### 12.3. Validating AVL Invariants

A validator can simultaneously check BST ordering, stored heights, and balance factors:

```python
def validate_avl(root):
    seen = set()

    def check(node, lower, upper):
        if node is None:
            return -1

        if id(node) in seen:
            raise AssertionError("Structure has a cycle or node shared by multiple parents")
        seen.add(id(node))

        if lower is not None and not (lower < node.key):
            raise AssertionError("Lower key bound violated")
        if upper is not None and not (node.key < upper):
            raise AssertionError("Upper key bound violated")

        left_h = check(node.left, lower, node.key)
        right_h = check(node.right, node.key, upper)

        expected_h = 1 + max(left_h, right_h)
        if node.height != expected_h:
            raise AssertionError("Stored height in node is incorrect")

        if abs(left_h - right_h) > 1:
            raise AssertionError("Node violates AVL condition")

        return expected_h

    check(root, None, None)
    return True


assert validate_avl(root)
```

The example validator uses `None` to represent absent bounds, so it does not support `None` as a key. A general implementation can use a dedicated sentinel and pass in a comparator.

## 13. Why Does Insertion Only Need to Rebalance at the Lowest Unbalanced Node?

When inserting into a valid AVL tree, height can only increase along the **path from the root to the insertion site**. We update heights while backtracking from the bottom up.

Suppose `z` is the deepest (closest to the insertion site) ancestor that first has `|BF(z)| = 2`. After an LL, RR, LR, or RL rotation:

- The BST preserves its inorder sequence.
- The subtree rooted at the new root is balanced.
- The subtree's height after rotation returns to the height of `z`'s subtree **before the insertion**.

Because that branch's height no longer exceeds its pre-insertion height, ancestors above it suffer no height-difference increase from this insertion. In **standard AVL insertion**, you only need to rebalance at the first lowest unbalanced node and then stop rebalancing; you must still reattach the new subtree root to its parent and ensure relevant node metadata is accurate.

This is a notable difference from **AVL deletion**: after deletion and rotation, a subtree's height can continue to decrease relative to before the operation. Therefore ancestors higher up must continue to be checked; a single deletion may require multiple rotations on the path back to the root.

## 14. AVL Complexity

Let `n` be the number of nodes and `h` be the height by edges.

Because of the AVL invariant, `h = O(log n)` in every valid state:

| Operation | Worst-case complexity | Explanation |
| --- | --- | --- |
| Search | `O(log n)` | Follows one path from root downward |
| Insertion | `O(log n)` | Finds position and updates along return path |
| Deletion | `O(log n)` | Finds node, handles BST removal, and rebalances upward |
| Find min/max | `O(log n)` | Follows leftmost/rightmost branch |
| Full-tree traversal | `O(n)` | Each node is visited once |
| Single rotation | `O(1)` | Reassigns a constant number of links and updates heights |

### 14.1. Memory Cost

- Tree with `n` nodes: `O(n)` memory for storing nodes.
- Each node stores one extra height field: `O(1)` metadata per node, still `O(n)` total.
- Recursive insertion: `O(h) = O(log n)` call stack.
- Iterative insertion: can use `O(1)` auxiliary variables if nodes have parent links or the algorithm updates accordingly; if the path must be saved, an auxiliary stack can take `O(h)`.
- Recursive DFS traversal: `O(h) = O(log n)` stack, excluding output.

A rotation takes `O(1)` time, but that does not mean the entire insertion operation costs `O(1)`: finding the position and updating ancestors totals `O(log n)`.

## 15. How Do AVL and Plain BST Differ?

| Criterion | Plain BST | AVL |
| --- | --- | --- |
| BST ordering invariant | Yes | Yes |
| Height invariant | Not enforced | `|BF(v)| ≤ 1` at every node |
| Worst-case height | `O(n)` | `O(log n)` |
| Worst-case search/insert/delete | `O(n)` | `O(log n)` |
| Metadata | Usually just key and links | Usually stores height or BF |
| Updates | No rotations needed | May require rotations and height updates |
| Suitability | Simple, controlled data/shapes | Needs worst-case ordered search guarantees |

AVL maintains tighter balance than some other balanced search trees. That typically keeps height low, though updates require rebalancing and metadata management. Red–Black Trees use a different color invariant, typically allowing slightly taller trees with their own balancing rules and update costs.

You should not conclude AVL is always faster in every application: cache locality, node allocation, search/insert/delete frequencies, key sizes, and implementation details all affect actual runtime.

## 16. Common Pitfalls When Computing Height and BF

### Pitfall 1 — Mixing Two Height Conventions in the Same Tree

If `height(None) = -1`, a leaf node has height 0. If using `height(None) = 0`, a leaf has height 1. Pick one convention and use it throughout.

### Pitfall 2 — Flipping the Sign of the Balance Factor

This lesson uses `BF = height(left) - height(right)`. Under the opposite convention, the signs for LL/RR also flip. Write down the formula clearly before applying a rotation table.

### Pitfall 3 — Checking BF Only at the Root

AVL requires every node to satisfy `|BF| ≤ 1`. A subtree can be unbalanced even when the root's BF is 0.

### Pitfall 4 — Forgetting to Update Height After Link Changes

After attaching a node or rotating, stale metadata can make BF wrong and lead to choosing an inappropriate rotation.

### Pitfall 5 — Updating Heights in Reverse Order After Rotation

In left/right rotation, update the lower node first, then the new subtree root. The new root needs to read the updated height of the lower node.

### Pitfall 6 — Thinking Rotations Alter Key Order

Rotations change shape while preserving the inorder sequence. If key order changed, subtree links were attached incorrectly.

### Pitfall 7 — Confusing Height with Node Count

Under the edge convention, a path of `h` edges has `h+1` nodes. When analyzing frame counts, the number of calls may be close to `h+1`, not `h`.

### Pitfall 8 — Assuming One Insertion Can Leave Every Ancestor Unbalanced

Height only changes along the search path. In standard AVL insertion, after rebalancing at the first lowest unbalanced node, the subtree height returns to its pre-insertion value, so no rotations are needed at higher ancestors.

### Pitfall 9 — Applying Insertion's Stopping Rule to Deletion

After deletion, subtree height can continue decreasing across multiple levels. You must inspect and potentially rebalance at multiple ancestors.

### Pitfall 10 — Trusting Stored Node Height Without Verification

One corrupted `height` field can invalidate every BF above it. A validator should recompute true height from the leaves upward and compare against stored metadata.

## 17. Self-Check Exercises

**Exercise 1 — Computing height.** A node has left subtree height 3 and right subtree height 1. Under the edge-counting convention, what is the node's height? What is its balance factor under this lesson's convention?

**Exercise 2 — AVL check.** A node has `height(left)=2`, `height(right)=0`. Does the node satisfy the AVL condition? What is the maximum allowed difference?

**Exercise 3 — Bottom-up computation.** Given tree `A` with two children `B, C`; `B` has left child `D`; `D` has left child `E`. Compute the height and BF of each node.

**Exercise 4 — Recurrence.** Compute `N(0)` through `N(5)` using the minimum node count formula for AVL. Why does the minimum node count grow roughly like Fibonacci?

**Exercise 5 — Identifying LL.** Insert `30, 20, 10` into a BST. Which node becomes unbalanced? What is its BF? Which rotation is used?

**Exercise 6 — Identifying RR.** Insert `10, 20, 30`. Which node becomes unbalanced and in which direction must it rotate?

**Exercise 7 — Identifying LR.** Insert `30, 10, 20`. Why is a single right rotation at 30 not enough? Write the order of the two rotations.

**Exercise 8 — Identifying RL.** Insert `10, 30, 20`. Write the order of the two rotations and the final tree.

**Exercise 9 — Metadata update.** After a left rotation, why must the old node's height be updated before the new root's height?

**Exercise 10 — Complexity.** An AVL tree has one million nodes. Does height grow as `O(n)` or `O(log n)`? What is the worst-case complexity of search and insertion?

**Exercise 11 — Insertion vs. deletion.** Why does insertion only need to rebalance at the first lowest unbalanced node, whereas deletion may need to check multiple ancestors?

**Exercise 12 — Testing.** Name at least four invariants an AVL validator should check beyond confirming that inorder traversal is increasing.

### Selected Answer Hints

- **Exercise 1:** height `1 + max(3, 1) = 4`; `BF = 3 - 1 = +2`.
- **Exercise 2:** no; the difference is 2, whereas AVL allows at most 1.
- **Exercise 3:** `E=0`, `D=1`, `B=2`, `C=0`, `A=3`; BFs are `D=+1`, `B=+2`, `C=0`, `A=+2` for the given structure. This tree is not an AVL tree.
- **Exercise 4:** `N(0)=1`, `N(1)=2`, `N(2)=4`, `N(3)=7`, `N(4)=12`, `N(5)=20`.
- **Exercise 5:** node 30 has BF `+2`; right-rotate at 30.
- **Exercise 6:** node 10 has BF `-2`; left-rotate at 10.
- **Exercise 7:** the tree is tall on the left of 30 but leans right at 10; left-rotate at 10, then right-rotate at 30.
- **Exercise 8:** right-rotate at 30, then left-rotate at 10; the new subtree root is 20.
- **Exercise 9:** the old node sits lower and determines the new root's height; updating in reverse order reads stale metadata.
- **Exercise 10:** `O(log n)`; both worst-case search and insertion are `O(log n)`.
- **Exercise 11:** after insertion, rotating at the lowest unbalanced node restores the subtree height to its pre-insertion value; after deletion, height may continue to decrease at higher levels.
- **Exercise 12:** verify BST order against ancestor bounds, accurate stored heights, `|BF|≤1` at every node, unique node/key counts, and links forming no cycles or multi-parent nodes.

## 18. Takeaways

An AVL tree is a BST that maintains a balance invariant at **every node**: the height difference between its two subtrees is at most one. This lesson measures height in edges (`height(null)=-1`, leaf is 0) and defines `BF = height(left) - height(right)`, so a valid node has BF in `{-1, 0, +1}`. The balance condition leads to a Fibonacci-like minimum-node recurrence and guarantees `O(log n)` height. When insertion or deletion pushes BF out of bounds, the LL, RR, LR, and RL rotations restore shape while preserving BST order; after rotating, you must update the lower node's height first and then the new subtree root's height. As a result, AVL search, insertion, and deletion run in `O(log n)` worst-case time, at the cost of storing metadata and maintaining the invariant on every update.
