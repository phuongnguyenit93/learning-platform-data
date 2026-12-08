# Restoring Red–Black Invariants After Insertion

A **red–black tree** is a self-balancing binary search tree. Each node carries a **red** or **black** color; the color rules bound tree height, giving search, insertion, and deletion an **O(log n)** worst-case cost. When inserting a new key, we still place it by BST rules, then restore the color invariants via **recoloring** and **rotations**.

This lesson belongs to the **Balanced Search Trees** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The focus is understanding red–black invariants, why new nodes are colored red, identifying **parent – grandparent – uncle**, distinguishing the three repair cases and their symmetric counterparts, and implementing the algorithm using parent pointers instead of recursion. We also prove O(log n) height, analyze rotation counts, and test insertion sequences that commonly expose bugs.

## 1. Why Do We Need Red–Black Trees?

A plain BST stores keys according to the rule:

- Keys in the left subtree are less than the node's key.
- Keys in the right subtree are greater than the node's key.
- Both subtrees must also be BSTs.

If keys are inserted in ascending order into a plain BST, the tree can skew into a chain:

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

Then height **h = n**. Searching for a key at the end of the chain can require O(n) steps, much like searching a linked list.

A red–black tree adds color rules so that no root-to-leaf path can become disproportionately longer than any other. It does not stay as tightly balanced as an AVL tree, yet keeps height within **O(log n)** while needing only a small number of rotations on insertion.

## 2. Five Red–Black Invariants

A red–black tree is a BST that simultaneously satisfies five properties:

1. Every node is **red** or **black**.
2. **The root is always black.**
3. Every NIL leaf (dummy/missing-child leaf) is **black**.
4. If a node is red, **its children must be black**. In other words, there are no two consecutive red nodes on a path.
5. For every node, all paths from that node to descendant NIL leaves contain the **same number of black nodes**.

Property 5 is commonly called **black-height**. In this lesson, when counting along a path from a node to NIL, we consider the real black nodes below that node; NIL is also black and counted consistently on every path.

Example:

~~~text
                  8(B)
                /      \
              4(R)     12(R)
             /   \     /   \
           2(B) 6(B) 10(B) 14(B)

NIL nodes below these leaves are all black.
No edge connects two red nodes.
Every path from root to NIL has the same number of black nodes.
~~~

Here **B** stands for black and **R** for red. NIL nodes are not data keys; they represent empty child positions so color rules can be stated uniformly.

**Note:** besides the five color properties, the tree must still keep the **BST ordering invariant**. Recoloring and rotation must never break key ordering.

## 3. Why Insert the New Node Colored Red?

When inserting key k, we find its slot like in an ordinary BST and attach a new node at a NIL position. Both children of the new node are black NILs.

Why color it **red** by default?

- If the new node is colored **black**, paths from ancestors to NIL passing through the new site gain one extra black node.
- Other paths not passing through that site keep their old black-node count.
- This can immediately break the **black-height** invariant.

If the new node is colored **red**, black-node counts along paths stay unchanged. We can introduce only one potential violation: **a red new node with a red parent**, breaking property 4.

Hence the algorithm's strategy is:

> **Insert red to preserve black-height, then fix red–red conflicts via recoloring and rotation.**

The straightforward exception is an empty tree: the new node becomes the root. After fixup, the root is colored black to restore property 2.

## 4. Identifying Parent, Grandparent, and Uncle

Let **z** be the newly inserted node or the node currently being fixed:

- **p = z.parent**: parent of z.
- **g = p.parent**: grandparent of z.
- **u**: uncle of z, meaning the other child of g that is not p.

~~~text
                 g
                / \
               p   u
              /
             z

g = grandparent
p = parent
u = uncle
z = node under inspection
~~~

If p is the left child of g, then u is the right child of g; if p is the right child, u is the left child. When p is red, g must exist and must be black in a previously valid tree: the root is initially black, and there are no two consecutive red nodes.

Every repair examines the color of **u** and the relative position of **z** with respect to p and g. There are three main cases when p is a left child; the other side is their mirror image.

## 5. Three Fixup Cases: Big Picture

Assume **p is the left child of g**:

| Case | Uncle u color | Position of z | Action |
| --- | --- | --- | --- |
| **1. Red uncle** | Red | Any | Color p and u black, g red; move z up to g and continue |
| **2. Black uncle, inner node** | Black (NIL is also black) | z is right child of p | Left-rotate at p to turn into Case 3 |
| **3. Black uncle, outer node** | Black | z is left child of p | Recolor p/g then right-rotate at g |

If p is the right child of g, swap left ↔ right and left-rotate ↔ right-rotate.

**NIL counts as a black uncle.** Thus the algorithm needs no separate branch for a missing uncle.

## 6. Case 1: Red Parent and Red Uncle

When **p is red and u is red**, g must be black. We recolor:

- p → black.
- u → black.
- g → red.

~~~text
Before:
                  g(B)
                 /    \
               p(R)   u(R)
               /
             z(R)

After:
                  g(R)
                 /    \
               p(B)   u(B)
               /
             z(R)
~~~

Why does this work?

- Both branches through p and u gain one black node (p/u change from red to black).
- g changes from black to red, so every path from g down to NIL keeps the same total black-node count.
- BST relationships are unchanged because no child links are rotated.

However, g might have a red parent. So the red–red conflict can be **pushed up one level**. We set **z = g** and repeat the check with the new parent.

If g is the root, the loop ends once there is no red parent; the final step colors the root black.

## 7. Case 2: Black Uncle, Inner Node

Suppose p is the left child of g, u is black, and z is the **right child of p**:

~~~text
Before:
                  g(B)
                 /    \
               p(R)   u(B)
                  \
                  z(R)
~~~

This is a **left–right (LR)** configuration. We left-rotate at p:

~~~text
After left-rotating at p:
                  g(B)
                 /    \
               z(R)   u(B)
              /
            p(R)
~~~

Now z sits as the **left child** along the left chain from g, having converted into the outer-node configuration of Case 3.

**This rotation alone does not finish the fix.** Case 2 is a shape-normalizing step; immediately afterward, we must recolor and rotate at g according to Case 3.

## 8. Case 3: Black Uncle, Outer Node

Still assuming p is the left child of g and u is black. When z is the **left child of p**, the shape is **left–left (LL)**:

~~~text
Before:
                  g(B)
                 /    \
               p(R)   u(B)
               /
             z(R)
~~~

Perform:

1. Color p **black**.
2. Color g **red**.
3. **Right-rotate at g**.

~~~text
After:
                  p(B)
                 /    \
               z(R)   g(R)
                      /
                    ...
~~~

Node p becomes the root of the repaired tree region. Paths through p previously had a red node; after coloring p black, paths through g have g changed from black to red. The rotation preserves the key set and inorder sequence, and black-node counts along every path remain equal.

After Case 3, no red–red conflict remains in that region and the algorithm terminates; at the end, the root is forced black.

## 9. Three Symmetric Cases on the Right Side

If p is the **right child of g**, we use the mirror image:

| Side of p | Side of u | Position of z | Normalization | Completion |
| --- | --- | --- | --- | --- |
| p is right child | u is left child | z is left child of p (RL) | Right-rotate at p | Color p black, g red; left-rotate at g |
| p is right child | u is left child | z is right child of p (RR) | No normalization rotation | Color p black, g red; left-rotate at g |

With a red uncle, the recolor rule is identical:

~~~text
                 g(B)
                /    \
              u(R)   p(R)
                       \
                       z(R)

Recolor:
                 g(R)
                /    \
              u(B)   p(B)
                       \
                       z(R)
~~~

Move z = g and continue. **Do not alter the Case 1 color rule** just because p is on the right; only the rotation directions in Cases 2 and 3 reverse.

## 10. Four Shapes: LL, LR, RL, RR

These names describe the path from g down to z:

~~~text
LL (left, left)        LR (left, right)
       g                     g
      /                     /
     p                     p
    /                       \
   z                         z

RL (right, left)       RR (right, right)
   g                         g
    \                         \
     p                         p
    /                           \
   z                             z
~~~

When the uncle is black:

- **LL:** recolor p/g, right-rotate at g.
- **LR:** left-rotate at p, then recolor p/g per the new node positions and right-rotate at g.
- **RR:** recolor p/g, left-rotate at g.
- **RL:** right-rotate at p, then recolor and left-rotate at g.

This looks familiar from AVL, yet **red–black rules also check the uncle's color**. Never pick a rotation purely from LL/LR/RL/RR shape while ignoring the color of u.

## 11. Left and Right Rotations Preserve BST Order

### Left Rotation at x

Let y = x.right:

~~~text
Before:                    After:

       x                         y
      / \                       / \
     α   y                     x   γ
        / \                   / \
       β   γ                 α   β
~~~

Inorder sequence before and after is:

\[
\alpha,\ x,\ \beta,\ y,\ \gamma.
\]

Because every key in β is greater than x and less than y, making β the right subtree of x preserves the BST invariant.

### Right Rotation at y

This is the symmetric operation:

~~~text
Before:                    After:

         y                       x
        / \                     / \
       x   γ                   α   y
      / \                         / \
     α   β                       β   γ
~~~

Inorder remains:

\[
\alpha,\ x,\ \beta,\ y,\ \gamma.
\]

**Rotations alter parent–child links, not key order.** That is why rotations can be used to restore color properties while keeping the search structure valid.

## 12. Updating Pointers During Rotation

A correct rotation must completely update:

1. Child reference of node x.
2. Parent reference of subtree β if β is not NIL.
3. Parent of the promoted node.
4. Left/right child of the old parent or tree root.
5. Parent–child relationship between x and y after rotation.

Forgetting to update any of these links can drop a branch, leave stale parent pointers, or create cycles.

Example left rotation at x:

~~~text
y = x.right
x.right = y.left
if y.left != NIL:
    y.left.parent = x

y.parent = x.parent
if x.parent == NIL:
    root = y
else if x == x.parent.left:
    x.parent.left = y
else:
    x.parent.right = y

y.left = x
x.parent = y
~~~

NIL is a shared black sentinel. There is no need to update NIL's parent when moving β if β is NIL, provided current algorithms do not rely on NIL's parent in that situation. In a red–black deletion implementation, sentinel rules may need broader care.

## 13. Standard Fixup Pseudocode

The algorithm below uses the conventions:

- NIL is black.
- Each node has parent, left, right, key, and color.
- left_rotate(x) and right_rotate(x) update root and all pointers.

~~~text
insert_fixup(z):
    while z.parent.color == RED:
        if z.parent == z.parent.parent.left:
            u = z.parent.parent.right

            if u.color == RED:                 # Case 1
                z.parent.color = BLACK
                u.color = BLACK
                z.parent.parent.color = RED
                z = z.parent.parent
            else:
                if z == z.parent.right:        # Case 2
                    z = z.parent
                    left_rotate(z)

                z.parent.color = BLACK         # Case 3
                z.parent.parent.color = RED
                right_rotate(z.parent.parent)

        else:                                  # Mirror
            u = z.parent.parent.left

            if u.color == RED:                 # Case 1 mirror
                z.parent.color = BLACK
                u.color = BLACK
                z.parent.parent.color = RED
                z = z.parent.parent
            else:
                if z == z.parent.left:         # Case 2 mirror
                    z = z.parent
                    right_rotate(z)

                z.parent.color = BLACK         # Case 3 mirror
                z.parent.parent.color = RED
                left_rotate(z.parent.parent)

    root.color = BLACK
~~~

**Watch out:** in Case 2, variable z is reassigned to the old parent before rotating. After the rotation, z.parent and z.parent.parent references have changed; reusing old variables without understanding the updated state is a common bug.

## 14. Python Implementation: NIL Sentinel and Node

We use a single NIL sentinel for all empty child positions. It is always black and has left/right pointing back to itself so checking the uncle's color never needs a None branch.

~~~python
RED = "RED"
BLACK = "BLACK"


class RBNode:
    def __init__(self, key=None, color=BLACK):
        self.key = key
        self.color = color
        self.count = 1
        self.left = None
        self.right = None
        self.parent = None
~~~

~~~python
class RedBlackTree:
    def __init__(self):
        self.nil = RBNode(color=BLACK)
        self.nil.left = self.nil
        self.nil.right = self.nil
        self.nil.parent = self.nil
        self.root = self.nil
        self._size = 0

    def __len__(self):
        return self._size
~~~

**Do not mix None and NIL** in the same tree. If the algorithm reads a child/uncle's color while some branches are None, accessing the color attribute will crash. A sentinel ensures every missing child consistently has color BLACK.

## 15. Implementing the Two Rotations

Place these two methods inside class RedBlackTree:

~~~python
def _left_rotate(self, x):
    y = x.right
    if y is self.nil:
        raise ValueError("Cannot rotate left without a right child")

    x.right = y.left
    if y.left is not self.nil:
        y.left.parent = x

    y.parent = x.parent
    if x.parent is self.nil:
        self.root = y
    elif x is x.parent.left:
        x.parent.left = y
    else:
        x.parent.right = y

    y.left = x
    x.parent = y


def _right_rotate(self, y):
    x = y.left
    if x is self.nil:
        raise ValueError("Cannot rotate right without a left child")

    y.left = x.right
    if x.right is not self.nil:
        x.right.parent = y

    x.parent = y.parent
    if y.parent is self.nil:
        self.root = x
    elif y is y.parent.right:
        y.parent.right = x
    else:
        y.parent.left = x

    x.right = y
    y.parent = x
~~~

These are **method bodies**, indented inside class RedBlackTree. Each rotation updates only a constant number of links, taking **O(1)** time.

After rotation:

- The subtree root may change.
- If rotated at root, attribute self.root must update.
- All parent pointers of real nodes must point back to the right parent.
- NIL pointers serve as the shared sentinel and are not treated as data nodes.

## 16. Implementing Insertion and Fixup

Add the following methods to RedBlackTree:

~~~python
def insert(self, key):
    parent = self.nil
    current = self.root

    # Find position like a BST and handle duplicate keys.
    while current is not self.nil:
        parent = current
        if key < current.key:
            current = current.left
        elif current.key < key:
            current = current.right
        else:
            current.count += 1
            return current

    node = RBNode(key=key, color=RED)
    node.left = self.nil
    node.right = self.nil
    node.parent = parent

    if parent is self.nil:
        self.root = node
    elif key < parent.key:
        parent.left = node
    else:
        parent.right = node

    self._size += 1
    self._insert_fixup(node)
    return node


def _insert_fixup(self, z):
    while z.parent.color == RED:
        if z.parent is z.parent.parent.left:
            uncle = z.parent.parent.right

            if uncle.color == RED:
                # Case 1: parent and uncle are both red.
                z.parent.color = BLACK
                uncle.color = BLACK
                z.parent.parent.color = RED
                z = z.parent.parent
            else:
                if z is z.parent.right:
                    # Case 2: inner node LR -> normalize to LL.
                    z = z.parent
                    self._left_rotate(z)

                # Case 3: outer node LL.
                z.parent.color = BLACK
                z.parent.parent.color = RED
                self._right_rotate(z.parent.parent)

        else:
            uncle = z.parent.parent.left

            if uncle.color == RED:
                # Case 1 mirror.
                z.parent.color = BLACK
                uncle.color = BLACK
                z.parent.parent.color = RED
                z = z.parent.parent
            else:
                if z is z.parent.left:
                    # Case 2 mirror: RL -> RR.
                    z = z.parent
                    self._right_rotate(z)

                # Case 3 mirror RR.
                z.parent.color = BLACK
                z.parent.parent.color = RED
                self._left_rotate(z.parent.parent)

    self.root.color = BLACK
    self.root.parent = self.nil
~~~

When assembled into one complete class, these methods share self.nil, self.root, _left_rotate, and _right_rotate defined above. **Do not create a separate sentinel per node**: all empty child slots must share one black sentinel.

### Duplicate Key Policy in the Example

If an equivalent key is found, the code increments count and returns the existing node. No new red node is created, _size is not incremented, and fixup is not run because **the tree structure did not change**. Here _size counts distinct keys; total occurrences equal the sum of counts.

## 17. Complete Reference Implementation

The previous snippets introduced pieces separately to clarify each idea. Below is the combined version in a standalone class. It supports **insertion**, **count updates on duplicates**, **inorder traversal**, and **invariant validation**. Deletion is outside the scope of this lesson.

~~~python
RED = "RED"
BLACK = "BLACK"
UNBOUNDED = object()


class RBNode:
    def __init__(self, key=None, color=BLACK):
        self.key = key
        self.color = color
        self.count = 1
        self.left = None
        self.right = None
        self.parent = None


class RedBlackTree:
    def __init__(self):
        self.nil = RBNode(color=BLACK)
        self.nil.left = self.nil
        self.nil.right = self.nil
        self.nil.parent = self.nil
        self.root = self.nil
        self._size = 0

    def __len__(self):
        return self._size

    def _left_rotate(self, x):
        y = x.right
        if y is self.nil:
            raise ValueError("Cannot rotate left without a right child")

        x.right = y.left
        if y.left is not self.nil:
            y.left.parent = x

        y.parent = x.parent
        if x.parent is self.nil:
            self.root = y
        elif x is x.parent.left:
            x.parent.left = y
        else:
            x.parent.right = y

        y.left = x
        x.parent = y

    def _right_rotate(self, y):
        x = y.left
        if x is self.nil:
            raise ValueError("Cannot rotate right without a left child")

        y.left = x.right
        if x.right is not self.nil:
            x.right.parent = y

        x.parent = y.parent
        if y.parent is self.nil:
            self.root = x
        elif y is y.parent.right:
            y.parent.right = x
        else:
            y.parent.left = x

        x.right = y
        y.parent = x

    def _insert_fixup(self, z):
        while z.parent.color == RED:
            if z.parent is z.parent.parent.left:
                uncle = z.parent.parent.right

                if uncle.color == RED:
                    z.parent.color = BLACK
                    uncle.color = BLACK
                    z.parent.parent.color = RED
                    z = z.parent.parent
                else:
                    if z is z.parent.right:
                        z = z.parent
                        self._left_rotate(z)

                    z.parent.color = BLACK
                    z.parent.parent.color = RED
                    self._right_rotate(z.parent.parent)
            else:
                uncle = z.parent.parent.left

                if uncle.color == RED:
                    z.parent.color = BLACK
                    uncle.color = BLACK
                    z.parent.parent.color = RED
                    z = z.parent.parent
                else:
                    if z is z.parent.left:
                        z = z.parent
                        self._right_rotate(z)

                    z.parent.color = BLACK
                    z.parent.parent.color = RED
                    self._left_rotate(z.parent.parent)

        self.root.color = BLACK
        self.root.parent = self.nil

    def insert(self, key):
        parent = self.nil
        current = self.root

        while current is not self.nil:
            parent = current
            if key < current.key:
                current = current.left
            elif current.key < key:
                current = current.right
            else:
                current.count += 1
                return current

        node = RBNode(key=key, color=RED)
        node.left = self.nil
        node.right = self.nil
        node.parent = parent

        if parent is self.nil:
            self.root = node
        elif key < parent.key:
            parent.left = node
        else:
            parent.right = node

        self._size += 1
        self._insert_fixup(node)
        return node

    def iter_inorder(self):
        stack = []
        current = self.root

        while current is not self.nil or stack:
            while current is not self.nil:
                stack.append(current)
                current = current.left

            current = stack.pop()
            for _ in range(current.count):
                yield current.key
            current = current.right

    def validate(self):
        if self.nil.color != BLACK:
            raise AssertionError("NIL must be black")
        if self.nil.left is not self.nil or self.nil.right is not self.nil:
            raise AssertionError("NIL must point to itself on both sides")
        if self.root is self.nil:
            if self._size != 0:
                raise AssertionError("Size wrong for empty tree")
            return True
        if self.root.parent is not self.nil:
            raise AssertionError("Root must have NIL as parent")
        if self.root.color != BLACK:
            raise AssertionError("Root must be black")

        seen = set()
        black_height = {id(self.nil): 1}
        stack = [(self.root, UNBOUNDED, UNBOUNDED, False)]

        while stack:
            node, lower, upper, expanded = stack.pop()
            if node is self.nil:
                continue

            if not expanded:
                node_id = id(node)
                if node_id in seen:
                    raise AssertionError("Cycle or shared node detected")
                seen.add(node_id)

                if node.color not in (RED, BLACK):
                    raise AssertionError("Invalid node color")
                if lower is not UNBOUNDED and not lower < node.key:
                    raise AssertionError("BST lower bound violated")
                if upper is not UNBOUNDED and not node.key < upper:
                    raise AssertionError("BST upper bound violated")
                if node.count <= 0:
                    raise AssertionError("Count must be positive")

                if node.left is not self.nil and node.left.parent is not node:
                    raise AssertionError("Left child's parent is wrong")
                if node.right is not self.nil and node.right.parent is not node:
                    raise AssertionError("Right child's parent is wrong")

                if node.color == RED:
                    if (node.left.color == RED
                            or node.right.color == RED):
                        raise AssertionError("Two consecutive red nodes")

                stack.append((node, lower, upper, True))
                stack.append((node.right, node.key, upper, False))
                stack.append((node.left, lower, node.key, False))
            else:
                left_bh = black_height[id(node.left)]
                right_bh = black_height[id(node.right)]
                if left_bh != right_bh:
                    raise AssertionError("Black-heights of branches differ")
                black_height[id(node)] = (
                    left_bh + (1 if node.color == BLACK else 0)
                )

        if len(seen) != self._size:
            raise AssertionError("Size does not match distinct node count")
        return True


tree = RedBlackTree()
for key in [10, 5, 1, 7, 40, 50, 30, 20]:
    tree.insert(key)
    assert tree.validate()

assert list(tree.iter_inorder()) == [1, 5, 7, 10, 20, 30, 40, 50]

tree.insert(7)
assert list(tree.iter_inorder()) == [1, 5, 7, 7, 10, 20, 30, 40, 50]
assert len(tree) == 8  # Distinct key count.
assert tree.validate()
~~~

The validator uses an explicit stack so it does not rely on recursion depth. It simultaneously checks BST ordering, root color, NIL color, no red–red pairs, black-height, parent pointers, and absence of shared nodes. This validator is useful for trees built by the class; if the input were an arbitrary graph, collecting the root and disconnected components would also need to be specified.

## 18. Tracing Each Insertion Sequence

Short sequences make the three cases easy to distinguish.

### LL: Insert 10, 5, 1

~~~text
After 10:
    10(B)

After 5:
      10(B)
      /
    5(R)

After 1, before fixup:
      10(B)
      /
    5(R)
    /
  1(R)

Black NIL uncle, LL configuration.
Recolor 5 black, 10 red; right-rotate at 10:

       5(B)
      /    \
    1(R)  10(R)
~~~

### LR: Insert 10, 5, 7

~~~text
Before fixup:
      10(B)
      /
    5(R)
      \
      7(R)

Black NIL uncle, LR configuration.
Left-rotate at 5:
      10(B)
      /
    7(R)
    /
  5(R)

Recolor 7 black, 10 red; right-rotate at 10:
       7(B)
      /    \
    5(R)  10(R)
~~~

### Red Uncle: Insert 10, 5, 15, 1

~~~text
Before fixup:
        10(B)
       /     \
     5(R)   15(R)
     /
   1(R)

Parent and uncle both red:
        10(R)
       /     \
     5(B)   15(B)
     /
   1(R)

Move z up to 10. Finally root is colored black:
        10(B)
       /     \
     5(B)   15(B)
     /
   1(R)
~~~

The last case requires no rotation. This shows that **not every insertion involves a rotation**; it may only recolor and propagate the conflict upward.

## 19. Proving Invariant Restoration and the Height Bound

### Why Does the Algorithm Terminate?

In the fixup loop:

- Case 1 recolors and moves z up to the grandparent, meaning z advances at least two levels upward.
- Case 2 performs one normalizing rotation and immediately falls through to Case 3.
- Case 3 recolors and rotates once, after which the loop ends.

Because z can move upward only a finite number of levels, the loop terminates. **A single insertion needs at most two rotations**; there may be multiple recolorings if Case 1 repeats across levels.

### Why Is Black-Height Preserved?

- The new red node does not increase the black-node count on any path to NIL.
- Case 1 switches p/u from red to black and g from black to red, so every path through that region keeps the same black-node count.
- Case 2 only rotates to convert inner to outer shape; it does not change inorder order and leads straight into Case 3.
- Case 3 recolors p/g and rotates; paths through the rotated region still have the same black-node count as before insertion.

After fixing all red–red violations, color the root black. If the root was temporarily red because Case 1 pushed the conflict to the root, coloring the root black increases the black-height of every path from the root by one equally, so property 5 still holds.

### Why Is Height O(log n)?

Let **b** be the number of real black nodes on every path from the root to a NIL; the black-height property ensures b is uniform. Because there are no two consecutive red nodes, a longest path has at most one red node between any two black nodes, so height h (counting real nodes on a path) satisfies:

\[
h \le 2b.
\]

A red–black tree with black-height b must have at least \(2^b-1\) real nodes. This can be seen by induction: each child branch must hold enough remaining black levels, and both branches exist. Thus:

\[
n \ge 2^b-1
\quad\Rightarrow\quad
b \le \log_2(n+1).
\]

Combining:

\[
h \le 2\log_2(n+1)=O(\log n).
\]

This is why the height of a red–black BST cannot grow linearly with n like a skewed plain BST.

## 20. Complexity, Testing, and Common Mistakes

Let n be the number of distinct keys (real nodes). Since h = O(log n):

| Operation | Time | Auxiliary space |
| --- | --- | --- |
| Find insertion slot by BST | O(h) = O(log n) | O(1) in iterative implementation |
| Insert node and wire links | O(1) after finding slot | O(1) beyond new node |
| Single rotation | O(1) | O(1) |
| Fixup | O(log n) worst-case | O(1) |
| Full insert | **O(log n)** worst-case | O(1) beyond new node |
| Inorder traversal | O(n) for distinct keys; add duplicate counts if emitted | O(h) stack |

**Rotations per insertion:** at most two. The O(log n) time comes mainly from the search path and recoloring loops that may walk up the tree height.

### Recommended Test Cases

1. **Empty tree:** insert one key; new node must become black root.
2. **Insert left of root:** verify parent and order.
3. **LL:** [10, 5, 1].
4. **LR:** [10, 5, 7].
5. **RR:** [10, 15, 20].
6. **RL:** [10, 15, 12].
7. **Red uncle:** [10, 5, 15, 1].
8. **Multi-level recolor propagation:** insert alternating keys and call validate after every insertion.
9. **Duplicate keys:** count increases while node count and colors stay unchanged.
10. **Ascending/descending order:** tree maintains O(log n) height without degenerating into a chain.

### Common Mistakes

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Inserting new node as black | Can break black-height | Insert red node with black NIL children |
| Forgetting to color root black | Violates root property | Always end fixup with root BLACK |
| Treating NIL as red or mixing None inconsistently | Uncle check fails or crashes on access | Keep NIL sentinel always black |
| Handling LL/RR only and forgetting LR/RL | Inner configuration not normalized | Case 2 rotates at parent before Case 3 |
| Forgetting the red-uncle case | Recoloring needs to propagate up, yet code rotates wrongly | Check uncle color first |
| Flipping rotation direction in mirror branch | Breaks BST order | Write both mirror branches carefully |
| Not updating z after Case 2 | Recolor/rotation uses wrong parent links | Reassign z = z.parent before rotating |
| Forgetting to reattach subtree beta | Loses a branch | Update both child and parent of beta |
| Rotating at root without updating root | Tree root points to wrong node | Rotation must handle NIL parent |
| Forgetting to update parent | Tree looks right top-down but back-links are broken | Check links in both directions |
| Creating separate NIL sentinels per node | Sentinel identity and color checks break | Share one NIL across the entire tree |
| Assuming every insertion rotates | Misunderstands recolor case | Case 1 can recolor only |
| Assuming red–black trees are perfectly balanced | Picks wrong structure for requirements | Only guarantees O(log n) height |
| Using keys without a stable ordering | Places nodes in wrong branches | Use a consistent comparator |

### Self-Check Questions

1. State the five red–black invariants and the BST invariant that must also hold.
2. Why is a newly inserted node colored red instead of black?
3. In Case 1, why must we set z = g and continue the loop?
4. Why is Case 2 only a normalization step to transition into Case 3?
5. With p as left child of g, z as left child of p, and a black uncle, how do you recolor and which way do you rotate?
6. If p is the right child of g, where must the inner RL case rotate first?
7. Why is NIL considered black?
8. Which links must a left rotation update so subtree beta is not lost?
9. Why does rotation preserve the inorder sequence?
10. Show how having no two consecutive red nodes bounds the number of nodes on a path.
11. Why does equal black-height force the minimum number of nodes to grow exponentially?
12. Why does insert have O(log n) worst-case time yet require at most two rotations?
13. When a duplicate key only increments count, why does fixup not need to run?
14. If an insertion temporarily leaves the root red after recoloring, which step restores the root property?

**Takeaway:** insertion into a red–black tree starts like a BST, but the new node is colored **red** so black-height does not change. If the parent is black, stop immediately; if the parent is red, inspect the **uncle**: red uncle means recolor and push the conflict up; black uncle with an inner node means rotate at the parent to normalize; black uncle with an outer node means recolor and rotate at the grandparent. The right side is the mirror image of the left side. Rotations preserve BST order, recoloring preserves black-height, and the root always ends up black. Because of the five invariants, height is bounded by **O(log n)**, giving insertion **O(log n)** worst-case time and at most **two rotations**.
