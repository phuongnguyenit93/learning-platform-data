# Binary Trees and the Maximum-Two-Children Limit

> **Course:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Scope:** Build data structure foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs. Learn invariants, operations, and time/space complexity to choose the right structure for each problem.  
> **Chapter:** Basic Trees

## Learning Objectives

After this lesson, you will be able to:

1. Define a **binary tree** and explain accurately why **each node has at most two child nodes**, distinguishing left child, right child, and the no-child case.
2. Recognize **root, parent, child, leaf, internal node, edge, depth, level, height, and subtree**; determine whether a diagram satisfies tree invariants.
3. Apply bounds on node count at depth d, node count by height h, and the relationship between leaves and two-child nodes.
4. Distinguish an **arbitrary binary tree** from **full/proper, perfect, complete, balanced** binary trees, binary search trees (BSTs), and heaps.
5. Represent trees using **nodes with left/right** or **arrays with child index formulas**, recognizing trade-offs in memory and tree shape.
6. Implement **preorder, inorder, postorder, and level-order** traversals, count nodes/compute height, and analyze time and space costs.

## 1. From Linear Structures to Branching Structures

Arrays, linked lists, stacks, and queues typically represent a **sequence** of elements in a linear order. Trees represent **hierarchical relationships**, where one node can connect to multiple child nodes at the next layer.

Example document category tree:

~~~text
                     Documents
                     /        \
                  Study       Work
                 /    \           \
              Math    CS         Reports
~~~

In this example, each item has **at most two direct child branches**. That structure can be represented as a **binary tree**.

The key point is not the name "binary" or whether two branches appear in a drawing; what matters is that **each node has exactly two distinct child slots: left and right**. Each slot can hold a subtree or be empty.

A binary tree can legitimately have nodes with only one child or no children at all. For instance:

~~~text
       A              A             A
      /                \           / \
     B                  B         B   C

  One left child   One right child  Two children
~~~

The first two trees are **structurally different**, even though both contain values A and B: whether B is on the left or right is part of the representation.

## 2. Exact Definition of a Binary Tree

A **rooted binary tree** is defined recursively:

1. An **empty tree** is a binary tree.
2. A **root node**, together with a **left binary tree** and a **right binary tree**, forms a binary tree. Either subtree may be empty.

~~~text
BinaryTree :=
    EMPTY
    or
    Node(value, left: BinaryTree, right: BinaryTree)
~~~

Because each node has two **link slots** left/right, each of which may be empty, the **actual child count** can only be **0, 1, or 2**.

| Actual children | Representation | Meaning |
| ---: | --- | --- |
| **0** | left = None, right = None | Leaf node |
| **1** | Only one of left/right is not None | Node with one left child **or** one right child |
| **2** | Both left and right are not None | Node with two children |
| **3 or more** | Cannot be represented directly by two left/right slots | **Not** a binary tree under this specification |

**At most two children does not mean at most two descendants.** A node has up to two direct children, and each child can itself have two children. Thus the whole tree can still contain millions of nodes.

### A Long Single-Branch Tree Is Still a Binary Tree

~~~text
    A
     \
      B
       \
        C
         \
          D
~~~

Each node has at most one child, so this structure is a **binary tree**, even though it looks much like a linked list.

### What About a Node with Three Direct Children?

~~~text
          A
        / | \
       B  C  D
~~~

If B, C, and D are all **direct children of A**, this is **not** a binary tree. It can be a general tree or a tree type whose degree permits at least three children.

You cannot "reassign D as a grandchild" while claiming to preserve the original parent–child relationships: that **changes the logical structure**. In some applications, a general tree can be **encoded** via first-child/next-sibling (*left-child/right-sibling*), yet the pointers then carry different meanings than left/right children of an ordinary binary tree.

## 3. Structural Terminology to Master

Consider the running tree used throughout the lesson:

~~~text
                 A
               /   \
              B     C
             / \     \
            D   E     F
~~~

By convention:

- **A** is the **root**; the root has no parent.
- **B and C** are **direct children** of A; A is the **parent** of B and C.
- **B** is the **left** child of A; **C** is the **right** child of A.
- **D and E** are children of B; **F** is the right child of C.
- **D, E, F** are **leaves** because they have no children.
- **A, B, C** are **internal nodes** because each has at least one child.
- Path **A → B → E** consists of two **edges**.
- **Subtree rooted at B** consists of B, D, E; subtree rooted at C consists of C, F.

| Concept | Definition in this lesson | Example |
| --- | --- | --- |
| **Root** | Starting node of a non-empty tree | A |
| **Parent** | Node with a direct link to a child node | Parent of E is B |
| **Leaf** | Node with no children | D, E, F |
| **Siblings** | Nodes sharing the same parent | B and C; D and E |
| **Ancestor** | Node on the path from root to a node, excluding the node itself | A and B are ancestors of D |
| **Descendant** | Node lying below a node along one or more edges | D, E are descendants of B |
| **Depth** | Number of edges from root to node | depth(A)=0, depth(F)=2 |
| **Level** | Used equal to depth here, root level = 0 | D, E, F are at level 2 |
| **Height** | Number of edges on longest path from a node to a leaf | height(A)=2, height(B)=1 |

**Convention note:** Some references number root level as **1** or define height by **node count** instead of **edge count**. This lesson fixes **depth(root)=0**, **height(leaf)=0**, **height(empty tree)=-1**. Always state your convention when using formulas.

## 4. Invariants: Not Every Graph with At Most Two Downward Edges Is a Tree

The condition "each node has at most two children" is **necessary**, yet not sufficient if pointer data is wired arbitrarily. A valid binary tree also has structural invariants:

1. If non-empty, there is **exactly one root**.
2. Every non-root node has **exactly one parent** within the tree; the root has no parent.
3. **No cycles**: following child links never returns to an ancestor node.
4. Every node in the tree is **reachable from the root** via a unique path.
5. Each node has at most **one left child** and **one right child**; if both exist, they must be **two distinct nodes**.
6. A node's left and right subtrees do not share the same node in a way that creates **multiple parents**.

### Error 1 — Cycle

~~~text
A.left = B
B.right = A

A -> B
^    |
|____|
~~~

Each node still has at most two child references, yet the structure contains a **cycle**, so it is not a valid tree. A naive recursive traversal can run until stack overflow.

### Error 2 — Two Paths to the Same Node

~~~text
       A
      / \
     B   C
      \ /
       D       (D is the SAME object)
~~~

If B.right and C.left both point to the **same node D**, then D has **two parents**. This is a **directed graph** with node sharing, not a tree under the definition above.

### Error 3 — One Object as Both Left and Right Child

~~~text
A.left  = X
A.right = X
~~~

A has two **links**, yet both point to **one object X**. X receives two paths from A, so this is not a valid binary tree under the **unique path** invariant.

**What to check in code:** Do not merely count non-None child pointers—also ensure **node identity** and connectivity do not violate tree properties.

## 5. Upper Bound on Nodes by Depth

A node can spawn at most two children. Therefore:

~~~text
Level 0: at most 1 node   = 2^0
Level 1: at most 2 nodes  = 2^1
Level 2: at most 4 nodes  = 2^2
Level 3: at most 8 nodes  = 2^3
...
Level d: at most 2^d nodes
~~~

### Proof by Induction

- **Base case:** Level 0 has at most one root, which equals 2^0.
- **Inductive step:** If level d has at most 2^d nodes, each having at most 2 children, then level d+1 has at most **2·2^d = 2^(d+1)** nodes.

Hence for all d ≥ 0:

\[
N_{\text{level }d} \le 2^d.
\]

**"At most" does not mean always full in practice.** In the sample tree A–F, level 2 has only **D, E, F = 3 nodes**, less than the bound **4**.

### Reference Table

| Depth d | Maximum nodes at level d |
| ---: | ---: |
| 0 | 1 |
| 1 | 2 |
| 2 | 4 |
| 3 | 8 |
| 4 | 16 |
| 5 | 32 |

This bound follows directly from **at most two children**, without assuming the tree is value-ordered like a BST.

## 6. Relationship Between Node Count n and Height h

With height **h measured in edges**, a non-empty tree has levels 0 through h. Maximum total node count is the geometric sum:

\[
n \le 1+2+4+\cdots+2^h = 2^{h+1}-1.
\]

When **every level is full**, equality holds; that is the case of a **perfect binary tree**.

Example:

~~~text
           A                     h = 2
         /   \
        B     C
       / \   / \
      D   E F   G

n = 7 = 2^(2+1) - 1
~~~

### Lower Bound on n in Terms of h

If a non-empty tree has height h, there must exist at least **one root-to-leaf path of h edges**, i.e., at least h+1 nodes:

\[
h+1 \le n \le 2^{h+1}-1.
\]

The lower bound is reached when the entire tree is a **single-child chain**:

~~~text
A -> B -> C -> D

n = 4, h = 3 = n - 1
~~~

### Deriving Height Bounds Given n

For n ≥ 1:

\[
\lceil\log_2(n+1)\rceil - 1 \le h \le n-1.
\]

Where:

- **Minimum height** by shape is on the order of **O(log n)**.
- **Maximum height** is **n−1**, i.e., **O(n)** if the tree is completely skewed.
- The condition **at most two children does not automatically guarantee h = O(log n)**.

| Node count n | Minimum possible height | Maximum possible height |
| ---: | ---: | ---: |
| 1 | 0 | 0 |
| 3 | 1 | 2 |
| 7 | 2 | 6 |
| 15 | 3 | 14 |

**Empty tree case:** Under this lesson's convention, n=0 gives h=-1; the bounding formulas above in terms of n are stated only for n≥1.

## 7. How Does Leaf Count Relate to Two-Child Nodes?

For a **non-empty binary tree**, let:

- **n0:** Number of nodes with **0 children** — leaf count.
- **n1:** Number of nodes with **1 child**.
- **n2:** Number of nodes with **2 children**.

Total nodes:

\[
n=n_0+n_1+n_2.
\]

Each one-child node contributes one parent–child link; each two-child node contributes two links. Total edges:

\[
E=n_1+2n_2.
\]

Because a connected acyclic tree has **E=n−1**, it follows that:

\[
n_0+n_1+n_2-1=n_1+2n_2
\quad\Rightarrow\quad
\boxed{n_0=n_2+1}.
\]

**Notable invariant:** The number of leaves equals **the number of two-child nodes plus one**, regardless of how many one-child nodes the tree has.

For tree A–F in Section 3:

~~~text
Leaves:       D, E, F  -> n0 = 3
One child:    C        -> n1 = 1
Two children: A, B     -> n2 = 2

Check: n0 = n2 + 1 = 3
Total nodes: n = 3 + 1 + 2 = 6
Total edges: E = 1 + 2*2 = 5 = n-1
~~~

Do not apply **n0=n2+1** to an **empty tree** where n0=n2=0 by convention; the formula requires a **non-empty** tree.

## 8. Four Commonly Confused Shape Concepts

An **arbitrary binary tree** only requires at most two children and structural invariants. Certain tree types add constraints on **child counts** or **node placement**.

### 8.1. Full / Proper / Strict Binary Tree

**Full binary tree** in standard data structures usage: **every node has either 0 children or exactly 2 children**; there are no one-child nodes.

~~~text
       A
      / \
     B   C
        / \
       D   E

Full: A and C have 2 children; B, D, E have 0 children.
~~~

Full **does not mean** leaves must all be at the same depth. A full tree can be neither complete nor perfect. To avoid terminology differences across texts, state the condition verbatim: **0 or 2 children**.

### 8.2. Perfect Binary Tree

A **perfect binary tree** has:

1. Every internal node has **exactly two children**.
2. **All leaves are at the same depth**.

~~~text
       A
      / \
     B   C
    / \ / \
   D  E F  G

Perfect; n = 7, h = 2.
~~~

Perfect is the case reaching the **maximum node count 2^(h+1)-1** for height h. Perfect is also full.

### 8.3. Complete Binary Tree

In the **complete binary tree** terminology used for heaps, all levels **except the last are full**, and nodes on the last level are filled **from left to right, leaving no gaps**.

~~~text
        A
      /   \
     B     C
    / \   /
   D   E F

Complete: last level has D, E, F in left-to-right order.
But NOT full: C has only one child.
~~~

Non-complete example:

~~~text
        A
      /   \
     B     C
            \
             F

Not complete: missing positions before F at level 2.
~~~

Complete **need not** be perfect; a perfect tree is always complete.

### 8.4. Balanced Tree

**Balanced** generally refers to controlling subtree heights to avoid overly long paths. However, **each balanced tree family has its own invariant**:

- AVL specifies that the height difference between left and right subtrees at each node is at most 1.
- Red–Black trees use color rules and black-height instead.
- A binary tree is **not called AVL** merely because it looks fairly even in a drawing.

With proper self-balancing search tree families, height is kept at **O(log n)**. That is an **extra guarantee** of the variant, **not** inferred automatically from the max-two-children condition.

### Shape Comparison Table

| Tree type | Identifying condition | Can have 1-child nodes? | All leaves at same depth? |
| --- | --- | --- | --- |
| Arbitrary binary tree | Each node at most two children | Yes | Not required |
| Full/proper | Nodes have 0 or 2 children | No | Not required |
| Perfect | Full and all leaves at same depth | No | **Yes** |
| Complete | Levels before last full; last level packed left | Yes, as shape permits | Not required |
| Balanced | Per specific balance invariant | Possible | Not required |

**Note:** Vietnamese translations of "full" and "complete" are not uniform across textbooks. When solving exercises, rely on **definitions by conditions**, avoiding reliance solely on translated terms like "đầy đủ/hoàn chỉnh".

## 9. Two Common Representations: Linked Nodes and Arrays

### 9.1. Each Node Has Left and Right

The most direct approach is creating an object holding:

~~~text
Node:
    value
    left  -> Node or None
    right -> Node or None
~~~

Python example:

~~~python
class Node:
    __slots__ = ("value", "left", "right")

    def __init__(self, value, left=None, right=None):
        self.value = value
        self.left = left
        self.right = right


# Sample tree:
#
#           A
#          / \
#         B   C
#        / \   \
#       D   E   F
root = Node(
    "A",
    left=Node("B", Node("D"), Node("E")),
    right=Node("C", right=Node("F")),
)
~~~

**Pros:**

- Natural for sparse, skewed trees of any height.
- No need to reserve array slots for nonexistent child positions.
- Easy to attach extra per-node fields such as parent, subtree size, or height if needed.

**Trade-offs:**

- Each node stores two left/right references even with 0 or 1 child.
- Objects and allocators can add metadata, alignment, and padding.
- Nodes can be scattered in memory, reducing locality compared to a contiguous array.

With n nodes, memory for node objects and links is typically **O(n)**, excluding value payload sizes. Yet O(n) does not specify the exact byte count per language/runtime.

### 9.2. Array Representation by Binary Tree Position

If a tree is **complete** or nearly complete, nodes can be placed in **level-order from left to right** into an array.

With **0-based indexing**:

~~~text
Node at index i:
    left child  = 2*i + 1
    right child = 2*i + 2
    parent      = (i - 1) // 2, when i > 0
~~~

Perfect tree example:

~~~text
              A(0)
             /    \
          B(1)    C(2)
          /  \    /  \
        D(3) E(4) F(5) G(6)

Array: [A, B, C, D, E, F, G]
~~~

In a **complete binary tree**, nodes occupy a contiguous prefix **0..n−1** under this numbering, because there are no gaps before the last position. This is why **binary heaps** are commonly stored in arrays.

### Sparse Trees Can Waste Array Space

~~~text
       A(0)
         \
          B(2)
            \
             C(6)
               \
                D(14)
~~~

There are only **4 nodes**, yet placing D at index 14 by the direct formula requires representing at least **15 slots**, mostly empty. If a right-child chain extends h levels, the last index can grow near **2^(h+1)** despite having only h+1 nodes.

Therefore, arrays with **2i+1, 2i+2** work best for complete/nearly complete shapes; do not mechanically apply them to store arbitrary sparse binary trees.

### 9.3. Do Not Confuse a "BFS Traversal Array" with a "Tree-Indexed Array"

An array holding **actual nodes in BFS order** is not enough for 2i+1, 2i+2 child formulas if the tree has gaps. For instance, the original tree A, B, C, D, E, F where C has only right child F:

~~~text
BFS list of existing nodes: [A, B, C, D, E, F]

If treated as a complete array, index 5 would be interpreted
as the LEFT child of C, whereas in the original tree F is the RIGHT child.
~~~

To preserve structure with positional arrays, **store empty slots or link metadata**, or pick another representation.

## 10. Tree Traversal: Which Orders Are Defined?

In an array we usually traverse left to right by index. In a binary tree, **left/right positions** and **branching shape** give rise to multiple useful traversal orders.

For the sample tree:

~~~text
                 A
               /   \
              B     C
             / \     \
            D   E     F
~~~

### 10.1. Preorder — Root, Left, Right

Recursive rule:

~~~text
preorder(node):
    if node is empty: return
    process node
    preorder(node.left)
    preorder(node.right)
~~~

Output:

~~~text
A, B, D, E, C, F
~~~

Suitable when processing **a node before its descendants**, such as writing prefix structure or reconstructing a representation with null markers.

### 10.2. Inorder — Left, Root, Right

~~~text
inorder(node):
    if node is empty: return
    inorder(node.left)
    process node
    inorder(node.right)
~~~

Output:

~~~text
D, B, E, A, C, F
~~~

In a **BST with an appropriate ordering invariant**, inorder outputs keys in ascending order. However, **inorder of an arbitrary binary tree is not automatically sorted**.

### 10.3. Postorder — Left, Right, Root

~~~text
postorder(node):
    if node is empty: return
    postorder(node.left)
    postorder(node.right)
    process node
~~~

Output:

~~~text
D, E, B, F, C, A
~~~

Useful when **subtrees must be processed before the parent**, such as computing subtree size or tearing down a structure with dependent resources from leaves up to root.

### 10.4. Level-Order — Level by Level Using a Queue

With **Breadth-First Search (BFS)** on a tree:

1. Enqueue the root.
2. Dequeue the front node and process it.
3. Enqueue its left child, then its right child if they exist.
4. Repeat until the queue is empty.

Output:

~~~text
A, B, C, D, E, F
~~~

The left-then-right enqueue order gives level-order a deterministic sequence for a fixed tree structure.

### Comparison Table

| Traversal | Rule | Output on sample tree |
| --- | --- | --- |
| **Preorder** | Root → left → right | A, B, D, E, C, F |
| **Inorder** | Left → root → right | D, B, E, A, C, F |
| **Postorder** | Left → right → root | D, E, B, F, C, A |
| **Level-order** | Levels top → bottom, left → right | A, B, C, D, E, F |

**All of them can visit all n nodes in O(n) time** on a valid tree, since each node is processed once. They differ in **output order and temporary memory**.

## 11. Python Implementation: Traversing, Counting, and Computing Height

We use the **Node** and **root** created in Section 9. The functions below follow the convention **None is an empty tree**.

### 11.1. Recursive Depth Traversals

~~~python
def preorder(node):
    if node is None:
        return []
    return ([node.value]
            + preorder(node.left)
            + preorder(node.right))


def inorder(node):
    if node is None:
        return []
    return (inorder(node.left)
            + [node.value]
            + inorder(node.right))


def postorder(node):
    if node is None:
        return []
    return (postorder(node.left)
            + postorder(node.right)
            + [node.value])


assert preorder(root) == ["A", "B", "D", "E", "C", "F"]
assert inorder(root) == ["D", "B", "E", "A", "C", "F"]
assert postorder(root) == ["D", "E", "B", "F", "C", "A"]
~~~

**Complexity note on the demo code:** Writing **list concatenation with +** allocates intermediate list copies, so total time can **exceed O(n)** on large trees. To achieve O(n) in a single pass, **append into a shared output list**:

~~~python
def preorder_linear(root):
    output = []

    def walk(node):
        if node is None:
            return
        output.append(node.value)
        walk(node.left)
        walk(node.right)

    walk(root)
    return output


assert preorder_linear(root) == ["A", "B", "D", "E", "C", "F"]
~~~

With append, time is **O(n)** amortized over the output list, needing **O(n)** for output and **O(h+1)** for the recursive call stack on a tree of height h. On very deep skewed trees, Python may raise **RecursionError**; consider iterative traversal with an explicit stack then.

### 11.2. Level-Order Traversal with a Queue

~~~python
from collections import deque


def level_order(root):
    if root is None:
        return []

    pending = deque([root])
    output = []

    while pending:
        node = pending.popleft()
        output.append(node.value)
        if node.left is not None:
            pending.append(node.left)
        if node.right is not None:
            pending.append(node.right)

    return output


assert level_order(root) == ["A", "B", "C", "D", "E", "F"]
~~~

**A queue maintains FIFO**, so nodes at the current level are popped before newly added nodes of the next level. This is a direct application of the queue ADT to tree traversal.

### 11.3. Counting Nodes

Recursive definition:

~~~text
size(EMPTY) = 0
size(Node)  = 1 + size(left) + size(right)
~~~

~~~python
def count_nodes(node):
    if node is None:
        return 0
    return 1 + count_nodes(node.left) + count_nodes(node.right)


assert count_nodes(root) == 6
assert count_nodes(None) == 0
~~~

Complexity is **O(n)** because every node must be visited unless subtree size metadata is maintained.

### 11.4. Computing Height in Edges

Under this lesson's convention:

~~~text
height(EMPTY) = -1
height(leaf)  = 0
height(node)  = 1 + max(height(left), height(right))
~~~

~~~python
def height_edges(node):
    if node is None:
        return -1
    return 1 + max(height_edges(node.left),
                   height_edges(node.right))


assert height_edges(root) == 2
assert height_edges(root.left) == 1
assert height_edges(root.left.left) == 0
assert height_edges(None) == -1
~~~

Time to compute height via DFS is **O(n)**, call stack space **O(h+1)**. If software frequently needs fast height lookups, metadata can be kept on nodes, provided tree updates maintain it consistently.

### 11.5. Grouping Node Values by Level

~~~python
def level_values(root):
    if root is None:
        return []

    result = []
    pending = deque([root])

    while pending:
        level_size = len(pending)
        values = []

        for _ in range(level_size):
            node = pending.popleft()
            values.append(node.value)
            if node.left is not None:
                pending.append(node.left)
            if node.right is not None:
                pending.append(node.right)

        result.append(values)

    return result


assert level_values(root) == [
    ["A"],
    ["B", "C"],
    ["D", "E", "F"],
]
~~~

**Outer loop invariant:** At the start of each iteration, **pending contains only the nodes of a single unprocessed level**. Snapshotting **level_size** before pushing children ensures newly enqueued children do not mix into the current level.

## 12. Validating a Binary Tree by Object Identity

When nodes are wired manually, a programmer might accidentally point two edges to the same node or form a cycle. We can check by traversing from the root and tracking encountered **node identities**.

~~~python
def is_valid_binary_tree(root):
    if root is None:
        return True

    seen_ids = set()
    pending = [root]

    while pending:
        node = pending.pop()
        identity = id(node)

        if identity in seen_ids:
            return False
        seen_ids.add(identity)

        if node.left is not None:
            pending.append(node.left)
        if node.right is not None:
            pending.append(node.right)

    return True


assert is_valid_binary_tree(root)

# One object as both left and right child:
shared = Node("X")
bad_shared = Node("A", shared, shared)
assert not is_valid_binary_tree(bad_shared)

# Cycle: A -> B -> A.
bad_cycle = Node("A")
bad_child = Node("B")
bad_cycle.left = bad_child
bad_child.right = bad_cycle
assert not is_valid_binary_tree(bad_cycle)
~~~

**Why use id(node) instead of node.value?** Two distinct nodes can both hold value "A" and remain two valid nodes. Structural validation must distinguish **node objects**, not just values.

The function above checks that the **graph of left/right links reachable from root never repeats any object**. That rules out cycles and shared paths within the reachable portion; it does not check "external" nodes disconnected from root, because the function's input is **the tree defined by root**. Each item in pending is visited finitely, taking **O(n)** time and space for a valid tree.

If a system also maintains **parent pointers** or a registry of all nodes, add corresponding invariants between parent and child links.

## 13. Modifying a Tree: Attaching a Child Is More Than an Assignment

With the Node(left, right) model, you can assign:

~~~python
parent = Node("P")
parent.left = Node("L")
parent.right = Node("R")
~~~

Yet if treated purely as assignments without structural checks, you risk:

- **Overwriting an old subtree**, losing the path from root to it.
- **Linking a node already belonging to another branch**, creating multiple parents.
- **Linking an ancestor as a child of a descendant**, creating a cycle.
- **Mixing up left and right**, altering traversal order.
- **Failing to update parent/size/height** if a tree variant carries extra metadata.

### Example of an Overwrite Bug

~~~python
p = Node("P", left=Node("Old"))
p.left = Node("New")  # The Old subtree is no longer reachable from p.
~~~

If the goal is **replacing the subtree**, this can be valid behavior; if the goal was "adding a second child", it is wrong because the left slot was already occupied. A complete API must define **where to insert**, **whether replacement is permitted**, and **how a detached subtree is returned or handled**.

### Basic Binary Trees Have No Value-Based Insertion Rule

Given a new key X, the constraint "each node has at most two children" **does not tell you whether to go left or right**. A generic binary tree has no insertion algorithm uniquely determined by value alone.

For instance:

- **BST:** Uses a key-ordering invariant to decide left/right.
- **Heap:** Maintains complete shape and parent–child priority invariant.
- **Expression tree:** Shape follows mathematical expression syntax.
- **Decision tree:** Each branch means the outcome of a condition.

**O(1) complexity for assigning a link** does not mean **the whole operation of locating the slot, validating, and updating metadata is also O(1)**.

## 14. Binary Trees, BSTs, and Heaps: Same Two Children, Different Invariants

Having at most two children is just a **shape constraint**. Search or priority structures add invariants to answer queries efficiently.

### 14.1. Arbitrary Binary Tree

~~~text
           20
          /  \
         50   3
           \   \
            1   80
~~~

This is still a valid binary tree: at most two children per node and no cycles. Yet large/small values follow no left/right rule.

Finding **80** without a secondary index may require traversing nearly **all n nodes**, costing **O(n)** in the worst case. Knowing each node has at most two children is **not** enough to eliminate half the tree upon comparing keys.

### 14.2. Binary Search Tree (BST)

When storing **distinct keys**, a BST enforces the invariant:

~~~text
All keys in left subtree  < key at node
All keys in right subtree > key at node

The rule applies to the ENTIRE subtree, not just direct children.
~~~

Example:

~~~text
          20
         /  \
        10   30
       / \   / \
      5  15 25 40
~~~

Searching for **25**:

~~~text
25 > 20 -> go right (30)
25 < 30 -> go left (25)
Found.
~~~

Each step picks one subtree, so search takes **O(h+1)** where h is height. If the BST is balanced with h=O(log n), search achieves **O(log n)**. If keys are inserted in an order that skews the BST into a chain, h can be n−1 and search takes **O(n)**.

**Duplicate-key policies** must be defined separately: e.g., counting occurrences in a node or routing ties consistently to one side per a contract. The invariant above uses **distinct keys** to avoid ambiguity.

### 14.3. Binary Heap

A **binary min-heap** typically has two different invariants:

1. **Complete shape** for compact array storage.
2. **Parent key ≤ child keys**, so the root holds the minimum key.

~~~text
          2
         / \
        5   3
       / \
      8  10
~~~

This heap need not be a BST: keys in the left subtree can be much larger than keys in the right subtree. A min-heap supports inspecting the minimum at the root in **O(1)**; insert and extract-min are typically **O(log n)** with a complete array structure, yet **finding an arbitrary key** does not automatically take O(log n).

| Property | Arbitrary binary tree | BST | Binary min-heap |
| --- | --- | --- | --- |
| At most two children | Yes | Yes | Yes |
| Left/right key-ordering rule | No | **Yes, entire subtree** | No |
| Root holds minimum key | No | Not necessarily | **Yes** |
| Complete shape required | No | No | **Yes** in standard binary heap |
| Find arbitrary key | O(n) worst case | O(h), O(log n) if balanced | O(n) worst case |
| Characteristic optimal query | App-dependent | Key search, range queries | Priority min/max extraction |

**Conclusion:** BSTs and binary heaps are **structures adding extra invariants** atop binary tree shape; never assume every binary tree automatically possesses their search or priority properties.

## 15. Time and Space Cost Analysis

For a binary tree with n nodes, height h (in edges), and maximum width w (maximum nodes at one level):

| Task | Time | Auxiliary space | Reason |
| --- | --- | --- | --- |
| Read **root.value** if non-empty | O(1) | O(1) | Root reference held |
| Read **node.left/node.right** given node | O(1) | O(1) | Direct link access |
| Attach a child link once slot is known | O(1) for assignment | O(1) | Excluding validation/metadata |
| Count all nodes via DFS | O(n) | O(h+1) call stack | Each node processed once |
| Compute height via DFS | O(n) | O(h+1) | Visit subtrees |
| Optimal preorder/inorder/postorder | O(n) | O(h+1) + O(n) output | Each node visited once |
| Level-order via queue | O(n) | O(w) queue + O(n) output | Queue holds level frontier |
| Search by value in arbitrary tree | O(n) worst case | O(h+1) for DFS | No key invariant to prune branches |
| Structural check with seen IDs | O(n) on valid tree | O(n) | Detects shared nodes/cycles |

### 15.1. Height Determines Recursion Depth

For a **perfect** tree of n nodes, h is around log2(n), so recursion depth is relatively small. Yet a single-branch tree of n nodes has h=n−1; recursive DFS can require **O(n)** call stack space and hit the language's recursion limit.

**Solution when trees may be very deep:** use an explicit stack or iterative algorithm, and account for the corresponding memory budget. An explicit stack does not eliminate the need to store the path; it simply gives control rather than relying on the runtime call stack.

### 15.2. Width Affects the BFS Queue

A tree branching heavily near the bottom can have a huge number of nodes on one level. The level-order queue may hold up to **O(w)** nodes, with w ≤ n. In a straight-line tree, the queue may hold only one node at a time.

### 15.3. Traversal Output Is a Separate Cost

If a function returns a **list of n values**, the output list itself requires **O(n)** space, even if the traversal uses O(h) stack or O(w) queue. Yielding values one by one via a callback/generator can avoid **holding the entire output** in memory.

### 15.4. Complexity Bounds Alone Do Not Decide Representation

A node-based binary tree costs two references per node plus object metadata. A complete array leverages contiguous access and omits references, yet is unsuitable if the structure is too sparse.

Evaluate together:

- Node count, height, and sparsity of the tree.
- Frequency of traversals, searches, and link edits.
- Payload size, alignment, and allocator overhead.
- Need for key ordering or priority, if any.

## 16. Practical Examples: Expression Trees and Decision Trees

### 16.1. Arithmetic Expression Tree

Expression:

~~~text
(3 + 4) * (8 - 2)
~~~

Can be stored as:

~~~text
           *
         /   \
        +     -
       / \   / \
      3   4 8   2
~~~

Binary operator nodes have **two children** as operands; number nodes have **no children**.

**Why is this a binary tree?** Each operator in the example has at most two direct operands, so left/right child structure reflects syntax directly.

### Recursive Postorder Evaluation

~~~python
def evaluate_expression(node):
    if node is None:
        raise ValueError("empty expression")

    if node.left is None and node.right is None:
        return node.value

    if node.left is None or node.right is None:
        raise ValueError("binary operator needs two operands")

    a = evaluate_expression(node.left)
    b = evaluate_expression(node.right)

    if node.value == "+":
        return a + b
    if node.value == "-":
        return a - b
    if node.value == "*":
        return a * b
    if node.value == "/":
        return a / b
    raise ValueError("unknown operator")


expression = Node(
    "*",
    Node("+", Node(3), Node(4)),
    Node("-", Node(8), Node(2)),
)

assert evaluate_expression(expression) == 42
~~~

Why use **postorder by dependency**? To multiply two child results, the values of both subtrees must be computed first. The algorithm is written recursively from the root yet **finishes both child computations before the parent's operation**.

**Limitation:** The demo function assumes leaves are numbers and internal nodes are binary operators; real expression trees also involve unary operators, multi-argument functions, variables, and division-by-zero errors. Not every general expression is a binary tree under the same contract.

### 16.2. Binary Yes/No Decision Tree

~~~text
           Raining?
          /        \
        Yes         No
         |           |
   Take umbrella   Go for a walk
~~~

A binary condition-check node has at most two child branches corresponding to **true/false**. However, if a problem has direct choices A/B/C/D, you must use a multi-way tree or re-encode the decision into multiple binary questions.

**Do not confuse right child with "greater value" here:** Left/right can mean **Yes/No**, not a BST rule.

## 17. Common Pitfalls and Self-Check Methods

### Mistake 1 — Misreading "Binary" as Every Node Having Exactly Two Children

Leaf nodes have **0 children**; node C in the sample tree has only **1 right child**. Both are valid. The true condition is **no more than two direct children**.

### Mistake 2 — Treating a Left-Child-Only Tree and a Right-Child-Only Tree as Identical

~~~text
   A          A
  /            \
 B              B
~~~

Left/right positions differ, so the structures differ; many traversals and algorithms observe that difference.

### Mistake 3 — Counting Descendants as Direct Children

A node can have two direct children yet thousands of descendants across many levels. The limit of 2 **applies only to edges from a node to its direct children**.

### Mistake 4 — Ignoring Cycles or Multi-Parent Nodes

Having two left/right references does not automatically make a structure a tree. Verify **one root, unique paths, no cycles**, especially when wiring nodes manually.

### Mistake 5 — Confusing Height with Level Count

For a single-node tree, **height=0 edges** yet there is **1 level** (level 0). For an empty tree, this lesson uses height=-1. With h in edges, the maximum node formula is **2^(h+1)-1**, not 2^h−1.

### Mistake 6 — Assuming Any Binary Tree Searches in O(log n)

Without an ordering invariant, searching can inspect n nodes. Even a BST can skew to height n−1 unless an appropriate balancing mechanism is present.

### Mistake 7 — Assuming Inorder Always Yields Ascending Order

This is guaranteed only when the tree satisfies BST invariants matching the duplicate-key policy and comparator. Inorder of an expression tree or decision tree has no value-sorted meaning.

### Mistake 8 — Using a Complete Array for a Very Sparse Tree

A right-child-only chain has indices 0, 2, 6, 14, ...; required slots grow rapidly. Linked nodes can be much more sensible.

### Mistake 9 — Traversing by List Concatenation and Claiming O(n)

For example, recursive **left_list + [value] + right_list** can allocate many intermediate copies. If O(n) is needed, accumulate output via append or emit through a callback.

### Mistake 10 — Overwriting an Old Child Without Handling the Detached Subtree

Assigning **node.left = new_child** does not "add a third child slot"; it **replaces the existing left link**. If the old subtree is still referenced elsewhere, manage ownership and link consistency carefully.

### Mistake 11 — Forgetting Recursion Limits on Skewed Trees

A 100,000-node tree on a single path has h=99,999. A recursive DFS function can hit the runtime stack limit; use iterative traversal if inputs can be unusually deep.

### Mistake 12 — Treating Perfect, Complete, and Full as Synonyms

They have distinct conditions: **full** concerns 0/2 children, **complete** concerns left-to-right level filling, and **perfect** concerns all levels being completely full.

## 18. Self-Test and Practice

**Question 1.** Must every node in a binary tree have exactly two children? State the possible child counts of a node.

**Question 2.** Are A.left = B and A.right = B identical if considering only node values? Why must they still be distinguished?

**Question 3.** A node has three direct children X, Y, Z. Is the structure still a binary tree under this lesson's definition?

**Question 4.** Why is having at most two direct children insufficient to prove a pointer structure is a valid binary tree?

**Question 5.** In tree A–F from Section 3, what are the leaf nodes? Which node has only one child?

**Question 6.** Under root depth 0, at most how many nodes can level d=4 have?

**Question 7.** A tree has height h=3 edges. What is the maximum number of nodes? What is the minimum number of nodes?

**Question 8.** With n=7 nodes, what are the minimum and maximum possible heights in edges?

**Question 9.** A non-empty tree has n2=8 nodes with two children. By the edge-counting invariant, how many leaves does it have?

**Question 10.** A tree has root A, two children B and C; B has two children D and E; C has only one left child F. Is this tree complete, perfect, or full?

**Question 11.** Write the four traversal sequences—preorder, inorder, postorder, level-order—for tree A–F in Section 3.

**Question 12.** Why does inorder not automatically produce ascending keys on an arbitrary binary tree?

**Question 13.** In an array representing a complete tree, what are the parent and two child indices for the node at index 5 by formula?

**Question 14.** A right-child-only chain of four nodes occupies which index positions using the array formula from root=0?

**Question 15.** How much time in n and stack space in h does computing height via DFS take?

**Question 16.** Why does BFS use a queue, while DFS can use a stack/call stack? Do both traversals share the same visit order?

**Question 17.** Both node.left and node.right reference the same object X. Why is the structure invalid under this lesson's tree definition?

**Question 18.** Compare searching for an arbitrary key in an arbitrary binary tree, a balanced BST, and a binary heap.

**Question 19.** For an expression tree with root "*", left subtree +(3,4), and right subtree −(8,2), what is the evaluated result? Why must subtrees be evaluated before the parent?

**Question 20.** State two criteria for choosing **linked nodes** over a **positional array** when representing a binary tree.

<details>
<summary>Answer Hints</summary>

1. **No**. Each node can have **0, 1, or 2** direct children.
2. **Not structurally identical**: B is left child in the first tree, right child in the second; left/right placement is part of the model.
3. **No**; three direct children exceeds the two-slot left/right limit.
4. Because **cycles**, **multiple parents**, or **two paths to the same node** can still occur.
5. Leaves: **D, E, F**. Node **C** has only one right child F.
6. **2^4 = 16** nodes.
7. Maximum **2^(3+1)-1 = 15**; minimum **3+1 = 4**.
8. Minimum **2**, maximum **6** edges.
9. **n0 = n2+1 = 9 leaves**.
10. **Complete** because last-level positions D, E, F are filled from the left. **Not perfect** because C's right child is missing; **not full** because C has only one child.
11. Preorder: **A B D E C F**; inorder: **D B E A C F**; postorder: **D E B F C A**; level-order: **A B C D E F**.
12. Only the BST invariant enforces **all left keys < node and all right keys > node**, making inorder reflect key order.
13. Parent: **(5−1)//2 = 2**; left child **11**, right child **12** if those positions exist.
14. **0, 2, 6, 14**.
15. **O(n)** time and **O(h+1)** call stack space for a non-empty tree of height h.
16. BFS uses FIFO to process level by level; DFS dives down one branch first using LIFO or recursion. Visit orders **usually differ**.
17. X has **two paths from the root**, breaking the invariant that **each node has one path and one parent** in a tree.
18. Arbitrary binary tree: **O(n)** worst case; balanced BST: **O(log n)** by key comparisons; binary heap: arbitrary key search can still take **O(n)**.
19. **(3+4)*(8−2)=7*6=42**. The multiply node depends on both subtrees' results, so they must be evaluated before applying multiplication.
20. When the tree is **very sparse/skewed**, causing many empty array slots under the index formula; or when **re-linking subtrees** and independent node management are needed.

</details>

## Key Takeaways

A **rooted binary tree** is a tree in which **each node has at most two direct children**, occupying two distinct positions **left** and **right**. That rule allows a node to have **0, 1, or 2 children**, rather than forcing two children. A valid structure must also have **one root, no cycles, and a unique path** to every node.

With root depth 0 and height measured in edges, level d holds at most **2^d nodes**; a tree of height h holds at most **2^(h+1)−1 nodes**. Yet height can still grow to **n−1** when skewed; **having at most two children does not guarantee balance or O(log n) search**.

Binary trees are the foundation for expression trees, decision trees, BSTs, and binary heaps. Each variant carries **its own invariants**. When designing and analyzing, distinguish **tree shape**, **key/priority rules**, **node/array representation**, and **operation/space costs** instead of inferring performance from the word "binary" alone.
