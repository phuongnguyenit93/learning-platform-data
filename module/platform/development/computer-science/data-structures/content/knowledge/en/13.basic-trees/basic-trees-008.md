# Representing Trees with Parent–Child Links

> **Chapter:** Basic Trees  
> **Course:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

A folder can contain multiple subfolders; a table of contents has chapters, each with lessons; a parse tree has subexpressions. What these examples share is that objects are organized into a **hierarchy**, where every object (except the root) belongs to exactly one direct parent object.

A **rooted tree** models this relationship using **nodes** and **parent–child edges**. To implement a tree, we must decide in which direction to store links: each node knows its **parent**, each node knows its list of **children**, or both. That choice affects the speed of moving up, moving down, full-tree traversal, moving a branch, memory usage, and the difficulty of preserving invariants.

This lesson focuses on **representing trees using parent–child links**, covering both multi-way and binary trees; it introduces parent arrays, children lists, pointer-based nodes, and the *first-child/next-sibling* technique. The goal of `COMPUTER_SCIENCE_DATA_STRUCTURES` is to understand invariants and operation costs to choose data structures, connecting across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs.

## 1. What Is a Rooted Tree?

A non-empty rooted tree consists of a finite set of nodes with one node designated as the **root**. Every non-root node has exactly **one direct parent**; from the root, following parent → child edges reaches every node. There are no cycles.

Example:

```text
                    A              ← root
                  / | \
                 B  C  D            ← direct children of A
                / \ |
               E   F G              ← leaf nodes

Parent → child relationships:
A → B, A → C, A → D
B → E, B → F
C → G
```

In the illustrated tree:

- `A` is the **root**: it has no parent.
- `B`, `C`, `D` are **children** of `A`; `A` is the parent of all three.
- `E` and `F` are **siblings** because both have parent `B`.
- `E`, `F`, `G`, and `D` are **leaves** because they have no children.
- `A` is an **ancestor** of `E`; `E` is a **descendant** of `A`.
- The **subtree rooted at `B`** consists of `B` and all descendants of `B`, namely `\{B,E,F\}`.

The labels `A`, `B`, ... are node **data**. In a general tree, two different nodes may share the same label. Tree invariants govern **node identity and links**, without automatically requiring unique label values.

### 1.1. Common Terms

| Term | Definition in a rooted tree |
|---|---|
| Root | The unique node with no parent |
| Parent | Node immediately preceding on the path from the root to the current node |
| Child | Node directly linked from a parent node |
| Siblings | Distinct nodes sharing the same parent |
| Leaf | Node with no children |
| Internal node | Node with at least one child |
| Out-degree of a node | Number of direct children of the node |
| Depth | Number of edges from root to node; root has depth 0 |
| Height | Number of edges on the longest path from a node to a leaf in its subtree; a leaf has height 0 |
| Subtree | Selected node together with all of its descendants |
| Forest | Collection of disjoint trees; may have multiple roots |

In the example above, `depth(E)=2`, `height(B)=1`, `height(A)=2`, and `out_degree(A)=3`.

Some sources measure height by **nodes** instead of **edges**. This lesson consistently measures in **edges**; leaves then have height 0. For an **empty tree**, height `-1` can be chosen by convention to make recursive formulas convenient; always state the convention before use.

### 1.2. Ordered vs. Unordered Trees

If `A`'s children list is `[B,C,D]`, it is an **ordered tree**: left-to-right positions of children carry meaning.

```text
children(A) = [B, C, D]    # order matters
```

If the problem cares only about the set of children and not their order, it can be treated as an **unordered tree**. Choosing to store children in a `list`, array, set, or other structure determines whether the "i-th child" operation is defined and efficient.

Do not assume a "binary tree" merely has at most two **arbitrary** children without distinguishing positions: in a **binary tree**, there are two separate slots, **left child** and **right child**, and a node can have only a right child without a left child.

## 2. Parent–Child Invariants

Suppose a tree has `n≥1` nodes, root `r`, and each node `v` has a `parent(v)` field and a set or list `children(v)`.

Core invariants:

1. **Unique root:** `parent(r)=null`; no other node in the tree has `parent=null`.
2. **Every non-root node has one parent:** for every `v≠r`, `parent(v)` is another node in the same tree.
3. **Consistent bidirectional links:** `u` appears in `children(v)` if and only if `parent(u)=v`.
4. **No cycles:** repeatedly following `parent` from any node eventually reaches `r`, without revisiting any node.
5. **All nodes reachable from root:** descending along `children` from `r` visits all `n` nodes exactly once.
6. **No duplicate child identity in the same list:** one physical node must not be listed twice as two independent edges in a standard tree.

A system storing only **parent → child** links cannot directly check invariant 3 in the reverse direction since it lacks a `parent` field. Yet the mathematical requirements "every non-root node has one parent", acyclicity, and reachability from the root must still be maintained in that representation.

### 2.1. The `n-1` Edges Property

In a rooted tree of `n≥1` nodes, the root has 0 incoming edges and every non-root node has one incoming edge from its parent. Thus:

\[
|E|=n-1.
\]

For example, a seven-node tree `A,B,C,D,E,F,G` has six parent–child edges.

**Warning:** checking only `|E|=n-1` is **not enough** to confirm the data is a tree. A structure can contain a cycle in one component and nodes unreachable from the root while total edges still equal `n-1`. You must check both **acyclicity and reachability**.

### 2.2. Three Boundary Cases

**Empty tree** (if allowed by the ADT): has no root node, typically represented by `root=None` and `size=0`.

**Single-node tree:**

```text
     R
parent(R) = None
children(R) = []
size = 1
```

**Multi-node tree:** every non-root node must belong to exactly one children list, and following `parent` must reach the root.

Multiple roots can exist when representing a **forest**; that is not a single-rooted tree under our contract. If you want to combine a forest into one tree, you can create a **virtual root** acting as parent to all old roots; remember to distinguish the virtual root from real data nodes.

## 3. Node Representation with `parent` Field and `children` List

For multi-way trees, an intuitive representation stores on each node:

```text
Node:
    value
    parent            # parent node reference or null
    children          # sequence of child node references
```

Example:

```text
A.parent = null       A.children = [B, C, D]
B.parent = A          B.children = [E, F]
C.parent = A          C.children = [G]
D.parent = A          D.children = []
E.parent = B          E.children = []
F.parent = B          F.children = []
G.parent = C          G.children = []
```

Diagram showing children downward and parent upward:

```text
                parent ↑
          ┌────────────────────┐
          │                    │
          A ── children ──▶ [B, C, D]
                           │
                 B.children ──▶ [E, F]

Each node E, F points parent back to B.
```

### 3.1. Benefits of Storing Both Directions

- From node to **parent**: `O(1)` when `parent` exists.
- From node to **i-th child**: `O(1)` when `children` is an array/list and `i` is valid.
- Iterate over all `k` direct children: `O(k)`.
- Append a new child at the end of the list: usually `O(1)` **amortized** when `children` is a dynamic array.
- Walk from a node back to the root: `O(depth(v))` time.

Drawback: the same edge is represented by **two logical links** (parent holds child, child holds parent), so every mutation must update **both sides in sync**. Forgetting one side leaves the tree inconsistent.

### 3.2. `parent` Is Not Strictly Necessary

A tree storing only `children` still suffices to move **from root downward** and traverse everything. However, if you only hold a reference to a node `v` and need its parent, you may have to search from the root across many nodes: `O(n)` worst case.

The `parent` field is a **secondary index for walking upward**. It trades one extra reference per node and careful update logic for fast upward traversal.

### 3.3. Node Identity Is Not Node Value

Suppose two nodes share `value="A"` yet are two distinct objects. They can sit at different positions in the tree.

```text
        root ("A")
        /
     child ("A")
```

Checking "is this node an ancestor of that node?" must rely on **reference identity** or a unique immutable ID, not merely `node.value == "A"`. In Python, the `is` operator checks object identity.

## 4. Python Example: Parent–Child Tree Structure with Safe Operations

The code below illustrates an **ordered multi-way tree** model; each node has a `parent` field and a `children` list. The code uses Python 3.10+.

### 4.1. Node Declaration and Adding a New Leaf

```python
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Iterator


@dataclass(eq=False, slots=True)
class TreeNode:
    value: str
    parent: TreeNode | None = None
    children: list[TreeNode] = field(default_factory=list)


def add_leaf(parent: TreeNode, value: str) -> TreeNode:
    """Create a parentless node and append it to parent's children list."""
    child = TreeNode(value=value, parent=parent)
    parent.children.append(child)
    return child


def depth(node: TreeNode) -> int:
    """Depth measured in edges from root to node."""
    result = 0
    current = node
    while current.parent is not None:
        result += 1
        current = current.parent
    return result


def root_of(node: TreeNode) -> TreeNode:
    """Find the root by following parent links."""
    current = node
    while current.parent is not None:
        current = current.parent
    return current
```

In `add_leaf`, the child node is a **fresh object**, not yet present in the tree; therefore, it cannot form a cycle or give a node two parents by re-adding the same object. If an API accepts an **existing node**, it must also check ownership, parent status, and cycle risk.

`@dataclass(eq=False)` preserves default object identity equality rather than treating two nodes with the same `value` as equal. `field(default_factory=list)` ensures every node gets its **own children list**, rather than sharing one mutable default list across nodes.

### 4.2. Preorder, Postorder, and Level-Order Traversals

**Preorder**: process the node first, then traverse subtrees left to right.

**Postorder**: traverse all subtrees first, process the node afterward.

**Level-order** (or BFS on a tree): process by increasing depth, preserving left-to-right order at each level.

```python
def preorder(root: TreeNode | None) -> list[str]:
    if root is None:
        return []

    result: list[str] = []
    stack = [root]

    while stack:
        node = stack.pop()
        result.append(node.value)

        # LIFO stack: push reversed so the leftmost child pops first.
        stack.extend(reversed(node.children))

    return result


def postorder(root: TreeNode | None) -> list[str]:
    if root is None:
        return []

    result: list[str] = []
    stack = [(root, False)]

    while stack:
        node, expanded = stack.pop()
        if expanded:
            result.append(node.value)
        else:
            stack.append((node, True))  # process after children
            for child in reversed(node.children):
                stack.append((child, False))

    return result


def level_order(root: TreeNode | None) -> list[str]:
    if root is None:
        return []

    result: list[str] = []
    queue = deque([root])

    while queue:
        node = queue.popleft()
        result.append(node.value)
        queue.extend(node.children)

    return result
```

These functions **assume the representation is a valid tree** with no cycles or multi-parent shared nodes. If two branches point to the same node, it can be processed multiple times; if a cycle exists, traversal may never terminate. On a **general graph**, an appropriate `visited` rule is required; do not apply tree traversal assumptions unchanged to cyclic graphs.

### 4.3. Validating Invariants on the Region Reachable from Root

```python
def validate_tree(root: TreeNode | None) -> int:
    """Return reachable node count if rooted structure is valid."""
    if root is None:
        return 0

    assert root.parent is None
    seen: set[TreeNode] = set()
    stack = [root]

    while stack:
        node = stack.pop()
        assert node not in seen, "cycle or duplicate child reference"
        seen.add(node)

        for child in node.children:
            assert child.parent is node, "broken parent-child link"
            stack.append(child)

    return len(seen)
```

This check catches several errors: pointing back to a seen node, the same node appearing in multiple children lists, and a child failing to point back to its true parent.

**Important limitation:** it can inspect only nodes **reachable from `root`**. If the program retains detached nodes outside the tree yet includes them in a `size` counter, compare `validate_tree(root)` against `size` and/or the managed node set to detect discrepancies. Also, Python `assert` statements can be disabled under optimization flags, so for untrusted input or public APIs, validate and raise explicit exceptions instead of relying solely on `assert`.

### 4.4. Assembling the Sample Tree and Running Small Checks

```python
#          A
#        / | \
#       B  C  D
#      / \ |
#     E   F G

a = TreeNode("A")
b = add_leaf(a, "B")
c = add_leaf(a, "C")
d = add_leaf(a, "D")
e = add_leaf(b, "E")
f = add_leaf(b, "F")
g = add_leaf(c, "G")

assert validate_tree(a) == 7
assert depth(a) == 0
assert depth(g) == 2
assert root_of(f) is a
assert preorder(a) == ["A", "B", "E", "F", "C", "G", "D"]
assert postorder(a) == ["E", "F", "B", "G", "C", "D", "A"]
assert level_order(a) == ["A", "B", "C", "D", "E", "F", "G"]

# Empty root is a valid state if the ADT allows it.
assert validate_tree(None) == 0
assert preorder(None) == []
```

In this example, `children(A)=[B,C,D]`, so preorder, postorder, and BFS preserve the **insertion child order**. If an unordered child container is used, you cannot require the exact same output sequence across every implementation.

## 5. Detaching Branches and Moving Subtrees: Avoiding Cycles

Structural tree operations are harder than merely reading links. A **subtree move** (*reparent/move subtree*) can break both sides of a link or create a cycle if a node is attached under one of its own descendants.

### 5.1. Detaching a Subtree

Given tree:

```text
        A                     A
       / \                   /
      B   C       →         B         C → G
          |
          G

After detaching C from A:
- C.parent = None
- A.children no longer contains C
- C still keeps child G
```

**Detaching the link between `C` and `A`** does not imply deleting all nodes of subtree `C` from memory. If a reference to `C` remains, `C → G` can continue existing as its own tree.

```python
def detach_subtree(node: TreeNode) -> TreeNode:
    """Detach a non-root node and its entire subtree from its old parent."""
    old_parent = node.parent
    if old_parent is None:
        raise ValueError("node is already a root")

    old_parent.children.remove(node)
    node.parent = None
    return node
```

Calling `list.remove(node)` searches the parent's children list, costing `O(degree(old_parent))` in the worst case, and shifting trailing references in the list has the same complexity order.

If the application actively **frees every node** in the removed subtree, account for traversal/deallocation work proportional to the **subtree's node count**. In Python, while references remain elsewhere, nodes are not necessarily freed.

### 5.2. Moving a Subtree Within the Same Tree

Suppose we want to move the subtree rooted at `F` from `B` to `C`:

```text
Before:                  After:

        A                        A
      / | \                    / | \
     B  C  D                  B  C  D
    / \ |                     /  / \
   E   F G                   E  G   F
```

Verify before mutating:

1. `node` is not the root under the function's contract.
2. `new_parent` belongs to **the same tree** if the function only supports intra-tree moves.
3. `new_parent` **does not lie inside `node`'s subtree**, otherwise a cycle is formed.
4. Only after validation do we detach from the old parent and attach to the new parent.

```python
def move_subtree(node: TreeNode, new_parent: TreeNode) -> None:
    """Move a non-root subtree within the same tree."""
    old_parent = node.parent
    if old_parent is None:
        raise ValueError("cannot move the root with this API")

    if root_of(node) is not root_of(new_parent):
        raise ValueError("nodes are in different trees")

    current: TreeNode | None = new_parent
    while current is not None:
        if current is node:
            raise ValueError("would create a cycle")
        current = current.parent

    if old_parent is new_parent:
        return

    old_parent.children.remove(node)
    new_parent.children.append(node)
    node.parent = new_parent


# Using nodes A..G created in the earlier example.
move_subtree(f, c)
assert validate_tree(a) == 7
assert b.children == [e]
assert c.children == [g, f]
assert f.parent is c

assert preorder(a) == ["A", "B", "E", "C", "G", "F", "D"]
assert postorder(a) == ["E", "B", "G", "F", "C", "D", "A"]
assert level_order(a) == ["A", "B", "C", "D", "E", "G", "F"]

# Cannot move C under G, since G is a descendant of C.
try:
    move_subtree(c, g)
except ValueError:
    pass
else:
    raise AssertionError("cycle must be rejected")

# Detach C into an independent tree.
detached_root = detach_subtree(c)
assert detached_root is c
assert c.parent is None
assert validate_tree(a) == 4
assert validate_tree(c) == 3
```

**Complexity of `move_subtree`** as implemented above: walking upward to find roots and check ancestry takes `O(h)` where `h` is tree height; removing from the old parent's children list costs `O(degree(old_parent))`; appending to the new children list is `O(1)` amortized. Total cost is bounded by `O(h+degree(old_parent))` when array shifts/appends are counted by references.

The demo code **does not maintain a tree-wide `size` variable**. If a `Tree` wrapper class tracks node count, an **intra-tree** move keeps `size` unchanged, whereas detaching an `s`-node subtree must subtract `s` from the old tree's `size` and update ownership accordingly. If an auxiliary hash map tracks IDs/nodes, update that map simultaneously.

### 5.3. Why Must the Ancestor Check Happen Before Linking?

Suppose we attach `A` as a child of `G` while `G` is already a descendant of `A`:

```text
A → C → G
↑       |
└───────┘    (cycle)
```

Then following `parent` or traversing from the root may **never terminate**. A check before altering links should walk from `new_parent` upward along `parent`: if it encounters `node` itself, reject the move.

To keep state valid across exceptions or concurrent writers, design operations with transactional/synchronization boundaries; the sequential assignments in the example are **not automatically atomic**. For applications needing stronger guarantees, lock the tree, stage allocations, and provide a rollback strategy.

## 6. Representing Trees with a Parent Array

If nodes have consecutive integer IDs `0..n-1`, we can store an array:

\[
parent[i]=\text{direct parent ID of node }i.
\]

By convention, `parent[root]=-1` and `parent[i]` is a valid index when `i` is not the root.

Tree example:

```text
         0
       /   \
      1     2
     / \     \
    3   4     5

parent = [-1, 0, 0, 1, 1, 2]
index:      0  1  2  3  4  5
```

### 6.1. Pros and Cons

- Know a node's **parent**: `O(1)` via `parent[i]`.
- Find path from node to root: `O(depth(i))`.
- With **only** a parent array, finding all children of node `u` usually requires scanning every element `i` and filtering `parent[i]==u`: `O(n)`.
- Memory for parent links alone: `Θ(n)` integers or IDs.
- Reassigning node `u`'s parent to another ID is an `O(1)` array write, yet **ensuring no cycle is created** and maintaining auxiliary indices can take additional time.

This is a simple representation for algorithms that primarily walk upward or process nodes by ID, yet unsuitable if "list children of u" must be run thousands of times without an auxiliary index.

### 6.2. Building Children Lists from a Parent Array

We can construct `children[u]` by scanning the parent array in **a single pass**:

```python
def children_from_parent(parent: list[int]) -> list[list[int]]:
    n = len(parent)
    result = [[] for _ in range(n)]

    for node, p in enumerate(parent):
        if p == -1:
            continue
        if not 0 <= p < n:
            raise ValueError("parent index out of range")
        result[p].append(node)

    return result


parents = [-1, 0, 0, 1, 1, 2]
children = children_from_parent(parents)
assert children == [[1, 2], [3, 4], [5], [], [], []]
```

Time to build children lists is `O(n)` with `O(n)` extra space, assuming valid indices. However, this short function **does not verify that the parent array describes a valid tree**: it does not check for a unique root, does not detect cycles in disconnected components, and does not verify reachability of all nodes from the root.

### 6.3. Validating Structure from a Parent Array

A stronger validation builds nodes, confirms a single root, connects parent–child links, and traverses from the root:

```python
def tree_from_parent_index(parent_index: list[int]) -> TreeNode | None:
    n = len(parent_index)
    if n == 0:
        return None

    roots = [i for i, p in enumerate(parent_index) if p == -1]
    if len(roots) != 1:
        raise ValueError("a non-empty tree requires exactly one root")

    nodes = [TreeNode(str(i)) for i in range(n)]

    for i, p in enumerate(parent_index):
        if p == -1:
            continue
        if not 0 <= p < n or p == i:
            raise ValueError("invalid parent index")

        nodes[i].parent = nodes[p]
        nodes[p].children.append(nodes[i])

    root = nodes[roots[0]]
    if validate_tree(root) != n:
        raise ValueError("disconnected nodes or a separate cycle")

    return root


built = tree_from_parent_index([-1, 0, 0, 1, 1, 2])
assert preorder(built) == ["0", "1", "3", "4", "2", "5"]

try:
    tree_from_parent_index([-1, 0, 3, 2])
except ValueError:
    pass
else:
    raise AssertionError("disconnected cycle must be rejected")
```

In invalid input `[-1,0,3,2]`, there is a single root 0 and the indicated edge count is still 3 for 4 nodes, yet 2 and 3 point to each other, forming **a disconnected cycle**. Lesson: **right edge count and one root are not enough**; verify reachability of all nodes and no duplicate identity.

The code above illustrates finite inputs; in an API handling untrusted data, add input validation, size limits, and error handling per system requirements.

## 7. Children Lists by ID: Trees as Specialized Adjacency Lists

Instead of allocating an object per node, you can store:

```text
value[i]    = data of node i
parent[i]   = parent ID of node i
children[i] = list of direct child IDs of node i
```

Example:

```text
i     parent[i]    children[i]
0       -1           [1,2]
1        0           [3,4]
2        0           [5]
3        1           []
4        1           []
5        2           []
```

This representation resembles a graph **adjacency list**, yet carries stronger constraints: edges are oriented parent → child, there is one root, no cycles, and every non-root node has one incoming edge.

### 7.1. When Is This Suitable?

- Nodes already have stable **integer IDs** and data is best kept in arrays.
- Need top-down traversal and `O(1)` parent lookup.
- Want to reduce per-object overhead and potentially place data in contiguous memory regions.
- Typically running tree algorithms without needing each node to be an object with methods.

Trade-off: deleting nodes may require renumbering IDs or leaving empty holes; when compacting arrays, all related ID references must be updated. Never mutate array positions while treating those IDs as immutable unless the API specifies a separate mapping layer.

### 7.2. Are Children Ordered or Unordered?

If `children[i]` is a list/array, child order is preserved by insertion or construction order. If `children[i]` is a set, no sibling order is guaranteed. If an application needs children keyed specifically (e.g., folder names), consider a per-node `name → child` map; that alters memory and lookup/insert/delete costs.

Distinguish the **tree structure** from the structure **storing a children list**. Choosing arrays, linked lists, or hash tables per node does not change the tree definition, yet changes child-operation performance.

## 8. First-Child / Next-Sibling Representation

When child counts vary widely, another option is storing only two fields per node:

- `first_child`: its first child, or `null` if childless;
- `next_sibling`: the sibling immediately following it under the same parent, or `null` if it is the last child.

```text
          A
         /|\
        B C D
       / \  \
      E   F  G

A.first_child ─────────▶ B
B.next_sibling ────────▶ C
C.next_sibling ────────▶ D
D.next_sibling ────────▶ null

B.first_child ─────────▶ E
E.next_sibling ────────▶ F
F.next_sibling ────────▶ null

D.first_child ─────────▶ G
```

This is the **first-child/next-sibling** representation, also called *left-child/right-sibling* (LCRS). A tree can branch arbitrarily in node degree, yet with this encoding each node needs only **two main links** to store downward and lateral sibling steps.

### 8.1. LCRS Invariants

For an ordered tree:

1. `first_child(u)` points to `u`'s first child or `null`.
2. From `first_child(u)`, following `next_sibling` visits **exactly the direct children** of `u`, once each, in order.
3. The last child has `next_sibling=null`; there are no loops in the sibling chain.
4. The root has no siblings, so typically `root.next_sibling=null`.
5. Every non-root node appears in **exactly one child chain** of one parent.
6. If `parent` is also stored, every child in `u`'s chain must have `parent=u`.

### 8.2. Cost Analysis

| Operation | LCRS without extra indices |
|---|---|
| Get first child | `O(1)` via `first_child` |
| Get next sibling | `O(1)` via `next_sibling` |
| List all `k` children | `O(k)` |
| Get i-th child | `O(i)` walking the sibling chain |
| Find last child to append at end | `O(k)` without stored last child |
| Prepend child at front | `O(1)` when new node is valid |
| Find parent without `parent` field | Potentially `O(n)` searching from root |
| Remove a known child without knowing previous sibling | Potentially `O(k)` to find preceding sibling |

Storing an extra `last_child` field per parent or `parent` per node speeds up certain operations at the cost of extra references and updating additional invariants.

### 8.3. LCRS Does Not Turn a General Tree into a "Left/Right Binary Tree"

We can **encode** a multi-way tree with two links that look like `left` and `right` of a binary tree, yet their semantics differ:

```text
left  = first child
right = next sibling
```

Thus a node's **`right` is not a direct right child of that node** in the original tree sense. Traversing LCRS with standard binary tree algorithms without decoding the relationship can yield wrong parent–child relations and unintended orders.

## 9. Binary Trees: Left Child, Right Child, and Parent Links

In a **binary tree**, each node has two link positions:

```text
Node:
    value
    left
    right
    parent (optional)
```

Example:

```text
           8
          / \
         3  10
          \   \
           6  14
```

Node 3 has **right child** 6 and no left child. Representing `left=None` and `right=6` preserves positional information; storing simply `children=[6]` would fail to tell whether 6 belongs on the left or right without another convention.

### 9.1. Invariants When Storing `parent`

For every node `u`:

- If `u.left=v` then `v.parent=u`.
- If `u.right=v` then `v.parent=u`.
- Never let `u.left is u.right` point to the same non-`None` node.
- Root has `parent=None`; every non-root node has one parent.
- No cycles, and all managed nodes are reachable from the root.

A **plain binary tree** does not automatically possess **binary search tree (BST)** properties like `key(left)<key(root)<key(right)`. Key order is an **additional invariant** of BSTs. Likewise, binary heaps have parent–child priority properties, yet not every binary tree is a heap.

### 9.2. Short Python Code for a Binary Tree

```python
from dataclasses import dataclass


@dataclass(eq=False)
class BinaryNode:
    value: int
    parent: BinaryNode | None = None
    left: BinaryNode | None = None
    right: BinaryNode | None = None


root = BinaryNode(8)
left = BinaryNode(3, parent=root)
right = BinaryNode(10, parent=root)
root.left = left
root.right = right

leaf = BinaryNode(6, parent=left)
left.right = leaf

assert root.parent is None
assert root.left is left
assert left.right is leaf
assert leaf.parent is left
```

The snippet builds the tree directly to illustrate links; in a real library, use `set_left`/`set_right` methods with pre-checks to prevent accidentally assigning an already-parented node or creating a cycle.

### 9.3. When to Use Binary Nodes Instead of Children Lists?

- When the problem **specifies left/right positions**, such as binary expression trees or BSTs.
- When child positions are fixed at two and `O(1)` access to both slots is needed.
- When an extra invariant like BST ordering or heap property is required.

A general children list allows arbitrary node degrees. A binary tree preserves **two specific child roles**, even when one slot is empty.

## 10. Ownership and Reference Cycles in Memory

When storing both `parent` and `children`, bidirectional reference paths appear in the object graph:

```text
parent.children holds child
child.parent points back to parent
```

This is **not a cycle in the parent → child relation** mathematically: a cycle only arises if following **parent → child edges** leads back to an earlier node. Yet bidirectional object references still form a **reference cycle** in the object graph, which can affect memory management in some languages.

### 10.1. Python

Python's memory manager can collect many reference cycles once no external references remain, yet never assume **detaching a link immediately frees the entire subtree**. If a caller still holds a node, nodes reachable from it can stay alive.

### 10.2. C++: Separating Ownership from Back-References

One design lets **parents own children** via `std::unique_ptr` while children hold a **non-owning** `Node* parent`. This avoids mutual ownership cycles between parent and child.

```cpp
#include <cassert>
#include <memory>
#include <string>
#include <utility>
#include <vector>

struct Node {
    std::string value;
    Node* parent = nullptr;  // back-reference, non-owning
    std::vector<std::unique_ptr<Node>> children;

    explicit Node(std::string v) : value(std::move(v)) {}
};

Node& append_child(Node& parent, std::string value) {
    auto child = std::make_unique<Node>(std::move(value));
    child->parent = &parent;

    Node& reference = *child;
    parent.children.push_back(std::move(child));
    return reference;
}

int main() {
    auto root = std::make_unique<Node>("A");
    Node& b = append_child(*root, "B");
    append_child(*root, "C");
    Node& e = append_child(b, "E");

    assert(b.parent == root.get());
    assert(e.parent == &b);
    assert(root->children.size() == 2);
}
```

In this model, `std::vector<std::unique_ptr<Node>>` may reallocate the buffer of **smart pointers**, yet the heap-allocated `Node` objects owned by `unique_ptr` remain at their own addresses; references to nodes stay valid **as long as the nodes are not erased or destroyed**. Removing a `unique_ptr` owning a subtree can destroy its children; any external `Node*` pointing into the destroyed portion becomes invalid.

**Avoid** using `shared_ptr` in both parent→child and child→parent directions carelessly: strong reference cycles can keep objects uncollected when no external owner remains. If shared ownership is truly needed, one direction usually uses a weak reference like `weak_ptr` with an explicit lifetime contract.

## 11. Memory Cost of Representations

Let `n` be node count and `e=n-1` be edge count of a non-empty tree. Representations typically use **`Θ(n)`** total memory in node count, yet constant factors vary widely.

| Representation | Stored link portion | Notable trade-offs |
|---|---|---|
| **Parent array only** | One parent ID per node, ~`n` IDs | Compact, fast upward walk; finding all children takes `O(n)` without an index |
| **Children lists by ID** | One children list/node and `n-1` child IDs total | Good downward traversal; walking up needs `parent` |
| **Node with `parent` + `children`** | One parent ref/node, one children list/node, `n-1` child refs total | Convenient both ways, object/list overhead |
| **LCRS without parent** | Two refs `first_child` and `next_sibling`/node | Fixed link fields, i-th child walks sibling chain |
| **Binary node `left/right`** | Two child slots/node; optional parent | Fits exact left/right positions |
| **Fixed `k`-ary child array** | `k` slots per node | Fast indexed slot access, wastes null slots on sparse trees |

**Do not infer from `Θ(n)` notation that representations use the same byte count.** References, integer IDs, Python objects, empty vectors, or separately allocated nodes carry very different costs across runtimes and environments.

If each node holds rich metadata (labels, weights, visit flags, timestamps, heights...), separate **data memory** from **link memory** when comparing.

### 11.1. Cache Locality

Parent arrays or contiguous ID arrays can favor full-structure scans. Trees of separately allocated objects can cause scattered memory accesses when chasing `parent` or `children`.

However, locality does not depend solely on the words "array" or "pointer"; it also depends on allocator behavior, node size, traversal order, and data access patterns. A `children` array stores **references** contiguously, yet the **child objects** themselves can still live scattered across memory.

## 12. Complexity Table by Operation

Assume a tree with `n` nodes, height `h`, node `u` having `k=degree(u)` children, and constant-time reference reads/writes. Children lists use dynamic arrays with `O(1)` amortized append; large value copy costs are excluded.

| Operation | `parent + children list` | `parent[i]` array only | LCRS `first_child/next_sibling` |
|---|---|---|---|
| Find parent of known node | `O(1)` | `O(1)` | `O(n)` worst case without extra parent |
| Get first child | `O(1)` if children exist | `O(n)` to scan | `O(1)` |
| List all `k` children | `O(k)` | `O(n)` | `O(k)` |
| Get i-th child | `O(1)` if list and `i` valid | `O(n)` to scan/pick | `O(i)` |
| Append leaf at end of children | `O(1)` amortized | `O(1)` if new ID/slot available | `O(k)` if finding last sibling |
| Detach known child from parent | `O(k)` if `children` is a list | Reassign parent `O(1)` yet creates forest/new root | `O(k)` if finding previous sibling |
| Walk from node to root | `O(depth)≤O(h)` | `O(depth)≤O(h)` | Can be `O(n)` or worse if searching parent each step |
| Traverse entire tree | `O(n)` | `O(n)` after building `children`; scanning parent per node can be `O(n²)` | `O(n)` |
| Find node by label without index | `O(n)` | `O(n)` | `O(n)` |
| Total link memory | `O(n)` | `O(n)` | `O(n)` |

**How to read this table:** "Detaching a child" in a parent array only edits `parent[i]` fast physically yet may produce **two roots**, leaving it no longer a single-rooted tree without a new contract. If the problem requires deleting and freeing the entire subtree, you must also traverse deleted nodes or update capacity tracking.

### 12.1. DFS, BFS, and Auxiliary Space

In a valid `n`-node tree:

- **Recursive DFS** visits each node/edge once: `O(n)` time, `O(h)` call stack.
- **Explicit-stack DFS** pushing pending nodes: `O(n)` time, stack can grow to `O(n)` on general trees with high-degree nodes (e.g., star trees).
- **Explicit-stack DFS holding frame iterators for each active path node** can need only `O(h)` frames, trading off slightly more complex code.
- **BFS** using a queue: `O(n)` time and potentially `O(w)` auxiliary space, where `w` is maximum level width.

Do not assume every explicit-stack DFS uses `O(h)` space: a stack pushing **all unvisited siblings** like `preorder` above can use `O(n)` on a node with `n-1` children.

### 12.2. When Indexing by Value

If frequently querying "find node with ID `x`", add an `id → node` hash map. ID lookup can reach `O(1)` expected time under good hashing assumptions, provided:

- IDs are unique and stable;
- inserting/deleting nodes updates the index too;
- memory grows with node count;
- ID lookup is not claimed as `O(1)` **worst case** for a standard hash map.

This illustrates combining a **tree** and a **hash table** to support operations neither handles optimally alone.

## 13. How Do Rooted Trees Differ from General Graphs?

A rooted tree is a special graph: there is a unique undirected simple path from the root to every node, and choosing parent → child orientation creates a clear hierarchy.

In a general graph, a vertex can have **multiple incoming edges**, multiple distinct paths between vertices, and cycles. Keeping only one `parent` per vertex during DFS/BFS constructs a **traversal tree**, rather than storing every edge of the original graph.

Example:

```text
Graph:
A → B
A → C
B → D
C → D

D has two paths from A:
A → B → D
A → C → D
```

If forcing `D` to have a single parent in a traversal tree, you must pick **B or C**, and cannot represent **both edges into D** in a simple tree while keeping the single-parent invariant.

On cyclic graphs, DFS/BFS typically uses a `visited` set to avoid loops; on valid trees, you can traverse downward without `visited` because invariants exclude cycles and node sharing.

## 14. Applications and Choosing a Representation

### 14.1. Directory Trees

A directory stores a list of child items; each item knowing its parent directory helps walk upward and construct paths. For fast child lookup by name, use `dict[name] → child` instead of scanning a list.

- Requiring unique names within a directory is an extra **domain invariant**, not a rule of all trees.
- Moving a directory must prevent moving a directory into its own subtree.
- Renaming a directory must update any name index.

### 14.2. DOM Trees or UI Hierarchies

A UI node can have multiple **ordered** child components. A `parent` field helps bubble events upward from child nodes; a `children` list helps render top-down from the root.

Clarify whether a component can belong to multiple parents. If a framework lets an object be reused across positions via special mechanisms, that may follow a **different model** than a single-parent physical node tree.

### 14.3. Expression Trees

Expression `(a+b)×c` can look like:

```text
         ×
        / \
       +   c
      / \
     a   b
```

This is a binary tree with clear left/right positions. Postorder gives `a,b,+,c,×`, convenient for evaluation. Not every expression tree has two children at every node: unary operators, variables, and constants can have different degrees.

### 14.4. Search Trees and Heaps

- **BST:** adds a key-ordering invariant across left/right subtrees. Can store `left/right/parent`, requiring a balancing mechanism for `O(log n)` worst-case search/insert/delete bounds.
- **Nearly full complete binary heap:** usually stored **in an array** instead of linked objects; with root at index `0`, parent of `i>0` is `(i-1)//2`, left child `2i+1`, right child `2i+2` if within bounds. This is an example of a tree represented **implicitly by indices**, needing no parent–child pointers.
- **High-branching general trees:** `children` lists or LCRS work better than forcing two left/right slots with different semantics.

### 14.5. Document Structure Trees

A document has parts, sections, and subsections. Parent + children is very natural: walk up for breadcrumb paths, walk down to export content in order. If cross-references between sections in different branches are needed, treat them as **auxiliary edges** rather than mixing them into `children` and giving a node two parents.

## 15. Common Errors and How to Avoid Them

| Error | Consequence | Prevention |
|---|---|---|
| Same node appears in two different children lists | Node has two logical parents; no longer a tree | Check ownership and current parent before attaching |
| Forgetting to update `child.parent` on add/remove | Bidirectional mismatch | Use shared attach/detach APIs |
| Attaching an ancestor as a child of a descendant | Creates a cycle; traversals can hang | Walk from new parent up to root checking for moved node |
| Comparing nodes by `value` only | Two nodes with same label get conflated | Use object identity or immutable IDs |
| Treating `root=None` like a real node | Null attribute access crash | Handle empty tree case separately |
| Calling childless nodes "internal nodes" | Wrong definition | Childless nodes are **leaves** |
| Confusing `depth` and `height` | Wrong edge counts and stack bounds | Define clearly: depth from root; height to farthest leaf |
| Checking only `n-1` edges to conclude a tree | Can miss disconnected cycles or unreachability | Also check unique root, acyclicity, and reachability |
| Storing only parent while forgetting child-lookup cost | Full array scan per child query | Build `children` or secondary index if downward queries are frequent |
| Using LCRS and reading `next_sibling` as right child | Loses parent–child meaning | Follow sibling chain to list children of one parent |
| Deleting a node without accounting for its subtree | Logical leaks or dangling refs | Specify node deletion, subtree detachment, or child promotion |
| Keeping pointers to destroyed nodes | Invalid memory access in manual-memory languages | Design clear ownership/lifetimes |
| Assuming every DFS uses `O(h)` space | Pending-siblings stack can reach `O(n)` | Analyze the specific stack representation |
| Assuming any tree with ≤2 children per node is a BST | BSTs also require key-order invariants | Distinguish binary trees, BSTs, and heaps |
| Mistaking bidirectional object references for tree cycles | Confuses memory refs with parent→child edges | Check cycles along the modeled edge direction only |

## 16. Practice Questions and Hints

**Exercise 1 — Identifying Relationships.** Given tree `A` with children `B,C,D`; `B` with `E,F`; `C` with `G`. State the parent of `G`, siblings of `C`, leaf count, depth of `F`, and height of `A` in edges.

*Hint:* `parent(G)=C`; siblings of C are B and D; leaves are D,E,F,G (4 nodes); depth(F)=2; height(A)=2.

**Exercise 2 — Edge Count.** A rooted tree contains 150 nodes. How many parent–child edges does it have? Why is that edge count **not enough** to confirm input data is a tree?

*Hint:* `149` edges; you still need connectivity from root, acyclicity, and unique parents.

**Exercise 3 — Parent Array.** Given `parent=[-1,0,0,1,1,2]`. Write `children[i]` for each node and give the preorder sequence if children are sorted by increasing index.

*Hint:* `children=[[1,2],[3,4],[5],[],[],[]]`; preorder `0,1,3,4,2,5`.

**Exercise 4 — Invalid Data.** Parent array `[-1,0,3,2]` indicates one root and `n-1` edges. Why is it still not a valid rooted tree?

*Hint:* Nodes 2 and 3 form an isolated cycle; they are unreachable from root 0.

**Exercise 5 — Link Invariants.** A programmer appends `X` to `B.children` without setting `X.parent=B`. Which invariant is broken? Will a downward traversal from the root necessarily catch the bug immediately?

*Hint:* Bidirectional link invariant is broken. A simple downward traversal may still see X; a parent–child consistency validator catches it.

**Exercise 6 — Preventing Cycles.** Given parent–child path `A→C→G`. Why is `G.children.append(A)` forbidden? What check can be run before moving a subtree?

*Hint:* A is an ancestor of G; walking from new parent G up along `parent` hits A, so it must be rejected.

**Exercise 7 — Child Lookup Cost.** Why does a parent array give `O(1)` parent lookup for node `i`, yet listing all children of `u` can take `O(n)`?

*Hint:* The array indexes by **child node**, with no reverse index from parent to children; you must scan for all indices where `parent[i]==u`.

**Exercise 8 — LCRS.** Node `A` has three children in order `B,C,D`. In LCRS, where do `A.first_child`, `B.next_sibling`, `C.next_sibling`, and `D.next_sibling` point?

*Hint:* Respectively B, C, D, and null.

**Exercise 9 — Binary Trees.** Node `P` has only one child, **right child** `Q`. Why can representing `children=[Q]` be insufficient without extra convention?

*Hint:* It loses whether Q is the left or right child. Use `left/right` fields with explicit empty slots.

**Exercise 10 — DFS and Memory.** A star tree has a root and 10,000 leaves. With DFS using a stack pushing **all** children then popping, how large can the stack grow? How does frame-based DFS storing an iterator on the active path differ?

*Hint:* Pushing all children can hold `Θ(n)` pending items. Keeping an iterator per call frame needs only `O(h)` frames (here `h=1`), if each frame stores a reference to the children list and next index.

**Exercise 11 — Detaching a Subtree.** A 20-node tree has a 7-node subtree rooted at `X`. After detaching X into a separate tree, how many nodes does each tree have? Is changing one parent–child link enough to update the `size` fields of both trees?

*Hint:* The old tree has 13 nodes; the detached tree has 7 nodes. Counters/ownership and any auxiliary indices must also be updated.

**Exercise 12 — Distinguishing Trees and Graphs.** In a graph with `A→B`, `A→C`, `B→D`, `C→D`, why can a node D with a single `parent` field not store all original edges as a tree?

*Hint:* D has two incoming edges. A traversal tree can choose one parent for D, yet cannot keep both simultaneously under tree invariants.

**Exercise 13 — Choosing a Representation.** A directory system needs fast child-to-parent navigation and iteration over child items in creation order. Which links should you pick? If fast lookup by name in crowded folders is also added, what structure can you add?

*Hint:* Store `parent` alongside an ordered `children` list; a per-folder `name→child` map can be added and kept synchronized.

**Exercise 14 — Ownership in C++.** Why is having parents own children via `unique_ptr`, while `parent` back-pointers are non-owning, generally safer than strong `shared_ptr` in both directions?

*Hint:* Avoids strong ownership cycles that leak memory. You must ensure `parent` lifetimes and avoid dangling pointers after node destruction.

**Exercise 15 — Heaps and Explicit Links.** A complete binary heap is stored in an array with root at index 0. Compute the parent and child indices of node `i=5`. Why are pointers unnecessary?

*Hint:* Parent `(5-1)//2=2`; left child 11, right child 12 if within bounds. The heap shape invariant lets links be computed from indices.

**Exercise 16 — Cost Table.** A tree has `n` nodes and each node stores a dynamic-array children list. Analyze the time complexity of `add_leaf`, `detach_subtree`, and `move_subtree` in terms of `h` and parent degree.

*Hint:* Appending a leaf at the end is `O(1)` amortized; removing a child from a list is `O(k)`; moving a subtree with ancestor check and list removal is `O(h+k)`. If freeing the whole subtree, add the cost proportional to removed nodes.

---

**Key takeaway:** Representing a tree with **parent–child links** must ensure a unique root, one parent per non-root node, reachability of all nodes from the root, acyclicity, and consistent `parent/children` links. Storing **parent** enables `O(1)` upward access; storing **children** enables descending and subtree traversal; storing both is convenient yet requires synchronized updates. A **parent array** is compact for contiguous IDs, **children lists** support downward traversal, **LCRS** encodes multi-way trees with two links, and **left/right** preserves the two distinct slots of binary trees. Choose a representation based on required operations, tree depth/degree, memory cost, lifetime management, and invariant preservation.
