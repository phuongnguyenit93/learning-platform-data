# Relationship Between Red–Black Trees and 2–3–4 Trees

A **Red–Black Tree** is a self-balancing binary search tree. It uses red/black colors and path rules to control height, giving search, insertion, and deletion an O(log n) worst-case bound.

A helpful mental model is to view a red–black tree as **a binary-node encoding of a 2–3–4 tree**. In a 2–3–4 tree, a node can hold one, two, or three keys and have two, three, or four subtrees accordingly. In a red–black tree, a black node can "absorb" one or two red child nodes to represent the exact same multi-key node.

This relationship explains why:
- A black node with no red children represents a **2-node**.
- A black node with one red child represents a **3-node**.
- A black node with two red children represents a **4-node**.
- The **black-height** rule corresponds to all leaves of the 2–3–4 tree sitting at the same depth.
- Recoloring and rotating in a red–black tree correspond structurally to **splitting, borrowing, or merging** keys in a 2–3–4 tree.

This lesson belongs to the **Balanced Search Trees** chapter in the data structures module. We will construct the two-way mapping, explain the meaning of black-height, simulate updates, and compare complexity. The goal is understanding the invariants rather than memorizing isolated rotation cases.

## Learning Objectives

After this lesson, you can:

- Describe the structure of 2-nodes, 3-nodes, and 4-nodes in a 2–3–4 tree.
- Explain how merging red children into their black parent forms a multi-key node.
- Convert a group of red–black links into the keys and subtrees of the corresponding 2–3–4 node.
- Explain why equal black-height ensures all 2–3–4 leaves lie at the same depth.
- Connect color flips and rotations with splits, borrows, and merges during insertion/deletion.
- Distinguish standard Red–Black Trees from Left-Leaning Red–Black Tree variants.
- Analyze the height and O(log n) time complexity of both representations.

## 1. What Is a 2–3–4 Tree?

A *2–3–4 tree* is a multi-way search tree. Its name describes the number of children an internal node can have:

| Node type | Number of keys | Number of subtrees if internal | Key example |
|---|---:|---:|---|
| **2-node** | 1 | 2 | [30] |
| **3-node** | 2 | 3 | [20, 40] |
| **4-node** | 3 | 4 | [10, 20, 30] |

Keys inside a node are sorted in ascending order. For a 3-node [a, b], the three subtrees have key ranges:

\[
T_0<a<T_1<b<T_2.
\]

For a 4-node [a,b,c]:

\[
T_0<a<T_1<b<T_2<c<T_3.
\]

A leaf node has no subtrees; the child-count rule applies to internal nodes.

**Search invariant:** every key in a subtree lying between two separator keys must belong to the corresponding interval. When searching for key k, compare against the keys inside the node and follow one of the 2, 3, or 4 branches.

**Balance invariant:** all leaves sit at the same depth. Hence the tree cannot grow into a long chain like a plain BST.

### Example of a 2–3–4 Tree

~~~text
                    [30 | 60]
                  /     |      \
             [10 | 20] [40]   [70 | 80 | 90]
~~~

The root is a 3-node containing 30 and 60, so it has three subtrees. Each leaf node may contain one, two, or three keys; all sit on the same level.

### Why Is Height Logarithmic?

Every internal node has at least two children and all leaves share depth h. At each level i from 0 to h there are at least 2^i nodes; each node holds at least one key. Therefore:

\[
n\ge 1+2+4+\cdots+2^h=2^{h+1}-1.
\]

It follows that \(h\le \log_2(n+1)-1\), so height is O(log n). This is the upper bound needed to prove search does not degenerate into a linear path.

What matters is **fanout at least 2 and all leaves at equal depth**. Every node does not need four children.

## 2. Invariants of a Red–Black Tree

A red–black tree is a binary BST with an added color field per node. A standard definition includes:

1. Every node is **red** or **black**.
2. The root is **black**.
3. NIL/sentinel leaves are treated as **black**.
4. A red node cannot have a red child; equivalently, no two consecutive red nodes appear on a path from the root.
5. All paths from a node to descendant NIL leaves contain the same number of black nodes, called **black-height**.

A common definition of black-height is the number of black nodes on a path from a node to a NIL leaf, excluding the starting node itself yet including NIL by convention. Some references shift by one unit; what matters is using the same convention for every path.

In the example, red is denoted (R) and black (B):

~~~text
                  50(B)
                 /     \
              30(R)   70(R)
              /  \     /  \
           20(B) 40(B) 60(B) 80(B)
~~~

Every path from root down to NIL passes through 50(B), one red node, one black node, and a black NIL. There are no two consecutive red nodes, and black-node counts across paths are equal.

### Why Do These Two Color Invariants Matter?

- The **no red–red** rule bounds how many red nodes can appear consecutively.
- The **equal black-height** rule guarantees all paths have the same number of black levels.
- A black root makes height definitions and root-level mapping consistent.
- Black NIL lets missing-child leaves follow the exact same rule.

Together, these two conditions produce the O(log n) height bound.

## 3. Mapping From Red–Black Nodes to 2–3–4 Nodes

Idea: **every black node represents a 2–3–4 node**. Its red children merge into that same multi-key node without creating an extra level in the 2–3–4 tree.

Because there are no two consecutive red nodes, a red child of a black node cannot have red children of its own. Thus merging yields at most three keys and at most four subtrees.

There are three cases.

### Case A: Black Node with No Red Children — 2-Node

~~~text
       50(B)                  [50]
       /   \                 /    \
      A     B               A      B
~~~

Black node 50 represents a 2-node [50] with two subtrees A and B. A and B are subtrees whose roots are black or NIL in a valid structure.

### Case B: Black Node with Exactly One Red Child — 3-Node

If the red child is on the left:

~~~text
          50(B)                    [30 | 50]
         /     \                  /    |    \
      30(R)     C                A     B     C
      /   \
     A     B
~~~

Red node 30 merges with black node 50 to form a 3-node [30, 50]. The three subtrees in order are A, B, C.

If the red child is on the right:

~~~text
          50(B)                    [50 | 70]
         /     \                  /    |    \
        A      70(R)              A     B     C
              /   \
             B     C
~~~

We obtain [50, 70] with three subtrees A, B, C.

The two diagrams have opposite red-link orientations, yet represent the same 3-node type. Key order inside a multi-key node is always ascending.

### Case C: Black Node with Two Red Children — 4-Node

~~~text
                 50(B)                       [30 | 50 | 70]
                /     \                     /    |    |    \
             30(R)   70(R)                 A     B    C     D
             /  \     /  \
            A    B   C    D
~~~

Three keys 30, 50, 70 merge into one 4-node. The four subtrees in order are A, B, C, D.

### Mapping Reference Table

| Local RB shape | 2–3–4 node | Subtrees in order |
|---|---|---|
| x(B) | [x] — 2-node | x.left, x.right |
| x(B) with a(R) on left | [a, x] — 3-node | a.left, a.right, x.right |
| x(B) with b(R) on right | [x, b] — 3-node | x.left, b.left, b.right |
| x(B) with a(R) left and b(R) right | [a, x, b] — 4-node | a.left, a.right, b.left, b.right |

In a valid BST, key ranges automatically guarantee the ordering in the table. When converting, we **do not** treat red nodes as a separate level of the 2–3–4 tree.

## 4. Python Code Illustrating Node Merging

We define two node types to represent the same data in both forms:

~~~python
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(eq=False)
class RBNode:
    key: int
    color: str                 # "R" or "B"
    left: RBNode | None = None
    right: RBNode | None = None


@dataclass
class Node234:
    keys: list[int]
    children: list[Node234 | None] = field(default_factory=list)


def rb_to_234(node: RBNode | None) -> Node234 | None:
    """Merge red children into their black parent.

    Precondition: input is a valid red-black tree with a black root.
    """
    if node is None:
        return None

    if node.color != "B":
        raise ValueError("Every 2-3-4 node must start from a black node")

    left_red = node.left is not None and node.left.color == "R"
    right_red = node.right is not None and node.right.color == "R"

    if left_red and right_red:
        left_red_node = node.left
        right_red_node = node.right
        assert left_red_node is not None and right_red_node is not None

        keys = [left_red_node.key, node.key, right_red_node.key]
        child_roots = [
            left_red_node.left,
            left_red_node.right,
            right_red_node.left,
            right_red_node.right,
        ]

    elif left_red:
        left_red_node = node.left
        assert left_red_node is not None

        keys = [left_red_node.key, node.key]
        child_roots = [
            left_red_node.left,
            left_red_node.right,
            node.right,
        ]

    elif right_red:
        right_red_node = node.right
        assert right_red_node is not None

        keys = [node.key, right_red_node.key]
        child_roots = [
            node.left,
            right_red_node.left,
            right_red_node.right,
        ]

    else:
        keys = [node.key]
        child_roots = [node.left, node.right]

    children = [rb_to_234(child) for child in child_roots]
    return Node234(keys=keys, children=children)


rb_root = RBNode(
    50, "B",
    left=RBNode(30, "R", RBNode(20, "B"), RBNode(40, "B")),
    right=RBNode(70, "R", RBNode(60, "B"), RBNode(80, "B")),
)

multi_root = rb_to_234(rb_root)

assert multi_root is not None
assert multi_root.keys == [30, 50, 70]
assert [child.keys for child in multi_root.children if child is not None] == [
    [20], [40], [60], [80]
]
~~~

The function above illustrates merging a valid red–black tree into a 2–3–4 structure. It relies on BST and valid-color preconditions; it is not a full validator or production insert/delete implementation. Empty trees are represented by None; in a 2–3–4 leaf node, the children list may consist of None entries corresponding to NIL branches.

## 5. Black-Height Equals the Number of Multi-Way Levels

When each red node is merged into its black parent:

- One black node produces **one 2–3–4 node**.
- A red node adds no new level; it simply adds a key into a multi-key node.
- Every path from the RB root to NIL passes through the same number of black nodes, by the black-height rule.
- Hence every path from the 2–3–4 root to a leaf has the same number of levels.

That is precisely the invariant **all leaves of a 2–3–4 tree lie at the same depth**.

### Level-Counting Example

~~~text
RB path:        50(B) -> 30(R) -> 20(B) -> NIL(B)
2–3–4 path:     [30 | 50] -> [20] -> NIL
Multi-way level:    1          2
~~~

In the RB path above, red 30 merges into black 50. The 2–3–4 tree has only two node levels, not three.

### Relationship Between the Two Heights

Let h_RB be the red–black tree height in edges and h_234 be the 2–3–4 tree height after merging red nodes. Each 2–3–4 level corresponds to a black node; between two consecutive black nodes there can be at most one red node. Therefore, with edge counting and a non-empty tree:

\[
h_{234}\le h_{RB}\le 2h_{234}+1.
\]

Boundary constants depend on the NIL-counting convention, yet this linear relationship is the key insight.

On the other hand, every 2–3–4 node has at least two children, so its height is O(log n). From the inequality above, the red–black tree also satisfies:

\[
h_{RB}=O(\log n).
\]

This is why red/black colors are not merely decorative labels: they encode multi-way levels and keep paths from getting too long.

## 6. Reverse Mapping: From 2–3–4 Tree to Red–Black Tree

Every 2–3–4 node has an RB representation:

- 2-node [x]: one black node x, two subtrees.
- 3-node [a, b]: choose b as black and a as its left red child; or choose a as black and b as its right red child.
- 4-node [a, b, c]: b as black, a as its left red child, c as its right red child.

Examples:

~~~text
2-node [50]:

       50(B)


3-node [30 | 50]:

          50(B)
          /
        30(R)


4-node [30 | 50 | 70]:

          50(B)
         /     \
       30(R)  70(R)
~~~

When converting subtrees, each child 2–3–4 node becomes an RB tree attached in the right spot. The root of the RB representation is black. Because 2–3–4 leaves share the same depth, black-node counts on every RB path are equal; red nodes sit horizontally inside the same multi-key node without adding black levels.

### Why Can a 3-Node Have Two Orientations?

Node [30, 50] can be encoded as black 50 with red left child 30, or black 30 with red right child 50. Both preserve the inorder sequence 30, 50 and the same three subtrees. Algorithms may standardize one orientation to simplify updates.

**Some Left-Leaning Red–Black Tree (LLRB) variants** require red links to lean left. Then a 3-node is typically encoded with a left red child. This is an extra constraint of that variant; do not confuse it with standard red–black trees, which allow red links on either side.

## 7. Searching in Both Representations Traverses the Same Key Ranges

In a 2–3–4 tree, a node holds up to three keys. Search compares the target key against keys in the node and picks one of up to four branches. In RB, the same multi-key node is encoded as one to three binary nodes; search may stop at a red or black node depending on the key.

Example 4-node [30, 50, 70] encoded as:

~~~text
             50(B)
            /     \
         30(R)   70(R)
         /  \     /  \
        A    B   C    D
~~~

Searching for key 60:

- In the 2–3–4 tree: at [30, 50, 70], 50 < 60 < 70, so follow subtree C.
- In RB: at 50, go right to 70; at 70, go left to subtree C.

Both select the **exact same key interval**, even though the number of comparisons in the binary encoding can differ.

### Inorder Order Is Preserved

An inorder traversal of the RB tree yields all keys in ascending order. Merging red nodes into black nodes keeps the key list in each 2–3–4 node ascending; traversing subtrees interleaved between keys preserves the entire order.

This means the two structures not only share the same key set, they represent **the exact same search-order relation**.

## 8. Insertion: Splitting a 4-Node and Color Flips/Rotations

In a 2–3–4 tree, when descending into a 4-node [a, b, c], a top-down insertion strategy can **split the full node**:

- Push the middle key b up to the parent.
- Create two child nodes [a] and [c].
- Distribute the four subtrees across the two new nodes.

~~~text
Before:                After split:

       [a | b | c]            b is pushed up to parent
       /   |   \   \          /             \
      T0  T1   T2  T3       [a]             [c]
                            / \             / \
                           T0 T1           T2 T3
~~~

If the full node is the root, create a new root containing b. This increases the 2–3–4 tree's height by one level while keeping all leaves at the same depth.

### How Does a Split Appear in RB?

A 4-node has the RB shape:

~~~text
             b(B)
            /    \
          a(R)  c(R)
~~~

Flip colors:

~~~text
             b(R)
            /    \
          a(B)  c(B)
~~~

If b is the root, recolor b black so the root stays black. If b has a black parent, b can form a red link to its parent, corresponding to the middle key being **pushed up into the parent 2–3–4 node**. If b's parent is also red, a red–red violation arises and needs further handling via rotation/recoloring.

That is why a **color flip** is often associated with splitting a 4-node. Exact timing of splits (top-down vs. bottom-up) depends on the specific insertion algorithm.

### Insertion Creating Red–Red with a Black Uncle

Suppose a new red node is added under a red parent while its uncle is black. Two consecutive red links cannot be merged directly in standard 2–3–4 form. One or two rotations combined with recoloring arrange the three keys into a valid 4-node or an equivalent configuration without changing inorder order.

~~~text
LL before fix:           After right rotation + recolor:

       30(B)                       20(B)
       /                           /   \
     20(R)                       10(R) 30(R)
     /
   10(R)
~~~

After fixing, 10, 20, 30 sit in the same 4-node encoded as black 20 with two red children. RR is symmetric; LR/RL need double rotations.

**Not every insertion splits immediately on the spot.** Depending on the RB algorithm, some cases use color flips and some use rotation/recoloring. The 2–3–4 correspondence helps explain their meaning, though when implementing you must follow the exact rules of your chosen variant.

## 9. Deletion: Missing a Key Corresponds to Underflow or Double-Black

Deletion in a 2–3–4 tree has the intuition:

- If a node holds more than one key, one key can be removed and the node remains valid.
- If the sole key of a 2-node leaf must be deleted, the node lacks keys (*underflow*).
- It can **borrow/redistribute** a key from a sibling with spare keys, via the separator key in the parent.
- If the sibling is also only a 2-node, the parent's separator key and both nodes can **merge** into a larger node; the key deficit can propagate up to the parent.

In a red–black tree, deleting a black node can cause one path to lose a black node relative to another. Some algorithm presentations describe that intuition as a **double-black / black-height deficit**.

### Conceptual Correspondence

| 2–3–4 Tree | Red–Black Tree | Meaning |
|---|---|---|
| Delete from 3-node/4-node leaving keys | Delete and local relink | May cause no black-level deficit |
| Borrow key from sibling | Rotate and recolor | Shifts key via parent to restore distribution |
| Merge two nodes with parent separator | Recolor / adjust black-height | Absorbs deficit into a larger node |
| Underflow propagates to parent | Double-black propagates to ancestor | Further repair needed at higher level |

This table describes **structural correspondence**, not a line-by-line mapping of every deletion algorithm. Red–Black variants differ in fixup procedures; some do not use the name double-black yet address the same black-height deficit.

### Borrowing Intuition Example

Suppose a parent separates two sibling nodes; the left node has 1 key and the right node has 2 keys. When the left node runs short, it can take the separator key from the parent while the appropriate smallest/largest key from the sibling moves up to the parent. The resulting structure keeps valid order and valid key counts per node.

In RB, a rotation changes who is parent and child; recoloring preserves black counts along paths. Viewed through a 2–3–4 tree, that is **borrowing/redistribution**.

## 10. A 2–3–4 Tree and Its Corresponding RB Tree

Consider the 2–3–4 tree:

~~~text
                    [40 | 70]
                  /     |      \
               [20]   [50 | 60] [80]
~~~

One valid RB encoding can be:

~~~text
                       70(B)
                      /     \
                   40(R)    80(B)
                  /    \
               20(B)  60(B)
                      /
                    50(R)
~~~

Explanation:

- Root [40 | 70] is black 70 with left red 40.
- Middle subtree [50 | 60] is black 60 with left red 50.
- Left subtree [20] is black node 20.
- Right subtree [80] is black node 80.

Verify black-height:

- Path through 20: 70(B), 40(R), 20(B), NIL(B).
- Path through 50: 70(B), 40(R), 60(B), 50(R), NIL(B).
- Path through 80: 70(B), 80(B), NIL(B).

Paths appear to have different total node counts, yet all contain 2 internal black nodes (excluding NIL), or 3 black nodes if counting NIL. Valid.

### Merge Diagram

~~~text
RB:                              2–3–4:

       70(B)                      [40 | 70]
      /     \                    /    |    \
   40(R)    80(B)              [20] [50 | 60] [80]
   /   \
20(B) 60(B)
       /
     50(R)
~~~

Red node 40 merges with 70 into [40,70]; red node 50 merges with 60 into [50,60]. The number of black levels matches the number of levels in the 2–3–4 tree.

## 11. Height and Complexity of Both Structures

Both 2–3–4 trees and red–black trees have O(log n) height:

- 2–3–4 tree: every internal node has at least 2 children and all leaves lie at the same depth.
- Red–black tree: equal black-height and no two consecutive red nodes; the longest path is at most roughly twice the number of black levels.

Because a 2–3–4 node holds at most 3 keys and 4 children, searching within a node takes a constant-bounded number of comparisons (if scanning linearly across at most three keys). The number of multi-way nodes along a path is O(log n).

In RB, each node has at most two children; search traverses O(log n) binary nodes. A path may include extra red nodes residing inside the same multi-key node, yet total height stays O(log n).

| Operation | 2–3–4 Tree | Red–Black Tree |
|---|---:|---:|
| Search | O(log n) | O(log n) |
| Insert | O(log n) | O(log n) |
| Delete | O(log n) | O(log n) |
| Inorder traversal | Θ(n) | Θ(n) |
| Main metadata | Key count in node, child count | Red/black color, binary links |
| Restructuring | Split, borrow, merge | Rotation, recolor, fixup |

These upper bounds assume O(1) key comparisons, bounded key counts per multi-way node (at most 3 in 2–3–4), and structural updates following standard algorithms.

### When to Use Which Representation?

- **Red–black tree:** convenient for in-memory ordered map/set implementations, as binary nodes have uniform structure and local rotation/recolor operations.
- **2–3–4 tree:** useful for explaining how a multi-key tree keeps all leaves at the same level; also a conceptual bridge to B-trees.
- **B-tree/B+ tree:** usually better suited when data is stored in pages/blocks because high fanout reduces I/O accesses.

Do not conclude RB and 2–3–4 have identical memory layouts or performance. They share **the same ordering and corresponding level structure**, yet differ in node object counts, pointers, metadata, and cache costs.

## 12. Standard Red–Black vs. Left-Leaning Red–Black Trees

Standard red–black trees allow red links on the left or right, provided all color and black-height invariants hold.

A **Left-Leaning Red–Black Tree (LLRB)** adds an orientation rule: red links must normally lean left. This variant represents 3-nodes in a canonical shape and produces shorter insert/delete code.

- A **2–3 tree**-style LLRB usually disallows a black node from having two red children simultaneously; it does not represent 4-nodes directly that way.
- A **2–3–4 tree**-style LLRB variant may permit two red links to represent 4-nodes.
- Not every LLRB implementation shares the exact same contract; you must know the specific variant.

When studying the Red–Black ↔ 2–3–4 correspondence, we are referring to **standard red–black trees with the basic invariants**. If an implementation adds the constraint that red always leans left, the set of permitted RB shapes has been restricted.

## 13. Checking Invariants: What Should Be Verified?

A validator for a red–black tree needs at least:

1. BST ordering across the entire tree.
2. Black root.
3. No two consecutive red nodes.
4. Equal black-height on both branches at every node.
5. NIL counted as black per convention.
6. No cycles or improperly shared nodes in the link structure.

A validator for a 2–3–4 tree needs:

1. Each node has 1–3 keys in ascending order.
2. Internal nodes have child count equal to key count + 1.
3. Key ranges of subtrees fit strictly between separator keys.
4. All leaves lie at the same depth.

When both validators check corresponding trees, they confirm that the mapping preserves ordering and level counts. **Checking only red–black colors without checking BST ordering is insufficient**: a tree can satisfy color rules while keys sit in wrong ranges.

## 14. Common Misconceptions

1. **Red nodes form a separate level in the 2–3–4 tree.** False: red nodes are merged into their black parent.
2. **Every black node is always a 2-node.** False: it can be a 2-, 3-, or 4-node depending on its red children.
3. **A black node can have at most one red child.** False: two red children represent a 4-node.
4. **Black-height is ordinary binary height.** No: it counts black nodes per convention, skipping red nodes.
5. **Red–Black requires both branches at every node to have equal height.** False: it only requires equal black-height; total height can differ.
6. **A color flip is just an arbitrary recoloring.** False: it corresponds to splitting a 4-node in the 2–3–4 interpretation.
7. **Rotation changes key order.** Correct rotations preserve inorder and the BST invariant.
8. **Deletion only removes the node and relinks children.** It can cause a black-height deficit; corresponding fixup is needed.
9. **Double-black is a permanent node color.** It describes a deficit state in some deletion algorithms, not a valid resting color.
10. **Every Red–Black tree is an LLRB.** False: LLRB adds a directional constraint on red links.
11. **An LLRB always represents 2–3–4 the same way.** Depends on whether it is a 2–3 or 2–3–4 variant.
12. **2–3–4 and RB have identical memory layout.** False: one stores multiple keys per node, while the other encodes them across binary nodes.
13. **Red–black trees have logarithmic height solely because the root is black.** False: both the no-red–red rule and black-height are required.
14. **All paths from root to NIL have the same total node count.** No; they have the same black-node count, while red-node counts can differ.
15. **A B-tree is just a multi-key red–black tree.** They share multi-way and balancing ideas, but B-trees have their own occupancy/fanout rules and are not a one-to-one RB encoding in implementation.

## 15. Self-Check Exercises

**Question 1.** A black node has two red children. What node type in a 2–3–4 tree does it correspond to? How many keys and how many subtrees does it have?

**Question 2.** Black node 50 has left red child 30 and a non-red right child. Write the keys and three subtrees of the corresponding 2–3–4 node.

**Question 3.** If a red node lies to the right of black node 50 and has key 70, why must the multi-key node be [50, 70] rather than [70, 50]?

**Question 4.** Why cannot a red node have a red child if we want to merge red children into black parents to form nodes with at most three keys?

**Question 5.** Explain why equal black-height corresponds to all leaves of a 2–3–4 tree sitting at the same depth.

**Question 6.** An RB path passes through 4 black nodes and 3 red nodes before NIL. How many multi-way nodes does the corresponding path in the 2–3–4 tree contain?

**Question 7.** When splitting a 4-node [a,b,c] in a 2–3–4 tree, which key is pushed up to the parent? What is the corresponding RB recoloring?

**Question 8.** When insertion creates a red–red chain with a black uncle, why must rotation/recoloring be used instead of simply coloring both red nodes black?

**Question 9.** In the 2–3–4 interpretation, what issue does double-black during deletion represent? Which operations can restore the invariant?

**Question 10.** Why can a red–black tree have paths from root to NIL with different node counts and still be valid?

**Question 11.** Distinguish standard Red–Black from LLRB. How does LLRB's extra constraint affect how a 3-node is represented?

**Question 12.** Why do search, insert, and delete in both RB and 2–3–4 have an O(log n) bound, while inorder traversal remains Θ(n)?

### Answer Hints

1. **4-node**, with 3 keys (the keys of the two red children and the black node) and 4 subtrees.
2. Node [30, 50]; the three subtrees in order are 30.left, 30.right, 50.right.
3. Keys inside a multi-key node are always sorted ascending; 50 < 70 so the order is [50,70].
4. If a red child could have a red child, merging one level could yield more than three keys or break multi-way node structure; the no-red–red rule ensures each black node absorbs at most two red children.
5. Each black node corresponds to one 2–3–4 level, while red nodes are absorbed horizontally into their parent; every path has the same black-node count and hence the same number of multi-way levels.
6. **4 2–3–4 nodes** corresponding to the 4 black nodes; the 3 red nodes merge into their black parents.
7. Push middle key **b** up to parent, leaving [a] and [c]. In RB, recolor the middle black node red and its two red children black; if it is the root, keep/color the root black.
8. Rotation arranges the three keys into the structural order of a 4-node, and recoloring restores no-red–red; merely flipping colors could fail to fix structural/path relationships.
9. It represents a deficit of one black node on one branch (underflow/black-height deficit). One can borrow a key via the parent (rotation/recoloring) or merge with a sibling and separator key, propagating the deficit up if needed.
10. Because red nodes can appear interspersed between black nodes; the invariant requires equal **black-node counts**, not equal total node counts.
11. Standard Red–Black allows red links on either side. LLRB requires red links to lean left, so a 3-node usually takes the form of a black node holding the larger key with a left red child holding the smaller key; LLRB variants have specific 2–3 or 2–3–4 rules.
12. Each point operation traverses O(log n) levels; inorder must visit all n keys so it is Θ(n).

## Takeaways

A red–black tree can be understood as a **binary-encoded 2–3–4 tree**: a black node serves as the central key, with one or two red children merged into it. No red children is a **2-node**, one red child is a **3-node**, and two red children is a **4-node**. Red nodes do not create extra multi-way levels.

The **equal black-height** invariant guarantees that all paths from the root to NIL contain the same number of black nodes; after merging red nodes, this becomes the invariant that **all 2–3–4 leaves lie at the same depth**. The rule forbidding two consecutive red nodes limits each black node to absorbing at most two red keys, so every multi-way node has at most three keys.

In interpreting updates, a **color flip** corresponds to splitting a 4-node; **rotation and recoloring** restore structure after insertion or borrowing keys; a black-height deficit on deletion corresponds to underflow requiring borrow/merge. Both representations share the same search order and O(log n) height, yet differ in how keys, links, and metadata are stored. Always distinguish standard Red–Black trees from LLRB variants when applying specific rules.
