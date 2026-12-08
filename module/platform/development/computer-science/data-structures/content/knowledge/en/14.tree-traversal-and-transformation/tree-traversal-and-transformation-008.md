# Reconstructing Binary Trees from Traversal Orders and Uniqueness Conditions

A binary tree can be traversed in several orders: **preorder** (root–left–right), **inorder** (left–root–right), **postorder** (left–right–root), and **level-order** (by level). Given only one or two traversed value sequences, can we reconstruct the exact original tree? The answer depends on the **pair of traversal orders**, **whether node labels are distinct**, and **additional constraints on tree shape**.

When nodes have unique labels, the two pairs **preorder + inorder** and **postorder + inorder** each uniquely determine an ordered binary tree. By contrast, **preorder + postorder** is generally insufficient: if a node has only one child, you cannot tell whether that child is on the left or on the right. That pair becomes sufficient under an important constraint such as a full/proper binary tree (every node has 0 or 2 children) with distinct labels.

This lesson belongs to the **Tree Traversal and Transformation** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds a foundation across **arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs**, focusing on invariants, operations, and time/space complexity to select suitable structures. Here we explain uniqueness conditions for reconstruction, index-splitting algorithms, input validation, and cases where a single structure cannot be deduced.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Recall the exact **preorder**, **inorder**, and **postorder** sequences and the role of each when reconstructing a tree.
2. Explain why **preorder + inorder** uniquely determines a binary tree when all nodes have distinct labels.
3. Reconstruct a tree from **postorder + inorder** by reading roots from the end of postorder and building the right subtree first.
4. Use a hash table mapping node labels to inorder indices to achieve **expected O(n) time**.
5. Validate length, label sets, uniqueness, and consistency across two traversal sequences.
6. Prove why **preorder + postorder** does not uniquely determine a general binary tree.
7. Uniquely reconstruct a tree from preorder + postorder when given that the tree is a **full/proper binary tree** with distinct labels.
8. Recognize the impact of **duplicate values**, single-child nodes, invalid input, and recursion limits.
9. Distinguish reconstructing from traversal sequences versus **serialization with null markers**, which encodes structural information directly.
10. Choose auxiliary structures and analyze time and space complexity for each method.

## 2. Traversal Orders to Know

Consider an ordered binary tree:

~~~text
             A
           /   \
          B     C
         / \   /
        D   E F
           /
          G
~~~

Three common DFS traversals:

| Name | Rule | Output on example tree |
| --- | --- | --- |
| **Preorder** | Root → left subtree → right subtree | `A, B, D, E, G, C, F` |
| **Inorder** | Left subtree → root → right subtree | `D, B, G, E, A, F, C` |
| **Postorder** | Left subtree → right subtree → root | `D, G, E, B, F, C, A` |

**Level-order** uses a FIFO queue and visits by depth:

~~~text
A, B, C, D, E, F, G
~~~

In this lesson, "binary tree" means an **ordered binary tree**: left child and right child are distinct positions. Swapping two subtrees produces a different tree, even when the set of nodes stays the same.

### 2.1. Role of the Root in Each Sequence

- **Preorder:** the first element is always the root of the current tree (or subtree).
- **Inorder:** the root's position splits the sequence into the left subtree's part and the right subtree's part.
- **Postorder:** the last element is always the root of the current tree (or subtree).
- **Level-order:** the first element is the root; subsequent nodes are grouped by depth, requiring extra rules/markers to pin down exact left children, right children, and empty positions.

To build a tree from two sequences, we typically locate **the root's position in inorder**, then use the lengths of the left and right segments to partition the remaining sequence.

## 3. Which Pairs of Traversal Orders Uniquely Determine a Tree?

Baseline assumptions in the theorems below:

- The tree is an **ordered binary tree**.
- Every node has a **distinct label**, meaning no two distinct nodes share the same label value in the sequence.
- Both sequences genuinely come from traversing **the same tree**, rather than merely happening to have the same length.

| Supplied data | Uniquely determines a general binary tree? | Condition or reason |
| --- | --- | --- |
| Preorder + inorder | **Yes** | Distinct labels |
| Postorder + inorder | **Yes** | Distinct labels |
| Preorder + postorder | **No, in general** | A single-child node leaves left vs. right ambiguous |
| Preorder alone | **No, in general** | No boundary between left and right subtrees |
| Inorder alone | **No, in general** | Cannot identify which node is the root |
| Preorder + postorder + full-tree constraint | **Yes** | Every node has 0 or 2 children, and labels are distinct |

"Uniquely determines" means **there do not exist two distinct ordered binary trees satisfying all given data and constraints**. It does not merely mean an algorithm can construct *some* tree.

## 4. Why Does Preorder + Inorder Uniquely Determine the Tree?

### 4.1. First Element of Preorder Is the Root

In preorder:

\[
\text{Root},\ \text{Preorder(left)},\ \text{Preorder(right)}
\]

the first element of the sequence is always the root. With distinct labels, we find **exactly one position** for the root in inorder:

\[
\text{Inorder(left)},\ \text{Root},\ \text{Inorder(right)}.
\]

That position splits inorder into two segments:

- Nodes before the root belong to the left subtree.
- Nodes after the root belong to the right subtree.

Let L be the number of nodes in the left subtree. Because preorder also traverses the entire left subtree right after the root, we know precisely:

- First element: root.
- Next L elements: preorder of the left subtree.
- Remaining elements: preorder of the right subtree.

We have decomposed the large problem into two smaller subproblems of the same form. Repeat for each subtree.

### 4.2. Splitting Example

Given:

~~~text
Preorder = [A, B, D, E, C, F]
Inorder  = [D, B, E, A, F, C]
~~~

First step:

~~~text
Preorder: [A | B, D, E | C, F]
           ^   left sub   right sub
           root

Inorder:  [D, B, E | A | F, C]
           left sub root right sub
~~~

Root A is at index 3 in inorder (0-indexed), so the left subtree has 3 nodes and the right subtree has 2 nodes.

- Left subtree: preorder `[B,D,E]`, inorder `[D,B,E]`.
- Right subtree: preorder `[C,F]`, inorder `[F,C]`.

Continuing recursively on each segment yields:

~~~text
             A
           /   \
          B     C
         / \   /
        D   E F
~~~

Every split is unique because the root's position in inorder is unique.

### 4.3. Uniqueness Proof by Induction

- For an empty tree, there is only one empty structure.
- For a single-node tree, preorder and inorder both contain that single label; there is only one tree.
- Assume all smaller trees with distinct labels are uniquely determined.
- For an n-node tree, the first element of preorder determines the root. Inorder uniquely determines the boundaries and node counts of both subtrees.
- The two pairs of sub-sequences are uniquely determined; by the inductive hypothesis, both the left and right subtrees are unique.
- Attaching them under the identified root yields a unique tree.

Therefore, **preorder + inorder uniquely determines an ordered binary tree when node labels are distinct**.

## 5. Building from Preorder + Inorder Using a Hash Table

### 5.1. Why Use a Hash Table?

If for each subtree we linearly scan inorder to locate the root, a worst-case skewed tree costs:

\[
n+(n-1)+\cdots+1=O(n^2).
\]

Instead, precompute a lookup table:

\[
\text{position}[value]=\text{index in inorder}.
\]

Then looking up the root's position in the hash table takes **expected O(1)**. Each node is created once, so total construction time is **expected O(n)**.

### 5.2. Python Code

Examples use nodes with `left` and `right` links. `eq=False` ensures node objects are distinguished by identity if later placed in a visited set.

~~~python
from dataclasses import dataclass


@dataclass(eq=False, slots=True)
class Node:
    value: str
    left: "Node | None" = None
    right: "Node | None" = None


def validate_unique_traversals(first, second):
    """Validate that both sequences share distinct, hashable labels."""
    if len(first) != len(second):
        raise ValueError("Both sequences must have the same length")

    try:
        first_set = set(first)
        second_set = set(second)
        positions = {value: i for i, value in enumerate(second)}
    except TypeError as exc:
        raise TypeError("Labels must be hashable in this implementation") from exc

    if len(first_set) != len(first) or len(second_set) != len(second):
        raise ValueError("Distinct labels are required for unique reconstruction")

    if first_set != second_set:
        raise ValueError("The two sequences do not contain the same label set")

    return positions


def build_from_preorder_inorder(preorder, inorder):
    positions = validate_unique_traversals(preorder, inorder)
    n = len(preorder)
    preorder_index = 0

    def build(in_left, in_right):
        nonlocal preorder_index

        # Use half-open interval [in_left, in_right).
        if in_left == in_right:
            return None

        if preorder_index >= n:
            raise ValueError("Preorder is inconsistent with inorder")

        value = preorder[preorder_index]
        preorder_index += 1

        middle = positions[value]
        if not in_left <= middle < in_right:
            raise ValueError("Sequences are not traversals of the same tree")

        node = Node(value)

        # Preorder visits left subtree before right subtree.
        node.left = build(in_left, middle)
        node.right = build(middle + 1, in_right)

        return node

    root = build(0, n)

    if preorder_index != n:
        raise ValueError("Preorder has unused trailing elements")

    return root


def preorder_values(root):
    if root is None:
        return []

    result = []
    stack = [root]

    while stack:
        node = stack.pop()
        result.append(node.value)

        # LIFO stack: push right first so left is popped first.
        if node.right is not None:
            stack.append(node.right)
        if node.left is not None:
            stack.append(node.left)

    return result


def inorder_values(root):
    result = []
    stack = []
    current = root

    while current is not None or stack:
        while current is not None:
            stack.append(current)
            current = current.left

        current = stack.pop()
        result.append(current.value)
        current = current.right

    return result


pre = ["A", "B", "D", "E", "C", "F"]
ino = ["D", "B", "E", "A", "F", "C"]

tree = build_from_preorder_inorder(pre, ino)

assert preorder_values(tree) == pre
assert inorder_values(tree) == ino
~~~

### 5.3. Meaning of Half-Open Intervals

`build(in_left, in_right)` operates on the inorder slice:

\[
[in\_left,\ in\_right)
\]

which includes `in_left` and **excludes** `in_right`.

If the root sits at `middle`:

- The left subtree uses `[in_left, middle)`.
- The root is at `middle`.
- The right subtree uses `[middle+1, in_right)`.

Using half-open intervals avoids special-casing `middle - 1` and negative indices. An empty interval occurs when `in_left == in_right`, returning `None`.

### 5.4. Invariants of the Recursive Builder

At each call `build(in_left, in_right)`:

1. The inorder slice specifies the exact set of nodes for the subtree to be built.
2. `preorder_index` points to the first unconsumed preorder element; by preorder rules, this must be the root of the current subtree.
3. The root's index `middle` must lie within the current inorder slice.
4. Both recursive calls consume the exact corresponding slices of preorder, left before right.
5. When the inorder slice is empty, the subtree has no nodes and consumes nothing from preorder.

If a looked-up root lies **outside the current inorder slice**, the two sequences cannot represent the same tree under our assumptions, so the function raises an error.

## 6. Validating Inputs Before and After Reconstruction

A reconstruction algorithm should reject invalid input cleanly instead of producing a seemingly valid tree whose traversals do not match.

### 6.1. Length Check

Two traversals of the same tree must contain the same number of nodes:

~~~python
preorder = ["A", "B", "C"]
inorder = ["B", "A"]

# Different lengths -> cannot be two traversals of the same tree.
~~~

### 6.2. Label Set and Uniqueness Check

In the position-dictionary implementation, labels must be **hashable and distinct**. The checks in `validate_unique_traversals` enforce:

- No duplicate labels within either sequence.
- Both sequences share the exact same label set.
- Each label has a unique inorder position.

If data uses lists/dicts as labels, `set` and dictionary lookups cannot be used directly. Assign **hashable node IDs**, or use another comparison rule with potentially higher cost.

### 6.3. Sharing the Same Label Set Is Still Not Enough

Example:

~~~text
Preorder = [A, B, C]
Inorder  = [C, A, B]
~~~

Both sequences have the same length and the same set of distinct labels. Yet root A sits in the middle of inorder, so the left subtree contains only C and the right subtree contains only B. In preorder, however, B immediately follows A; B belongs to the right subtree, whereas preorder must finish the entire left subtree first. The algorithm catches that B lies outside the left inorder interval and raises an error.

Hence all three layers of checking are needed:

1. **Equal lengths**.
2. **Matching label sets and uniqueness**.
3. **Consistent split positions throughout construction**.

### 6.4. Verification by Re-Traversing

After building the tree, you can run the corresponding traversals and compare with the inputs:

~~~python
assert preorder_values(tree) == pre
assert inorder_values(tree) == ino
~~~

This is a useful verification step in test suites, format converters, or external tree parsers. It does not replace precondition checks; it confirms the final tree reproduces the exact given sequences.

## 7. Building from Postorder + Inorder

The pair **postorder + inorder** also uniquely determines a tree when node labels are distinct. The key difference is the order in which the two subtrees are built.

### 7.1. Taking the Root from the End of Postorder

Postorder has the structure:

\[
\text{Postorder(left)},\ \text{Postorder(right)},\ \text{Root}.
\]

Therefore, the last element of postorder is the root. Splitting inorder at the root's position:

- The left slice belongs to the left subtree.
- The right slice belongs to the right subtree.

However, if we read postorder **from back to front**, elements appear in the order:

\[
\text{Root},\ \text{Reversed Postorder(right)},\ \text{Reversed Postorder(left)}.
\]

Consequently, when stepping an index backward from the end of postorder, you must build the **right subtree before the left subtree**.

### 7.2. Python Code

Reusing `Node` and `validate_unique_traversals` from Section 5:

~~~python
def build_from_postorder_inorder(postorder, inorder):
    positions = validate_unique_traversals(postorder, inorder)
    postorder_index = len(postorder) - 1

    def build(in_left, in_right):
        nonlocal postorder_index

        if in_left == in_right:
            return None

        if postorder_index < 0:
            raise ValueError("Postorder is inconsistent with inorder")

        value = postorder[postorder_index]
        postorder_index -= 1

        middle = positions[value]
        if not in_left <= middle < in_right:
            raise ValueError("Sequences are not traversals of the same tree")

        node = Node(value)

        # Reading postorder right-to-left:
        # root, right subtree, left subtree.
        node.right = build(middle + 1, in_right)
        node.left = build(in_left, middle)

        return node

    root = build(0, len(inorder))

    if postorder_index != -1:
        raise ValueError("Postorder has unused elements")

    return root


post = ["D", "G", "E", "B", "F", "C", "A"]
ino = ["D", "B", "G", "E", "A", "F", "C"]

tree2 = build_from_postorder_inorder(post, ino)

assert inorder_values(tree2) == ino
# Postorder helper for verification:
def postorder_values(root):
    if root is None:
        return []

    result = []
    stack = [(root, False)]

    while stack:
        node, expanded = stack.pop()

        if expanded:
            result.append(node.value)
        else:
            stack.append((node, True))
            if node.right is not None:
                stack.append((node.right, False))
            if node.left is not None:
                stack.append((node.left, False))

    return result


assert postorder_values(tree2) == post
~~~

### 7.3. Common Bug: Building Left First

If you read postorder from the end yet still write:

~~~python
# Wrong order when postorder_index is decrementing:
node.left = build(in_left, middle)
node.right = build(middle + 1, in_right)
~~~

then the next element points to the **right subtree's root**, while the call expects it in the left slice. The result either raises an error or builds a mismatched tree. Rule to remember:

- Reading preorder forward: **left first, right second**.
- Reading postorder backward: **right first, left second**.

## 8. Why Is Preorder + Postorder Insufficient for Arbitrary Binary Trees?

### 8.1. A Node with One Child Creates Ambiguity

Given two sequences:

~~~text
Preorder  = [A, B]
Postorder = [B, A]
~~~

There are at least two distinct trees:

~~~text
Tree 1:             Tree 2:

   A                   A
  /                     \
 B                       B
~~~

Both have the exact same preorder `[A,B]` and postorder `[B,A]`. Neither sequence tells whether B is the **left child** or **right child** of A.

Because at least two distinct trees match the same data, preorder + postorder **does not uniquely determine** a general binary tree.

### 8.2. Adding More Nodes Can Still Remain Ambiguous

~~~text
Tree 1:              Tree 2:

      A                    A
     /                    /
    B                    B
   /                      \
  C                        C

Preorder for both:  A, B, C
Postorder for both: C, B, A
~~~

Preorder and postorder record only the order in which nodes are entered and exited, not whether an only child sits on the left or right.

### 8.3. You Cannot Solve Uniqueness by "Always Picking Left"

A program might adopt a convention:

> If only one child is present, always attach it as the left child.

This produces **a tree consistent with the data** in many cases, yet it does not prove that tree was the original structure. It merely selects one possibility under an added convention.

If the source system guarantees that every single-child node puts its child on the left, that is **additional structural information** that makes the problem more determined. Without such a guarantee, you cannot claim unique recovery.

## 9. When Does Preorder + Postorder Uniquely Determine the Tree?

An important sufficient condition is a **full (proper) binary tree**:

> Every node has **either 0 children or exactly 2 children**; no node has exactly 1 child.

Combined with distinct labels and left/right ordering, preorder + postorder uniquely determines the tree.

### 9.1. Intuition

For any non-leaf node, the full-tree property forces it to have both subtrees:

~~~text
         Root
        /    \
   Left tree  Right tree
~~~

In preorder, the element immediately after Root is the root of the **left subtree**. Locating that label in postorder reveals the **end position** of the entire left subtree, because the left subtree's postorder appears as a contiguous block before the right subtree.

Since the current node has two children, after the left subtree's block there must remain a non-empty block for the right subtree. There is no longer an ambiguity of "a single child on the left vs. right."

### 9.2. Distinguishing Full, Complete, and Perfect

| Term | Condition |
| --- | --- |
| **Full / proper** | Every node has 0 or 2 children |
| **Complete** | All levels except possibly the last are filled; the last level is filled left to right |
| **Perfect** | Every internal node has 2 children and all leaves are at the same depth |

A full tree **does not require** all leaves to sit at the same depth. Do not confuse "full" with "complete" or "perfect." The condition enabling unique reconstruction from preorder + postorder here is **full/proper** together with distinct labels.

### 9.3. Reasoning That Identifies the Left Subtree

Suppose preorder and postorder describe a subtree:

- The root is the first element of preorder and the last element of postorder.
- If the subtree has only one node, it is a leaf.
- If more nodes remain, because the tree is full, the root must have both left and right children.
- The next element in preorder is the left subtree's root.
- That left root's index in postorder marks the end of the left subtree's postorder segment.
- Everything after that up to (but excluding) the current root belongs to the right subtree.

Repeat for both subtrees. Every step uniquely fixes both segments, so the tree is uniquely determined.

## 10. Building a Full Tree from Preorder + Postorder

### 10.1. Python Code Enforcing the Full-Tree Condition

Reusing `Node` and `validate_unique_traversals` from Section 5:

~~~python
def build_full_from_preorder_postorder(preorder, postorder):
    positions = validate_unique_traversals(preorder, postorder)
    n = len(preorder)
    preorder_index = 0

    def build(post_left, post_right):
        nonlocal preorder_index

        # Half-open postorder segment [post_left, post_right).
        if post_left == post_right:
            return None

        if preorder_index >= n:
            raise ValueError("Preorder is inconsistent with postorder")

        value = preorder[preorder_index]
        preorder_index += 1

        # The subtree root must be the last element of this postorder segment.
        if value != postorder[post_right - 1]:
            raise ValueError("Both sequences are inconsistent")

        node = Node(value)

        # Single-node segment: leaf.
        if post_right - post_left == 1:
            return node

        # Non-leaf subtree must have both children.
        if preorder_index >= n:
            raise ValueError("Missing left subtree root")

        left_root = preorder[preorder_index]
        middle = positions[left_root]

        # Must leave a non-empty left segment and a non-empty right segment.
        if not post_left <= middle < post_right - 2:
            raise ValueError(
                "Does not satisfy full binary tree condition"
            )

        node.left = build(post_left, middle + 1)
        node.right = build(middle + 1, post_right - 1)

        return node

    if n == 0:
        return None

    root = build(0, n)

    if preorder_index != n:
        raise ValueError("Preorder has unused elements")

    return root


pre = ["A", "B", "D", "E", "C", "F", "G"]
post = ["D", "E", "B", "F", "G", "C", "A"]

full_tree = build_full_from_preorder_postorder(pre, post)

assert preorder_values(full_tree) == pre
assert postorder_values(full_tree) == post
~~~

**Note:** this code constructs trees only under the full-tree constraint. It rejects sequences that would force a node to have a single child. Checking the root at the end of each segment and the split index catches many inconsistent inputs; re-verifying both traversals afterward is a helpful safeguard.

### 10.2. Why Check `middle < post_right - 2`?

The current postorder segment is `[post_left, post_right)`; its last element (`post_right - 1`) is the current root. The next preorder element is the left subtree's root. Its position `middle` in postorder must satisfy:

- At least `post_left`: the left subtree has at least one node.
- Strictly less than `post_right - 2`: after the left subtree ends (`middle + 1`), there must remain **at least one node** for the right subtree before the current root (`post_right - 1`).

If `middle == post_right - 2`, the right-subtree range `[post_right - 1, post_right - 1)` is empty, meaning the current node has only one child. That violates the full-tree condition.

### 10.3. Single-Node Tree Case

~~~python
one = build_full_from_preorder_postorder(["X"], ["X"])

assert preorder_values(one) == ["X"]
assert postorder_values(one) == ["X"]
~~~

A leaf has 0 children, satisfying the full-tree condition. An empty tree also returns `None` for two empty sequences. If an application disallows empty trees, that is an application-specific precondition.

## 11. Duplicate Labels: Why Does Uniqueness Matter?

The uniqueness proofs above depend on finding **exactly one position of the root's label in inorder or postorder**.

If multiple nodes share the same value, a lookup like:

~~~python
positions = {value: index for index, value in enumerate(inorder)}
~~~

retains only the **last index** for each value. It cannot distinguish different nodes with the same label.

### 11.1. Ambiguous Example with Two `X` Labels

~~~text
Tree 1:             Tree 2:

    X                   X
   /                     \
  X                       X

Preorder for both: [X, X]
Inorder for both:  [X, X]
~~~

Two distinct trees produce identical pairs of sequences. Thus, **preorder + inorder does not guarantee uniqueness if labels may repeat**.

### 11.2. Using Distinct Node IDs

If domain values can repeat, give each node a unique identifier:

~~~python
# Instead of using value alone:
# ["A", "X", "X"]

preorder_ids = ["n1", "n2", "n3"]
inorder_ids = ["n2", "n1", "n3"]

# Build structure by ID, then look up payload values separately.
values_by_id = {
    "n1": "A",
    "n2": "X",
    "n3": "X",
}
~~~

Each ID represents **a specific node**, while `value` may repeat. Use IDs to reconstruct the shape, then attach or look up domain values. This preserves the separation between **node identity** and **node content**.

### 11.3. Can Occurrence Positions Replace IDs?

Some problems define an unambiguous rule numbering occurrences of a value in a given order, turning each occurrence into a unique tag like `(value, occurrence_id)`.

However, **do not assign IDs purely from positions in one sequence without a known correspondence rule across sequences**. You must know which occurrence in preorder corresponds to which occurrence in inorder/postorder. Without that mapping, assigning IDs may select an arbitrary tree rather than recovering the original structure.

## 12. Extra Verification Using Traversals After Reconstruction

A practical validation step is implementing all traversals and checking the outputs. These iterative preorder, inorder, and postorder functions do not depend on the recursive builder:

~~~python
def preorder_values(root):
    if root is None:
        return []

    result = []
    stack = [root]

    while stack:
        node = stack.pop()
        result.append(node.value)

        if node.right is not None:
            stack.append(node.right)
        if node.left is not None:
            stack.append(node.left)

    return result


def inorder_values(root):
    result = []
    stack = []
    current = root

    while current is not None or stack:
        while current is not None:
            stack.append(current)
            current = current.left

        current = stack.pop()
        result.append(current.value)
        current = current.right

    return result


def postorder_values(root):
    if root is None:
        return []

    result = []
    stack = [(root, False)]

    while stack:
        node, expanded = stack.pop()

        if expanded:
            result.append(node.value)
            continue

        stack.append((node, True))

        if node.right is not None:
            stack.append((node.right, False))
        if node.left is not None:
            stack.append((node.left, False))

    return result
~~~

For the tree built from preorder + inorder:

~~~python
assert preorder_values(tree) == pre
assert inorder_values(tree) == ino
~~~

For the tree built from postorder + inorder:

~~~python
assert postorder_values(tree2) == post
assert inorder_values(tree2) == ino
~~~

For the full tree built from preorder + postorder:

~~~python
assert preorder_values(full_tree) == pre
assert postorder_values(full_tree) == post
~~~

These checks are particularly valuable when tree reconstruction runs during **tree ingestion**, format conversion, log recovery, or parser testing.

## 13. Time and Memory Complexity

Let n be the number of nodes and H be the tree height (measured in nodes on the longest path).

| Method | Time | Auxiliary memory | Notes |
| --- | --- | --- | --- |
| Linear scan of inorder per root | **O(n²)** worst case | O(H) recursion stack | Slow on skewed trees |
| Hash map value → inorder index + preorder | **Expected O(n)** | O(n) index map + O(H) stack | Expected O(1) index lookup |
| Hash map value → inorder index + postorder | **Expected O(n)** | O(n) index map + O(H) stack | Build right before reading backward |
| Hash map of postorder index + preorder for full tree | **Expected O(n)** | O(n) index map + O(H) stack | Must enforce two-subtree constraint |
| Re-traversing for verification | O(n) | O(H) for matching iterative/recursive traversal | Does not change overall order |

Expected O(n) bounds assume:

- Building and querying the index dictionary have reasonable hash/equality costs.
- Labels are distinct and hashable.
- Each node is allocated once.
- Each call handles a well-defined inorder/postorder slice.

### 13.1. Output Tree Memory vs. Auxiliary Memory

The resulting tree has n nodes and therefore takes **O(n) memory**. Beyond the tree itself, the algorithm uses:

- Position lookup table: O(n).
- Recursive call stack: O(H).
- Index variables and temporary references: O(1) per call.

Including the output tree, total memory remains O(n). Saying "auxiliary memory O(n+H)" typically **excludes the output nodes** or separates them for clarity.

### 13.2. Skewed Trees Can Make Recursion Too Deep

On a near-balanced tree, H is typically O(log n). Yet on a skewed tree:

~~~text
A
 \
  B
   \
    C
     \
      D
       \
        E
~~~

we have H=n. A recursive algorithm creates n nested calls and can exceed Python's recursion limit on large inputs.

When handling very deep trees, consider:

- Using an **iterative builder with an explicit stack**.
- Bounding input sizes according to system capacity.
- Using a language/runtime with appropriate stack handling if required.
- Not blindly raising the recursion limit without evaluating stack and process resource limits.

Using a hash map speeds up index lookup, **not recursion depth**.

## 14. Linear-Scan Reconstruction: Easy to Understand, Potentially O(n²)

Before optimizing with a hash table, you can understand the core logic using a linear scan. The snippet below assumes distinct labels and valid input:

~~~python
def find_inorder_index(inorder, value, left, right):
    for index in range(left, right):
        if inorder[index] == value:
            return index
    raise ValueError("Root not found in inorder slice")


def build_slow(preorder, inorder):
    pre_index = 0

    def build(left, right):
        nonlocal pre_index

        if left == right:
            return None

        value = preorder[pre_index]
        pre_index += 1

        middle = find_inorder_index(
            inorder, value, left, right
        )

        node = Node(value)
        node.left = build(left, middle)
        node.right = build(middle + 1, right)
        return node

    if len(preorder) != len(inorder):
        raise ValueError("Lengths differ")

    return build(0, len(inorder))
~~~

Each node may scan an inorder slice to find the root index. On a skewed tree, scanned slice sizes are n, n−1, ..., 1, totaling O(n²).

**The hash table does not alter the tree-splitting logic.** It simply replaces "where is the root?" from a linear scan to an expected O(1) lookup. This is a classic combination of a **hash table** with **tree recursion** to improve time complexity.

## 15. Reconstructing a BST from Preorder with Additional Constraints

Another notable case: if you are given the **preorder of a valid Binary Search Tree (BST)** under a unique-key rule, preorder alone can suffice to reconstruct the BST. The BST invariant supplies the missing split information:

- All keys in the left subtree are less than the root.
- All keys in the right subtree are greater than the root (assuming distinct keys).
- Preorder gives the root first, while value bounds determine the left/right split.

This is a **BST-constrained problem**, not a contradiction of "preorder alone is insufficient for general binary trees." Without the BST ordering invariant, the same preorder can correspond to many different shapes.

Example:

~~~text
Preorder = [8, 3, 1, 6, 10, 14]

Under the BST condition, we can build:

          8
        /   \
       3     10
      / \      \
     1   6      14
~~~

When duplicate keys are allowed, specify an explicit tie-breaking rule: equal keys always go left, always go right, or carry a secondary key. Otherwise uniqueness is lost.

## 16. Serialization and Null Markers: Storing Complete Tree Shape

A preorder sequence listing only **node values** does not record which left/right children are missing. However, if serialization includes **markers for null nodes**, a single traversal contains enough information to reconstruct the tree.

Example tree:

~~~text
    A
   / \
  B   C
 /
D
~~~

Preorder with null markers can be:

~~~text
[A, B, D, null, null, null, C, null, null]
~~~

Each node is emitted before its subtrees; encountering a null marker tells the parser that the child position **truly does not exist**. The format must specify the marker and value encoding so data values are never confused with null.

### 16.1. Rebuilding from Preorder with Null Markers

~~~python
from dataclasses import dataclass


@dataclass(eq=False, slots=True)
class Node:
    value: str
    left: "Node | None" = None
    right: "Node | None" = None


def build_from_preorder_with_nulls(tokens):
    index = 0

    def build():
        nonlocal index

        if index >= len(tokens):
            raise ValueError("Missing token while building tree")

        value = tokens[index]
        index += 1

        if value is None:
            return None

        node = Node(value)
        node.left = build()
        node.right = build()
        return node

    root = build()

    if index != len(tokens):
        raise ValueError("Trailing tokens after building tree")

    return root


encoded = ["A", "B", "D", None, None, None, "C", None, None]
decoded = build_from_preorder_with_nulls(encoded)
~~~

This is **null-marked structural serialization**, not bare preorder as in earlier sections. It distinguishes missing left vs. right subtrees because markers encode empty positions explicitly.

In real systems, if `None` can be a valid payload value, use a **distinct sentinel token** or a type-tagged format. If input may be untrusted, the parser should enforce token count, depth, and size bounds to prevent resource exhaustion or excessive recursion.

## 17. Common Implementation Pitfalls

**Pitfall 1 — Assuming every pair of traversals gives unique reconstruction.** Preorder + postorder is insufficient for general binary trees; an extra condition such as full tree is needed.

**Pitfall 2 — Forgetting the distinct-labels condition.** If two nodes share a value, mapping `value → inorder index` no longer identifies a unique position.

**Pitfall 3 — Taking the preorder head as root but splitting segments wrongly.** Left-subtree node count must come from the root's index in inorder, not guesswork.

**Pitfall 4 — Reading postorder backward yet still building left first.** When `postorder_index` decrements, consumption order is root, right, left; you must build the right subtree first.

**Pitfall 5 — Checking only that both sequences have equal length.** Also verify label sets, uniqueness, and split consistency.

**Pitfall 6 — Checking only that both sequences share the same label set.** Two sequences with the same set can still be inconsistent traversals; the algorithm must validate subtree segments.

**Pitfall 7 — Using a dictionary comprehension when labels repeat.** Duplicate entries overwrite positions; repeated data needs unique IDs or a different specification.

**Pitfall 8 — Confusing a full tree with a complete tree.** The requirement here is 0 or 2 children per node, not filling the bottom level from the left.

**Pitfall 9 — Defaulting a single child to the left in preorder + postorder.** That imposes a program-chosen convention rather than recovering guaranteed structure from the data.

**Pitfall 10 — Ignoring empty and single-node trees.** Empty slices must return `None`; single-node trees are the base case for every builder.

**Pitfall 11 — Skipping traversal verification after reconstruction.** Re-traversing catches off-by-one splits or index bugs.

**Pitfall 12 — Ignoring recursion limits.** An n-node skewed tree produces O(n) call depth, even when total work is O(n).

**Pitfall 13 — Using domain display values instead of node identities.** If two nodes share a display name, use unique IDs to match occurrences.

**Pitfall 14 — Treating flat traversals as complete serialization.** Plain value sequences omit null slots; recovering arbitrary shape requires markers or extra structural data.

## 18. Practice Exercises with Answers

### Exercise 1 — Reconstruct from Preorder and Inorder

Given:

~~~text
Preorder = [M, B, A, D, Q, P, Z]
Inorder  = [A, B, D, M, P, Q, Z]
~~~

Identify the root and the roots of its immediate subtrees.

**Answer:** Root is M (first in preorder). Inorder splits into left `[A,B,D]` and right `[P,Q,Z]`. Left subtree has preorder `[B,A,D]`, root B; right subtree has preorder `[Q,P,Z]`, root Q.

### Exercise 2 — Reconstruct from Postorder and Inorder

Given:

~~~text
Postorder = [A, D, B, P, Z, Q, M]
Inorder   = [A, B, D, M, P, Q, Z]
~~~

What is the root? Why must the right subtree be built first when reading postorder from the end?

**Answer:** Root is M (last in postorder). Reading backward, elements immediately preceding the root belong to the right subtree before the left subtree, so building right first consumes `postorder_index` in the right order.

### Exercise 3 — Detecting Invalid Sequence Pairs

Given:

~~~text
Preorder = [A, C, B]
Inorder  = [B, A, C]
~~~

Both sequences share the same label set. Can they come from the same tree?

**Answer:** No. Root A splits inorder into left `[B]` and right `[C]`; preorder after A must visit B before C, yet C comes next. C's index lies outside the left inorder segment, so the algorithm catches the contradiction.

### Exercise 4 — Is Preorder + Postorder Enough?

Given:

~~~text
Preorder  = [A, B]
Postorder = [B, A]
~~~

List two distinct trees sharing both sequences.

**Answer:** A with B as left child; or A with B as right child. Hence general binary trees are not uniquely determined.

### Exercise 5 — Full-Tree Condition

A tree has root A and a single child B. Does it satisfy the full/proper condition? Does preorder + postorder determine left vs. right?

**Answer:** It is not full because A has exactly one child. The two traversals do not specify whether B is on the left or right.

### Exercise 6 — Duplicate Labels

Two trees each have root X and one child X; one has a left child, the other a right child. What are their value-based preorder + inorder sequences?

**Answer:** Both yield `[X,X]` for preorder and `[X,X]` for inorder. Duplicate values cannot distinguish nodes, requiring unique IDs or extra structural info.

### Exercise 7 — Linear Scan Cost

If finding the root in inorder scans the current slice each time on a skewed tree, what is the asymptotic order of total elements inspected?

**Answer:** Up to `n+(n-1)+...+1 = Θ(n²)`. A hash map from value to inorder index reduces this to expected O(n).

### Exercise 8 — Preorder Index Invariant

In the preorder + inorder algorithm, at the start of `build(left,right)`, what does `preorder_index` represent?

**Answer:** It points to the first unconsumed preorder element, which is the root of the subtree for the current inorder slice. Then the index advances, building left before right.

### Exercise 9 — Why Is Full-Tree Preorder + Postorder Unique?

A non-leaf node has two subtrees. What does the element right after the root in preorder tell us? What does its index in postorder tell us?

**Answer:** It is the left subtree's root; its position in postorder marks the end of the left subtree's segment. Because a full tree must also have a non-empty right subtree, the boundary between the two subtrees is uniquely determined.

### Exercise 10 — Hashable Labels

Why does `positions[value] = index` require hashable labels? If domain data consists of lists, what is a good solution?

**Answer:** Python dictionary keys must be hashable; mutable lists are unhashable. Assign separate hashable node IDs, or map content to an immutable/hashable representation per domain rules.

### Exercise 11 — Skewed Trees and Recursion

A right-skewed tree has n=100,000 nodes. What problem can a recursive builder hit despite O(n) theoretical operations?

**Answer:** Call depth can reach O(n), exceeding Python's recursion limit or process stack. Use an iterative stack-based builder or bound input size.

### Exercise 12 — Null-Marked Serialization

Why is preorder `[A,B]` insufficient to tell if B is left or right, whereas null-marked preorder is sufficient?

**Answer:** Flat value lists omit absent children. Null markers explicitly record whether left and right slots exist, allowing the parser to recover exact shape per serialization rules.

## 19. Workflow for Choosing a Reconstruction Method

Before coding, answer in order:

1. **Which traversal sequences are given?** Preorder, inorder, postorder, or level-order?
2. **Are node labels distinct?** If duplicates exist, are node IDs or an occurrence-matching rule provided?
3. **What shape constraints apply?** General binary tree, BST, full/proper, complete, or something else?
4. **Is left/right order significant?** Can children be swapped and still count as the same tree?
5. **Is the input validated?** Check lengths, label sets, and segment consistency.
6. **How large can size and height get?** Choose recursion vs. explicit stack to avoid stack overflow.
7. **How will results be verified?** Re-traverse against input sequences, check node count and structural invariants.
8. **Is full recovery of null slots needed?** If so, use null-marked serialization or an equivalent structural encoding.

Summary of choices:

- **Preorder + inorder:** standard choice when labels are distinct; hash map of inorder indices, build left before right.
- **Postorder + inorder:** similar; read postorder from the end, build right before left.
- **Preorder + postorder:** unique only with extra constraints like full binary tree; otherwise report ambiguity or apply an explicit tie-breaking convention.
- **Duplicate labels:** add node IDs or disambiguating metadata; do not guess.
- **Recoverable serialization:** add null markers or encode explicit child links.

## 20. Summary

Reconstructing a binary tree from traversals is a question of **whether enough information exists to determine structure**, not just writing recursion:

- **Preorder + inorder** uniquely determines the tree when labels are distinct: preorder gives the root, inorder splits left/right.
- **Postorder + inorder** also uniquely determines it: postorder gives the root at the end; reading backward requires building the right subtree first.
- **Preorder + postorder** is insufficient for general binary trees because a single-child node leaves left vs. right unknown. When the tree is **full/proper** and labels are distinct, subtree boundaries are uniquely determined.
- **Duplicate labels** break unique root lookup; use node IDs or extra constraints.
- **Index hash tables** cut root lookup from O(n²) worst-case linear scan down to expected O(n), using O(n) space for the index table.
- **Input validation and post-build re-traversal** catch inconsistent inputs; skewed trees require attention to recursion limits.
- **Null-marked serialization** carries more structural information than flat traversals and recovers missing child slots directly.

When designing storage or wire formats for trees, choose inputs so **nodes are uniquely identified, shape constraints are explicit, and structures are verifiable**. That is how trees, hash tables, stacks, and traversals work together to turn linear sequences back into structures with clear invariants.
