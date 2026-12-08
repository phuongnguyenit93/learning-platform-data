# Array Representation of Binary Trees and Index Formulas

A **binary tree** is a rooted tree in which each node has at most two distinct child positions: **left child** and **right child**. If the tree has a suitable shape, we can store values in an array in level order and use **index formulas** to locate the parent, left child, and right child without storing pointers in each node. This is the familiar representation of **binary heaps**, yet it also has clear limitations when a tree is sparse or not complete.

This lesson belongs to the **Basic Trees** chapter of the data structures module. The focus is understanding the relationship among **tree shape, array positions, index invariants, memory cost, and operations**. We will compare 0-based and 1-based indexing, analyze why array representation excels for complete trees, and see when to prefer explicit child-index arrays or pointer-based nodes.

After this lesson, you will be able to:

1. Apply parent/left-child/right-child formulas for both **0-based** and **1-based** conventions.
2. Represent a complete binary tree using a contiguous array in level order.
3. Recognize when omitting empty slots breaks left/right relationships.
4. Estimate memory usage of sparse trees under implicit positional indexing.
5. Implement safe indexed access, traversal, and bounds checking in Python/C.
6. Choose among positional arrays, explicit child-index arrays, and linked node representations.

## 1. Binary Trees: Two Meaningful Child Positions

A node in a binary tree can have:

- No children.
- Only a left child.
- Only a right child.
- Both a left child and a right child.

**Left and right are two distinct positions.** Therefore, the trees below:

~~~text
      A                 A
     /                   \
    B                     B
~~~

are two different structures: in the left tree, B is the left child of A; in the right tree, B is the right child. A representation storing only "A has one child B" without position loses this information.

Example binary tree:

~~~text
              A
            /   \
           B     C
          /     / \
         D     E   F
~~~

We have `left(A)=B`, `right(A)=C`, `left(B)=D`, `right(B)=null`, `left(C)=E`, `right(C)=F`. Node B has only a left child; B's right child slot is **absent**, and D must not be automatically shifted into the right slot.

### Shape Terminology

| Term | Definition |
| --- | --- |
| **Full / strict / proper binary tree** | Every node has 0 or 2 children; no node has only one child |
| **Complete binary tree** | Every level except the last is full; the last level is filled from left to right, leaving no gap before any existing node |
| **Perfect binary tree** | Every internal node has 2 children and all leaves lie at the same level; all levels are full |
| **Skewed / degenerate binary tree** | Nodes are largely chained along one branch, e.g., every node has only a right child |

The terms "full", "complete", and "perfect" are sometimes translated differently in textbooks. This lesson includes the English names alongside definitions to prevent confusion. **Complete is not synonymous with full**: a tree with a node having only a left child can still be complete if it sits at the very end of the last level.

## 2. The Idea of Storing in Level Order

For a **complete** binary tree, we number nodes in **level order**: top to bottom, and within each level from left to right.

~~~text
              A                 Level 0
            /   \
           B     C              Level 1
          / \   / \
         D   E F   G            Level 2

Level order: A, B, C, D, E, F, G
Indices:     0, 1, 2, 3, 4, 5, 6
~~~

Storing that sequence in an array:

~~~text
index:   0    1    2    3    4    5    6
       ┌────┬────┬────┬────┬────┬────┬────┐
data:  │ A  │ B  │ C  │ D  │ E  │ F  │ G  │
       └────┴────┴────┴────┴────┴────┴────┘
~~~

No separate `parent`, `left`, or `right` pointers are needed per node: **each node's array position encodes the tree relationships**. From index i, you can compute the indices of its parent and two children directly.

### Why Does Level Order Produce Simple Formulas?

In a complete binary tree, nodes at level d occupy a contiguous range of indices. Using 0-based indexing, level d starts at:

\[
2^d-1
\]

and ends at:

\[
2^{d+1}-2.
\]

Each node has two potential child slots, so positions on the next level are paired two per node in order: left child first, right child second. Hence child indices are linear expressions in i.

## 3. Index Formulas for 0-Based Arrays

This is the standard convention in Python, C, C++, and many other languages. The root sits at `index = 0`.

For a node at index i:

\[
\boxed{\operatorname{left}(i)=2i+1}
\]

\[
\boxed{\operatorname{right}(i)=2i+2}
\]

If i is not 0, the parent index is:

\[
\boxed{\operatorname{parent}(i)=\left\lfloor\frac{i-1}{2}\right\rfloor}
\]

**Example:** node at index 2 is C:

- Left child: `2*2+1 = 5` → F.
- Right child: `2*2+2 = 6` → G.
- Parent: `floor((2-1)/2) = 0` → A.

### Lookup Table for the Seven-Node Tree

| Index i | Value | Parent `floor((i-1)/2)` | Left child `2i+1` | Right child `2i+2` |
| ---: | --- | ---: | ---: | ---: |
| 0 | A | None | 1 (B) | 2 (C) |
| 1 | B | 0 (A) | 3 (D) | 4 (E) |
| 2 | C | 0 (A) | 5 (F) | 6 (G) |
| 3 | D | 1 (B) | 7 (out of bounds) | 8 (out of bounds) |
| 4 | E | 1 (B) | 9 (out of bounds) | 10 (out of bounds) |
| 5 | F | 2 (C) | 11 (out of bounds) | 12 (out of bounds) |
| 6 | G | 2 (C) | 13 (out of bounds) | 14 (out of bounds) |

In a contiguous array of n elements representing a complete tree:

- Node i has a left child if `2i+1 < n`.
- Node i has a right child if `2i+2 < n`.
- Node i is the root if `i == 0`.
- Non-root node i has its parent at `floor((i-1)/2)`.

**Do not access a child merely because the formula yields an integer.** Verify that the index lies within the occupied range. In representations with explicit empty slots, also verify that the slot actually holds a node.

## 4. Index Formulas for 1-Based Arrays

Some algorithm texts and heap implementations leave `array[0]` unused, placing the root at index 1. Then:

\[
\boxed{\operatorname{left}(i)=2i}
\qquad
\boxed{\operatorname{right}(i)=2i+1}
\]

\[
\boxed{\operatorname{parent}(i)=\left\lfloor\frac{i}{2}\right\rfloor}
\quad (i>1).
\]

Example:

~~~text
index:       1
            / \
           2   3
          / \ / \
         4  5 6  7

array[0] unused
array[1..7] = [A, B, C, D, E, F, G]
~~~

Both formula sets are **equivalent**, differing only in index convention:

| Relationship | 0-based | 1-based |
| --- | --- | --- |
| Root | 0 | 1 |
| Parent of i | `floor((i-1)/2)`, for i > 0 | `floor(i/2)`, for i > 1 |
| Left child | `2i+1` | `2i` |
| Right child | `2i+2` | `2i+1` |
| Node range | Array `0..n-1` | Array `1..n`, slot 0 unused |

**Never mix formulas from the two conventions.** If the root sits at index 0 and you compute left child as `2i`, relationships break immediately at the root.

### Converting Indices Between Conventions

For the same node:

\[
i_{\text{1-based}}=i_{\text{0-based}}+1.
\]

For instance, node B at index 1 in 0-based sits at index 2 in 1-based. This is simply an array index shift; node values and tree structure remain unchanged.

## 5. Computing Node Level and Position

Under 0-based indexing, a node at index i lies at depth:

\[
\boxed{\operatorname{depth}(i)=\lfloor\log_2(i+1)\rfloor.}
\]

Because level d starts at `2^d-1`, we find d such that:

\[
2^d\le i+1<2^{d+1}.
\]

Examples:

| i | i+1 | `floor(log2(i+1))` | Level |
| ---: | ---: | ---: | ---: |
| 0 | 1 | 0 | 0 |
| 1 | 2 | 1 | 1 |
| 2 | 3 | 1 | 1 |
| 3 | 4 | 2 | 2 |
| 4 | 5 | 2 | 2 |
| 5 | 6 | 2 | 2 |
| 6 | 7 | 2 | 2 |
| 7 | 8 | 3 | 3 |

With 1-based indexing, depth is `floor(log2(i))`.

### Maximum Nodes by Height

A perfect binary tree has levels 0 through h, with total nodes:

\[
1+2+4+\cdots+2^h=2^{h+1}-1.
\]

A complete binary tree of height h has between:

\[
2^h
\]

and:

\[
2^{h+1}-1
\]

nodes. Consequently, a 0-based array of length n suffices for the entire complete tree; **no empty slots are needed in between**.

For a tree with n nodes, the height of a complete tree is `floor(log2(n))` under edge counting. This formula **does not hold for arbitrary binary trees**: a skewed tree can have height up to n−1 edges.

## 6. Why Do Implicit Formulas Best Fit Complete Trees?

The formulas `left(i)=2i+1` and `right(i)=2i+2` assign each node two **potential child positions**. In a complete tree, existing positions are filled from left to right, so a contiguous n-element array suffices. In an arbitrary binary tree, however, an earlier child can be missing while later nodes exist.

Consider the tree:

~~~text
              A
            /   \
           B     C
          /     / \
         D     E   F
~~~

If we pack just the six values as `[A, B, C, D, E, F]`, the 0-based formulas interpret:

- A at 0: B is left child, C is right child — correct.
- B at 1: D is left child, **E is interpreted as right child** — wrong, because B has no right child.
- C at 2: F is interpreted as left child — wrong, because C's actual left child is E.

To preserve the index formulas, we must **retain absent positions**:

~~~text
index:   0    1    2    3       4       5    6
       ┌────┬────┬────┬───────┬───────┬────┬────┐
data:  │ A  │ B  │ C  │ D     │ EMPTY │ E  │ F  │
       └────┴────┴────┴───────┴───────┴────┴────┘

left(B)  = index 3 = D
right(B) = index 4 = EMPTY
left(C)  = index 5 = E
right(C) = index 6 = F
~~~

Now the formulas work, yet the array must store **empty slots** to preserve positions. The sparser the tree, the larger the fraction of memory wasted on empty slots.

### Example of a Skewed Branch

If every node has only a **left child**, 0-based indices are:

~~~text
       A             index 0
      /
     B               index 1
    /
   C                 index 3
  /
 D                   index 7

Positions: 0, 1, 3, 7, ...
~~~

At depth d, the node on an all-left path has index `2^d-1`. The array needs at least `2^d` slots to hold it while the tree contains only `d+1` nodes. On an all-right path, the index is `2^{d+1}-2`, even larger. Hence, a tree with only n nodes can require **Θ(2^n)** slots under implicit positional indexing in the extreme skewed case.

**Conclusion:** positional array representation is highly efficient when the tree is **complete or nearly complete**. Do not use implicit index formulas as a general representation for tall sparse binary trees.

### Empty-Slot Markers Are Not Always None

If node values can legitimately be `None`, `null`, or another special value, you cannot reuse that value to represent "no node". Instead, use:

- A **dedicated sentinel** that cannot be a valid value.
- A parallel status/bitmap array `occupied[i]` alongside the data array.
- An option type such as `Optional<T>` in languages that support it.

Distinguishing an **unoccupied slot** from a **node holding a valid null value** is part of the data invariant.

## 7. Three Ways to Store a Binary Tree in Arrays

Not every "array-backed tree" uses `2i+1` and `2i+2`. Distinguish three designs:

### 7.1. Implicit Positional Array

The array stores nodes at level-order positions, and parent/child relationships are derived directly from indices:

~~~text
index i:
    parent = (i - 1) // 2
    left   = 2*i + 1
    right  = 2*i + 2
~~~

**Pros:** minimal metadata, O(1) parent/child arithmetic, very compact for complete trees. **Cons:** sparse trees can create massive empty space; arbitrary inserts/deletes can force relocating many nodes or leaving gaps.

### 7.2. Array with Explicit Child Indices

Assign consecutive IDs to nodes, while explicitly storing left/right child indices:

~~~text
index | value | left_index | right_index
------+-------+------------+------------
  0   |   A   |     1      |      2
  1   |   B   |     3      |     -1
  2   |   C   |     4      |      5
  3   |   D   |    -1      |     -1
  4   |   E   |    -1      |     -1
  5   |   F   |    -1      |     -1

root_index = 0
left_index/right_index = -1 means no child.
~~~

Here nodes are packed contiguously in the array, while left/right relationships are recorded as **explicit indices**. Sparse trees therefore need no formula-induced empty slots. Each node adds two child-index fields; child access stays O(1). If fast upward navigation is needed, add `parent_index`.

### 7.3. Array of Node Records or Objects

Each array element is a record holding a value and links to children:

~~~text
Node:
    value
    left
    right

nodes = [Node(...), Node(...), ...]
root = nodes[0]
~~~

The array merely houses the objects; tree relationships are represented by `left/right` references. It does not use implicit index formulas. This easily accommodates dynamic trees, though object lifetimes and cycle/multi-parent risks must still be managed.

| Criterion | Implicit positional array | Explicit child-index array | Array of Node objects |
| --- | --- | --- | --- |
| Suitable shapes | Complete / nearly complete | Any tree | Any tree |
| Get parent/children | Computed by O(1) formula | Read index in O(1) | Read reference in O(1) |
| Empty slots from shape | Potentially huge | None needed | None needed |
| Per-node metadata | Minimal | Two child indices, optional parent | Two references, optional parent |
| Arbitrary insert/delete | May require relocation | Update links and manage slots | Update links |
| Typical fit | Binary heaps | Sparse trees needing contiguous array/IDs | General application trees |

## 8. Accessing and Traversing Trees via Indices

With an implicit positional array, basic operations can be written as:

~~~text
parent_index(i):
    if i == 0: no parent
    else: return (i - 1) // 2

left_index(i, n):
    candidate = 2*i + 1
    if candidate < n: return candidate
    else: no left child

right_index(i, n):
    candidate = 2*i + 2
    if candidate < n: return candidate
    else: no right child
~~~

For a contiguously stored complete tree of n nodes, **level-order is simply array order**: read `data[0]` through `data[n-1]` sequentially. No auxiliary queue is needed for level-order traversal.

Other traversals use the index relationships:

- **Preorder:** visit node, then left subtree, then right subtree.
- **Inorder:** visit left subtree, node, right subtree.
- **Postorder:** visit left subtree, right subtree, then node.
- **Level-order:** scan ascending indices for a complete array.

~~~text
              A
            /   \
           B     C
          / \   / \
         D   E F   G

Preorder:    A, B, D, E, C, F, G
Inorder:     D, B, E, A, F, C, G
Postorder:   D, E, B, F, G, C, A
Level-order: A, B, C, D, E, F, G
~~~

**Inorder has special significance for binary trees** because left and right slots are distinguished. General trees with arbitrary child counts have no default inorder unless defined explicitly.

### Depth from Index and Tree Height

In a complete array, the depth of index i can be computed as `floor(log2(i+1))`. If the array contains n nodes, tree height is:

\[
h=\lfloor\log_2 n\rfloor
\]

under edge-counting height. Depth lookup by formula takes O(1) in a machine-word integer model with constant-time bit-scan/log or bounded bit width. For arbitrary-precision integers with huge n, arithmetic bit cost also applies.

## 9. Inserting and Deleting in a Positional Array

In a **complete tree**, the shape requires indices 0 through n−1 to be filled contiguously. Therefore, to maintain completeness:

- **Insert a node:** append at the end of the array (index n), which is the next open slot in level order.
- **Delete the last node:** drop the element at index n−1; the remaining shape stays complete.
- **Delete an arbitrary node:** merely clearing that slot breaks completeness; if moving the last node into the vacated slot, update all relevant links/metadata per the structure's contract.

This is why binary heaps insert at the end and **sift-up**, and delete the root by moving the last element to the root and **sift-down**. Key-reordering steps belong to heaps; index formulas handle only **positional relationships**.

### Example: Appending to a Complete Tree

~~~text
Before:                    After inserting H:
       A                         A
      / \                       / \
     B   C                     B   C
    / \                       / \ /
   D   E                     D  E H

Array [A,B,C,D,E]          Array [A,B,C,D,E,H]
H is added at index 5, i.e., C's left child.
~~~

### Deleting an Interior Node Is Not Always Simple

In a complete tree:

~~~text
       A
      / \
     B   C
    / \ /
   D  E F
~~~

If B at index 1 is deleted and slot 1 is simply left blank, nodes D, E, F remain at later slots yet the tree is no longer complete. Moving the last node F up to index 1 changes child relationships semantically. For heaps, this swap has a well-defined rule followed by heap restoration; for a general binary tree, **you cannot assume** that moving F preserves data semantics.

## 10. Connection to Binary Heaps

A **binary heap** is normally stored in an array because it always maintains a **complete binary tree** shape. With no gaps between nodes, index formulas work directly:

~~~text
Example min-heap:

          2
        /   \
       5     4
      / \   /
     9   7 8

array = [2, 5, 4, 9, 7, 8]
~~~

With 0-based indexing:

- Root at index 0 is the minimum element in a min-heap.
- Parent/children use `(i-1)//2`, `2i+1`, `2i+2`.
- Insert at array end, then **sift-up** through parents: O(log n) because complete tree height is O(log n).
- Delete root: replace with last element, shrink size, then **sift-down**: O(log n).
- Peek root: O(1).

**Index formulas are not the heap property.** An array can represent a complete binary tree without being a heap. A heap must also satisfy the **heap-order property**: in a min-heap, parent key ≤ child keys; in a max-heap, parent key ≥ child keys.

| Structure | Shape | Ordering condition |
| --- | --- | --- |
| Complete binary tree stored in array | Levels full, last level filled left to right | No key ordering required |
| Min-heap | Complete binary tree | Parent ≤ children |
| Max-heap | Complete binary tree | Parent ≥ children |
| BST | Need not be complete | Left subtree keys < node < right subtree keys per convention |

Do not infer from array storage that a tree is automatically a **heap** or **BST**.

## 11. Python Implementation: Complete Array Access and Handling Empty Slots

The example below uses a dedicated sentinel to distinguish **an empty slot** from **a valid node value that happens to be None**. The class supports both gap-free complete arrays and sparse trees represented with placeholders under the index formulas.

~~~python
EMPTY = object()


class ArrayBinaryTree:
    def __init__(self, slots):
        self._slots = list(slots)

    def _has_node(self, index):
        return (
            0 <= index < len(self._slots)
            and self._slots[index] is not EMPTY
        )

    def value_at(self, index):
        if not self._has_node(index):
            raise IndexError("No node at this position")
        return self._slots[index]

    def parent_index(self, index):
        if not self._has_node(index):
            raise IndexError("Node does not exist")
        if index == 0:
            return None
        return (index - 1) // 2

    def left_index(self, index):
        if not self._has_node(index):
            raise IndexError("Node does not exist")
        child = 2 * index + 1
        return child if self._has_node(child) else None

    def right_index(self, index):
        if not self._has_node(index):
            raise IndexError("Node does not exist")
        child = 2 * index + 2
        return child if self._has_node(child) else None

    def children(self, index):
        result = []
        left = self.left_index(index)
        right = self.right_index(index)
        if left is not None:
            result.append((left, self._slots[left]))
        if right is not None:
            result.append((right, self._slots[right]))
        return result

    def preorder(self):
        if not self._has_node(0):
            return []
        result = []
        stack = [0]
        while stack:
            index = stack.pop()
            result.append(self._slots[index])
            right = 2 * index + 2
            left = 2 * index + 1
            if self._has_node(right):
                stack.append(right)
            if self._has_node(left):
                stack.append(left)
        return result


# Complete tree: every slot from 0 to 6 holds a node.
complete = ArrayBinaryTree(["A", "B", "C", "D", "E", "F", "G"])
print(complete.parent_index(5))  # 2
print(complete.children(2))      # [(5, 'F'), (6, 'G')]
print(complete.preorder())       # ['A', 'B', 'D', 'E', 'C', 'F', 'G']

# Sparse tree: B lacks right child, C still has two children.
sparse = ArrayBinaryTree([
    "A", "B", "C", "D", EMPTY, "E", "F"
])
print(sparse.children(1))        # [(3, 'D')]
print(sparse.children(2))        # [(5, 'E'), (6, 'F')]
print(sparse.preorder())         # ['A', 'B', 'D', 'C', 'E', 'F']

# None is a valid node value, not a placeholder.
with_none = ArrayBinaryTree(["root", None])
print(with_none.value_at(1) is None)  # True
~~~

**Important limitation:** the example allows sparse trees using placeholders, yet does not solve slot waste when trees skew deep. `slots` must still span up to the largest occupied index plus one. For arbitrary tall trees, prefer **explicit child-index arrays** or Node objects instead of forcing positional arrays.

### Checking Whether a Layout Is Valid

In a sentinel-based positional representation, a basic requirement is that **every non-root node must have an existing parent**. Under 0-based indexing, the parent of i>0 is `(i-1)//2`. If the parent slot is EMPTY, slot i cannot be a valid node in the same tree.

~~~python
def validate_position_array(slots):
    if not slots:
        return True  # Empty tree accepted by this API.
    if slots[0] is EMPTY:
        return all(value is EMPTY for value in slots)

    for index, value in enumerate(slots):
        if value is EMPTY or index == 0:
            continue
        parent = (index - 1) // 2
        if slots[parent] is EMPTY:
            return False
    return True


assert validate_position_array(["A", "B", "C", "D", EMPTY, "E", "F"])
assert not validate_position_array(["A", EMPTY, "C", "D"])
~~~

This condition verifies a valid rooted layout under positional formulas, yet **does not prove the tree is complete**. To be complete, nodes must occupy a contiguous prefix from index 0: no EMPTY before any occupied slot. For example, `["A","B","C","D"]` is complete; `["A","B","C","D",EMPTY,"E"]` is a valid binary tree layout yet not complete.

### Inorder and Postorder Traversals via Indices

~~~python
def inorder(slots):
    result = []

    def visit(index):
        if index >= len(slots) or slots[index] is EMPTY:
            return
        visit(2 * index + 1)
        result.append(slots[index])
        visit(2 * index + 2)

    visit(0)
    return result


def postorder(slots):
    result = []

    def visit(index):
        if index >= len(slots) or slots[index] is EMPTY:
            return
        visit(2 * index + 1)
        visit(2 * index + 2)
        result.append(slots[index])

    visit(0)
    return result


print(inorder(["A", "B", "C", "D", "E", "F", "G"]))
# ['D', 'B', 'E', 'A', 'F', 'C', 'G']
print(postorder(["A", "B", "C", "D", "E", "F", "G"]))
# ['D', 'E', 'B', 'F', 'G', 'C', 'A']
~~~

These recursive functions assume the tree is shallow enough not to exceed Python's call limit. For very deep trees or untrusted data, use an explicit stack and validate structure before traversing. On a complete n-node tree, depth is O(log n); on a skewed tree represented with placeholders, depth can be O(n) while **array length can grow exponentially**.

## 12. C Implementation: Index Arithmetic with Bounds and Overflow Checks

In C, `2*i+1` can cause **unsigned integer overflow** if i is very large. Never compute the index first and then check whether it is below capacity. Instead, rewrite `2*i+1 < count` as:

\[
i\le\left\lfloor\frac{count-2}{2}\right\rfloor
\quad\text{for }count\ge2.
\]

Similarly, `2*i+2 < count` becomes:

\[
i\le\left\lfloor\frac{count-3}{2}\right\rfloor
\quad\text{for }count\ge3.
\]

By checking first, subsequent multiplication and addition stay within `count`.

~~~c
#include <stdbool.h>
#include <stddef.h>
#include <stdio.h>

/* count is the number of allocated array slots; out receives child index. */
static bool left_child_index(size_t parent,
                             size_t count,
                             size_t *out) {
    if (out == NULL || parent >= count || count < 2) {
        return false;
    }
    if (parent > (count - 2) / 2) {
        return false;
    }
    *out = 2 * parent + 1;
    return true;
}

static bool right_child_index(size_t parent,
                              size_t count,
                              size_t *out) {
    if (out == NULL || parent >= count || count < 3) {
        return false;
    }
    if (parent > (count - 3) / 2) {
        return false;
    }
    *out = 2 * parent + 2;
    return true;
}

static bool parent_index(size_t child,
                         size_t count,
                         size_t *out) {
    if (out == NULL || child >= count || child == 0) {
        return false; /* Root has no parent. */
    }
    *out = (child - 1) / 2;
    return true;
}

int main(void) {
    const char *tree[] = {"A", "B", "C", "D", "E", "F", "G"};
    const size_t count = sizeof tree / sizeof tree[0];
    size_t index;

    if (left_child_index(2, count, &index)) {
        printf("left(C) = %s at %zu\n", tree[index], index);
    }
    if (right_child_index(2, count, &index)) {
        printf("right(C) = %s at %zu\n", tree[index], index);
    }
    if (parent_index(5, count, &index)) {
        printf("parent(F) = %s at %zu\n", tree[index], index);
    }
    if (!right_child_index(3, count, &index)) {
        puts("D has no right child in this array");
    }
    return 0;
}
~~~

Output:

~~~text
left(C) = F at 5
right(C) = G at 6
parent(F) = C at 2
D has no right child in this array
~~~

**Scope of the C code:** the example array is complete and every slot from 0 to count−1 holds a node. For sparse arrays with placeholders, index functions only tell whether the slot lies inside the array; the program must also verify **slot occupancy** before reading a value. `count` must be the valid allocated slot count, not an unvalidated number from external input.

### Sparse Representation Using Explicit Child Indices in C

One way to pack a sparse tree without formula gaps is storing nodes contiguously alongside two child indices:

~~~c
#include <stddef.h>
#include <stdio.h>

typedef struct {
    char value;
    ptrdiff_t left;
    ptrdiff_t right;
} TreeNode;

int main(void) {
    /* -1 indicates no child; remaining indices are IDs into nodes. */
    TreeNode nodes[] = {
        {'A', 1, 2},
        {'B', 3, -1},
        {'C', 4, 5},
        {'D', -1, -1},
        {'E', -1, -1},
        {'F', -1, -1}
    };
    const size_t count = sizeof nodes / sizeof nodes[0];
    const ptrdiff_t root = 0;

    printf("root = %c\n", nodes[root].value);
    if (nodes[root].left >= 0 &&
        (size_t)nodes[root].left < count) {
        printf("left child = %c\n",
               nodes[nodes[root].left].value);
    }
    if (nodes[root].right >= 0 &&
        (size_t)nodes[root].right < count) {
        printf("right child = %c\n",
               nodes[nodes[root].right].value);
    }
    return 0;
}
~~~

This snippet illustrates an **array of records with explicit index links**, avoiding `2i+1` formulas. In real libraries, validate all child indices on ingestion to ensure no node gets two parents and no cycles exist. If `ptrdiff_t` is used for sentinel −1, verify that all valid IDs fit within that type.

## 13. Time and Space Complexity

Let n be the number of actual nodes, h be height in edges, and C be the number of allocated array slots. Distinguish **n** from **C**: in complete trees, C typically equals n; in sparse trees using placeholders, C can be vastly larger than n.

| Operation | Complete positional array | Positional array with gaps | Explicit child-index array |
| --- | --- | --- | --- |
| Get parent/child by ID/index | **O(1)** | **O(1)** plus occupancy check | **O(1)** reading link field |
| Level-order traversal | **O(n)** array scan | **O(C)** scanning all slots; O(n) with linked queue | **O(n)** with BFS |
| Preorder/inorder/postorder DFS | **O(n)** | **O(n)** following existing child indices; O(C) scanning all slots | **O(n)** |
| Slot/position memory | **O(n)** | **O(C)**, potentially exponential in h | **O(n)** nodes plus 2 links/node |
| Insert preserving complete | Append end: **O(1) amortized** with dynamic array | Must compute slot and may resize hugely | Allocate slot and update links; allocator-dependent |
| Delete arbitrary node | May need relocation/redefinition | Must update placeholders and links | Unlink, reclaim slot; needs parent handling |

### Why Does O(1) Access Not Guarantee Good Memory Usage?

In positional arrays, computing a node's right child always takes just `2i+2`, yet if a tree has depth h with sparse branches, the highest index can scale with `2^{h+1}`. **O(1) address arithmetic** does not eliminate the cost of allocating and initializing millions of empty slots.

Conversely, an explicit child-index array stores two extra fields per node, yet uses only O(n) records. It trades a small amount of per-node metadata to eliminate positional gaps.

### Memory Locality

Complete positional arrays pack nodes in level order within a contiguous region, so level scans and array sweeps typically have good locality. Explicit child-index arrays also pack records contiguously, though chasing links can jump to distant IDs. Node objects can be more scattered depending on the allocator. No absolute performance conclusion follows from Big-O alone; measure on realistic sizes and workloads.

## 14. Common Mistakes and Verification Checklist

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using 1-based formulas on a 0-based array | Wrong parent/child right from the root | Lock down convention before coding |
| Assuming any binary tree packs into n slots | Loses left/right slots or overwrites relationships | Use compact arrays only for complete trees; keep gaps or explicit child indices for sparse trees |
| Skipping interior EMPTY slots when compacting | Left child gets misread as right child or shifted to another node | Keep sentinels/occupancy or switch to explicit links |
| Using None as sentinel when None is valid data | Cannot distinguish a None-valued node from an empty slot | Use a distinct sentinel or bitmap |
| Reading child index without bounds check | Out-of-bounds array access | Check both bounds and occupancy |
| Computing `2*i+2` before checking bounds in C | Possible integer overflow | Check rearranged inequality before multiplying/adding |
| Treating an array-stored tree as a heap | Missing heap-order condition | Check parent/child key order separately |
| Deleting an interior array node without defining tree rules | Breaks completeness or left/right semantics | Specify relocation, pruning, or replacement rules |
| Using positional index formulas on tall skewed trees | Exponential memory blowup | Use explicit index links or Node objects |
| Failing to distinguish n from capacity | Misestimates memory and scan time | Track actual node count separately from allocated slots |

Pre-use checklist:

1. Is the tree truly **complete**? If not, must positional arrays keep placeholders?
2. Is the array **0-based** or **1-based**?
3. Does `count` measure contiguous nodes or total slots including blanks?
4. Is there a way to distinguish an empty slot from a valid value like `None`?
5. Are all children checked for both **array bounds** and **occupancy state**?
6. When inserting/deleting nodes, is completeness preserved?
7. In C/C++, can index arithmetic overflow integers?
8. If the tree is sparse or tall, is a positional array wasting too many slots?

## 15. Self-Check Exercises

### Exercise 1 — 0-Based Formulas

A node is at index 6 in a 0-based array. Compute its parent, left child, and right child indices by formula. If the array has 10 elements, which children exist?

**Answer:** Parent is `(6−1)//2=2`; left child is `2×6+1=13`; right child is `2×6+2=14`. Because both 13 and 14 are greater than or equal to 10, node 6 **has no children inside the array**.

### Exercise 2 — 1-Based Formulas

In a 1-based representation, where are the parent and two children of the node at index 5?

**Answer:** Parent `5//2=2`; left child `2×5=10`; right child `2×5+1=11`.

### Exercise 3 — Finding Level by Index

In a 0-based array of a complete tree, which level does index 13 lie on?

**Answer:** `floor(log2(13+1))=floor(log2(14))=3`. Index 13 lies on level 3.

### Exercise 4 — Recognizing Complete Trees

Does level-order array `[A,B,C,D,E]` represent a complete tree? What about `[A,B,C,D,EMPTY,E]`?

**Answer:** The first array represents a complete tree because the first five slots are filled contiguously. The second has an empty slot at index 4 before node E at index 5, so it is **not complete**; it can still be a valid binary tree layout because E's parent at index 2 exists.

### Exercise 5 — Keeping Empty Slots

Tree A has B, C; B has only left child D; C has two children E, F. Write the 0-based positional array with placeholders.

**Answer:** `[A,B,C,D,EMPTY,E,F]`. B is at index 1 so its left child is at 3 and right child at 4 (empty); C is at index 2 so E, F are at 5, 6.

### Exercise 6 — Skewed Tree Cost

A tree of n nodes follows only left children. What index does the node at depth d have in a 0-based positional array? At least how many slots does the array need?

**Answer:** Index `2^d−1`; needs at least `2^d` slots. For d=n−1, the tree has n nodes yet the array needs `2^{n−1}` slots.

### Exercise 7 — Tree Traversals

For complete array `[A,B,C,D,E,F,G]`, give the preorder, inorder, postorder, and level-order sequences.

**Answer:**

- Preorder: **A, B, D, E, C, F, G**.
- Inorder: **D, B, E, A, F, C, G**.
- Postorder: **D, E, B, F, G, C, A**.
- Level-order: **A, B, C, D, E, F, G**.

### Exercise 8 — Appending an Element

A complete tree currently has five nodes `[A,B,C,D,E]`. New element X is appended at the end of the array at index 5. Which node is X's parent, and is X its left or right child?

**Answer:** Parent is `(5−1)//2=2`, which is C. Since `5=2×2+1`, X is **C's left child**.

### Exercise 9 — Do Not Confuse with Heap-Order

Array `[2,9,4,5,7]` represents a complete binary tree. Is it automatically a min-heap?

**Answer:** No. Root 2 is no larger than children 9, 4; yet node 9 has children 5, 7 with `9>5` and `9>7`, violating min-heap order. Complete shape and heap order are two separate conditions.

### Exercise 10 — Choosing a Representation

An application stores a syntax tree that can be very skewed, frequently inserts/deletes branches, and needs left/right distinction. Should it use an implicit positional array, an explicit child-index array, or Node objects?

**Answer hint:** An **explicit child-index array** or **Node objects** fit better because the tree can be sparse/skewed and mutate frequently. An implicit positional array risks exponential slot waste and is hard to maintain under arbitrary inserts/deletes.

### Exercise 11 — Overflow Check

In C using `size_t`, why should you not compute `right = 2 * i + 2` before checking `right < count`?

**Answer:** Multiplication/addition can **overflow unsigned integers** before comparison, wrapping around to a small value that appears in bounds. Check `count >= 3`, `i < count`, and `i <= (count-3)/2` before computing.

### Exercise 12 — Index-Linked Array

Given tree A with left child B and right child C; B with left child D and no right child; C with two children E, F, describe `left_index` and `right_index` in a contiguously packed node array with IDs 0..5.

**Answer:** You can use the table:

| ID | Node | left_index | right_index |
| ---: | --- | ---: | ---: |
| 0 | A | 1 | 2 |
| 1 | B | 3 | -1 |
| 2 | C | 4 | 5 |
| 3 | D | -1 | -1 |
| 4 | E | -1 | -1 |
| 5 | F | -1 | -1 |

No empty slot at ID 4 is needed to express B lacking a right child, because relationships are recorded **explicitly**.

---

**Key takeaway:** In a **0-based** array-stored binary tree, the root is at 0, parent of i>0 is **(i−1)//2**, left child is **2i+1**, and right child is **2i+2**. In **1-based**, parent is **i//2**, left child **2i**, and right child **2i+1**. Implicit positional formulas are highly efficient for **complete trees**, especially heaps; for sparse trees requiring placeholders, space can grow exponentially with height. If trees are arbitrary or mutate often, consider **explicit child-index arrays** or **Node objects**, and always check bounds, occupancy state, and integer overflow before access.
