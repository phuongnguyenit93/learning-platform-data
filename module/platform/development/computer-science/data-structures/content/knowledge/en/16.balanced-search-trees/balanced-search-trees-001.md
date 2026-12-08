# Height-Control Goals and Forms of Balance Invariants

A binary search tree (BST) allows each comparison to eliminate one branch. However, that efficiency depends on **tree height**. If a tree has one million nodes and a height of only about 20, search paths are very short; if the nodes are chained into a long path, a single search may have to traverse nearly one million nodes.

A **balanced search tree** maintains certain **structural invariants** so that height does not grow too rapidly relative to the number of nodes. The goal is typically to guarantee **O(log n)** height, allowing search, insertion, and deletion along a tree path to achieve O(log n) in the worst case. "Balanced" does not necessarily mean the two branches at every node must be strictly equal; each tree family chooses its own balance rule and uses operations such as rotations to restore that rule after updates.

This lesson belongs to the **Balanced Search Trees** chapter in the data structures module. We will distinguish height goals from each type of invariant: perfect/complete trees, AVL, Red–Black, size-balanced (weight-balanced), randomized trees, and B-trees. The key is understanding **which invariant is being maintained**, what height bound it gives us, and what cost must be paid to preserve it.

## Learning Objectives

After this lesson, you can:

- Explain why height determines the cost of a BST and why a skewed tree can degenerate to O(n).
- Compute the height lower bound of a binary tree with n nodes.
- Distinguish perfect, complete, and height-balanced trees.
- State the AVL, Red–Black, weight-balanced, treap, and B-tree invariants at the structural level.
- Explain the role of left/right rotations and why rotations preserve inorder order.
- Analyze trade-offs among tight height, number of rebalancings, metadata memory, and update complexity.
- Choose an appropriate tree family for a workload and its worst-case, expected, or I/O cost requirements.

## 1. Why Do We Need to Control Height?

In a BST, a search operation descends from the root along at most one branch at each level. If the height measured in **number of edges** is h, the path has at most h+1 nodes. Therefore:

\[
T_{\text{search}}=O(h+1).
\]

Insertion and deletion also typically begin by finding the relevant node or position, so path cost depends on h; afterward there may be additional structural update work.

Two extreme shapes:

~~~text
Nearly balanced tree:        Skewed tree:

          4                       1
        /   \                      \
       2     6                      2
      / \   / \                      \
     1   3 5   7                      3
                                       \
                                        4
                                         \
                                          ...
~~~

With n nodes:

- A balanced tree has h=O(log n).
- A tree skewed into a chain has h=n-1.

Thus, both are BSTs, yet search can be O(log n) or O(n). **A plain BST does not automatically guarantee logarithmic height**; insertion order can cause the tree to skew.

### The Goal Is Not "Every Node Looks the Same"

A balanced tree can have two branches of unequal height. What is needed is that **the skew is bounded tightly enough** so the longest path still has O(log n) levels. AVL requires a tighter bound than Red–Black; Red–Black allows a tree to be slightly more skewed for more flexible updates. Other tree families control branch sizes, randomness, or the number of keys per node.

## 2. Height Lower Bound of a Binary Tree

A binary tree of height h measured in edges has at most:

\[
1+2+4+\cdots+2^h=2^{h+1}-1
\]

nodes. Therefore, with n nodes:

\[
n\le 2^{h+1}-1
\quad\Longrightarrow\quad
h\ge \lceil\log_2(n+1)\rceil-1.
\]

This is the lower bound for **every binary tree**: no tree with n nodes can have a height lower than this bound. A perfect tree achieves this bound when n has the form `2^{h+1}-1`.

For example:

| Number of nodes n | Minimum possible height |
|---:|---:|
| 1 | 0 |
| 3 | 1 |
| 7 | 2 |
| 8 | 3 |
| 15 | 3 |
| 16 | 4 |
| 31 | 4 |

A balanced BST does not need to hit the exact minimum height for every n. It only needs to guarantee h=O(log n), meaning height does not exceed a constant times log n plus a constant.

## 3. Three Shape Concepts: Perfect, Complete, Balanced

The terms "perfect," "complete," and "balanced" are not synonymous.

### Perfect Binary Tree

- Every internal node has exactly two children.
- All leaves are at the same level.
- If height by edges is h, the number of nodes is exactly `2^{h+1}-1`.

~~~text
        4
      /   \
     2     6
    / \   / \
   1   3 5   7
~~~

A perfect tree has the maximum number of nodes at height h. It is very tightly balanced, but under arbitrary insertions/deletions, it is impossible to always keep a perfect shape without extensive reorganization.

### Complete Binary Tree

- Every level before the last level is completely filled.
- The last level may be incomplete, but nodes are filled **from left to right**, with no gaps before an existing node.

~~~text
        4
      /   \
     2     6
    / \   /
   1   3 5
~~~

A complete tree has height `floor(log2 n)` under the edge convention when n≥1. This shape suits an array-backed **binary heap**, though a heap also has its own priority-order invariant and is not inherently a BST.

### Height-Balanced Tree

This concept is broader. A condition may limit the height difference of the two subtrees at each node; AVL is the classic example with a limit of 1. A height-balanced tree **does not need** all leaves at the same depth, nor does its last level need to be filled left to right.

| Property | Perfect | Complete | AVL height-balanced |
|---|---|---|---|
| All leaves at same depth | Yes | Not necessarily | Not necessarily |
| Last level filled from left | Yes | Yes | Not required |
| Every node has two children or none | Yes | No | No |
| Height bound O(log n) | Yes | Yes | Yes |
| Supports arbitrary BST insert/delete via its own rules | Not primary goal | Not inherently | Yes |

## 4. AVL: Local Height-Difference Invariant

An **AVL** tree is a self-balancing BST. For each node u, define the balance factor:

\[
BF(u)=height(left(u))-height(right(u)).
\]

Using the convention that an empty tree has height -1 and a leaf has height 0, the AVL invariant requires:

\[
\boxed{|BF(u)|\le 1\quad\text{for every node }u.}
\]

For example, a node whose left subtree has height 2 and right subtree has height 1 has `BF=1`, which is still valid. If the difference is 2 or -2, the invariant is violated and rebalancing is needed.

### Why Does a Local Condition Yield Logarithmic Height?

Let `N(h)` be the minimum number of nodes in an AVL tree of height h. For a tree to have height h while still satisfying a maximum height difference of 1, the case with the fewest nodes has one subtree of height h-1 and the other of height h-2:

\[
N(h)=1+N(h-1)+N(h-2),
\]

with base values `N(-1)=0` (empty tree) and `N(0)=1` (one node). This is a Fibonacci-style recurrence; the minimum number of nodes grows exponentially with h. Therefore:

\[
h=O(\log n).
\]

AVL controls height quite tightly, so search paths are generally short. In return, after insertion/deletion, ancestors along the path back to the root must be checked and possibly rotated.

### Balance Factor Is Not Height

BF is only the **difference** between left and right heights, not absolute height. Two trees can both have BF equal to 0, yet one might have height 2 while the other has height 20 if the structure at lower levels differs. AVL algorithms must maintain height or an equivalent computation to update BF correctly.

## 5. Red–Black Tree: Color and Black-Height Invariants

A **Red–Black Tree** is also a self-balancing BST, but uses red/black colors and the number of black nodes along paths to bound height.

A standard set of rules includes:

1. Every node is **red** or **black**.
2. The root is black.
3. NIL/sentinel leaves are considered black.
4. A red node cannot have a red child (no two consecutive red nodes on a path from the root).
5. Every path from a node to its descendant NIL leaves has the same number of black nodes (the same **black-height**).

These rules do not require the two subtrees to have nearly equal height at **every node** as AVL does. However, they bound the overall tree height:

\[
h\le 2\log_2(n+1)
\]

under the standard convention and counting method for Red–Black Trees. Thus search, insertion, and deletion have worst-case O(log n) bounds.

### Intuition Behind the Height Bound

On any path from the root to a NIL leaf:

- There cannot be two consecutive red nodes.
- The number of red nodes does not exceed the number of black nodes (aside from consistent sentinel counting).
- Paths have the same black-height.

Hence the longest path cannot be more than roughly twice the length of a corresponding black path. On the other hand, a tree with black-height b must have at least roughly `2^b-1` nodes. Combining these two observations gives the logarithmic bound.

### Where Do AVL and Red–Black Differ?

| Aspect | AVL | Red–Black |
|---|---|---|
| Primary invariant | Left/right height difference ≤ 1 at every node | Color rules and black-height |
| Strictness of balance | Stricter | More flexible |
| Worst-case height | O(log n), tighter constant factor | O(log n), bound allows taller trees |
| Lookups | Often shorter paths | Still O(log n) |
| Insert/delete | May require height updates and rotations | May require recoloring and rotations |
| When to consider | Read/lookup-heavy workloads needing low height | Frequent updates needing worst-case balance |

These are design tendencies, not a guarantee that AVL is always faster or Red–Black always inserts faster in every implementation. Memory cost, cache behavior, key types, node allocation, and implementation details also matter.

## 6. Size-Balanced (Weight-Balanced) Trees

Instead of comparing the heights of two branches, a tree family can control the **number of nodes** in each subtree.

Let `size(u)` be the number of nodes in the subtree rooted at u. A weight-balanced rule may require that the sizes of two branches not differ beyond a specific ratio or threshold. For instance, one variant might bound the largest subtree to no more than a fixed fraction of the total size at the node.

The idea is: if one branch holds nearly all the nodes, search paths can become long; keeping branch sizes proportional yields logarithmic height.

**There is no single constant and single invariant named "weight-balanced tree" across all libraries.** Variants choose different thresholds, small-node handling, and rotation/rebuilding rules. When using a specific implementation, you must read that exact variant's invariant definition and height proof.

An advantage is that subtree sizes are useful for queries such as selecting an element by rank (*order statistics*), counting keys smaller than a given key, or splitting by count. In exchange, each node may have to store additional `size` metadata and update it during insertion, deletion, or rotation.

## 7. Treap: Combining BST Order and Heap Order via Random Priorities

A **Treap** combines two invariants:

- By **key**, the structure is a BST.
- By **priority**, the structure is a heap (min-heap or max-heap depending on convention).

Each node gets an independent random priority. Keys are inserted in BST order, and rotations are then used to restore the heap invariant on priority.

If priorities are drawn from a suitable random distribution without adversarial dependence, a treap has **expected O(log n)** height. However, the worst case is still O(n) if the priority order forms a chain; a treap's guarantee is probabilistic/expected rather than a deterministic worst-case bound like AVL/Red–Black.

Treaps typically have short algorithms and support split/merge conveniently. Keep in mind:

- Priority must be generated and stored stably for each node.
- Priority collisions need a deterministic tie-breaking rule.
- If priorities can be controlled or predicted by a user, the randomness assumption may no longer hold.
- Expected height is not a guarantee for every single run.

## 8. B-Tree: Balancing for Multi-Key Nodes

In external-memory storage, each read of a disk page or block costs far more than many comparisons in RAM. A **B-tree** uses nodes with **many keys and many children**, instead of only two children like a BST.

A B-tree of a given order/degree under a specific definition has rules on:

- Minimum/maximum number of keys in a node (aside from root exceptions).
- An internal node has a number of children tied to its key count, usually key count + 1.
- Keys in a node partition value ranges for its subtrees.
- All leaves reside at the same depth.

These occupancy rules give the tree wide branching and low height, typically tuned so each node fits in a page or block. Search has O(log_B n) levels for a typical fanout B, and each level has an in-node search cost depending on how keys are stored/sorted.

A B-tree is a **multi-way balanced search tree**, not a binary BST. B+ tree variants typically store data or record pointers at the leaf level and link leaves to support range scans; details depend on the design.

## 9. Left and Right Rotations: Changing Shape, Preserving Order

A **rotation** changes local links between a node, its child, and an intermediate subtree. The goal is to adjust height or restore a balance invariant without altering the inorder key sequence.

### Left Rotation

Before:

~~~text
        x
       / \
      A   y
         / \
        B   C
~~~

After left-rotating at x:

~~~text
          y
         / \
        x   C
       / \
      A   B
~~~

Key ranges satisfy:

\[
A < x < B < y < C.
\]

The inorder sequence before and after is:

\[
A,\ x,\ B,\ y,\ C.
\]

Right rotation is the symmetric operation.

### Illustrative Python Code

~~~python
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class AVLNode:
    key: int
    left: AVLNode | None = None
    right: AVLNode | None = None
    height: int = 0


def node_height(node: AVLNode | None) -> int:
    return -1 if node is None else node.height


def update_height(node: AVLNode) -> None:
    node.height = 1 + max(
        node_height(node.left),
        node_height(node.right),
    )


def rotate_left(x: AVLNode) -> AVLNode:
    y = x.right
    if y is None:
        raise ValueError("Left rotation requires a right child")

    middle = y.left
    y.left = x
    x.right = middle

    # Update the lower node first, then the new root.
    update_height(x)
    update_height(y)
    return y


def rotate_right(y: AVLNode) -> AVLNode:
    x = y.left
    if x is None:
        raise ValueError("Right rotation requires a left child")

    middle = x.right
    x.right = y
    y.left = middle

    update_height(y)
    update_height(x)
    return x


def inorder(node: AVLNode | None) -> list[int]:
    if node is None:
        return []
    return inorder(node.left) + [node.key] + inorder(node.right)


before = AVLNode(
    10,
    left=AVLNode(5),
    right=AVLNode(20, AVLNode(15), AVLNode(25)),
)
update_height(before.right)
update_height(before)

sequence_before = inorder(before)
after = rotate_left(before)

assert sequence_before == [5, 10, 15, 20, 25]
assert inorder(after) == sequence_before
assert after.key == 20
~~~

The rotation function above performs only **a single local transformation** and updates heights for the AVL example. It assumes the caller will attach the new root to the proper parent link or update the tree-wide root. This is **not yet** a complete AVL insert/delete implementation.

### Why Is Inorder Sequence Preserved?

Before left rotation, every key in A is less than x; every key in B lies between x and y; every key in C is greater than y. After rotation, the subtrees are reattached so those relationships still hold. Therefore the inorder sequence does not change and the BST invariant is preserved.

**Rotation alone does not guarantee a balanced tree.** AVL/Red–Black algorithms must choose the right rotations and update metadata/colors according to the violation state.

## 10. AVL Violation Patterns and Rotations

Let `BF(u)=h(left)-h(right)`. When inserting a node causes an ancestor to have BF equal to +2 or -2, AVL identifies one of four patterns:

| Case | Relative insertion path | Typical fix |
|---|---|---|
| **LL** | Into left subtree of left child | Right rotation at unbalanced node |
| **RR** | Into right subtree of right child | Left rotation at unbalanced node |
| **LR** | Into right subtree of left child | Left rotation at left child, then right rotation at node |
| **RL** | Into left subtree of right child | Right rotation at right child, then left rotation at node |

LL example:

~~~text
Before:
        30
       /
      20
     /
    10

After right rotation:
       20
      /  \
     10   30
~~~

LR example:

~~~text
Before:
        30
       /
      10
        \
         20

Step 1: left rotate at 10
        30
       /
      20
     /
    10

Step 2: right rotate at 30
       20
      /  \
     10   30
~~~

After insertion, heights change along the path from the new node back to the root. AVL updates heights and BFs at ancestors, rotating as needed. After deletion, rebalancing may have to continue at multiple ancestors along the way up.

## 11. Checking the AVL Invariant in a Single Traversal

A validator function can simultaneously:

- Verify BST ordering via range bounds.
- Compute actual subtree heights.
- Check the height difference at each node.

~~~python
def validate_avl(
    node: AVLNode | None,
    low: int | None = None,
    high: int | None = None,
) -> tuple[bool, int]:
    """Return (valid, height), using height=-1 for an empty tree."""
    if node is None:
        return True, -1

    if low is not None and node.key <= low:
        return False, -1
    if high is not None and node.key >= high:
        return False, -1

    left_ok, left_h = validate_avl(node.left, low, node.key)
    if not left_ok:
        return False, -1

    right_ok, right_h = validate_avl(node.right, node.key, high)
    if not right_ok:
        return False, -1

    actual_h = 1 + max(left_h, right_h)
    balanced = abs(left_h - right_h) <= 1
    stored_height_ok = node.height == actual_h

    return balanced and stored_height_ok, actual_h
~~~

For a valid tree, the function visits each node once, taking O(n) time and O(h) recursion stack. It also verifies that stored height metadata matches the actual height.

This is a **validator**, not a balance-maintenance operation. Calling a validator after every operation in a large system would cost O(n), not the standard O(log n) cost of AVL insert/search.

## 12. What Do Different Balance Invariants Guarantee?

| Tree family | Structural invariant | Height guarantee | Common update mechanism |
|---|---|---|---|
| Perfect | Every internal node has two children, leaves at same level | Minimum for corresponding node count | Not directly suitable for arbitrary updates |
| Complete | Levels full, last level filled left to right | O(log n) | Usually for heap/array, not arbitrary BST maps |
| AVL | Height difference between two subtrees at each node ≤ 1 | O(log n), quite tight | Update height/BF and rotate |
| Red–Black | Color rules, no red-red, equal black-height | ≤ 2 log2(n+1) under standard convention | Recolor and rotate |
| Weight-balanced | Subtree ratio/size per variant threshold | O(log n) when variant theorem applies | Update subtree size, rotate or rebuild |
| Treap | BST by key, heap by random priority | O(log n) expected | Rotate by priority |
| B-tree | Min/max keys/children per node, leaves at same depth | O(log_B n) levels | Split, merge, borrow/redistribute |

A useful balance invariant must achieve two things:

1. **Easy to check/update locally** on insertion/deletion.
2. **Derivable height bound** that is tight enough from the node count.

"Looks balanced" by eye is not a provable invariant. If you only fix a tree when it looks skewed without defining a threshold, you have no complexity guarantee.

## 13. Complexity: Search, Insertion, and Deletion

For a tree with h=O(log n):

- Search follows one path from root downward: O(log n).
- Insert finds a position and updates some nodes along the return path: O(log n) if the algorithm bounds update/rotation work appropriately.
- Delete finds the node, handles replacement, and updates balance: O(log n) in standard self-balancing trees.
- Inorder traversal visits every node: Θ(n), since returning all n keys cannot be faster than linear order.

| Operation | Plain BST | AVL | Red–Black |
|---|---:|---:|---:|
| Search | O(h), worst O(n) | O(log n) worst | O(log n) worst |
| Insert | O(h), worst O(n) | O(log n) worst | O(log n) worst |
| Delete | O(h) + update | O(log n) worst | O(log n) worst |
| Full-tree inorder | Θ(n) | Θ(n) | Θ(n) |
| Metadata memory/node | O(1) beyond basic links, depends on impl | May store height/BF | Usually stores color |
| Self-guarantees h=O(log n) | No | Yes | Yes |

The O(log n) bounds of AVL/Red–Black count the **entire tree operation** in the standard model, assuming O(1) key comparisons and bounded local update cost. If a comparator must read long strings of length L, comparison cost must be added; if allocation or I/O has separate costs, those must be factored in as well.

## 14. Choosing an Invariant by Workload

There is no single best balanced tree for every situation.

- **AVL:** consider when lookups are heavy and tight height is desired; must accept height updates and rebalancing.
- **Red–Black:** general-purpose choice when an ordered map/set with worst-case O(log n) and frequent updates is needed.
- **Weight-balanced:** useful when subtree sizes and rank-based queries matter, if a library offers a suitable variant.
- **Treap:** suitable when simple structure, split/merge, and expected guarantees are acceptable.
- **B-tree/B+ tree:** suitable for external storage, databases, and range queries over blocks/pages.
- **Complete heap:** suitable for retrieving the highest-priority element; does not replace a BST if arbitrary key search and ordered traversal are needed.

When choosing, ask:

1. Are key order and range queries needed?
2. Are **worst-case** bounds required, or is **expected** acceptable?
3. What is the read vs. insert/delete ratio?
4. Do nodes live in RAM or get read in pages/blocks?
5. Do extra metadata and allocation costs matter?
6. Is there a battle-tested library meeting the exact contract?

## 15. Common Pitfalls

1. **Equating balanced with perfect:** a balanced tree does not need all leaves at the same depth.
2. **Equating complete with AVL:** complete describes how the last level is filled; AVL bounds height difference at every node.
3. **Looking only at the root:** a tree whose root has equal-height branches can still contain a deeply skewed subtree below.
4. **Using BF=0 to conclude a subtree is small:** BF is only the difference of two heights, not absolute height.
5. **Confusing height and balance factor:** height is a single quantity; BF is the difference of two heights.
6. **Forgetting empty-tree/leaf conventions:** rotation formulas and validators easily suffer off-by-one errors.
7. **Assuming one rotation is always enough:** AVL has four cases LL/RR/LR/RL; the right rotation sequence must be chosen.
8. **Failing to reattach the new subtree root after rotating:** the caller must update the parent's link or the whole tree's root.
9. **Updating heights in the wrong order:** after rotation, update the lower node first, then the new root.
10. **Believing rotations change inorder order:** proper rotations preserve BST order.
11. **Assuming treaps have logarithmic worst-case:** standard guarantees are expected under random priority assumptions.
12. **Using one generic definition for every weight-balanced tree:** thresholds and rules depend on the variant.
13. **Confusing B-trees with BSTs:** B-trees are multi-way trees with occupancy and paging rules.
14. **Checking height only after insertion:** without maintaining the invariant after each update, one skew can slow subsequent operations.
15. **Forgetting comparator cost:** O(log n) comparisons does not mean O(log n) time if each comparison is expensive.
16. **Implementing a balanced tree for production without testing:** pointer, color, height, and deletion bugs easily break invariants.

## 16. Self-Check Exercises

**Question 1.** A binary tree has n=31 nodes. What is the minimum possible height under the edge-counting convention? What is the formula for the maximum number of nodes at height h?

**Question 2.** Distinguish a perfect tree from a complete tree. Can a 6-node tree with upper levels full and the last level filled left to right be complete? Can it be perfect?

**Question 3.** For AVL, if the left subtree has height 4 and the right subtree has height 2, what is BF under the left height minus right height convention? Does that node violate AVL?

**Question 4.** An AVL node has BF=+2 after insertion into the left subtree of its left child. Which rotation is used? What if insertion went into the right subtree of its left child?

**Question 5.** Why does AVL have O(log n) height even though it does not require the two subtrees to have the same height?

**Question 6.** State at least three Red–Black invariants and explain intuitively why they bound height.

**Question 7.** Which BST invariant and which heap invariant does a treap combine? Is its height guarantee worst-case or expected?

**Question 8.** Why are B-trees better suited to page/block-based storage than binary BSTs in many database systems?

**Question 9.** After a left rotation at x, does the inorder sequence change? Explain using key ranges A, x, B, y, C.

**Question 10.** Why does the AVL validator function in this lesson take O(n) time even though AVL search/insert/delete can be O(log n)?

**Question 11.** One workload is read-heavy with rare updates and needs short search paths; another workload is update-heavy and needs a worst-case O(log n) ordered map. Which tree families are worth considering and why?

**Question 12.** A tree has 1,000,000 nodes yet h=999,999. Why can it not be called a balanced search tree just because it still satisfies the BST invariant?

### Answer Hints

1. \(h\ge\lceil\log_2(32)\rceil-1=5-1=4\). The maximum number of nodes at height h is \(2^{h+1}-1\).
2. Complete: levels before the last are full, last level filled left to right. With 6 nodes, it can be complete; not perfect because perfect requires node count of the form \(2^{h+1}-1\), such as 7 at h=2.
3. BF=4-2=**+2**, violating \(|BF|\le1\).
4. **LL:** right rotation at the unbalanced node. **LR:** left rotation at the left child, then right rotation at the unbalanced node.
5. The minimum-node recurrence \(N(h)=1+N(h-1)+N(h-2)\) grows exponentially like Fibonacci; hence height grows logarithmically in n.
6. Examples: black root; no two consecutive red nodes; all paths from a node to NIL leaves have the same black-height; NIL is black. Paths have equal black-height and reds cannot be adjacent, so the longest path is bounded by roughly twice the number of black nodes.
7. BST by key, heap by priority. Height is **expected** O(log n) if priorities are suitably random; worst-case is still O(n).
8. Multi-key/multi-child nodes have high fanout, reducing the number of levels and page reads; B-trees also maintain occupancy and equal leaf depth.
9. No. Both before and after have inorder sequence A, x, B, y, C; rotation only changes links to keep key ranges valid.
10. The validator must visit every node to verify order, height, and BF, so Θ(n). Search/insert/delete only traverse an O(log n) path and update a subset of nodes along it.
11. Read-heavy workloads may consider AVL for tighter height; frequent updates with a worst-case ordered map may consider Red–Black. Actual results still depend on the library and workload.
12. The BST invariant only guarantees key ordering, not bounded height. That tree is essentially a linked list with O(n) operations, so it fails the balance goal.

## Takeaways

The goal of a balanced search tree is to **control height relative to node count**, typically guaranteeing \(h=O(\log n)\) so path-based search/insert/delete have worst-case O(log n) bounds. Branches do not all need to be strictly equal; what is needed is a structural invariant strong enough to prove a height bound.

**AVL** bounds the height difference of two subtrees at each node; **Red–Black** uses color rules and black-height; **weight-balanced** controls branch sizes per variant; **treap** combines BST with random-priority heap for expected guarantees; **B-tree** uses multiple keys/children and occupancy to reduce levels in block storage. Perfect/complete trees describe specific shapes and are not synonymous with every balanced BST family.

**Left/right rotations** change local links while preserving inorder order, helping restore invariants when used by the right algorithm. When choosing a structure, determine whether you need worst-case or expected bounds, the read/update ratio, order queries, metadata memory, and I/O cost; the label "balanced" only has meaning when we know exactly **which invariant is being maintained**.
