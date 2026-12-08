# Computing Size, Height, and Aggregating Subtree Information

When looking at a directory tree, you often want to know how many items a folder contains, how many files lie in an entire branch, how long the deepest branch is, or the total byte size of all files beneath it. These questions require more than just traversing the tree; they require **aggregating information from subtrees** to compute the result for a parent node.

The natural approach is **postorder traversal**: process the children first, then use each subtree's result to compute the result for the current node. This is a form of **tree dynamic programming (tree DP)**: each node receives already-computed results from below and combines them into a summary of its own subtree.

In the **Data Structures** module, the **Tree Traversal and Transformation** chapter connects tree invariants with traversal operations, time complexity, and memory usage. This lesson uses general rooted trees, though the formulas also apply to binary trees when each node has at most two children.

## Learning Objectives

After this lesson, you will be able to:

- Define precisely **subtree size**, **height**, **total value sum**, **leaf count**, and **minimum/maximum values**.
- Choose **postorder** when a parent node's result depends on its subtrees.
- Write recursive formulas and implement subtree aggregation in Python.
- Compute results for **every subtree** in a single traversal instead of re-traversing from each node.
- Implement an iterative stack-based version to avoid recursion limits on deep trees.
- Distinguish **bottom-up** properties like height from **top-down** properties like depth.
- Analyze Θ(n) time, O(h) or O(n) auxiliary space, and errors caused by invalid trees, shared nodes, or cycles.

## 1. Subtrees and Questions Requiring Aggregation

A **rooted tree** consists of a root node and ordered subtrees attached to it. For a node `u`, the **subtree rooted at `u`** consists of `u` itself and all descendants of `u`.

Consider a tree with numeric values at each node:

```text
                 5
              /  |  \
             3   8   2
            / \   \
           1   4   7
```

By convention, children are listed left to right. The tree has 7 nodes and 6 edges. Some questions:

- How many nodes are in the subtree at node 3? Answer is 3: consisting of 3, 1, and 4.
- What is the height (in edges) of the subtree at node 8? Answer is 1: longest path 8 → 7.
- What is the sum of values in the subtree at node 3? \(3+1+4=8\).
- How many leaves does the whole tree have? Leaves are 1, 4, 7, and 2—4 in total.
- What is the maximum value in the subtree rooted at 5? Answer is 8.

These results could be computed separately with multiple passes, or we can **compute them once bottom-up** and reuse subtree results.

### Terms to Distinguish

| Term | Definition |
|---|---|
| **Subtree at u** | Node u and all descendants of u. |
| **Subtree size** | Number of nodes in the subtree, including u. |
| **Depth of u** | Number of edges from root to u; root has depth 0. |
| **Height of u** | Number of edges on the longest path from u down to a leaf. |
| **Tree height** | Height of the root node. |
| **Leaf** | A node with no children. |
| **Subtree sum** | Sum of node values in the subtree under the chosen addition operation. |

**Size is not direct child count.** Node 5 has 3 direct children, yet the subtree at 5 has 7 nodes. Node 3 has 2 direct children, yet its subtree size is 3.

## 2. Height and Empty-Tree Conventions

There are two common conventions for height:

- **Edge count:** a leaf has height 0; a single-node tree has height 0.
- **Node count:** a leaf has height 1; a single-node tree has height 1.

Both work, provided you are consistent when writing formulas and handling empty trees. This lesson uses the **edge-counting convention**:

\[
height(u)=
\begin{cases}
0,&u\text{ is a leaf},\\
1+\max\limits_{c\in children(u)}height(c),&\text{otherwise}.
\end{cases}
\]

For an empty tree, we define height as **-1**. That lets us use a single unified formula:

\[
height(u)=1+\max_{c\in children(u)}height(c),
\]

where taking the max over an empty set is defined as -1. If u has no children, the result is \(1+(-1)=0\).

| Structure | Height by edges | Height by nodes |
|---|---:|---:|
| Empty tree | -1 (this lesson's convention) | 0 |
| Single root node | 0 | 1 |
| Root → child | 1 | 2 |
| Root → child → grandchild | 2 | 3 |

Some libraries or textbooks define the height of an empty tree as 0 and a leaf as 1. That is valid if used consistently. When comparing outputs across APIs, check the **root and leaf conventions** first.

## 3. Aggregation Formulas from Subtrees

For a node u with ordered children \(c_1,c_2,\ldots,c_d\), we can compute several quantities:

### Size

\[
size(u)=1+\sum_{i=1}^{d}size(c_i).
\]

The 1 counts node u itself. If u is a leaf, the empty sum is 0, so `size(u)=1`.

### Height

\[
height(u)=
\begin{cases}
0,&d=0,\\
1+\max_i height(c_i),&d>0.
\end{cases}
\]

Only the deepest subtree determines height; do not sum the heights of all children.

### Value Sum

If each node holds a numeric value \(value(u)\):

\[
sum(u)=value(u)+\sum_{i=1}^{d}sum(c_i).
\]

### Leaf Count

\[
leaves(u)=
\begin{cases}
1,&d=0,\\
\sum_{i=1}^{d}leaves(c_i),&d>0.
\end{cases}
\]

Node u counts as a leaf only when it has no children; if it has children, the subtree's leaf count equals the sum of leaf counts of its subtrees.

### Minimum and Maximum

For ordered values:

\[
min(u)=\min\left(value(u),min(c_1),\ldots,min(c_d)\right),
\]

\[
max(u)=\max\left(value(u),max(c_1),\ldots,max(c_d)\right).
\]

If u is a leaf, both `min` and `max` equal u's value.

### Results for the Example

| Node | size | height (edges) | sum | leaves | min | max |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 1 | 0 | 1 | 1 | 1 | 1 |
| 4 | 1 | 0 | 4 | 1 | 4 | 4 |
| 3 | 3 | 1 | 8 | 2 | 1 | 4 |
| 7 | 1 | 0 | 7 | 1 | 7 | 7 |
| 8 | 2 | 1 | 15 | 1 | 7 | 8 |
| 2 | 1 | 0 | 2 | 1 | 2 | 2 |
| 5 | 7 | 2 | 30 | 4 | 1 | 8 |

Rows are computed from the leaves up to the root. Upon reaching node 5, results for the subtrees at 3, 8, and 2 are all already available.

## 4. Why Must We Use Postorder?

**Postorder** processes subtrees before the parent node:

1. Traverse the first subtree.
2. Traverse the second subtree, continuing through all children.
3. After all subtrees finish, process the current node.

For the sample tree:

```text
             5
          /  |  \
         3   8   2
        / \   \
       1   4   7

Postorder: 1, 4, 3, 7, 8, 2, 5
```

When processing node 3, results at 1 and 4 are ready. When processing 5, results at 3, 8, and 2 are all ready. That is the exact order required by the aggregation formulas.

### Comparison with Preorder and Level-Order

- **Preorder:** processes parent before children. Fits passing information top-down from parent to children, such as computing depth or root paths.
- **Postorder:** processes children before parent. Fits cases where parent results depend on child results, such as subtree size, height, sum, or maximum.
- **Level-order/BFS:** processes level by level. Useful for edge distance from the root or per-level statistics.

Not every tree computation uses postorder. Ask: **does the result at a node depend on data from its parent or from its children?** Child-dependent means bottom-up; parent-dependent means top-down.

## 5. Python Implementation: Computing a Rooted Tree Summary

We use a general tree with a child list. Each node has an integer value and an ordered list of child nodes.

```python
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(eq=False)
class TreeNode:
    value: int
    children: list[TreeNode] = field(default_factory=list)


@dataclass(frozen=True)
class TreeSummary:
    size: int
    height: int       # Edge count; empty tree has height = -1.
    total: int
    leaves: int
    minimum: int | None
    maximum: int | None


def summarize(root: TreeNode | None) -> TreeSummary:
    if root is None:
        return TreeSummary(
            size=0,
            height=-1,
            total=0,
            leaves=0,
            minimum=None,
            maximum=None,
        )

    size = 1
    height = 0
    total = root.value
    leaves = 1 if not root.children else 0
    minimum = root.value
    maximum = root.value

    for child in root.children:
        child_result = summarize(child)

        size += child_result.size
        height = max(height, child_result.height + 1)
        total += child_result.total
        leaves += child_result.leaves

        # child_result is non-empty because child is a real node.
        assert child_result.minimum is not None
        assert child_result.maximum is not None
        minimum = min(minimum, child_result.minimum)
        maximum = max(maximum, child_result.maximum)

    return TreeSummary(
        size=size,
        height=height,
        total=total,
        leaves=leaves,
        minimum=minimum,
        maximum=maximum,
    )


root = TreeNode(5, [
    TreeNode(3, [TreeNode(1), TreeNode(4)]),
    TreeNode(8, [TreeNode(7)]),
    TreeNode(2),
])

result = summarize(root)

assert result == TreeSummary(
    size=7,
    height=2,
    total=30,
    leaves=4,
    minimum=1,
    maximum=8,
)
```

### Why Does This Require Only One Pass?

Each call `summarize(child)` returns a summary of the entire subtree. The parent simply combines those summaries; it **never re-traverses all descendants** of each child.

Every node is processed once, and every parent–child link is traversed once. For `n` nodes, time is **Θ(n)**.

The function retains only one child's result at each step, so auxiliary recursion-stack memory is **O(h+1)**, where `h` is height in edges. On very deep trees, Python's recursion limit can be hit; use the iterative approach in Section 7.

### Empty Trees and Neutral Values

When `root is None`, the example returns:

- `size = 0`
- `height = -1` under edge-counting convention
- `total = 0`
- `leaves = 0`
- `minimum = None`
- `maximum = None`

Do not set min/max of an empty tree to 0 if 0 can be a valid data value. Using `None` to represent "no value to compare" is clearer.

## 6. Computing Summaries for Every Subtree in One Postorder Pass

Sometimes you do not need only the root's result. For instance, a directory UI shows **item count and byte size for each folder**; a parser needs the **height of each syntax node**; an optimizer evaluates the size of each branch.

We can store a `TreeSummary` for **every node** in a lookup map:

\[
summary[u]=\text{aggregated info for the subtree at }u.
\]

Because `TreeNode` uses `eq=False`, node objects serve as dictionary keys by identity. This matters when two distinct nodes hold the same `value`.

```python
def summarize_all(root: TreeNode | None) -> dict[TreeNode, TreeSummary]:
    """Compute summary for every node via iterative postorder.

    Precondition: input is a valid tree, each node has at most one parent.
    """
    if root is None:
        return {}

    summaries: dict[TreeNode, TreeSummary] = {}
    color: dict[TreeNode, int] = {}
    stack: list[tuple[TreeNode, bool]] = [(root, False)]

    while stack:
        node, expanded = stack.pop()

        if not expanded:
            if node in color:
                raise ValueError("Structure has a cycle or shared node")

            color[node] = 1  # Descending, not yet finished aggregating.
            stack.append((node, True))

            # Push reversed to process left child before right child.
            for child in reversed(node.children):
                stack.append((child, False))

        else:
            size = 1
            height = 0
            total = node.value
            leaves = 1 if not node.children else 0
            minimum = node.value
            maximum = node.value

            for child in node.children:
                child_result = summaries[child]

                size += child_result.size
                height = max(height, child_result.height + 1)
                total += child_result.total
                leaves += child_result.leaves

                assert child_result.minimum is not None
                assert child_result.maximum is not None
                minimum = min(minimum, child_result.minimum)
                maximum = max(maximum, child_result.maximum)

            summaries[node] = TreeSummary(
                size=size,
                height=height,
                total=total,
                leaves=leaves,
                minimum=minimum,
                maximum=maximum,
            )
            color[node] = 2  # Aggregation complete.

    return summaries


all_summaries = summarize_all(root)

assert all_summaries[root].size == 7
assert all_summaries[root.children[0]].size == 3
assert all_summaries[root.children[1]].height == 1
assert all_summaries[root.children[2]].leaves == 1
```

Here the stack stores `(node, expanded)` pairs:

- When `expanded=False`, we mark the node as active, push a completion event onto the stack, and push its children.
- When `expanded=True`, all children already have results; we combine them and save the summary for the current node.

The `color` map detects if a node is seen a second time. In a valid tree, there are no cycles and no child is shared by two parents. If seen again, the function raises an error instead of silently aggregating a non-tree structure.

**Cost:** Θ(n) time and O(n) worst-case memory for the result map, colors, and explicit stack. In return, it avoids Python's recursion limit and provides results for every subtree.

## 7. Using an Explicit Stack for Deep Trees

The recursive version is short and readable, but call depth depends on tree height. On a degenerate tree:

```text
A
|
B
|
C
|
D
|
...
```

we have `h=Θ(n)`. In Python, a very deep tree can trigger `RecursionError` before finishing, even though the theoretical complexity is O(n).

The `summarize_all` version in the previous section uses **iterative postorder**, avoiding the language's call stack. It maintains an explicit stack, which in the worst case holds O(n) entries.

Another option is a two-pass traversal:

1. Obtain a preorder or DFS order using a stack.
2. Reverse that order so children precede parents.
3. Iterate through the reversed list and compute summaries from already-computed child results.

```python
def summarize_all_two_pass(
    root: TreeNode | None,
) -> dict[TreeNode, TreeSummary]:
    if root is None:
        return {}

    order: list[TreeNode] = []
    stack = [root]

    while stack:
        node = stack.pop()
        order.append(node)
        stack.extend(node.children)

    summaries: dict[TreeNode, TreeSummary] = {}

    for node in reversed(order):
        size = 1
        height = 0
        total = node.value
        leaves = 1 if not node.children else 0
        minimum = node.value
        maximum = node.value

        for child in node.children:
            sub = summaries[child]
            size += sub.size
            height = max(height, sub.height + 1)
            total += sub.total
            leaves += sub.leaves
            assert sub.minimum is not None and sub.maximum is not None
            minimum = min(minimum, sub.minimum)
            maximum = max(maximum, sub.maximum)

        summaries[node] = TreeSummary(
            size, height, total, leaves, minimum, maximum
        )

    return summaries


two_pass = summarize_all_two_pass(root)
assert two_pass[root] == result
```

The initial DFS order need not be postorder. **Reversing a preorder-like DFS order** places every descendant before its ancestors, which suffices for bottom-up tree aggregation. For ordered trees, sibling order in the reversed list is flipped, though the aggregations here (addition, min, max) are order-independent. If the combination operation is order-sensitive, preserve or restore child order when aggregating.

Both iterative versions take Θ(n) time and O(n) memory for the order/result structures. The postorder event version directly models completion timing; the two-pass version can be simpler when a suitable DFS sequence is already handy.

## 8. Aggregating First-Child / Next-Sibling Trees

In the **first-child/next-sibling (FCNS)** representation, each node has:

- `first_child`: the first child.
- `next_sibling`: the next sibling sharing the same parent.

When computing general-tree statistics at node `u`, you must aggregate **each subtree of u** by starting at `u.first_child` and following the sibling chain. Never treat `u.next_sibling` as a subtree of `u`.

```text
u.first_child -> c1 -> c2 -> c3 -> None
                  |     |     |
               subtree subtree subtree
```

A recursive function can look like:

```python
@dataclass(eq=False)
class FCNode:
    value: int
    first_child: FCNode | None = None
    next_sibling: FCNode | None = None


def summarize_fc(root: FCNode | None) -> TreeSummary:
    """Summarize a tree rooted at root; does not process root.next_sibling."""
    if root is None:
        return TreeSummary(0, -1, 0, 0, None, None)

    size = 1
    height = 0
    total = root.value
    leaves = 0
    minimum = root.value
    maximum = root.value

    child = root.first_child
    if child is None:
        leaves = 1

    while child is not None:
        sub = summarize_fc(child)
        size += sub.size
        height = max(height, sub.height + 1)
        total += sub.total
        leaves += sub.leaves
        assert sub.minimum is not None and sub.maximum is not None
        minimum = min(minimum, sub.minimum)
        maximum = max(maximum, sub.maximum)

        child = child.next_sibling

    return TreeSummary(size, height, total, leaves, minimum, maximum)
```

In this function, `summarize_fc(child)` processes only the **subtree rooted at `child`**, not `child`'s siblings. The `while` loop handles walking the current node's sibling chain.

**Height invariant:** descending from parent to `child` adds 1 edge to subtree height; moving from `child` to `next_sibling` **does not increase height** because it is not a parent–child edge.

Complexity remains Θ(n) time and O(h+1) recursion stack on valid trees. If called on a node in the middle of a sibling chain rather than a subtree root, the result still describes only that node's subtree; its siblings are not included.

## 9. General Aggregation: A Node Combines Child Summaries

The quantities above are specific instances of a general pattern:

\[
S(u)=combine(value(u),S(c_1),S(c_2),\ldots,S(c_d)).
\]

`S(u)` is the **summary** of the subtree at u. The `combine` function determines how the current node's data is merged with results from its children.

Examples:

| Summary | Node data | How child results combine |
|---|---|---|
| Node count | 1 | Sum child sizes. |
| Value sum | `value(u)` | Sum child totals. |
| Height | 0 | Take max of `height(child)+1`. |
| Leaf count | 1 if u is leaf, else 0 | If u has children, sum child leaf counts. |
| Minimum value | `value(u)` | Take min with each child's minimum. |
| Maximum value | `value(u)` | Take max with each child's maximum. |
| Nodes matching predicate P | 1 if P(u), else 0 | Sum child counts. |

You can pack multiple fields into a summary while preserving Θ(n) time, provided total combination cost stays O(1) per processed node/child. If a summary stores a list of all descendant labels and concatenates lists at every parent, total cost can exceed O(n) due to **repeated data copying**.

### Combination Operations Can Depend on Child Order

For sum, min, and max, reordering children does not change the result. However, some aggregations are **order-sensitive**:

- Serializing a tree into a string.
- Joining tokens from left to right.
- Generating expressions or source code from a syntax tree.
- Building lists of paths in left-to-right order.

In those cases, summaries must be combined in the exact child order; do not arbitrarily reverse lists or process in parallel and merge out of order.

## 10. How Does Bottom-Up Differ from Top-Down?

Not all node properties are aggregated from children.

### Bottom-Up: Uses Subtree Results

Examples:

- Subtree size.
- Height.
- Sum, min/max of descendants.
- Leaf count.
- Count of nodes matching a condition in the subtree.
- Longest downward path from the node.

These values require knowing the results below first, so they usually use **postorder**.

### Top-Down: Propagates Information from Parent to Children

Examples:

- Node depth.
- Path from root to node.
- Sum of values along the path from root to node.
- Inherited permissions or environment settings from a parent.
- Count of ancestors matching a condition.

Depth satisfies:

\[
depth(root)=0,\qquad depth(child)=depth(parent)+1.
\]

Either preorder or BFS can propagate depth from parent to child:

```python
def depths(root: TreeNode | None) -> dict[TreeNode, int]:
    if root is None:
        return {}

    result = {root: 0}
    stack = [root]

    while stack:
        node = stack.pop()
        for child in node.children:
            result[child] = result[node] + 1
            stack.append(child)

    return result


depth_map = depths(root)
assert depth_map[root] == 0
assert depth_map[root.children[0]] == 1
assert depth_map[root.children[0].children[1]] == 2
```

You can combine **two passes**: a top-down pass for depth and a bottom-up pass for size/height. If each pass visits each node once, total time remains Θ(n).

### When Are Two Passes Needed?

Suppose you want to compute **each subtree's fraction of the total tree size** at every node. You need:

1. Compute the total tree size (or root size).
2. Compute each subtree's size.
3. Use the root size as the denominator for the ratio.

When information depends on both ancestors and descendants, a single postorder pass may not suffice; determine dependency direction before choosing the traversal.

## 11. Computing Extended Quantities

Once the basic formula is clear, additional summaries can be added.

### Count of Nodes Satisfying a Predicate

For example, counting even-valued nodes:

\[
even(u)=\mathbf{1}[value(u)\bmod 2=0]+\sum_{c}even(c).
\]

where \(\mathbf{1}[P]\) equals 1 if P is true and 0 if false. Each node checks the condition once.

### Longest Path from a Node Down to a Leaf

If every edge has weight 1, this is simply edge-count height:

\[
down(u)=
\begin{cases}
0,&u\text{ is a leaf},\\
1+\max_c down(c),&\text{otherwise}.
\end{cases}
\]

If each edge has weight \(w(u,c)\), replace with:

\[
down(u)=\max_c\left(w(u,c)+down(c)\right),
\]

with an appropriate base value for leaves. When negative weights exist or paths may stop at the current node, define valid paths and base values explicitly.

### Tree Diameter

**Diameter** is the number of edges on the longest path between any two nodes. It can be computed bottom-up by tracking the two longest downward branches from each node:

- Let `h_1` be the longest branch from u down through a child.
- Let `h_2` be the second-longest branch from u down through a child.
- The longest path passing through u has length `h_1+h_2`.
- The diameter of the subtree at u is the maximum of the diameters of its subtrees and `h_1+h_2`.

Handle leaves carefully, as they have zero or only one branch. This is a classic case where a summary requires **multiple fields** (height and diameter), since height alone is insufficient to compute the parent's diameter.

## 12. Time and Memory Complexity

Let `n` be the node count, `h` be height in edges, and `d(u)` be the number of direct children of node u. For a valid tree:

\[
\sum_{u\in V}d(u)=n-1.
\]

If each node is processed once and each child link is examined once:

\[
T(n)=\Theta(n).
\]

### Cost Table

| Approach | Time | Auxiliary memory | When suitable |
|---|---:|---:|---|
| Recursive, returns root summary only | Θ(n) | O(h+1) call stack | Tree not too deep, only root result needed. |
| Recursive, stores summary for all nodes | Θ(n) | O(n) result map + O(h+1) stack | Need to query many subtrees after one pass. |
| Iterative postorder with expand/close events | Θ(n) | O(n) worst case | Deep trees needing summaries for every node. |
| Two-pass: DFS then reversed order | Θ(n) | O(n) order + summary map | Suitable DFS order already available. |
| Re-traversing each subtree separately | Can be O(n²) | Varies by implementation | Generally avoided for nested subtrees. |

**Why can computing each subtree separately take O(n²)?** Consider a single-path tree of n nodes. If for each node you re-traverse its entire subtree to compute size, the number of node visits is:

\[
n+(n-1)+(n-2)+\cdots+1=\Theta(n^2).
\]

Postorder saves child results and reuses them, processing each node once and reducing time to Θ(n).

### Does Memory Depend on Branching Factor?

The recursive function in Section 5 loops over children and retains only one child's summary at a time, so stack memory scales with depth **O(h+1)**. If instead you build a list of summaries for all children in each frame, a node with millions of children spikes temporary frame memory to O(d).

A summary table for all nodes is O(n) because it stores one entry per node. That is **required output storage**, not merely auxiliary traversal stack.

### Cost of the Combination Operation

The Θ(n) bound assumes total combination work across all children is O(n). If every node concatenates a string containing all descendants, total length of intermediate strings can hit Θ(n²) on skewed trees. Choose **compact** summaries (numbers, min/max, counts, a few indices) or shared structures when holding large data.

## 13. Tree Invariants and Invalid Data

The formulas above assume the input is a **true tree**, not an arbitrary graph.

A valid rooted tree requires:

1. One root.
2. Every non-root node has exactly one parent.
3. No cycles.
4. Every node in the tree is reachable from the root.
5. No node object appears in the child lists of two different parents.

If there is a cycle, a recursive function can recurse infinitely. If a node is shared by two parents, size calculation can **count that node twice** along paths, whereas a DAG requires different aggregation rules.

### Structural Validation During Traversal

The `summarize_all` version uses a `color` map:

- Color 1: node opened but not yet finished; encountering it again usually indicates a cycle.
- Color 2: node already finished; encountering it again shows the node is referenced from multiple places or has duplicate edges.

On a valid tree, each node is opened once. This check uses O(n) memory; if the system already enforces invariants in attach/detach APIs, full validation may not need repeating on every aggregation.

**Do not use node values as visited markers.** Two distinct nodes can share the same value. Track object **identity** or a guaranteed unique ID.

### FCNS Case

For FCNS, additionally verify:

- The `next_sibling` chain has no cycles.
- Each node belongs to only one child list.
- The root of a standalone tree has no `next_sibling`.
- `first_child` and sibling chains do not link back to ancestors.
- Sibling links are not treated as parent–child edges when computing size/height.

A cyclic sibling chain can cause `while child is not None` to run forever even if parent–child depth looks small.

## 14. Application Example: Total Size of a Directory Tree

A directory holds files and subdirectories. Suppose:

- A file has a size in bytes.
- A directory's size equals the sum of sizes of all files inside it, directly or via subdirectories.
- An empty directory has total size 0.

This is a natural bottom-up aggregation:

\[
bytes(u)=own\_bytes(u)+\sum_{c\in children(u)}bytes(c).
\]

In the data model, a directory can have `own_bytes` 0, while a leaf file carries its file size. For simplicity, we use an integer-sized node holding its own byte count, and any node may have children.

```python
@dataclass(eq=False)
class FileNode:
    name: str
    own_bytes: int = 0
    children: list[FileNode] = field(default_factory=list)


def total_bytes(node: FileNode | None) -> int:
    if node is None:
        return 0

    total = node.own_bytes
    for child in node.children:
        total += total_bytes(child)
    return total


documents = FileNode("documents")
reports = FileNode("reports")
images = FileNode("images")

documents.children.extend([reports, images])
reports.children.append(FileNode("q1.pdf", own_bytes=1200))
reports.children.append(FileNode("q2.pdf", own_bytes=1800))
images.children.append(FileNode("logo.png", own_bytes=5000))

assert total_bytes(documents) == 8000
assert total_bytes(reports) == 3000
```

If an application needs to display the total size **of every directory**, use the node-keyed summary variant from Section 6. If only the root directory's total is needed, a single-number recursive function suffices.

In real filesystems, decide how to handle **hard links, symbolic links, mount points, and reference cycles**. A logical directory tree is not necessarily a simple object tree if the same file is reachable from multiple paths. In that case, you need identity rules and loop detection to avoid double counting or cycling.

## 15. Common Pitfalls in Tree Aggregation

1. **Using preorder for child-dependent formulas:** the parent is computed before child summaries are ready.
2. **Confusing size with direct child count:** size includes all descendants plus the current node itself.
3. **Summing heights of all children:** height takes the longest branch, not the sum.
4. **Forgetting to add 1 for the parent–child edge:** makes height off by one level.
5. **Mixing edge-counting and node-counting conventions:** a leaf has height 0 or 1 depending on convention; state it explicitly.
6. **Leaving empty-tree values undefined:** size 0, sum 0, leaves 0; min/max should be `None` or an absent-value representation.
7. **Re-traversing subtrees for every node:** can turn an Θ(n) algorithm into Θ(n²).
8. **Not saving child summaries when computing the parent:** recomputing loses the benefit of tree DP.
9. **Storing large descendant lists in every summary:** copies data repeatedly and inflates memory/time.
10. **Using labels as identity:** two nodes with the same value are not the same node.
11. **Ignoring deep trees:** recursion can hit language limits; use an explicit stack when necessary.
12. **Skipping cycle or shared-node checks:** functions may loop infinitely or miscount.
13. **Mishandling FCNS:** counting sibling links as a new height level.
14. **Confusing depth with height:** depth measures downward from the root; height measures downward from the node to a leaf.
15. **Assuming all aggregations are order-independent:** string joining, serialization, and expressions must preserve child order.
16. **Ignoring combination cost:** a single pass can still exceed O(n) if each node copies all descendant results.

## 16. Self-Check Exercises

Use the following tree for Questions 1–5:

```text
             6
          /  |  \
         2   9   4
        / \      |
       1   3     8
```

**Q1.** Compute the node count, edge count, leaf count, and height (edge-counting convention) of the entire tree.

**Q2.** Compute `size`, `height`, and `sum` of the subtrees rooted at node 2, node 9, and node 4.

**Q3.** Write the postorder sequence of the tree above. Why must node 6 be processed after nodes 2, 9, and 4?

**Q4.** If height is measured in number of nodes instead of edges, what is the height of the tree above? What is the height of a single-node tree under this new convention?

**Q5.** An algorithm re-traverses each node's entire subtree to compute size. On an n-node path tree, what is the asymptotic order of total visits? What order does postorder reusing child results reduce it to?

**Q6.** Write the recursive formula for the count of nodes with even values in the subtree at u.

**Q7.** When should preorder or BFS be used instead of postorder to compute properties? Give a top-down example.

**Q8.** Why does a function computing summaries for every node need a dictionary keyed by node identity rather than by value if two nodes can hold the same value?

**Q9.** In FCNS, a node u has child chain `A -> B -> C`. When computing height at u, why does stepping from A to B via `next_sibling` not add 1 to the height?

**Q10.** Recursive `summarize(root)` runs in Θ(n) time, yet may still fail on a tree with n=100,000 nodes. What is the cause and what is the alternative?

**Q11.** A DAG has the same node X referenced by two parent nodes. Why can a tree aggregation algorithm count X twice? To handle a DAG, what must be redefined?

**Q12.** To compute tree diameter bottom-up, why is storing only the `height` of each subtree insufficient to synthesize the parent's diameter?

**Q13.** When summing directory sizes, a symbolic link may point back to an ancestor directory. What rule must the system add to prevent infinite loops?

**Q14.** Compare the auxiliary memory of (a) a recursive function returning only the root summary and (b) an iterative function storing summaries for every node.

### Answer Hints

1. **7 nodes**, **6 edges**, **4 leaves** (1, 3, 9, 8), height **2 edges**.
2. Subtree 2: size 3, height 1, sum 6. Subtree 9: size 1, height 0, sum 9. Subtree 4: size 2, height 1, sum 12.
3. Postorder: **1, 3, 2, 9, 8, 4, 6**. Node 6 needs summaries of its three subtrees before computing size/height/sum.
4. Measured in nodes, tree height is **3**; a single-node tree has height **1**.
5. Total visits equal \(n+(n-1)+\cdots+1=\Theta(n^2)\). Postorder saving child results visits each node/edge once: **Θ(n)**.
6. \(even(u)=\mathbf{1}[value(u)\bmod 2=0]+\sum_{c\in children(u)}even(c)\).
7. When parent info flows down to children. E.g., depth: root has depth 0, each child gets parent depth + 1; preorder DFS or BFS works.
8. Two nodes with the same value are still two distinct objects; keying by value overwrites summaries. Key by identity or unique ID.
9. `next_sibling` links **two children of the same parent**, not a parent–child edge. Only descending from u to `first_child` adds 1 to height.
10. Call depth can be Θ(n) and exceed Python's recursion limit. Use an explicit stack / iterative postorder or another non-recursive algorithm.
11. Following both parent edges adds X to both branches; that is path-counting semantics rather than distinct-node counting. For a DAG, define whether to count **paths**, **distinct nodes**, or shared values, and use memoization/visited with matching combination rules.
12. Diameter may lie entirely inside one subtree or pass through the parent by joining its two deepest downward branches. You must store both **height** and **diameter** for each subtree.
13. Detect cycles / track visited identity, define whether to follow symbolic links, and enforce loop-handling rules to avoid revisiting ancestors.
14. (a) O(h+1) call stack with incremental combining; (b) O(n) worst-case for the summary map and explicit stack, in exchange for per-node results and avoiding call-stack limits.

## Takeaways

Properties such as **subtree size, height, sum, min/max, and leaf count** are computed naturally with **bottom-up postorder**: process all children first, then combine their summaries at the parent node.

For node u:

\[
size(u)=1+\sum_c size(c),\qquad
height(u)=
\begin{cases}
0,&u\text{ is a leaf},\\
1+\max_c height(c),&\text{otherwise},
\end{cases}
\]

\[
sum(u)=value(u)+\sum_c sum(c).
\]

When each node and link is processed once, time is **Θ(n)**. If only the root result is needed, recursion uses O(h+1) stack memory; if all subtree results are needed, store an O(n) summary map or use iterative postorder to avoid recursion limits. **Depth** and parent-inherited attributes are usually **top-down** problems—do not confuse them with bottom-up height.

Before aggregating, confirm the input is a **valid tree**: one root, one parent per non-root node, no cycles, and all nodes reachable from the root. In first-child/next-sibling representation, **`next_sibling` is not a parent–child edge**; only `first_child` adds another height level.
