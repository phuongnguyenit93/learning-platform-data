# Full, Complete, Perfect, and Degenerate Binary Trees

## 1. Four Tree Shapes, Four Different Properties

An application needing priority-ordered storage or expression evaluation often uses a **binary tree**. However, not all binary trees share the same shape. One tree may require every internal node to have two children; another may fill positions from left to right; another places all leaves at the same depth. These shape constraints directly affect **height, node count, array storage, and algorithm performance**.

Four common concepts:

- **Full binary tree:** every node has **0 or 2 children**.
- **Complete binary tree:** every level before the last is completely filled; the last level is filled **contiguously from left to right**.
- **Perfect binary tree:** every internal node has 2 children and all leaves lie at the **same depth**; equivalently, every level is full.
- **Degenerate binary tree:** every internal node has **only 1 child**, so the tree forms a single chain.

Vietnamese terms like "đầy đủ", "hoàn chỉnh", and "hoàn hảo" are sometimes translated differently across texts. This lesson always includes the English names **full, complete, perfect** to prevent confusion. Some sources use "full" in a different sense; when solving exercises, rely on **definitions**, not just translations.

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, learners build foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while studying invariants, operations, and time/space complexity to choose the right structures. This lesson in the **Basic Trees** chapter focuses on binary tree shapes and their quantitative consequences.

After this lesson, you will be able to:

1. Identify and distinguish full, complete, perfect, and degenerate binary trees.
2. State conditions on child count, leaf depth, and position filling order.
3. Compute internal node count, leaf count, total nodes, and height for each type.
4. Check tree shapes algorithmically and in Python.
5. Explain why complete trees fit the array representation of binary heaps.
6. Analyze memory, recursion depth, and traversal costs in terms of node count and height.
7. Choose the right tree type for a problem without guessing from incomplete drawings.

## 2. Reviewing the Binary Tree Model

A **rooted binary tree** is an ordered tree in which each node has at most two child positions:

- **left:** left child.
- **right:** right child.

Either slot can be empty. Because the two positions are labeled left/right, swapping a left child to a right child normally creates a distinct ordered binary tree structure.

~~~text
          A
         / \
        B   C
       /     \
      D       E
~~~

Above, A has two children B and C; B has only left child D; C has only right child E. This tree is a **binary tree**, though not necessarily full, complete, or perfect.

### 2.1. Child Count of a Node

In a binary tree, a node's child count belongs to:

\[
\operatorname{childCount}(v)\in\{0,1,2\}.
\]

- 0 children: leaf node.
- 1 child: node with a single branch.
- 2 children: node with both left and right children.

**Do not infer that "binary tree" means "every node has two children".** A binary tree only places a maximum limit of two child slots.

### 2.2. Height Convention

In this lesson, **height h is counted in edges** from the root to the deepest leaf:

- Single-node tree: h = 0.
- Tree with root and one child: h = 1.
- A path of h edges has h+1 nodes.

If another reference counts height in **nodes**, results are larger by 1. Always verify the convention before applying formulas.

### 2.3. Related Terminology

- **Internal node:** a node with at least one child.
- **Leaf:** a node with no children.
- **Level/depth:** number of edges from root to node under depth(root)=0.
- **Last level:** the level at depth h containing the deepest leaves; for a complete tree, positions at this level are filled from left to right.

## 3. Full Binary Tree

A binary tree is **full** (also called *proper* or *strict*) if every node has:

\[
\boxed{\text{0 children or exactly 2 children}.}
\]

No node has **one child**. The tree can span multiple levels, and leaves are not required to lie at the same depth.

### 3.1. Full Example

~~~text
            A
           / \
          B   C
         / \
        D   E
~~~

- A has two children B, C.
- B has two children D, E.
- C, D, E have no children.
- No node has one child.

This is **full**. Yet it is not perfect because C is a leaf at depth 1 while D, E are at depth 2.

### 3.2. Non-Full Example

~~~text
            A
           / \
          B   C
         /
        D
~~~

B has only one child D, so the tree is **not full**. Even though the root has two children and most nodes are leaves, just **one internal node with one child** violates the full condition.

### 3.3. Full Does Not Require Left-to-Right Filling

~~~text
            A
           / \
          B   C
             / \
            D   E
~~~

All internal nodes A, C have two children; B, D, E are leaves. Hence the tree is **full**. Yet it is **not complete**: on the last level, C's two child slots are filled while B's child slots are empty. Nor is it perfect because B is a leaf at depth 1 while D and E are at depth 2.

### 3.4. Full Does Not Mean Every Node Has Two Children

Leaves are a valid exception: leaves have **0 children**. Interpreting "full" as every node having two children would wrongly exclude every finite tree, since a non-empty finite tree must have at least one leaf.

The exact condition is **every node has 0 or 2 children**.

## 4. Complete Binary Tree

A binary tree is **complete** when:

1. Every level **before the last level** is completely filled.
2. On the **last level**, nodes are placed contiguously from **left to right**, with no gaps preceding another node.

The last internal node may lack one child. Completeness does not require every internal node to have 2 children.

### 4.1. Complete Example

~~~text
            A
           / \
          B   C
         / \  /
        D  E F
~~~

Level 0 has A; level 1 has both B, C; the last level has D, E, F contiguously from left to right. This is **complete**.

Node C has only left child F and no right child; thus the tree is **not full**. This example shows complete **does not imply full**.

### 4.2. Non-Complete Example

~~~text
            A
           / \
          B   C
         /     \
        D       E
~~~

On the last level, D sits in B's left child slot, yet E sits in C's right child slot while intermediate slots remain unfilled. There is a **gap on the left before a node on the right**, so the tree is not complete.

### 4.3. Recognizing Completeness via Level-Order

Run left-to-right BFS. After encountering the **first empty child slot**, every child slot encountered afterward must also be empty. If a node appears after the first gap, the tree is not complete.

~~~text
Complete:
    A B C D E F None None None None None ...

Not complete:
    A B C D None None E ...
                      ^
          Node appears after an empty slot.
~~~

This is also why complete trees can be stored compactly in a **contiguous array** without saving null pointers between real nodes.

## 5. Perfect Binary Tree

A binary tree is **perfect** when:

- Every internal node has **exactly two children**.
- All leaves lie at the **same depth**.

Equivalently, **every level from 0 to h has all \(2^d\) nodes at level d**.

### 5.1. Perfect Example

~~~text
                A
              /   \
             B     C
            / \   / \
           D   E F   G
~~~

Here:

- Level 0 has \(1=2^0\) node.
- Level 1 has \(2=2^1\) nodes.
- Level 2 has \(4=2^2\) nodes.
- Every internal node has two children.
- All four leaves D, E, F, G lie at depth 2.

### 5.2. Perfect Is Simultaneously Full and Complete

If a tree is perfect:

- Every internal node has 2 children ⇒ **full**.
- All levels before the last are full, and the last level is also full ⇒ **complete**.

Therefore:

\[
\boxed{\text{Perfect}\Rightarrow\text{Full}\land\text{Complete}.}
\]

The converse is not always true: even when a tree is both full and complete, leaves can still lie at different depths. To be perfect, the tree must also have **all leaves at the same depth**.

### 5.3. Perfect Is the Case of Exact Level Symmetry

Perfect trees have symmetric node counts at every level. That makes node-count formulas especially simple. In practical applications, however, we do not always need a perfect tree; a complete tree is usually enough to store a heap efficiently, while search trees may require balancing by another criterion.

## 6. Degenerate Binary Tree

A binary tree is **degenerate** if every internal node has **only one child**. The tree takes the shape of a single path:

~~~text
    A
     \
      B
     /
    C
     \
      D
~~~

Each of A, B, C has just one child; D is a leaf. The tree may lean predominantly left (**left-skewed**), right (**right-skewed**), or alternate left/right across levels. What matters is that each internal node has only one continuing branch.

### 6.1. Degenerate Trees Are Not Full

For a degenerate tree with more than one node, every internal node has one child, violating the full condition. Thus it is **not full** and **not perfect**.

A tree skewed continuously to one side is still a valid binary tree: no node has more than two children. Yet its height grows linearly with node count.

### 6.2. Degenerate vs. Complete

~~~text
Degenerate:
    A
   /
  B
 /
C

Complete but not degenerate:
      A
     / \
    B   C
   /
  D
~~~

The complete tree in the second drawing has node A with two children, so it is not degenerate. Conversely, a degenerate tree with **n>2** fails to fill levels before the last under completeness rules. The boundary case n=2 with a single left child is still complete.

### 6.3. A Single Node Is a Boundary Case

A tree with just root R has no internal nodes. The statement "every internal node has one child" holds by **vacuous truth** because there are no internal nodes to violate it. Even so, in this lesson we call a tree **non-trivially degenerate** only when it has at least two nodes and every internal node has one child; a single-node tree is treated as a singleton tree, which can satisfy several other classifications.

## 7. Direct Comparison of the Four Tree Types

| Feature | Full | Complete | Perfect | Degenerate (non-trivial) |
| --- | --- | --- | --- | --- |
| Every internal node has 2 children | Yes | Not required | Yes | No |
| Has 1-child internal nodes | No | Possible | No | Yes, always 1 child |
| Levels before last are full | Not required | Yes | Yes | No for n>2 |
| Last level filled left to right | Not required | Yes | Yes and completely full | Possible, depending on branch direction |
| All leaves at same depth | Not required | Not required | Yes | Yes (only one leaf) |
| Single-branch chain shape | No for n>1 | Yes if n=2 and left child | No for n>1 | Yes |

Valid implications:

\[
\boxed{\text{Perfect}\Rightarrow\text{Full}\land\text{Complete}}
\]

For a non-empty binary tree, perfect is always full and complete. However, **being both full and complete is still not enough to conclude perfect**.

Specifically:

- Full **does not imply** complete.
- Complete **does not imply** full.
- Degenerate with n>1 is neither full nor perfect; it is complete only in the boundary case n=2 with a single left child.
- Full **and** complete can still fail to be perfect: some nodes on the second-to-last level can have two children while other nodes at that same level are leaves.

### 7.1. Minimal Distinguishing Examples

~~~text
FULL but not COMPLETE:

        A
       / \
      B   C
         / \
        D   E

COMPLETE but not FULL:

        A
       / \
      B   C
     / \  /
    D  E F

PERFECT (both full and complete):

        A
       / \
      B   C
     / \ / \
    D  E F  G

FULL AND COMPLETE BUT NOT PERFECT:

        A
       / \
      B   C
     / \ / \
    D  E F  G
   / \
  H   I

DEGENERATE:

    A
     \
      B
     /
    C
     \
      D
~~~

## 8. Node-Count Formulas for Full Binary Trees

Let:

- \(I\): number of internal nodes.
- \(L\): number of leaves.
- \(n=I+L\): total number of nodes.

In a full tree, every internal node has **exactly 2 children**, so total edges counted from parents is:

\[
E=2I.
\]

Every non-empty rooted tree has:

\[
E=n-1=I+L-1.
\]

Equating the two expressions:

\[
2I=I+L-1
\]

yields:

\[
\boxed{L=I+1.}
\]

Substituting into n:

\[
\boxed{n=2I+1=2L-1.}
\]

### 8.1. Consequences

- Leaf count is always **1 more than internal node count**.
- Total node count of a non-empty full tree is always **odd**.
- \(I=(n-1)/2\), \(L=(n+1)/2\).
- Given L, \(I=L-1\) and \(n=2L-1\).

For example, a full tree with I = 7 internal nodes:

\[
L=8,\qquad n=7+8=15.
\]

### 8.2. Apply with Care

The formula **L = I + 1** applies only to **full binary trees**, not all binary trees.

~~~text
      A
     / \
    B   C
   /
  D
~~~

This is not full because B has only one child. It has I = 2 (A, B) and L = 2 (C, D), not satisfying L = I+1.

## 9. Node-Count Formulas for Perfect Binary Trees

Let **h** be height in edges, with the root at depth 0 and all leaves at depth h.

Because every level is full, the number of nodes at depth d is:

\[
N_d=2^d,\qquad 0\le d\le h.
\]

Total nodes:

\[
n=\sum_{d=0}^{h}2^d
=1+2+4+\cdots+2^h.
\]

This is a geometric series:

\[
\boxed{n=2^{h+1}-1.}
\]

On the last level, all nodes are leaves:

\[
\boxed{L=2^h.}
\]

Internal nodes on levels 0 through h−1:

\[
\boxed{I=1+2+\cdots+2^{h-1}=2^h-1.}
\]

For h = 0, the tree is a single root and leaf; the formulas give \(n=1\), \(L=1\), \(I=0\).

### 9.1. Example: Perfect Tree of Height 3 Edges

~~~text
Depth 0:                1 node
                          A

Depth 1:                2 nodes
                        B   C

Depth 2:                4 nodes
                       D E F G

Depth 3:                8 nodes (leaves)

Total nodes = 1 + 2 + 4 + 8 = 15
Height h = 3
Leaves = 8
Internal nodes = 7
~~~

### 9.2. Deriving Height from Node Count

If n is known and the tree is guaranteed perfect:

\[
h=\log_2(n+1)-1.
\]

Because h is a non-negative integer, n+1 must be a power of 2. If n = 12, you cannot form a perfect binary tree of 12 nodes.

## 10. Formulas and Bounds for Complete Binary Trees

A complete tree fills every level before the last. With edge height h:

- Levels 0 through h−1 hold all \(2^h-1\) nodes.
- The last level holds at least 1 and at most \(2^h\) nodes.

For a non-empty tree:

\[
\boxed{2^h\le n\le2^{h+1}-1.}
\]

Hence:

\[
\boxed{h=\lfloor\log_2 n\rfloor.}
\]

### 10.1. Leaf Count of a Complete Tree

With 0-based array indexing as in Section 12, internal nodes occupy indices 0 through \(\lfloor n/2\rfloor-1\), while leaves occupy \(\lfloor n/2\rfloor\) through n−1. Thus:

\[
\boxed{I=\lfloor n/2\rfloor,\qquad
L=\lceil n/2\rceil.}
\]

This is a consequence of the **complete shape**, not a general formula for all binary trees.

### 10.2. Example: n = 10

For n = 10:

- \(h=\lfloor\log_2 10\rfloor=3\).
- Levels 0, 1, 2 are full, containing \(1+2+4=7\) nodes.
- The last level has \(10-7=3\) nodes in the three leftmost positions.
- \(I=\lfloor10/2\rfloor=5\).
- \(L=\lceil10/2\rceil=5\).

~~~text
            A
          /   \
         B     C
        / \   / \
       D   E F   G
      / \ /
     H  I J
~~~

This is complete because levels 0, 1, and 2 are full; the last level has three nodes H, I, J in the three leftmost positions. The tree is **not full** because E has only one child J. Leaves F, G, H, I, J sit at depths 2 or 3, so the tree is **not perfect** either.

With only H and I under D (omitting J), we get a 9-node tree that is **both full and complete yet not perfect**: E, F, G are leaves at depth 2, while H, I are at depth 3. This is a counterexample to the false claim that full plus complete always gives perfect.


### 10.3. Why Can a Complete Tree Have Leaves at Multiple Depths?

In the n = 10 figure, F and G are leaves at depth 2, whereas H, I, J are at depth 3. E is an internal node because it has child J. This is valid because completeness only constrains **left-to-right filling of the last level**, not that all leaves share the same depth.

Thus, complete **does not automatically mean perfect**. Full does not automatically mean complete either. Perfect must satisfy both **every internal node has 2 children** and **all leaves lie at the same depth**.

## 11. Height and Node Counts: Comparing Four Shapes

Let n be total nodes, h be height in edges, I be internal nodes, and L be leaves. For non-empty trees:

| Tree type | Node relationships | Height |
| --- | --- | --- |
| **Full** | \(L=I+1\), \(n=2I+1=2L-1\) | Depends on shape; not determined by n alone |
| **Complete** | \(I=\lfloor n/2\rfloor\), \(L=\lceil n/2\rceil\) | \(h=\lfloor\log_2 n\rfloor\) |
| **Perfect** | \(n=2^{h+1}-1\), \(I=2^h-1\), \(L=2^h\) | \(h=\log_2(n+1)-1\) |
| **Degenerate, n>1** | \(I=n-1\), \(L=1\) | \(h=n-1\) |

### 11.1. Example Table

| Example | n | I | L | h (edges) | Classification |
| --- | ---: | ---: | ---: | ---: | --- |
| Single node R | 1 | 0 | 1 | 0 | Full, complete, perfect |
| Perfect height 2 | 7 | 3 | 4 | 2 | Full, complete, perfect |
| Complete n=6 | 6 | 3 | 3 | 2 | Complete, not full, not perfect |
| Full and complete n=9 | 9 | 4 | 5 | 3 | Full, complete, not perfect |
| Degenerate n=5 | 5 | 4 | 1 | 4 | Degenerate |

**Note:** The complete n=6 example has levels: root; two children; last level with the three leftmost positions. One node on the second-to-last level has exactly one child, so it is not full. The n=9 example has every internal node with two children, yet has leaves at depths 2 and 3, so it is not perfect.

### 11.2. Comparing Height for the Same n

For n nodes:

- A degenerate tree has height **n−1**, the worst case.
- A complete tree has height **floor(log₂ n)**.
- A perfect tree is a special case of complete, with n equal to \(2^{h+1}-1\).
- A full tree can be very skewed or relatively balanced; the 0-or-2-children condition alone does not guarantee small h.

For example, a full tree can have one branch continue very deep while sibling branches terminate early. Hence, **full is not synonymous with balanced**.

## 12. Representing a Binary Tree with an Array

For a complete tree, nodes can be stored in **level-order** in a contiguous array without inserting gaps.

### 12.1. 0-Based Index Formulas

If a node is at index i:

\[
\boxed{
\begin{aligned}
left(i)&=2i+1,\\
right(i)&=2i+2,\\
parent(i)&=\left\lfloor\frac{i-1}{2}\right\rfloor
\quad(i>0).
\end{aligned}}
\]

In an array of n elements:

- Left child exists if \(2i+1<n\).
- Right child exists if \(2i+2<n\).
- Node at i = 0 is the root, with no parent.

### 12.2. Complete Example n = 10

~~~text
Index:   0  1  2  3  4  5  6  7  8  9
Value:   A  B  C  D  E  F  G  H  I  J

             A(0)
           /      \
        B(1)      C(2)
       /   \      /   \
    D(3)  E(4) F(5)  G(6)
    / \   /
 H(7) I(8) J(9)
~~~

Child indices of B(1) are 3 and 4; of C(2) are 5 and 6; of D(3) are 7 and 8; of E(4) are 9 and 10, yet index 10 is **not less than n**, so E has only left child J.

This illustrates why **complete does not imply full**: the last element can occupy a left child without a right sibling.

### 12.3. 1-Based Formulas

Some books use arrays starting at index 1:

\[
left(i)=2i,\qquad right(i)=2i+1,\qquad
parent(i)=\lfloor i/2\rfloor.
\]

Never mix the two indexing systems. When solving a problem or reading code, confirm whether **the root sits at index 0 or index 1** before applying formulas.

## 13. Why Does Complete Fit Binary Heaps?

A **binary heap** is normally represented by an array and maintains two main invariants:

1. **Shape invariant:** the tree is a complete binary tree.
2. **Heap-order invariant:** in a max-heap, parent key ≥ child keys; in a min-heap, parent key ≤ child keys.

A heap **does not need to be perfect**. It only needs completeness so nodes sit contiguously in an array without large wasted gaps.

Example max-heap:

~~~text
          90
        /    \
       70     80
      / \    /
     30 50  60

Level-order array:
[90, 70, 80, 30, 50, 60]
~~~

- Complete shape: positions are filled left to right.
- Max-heap order: 90 is greater than 70 and 80; 70 is greater than 30 and 50; 80 is greater than 60.
- The tree is not perfect because the last level is not full.

A complete tree may be **non-full**, like node 80 having only one left child 60. That does not stop it from being a valid heap.

### 13.1. Height and Heap Operations

With n elements, a complete tree has:

\[
h=\lfloor\log_2 n\rfloor.
\]

Thus moving from a node up to the root or from the root down to a leaf takes at most **O(log n)** steps. This supports:

- **Sift up** after insertion: O(log n).
- **Sift down** after extracting the extremum: O(log n).
- Inspecting the root element: O(1).
- Bottom-up heap construction: O(n), not O(n log n), using the standard algorithm.

If a heap degraded into a chain, height would become O(n) and this advantage would disappear. **Completeness is the shape condition bounding height**, while heap-order is the value condition.

## 14. Why Do Degenerate Trees Cause Problems for Search Trees?

A **binary search tree (BST)** enforces an ordering rule: left keys are smaller than the node, right keys are larger under the chosen comparator. Inserting sorted ascending data sequentially without rebalancing can turn a BST into:

~~~text
1
 \
  2
   \
    3
     \
      4
       \
        5
~~~

This is a right-skewed degenerate tree. With n nodes:

- Height h = n−1.
- Key search can traverse O(n) nodes.
- Insertion or deletion can also take O(n).
- Path recursion can reach depth O(n).

By contrast, a balanced BST keeps height O(log n), enabling O(log n) search/insert/delete under the balanced structure's rules.

**Note:** A BST need not be complete, full, or perfect. Structures like AVL or Red-Black trees enforce their own balancing rules; they can have one-child nodes and need not be perfect.

## 15. Full Trees and Construction from Expressions

A **binary expression tree** commonly has:

- Internal nodes representing binary operators such as addition, subtraction, multiplication, division.
- Leaves representing operands or constants.

If every operator has exactly two child operands, every internal node has two children; the expression tree is **full**. Yet it need not be complete or perfect.

~~~text
            +
           / \
          *   -
         / \ / \
        a  b c  d
~~~

All internal nodes have two children; all leaves lie at depth 2, so this tree is simultaneously **full, complete, and perfect**.

If an expression includes unary operators such as negating x, the syntax tree can have one-child internal nodes and is no longer full under the strict full-binary definition. The structure remains a valid binary tree.

## 16. Implementing Binary Nodes in Python

We use a small node class with two fields, **left** and **right**. The class does not automatically enforce full or complete shapes; those conditions are checked by separate functions.

~~~python
from dataclasses import dataclass


@dataclass(eq=False)
class BinaryNode:
    value: object
    left: "BinaryNode | None" = None
    right: "BinaryNode | None" = None


# Full but not complete.
full_not_complete = BinaryNode(
    "A",
    left=BinaryNode("B"),
    right=BinaryNode(
        "C",
        left=BinaryNode("D"),
        right=BinaryNode("E"),
    ),
)

# Complete but not full (6 nodes).
complete_not_full = BinaryNode(
    "A",
    left=BinaryNode(
        "B", BinaryNode("D"), BinaryNode("E")
    ),
    right=BinaryNode("C", BinaryNode("F"), None),
)

# Perfect height 2.
perfect = BinaryNode(
    "A",
    left=BinaryNode("B", BinaryNode("D"), BinaryNode("E")),
    right=BinaryNode("C", BinaryNode("F"), BinaryNode("G")),
)

# Right-skewed degenerate.
degenerate = BinaryNode(
    1,
    right=BinaryNode(
        2,
        right=BinaryNode(3, right=BinaryNode(4)),
    ),
)
~~~

**Note:** eq=False preserves object identity comparison. If two nodes hold the same value, they remain two distinct nodes in the tree. This helps when checking whether an object appears multiple times.

## 17. Writing Functions to Recognize the Four Shapes

The functions below assume the input is already a **valid binary tree**, meaning no cycles and no node object attached at two positions. Section 18 presents how to verify that condition.

### 17.1. Checking Full

A tree is not full if any node is found with **exactly one child**:

~~~python
def is_full(root: "BinaryNode | None") -> bool:
    if root is None:
        return False  # API convention: empty tree is unclassified.

    stack = [root]
    while stack:
        node = stack.pop()
        has_left = node.left is not None
        has_right = node.right is not None

        if has_left != has_right:
            return False
        if has_left:
            stack.append(node.left)
            stack.append(node.right)
    return True
~~~

The condition **has_left != has_right** catches the single-child case. If both children exist, checking continues; if neither exists, the node is a valid leaf.

### 17.2. Checking Complete via BFS

~~~python
from collections import deque


def is_complete(root: "BinaryNode | None") -> bool:
    if root is None:
        return False  # Lesson API convention.

    queue = deque([root])
    gap_seen = False

    while queue:
        node = queue.popleft()
        for child in (node.left, node.right):
            if child is None:
                gap_seen = True
            else:
                if gap_seen:
                    return False
                queue.append(child)
    return True
~~~

Once an empty child slot has been seen, any child node appearing later in left-to-right BFS order proves there is a **gap before a node**. If that never happens, the tree is complete.

### 17.3. Checking Perfect

~~~python
def is_perfect(root: "BinaryNode | None") -> bool:
    if root is None:
        return False  # Lesson API convention.

    stack = [(root, 0)]
    leaf_depth = None

    while stack:
        node, depth = stack.pop()
        left_exists = node.left is not None
        right_exists = node.right is not None

        if left_exists != right_exists:
            return False  # Internal node has only one child.

        if not left_exists:
            if leaf_depth is None:
                leaf_depth = depth
            elif depth != leaf_depth:
                return False
        else:
            stack.append((node.left, depth + 1))
            stack.append((node.right, depth + 1))

    return True
~~~

The function checks both conditions together: **every internal node has two children** and **all leaves share the same depth**. This is a direct way to check perfection without falsely assuming full and complete separately suffice.

### 17.4. Checking Degenerate

~~~python
def is_degenerate(root: "BinaryNode | None") -> bool:
    if root is None:
        return False

    stack = [root]
    has_internal = False

    while stack:
        node = stack.pop()
        children = [
            child for child in (node.left, node.right)
            if child is not None
        ]
        if len(children) == 2:
            return False
        if len(children) == 1:
            has_internal = True
            stack.append(children[0])

    # Only call non-trivially degenerate if there is at least one edge.
    return has_internal
~~~

This function returns False for empty trees and single-node trees under the **lesson convention**. For trees with at least two nodes, it returns True when every internal node has one child.

### 17.5. Testing the Samples

~~~python
full_complete_not_perfect = BinaryNode(
    "A",
    left=BinaryNode(
        "B",
        left=BinaryNode("D", BinaryNode("H"), BinaryNode("I")),
        right=BinaryNode("E"),
    ),
    right=BinaryNode(
        "C", BinaryNode("F"), BinaryNode("G")
    ),
)

single = BinaryNode("R")

assert is_full(full_not_complete)
assert not is_complete(full_not_complete)
assert not is_perfect(full_not_complete)

assert not is_full(complete_not_full)
assert is_complete(complete_not_full)
assert not is_perfect(complete_not_full)

assert is_full(perfect)
assert is_complete(perfect)
assert is_perfect(perfect)

assert is_full(full_complete_not_perfect)
assert is_complete(full_complete_not_perfect)
assert not is_perfect(full_complete_not_perfect)

assert is_degenerate(degenerate)
assert not is_full(degenerate)
assert not is_complete(degenerate)

assert is_full(single)
assert is_complete(single)
assert is_perfect(single)
assert not is_degenerate(single)
~~~

In particular, test **full_complete_not_perfect** is a crucial counterexample: a tree can be full and complete while its leaves still lie at different depths, making it non-perfect.

## 18. Validating a Binary Tree Before Classifying

The classification functions in Section 17 assume the input is a tree. Yet in Python, code can accidentally attach the same node in two places or form a cycle:

~~~text
Not a tree:

        A
       / \
      B   C
       \ /
        X

X is shared by two parents.

Cycle:
    A -> B -> C -> A
~~~

Without validation, DFS/BFS can double-count or run forever. We use identity to detect an object seen more than once:

~~~python
def validate_binary_tree(root: "BinaryNode | None") -> int:
    """Return node count; raise if there is a cycle or reused node."""
    if root is None:
        return 0
    if not isinstance(root, BinaryNode):
        raise TypeError("root must be BinaryNode or None")

    stack = [root]
    seen = set()

    while stack:
        node = stack.pop()
        identity = id(node)
        if identity in seen:
            raise ValueError("cycle or shared node")
        seen.add(identity)

        if node.left is not None:
            if not isinstance(node.left, BinaryNode):
                raise TypeError("left must be BinaryNode or None")
            stack.append(node.left)
        if node.right is not None:
            if not isinstance(node.right, BinaryNode):
                raise TypeError("right must be BinaryNode or None")
            stack.append(node.right)

    return len(seen)


assert validate_binary_tree(perfect) == 7
assert validate_binary_tree(degenerate) == 4
assert validate_binary_tree(None) == 0
~~~

### 18.1. Why Use id(node)?

In class BinaryNode, **eq=False** already sets equality to identity, yet using **id(node)** for the visited marker clarifies intent: we want to detect **the exact same object** appearing again, not two nodes holding equal values.

A tree may hold two distinct nodes with equal value 10. That is not a cycle or shared node:

~~~python
two_equal_values = BinaryNode(
    0, BinaryNode(10), BinaryNode(10)
)
assert validate_binary_tree(two_equal_values) == 3
~~~

### 18.2. Validation Cost

With n nodes, the function inspects each object and link at most once:

- **Time:** O(n).
- **Auxiliary space:** O(n) for the set and stack in the worst case.

If the structure is only built through invariant-preserving APIs, validation can run in **tests/debug** or on ingestion rather than on every classification. If trees arrive from JSON, files, or external services, validating before running algorithms is normally the safe choice.

## 19. Why Arrays Are Compact for Complete Trees but Wasteful for Degenerate Trees

In a complete tree, nodes in level-order occupy **contiguous indices 0 through n−1**. An array of n slots suffices; no parent/child pointers are stored and there are no gaps in between.

In an arbitrary tree, using the binary index formulas can create **a great many empty slots**.

### 19.1. Right-Skewed Tree

~~~text
    A
     \
      B
       \
        C
         \
          D
~~~

Under 0-based formulas:

- A at index 0.
- B at index 2.
- C at index 6.
- D at index 14.

Only 4 nodes exist, yet placing D at index 14 requires an array of at least **15 slots**. For a right-skewed path of h edges, the last node's index is:

\[
i_h=2^{h+1}-2.
\]

The array needs around \(2^{h+1}-1\) slots while the tree holds only h+1 nodes. This is exponential waste.

### 19.2. Left-Skewed Tree

~~~text
        A
       /
      B
     /
    C
   /
  D
~~~

Indices are 0, 1, 3, 7, ...; a node at depth d has index \(2^d-1\). The array also requires exponentially many slots in depth despite storing only one node per level.

### 19.3. Choosing a Representation

| Shape/need | Typically suitable representation |
| --- | --- |
| Complete tree, especially binary heap | Contiguous array |
| Binary tree with many empty slots, large height | Nodes with left/right pointers |
| General tree with arbitrary child counts | Children list or first-child/next-sibling |
| Frequent upward parent traversal | Add parent links |
| Node lookup by ID | ID → Node hash map paired with tree structure |

**Do not choose an array merely because the tree is binary.** Array efficiency depends strongly on complete or nearly complete shape.

## 20. Complexity Analysis by Shape

Let n be node count, h be height in edges, and w be maximum nodes on a single level. If an algorithm must visit the whole tree, time is typically **O(n)** regardless of whether the tree is full, complete, perfect, or degenerate. The big difference lies in **depth and auxiliary space**.

| Shape | Height h | Recursive DFS: stack | BFS: peak queue |
| --- | --- | --- | --- |
| Perfect | \(\log_2(n+1)-1\) | O(log n) | O(n) at widest level |
| Complete | \(\lfloor\log_2 n\rfloor\) | O(log n) | O(n) at widest level |
| Degenerate, n>1 | n−1 | O(n) | O(1) when one node per level |
| Arbitrary full | Can be linear in n | O(h), possibly O(n) | Depends on width |

**BFS can require an O(n) queue** on perfect/complete trees because the last level can hold nearly half the total nodes. Conversely, a degenerate tree has a tiny queue yet a deep recursive DFS stack.

### 20.1. Full-Tree Traversal

On a valid tree, DFS and BFS each visit every node once and every edge once:

\[
T(n)=O(n).
\]

If keeping the full traversal order in a list, the output requires an extra **O(n)** space. If processing in place without storing the output, recursive DFS auxiliary space is O(h), while BFS is O(w).

### 20.2. Value Search

In a binary tree **with no ordering rule**, searching for an arbitrary value may visit all O(n) nodes. Perfect or complete shape **does not automatically turn a tree into a BST**.

If the tree is a BST, search cost depends on height h:

- Balanced: O(log n).
- Degenerate: O(n).

Do not confuse the **complete** shape invariant with **BST** or **heap-order** value invariants; they solve different problems.

## 21. Edge-Case and Shape-Property Testing

When implementing a classifier, test at least these cases:

| Case | Full | Complete | Perfect | Degenerate (non-trivial) |
| --- | --- | --- | --- | --- |
| Empty tree | No per this API | No per this API | No per this API | No |
| Single node | Yes | Yes | Yes | No |
| Tree with only root and one left child | No | Yes | No | Yes |
| Root with two leaves | Yes | Yes | Yes | No |
| Full yet missing left-side fill | Possible | No | No | No |
| Complete with one left child on last level | No | Yes | No | Not necessarily |
| Full + complete yet leaves at multiple depths | Yes | Yes | No | No |
| Single-branch chain n>1 | No | No | No | Yes |

### 21.1. Verifying Outputs on Samples

~~~python
def shape_report(root):
    validate_binary_tree(root)
    return {
        "full": is_full(root),
        "complete": is_complete(root),
        "perfect": is_perfect(root),
        "degenerate": is_degenerate(root),
    }


assert shape_report(full_not_complete) == {
    "full": True,
    "complete": False,
    "perfect": False,
    "degenerate": False,
}

assert shape_report(complete_not_full) == {
    "full": False,
    "complete": True,
    "perfect": False,
    "degenerate": False,
}

assert shape_report(perfect) == {
    "full": True,
    "complete": True,
    "perfect": True,
    "degenerate": False,
}

assert shape_report(full_complete_not_perfect) == {
    "full": True,
    "complete": True,
    "perfect": False,
    "degenerate": False,
}

assert shape_report(degenerate) == {
    "full": False,
    "complete": False,
    "perfect": False,
    "degenerate": True,
}
~~~

### 21.2. A Tree Can Belong to Multiple Categories

Classification labels are not mutually exclusive:

- A perfect tree is also full and complete.
- A single-node tree under this lesson's convention is full, complete, and perfect.
- The 9-node tree from earlier is full and complete yet not perfect.
- A complete tree need not be full.

Hence, a classification API should return **multiple boolean flags**, rather than forcing a tree into a single mutually exclusive label.

### 21.3. Property Tests for Node-Count Formulas

For a valid full tree, after counting I and L, verify:

\[
L=I+1,\qquad n=2I+1.
\]

For complete, check:

\[
I=\lfloor n/2\rfloor,\qquad L=\lceil n/2\rceil.
\]

For perfect, check:

\[
n=2^{h+1}-1,\qquad L=2^h.
\]

These formulas are **necessary conditions** for the respective tree types, yet matching a few numbers alone does not prove the shape is valid. Combine them with structural checks or proofs from invariants.

## 22. Mini Project: Binary Tree Shape Classifier

**Context:** A learning library accepts binary trees from users and wants to display properties: full, complete, perfect, degenerate; node count, leaf count, internal node count, height, and recommended storage representation.

### 22.1. Requirements

Build an analysis function:

~~~text
analyze(root)
    -> valid
    -> node_count
    -> leaf_count
    -> internal_count
    -> height
    -> full
    -> complete
    -> perfect
    -> degenerate
    -> recommended_representation
~~~

### 22.2. Input Contract

- Every node is BinaryNode or None.
- No cycles or same node object in two positions.
- The tree root has no parent (this model stores no parent field).
- Value fields may duplicate; distinguish nodes by identity.
- An empty tree is reported valid, with classification flags False under the lesson API, node count 0, and height −1.

### 22.3. Classification Rules

1. **Full:** no node with exactly one child.
2. **Complete:** level-order has no node after the first empty child slot.
3. **Perfect:** every internal node has two children and all leaves share the same depth.
4. **Degenerate:** non-empty tree with at least one edge where every internal node has one child.
5. **Representation:** complete trees can use an array; skewed trees or trees with many gaps should use linked nodes.

### 22.4. Minimum Input Test Suite

| Case name | Structure | Expected result |
| --- | --- | --- |
| Empty | None | valid, n=0, height=-1 |
| Singleton | R only | full, complete, perfect |
| Full-only | A has two children; right branch deeper | full=True, complete=False |
| Complete-only | A,B,C,D,E,F with F as C's left child | complete=True, full=False |
| Perfect | 7 nodes, three full levels | full=True, complete=True, perfect=True |
| Full + complete, not perfect | 9 nodes as in Section 7 example | full=True, complete=True, perfect=False |
| Degenerate | 5 nodes in a chain | degenerate=True |
| Shared child | One node attached at two positions | invalid |
| Cycle | One node pointing back to an ancestor | invalid |

### 22.5. Evaluating Storage Options

For each valid tree, recommend:

- Level-order array if complete.
- Nodes with left/right if many empty slots exist or height is large.
- An ID → Node map if node lookup by ID is needed.

Explain memory cost: complete arrays require O(n) slots; linked trees require O(n) nodes and references; array representation for degenerate trees can require O(2^h) slots due to empty gaps.

### 22.6. Completion Criteria

A solution meets requirements when:

- Cycles and shared nodes are caught before classification.
- Full/complete/perfect/degenerate functions return accurate results on all sample cases.
- Full + complete is not confused with perfect.
- Formulas for I, L, n, h are cross-checked against actual counts.
- Empty-tree and edge-height conventions are clearly documented.
- Choosing array vs. node representation is justified by shape.

## 23. Practice Exercises and Hints

### Exercise 1 — Classifying a Tree

~~~text
        A
       / \
      B   C
     / \  /
    D  E F
~~~

Determine whether this tree is full, complete, perfect, or degenerate.

**Hint:** Complete because the last level D,E,F is filled left to right; not full because C has only one child; not perfect because C is a one-child internal node and leaves are not at the same depth; not degenerate because A has two children.

### Exercise 2 — Full but Not Complete

~~~text
        A
       / \
      B   C
         / \
        D   E
~~~

Why is this tree full yet not complete?

**Hint:** Every internal node has two children; however, the last level has D,E under C while positions under B remain empty, leaving a gap before nodes.

### Exercise 3 — Full and Complete Yet Not Perfect

~~~text
        A
       / \
      B   C
     / \ / \
    D  E F  G
   / \
  H   I
~~~

Count n, I, L, height, and classify.

**Hint:** n=9, I=4 (A,B,C,D), L=5 (E,F,G,H,I), h=3. The tree is full and complete, yet not perfect because leaves lie at depths 2 and 3.

### Exercise 4 — Complete n = 6

A complete tree has n=6. Compute h, I, L. Can the last internal node have only a left child?

**Hint:** h=floor(log₂6)=2, I=3, L=3. Yes; the last internal node on the second-to-last level can have one left child in the first remaining open slot.

### Exercise 5 — Perfect of Height 4

A perfect binary tree has height 4 edges. Compute total nodes, internal nodes, and leaves.

**Hint:** n=2⁵−1=31, I=2⁴−1=15, L=2⁴=16.

### Exercise 6 — Full with 20 Leaves?

A full tree has L=20 leaves. Compute I and n. Is n even or odd?

**Hint:** I=L−1=19, n=39; n is always odd for a non-empty full tree.

### Exercise 7 — 12-Node Degenerate Tree

A non-trivially degenerate binary tree has 12 nodes. Compute leaf count, internal node count, and height.

**Hint:** L=1, I=11, h=11 edges.

### Exercise 8 — Perfect or Complete?

A complete tree has nodes on the last level filling only the two leftmost positions, while all earlier levels are full. Is the tree guaranteed perfect?

**Hint:** No. If the last level is not full, there are still leaves on the second-to-last level, so it is not perfect.

### Exercise 9 — Is Full Balanced?

A tree has every internal node with two children, yet one branch is 20 edges deep while other branches end early. Is the tree full? Can you conclude it is balanced?

**Hint:** It can be full; you cannot conclude it is balanced. Full checks only child counts, without constraining leaves to equal depths.

### Exercise 10 — Array Index Formulas

In a 0-based complete tree array, where are the left/right children of the node at index 5? If n=10, which children exist?

**Hint:** left=11, right=12; neither is less than 10, so node 5 has no children in the array.

### Exercise 11 — Array for a Right-Skewed Tree

A right-skewed tree has 8 nodes. What is the last node's index under 0-based formulas? At least how many array slots are needed?

**Hint:** Depth h=7; last index = 2⁸−2=254; 255 slots are needed to store 8 nodes.

### Exercise 12 — Checking Complete

Why can the BFS algorithm using a `gap_seen` flag detect non-complete trees? Explain using a tree with a right child missing its left sibling.

**Hint:** An empty left child slot creates a gap; if a right child or any subsequent node exists, it appears after the gap and violates left-to-right filling order.

### Exercise 13 — Distinguishing Full from Perfect

A full tree has I=5. Compute n and L. Can you determine height or confirm perfection from I alone?

**Hint:** n=11, L=6. Insufficient data to know height or equal leaf depth; exact shape is needed.

### Exercise 14 — Can Degenerate Be Complete?

A non-trivially degenerate tree has only left children at every internal node. Can it be complete?

**Hint:** Yes in the boundary case n=2 if the root has a left child. For paths longer than 2 nodes, even if every edge goes left, the second-to-last level is incomplete so the tree is not complete. For instance, in A-left-B-left-C, B is the sole node at level 1, whereas level 1 must have both slots filled before advancing to the last level.

### Exercise 15 — Choosing a Structure for a Heap

An application must continually insert elements and extract the maximum. Why does a complete binary tree suit a max-heap? Are full or perfect required?

**Hint:** Completeness bounds height to O(log n) and enables gap-free array storage; a heap requires the complete shape invariant and max-heap order. Neither full nor perfect is required.

### Exercise 16 — Distinguishing BST and Heap

A complete tree satisfies max-heap order. Can you use binary search to find an arbitrary key in O(log n)?

**Hint:** No. A heap only ensures parents ≥ children, not all left keys smaller and all right keys larger. Searching an arbitrary key can take O(n).

### Exercise 17 — Checking Full and Complete Independently

Why should you not classify a tree as complete simply by checking odd node counts or leaf formulas?

**Hint:** Node counts do not prove left-to-right position filling. You must inspect structure via BFS or array invariants.

### Exercise 18 — Empty and Single-Node Trees

State the lesson's API conventions for empty trees and single-node trees. Why must they be published explicitly?

**Hint:** Empty trees are excluded from classification labels; a single node is full, complete, and perfect, yet not degenerate under the non-trivial convention. Other references may adopt different conventions.

### Exercise 19 — Checking Shared Child

A BinaryNode X is attached as both the left child and right child of A. Why is the structure no longer a valid binary tree under the single-parent-per-node model?

**Hint:** X has two paths/parent links from the root and is shared in two slots; you must clone the node or choose a single link depending on domain logic.

### Exercise 20 — Writing a Classifier

Implement shape_report for an arbitrary tree returning the four flags full/complete/perfect/degenerate, then test at least 8 cases from the table in Section 22.

**Hint:** Validate first; then run independent checks. Never infer perfect solely from full and complete.

## 24. Checklist and Summary

When reading a binary tree problem, ask:

1. **Full:** Does every node have 0 or 2 children?
2. **Complete:** Are all levels before the last full, and is the last level packed contiguously left to right?
3. **Perfect:** Does every internal node have 2 children and do all leaves lie at the same depth?
4. **Degenerate:** Does every internal node have one child, forming a chain?
5. **Empty/singleton:** Which conventions does the API use?
6. **Height:** Counting edges or nodes?
7. **Formulas:** Did you pick the formula matching the tree type?
8. **Representation:** Will an array benefit from completeness or waste empty slots?
9. **Traversal:** DFS needs stack in h; BFS needs queue in w?
10. **Application:** Are we discussing tree shape, BST-order, or heap-order?
11. **Validation:** Are there cycles or nodes shared across two positions?
12. **Testing:** Have you included a full + complete yet non-perfect counterexample?

### Key Points to Remember

- **Full:** every node has 0 or 2 children; \(L=I+1\), \(n=2I+1\).
- **Complete:** earlier levels full; last level filled left to right; \(h=\lfloor\log_2 n\rfloor\).
- **Perfect:** every internal node has 2 children and all leaves share the same depth; \(n=2^{h+1}-1\), \(L=2^h\).
- **Degenerate:** every internal node has one child; for n>1, h=n−1.
- Perfect implies full and complete, yet **full plus complete is not necessarily perfect**.
- Completeness supports compact array storage and serves as the shape invariant of binary heaps.
- Tree shape determines height, thereby affecting stack space and algorithm cost.

**Conclusion:** The four terms describe **distinct shape invariants**. Full governs child count per node; complete governs level-by-level filling order; perfect demands equal leaf depths and all levels full; degenerate describes a long path with one child per internal node. Distinguishing them accurately helps you compute node counts and height, choose between array and linked representations, and understand why binary heaps need completeness while BSTs need height control. When classifying, inspect **child counts, leaf depths, and empty slots** directly, rather than guessing from names or symmetric-looking drawings.
