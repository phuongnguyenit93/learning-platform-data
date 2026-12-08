# Finding Root-to-Node Paths and Lowest Common Ancestors

In the **Tree Traversal and Transformation** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, many problems begin with two questions: **Which nodes lie on the path from the root to a target node?** and **What is the closest shared ancestor of two nodes?** These questions arise in directory trees, organizational charts, syntax trees, permission hierarchies, and many tree algorithms.

A **root-to-node path** is a sequence of nodes starting at `root` and ending at the target node. In a valid rooted tree, each node has a unique path from `root`. This property lets us find a path via DFS, record the traversed nodes, and compare two paths to find the **Lowest Common Ancestor (LCA)**.

This lesson covers path finding in binary trees, identifying ancestors and descendants, three methods for finding LCA (path comparison, single-pass recursion, and parent pointers), and distinguishing general binary trees from BSTs. We will prove correctness, analyze time/memory complexity, handle duplicate node values, and address multiple queries. These principles connect with arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs to select the right data structure.

## 1. Rooted Trees and Unique Paths

A **rooted tree** has one node designated as the root. Every other node has a unique parent and may have one or more children depending on the tree type. In this lesson, most examples use a **binary tree** with `left` and `right` links.

Consider the tree:

```text
                     A
                   /   \
                  B     C
                 / \   / \
                D   E F   G
                   /
                  H
```

We have:

- `A` is the root.
- `B` and `C` are children of `A`.
- `D`, `E` are children of `B`; `F`, `G` are children of `C`.
- `H` is the left child of `E`.
- The path from `root` to `H` is `A → B → E → H`.
- The path from `root` to `G` is `A → C → G`.

A **path** is a sequence of nodes where each consecutive pair is connected by an edge. In a tree, between any two nodes in the same tree there is a unique simple path (no repeated edges/nodes). If two distinct paths exist between the same pair of nodes, the structure has a cycle or is no longer a tree under this definition.

### 1.1. Depth, Ancestors, and Descendants

- **Depth** of node `v`: number of edges from `root` to `v`. The root has depth 0.
- **Ancestor** of `v`: a node lying on the path from `root` to `v`. In this lesson, we use the convention that **a node's ancestor set includes itself**; to exclude the node itself, say *proper ancestor*.
- **Descendant** of `u`: a node inside the subtree rooted at `u`; by convention this includes `u` itself.
- **Common ancestor** of `u` and `v`: a node that is an ancestor of both.
- **Lowest Common Ancestor (LCA)**: the deepest common ancestor, i.e., closest to the two target nodes in the tree.

Example:

| Node | Path from root | Depth |
|---|---|---:|
| `A` | `A` | 0 |
| `B` | `A → B` | 1 |
| `E` | `A → B → E` | 2 |
| `H` | `A → B → E → H` | 3 |
| `G` | `A → C → G` | 2 |

Ancestors of `H` (including itself) are `{A, B, E, H}`. Ancestors of `G` are `{A, C, G}`. Their common ancestors are `{A}`, so `LCA(H,G)=A`.

### 1.2. The Lowest Common Ancestor Need Not Be a Parent

For `H` and `E`:

- `path(A,H) = A → B → E → H`.
- `path(A,E) = A → B → E`.

The deepest common ancestor is `E`, because `E` is an ancestor of `H` and is itself the second node. Thus `LCA(H,E)=E`, not `E`'s parent.

If two nodes lie in different branches, their LCA can be an ancestor higher up. For `D` and `H`, `LCA(D,H)=B`.

### 1.3. Required Structural Invariants

The algorithms in this lesson assume:

1. The tree has one root or is empty.
2. Every non-root node has exactly one parent.
3. There are no cycles.
4. No child node is shared by two different parents.
5. `left/right` links remain stable while finding paths.
6. Targets are identified by **node identity** (object identity) or by a specified unique key.

If the structure has cycles, shared nodes, or mutating links mid-traversal, pure tree-traversal code may loop infinitely or process an object multiple times. In that case, redefine semantics and use a `visited` set as in graph traversal.

## 2. Node Representation and Target Identification

Python examples use node objects with `value`, `left`, `right`. We set `eq=False` on the dataclass so `is` comparisons and default identity-based hashing work consistently:

```python
from __future__ import annotations
from dataclasses import dataclass


@dataclass(eq=False, slots=True)
class Node:
    value: object
    left: Node | None = None
    right: Node | None = None
```

`eq=False` matters in the examples: two distinct nodes remain distinct even if their `value` fields are equal. This lets path-finding functions pinpoint the exact **target object**.

### 2.1. Why Not Compare Only by Value?

A tree can easily contain two nodes carrying the same value `7`:

```text
        A
       / \
      7   7

Two nodes have equal values, yet occupy two distinct positions.
```

If someone asks to "find the path to the second node with value 7" while passing only `value=7`, the API cannot tell which target node is intended. Three solutions exist:

- Pass a **direct reference to the target node**, as in this lesson's main examples.
- Assign each node a **unique ID** and search by ID.
- If the problem guarantees unique values, use `value` as the key, while stating that precondition explicitly.

In this lesson, `root_to_target_path` and LCA functions take **node objects**; the target check uses `node is target`.

### 2.2. Building the Sample Tree and Holding Target References

```python
A = Node("A")
B = Node("B")
C = Node("C")
D = Node("D")
E = Node("E")
F = Node("F")
G = Node("G")
H = Node("H")

A.left, A.right = B, C
B.left, B.right = D, E
C.left, C.right = F, G
E.left = H

root = A
```

We hold `H`, `G`, and `D` as variables referencing specific nodes. That way, queries like `LCA(D,H)` or `LCA(H,G)` are unambiguous even when duplicate values exist in other data.

## 3. Finding a Root-to-Node Path via DFS

A direct method is depth-first search from `root`. When descending into a branch, append the current node to `path`. If that branch does not contain the target, pop the node while **backtracking**.

### 3.1. Pseudocode

```text
find_path(node, target, path):
    if node == null:
        return false

    path.append(node)

    if node is target:
        return true

    if find_path(node.left, target, path):
        return true

    if find_path(node.right, target, path):
        return true

    path.pop()
    return false
```

`path` retains only the nodes on the **current branch**, not every visited node. When a branch fails, `pop()` restores the state before trying another branch.

### 3.2. Python Implementation

```python
def root_to_target_path(root: Node | None, target: Node) -> list[Node] | None:
    path: list[Node] = []

    def search(node: Node | None) -> bool:
        if node is None:
            return False

        path.append(node)

        if node is target:
            return True

        if search(node.left):
            return True

        if search(node.right):
            return True

        # Neither subtree contains target.
        path.pop()
        return False

    return path if search(root) else None


path_h = root_to_target_path(root, H)
assert path_h is not None
assert [node.value for node in path_h] == ["A", "B", "E", "H"]

path_g = root_to_target_path(root, G)
assert path_g is not None
assert [node.value for node in path_g] == ["A", "C", "G"]

assert root_to_target_path(root, Node("missing")) is None
assert root_to_target_path(None, H) is None
```

The output is a list of nodes in **root → target** order. If not found, the function returns `None`, clearly distinguishing absence from a single-node path.

### 3.3. Why Is `path.pop()` Needed When Backtracking?

Suppose we search for `G`:

1. Append `A`, then try left subtree `B`.
2. Append `B`, try `D`; `D` is not the target and has no children: pop `D`.
3. Try `E`, then `H`; those branches do not contain `G`, so pop `H`, `E`, and `B` in turn.
4. Back at `A`, try right subtree `C`.
5. Append `C`, then `F` fails: pop `F`.
6. Try `G`, found; return path `[A,C,G]`.

If you forget `pop()` when a branch fails, the list retains nodes from abandoned left branches. The returned list is then no longer a contiguous chain of edges from `root` to `target`.

### 3.4. Path List Invariant

At the start of each call `search(node)`:

- If the call examines a non-`None` node, `path` holds the path from `root` to **`node`'s parent**.
- After `path.append(node)`, `path` holds the path from `root` to `node`.
- If `target` is found, the function preserves that path and returns `True`.
- If both subtrees fail, `path.pop()` restores the list to the exact path to the parent before returning `False`.

Thanks to this invariant, upon returning success, `path` is exactly the root → target path; upon failing at `root`, `path` returns to empty.

### 3.5. Complexity

Let `n` be the node count and `h` be height in number of nodes:

- **Time:** O(n) worst case, since the whole tree may be traversed to confirm `target` is absent or at the last node visited.
- **Auxiliary memory:** O(h) for the recursion stack and path list.
- If the tree is balanced, `h=O(log n)`; if skewed, `h=O(n)`.

The resulting path has at most `h` nodes, so the returned list itself is O(h). If kept after the function finishes, it occupies corresponding memory.

## 4. Non-Recursive Path Finding Using a Stack

On very deep trees, recursion can exceed the language's stack limit. We can use an explicit stack and a `parent` map recording each discovered node's parent.

Idea:

1. Push `root` onto the stack and record `parent[root] = None`.
2. Pop a node; if it is `target`, stop.
3. Push undiscovered children onto the stack and record their parent.
4. Once `target` is found, walk backward through `parent` to `root` and reverse the list.

```python
def root_to_target_path_iter(
    root: Node | None,
    target: Node,
) -> list[Node] | None:
    if root is None:
        return None

    parent: dict[Node, Node | None] = {root: None}
    pending = [root]

    while pending:
        node = pending.pop()

        if node is target:
            break

        # Push right first so DFS pops left first.
        for child in (node.right, node.left):
            if child is not None and child not in parent:
                parent[child] = node
                pending.append(child)

    if target not in parent:
        return None

    path: list[Node] = []
    current: Node | None = target

    while current is not None:
        path.append(current)
        current = parent[current]

    path.reverse()
    return path


assert [n.value for n in root_to_target_path_iter(root, H)] == [
    "A", "B", "E", "H"
]
assert [n.value for n in root_to_target_path_iter(root, G)] == [
    "A", "C", "G"
]
assert root_to_target_path_iter(root, Node("missing")) is None
```

Here `parent` acts as a **hash table** mapping node object → parent node. Because `Node` uses identity equality/hashing, two nodes with identical `value` remain distinct keys.

### 4.1. Tradeoffs of the Iterative Approach

- Worst-case time remains O(n).
- The stack and parent map can store up to O(n) nodes, making auxiliary memory O(n).
- Independent of recursion limits.
- Can stop early once `target` is found, though `parent` still holds nodes discovered earlier.

The recursive version retains only the active path, typically using O(h) memory; the iterative version using a parent map is simpler to reconstruct a path once found, at the cost of O(n) worst-case memory. Choose based on tree depth, runtime limits, and retention needs.

## 5. Finding Lowest Common Ancestor from Two Root-to-Node Paths

Suppose we already have:

- `path_p`: path `root → p`.
- `path_q`: path `root → q`.

Both paths begin at `root`. In a tree, they share a **contiguous common prefix**. At some node, they may diverge into different branches; the last shared node before diverging is the **LCA**.

### 5.1. Example `LCA(D,H)`

```text
Path to D: A → B → D
Path to H: A → B → E → H
           └──┘
        common prefix

LCA(D,H) = B
```

### 5.2. Example `LCA(H,G)`

```text
Path to H: A → B → E → H
Path to G: A → C → G
           └
        common prefix is only A

LCA(H,G) = A
```

### 5.3. Prefix Comparison Algorithm

Walk both lists at the same index:

- If both nodes at the current position are the same object, update `last_common`.
- When the two nodes differ or either path ends, stop.
- `last_common` is the deepest shared node.

```python
def lca_from_paths(
    path_p: list[Node],
    path_q: list[Node],
) -> Node | None:
    last_common = None

    for node_p, node_q in zip(path_p, path_q):
        if node_p is not node_q:
            break
        last_common = node_p

    return last_common


def lowest_common_ancestor_by_paths(
    root: Node | None,
    p: Node,
    q: Node,
) -> Node | None:
    path_p = root_to_target_path(root, p)
    if path_p is None:
        return None

    path_q = root_to_target_path(root, q)
    if path_q is None:
        return None

    return lca_from_paths(path_p, path_q)


assert lowest_common_ancestor_by_paths(root, D, H) is B
assert lowest_common_ancestor_by_paths(root, H, G) is A
assert lowest_common_ancestor_by_paths(root, E, H) is E
assert lowest_common_ancestor_by_paths(root, D, D) is D
```

The function returns `None` if either node does not belong to the tree. If `p` and `q` are the same object in the tree, their LCA is that node itself.

### 5.4. Complexity

Finding two separate paths takes at most two DFS passes:

- **Time:** O(n) + O(n) + O(h) = O(n).
- **Memory:** two paths of at most O(h) nodes each, plus O(h) recursion stack, O(h) total.
- Prefix comparison takes O(h), not increasing asymptotic time.

This method is easy to understand and helpful when you also want to **reuse both paths** to build the path between two nodes, display breadcrumbs, or explain the shared ancestry.

## 6. Constructing the Path Between Two Nodes from Their LCA

Once you have `root → p`, `root → q`, and the LCA's position in both paths, you can construct the unique path `p → q`.

Suppose:

```text
path_p = [A, B, E, H]
path_q = [A, C, G]
LCA = A
```

The path from `p` up to LCA is `H → E → B → A`; the path from LCA down to `q` is `C → G`. Joining them while keeping LCA only once gives:

```text
H → E → B → A → C → G
```

### 6.1. Python Code

```python
def path_between(
    root: Node | None,
    p: Node,
    q: Node,
) -> list[Node] | None:
    path_p = root_to_target_path(root, p)
    if path_p is None:
        return None

    path_q = root_to_target_path(root, q)
    if path_q is None:
        return None

    common_length = 0
    limit = min(len(path_p), len(path_q))

    while (
        common_length < limit
        and path_p[common_length] is path_q[common_length]
    ):
        common_length += 1

    if common_length == 0:
        return None

    # Include LCA at the end of the upward segment.
    p_to_lca = list(reversed(path_p[common_length - 1:]))
    # Exclude LCA from the downward segment to avoid repeating the node.
    lca_to_q = path_q[common_length:]

    return p_to_lca + lca_to_q


assert [n.value for n in path_between(root, H, G)] == [
    "H", "E", "B", "A", "C", "G"
]
assert [n.value for n in path_between(root, D, H)] == [
    "D", "B", "E", "H"
]
assert [n.value for n in path_between(root, E, E)] == ["E"]
```

### 6.2. Distance Between Two Nodes

If every edge has weight 1, the distance is the number of edges on the path:

\[
dist(p,q)=|path(p,q)|-1.
\]

For path `H → E → B → A → C → G`, there are 6 nodes and 5 edges, so the distance is 5.

If node depths and the LCA are already known:

\[
dist(p,q)=depth(p)+depth(q)-2\,depth(LCA(p,q)).
\]

This formula subtracts twice the shared prefix from `root` to `LCA`. What remains is the path from `LCA` down to `p` plus the path from `LCA` down to `q`.

If edges have weights, replace `depth` with **weighted distance from the root** (sum of edge weights along `root → node`). The same formula holds because tree paths are unique.

## 7. Finding LCA Directly in a Single Recursive Pass

If you only need the LCA, you do not have to materialize two path lists. You can traverse the tree once and pass results up to each parent.

### 7.1. Idea

At the current node `node`, consider three cases:

1. `node` itself is `p` or `q`.
2. `p` lies in the left subtree and `q` lies in the right subtree (or vice versa): `node` is the LCA.
3. Both lie in the same subtree: the LCA is returned upward from that subtree.

If one of the two nodes is missing, a common stripped-down implementation simply returns the other node. That is **unsuitable** for an API requiring both `p` and `q` to exist. We use a version returning two presence flags to handle missing nodes explicitly.

### 7.2. Python Code Checking Presence of Both Nodes

```python
def lowest_common_ancestor(
    root: Node | None,
    p: Node,
    q: Node,
) -> Node | None:
    def visit(
        node: Node | None,
    ) -> tuple[Node | None, bool, bool]:
        if node is None:
            return None, False, False

        left_lca, left_has_p, left_has_q = visit(node.left)
        right_lca, right_has_p, right_has_q = visit(node.right)

        is_p = node is p
        is_q = node is q

        has_p = is_p or left_has_p or right_has_p
        has_q = is_q or left_has_q or right_has_q

        if is_p or is_q:
            candidate = node
        elif left_lca is not None and right_lca is not None:
            candidate = node
        elif left_lca is not None:
            candidate = left_lca
        else:
            candidate = right_lca

        return candidate, has_p, has_q

    candidate, found_p, found_q = visit(root)
    return candidate if found_p and found_q else None


assert lowest_common_ancestor(root, D, H) is B
assert lowest_common_ancestor(root, H, G) is A
assert lowest_common_ancestor(root, E, H) is E
assert lowest_common_ancestor(root, D, D) is D
assert lowest_common_ancestor(root, D, Node("missing")) is None
```

### 7.3. Why Return the Two Flags `found_p` and `found_q`?

If you return only a single LCA candidate, a lone node can be mistaken for the answer when the other node does not exist. For instance, `p=D` is in the tree while `q` is a new object not in the tree. The simplified algorithm returns `D` because it found `p`, even though there is no common ancestor of **two nodes in the tree**.

The two flags indicate:

- `found_p=True` when `p` was found at the current node or in one of its subtrees.
- `found_q=True` analogously for `q`.
- Return the candidate only when **both flags are true**.

If `p is q`, both flags become `True` at that node, so the result is that node itself.

### 7.4. Correctness Proof

We prove by induction on subtrees:

- **Empty tree:** contains neither `p` nor `q`, returns `(None, False, False)`.
- **Current node is `p` or `q`:** the current node is an ancestor of itself and of all nodes in its subtree. If the other node appears below, the current node is the LCA; if the other node lies in another branch, the result is determined when both child results combine higher up.
- **Two nodes in different subtrees:** both subtrees return their respective presence information; the current node is the first common ancestor from the bottom up, hence the LCA.
- **Both in the same subtree:** that subtree's LCA candidate propagates upward, because no deeper node covers both.
- **One node absent:** its presence flag is `False`, so the final output is `None`.

Each node is visited once, so time is O(n) and maximum call depth is O(h).

### 7.5. When to Use This Method?

- Only the LCA is needed, without retaining full paths.
- You want to answer a query in a single pass.
- You need to detect when one or both nodes are absent from the tree.
- You want a solution extensible to bottom-up subtree properties.

If you also need the path `p → q`, saving the two root-to-node paths in Sections 5–6 is more convenient because the path data is already available.

## 8. Using Parent Pointers

Some tree structures store a `parent` reference in every node. Then from any node you can walk up to `root` without searching from `root` again.

### 8.1. Representation with `parent`

```python
@dataclass(eq=False, slots=True)
class ParentNode:
    value: object
    left: ParentNode | None = None
    right: ParentNode | None = None
    parent: ParentNode | None = None


def attach_left(parent: ParentNode, child: ParentNode | None) -> None:
    parent.left = child
    if child is not None:
        child.parent = parent


def attach_right(parent: ParentNode, child: ParentNode | None) -> None:
    parent.right = child
    if child is not None:
        child.parent = parent
```

`attach_left` and `attach_right` preserve the invariant: if `child` is the left/right child of `parent`, then `child.parent is parent`. A full implementation must also detach any previous parent link if moving a node from another parent; a node must never have two parents.

### 8.2. LCA Using the First Node's Ancestor Set

Simple approach:

1. Walk from `p` up to `root`, saving all ancestors into a set.
2. Walk from `q` up to `root`.
3. The first node found in the set is the lowest common ancestor.

```python
def lca_with_parent(
    p: ParentNode | None,
    q: ParentNode | None,
) -> ParentNode | None:
    ancestors: set[ParentNode] = set()

    current = p
    while current is not None:
        ancestors.add(current)
        current = current.parent

    current = q
    while current is not None:
        if current in ancestors:
            return current
        current = current.parent

    return None
```

Because we walk up from `q` in order **deepest node → closer ancestor → root**, the first common ancestor encountered is the deepest common ancestor.

### 8.3. Complexity

Let `h_p` and `h_q` be the node counts on the chains from `p` and `q` up to `root`:

- Time is expected O(h_p + h_q), since set insertion/lookup uses a hash table under the standard model.
- Memory is O(h_p) for the ancestor set.
- If the tree is balanced, depths are O(log n); if skewed, O(n).

This is convenient when `parent` already exists. However, adding a `parent` field increases memory per node, and every insert, delete, and tree rotation must update parent pointers accurately.

### 8.4. Without `parent`, You Cannot Walk Upward Directly

In a tree with only `left/right`, a node does not know its parent. Finding ancestors requires either:

- Finding the path from `root` to the node, or
- Traversing from `root` with a single-pass LCA algorithm.

This is a key distinction between **data with parent references** and **data with only top-down links**. Never assume every tree has parent pointers.

## 9. LCA in a Binary Search Tree (BST)

A BST adds an ordering invariant:

- Keys in the left subtree are less than the node's key.
- Keys in the right subtree are greater than the node's key.
- Both subtrees are also BSTs.

If both keys `a` and `b` exist in the BST, the LCA can be found by comparing keys without traversing the whole tree.

### 9.1. Branching Idea

Let `low = min(a,b)` and `high = max(a,b)`.

At node `node`:

- If `high < node.key`, both keys lie on the left: go left.
- If `low > node.key`, both lie on the right: go right.
- If `low <= node.key <= high`, `node` is the LCA because the two keys split to opposite sides or one equals the current node.

### 9.2. Python Code and Preconditions

```python
def bst_contains(root: Node | None, key: int) -> bool:
    current = root
    while current is not None:
        if key == current.value:
            return True
        if key < current.value:
            current = current.left
        else:
            current = current.right
    return False


def lca_bst(
    root: Node | None,
    key_a: int,
    key_b: int,
) -> Node | None:
    # Confirm both keys exist so the API has clear semantics.
    if not bst_contains(root, key_a):
        return None
    if not bst_contains(root, key_b):
        return None

    low, high = sorted((key_a, key_b))
    current = root

    while current is not None:
        if high < current.value:
            current = current.left
        elif low > current.value:
            current = current.right
        else:
            return current

    return None


bst = Node(
    8,
    Node(3, Node(1), Node(6, Node(4), Node(7))),
    Node(10, None, Node(14, Node(13))),
)

assert lca_bst(bst, 4, 7) is bst.left.right
assert lca_bst(bst, 4, 13) is bst
assert lca_bst(bst, 3, 7) is bst.left
assert lca_bst(bst, 4, 99) is None
```

For clarity, this BST stores unique keys using integers with natural ordering. In a real API, if duplicate keys are allowed, define the duplicate storage rule (e.g., frequency counts or routing duplicates consistently to one side) and adapt the algorithm accordingly.

### 9.3. Why Is the Splitting Node the LCA?

If both keys are less than `node.key`, both lie in the left subtree; `node` cannot be the lowest common ancestor because the left subtree already covers both. Similarly if both are greater.

When `node.key` lies between the two keys:

- If one key equals `node.key`, `node` is one of the two nodes and an ancestor of the other.
- If the keys lie on opposite sides, one node is in the left subtree and the other is in the right subtree. Every path from `root` to them passes through `node`, and no child of `node` is a common ancestor of both branches.

Hence, `node` is the LCA.

### 9.4. Complexity

Let `h` be the height of the BST:

- Two containment checks and one LCA search each take O(h), totaling O(h).
- Auxiliary memory is O(1) for the iterative version.
- If the BST is balanced, `h=O(log n)`, so queries take O(log n).
- If the BST is skewed, `h=O(n)`, so worst-case time is O(n).

Do not call every BST O(log n). Only balanced trees (AVL, Red–Black Tree, etc.) guarantee logarithmic height in the worst case.

## 10. Comparing LCA Methods

| Method | Preconditions | Time per query | Auxiliary memory | Strengths |
|---|---|---:|---:|---|
| Two root-to-node paths | Has `root`, can locate each target | O(n) | O(h) | Easy to follow; paths are ready for building path between nodes. |
| Single-pass recursion on general tree | Has `root`, valid tree structure | O(n) | O(h) | Returns LCA and presence flags without storing two path lists. |
| Parent pointer + set | Each node has valid parent link | Expected O(h_p+h_q) | O(h_p) | Avoids traversing the whole tree from `root`. |
| BST by key | Satisfies BST invariant, query keys exist | O(h) | O(1) iterative | Uses key ordering to skip irrelevant branches. |
| Self-balancing BST | Balanced BST, keys exist | O(log n) | O(1) iterative | Logarithmic query bound in the worst case. |

Choosing a method depends on **what structural information is available**. Without parent pointers, you cannot walk upward directly. Without the BST invariant, you cannot pick a branch solely by comparing keys.

## 11. Multiple LCA Queries on the Same Tree

If there are only a few queries, O(n) DFS each time is simple enough. If you must answer **very many queries** on an unchanging tree, re-traversing the tree per query can cost O(Qn) for `Q` queries.

A standard technique is **binary lifting (powers-of-two ancestors)**:

- Precompute `depth[v]`.
- `up[v][j]` stores the ancestor of `v` located `2^j` edges above `v`.
- Use DFS/BFS to compute `depth` and the `up` table.
- On an LCA query, lift the deeper node up to the same depth, then lift both in the largest steps where their ancestors still differ.

### 11.1. State Transition Formula

\[
up[v][0]=parent(v)
\]

\[
up[v][j]=up[\,up[v][j-1]\,][j-1].
\]

In other words, the ancestor `2^j` edges up is the `2^{j-1}`-edge ancestor of the `2^{j-1}`-edge ancestor.

You only need roughly:

\[
L=\lceil\log_2(n+1)\rceil
\]

ancestor levels for an `n`-node tree.

### 11.2. Complexity

| Phase | Time | Memory |
|---|---|---|
| Tree pass for depth/parent | O(n) | O(n) |
| Building `up` table | O(n log n) | O(n log n) |
| Single LCA query | O(log n) | O(1) beyond preprocessed table |
| `Q` queries | O(Q log n) | Shared O(n log n) table |

This trades **preprocessing and memory** to reduce repeated query cost. If the tree changes structure frequently, the ancestor table must be updated or rebuilt; do not use a static table while ignoring parent/depth edits.

Another option is an Euler tour combined with RMQ (Range Minimum Query), offering different preprocessing and query tradeoffs. Binary lifting is straightforward to present and usually well-suited for common LCA workloads.

## 12. Paths in General Trees and Graphs

In a **rooted tree**, there is a unique simple path between any two nodes, so finding two root-to-node paths and joining them around the LCA suffices.

In a **general graph**, there can be many paths, cycles, or no path at all. The concept of LCA does not automatically apply to an arbitrary graph without first defining a rooted tree or ancestor relation. To find a path in an unweighted graph, we typically use BFS with a `parent`/`predecessor` map; for depth-first exploration, use DFS with `visited`.

### 12.1. Why Do Tree BFS/DFS Not Need `visited`?

By tree invariants:

- There are no cycles.
- Every non-root node has only one parent.
- Every node is reached by a unique path from `root`.

Therefore, DFS from `root` cannot loop back to an already-visited node via another path. In graphs, that no longer holds; mark `visited` upon discovering a node to avoid infinite loops.

### 12.2. Using a Hash Table to Record Parents in a Graph

```python
from collections import deque


def graph_path(graph, start, target):
    parent = {start: None}
    pending = deque([start])

    while pending:
        node = pending.popleft()

        if node == target:
            break

        for neighbor in graph.get(node, []):
            if neighbor not in parent:
                parent[neighbor] = node
                pending.append(neighbor)

    if target not in parent:
        return None

    path = []
    current = target
    while current is not None:
        path.append(current)
        current = parent[current]

    path.reverse()
    return path
```

Here the `parent` dictionary acts both as a **parent hash map** and as the `visited` set: a vertex already in `parent` is not enqueued again. BFS finds a fewest-edge path in an unweighted graph; unlike DFS on trees, where the simple path is already unique.

### 12.3. Connections to Other Data Structures

- **Stack:** DFS uses LIFO to go deep and backtrack.
- **Queue:** BFS uses FIFO to explore level by level and find fewest-edge paths in unweighted graphs.
- **Hash table:** stores `visited`, `parent`, or ID → node mappings for fast key lookup.
- **Array:** when nodes are indexed `0..n-1`, `parent`/`depth` arrays are compact and O(1) indexed.
- **Linked list:** `parent` pointers can link upward, though they must be updated when moving nodes between parents.
- **Heap:** when edges have non-negative weights and minimum total weight is required, Dijkstra's algorithm typically uses a priority queue/heap; plain BFS is not enough.
- **Search tree:** a BST provides key-ordered guidance, whereas general LCA cannot rely on key comparisons without the BST invariant.

## 13. Bugs and Edge Cases

### 13.1. One of the Two Nodes Is Not in the Tree

The API must specify behavior. In this lesson, LCA functions return `None` when one or both nodes are absent from the tree. This prevents mistakenly returning the present node as if it were the common ancestor of both.

If the API guarantees beforehand that both `p` and `q` belong to the tree, a streamlined version without presence flags can be used. That precondition must be documented explicitly.

### 13.2. Both Nodes Are the Same

If `p is q` and the node is in the tree, the LCA is that node itself; the path between them has one node and edge length 0. If you only compare values and two distinct nodes share that value, the result can be wrong.

### 13.3. One Node Is an Ancestor of the Other

For example, `p=E`, `q=H`. The LCA is `E`. Do not assume the two nodes must lie in separate branches; one can be an ancestor of the other.

### 13.4. Empty Tree or Single Node

- Empty root: no path to any target; LCA is `None`.
- Single-node tree `A`: `LCA(A,A)=A`; for any other target not in the tree, the result is `None`.

### 13.5. Nodes with Duplicate Values

Use object identity or unique IDs. If an API accepts a value, specify whether it returns **the first matching node** or must locate **all nodes with that value**. Never silently assume uniqueness when data does not guarantee it.

### 13.6. Tree Mutates During a Query

If another thread modifies `left/right` or `parent` while a path is being found, recorded paths may not reflect a consistent snapshot. Use locks, snapshots, or synchronization; the sequential examples here do not provide thread safety.

### 13.7. Very Skewed Trees and Recursion Limits

A tree can degenerate into a chain of `n` nodes. Recursive calls reach depth O(n), and Python can raise `RecursionError`. Use iterative versions or increase recursion limits only after understanding stack risk; increasing the limit does not remove O(n) memory cost.

### 13.8. Corrupted Parent Pointers

If `child.parent` does not point back to the true parent or a node's parent link creates a cycle, walking upward can return wrong answers or loop infinitely. Every attach, detach, and move operation must preserve the two-way invariant.

## 14. Summary Complexity Table

Let `n` be node count, `h` height, `Q` number of LCA queries, and `k` number of nodes on the resulting path.

| Task | Time | Auxiliary memory | Notes |
|---|---:|---:|---|
| Root → target path via recursive DFS | O(n) | O(h) | Returns a list of at most h nodes. |
| Root → target path via stack + parent map | O(n) | O(n) | Avoids recursion limit, holds parents of discovered nodes. |
| LCA from two paths | O(n) | O(h) | Two DFS runs, common-prefix comparison. |
| Single-pass recursive LCA | O(n) | O(h) | Returns candidate and two presence flags. |
| LCA with parent pointers + set | Expected O(h_p+h_q) | O(h_p) | Does not require `root`. |
| LCA in a BST | O(h) | O(1) iterative | Requires BST invariant and existing keys. |
| LCA in a balanced BST | O(log n) | O(1) iterative | Height guaranteed logarithmic. |
| Binary lifting: preprocessing | O(n log n) | O(n log n) | Fits many queries on a static tree. |
| Binary lifting: one query | O(log n) | O(1) | Given precomputed `up` table. |
| Building p → q path from two root paths | O(n) to find paths, O(h) to merge | O(h) | Output path has at most 2h-1 nodes. |

Upper bounds assume constant-cost identity checks, link access, and hash operations. If comparing long keys, hashing proportionally to key length, or copying payloads, add those costs.

## 15. Guide to Choosing a Solution

When faced with a "path finding or common ancestor" problem, ask in turn:

1. **Is the structure truly a tree?** Are there cycles or shared children? If it is a graph, use `visited` and graph algorithms.
2. **Is `root` available?** If so, DFS from `root` can find paths; if you only have two nodes and parent pointers, walk upward.
3. **How are targets identified?** Object identity, unique ID, or guaranteed unique value?
4. **Do you need the full path or only the LCA?** If a path is needed, storing two root-to-node paths is convenient; if only LCA is needed, single-pass recursion saves storage.
5. **Does the tree have a BST invariant?** If so, compare keys to follow one branch; otherwise inspect both subtrees.
6. **Does the tree have parent pointers?** If so, use parent chains; if not, do not assume upward traversal is possible.
7. **One query or many queries?** A few queries suit O(n) DFS; many queries on a static tree suit binary lifting preprocessing.
8. **Can the tree be very deep?** If so, consider iterative algorithms to avoid recursion limits.
9. **Can the tree mutate during queries?** If so, enforce snapshot/synchronization rules and keep parent metadata consistent.

## 16. Self-Check

**Q1.** On the sample tree, what is the path from root `A` to `H`?

**Answer:** `A → B → E → H`. Each step follows one parent-to-child edge.

**Q2.** What is the lowest common ancestor of `D` and `H`?

**Answer:** `B`. Their respective root paths are `A → B → D` and `A → B → E → H`; the longest common prefix is `A → B`.

**Q3.** What is the lowest common ancestor of `H` and `G`?

**Answer:** `A`. The two nodes lie in different subtrees of the root.

**Q4.** If `p=E` and `q=H`, what is the LCA? Must the two nodes lie in separate branches?

**Answer:** The LCA is `E`, because `E` is an ancestor of `H` and is counted as an ancestor of itself. Two nodes do not have to lie in separate branches.

**Q5.** Why must the path-finding function call `path.pop()` when a branch does not contain `target`?

**Answer:** To restore the path up to the parent before trying another branch. Without removing nodes from failed branches, the returned list would include nodes not on the `root → target` path.

**Q6.** Why compare `node is target` instead of `node.value == target.value` in the examples?

**Answer:** Two distinct nodes can carry the same value. Identity pinpoints the exact target node object and avoids picking the wrong position.

**Q7.** If one of the two nodes is not in the tree, what should the LCA function return in this lesson's API?

**Answer:** `None`. The single-pass version tracks two flags `found_p` and `found_q`, returning the candidate only when both are true.

**Q8.** Why can LCA in a general binary tree take O(n) while LCA in a BST takes O(h)?

**Answer:** A general tree lacks a key-ordering invariant, so both subtrees may have to be searched. A BST tells you which side both keys lie on via comparison, descending a single path of length at most h.

**Q9.** How do parent pointers help find the LCA?

**Answer:** Store all ancestors of `p` in a set, then walk upward from `q` to its parents. The first node found in the set is the lowest common ancestor.

**Q10.** How does a skewed tree of n nodes affect the recursive version?

**Answer:** Height can be O(n), making the call stack O(n); Python can hit `RecursionError`. The iterative version avoids recursion limits while still needing memory for the stack/parent map.

**Q11.** Why is storing only preorder or node values insufficient to find the path between two nodes?

**Answer:** You need parent–child relationships and branch positions. A bare traversal value sequence does not fully capture tree shape without markers or link information.

**Q12.** When is binary lifting worth using?

**Answer:** When the tree rarely changes and receives very many LCA queries. Preprocessing takes O(n log n), after which each query takes O(log n) instead of O(n) traversal per query.

**Q13.** In a general graph, why is `visited` needed when finding paths?

**Answer:** A graph can contain cycles and multiple paths to the same vertex. `visited` prevents infinite loops and avoids putting the same vertex into the waiting structure multiple times.

**Q14.** What is the distance formula in terms of depth and LCA?

**Answer:** `dist(p,q)=depth(p)+depth(q)-2*depth(LCA(p,q))`, when each edge has weight 1. The `root → LCA` segment is subtracted twice because it was counted in both depths.

## Takeaways

- A **root → target path** is the sequence of nodes from `root` to `target`; in a valid tree, this path is unique. DFS finds it using a path list and backtracking.
- The **LCA** is the deepest common ancestor; it can be found by comparing prefixes of two root-to-node paths, via single-pass recursion, or by following parent pointers.
- **Accurate node identification is crucial:** two nodes can hold the same value. Use identity or a unique ID unless value uniqueness is guaranteed.
- **BSTs offer ordering leverage:** if the BST invariant holds and both keys exist, LCA takes O(h); balanced trees give O(log n), while skewed trees can take O(n).
- For a few queries, O(n) DFS is simple; for many queries on a static tree, **binary lifting** trades O(n log n) preprocessing for O(log n) queries.
- When a structure has cycles or shared nodes, it may be a **graph** rather than a simple tree; use `visited` and matching traversal rules. Always maintain link invariants and analyze both time and space.
