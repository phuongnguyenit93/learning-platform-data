# Trees, Search Trees, and the Importance of Keeping Trees Balanced

> **Chapter:** Data Structures  
> **Module:** COMPUTER_SCIENCE_FUNDAMENTALS — building computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity; connecting concepts to how programs operate on operating systems, networks, databases, and real-world problems.

A list lets you read elements by index, while a hash table supports lookup by key. Yet if you want to **search, insert/delete, and query keys in sorted order**, a **search tree** is well worth studying. Crucially, merely using a tree does not guarantee fast search. A tree can degenerate into nearly a **straight line**, making every search cost almost as much as scanning an entire list.

Accordingly, this lesson goes beyond parent–child node representation. We will distinguish **trees**, **binary trees**, **binary search trees** (*BST*), and **self-balancing search trees**; then see why **tree height** governs search, insert, and delete times, along with the role of **rotations** in keeping height bounded.

After this lesson, you can:

1. Describe nodes, edges, root, leaves, parent–child, siblings, ancestors, descendants, depth, and height.
2. Distinguish general trees, binary trees, binary search trees, and common notions of balance.
3. State the **ordering invariant over entire subtrees**, not merely comparing against the two direct children.
4. Trace and explain search, insertion, and deletion algorithms in a BST, including all three deletion cases.
5. Analyze complexity in terms of **height \(h\)**; demonstrate why skewed trees can push operations to \(\Theta(n)\).
6. Explain how **left/right rotations** preserve key order, and the core ideas behind AVL and Red–Black trees.
7. Compare BSTs against sorted arrays, hash tables, heaps, and B-trees for practical requirements.
8. Connect search trees to database indices, range queries, in-memory structures, and concurrency limits.

## 1. Trees Model Hierarchical Data

A **tree** is a structure consisting of **nodes** connected by **edges** with no cycles. In a **rooted tree**, every node except the root has exactly **one parent**, and there is a unique path from the root to each node.

Directory tree example:

~~~text
project/                       ← root
├── src/                       ← internal node
│   ├── main.py                ← leaf
│   └── utils.py               ← leaf
├── tests/                     ← internal node
│   └── test_main.py           ← leaf
└── README.md                  ← leaf
~~~

In this example, `src/` and `tests/` are **children** of `project/`; `main.py` has **parent** `src/`; `README.md` has no children and is a **leaf**. Directory hierarchies illustrate parent–child relationships, though real filesystems also have symbolic links and features that do not always form a strict tree.

### 1.1. Terminology

| Term | Meaning |
|---|---|
| **Node** | A data unit in the tree |
| **Edge** | Link between a parent node and child node |
| **Root** | The node with no parent in a rooted tree |
| **Parent / child** | Direct relationship between two adjacent nodes |
| **Siblings** | Nodes sharing the same parent |
| **Leaf** | A node with no children |
| **Internal node** | A node with at least one child |
| **Ancestor / descendant** | Relationship along a root-to-leaf path |
| **Subtree** | A node together with all of its descendants |
| **Forest** | A collection of disjoint trees |

A non-empty tree with \(n\) nodes has exactly **\(n-1\) edges**. Reason: excluding the root, every node has exactly one edge connecting it to its parent; none of these edges are double-counted.

### 1.2. Depth and Height: Always State the Convention

In this lesson, we **count by number of edges**:

- **Depth** of node \(u\): number of edges from the root to \(u\). The root has depth **0**.
- **Height** of node \(u\): number of edges on the longest path from \(u\) down to a leaf. A leaf has height **0**.
- **Height of a tree**: height of its root; by convention, an empty tree has height **−1**.

~~~text
             8             ← depth 0, height 2
            / \
           4  12           ← depth 1
          / \   \
         2   6  14         ← depth 2, leaf nodes
~~~

Under this convention, the tree above has **6 nodes**, **5 edges**, and **height 2**. If another source defines height as the **number of nodes** on the longest path, this tree has "height 3." Both conventions differ by one; be consistent in proofs and code.

### 1.3. What Data Does a Node Hold?

A node can store a **key**, **associated value**, child/parent links, and metadata:

~~~text
Node:
    key
    value
    children
    metadata
~~~

Keys are used for comparisons; values can be row counts, profiles, record references, or other resources. Metadata may track **height**, **node color**, **subtree size**, or algorithmic hints. A data structure combines **information stored in nodes** with **invariants governing how nodes relate**.

## 2. General Trees vs. Binary Trees

A **general tree** allows a node to have arbitrarily many children. A **binary tree** limits each node to at most **two children**, explicitly distinguished as **left child** and **right child**.

~~~text
General tree:                    Binary tree:

      A                                8
   /  |  \                           /   \
  B   C   D                         4     12
 / \     / \                       / \      \
E   F   G   H                     2   6      14
~~~

The constraint "each node has at most two children" **says nothing about key order**. A binary tree can hold arbitrary keys and still satisfy the binary tree definition. Only by adding a **search ordering rule** do we get a BST.

### 2.1. Common Shapes of Binary Trees

| Concept | Characteristic | Do not confuse with |
|---|---|---|
| **Full / strict binary tree** | Every node has **0 or 2 children** | Leaves do not have to share the same depth |
| **Perfect binary tree** | Every internal node has 2 children; all leaves share the same depth | Stronger than full |
| **Complete binary tree** | Every level except possibly the last is full; last level filled left to right | Typical layout of a binary heap |
| **Skewed tree** | Nodes form nearly a chain continuing along one branch | Height near \(n-1\) |
| **Balanced tree** | Height is controlled by a balance invariant | No single definition shared by all tree types |

**Note:** a **binary heap** is usually a **complete** binary tree obeying a min/max parent–child value rule. Yet a heap **is not a BST**: a heap's left and right children do not partition keys into all-smaller and all-larger relative to the parent.

### 2.2. How Many Nodes Does a Perfect Binary Tree Have?

If a **perfect** binary tree has height \(h\ge0\), each level \(d\) holds \(2^d\) nodes:

\[
n=1+2+4+\cdots+2^h=2^{h+1}-1.
\]

Hence:

\[
h=\log_2(n+1)-1.
\]

This is an **idealized shape**. Arbitrary binary trees do not necessarily have that node count at every level.

## 3. BST: A Binary Tree with an Ordering Invariant

A **binary search tree** (BST) relies on a comparison ordering on keys. Here we use **distinct integer keys**, with the invariant:

\[
\boxed{
\begin{aligned}
&\forall x\in Left(u):\ key(x)<key(u),\\
&\forall y\in Right(u):\ key(y)>key(u),
\end{aligned}
}
\]

and **both subtrees** must also be BSTs under the same rule. Here `Left(u)` and `Right(u)` mean **all nodes in the left/right subtree** of u, not just direct children.

~~~text
               8
             /   \
            4     12
           / \    / \
          2   6  10 14
~~~

This is a valid BST. At node 8, all keys on the left in \(\{2,4,6\}\) are smaller than 8; all keys on the right in \(\{10,12,14\}\) are larger than 8. The same holds at 4, 12, and all other nodes.

### 3.1. The Invariant Must Hold **Over the Entire Subtree**

~~~text
               8
              / \
             4  12
              \
              10     ← INVALID: 10 sits inside 8's left subtree
~~~

Node 10 is greater than its direct parent 4, yet it still lies inside **8's left subtree**, violating the requirement to be less than 8. Checking only `node.left.key < node.key < node.right.key` at each node is **insufficient** to validate a BST.

We can view the invariant through **key intervals**:

- Root 8 has domain \((-\infty,+\infty)\).
- 8's left subtree has domain \((-\infty,8)\); right subtree has \((8,+\infty)\).
- Inside the left subtree, 4's right child must fall within **\((4,8)\)**, so 10 is invalid.

This reasoning directly yields a more accurate BST validation function.

### 3.2. How Are Duplicate Keys Handled?

Several valid policies exist:

1. **Disallow duplicates:** if inserting an existing key, ignore it or update its value.
2. **Store a count or list of values** at the node for that key.
3. **Send duplicates consistently to one side** per an explicit rule, ensuring operations and rotations never break that rule.
4. **Use unique composite keys**, such as `(price, product_id)`.

In the BST and AVL examples below, we choose **distinct integer keys, ignoring duplicate inserts**. This allows strict inequalities `<` and `>` at every node. If multiple records can share a price, use **composite keys** or **value collections per key**, rather than silently altering the BST definition.

### 3.3. Ordering Rules Must Be Consistent

A BST requires comparisons defining a proper order over accepted keys. For example, with floating-point **NaN**, `<`, `>`, and `==` do not behave as a standard total order. Putting NaN into a BST relying on those three comparisons without a dedicated policy can misroute searches/insertions.

Keys must also remain **immutable** while inside the tree. Modifying key 4 directly to 40 without removing and reinserting the node can break the ordering invariant.

## 4. Tree Traversals: Preorder, Inorder, Postorder, and Level-Order

For the tree:

~~~text
           8
         /   \
        4    12
       / \   / \
      2   6 10 14
~~~

Common traversal orders:

| Traversal | Rule | Output |
|---|---|---|
| **Preorder** | Node → left → right | 8, 4, 2, 6, 12, 10, 14 |
| **Inorder** | Left → node → right | 2, 4, 6, 8, 10, 12, 14 |
| **Postorder** | Left → right → node | 2, 6, 4, 10, 14, 12, 8 |
| **Level-order** (BFS) | Level by level, left to right | 8, 4, 12, 2, 6, 10, 14 |

**Special property of BSTs:** **inorder** traversal yields keys in **ascending order** when keys are distinct and the strict invariant holds. For an arbitrary binary tree, inorder **does not necessarily** produce a sorted sequence.

### 4.1. When to Use Which Traversal?

- **Inorder:** retrieve keys in sorted order, scan elements over a range.
- **Preorder:** serialize tree structure under a suitable encoding, process parents before children.
- **Postorder:** free/evaluate trees bottom-up, compute subtree heights, evaluate expression trees.
- **Level-order:** process by distance from root, using a queue to walk level by level.

No single traversal is universally best. Pick based on the desired output.

### 4.2. Complexity of Tree Traversal

If every node is visited once with \(O(1)\) work per node, time is **\(\Theta(n)\)**, whether the tree is balanced or skewed. Height affects **call-stack memory** during recursive traversal: it can be \(O(h+1)\). Level-order traversal uses a queue holding up to the **maximum width of any level**, \(O(w)\) with \(w\le n\).

Balancing a tree **does not turn an operation that must visit all n nodes into \(O(\log n)\)**. It only reduces the path length for operations that **do not visit the entire tree**.

## 5. Searching in a BST: Choosing One Branch at Each Step

To find key 10 in:

~~~text
           8
         /   \
        4    12
            /  \
          10    14
~~~

We compare:

1. \(10>8\): discard **the entire left subtree** of 8, go right.
2. \(10<12\): discard **the entire right subtree** of 12, go left.
3. \(10=10\): found.

Only three nodes (8, 12, 10) are visited. If absent, we eventually hit an empty child link and conclude the key is not in the tree, **assuming the BST invariant holds**.

### 5.1. Minimal BST Implementation in Python 3

~~~python
from __future__ import annotations
from dataclasses import dataclass


@dataclass
class Node:
    key: int
    left: Node | None = None
    right: Node | None = None


def search(root: Node | None, key: int) -> Node | None:
    current = root
    while current is not None:
        if key == current.key:
            return current
        if key < current.key:
            current = current.left
        else:
            current = current.right
    return None
~~~

**Preconditions:** acyclic tree obeying the BST invariant with distinct `int` keys, keys not mutated externally during search, and `key` of a comparable type. This snippet illustrates the algorithm only, without input validation or concurrency control.

### 5.2. Why Is Search Correct?

Suppose the current node has key \(r\).

- If \(key=r\), this node is the result.
- If \(key<r\), every key on the right is greater than r, so none can equal key; only the left subtree needs checking.
- If \(key>r\), every key on the left is smaller than r; only the right subtree needs checking.

At each branch choice, we **safely eliminate a region that cannot contain the answer**. Upon reaching `None`, no candidates remain. The algorithm never needs to backtrack into discarded branches.

### 5.3. Search Cost Depends on Height

In a tree of height \(h\), a root-to-leaf path has at most \(h+1\) nodes. Search follows **a single path**:

\[
\boxed{T_{\text{search}}(n)=O(h+1)}
\]

assuming constant-cost comparisons and link accesses.

- Tree with height \(O(\log n)\): worst-case search is \(O(\log n)\).
- Skewed tree with height \(n-1\): search can take **\(\Theta(n)\)**.

This is why the claim "BST search is \(O(\log n)\)" **only holds with an additional assumption on tree shape/height**, not for every BST.

## 6. BST Insertion and Dependence on Input Order

To insert a new key, walk from the root using BST comparisons until reaching an empty child slot, and attach the new node there. If the key already exists, by our convention **no duplicate node is created**.

~~~python
def insert(root: Node | None, key: int) -> Node:
    if root is None:
        return Node(key)

    current = root
    while True:
        if key == current.key:
            return root  # Ignore duplicate key.
        if key < current.key:
            if current.left is None:
                current.left = Node(key)
                return root
            current = current.left
        else:
            if current.right is None:
                current.right = Node(key)
                return root
            current = current.right


root = None
for key in [8, 4, 12, 2, 6, 10, 14]:
    root = insert(root, key)

assert search(root, 10).key == 10
assert search(root, 99) is None
~~~

These functions reuse `Node` and `search` from Section 5. Their purpose is showing invariants and steps; this is not a production API complete with type validation, duplicate policies, or thread safety.

### 6.1. How Is the Invariant Maintained?

At each visited node, comparison selects the only subtree permitted to hold `key`. Reaching an empty link means all ancestor constraints narrow down a valid position for the new key. Attaching there preserves order across all other subtrees.

Because it walks one path and attaches one leaf, insertion takes **\(O(h+1)\)** time, excluding extra work done by self-balancing trees.

### 6.2. Same Key Set, Different Insertion Orders

**Insert in ascending order:** `1, 2, 3, 4, 5, 6, 7`.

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
         \
          6
           \
            7
~~~

The tree is still a **valid BST**, yet has height **6** for 7 nodes—essentially a linked list. Inserting n keys in ascending order yields height **\(n-1\)**.

**Insert in order:** `4, 2, 6, 1, 3, 5, 7`.

~~~text
        4
      /   \
     2     6
    / \   / \
   1   3 5   7
~~~

This tree holds the exact same 7 keys yet has height **2**.

**Lesson:** standard BST `insert` does not maintain balance on its own. Tree shape depends on **insertion/deletion history and key-handling rules**.

### 6.3. Do Not Rely on Input Order Luck

If inputs often arrive pre-sorted, an unbalanced BST repeatedly produces skewed chains. Random insertion orders can yield lower **expected height** under suitable random-input models, yet that is **no worst-case guarantee**. For systems needing predictable latency, **self-balancing** structures may be required.

## 7. BST Deletion: Three Cases and the Replacement Node

Deletion must remove the target key while **preserving the ordering invariant**. There are three cases:

| Case | Handling | Why it is correct |
|---|---|---|
| **Leaf node** | Remove node, set parent's link to empty | No subtrees need reattaching |
| **Node with one child** | Point parent directly to the single child | That subtree already lies in the valid key interval |
| **Node with two children** | Replace key with its **inorder successor** (smallest in right subtree), then delete the successor from the right subtree | Replacement key lies strictly between all remaining left and right subtree keys |

Example:

~~~text
Before deleting key 8:

           8
         /   \
        4    12
       / \   / \
      2   6 10 14

After replacing with successor = 10:

          10
         /   \
        4    12
       / \     \
      2   6    14
~~~

The **inorder successor** is the smallest key **greater than the deleted key** in a distinct-key BST. For a node with two children, it is found as the **minimum node of the right subtree**. The minimum node in the right subtree **has no left child**, reducing its removal to a zero- or one-child case.

### 7.1. Recursive Implementation for Key-Only Trees

~~~python
def delete(root: Node | None, key: int) -> Node | None:
    if root is None:
        return None

    if key < root.key:
        root.left = delete(root.left, key)
    elif key > root.key:
        root.right = delete(root.right, key)
    else:
        # Found the node to delete.
        if root.left is None:
            return root.right
        if root.right is None:
            return root.left

        # Two children: find smallest key in right subtree.
        successor = root.right
        while successor.left is not None:
            successor = successor.left
        root.key = successor.key
        root.right = delete(root.right, successor.key)

    return root


root = delete(root, 8)
assert search(root, 8) is None
assert search(root, 10) is not None
~~~

Always **reassign the root** from the return value of `delete`, because the root can change when deleting a root with one child or when the tree becomes empty.

**Limitation:** this example stores only keys. If nodes store `(key,value)`, replacing with successor must transfer **both key and value (or the entire record)** consistently, never swapping just the key while leaving the old value. If external code holds direct references to node objects, mutating `root.key` can also break object identity/ownership expectations; APIs must clarify this contract.

### 7.2. Deletion Cost and Recursion Depth

Locating the target node, walking to its successor if needed, and updating links all operate along **a couple of paths** bounded proportionally to tree height. Thus deletion takes **\(O(h+1)\)** time.

The recursive version uses **\(O(h+1)\)** call-stack space. On very deep skewed trees, Python may hit its recursion limit; this differs from the mathematical complexity of the operation. An iterative version or self-balancing tree may suit large datasets better.

## 8. Height Governs Search Tree Access Cost

With **n nodes** and height **h edges**, two opposing shapes arise:

~~~text
Balanced height:                Skewed into a chain:

         4                          1
       /   \                         \
      2     6                         2
     / \   / \                         \
    1   3 5   7                         3
                                         \
                                          4
                                           \
                                            ...
~~~

In a binary tree, a BST search path visits at most \(h+1\) nodes. Comparing work:

| Operation | Arbitrary BST | If \(h=O(\log n)\) | If \(h=n-1\) |
|---|---|---|---|
| Search key | \(O(h+1)\) | \(O(\log(n+1))\) | Can be \(\Theta(n)\) |
| Insert key | \(O(h+1)\) | \(O(\log(n+1))\) | Can be \(\Theta(n)\) |
| Delete key | \(O(h+1)\) | \(O(\log(n+1))\) | Can be \(\Theta(n)\) |
| Get min/max | \(O(h+1)\) | \(O(\log(n+1))\) | Can be \(\Theta(n)\) |
| Traverse all n nodes | \(\Theta(n)\) | \(\Theta(n)\) | \(\Theta(n)\) |

For \(n\ge1\), \(O(\log(n+1))\) is often written \(O(\log n)\) asymptotically. To bound **all work including setup and empty-tree handling \(n=0\)**, one can write \(O(1+\log(n+1))\) so \(\log1=0\) does not mask constant work. On an empty tree, search returns immediately without node comparisons.

### 8.1. Why Do We Want Logarithmic Height?

A binary tree of height h holds **at most**:

\[
1+2+\cdots+2^h=2^{h+1}-1
\]

nodes. From \(n\le2^{h+1}-1\) it follows that:

\[
\boxed{h\ge\lceil\log_2(n+1)\rceil-1.}
\]

This is a **lower bound** on height: no binary tree holding n nodes can be shorter than this. For consistently fast searches, we want height **near this logarithmic lower bound**, rather than linear height.

**Watch the direction of the inequality:** the maximum-nodes-by-h bound **does not prove every BST has \(h=O(\log n)\)**. It only proves the shortest possible tree needs roughly logarithmic levels. To get an upper bound on h, we must add **balancing rules**.

### 8.2. Not Every Node Takes All h+1 Steps

If a key sits at the root, lookup takes one comparison even in a tall tree. The formula \(O(h+1)\) is an **upper bound**, and the worst case may reach the bottom. Saying "guaranteed \(O(\log n)\) lookup" relies on a **height upper bound** of the structure, not claiming every search uses logarithmically many comparisons.

## 9. What Does "Balanced" Guarantee?

In everyday speech, a "balanced tree" sounds like two sides looking roughly equal. Algorithms need a **checkable definition**.

A common framing:

> A search tree family guaranteeing **height \(h=O(\log n)\)** across all valid states can provide root-to-leaf path operations in \(O(\log n)\) worst-case time.

Yet there are multiple ways to enforce that property, and **trees need not have equal node counts on the left and right**.

### 9.1. Two Common Balance Models

- **AVL tree:** at **every node**, left and right subtree heights differ by at most **1**. Quite strictly balanced.
- **Red–Black tree:** uses **red/black colors** and constraints along root-to-leaf paths; height is bounded by a constant times \(\log n\), without requiring child heights to differ by at most 1 at every node.

Next we study **rotations**—local link rearrangements that reshape the tree without violating BST order.

## 10. Left and Right Rotations: Changing Shape, Preserving Order

A **tree rotation** modifies a few local parent–child links to restructure a tree. Performed properly, it **neither changes the key set** nor **breaks the BST ordering invariant**.

### 10.1. Left Rotation at Node x

Suppose `y` is the right child of `x`, and `A`, `B`, `C` denote **subtrees**, not single nodes:

~~~text
BEFORE:                          AFTER left rotation at x:

       x                                   y
      / \                                 / \
     A   y                               x   C
        / \                             / \
       B   C                           A   B
~~~

By the BST invariant, all keys satisfy:

\[
key(A)<key(x)<key(B)<key(y)<key(C),
\]

where comparing a subtree with a key means **every** key in that subtree satisfies the relation; any subtree may be empty. After rotating, the left-to-right order remains:

~~~text
A, x, B, y, C
~~~

Thus **inorder traversal before and after rotation produces the identical sequence of keys**, even though branch heights change.

Left rotation steps:

1. Have x adopt subtree B as its right child.
2. Have y adopt x as its left child.
3. Attach y in place of x at the rotated subtree's root position.

### 10.2. Right Rotation at Node y

Right rotation is symmetric:

~~~text
BEFORE:                          AFTER right rotation at y:

       y                                   x
      / \                                 / \
     x   C                               A   y
    / \                                     / \
   A   B                                   B   C
~~~

Requirement: y has a **left child x**. After right rotation, every subtree stays in its valid key interval. For key-only trees, rotation does not swap keys between node objects; it **rewires links**, thereby preserving node identities.

### 10.3. Left/Right Rotations Take Constant Operations

In a child-link/pointer model, a single rotation modifies a finite number of links and takes **\(O(1)\)** time. If nodes store **height** or **subtree size**, metadata on affected nodes must be updated to preserve auxiliary invariants; those local updates are also \(O(1)\) given child metadata.

**Do not confuse:** rotation **preserves BST order**, yet a single rotation alone **does not guarantee the whole tree stays balanced**. AVL or Red–Black algorithms must still decide **when** to rotate, **where** to rotate, and whether to **update heights/colors**.

### 10.4. Example: Right Rotation Fixing a Left-Skewed Tree

Insert 30, 20, 10 sequentially into a BST:

~~~text
    30                20
   /     right rot.  /  \
  20       ───────→ 10   30
 /
10
~~~

The three keys remain **10, 20, 30** inorder. Tree height drops from **2** to **1**, reducing worst-case comparisons along the deepest branch.

## 11. AVL: Balancing via Height Difference

An **AVL tree** is a self-balancing BST. For each node \(u\), define:

\[
BF(u)=height(left(u))-height(right(u)),
\]

called the **balance factor**.

In AVL:

\[
\boxed{BF(u)\in\{-1,0,1\}\quad\text{for every node }u.}
\]

We use the convention empty subtree height −1, leaf height 0. Example:

~~~text
        20               h(left)=1, h(right)=1 → BF=0
       /  \
     10    30
    /        \
   5          40
~~~

At root 20, both subtrees have equal height. At 10, left subtree is a leaf of height 0 and right subtree is empty of height −1, so BF=1. At 30, BF=−1. The whole tree satisfies the AVL rule.

### 11.1. When Insertion Unbalances a Node

After inserting a key, the heights of several ancestors may increase. If a node reaches \(|BF|=2\), we restore balance with **one or two rotations**:

| Case | Imbalance pattern from insertion | Basic fix |
|---|---|---|
| **LL** (*left-left*) | Left subtree taller; new key in left branch of left child | Right rotation at unbalanced node |
| **RR** (*right-right*) | Right subtree taller; new key in right branch of right child | Left rotation at unbalanced node |
| **LR** (*left-right*) | Left subtree taller; new key in right branch of left child | Left rotation at left child, then right rotation |
| **RL** (*right-left*) | Right subtree taller; new key in left branch of right child | Right rotation at right child, then left rotation |

The names LL, RR, LR, RL describe the two-step **child direction path** from the unbalanced node toward the inserted key, not the sequence of rotations.

### 11.2. The LR Case

Insert 30, 10, 20:

~~~text
Before:                Left rot. at 10:        Right rot. at 30:

    30                     30                      20
   /                      /                        /  \
  10                     20                       10  30
    \                   /
     20                10
~~~

Right-rotating at 30 straightaway would not produce a balanced shape; a **double rotation** is needed. The RL case is the mirror image.

### 11.3. Why Does AVL Have O(log n) Height?

Let \(N(h)\) be the **minimum number of nodes** in an AVL tree of height h (under the edge-count convention). To reach height h with as few nodes as possible, one subtree has height \(h-1\) and the other is as short as allowed, height \(h-2\). Hence:

\[
\begin{aligned}
N(-1)&=0,\qquad N(0)=1,\\
N(h)&=1+N(h-1)+N(h-2)\quad(h\ge1).
\end{aligned}
\]

This is a Fibonacci-like recurrence. The sequence starts:

| h | −1 | 0 | 1 | 2 | 3 | 4 |
|---:|---:|---:|---:|---:|---:|---:|
| \(N(h)\) | 0 | 1 | 2 | 4 | 7 | 12 |

The minimum node count grows **exponentially in h**, so any actual AVL tree of n nodes cannot have height larger than a constant multiple of \(\log(n+1)\). In short:

\[
\boxed{h_{\text{AVL}}=O(\log(n+1)).}
\]

Thus search, insertion, and deletion on AVL trees have **\(O(\log(n+1))\)** time complexity under constant-cost key comparisons. Rotations are a small part of the work: one still walks the search path and updates metadata along affected nodes.

### 11.4. Dual Invariant of AVL

An AVL tree must **simultaneously** satisfy:

1. **BST invariant:** every left-subtree key is less than the node's key; every right-subtree key is greater.
2. **Height invariant:** at every node, \(|BF|\le1\), and any stored `height` field matches the actual subtree height.

A balanced-shaped tree with misplaced keys is not a valid AVL tree. Conversely, a BST keeping key order with \(|BF|=4\) at some node is not an AVL tree either.

## 12. Illustrative Python Implementation of AVL Insertion

The code below is a **standalone example** for AVL insertion, separate from the `Node` class in Section 5. Each node stores height so balance factors are computed in \(O(1)\).

~~~python
from __future__ import annotations
from dataclasses import dataclass


@dataclass
class AVLNode:
    key: int
    left: AVLNode | None = None
    right: AVLNode | None = None
    height: int = 0


def height(node: AVLNode | None) -> int:
    return -1 if node is None else node.height


def refresh_height(node: AVLNode) -> None:
    node.height = 1 + max(height(node.left), height(node.right))


def balance_factor(node: AVLNode) -> int:
    return height(node.left) - height(node.right)


def rotate_right(y: AVLNode) -> AVLNode:
    x = y.left
    if x is None:
        raise ValueError("right rotation requires a left child")
    middle = x.right

    x.right = y
    y.left = middle

    refresh_height(y)  # Update the lower node first.
    refresh_height(x)
    return x


def rotate_left(x: AVLNode) -> AVLNode:
    y = x.right
    if y is None:
        raise ValueError("left rotation requires a right child")
    middle = y.left

    y.left = x
    x.right = middle

    refresh_height(x)
    refresh_height(y)
    return y


def avl_insert(root: AVLNode | None, key: int) -> AVLNode:
    if root is None:
        return AVLNode(key)

    if key < root.key:
        root.left = avl_insert(root.left, key)
    elif key > root.key:
        root.right = avl_insert(root.right, key)
    else:
        return root  # Per contract: ignore duplicate key.

    refresh_height(root)
    bf = balance_factor(root)

    if bf > 1:
        # Inserted on left side; root.left is guaranteed to exist.
        if root.left is not None and key > root.left.key:
            root.left = rotate_left(root.left)  # LR
        return rotate_right(root)               # LL or step 2 of LR

    if bf < -1:
        # Inserted on right side; root.right is guaranteed to exist.
        if root.right is not None and key < root.right.key:
            root.right = rotate_right(root.right)  # RL
        return rotate_left(root)                   # RR or step 2 of RL

    return root


root = None
for value in [30, 10, 20]:
    root = avl_insert(root, value)

assert root is not None
assert root.key == 20
assert root.left is not None and root.left.key == 10
assert root.right is not None and root.right.key == 30
assert root.height == 1
~~~

This illustrative code uses **distinct integers** and assumes no concurrent modifications during insertion. It lacks input validation wrappers, omits AVL deletion, and is not a full fault-tolerant library. In accordance with how this lesson is authored, `assert` statements are **illustrative expected checks**, not reports of executed runs.

### 12.1. Path During AVL Insertion

First, `avl_insert` inserts like a BST. As recursion unwinds, it:

1. Refreshes height from its two children.
2. Computes balance factor `bf`.
3. If `bf` is in \(\{-1,0,1\}\), returns the current subtree.
4. If overly left-heavy, decides **LL or LR** and rotates.
5. If overly right-heavy, decides **RR or RL** and rotates.
6. Returns the **new subtree root** so its parent reattaches the right link.

Example `30,10,20` is LR and produces root 20. Properly doing `return root` at every level is essential because rotation can change the **subtree root**, including the **root of the entire tree**.

### 12.2. Proving the AVL Insertion Invariant

By induction along the unwinding path:

- **Base:** creating a new node with empty children gives height 0 and BF=0, a valid AVL tree.
- **Order maintenance:** recursive branching picks left/right by key comparison; rotations preserve inorder sequence.
- **Height maintenance:** after link changes, `height` is refreshed from both children; after rotations, the **lower** node is refreshed first.
- **Rebalancing:** LL/RR/LR/RL imbalances triggered by **inserting one key** are repaired by the matching rotations.
- **Termination:** recursion descends into a strictly smaller subtree each step, hitting an empty link in finitely many steps.

Given a valid AVL tree precondition, these steps preserve both BST and AVL invariants during insertion. **AVL deletion** also restores balance, yet may have to rebalance multiple ancestors along the unwinding path; one cannot blindly copy insertion handling and assume deletion is correct.

## 13. Red–Black Trees: Balancing with Colors and Black-Height

A **Red–Black tree** is another family of self-balancing BSTs. Each node is colored **red** or **black**. Under the standard formulation, empty child links are modeled as **black NIL leaves** to state the invariants:

1. Every node is **red or black**.
2. The **root is black** when the tree is non-empty.
3. Every NIL leaf is **black**.
4. No red node has a red child (no **two consecutive red nodes** on any path).
5. All paths from any node to its descendant NIL leaves contain the **same number of black nodes** under the same counting convention.

These invariants constrain height even though child heights need not stay as close as in AVL trees.

### 13.1. Why Do Red–Black Trees Still Have Logarithmic Height?

Because no two consecutive red nodes appear, at most one red node can sit between black nodes along any root-to-leaf path. Meanwhile, the equal black-count rule forces any subtree with large black-height to contain sufficiently many nodes.

The standard result for n data nodes (excluding NIL) is:

\[
\boxed{h\le2\log_2(n+1)}
\]

under the **edge-count** height convention (rounded to integers where used). Consequently, search/insert/delete all have **\(O(\log(n+1))\)** worst-case bounds in the constant-cost primitive model.

### 13.2. Restoring Invariants After Updates

Red–Black insertion places the node per BST rules first, then repairs **colors and links** if needed. Depending on the colors of the parent and "uncle" nodes, the algorithm may:

- **Recolor** certain nodes.
- Perform **left or right rotations** on a few nodes.
- Propagate adjustments up toward ancestors when recoloring travels upward.

Red–Black deletion involves more intricate restoration cases, especially when deleting a black node. Production systems should therefore rely on well-tested libraries or a complete textbook algorithm covering every case, rather than ad-hoc rotations.

### 13.3. AVL vs. Red–Black

| Feature | AVL | Red–Black |
|---|---|---|
| Balance invariant | Child height difference at most 1 at every node | Color rules and equal black-node path counts |
| Shape strictness | Tighter height control | More flexible |
| Worst-case height | \(O(\log n)\) | \(O(\log n)\) |
| Metadata | Usually stores height or balance factor | Usually stores color |
| Insert/delete | Updates heights and rebalances; delete may rotate at multiple ancestors | Adjusts colors and rotates per rules |
| Practical trade-off | Often suited when low lookup depth is prioritized | Often suited when balancing lookup and update work |

One cannot declare AVL **always faster** than Red–Black or vice versa across all programs. Actual cost also depends on node layout, caches, read/write workload mix, and implementation quality.

## 14. Balanced Trees and Complete Trees Are Not the Same

In programming, several structures are called "trees" or "balanced" while maintaining very different invariants:

| Structure | Core invariant | Arbitrary key search | Notable strength |
|---|---|---|---|
| **Plain BST** | Left smaller, right larger | \(O(h+1)\), potentially \(O(n)\) | Ordered keys when shape stays favorable |
| **AVL / Red–Black** | BST invariant + height control | Worst-case \(O(\log n)\) | Ordered lookup and updates |
| **Binary heap** | Complete tree + min/max parent–child rule | No \(O(\log n)\) guarantee for arbitrary keys | Peek/extract min or max priority |
| **B-tree / B+ tree** | Multi-way nodes + key bounds + equal leaf depth | \(O(\log_B n)\) node levels in simple model | Page-based storage indices, range scans |
| **Trie** | Keys branch by character/prefix | Depends on key length | Prefix / character / bit lookups |

**Heap example:** in a min-heap, parents are never larger than children. Yet a right child can hold a key much smaller than keys inside the left subtree. Never apply BST search ("if smaller go left, if larger go right") to a heap.

**Trie example:** a trie branches across many characters per node rather than comparing whole keys as in a BST. Trie depth relates to **key length**, not directly to \(\log n\).

## 15. B-Trees and B+ Trees: Reducing Data-Page Accesses

Binary trees have many nodes each holding a single key, so search paths can traverse many nodes. In external storage, reading one disk or DB page typically costs far more than comparing a few extra keys already in RAM.

A **B-tree** organizes nodes that hold **multiple sorted keys** and many children. A node with k keys generally partitions the key space into **k+1 intervals** for its subtrees; exact rules depend on B-tree order. Nodes are maintained so all leaves lie at the **same depth**, with high branching factor.

~~~text
          [20 | 50]               ← one node holding two keys
        /     |      \
   <20      20..50     >50
  [4|9]    [27|38]   [60|75|90]
~~~

This diagram illustrates **interval partitioning** only; it does not depict every min/max key-count constraint of a specific B-tree order.

### 15.1. Why Is a High Branching Factor Useful?

If each node branches up to roughly \(B\) subtrees, root-to-leaf **node levels** scale roughly as \(O(\log_B(n+1))\), assuming nodes stay populated per B-tree rules.

Aligning node size with **page size** lets a single I/O read fetch many keys; thus page accesses can be far fewer than in single-key-per-node trees.

However:

- Within each node, searching for the matching key interval still runs via linear or binary search.
- On insert/delete, nodes may **split**, **borrow**, or **merge** keys to preserve invariants.
- Real cost depends on caches, storage engines, and index design.

### 15.2. B+ Trees and Range Queries

In common **B+ tree** variants, records or record pointers reside in **leaf nodes**, while internal nodes primarily hold routing keys; leaves are typically linked together for convenient **sequential key-order scans**.

This is why databases use B-tree/B+ tree families for **ordered indices** and queries like:

~~~sql
SELECT *
FROM products
WHERE price_cents BETWEEN 10000 AND 20000
ORDER BY price_cents;
~~~

However, do not claim every DBMS uses the exact same B+ tree variant, or that having an index automatically makes that query fast: query optimizers also weigh **selectivity**, data distribution, composite keys, table-fetch I/O, and execution constraints.

## 16. Building a Balanced Tree from a Sorted List

Given a **strictly increasing sequence of keys** to construct an initial BST, we can pick the **middle element as root** and recursively build left and right subtrees.

Example `[1,2,3,4,5,6,7]`:

~~~text
Sequence: [1, 2, 3, 4, 5, 6, 7]
                    |
             pick mid: 4
                    |
                    v
                 4
               /   \
          [1,2,3]  [5,6,7]
             |         |
             v         v
             2         6
            / \       / \
           1   3     5   7
~~~

### 16.1. Illustrative Python Code

~~~python
def balanced_from_sorted(keys: list[int]) -> Node | None:
    """Precondition: keys strictly increasing, unmutated during build."""
    def build(lo: int, hi: int) -> Node | None:
        if lo >= hi:
            return None
        mid = lo + (hi - lo) // 2
        node = Node(keys[mid])
        node.left = build(lo, mid)
        node.right = build(mid + 1, hi)
        return node

    return build(0, len(keys))


root = balanced_from_sorted([1, 2, 3, 4, 5, 6, 7])
assert root is not None and root.key == 4
~~~

This reuses `Node` from Section 5; it does not check whether `keys` is actually strictly increasing. If the precondition fails, it still builds a **binary tree**, without guaranteeing a valid BST.

### 16.2. Cost and Limitations

Each key allocates **one node**, so n nodes are created; time is **\(\Theta(n)\)** under constant-cost node creation, node space is **\(\Theta(n)\)**, plus **\(O(\log(n+1))\)** recursion stack from near-even halving.

When **dynamic insertions/deletions** follow, an initially balanced tree can gradually skew. Thus "build once from a sorted sequence" **does not replace** self-balancing mechanisms if state updates frequently.

If existing tree nodes hold values, external pointers, metadata, or composite keys, rebuilding fresh nodes can alter **node identities and references**; structure replacement must be coordinated safely.

## 17. Verifying BST and AVL Invariants

A tree structure may look plausible visually yet hide an out-of-bounds key or wrong height metadata. We can write verification functions using **key bounds propagated from ancestors**.

### 17.1. Validating a BST Using Allowed Ranges

~~~python
def is_bst(root: Node | None) -> bool:
    def valid(node: Node | None, low: int | None, high: int | None):
        if node is None:
            return True
        if low is not None and node.key <= low:
            return False
        if high is not None and node.key >= high:
            return False
        return (
            valid(node.left, low, node.key)
            and valid(node.right, node.key, high)
        )

    return valid(root, None, None)
~~~

With distinct integers, `low` and `high` are **strict bounds**. Every node is checked against the **interval enforced by all of its ancestors**. This catches the bug of putting 10 in 8's left subtree from Section 3.

Assuming no cycles and no improperly shared nodes, it visits at most n nodes: time **\(O(n)\)**, stack \(O(h+1)\). It **is not a general graph validator**; if a cycle exists, recursion may loop or overflow the stack.

### 17.2. Checking Heights in an AVL Tree

To validate an AVL tree, simultaneously verify:

1. The tree satisfies the BST invariant.
2. At every node, child heights differ by at most 1.
3. Metadata `node.height` matches the actual height computed from its children.

~~~python
def verify_avl(root: AVLNode | None) -> bool:
    def check(node, low, high):
        if node is None:
            return True, -1
        if (low is not None and node.key <= low) or (
            high is not None and node.key >= high
        ):
            return False, -1

        left_ok, left_height = check(node.left, low, node.key)
        right_ok, right_height = check(node.right, node.key, high)
        expected_height = 1 + max(left_height, right_height)
        ok = (
            left_ok
            and right_ok
            and abs(left_height - right_height) <= 1
            and node.height == expected_height
        )
        return ok, expected_height

    return check(root, None, None)[0]


root = None
for value in [30, 10, 20, 5, 15, 25, 35]:
    root = avl_insert(root, value)
assert verify_avl(root)
~~~

This uses `AVLNode` and `avl_insert` from Section 12, assuming structurally valid tree links (no cycles or illegal node sharing). Verification takes **\(O(n)\)** time and **\(O(h+1)\)** stack; stronger checks would also verify **node identity** uniqueness and data types on untrusted inputs.

### 17.3. Why Not Check Balance Only at the Root?

The root's two subtrees may have nearly equal heights while a **deeper** node is severely skewed. The AVL invariant applies **at every node**, so checking only the root difference is insufficient.

Likewise, checking that an inorder traversal yields sorted keys confirms BST ordering on a valid finite binary tree, yet **does not verify** height metadata or AVL balance.

## 18. Comparing Options for Storing Key Sets

A data structure should be chosen based on **frequent operations**, **whether ordering is needed**, and **environment constraints**.

| Structure | Key search | Insert / delete | Ordered traversal | Notes |
|---|---|---|---|---|
| **Unsorted array** | \(O(n)\) linear scan | Append can be \(O(1)\) amortized with spare capacity; arbitrary deletion usually \(O(n)\) shifting | Requires sorting first | Fast indexed access, contiguous memory |
| **Sorted array** | \(O(\log n)\) via binary search | \(O(n)\) worst case due to shifting elements | Convenient, contiguous | Cache-friendly, efficient for mostly-static data |
| **Hash table** | Expected \(O(1)\) under suitable hash/distribution | Expected \(O(1)\) | Not inherently in key order | Not optimal for range queries / sorted order |
| **Unbalanced BST** | \(O(h+1)\), worst-case \(O(n)\) | \(O(h+1)\) | Inorder is sorted | Sensitive to operation history |
| **AVL / Red–Black** | Worst-case \(O(\log(n+1))\) | Worst-case \(O(\log(n+1))\) | Inorder is sorted | Requires metadata and rebalancing |
| **Binary heap** | No strong guarantee for arbitrary keys | Insert and extract min/max \(O(\log n)\) | No sorted inorder traversal | Ideal for priority queues |
| **B-tree / B+ tree** | Logarithmic node-level height with wide branching | Splits/merges | Efficient ordered scans in suited designs | Useful for page/disk-backed data |

Numbers in the table assume basic comparison, assignment, and access fit the unit-cost model. With long strings or complex key comparisons, comparison costs scale total work.

### 18.1. When Do Balanced Search Trees Truly Shine?

Suppose an e-commerce app manages tens of thousands of product codes and frequently:

- Looks up a specific code.
- Inserts new codes and deletes discontinued codes.
- Fetches codes in range `A100` to `A900`.
- Iterates in ascending order.

A balanced search tree supports all four groups of operations in one structure because it **maintains sorted order across updates**.

If the app only looks up primary keys by exact match without needing ordering and has a suitable hash function, a **hash table** can be simpler and faster in practice.

If data is nearly **static**, a **sorted array** with binary search can be very fast due to contiguous memory and low overhead, even though middle updates are costly.

### 18.2. Range Queries on a Balanced BST

To list all keys in \([L,R]\), subtrees guaranteed outside the interval need not be visited:

~~~python
def range_query(root: Node | None, low: int, high: int) -> list[int]:
    result = []

    def visit(node: Node | None):
        if node is None:
            return
        if node.key > low:
            visit(node.left)
        if low <= node.key <= high:
            result.append(node.key)
        if node.key < high:
            visit(node.right)

    visit(root)
    return result


root = balanced_from_sorted([1, 2, 3, 4, 5, 6, 7])
assert range_query(root, 3, 5) == [3, 4, 5]
~~~

This illustrative function assumes a **distinct-integer BST**. When tree height is h and k keys match, pruned traversal can run in **\(O(h+k)\)** time excluding non-constant value storage; with \(h=O(\log(n+1))\), this yields \(O(\log(n+1)+k)\).

**Do not promise \(O(\log n)\) for returning k results:** merely emitting k elements into output already takes \(\Omega(k)\) work.

## 19. Invariants and Correctness Proofs for Tree Operations

When designing data structures, we ask not just "does the code run?" but **does every operation preserve the properties that give the structure meaning?**

For a distinct-key BST, invariant:

\[
I(T):\quad
\forall u\in T,\
\bigl(\forall x\in Left(u):key(x)<key(u)\bigr)
\land
\bigl(\forall y\in Right(u):key(y)>key(u)\bigr).
\]

Along with the **tree structure** invariant: one root, one parent per non-root node, and no cycles.

### 19.1. Proving Search via Candidate Set

At the start of each search step, assume **if the target key exists in the uneliminated region, it must lie in the current node's subtree**.

- If equal to node's key: found.
- If smaller: no key in the right subtree or the current node can match. Narrow to the left subtree.
- If larger: symmetrically, narrow to the right subtree.

The invariant "the answer, if present, remains in the uneliminated region" holds. Each step descends one level, eventually finding the key or hitting an empty link to report absent.

### 19.2. Proving Insertion Preserves Order

A plain BST insertion:

1. Starts with a tree satisfying the invariant.
2. Steps left/right by comparison, honoring all **ancestor key bounds**.
3. Creates the new node only at an **empty child link** within the valid key interval.
4. Leaves links of other subtrees untouched.

Thus existing order relations hold, and the new key satisfies all bounds along the root-to-leaf path. This proves **BST correctness**, not **AVL correctness**, because height may grow and break balance.

### 19.3. Proving Deletion Preserves Order

- Deleting a leaf introduces no keys into any subtree.
- Deleting a one-child node **reattaches a valid subtree** inside the exact ancestor interval.
- Deleting a two-child node using its **successor** keeps smaller keys to the left and larger keys to the right; afterward, **removing the old successor node** prevents duplicates.

Crucially, **key and associated data** must stay coupled as a consistent unit if a node stores both `key` and `value`.

### 19.4. Rotation Invariants and Balance

Rotations are proven BST-valid by the ordering:

\[
A < x < B < y < C.
\]

After rotation, subtrees remain in the exact same key intervals. Yet AVL must still verify height differences, and Red–Black must verify colors and black-heights. **Preserving order does not prove balance was preserved.**

### 19.5. Termination of Recursive Tree Algorithms

In traversals, BST checks, and recursive updates, every child call enters a **strictly smaller subtree**, assuming a finite, acyclic structure. Node count or subtree height serves as a **termination measure**, ensuring calls eventually hit `None` or a base case.

If a link bug points a node back to an ancestor, the "tree" assumption fails; termination and complexity arguments no longer apply.

## 20. Iterative Inorder Traversal with a Stack

`delete`, `balanced_from_sorted`, and `is_bst` above used recursion. Recursion keeps code close to tree definitions but consumes **call-stack frames**. Inorder traversal can also use an **explicitly managed stack**:

~~~python
def inorder_iterative(root: Node | None) -> list[int]:
    result = []
    stack = []
    current = root

    while current is not None or stack:
        while current is not None:
            stack.append(current)
            current = current.left

        current = stack.pop()
        result.append(current.key)
        current = current.right

    return result


root = balanced_from_sorted([1, 2, 3, 4, 5, 6, 7])
assert inorder_iterative(root) == [1, 2, 3, 4, 5, 6, 7]
~~~

Explanation:

1. Walk down the left spine, **pushing nodes onto the stack**.
2. When no left child remains, pop the most recent node and record its key.
3. Move to its right subtree and repeat walking down its left spine.

Each node is **pushed and popped once**, giving **\(\Theta(n)\)** time. The explicit stack holds up to **\(O(h+1)\)** nodes where h is height. A skewed tree can still make the stack large, yet this loop avoids **Python's recursion depth limit**.

### 20.1. Level-Order Traversal with a Queue

~~~python
from collections import deque


def level_order(root: Node | None) -> list[int]:
    if root is None:
        return []

    result = []
    queue = deque([root])
    while queue:
        node = queue.popleft()
        result.append(node.key)
        if node.left is not None:
            queue.append(node.left)
        if node.right is not None:
            queue.append(node.right)
    return result


root = balanced_from_sorted([1, 2, 3, 4, 5, 6, 7])
assert level_order(root) == [4, 2, 6, 1, 3, 5, 7]
~~~

Each node enters and leaves the queue once, taking \(\Theta(n)\) time. Queue size scales with **level width**, worst-case \(O(n)\), as in a nearly complete tree with many leaves on the bottom level.

## 21. Practical Scenario: An Ordered Product Price Index

Suppose a retail app must support:

- Adding new products with unique `product_id`.
- Looking up a product by ID.
- Filtering products priced within \([L,R]\).
- Listing products in ascending price order.

Storing products solely in a hash table by ID makes ID lookup easy, yet **price range queries** are awkward. We can maintain a secondary ordered index using a **composite key**:

~~~text
(price_cents, product_id) → product record
~~~

**Why use a composite key?** Multiple products can share the same price. Under a distinct-key BST convention keyed solely by price, a second product with the same price would look like a duplicate and be dropped. Appending ID creates a strict total order:

~~~text
(10000, 11) < (10000, 25) < (15000, 7)
~~~

### 21.1. Updating a Product's Price

If product 25's price changes from 10000 to 20000:

1. **Remove the old index entry** `(10000,25)`.
2. **Insert the new index entry** `(20000,25)`.
3. Ensure primary data and index stay consistent across transactions or valid update operations.

Mutating `price_cents` **in place** inside an existing tree node can break the search invariant. Even though the node holds the updated product data, comparisons along search paths will route to the wrong branch.

### 21.2. Data Structures Do Not Automatically Solve Concurrency

Two threads inserting or deleting concurrently can interleave parent–child link edits, losing updates or creating non-tree shapes. A single-threaded AVL algorithm **is not automatically thread-safe** just because it has a balance invariant.

Multi-threaded usage requires locking policies, concurrent tree structures, or versioning schemes. In DBMSs, index and transaction managers also handle latching, pages, write-ahead logging, and crash recovery.

### 21.3. A Tree Is a Data Structure; an Index Is a System-Wide Contract

An **index** must maintain the binding between keys and records:

\[
\text{index}[key]\longrightarrow\text{correct record for }key.
\]

A BST proven **order-valid** can still be a **broken index** if attached values are stale, deleted records linger in the index, or composite keys fail to reflect business rules.

Thus choosing a tree in production requires verifying both **local structural correctness** and **consistency with the indexed data**.

## 22. Common Mistakes When Learning Search Trees

| Misconception | Accurate analysis | How to fix |
|---|---|---|
| "Every binary tree supports binary search." | Binary trees limit child count only, not key order | Check key ordering across entire subtrees |
| "Just check left child < parent < right child." | A deeper descendant can violate an ancestor's bound | Propagate `low/high` interval bounds |
| "BST search is always \(O(\log n)\)." | Skewed BSTs can have height \(n-1\) | Use AVL/Red–Black or enforce shape bounds |
| "Two branches at the root means balanced." | Deeper nodes can still be severely skewed | Check balance invariant at **every node** |
| "Rotating a tree swaps node keys." | Standard rotations rewire **tree links**, keeping inorder | Draw subtrees A, B, C during rotations |
| "One rotation is always enough." | LR/RL need double rotations; structures also update metadata | Distinguish all four AVL cases |
| "If rotation preserves BST order, AVL is valid." | Height differences and metadata must also hold | Verify both invariants |
| "BSTs accept duplicate keys without any rule." | Comparison and duplicate storage rules must be consistent | Use counts, value lists, or composite keys |
| "Deleting a two-child node just copies successor's key." | Must also delete the **old successor node** and move associated value | Keep keys and records coupled |
| "No need to reassign root after insert/delete/rotate." | Subtree roots can change | Assign `root = ...` |
| "Inorder traversal is \(O(\log n)\) on balanced trees." | Visiting all n nodes must cost \(\Theta(n)\) | Distinguish point queries from full scans |
| "Heaps are BSTs because they are binary trees." | Heaps use min/max parent–child rules, not left/right partitioning | Pick structure by required operations |
| "Sorting then inserting sequentially builds a balanced tree." | Ascending inserts into a BST form a chain | Build from midpoint or use self-balancing |
| "Cache and language do not affect runtime." | Model complexity differs from wall-clock time | Benchmark and check memory costs |
| "Single-threaded tree correctness implies thread safety." | Race conditions corrupt links and metadata | Design synchronization / transactions |

### 22.1. Edge Cases Worth Testing

**Empty tree:** search returns not found; traversal returns empty list; insert creates root.

**Single node:** height is 0; deleting sole key leaves tree empty.

**Duplicate keys:** no extra node created under this lesson's contract.

**Ascending/descending insert order:** quickly skews plain BSTs.

**Deleting root:** can change the root, especially a one-child root.

**Deleting two-child node:** requires successor replacement and old position removal.

**Out-of-range keys:** search must stop at `None` without scanning the whole tree.

**Very deep trees:** recursive code can hit call-stack limits.

**Stale metadata:** a BST can still find keys accurately while AVL guarantees fail if stored heights disagree with actual structure.

## 23. Practice Exercises

Try answering before reading the solutions. For height calculations, use the **edge-count** convention, empty tree height −1.

**Exercise 1 — Terminology and Structure.** A tree has root A with two children B/C; B has one child D; C has two children E/F. How many nodes, how many edges, which are leaves, what is D's depth, and what is the tree's height?

**Exercise 2 — Binary Tree vs. BST.** Each node has at most two children. Is that enough to call the structure a BST? Write the extra condition for distinct keys.

**Exercise 3 — Whole-Subtree Invariant.** Consider root 10, left child 5, and 5's right child 12. Do 5 and 12 have a valid parent–child ordering locally? Is the whole tree a BST?

**Exercise 4 — Traversals.** For a BST with root 8, left 4, right 12; 4 has 2/6, 12 has 10/14. Write preorder, inorder, postorder, and level-order outputs.

**Exercise 5 — Search.** Search for key 10 in Exercise 4's BST. List visited nodes in order. When searching for 11, where does the algorithm reach before reporting not found?

**Exercise 6 — Ascending Insertion.** Insert 1,2,3,4,5,6 into an initially empty plain BST. Sketch its shape and compute height. Worst-case search needs up to how many node comparisons?

**Exercise 7 — Balanced Initial Insertion.** Insert 4,2,6,1,3,5,7 into an empty BST. Compute height. Does the same key set as 1,2,3,4,5,6,7 produce the same shape?

**Exercise 8 — Deleting a Two-Child Node.** In Exercise 4's BST, delete key 8 using its successor. Which key replaces 8, and what must happen at the successor's old location?

**Exercise 9 — Height Bound.** Why does a binary tree of height h hold at most \(2^{h+1}-1\) nodes? What is the minimum possible height of a tree with n=15 nodes?

**Exercise 10 — Why Balance?** Compare height and worst-case search between a skewed n-node BST and an n-node AVL tree (large n) in Big-O.

**Exercise 11 — Single Rotation.** Given x with right child y and subtrees A,B,C as in Section 10, draw the result of left-rotating at x. Why does inorder stay unchanged?

**Exercise 12 — LL Case.** Insert 30,20,10 into an empty AVL tree. Which node rotates, in which direction, and what is the final root?

**Exercise 13 — LR Case.** Insert 30,10,20 into an empty AVL tree. Which rotations are executed in order?

**Exercise 14 — Validating AVL.** A node's left subtree has height 3 and right subtree has height 1. Does it satisfy the AVL invariant? What is its balance factor?

**Exercise 15 — Red–Black.** State two key color constraints of Red–Black trees and explain why Red–Black does not enforce left/right height differences of at most 1.

**Exercise 16 — Range Query.** On a balanced BST holding `[1,2,3,4,5,6,7]`, what does querying range 3 to 5 return? Why can time not be strictly less than \(\Omega(k)\) when returning k keys?

**Exercise 17 — Choosing Structures.** Recommend suitable structures for: (a) repeatedly extracting the minimum-priority element, (b) key lookup plus ascending iteration, (c) ID lookup without ordering, (d) page-based storage indices.

**Exercise 18 — Duplicate Keys.** A store has two products priced at 12000. If a duplicate-disallowing BST keys solely on price, what breaks? Propose an alternative key design.

**Exercise 19 — Mutating Keys in Place.** In a price-indexed tree, a product's price changes from 12000 to 20000. Why can simply reassigning the key inside the existing node break searches? State how to update properly.

**Exercise 20 — Tree from Sorted Sequence.** Given `[1,2,3,4,5,6,7,8,9]`. Pick the middle as root, recursing on half-open slices. What is the root under `mid=(lo+hi)//2`? State build time order and height.

**Exercise 21 — Combining Correctness and Memory.** Recursive inorder runs on a skewed 1-million-node BST. Theoretically, how many nodes are processed? What runtime hazard arises in Python?

**Exercise 22 — Concurrency.** Two threads concurrently insert into a shared AVL tree without synchronization. Does single-threaded insertion correctness guarantee BST and height invariants remain valid? Why or why not?

### Answers and Solutions

1. **6 nodes**, **5 edges**. Leaves are **D, E, F**. Path A→B→D has 2 edges so D's depth is **2**; longest path from A to a leaf has 2 edges, so tree height is **2**.
2. **No.** Binary trees only cap children at two. BSTs require every key in the **entire left subtree** to be smaller than the node's key, every key in the **entire right subtree** to be larger, and both subtrees to be BSTs.
3. Node 12 exceeds direct parent 5, so locally at 5 it looks valid. However, 12 lies inside **root 10's left subtree**, so it must be smaller than 10. The tree **is not a BST**.
4. Preorder: **8,4,2,6,12,10,14**. Inorder: **2,4,6,8,10,12,14**. Postorder: **2,6,4,10,14,12,8**. Level-order: **8,4,12,2,6,10,14**.
5. Search 10: compares **8 → 12 → 10**. Search 11: **8 → 12 → 10**, then enters **10's empty right child** and returns not found.
6. Tree becomes a right-skewed chain `1→2→3→4→5→6`, height **5**. Searching the bottom key needs **6 node comparisons**, scaling as \(\Theta(n)\) for n keys.
7. Tree has root **4**, children 2/6, leaves 1/3/5/7, height **2**. Same keys inserted ascending yield a skewed chain, so **shapes differ**.
8. Successor of 8 is **10**, the smallest key in the right subtree. Move 10 into the root and **delete old node 10** from 12's subtree, reattaching any child of the removed node.
9. Level 0 holds at most 1 node, level 1 at most 2, level h at most \(2^h\); geometric sum is \(2^{h+1}-1\). For n=15, minimum height is **3** since \(2^4-1=15\).
10. Skewed BST has \(h=n-1\), worst-case search \(\Theta(n)\). AVL keeps \(h=O(\log n)\), worst-case search **\(O(\log n)\)** under constant-cost comparisons. Balancing does not make full n-node traversal sublinear.
11. After left rotation, y is subtree root with left child x; x takes A on left and B on right; C stays y's right child. Inorder before/after stays **A, x, B, y, C**.
12. **LL** case: **right rotate at 30**. Final root is **20**, children **10** and **30**.
13. **LR** case: **left rotate at 10**, then **right rotate at 30**; final root **20**.
14. Balance factor \(BF=3-1=\mathbf{2}\). Since \(|BF|>1\), node **violates AVL**.
15. E.g.: **no red node has a red child** and **every path to a NIL leaf has the same black-node count**. Color rules bound **overall path length ratios**, without forcing per-node child height differences to 0 or 1.
16. Returns **[3,4,5]**, k=3. Even though locating the region takes \(O(\log n)\) on a balanced tree, **emitting k keys** has lower bound \(\Omega(k)\) under constant-cost output writes.
17. (a) **Min-heap** or priority queue. (b) **AVL/Red–Black** or similar ordered key set. (c) **Hash table** with suitable hash distribution. (d) **B-tree/B+ tree** or page-oriented index family.
18. Inserting the second product treats it as a **duplicate key** and fails to store it. Use composite key **`(price_cents, product_id)`** or store a list of products per price node.
19. Node position reflects ancestor bounds. Mutating key in place can violate its interval, misrouting searches. **Delete the old key and insert the new key** per the index update contract, keeping source data and index consistent.
20. With `lo=0,hi=9`, `mid=4`, key at index 4 is **5**, so root is **5**. One node per key: **\(\Theta(n)\)** time, **\(\Theta(n)\)** node memory, height **\(O(\log n)\)** from near-even splitting.
21. Full traversal visits **n = one million nodes**, work order **\(\Theta(n)\)**. Yet recursing nearly n levels deep can hit **Python's recursion/stack limit**. Iterative traversal or balanced trees avoid this risk.
22. **No.** Concurrent operations can read stale metadata, overwrite links, or interleave rotations; the tree can lose nodes, break order, or corrupt heights. Proper **synchronization or concurrent data structures** are needed to protect invariants across permitted schedules.

## 24. Self-Assessment Checklist

- [ ] I know what rooted trees, edges, leaves, subtrees, depth, and height are.
- [ ] I can distinguish binary trees, BSTs, heaps, and balanced search trees.
- [ ] I know the **edge-count** height convention, empty tree height −1.
- [ ] I can explain the BST invariant over **all descendants**, not just direct children.
- [ ] I understand and can trace BST search, insertion, and deletion.
- [ ] I know how to handle all **three deletion cases** and the successor's role.
- [ ] I can trace preorder, inorder, postorder, and level-order traversals.
- [ ] I can explain why inorder on a distinct-key BST yields ascending order.
- [ ] I analyze operations in terms of height \(h\) instead of assuming every BST is \(O(\log n)\).
- [ ] I can draw a skewed tree from ordered inserts and compare it to a balanced tree.
- [ ] I can prove left/right rotations preserve inorder sequence.
- [ ] I recognize LL, RR, LR, RL and the AVL balance factor formula.
- [ ] I understand why AVL and Red–Black invariants imply logarithmic height.
- [ ] I know balance must be maintained **after every update**, not just on initial construction.
- [ ] I understand B-tree/B+ tree multi-way nodes reduce storage page accesses.
- [ ] I know when hash tables, sorted arrays, heaps, or balanced BSTs fit better.
- [ ] I recognize hazards of duplicate keys, mutated keys, stale metadata, and excessive recursion.
- [ ] I remember range-query cost depends on the **number of returned elements**.
- [ ] I account for **consistency and concurrency** when using trees as indices in real systems.

**Core takeaway:** trees represent hierarchical data; **BSTs** add an ordering invariant to prune entire subtrees during search. Yet root-to-leaf operation speed depends on **height \(h\)**: skewed trees can degrade costs to **\(\Theta(n)\)**. Self-balancing trees like **AVL** and **Red–Black** use rotations and auxiliary invariants to maintain **\(h=O(\log n)\)**, delivering ordered lookups and updates with strong worst-case bounds. Choosing the right structure also depends on range queries, duplicates, memory, I/O, concurrency, and real system needs.
