# Zig, Zig-Zig, and Zig-Zag Steps

A **splay tree** is a self-adjusting binary search tree. After accessing a node, the tree performs rotations to move that node up to the **root**. These rotations are organized into three cases: **zig**, **zig-zig**, and **zig-zag**. They make the recently used node easier to reach in subsequent operations.

Unlike an AVL tree or Red-Black tree, a splay tree does not try to keep height balanced after every operation via a fixed local condition. Instead, it adjusts tree shape according to **access history**. By *amortized analysis*, a sequence of operations has O(log n) amortized average cost per operation, even though an individual access can still take O(n).

This lesson focuses on the three splay steps. We will identify the node to bring to the root along with its parent and grandparent; recognize the four left/right orientations; perform rotations in the right order; and check the BST invariant after each rotation.

After this lesson, you can:

1. Identify `x`, `p` (parent), and `g` (grandparent) in a splay step.
2. Distinguish zig, zig-zig, and zig-zag by left/right positioning.
3. Perform single or double rotations correctly and update parent–child links.
4. Explain why zig-zig and zig-zag use different rotation orders.
5. Write the splay loop and verify that the target node becomes the root.
6. Distinguish the O(log n) amortized guarantee from the O(n) worst-case of a single operation.

## 1. Splay Trees and the Goal of Splaying

A splay tree is still a **BST**: for every node v, every key in the left subtree is smaller than `v.key`, and every key in the right subtree is larger than `v.key` (this lesson assumes distinct keys). The difference is that after searching, inserting, or in some variants deleting, we call **splay(x)** to bring node x to the root.

Example BST:

~~~text
             50
           /    \
         30      80
        /  \    /
      20   40  70
~~~

If key 20 was just accessed, the splay tree performs one or more rotations to bring 20 to the root. The keys must still keep their inorder sequence:

~~~text
20, 30, 40, 50, 70, 80
~~~

Tree shape changes, yet BST order stays unchanged. Therefore, every rotation must preserve ordering relationships among keys.

### Splay Is Not Immediate Height Balancing

- **AVL tree:** maintains the height difference of the two subtrees at every node within a fixed limit.
- **Red-Black tree:** maintains color and black-path invariants to bound height.
- **Splay tree:** does not require the tree to stay balanced after each individual operation; it moves the accessed node to the root via rotations.

A frequently accessed node tends to stay near the root across splays. However, the tree can temporarily become severely skewed. A splay tree's performance guarantee is **amortized over a sequence of operations**, not an O(log n) bound on every individual operation.

## 2. Three Nodes to Identify: x, p, and g

In each splay loop iteration, we inspect:

- `x`: the node currently being moved to the root.
- `p`: the direct parent of x (`x.parent`).
- `g`: the grandparent of x, i.e., `p`'s parent (`p.parent`).

We classify by the existence of p and g:

1. If `p` does not exist, x is already the root — done.
2. If p exists but `g` does not exist, use **zig**.
3. If both p and g exist, use **zig-zig** or **zig-zag** depending on the direction of x relative to p and p relative to g.

Diagram:

~~~text
If x is root:
    x
    └── done

If p is root:
    p
   /
  x
    └── zig

If all three exist:
       g
      /
     p
    /
   x
    └── zig-zig (LL)
~~~

When reading diagrams, look at **two consecutive relationships**:

- Is x on the left or right of p?
- Is p on the left or right of g?

Two same-direction relationships give zig-zig; two opposite-direction relationships give zig-zag.

## 3. Reviewing the Two Basic Rotations

Zig, zig-zig, and zig-zag are all constructed from two BST rotations: **right rotation** and **left rotation**.

### Right Rotation at Node y

Precondition: y has a left child x. After rotating, x moves up to y's position; y becomes x's right child; x's previous right subtree moves to become y's left subtree.

~~~text
Before:                   After rotate_right(y):

        y                         x
       / \                       / \
      x   C                     A   y
     / \                           / \
    A   B                         B   C
~~~

Links that must be updated:

1. `x = y.left`.
2. `y.left = x.right`.
3. If B exists, `B.parent = y`.
4. Attach x into y's old position (updating root or old parent's link).
5. `x.right = y`.
6. `y.parent = x`.

### Left Rotation at Node x

This is the symmetric operation: x has a right child y; y moves up to x's position, x becomes y's left child, and y's previous left subtree moves to become x's right subtree.

~~~text
Before:                   After rotate_left(x):

      x                           y
     / \                         / \
    A   y                       x   C
       / \                     / \
      B   C                   A   B
~~~

Links that must be updated follow symmetrically in the opposite direction.

### Why Do Rotations Preserve BST Order?

For right rotation:

- Before rotation: every key in A is less than x; every key in B lies between x and y; every key in C is greater than y.
- After rotation: A remains to the left of x; B lies to the right of x yet to the left of y; C remains to the right of y.

Hence the inorder sequence remains:

\[
A,\ x,\ B,\ y,\ C.
\]

Left rotation uses the symmetric argument. Because splaying consists solely of valid BST rotations, it preserves the key set and search order.

## 4. Zig: x's Parent Is the Root

**Zig** occurs when x has parent p and p has no parent (`g == null`). A single rotation suffices to bring x to the root.

### Right Zig: x Is Left Child of p

~~~text
Before:                After:

       p                  x
      / \                  \
     x   C                  p
      \                    / \
       B                  B   C
~~~

Perform `rotate_right(p)`. Node x becomes the root, and p becomes the right child of x. Subtree B moves to become the left child of p.

### Left Zig: x Is Right Child of p

~~~text
Before:                After:

    p                      x
   / \                    /
  A   x                  p
     / \                / \
    B   C              A   B
~~~

Perform `rotate_left(p)`. Node x becomes the root, and p becomes the left child of x.

**Remember:** zig is the final step of splaying when x is only one edge away from the root. Each zig step uses **one single rotation**.

## 5. Zig-Zig: x and p Lie on the Same Side of g

**Zig-zig** occurs when x and p both sit on the left or both sit on the right:

- **LL:** x is the left child of p, and p is the left child of g.
- **RR:** x is the right child of p, and p is the right child of g.

In both cases, rotate **g first**, then rotate **p**. These are two rotations in the same direction.

### LL Case (Left-Left)

~~~text
Before:

          g
         / \
        p   D
       / \
      x   C
     / \
    A   B

Step 1: rotate_right(g)

          p
         / \
        x   g
       / \ / \
      A  B C  D

Step 2: rotate_right(p)

          x
         / \
        A   p
           / \
          B   g
             / \
            C   D
~~~

After two rotations, x rises two levels. The inorder sequence before and after is:

\[
A,\ x,\ B,\ p,\ C,\ g,\ D.
\]

### RR Case (Right-Right)

This is the mirror image of LL:

~~~text
Before:

    g
   / \
  A   p
     / \
    B   x
       / \
      C   D

Step 1: rotate_left(g)

       p
      / \
     g   x
    / \ / \
   A  B C  D

Step 2: rotate_left(p)

          x
         / \
        p   D
       / \
      g   C
     / \
    A   B
~~~

After two rotations, x becomes the root of the tree segment under consideration.

### Why Rotate g Before p?

If you rotated p first instead, node x would move closer to the root, yet the structure could turn into a zig-zag shape and fail to leverage having two same-direction edges. Rotating g first in zig-zig brings p higher, and then rotating p lifts x one level further. Two same-direction rotations lift x by **two levels**.

## 6. Zig-Zag: x and p Lie on Opposite Sides of g

**Zig-zag** occurs when x and p lie on opposite sides:

- **LR:** p is the left child of g, and x is the right child of p.
- **RL:** p is the right child of g, and x is the left child of p.

In this case, rotate **p first**, then rotate **g**. The two rotations go in opposite directions.

### LR Case (Left-Right)

~~~text
Before:

          g
         / \
        p   D
       / \
      A   x
         / \
        B   C

Step 1: rotate_left(p)

          g
         / \
        x   D
       / \
      p   C
     / \
    A   B

Step 2: rotate_right(g)

          x
         / \
        p   g
       / \ / \
      A  B C  D
~~~

### RL Case (Right-Left)

This is the mirror image:

~~~text
Before:

    g
   / \
  A   p
     / \
    x   D
   / \
  B   C

Step 1: rotate_right(p)

    g
   / \
  A   x
     / \
    B   p
       / \
      C   D

Step 2: rotate_left(g)

          x
         / \
        g   p
       / \ / \
      A  B C  D
~~~

### Why Does Zig-Zag Rotate p First?

In LR, x sits to the right of p, so left-rotating at p lifts x above p. Then x sits as the left child of g, so right-rotating at g brings x to the root of the segment. RL works identically in reverse.

**Remember:** zig-zag is two opposite-direction rotations: **rotate p first, then g**. After two rotations, x rises two levels and inorder order remains preserved.

## 7. Quick Identification Table for the Three Cases

| Position of x vs. p | Position of p vs. g | Case | Rotation order |
| --- | --- | --- | --- |
| p is root | — | **Zig** | Rotate p to lift x up |
| Left | Left | **Zig-zig (LL)** | Right-rotate at g, then right at p |
| Right | Right | **Zig-zig (RR)** | Left-rotate at g, then left at p |
| Right | Left | **Zig-zag (LR)** | Left-rotate at p, then right at g |
| Left | Right | **Zig-zag (RL)** | Right-rotate at p, then left at g |

Quick mnemonic:

- **Same side → same direction → zig-zig.**
- **Opposite sides → opposite directions → zig-zag.**
- **Only parent is root → single zig.**

Do not decide based on key magnitudes of x in isolation. Look at the **actual left/right link relationships** among x, p, and g.

## 8. General Splay Loop

For a node x already in the tree, loop until x becomes the root:

~~~text
splay(x):
    while x.parent != null:
        p = x.parent
        g = p.parent

        if g == null:
            if x is left child of p:
                rotate_right(p)       // zig
            else:
                rotate_left(p)        // zig

        else if x and p are both on left:
            rotate_right(g)           // zig-zig LL
            rotate_right(p)

        else if x and p are both on right:
            rotate_left(g)            // zig-zig RR
            rotate_left(p)

        else if x is right child of p:
            rotate_left(p)            // zig-zag LR
            rotate_right(g)

        else:
            rotate_right(p)           // zig-zag RL
            rotate_left(g)

    return x
~~~

After each iteration, x gets closer to the root: zig lifts x by one level; zig-zig and zig-zag lift x by two levels. When `x.parent == null`, x is the new root.

### A Note on Updating the Root

Each rotation must replace the root of the **subtree segment** with the new node. If the rotated node was previously the whole-tree root, the structure's root variable must update. If it had a higher parent, the new node must be wired into the proper left/right field of that parent. This is why `rotate_left` and `rotate_right` are usually methods on the tree class rather than standalone functions modifying only two local pointers.

## 9. Python Implementation with Parent Pointers

The code below illustrates a splay tree using nodes with `parent`, `left`, and `right`. Both rotation functions simultaneously update:

- Child links of the rotated node.
- `parent` of the intermediate subtree.
- The link from the old parent to the new node.
- `root` if rotation happens at the root.

~~~python
from dataclasses import dataclass
from typing import Optional


@dataclass
class Node:
    key: int
    left: Optional["Node"] = None
    right: Optional["Node"] = None
    parent: Optional["Node"] = None


class SplayTree:
    def __init__(self):
        self.root: Optional[Node] = None

    def _rotate_left(self, x: Node) -> None:
        y = x.right
        if y is None:
            raise ValueError("rotate_left requires a right child")

        # Left subtree of y moves to become right subtree of x.
        x.right = y.left
        if y.left is not None:
            y.left.parent = x

        # Connect y into x's old position.
        y.parent = x.parent
        if x.parent is None:
            self.root = y
        elif x is x.parent.left:
            x.parent.left = y
        else:
            x.parent.right = y

        # Demote x to become left child of y.
        y.left = x
        x.parent = y

    def _rotate_right(self, x: Node) -> None:
        y = x.left
        if y is None:
            raise ValueError("rotate_right requires a left child")

        # Right subtree of y moves to become left subtree of x.
        x.left = y.right
        if y.right is not None:
            y.right.parent = x

        # Connect y into x's old position.
        y.parent = x.parent
        if x.parent is None:
            self.root = y
        elif x is x.parent.left:
            x.parent.left = y
        else:
            x.parent.right = y

        # Demote x to become right child of y.
        y.right = x
        x.parent = y

    def _splay(self, x: Node) -> None:
        while x.parent is not None:
            p = x.parent
            g = p.parent

            if g is None:
                # Zig: p is root.
                if x is p.left:
                    self._rotate_right(p)
                else:
                    self._rotate_left(p)

            elif x is p.left and p is g.left:
                # Zig-zig LL.
                self._rotate_right(g)
                self._rotate_right(p)

            elif x is p.right and p is g.right:
                # Zig-zig RR.
                self._rotate_left(g)
                self._rotate_left(p)

            elif x is p.right and p is g.left:
                # Zig-zag LR.
                self._rotate_left(p)
                self._rotate_right(g)

            else:
                # Zig-zag RL: x is left child of p, p is right child of g.
                self._rotate_right(p)
                self._rotate_left(g)

    def insert(self, key: int) -> Node:
        if self.root is None:
            self.root = Node(key)
            return self.root

        current = self.root
        while True:
            if key == current.key:
                self._splay(current)
                return current
            if key < current.key:
                if current.left is None:
                    current.left = Node(key, parent=current)
                    inserted = current.left
                    break
                current = current.left
            else:
                if current.right is None:
                    current.right = Node(key, parent=current)
                    inserted = current.right
                    break
                current = current.right

        self._splay(inserted)
        return inserted

    def search(self, key: int) -> Optional[Node]:
        current = self.root
        last = None

        while current is not None:
            last = current
            if key == current.key:
                self._splay(current)
                return current
            if key < current.key:
                current = current.left
            else:
                current = current.right

        # Search miss: splay the last visited node.
        if last is not None:
            self._splay(last)
        return None

    def inorder(self):
        result = []
        stack = []
        current = self.root
        while current is not None or stack:
            while current is not None:
                stack.append(current)
                current = current.left
            current = stack.pop()
            result.append(current.key)
            current = current.right
        return result


tree = SplayTree()
for key in [100, 50, 150, 25, 75, 60, 80]:
    tree.insert(key)

print(tree.inorder())
# [25, 50, 60, 75, 80, 100, 150]

found = tree.search(60)
print(found.key if found else None)
# 60
print(tree.root.key)
# 60
print(tree.inorder())
# [25, 50, 60, 75, 80, 100, 150]
~~~

In the example, `search(60)` brings node 60 to the root. The inorder sequence before and after remains identical, showing that rotations alter shape without changing BST ordering.

**Miss convention:** the example splays the last visited node. This is a common choice that brings the position near where the key would be inserted up to the root. Other APIs or variants may adopt a different rule; what matters is defining it consistently.

## 10. Tracing a Splay by Hand

Take the following tree and splay key 25:

~~~text
Before:

              100
             /
            50
           /  \
         25    75
           \
            40
~~~

Node 25 is the left child of 50; 50 is the left child of 100. This is **LL**, i.e. zig-zig. Right-rotate at 100, then right-rotate at 50:

~~~text
Step 1 — rotate_right(100):

          50
         /  \
       25    100
         \   /
         40 75

Step 2 — rotate_right(50):

        25
          \
           50
          /  \
         40  100
             /
            75
~~~

Node 25 has become the root. Check the inorder sequence before and after:

~~~text
Before: 25, 40, 50, 75, 100
After:  25, 40, 50, 75, 100
~~~

This example illustrates a key rule: after rotating at g, p's links have changed, yet **p is still x's parent** in the LL case. Therefore the second rotation can proceed directly at p.

### Tracing Zig-Zag

Consider an LR tree:

~~~text
          100
         /
        50
          \
           75
          /  \
         60   80
~~~

Splay 75:

1. `x=75`, `p=50`, `g=100`. x lies to the right of p, p lies to the left of g → LR.
2. Left-rotate at 50. Now 75 rises above 50 and becomes the left child of 100.
3. Right-rotate at 100. Now 75 rises to the root of the tree segment.

~~~text
After two rotations:

          75
         /  \
        50  100
          \ /
          60 80
~~~

The inorder sequence remains `50, 60, 75, 80, 100`. If intermediate subtrees are hard to track visually, label the four subtrees in inorder sequence as A, B, C, D; after every rotation, the order of these blocks and the node keys must stay unchanged.

## 11. Invariants to Verify After Each Rotation

A single rotation modifies only a small region of the tree. When implementing with pointers, bugs usually come not from the zig-zig/zig-zag formulas, but from **forgetting to rewire one link**. After each rotation, verify:

| Invariant | Condition |
| --- | --- |
| Root | If root exists then `root.parent == null` |
| Bidirectional parent–child | If `v.left == c` then `c.parent == v`; similarly for right |
| Single parent | Every node other than root has only one parent link pointing to it |
| Middle subtree | B moves to the proper opposite side of the demoted node |
| BST order | All left keys < node key < all right keys, across entire subtrees |
| Node set | No node is dropped from the tree or appears twice after rotation |
| Splay goal | After the loop ends, `x is root` |

### Checklist for rotate-left

Suppose we left-rotate at x with y = x.right:

1. Save B = y.left before overwriting.
2. Move B to `x.right`.
3. If B exists, set `B.parent = x`.
4. Place y into x's old slot at its old parent, or update root.
5. Set `y.left = x`.
6. Set `x.parent = y`.

Rotate-right is symmetric. **Never skip step 4**: forgetting to connect y to the old parent can sever the upper tree's link to the rotated region.

### Checking Inorder Order

For a BST with distinct keys, inorder must be strictly increasing. A valid rotation must preserve that sequence. In test code, you can save the inorder sequence before and after each rotation and compare:

~~~python
before = tree.inorder()
tree._rotate_left(node_with_right_child)
after = tree.inorder()
assert after == before
~~~

This is a useful check for a single rotation, though you should still verify `parent` pointers and reachability of all nodes from root. A tree with valid inorder can still have wrong parent links or a detached branch.

## 12. Complexity: A Single Call Can Be O(n), Sequence Amortized O(log n)

Let n be the number of nodes and h be the current height of the tree.

| Component | Cost |
| --- | --- |
| Single left/right rotation | O(1) |
| One zig step | 1 rotation |
| One zig-zig step | 2 rotations |
| One zig-zag step | 2 rotations |
| Splay x from depth d | O(d), at most O(h) |
| BST search before splay | O(h) |
| Single search-then-splay, individual worst case | O(h), can be O(n) |
| Amortized cost of standard splay tree operations | O(log n) per operation over a sequence |

If the tree is currently a long chain, a single splay may perform a linear number of rotations. Therefore you must never state that **every splay operation is always O(log n) worst-case**.

### Intuition Behind Amortized Analysis

A splay tree uses a *potential* quantity measuring how "heavy" subtrees are at each node. When a deep node is brought to the root, the current operation may take many rotations, yet the new shape generally makes subsequent accesses cheaper. Potential analysis shows that the total actual cost of a sequence of operations is bounded by the total amortized cost plus the initial potential.

One standard proof assigns positive weights to nodes. Let `s(v)` be the sum of weights of all nodes in the subtree rooted at v; v's rank is the logarithm of that weight sum, and the whole-tree potential is:

\[
r(v)=\log_2(s(v)),
\qquad
\Phi(T)=\sum_{v\in T}r(v).
\]

With equal weights and n nodes, the access lemma yields an amortized O(log n) bound for a single splay. The full proof uses logarithmic inequalities across subtrees after rotation; what to remember at this level is that **the high cost of a single operation cannot simply be multiplied by the number of accesses to bound total cost**.

If m operations are performed on a tree of at most n nodes, the standard result is total time O((m+n) log n) when accounting for initial potential; with n treated as fixed, average amortized cost is O(log n) per operation.

### Comparison with Strictly Balanced Trees

| Structure | Single search worst-case | Operation sequence | Structural adjustment |
| --- | --- | --- | --- |
| Plain BST | O(n) if skewed | No balance guarantee | Does not self-adjust |
| AVL | O(log n) | O(log n) per operation | Maintains height balance |
| Red-Black | O(log n) | O(log n) per operation | Maintains color invariants |
| Splay tree | O(n) for an individual operation | O(log n) amortized per operation | Splays accessed node to root |

Splay trees are useful when accesses have **temporal locality** or a subset of keys is used repeatedly. If a system requires strict worst-case bounds for every individual query, AVL or Red-Black trees may be more suitable.

## 13. Splaying After Search and Insertion

The three steps zig, zig-zig, and zig-zag are invoked inside a splay loop. They do not decide when an application should splay; the API-level operation selects the target node.

### Successful Search

When key k is found at node x:

1. Return the found result per the API.
2. Call `splay(x)`.
3. x becomes root.

Subsequent searches for the same key or nearby keys can follow shorter paths after the tree self-adjusts.

### Failed Search

If key k is absent, search ends at a null link. A common convention is splaying the **last visited node** to the root. That node is the closest point the search reached before learning k does not exist.

For example, searching for 65 in:

~~~text
          50
         /  \
       30    80
             /
            70
~~~

Search path: 50 → 80 → 70 → go left and hit null. The last visited node is 70; under this convention, splay 70 to the root. The search outcome is still "65 not found."

### Insertion

A simple insertion approach:

1. Insert the new node as in a plain BST.
2. If duplicate key, apply the structure's duplicate policy (e.g., do not create a new node).
3. Splay the new node or the existing node to the root.

In the Python example in section 9, duplicate keys do not create a new node, yet the existing node is splayed to the root. This is one specific policy, not the sole rule for every API.

## 14. Common Pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Confusing zig-zig with zig-zag | Wrong rotation order, wrong shape or fails to lift x properly | Check both x–p and p–g relationships first |
| Zig-zig rotating p before g | Does not perform the standard same-direction step | Rotate g first, then p |
| Zig-zag rotating g before p | Does not perform the standard opposite-direction step | Rotate p first, then g |
| Rotating only once in zig-zig/zig-zag | x is not lifted a full two levels | Perform both rotations |
| Forgetting to update root | Tree keeps old root even after rotation | Rotate must update root if rotated node was root |
| Forgetting parent of middle subtree B | Bidirectional links contradict each other | Update B.parent when moving B |
| Forgetting to attach new node to old parent | Part of tree detaches from root | Update parent.left/right or root |
| Using keys to identify left/right child | Comparator/duplicates can mislead | Use reference comparison `x is p.left` |
| Thinking splay trees are always balanced | Mispredicts worst-case of a single operation | Distinguish worst-case from amortized bounds |
| Thinking rotations alter inorder | Unnecessary worry or flawed structure checks | Compare inorder sequences before/after |

## 15. Self-Check Exercises

### Exercise 1 — Identifying Zig

Given `p` as root and `x` as the right child of p, which rotation brings x to the root?

**Answer:** One **left zig** step: left-rotate at p (`rotate_left(p)`).

### Exercise 2 — Identifying LL

`x` is the left child of p, and p is the left child of g. What case is this and what is the rotation order?

**Answer:** **Zig-zig LL**. Right-rotate at g first, then right-rotate at p.

### Exercise 3 — Identifying RR

`x` is the right child of p, and p is the right child of g. What case is this?

**Answer:** **Zig-zig RR**. Left-rotate at g, then left-rotate at p.

### Exercise 4 — Identifying LR

`p` is the left child of g, and x is the right child of p. What case is this?

**Answer:** **Zig-zag LR**. Left-rotate at p first, then right-rotate at g.

### Exercise 5 — Identifying RL

`p` is the right child of g, and x is the left child of p. What should be done?

**Answer:** **Zig-zag RL**. Right-rotate at p first, then left-rotate at g.

### Exercise 6 — Distinguishing the Two Rotation Orders

Why does zig-zig rotate g before p, whereas zig-zag rotates p before g?

**Answer:** When both edges point the same way, rotating g first positions p so the second same-direction rotation lifts x further. When the edges point opposite ways, rotating p brings x above p into a single-edge relationship with g; then rotating g lifts x to the segment root.

### Exercise 7 — Identifying Last Node on Search Miss

A BST has root 40, right child 70, and 70's left child is 60. Search for key 65 using the splay-last-visited convention. Which node is splayed?

**Answer:** The search path is 40 → 70 → 60 → go right and hit null. The last visited node is **60**, so splay 60.

### Exercise 8 — Checking Inorder Order

Before splaying, the tree's inorder sequence is `[10, 20, 30, 40, 50]`. After a sequence of valid rotations, what must the inorder sequence be?

**Answer:** Still `[10, 20, 30, 40, 50]`. Rotations preserve BST order; only tree shape changes.

### Exercise 9 — Counting Rotations

A splay performs two zig-zig rounds and one final zig round. What is the total number of rotations?

**Answer:** Each zig-zig uses 2 rotations, so two rounds use 4; the final zig uses 1. Total is **5 rotations**.

### Exercise 10 — Root and Parent Pointers

After a right rotation at root g, the new node promoted to root is p. Which parent fields must hold?

**Answer:** `root = p`, `p.parent = null`; node g becomes the right child of p so `g.parent = p`; middle subtree B (if any) becomes the left child of g and must have `B.parent = g`.

### Exercise 11 — Worst-Case vs. Amortized

Can a single search in a splay tree take O(n)? Then why do references still say O(log n) per operation?

**Answer:** Yes. A current tree can be skewed so one access traverses O(n) nodes. O(log n) is the **amortized cost over a sequence of operations**, because splays reshape the tree and today's high cost is offset by reduced potential/cheaper future accesses.

### Exercise 12 — Choosing a Tree Family

A system requires every single query to have an O(log n) worst-case bound, even under adversarial query sequences. Does a splay tree directly meet this requirement?

**Answer:** No. A splay tree only guarantees O(log n) amortized; a single operation can take O(n). Consider AVL or Red-Black trees if a per-operation O(log n) worst-case bound is required.

---

**Takeaways:** Splaying moves node x to the root by inspecting its parent p and grandparent g. If p is the root, use **zig** (one rotation). If x and p lie on the same side of g, use **zig-zig**: rotate **g first then p** in the same direction. If x and p lie on opposite sides, use **zig-zag**: rotate **p first then g** in opposite directions. Every rotation must update parent–child links and root while preserving the BST's inorder sequence. A single splay can take O(n), yet a sequence of operations has **O(log n) amortized cost per operation**.
