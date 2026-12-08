# Subtree Ownership and Changes Affecting Many Nodes

Suppose an organization chart app models a tree: director `R` manages departments `A` and `B`; inside department `A`, team `X` has 200 employees spanning multiple levels below it. When moving **the entire team `X`** to department `B`, we might only need to detach one link and attach one new link. Yet is the processing time actually always `O(1)`? What happens to **parents, depths, subtree sizes, memory ownership, and existing references pointing inside `X`**?

That is the focus of this lesson: **a local edit to tree edges can affect many nodes and auxiliary invariants**. Counting only pointer assignments makes it easy to overlook metadata updates, cycle checks, and resource cleanup.

This lesson belongs to the **Basic Trees** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds data structure foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while studying invariants, operations, and time/space complexity to choose the right structures. Here we examine **subtree ownership**, how to detach, attach, move, clone, and delete subtrees, and their impact on the overall structure.

## 1. Learning Objectives

After this lesson, you will be able to:

1. State **rooted tree** invariants and explain what a **subtree** is.
2. Distinguish **logical parent–child links** from **memory ownership and deallocation responsibility**.
3. Perform **detach**, **attach**, **reparent/move**, **clone**, and **delete subtree** without introducing unintended cycles or multiple parents.
4. Distinguish **`O(1)` link swapping** from **`O(h)` ancestor updates** and **`O(k)` subtree-node updates**.
5. Maintain metadata such as `parent`, `subtree_size`, `depth`, and `height` after a subtree move.
6. Explain differences among **unique ownership**, **non-owning references**, **shared ownership**, and a **DAG**.
7. Analyze Python and C++ examples using `std::unique_ptr` to express subtree ownership.

## 2. Rooted Tree Model and Invariants

A **rooted tree** links nodes into a hierarchy. For a non-empty tree:

- There is **exactly one root node**.
- The root **has no parent**.
- Every non-root node has **exactly one parent**.
- Every node is **reachable from the root** along parent → child edges.
- There are no cycles; between the root and every node there is a **unique path**.

Example:

```text
                   R                    depth(R)=0
                 /   \
                A     B                 depth(A)=depth(B)=1
               / \     \
              X   Y     Z               depth(X)=depth(Y)=depth(Z)=2
             / \
            P   Q                      depth(P)=depth(Q)=3

root = R
parent(X) = A
children(A) = [X, Y]
```

This tree has `n=8` nodes and `n-1=7` edges. The `n-1` count holds for a **connected rooted tree** where every non-root node has one parent.

### Invariants for Bidirectional Pointers

If each node stores both `parent` and a `children` list, maintain:

1. If `v` is in `children(u)`, then `parent(v) = u`.
2. If `parent(v) = u`, then `v` must appear **exactly once** in `children(u)`.
3. `parent(root) = null`.
4. Never attach a node under **itself** or under **any of its descendants**.
5. The set of nodes reachable from the root matches the set of nodes managed by that tree.

Invariants 1–2 require updating **both directions of the parent–child relationship** if both are stored. Adding a child to `children` without updating `parent`, or vice versa, causes top-down and bottom-up traversals to see two different trees.

## 3. What Is a Subtree?

For a node `v`, the **subtree rooted at `v`** consists of:

- Node `v` itself.
- All descendants of `v`, at every depth.
- All edges among those nodes.

For example, the subtree rooted at `X` is:

```text
      X
     / \
    P   Q

subtree(X) = {X, P, Q}
subtree_size(X) = 3
```

Let `k=|subtree(v)|` denote **the number of nodes in the subtree being operated on**. If `v` is a leaf, `k=1`; if `v` is the root, `k=n`.

When **moving `X`**, nodes `P` and `Q` remain inside `X`'s subtree. If ownership follows parent → child edges, transferring ownership of the **subtree root** carries ownership of **all descendants** without rewiring internal edges.

This is a key property: **a subtree can be treated as a single structural unit**, yet data depending on its position in the larger tree may have to be recomputed.

## 4. Ownership Differs from References and Parent Links

In programming, "ownership" has at least two layers of meaning to separate:

**Structural relationship (logical parent–child).** Node `A` is the parent of `X` because the tree stores edge `A → X`. This defines paths and hierarchy, yet does not by itself state **who is responsible for freeing memory**.

**Resource ownership (memory/resource ownership).** An object or component is responsible for managing a node's lifetime and freeing it at the right time. In a **unique ownership** design, each node is managed by one direct owner; when an owner is destroyed, the child nodes it owns can be destroyed along with it.

```text
Unique ownership model:

Tree.root ──owns──▶ R
                   ├──owns──▶ A
                   │          ├──owns──▶ X
                   │          │          ├──owns──▶ P
                   │          │          └──owns──▶ Q
                   │          └──owns──▶ Y
                   └──owns──▶ B
                              └──owns──▶ Z

X.parent ──borrows/references──▶ A
```

In this diagram, the edge from `A` to `X` can be an **owning pointer**, while `X.parent` can be merely a **non-owning reference** to walk back up. If both directions are shared-owning references, **ownership cycles** easily arise, preventing simple reference counting from reclaiming resources.

### Three Relationship Types to Distinguish

| Relationship | Responsible for lifetime? | Example |
|---|---|---|
| **Owning reference** | Yes | `unique_ptr<Node>` from parent to child |
| **Non-owning reference** | No | `Node* parent` back to parent; borrowed iterator or handle |
| **Shared ownership** | Multiple owners share lifetime | `shared_ptr` or `Rc`, requiring special care against cycles |

Not all languages express these distinctions in their type systems. In Python, `parent` and `children` are simply object references; the program relies on conventions for mutation responsibility and leaves memory reclamation to the runtime.

## 5. Which Nodes Can a Single Edge Change Affect?

Consider **moving `X` from parent `A` to parent `B`** in the sample tree:

```text
Before:                          After:

        R                                R
       / \                              / \
      A   B                            A   B
     / \   \                            \ / \
    X   Y   Z                            Y Z  X
   / \                                       / \
  P   Q                                     P   Q
```

In terms of links, we only need to **remove `X` from `A`'s children**, **append `X` to `B`'s children**, and set `X.parent = B`. **No internal edges `X → P` or `X → Q` need to change.**

However, examine all data that may be affected:

| Data kind | Nodes potentially affected |
|---|---|
| Direct `parent` | `X` |
| `children` | `A` and `B` |
| `subtree_size` | Ancestors of `A` and `B` |
| Stored `depth` | `X` and all descendants in `subtree(X)` |
| `height` or descendant-dependent aggregates | Some ancestors of `A` and `B` |
| Tree-level ownership when moving **between two trees** | Potentially all `k` nodes of `subtree(X)` |
| Path index, absolute names, inherited permissions | Potentially the whole subtree and related indices |

Thus, **few edge edits do not mean little system-wide work**. Actual cost must account for every piece of metadata and postcondition the API promises.

## 6. Operations to Distinguish

| Operation | Structural meaning | Can it affect ownership? |
|---|---|---|
| `attach(parent, subtree)` | Attach a detached subtree root under a new parent | Yes: transfers ownership of subtree root |
| `detach(node)` | Remove edge to parent; subtree becomes an independent tree | Yes: returns owning handle to subtree |
| `move/reparent(node, parent)` | Detach then attach under another parent | Yes if direct owner changes |
| `delete_subtree(node)` | Remove node and **all descendants** | Yes: must destroy/free resources of `k` nodes |
| `clone_subtree(node)` | Copy into an **independent** subtree | Yes: creates `k` new nodes |
| `link_to(node)` | Create a reference to an existing node | Not necessarily; may be a non-owning link |

A method named `remove(node)` is very ambiguous. Does it **only detach the subtree** and return ownership to the caller, or **destroy the entire subtree**? The two behaviors have very different lifetime and safety consequences.

When designing APIs, use clear names like `detach_subtree`, `erase_subtree`, and `move_subtree`, and specify who holds ownership once the operation completes.

## 7. Detach: Separating a Subtree Without Deleting Descendants

Suppose tree `R → A → X → {P,Q}`. Operation `detach_subtree(X)`:

1. Identify old parent `A = X.parent`.
2. Remove the single edge `A → X`.
3. Set `X.parent = null`.
4. Keep all edges inside subtree `X` intact.
5. If metadata exists, update sizes/aggregates along ancestors of `A`.
6. **Transfer an owning handle** or return an object representing the detached subtree.

```text
Before:
R
└─ A
   └─ X
      ├─ P
      └─ Q

After detach(X):
R                          X
└─ A                        ├─ P
                            └─ Q

Two separate trees; neither P nor Q is destroyed.
```

**Do not call detach "delete".** Once detached, the subtree objects can stay alive. In manual-memory or unique-ownership languages, if the caller **drops the returned handle**, the subtree can be destroyed by the handle's lifetime rules; that is up to the API/caller.

### Detach Complexity

If both node `X` and the link slot from `A` to `X` are known (such as `left`/`right` in a binary tree), **updating links** can be `O(1)`. If `A.children` is a **dynamic array/list of `d` children**, finding `X` or removing from the middle may take `O(d)` to search and shift elements.

If `subtree_size` is stored at every node, we must also decrement sizes at `A`'s ancestors: `O(h)` where `h` is the relevant height/ancestor path length. Therefore, never promise **all of detach is always `O(1)`**.

## 8. Attach: Attaching a Subtree Under a New Parent

In a rooted tree with unique ownership, `attach(parent, subtree)` typically requires:

- `subtree` has a **detached** root (`subtree.root.parent = null`).
- `parent` belongs to a valid, live tree allowing additional children.
- `parent` **does not lie inside the subtree being attached**, otherwise a cycle is created.
- The subtree root **does not already have another direct owner**.
- The tree type allows the desired child count and order (e.g., binary trees have only two slots).

```text
Before:
Tree 1: R ──▶ B                  Tree 2: X ──▶ P
                                               └──▶ Q

After attach(B, X):
R
└── B
    └── X
        ├── P
        └── Q
```

After attaching, `X.parent` must point to `B` if parent links are stored. **All descendants of `X` keep their internal parents**, so individual `parent(P)` or `parent(Q)` updates are unnecessary.

If every node stores `owner_tree` metadata pointing directly to its managing tree object, attaching **across two trees** may require visiting all `k` nodes to update `owner_tree`. If ownership is determined by walking up to the root instead of per-node owner fields, transferring the root handle transfers the whole subtree, though checking ownership via parent walks takes longer.

## 9. Move/Reparent: One Operation, Many Invariants

A **subtree move** within the same tree can be specified as:

```text
move_subtree(x, new_parent):
    require x is not root
    require x and new_parent belong to the same valid tree
    require new_parent is not x or a descendant of x

    old_parent = x.parent
    if old_parent == new_parent:
        return

    detach x from old_parent
    attach x below new_parent
    update required metadata
```

This is a **concise behavioral specification**, leaving open how children are stored or which metadata is updated. If child lists are ordered, you must also decide **at which position to insert the subtree**; middle insertion can incur element shifting.

### Why Check for Cycles First?

Moving `A` under `P` in the original tree while `P` is already a descendant of `A` creates:

```text
A → X → P → A → ...
```

This chain is a **cycle**, no longer a tree. Algorithms following `parent` or descending through children can loop infinitely, and ownership-based destruction can cause severe bugs.

In a tree with valid `parent` pointers, to check whether `new_parent` lies inside `x`'s subtree, you can **walk from `new_parent` up to the root** and check whether `x` is encountered. The path has at most `h` nodes by tree height, so the check takes **`O(h)`** without scanning all `k` descendants of `x`.

If **there are no parent pointers**, checking ancestor–descendant relationships may require **traversing the `O(k)` subtree** or maintaining a consistent secondary index.

## 10. Subtree Size: Which Ancestors Change?

Suppose each node `v` stores:

\[
\boxed{\mathrm{subtree\_size}(v)=1+\sum_{c\in\mathrm{children}(v)}
\mathrm{subtree\_size}(c)}.
\]

For the sample tree:

```text
                R:8
               /   \
             A:5   B:2
            /   \     \
          X:3   Y:1   Z:1
         /   \
       P:1   Q:1
```

Moving subtree `X` with `k=3` from `A` to `B`:

- `subtree_size(X)=3` is **unchanged**; `P` and `Q` are also unchanged.
- `subtree_size(A)` drops from `5` to `2` (`A,Y` remain).
- `subtree_size(B)` rises from `2` to `5` (`B,Z,X,P,Q`).
- `subtree_size(R)` is **unchanged** because total tree size does not change.

This can be done with two ancestor update passes:

```text
for ancestor in old_parent → ... → root:
    ancestor.subtree_size -= k

for ancestor in new_parent → ... → root:
    ancestor.subtree_size += k
```

Where the two ancestor paths overlap, common ancestors receive `-k` then `+k` and **cancel out**. This is simple to implement; an optimized version can locate the **lowest common ancestor (LCA)** to update only the differing path segments.

**Cost:** walking ancestor paths takes `O(h)`. On very skewed trees, `h` can be `\Theta(n)`; on balanced trees, `h` can be `O(\log n)`. Hence, **an `O(1)` edge swap does not mean maintaining `subtree_size` is also `O(1)`**.

## 11. Depth and Height: Two Quantities That Change Differently

**Depth** of node `v` is the number of edges from the current tree's root to `v`:

\[
\mathrm{depth}(\mathrm{root})=0,\qquad
\mathrm{depth}(v)=\mathrm{depth}(\mathrm{parent}(v))+1.
\]

**Height** of node `v` is the length of the longest path from `v` to a leaf in its subtree:

\[
\mathrm{height}(v)=
\begin{cases}
0,&v\text{ is a leaf},\\
1+\max_{c\in\mathrm{children}(v)}\mathrm{height}(c),&\text{otherwise}.
\end{cases}
\]

When moving subtree rooted at `x` from old parent `a` to new parent `b`:

- **The depth of every node in the subtree** can shift by the same offset:

\[
\Delta=\mathrm{depth}_{\text{new}}(x)-\mathrm{depth}_{\text{old}}(x).
\]

- **Internal heights of nodes inside the subtree** do not change if the subtree's internal structure is unchanged.
- **Heights of ancestors** along the old and new parent paths **can change**, because their longest branch may change.

### Stored Metadata and Cost

| Metadata | Computed on demand | Stored and updated on move |
|---|---|---|
| `depth(v)` | Walk `parent` to root: `O(h)` | May have to update **`k` nodes** in subtree: `O(k)` |
| `subtree_size(v)` | Traverse descendants: `O(k_v)` where `k_v=|subtree(v)|` | Update ancestors of detach/attach points: `O(h)` |
| `height(v)` | Traverse subtree for deepest leaf: `O(k_v)` | May need recomputation along ancestor paths, depending on child count and helper metadata |
| `root_of(v)` | Walk `parent`: `O(h)` | If storing `owner/root` per node, cross-tree moves may need `O(k)` |

No single metadata caching policy is optimal for all problems. **Pre-storing for fast queries** usually makes **structural updates more expensive**.

### Why Can Updating Height Take More Than O(h)?

For multi-way nodes, height takes the **maximum over all children**. Without helper metadata, after removing the tallest branch, finding the new maximum may require **scanning `d` children** at an ancestor. Thus height update cost can equal the total children inspected along ancestor paths; never claim every multi-way tree updates height in strict `O(h)`.

In binary trees, each node has at most two children so recomputing an ancestor's height from its two children takes `O(1)`, and propagating across `h` ancestors can run in `O(h)`.

## 12. Python Implementation: Parent, Children, and Subtree Size

The code below focuses on **moving a subtree within a single rooted tree**, under the conventions:

- Nodes store `parent`, ordered `children`, and `subtree_size`.
- Moving the **root node** via `move_subtree` is disallowed.
- Moves are allowed only between nodes **in the same tree**.
- Moving a node under **itself or its own descendants** is rejected.
- Removal from `children` uses `list.remove`, costing linear time in the parent's child count.

```python
from __future__ import annotations
from dataclasses import dataclass, field


@dataclass(eq=False)
class Node:
    name: str
    parent: Node | None = None
    children: list[Node] = field(default_factory=list)
    subtree_size: int = 1


def root_of(node: Node) -> Node:
    while node.parent is not None:
        node = node.parent
    return node


def adjust_ancestors(node: Node | None, delta: int) -> None:
    while node is not None:
        node.subtree_size += delta
        node = node.parent


def add_leaf(parent: Node, name: str) -> Node:
    child = Node(name=name, parent=parent)
    parent.children.append(child)
    adjust_ancestors(parent, +1)
    return child


def move_subtree(node: Node, new_parent: Node) -> None:
    if node.parent is None:
        raise ValueError("Cannot move root with this function")
    if root_of(node) is not root_of(new_parent):
        raise ValueError("Nodes do not belong to the same tree")

    # Verify new_parent is not inside subtree(node).
    cursor = new_parent
    while cursor is not None:
        if cursor is node:
            raise ValueError("This move creates a cycle")
        cursor = cursor.parent

    old_parent = node.parent
    if old_parent is new_parent:
        return

    k = node.subtree_size

    # Detach old parent edge, update old ancestor path metadata.
    old_parent.children.remove(node)
    adjust_ancestors(old_parent, -k)

    # Attach to new parent and update new ancestor path metadata.
    node.parent = new_parent
    new_parent.children.append(node)
    adjust_ancestors(new_parent, +k)


def names_preorder(root: Node) -> list[str]:
    # Non-recursive traversal: O(nodes in subtree).
    result = []
    stack = [root]
    while stack:
        node = stack.pop()
        result.append(node.name)
        stack.extend(reversed(node.children))
    return result


root = Node("R")
a = add_leaf(root, "A")
b = add_leaf(root, "B")
x = add_leaf(a, "X")
y = add_leaf(a, "Y")
p = add_leaf(x, "P")
q = add_leaf(x, "Q")
z = add_leaf(b, "Z")

print(root.subtree_size)  # 8
print(a.subtree_size)     # 5
print(b.subtree_size)     # 2
print(x.subtree_size)     # 3

move_subtree(x, b)
print(root.subtree_size)  # 8
print(a.subtree_size)     # 2
print(b.subtree_size)     # 5
print(x.subtree_size)     # 3
print(names_preorder(root))
# ['R', 'A', 'Y', 'B', 'Z', 'X', 'P', 'Q']

try:
    move_subtree(b, p)   # P is a descendant of B after moving X.
except ValueError as exc:
    print(exc)           # This move creates a cycle
```

### Reading the Complexity of the Python Example Accurately

Let `h` be tree height and `d` be the old parent's child count:

1. `root_of` and the ancestor check cost `O(h)`.
2. `old_parent.children.remove(node)` searches for the node and shifts elements in `list`, costing `O(d)`.
3. `new_parent.children.append(node)` is **amortized `O(1)`** on Python dynamic lists.
4. Two `subtree_size` update loops walk ancestors: `O(h)`.
5. No traversal of the `k` nodes inside the subtree is needed because **neither per-node `depth` nor `owner_tree` is stored**.

Thus, the move operation in this model is typically analyzed as:

\[
\boxed{T_{\mathrm{move}}=O(h+d)}
\]

excluding rare runtime allocation/exception overhead. If removing the parent–child edge can be done in `O(1)` (e.g., child holds a handle into a removable container, or a binary tree with a known slot), the main cost can become `O(h)` for checks and metadata maintenance.

**Limitation of educational code:** the example leaves `parent`, `children`, and `subtree_size` directly accessible. If callers mutate those fields outside the API, invariants break. In production libraries, **encapsulate** fields and support synchronization/rollback or transactions if updates can fail mid-way.

## 13. Deleting a Subtree Is Completely Different from Deleting a Leaf

Suppose the subtree rooted at `X` has `k` nodes. If asked to **delete the subtree and free all of its resources**, logically `X` and every descendant must be processed.

Pseudocode:

```text
delete_subtree(x):
    require x is a valid node of the tree
    detach subtree rooted at x from its parent

    for each node v in subtree(x):
        release resources owned by v
        destroy v
```

With constant per-node destruction cost, total destruction cost is:

\[
\boxed{\Theta(k)}.
\]

This is a **lower bound imposed by processing `k` nodes**, even if detaching the parent link takes only `O(1)`. If nodes hold file handles, buffers, or objects with heavy destructors, total time also depends on their teardown cost.

### In Python, "Removing from the Tree" Does Not Necessarily Destroy Objects

Suppose a node is removed from a children list while a `saved_reference` variable elsewhere still points to it. The node and its descendants remain alive because a reference persists. The garbage collector reclaims objects when appropriate; unlinking an edge **does not promise immediate deallocation of a fixed number of bytes**.

### In C++ with Unique Ownership

If each parent owns its children via `std::unique_ptr`, destroying a handle owning a subtree root triggers destruction of the **entire subtree** along ownership links. The number of nodes destroyed is still `k`. An extremely deep chain tree can cause recursive destructor chains to consume call stack; for very deep trees, an iterative destruction strategy may be needed.

## 14. C++: Expressing Subtree Ownership with `unique_ptr`

The C++ example below uses:

- `std::unique_ptr<Node>` from **parent to each child**: unique ownership.
- `Node* parent` from child to parent: **non-owning**.
- `std::vector<std::unique_ptr<Node>> children`: ordered children list.

```cpp
#include <algorithm>
#include <memory>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

struct Node {
    explicit Node(std::string n) : name(std::move(n)) {}

    std::string name;
    Node* parent = nullptr;  // Non-owning.
    std::vector<std::unique_ptr<Node>> children;
};

std::unique_ptr<Node> detach_subtree(Node& child) {
    Node* p = child.parent;
    if (p == nullptr) {
        throw std::invalid_argument("Node has no parent");
    }

    auto& siblings = p->children;
    auto it = std::find_if(
        siblings.begin(), siblings.end(),
        [&child](const std::unique_ptr<Node>& ptr) {
            return ptr.get() == &child;
        }
    );
    if (it == siblings.end()) {
        throw std::logic_error("Parent-child invariant broken");
    }

    std::unique_ptr<Node> owned = std::move(*it);
    siblings.erase(it);
    owned->parent = nullptr;
    return owned;  // Transfers ownership to caller.
}

void attach_subtree(Node& parent, std::unique_ptr<Node>& subtree) {
    if (!subtree || subtree->parent != nullptr) {
        throw std::invalid_argument("Subtree must be detached");
    }

    // Cannot attach a subtree under its own descendant.
    for (Node* p = &parent; p != nullptr; p = p->parent) {
        if (p == subtree.get()) {
            throw std::invalid_argument("Cycle would be created");
        }
    }

    Node* raw_root = subtree.get();
    parent.children.push_back(std::move(subtree));
    raw_root->parent = &parent;
}
```

With signature `attach_subtree(Node&, std::unique_ptr<Node>&)`, if precondition checks fail, the caller's `subtree` reference **retains ownership**. Upon successful attachment, `subtree` becomes `nullptr` because the handle has been moved into `parent.children`.

In C++, `std::move` **neither destroys nor clones the subtree**; it **transfers ownership** of the `unique_ptr`. All `k` nodes remain intact; only the owning handle at the subtree root moves to another parent.

### Usage Example

```cpp
int main() {
    auto root = std::make_unique<Node>("R");
    auto a = std::make_unique<Node>("A");
    auto b = std::make_unique<Node>("B");
    a->parent = root.get();
    b->parent = root.get();

    root->children.push_back(std::move(a));
    root->children.push_back(std::move(b));

    Node* a_ptr = root->children[0].get();
    Node* b_ptr = root->children[1].get();
    auto x = std::make_unique<Node>("X");

    attach_subtree(*a_ptr, x);
    Node* x_ptr = a_ptr->children[0].get();

    auto detached = detach_subtree(*x_ptr);
    attach_subtree(*b_ptr, detached);
    // X changed parent, yet the exact same Node object remains alive.
}
```

**Cost:** searching/erasing from old children vector can take `O(d)`; cycle check via parent pointers takes `O(h)`; appending to vector is `O(1)` amortized. **No copying of `k` nodes occurs.** However, this code **does not store `subtree_size`, `depth`, or tree-level owners**, so it does not perform those metadata updates; adding those fields requires extending the API.

**Safety note:** raw `Node*` pointers to nodes keep their heap addresses when only `unique_ptr` handles move, because the node objects sit on the heap. However, they become **dangling pointers** once the node's last owner is destroyed. Iterators into `std::vector` holding `unique_ptr` can be invalidated by `erase` or reallocation; do not confuse a **`Node`'s address** with a **vector slot position**.

## 15. Shared Ownership and the Difference Between Trees and DAGs

If node `X` appears as a **child of both `A` and `B`**, we break the invariant "every non-root node has exactly one parent":

```text
      R
     / \
    A   B
     \ /
      X
```

This is no longer a rooted tree under our definition; it can be a **directed acyclic graph (DAG)** if other edges form no loops. A DAG permits **sharing a node across multiple paths**. Then:

- `parent(X)` is no longer a single value if all parents are represented.
- `subtree(X)` as an exclusively owned region must be reconsidered.
- Deleting edge `A → X` **does not necessarily delete `X`**, because `B` still references `X`.
- Counting nodes via `1+\sum subtree_size(children)` can **double-count** shared nodes.

**Shared ownership does not automatically mean DAG**, yet it allows multiple owners and forces explicit lifetime design. Using `shared_ptr` from parent to child and `shared_ptr` from child back to parent creates **strong reference cycles**, preventing reference counting from freeing memory. A common pattern is: parents hold children via strong/shared references while `parent` is a **weak reference** or non-owning reference by contract.

When domain logic genuinely requires **sharing one object across multiple branches** (e.g., a resource referenced by multiple teams), consider a **DAG or graph** model separating ownership from reference edges, rather than forcing every link to be an owning tree edge.

## 16. Clone Is Not Move: Why Copying a Subtree Costs O(k)

**Move** relocates an existing subtree to another spot. **Clone** creates **new independent nodes** carrying the same structure and data.

```text
Move:
  A ─owns─▶ X ─▶ P,Q      becomes    B ─owns─▶ X ─▶ P,Q
  (still the exact same X, P, Q objects)

Clone:
  A ─owns─▶ X ─▶ P,Q      and        B ─owns─▶ X' ─▶ P',Q'
  (cloned subtree has brand new nodes)
```

To clone `k` nodes, the algorithm must allocate **at least `k` new nodes** and copy corresponding link structures. Assuming constant copy cost per node value:

\[
T_{\mathrm{clone}}(k)=\Theta(k),\qquad
S_{\mathrm{clone}}(k)=\Theta(k).
\]

If nodes hold large buffers or objects needing deep copies, cost can be higher. Copying only **pointers to the old nodes** is not an independent clone; it creates extra aliases and can cause unintended shared mutation.

### External References After Move and Clone

- After **move**, a reference to `X` may still point to the same object if not destroyed/relocated; yet **root path, parent, depth, and inherited permissions** may have changed.
- After **clone**, old references still point into the original tree; accessing `X'` requires obtaining the new reference. Never assume internal IDs or pointers of the clone match the original.

## 17. One Change Can Propagate to Other Metadata

Beyond `subtree_size` and `depth`, trees often maintain aggregate data or secondary indices:

| Metadata / invariant | Potential impact when moving a subtree |
|---|---|
| **Subtree sum / weight** | Subtract subtree sum from old ancestors and add to new ancestors |
| **Node heights** | May change along old/new ancestor paths |
| **Absolute paths** in directory trees | Paths of **all descendants** can change |
| **Inherited permissions** in folder/org trees | Nodes inside the subtree may require permission re-evaluation |
| **Per-node cached depth** | May have to add `\Delta` to **`k` nodes** |
| **Euler tour / tin–tout indices** | DFS visit order and intervals of many nodes can change; requires proper update/rebuild |
| **Ancestor / binary lifting tables** | Ancestors of many nodes change, requiring table updates |
| **Per-node Owner ID** | Moving between two trees may require updating owner on **`k` nodes** |
| **Merkle-style subtree hashes** | Hashes of affected ancestors must be recomputed |

You cannot lump all of this work into `O(1)` simply because the parent–child edge of one subtree root took a few assignments.

### When Can O(k) Traversal Be Avoided?

If **separate `depth` is not stored**, `depth(v)` can be computed on demand by walking `parent`, costing `O(h)` per query. If you only need "which tree does this node belong to?", walk to the root instead of storing `owner` on every node. This is a classic **trade-off between query cost and update cost**.

Conversely, if an app issues millions of depth queries and very few moves, storing and updating `depth` may pay off. The right choice depends on **operation frequencies and resource limits**, with no universal answer.

## 18. Summary of Operation Costs

Let:

- `n`: total nodes in the tree.
- `k`: nodes in the subtree operated on.
- `h`: tree height or max length of affected ancestor paths.
- `d`: child count of old parent if searching/removing in a children list.

Assume each simple pointer edit or per-node metadata operation takes `O(1)`.

| Operation | Base cost | Additional work that may be required |
|---|---|---|
| Update `parent` and a known-slot edge | `O(1)` | Cycle check, owner check, metadata |
| Detach from vector/list `children` | `O(d)` worst case | `O(h)` updating sizes/aggregates |
| Append at end of vector/list `children` | `O(1)` **amortized** | `O(h)` cycle check or metadata updates |
| Intra-tree move storing `subtree_size` and `parent` | Typically `O(d+h)` in example | `O(k)` if also storing per-node depth/owner |
| Delete entire subtree | `\Theta(k)` with `O(1)` per-node destroy | Heavy resource cleanup, ancestor updates |
| Independently clone a subtree | `\Theta(k)` with `O(1)` per-node copy | Deep-copying internal values |
| Compute `subtree_size(v)` from scratch | `\Theta(k_v)` | `k_v` is node count of `v`'s subtree |
| Compute `depth(v)` via parent | `O(h)` | `O(1)` if depth cached and consistent |
| Check `new_parent` is descendant of `x` via parent | `O(h)` | Avoids scanning `k` nodes when parents are valid |
| Maintain `depth` for all nodes on move | `O(k)` | Plus `O(h+d)` for other tasks |

Values are **analyses under specific models and conditions**, not guarantees across all tree APIs. For example, if each parent manages children with a linked list and holds a **pointer to the child's link node**, unlinking can be `O(1)`; if searching an unordered vector, cost differs.

### Skewed vs. Balanced Trees

A chain tree:

```text
R → A → B → C → D → ...
```

has `h=\Theta(n)`. By contrast, in a balanced tree with controlled branching, `h` is typically `O(\log n)`. The same ancestor metadata update can be dramatically faster on shallow trees, yet **basic tree structures are not balanced by default**.

## 19. Special Cases: Binary Trees and Binary Search Trees

A **binary tree** has at most two child slots: `left` and `right`. Given the node and target slot, detaching/attaching a subtree can take **`O(1)` link edits** because there is no long children list to search.

However, if the tree also maintains **binary search tree (BST)** invariants:

\[
\mathrm{keys(left)} < \mathrm{key(root)} <
\mathrm{keys(right)}
\]

(under a chosen distinct-key rule), moving a subtree arbitrarily can **break the ordering invariant**, even without creating cycles. The resulting tree may be geometrically a valid binary tree, yet **no longer a valid BST**.

Example:

```text
Initial BST:
        10
       /  \
      5    15
     / \
    2   7

If subtree rooted at 5 is moved to the right of 15,
keys 2,5,7 are all less than 10 yet lie in the right branch.
⇒ Violates BST ordering.
```

Similarly, for **AVL trees** or **red–black trees**, attaching a subtree must preserve balance/height/color invariants. Never use a basic tree's `attach` operation directly to edit a balanced BST without additional constraints.

## 20. Testing Invariants After a Subtree Move

During development, you can write a **full-tree validation** check confirming:

1. No cycles or nodes visited twice.
2. Every non-root node has exactly one parent.
3. For every edge `u → v`, `v.parent is u`.
4. `root.parent is None`.
5. `subtree_size(v)` equals `1` plus the sum of its children's sizes (if stored).
6. Total node count reachable from root matches the declared size.

Iterative Python validation example:

```python
def validate_tree(root: Node) -> int:
    if root.parent is not None:
        raise AssertionError("Root must not have a parent")

    seen = set()
    stack = [(root, False)]     # True flag: process after children.
    sizes = {}

    while stack:
        node, finished = stack.pop()
        if finished:
            count = 1 + sum(sizes[child] for child in node.children)
            if node.subtree_size != count:
                raise AssertionError("Incorrect subtree_size")
            sizes[node] = count
            continue

        if node in seen:
            raise AssertionError("Cycle or shared node detected")
        seen.add(node)
        stack.append((node, True))

        for child in node.children:
            if child.parent is not node:
                raise AssertionError("parent/children mismatch")
            stack.append((child, False))

    return sizes[root]


assert validate_tree(root) == 8  # Using the tree from Section 12.
```

Class `Node` in Section 12 is declared `@dataclass(eq=False)` so nodes use **identity equality/hashing**, making them convenient keys in `seen` and `sizes`. The function assumes node fields were not mutated externally to create a loop along `parent` links beforehand.

**Full-tree validation complexity:** `O(n)` time and `O(n)` auxiliary space for `seen`/`sizes`. This is great for exercises and debugging, yet **if run after every move in production**, total operation time gains an `O(n)` term and no longer matches the `O(h+d)` bound of local updates alone.

## 21. Lifetimes, Dangling References, and Partial Updates

### 21.1. Dangling References After Destroying a Subtree

In manual memory management languages, if the tree owns and destroys all of `subtree(X)`, every external `Node*` pointing to `X`, `P`, or `Q` becomes a **dangling pointer**. Reusing them is a lifetime bug. An API can return **generational IDs/handles** instead of raw pointers if expired handles must be detected.

### 21.2. Moving Does Not Necessarily Change Node Addresses

If nodes are allocated individually and only **owning handles** like `unique_ptr` are moved, `Node*` addresses can stay unchanged after a move. Yet **path-dependent attributes**—parent, depth, permissions, position in children list—still change. Never infer that business state is unchanged just because a pointer remains valid.

### 21.3. Risk of Incomplete Updates

A move has multiple steps: remove old edge, update `parent`, add new edge, update metadata. If an allocation error, exception, callback, or another thread intervenes, the program can temporarily enter a state where:

- The subtree is detached with no clear final owner.
- The new parent points to the child while `child.parent` still points to the old parent.
- `subtree_size` has decremented on the old branch yet not incremented on the new branch.

In systems needing strong consistency, **validate all preconditions before mutating**, pre-allocate resources, use RAII/rollback or transactions, and prevent concurrent observers from seeing half-updated state.

### 21.4. Not Automatically Thread-Safe

Pointer assignments **do not compose into an atomic operation**. If multiple threads mutate the tree concurrently, use locking or dedicated concurrency designs. Never rely on a single address assignment being atomic to conclude the whole tree stays invariant-safe.

## 22. Real-World Use Cases

### Directory Trees

Moving a folder may change only the **link from its parent folder**, yet **the absolute paths of every file and subfolder inside it** change logically. If paths are constructed on demand by walking ancestors, touching every node is unnecessary. If the app caches paths per node, **`k` entries** may need updating.

Symbolic links (symlinks) and other link types can produce relationships that are **no longer purely tree-like**, so clarify whether you are modeling the real directory tree or an access graph with extra links.

### DOM and UI Trees

Moving a group of UI elements can change parents, styling/inheritance rules, layout, and render order of the whole branch. Few edited structural edges do not guarantee small layout recomputation cost; that depends on the engine and cached metadata.

### Abstract Syntax Trees (ASTs)

Moving an expression subtree can alter variable name resolution, scopes, or inferred types. An AST may remain valid in parent–child links yet **does not guarantee the transformed program preserves meaning**; affected annotations or symbol indices must be recomputed.

### Organization Charts

Moving a department can affect inherited access permissions and aggregate reporting across many management levels. Treating a subtree as a single unit keeps structural operations clean, yet domain workflows must update constraints across the whole subtree or relevant ancestor path.

## 23. Common Misconceptions

| Misconception | Why is it not quite right? | What to check |
|---|---|---|
| "One edge swap means every move is `O(1)`" | Metadata and cycle checks can take `O(h)` or `O(k)` | Postconditions the API actually guarantees |
| "Deleting node `X` affects only `X`" | Deleting a subtree can destroy `k` descendants | Distinguish node removal, detach, and delete subtree |
| "One node can be owned as a child by two parents" | Breaks unique-parent invariant of normal trees | Clone or model as DAG / shared ownership |
| "Just appending `X` to `B.children` is enough" | Must also detach from old parent and update `X.parent` | Bidirectional edge invariant |
| "Moving a subtree must update `parent` of every descendant" | **Internal** parents do not change when moving only the subtree root | Update only root's parent; positional metadata may differ |
| "Detaching a subtree frees memory" | Detach can transfer ownership without destroying | Who holds the returned handle? |
| "`shared_ptr` in both directions is always safe" | Strong ownership cycles can leak forever | Use weak/non-owning for back-references when appropriate |
| "Attaching a subtree under a descendant is still a tree" | Creates a cycle | Check ancestors before attaching |
| "`subtree_size` of all nodes must be recomputed" | Only ancestors are affected on move; internal subtree sizes stay fixed | Update `±k` along ancestor paths |
| "Depth and height are the same number" | Depth measures from root down; height measures down to leaves | Distinguish their directions of change |
| "If a Node pointer is alive, cached positional data is still valid" | Parent/path/depth may have changed | Invalidate or update relevant caches |
| "Every tree has height `O(\log n)`" | Basic trees can skew to `\Theta(n)` | Assume balance only with a balancing invariant |
| "A full-tree validation pass does not affect operation Big-O" | Validation adds `O(n)` work | Analyze the entire executed code path |

## 24. Practice Exercises

**Exercise 1 — Subtree and Node Count.** For the tree `R`, `A`, `B`, `X`, `Y`, `Z`, `P`, `Q` in Section 2, list the nodes in `subtree(X)` and its size.

**Hint:** `subtree(X)={X,P,Q}` and `subtree_size(X)=3`.

**Exercise 2 — Move and `subtree_size`.** Before moving `X` from `A` to `B`, `subtree_size(A)=5`, `subtree_size(B)=2`, and `subtree_size(R)=8`. After the move, what are those three values?

**Hint:** `A=2`, `B=5`, `R=8`. Total tree node count does not change.

**Exercise 3 — Depth.** Before the move, `depth(X)=2` and `depth(P)=3`. If `X` is attached under a node `B` with `depth(B)=1`, do the depths of `X` and `P` change?

**Hint:** `depth(X)` remains `2` and `depth(P)` remains `3` because new parent `B` has the same depth as old parent `A`. This reminds us that **a move does not always change depth**.

**Exercise 4 — Moving Deeper.** If subtree `X` is attached under a new node at `depth=4`, while previously `depth(X)=2`, by how much does the depth of every node in `subtree(X)` change?

**Hint:** New depth of `X` is `5`, so `\Delta=+3`. Every descendant of `X` also increases depth by `3` if remaining in the same tree.

**Exercise 5 — Cycle Creation.** Why can `A` not be moved under `P` in the original tree?

**Hint:** `P` is a descendant of `A` via `A → X → P`; attaching `A` under `P` creates a cycle. This can be caught by walking `parent` from `P` up to encounter `A`.

**Exercise 6 — Cost.** A subtree has `k=1000` nodes, the old parent has `d=50` children, and tree height is `h=20`. If `subtree_size` is stored on ancestors without per-node `depth`, which quantities determine move cost?

**Hint:** Removing from `children` costs `O(d)` and updating ancestors costs `O(h)`; traversing all `k=1000` nodes just to relink the subtree is unnecessary.

**Exercise 7 — Delete vs. Detach.** State the difference between `detach_subtree(X)` returning a handle and `delete_subtree(X)` destroying all descendants. What is the minimum cost when `k` nodes with dedicated resources must actually be destroyed?

**Hint:** Detach only removes ownership from the old parent; delete must process/destroy `k` nodes, taking `\Theta(k)` if per-node destruction is constant.

**Exercise 8 — Shared Ownership.** If `X` is strongly owned by both `A` and `B`, does deleting edge `A → X` necessarily destroy `X`? Is the structure still a tree?

**Hint:** Not necessarily, because owner `B` remains. With two real parents, this is no longer a tree under unique-parent rules; it can be a DAG if acyclic.

**Exercise 9 — `unique_ptr` and Raw Pointers.** In C++, why does moving a `unique_ptr<Node>` holding `X` not change `X`'s address, yet destroying the last owning handle invalidates raw `Node*` pointers to `X`?

**Hint:** `unique_ptr` transfers ownership of an already-allocated object without relocating the object itself; destroying the last owner deallocates the object.

**Exercise 10 — Metadata.** Why can recomputing `height` for a node with thousands of children be more expensive than recomputing `height` for a node in a binary tree?

**Hint:** The height formula uses the maximum of children's heights. Without helper metadata, many children must be scanned for the max; binary trees have at most two children.

**Exercise 11 — BST.** In a BST rooted at `10` with `5` on the left and `15` on the right, can you move the entire subtree rooted at `5` to the right branch of `15` and keep a valid BST?

**Hint:** No: keys in subtree `5` are smaller than `10` yet sit on the right side of `10`, violating BST order.

**Exercise 12 — Testing.** After a sequence of moves, what method detects a node having two parents, a cycle, or wrong `subtree_size`? If it visits every node once, what is its cost?

**Hint:** Traverse the tree with an identity-based `seen` set, verify `parent/children` links, and recompute `subtree_size`. Cost is `O(n)` time and `O(n)` space for validation structures.

## 25. Pre-Implementation Checklist

Before writing or using a subtree management API, confirm:

1. **Is the structure a tree or a DAG?** Does each node have a unique parent or can nodes be shared?
2. **Who owns nodes and descendants?** Parent owns children, tree owns all, or an independent manager?
3. **Does `detach` transfer ownership?** Who receives the handle and who is responsible for destruction?
4. **Does `delete` destroy the entire subtree?** What happens to external references?
5. **Is cycle checking done before attach/move?** Which parent pointers or indices are used?
6. **Are bidirectional links consistent?** Are `parent` and `children` updated together?
7. **How are children lists stored?** Vector, linked list, set, or two `left/right` slots?
8. **Which metadata is pre-stored?** `subtree_size`, `depth`, `height`, weight sums, owner ID, paths?
9. **Which propagation work is mandatory?** `O(h)` ancestor updates or `O(k)` subtree traversal?
10. **Are there higher-level invariants?** BST, AVL, inherited permissions, AST scopes, or secondary indices?
11. **Are addresses and handles stable?** Any risk of invalidated iterators or dangling pointers?
12. **How is consistency preserved on error or concurrency?** Transactions, locks, rollback, or RAII?
13. **Have edge cases been tested?** Moving under the same parent, leaves, deep nodes, moving across a common ancestor, attempted cycles, detaching root, and deleting large trees?

## 26. Summary

**A subtree is a structural unit consisting of a root node and all of its descendants.** In a rooted tree, every non-root node has one parent; if parent → child edges also express **unique ownership**, transferring the handle of a subtree root transfers ownership of the **entire branch** without rewiring internal edges. Yet **detach**, **move**, **clone**, and **delete** must be distinguished: transferring ownership neither copies nor immediately destroys nodes.

A move may edit only a few links, yet **cycle checks and `subtree_size` updates can cost `O(h)`**, removing from a children list can cost `O(d)`, and maintaining per-node `depth` or `owner` can require **`O(k)`**. Actually **deleting or cloning `k` nodes** requires work proportional to at least `k`. Skewed trees, balanced trees, child vectors, and binary trees create distinct cost bounds.

When designing tree structures, start from **parent–child invariants, ownership models, resource lifetimes, and required metadata**. Only then evaluate the Big-O of each operation. That is how you turn a seemingly local edit into a **correct, verifiable, and safe** update across the entire tree.
