# Relationship Between Height, Node Count, and Leaf Count

Two trees can both have **15 nodes** yet take completely different shapes: a perfect binary tree is only **3 edges** tall, whereas a degenerate binary tree stretched into a straight line has a height of **14 edges**. The node count is unchanged, yet the number of steps from the root to the deepest node differs dramatically. This directly affects search path length, recursive call depth, and tree operation costs.

In the **Basic Trees** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, we learn to describe trees through invariants, parent–child relationships, and time/space costs. The module builds foundations for arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs in order to pick the right structure for each problem. This lesson focuses on **the relationships among height (`h`), node count (`n`), and leaf count (`L`)**, first for rooted trees in general, then specializing to binary trees.

After this lesson, you will be able to:

- Distinguish **depth**, **height**, **level count**, **node count**, and **leaf count**, aligning on edge-counting vs. node-counting conventions.
- Prove lower and upper bounds on `n` and `L` given tree height `h` and branching bound `b`.
- Distinguish arbitrary binary trees, **full/proper**, **perfect**, and **complete** binary trees.
- Apply `n=2L-1` accurately under the **full** binary tree condition, rather than blindly to every tree.
- Derive minimum and maximum heights in terms of `n`; explain the impact on `O(h)` search cost.
- Write Python/C++ algorithms to compute height, node count, and leaf count, and test boundary cases.

## 1. Concepts and Conventions to Align On

A **rooted tree** is a structure of nodes and parent–child links with a unique root when non-empty. Every non-root node has exactly one parent; there are no cycles; from the root there is a unique path to every node.

- **Root**: node with no parent.
- **Internal node**: node with at least one child.
- **Leaf**: node with no children.
- **Depth** of node `v`: number of **edges** on the path from the root to `v`.
- **Height** of a non-empty tree: maximum depth of any node, i.e., number of edges on the longest root-to-leaf path.
- **Node count `n`**: counts all nodes, including root, internal nodes, and leaves.
- **Leaf count `L`**: counts nodes with no children.

Example:

```text
                 A                  depth 0
               /   \
              B     C               depth 1
             / \     \
            D   E     F             depth 2
                     /
                    G               depth 3
```

For this tree:

- `n=7` nodes: `A,B,C,D,E,F,G`.
- `L=3` leaves: `D,E,G`.
- Node `A` has depth `0`; node `G` has depth `3`.
- Tree height is `h=3` **edges**, corresponding to **4 levels** from `0` to `3`.

### 1.1. Two Height Conventions Easily Off by One

References and libraries can define height by **edges** or by **nodes** on the longest path.

| Case | Height in **edges** | Height in **nodes** |
| --- | ---: | ---: |
| Empty tree | `-1` under this lesson's convention | `0` |
| Root-only tree | `0` | `1` |
| Root and one child | `1` | `2` |
| Path root → child → grandchild | `2` | `3` |

**From here to the end of the lesson, `h` is always measured in edges**, unless stated otherwise. For a non-empty tree, node-based height equals `h+1`. An empty tree has `n=0`, `L=0`, and convention `h=-1` so recursive formulas work cleanly.

When encountering a statement like "height of a single-node tree is 1", that is normally the **node-counting convention**, not a contradictory mathematical fact.

### 1.2. Node Height Differs from Node Depth

**Depth** measures from **the root down to a node**. **Height of a node** measures the longest path from **that node down to a leaf**.

In the example tree:

- `depth(C)=1`, while `height(C)=2` along path `C→F→G`.
- `depth(G)=3`, yet `height(G)=0` because `G` is a leaf.
- `height(A)=3`, matching the height of the whole tree.

When using the recursive edge-height formula:

\[
h(v)=1+\max(h(v.left),h(v.right)),
\]

and setting the height of an empty subtree to `-1`, a leaf gets `h(v)=1+max(-1,-1)=0`. For trees with more than two children, take `max` over **all subtrees**.

## 2. General Relationships Among Nodes, Edges, Height, and Leaves

For any **non-empty** tree of `n` nodes:

\[
\boxed{\text{edge count}=n-1.}
\]

This is a foundational tree property. Each non-root node has exactly one incoming edge from its parent, giving `n-1` edges total.

### 2.1. The Longest Path Necessarily Has `h+1` Nodes

A path from the root to the deepest leaf contains `h` edges and `h+1` distinct nodes. Thus:

\[
\boxed{n\ge h+1,\qquad h\le n-1.}
\]

The upper bound `h=n-1` is achieved when **every node except the final leaf has one child**, turning the tree into a straight line:

```text
A
|
B
|
C
|
D

n = 4, L = 1, h = 3 = n-1
```

This bound holds for both binary trees and trees of arbitrary degree. It is the **maximum height**, not the height of every `n`-node tree.

### 2.2. Relationship Between Leaves and Internal-Node Degrees

Let `I` be the number of internal nodes and `L` be the number of leaves. When the tree is non-empty:

\[
n=I+L.
\]

Let `d(v)` be the child count of node `v`. The sum of children across all nodes equals the edge count:

\[
\sum_{v\ \text{is internal}} d(v)=n-1.
\]

Substituting `n=I+L`:

\[
\boxed{L=1+\sum_{v\ \text{is internal}}(d(v)-1).}
\]

This formula is very informative: each one-child internal node contributes `0` to the "extra" leaf count; a two-child node contributes `1`; a three-child node contributes `2`.

**Example:** if a tree has 2 internal nodes carrying 3 and 2 children respectively, and none of their children have further children—forming a single tree—then `L=1+(3-1)+(2-1)=4`, giving total nodes `n=I+L=6`.

### 2.3. Knowing Only Height Does Not Bound Leaves in Arbitrary Trees

Suppose **there is no bound on children per node**. With `h=1`, the root can have:

```text
          Root
       /   |   \     ...   \
      a    b    c           z
```

We can attach arbitrarily many leaves directly under the root. Height remains `1`, yet both `n` and `L` can grow arbitrarily large. Therefore, to get an upper bound on node/leaf count from `h` alone, an extra assumption such as **each node has at most `b` children** is required.

## 3. Trees with At Most `b` Children per Node

Consider a non-empty rooted tree where each node has **at most `b` children**, with `b>=2`. Let `w_d` be the number of nodes at depth `d`. Then:

\[
w_0=1,\qquad w_{d+1}\le b\,w_d.
\]

By induction:

\[
\boxed{w_d\le b^d.}
\]

Since a tree of height `h` has levels `0,1,...,h`:

\[
n=\sum_{d=0}^{h}w_d
\le \sum_{d=0}^{h}b^d
=\frac{b^{h+1}-1}{b-1}.
\]

Hence:

\[
\boxed{h+1\ \le\ n\ \le\ \frac{b^{h+1}-1}{b-1}.}
\]

The lower bound is a straight-line tree; the upper bound is achieved when **every node at every level before level `h` has `b` children**.

### 3.1. Bounding Leaves by Height

In a tree with at most `b` children per node, leaves are maximized when every branch extends fully to level `h`:

\[
\boxed{1\le L\le b^h.}
\]

**Be clear:** not all leaves must lie at level `h`. An arbitrary tree can have leaves at different depths. The inequality `L<= b^h` still holds; it can be proved by induction on height or by mapping each leaf to a distinct possible descendant slot at level `h` in a full `b`-ary tree.

Given `L` and branching bound `b`, it follows that:

\[
h\ge\left\lceil\log_b L\right\rceil.
\]

This is only a **lower bound**: a very tall tree with just one leaf is still valid if nodes are allowed to have one child.

### 3.2. Deriving Minimum Height from `n`

From the upper bound on `n`:

\[
(b-1)n+1\le b^{h+1}.
\]

Therefore:

\[
\boxed{
h\ge
\left\lceil\log_b\big((b-1)n+1\big)\right\rceil-1.
}
\]

Combined with `h<= n-1`, this gives the feasible height range when `n>=1`. The logarithmic formula is a **mathematical bound**, not a guarantee that every tree stays near its minimum height.

### 3.3. The `b=1` and Empty-Tree Cases

- If each node has **at most one child**, a non-empty tree is a line: `n=h+1`, `L=1`. The geometric formula with denominator `b-1` cannot be applied directly for `b=1`.
- If the tree is empty, `n=L=0` and `h=-1` under the chosen convention; logarithmic formulas assume `n>=1` and empty trees must be handled separately.

## 4. Specializing to Arbitrary Binary Trees

A **binary tree** is a rooted tree in which each node has **at most two children**, usually distinguished as left `left` and right `right`. Nodes may have zero, one, or two children.

Setting `b=2` in the bounds from the previous section:

\[
\boxed{h+1\le n\le 2^{h+1}-1,}
\]

\[
\boxed{1\le L\le2^h.}
\]

For `n>=1`, the node-count bound yields:

\[
\boxed{\lfloor\log_2 n\rfloor\le h\le n-1.}
\]

The left side is the **minimum possible height**, achieved when upper levels are sufficiently wide; the right side is reached by a degenerate tree.

### 4.1. Comparing Two Trees with the Same `n` and Different Shapes

For `n=7`:

```text
Tree 1 — near maximum width         Tree 2 — a straight line

           A                               A
         /   \                             |
        B     C                            B
       / \   / \                           |
      D   E F   G                          C
                                           |
                                           D
                                           |
                                           E
                                           |
                                           F
                                           |
                                           G

n=7, L=4, h=2                     n=7, L=1, h=6
```

Total node counts are identical, yet the longest path differs by a factor of three in edges. **That is why height is central when analyzing tree structures.**

### 4.2. Counting Nodes by Child Count: `n_0`, `n_1`, `n_2`

Let:

- `n_0`: number of nodes with **0 children**; equal to leaf count `L`.
- `n_1`: number of nodes with **1 child**.
- `n_2`: number of nodes with **2 children**.

Clearly:

\[
n=n_0+n_1+n_2.
\]

On the other hand, edge count equals total children across all nodes:

\[
n-1=n_1+2n_2.
\]

Subtracting the two equations:

\[
\boxed{n_0=n_2+1,\quad\text{or}\quad L=n_2+1.}
\]

**This formula holds for every non-empty binary tree**, even with one-child nodes. It states that the number of leaves equals the number of two-child nodes plus one.

Example: if a tree has 6 two-child nodes and 3 one-child nodes, then `L=7` and total nodes `n=7+3+6=16`.

### 4.3. Bounding Leaves by Total Nodes

Since `n_1>=0`:

\[
n=2L+n_1-1\ge2L-1.
\]

Thus:

\[
\boxed{1\le L\le\left\lfloor\frac{n+1}{2}\right\rfloor.}
\]

The lower bound `L=1` is reached by a straight-line tree. The upper bound is reached when one-child nodes are minimized: `0` if `n` is odd, or `1` if `n` is even.

**Careful:** `L=(n+1)/2` **does not hold for every binary tree**. It holds only when `n_1=0`, i.e., there are no one-child nodes.

### 4.4. Combining Height and Total Nodes

For a non-empty binary tree with `n` nodes, height `h`, and `L` leaves:

\[
\boxed{
1\le L\le \min\left(2^h,\left\lfloor\frac{n+1}{2}\right\rfloor\right).
}
\]

This is a necessary general bound, yet **not every triple `(n,h,L)` inside the individual bounds forms a valid tree**. Shape constraints and one-child node counts must still be consistent.

## 5. Full Binary Trees: Every Internal Node Has Two Children

A **full binary tree** (sometimes called *proper* or *strict binary tree*) requires:

> Every node has either **0 children** or **2 children**; no node has only one child.

Let `I` denote internal nodes. Because every internal node has 2 children:

\[
n=I+L,\qquad n-1=2I.
\]

Therefore:

\[
\boxed{L=I+1,\qquad n=2L-1,\qquad L=\frac{n+1}{2}.}
\]

In particular, node count `n` of a non-empty full binary tree is always **odd**.

### 5.1. Example: Full Yet Not Perfect

```text
          A
         / \
        B   C
           / \
          D   E
```

The tree has `n=5`, `I=2` (A, C), `L=3` (B, D, E), `h=2`.

- Every internal node has two children ⇒ **full**.
- Leaf `B` is at level 1, while `D` and `E` are at level 2 ⇒ **not perfect**.
- Last-level nodes appear on the right while slots on the left are empty ⇒ **not complete** under complete binary tree rules.

The term "full" is easily confused with "every level filled". In this lesson, **full** strictly means *0 or 2 children*; **perfect** is when all levels are completely filled.

### 5.2. Height and Node Bounds of Full Trees

To achieve height `h`, there is a root-to-leaf path containing `h` internal nodes. Since each internal node on that path must also have a sibling child **on the side**, the tree needs at least:

\[
L\ge h+1,\qquad n\ge2h+1.
\]

The maximum remains the perfect tree:

\[
n\le2^{h+1}-1,\qquad L\le2^h.
\]

Thus for a full binary tree:

\[
\boxed{2h+1\le n\le2^{h+1}-1,}
\]

\[
\boxed{h+1\le L\le2^h.}
\]

From `n=2L-1`, we also get:

\[
\boxed{\lceil\log_2L\rceil\le h\le L-1.}
\]

These bounds are tighter than for arbitrary binary trees because one-child structures are excluded.

### 5.3. Full Trees with the Same Node Count Can Still Differ in Height

For `n=7` ⇒ `L=4`:

- A **perfect** tree has `h=2`.
- A full tree stretched by giving each node along one branch a leaf on the side can have `h=3`.

Hence, being "full" alone **does not** guarantee minimum height or algorithmic balance.

## 6. Perfect Binary Trees: Every Level Completely Filled

A **perfect binary tree** has every internal node with two children and **all leaves at the same depth `h`**. Thus level `d` has exactly `2^d` nodes.

Example for `h=3`:

```text
Level 0:                  o                   1 node
                        /   \
Level 1:               o       o              2 nodes
                      / \     / \
Level 2:             o   o   o   o            4 nodes
                    /\  /\  /\  /\
Level 3:           oo  oo  oo  oo            8 leaves
```

All leaves lie at the last level:

\[
\boxed{L=2^h.}
\]

Total nodes are the geometric sum:

\[
\begin{aligned}
n&=1+2+4+\cdots+2^h\\
 &=2^{h+1}-1.
\end{aligned}
\]

Hence:

\[
\boxed{n=2L-1,\qquad
h=\log_2(n+1)-1=\log_2 L.}
\]

The logarithmic equalities here are **exact** because `n` and `L` take the special forms of a perfect tree. You cannot plug in an arbitrary `n` and conclude a tree with that many nodes is perfect.

### 6.1. Sample Value Table

| Height `h` (edges) | Levels | Leaves `L=2^h` | Nodes `n=2^{h+1}-1` |
| ---: | ---: | ---: | ---: |
| 0 | 1 | 1 | 1 |
| 1 | 2 | 2 | 3 |
| 2 | 3 | 4 | 7 |
| 3 | 4 | 8 | 15 |
| 4 | 5 | 16 | 31 |
| 5 | 6 | 32 | 63 |

Each time height increases by one edge, **leaf count doubles** and total nodes nearly double. That is why the height of an evenly branching tree only needs to grow logarithmically as node count grows very large.

## 7. Complete Binary Trees: Last Level Filled Left to Right

A **complete binary tree** has:

1. All levels **before the last** completely full.
2. Nodes on the last level filled **contiguously from left to right**, with no gap before an existing node.

A complete tree need not be perfect.

Example for `n=6`:

```text
           A
         /   \
        B     C
       / \   /
      D   E F

n=6, L=3 (D,E,F), h=2
```

Levels 0 and 1 are full; level 2 has three nodes in the three leftmost positions ⇒ **complete**. Yet `C` has only one child, so the tree is **not full**.

### 7.1. Node-Count Range by Height

For a complete tree of height `h>=0`, levels `0..h-1` are full, and the last level holds between 1 and `2^h` nodes.

Nodes on earlier levels:

\[
1+2+\cdots+2^{h-1}=2^h-1.
\]

Adding 1 to `2^h` nodes on the last level:

\[
\boxed{2^h\le n\le2^{h+1}-1.}
\]

Hence, for every non-empty complete tree:

\[
\boxed{h=\lfloor\log_2n\rfloor.}
\]

This is an **equality**, not merely a bound, because completeness packs the shape tightly from the top down.

### 7.2. Leaf Count of a Complete Tree

If nodes are numbered `1` through `n` in level order:

- The root has index `1`.
- Node at index `i` has left child `2i` and right child `2i+1` if those indices do not exceed `n`.
- A node has at least one child when `2i<= n`, i.e., `i<=floor(n/2)`.
- Nodes numbered `floor(n/2)+1` through `n` are **the leaves**.

Therefore:

\[
\boxed{L=n-\lfloor n/2\rfloor=\lceil n/2\rceil.}
\]

For example, `n=6` ⇒ `L=3`; `n=7` ⇒ `L=4`; `n=8` ⇒ `L=4`.

Note `L=ceil(n/2)` is a property of complete trees, not a general formula for all binary trees.

### 7.3. Why Are Heaps Based on Complete Trees?

A **binary heap** uses a complete binary tree structure to keep height `Θ(log n)` and allow array storage using indices `i,2i,2i+1`. Operations moving elements up or down a root–leaf path cross at most `h` edges and thus typically cost `O(log n)`.

However, **completeness** only governs shape and height; **heap-order** (parent having higher/lower priority than children) is a **separate invariant**.

## 8. Do Not Confuse Full, Perfect, Complete, and Balanced

Tree names are often mistranslated or conflated. Check **shape definitions**, rather than relying on the Vietnamese phrase "đầy đủ".

| Binary tree type | Key condition | Consequences for `n,h,L` |
| --- | --- | --- |
| **Arbitrary** | Each node at most 2 children | `h+1<= n<=2^{h+1}-1`; `L=n_2+1` |
| **Full / proper** | Each node has 0 or 2 children | `n=2L-1`; odd node count |
| **Perfect** | Full and all leaves at same level | `L=2^h`; `n=2^{h+1}-1` |
| **Complete** | Earlier levels full, last level filled left to right | `h=floor(log₂ n)`; `L=ceil(n/2)` |
| **Balanced** | Satisfies a **specific balance criterion** | Height depends on criterion; many guarantee `O(log n)` |

Relationships to remember:

- Every **perfect** tree is both **full** and **complete**.
- A **full** tree is not necessarily **complete**.
- A **complete** tree is not necessarily **full**.
- "**Balanced**" is not a single condition: AVL, red-black, and other structures have distinct invariants. You cannot deduce exact height without stating the criterion.

### 8.1. Brief Counterexamples

**Full but not complete:**

```text
      A
     / \
    B   C
       / \
      D   E
```

**Complete but not full:**

```text
      A
     / \
    B   C
   / \ /
  D  E F
```

**Arbitrary but not full:**

```text
      A
       \
        B
         \
          C
```

If a solution says "the tree has `n` nodes so its height is `log₂ n`", you must ask: **what kind of tree is it?** For an arbitrary tree, that is only the minimum possible height, not a guaranteed height.

## 9. Worked Examples by Hand: From Shape to Formulas

### 9.1. Example A — Single-Branch Binary Tree

```text
P
|
Q
|
R
|
S
```

- `n=4`, `L=1`, `h=3`.
- The general bound `h<= n-1` achieves equality.
- `n_2=0` so `L=n_2+1=1`.
- `h` is large despite only 4 nodes; path-following search can take up to 3 edges.

### 9.2. Example B — Three-Level Perfect Tree

```text
        8
       / \
      4  12
     / \ / \
    2  6 10 14
```

- `h=2` edges, `n=7`, `L=4`.
- `2^{h+1}-1=2^3-1=7`.
- `2^h=4` leaves.
- If values also follow BST rules, key search has maximum path length `h` edges.

### 9.3. Example C — Same Leaf Count, Different Height

```text
Tree P:                Tree Q:

      A                    A
     / \                  / \
    B   C                B   C
   / \ / \                  / \
  D  E F  G                D   E
                              / \
                             F   G
```

In both, `n=7` and `L=4`, and both are **full**.

- Tree P: `h=2`, perfect.
- Tree Q: `h=3`, not perfect.

Conclusion: **knowing `n` and `L`, even knowing the tree is full, still does not determine exact height**.

### 9.4. Example D — 10-Node Complete Tree

For a complete tree with `n=10`:

\[
h=\lfloor\log_2 10\rfloor=3,\qquad
L=\lceil10/2\rceil=5.
\]

Since `2^3=8<=10<=15=2^4-1`, the tree is 3 edges tall. Under 1-based level numbering, nodes at indices `6,7,8,9,10` are leaves. No need to draw the entire tree to compute the answer.

## 10. Python: Measuring Height, Counting Nodes, Counting Leaves

Implement algorithms that measure **directly from links** rather than inferring height from `n` with an inapplicable formula. A safe approach for potentially very deep trees is **breadth-first search** (*BFS*) with `deque`.

### 10.1. Binary Tree Implementation

```python
from __future__ import annotations

from collections import deque
from dataclasses import dataclass


@dataclass
class Node:
    value: int
    left: Node | None = None
    right: Node | None = None


def tree_stats(root: Node | None) -> tuple[int, int, int]:
    """Return (height_edges, nodes, leaves).

    Empty tree convention: (-1, 0, 0).
    Precondition: links actually form a tree,
    with no cycles and no node shared across branches.
    """
    if root is None:
        return -1, 0, 0

    queue = deque([(root, 0)])  # (node, depth in edges)
    height = 0
    nodes = 0
    leaves = 0

    while queue:
        node, depth = queue.popleft()
        nodes += 1
        height = max(height, depth)

        if node.left is None and node.right is None:
            leaves += 1

        if node.left is not None:
            queue.append((node.left, depth + 1))
        if node.right is not None:
            queue.append((node.right, depth + 1))

    return height, nodes, leaves


# 7-node perfect tree.
perfect = Node(
    8,
    Node(4, Node(2), Node(6)),
    Node(12, Node(10), Node(14)),
)
assert tree_stats(perfect) == (2, 7, 4)

# Complete but not full: 6 nodes.
complete = Node(
    8,
    Node(4, Node(2), Node(6)),
    Node(12, Node(10)),
)
assert tree_stats(complete) == (2, 6, 3)

# Straight-line tree: 4 nodes, 1 leaf.
chain = Node(1, Node(2, Node(3, Node(4))))
assert tree_stats(chain) == (3, 4, 1)

# Empty tree and single-node tree.
assert tree_stats(None) == (-1, 0, 0)
assert tree_stats(Node(99)) == (0, 1, 1)
```

For a valid tree of `n` nodes, each node is dequeued once and each child link is checked a constant number of times. Thus:

- **Time:** `O(n)`.
- **BFS auxiliary space:** `O(w)`, where `w` is the maximum width of a level (general upper bound `O(n)`).
- **Return value:** `(h,n,L)` with height measured in **edges**.

If the input contains a **cycle** or the same node object appears in two branches, it is no longer a true tree; the function above can miscount or fail to halt. Input validation is a separate problem, outside the proof of BFS on valid trees.

### 10.2. Counting Nodes per Level

BFS can directly observe `w_d`:

```python
def level_widths(root: Node | None) -> list[int]:
    if root is None:
        return []

    queue = deque([root])
    widths = []

    while queue:
        width = len(queue)
        widths.append(width)

        for _ in range(width):
            node = queue.popleft()
            if node.left is not None:
                queue.append(node.left)
            if node.right is not None:
                queue.append(node.right)

    return widths


assert level_widths(perfect) == [1, 2, 4]
assert level_widths(complete) == [1, 2, 3]
assert level_widths(chain) == [1, 1, 1, 1]
assert level_widths(None) == []
```

For any non-empty tree:

- `sum(level_widths(root)) == n`.
- `len(level_widths(root)) == h+1`.
- For binary trees, `widths[d] <= 2**d`.
- If levels have exact counts `1,2,4,...,2^h`, the tree is **perfect**.

### 10.3. Computing Height with Recursive DFS

Another more direct formulation:

```python
def height_edges(root: Node | None) -> int:
    if root is None:
        return -1
    return 1 + max(height_edges(root.left),
                   height_edges(root.right))


assert height_edges(perfect) == 2
assert height_edges(chain) == 3
assert height_edges(None) == -1
```

The algorithm visits each node once, so time is `O(n)`; call stack space is `O(h+1)` for a non-empty tree. On overly deep degenerate trees, Python can hit its recursion limit; BFS or explicit-stack iterative DFS is better suited then.

## 11. C++: Direct Measurement and Avoiding Convention Offsets

Measuring edge-based height via BFS is also used in C++. This example allocates nodes on the stack for demonstration; it avoids `new` or dynamic lifetime management.

```cpp
#include <algorithm>
#include <cassert>
#include <cstddef>
#include <queue>
#include <utility>

struct Node {
    int value;
    const Node* left;
    const Node* right;
};

struct Stats {
    int height;             // Edge count; empty tree = -1.
    std::size_t nodes;
    std::size_t leaves;
};

Stats measure(const Node* root) {
    if (root == nullptr) {
        return {-1, 0, 0};
    }

    std::queue<std::pair<const Node*, int>> pending;
    pending.push({root, 0});

    Stats result{0, 0, 0};
    while (!pending.empty()) {
        auto [node, depth] = pending.front();
        pending.pop();

        ++result.nodes;
        result.height = std::max(result.height, depth);
        if (node->left == nullptr && node->right == nullptr) {
            ++result.leaves;
        }

        if (node->left != nullptr) {
            pending.push({node->left, depth + 1});
        }
        if (node->right != nullptr) {
            pending.push({node->right, depth + 1});
        }
    }
    return result;
}

int main() {
    const Node d{4, nullptr, nullptr};
    const Node e{5, nullptr, nullptr};
    const Node f{6, nullptr, nullptr};
    const Node b{2, &d, &e};
    const Node c{3, &f, nullptr};
    const Node root{1, &b, &c};

    const Stats s = measure(&root);
    assert(s.height == 2);
    assert(s.nodes == 6);
    assert(s.leaves == 3);

    const Stats empty = measure(nullptr);
    assert(empty.height == -1);
    assert(empty.nodes == 0);
    assert(empty.leaves == 0);
}
```

**Precondition:** pointers reference nodes that remain alive throughout the measurement, with no cycles and no node shared across multiple branches. In real applications, node ownership may use `std::unique_ptr`, arena allocators, or other mechanisms to manage lifetimes.

## 12. Why Does Height Matter for Complexity?

Node count `n` reflects **data scale**, whereas height `h` reflects the **maximum number of links traversed along a root–leaf path**.

### 12.1. Searching in a BST

In a binary search tree (*BST*), searching for a key starts at the root and chooses left or right at each step by key comparison.

- **Search time:** commonly described as `O(h+1)` comparisons, or `O(h)` when `h>=1`.
- Tree of height `h=Θ(log n)` ⇒ `O(log n)` search.
- Degenerate tree of height `h=n-1` ⇒ `O(n)` search.

**Important:** a BST **does not balance automatically**. Inserting ascending keys into a standard BST without rebalancing can turn the tree into a straight line. AVL and red-black trees add invariants to keep height `O(log n)`, yet not every binary tree enjoys this bound.

### 12.2. Heaps on Complete Trees

A binary heap has complete shape, so `h=floor(log₂ n)`. Operations walking up or down a path (sift-up/sift-down) take `O(log n)`.

The heap-order property decides **where to swap**, while the complete property bounds **the maximum travel distance**. The two invariants serve two different purposes.

### 12.3. Full-Tree Traversal Does Not Cost Only `O(h)`

If the goal is counting all nodes, counting leaves, or visiting every value, following just one root–leaf path is impossible. With `n` nodes, all `n` nodes usually must be visited:

- **Full-tree DFS/BFS:** `O(n)` time.
- **Recursive DFS:** `O(h+1)` stack space for a non-empty tree.
- **BFS:** `O(w)` queue space, where `w` is maximum level width.

A straight-line tree has `h=n-1` yet `w=1`; a perfect tree has `h=Θ(log n)` and last-level width `w=Θ(n)`. Thus, tree shape impacts **both call depth and breadth-first memory**.

### 12.4. Comparison with Arrays and Linked Lists

- Dynamic arrays support `O(1)` indexed access without following a path from a root like trees.
- A straight-line singly linked list resembles a tree where each node has at most one child; height for `n` nodes is `n-1`.
- Balanced binary trees exploit branching to keep root–leaf paths short, trading off pointers and shape/order invariants.

Choose a structure based on the primary operation: indexed access, ordered key lookup, iterating over all elements, or branch updates.

## 13. Common Mistakes and Self-Check Strategies

| Mistake | Why is it wrong? | How to avoid |
| --- | --- | --- |
| Treating root as height 1 while using edge-based formulas | Off by one in every answer | State `h` in edges; single-node tree `h=0` |
| Applying `n=2^{h+1}-1` to any binary tree | Formula holds only for **perfect** trees | For arbitrary trees, use bound `n<=2^{h+1}-1` |
| Applying `L=(n+1)/2` to any tree | Requires **full** or matching constraint | Use `L=n_2+1` for arbitrary trees |
| Treating full and complete as identical | One forbids 1-child nodes; the other packs last level left | Check each definition |
| Thinking full is always balanced | A full tree can be heavily skewed | Analyze height separately |
| Thinking complete is always perfect | Last level need not be full | Perfect requires every level full |
| Writing `h=log₂ n` for an arbitrary tree | Degenerate trees have `h=n-1` | Use `Θ(log n)` only with a guaranteeing invariant |
| Forgetting the empty tree | Height function can fail or return wrong value | Specify `(-1,0,0)` clearly |
| Calling a one-child node a leaf | A leaf must have **0 children** | Check both left and right are empty |
| Using level count equal to `h` | Under edge convention, level count is `h+1` | Distinguish edges from nodes on a path |
| Claiming knowing `n` and `L` determines `h` | Multiple shapes share the same `n,L` | Remember the two 7-node full trees example |
| Calling a cyclic pointer graph a tree | Counting proofs and algorithms break down | Maintain acyclicity and unique parents |
| Forgetting branching limits when bounding leaves | With unbounded degree, `h=1` can have arbitrarily many leaves | State the max `b` children assumption |
| Confusing single-path cost with full-tree traversal | `O(h)` does not replace `O(n)` | Count how many nodes the problem must visit |

### 13.1. Pre-Formula Checklist

1. Is the tree empty or non-empty?
2. Is height measured in **edges** or **nodes**?
3. At most how many children per node, and are left/right distinguished?
4. Is the tree **arbitrary, full, perfect, complete**, or governed by a specific balance invariant?
5. Does the problem provide `n`, `L`, `h`, or ask for bounds?
6. Is an **exact value** needed or only an **upper/lower bound**?
7. Does the time claim apply to a **single path** or the **whole tree**?

## 14. Practice Exercises

**Exercise 1 — Conventions.** A tree's longest root-to-leaf path contains 6 nodes. What is its height in edges? If the tree has only a root, what are its heights under the two conventions?

**Exercise 2 — Node Bounds.** A binary tree has height `h=4`. What are the minimum and maximum possible node counts? Describe the shapes achieving both extremes.

**Exercise 3 — At Most 3 Children.** With `b=3` and `h=3`, what are the maximum node count and maximum leaf count? What changes if the root is allowed an unbounded number of children?

**Exercise 4 — Counting by Degree.** A non-empty binary tree has `n_2=8` two-child nodes and `n_1=5` one-child nodes. Compute leaf count `L` and total nodes `n`.

**Exercise 5 — Full Tree.** A full binary tree has `L=9` leaves. Compute `n` and `I`. What range can its height lie in?

**Exercise 6 — Perfect Tree.** A perfect binary tree has `h=5`. Compute `n`, `L`, nodes at depth 3, and number of levels.

**Exercise 7 — Complete Tree.** A complete binary tree has `n=10` nodes. Compute `h` and `L`; under 1-based level-order indexing, what are the indices of the leaves?

**Exercise 8 — Counterexamples.** Draw a binary tree that is **full but not complete**, and one that is **complete but not full**. For each, state `n,L,h`.

**Exercise 9 — Same Node Count.** Draw or describe two binary trees with `n=7` yet different heights. Show why `n` does not determine `h` without shape constraints.

**Exercise 10 — Checking Formulas.** For a binary tree with `n=12`, what is the maximum possible number of leaves? If it has `L=4` leaves, how many one-child nodes does it have?

**Exercise 11 — Cost.** Compare root-to-leaf search cost on a balanced BST (`h=Θ(log n)`) vs. a degenerate BST (`h=n-1`). When counting all nodes, can it take only `O(h)` time?

**Exercise 12 — Programming.** Write a function taking a binary tree root and returning `(h,n,L)` under the edge convention. Give outputs for empty, single-node, four-node line, and 7-node perfect trees. State time and space complexity.

<details>
<summary>Answer Hints</summary>

1. A 6-node path has 5 edges ⇒ `h=5`. A single-node tree has height 0 in edges, 1 in nodes.
2. Minimum `h+1=5` nodes (straight line); maximum `2^{h+1}-1=31` nodes (perfect).
3. Maximum nodes `1+3+9+27=40`, maximum leaves `3^3=27`. Without a child bound, for `h>=1` no finite upper bound exists in terms of `h` alone.
4. `L=n_2+1=9`; `n=n_0+n_1+n_2=9+5+8=22`.
5. Since full, `n=2L-1=17`; `I=L-1=8`. Bound `ceil(log₂ 9)=4<= h<= L-1=8`.
6. `L=2^5=32`, `n=2^6-1=63`, depth 3 has `2^3=8` nodes, 6 levels total.
7. `h=floor(log₂ 10)=3`, `L=ceil(10/2)=5`; leaves are indices `6,7,8,9,10`.
8. Full not complete: root has a left leaf, and a right internal node with two leaves ⇒ `n=5,L=3,h=2`. Complete not full: root has two children; left child has two leaves, right child has one left leaf ⇒ `n=6,L=3,h=2`.
9. A 7-node perfect tree has `h=2,L=4`; a 7-node line tree has `h=6,L=1`. Same `n` cannot determine `h`.
10. `L_{max}=floor((12+1)/2)=6`. If `L=4`, then `n=2L+n_1-1` gives `n_1=12-8+1=5`.
11. Balanced BST has `O(log n)` search path; degenerate BST can need `O(n)`. Counting all nodes inspects `n` nodes, taking `Θ(n)` in a full-traversal model.
12. Respective outputs: empty `(-1,0,0)`; single node `(0,1,1)`; four-node line `(3,4,1)`; 7-node perfect `(2,7,4)`. Full-tree BFS/DFS takes `O(n)` time; BFS uses `O(w)` space, recursive DFS uses `O(h+1)` stack.

</details>

## 15. Key Takeaways

**Height `h` measures maximum depth; node count `n` measures scale; leaf count `L` measures branch endpoints.** For every non-empty tree, `n>= h+1`. If each node has at most `b>=2` children, then `n<=(b^{h+1}-1)/(b-1)` and `L<= b^h`.

Specifically for binary trees, **`L=n_2+1`** always holds (leaves equal two-child nodes plus one). For **full** trees, `n=2L-1`; for **perfect** trees, `L=2^h` and `n=2^{h+1}-1`; for **complete** trees, `h=floor(log₂ n)` and `L=ceil(n/2)`. Stronger formulas hold only when **the corresponding shape conditions are verified**.

When analyzing algorithms, an operation **following one path** typically scales with `h`, whereas **traversing the entire tree** scales with `n`. Therefore, to tell whether a tree suits a problem, always check **shape invariants, height conventions, and worst cases**, rather than inferring performance from the name "tree" alone.
