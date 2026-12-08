# Invariants of Key Count, Child Count, and Leaf Depth

A binary search tree has at most two children per node. When data grows large, a node in a multiway tree can contain multiple keys and lead to multiple subtrees. This organization reduces the number of levels traversed during search, especially when a node corresponds to a data page on disk or a block in memory.

In a **B-tree**, the number of keys in each node, the number of children, and the depth of the leaves must obey strict invariants. These invariants keep the tree maintaining search order while preventing it from skewing into a long chain. They also explain why insertion and deletion must use node splitting, borrowing keys from siblings, or merging nodes.

This lesson belongs to the **Multiway Trees** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds data-structure foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; the focus is on **invariants, operations, and time/space complexity**. This lesson focuses on three groups of B-tree conditions: **minimum/maximum key counts in a node, the relationship between key count and child count, and all leaves lying at the same depth**.

## 1. Multiway Trees and B-trees

A **multiway search tree** allows a node to contain multiple ordered keys. The keys divide the value domain into multiple intervals; each interval corresponds to a subtree.

Example of a node with three keys:

~~~text
             [20 | 40 | 70]
             /     |     |    \
          C0      C1    C2     C3
~~~

With distinct keys in ascending order:

- Every key in C0 is less than 20.
- Every key in C1 lies between 20 and 40.
- Every key in C2 lies between 40 and 70.
- Every key in C3 is greater than 70.

A node with k keys that is an internal node (has children) must have **exactly k+1 subtrees**. Each subtree corresponds to an interval between separator keys.

A **B-tree** is a type of multiway search tree balanced by constraints on key/child counts and the condition that all leaves are at the same depth. Not every multiway search tree is automatically a B-tree: an ordinary multiway search tree can be skewed or have leaves at varying depths.

### 1.1. Why Do We Need Multiple Branches?

In a BST, each node has at most two branches. In a B-tree, a node can hold dozens or hundreds of keys depending on data page size. During search, we read a node and choose one of many intervals to continue.

If each node has a large average fanout, the number of levels to access drops significantly. This is why B-trees and their variants are used in:

- Database indexes.
- File systems.
- External-memory indexing.
- Ordered maps or ordered sets with large datasets.

### 1.2. Distinguishing B-trees from B+ Trees

Both B-trees and B+ trees are balanced multiway trees, but where records are stored differs:

- In a B-tree, keys and payloads/records can reside in internal nodes or leaves, depending on the variant.
- In a B+ tree, internal nodes typically hold separator keys; records or record pointers reside in leaves. Leaves are commonly linked together for efficient sequential scans.

Occupancy and leaf-depth invariants look similar, but details depend on the variant. **This lesson uses the standard B-tree definition by minimum degree t**, without mixing in B+ tree occupancy conventions.

## 2. Choosing an Explicit Convention: Minimum Degree t

B-tree literature can use the term "order m" under different conventions: some texts use m as maximum children, others as maximum keys. To avoid confusion, this lesson uses **minimum degree t** following the standard algorithms convention.

Condition:

\[
t\ge 2.
\]

For a B-tree of minimum degree t:

| Property | Bound |
| --- | --- |
| Max keys in a node | 2t - 1 |
| Max children of an internal node | 2t |
| Min keys of a non-root node | t - 1 |
| Min children of a non-root internal node | t |
| Min keys of the root when tree is non-empty | 1 |
| Min children of the root if internal | 2 |

Every node always has at most 2t-1 keys. If a node has k keys and has children, it has exactly k+1 children.

**The root exception is very important:** the root is not bound by the minimum t-1 keys like other nodes. Without this exception, a tree could not start as a root containing a single key.

### 2.1. Example with t = 2

This is a B-tree of minimum degree 2, also commonly called a 2-3-4 tree:

- Each node has at most 3 keys.
- Each internal node has at most 4 children.
- Non-root nodes have at least 1 key.
- Non-root internal nodes have at least 2 children.
- Non-empty root has at least 1 key.
- All leaves share the same depth.

Example:

~~~text
                 [20 | 40]
                /    |     \
           [5 | 10] [25|30] [50|60|70]
~~~

The root has 2 keys and thus exactly 3 children. Leaf nodes have from 1 to 3 keys. All leaves lie at depth 1.

### 2.2. Example with t = 3

With t = 3:

- At most 5 keys per node.
- At most 6 children per internal node.
- Non-root nodes have at least 2 keys.
- Non-root internal nodes have at least 3 children.

A leaf node containing one key in a t=3 tree is **invalid** if it is not the root, even if it sits in the right key interval.

## 3. First Invariant: Minimum and Maximum Key Counts

In a non-empty B-tree, let k be the number of keys in a node.

- Every node has k <= 2t-1.
- Every non-root node has k >= t-1.
- The root has at least one key.
- Keys within the same node are strictly increasing according to the comparator if the policy disallows duplicates.

In compact form:

\[
1\le keys(root)\le 2t-1
\]

and for non-root nodes:

\[
t-1\le keys(v)\le 2t-1.
\]

The upper bound prevents a node from growing unboundedly. The lower bound prevents the tree from becoming overly sparse after deletions.

### 3.1. Why Must Non-Root Nodes Have at Least t-1 Keys?

If a node has too few keys, it can be merged with a sibling node and a separator key from the parent. The minimum occupancy invariant guarantees that borrow/merge operations can be carried out according to B-tree rules.

For example, when t=2, a non-root node can have 1, 2, or 3 keys. A node with 0 keys is underflowing and must be fixed after deletion.

### 3.2. Why Is the Maximum 2t-1 Keys?

If a node already has 2t-1 keys, inserting another key directly produces 2t keys, exceeding the limit. Before descending into a full node in the top-down insertion algorithm, we **split** the node:

- The middle key is promoted to the parent.
- The t-1 keys on the left stay in the left node.
- The t-1 keys on the right move to the right node.

Thus both new nodes have valid key counts.

## 4. Second Invariant: Key Count and Child Count Relate Exactly

This is the local structural rule:

- Leaf node: has 0 children.
- Internal node with k keys: has exactly k+1 children.

\[
children(v)=keys(v)+1
\]

for every internal node.

Example:

~~~text
Node with 1 key:     [40]
                    /    \
                   C0    C1
Child count = 2

Node with 2 keys:  [20 | 60]
                  /    |    \
                 C0    C1   C2
Child count = 3

Node with 3 keys:[10 | 30 | 50]
                /    |    |    \
               C0    C1   C2    C3
Child count = 4
~~~

Each separator key introduces an additional boundary, so k keys divide the key domain into k+1 intervals: one interval before the first key, intervals between consecutive keys, and one interval after the last key.

### 4.1. Key Interval Partitioning

For the node:

~~~text
                [20 | 40 | 70]
                /    |    |    \
              C0    C1   C2    C3
~~~

The subtrees must satisfy:

\[
C_0<20<C_1<40<C_2<70<C_3.
\]

This notation is shorthand for a condition over **every key** in each subtree. Specifically:

- C0 contains only keys less than 20.
- C1 contains only keys greater than 20 and less than 40.
- C2 contains only keys greater than 40 and less than 70.
- C3 contains only keys greater than 70.

This is the global ordering invariant similar to a BST, except each node holds more keys and more intervals.

### 4.2. Neither Missing Nor Extra Children

For a node with 3 keys:

- 4 children is valid in count.
- 3 children is missing an interval.
- 5 children has an extra interval.

If a node stores children as a list, its length must equal len(keys)+1 when internal. Leaf nodes use an empty list.

## 5. Third Invariant: All Leaves Have the Same Depth

In a B-tree, **all leaf nodes lie at the same depth from the root**.

Valid example:

~~~text
                   [30]
                 /      \
             [10|20]   [40|50]
~~~

Both leaf nodes are at depth 1.

Valid multi-level example:

~~~text
                    [40]
                   /    \
               [20]      [60]
              /   \      /   \
           [10]  [30]  [50]  [70]
~~~

All leaves lie at depth 2.

Invalid example:

~~~text
                      [40]
                    /      \
                 [20]      [60]
                /   \      /   \
             [10]  [30] [50]   [70]
                              /  \
                           [65]  [80]
~~~

All internal nodes have one key and two children; occupancy and key intervals are also valid for t=2. However, leaves 10, 30, and 50 are at depth 2, while leaves 65 and 80 are at depth 3. This is an isolated counterexample for the equal-leaf-depth invariant.

The equal-depth condition prevents the tree from having one unusually short branch and another longer branch. When searching, any absent key descends to a leaf at the same level, bounding search path lengths.

### 5.1. Depth and Height

In this lesson, depth is the number of edges from the root to a node:

- Root is at depth 0.
- Direct children of the root are at depth 1.
- Grandchildren of the root are at depth 2.

In a non-empty B-tree, all leaves share the same depth h; we call h the height in edges. If height is defined by level count, the value is h+1. State the convention clearly when comparing formulas.

### 5.2. Root as a Leaf

If the tree has only a root node and that node has no children, the root is simultaneously a leaf. Then all leaves consist of that single node at depth 0.

An empty tree is usually represented separately by root = None, rather than an empty node with 0 keys. If an implementation chooses otherwise, state the convention explicitly and adjust the validator.

## 6. All Three Invariant Groups Must Hold Simultaneously

A tree is valid only when **all three groups** of conditions hold simultaneously:

| Invariant group | Condition | What errors does it catch? |
| --- | --- | --- |
| Occupancy | Key count within min/max bounds; root has exception | Overfull or overly sparse nodes |
| Arity/order | Internal node with k keys has k+1 children; children lie in proper key intervals | Missing/extra subtrees or misplaced keys |
| Balance | All leaves at same depth | Skewed tree, uneven search paths |

Additionally, keys within each node must be ordered by the same comparator and duplicate-key policy.

**Checking only one group is insufficient.** A node with 2 keys and 3 children where a child key sits in the wrong interval still violates B-tree rules. A tree with valid key and child counts where one leaf sits deeper is also invalid.

## 7. Why Do These Invariants Yield Logarithmic Height?

Let h be the height in edges and n be the total number of keys.

Every non-root internal node has at least t children. If not a leaf, the root has at least 2 children. To obtain the fewest nodes for height h, use the minimum child count at each level:

- Root: at least 1 key.
- Level 1: at least 2 nodes.
- Level 2: at least 2t nodes.
- Level 3: at least 2t² nodes.
- ...
- Level h: at least 2t^(h-1) leaves.

Every non-root node has at least t-1 keys. Minimum total keys:

\[
n\ge 1+2(t-1)(1+t+t^2+\cdots+t^{h-1}).
\]

Using the geometric series sum:

\[
1+2(t-1)\frac{t^h-1}{t-1}=2t^h-1.
\]

Therefore:

\[
n\ge 2t^h-1
\]

which yields:

\[
h\le \log_t\left(\frac{n+1}{2}\right).
\]

A B-tree has height O(log_t n). As t grows, fanout is larger and there are generally fewer levels.

### 7.1. Why Is This Advantageous on Disk?

One node read can correspond to one page/block read. If a node holds many keys and pointers, each read eliminates many key intervals. Since page accesses depend on height, B-trees reduce I/O operations compared to low-fanout binary structures.

In exchange, inside each node we need to locate the key or child interval, which can use binary search on the key array with O(log t) CPU comparisons. Analysis should separate:

- **I/O operations:** O(log_t n) nodes/pages.
- **CPU inside node:** depends on how we search among at most 2t-1 keys.
- **Memory:** depends on the keys and pointers stored in each node.

Do not equate CPU comparisons with page reads.

## 8. Example of a Valid B-tree with t = 2

Consider:

~~~text
                    [20 | 40]
                  /     |     \
             [5 | 10] [25|30] [50|60|70]
~~~

Check:

**Occupancy**

- Root has 2 keys, within [1, 3].
- Left leaf has 2 keys, within [1, 3].
- Middle leaf has 2 keys, within [1, 3].
- Right leaf has 3 keys, within [1, 3].

**Child counts**

- Root has 2 keys and exactly 3 children.
- Leaves have 0 children.

**Ordering**

- Left leaf: 5, 10 are both less than 20.
- Middle leaf: 25, 30 lie between 20 and 40.
- Right leaf: 50, 60, 70 are all greater than 40.

**Leaf depth**

- All three leaves are at depth 1.

Thus the tree satisfies the invariants of a B-tree with minimum degree 2.

## 9. Invalid Examples and How to Spot the Fault

### 9.1. Node with Too Few Keys

With t = 3, a non-root node containing 1 key is invalid because min keys = t-1 = 2.

~~~text
                 [40]
                /    \
             [10]    [50 | 60]
~~~

If the child nodes are leaves, the tree still fails occupancy at [10], even though ordering and depth may be valid.

### 9.2. Node with Too Many Keys

With t = 2, max 3 keys per node. Node:

~~~text
[10 | 20 | 30 | 40]
~~~

has 4 keys, violating max keys = 3.

### 9.3. Child Count Not Equal to Key Count Plus One

A node with 2 keys must have 3 children if internal. If it has only 2 children, one key interval is unrepresented; if it has 4 children, one branch has no corresponding interval.

### 9.4. Child Key in the Wrong Interval

~~~text
                    [40 | 70]
                   /    |    \
              [10|20] [50|80] [90|100]
~~~

The middle subtree lies between 40 and 70 yet contains 80, violating ordering even though key/child counts and depth may be valid.

### 9.5. Leaves at Different Depths

If one branch has an extra level while another ends earlier, the B-tree violates the condition that all leaves share the same depth. Having valid key counts at every node cannot compensate for this balance error.

## 10. Split: Restoring the Maximum Limit on Insertion

When inserting into a B-tree, a node may be full. With minimum degree t, a full node has 2t-1 keys. We do not allow it to take another key to reach 2t; instead, we **split**.

Suppose t = 2, full node:

~~~text
[10 | 20 | 30]
~~~

Split around middle key 20:

~~~text
       key 20 is pushed to parent

          [10]       [30]
~~~

If the node is internal, its children are also partitioned accordingly:

~~~text
                 [10 | 20 | 30]
                /    |    |    \
               A     B    C     D

After split:

             [20] promoted to parent
              / \
          [10]   [30]
          / \     / \
         A   B   C   D
~~~

Each of the two new nodes gets t-1 keys; the parent gains one key and one child. If the root itself is full, a new root is created before splitting, increasing height by one.

### 10.1. Why Does Splitting Preserve Equal Leaf Depth?

Splitting a node does not push the leaves below it down an extra level relative to the whole tree, except when splitting the root:

- If a non-root node splits, the two replacement nodes sit at the same depth as the old node; subtrees are redistributed while leaves stay at the same depth.
- If the root splits, a new root is created and the two new child nodes sit one level below the new root; all existing leaves simultaneously increase in depth by 1.

Thus leaves remain at the same level.

### 10.2. Top-Down Insertion

A common algorithm checks whether a child is full before descending into it. If full, split it first. Upon reaching a leaf, the current node is non-full and can insert the key in place.

This avoids having to fix a child node that has already exceeded max occupancy after insertion.

## 11. Borrow and Merge: Restoring the Minimum Limit on Deletion

Deletion can drop a non-root node below t-1 keys. This is **underflow**.

There are two common ways to fix it:

### 11.1. Borrow / Redistribution

If an adjacent sibling node has more than t-1 keys, we can borrow a key via the parent:

- The separator key from the parent moves down into the underflowing node.
- An appropriate key from the sibling moves up to replace the separator key.
- If internal, a corresponding child also moves from the sibling to the underflowing node.

Example illustrating borrowing from the right sibling:

~~~text
Before:
          [20]
         /    \
       [5]   [30 | 40]

After:
          [30]
         /    \
     [5 | 20] [40]
~~~

The left node receives 20 from the parent; 30 from the right sibling moves up to the parent. Key ordering and occupancy are preserved.

### 11.2. Merge

If both siblings are at the minimum bound, borrowing is impossible. We merge:

- The current node.
- A separator key from the parent.
- The sibling node.

With t=2, two minimum nodes each have 1 key; plus the parent key yields 3 keys, matching max 2t-1 = 3.

~~~text
Before:
          [20]
         /    \
       [10]   [30]

After:
             [10 | 20 | 30]
~~~

The parent loses one key and one child. If the parent is the root and becomes empty, the root can be removed and the merged node becomes the new root; height decreases by one.

### 11.3. Why Do Borrow/Merge Preserve Equal Leaf Depth?

Borrowing only moves keys and children between nodes on the same level. Merging combines two sibling nodes on the same level and keeps their subtrees at the same depth. If the root shrinks, all leaves decrease in depth uniformly by one level. Thus the equal-leaf-depth condition is preserved.

## 12. Validating a B-tree in Python

We can verify the three invariant groups using a recursive validator. Node model in the example:

~~~python
class BNode:
    def __init__(self, keys=None, children=None):
        self.keys = [] if keys is None else keys
        self.children = [] if children is None else children
~~~

The validator below uses these conventions:

- t >= 2.
- Unique keys, strictly increasing.
- Empty tree represented by root = None.
- Internal nodes have exactly len(keys)+1 children.
- All leaves have the same depth.
- Lower/upper bounds are passed down from ancestors to verify global ordering.

~~~python
_UNBOUNDED = object()


def validate_btree(root, t):
    if type(t) is not int or t < 2:
        raise ValueError("minimum degree t must be >= 2")

    if root is None:
        return True

    leaf_depth = None

    def visit(node, is_root, depth, lower, upper):
        nonlocal leaf_depth

        if node is None:
            return False

        keys = node.keys
        children = node.children
        key_count = len(keys)

        # 1. Key-count bounds.
        if key_count > 2 * t - 1:
            return False

        if is_root:
            # Non-empty tree: root has at least one key.
            if key_count < 1:
                return False
        elif key_count < t - 1:
            return False

        # 2. Keys in node must be strictly increasing.
        for i in range(1, key_count):
            if not (keys[i - 1] < keys[i]):
                return False

        # 3. Every key must lie within bounds from ancestors.
        for key in keys:
            if lower is not _UNBOUNDED and not (lower < key):
                return False
            if upper is not _UNBOUNDED and not (key < upper):
                return False

        # 4. Leaves have 0 children; all leaves must share the same depth.
        if len(children) == 0:
            if leaf_depth is None:
                leaf_depth = depth
            elif leaf_depth != depth:
                return False
            return True

        # 5. Internal node with k keys must have exactly k+1 children.
        if len(children) != key_count + 1:
            return False

        # Internal root has at least 2 children; non-root has at least t children.
        if is_root:
            if len(children) < 2:
                return False
        elif len(children) < t:
            return False

        # 6. Check each subtree within its corresponding interval.
        for i, child in enumerate(children):
            child_lower = lower if i == 0 else keys[i - 1]
            child_upper = upper if i == key_count else keys[i]

            if not visit(
                child,
                False,
                depth + 1,
                child_lower,
                child_upper,
            ):
                return False

        return True

    return visit(root, True, 0, _UNBOUNDED, _UNBOUNDED)
~~~

### 12.1. Valid Tree Example

~~~python
root = BNode(
    keys=[20, 40],
    children=[
        BNode(keys=[5, 10]),
        BNode(keys=[25, 30]),
        BNode(keys=[50, 60, 70]),
    ],
)

assert validate_btree(root, t=2)
~~~

### 12.2. Invalid Child-Count Example

~~~python
bad_arity = BNode(
    keys=[20, 40],
    children=[
        BNode(keys=[5, 10]),
        BNode(keys=[50, 60]),
    ],
)

assert not validate_btree(bad_arity, t=2)
~~~

The root has 2 keys but only 2 children, whereas exactly 3 children are required.

### 12.3. Invalid Key-Interval Example

~~~python
bad_range = BNode(
    keys=[20, 40],
    children=[
        BNode(keys=[5, 10]),
        BNode(keys=[25, 50]),
        BNode(keys=[60, 70]),
    ],
)

assert not validate_btree(bad_range, t=2)
~~~

Key 50 lies in the middle subtree (20, 40), which is invalid even though occupancy and child counts are right.

### 12.4. Invalid Leaf-Depth Example

~~~python
bad_depth = BNode(
    keys=[20],
    children=[
        BNode(
            keys=[10],
            children=[
                BNode(keys=[5]),
                BNode(keys=[15]),
            ],
        ),
        BNode(keys=[30]),
    ],
)

assert not validate_btree(bad_depth, t=2)
~~~

Leaves 5 and 15 are one level deeper than leaf 30.

### 12.5. Validator Complexity

Let N be the number of nodes and n be the total number of keys:

- Each node is visited once.
- Each key is checked within its node and against ancestor bounds.
- Total time is O(N+n), often written O(n) since the number of nodes cannot exceed keys plus levels.
- Recursion stack is O(h), where for a valid B-tree h = O(log_t n).

This validator assumes keys have a stable comparator and no duplicates. If using a custom comparator or allowing duplicates, adjust bounds and ordering conditions accordingly. The validator also does not check parent pointers because the node model does not store that field.

## 13. Complexity Analysis of Search, Insertion, and Deletion

With minimum degree t, each node has at most 2t children. Height:

\[
h=O(\log_t n).
\]

Basic operations:

| Operation | Levels / I/O | Notes |
| --- | --- | --- |
| Search | O(log_t n) | Read at most one node per level |
| Insert | O(log_t n) node traversals | May split along the path |
| Delete | O(log_t n) node traversals | May borrow/merge along the path |
| Full tree traversal | O(n) | Every key/node visited |
| Find min/max | O(log_t n) | Follow leftmost/rightmost child |

If using binary search inside each node's key array, in-node comparisons are O(log t). Across O(log_t n) levels, total key comparisons are roughly O(log_t n · log t) = O(log n), while node/page accesses are O(log_t n).

In databases, t is usually chosen according to page size and key/pointer size so one node fits in a page or block. The primary goal is reducing page I/O.

## 14. B-tree, 2-3 Tree, and 2-3-4 Tree

These trees are related instances or interpretations of B-trees:

- **2-3 tree:** internal nodes have 2 or 3 children, corresponding to 1 or 2 keys; all leaves share the same depth.
- **2-3-4 tree:** internal nodes have 2, 3, or 4 children, corresponding to 1, 2, or 3 keys; corresponds to a B-tree of minimum degree t=2.
- **General B-tree:** t can exceed 2, giving high fanout suited for pages/blocks.

In a 2-3 tree, non-root nodes have at least 1 key and at most 2 keys. In a 2-3-4 tree, non-root nodes have 1..3 keys. Root and leaf-depth rules must still be applied according to each specific definition.

Do not confuse **B-tree order m** with minimum degree t. If a text uses m as max children, a common convention for non-root nodes is at least ceil(m/2) children and at most m children; key count is child count minus one. Always read the textbook/API definition before applying formulas.

## 15. Common Mistakes

1. **Forgetting the root exception.** The root does not have to meet min t-1 keys like other nodes.
2. **Confusing key count with child count.** An internal node with k keys must have k+1 children.
3. **Giving leaf nodes children.** Leaves have 0 children; only internal nodes have k+1 children.
4. **Checking only occupancy.** Child keys can still sit in the wrong interval.
5. **Checking only child counts.** Leaves can still be at different depths.
6. **Assuming every multiway search tree is balanced.** Equal leaf depth belongs to B-trees or specific balanced structures.
7. **Using the wrong order convention.** Some texts use order as max children, others as max keys; minimum degree t avoids ambiguity.
8. **Not separating the root exception in the validator.** Valid trees can have a root with fewer keys than other nodes.
9. **Splitting but forgetting to promote the median to the parent.** Loses the partition boundary between the two new nodes.
10. **Splitting an internal node without partitioning children.** New nodes no longer have k+1 children.
11. **Borrowing only a key without transferring the corresponding child.** Subtrees can end up in the wrong interval or disconnected.
12. **Merging without removing the separator from the parent.** Parent key/child counts become invalid.
13. **Deleting an empty root without lowering the root to its sole child.** May leave an extra redundant level or misrepresent an empty tree.
14. **Confusing B-trees with B+ trees.** Record placement and leaf structure differ.
15. **Counting height by nodes in one place and edges in another.** Formulas differ by one level when switching conventions.

## 16. Applications and Reading an Actual Node

In a database index, a B-tree node may contain:

- An array of separator keys.
- An array of child page pointers if internal.
- Pointers to records or record identifiers if a leaf or a variant that permits it.
- A header containing active key count, leaf/internal flag, and page info.

For instance, a node with 3 keys has 4 child intervals. When searching for key 55 in node [20, 40, 70], we compare to select interval (40,70), then read the corresponding child. If the key is not in the current node, descend to the child. Each level narrows the search domain.

A physical node may have free space if not yet full. The active key count is logical occupancy; page capacity is the physical limit. The validator checks active key count against t, not byte layout without knowing the page schema.

### 16.1. Why Does Equal Leaf Depth Matter for Queries?

If all leaves share the same depth, both successful and failed searches traverse comparable numbers of levels. This makes page-access latency more predictable and easier to estimate.

If leaves were at different depths, some queries might terminate early while others go deeper. The structure might still be a multiway search tree, but it would no longer have the balance guarantee of a standard B-tree.

## 17. Self-Practice Exercises and Hints

**Exercise 1.** In a B-tree of minimum degree t=2, what are the minimum and maximum key counts in a non-root node?

*Hint:* Minimum t-1=1; maximum 2t-1=3.

**Exercise 2.** An internal node has 4 keys. How many children must it have?

*Hint:* k+1 = 5 children.

**Exercise 3.** With t=3, a non-root node has 2 keys and 3 children. Is it valid in terms of occupancy/arity?

*Hint:* Potentially valid: min keys=2, min children=3; still need to check max bounds, ordering, and leaf depth.

**Exercise 4.** The root is a leaf and has only one key. With t=4, is it valid?

*Hint:* Yes. A leaf root is allowed 1..7 keys; all leaves (just the root) share depth 0.

**Exercise 5.** A node has 3 keys but 3 children. Which invariant does it violate?

*Hint:* An internal node must have 4 children. If it is a leaf, it must have 0 children, not 3.

**Exercise 6.** A B-tree has valid occupancy at every node, yet one leaf is deeper than the others. What do you conclude?

*Hint:* Not a valid B-tree because it violates equal leaf depth.

**Exercise 7.** Why does a B-tree of minimum degree t have height O(log_t n)?

*Hint:* The root has at least 2 children if internal; non-root internal nodes have at least t children; thus the minimum node count grows exponentially with depth.

**Exercise 8.** When splitting a full node of 2t-1 keys, how many keys go into each new node and which key is pushed to the parent?

*Hint:* The median key is pushed up; each of the two new nodes gets t-1 keys.

**Exercise 9.** During deletion, if a node underflows and its sibling has only t-1 keys, why can't it borrow?

*Hint:* The sibling is at minimum occupancy; taking another key would make it underflow. You must merge with a separator from the parent.

**Exercise 10.** A multiway tree has nodes with k keys and k+1 children, yet leaves are at different depths. Is it a B-tree?

*Hint:* No. It can be a multiway search tree, but it lacks the B-tree balance invariant.

## 18. Key Takeaways

- A B-tree is a balanced multiway search tree; this lesson uses the **minimum degree t >= 2** convention.
- Every node has at most **2t-1 keys**; non-root nodes have at least **t-1 keys**.
- An internal node with k keys has exactly **k+1 children**; leaves have 0 children.
- The root has an occupancy exception: a non-empty tree has a root with at least 1 key; an internal root has at least 2 children.
- Keys inside a node strictly increase; each subtree lies within the interval between its two corresponding separator keys.
- **All leaves lie at the same depth**, a crucial balance invariant yielding height O(log_t n).
- Split fixes overflow on insertion; borrow/merge fixes underflow on deletion; operations must preserve occupancy, arity/order, and equal leaf depth simultaneously.
- A B-tree differs from an arbitrary multiway search tree; B+ trees have their own record-storage and leaf-organization rules.
- In performance analysis, separate O(log_t n) page accesses from in-node comparison costs.
- Validators must check all invariant groups, not just key count or child count.

When reading or designing a B-tree, check three questions: **Does each node have enough and not too many keys? Does child count equal key count plus one? Are all leaves at the same depth?** Then verify key ordering and each subtree's interval. These three groups of invariants are the foundation for understanding why B-trees maintain efficient search even at massive data scale.
