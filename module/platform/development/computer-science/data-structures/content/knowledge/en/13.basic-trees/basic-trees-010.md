# Representing General Trees with Children Lists or First-Child / Next-Sibling

A **rooted general tree** allows each node to have **any number of children**: none, one, or very many. A folder can contain hundreds of subfolders; a node in an expression tree can hold operands; a UI hierarchy item can contain dozens of nested components. Knowing only the **binary tree** structure with `left` and `right`, we need a more flexible representation.

Two common approaches are:

1. **Children list**: each node directly holds a list of references to all of its child nodes.
2. **First-child / next-sibling** (also called *left-child/right-sibling*, abbreviated **FCNS** or **LC-RS**): each node keeps only two references, `first_child` and `next_sibling`. Children of the same parent are chained into a sibling list.

Both represent the same **rooted ordered tree**, yet differ in access costs, insertions/deletions, and memory layout. This is a classic topic in the **Basic Trees** chapter of the data structures module: from one **abstract data type**, we have multiple **implementations**, each protecting invariants and evaluated by both time and space.

## Learning Objectives

After this lesson, you will be able to:

- Explain rooted general trees, parent/child/sibling nodes, node degree, leaves, depth, and height.
- Draw the same tree using **children list** and **first-child/next-sibling** without changing child order.
- State and verify invariants: single root, one parent per non-root node, no cycles, and all nodes reachable from the root.
- Distinguish `first_child` from `next_sibling`: only the **first child** is a parent–child edge; `next_sibling` links children of the **same parent**.
- Implement trees in Python and convert back and forth between both representations in **O(n)** time.
- Traverse preorder, postorder, and level-order via DFS/BFS; analyze auxiliary memory and handle very deep trees.
- Compare costs of prepending, getting the i-th child, finding the previous sibling, and deleting/moving branches; pick a representation per problem.

## 1. Specification of a Rooted General Tree

A rooted tree `T=(V,E)` consists of a node set `V` and parent–child relationships `E` satisfying:

1. If non-empty, there is **exactly one root node** `root`.
2. Every non-root node has **exactly one parent**.
3. No cycles exist along parent–child edges.
4. All nodes are reachable downward from the root.
5. For a tree of `n` nodes, the number of parent–child edges is **`n-1`** when `n≥1`.

An empty tree can be represented by `root = None`; in some applications, non-emptiness is a strict precondition.

We consider an **ordered rooted tree**: for each node, its children are ordered from left to right. For instance, `B, C, D` differs from `D, C, B` when order matters. An *unordered* general tree cares only about the set of children, though both representations in this lesson still impose some sequential order for traversal.

### Terminology

| Term | Meaning |
|---|---|
| **Root** | The unique node with no parent. |
| **Parent** | Node directly above a node along a tree edge. |
| **Child** | Node directly below a parent. |
| **Siblings** | Nodes sharing the same parent. |
| **Node degree** | Number of direct children of the node. |
| **Leaf** | Node with degree 0. |
| **Internal node** | Node with at least one child. |
| **Depth** | Number of edges from root to node; root has depth 0. |
| **Tree height** | Number of edges on the longest path from root to a leaf; a single-node tree has height 0. |
| **Subtree rooted at node u** | Node `u` and all descendants along parent–child edges. |

**Do not confuse tree degree with height:** a tree with many direct children can be wide yet shallow; a tree where each node has one child can be very narrow yet tall.

## 2. A Running Example Tree Used Throughout

Consider the tree rooted at `R` with the following child ordering:

- `R` has three children in order `A, B, C`.
- `A` has two children `D, E`.
- `B` has no children.
- `C` has one child `F`.
- `D, E, F` are all leaves.

```text
           R
        /  |  \
       A   B   C
      / \       \
     D   E       F
```

```mermaid
flowchart TD
    R["R"] --> A["A"]
    R --> B["B"]
    R --> C["C"]
    A --> D["D"]
    A --> E["E"]
    C --> F["F"]
```

The tree has `n=7` nodes and `n-1=6` edges. Degrees and depths:

| Node | Ordered children | Degree | Depth |
|---|---|---:|---:|
| R | A, B, C | 3 | 0 |
| A | D, E | 2 | 1 |
| B | — | 0 | 1 |
| C | F | 1 | 1 |
| D | — | 0 | 2 |
| E | — | 0 | 2 |
| F | — | 0 | 2 |

Leaves are `B, D, E, F`. Tree height is **2 edges**. We will use this exact tree to verify that both implementations preserve relationships and ordering.

## 3. First Approach: Each Node Holds a Children List

In the **children list** representation, each node has:

- `value`: node data.
- `children`: a list of references to **all direct children**, in order.

```text
R.children = [A, B, C]
A.children = [D, E]
B.children = []
C.children = [F]
D.children = []
E.children = []
F.children = []
```

Object model:

```text
R
+--------------------+
| value = "R"        |
| children = [A,B,C] |
+--------------------+
                 |
                 +--> A.children = [D,E]
                 +--> B.children = []
                 +--> C.children = [F]
```

A node's `children` list need not have the same length as any other node's. In Python, dynamic `list` fits storing an ordered collection of children. Other languages may use vectors/dynamic arrays, linked lists, or another container, which changes specific operation costs.

### Python Code

```python
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(eq=False)
class ChildrenNode:
    value: str
    children: list[ChildrenNode] = field(default_factory=list)


R = ChildrenNode("R")
A = ChildrenNode("A")
B = ChildrenNode("B")
C = ChildrenNode("C")
D = ChildrenNode("D")
E = ChildrenNode("E")
F = ChildrenNode("F")

R.children.extend([A, B, C])
A.children.extend([D, E])
C.children.append(F)

root = R

assert [node.value for node in root.children] == ["A", "B", "C"]
assert [node.value for node in A.children] == ["D", "E"]
assert B.children == []
assert len(C.children) == 1 and C.children[0] is F
```

`field(default_factory=list)` creates a **separate list for each node**. Using a shared mutable default list across nodes by mistake would cause adding a child to one node to give other nodes "extra children" unexpectedly.

`eq=False` avoids auto-generating recursive structural equality across the entire tree; when checking for the **same node**, we use **object identity** (`is`), not just `value`. Two nodes can easily carry identical labels yet be distinct nodes.

### Convenient Operations

- **Get i-th child:** `parent.children[i]` is O(1) when `children` uses a dynamic array and i is valid.
- **Iterate all children:** O(d), where `d` is direct child count.
- **Append at end:** `children.append(child)` is O(1) **amortized** for geometrically growing dynamic arrays.
- **Insert at front/middle:** dynamic arrays must shift trailing references, usually O(d).
- **Delete a child by index:** O(d) worst case because trailing references shift.
- **Search child by value or identity:** typically O(d) without knowing the index or having a secondary index.

A `children` field gives direct access to all children of a node, yet every node needs a list object or equivalent metadata, even leaves.

## 4. Second Approach: First-Child / Next-Sibling (FCNS)

In the **first-child/next-sibling** representation, each node has only two links:

- `first_child`: its **first** direct child; `None` if childless.
- `next_sibling`: the node's **next sibling** in the parent's child order; `None` if it is the last child or the root of an independent tree.

No `children` array is kept directly inside the node. To iterate over all children of `parent`:

1. Start at `parent.first_child`.
2. Follow `next_sibling` until `None`.

Main example:

```text
R.first_child = A
A.next_sibling = B
B.next_sibling = C
C.next_sibling = None

A.first_child = D
D.next_sibling = E
E.next_sibling = None

B.first_child = None

C.first_child = F
F.next_sibling = None
```

The two arrow types must be read **differently**:

```text
                 first_child
R --------------------------------> A ---> B ---> C ---> None
                                     |     ^     ^
                            next_sibling   |     |
                           (A -> B -> C are SIBLINGS)
                                     |
                          A.first_child
                                     v
                                     D ---> E ---> None

C.first_child -> F -> None
```

An easier-to-verify relationship diagram:

```mermaid
flowchart TD
    R["R"] -->|"first_child"| A["A"]
    A -->|"next_sibling"| B["B"]
    B -->|"next_sibling"| C["C"]
    A -->|"first_child"| D["D"]
    D -->|"next_sibling"| E["E"]
    C -->|"first_child"| F["F"]
```

**Important note:** `A.next_sibling = B` **does not mean B is a child of A**. A and B are two children of the same parent R. Treating every `next_sibling` as a parent–child edge will produce wrong depths, heights, and subtrees.

### Minimal Python Code

```python
from dataclasses import dataclass


@dataclass(eq=False)
class FCNode:
    value: str
    first_child: FCNode | None = None
    next_sibling: FCNode | None = None


r = FCNode("R")
a = FCNode("A")
b = FCNode("B")
c = FCNode("C")
d = FCNode("D")
e = FCNode("E")
f = FCNode("F")

r.first_child = a
a.next_sibling = b
b.next_sibling = c

a.first_child = d
d.next_sibling = e

c.first_child = f

assert r.next_sibling is None
assert a.first_child is d
assert a.next_sibling is b
assert b.first_child is None
assert c.first_child is f
```

From `r.first_child` we reach A, then follow `next_sibling` to B and C. From A via `first_child` we reach D, then `next_sibling` to E. Two link axes replace an array of children.

## 5. Why Is FCNS Sometimes Called a Binary Representation?

An FCNS node has only **two reference fields**. They can be placed into a binary-tree-like structure:

```text
left  = first_child
right = next_sibling
```

That is why algorithm textbooks also call this encoding the **left-child/right-sibling representation**. It allows storing a general ordered rooted tree with just two references per node.

However, **this is an encoding**, and it does not turn the semantics of the general tree into an ordinary two-child binary tree.

Examples:

- In FCNS, `A.right = B` (i.e., `A.next_sibling=B`) means **A and B share parent R**.
- In an ordinary binary tree, `A.right=B` means **B is the right child of A**.
- The height of the encoded binary structure can be large due to long sibling chains, even when the general tree has height 1 or 2.

If the root has 1,000 children and no grandchildren, the **general tree has height 1**, yet the encoded binary chain crosses one `first_child` followed by 999 `next_sibling` links. **Never run a binary tree height algorithm directly** on FCNS and report the result as the general tree's height.

In FCNS, `root.next_sibling` must be `None` when representing a single tree. If multiple roots are linked via `next_sibling`, you are representing a **forest** or a different interface, no longer a single rooted tree under our convention.

## 6. Invariants of Both Representations

Both representations must preserve the same parent–child relationships and child order.

### For Children List

1. Root is a valid reference or `None` for an empty tree.
2. Each node holds an ordered children list; no duplicate child reference in a standard tree.
3. Every non-root node appears **exactly once** across all children lists in the tree.
4. Neither the node itself nor any of its ancestors is attached as a child, avoiding cycles.
5. All tree nodes must be reachable from the root.

### For FCNS

1. `first_child` points to the first child or `None`.
2. Starting from `first_child` and following `next_sibling` visits **all and only the direct children** of the node, in order.
3. A sibling chain contains no cycles and never splits or merges into another chain outside valid tree structure.
4. No node appears in two different child chains; every non-root node has one logical parent.
5. `root.next_sibling is None` for a single tree.
6. If a node is detached from a sibling chain, clear or update its `next_sibling` per contract so two lists are not accidentally spliced together.

**Difference from directed graphs:** in a tree, a node cannot have two parents. If two nodes `A` and `B` both reference `X` as a child, the structure is already a **DAG** (if acyclic) rather than a standard tree. If a link points back to an ancestor, we have a **cycle**, and many traversals can loop infinitely.

### Edge-Count Check

For a tree with `n≥1` nodes:

\[
\sum_{u\in V}\operatorname{degree}(u)=n-1.
\]

In children list, total **used child references** equals `n-1`. In FCNS, each group of `d≥1` children is encoded by **1 `first_child` link + (d-1) `next_sibling` links = d non-null links**. Summing over all parents, total non-null links is also `n-1`.

Yet every FCNS node still **reserves two reference fields**, even when both are `None`. Therefore, the count of **non-null** links is not the total number of **allocated** pointer slots.

## 7. Converting from Children List to FCNS

Problem: take a rooted tree using `children` and build an independent FCNS tree with the same child order.

For each node `u`:

1. Create a new node `v` holding `u.value`.
2. Convert each child of `u` from **left to right**.
3. Assign the first converted child to `v.first_child`.
4. Link remaining children via `previous.next_sibling`.
5. Recurse on each subtree.

```python
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(eq=False)
class ChildrenNode:
    value: str
    children: list[ChildrenNode] = field(default_factory=list)


@dataclass(eq=False)
class FCNode:
    value: str
    first_child: FCNode | None = None
    next_sibling: FCNode | None = None


def to_fc(node: ChildrenNode) -> FCNode:
    converted = FCNode(node.value)
    previous: FCNode | None = None

    for child in node.children:
        child_fc = to_fc(child)

        if previous is None:
            converted.first_child = child_fc
        else:
            previous.next_sibling = child_fc

        previous = child_fc

    return converted


def make_example() -> ChildrenNode:
    root = ChildrenNode("R")
    a = ChildrenNode("A")
    b = ChildrenNode("B")
    c = ChildrenNode("C")

    root.children.extend((a, b, c))
    a.children.extend((ChildrenNode("D"), ChildrenNode("E")))
    c.children.append(ChildrenNode("F"))
    return root


tree = make_example()
encoded = to_fc(tree)

assert encoded.value == "R"
assert encoded.first_child is not None
assert encoded.first_child.value == "A"
assert encoded.first_child.next_sibling.value == "B"
assert encoded.first_child.next_sibling.next_sibling.value == "C"
assert encoded.first_child.first_child.value == "D"
assert encoded.first_child.first_child.next_sibling.value == "E"
assert encoded.next_sibling is None
```

**Analysis:** each node is converted once, and each child link is processed once. With `n` nodes, time is **Θ(n)**; creating **Θ(n)** FCNS nodes and link fields. The recursion stack needs **O(h+1)** call depth, where `h` is the edge height of the original tree. A degenerate tree of height Θ(n) can exceed Python's recursion limit; in that case, use an explicit stack or queue instead.

Here new **node** objects are allocated, yet the `value` field is **reassigned by reference**. If `value` is a mutable object, both trees can share that object even though the node structures are separate. To copy domain payloads independently, define an explicit copy strategy.

## 8. Converting from FCNS Back to Children List

In the reverse direction, for FCNS node `v`:

1. Create a children-list node `u` holding `v.value`.
2. Start at `child = v.first_child`.
3. For each `child`, convert the **subtree rooted at child** and append it to `u.children`.
4. Advance to `child.next_sibling` until `None`.

```python
def to_children(node: FCNode) -> ChildrenNode:
    converted = ChildrenNode(node.value)
    child = node.first_child

    while child is not None:
        converted.children.append(to_children(child))
        child = child.next_sibling

    return converted


restored = to_children(encoded)

assert [x.value for x in restored.children] == ["A", "B", "C"]
assert [x.value for x in restored.children[0].children] == ["D", "E"]
assert [x.value for x in restored.children[2].children] == ["F"]
assert restored.children[1].children == []
```

Note: `to_children(child)` converts the **subtree rooted at child**, without adding `child.next_sibling` as a child of `child`. The outer `while` loop handles iterating across `child`'s siblings.

Complexity is also **Θ(n)** time and **Θ(n)** space for the new structural copy; recursion stack is **O(h+1)**.

### How to Verify Round-Trip Conversion Preserves Order

A good verification check confirms:

- Node counts match.
- For corresponding nodes, the **ordered list of direct child values/IDs** matches.
- Preorder and level-order traversals produce identical results.
- The FCNS root's `next_sibling` equals `None`.

**Do not use label values alone as node matching keys** if the tree can contain duplicate labels. Use unique IDs or verify recursive structure position by position.

## 9. Traversing Trees in Both Representations

In an ordered general tree, three important traversal orders are:

- **Preorder:** process the current node, then process subtrees left → right.
- **Postorder:** process all subtrees left → right, then process the current node.
- **Level-order (BFS):** process nodes by increasing depth, left → right at each level.

For the sample tree:

```text
       R
     / | \
    A  B  C
   / \     \
  D   E     F
```

| Traversal | Output order |
|---|---|
| **Preorder** | `R, A, D, E, B, C, F` |
| **Postorder** | `D, E, A, B, F, C, R` |
| **Level-order** | `R, A, B, C, D, E, F` |

### Traversing with Children List

```python
from collections import deque


def preorder_children(root: ChildrenNode | None) -> list[str]:
    if root is None:
        return []

    result: list[str] = []
    stack = [root]

    while stack:
        node = stack.pop()
        result.append(node.value)
        # LIFO stack: push right-to-left so left child is processed first.
        stack.extend(reversed(node.children))

    return result


def postorder_children(root: ChildrenNode | None) -> list[str]:
    result: list[str] = []

    def visit(node: ChildrenNode) -> None:
        for child in node.children:
            visit(child)
        result.append(node.value)

    if root is not None:
        visit(root)

    return result


def levelorder_children(root: ChildrenNode | None) -> list[str]:
    if root is None:
        return []

    result: list[str] = []
    queue = deque([root])

    while queue:
        node = queue.popleft()
        result.append(node.value)
        queue.extend(node.children)

    return result


assert preorder_children(tree) == ["R", "A", "D", "E", "B", "C", "F"]
assert postorder_children(tree) == ["D", "E", "A", "B", "F", "C", "R"]
assert levelorder_children(tree) == ["R", "A", "B", "C", "D", "E", "F"]
```

`preorder_children` uses a stack to simulate DFS; `levelorder_children` uses a queue to run BFS. This connects the **Basic Trees** chapter directly to **Stacks** and **Queues** covered earlier.

### Traversing with FCNS

In FCNS, a `while child is not None` loop replaces `for child in node.children`. Advancing `child = child.next_sibling` moves to the **next child of the same parent**.

```python
def preorder_fc(root: FCNode | None) -> list[str]:
    result: list[str] = []

    def visit(node: FCNode) -> None:
        result.append(node.value)
        child = node.first_child

        while child is not None:
            visit(child)
            child = child.next_sibling

    if root is not None:
        visit(root)

    return result


def postorder_fc(root: FCNode | None) -> list[str]:
    result: list[str] = []

    def visit(node: FCNode) -> None:
        child = node.first_child

        while child is not None:
            visit(child)
            child = child.next_sibling

        result.append(node.value)

    if root is not None:
        visit(root)

    return result


def levelorder_fc(root: FCNode | None) -> list[str]:
    if root is None:
        return []

    result: list[str] = []
    queue = deque([root])

    while queue:
        node = queue.popleft()
        result.append(node.value)

        child = node.first_child
        while child is not None:
            queue.append(child)
            child = child.next_sibling

    return result


assert preorder_fc(encoded) == preorder_children(tree)
assert postorder_fc(encoded) == postorder_children(tree)
assert levelorder_fc(encoded) == levelorder_children(tree)
```

**Do not call `visit(node.next_sibling)` as if it were an independent subtree** if the parent level already loops over the sibling chain: doing so easily double-counts nodes, miscalculates depth, or processes items twice.

### Traversal Cost

Each node is visited once and valid child/sibling links are traversed a constant number of times, so **both representations** yield:

\[
T_{\text{traversal}}(n)=\Theta(n).
\]

If returning a list of `n` labels, **output space is Θ(n)**. For auxiliary memory:

- Recursive DFS has call depth **O(h+1)**, where `h` is tree height in edges; deep trees can overflow the stack.
- Iterative stack-based DFS can hold many pending siblings; general upper bound **O(n)**, though often less depending on shape.
- Queue-based BFS can hold nodes across a wide level; bounded by **O(w)** for maximum queue size and **O(n)** worst case.

In the recursive `preorder_fc`/`postorder_fc` functions above, nested calls follow the **ancestor path** rather than sibling-chain length, because sibling links are iterated with `while`. This avoids accidentally turning tree width into recursion depth.

## 10. Operations with Children Lists vs. FCNS

Both representations express the same **semantics** yet have different **update costs**. Let `d` be the direct child count of a parent node, and `i` be the child index to access (0-based).

| Operation | Dynamic-array children list | FCNS with only first_child/next_sibling |
|---|---|---|
| Check whether node has children | **O(1)** via `len(children)` | **O(1)** via `first_child is not None` |
| Get first child | **O(1)** if non-empty | **O(1)** |
| Get i-th child | **O(1)** | **O(i+1)**, must walk sibling chain |
| Iterate all `d` children | **Θ(d)** | **Θ(d)** |
| Prepend new child at **front** | **O(d)** due to array shifting | **O(1)** when new node is unlinked |
| Append new child at **end** | **O(1) amortized** | **O(d)** if keeping only first_child |
| Insert **right after** a known child | **O(d)** if array must locate/shift tail | **O(1)** given handle to that child and valid new node |
| Delete child given **index** | **O(d)** due to shifting | **O(d)** to find predecessor (without prior handle) |
| Delete given child and **previous sibling** | **O(d)** if array must shift | **O(1)** to bypass node |
| Search child by value | **O(d)** | **O(d)** |
| Find arbitrary node by value from root | **O(n)** | **O(n)** |
| Traverse entire tree | **Θ(n)** | **Θ(n)** |

**These bounds assume** constant-time reference assignments, no full membership validation, and no deep subtree copying. If detecting whether a node is already attached elsewhere or checking for cycles before insertion is needed, verification adds its own cost.

### When FCNS Needs Frequent End Appends

If nodes store only `first_child`, appending a new child at the end requires walking `next_sibling` to the last child in the group, taking O(d). You can also store `last_child` on each parent for O(1) end appends **when invariants are properly maintained**, though this adds a field and requires deletions/moves to update `last_child`.

Alternatively, use doubly linked siblings or an externally managed tail pointer. Every optimization **changes the representation and update responsibilities**, rather than being an inherent property of plain two-field FCNS.

### When Children List Needs Frequent Front Insertions

With `list`/vector, front insertion shifts many elements. If an application mainly prepends and pops from the front, a **linked list of children** or **deque** can fit better than a dynamic array, trading away O(1) i-th child indexing. That is why you must analyze the **workload**, not just the abstract tree structure.

## 11. Illustrating Child Insertion and Detachment in FCNS

Suppose `parent.first_child` points to A, and A → B → C is the sibling chain. To insert X **at the front**:

```text
Before:  parent.first_child -> A -> B -> C -> None
         X (unlinked)

Step 1: X.next_sibling = parent.first_child
Step 2: parent.first_child = X

After:   parent.first_child -> X -> A -> B -> C -> None
```

Python example, explicitly requiring X to be a **new node** not yet in any tree:

```python
def prepend_new_leaf(parent: FCNode, value: str) -> FCNode:
    new_leaf = FCNode(value)
    new_leaf.next_sibling = parent.first_child
    parent.first_child = new_leaf
    return new_leaf


x = prepend_new_leaf(encoded, "X")
assert encoded.first_child is x
assert x.next_sibling is not None
assert x.next_sibling.value == "A"
```

Given `after` is a valid child of `parent`, inserting X **right after after**:

```python
def insert_new_leaf_after(after: FCNode, value: str) -> FCNode:
    # Precondition: after belongs to the target child chain.
    new_leaf = FCNode(value)
    new_leaf.next_sibling = after.next_sibling
    after.next_sibling = new_leaf
    return new_leaf
```

Assignment order is critical: `new_leaf.next_sibling` must capture the old tail **before** overwriting `after.next_sibling`, otherwise the path to the tail would be lost.

### Detaching a Subtree from a Sibling Chain

Given `parent`, `target`, and `previous` as the sibling immediately before `target` (or `None` if `target` is the first child):

```python
def unlink_child(
    parent: FCNode,
    target: FCNode,
    previous: FCNode | None,
) -> FCNode:
    # Preconditions:
    # - target is a direct child of parent;
    # - previous is the sibling right before target, or None if target is first child.
    if previous is None:
        assert parent.first_child is target
        parent.first_child = target.next_sibling
    else:
        assert previous.next_sibling is target
        previous.next_sibling = target.next_sibling

    target.next_sibling = None
    return target
```

This **bypass** takes O(1) **when `previous` is already known**. If only `parent` and `target` are known without the preceding sibling, you usually walk from `parent.first_child` to find it, costing O(d).

An easily missed detail: unlinking `target` from the sibling chain **does not delete `target`'s children**. `target.first_child` remains intact, so the function detaches **the entire subtree rooted at `target`** so it can be reattached elsewhere or processed further.

In a complete system, specify **node ownership**, memory reclamation, external references, and whether `target` might currently live in another tree. The educational snippets assume all preconditions hold.

## 12. Moving Subtrees and Cycle Risks

A tree may allow users to drag a branch under a new parent, such as in a folder tree or UI hierarchy.

Suppose we move the subtree rooted at A from R to become a child of C. Whether using children lists or FCNS, the operation must:

1. Confirm A is not the root if the API disallows changing the root this way.
2. Confirm **C does not lie inside subtree A**; otherwise attaching A under C creates a cycle.
3. Detach A from R's children list.
4. Attach A at the proper position in C's children.
5. Update `parent`, `size`, `last_child`, or auxiliary indices if maintained.

**You cannot unconditionally call subtree moving O(1).** Re-linking can be O(1) if the right handles are known, yet checking ancestor/descendant relationships or finding the removal spot can take O(h) or O(n), depending on available metadata and requirements. Moving a large branch while updating a stored `depth` field on every descendant can also scale with **subtree size**.

### Example of a Cycle-Creation Error

```text
Before:
R -> A -> D

Invalid:
Attach A as a child of D

Resulting links:
A -> D -> A -> D -> ...
```

Recursive traversals can then loop forever or overflow the stack. When multiple components can mutate the structure, encapsulate attach/detach operations and validate membership instead of exposing `children`/`first_child`/`next_sibling` to arbitrary direct writes.

## 13. Memory and Data Locality Comparison

An `n`-node tree has `n-1` parent–child relationships, yet representations incur different metadata costs.

### Children List

Each node holds **one reference to a children list**; each node holds a dynamic array container and **d** active references if it has `d` children. Total **active** child references across the tree is `n-1`.

However, there is also:

- Metadata of `list` objects (even for empty lists).
- Spare **capacity slots** of dynamic arrays.
- Node objects and domain payloads.
- Optional `parent`, `size`, or secondary indices if needed.

Therefore, never look solely at `n-1` and assume actual memory overhead is always tiny.

### FCNS

Each node has two reference fields, `first_child` and `next_sibling`; **2n reference slots are reserved at the model level**, excluding object metadata. The count of **non-None** links in a valid tree is still `n-1`, yet null pointer slots still occupy space in each node.

No separate list object per node is needed. This can be advantageous when the tree has **very many leaves** and compact nodes, though actual savings depend on language, allocator, packing, and memory layout.

### Summary Table

| Aspect | Children list | FCNS |
|---|---|---|
| Per-node link fields | 1 ref to child container, container holds child refs | 2 direct refs (`first_child`, `next_sibling`) |
| Active child links total | `n-1` | `n-1` non-null links |
| Child container metadata | Usually per node | No separate list per node |
| Asymptotic tree memory | **Θ(n)**, with reasonable dynamic list growth | **Θ(n)** |
| Indexed child access | Good with dynamic array | Must walk sibling chain |
| Iterating one parent's children | Usually contiguous in reference array | Chasing `next_sibling` may scatter in memory |

If child lists store references contiguously, scanning children can enjoy better **CPU cache locality** than scattered sibling pointers; yet the **child objects themselves** can still reside anywhere in memory. Never declare one representation faster for all workloads from Big-O tables alone.

## 14. When to Choose Which?

| Requirement | Prefer considering | Explanation |
|---|---|---|
| Frequent `child[i]` access | **Children list** | O(1) indexed access with dynamic arrays. |
| Full-tree DFS/BFS traversal | **Both** | Both Θ(n), differing in how each child is fetched. |
| Varying child counts and simple API | **Children list** | Natural `for child in node.children`. |
| Heavy front insertions | **FCNS** | O(1) head prepend if node is valid. |
| Holding handle to prior sibling for insert/unlink | **FCNS** | O(1) pointer splice. |
| Frequent end appends | **Children list**, or FCNS with `last_child` | Plain FCNS with only `first_child` takes O(d) to find tail. |
| Many small leaves, avoiding per-node containers | **FCNS** may help | Holds only two links per node. |
| Preserving order with edits at many positions | Workload-dependent | Consider deque, linked list, or indexed sequence. |
| Frequent root-to-node lookup by ID | Add **ID→node hash map index** | Neither tree representation gives O(1) ID lookup on its own. |
| Frequent lookup of lowest priority node | Auxiliary heap if needed | A parent–child tree does not maintain priority order by itself. |

Example UI directory tree: children lists are convenient for rendering items in order and accessing by index. Example arbitrary-arity parse tree: both work, though ASTs usually favor clean traversal APIs. In a system holding many small nodes with constant subtree splicing, FCNS can be considered to avoid child-container overhead, provided the team enforces pointer invariants.

**General lesson:** do not pick a representation just because it has fewer field types. Compare costs of the **most frequent operations**, metadata, validation complexity, and API safety.

## 15. Common Mistakes

1. **Treating `next_sibling` as a right child in the general tree sense.** It links two nodes with the same parent, without increasing depth.
2. **Following only `first_child` without following `next_sibling`.** Misses all children from the second onward.
3. **Recursing on `next_sibling` while the parent already loops over siblings.** Can count or process a sibling multiple times.
4. **Forgetting to terminate sibling chains with `None`.** Easily splices two child groups or creates a cycle.
5. **Assuming every FCNS node has at most two children.** It can have any number of children; they are chained as siblings.
6. **Applying binary-tree height directly to FCNS.** Sibling chains make encoded binary height differ from general tree height.
7. **Reversing child order during conversion.** Preorder and order-sensitive operations change output.
8. **Reusing the same node under two parents.** No longer a standard rooted tree.
9. **Attaching an ancestor under a descendant.** Creates a cycle and causes traversals to hang.
10. **Ignoring empty root or leaf cases.** Operations must handle `None` and empty child lists.
11. **Using node value as identity.** Two nodes with the same label are still two distinct nodes.
12. **Assuming plain FCNS end append is O(1) without a tail pointer.** Must walk to the last sibling in O(d).
13. **Assuming deleting a known node is always O(1).** Without the previous sibling, you must find the link pointing to it.
14. **Copying structure while assuming mutable payloads were deep-copied.** `value` fields may still share references.
15. **Forgetting to update auxiliary fields.** If storing `parent`, `last_child`, or `size`, keep them synced after attach/detach.
16. **Recursively traversing overly deep trees.** Python has a recursion depth limit; consider explicit-stack DFS.
17. **Confusing non-None links with allocated pointer slots.** FCNS still reserves two fields on every node.
18. **Failing to separate forests from single trees.** Multiple roots linked via `next_sibling` form a forest model, not a single rooted tree under this lesson's convention.

## 16. Self-Check Exercises

**Question 1.** Tree `R` has three children `A,B,C`; A has two children `D,E`; C has child `F`. Write `children` for each node and all non-`None` FCNS links.

**Question 2.** For the tree in Question 1, compute node count, edge count, leaf count, degree of R, and height in edges.

**Question 3.** In FCNS, `R.first_child = A`, `A.next_sibling = B`, `B.next_sibling = C`. Why must you not call B the "right child of A" in the general tree sense?

**Question 4.** State the preorder, postorder, and level-order sequences of the tree in Question 1.

**Question 5.** For a parent with `d=500` children, compare the cost of fetching the `i=400`-th child using a dynamic-array `children` list vs. plain `first_child/next_sibling` FCNS.

**Question 6.** Suppose A → B → C is a sibling chain and we want to insert X right after A. In what order must the two link assignments happen?

**Question 7.** To unlink B from sibling chain A → B → C in FCNS, which nodes must you know to bypass in O(1)? What if you know only B and parent R?

**Question 8.** Why is the total number of non-`None` FCNS links `n-1` in an n-node tree, even though every node reserves two reference fields?

**Question 9.** A tree has root R and 1,000 direct child leaves with no grandchildren. What is the general tree's height? Why can a standard binary-tree height algorithm run on the FCNS encoding return a much larger number?

**Question 10.** When converting from children list to FCNS, the algorithm creates new nodes while keeping `value` pointing to the same mutable object. Can modifying a property of `value` in the converted tree affect the original tree? Why?

**Question 11.** Attempting to move subtree A under a descendant D of A violates which invariant? Is O(1) pointer relinking sufficient to guarantee correctness?

**Question 12.** In a directory tree tool, users frequently fetch the `i`-th item in a section, regularly iterate over all items, and rarely mutate structure. Which representation should be preferred? Discuss the trade-off.

**Question 13.** An app uses plain FCNS (`first_child` and `next_sibling`) and frequently appends children to the end of a parent with many children. Propose an extra field and analyze its update responsibilities.

**Question 14.** Why can a `next_sibling` chain be very long while the recursion stack of `preorder_fc` in this lesson still scales with the general tree's height rather than sibling count?

### Answer Hints

1. `R.children=[A,B,C]`, `A.children=[D,E]`, `B.children=[]`, `C.children=[F]`, `D/E/F.children=[]`. Non-None FCNS links: `R.first_child=A`; `A.next_sibling=B`; `B.next_sibling=C`; `A.first_child=D`; `D.next_sibling=E`; `C.first_child=F`.
2. **7 nodes, 6 edges, 4 leaves** (`B,D,E,F`), degree of R is **3**, height is **2** edges.
3. Because `next_sibling` is a **sibling link**. A and B are both children of R; B is not inside A's subtree.
4. Preorder: `R,A,D,E,B,C,F`. Postorder: `D,E,A,B,F,C,R`. Level-order: `R,A,B,C,D,E,F`.
5. Dynamic array: **O(1)** for `children[400]` when valid; FCNS: **O(i+1)** via `next_sibling`, walking about 401 nodes including the first child.
6. Set `X.next_sibling = A.next_sibling` first, then `A.next_sibling = X`; yielding A → X → B → C.
7. Need B and **previous sibling A** (or the link pointing to B), then set `A.next_sibling=C` and `B.next_sibling=None`. With only B and R, you typically walk from `R.first_child` to find A, taking O(d).
8. For a parent with `d≥1` children, there is 1 `first_child` and `d-1` `next_sibling` links, summing to d. Summing over all parents gives `n-1` edges; yet two **field slots** are still allocated per node.
9. General tree height is **1 edge**. In FCNS, 1,000 siblings are chained via `next_sibling`; a binary-tree height algorithm on the encoding counts that chain as many edges.
10. **Yes**. Conversion creates new structural nodes only; `value` can still point to the same mutable domain object. Copy values or use immutable payloads for isolation.
11. Creates a **cycle**, breaking the definition that every node has a valid parent path to the root; O(1) relinking does not replace ancestor/descendant validation.
12. Prefer dynamic-array **children list**: O(1) indexed child lookup, O(d) iteration. FCNS also iterates in O(d) yet needs link traversal for the i-th child, trading off slightly less per-node container metadata.
13. Add `last_child` on parents for O(1) valid end appends. Every operation deleting the last child, replacing child groups, moving branches, or creating/deleting the first child must keep `last_child` consistent.
14. Because the function uses a `while` loop to iterate siblings **sequentially**, recursing only when descending into each node's `first_child`. Nesting depth depends only on parent–child levels along one path, i.e., O(h+1).

## Key Takeaways

A **rooted general tree** permits any number of children per node. With a **children list**, each node stores `children=[c_0,c_1,...]`, convenient for indexed child access and ordered iteration. With **first-child / next-sibling**, each node holds only `first_child` and `next_sibling`; starting at the first child, sibling links enumerate the parent's remaining children.

Both representations encode identical parent–child relationships and **child ordering** when converted properly, using **Θ(n)** memory and **Θ(n)** full-tree traversal time. However, a dynamic-array children list accesses the i-th child in O(1) while FCNS takes O(i+1); FCNS prepends to a child chain in O(1), yet end appends take O(d) without a tail pointer.

When designing or mutating trees, preserve the invariants of **one root, one parent per non-root node, no cycles, and reachability from the root**. Above all, **`next_sibling` is not a parent–child edge**: understanding that link properly is essential for accurate traversal, conversion, height calculation, and updates.
