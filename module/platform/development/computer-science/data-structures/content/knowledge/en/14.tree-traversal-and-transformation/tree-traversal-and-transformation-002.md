# Level-Order Traversal Using a Queue

A tree can store a directory hierarchy, a permissions chart, or the sections of a lesson via parent–child relationships. When you need to inspect **the root node first, then all nodes at depth 1, then depth 2, ...**, the natural order is **level-order traversal**. The standard technique is **Breadth-First Search (BFS)** with a **FIFO queue**: whichever node enters first is dequeued and processed first.

Unlike depth-first traversals such as preorder, inorder, or postorder, level-order traversal prioritizes **smaller depth before greater depth**. As a result, it is convenient for computing height, counting nodes per level, finding the closest leaf to the root, processing UI hierarchies level by level, or transforming a tree while preserving boundaries between levels.

This lesson belongs to the **Tree Traversal and Transformation** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds a foundation in data structures across **arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs**, examining invariants, operations, and time/space complexity to select the right structure. The focus of this lesson is **traversing a tree top-down using a queue**, proving correctness, analyzing cost, and using level-grouped results.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **level-order traversal**, **depth-first search (DFS)**, and preorder/inorder/postorder sequences.
2. Trace a FIFO queue step by step while traversing a binary tree.
3. Implement `level_order(root)` in Python using `collections.deque`.
4. Use `level_size = len(queue)` to group results by level without storing a `depth` field inside every node.
5. State the invariant: the queue holds **discovered but unprocessed nodes**, ordered from shallower to deeper levels.
6. Prove that traversing an n-node tree takes **O(n) time** and at most **O(W) auxiliary memory**, where W is the maximum width of any level (excluding output storage).
7. Handle empty trees, single-node trees, skewed trees, and trees with duplicate node values.
8. Apply level-order traversal to compute height, count nodes per level, find the nearest leaf to the root, and perform a simple tree transformation.
9. Recognize when a structure is no longer a valid tree and requires tracking visited nodes like graph BFS.

## 2. "Level" and "Depth" in a Tree

### 2.1. Rooted Tree Model

A finite **rooted tree** has one root node. Except for the root, every node has **exactly one parent**; from the root there is a unique path to every node. There are no cycles, and no child node is shared by two parents in the standard tree model.

For a **binary tree**, a node has at most two child links called `left` and `right`. A missing child link is represented by `None` in the Python examples.

Consider the tree:

~~~text
                 A
               /   \
              B     C
             / \     \
            D   E     F
               /
              G
~~~

Definitions:

- The **depth** of root A is **0**, equal to the number of edges on the path from the root to the node.
- Each direct child of a node at depth d has depth **d + 1**.
- **Level 0**: A.
- **Level 1**: B, C.
- **Level 2**: D, E, F.
- **Level 3**: G.

Thus the level-order traversal sequence, under the **left-before-right** convention, is:

~~~text
A, B, C, D, E, F, G
~~~

If results need to be grouped by level:

~~~python
[
    ["A"],
    ["B", "C"],
    ["D", "E", "F"],
    ["G"],
]
~~~

In this document, **depth** counts **edges** from the root; when referring to **number of levels** or **height measured by number of nodes on the longest path**, the tree above has 4 levels. Two height conventions are common (counting edges vs. counting nodes), so each function should clearly document its unit.

### 2.2. Level-Order Is Not Value Order

A tree containing values `[9,2,8,1]` is not required to emit them in numerical order. BFS cares only about **position in the tree structure**:

~~~text
       9
      / \
     2   8
    /
   1

Level-order: [9, 2, 8, 1]
Not [1, 2, 8, 9].
~~~

Nor is it the result of heap sort or a self-sorting traversal. Even if the tree is a **binary search tree (BST)**, level-order traversal still visits the root first; inorder is what typically produces non-decreasing key order on a valid BST.

### 2.3. Order Within the Same Level

Order **between levels** is determined by depth; order **within the same level** depends on the child-enqueueing convention. On the binary tree above:

- Enqueueing **left then right** yields `["B","C"]` and `["D","E","F"]`.
- Enqueueing **right then left** produces a different order within each level, reflecting the chosen child order.

Saying "level-order" alone is not enough to uniquely determine the sequence if a tree's children are unordered. In binary trees, left-to-right is the commonly expected convention and should be applied consistently.

## 3. Why Does a FIFO Queue Produce Level Order?

### 3.1. Two Key Operations

A **Queue** is a FIFO (*First In, First Out*) abstract data type: first in, first out. Its two primary operations are:

- `enqueue(node)`: add a node to the **back of the queue**.
- `dequeue()`: remove the node at the **front of the queue** for processing.

In Python, `collections.deque` supports:

~~~python
from collections import deque

q = deque()
q.append("A")       # enqueue on the right
q.append("B")
assert q.popleft() == "A"  # dequeue from the left
assert q.popleft() == "B"
~~~

For a tree, the rule is simple:

1. Enqueue the root node.
2. Dequeue the front node and process it.
3. Enqueue valid children of the processed node in the chosen order.
4. Repeat until the queue is empty.

~~~text
Step processing a node u:

queue before: [u, ..., waiting nodes]
dequeue u
process u
enqueue u.left if it exists
enqueue u.right if it exists

queue after:  [..., u.left, u.right]
              (new children at the BACK)
~~~

Nodes already in the queue are processed **before** the newly added children. Hence, the traversal cannot "jump down" to the next level while discovered nodes on the current level are still waiting.

### 3.2. What Happens If You Replace the Queue with a Stack?

A **Stack** follows LIFO: last in, first out. If you push children onto a stack, a newly added child can be processed **immediately before** waiting nodes on the same level. That is the **DFS** approach, which does not guarantee level order.

~~~text
Tree:
       A
      / \
     B   C
    /
   D

BFS left-first (queue): A, B, C, D

DFS preorder left-first: A, B, D, C
~~~

Both can visit every node, but their **processing orders** differ. Choosing a queue vs. a stack is therefore choosing **operational semantics**, not merely picking a container library.

## 4. Level-Order BFS Algorithm on a Binary Tree

### 4.1. Pseudocode

~~~text
LEVEL_ORDER(root):
    if root is null:
        return []

    queue = FIFO containing root
    result = []

    while queue is not empty:
        node = dequeue front of queue
        append node.value to result

        if node.left exists:
            enqueue node.left at back of queue
        if node.right exists:
            enqueue node.right at back of queue

    return result
~~~

In this basic form, we **do not need** a `visited` variable, because the input is assumed to be a **proper tree**: every non-root node has exactly one parent, with no cycles and no shared nodes. Each node is discovered exactly once via its parent's link.

### 4.2. Complete Python Implementation

Using a simple node class, `dataclass`, and `deque`. Example runs on Python 3.10+:

~~~python
from collections import deque
from dataclasses import dataclass


@dataclass(eq=False, slots=True)
class TreeNode:
    value: str
    left: "TreeNode | None" = None
    right: "TreeNode | None" = None


def level_order(root):
    """Return values in level order, from left to right."""
    if root is None:
        return []

    queue = deque([root])
    result = []

    while queue:
        node = queue.popleft()
        result.append(node.value)

        if node.left is not None:
            queue.append(node.left)

        if node.right is not None:
            queue.append(node.right)

    return result


#          A
#        /   \
#       B     C
#      / \     \
#     D   E     F
#        /
#       G
root = TreeNode(
    "A",
    left=TreeNode(
        "B",
        left=TreeNode("D"),
        right=TreeNode("E", left=TreeNode("G")),
    ),
    right=TreeNode("C", right=TreeNode("F")),
)

assert level_order(root) == ["A", "B", "C", "D", "E", "F", "G"]
assert level_order(None) == []
assert level_order(TreeNode("X")) == ["X"]
~~~

Points to remember:

- The queue stores **node references**, not just `value`; references are needed to read `left` and `right`.
- `while queue` ends when **no discovered-but-unprocessed nodes remain**.
- Each node is added only when reading a valid child link.
- `node.left is not None` checks **child node existence**. Data values like `0`, `False`, `""`, or `None` inside `node.value` (if allowed by the application) **do not mean the node does not exist**.
- `deque.popleft()` is an efficient front removal; avoid `list.pop(0)` for a queue that frequently pops from the front.

## 5. Step-by-Step Trace with Queue State

Revisit the tree:

~~~text
                 A
               /   \
              B     C
             / \     \
            D   E     F
               /
              G
~~~

Initially the queue holds the root:

~~~text
queue = [A]
result = []
~~~

Stepping through each iteration; in the table, the **front of the queue is on the left**:

| Step | Dequeued node | Enqueued children | Queue after operation | Result |
| ---: | --- | --- | --- | --- |
| 0 | — | Root A | `[A]` | `[]` |
| 1 | A | B, C | `[B,C]` | `[A]` |
| 2 | B | D, E | `[C,D,E]` | `[A,B]` |
| 3 | C | F | `[D,E,F]` | `[A,B,C]` |
| 4 | D | None | `[E,F]` | `[A,B,C,D]` |
| 5 | E | G | `[F,G]` | `[A,B,C,D,E]` |
| 6 | F | None | `[G]` | `[A,B,C,D,E,F]` |
| 7 | G | None | `[]` | `[A,B,C,D,E,F,G]` |

We observe:

- Root A is dequeued first.
- Both B and C at level 1 are dequeued before D, E, and F of level 2.
- Node G at level 3 is added when processing E, but is only dequeued **after** F because F was already waiting earlier.
- Processing order is governed by **FIFO** and **child-enqueueing order**, not by node character values.

### 5.1. Observing That the Queue Can Span Two Levels

At step 2, after dequeuing B, the queue is `[C,D,E]`: C belongs to level 1, while D and E belong to level 2. The queue **does not always hold only a single level**; it can contain **the remainder of the current level** and **part or all of the next level**.

This matters when computing **memory in terms of tree width** and when writing algorithms that **return results per level**. You cannot take all items currently in the queue at an arbitrary moment and assume they are all on the same level.

## 6. Returning a Separate List for Each Level

Many problems do not just want the flat sequence `[A,B,C,D,E,F,G]`, but want to know **which nodes belong to the same level**. Two approaches are common:

- Store `depth` alongside each node in the queue.
- Or, at the **start of each outer loop iteration**, snapshot `level_size = len(queue)`. Then the items **already in the queue at the start of the iteration** are precisely the unprocessed nodes of the current level.

### 6.1. Using `level_size`

~~~python
from collections import deque


def levels(root):
    """Return a list of levels; the root is level 0."""
    if root is None:
        return []

    queue = deque([root])
    result = []

    while queue:
        level_size = len(queue)  # Snapshot once at the START of the iteration.
        current_level = []

        for _ in range(level_size):
            node = queue.popleft()
            current_level.append(node.value)

            if node.left is not None:
                queue.append(node.left)

            if node.right is not None:
                queue.append(node.right)

        result.append(current_level)

    return result


assert levels(root) == [
    ["A"],
    ["B", "C"],
    ["D", "E", "F"],
    ["G"],
]
assert levels(None) == []
~~~

### 6.2. Why Snapshot Size at the Start of the Iteration?

Suppose the queue at the start of an iteration is `[B,C]`, meaning two level-1 nodes remain. When dequeuing B, we enqueue D and E:

~~~text
Start of loop:     [B,C]       level_size = 2
Process B:         [C,D,E]
Process C:         [D,E,F]
End of 2 turns:    [D,E,F]     -> level 2 waits for next iteration
~~~

The `for` loop runs **exactly two iterations** because `level_size` is fixed. Nodes D, E, and F are appended to the **back of the queue** and **are not dequeued during level 1's iteration**.

If you accidentally wrote an inner `while queue` loop to "drain the queue for this level," newly enqueued children would be processed immediately, and level boundaries would vanish.

### 6.3. Attaching `depth` Directly

When an application needs `(node, depth)` pairs, we can store them in the queue:

~~~python
from collections import deque


def values_with_depth(root):
    if root is None:
        return []

    queue = deque([(root, 0)])
    result = []

    while queue:
        node, depth = queue.popleft()
        result.append((node.value, depth))

        if node.left is not None:
            queue.append((node.left, depth + 1))

        if node.right is not None:
            queue.append((node.right, depth + 1))

    return result


assert values_with_depth(root) == [
    ("A", 0),
    ("B", 1),
    ("C", 1),
    ("D", 2),
    ("E", 2),
    ("F", 2),
    ("G", 3),
]
~~~

Both approaches are correct. Use `level_size` when you need **each level as a group**; use `(node, depth)` pairs when you need each individual node's depth without necessarily constructing per-level lists.

## 7. Invariants and Correctness Proof

### 7.1. Queue Invariant

At the start of each node-processing iteration in basic BFS, **the queue contains exactly the nodes discovered so far that have not yet been processed**, ordered by:

1. **Non-decreasing depth** from the front to the back of the queue.
2. **Consistent left-to-right order** among nodes on the same level, according to the child-enqueueing order.

The root node is enqueued first at depth 0, so the invariant holds at initialization.

Assume the invariant holds before dequeuing a node u at depth d. Because u is at the front of the queue, no node of depth less than d remains waiting to be processed. Nodes waiting behind u may have depth d or d+1. When u's children are enqueued, they all have depth d+1 and are placed at the **back** of the queue. Hence no deeper node can jump ahead of a shallower waiting node. Enqueueing left before right preserves the required order within the same level.

The invariant is maintained after every iteration.

### 7.2. Why Is Each Node Processed Exactly Once?

We assume the input is a **valid finite tree**:

- The root provides one starting position.
- Every other node has exactly one parent.
- There are no cycles or links to a node already reachable through another parent.

Therefore, each node is enqueued **exactly once** when its parent is processed, and dequeued **exactly once** afterward. The algorithm never misses any node reachable from the root because every valid child link is placed in the queue.

Once all nodes are processed and no children remain waiting, the queue is empty and the loop terminates.

### 7.3. Layer-by-Layer Proof

We can prove this by induction on depth:

- **Level 0:** the initial queue contains only the root, so the root is processed before every other node.
- **Assume** all levels up to d are processed in the required order. While level-d nodes are processed, their level-(d+1) children are enqueued in left-to-right order.
- By FIFO, level-(d+1) nodes are only dequeued after any remaining level-d nodes; they also precede any level-(d+2) children enqueued later.

Thus the algorithm processes **level 0, level 1, level 2, ...** in exact order.

### 7.4. Stronger Invariant for Level Grouping

At the start of **each `while` iteration** of `levels`, the queue holds exactly the pending nodes of **a single level**. `level_size` snapshots that node count. After processing exactly `level_size` nodes, all of their children (the next level) remain in the queue; thus the invariant is preserved for the next iteration.

This is why using `len(queue)` is simple yet sufficient, without needing a `None` marker to delimit levels.

## 8. Complexity: O(n) Time, O(W) Auxiliary Memory

### 8.1. Total Time O(n)

Let n be the number of nodes in a valid binary tree. Each node:

- Is enqueued **once**.
- Is dequeued **once**.
- Has its value read and at most two child links checked.
- Is never re-traversed just to find its level.

With `collections.deque`, `append` and `popleft` at the two ends cost O(1) in the container operation model. Thus:

\[
T(n) = \Theta(n)
\]

to visit all n nodes and output n values, treating reading a value / appending a reference to a list as constant cost. When the tree is empty, the function returns immediately in O(1).

For `levels`, snapshotting `len(queue)` each level is O(1) and does not revisit any node; total time remains **O(n)**.

### 8.2. Queue Memory Depends on Tree Width

Let `W` be the **maximum number of nodes at any level**:

\[
W = \max_d |\mathrm{level}(d)|.
\]

During BFS, the queue can contain the **remaining nodes of level d** and **discovered nodes of level d+1**. Since neither level has more than W nodes, the queue size is at most **2W** by a simple bound:

\[
\mathrm{maxQueueSize}=O(W).
\]

This is the **auxiliary memory of the algorithm** for the queue. If you return a list of all n values, the result list also takes **O(n)**. With level grouping, all sublists in the output together hold n values, so O(n) for output.

**Do not claim the queue always holds only one level**, because as seen in the trace it can span two levels; O(W) is the tight asymptotic bound for finite trees.

### 8.3. Skewed Trees vs. Near-Complete Trees

~~~text
Skewed tree (W = 1):            Wide balanced tree:

A                                 A
 \                               / \
  B                             B   C
   \                           / \ / \
    C                         D  E F  G
     \
      D
~~~

- **Skewed tree**: each level has only one node, so W=1; BFS uses O(1) queue size and O(n) time.
- **Full / near-complete balanced binary tree**: the last level can contain Θ(n) nodes; BFS uses **Θ(n) queue memory** in the worst case, even though height is only O(log n).

Therefore, **O(W)** is a sharper description of queue memory than simply saying "O(n) memory." In the worst case W can be Θ(n), so O(n) remains a valid upper bound.

### 8.4. Watch Out for Python `list.pop(0)`

If you write:

~~~python
# Correct behavior, but suboptimal implementation.
queue = [root]

while queue:
    node = queue.pop(0)  # Can cost O(len(queue)).
    # Process and append children...
~~~

`list.pop(0)` must shift all subsequent references left in Python's dynamic array. When the queue has width Θ(n) and many front pops occur, total cost can reach **Θ(n²)** on sufficiently wide trees.

`collections.deque.popleft()` is the right choice to preserve efficient FIFO behavior. Do not confuse a BFS algorithm **having O(n) dequeues** with guaranteeing that **every queue representation** executes each dequeue in O(1).

## 9. Edge Cases and Tree Shapes

### 9.1. Empty Tree

~~~python
assert level_order(None) == []
assert levels(None) == []
~~~

When `root is None`, there is no node to enqueue. Returning `[]` avoids accessing `root.left` on `None`.

### 9.2. Single-Node Tree

~~~python
single = TreeNode("only")

assert level_order(single) == ["only"]
assert levels(single) == [["only"]]
~~~

The queue starts with one node, and after dequeuing it there are no new children; the queue becomes empty and the loop stops.

### 9.3. Left-Skewed or Right-Skewed Tree

~~~python
chain = TreeNode(
    "A",
    left=TreeNode(
        "B",
        left=TreeNode("C"),
    ),
)

assert level_order(chain) == ["A", "B", "C"]
assert levels(chain) == [["A"], ["B"], ["C"]]
~~~

When every node has at most one child, level-order traversal can match preorder, but **that is due to the specific tree shape**, not because BFS and DFS are the same algorithm.

### 9.4. Nodes with Only a Right Child

~~~python
right_only = TreeNode("A", right=TreeNode("B"))

assert level_order(right_only) == ["A", "B"]
~~~

Never assume "if there is a right child, there must be a left child." Check **each child independently**.

### 9.5. Duplicate Values and `None` Values

~~~python
repeated = TreeNode(
    "X",
    left=TreeNode("X"),
    right=TreeNode("X"),
)

assert level_order(repeated) == ["X", "X", "X"]
~~~

Three nodes with the same `value` are still **three distinct nodes**. Never use a value set to deduplicate while traversing a valid tree.

If a node's `value` is allowed to be `None`, `TreeNode(None)` still exists, unlike a **`None` child reference** indicating no node. A proper implementation checks `node.left is not None`, rather than comparing `node.left.value` against a data sentinel.

## 10. Application 1: Computing Height by Level Count

Under the convention **height as the number of nodes on the longest path**:

- An empty tree has height 0.
- A single-node tree has height 1.
- The sample tree has four levels, so height 4.

We do not need to store all values of each level—just count the level-processing iterations:

~~~python
from collections import deque


def height_in_nodes(root):
    if root is None:
        return 0

    queue = deque([root])
    height = 0

    while queue:
        count = len(queue)

        for _ in range(count):
            node = queue.popleft()

            if node.left is not None:
                queue.append(node.left)
            if node.right is not None:
                queue.append(node.right)

        height += 1

    return height


assert height_in_nodes(root) == 4
assert height_in_nodes(TreeNode("X")) == 1
assert height_in_nodes(None) == 0
~~~

For **height measured in edges**, a common convention defines a single-node tree as height 0 and an empty tree as height −1. Under that convention, you could take `height_in_nodes(root) - 1`, provided the problem statement and empty-tree handling are documented clearly.

**Complexity:** O(n) time since every node is visited; O(W) auxiliary queue memory; no need to store an n-element output array.

## 11. Application 2: Node Count per Level and Maximum Width

We can count each level to inspect the shape of the tree:

~~~python
from collections import deque


def level_counts(root):
    if root is None:
        return []

    queue = deque([root])
    counts = []

    while queue:
        count = len(queue)
        counts.append(count)

        for _ in range(count):
            node = queue.popleft()

            if node.left is not None:
                queue.append(node.left)
            if node.right is not None:
                queue.append(node.right)

    return counts


assert level_counts(root) == [1, 2, 3, 1]
assert max(level_counts(root)) == 3
~~~

In the sample tree, the **maximum width in number of nodes on a level** is 3, corresponding to level `D,E,F`.

Watch out for an easily confused term: some "maximum width of binary tree" problems define **width including null positions between the leftmost and rightmost nodes according to complete-tree indexing**, rather than counting actual nodes. In that case, `len(queue)` does not yield the answer under that extended definition. You must track each node's **position index** to measure the span, and normalize indices per level to avoid unnecessary integer growth.

### 11.1. Position Indices for Width with Gaps

Indexing a binary tree like a complete-tree array:

- The root has index 0.
- The left child of index p has index `2*p+1`.
- The right child has index `2*p+2`.

At each level, the width by **position span** is `last_index - first_index + 1`, including empty positions in between. If a problem asks only for the **number of real nodes**, counting via `level_counts` suffices; do not apply the indexing formula to the wrong definition.

## 12. Application 3: Finding the Nearest Leaf to the Root

A **leaf** in a binary tree is a node that has neither a left child nor a right child. Because BFS processes from smaller depth to larger depth, the **first leaf dequeued** is guaranteed to be a leaf at minimum depth.

To return the **minimum depth measured in number of nodes** on the path from root to leaf (a lone root has minimum depth 1):

~~~python
from collections import deque


def min_depth_in_nodes(root):
    if root is None:
        return 0

    queue = deque([(root, 1)])

    while queue:
        node, depth = queue.popleft()

        if node.left is None and node.right is None:
            return depth

        if node.left is not None:
            queue.append((node.left, depth + 1))
        if node.right is not None:
            queue.append((node.right, depth + 1))


assert min_depth_in_nodes(root) == 3
assert min_depth_in_nodes(TreeNode("X")) == 1
assert min_depth_in_nodes(None) == 0
~~~

In the sample tree, leaves D and F are at edge depth 2, meaning **three nodes on the root-to-leaf path**. Leaf G is deeper, so it is not the answer.

**Key advantage:** this problem can terminate **as soon as the first leaf is encountered**, without traversing the entire tree. Worst-case time is still O(n), but in practice it can be much less when a leaf is near the root.

Beware of a common bug: seeing `node.left is None` and concluding the node is a leaf even though it still has `node.right`. You must check that **both children are None**.

## 13. Application 4: Performing a Tree Transformation via BFS

The **Tree Traversal and Transformation** chapter does not stop at reading nodes. The same BFS framework can **update every node**, provided the update preserves structural integrity and does not violate the queue's assumptions.

An easy-to-verify example is **mirroring/inverting a binary tree**: at every node, swap `left` and `right`.

### 13.1. Illustration

~~~text
Before:                 After mirroring:

      A                       A
     / \                     / \
    B   C                   C   B
   / \   \                 /   / \
  D   E   F               F   E   D
     /                         \
    G                           G
~~~

After the transformation, if you continue traversing left-before-right, the level-order sequence changes accordingly to reflect the new structure.

### 13.2. Iterative Implementation Using a Queue

~~~python
from collections import deque


def invert_tree(root):
    """Mirror the tree in place, then return root."""
    if root is None:
        return None

    queue = deque([root])

    while queue:
        node = queue.popleft()

        # Swap the two links of the current node.
        node.left, node.right = node.right, node.left

        # Enqueue according to the NEW structure after swapping.
        if node.left is not None:
            queue.append(node.left)
        if node.right is not None:
            queue.append(node.right)

    return root


copy_root = TreeNode(
    "A",
    left=TreeNode(
        "B",
        left=TreeNode("D"),
        right=TreeNode("E", left=TreeNode("G")),
    ),
    right=TreeNode("C", right=TreeNode("F")),
)

invert_tree(copy_root)

assert level_order(copy_root) == [
    "A", "C", "B", "F", "E", "D", "G"
]

# Inverting twice restores the original structure.
invert_tree(copy_root)
assert level_order(copy_root) == [
    "A", "B", "C", "D", "E", "F", "G"
]
~~~

**Notes on mutation:**

- `invert_tree` **modifies the original tree in place** rather than creating an independent tree.
- The processing order of nodes in BFS may change when swapping left/right links, but **every node is still processed exactly once** if the initial input is a valid binary tree.
- Avoid modifying parent–child relationships with complex logic while traversing with a queue if the operation could create cycles, detach nodes, place the same node under multiple parents, or make children unreachable.
- When an immutable new tree version is needed, design a transformation that **creates new nodes** or uses an appropriate copying mechanism instead of this in-place version.

### 13.3. Level-Order Transformation Does Not Mean Finish Traversing Before Modifying

Some requirements read like "recolor all nodes at level 2" or "sum the values of nodes on the same level and then update them." If updating values while summing would cause subsequent steps to observe modified values, you must **separate the read phase and write phase**:

1. Take a snapshot of the nodes belonging to the level (or compute the required data).
2. Compute results based on the **original values of the whole level**.
3. Only then update the values of the nodes on that level.

Not every transformation needs two phases; two phases are required when **a node's new value depends on unmodified values of other nodes**.

## 14. Multi-Way (N-ary) Trees Also Traverse via FIFO

For trees with a variable number of children, the principle **does not change**: dequeue a node, process it, and enqueue each child in the order defined by the structure.

~~~python
from collections import deque
from dataclasses import dataclass, field


@dataclass(eq=False)
class NaryNode:
    value: str
    children: list["NaryNode"] = field(default_factory=list)


def nary_level_order(root):
    if root is None:
        return []

    queue = deque([root])
    values = []

    while queue:
        node = queue.popleft()
        values.append(node.value)

        for child in node.children:
            queue.append(child)

    return values


root_nary = NaryNode(
    "A",
    children=[
        NaryNode("B", [NaryNode("E")]),
        NaryNode("C"),
        NaryNode("D", [NaryNode("F"), NaryNode("G")]),
    ],
)

assert nary_level_order(root_nary) == [
    "A", "B", "C", "D", "E", "F", "G"
]
~~~

In the code, `field(default_factory=list)` creates a separate child list per node instance, avoiding the bug where instances accidentally share a single mutable default list.

**Assumptions:** each element in `children` is a valid node, every non-root node has exactly one parent, and there are no cycles. If the structure allows `None` in the child list, the code must have a clear rule to skip or raise an error. If the same object appears along multiple paths, it is no longer a standard tree.

**Complexity:** on a finite tree with n nodes and n−1 edges, each node is processed once and each parent–child edge is examined once, taking O(n) time. The queue remains O(W) in level width, even when the branching factor varies.

## 15. When Data Is a Graph or Tree Links Are Corrupted

A structure that looks like a tree but has:

- A **cycle**, e.g. `A.left = A`.
- A **node with two parents**, e.g. both B and C point to D.
- A **back link to an ancestor**, e.g. a leaf pointing back to the root.

...will cause the simple `level_order` algorithm to **revisit nodes**, output duplicates, or **never terminate**.

~~~text
Non-tree example:

    A
   / \
  B   C
   \ /
    D

D has two parents, B and C.
Tree-style BFS will enqueue D twice.
~~~

### 15.1. Graph BFS Must Mark Nodes When Enqueueing

When a vertex can be discovered via multiple paths, you must maintain a **visited/seen** set to prevent duplicate enqueueing. Because `TreeNode` is declared with `eq=False`, Python uses **object identity** for equality and hashing, allowing node references themselves to be stored in a set:

~~~python
from collections import deque


def reachable_once(root):
    """Traverse nodes reachable via left/right, each node once."""
    if root is None:
        return []

    seen = {root}
    queue = deque([root])
    values = []

    while queue:
        node = queue.popleft()
        values.append(node.value)

        for child in (node.left, node.right):
            if child is not None and child not in seen:
                seen.add(child)  # Mark IMMEDIATELY upon enqueue.
                queue.append(child)

    return values


a = TreeNode("A")
b = TreeNode("B")
a.left = b
b.right = a  # Intentionally create a cycle.

assert reachable_once(a) == ["A", "B"]
~~~

**Why mark upon enqueue?** If you only mark upon dequeue, the same node could already have been enqueued by multiple parents before the first dequeue happens. Marking early restricts each node to a single insertion.

For a finite graph with V reachable vertices and E edges, BFS takes **O(V+E)** time using adjacency-list representation and expected O(1) set membership checks, and **O(V)** memory for the queue and `seen`. With `left/right` links, each node has at most two outgoing edges so E=O(V) over the finite reachable vertex set.

### 15.2. "Skipping Seen Nodes" Is Different from "Verifying It Is a Tree"

`reachable_once` handles cycles or shared nodes by **skipping duplicate visits**, but **does not prove the structure is a tree**. If the business domain requires a true tree, encountering the same object again through a child link indicates **invalid data**.

A function to validate structure along child links:

~~~python
from collections import deque


def assert_tree_shape(root):
    """Raise an error if there is a cycle or shared node reachable from root."""
    if root is None:
        return

    seen = {root}
    queue = deque([root])

    while queue:
        node = queue.popleft()

        for child in (node.left, node.right):
            if child is None:
                continue

            if child in seen:
                raise ValueError(
                    "Not a tree: cycle or node with multiple parents"
                )

            seen.add(child)
            queue.append(child)


valid = TreeNode("A", left=TreeNode("B"))
assert_tree_shape(valid)

invalid = TreeNode("A")
invalid.left = invalid

try:
    assert_tree_shape(invalid)
except ValueError:
    pass
else:
    raise AssertionError("Should raise an error for a cycle")
~~~

This function inspects **nodes reachable from root**. It does not detect detached objects outside paths from `root`. A system-managed tree might also need to verify owner lists, `parent` fields, element counts, and domain-specific invariants.

## 16. Level-Order BFS vs. DFS: Comparing to Choose

| Criterion | BFS / level-order using queue | DFS using stack or recursion |
| --- | --- | --- |
| Traversal order | Shallow levels before deep levels | Deep down one branch before switching branches |
| Supporting structure | FIFO queue | LIFO stack or call stack |
| Time on n-node tree | O(n) | O(n) |
| Typical auxiliary memory | O(W), where W is max level width | O(H), where H is nodes on longest root–leaf path for standard DFS |
| Retrieving level groups | Natural via `level_size` | Must carry extra depth/grouping metadata |
| Finding nearest leaf | Can stop at the first leaf | Does not automatically guarantee the first leaf is nearest |
| Very wide, shallow tree | Queue can take Θ(n) memory | Stack is usually relatively small by height |
| Very deep, skewed tree | Queue is usually small | Recursion may hit call-stack limit; explicit stack fits better |

**Usage examples:**

- **BFS:** displaying a directory tree by depth, counting nodes per level, finding the nearest leaf, handling "parent before child" dependencies by layer.
- **DFS preorder:** printing a tree parent-first down branches; convenient for copying/serializing under suitable formats.
- **DFS postorder:** computing results bottom-up, such as subtree weight sums or freeing structures by dependency.
- **DFS inorder:** especially useful on binary search trees to iterate keys in sorted order.

Neither method is universally superior for every problem. An algorithm requiring **child results before processing the parent** usually fits postorder/DFS more naturally; a problem needing to **prioritize nodes close to the root** fits BFS.

### 16.1. Tree BFS Is Not a Shortest-Path Algorithm for Arbitrary Weighted Graphs

In a tree, the path from root to each node is unique. On an **unweighted** graph, BFS finds the fewest-edge distance from the source vertex. On a graph with **varying edge weights**, level-order BFS counts only edge count and **does not guarantee minimum total weight**. In that case, an appropriate algorithm such as Dijkstra's (for non-negative weights) is needed depending on problem constraints.

This lesson uses a queue to traverse **tree levels**; do not infer that a FIFO queue solves every shortest-path problem.

## 17. Is Traversal Output Enough to Reconstruct the Tree?

The sequence `level_order(root)` contains only **values in traversal order**. It is generally **not sufficient** to faithfully reconstruct the left/right child structure of an arbitrary binary tree.

Example:

~~~text
Tree 1:                 Tree 2:

   A                       A
  /                         \
 B                           B

Both have level-order: [A, B]
~~~

You cannot tell from `[A,B]` alone whether B is a **left child** or a **right child**.

If you need **serialization** carrying enough information to rebuild the tree, you must add structural information: e.g., markers for empty children, position-numbering rules, or a format recording which children each node has. You must also distinguish a **data value equal to `None`** from a **missing child slot**.

BFS is great for **scanning and outputting data level by level**, but do not confuse a **traversal listing** with a serialization format capable of structural recovery.

## 18. Common Implementation Mistakes

**Mistake 1 — Using a stack and calling it level-order.** A stack pops the newest element; the order goes deep instead of maintaining FIFO.

**Mistake 2 — Using `list.pop(0)` for a long queue.** Behavior is correct, but each front pop can cost O(n); on wide trees, total time can blow up. Use `deque.popleft()`.

**Mistake 3 — Not checking `root is None`.** An empty tree raises an attribute access error if `root.left` is read immediately.

**Mistake 4 — Adding `None` to the queue and processing it as a node.** Check `child is not None` before enqueueing, unless the algorithm uses a sentinel with explicit rules.

**Mistake 5 — Using `node.value` to identify visited nodes.** Two distinct nodes may share the same value; if `seen` is needed on graphs, base it on **node identity** or a unique ID with a clear contract.

**Mistake 6 — Forgetting to enqueue one of the two children.** For binary trees, check `left` and `right` **independently**; a node with only a right child must still be visited.

**Mistake 7 — Grouping by level without snapshotting `level_size` beforehand.** Newly added children get processed immediately, mixing levels together.

**Mistake 8 — Assuming all nodes currently in the queue belong to the same level.** Mid-BFS, the queue can contain remaining nodes from level d alongside newly discovered nodes from level d+1.

**Mistake 9 — Assuming BFS memory is always O(H), where H is tree height.** Queue size depends on width W, which can be Θ(n) for wide balanced trees.

**Mistake 10 — Adding a value-based `visited` set for a tree.** This can skip nodes with duplicate `value`. Proper trees need no `visited`; graphs must track by identity.

**Mistake 11 — Running tree BFS on a cyclic structure.** Without `seen`, the same node can be enqueued infinitely. Validate shape or use graph BFS depending on the contract.

**Mistake 12 — Confusing "width by node count" with "width including empty positions."** Maximum-width problems can use different definitions; read carefully.

**Mistake 13 — Thinking `[A,B]` suffices to rebuild the tree.** It lacks whether B is the left or right child.

**Mistake 14 — Mutating parent–child relationships while traversing without preserving invariants.** Sharing nodes, creating cycles, or detaching nodes can cause skipped or duplicate visits.

**Mistake 15 — Counting height in edges while the function uses level count.** Those two conventions differ by one on non-empty trees; document the contract clearly.

**Mistake 16 — Assuming BFS finds minimum-weight paths on arbitrary weighted graphs.** BFS minimizes edge count on unweighted graphs; total weight requires an appropriate weighted algorithm.

## 19. Guided Practice Exercises

### Exercise 1 — Write Traversal Order by Hand

Given the tree:

~~~text
       8
      / \
     3   10
      \    \
       6    14
      /
     4
~~~

Give the left-to-right level-order sequence and the level groups.

**Answer:** flat sequence `[8,3,10,6,14,4]`; groups `[[8],[3,10],[6,14],[4]]`.

### Exercise 2 — Trace the Queue

Given the tree:

~~~text
       A
      / \
     B   C
    /   / \
   D   E   F
~~~

After dequeuing A and then dequeuing B (having enqueued children in proper order), what nodes remain in the queue?

**Answer:** After A, queue is `[B,C]`; after B, enqueue D, queue is `[C,D]`. C still precedes D under FIFO.

### Exercise 3 — Spot the Bug in Level Grouping

A program writes:

~~~python
while queue:
    current_level = []
    while queue:
        node = queue.popleft()
        current_level.append(node.value)
        # enqueue children...
    result.append(current_level)
~~~

Why does this fail when trying to group by level?

**Answer:** The inner `while queue` loop keeps popping the newly enqueued children and thus traverses the entire tree into **a single group**. You must snapshot `level_size=len(queue)` at the start of the loop and run exactly that many iterations.

### Exercise 4 — Very Deep Tree

A tree has n nodes, each having only a right child. What are the time and queue memory of BFS?

**Answer:** O(n) time, **O(1)** queue memory because each level has only one node (`W=1`). If storing the output sequence, output requires an extra O(n).

### Exercise 5 — Wide Complete Tree

A near-complete binary tree has n nodes, and its last level holds Θ(n) nodes. Can we claim BFS's queue uses only O(log n) memory because the height is O(log n)?

**Answer:** No. The queue can hold Θ(n) references from the last level or adjacent levels; auxiliary memory is O(W), and here W=Θ(n). Explicit/recursive DFS typically needs O(H)=O(log n) path space, though in a different traversal order.

### Exercise 6 — Nearest Leaf

Given the tree:

~~~text
       R
      / \
     A   B
    /
   C
  /
 D
~~~

What does `min_depth_in_nodes` return? Why can BFS finish early?

**Answer:** **2**, because B is a leaf at level 1 (path R→B has 2 nodes). BFS processes shallower nodes first, so upon encountering B it can stop without visiting C and D.

### Exercise 7 — Duplicate Values

A tree has root A and two children both holding `value="X"`, as two distinct objects. How many elements does the level-order result contain? Should a value set be used to deduplicate?

**Answer:** `["A","X","X"]`, containing **three nodes**. Do not use a value set to deduplicate; equal values do not make two nodes the same object.

### Exercise 8 — Compute Height

Using the main sample tree A, B, C, D, E, F, G, what do `height_in_nodes(root)` and `level_counts(root)` return?

**Answer:** `height_in_nodes(root)==4`; `level_counts(root)==[1,2,3,1]`. If height is measured in edges from the root to the deepest leaf, the value is **3**.

### Exercise 9 — Mirror the Tree

Given the tree:

~~~text
   A
  / \
 B   C
~~~

After `invert_tree`, what is the left-first BFS order? What if we invert it a second time?

**Answer:** After the first inversion: `[A,C,B]`. After the second: `[A,B,C]`. Each inversion swaps `left` and `right` at every node.

### Exercise 10 — Tree or Graph?

Suppose both `B.left` and `C.right` point to **the same object D**. How many times can simple tree BFS produce `D`? How do you visit each object exactly once?

**Answer:** D can be enqueued and processed **twice**. To visit reachable nodes once, use a `seen` set keyed by **node identity**, marking immediately upon enqueueing. If the contract requires a valid tree, this structure should raise an error rather than silently ignoring the second visit.

### Exercise 11 — Is Level-Order Enough to Restore a Tree?

Both trees `A.left=B` and `A.right=B` produce level-order `[A,B]`. What does this prove?

**Answer:** A bare BFS value listing is insufficient to accurately reconstruct tree structure. Serialization requires also recording empty child slots, links, or another structural convention.

### Exercise 12 — N-ary Tree

Root A has three children B, C, D; B has child E, and D has children F then G. What order does left-to-right level-order traversal yield?

**Answer:** `A,B,C,D,E,F,G`. A queue does not depend on a fixed branching factor; each node is dequeued and its children enqueued in their defined order.

## 20. Summary and Application Workflow

**Level-order traversal using a queue** is BFS on a tree: **enqueue the root**, then repeatedly **dequeue a node, process it, and enqueue valid children in left-to-right order**. The FIFO rule ensures all nodes on shallower levels are processed before nodes on deeper levels.

Key takeaways:

- **Invariant:** the queue contains discovered but unprocessed nodes in non-decreasing depth order; within each level, order is set by the child-enqueueing rule.
- **Flat output:** use `deque` with `append` and `popleft` to get a level-order sequence.
- **Per-level output:** snapshot `level_size = len(queue)` at the start of the `while` loop, process exactly that many nodes, and leave children for the next iteration.
- **Complexity:** O(n) time for n nodes; **O(W) auxiliary memory** by maximum level width W. Storing full output adds O(n) output memory.
- **Applications:** counting nodes and finding height by level, finding the nearest leaf to the root, traversing multi-way trees, and performing controlled tree updates/transformations.
- **Validity scope:** valid trees need no `visited` set; graphs, cycles, or shared nodes require tracking node identity and a different traversal policy.

When applying this, verify **whether the tree is empty**, **whether child order should be left-to-right or follow another rule**, **whether output should be flat or grouped by level**, **how wide the tree can grow**, and **whether the input is truly a tree**. Asking those questions reflects the entire module's approach of choosing data structures by invariants, operations, and practical costs.
