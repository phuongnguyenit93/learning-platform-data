# Red-Black Trees: Node Colors, NIL Leaves, and Black-Height

A binary search tree (BST) can grow very tall if keys are inserted in an unfavorable order. A **Red-Black Tree** solves this problem by assigning each node a color—**red** or **black**—while maintaining invariants on colors and on the number of black nodes along paths to empty leaves. These rules bound tree height logarithmically, giving search, insertion, and deletion an **O(log n)** worst-case bound.

The two most important concepts are the **NIL leaf** and **black-height**. NIL is a sentinel leaf representing an absent child link; every NIL is considered black. Black-height counts the number of black nodes on a path from a node to a NIL. Every path from the same node to the NILs beneath it must contain the same number of black nodes. Combined with the rule forbidding two consecutive red nodes, this prevents the tree from skewing too deep.

This lesson belongs to the **Balanced Search Trees** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations through **arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs**, focusing on invariants, operations, and time/space complexity to choose the right structure. This lesson focuses on explaining **node colors, NIL leaves, and black-height**, how they work together to guarantee height, and the role of recoloring and rotation during updates.

## 1. Learning Objectives

After this lesson, you can:

1. Describe a red-black tree as a BST with an added color attribute on each node.
2. State the five red-black properties and distinguish real data nodes from NIL leaves.
3. Explain why every null child link is treated as leading to a black NIL.
4. Define **black-height** and accurately count black nodes along a path.
5. Explain why two consecutive red nodes cannot appear on a path.
6. Use the black-height invariant to understand the height bound \(h \le 2\log_2(n+1)\).
7. Conceptually describe how insertion and deletion repair violations via recoloring and rotation.
8. Verify color properties, black-height, and BST ordering on an illustrative tree.
9. Analyze the time and space complexity of search, insertion, and deletion in red-black trees.
10. Distinguish red-black trees from plain BSTs, AVL trees, and representing NIL with None.

## 2. From Plain BST to Red-Black Tree

### 2.1. Plain BST Keeps Only the Ordering Invariant

A BST with distinct keys maintains:

- Every key in the left subtree is smaller than the node's key.
- Every key in the right subtree is larger than the node's key.
- Both subtrees are also BSTs.

~~~text
                 20
               /    \
             10      30
            /  \    /  \
           5   15  25   35
~~~

The ordering invariant lets search follow a single branch. However, it does not limit height. Inserting 5, 10, 15, 20, 25, 30, 35 sequentially into a non-self-balancing BST can turn the tree into a right-leaning chain.

### 2.2. Adding Color to Constrain Shape

A red-black tree remains a BST by key order, but each real node also carries the attribute:

~~~text
color ∈ {RED, BLACK}
~~~

Color does not alter key order. It adds rules that prevent different branches from diverging too far in length.

Example of a valid red-black tree:

~~~text
                 10(B)
                /     \
              5(R)    15(R)
             /  \     /  \
          NIL  NIL  NIL  NIL
           (B)  (B)  (B)  (B)
~~~

- Root 10 is black.
- Nodes 5 and 15 are red.
- Every null child link terminates at a black NIL.
- On every path from the root to a NIL, we encounter exactly two black nodes: root 10 and the ending NIL.

This is a valid red-black tree. Red nodes 5 and 15 do not violate the rules because their parent is black and their NIL children are black.

### 2.3. Color Is Not Business Data

Red/black color is **balancing metadata**, not a key value, priority level, or business status. Never use color to decide search order. Key comparisons still obey the BST invariant; color only participates in post-insertion/post-deletion repair rules.

## 3. Five Properties of a Red-Black Tree

A red-black tree must simultaneously satisfy the following properties:

1. **Every real node is either red or black.**
2. **The root is black.**
3. **Every NIL leaf is black.**
4. **If a real node is red, then its children must be black.** In other words, no two consecutive red nodes appear on a path from root to leaf.
5. **From any node, every path down to descendant NIL leaves contains the same number of black nodes.** This is the black-height property.

Beyond the five color rules, the tree must still preserve the **BST ordering invariant**. A tree satisfying the color rules with keys in the wrong branches is not a valid red-black BST.

### 3.1. Black Root Rule

The root is specified to be black. During fixup after insertion or deletion, the root may temporarily be colored red; the concluding step normally colors the root back to black. This rule simplifies height reasoning and ensures paths start with the same color contribution.

### 3.2. No Two Consecutive Red Nodes

A red node cannot have a red child. Therefore, along any downward path in the tree, between any two red nodes there must be at least one black node.

This rule does not forbid a red node from bordering a black NIL; NIL is regarded as a black node. It only forbids **red parent – red child**.

### 3.3. Black-Node Counts Along Paths Must Match

~~~text
                 10(B)
                /     \
              5(B)    15(B)
             /  \     /   \
           2(R) 7(R) 12(R) 18(R)
           / \   / \  / \   / \
         NIL NIL ... all NILs are black
~~~

Every path from the root to a NIL passes through black 10, a black node at the next level, a red node, and a black NIL. Thus every path has the same number of black nodes. Red nodes may appear at different places, yet the total number of black nodes on every path remains equal.

## 4. NIL Leaves: Why Is an Empty Child Still a Node?

### 4.1. Real Nodes and NIL Leaves

In a standard binary tree, a node can lack a left child, a right child, or both. In the red-black model, every missing link is treated as pointing to a **dummy NIL node**:

~~~text
          10(B)
         /     \
       5(R)    NIL(B)
      /   \
   NIL(B) NIL(B)
~~~

NIL holds no business key and does not count toward the n data nodes. It exists to represent **the endpoint of a path** and participate in black-height counting.

A real node with no real children has two NIL children. If it only has a real left child, its right child is NIL; if it only has a real right child, its left child is NIL.

### 4.2. How Many NILs Are There?

In a binary tree with n real nodes, the number of empty child slots is n+1:

- Each real node has two child slots, totaling 2n slots.
- A tree with n real nodes and no cycles has n−1 edges connecting real nodes.
- The number of empty child links is \(2n-(n-1)=n+1\).

Therefore, the red-black tree model logically has **n+1 NIL leaves**, even if a program shares a single sentinel NIL object to represent all empty positions.

### 4.3. NIL Is Always Black

Every NIL is black by convention. This helps ensure:

- A red node cannot have a red child when its child is NIL.
- Every path ends with the same black-color contribution.
- The deletion algorithm can handle cases where the replacement node is NIL.
- True-leaf cases and one-child cases are represented uniformly.

**Do not skip NIL when counting black-height.** A path to an empty link still ends at a black leaf in the red-black model.

### 4.4. Shared Sentinel vs. Representing with None

There are two common implementation styles:

- **Dedicated NIL sentinel:** create a special black object; all empty links point to this sentinel. Some implementations include a parent field on the sentinel so deletion can trace back the parent of the replacement site.
- **Using None:** treat every None pointer as a black NIL. When the parent of an empty site is needed, the algorithm can pass a separate parent variable or retain context.

This is a representation difference. In terms of invariants, None in sample code is still interpreted as **a black NIL**, not "excluded from the tree."

## 5. Black-Height

### 5.1. Definition Used in This Lesson

Several black-height counting conventions exist across textbooks and libraries. To stay consistent with the examples and validation code below, this lesson defines:

> **bh(x)** is the number of black nodes on any path from node x (including x itself if x is black) down to a NIL leaf (including the ending NIL).

Under this convention:

- **bh(NIL) = 1**, because NIL is black and the path ends at itself.
- If x is red, bh(x) equals the black-height of one of its children.
- If x is black, bh(x) equals the black-height of one of its children plus 1.
- Both children of the same node must yield the same black-height.

Some references define black-height excluding node x itself or setting bh(NIL)=0. Numerical values may differ by one depending on convention, yet the invariant "two paths from the same node have equal black-node counts" does not change.

### 5.2. Computing Black-Height of the Example Tree

~~~text
                 10(B)
                /     \
              5(R)    15(R)
             /  \     /  \
          NIL  NIL  NIL  NIL
           (B)  (B)  (B)  (B)
~~~

Computing from the leaves:

- Each NIL has bh = 1.
- Red node 5 has bh(5) = 1, since 5 itself adds no black and its NIL child has bh=1.
- Red node 15 also has bh(15) = 1.
- Black root 10 has bh(10) = 2.

Every path from 10 to NIL contains two black nodes: 10 and the ending NIL.

### 5.3. Counting Paths in a Table

| Path | Real nodes on path | Ending NIL | Black node count |
| --- | --- | --- | ---: |
| 10 → 5 → NIL | 10(B), 5(R) | NIL(B) | 2 |
| 10 → 15 → NIL | 10(B), 15(R) | NIL(B) | 2 |

Real node counts along paths may differ in other trees, but black node counts must be equal. This is why the name **black-height** is used instead of "equal depth."

### 5.4. Recursive Invariant

For a node x and its left/right children:

\[
bh(x)=bh(left)+[x\text{ is black}]
\]

and:

\[
bh(left)=bh(right).
\]

The bracketed notation evaluates to 1 if true, 0 if false. This formula matches the **inclusive of x and NIL** convention of this lesson. If using the convention excluding x, the formula is written slightly differently.

## 6. Why Does Black-Height Keep the Tree from Growing Too Tall?

Black-height ensures black-node counts match across paths; the no-adjacent-reds rule ensures red nodes cannot multiply arbitrarily between black nodes. Together, these two constrain path lengths.

### 6.1. At Least Half the Nodes on a Path Are Black

On a path from a black root to a NIL:

- There are no two consecutive red nodes.
- The root is black.
- The ending NIL is black.

Because a black node must sit between any two red nodes, the number of red nodes on a path does not exceed the number of real black nodes. Therefore, the number of real nodes on a path cannot exceed twice the number of real black nodes on that path.

### 6.2. Large Black-Height Requires Many Nodes

A subtree with black-height b must contain at least:

\[
N(b)\ge 2^{b-1}-1
\]

real nodes under this lesson's counting convention. We can prove this by induction:

- **Base case:** a subtree that is only NIL has b=1 and 0 real nodes, matching \(2^{0}-1\).
- **If root x is black:** both subtrees of x have black-height b−1. By the induction hypothesis, each subtree has at least \(2^{b-2}-1\) real nodes. Adding x gives at least \(1+2(2^{b-2}-1)=2^{b-1}-1\).
- **If root x is red:** both children of x must be black. Because x does not contribute to black-height, each subtree has black-height b; by the induction hypothesis, each side has at least \(2^{b-1}-1\) nodes. Adding x gives at least \(1+2(2^{b-1}-1)=2^b-1\), which is greater than or equal to \(2^{b-1}-1\).

Thus, achieving a large black-height forces the node count to grow exponentially.

Hence, with n real nodes:

\[
bh(root)\le \log_2(n+1)+1.
\]

### 6.3. Red-Black Height Bound

Let b be the black-height of the root under this lesson's convention. Each path from the root to a NIL has b black nodes, one of which is the ending NIL; because the root is black, the number of real black nodes is b−1. Because no two red nodes are adjacent and the path begins with a black root, the number of real red nodes cannot exceed the number of real black nodes. Therefore the number of real nodes on a path is at most \(2(b-1)\). Combining with the node-count bound from black-height:

\[
h \le 2\log_2(n+1)
\]

where h is the height measured in edges from the root to the deepest real node; this is a sufficient upper bound, not necessarily tight to equality.

Therefore:

- Search: O(log n) worst-case.
- Insertion: O(log n) worst-case.
- Deletion: O(log n) worst-case.

Unlike a plain BST, this guarantee **does not depend on ascending or descending insertion order**.

## 7. Colors and Shapes: What Is Allowed and What Is Forbidden

### 7.1. A Red Node May Have Two NIL Children

~~~text
        10(B)
       /     \
     5(R)    15(R)
    /  \     /  \
  NIL NIL  NIL NIL
   B   B    B   B
~~~

Valid: the red nodes' parent is black, their NIL children are black, and black-heights on both sides are equal.

### 7.2. A Red Node Cannot Have a Red Child

~~~text
        10(B)
       /
     5(R)
    /
  2(R)    <- violation: red linked to red
~~~

This tree violates property 4. An appropriate rotation or recoloring during fixup must repair the violation before the tree can be considered a valid red-black tree.

### 7.3. Two Branches Cannot Differ in Black-Height

~~~text
        10(B)
       /     \
     5(B)    NIL(B)
    /  \
 NIL  NIL
  B    B
~~~

The left path from 10 to NIL passes through 10, 5, and NIL — three black nodes. The right path from 10 to NIL passes only through 10 and NIL — two black nodes. Thus the tree violates the black-height property, even with no adjacent red nodes.

### 7.4. Two Branches Are Not Required to Have Equal Node Counts

A red-black tree is **not a perfect tree** and does not require all real leaves to share the same depth. One path can have more red nodes than another, as long as there are no two consecutive red nodes and the number of black nodes on all paths from the same node to NILs is equal.

You should not check "two subtrees must have equal height." The true condition is **equal black-height**, a weaker constraint that still suffices to bound height.

## 8. Inserting Into a Red-Black Tree: Why Is the New Node Normally Red?

### 8.1. Insert Like a BST First

First, locate the insertion position by the BST invariant. The new node is normally colored **red**, with two black NIL children.

Reason for choosing red: adding a red node does not increase the black-node count on paths from ancestors to NILs, so it **does not break black-height** along paths. Adding a black node would add an extra black node to paths through the new site compared to other paths and could immediately break property 5.

A red new node can introduce a different violation: if its parent is also red, two consecutive red nodes appear. The insertion algorithm must fix this case.

### 8.2. Black Parent Case

~~~text
        10(B)
       /     \
     5(B)    15(B)
    /
  2(R)
~~~

- New node is red.
- Parent is black, so no red–red pair exists.
- Black-node counts along paths are unchanged.
- Root remains black.

In this case no recoloring or rotation is needed.

### 8.3. Red Parent, Red Uncle

If both parent P and uncle U are red, grandparent G must be black by the no-adjacent-reds property before insertion:

~~~text
             G(B)
            /    \
          P(R)   U(R)
          /
        X(R)
~~~

Basic fix:

1. Color P black.
2. Color U black.
3. Color G red.
4. Continue checking from G upward toward the root because G may now violate against its parent.
5. Finally ensure the root is black.

This is **recoloring**; no rotation is needed when parent and uncle are both red.

### 8.4. Red Parent, Black Uncle: Use Rotation

If the uncle is black (NIL is also black), we may need rotations to bring the new node and parent into a straight-line configuration, then recolor.

There are four symmetric shapes:

- **LL:** X is left child of P, P is left child of G.
- **RR:** X is right child of P, P is right child of G.
- **LR:** X is right child of P, P is left child of G.
- **RL:** X is left child of P, P is right child of G.

Example LL case:

~~~text
Before:                  After right rotation at G:

       G(B)                      P(B)
      /                         /   \
    P(R)          ->           X(R)  G(R)
   /
 X(R)
~~~

In standard implementations, recoloring and right rotation work together: P becomes black, G becomes red. For RR, mirror with a left rotation. For LR/RL, rotate at P first to turn it into LL/RR, then rotate at G and recolor.

**Rotation alone is not enough**: it preserves BST order, but the algorithm must also recolor to restore color properties and black-height.

### 8.5. Insertion Fixup Summary

| Relationship | High-level fix |
| --- | --- |
| New node is root | Color root black |
| Black parent | No fix needed |
| Red parent, red uncle | Color parent/uncle black, grandparent red; continue upward |
| Red parent, black uncle, triangle shape | Rotate at parent to form straight line |
| Red parent, black uncle, straight-line shape | Recolor parent/grandparent then rotate at grandparent |

Left/right cases are symmetric. This table is a conceptual map; an exact implementation must handle sentinels, parent, grandparent, uncle, and link updates carefully.

## 9. Deleting From a Red-Black Tree: Why Is NIL So Important?

### 9.1. Deleting a Red Node

If the removed node is red and replaced by NIL or a suitable child per the algorithm, removing a red node does not drop a black node from any path. In the simple red-leaf case, it can be removed directly without breaking black-height.

### 9.2. Deleting a Black Node with One Red Child

A common case: a deleted black node is replaced by its red child. Color the replacement child black to compensate for the lost black contribution on the path.

### 9.3. Deleting a Black Node Can Create a Black-Height Deficit

If a black node is removed and the replacement node is also black (or NIL), one branch can temporarily lack one unit of black-height compared to its sibling branch. Deletion algorithms often model this state using the concept of **double black** (missing one unit of black), not necessarily a third color stored inside the node.

Fixup cases inspect:

- Sibling's color.
- Colors of the sibling's two children.
- Parent's color.
- Whether the replacement lies on the left or right.

The algorithm uses recoloring and rotation to move the black-height deficit up to the parent, cancel it out, or redistribute colors across branches.

### 9.4. NIL Can Be the Replacement Node

When deleting a real leaf node, its slot becomes NIL. The algorithm still needs to know **which side NIL is on and who the parent of that slot is** in order to inspect the sibling. That is why some implementations give the NIL sentinel a parent field, or pass the parent separately when using None.

Do not treat NIL as merely "nothing" in the deletion algorithm; it is part of the black-height model and the fixup process.

## 10. Rotation Preserves BST Order, Recoloring Preserves Color Rules

A rotation alters tree shape while preserving the inorder sequence.

~~~text
Left-rotate at x:

       x                         y
      / \                       / \
     A   y        ->           x   C
        / \                   / \
       B   C                 A   B
~~~

Before and after rotation, the inorder sequence remains:

~~~text
A, x, B, y, C
~~~

Thus rotation preserves the BST ordering invariant. However, an arbitrary rotation can change the number of black nodes along paths. A red-black tree must coordinate **rotation + recoloring** per case to preserve black-height and red-black rules.

A helpful summary:

- **BST order** is preserved by how subtrees are reattached in a rotation.
- **Color constraints** are restored by recoloring rules in fixup.
- **Black-height** is the condition to verify on every path to NIL, not just at the rotated node.

## 11. Validating Red-Black Properties in Python

The code below uses None to represent NIL. Each None is treated as a **black NIL**. The validator simultaneously verifies BST ordering, valid colors, black root, no two adjacent red nodes, and equal black-height.

### 11.1. Node Structure

~~~python
from dataclasses import dataclass


RED = "R"
BLACK = "B"


@dataclass(eq=False, slots=True)
class RBNode:
    key: int
    color: str
    left: "RBNode | None" = None
    right: "RBNode | None" = None
~~~

### 11.2. Validator

~~~python
def assert_valid_red_black_bst(root):
    """
    Validate a red-black BST with distinct keys.
    None is treated as a black NIL.
    Returns black-height by convention:
    counts current node if black and counts the ending NIL.
    """
    if root is None:
        return 1  # Empty path ends at black NIL.

    if root.color != BLACK:
        raise ValueError("Root must be black")

    def check(node, lower, upper):
        if node is None:
            return 1  # NIL is always black.

        if node.color not in (RED, BLACK):
            raise ValueError("Node color must be R or B")

        if lower is not None and not lower < node.key:
            raise ValueError("BST lower bound violated")

        if upper is not None and not node.key < upper:
            raise ValueError("BST upper bound violated")

        left_bh = check(node.left, lower, node.key)
        right_bh = check(node.right, node.key, upper)

        if left_bh != right_bh:
            raise ValueError("Black-heights of branches do not match")

        if node.color == RED:
            if node.left is not None and node.left.color == RED:
                raise ValueError("Red node has a red left child")
            if node.right is not None and node.right.color == RED:
                raise ValueError("Red node has a red right child")

        return left_bh + (1 if node.color == BLACK else 0)

    return check(root, None, None)
~~~

The function returns the root's black-height under the stated convention. For an empty tree, the result is 1 because the path ends right at the black NIL. In a production API, you may separate validation results into a richer data structure or use a dedicated exception type.

### 11.3. Checking a Valid Tree

~~~python
valid = RBNode(
    10,
    BLACK,
    left=RBNode(5, RED),
    right=RBNode(15, RED),
)

assert assert_valid_red_black_bst(valid) == 2
~~~

Both paths from root to NIL contain two black nodes: 10 and NIL.

### 11.4. Checking a Tree Violating Black-Height

~~~python
invalid_black_height = RBNode(
    10,
    BLACK,
    left=RBNode(5, BLACK),
    right=None,
)

try:
    assert_valid_red_black_bst(invalid_black_height)
except ValueError:
    pass
else:
    raise AssertionError("Should detect unequal black-height")
~~~

The left branch passes through 10, 5, and NIL (three black nodes); the right branch passes through 10 and NIL (two black nodes). The validator must raise an error.

### 11.5. Checking Two Adjacent Red Nodes

~~~python
invalid_red_chain = RBNode(
    10,
    BLACK,
    left=RBNode(
        5,
        RED,
        left=RBNode(2, RED),
    ),
)

try:
    assert_valid_red_black_bst(invalid_red_chain)
except ValueError:
    pass
else:
    raise AssertionError("Should detect two adjacent red nodes")
~~~

In this example, black-height may also be unbalanced; the validator might report a black-height error before reaching the red–red check. The key point is that the tree fails the full set of invariants.

**Limitation:** the validator uses recursion, so call stack is O(h). For a valid red-black tree, h=O(log n); however, if validating arbitrary inputs that might be deeply skewed or corrupted, use an iterative validator or bound input size to avoid recursion overflow. The function also assumes integer keys without duplicates; comparators for other key types must be defined explicitly.

## 12. Costs of a Red-Black Tree

Because height h is bounded by O(log n), operations following a path from root to node have logarithmic worst-case bounds.

| Operation | Worst-case complexity | Explanation |
| --- | --- | --- |
| Search | O(log n) | Follows one BST path |
| Insert | O(log n) | Finds position and runs fixup |
| Delete | O(log n) | Finds node, replaces, and runs fixup |
| Minimum/Maximum | O(log n) | Follows left/right to extreme |
| Predecessor/Successor | O(log n) | Finds adjacent key in order |
| Inorder traversal | O(n) | Must visit all n nodes |
| Single rotation | O(1) | Changes a few links |
| Tree storage memory | O(n) | Each real node has color metadata and links |
| Path/auxiliary stack | O(log n) | Tree height is bounded |

Insertion/deletion algorithms may traverse O(log n) levels to fix colors; each rotation costs O(1). The overall bound remains O(log n).

### 12.1. Comparison with Plain BST

| Property | Plain BST | Red-Black Tree |
| --- | --- | --- |
| BST ordering invariant | Yes | Yes |
| Each node has a color | No | Yes |
| Black NIL in model | Not required | Yes |
| Equal black-height | No | Yes |
| Worst-case height | O(n) | O(log n) |
| Worst-case search/insert/delete | O(n) | O(log n) |
| Updates need rotation/recolor | No | Yes |
| Implementation complexity | Lower | Higher |

A plain BST is easy to learn and implement, but performance depends on insertion order. A red-black tree adds rules and maintenance overhead to provide predictable height bounds.

### 12.2. Comparison with AVL Tree

Both AVL and Red-Black are self-balancing BSTs guaranteeing O(log n) worst-case for search/insert/delete.

- **AVL** maintains tighter height balance; search paths are typically shorter, which can suit read-heavy workloads.
- **Red-Black** permits more flexible height differences while remaining logarithmically bounded; updates typically use few rotations plus color rules.
- The choice depends on workload, libraries, maintenance complexity, and measured performance.

Never conclude one structure is always faster than the other purely from its name. You must consider read/write ratio, cache locality, allocation cost, implementation, and data types.

## 13. Common Conceptual Mistakes

**Mistake 1 — "NIL is not a node so it does not count."** NIL is a black dummy leaf and is counted in black-height under this lesson's convention.

**Mistake 2 — "Only nodes with values have colors."** Every empty child slot is modeled as a black NIL.

**Mistake 3 — "Every red node is invalid."** A red node is valid if its parent and children are black.

**Mistake 4 — "No two consecutive red nodes is sufficient."** You must also ensure equal black-height on all paths and a black root.

**Mistake 5 — "Two branches must have equal height."** No. They must have the same number of black nodes on paths to NIL; red node counts and total depths can differ.

**Mistake 6 — "Black-height counts only real nodes."** Under this lesson's convention, the ending NIL is also a black node and is counted.

**Mistake 7 — "Inserting a black node is always safer than inserting a red node."** Adding a black node can increase one branch's black-height; new nodes are normally colored red to keep black-node counts unchanged.

**Mistake 8 — "Rotation alone repairs all color invariants."** Rotation preserves BST order; case-specific recoloring is needed to restore red-black properties.

**Mistake 9 — "Deleting NIL has no effect."** NIL is an important replacement site in deletion fixup and may carry parent/position info.

**Mistake 10 — "Double black is a third node color."** It is usually a way to describe a temporary black-height deficit during deletion, not a final tree color.

**Mistake 11 — "A red-black tree is a perfect tree."** No; it only guarantees logarithmic height, not equal depth for all real leaves.

**Mistake 12 — "We can ignore the BST invariant if colors are valid."** A Red-Black Tree is a colored BST; key ordering remains mandatory.

**Mistake 13 — "Using None means NIL has no color."** In code models, every None must be treated as a black NIL.

**Mistake 14 — "Having red/black colors makes a tree a Red-Black Tree."** All properties and the ordering invariant must hold simultaneously.

## 14. Practice Exercises with Answers

### Exercise 1 — Counting Black-Height

Given tree:

~~~text
        10(B)
       /     \
     5(R)    15(R)
    /  \     /  \
  NIL NIL  NIL NIL
   B   B    B   B
~~~

Under this lesson's convention, what is bh(10)?

**Answer:** 2. Each path counts black node 10 and the ending black NIL; red nodes 5/15 do not add.

### Exercise 2 — Detecting a Red–Red Violation

A red node 8 has a red left child 4. Which property is violated?

**Answer:** Property 4: a red node cannot have a red child. Fixup is needed via recoloring and/or rotation depending on uncle color and LL/LR/RL/RR shape.

### Exercise 3 — Detecting a Black-Height Violation

A black root has a black left child and a black NIL right child; both children of the left node are NIL. Do the two paths to NIL have the same black-node count?

**Answer:** No. The left branch has root, left node, and NIL (3 black nodes); the right branch has root and NIL (2 black nodes).

### Exercise 4 — Role of NIL

A real node has neither a left child nor a right child. In the Red-Black model, how many NIL children does it have?

**Answer:** Two. Every empty child link ends at a black NIL.

### Exercise 5 — Why Insert the New Node Red?

If a black node is inserted into a NIL slot, what can happen to black-height?

**Answer:** Paths through the new position gain one extra black node compared to other paths, potentially breaking property 5. Inserting red avoids increasing black-node counts, then fixup handles a red parent if needed.

### Exercise 6 — Black Parent on Insertion

A new red node is inserted under a black parent; both children of the new node are black NILs. Is any recoloring needed?

**Answer:** No. There is no red–red pair, black-height is unchanged, and the root remains black.

### Exercise 7 — Red Parent and Uncle

When a new node has a red parent and a red uncle, what is the basic recoloring step?

**Answer:** Color parent and uncle black, color grandparent red, then continue checking violations from the grandparent upward. If the grandparent is the root, color the root black at the end.

### Exercise 8 — Red Parent, Black Uncle

In the LL case, which rotation is used conceptually?

**Answer:** Right rotation at the grandparent; coordinated with coloring parent black and grandparent red. The RR case mirrors with left rotation; LR/RL convert a triangle into a straight line first.

### Exercise 9 — Height Bound

Why can a red-black tree not have a path arbitrarily longer than the number of black nodes on the path?

**Answer:** There are no two consecutive red nodes, so the number of red nodes on a path is bounded by the number of black nodes; black-height itself is logarithmically bounded by node count because each black level requires enough nodes in both branches. Combining gives h ≤ 2 log2(n+1).

### Exercise 10 — Plain BST vs. Red-Black

Inserting ascending keys into a plain BST can reach what height? What does a Red-Black tree guarantee?

**Answer:** A plain BST can have h=n−1; a Red-Black tree uses recoloring/rotation to maintain h=O(log n) worst-case.

### Exercise 11 — Deleting a Black Node

Why can deleting a black node require fixup, whereas deleting a red leaf is typically simpler?

**Answer:** Deleting black can cause one path to lose a unit of black-height compared to another. Deleting red loses no black node, so it causes no black-height deficit in the simple red-leaf case.

### Exercise 12 — Validator

Is a validator that checks only "no red parent – red child" without counting black-height enough to certify a red-black tree?

**Answer:** No. It must also check black root, all NILs black, valid colors, BST order, and equal black-height on all paths.

## 15. Procedure for Inspecting a Red-Black Tree

When given a tree structure to verify, check in order:

1. **BST order:** left keys smaller, right keys larger per comparator; all ancestor constraints must hold.
2. **Valid colors:** every real node is only red or black.
3. **Root:** if non-empty, root must be black.
4. **NIL:** every empty child link is interpreted as black NIL.
5. **Red rule:** no red node has a red child.
6. **Black-height:** from every node, both branches have the same number of black nodes to NIL.
7. **Height:** if all invariants hold, height must lie within the proven logarithmic bound.

Checking only partially can leave a tree looking balanced while still violating a critical invariant. In development, a validator and tests after every insertion/deletion help catch bugs in rotation, recoloring, or parent/child link updates.

## 16. Summary

A red-black tree is a **BST with added color rules** to maintain logarithmic height. Three core ideas to master:

- **Node colors:** real nodes are red or black; root must be black; red nodes cannot have red children.
- **NIL leaves:** every empty child link is treated as pointing to a black dummy leaf. NIL participates in every path used to check black-height.
- **Black-height:** from any node, every path to descendant NILs must contain the same number of black nodes. Combined with no two consecutive reds, this bounds height to \(h \le 2\log_2(n+1)\).

On insertion, the new node is normally colored red so black-height does not increase; when a red–red pair arises, the algorithm uses **recoloring and rotation**. When deleting a black node, a temporary black-height deficit can appear, requiring fixup based on sibling, parent, and child nodes.

Thanks to these invariants, search, insertion, and deletion on a Red-Black Tree have an **O(log n) worst-case** bound, even on already ordered input. Remember that a red-black tree does not require every branch to have equal height; it controls **the number of black nodes along paths**, and it is the combination of black-height with the limit on red nodes that delivers the balance guarantee.
